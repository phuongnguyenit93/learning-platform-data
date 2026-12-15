# `thenApply`, `thenAccept`, and `thenCompose` in Asynchronous HTTP (Java 11+)

## 1. Problem and Objectives

Since Java 11, the `java.net.http` module provides `HttpClient.sendAsync(...)` to send HTTP requests without blocking the caller's thread while waiting for a response:

```java
CompletableFuture<HttpResponse<String>> responseFuture =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
```

`sendAsync` returns a **`CompletableFuture<HttpResponse<String>>`**. Once the request is processed and the body completes according to the chosen `BodyHandler`, the future completes normally with `HttpResponse<String>` or completes **exceptionally** upon transport error, cancellation, timeout, or other processing failures.

In applications, we frequently need to chain subsequent steps without immediately waiting via `join()`. The three core methods are:

- **`thenApply`:** takes a result `T` and transforms it into a new value `U`. For example: `HttpResponse<String>` → `String` → `Integer`.
- **`thenAccept`:** takes a value `T` to consume (print/log/invoke handler) and **returns no value**; the new stage has type `Void`.
- **`thenCompose`:** takes `T`, creates **another `CompletionStage<U>`**, and then **flattens** the result into a single stage. For example: extract an ID from response A and then send request B using that ID.

These three methods of `CompletableFuture` existed before Java 11, while the standard HTTP Client arrived in **Java 11 (JEP 321)**. Both `sendAsync` and these three methods **are actively supported APIs in modern JDKs**, not legacy approaches.

## 2. Comparing Data Types and Semantics

| Method | Callback input | Callback return | Type from `CompletableFuture<T>` | Best suited for |
| --- | --- | --- | --- | --- |
| `thenApply(fn)` | `T` | `U` | `CompletableFuture<U>` | Parsing/transforming data |
| `thenAccept(action)` | `T` | `void` | `CompletableFuture<Void>` | Consuming/logging/saving results |
| `thenCompose(fn)` | `T` | `CompletionStage<U>` | `CompletableFuture<U>` | Running a new task dependent on the previous task |
| `thenRun(action)` (contrast) | Receives no `T` value | `void` | `CompletableFuture<Void>` | Running a next step on success without needing prior data |

Conceptual signatures from the `CompletionStage<T>` interface:

```java
<U> CompletionStage<U> thenApply(
        Function<? super T, ? extends U> fn);

CompletionStage<Void> thenAccept(
        Consumer<? super T> action);

<U> CompletionStage<U> thenCompose(
        Function<? super T, ? extends CompletionStage<U>> fn);
```

On an object declared as `CompletableFuture<T>`, the corresponding methods return `CompletableFuture<U>` or `CompletableFuture<Void>`. If you only hold an interface reference of type `CompletionStage<T>`, the compile-time return type is `CompletionStage<...>`.

Three functional interfaces are used:

- `Function<T,U>`: computes a result from the input, **returning `U`**.
- `Consumer<T>`: receives and uses the value, **returning no result**.
- `Function<T,CompletionStage<U>>`: initiates **a subsequent asynchronous task**; the new task's completion must be chained.

Do not equate "callback has been registered" with "callback has finished running": each continuation produces a new **stage** with its own completion state.

## 3. `thenApply` — Converting a Response into Application Data

Suppose an endpoint returns HTTP 200 and body `"7"`. We need an `Integer 7`:

```java
CompletableFuture<Integer> idFuture =
        client.sendAsync(idRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
              .thenApply(response ->
                      Integer.parseInt(response.body().trim()));
```

This is an **illustrative** snippet requiring `client`, `idRequest`, and imports. A complete example is in section 7.

Type progression:

```text
sendAsync:  CompletableFuture<HttpResponse<String>>
thenApply:  CompletableFuture<Integer>
join():     Integer 7 (if completed normally)
```

`thenApply` uses a `Function` callback. When the upstream stage succeeds with an `HttpResponse<String>`, the callback extracts the text and parses it into a number. The `Integer` result is used to complete the new stage.

Points to remember:

1. `thenApply` **runs only if the source stage completes normally**. Errors from the previous stage propagate to dependent stages rather than turning into a normal value automatically.
2. If code inside the callback throws an exception, such as `Integer.parseInt("oops")`, **the new stage completes exceptionally**.
3. `thenApply` does not automatically run on a new thread; the callback may run on the thread that completes the previous stage or the caller thread if the stage is already complete. Discussed in section 8.
4. `thenApply(HttpResponse::body)` gives the final stage the **body** type, no longer retaining status and headers like `HttpResponse`. If you need to validate status, do so before discarding metadata.
5. `BodyHandlers.ofString(UTF_8)` only converts bytes into a `String`. Nor does `thenApply` automatically parse JSON or validate data: such logic must be provided by the application or a dedicated library.

### Checking Status Before Parsing

```java
CompletableFuture<Integer> idFuture = client
        .sendAsync(idRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
        .thenApply(response -> {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Unexpected HTTP status: " + response.statusCode());
            }
            return Integer.parseInt(response.body().trim());
        });
```

This snippet illustrates actively converting a response that violates the contract into a Java error. **HTTP 404/503 alone does not force `sendAsync` to complete exceptionally**, because a valid HTTP response was still received.

## 4. `thenAccept` — Working with the Result Without Retaining a Return Value

Once you have the ID:

```java
CompletableFuture<Void> done =
        idFuture.thenAccept(id -> System.out.println("ID: " + id));
```

- The callback is a `Consumer<Integer>`, **producing no new `Integer`**.
- The dependent stage has type `CompletableFuture<Void>`. If it completes normally, `done.join()` returns `null`; that **does not mean the task failed**.
- The `done` stage represents that the consuming action has completed, so you can use `join()` or another continuation to know the work has finished.
- If the action throws an exception, `done` completes exceptionally.

**Common pitfall:** Do not use `thenAccept` to compute a result needed by a subsequent step. Example:

```java
CompletableFuture<String> raw = CompletableFuture.completedFuture("  Java  ");

CompletableFuture<String> cleaned = raw.thenApply(String::trim);
CompletableFuture<Void> printed = cleaned.thenAccept(System.out::println);
```

`cleaned` holds the value `"Java"`; `printed` only represents the event that printing finished and no longer carries the string. If you need the string in a later branch, keep `cleaned` (or use another `thenApply`).

**Controlled side effects:** `thenAccept` is suitable for logging/notifying or saving data when required by contract, but calling blocking database/HTTP/file I/O directly inside a non-async callback may tie up the I/O completion thread. For slow operations, use `thenAcceptAsync(..., executor)` or an asynchronous task with a clear lifecycle/limits.

`thenAccept` runs only when the upstream stage completes successfully. When you want to observe both errors and success, `whenComplete` or `handle` is more appropriate.

## 5. `thenCompose` — Chaining Request B After Response A

Suppose an API has two steps:

1. `GET /id` returns body `"7"`.
2. Only after learning ID `7` can you issue `GET /users/7` to fetch the name `"Lan"`.

Using `thenCompose`:

```java
CompletableFuture<String> userName =
        client.sendAsync(idRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
              .thenApply(response ->
                      Integer.parseInt(response.body().trim()))
              .thenCompose(id -> {
                  HttpRequest detail = HttpRequest.newBuilder(
                          URI.create(base + "/users/" + id))
                          .GET().build();
                  return client.sendAsync(
                          detail,
                          HttpResponse.BodyHandlers.ofString(
                                  StandardCharsets.UTF_8));
              })
              .thenApply(response -> response.body().trim());
```

This is **illustrative code**: it requires `idRequest`, `client`, `base`, imports, and real endpoints. A complete example running on loopback is in section 7.

Data flow:

```text
GET /id
  -> CompletableFuture<HttpResponse<String>>
  -> thenApply: String "7" to Integer 7
  -> CompletableFuture<Integer>
  -> thenCompose: uses 7 to initiate GET /users/7
  -> CompletableFuture<HttpResponse<String>>
  -> thenApply: extracts name "Lan"
  -> CompletableFuture<String>
```

**`thenCompose` itself does not make network calls**: the callback in the example invokes `client.sendAsync(...)` to start the next request. `thenCompose` ensures the resulting stage reflects the completion of the stage returned by the callback. The callback **does not block** waiting for request B; it creates future B and returns immediately.

### 5.1. Avoiding Nested Futures

Wrong when the goal is to await the final result of request B:

```java
CompletableFuture<CompletableFuture<HttpResponse<String>>> nested =
        idFuture.thenApply(id ->
                client.sendAsync(
                        HttpRequest.newBuilder(
                                URI.create(base + "/users/" + id))
                                .GET().build(),
                        HttpResponse.BodyHandlers.ofString(
                                StandardCharsets.UTF_8)));
```

`thenApply` receives a `Function<Integer, CompletableFuture<HttpResponse<String>>>`, so the result is **`CompletableFuture<CompletableFuture<HttpResponse<String>>>`**. The outer future completes as soon as **future B is created**, without waiting for B's response. `nested.join()` returns **a future**, not the HTTP response.

Right:

```java
CompletableFuture<HttpResponse<String>> flat =
        idFuture.thenCompose(id ->
                client.sendAsync(
                        HttpRequest.newBuilder(
                                URI.create(base + "/users/" + id))
                                .GET().build(),
                        HttpResponse.BodyHandlers.ofString(
                                StandardCharsets.UTF_8)));
```

Now `flat` is a single future representing the final result of request B. `thenCompose` plays a role analogous to `flatMap` on Stream/Optional, while `thenApply` is analogous to `map`.

### 5.2. What If the Prior Stage Fails?

If `idFuture` completes exceptionally, the lambda inside `thenCompose` **is not executed**, meaning request B **is not initiated by that lambda**. Downstream stages also complete exceptionally per `CompletionStage` rules. If you want a fallback ID and then try the next step, you must intentionally handle errors (`exceptionally` or `handle`) **before** the `thenCompose` step, and only do so when business logic permits.

`thenCompose` also does not guarantee request B succeeds: if response B fails due to network, timeout, or an exception thrown in stage B's callback, the flattened stage reflects that failure. Therefore, place appropriate error handling **at the end of the pipeline** or at boundaries with distinct semantics.

## 6. If Two Requests Are Independent: `thenCombine` Instead of `thenCompose`

`thenCompose` is for **dependent relationships**: needing A's result to build request B. If A and B are independent, both can be started without waiting for each other:

```java
CompletableFuture<String> a = client
        .sendAsync(requestA, HttpResponse.BodyHandlers.ofString())
        .thenApply(HttpResponse::body);

CompletableFuture<String> b = client
        .sendAsync(requestB, HttpResponse.BodyHandlers.ofString())
        .thenApply(HttpResponse::body);

CompletableFuture<String> merged =
        a.thenCombine(b, (left, right) -> left + " | " + right);
```

This is an **illustrative** snippet requiring `client`, `requestA`, and `requestB`. The two `sendAsync` calls are issued independently and may run concurrently. `thenCombine` combines them once both complete normally; `CompletableFuture.allOf(...)` can be used to wait on many stages, though it **does not automatically collect a typed list of results**.

Quick selection table:

| Goal | API |
| --- | --- |
| `HttpResponse<String> → String` | `thenApply(HttpResponse::body)` |
| `String → Integer` | `thenApply(Integer::parseInt)` |
| `Integer → log` | `thenAccept(System.out::println)` |
| `ID → start another GET based on the ID` | `thenCompose(id -> sendAsync(...))` |
| Two independent GETs then merge bodies | `thenCombine(...)` |
| Step that needs no value from the prior stage | `thenRun(...)` |

## 7. Complete Java 11 Example: Three Methods, HTTP Errors, and Parse Errors

This program uses a small HTTP server from the `jdk.httpserver` module to return results **on 127.0.0.1 with an ephemeral port**. No Internet access or external API calls are needed.

Endpoints:

- `/id` → HTTP 200, body `"7"`.
- `/users/7` → HTTP 200, body `"Lan"`.
- `/error` → HTTP 503, body `"unavailable"`.
- `/bad` → HTTP 200, body `"oops"`.

Create the file **`AsyncStagesDemo.java`**:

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

public class AsyncStagesDemo {
    static void respond(HttpExchange exchange, int status, String message)
            throws IOException {
        byte[] data = message.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders()
                .set("Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(status, data.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(data);
        } finally {
            exchange.close();
        }
    }

    static HttpRequest request(String url) {
        return HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(5)).GET().build();
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/id", ex -> respond(ex, 200, "7"));
        server.createContext("/users/7", ex -> respond(ex, 200, "Lan"));
        server.createContext("/error", ex -> respond(ex, 503, "unavailable"));
        server.createContext("/bad", ex -> respond(ex, 200, "oops"));
        server.start();
        try {
            String base = "http://127.0.0.1:" + server.getAddress().getPort();
            HttpClient client = HttpClient.newHttpClient();

            CompletableFuture<Integer> idFuture =
                    client.sendAsync(request(base + "/id"),
                            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
                            .thenApply(response ->
                                    Integer.parseInt(response.body().trim()));
            System.out.println("thenApply id: " + idFuture.join());

            CompletableFuture<Void> accepted = idFuture.thenAccept(
                    id -> System.out.println("thenAccept consumed: " + id));
            System.out.println("thenAccept result null: " + (accepted.join() == null));

            CompletableFuture<String> nameFuture =
                    client.sendAsync(request(base + "/id"),
                                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
                            .thenApply(response ->
                                    Integer.parseInt(response.body().trim()))
                            .thenCompose(id ->
                                    client.sendAsync(request(base + "/users/" + id),
                                            HttpResponse.BodyHandlers.ofString(
                                                    StandardCharsets.UTF_8)))
                            .thenApply(response -> response.body().trim());
            System.out.println("thenCompose name: " + nameFuture.join());

            CompletableFuture<Integer> errorStatus =
                    client.sendAsync(request(base + "/error"),
                                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
                            .thenApply(HttpResponse::statusCode);
            System.out.println("HTTP status without guard: " + errorStatus.join());

            CompletableFuture<String> guarded =
                    client.sendAsync(request(base + "/error"),
                                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
                            .thenApply(response -> {
                                if (response.statusCode() >= 400) {
                                    throw new IllegalStateException(
                                            "HTTP " + response.statusCode());
                                }
                                return response.body();
                            })
                            .exceptionally(error -> "fallback");
            System.out.println("guarded HTTP status: " + guarded.join());

            CompletableFuture<Integer> parseBad =
                    client.sendAsync(request(base + "/bad"),
                                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
                            .thenApply(response ->
                                    Integer.parseInt(response.body().trim()));
            try {
                parseBad.join();
            } catch (CompletionException error) {
                Throwable cause = error;
                while (cause.getCause() != null) cause = cause.getCause();
                System.out.println("parse failure: " + cause.getClass().getSimpleName());
            }
        } finally {
            server.stop(0);
        }
    }
}
```

**Run with JDK 11 or later.** `jdk.httpserver` is used for the test server; `HttpClient` belongs to the standard `java.net.http` module:

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 AsyncStagesDemo.java
java --add-modules jdk.httpserver AsyncStagesDemo
```

**Exact tested output:**

```text
thenApply id: 7
thenAccept consumed: 7
thenAccept result null: true
thenCompose name: Lan
HTTP status without guard: 503
guarded HTTP status: fallback
parse failure: NumberFormatException
```

**Analysis:**

1. `idFuture` uses `thenApply` to convert body `"7"` into `Integer 7`.
2. `accepted` uses `thenAccept` to print `7`; `join() == null` reflects normal completion of `CompletableFuture<Void>`.
3. `nameFuture` uses `thenCompose` to wait for the first response containing the ID and then build request `/users/7`, returning the final `String` `"Lan"`.
4. The request to `/error` still returns an `HttpResponse` with `statusCode() == 503`; Java does not automatically throw an error merely because the HTTP status is 503.
5. `guarded` explicitly throws `IllegalStateException` when encountering status >= 400, after which `exceptionally` supplies the fallback value `"fallback"`.
6. `parseBad` encounters `NumberFormatException` inside `thenApply`; `join()` throws `CompletionException`, and the example walks `getCause()` to print the root cause.
7. The `join()` calls are used **in the test program** so that stdout lines appear in a deterministic order; in practice, avoid calling `join()` immediately after every `sendAsync` if you want to preserve asynchronous benefits.

The `jdk.httpserver` module is only a local endpoint simulation tool and is not required for production systems using `HttpClient`. The server is stopped inside `finally`.

## 8. Threads, `Async`, and Executors

The `thenApply`, `thenAccept`, and `thenCompose` methods without the `Async` suffix **do not guarantee the callback runs on a new thread**. Under the `CompletableFuture` contract, a continuation may run on **the thread that completed the source stage**, or another thread performing a completion operation, including the caller when registering a continuation on an already completed stage.

Variants:

- `thenApplyAsync(fn)`, `thenAcceptAsync(action)`, `thenComposeAsync(fn)`: schedule the action via `CompletableFuture`'s default executor mechanism.
- `thenApplyAsync(fn, executor)` and corresponding overloads: **explicitly choose an executor**, typically suitable for CPU-intensive parsing or isolating other work.
- Per the Java 11 Javadoc, `CompletableFuture` normally uses `ForkJoinPool.commonPool()` for async methods without an explicit executor, subject to certain parallelism or subclass exceptions. **Do not assume this is `HttpClient`'s executor**, and do not assume all callbacks run on a specific thread.

Illustrative snippet:

```java
ExecutorService parsingPool = Executors.newFixedThreadPool(2);
try {
    CompletableFuture<Integer> parsed = client
            .sendAsync(request, HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8))
            .thenApplyAsync(
                    response -> Integer.parseInt(response.body().trim()),
                    parsingPool);

    Integer value = parsed.join();
} finally {
    parsingPool.shutdown();
}
```

This snippet requires imports for `ExecutorService`, `Executors`, `CompletableFuture`, `HttpResponse`, `StandardCharsets`, and variables `client`/`request`; **it does not run standalone**. In real applications, manage a shared executor according to the system lifecycle instead of creating a pool per HTTP call.

**Not every callback needs `Async`.** If you only call `HttpResponse::body` or check a simple field, `thenApply` is usually enough. If a callback must wait on a database or blocking I/O, do not block the HTTP completion thread for long; use an asynchronous task or an appropriate executor.

Asynchronous also **does not mean always running in parallel**: with `thenCompose`, request B **depends** on A and is created only when A produces a result. Only independent requests can run concurrently if both are started early.

## 9. Error Handling and Completion Conditions

### 9.1. Distinguishing HTTP Status from `CompletableFuture` Errors

| Category | Example | Typical outcome |
| --- | --- | --- |
| Business-error HTTP status | `404`, `503` | Can still yield a valid `HttpResponse`; future completes normally |
| Network/timing errors | DNS, connection, TLS, timeout | `sendAsync` may complete exceptionally |
| Mapper/action errors | `Integer.parseInt("oops")` | `thenApply` stage and downstream success-only continuations fail |
| Cancellation | `cancel(...)` | Future may complete with `CancellationException`; not a server rollback |

`thenApply`, `thenAccept`, and `thenCompose` **run their callbacks only when upstream completes normally**. If a step fails and is not recovered, downstream success-only stages do not run their callbacks.

### 9.2. `exceptionally`, `handle`, and `whenComplete`

```java
CompletableFuture<String> output = client
        .sendAsync(request, HttpResponse.BodyHandlers.ofString())
        .thenApply(response -> {
            if (response.statusCode() >= 400) {
                throw new IllegalStateException("HTTP " + response.statusCode());
            }
            return response.body();
        })
        .exceptionally(error -> "fallback");
```

Here `exceptionally` **runs only on error** and provides a replacement `String` result. If the response succeeds, the stage retains the original body.

Differences:

- **`exceptionally(Function<Throwable,T>)`:** returns a fallback of the **same type `T`** on error.
- **`handle(BiFunction<T,Throwable,U>)`:** runs on **success or error**, returning a result of type `U` depending on logic.
- **`whenComplete(BiConsumer<T,Throwable>)`:** used to observe/log both states; essentially **preserves the original result/error** when the callback does not throw, and is not the primary way to change the value.

For a future of type `CompletableFuture<Integer>`, the `exceptionally` callback must return an `Integer`; it cannot return a `String` unless the pipeline type was changed earlier. **Where the recovery step is placed determines the return type allowed.**

### 9.3. `join()`, `get()`, Timeouts, and Cancellation

- `join()` **may block** if the stage is not done; on failure it typically throws `CompletionException` (unchecked) with a cause; on cancellation it can throw `CancellationException`.
- `get()` also blocks, but throws `ExecutionException` (checked) or `InterruptedException`; `get(timeout, unit)` can also throw `TimeoutException`.
- `HttpRequest.Builder.timeout(Duration)` configures the **HTTP request** timeout. `CompletableFuture.orTimeout(...)` or `get(timeout, unit)` are different mechanisms for managing **future/wait** time limits; do not equate their semantics.
- Cancelling a future/HTTP request does not guarantee the server has not received the request. Never treat `cancel()` as rolling back a remote write operation; for retries, apply an appropriate idempotency policy.
- In asynchronous applications, prefer chaining stages; use `join()` at suitable boundaries such as entry points, tests, or when forced to synchronize, **never blocking inside completion callbacks or UI threads**.

## 10. Common Pitfalls

| Pitfall/misconception | Cause | How to handle |
| --- | --- | --- |
| Thinking `thenApply` runs on a new thread | Non-async continuations may run on the completing/calling thread | Do not assume threads; use `thenApplyAsync(..., executor)` when needed |
| Using `thenAccept` to produce a value for the next step | `Consumer` returns `void`; new stage is `Void` | Use `thenApply`, keep the `T` result stage |
| Using `thenApply(id -> sendAsync(...))` | Produces `CompletableFuture<CompletableFuture<...>>` | Use `thenCompose` to flatten |
| Using `thenCompose` with a callback returning a plain value | Must return a `CompletionStage<U>` | Use `thenApply` |
| Thinking HTTP 503 always fails `sendAsync` | HTTP status differs from transport errors | Check `response.statusCode()` and decide explicitly |
| Thinking `thenAccept` runs even when upstream fails | Success-only callbacks are skipped | Use `whenComplete`/`handle` or recovery |
| Calling `join()` right after each `sendAsync` | Waiting synchronously on each task | Start futures early, chain continuations, join only when needed |
| Mistaking `thenApplyAsync` as always using HttpClient's executor | Default executor belongs to `CompletableFuture` | Pass an explicit `Executor` when it matters |
| Chaining two independent requests with `thenCompose` | Creates unnecessary dependency | Use `thenCombine`/`allOf` |
| Mapper throws `NumberFormatException` | Malformed body | Validate status/content before parsing, handle exceptions |
| `exceptionally` returns wrong type | Fallback must match current stage's `T` | Place recovery after the appropriate type transformation |
| Treating `cancel()` as undoing the request | Cancellation is best-effort | Design retry/idempotency per contract |
| Callback mutates shared state without synchronization | Multiple threads can run continuations | Use immutable values, synchronization, or thread-safe structures |

## 11. Best Practices for Java 11+

1. **Separate responsibilities clearly:** `sendAsync` for I/O; `thenApply` for parse/map; `thenCompose` for dependent HTTP calls; `thenAccept` for final side effects.
2. **Check status before parsing** as success. Do not parse a 503 HTML error page as a JSON DTO.
3. **Specify charset explicitly**, e.g., UTF-8. `String.length()` is the number of UTF-16 code units, not the byte count.
4. **Bound large payloads:** `BodyHandlers.ofString()` buffers the entire text in memory; use appropriate handlers and manage resources with streaming.
5. **Avoid blocking completion threads** with heavy I/O. For CPU-intensive parsing, choose an appropriate executor/async stage.
6. **Do not force independent requests into a sequential chain.** Start them together, merge results afterward.
7. **Handle errors thoroughly:** distinguish HTTP status, timeout/IOException, and parse exceptions; use `exceptionally`, `handle`, and `whenComplete` for their intended roles.
8. **Reuse `HttpClient`** appropriately instead of creating a new client for every loop iteration.
9. **Do not log secrets:** never print tokens, cookies, auth headers, or personal data in bodies.
10. **Bound durations and be careful with cancel/retry:** cancellation does not guarantee the server stops processing.
11. **Do not share unsynchronized mutable state** across callbacks.
12. **Keep using current APIs:** `CompletableFuture`/`CompletionStage` and `HttpClient.sendAsync` remain supported, and the `--release 11` example has been verified.

## 12. Self-Check

**Q1:** What type does `sendAsync(...).thenApply(HttpResponse::body)` return when using `BodyHandlers.ofString(UTF_8)`?  
**Answer:** `CompletableFuture<String>`, not `CompletableFuture<HttpResponse<String>>`.

**Q2:** What type does `thenAccept(System.out::println)` return?  
**Answer:** `CompletableFuture<Void>`. On success, `join()` returns `null`.

**Q3:** Why can `thenApply(id -> client.sendAsync(...))` cause issues?  
**Answer:** It creates nested futures; `thenCompose` creates a flat stage to observe request B's result.

**Q4:** If the server returns 503, must `sendAsync` fail?  
**Answer:** No. A valid `HttpResponse` can still be received; HTTP error policy is decided by the application.

**Q5:** Should two unrelated requests use `thenCompose`?  
**Answer:** Not needed. Start them independently and use `thenCombine` or `allOf`.

**Q6:** Does `thenApply` run on the main thread or the completion thread?  
**Answer:** No fixed thread is guaranteed; it may run on the completing thread or the caller thread. Use `Async` variants and an executor when control is needed.

**Q7:** If the parsing mapper throws an exception, will a downstream `thenAccept` execute?  
**Answer:** No, unless a recovery step restores the pipeline to a normal completion state.

## 13. Summary

- `thenApply(Function<T,U>)` **transforms a value `T` into `U`**; use it when parsing/extracting data from `HttpResponse`.
- `thenAccept(Consumer<T>)` **uses `T` without producing a new result**; returns `CompletableFuture<Void>`.
- `thenCompose(Function<T,CompletionStage<U>>)` **chains a dependent stage** and avoids `CompletableFuture<CompletableFuture<U>>`.
- `sendAsync` does not block the caller to wait for HTTP, but non-async callbacks are not guaranteed to run on a separate thread. Use `thenApplyAsync(..., executor)` and corresponding overloads when executor control is needed.
- HTTP 4xx/5xx statuses are not automatically exceptional completions. Separate network, status, and parse errors; place recovery appropriately.
- `join()` can block; use it only at appropriate boundaries. For independent requests, use `thenCombine` instead of chaining `thenCompose`.

**Still-applicable official documentation:** [Oracle Java 11 — HttpClient.sendAsync](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html); [Oracle Java 11 — CompletionStage](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletionStage.html); [Oracle Java 11 — CompletableFuture](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html); [Oracle Java 26 — CompletableFuture](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html); [JEP 321 — HTTP Client Standard](https://openjdk.org/jeps/321).