# Testing Slow Servers, Connection Drops, and Partial Failures with Asynchronous HTTP in Java 11+

## 1. Why Test Multiple Failure Modes?

`HttpClient.sendAsync(...)` (module `java.net.http`, since Java 11) returns a `CompletableFuture<HttpResponse<T>>`. Not every "failed request" looks the same: a server might return a valid HTTP 503; it might fail to reply in time; it might close the connection before sending headers; or it might send 200 headers and then drop after only part of the body. When running multiple requests concurrently, one failing request does not necessarily invalidate all sibling results.

Distinguish these scenario classes:

1. **Error HTTP status** (`404`, `429`, `503`, etc.): `sendAsync` typically **completes normally** with an `HttpResponse` object when a valid HTTP reply is received. The application reads `response.statusCode()` and evaluates it per business rules.
2. **Timeout**: the request does not receive a reply within its allotted time; the future may **complete exceptionally** with `HttpTimeoutException`.
3. **Connection drop**: the socket closes/resets during send or receive, normally producing an I/O failure. Never assume the server never processed the request.
4. **Incomplete response body**: partial content arrives before the connection terminates, short of the protocol-declared byte count. With `BodyHandlers.ofByteArray()` or `ofString()`, the read failure fails the future; with `ofInputStream()`, the response may already complete after headers while errors surface later in `InputStream.read()`.
5. **Partial failure in a request batch**: some futures succeed while others encounter network errors or unacceptable statuses. Choose a clear aggregation, retry, or partial-display policy.

**Testing principle:** observe *meaningful contracts and states* (status code, throwable type, body completeness, per-branch outcomes), rather than locking assertions to exact exception message wording or millisecond-exact timings. These APIs and reasoning remain applicable on modern JDKs.

## 2. Scenario Matrix to Cover

| Test case | How to simulate with test server | What to assert |
| --- | --- | --- |
| Normal | Return `200 OK`, body `OK` | Future succeeds, status and body match |
| HTTP 503 | Return `503 Service Unavailable`, valid body | `HttpResponse` received, `statusCode() == 503`; not confused with exception |
| Slow | Intentionally delay sending response headers | Future fails with timeout per deadline |
| Early drop | Close exchange before sending headers | Future fails with transport error, no valid response |
| Truncated body | Declare `Content-Length` longer than bytes sent | Full-body handler detects missing data |
| Multiple requests | Send both healthy and failing cases concurrently | Individual branch outcomes preserved without losing data |

Use an in-process **loopback server** or a controlled staging environment. Never simulate failures by disconnecting real networks or flooding production systems with failing traffic.

## 3. Connection, Request, and Future Timeouts Differ

Configuration example:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
```

This is an illustrative snippet assuming `uri` and imports for `HttpClient`, `HttpRequest`, and `Duration`.

- **`connectTimeout`** on the client limits time to **establish a new connection**. When exceeded, `HttpConnectTimeoutException` may occur; it extends `HttpTimeoutException`.
- **`HttpRequest.Builder.timeout`** sets the request-level timeout. If the response does not arrive within the limit per API contract, `sendAsync` completes exceptionally with `HttpTimeoutException`. With streaming handlers such as `ofInputStream()`, the application must still manage reading the body *after* receiving the stream.
- **`CompletableFuture.orTimeout(timeout, unit)`** applies a deadline **to the future**, potentially producing `java.util.concurrent.TimeoutException`. That is **not** the same API or exception type as `HttpTimeoutException`, and you must not assume the network request was actually cancelled.

`sendAsync` does not block waiting for a response like `send`; however, calling `join()`/`get()` on an incomplete future blocks the waiting thread. When a future fails, `join()` typically throws `CompletionException` wrapping the inner cause; `get()` typically throws `ExecutionException`. When classifying timeouts, traverse `getCause()` or check root types rather than comparing implementation-specific message strings.

Choose realistic limits matching application SLAs, response sizes, and server capacity. Test deadlines also need safety margins: if a server delays 200 ms and the timeout is 201 ms, the test becomes flaky due to OS scheduling.

## 4. Complete Java Example: Self-Hosted Server for 200 / 503 / Slow / Drop / Partial

The program uses the JDK's `jdk.httpserver` module to run a server on `127.0.0.1` with an OS-assigned port. It **needs no Internet** and contacts no external systems.

Five endpoints:

- `/ok`: returns 200 and `OK`.
- `/status`: returns 503 and `BUSY`.
- `/slow`: waits on a `CountDownLatch`, withholding headers; client uses a 250 ms timeout.
- `/drop`: closes the exchange before returning valid HTTP headers.
- `/partial`: declares a 20-byte body, writes only 4 bytes `PART`, and closes. Per the `HttpExchange` contract, closing a fixed-length response output stream before writing all declared bytes aborts the connection.

For each request, `handle(...)` transforms the outcome into `CompletableFuture<Boolean>`. Consequently, `CompletableFuture.allOf(...)` can wait for both healthy and failing branches without losing individual outcomes. `BodyHandlers.ofByteArray()` is used for drop/truncation cases so the handler must read the full response.

Save as **`AsyncHttpFaultTest.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class AsyncHttpFaultTest {
    public static void main(String[] args) throws Exception {
        CountDownLatch releaseSlow = new CountDownLatch(1);
        ExecutorService serverPool = Executors.newCachedThreadPool();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.setExecutor(serverPool);

        server.createContext("/ok", ex -> reply(ex, 200, "OK"));
        server.createContext("/status", ex -> reply(ex, 503, "BUSY"));

        server.createContext("/slow", ex -> {
            try {
                releaseSlow.await(4, TimeUnit.SECONDS);
                reply(ex, 200, "LATE");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } catch (IOException expectedAfterTimeout) {
                // Client may already have cancelled the exchange.
            } finally {
                ex.close();
            }
        });

        server.createContext("/drop", HttpExchange::close);

        server.createContext("/partial", ex -> {
            try {
                ex.sendResponseHeaders(200, 20);
                try (OutputStream output = ex.getResponseBody()) {
                    output.write("PART".getBytes(StandardCharsets.UTF_8));
                }
            } catch (IOException expectedTruncation) {
                // Closing a fixed-length body with missing bytes aborts the exchange.
            } finally {
                ex.close();
            }
        });

        server.start();
        try {
            URI base = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort() + "/");

            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(2))
                    .build();

            CompletableFuture<Boolean> ok = client.sendAsync(
                    get(base.resolve("ok"), Duration.ofSeconds(3)),
                    HttpResponse.BodyHandlers.ofString())
                    .handle((res, error) ->
                            error == null && res.statusCode() == 200
                                    && "OK".equals(res.body()));

            CompletableFuture<Boolean> serviceUnavailable = client.sendAsync(
                    get(base.resolve("status"), Duration.ofSeconds(3)),
                    HttpResponse.BodyHandlers.ofString())
                    .handle((res, error) ->
                            error == null && res.statusCode() == 503
                                    && "BUSY".equals(res.body()));

            CompletableFuture<Boolean> slow = client.sendAsync(
                    get(base.resolve("slow"), Duration.ofMillis(250)),
                    HttpResponse.BodyHandlers.ofString())
                    .handle((res, error) -> hasHttpTimeout(error));

            CompletableFuture<Boolean> disconnected = client.sendAsync(
                    get(base.resolve("drop"), Duration.ofSeconds(3)),
                    HttpResponse.BodyHandlers.ofByteArray())
                    .handle((res, error) -> error != null);

            CompletableFuture<Boolean> truncated = client.sendAsync(
                    get(base.resolve("partial"), Duration.ofSeconds(3)),
                    HttpResponse.BodyHandlers.ofByteArray())
                    .handle((res, error) -> error != null);

            CompletableFuture.allOf(
                    ok, serviceUnavailable, slow, disconnected, truncated)
                    .join();

            releaseSlow.countDown();

            System.out.println("ok=" + ok.join());
            System.out.println("http503IsResponse=" +
                    serviceUnavailable.join());
            System.out.println("slowTimedOut=" + slow.join());
            System.out.println("disconnectDetected=" + disconnected.join());
            System.out.println("truncatedBodyDetected=" + truncated.join());
            System.out.println("batchCompleted=true");
        } finally {
            releaseSlow.countDown();
            server.stop(0);
            serverPool.shutdownNow();
        }
    }

    private static HttpRequest get(URI uri, Duration timeout) {
        return HttpRequest.newBuilder(uri)
                .timeout(timeout)
                .GET()
                .build();
    }

    private static void reply(
            HttpExchange exchange, int code, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.sendResponseHeaders(code, bytes.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }

    private static boolean hasHttpTimeout(Throwable error) {
        for (Throwable t = error; t != null; t = t.getCause()) {
            if (t instanceof HttpTimeoutException) {
                return true;
            }
        }
        return false;
    }
}
```

**Compile/run with JDK 17+; the code also works on Java 11:**

```bash
javac --add-modules jdk.httpserver AsyncHttpFaultTest.java
java --add-modules jdk.httpserver AsyncHttpFaultTest
```

**Expected stdout when the environment permits loopback and suffers no severe scheduling stalls:**

```text
ok=true
http503IsResponse=true
slowTimedOut=true
disconnectDetected=true
truncatedBodyDetected=true
batchCompleted=true
```

Those lines reflect **outcomes of the test conditions**, not hardcoded strings regardless of result. In environments blocking loopback sockets, with interfering proxies, or under extreme load, values may be `false` or server setup may fail; treat that as a signal to investigate test environment conditions rather than masking it.

**Explanation:**

1. `ok=true`: received `HttpResponse` status 200, body `OK`; future succeeded.
2. `http503IsResponse=true`: received status 503 and body `BUSY` **as a valid response**; `sendAsync` does not throw merely for 5xx. If business logic requires 2xx, this status remains a business failure.
3. `slowTimedOut=true`: the endpoint waits on the latch and withholds headers past the 250 ms deadline; client receives `HttpTimeoutException`. `hasHttpTimeout` walks the entire cause chain, avoiding coupling to `CompletionException` wrapping.
4. `disconnectDetected=true`: closing the exchange before headers makes the future detect a transport error. An HTTP client may retry idempotent GETs in certain scenarios; the test makes no assumption about exact attempt counts seen by the server.
5. `truncatedBodyDetected=true`: the server declared 20 bytes yet wrote only 4 bytes. Closing a short fixed-length response aborts the exchange; `ofByteArray()` waits for the full body and reports a truncated read error.
6. `batchCompleted=true`: because every branch was `handle`d into a boolean, `allOf` awaited the entire group and both good and failing outcomes were inspected.

The server uses a dedicated executor so `/slow` does not block other requests. `server.stop(0)` and `serverPool.shutdownNow()` clean up test resources. `HttpClient` in Java 11 does not implement `AutoCloseable`, so do not write `try (HttpClient client = ...)` if the code must compile on Java 11.

## 5. Partial Failures in a `CompletableFuture` Group

If sending three requests concurrently:

```java
CompletableFuture<HttpResponse<String>> a =
        client.sendAsync(requestA, HttpResponse.BodyHandlers.ofString());
CompletableFuture<HttpResponse<String>> b =
        client.sendAsync(requestB, HttpResponse.BodyHandlers.ofString());
CompletableFuture<HttpResponse<String>> c =
        client.sendAsync(requestC, HttpResponse.BodyHandlers.ofString());

CompletableFuture.allOf(a, b, c).join();
```

This is an **illustrative snippet** requiring `client` and three pre-built requests. When one branch completes exceptionally, the `allOf` future also completes exceptionally, even if the remaining branches succeeded. `allOf` **does not automatically cancel** other requests and **does not return an array of `HttpResponse`s**; its result type is `Void`, and each response remains inside its member future.

To handle each independently and aggregate completely, map each outcome into a structured result type:

```java
CompletableFuture<String> outcome =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
              .handle((response, error) -> {
                  if (error != null) {
                      return "transport-error";
                  }
                  if (response.statusCode() >= 500) {
                      return "server-error-" + response.statusCode();
                  }
                  return "ok-" + response.statusCode();
              });
```

This is **illustrative code**, not a standalone program. In production, use a class/record holding endpoint, HTTP status, needed body, throwable, retryability, and correlation ID; strings here merely illustrate the three branches.

Different stage operators:

- `handle((value,error)->...)` runs on **both** normal and exceptional outcomes, capable of converting errors into fallback values.
- `exceptionally(error->...)` runs only when the future is exceptional; it **does not** automatically detect 503 responses.
- `whenComplete((value,error)->...)` is useful for logging/metrics, without turning errors into successes.
- `thenApply(value->...)` processes only normal values; if the prior stage is exceptional, it does not run as a success branch.

If business logic demands "fail-fast", the application must explicitly coordinate cancelling/awaiting sibling requests and managing results; do not expect `allOf` to perform automatic fail-fast cancellation.

## 6. At What Moment Did the Connection Drop?

| Break point | Typical symptom | What must not be inferred |
| --- | --- | --- |
| Before TCP/TLS established | Connect error or connect timeout | No basis to assume business server received the request |
| After sending request, before headers | Reset/EOF, exceptional future | Does not prove server did not perform side effects |
| After headers, mid-response body | Truncated/`IOException`, or error reading `InputStream` | Never call it a success merely because status 200 arrived |
| While uploading request body | Publisher/socket write error, partial upload possible | Cannot know for sure how many bytes the server received |
| Server processed it, response lost in transit | Client sees failure even though server may have committed | Never auto-retry order/payment-creating POSTs |

There is **no single** exception type or message representing every connection drop. `IOException` and subclasses vary by JDK, proxy, HTTP/1.1 vs HTTP/2, and drop timing. With `sendAsync`, callbacks typically receive the throwable in `error`; `join` may wrap the cause in `CompletionException`. Classify via exception hierarchy/causal chain, recording trace ID and processing phase.

In particular, with `BodyHandlers.ofInputStream()`, the future can succeed once headers arrive. When the application reads the body, `IOException` can surface late; catch errors in the read loop and **always close the stream** via `try-with-resources` if not consumed to EOF. With `ofString()`/`ofByteArray()`, the handler reads the entire body before completing normally.

## 7. Timeouts, Cancellation, and Retries: Three Separate Concerns

**HTTP timeout:** set via `HttpRequest.Builder.timeout(Duration)`. Tests should assert `HttpTimeoutException` type, not "timed out after exactly 250 ms".

**Future timeout:** `future.orTimeout(...)` creates a `TimeoutException` at the future level; do not assume it stopped I/O or closed connections. If running requests must be cancelled, apply an explicit cancellation mechanism.

**Cancellation:** futures returned by the default HTTP client on modern JDKs allow `cancel(true)` to *attempt* cancelling the HTTP exchange. This is **best effort**: it does not guarantee the server did not process it, nor that connections close instantaneously. Cancelling HTTP/1.1 may close the connection; HTTP/2 may reset the stream. Never write assertions relying on exact socket-close timing.

**Retries:** not every error deserves retrying:

- GET is normally safe/idempotent under HTTP semantics, so bounded retries are acceptable for transient errors when the endpoint contract allows.
- 429/503 may require honoring `Retry-After`, attempt caps, backoff, jitter, and an overall deadline.
- POST creating resources/transactions **may already have executed** before the client observed a timeout. Never auto-retry without an idempotency key or state-verification path.
- PUT is HTTP-idempotent; PATCH is not idempotent by default; always verify the actual API contract.
- On partial batch failures, typically consider retrying only the **failing branches**, not replaying requests that already succeeded.
- If a request body uses a non-replayable streaming source, retries can fail or send corrupted content; design replayability deliberately.

Never write unbounded `while(true)` retry loops, especially when the server is overloaded.

## 8. Making Tests Stable and Safe in CI

1. **Isolate fault sources:** use a loopback server with dedicated endpoints; avoid relying on the Internet or production as test targets.
2. **Control `/slow` with latches:** hold responses before headers and pick timeouts with wide margins over wait times. Tests near a few milliseconds of margin are very flaky.
3. **Separate HTTP and transport errors:** 503 must be a valid response, whereas `/drop` and `/partial` intentionally violate transport framing.
4. **Assert outcomes independent of message text:** assert on `HttpTimeoutException`, status codes, presence/absence of exceptions, and valid byte counts. English error strings can change.
5. **Never drop futures:** observe or await every branch; exceptional futures must never be swallowed without logs/counters.
6. **Clean up:** stop servers and shut down test-owned executors. For streaming responses, close/cancel bodies if not read completely.
7. **Bound overall test runtime:** prevent CI hangs on environment failures; set test timeouts and log active scenarios.
8. **Separate unit and integration tests:** unit tests verify classifiers/outcome aggregators using fake data; integration tests verify real networking, socket drops, and truncated bodies.

The test in the example uses `jdk.httpserver`, a supported JDK module. In environments prohibiting loopback sockets, move integration tests to a socket-permitting environment, without falsely concluding HTTP handling logic is broken.

## 9. Common Mistakes

| Misconception | Accurate understanding |
| --- | --- |
| Status 503 makes `sendAsync` throw automatically | 503 can arrive as a normal response; the application inspects `statusCode()`. |
| `orTimeout` is the same as `HttpRequest.timeout` | Different layers, different exceptions, and does not equate to cancelling network I/O. |
| Seeing 200 headers guarantees a full body | Body can be truncated mid-stream; handlers/consumers must verify reading. |
| `allOf` auto-cancels remaining branches when one fails | No; requires explicit coordination/cancellation policy. |
| Retrying POST on reset is definitely safe | Server may have committed. Requires idempotency keys or reconciliation. |
| Asserting full exception message strings | Brittle across JDKs/OSes; use hierarchy/cause chains and states. |
| `read() == -1` right after headers is normal with unmet positive Content-Length | Early EOF indicates truncated body; distinguish and raise an error. |
| Calling `close()` while forgetting unfinished streaming responses | Must manage close/EOF, which can affect connections and resources. |
| `Thread.sleep` right on deadline makes tests exact | Scheduling fluctuates; latches and wider timeout margins are safer. |
| Not shutting down test executors | Can keep processes alive or leak resources. |

## 10. Self-Check

**Q1:** A server returns `503` with a complete `BUSY` body. Must `sendAsync(..., ofString())` fail exceptionally?

**Answer:** No. The client can receive an `HttpResponse` with `statusCode() == 503`; the business layer decides whether to treat it as failure or retry.

**Q2:** Why does a POST timeout not prove no transaction was created?

**Answer:** The server may already have processed and committed it while the response was delayed/lost on the way back. Retries require protection against duplicate effects.

**Q3:** Does `CompletableFuture.allOf(a,b,c)` return all three responses?

**Answer:** No. It returns `CompletableFuture<Void>`; results must be extracted from each individual future, and one exceptional future makes `allOf` exceptional.

**Q4:** With Content-Length 20 where the server sends only 4 bytes and closes, why not assert only status 200?

**Answer:** Because headers do not prove the full body arrived. You need a full-body handler, or streaming reads checking errors/EOF and closing the stream.

**Q5:** Do `request.timeout(...)` and `future.orTimeout(...)` always produce the same exception?

**Answer:** No. One yields the HTTP client's `HttpTimeoutException`, while the other typically yields `CompletableFuture`'s `TimeoutException`.

**Q6:** Out of five requests, if only one drops connection, must you discard the four good responses?

**Answer:** No. That is a business decision; you can keep individual outcomes, mark missing parts, retry the failing branch, or reject the whole batch if consistency demands it.

**Remember:** Testing asynchronous HTTP requires distinguishing **HTTP status**, **transport exceptions**, **timeouts**, **mid-body drops**, and **partial failures across a batch**. Use controlled fault-injection servers, `CompletableFuture.handle` per branch, `allOf` to await aggregation, properly layered timeouts/cancellation, and bounded retries accounting for business side effects.

**Official API references:** [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html), [HttpTimeoutException](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpTimeoutException.html), [CompletableFuture](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html), [Java SE 25 — HttpExchange](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html).