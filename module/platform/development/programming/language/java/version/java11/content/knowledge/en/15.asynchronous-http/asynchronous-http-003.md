# Combining Independent HTTP Requests with `CompletableFuture.allOf` (Java 11 and Later)

## 1. Problem: Calling Multiple Independent Endpoints Without Waiting Sequentially

Suppose an overview screen needs three data sources:

- `GET /profile` — user profile;
- `GET /orders` — order list;
- `GET /settings` — display settings.

These three endpoints **do not depend on each other's results** to construct their requests. If executed sequentially with `HttpClient.send(...)`, the application must finish each request before sending the next:

```java
// Synchronous, sequential approach: each send(...) waits for a response.
HttpResponse<String> profile = client.send(
        profileRequest, HttpResponse.BodyHandlers.ofString());
HttpResponse<String> orders = client.send(
        ordersRequest, HttpResponse.BodyHandlers.ofString());
HttpResponse<String> settings = client.send(
        settingsRequest, HttpResponse.BodyHandlers.ofString());
```

The code snippet above is **an illustration inside a method declaring exceptions**, not a standalone program. End-to-end wait time can approach the sum of all network calls plus processing time.

In Java 11, `HttpClient.sendAsync(...)` returns a `CompletableFuture<HttpResponse<T>>`. You can launch all three requests **before waiting for results**, then combine the futures with:

```java
CompletableFuture<Void> all = CompletableFuture.allOf(
        profileFuture, ordersFuture, settingsFuture);
```

`allOf` creates a **synchronization point**: the composite future completes when **all** input futures complete. If there are no errors, from that point on you can retrieve each individual result to construct a DTO, list, or aggregated response.

**Key takeaway:** `allOf` does not itself send HTTP requests, does not create threads to force parallelism, and **does not return a list of results**. Asynchrony comes from initiating the requests with `sendAsync`; `allOf` only combines their completion status.

## 2. Separating Three Actions: Initiate, Await All, Retrieve Results

The flow can be illustrated as:

```text
                 ┌── sendAsync(GET /profile) ── futureProfile ─┐
Main thread ─────┼── sendAsync(GET /orders)  ── futureOrders  ─┼── allOf
                 └── sendAsync(GET /settings)── futureSettings─┘     |
                                                                    v
                                                          when all complete
                                                                    |
                                                                    v
                                                          thenApply / results
```

Correct steps:

1. Build an `HttpRequest` for each endpoint.
2. Call `sendAsync(...)` for **all** independent requests. Each call returns a corresponding `CompletableFuture`.
3. Call `CompletableFuture.allOf(...)` with the created futures.
4. Build a dependent stage using `thenApply`, `thenAccept`, or `thenRun` to process once the entire group completes.
5. Only at a boundary requiring waiting in a CLI/test application, call `join()` or `get()` on the composite future. In a purely asynchronous application, return the stage instead of blocking the current thread.

Do not do this:

```java
// WRONG for concurrency goals: joining right after each sendAsync.
String profile = client.sendAsync(profileRequest, textHandler)
        .thenApply(HttpResponse::body).join();

String orders = client.sendAsync(ordersRequest, textHandler)
        .thenApply(HttpResponse::body).join();
```

Because the first `join()` call blocks the current thread before the second `sendAsync` is even executed. When requests are independent, this forfeits the benefit of starting them early.

A conceptually correct version:

```java
CompletableFuture<HttpResponse<String>> profileFuture =
        client.sendAsync(profileRequest, textHandler);
CompletableFuture<HttpResponse<String>> ordersFuture =
        client.sendAsync(ordersRequest, textHandler);

CompletableFuture<Void> both =
        CompletableFuture.allOf(profileFuture, ordersFuture);

CompletableFuture<String> combined = both.thenApply(ignored ->
        profileFuture.join().body() + " | " +
        ordersFuture.join().body());
```

The snippet above uses pre-initialized variables (`client`, `request`, `handler`), so it is **illustrative code**. Calling `join()` inside `thenApply` of an `allOf` that has completed **normally** is appropriate, because all component futures have already completed normally at that point; there is no new sequential network wait.

## 3. The `CompletableFuture.allOf` Contract in Java 11

API signature:

```java
public static CompletableFuture<Void> allOf(
        CompletableFuture<?>... cfs)
```

| Case | Official behavior |
| --- | --- |
| All input futures complete normally | The future returned by `allOf` completes normally with `null` because its type is `Void` |
| At least one future completes exceptionally | The composite future completes exceptionally; `join()` typically throws `CompletionException` wrapping the cause |
| One future is still running | `allOf` is not yet complete under the "when all complete" contract |
| Empty input array | Returns a future **already completed normally** with `null` |
| Input array or any element is `null` | Throws `NullPointerException` |
| Futures have different result types | Accepted via `CompletableFuture<?>...`; results must still be extracted from each future |

Per the Javadoc, **the results of the component futures are not included in the result of `allOf`**. Therefore you cannot write:

```java
// DOES NOT COMPILE:
// CompletableFuture<List<String>> results =
//         CompletableFuture.allOf(futureA, futureB);
```

`allOf` only gives `CompletableFuture<Void>`. If you need `List<String>`, you must add a stage that collects the component futures into a list **after all have completed**.

### `allOf` Does Not Mean "HTTP Success"

`HttpClient.sendAsync` completes **normally** upon receiving a valid `HttpResponse<T>`, even if the server returns status `404` or `500`. HTTP statuses do not automatically turn into Java exceptions.

Therefore you must define what constitutes a valid response for business logic:

```java
CompletableFuture<String> task =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8))
        .thenApply(response -> {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Unexpected HTTP status: " + response.statusCode());
            }
            return response.body();
        });
```

In this example, any response other than `200` causes the resulting future to complete exceptionally. If you only combine raw `sendAsync` futures **without checking status**, `allOf` can complete normally even when an endpoint returns `404`.

Also distinguish **transport errors** (DNS, timeout, connection, TLS, I/O, etc.) from **HTTP statuses returned by the server**. Transport errors cause the `sendAsync` future to complete exceptionally; `4xx/5xx` statuses are merely response data until code actively interprets them.

## 4. Standard Implementation Pattern: `sendAsync` + Status Check + `allOf` + `thenApply`

An API-calling helper method returning `CompletableFuture<String>` can be written as follows (this is a **method inside a class** with required APIs imported):

```java
static CompletableFuture<String> fetch(
        HttpClient client, URI base, String path) {

    HttpRequest request = HttpRequest.newBuilder(base.resolve(path))
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

    return client.sendAsync(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8))
            .thenApply(response -> {
                if (response.statusCode() != 200) {
                    throw new IllegalStateException(
                            path + ": HTTP " + response.statusCode());
                }
                return response.body();
            });
}
```

`HttpClient` is reusable across multiple requests; Java 11 does not require creating a new client per endpoint. The builder takes the resolved URI, timeout, and HTTP method. `BodyHandlers.ofString(StandardCharsets.UTF_8)` decodes the response body as UTF-8 per the example's contract.

Then create three independent requests:

```java
CompletableFuture<String> profile = fetch(
        client, base, "/profile");
CompletableFuture<String> orders = fetch(
        client, base, "/orders");
CompletableFuture<String> settings = fetch(
        client, base, "/settings");

CompletableFuture<Void> all =
        CompletableFuture.allOf(profile, orders, settings);

CompletableFuture<String> dashboard = all.thenApply(ignored ->
        "profile=" + profile.join()
        + ", orders=" + orders.join()
        + ", settings=" + settings.join());
```

Here `dashboard` is a new future containing the **application result**, not the future returned directly by `allOf`. When all succeed, the display order `profile, orders, settings` is determined by **the string-joining code**, not the completion order on the network.

If one request fails, `all` completes exceptionally and its `thenApply` **is not executed**. Depending on the application contract, you may let the error propagate or convert each error into a fallback result before combining. The two strategies have different semantics and will be analyzed below.

## 5. Complete Runnable Java 11 Program: Three Independent Requests and One Failing Request

The example creates an **internal** HTTP server using the `jdk.httpserver` module so it can run and be tested without Internet access. It is not a recommendation to use `HttpServer` as a production server; the goal is simply deterministic endpoints.

Create the file **`AllOfIndependentRequestsDemo.java`**:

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
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public class AllOfIndependentRequestsDemo {
    static void respond(HttpExchange exchange, int status, String content)
            throws IOException {
        byte[] payload = content.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().add(
                "Content-Type", "text/plain; charset=UTF-8");
        exchange.sendResponseHeaders(status, payload.length);
        try (OutputStream stream = exchange.getResponseBody()) {
            stream.write(payload);
        }
    }

    static CompletableFuture<String> fetch(
            HttpClient client, URI base, String path) {
        HttpRequest request = HttpRequest.newBuilder(base.resolve(path))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        return client.sendAsync(
                        request,
                        HttpResponse.BodyHandlers.ofString(
                                StandardCharsets.UTF_8))
                .thenApply(response -> {
                    if (response.statusCode() != 200) {
                        throw new IllegalStateException(
                                path + ": HTTP " + response.statusCode());
                    }
                    return response.body();
                });
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/profile",
                exchange -> respond(exchange, 200, "PROFILE"));
        server.createContext("/orders",
                exchange -> respond(exchange, 200, "ORDERS"));
        server.createContext("/settings",
                exchange -> respond(exchange, 200, "SETTINGS"));
        server.createContext("/missing",
                exchange -> respond(exchange, 404, "NOT_FOUND"));
        server.start();

        try {
            URI base = URI.create(
                    "http://127.0.0.1:" +
                    server.getAddress().getPort() + "/");
            HttpClient client = HttpClient.newHttpClient();

            // Launch all three requests without joining each request individually.
            CompletableFuture<String> profile =
                    fetch(client, base, "/profile");
            CompletableFuture<String> orders =
                    fetch(client, base, "/orders");
            CompletableFuture<String> settings =
                    fetch(client, base, "/settings");

            CompletableFuture<Void> all =
                    CompletableFuture.allOf(
                            profile, orders, settings);

            CompletableFuture<String> summary = all.thenApply(ignored ->
                    "profile=" + profile.join()
                    + ", orders=" + orders.join()
                    + ", settings=" + settings.join());

            System.out.println("allOfIsVoid=" +
                    (all.join() == null));
            System.out.println(summary.join());

            // Case where one HTTP response has status 404.
            CompletableFuture<String> missing =
                    fetch(client, base, "/missing");
            CompletableFuture<String> sibling =
                    fetch(client, base, "/profile");

            try {
                CompletableFuture.allOf(missing, sibling).join();
            } catch (CompletionException ex) {
                System.out.println("failure=" +
                        ex.getCause().getClass().getSimpleName());
                System.out.println("message=" +
                        ex.getCause().getMessage());
            }

            System.out.println("sibling=" + sibling.join());
            System.out.println("emptyAllOfDone=" +
                    CompletableFuture.allOf().isDone());
        } finally {
            server.stop(0);
        }
    }
}
```

Compile with JDK 11 or newer:

```bash
javac --release 11 --add-modules jdk.httpserver AllOfIndependentRequestsDemo.java
java --add-modules jdk.httpserver AllOfIndependentRequestsDemo
```

**Verified stdout output:**

```text
allOfIsVoid=true
profile=PROFILE, orders=ORDERS, settings=SETTINGS
failure=IllegalStateException
message=/missing: HTTP 404
sibling=PROFILE
emptyAllOfDone=true
```

### Explaining Each Output

- `allOfIsVoid=true`: the return value of `all.join()` is `null` because the composite future has type `Void`. This is **not** data loss: the data remains inside `profile`, `orders`, and `settings`.
- The `profile=...` line prints in **the merge order inside `thenApply`**, regardless of which request received its response first.
- `failure=IllegalStateException`: `fetch` explicitly turns HTTP `404` into a business error; `allOf(...).join()` throws `CompletionException` wrapping the cause.
- `message=/missing: HTTP 404`: the message of the underlying exception. Without checking status in `fetch`, an `HttpResponse` with status `404` would still complete normally.
- `sibling=PROFILE`: the other independent request can still complete even when a sibling in the same batch fails. `allOf` does not automatically "undo" completed requests.
- `emptyAllOfDone=true`: `allOf()` with zero arguments returns a future that is already completed normally per the Javadoc.

The program does not print logs from requests as they complete because callback order can vary across runs. The stdout lines above are **deterministic** because results are read after the barrier and printed in a fixed order.

## 6. Does `allOf` Create Real Parallelism?

`CompletableFuture.allOf` **is not a scheduler** and does not directly issue HTTP requests. `sendAsync` returns a future for an asynchronous I/O operation; three calls are initiated before waiting, giving the operations the opportunity to **overlap** in time.

Hypothetical timeline comparison:

```text
SEQUENTIAL APPROACH
GET A [------] GET B [------] GET C [------]
Total time roughly equals sum of latencies

INDEPENDENT ASYNC APPROACH
GET A [-------]
GET B [-----------]
GET C [-----]
                  ^
              allOf completed
Total time can approach latency of slowest request
```

This is only an illustration, **not a timing guarantee**. Actual duration depends on DNS/TLS, connection pools, HTTP/1.1 vs HTTP/2, server limits, bandwidth, threads/executors, whether the server processes requests in parallel or sequentially, machine load, and retry policies.

The purpose of `allOf` is to express **"need all"**. It does not make dependent tasks independent, does not guarantee lower latency in all scenarios, and does not substitute for limiting concurrent requests.

## 7. Dynamic Number of Requests: Using `List` and `CompletableFuture<?>[]`

When the number of endpoints varies by configuration, instead of manually passing three variables:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.stream.Collectors;

List<CompletableFuture<String>> futures = List.of(
        fetch(client, base, "/profile"),
        fetch(client, base, "/orders"),
        fetch(client, base, "/settings"));

CompletableFuture<Void> all =
        CompletableFuture.allOf(
                futures.toArray(new CompletableFuture<?>[0]));

CompletableFuture<List<String>> results = all.thenApply(ignored ->
        futures.stream()
                .map(CompletableFuture::join)
                .collect(Collectors.toList()));
```

This is a **snippet inside a method** where `client` and `base` already exist. Meaning:

1. `List.of(...)` holds three futures. All were created via `fetch/sendAsync` before calling `allOf`.
2. `toArray(new CompletableFuture<?>[0])` converts them to the varargs array required by `allOf`.
3. `all.thenApply(...)` runs only when all complete **normally**.
4. `join()` at that moment retrieves the values of already-completed futures without initiating more requests.
5. `Collectors.toList()` builds a `List<String>` containing results in the order of the `futures` list, **not in response arrival order**.

In Java 11, use `collect(Collectors.toList())`. `Stream.toList()` was added in Java 16, so **do not use it if compiling with `--release 11`**.

When a list can be large, control concurrency rather than creating thousands of requests at once. `allOf` itself has no cap on the number of futures or semaphore.

### Empty Collection

```java
List<CompletableFuture<String>> futures = List.of();

CompletableFuture<Void> all = CompletableFuture.allOf(
        futures.toArray(new CompletableFuture<?>[0]));

System.out.println(all.isDone()); // true
```

If the application needs an empty result list, you can chain a `thenApply` returning `List.of()`; an empty collection need not be treated as an error unless **business rules** require at least one endpoint.

## 8. Errors and Aggregation Strategies: Fail Batch or Allow Partial Results?

### 8.1. When One Future Fails, `allOf` Also Fails

`allOf` completes **after all component futures complete**, but if at least one component completes exceptionally, the composite future also completes exceptionally. When calling `join()`:

```java
try {
    all.join();
} catch (CompletionException ex) {
    Throwable root = ex.getCause();
    System.err.println(root);
}
```

`join()` uses an unchecked exception; in cancellation scenarios you may encounter `CancellationException`, so real error-handling flows also need a cancellation policy. `get()` is an alternative, throwing checked `InterruptedException` and `ExecutionException`, requiring different handling.

If multiple components fail together, `allOf` **does not automatically produce a complete list of all errors**. The cause exposed on the composite future reflects only one failure; when full diagnostics are needed, inspect the outcome of **each individual future**.

Do not confuse `allOf` with a transaction system: a succeeded request is not automatically rolled back when another request fails. HTTP POST/PUT requests with side effects especially require dedicated idempotency/compensation mechanisms designed by the system.

### 8.2. Preventing Bad HTTP Statuses from Entering the Success Path

`sendAsync` completes normally with `HttpResponse<String>` even on status `404`. For "batch succeeded" to mean every API returned an acceptable status, apply the check on **each request** before `allOf`:

```java
CompletableFuture<String> profile = fetch(...);
CompletableFuture<String> orders = fetch(...);

CompletableFuture<Void> all =
        CompletableFuture.allOf(profile, orders);
```

`fetch(...)` in the earlier example checks `statusCode()` and throws if != 200. For APIs with other valid statuses (201, 204, 206, etc.), adjust the condition to match the contract. For instance, `204 No Content` typically has no body; do not apply `200 + body must be present` blindly to every HTTP endpoint.

### 8.3. Partial Results with `exceptionally`

If a screen allows some data to be missing while displaying the rest, convert errors on **each request** into a fallback value:

```java
CompletableFuture<String> profile = fetch(
        client, base, "/profile");

CompletableFuture<String> optionalOrders = fetch(
        client, base, "/missing")
        .exceptionally(error -> "ORDERS_UNAVAILABLE");

CompletableFuture<Void> all =
        CompletableFuture.allOf(profile, optionalOrders);

CompletableFuture<String> overview = all.thenApply(ignored ->
        profile.join() + " | " + optionalOrders.join());
```

When `fetch("/missing")` completes exceptionally, `exceptionally(...)` runs and yields a subsequent future that **completes normally** with `"ORDERS_UNAVAILABLE"`. Thus `allOf(profile, optionalOrders)` can succeed.

Choose the semantics explicitly:

- **All required:** let exceptions propagate; do not fabricate a dashboard pretending all data is present.
- **Some optional sources:** apply per-source fallbacks, clearly indicating `unavailable`.
- **Need to know which source failed and why:** use `handle((value, error) -> ...)` to turn each future into a result object carrying `success/error`, then aggregate them.

Do not use `allOf(...).exceptionally(error -> null)` and then immediately `join()` all component futures: swallowing the error on `allOf` does not turn failed child futures into successes; `join()` on a failed child future will still throw an exception.

### 8.4. Remaining Independent Requests Are Not Automatically Cancelled

`allOf` does not automatically stop or cancel running HTTP futures when one component throws an exception. Independent requests can continue and finish, as shown by `sibling=PROFILE` in the sample program.

If business policy dictates stopping no-longer-needed requests, the application must design appropriate cancellation/timeout logic. Note that `CompletableFuture` cancellation and actual HTTP I/O cancellation **are not a guaranteed transaction rollback**: a request may already have been received or processed by the server before cancellation.

## 9. Timeouts: Overall Batch Timeout vs Individual Request Timeout

A request can hang or respond very slowly. Without a wait limit, `allOf` may remain incomplete indefinitely.

Two timeout levels are commonly seen.

**Per-HTTP-request timeout:**

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();
```

`HttpRequest.Builder.timeout(Duration)` sets the time limit of the request per the Java API. On timeout, the `sendAsync` future completes exceptionally (e.g., `HttpTimeoutException`).

**Batch-waiting timeout:**

```java
CompletableFuture<Void> all =
        CompletableFuture.allOf(profile, orders, settings);

CompletableFuture<Void> bounded =
        all.orTimeout(15, TimeUnit.SECONDS);
```

`orTimeout` is available in Java 11. It completes the target future exceptionally with `TimeoutException` if not done by the deadline; **it does not guarantee all underlying HTTP requests are cancelled**. This is a timeout at the future/wait-policy level, distinct from the operational timeout of each request.

`orTimeout` **mutates the future it is called on** and returns it; if you want a stage with its own deadline behavior without intentionally altering the original future, consider a controlled wrapper design rather than assuming it makes a copy.

Do not pick arbitrary deadlines merely to avoid waiting: timeouts must match SLAs, payload sizes, retry behavior, and network conditions. For thousands of requests, limit concurrency (e.g., semaphore, bounded worker pool, or batching) to avoid overwhelming client or server.

## 10. Threads, Callbacks, and Why Not to Block Inside an Async Pipeline

Methods `thenApply`, `thenAccept`, and `thenRun` without the `Async` suffix may execute on the thread that completed the previous stage or a thread invoking the completion action. Therefore, **do not arbitrarily place long tasks or blocking I/O inside HTTP response callbacks**.

In the example:

```java
CompletableFuture<String> summary =
        CompletableFuture.allOf(profile, orders, settings)
                .thenApply(ignored ->
                        profile.join() + orders.join() + settings.join());
```

The `join()` calls inside the callback are appropriate because **the barrier has already completed normally** and the component futures already hold results. The callback only concatenates small data without blocking for unfinished requests.

If after receiving data you must parse huge JSON payloads, run heavy computations, or access another blocking service, consider `thenApplyAsync(..., executor)` with an `Executor` sized and bounded for the workload.

```java
// Illustrative snippet: executor is owned and managed by the application.
CompletableFuture<Result> mapped = all.thenApplyAsync(
        ignored -> transform(profile.join(), orders.join()),
        executor);
```

`Result` and `transform` here are **illustrative symbols**, not standalone compilable code. `thenApplyAsync` does not make the result more accurate; it changes where the callback runs to manage load, while choosing the executor, closing resources, and bounding the work queue remain the application's responsibility.

### In Web Frameworks or UIs

If your application API supports async, it is usually better to **return `CompletionStage`/`CompletableFuture`** instead of calling `all.join()` inside a request-handling or UI thread. `join()` makes sense only at clear synchronous boundaries (CLI commands, tests, synchronous jobs) or when futures are known to be finished.

Calling `join()` on a UI thread can freeze the interface. Calling `join()` inside a too-small thread pool that also executes the tasks being awaited can cause application-level starvation or deadlock.

## 11. `allOf`, `thenCombine`, `thenCompose`, and `anyOf`: Choosing the Right Relationship

| API | Relationship between tasks | Output | When to choose |
| --- | --- | --- | --- |
| `CompletableFuture.allOf(a,b,c)` | Needs **all** to complete; does not forward results itself | `CompletableFuture<Void>` | Grouping 3+ independent tasks or a dynamic collection |
| `a.thenCombine(b, fn)` | Two tasks can run independently; both results needed | `CompletableFuture<R>` | Directly combining the results of exactly two tasks |
| `a.thenCompose(fn)` | Task B depends on **the result of A** | `CompletableFuture<R>` | Must obtain token/id from A before building request B |
| `CompletableFuture.anyOf(a,b,...)` | Needs only **one** future to complete | `CompletableFuture<Object>` | Racing/first-completion per API semantics; requires type and exception handling |
| `a.thenApply(fn)` | Transforms the result of **one** task | `CompletableFuture<R>` | Parsing body or validating that request's response |

### Independent: Use `allOf`

Three requests fetching profile, configuration, and statistics have no data dependency on one another:

```text
profile ───┐
orders  ───┼─ allOf ── combine
settings───┘
```

### Dependent: Use `thenCompose`

Request B must know the ID returned by request A:

```java
CompletableFuture<String> result = fetchUserId(client)
        .thenCompose(id -> fetchOrdersForUser(client, id));
```

The snippet above is **method-level illustrative pseudocode**; `fetchUserId`/`fetchOrdersForUser` are application-defined methods. `thenCompose` guarantees the second request starts only after the ID is available. Trying to use `allOf` for two dependent requests means you lack the input to build request B or have to resort to unnecessary workarounds.

### Two Independent Tasks: `thenCombine` Is More Concise

```java
CompletableFuture<String> combined =
        futureA.thenCombine(futureB, (a, b) -> a + " / " + b);
```

Here results `a` and `b` pass directly into the function; no manual `join()` is required. When the number of futures is large or dynamic, `allOf` plus a `List`-collecting step is usually clearer.

### `anyOf` Does Not Mean "Just One Request Succeeds"

`anyOf` completes when **any single future completes** (normally or exceptionally). If the first future to finish fails, `anyOf` may also complete exceptionally even if the others succeed later. If business rules require the "first successful result", you must write dedicated logic to ignore failures and handle cancellation appropriately; do not confuse that with default `anyOf`.

## 12. Designing a Reliable HTTP Aggregator

A service aggregating multiple APIs needs more than `allOf`. Define contracts at every layer:

### Request

- Allowed endpoints/URIs; never build URLs from untrusted input without validation, to prevent SSRF.
- Reuse `HttpClient` rather than creating a client per request.
- Use appropriate timeouts/retries. For requests with side effects (POST/PUT), retries must account for idempotency.
- Limit concurrent requests; do not fire tens of thousands of HTTP requests at once merely because `sendAsync` is asynchronous.

### Response

- Inspect status codes and distinguish success, expected not-found, and server failure per API.
- Choose `BodyHandler<T>` according to actual data type; use `ofString(UTF_8)` only when the server actually returns UTF-8 text bodies.
- Cap body sizes, handle JSON/media types, and handle empty responses.
- Never treat returned bodies as trusted data; validate schemas and data permissions.

### Aggregation

- Decide between **all-required** and **partial success**.
- If all-required: keep error futures, let `allOf` fail, and report useful diagnostics.
- If partial success: transform each future into an outcome containing success/failure and cause, without silently treating missing data as valid.
- Preserve result order according to the request list, not completion timing, if the business contract requires order.
- With multiple errors, record each failure rather than inspecting only `allOf.join().getCause()`.
- Avoid blocking in callbacks; choose a dedicated executor for CPU-bound parsing when needed.

### Monitoring and Cancellation

- Measure per-endpoint latency, total latency, error rates, and timeouts; observability data must not expose tokens or sensitive bodies.
- Do not assume cancelling a `CompletableFuture` reverses a request already processed by the server.
- Stop/clean up application resources per lifecycle; publish the aggregated result only after determining the outcomes of all required branches.

## 13. Common Mistakes and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Requests still run sequentially | Calling `join`/`get` immediately after each `sendAsync` | Start all requests first; use `allOf` as a barrier |
| Variable `results` cannot receive `List` from `allOf` | Return type is `CompletableFuture<Void>` | After `allOf`, use `thenApply` to extract each future's result |
| Batch "succeeds" even though one API returned 500 | `sendAsync` still returns `HttpResponse` normally on HTTP error statuses | Validate status on each future via `thenApply` before `allOf` |
| `allOf.join()` throws `CompletionException` | At least one future completed exceptionally | Catch and handle cause; decide whether partial success is allowed |
| Trying to `join()` each future after swallowing `allOf` error | `allOf.exceptionally(...)` does not turn failed child futures into successes | Use `handle`/`exceptionally` on each component before `allOf` |
| Logging only one error when multiple endpoints failed | Composite future is not a list of exceptions | Collect outcomes of individual futures for full diagnostics |
| Batch waits too long | One request stalled or timeout missing | Set per-request timeouts and batch deadline per SLA |
| Batch times out but requests keep running | Stage timeout does not necessarily cancel I/O tasks | Design explicit cancellation/lifecycle handling |
| UI freezes | Calling `join()` on the UI thread | Return the future and update UI in an appropriate callback |
| Result-processing CPU slows down I/O | Heavy `thenApply` callback on stage-completing thread | Offload CPU-bound work to `thenApplyAsync` with a controlled executor |
| Merged results appear in random order | Collecting in callback completion order | Keep input-ordered list of futures and read results after barrier |
| Too many requests fired simultaneously | `allOf` does not limit concurrency | Batching, semaphore, rate limiter, bounded queue/executor |
| Calling `Stream.toList()` fails to compile on Java 11 | API added in Java 16 | Use `collect(Collectors.toList())` |
| Using `allOf` for dependent requests | Second request lacks input from first request | Use `thenCompose` |
| Thinking `anyOf` returns the first success | `anyOf` returns first completion including errors | Implement custom first-success logic per business needs |
| Calling `allOf` with null | Input array or a future element is `null` | Ensure all futures are validly created and validate inputs |

## 14. Self-Check Questions (with Answers)

**1.** Why should three `sendAsync` calls be invoked before `join`?

**Answer:** Because they are independent. Initiating all three first allows network operations to overlap; calling `join` immediately after the first request blocks initiating the remaining ones.

**2.** What type does `CompletableFuture.allOf(a, b, c)` return?

**Answer:** `CompletableFuture<Void>`. On success, its value is `null`; individual results remain in `a`, `b`, and `c`.

**3.** One future returns an `HttpResponse<String>` with status 404. Does `allOf` automatically fail?

**Answer:** No, if that component future completes normally. You must actively check the status, e.g., using `thenApply` to throw an exception on invalid statuses.

**4.** If `b` fails, does `allOf(a,b,c)` automatically cancel `a` and `c`?

**Answer:** No. `allOf` only aggregates completion; cancellation/rollback must be designed explicitly by the application.

**5.** After `allOf(a,b,c)` completes normally, does calling `a.join()` inside `thenApply` wait on the network again?

**Answer:** No waiting for an incomplete request is needed, because the barrier proves all components have completed normally. `join()` only retrieves the result.

**6.** Given a `List<CompletableFuture<String>>` of dynamic size, what do you pass to `allOf`?

**Answer:** `CompletableFuture.allOf(futures.toArray(new CompletableFuture<?>[0]))`.

**7.** When one request fails but the other requests still hold useful data, which approach should you choose?

**Answer:** Define a partial-success contract. Use `handle` or `exceptionally` **on each individual future** to convert errors into identifiable outcomes/fallbacks, then run `allOf` on the processed futures.

**8.** Does `allOf(...).orTimeout(...)` guarantee the server stopped processing the requests?

**Answer:** No. Future timeout/cancellation does not equate to revoking an HTTP operation that already reached the server. Clear cancellation/idempotency policies are required.

**9.** Two independent requests need their results merged directly with a function `f(a,b)`; which API is cleaner?

**Answer:** `thenCombine`. For more requests or dynamic collections, `allOf` paired with a result-collecting step is clearer.

**10.** Request B requires an ID returned by request A. Should B be sent concurrently with A using `allOf`?

**Answer:** No, because B depends on A. Use `thenCompose` to build and send B after A returns the ID.

**11.** Does `CompletableFuture.allOf()` with no arguments hang or complete?

**Answer:** It completes immediately and normally with the value `null`.

**12.** Does calling `allOf` on 10,000 requests guarantee the system automatically limits concurrent requests?

**Answer:** No. `allOf` is only a barrier. You need batching, a semaphore/rate limiter, or a concurrency-limiting scheduler.

## Still-Applicable Standard References

- [Oracle Java SE 11 — `CompletableFuture`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `allOf`, `join`, `get`, `exceptionally`, `handle`, `thenApply`, `thenCombine`, `thenCompose`, `orTimeout`, and definition of exceptional completion.
- [Oracle Java SE 26 — `CompletableFuture`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html): the core contracts of `allOf` continue to be maintained in current Java.
- [Oracle Java SE 11 — `HttpClient`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): `sendAsync` returns `CompletableFuture<HttpResponse<T>>`; client reuse and response handling.
- [Oracle Java SE 11 — `HttpRequest.Builder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): building requests, `timeout(Duration)`, `GET()`, and `build()`.
- [Oracle Java SE 11 — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofString(Charset)` and body-handling strategies.
- [Oracle Java SE 11 — `HttpResponse`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): `statusCode()`, `body()`, and headers.

**Remember:** For **independent** HTTP requests, launch all of them with `sendAsync` before waiting, use `CompletableFuture.allOf(...)` as a synchronization barrier, and then extract results from each future in `thenApply`/`handle` according to contract. `allOf` does not collect results automatically, does not inspect HTTP statuses automatically, does not retry/cancel automatically, and does not limit concurrency.