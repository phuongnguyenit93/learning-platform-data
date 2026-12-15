# `BodySubscribers.mapping` and Transforming HTTP Response Results (Java 11+)

## 1. Lesson objectives

In Java 11's standard HTTP Client (`java.net.http`), the client receives response data as bytes. `HttpResponse.BodySubscriber<T>` is responsible for receiving the response byte stream and providing a result of type `T`, such as `String`, `byte[]`, `InputStream`, or an application-defined object.

Since **Java 11**, the method:

```java
static <T, U> HttpResponse.BodySubscriber<U> mapping(
        HttpResponse.BodySubscriber<T> upstream,
        Function<? super T, ? extends U> mapper)
```

allows **transforming the body result** produced by another `BodySubscriber<T>` into a value of type `U`. For example: receiving text response `"10,20,30"` as a `String` and converting it into integer `60`; or receiving `"red,green,blue"` and returning `List<String>` instead of the raw string.

Three types must be distinguished:

- **`BodyHandler<T>`:** decides which `BodySubscriber<T>` to create after receiving response metadata (status code and headers). It is the argument passed to `HttpClient.send(...)` or `sendAsync(...)`.
- **`BodySubscriber<T>`:** receives body bytes and produces a result of type `T` via reactive streams (`Flow.Subscriber`, `getBody()` returning `CompletionStage<T>`).
- **`BodySubscribers.mapping(upstream, mapper)`:** **wraps** an existing subscriber and applies a transformation function to the body value it produces, so the final result has type `U`.

This API **still applies on modern JDKs** and is not a legacy approach. The exercises focus on Java 11 and important considerations that remain relevant today, especially performance, error handling, and `InputStream` resource management.

## 2. How it works and generic signature

Consider the expression:

```java
HttpResponse.BodySubscriber<Integer> subscriber =
        HttpResponse.BodySubscribers.mapping(
                HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8),
                String::length);
```

Explanation:

1. `BodySubscribers.ofString(UTF_8)` creates a `BodySubscriber<String>`, accumulates response bytes, and decodes them as UTF-8 text.
2. `String::length` is a `Function<String, Integer>`: takes a string, returns its `int` length boxed as `Integer`.
3. `mapping(...)` creates a new **`BodySubscriber<Integer>`**. Thanks to generics, the final body type can differ from the underlying subscriber's type.
4. `mapping` does not perform the HTTP request itself and does not modify bytes on the network. It transforms **the value of `HttpResponse.body()`** received by the program.

Data flow illustration:

```text
HTTP response body (bytes)
          |
          v
upstream BodySubscriber<String>
          |
          | ofString(UTF_8): decode all bytes into String
          v
      "10,20,30"       (type T = String)
          |
          | mapper: s -> parse/sum
          v
           60          (type U = Integer)
          |
          v
HttpResponse<Integer>.body()
```

**Important:** `mapping` transforms the **body result object**, not a function automatically processing each `ByteBuffer` chunk inside `onNext` callbacks. When the upstream is `ofString(UTF_8)`, the full text is collected into a `String` before mapping can run. With another upstream such as `ofInputStream()`, the body object can become ready earlier than when all bytes arrive, because `InputStream` is a stream-reading object.

### 2.1. Meaning of `<T, U>`

| Symbol | Meaning | Example |
| --- | --- | --- |
| `T` | Body type of the upstream subscriber | `String` |
| `U` | Desired body type after transformation | `List<String>`, `Integer`, `MyDto` |
| `upstream` | Subscriber that knows how to receive body bytes and produce `T` | `BodySubscribers.ofString(UTF_8)` |
| `mapper` | Function converting `T` into `U` | `String::length`, `csv -> parse(csv)` |
| `mapping(...)` | Wrapper subscriber preserving byte receipt while changing result value | `BodySubscriber<List<String>>` |

Types `T` and `U` may be the same. For example, `String::trim` turns a `String` into a `String` with leading/trailing whitespace removed. However, `mapping`'s strength lies in producing **a new strongly typed result**, reducing manual string post-processing after each send.

## 3. Integrating with `HttpClient.send` and `BodyHandler`

`HttpClient` expects a `BodyHandler<U>`, not a `BodySubscriber<U>` directly as the second parameter of `send`. Thus, common usage constructs the subscriber **inside a handler lambda**:

```java
HttpResponse<List<String>> response = client.send(request, info ->
        HttpResponse.BodySubscribers.mapping(
                HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8),
                text -> Arrays.stream(text.split(","))
                        .map(String::trim)
                        .collect(Collectors.toList())));

List<String> values = response.body();
```

**Non-standalone illustrative code:** requires declaring `client`, `request`, importing `HttpResponse`, `StandardCharsets`, `Arrays`, `Collectors`, `List`, and handling `IOException`/`InterruptedException`. A complete, offline-runnable program appears in section 6.

Interpretation:

- `info` is `HttpResponse.ResponseInfo`, providing status code, headers, and HTTP version. If metadata is unused, you may name it `ignored` for clarity.
- `BodySubscribers.mapping(...)` returns `BodySubscriber<List<String>>`, matching the type required by `BodyHandler<List<String>>`.
- After `client.send(...)` succeeds, `response.body()` is `List<String>`, **not `String`**.

If you need to reuse the logic, store the handler in a variable:

```java
HttpResponse.BodyHandler<Integer> lengthHandler = info ->
        HttpResponse.BodySubscribers.mapping(
                HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8),
                String::length);

// Can be used with send or sendAsync.
```

Each time `HttpClient` handles a response, the handler is invoked to create a subscriber for that response. Never store a stateful body-receiving subscriber instance and reuse it across multiple responses; create a fresh subscriber each time.

## 4. Suitable kinds of result transformations

### 4.1. String → simple object

For example, a response body containing a plain-text integer:

```java
HttpResponse.BodyHandler<Integer> numberHandler = info ->
        HttpResponse.BodySubscribers.mapping(
                HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8),
                text -> Integer.parseInt(text.trim()));
```

If the body is `" 42 "`, `response.body()` is integer `42`. If the body is not a valid integer, `Integer.parseInt` throws `NumberFormatException`, causing mapping to fail; see section 8.

### 4.2. String → list of elements

```java
HttpResponse.BodyHandler<List<String>> csvHandler = info ->
        HttpResponse.BodySubscribers.mapping(
                HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8),
                text -> Arrays.stream(text.split(","))
                        .map(String::trim)
                        .filter(s -> !s.isEmpty())
                        .collect(Collectors.toList()));
```

This is only an example for **comma-separated lists without escaping or quoting**. It is **not an RFC 4180 CSV parser**: fields containing commas inside quotes, newlines, or complex escapes must be handled by a reliable CSV parser/library. Similarly, if the response is real JSON, use a JSON library (such as Jackson or JSON-B depending on your stack) to parse it rather than `split(",")` or ad-hoc substrings.

### 4.3. Byte array → custom result

```java
HttpResponse.BodyHandler<Integer> byteCount = info ->
        HttpResponse.BodySubscribers.mapping(
                HttpResponse.BodySubscribers.ofByteArray(),
                bytes -> bytes.length);
```

The `Integer` result is the number of **body bytes** received by the subscriber. This can work for small payloads; however, `ofByteArray()` still buffers all data in memory. For large bodies, prefer bounded streaming rather than accumulating huge arrays just to compute a size.

### 4.4. String → DTO

Architecturally, a handler converting JSON text into a DTO can look like:

```java
// ILLUSTRATIVE CODE: assumes class Product is defined
// and a real JSON mapper exists in the application.
HttpResponse.BodyHandler<Product> productHandler = info ->
        HttpResponse.BodySubscribers.mapping(
                HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8),
                json -> jsonMapper.readValue(json, Product.class));
```

This code **is not standalone** without `Product`, `jsonMapper`, and the corresponding library; if `readValue` throws a checked exception, the lambda must wrap or handle it appropriately. Java 11 **does not include a general-purpose JSON object mapper in `java.net.http`**. The complete runnable example below uses simple text formats to avoid adding dependencies.

## 5. Mapping and HTTP metadata are two independent layers

`BodySubscribers.mapping` only transforms the **body value**; it does not alter `statusCode()`, response headers, URI, or HTTP version. A response carrying an HTTP error code such as **503** can still have its body collected and mapped into a `String`, `Integer`, or another object.

Example selecting how to handle based on status:

```java
HttpResponse.BodyHandler<String> checkedHandler = info -> {
    if (info.statusCode() / 100 != 2) {
        return HttpResponse.BodySubscribers.mapping(
                HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8),
                errorBody -> "HTTP " + info.statusCode() + ": " + errorBody);
    }
    return HttpResponse.BodySubscribers.mapping(
            HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8),
            String::trim);
};
```

This is illustrative code for **selecting a subscriber by status**; it does not automatically turn HTTP errors into Java exceptions. Depending on the application, you can return a unified result type (such as `ApiResult<T>`) or have the response-handling layer check `statusCode()` and decide whether to throw. Do not assume `client.send(...)` throws an exception on 4xx/5xx: error HTTP statuses are normally still **valid HTTP responses**.

If a parser only understands success bodies, check `ResponseInfo.statusCode()` or separate the error-handling path explicitly. Do not try to parse a 500 HTML error page as JSON just because a normal request expects JSON.

## 6. Complete Java 11 program: local HTTP + multi-type mapping

The example uses a small HTTP server **on loopback address 127.0.0.1**, so **it needs no Internet or external APIs**. This is an end-to-end demonstration: `HttpClient` sends real HTTP requests to a server running in the same process, `BodyHandler` constructs mapping subscribers, and `HttpResponse.body()` carries the converted types.

To spin up the test server, the example uses the **`jdk.httpserver`** module present in standard JDK 11 distributions. This is a JDK module, not a requirement to use this server in production applications. If running on a custom runtime image without `jdk.httpserver`, add the module or choose another test server.

Create the file **`BodyMappingDemo.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.UncheckedIOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpResponse.BodyHandler;
import java.net.http.HttpResponse.BodySubscribers;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CompletionException;
import java.util.function.Supplier;
import java.util.stream.Collectors;

public class BodyMappingDemo {
    static void respond(HttpExchange exchange, int status, String text)
            throws IOException {
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders()
                .set("Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(status, data.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(data);
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/colors",
                ex -> respond(ex, 200, " red, green , blue "));
        server.createContext("/numbers",
                ex -> respond(ex, 200, "10,20,30"));
        server.createContext("/error",
                ex -> respond(ex, 503, "temporarily unavailable"));
        server.createContext("/bad",
                ex -> respond(ex, 200, "not-an-integer"));
        server.start();

        try {
            String root = "http://127.0.0.1:" + server.getAddress().getPort();
            HttpClient client = HttpClient.newHttpClient();
            HttpRequest colors = HttpRequest.newBuilder(
                    URI.create(root + "/colors")).GET().build();

            BodyHandler<List<String>> splitAndTrim = responseInfo ->
                    BodySubscribers.mapping(
                            BodySubscribers.ofString(StandardCharsets.UTF_8),
                            csv -> Arrays.stream(csv.split(","))
                                    .map(String::trim)
                                    .filter(s -> !s.isEmpty())
                                    .collect(Collectors.toList()));

            HttpResponse<List<String>> first = client.send(colors, splitAndTrim);
            System.out.println("colors status: " + first.statusCode());
            System.out.println("colors body: " + first.body());

            HttpRequest numbers = HttpRequest.newBuilder(
                    URI.create(root + "/numbers")).build();
            HttpResponse<Integer> sum = client.send(numbers, responseInfo ->
                    BodySubscribers.mapping(
                            BodySubscribers.ofString(StandardCharsets.UTF_8),
                            csv -> Arrays.stream(csv.split(","))
                                    .map(String::trim)
                                    .mapToInt(Integer::parseInt)
                                    .sum()));
            System.out.println("sum body: " + sum.body());

            HttpResponse<Integer> async = client.sendAsync(numbers, responseInfo ->
                    BodySubscribers.mapping(
                            BodySubscribers.ofString(StandardCharsets.UTF_8),
                            String::length)).join();
            System.out.println("async length: " + async.body());

            HttpRequest error = HttpRequest.newBuilder(
                    URI.create(root + "/error")).GET().build();
            HttpResponse<String> response503 = client.send(error, info ->
                    BodySubscribers.mapping(
                            BodySubscribers.ofString(StandardCharsets.UTF_8),
                            String::toUpperCase));
            System.out.println("error status: " + response503.statusCode());
            System.out.println("error body: " + response503.body());

            BodyHandler<Supplier<String>> deferred = info ->
                    BodySubscribers.mapping(
                            BodySubscribers.ofInputStream(),
                            input -> (Supplier<String>) () -> {
                                try (InputStream stream = input) {
                                    return new String(stream.readAllBytes(),
                                            StandardCharsets.UTF_8).trim();
                                } catch (IOException ex) {
                                    throw new UncheckedIOException(ex);
                                }
                            });

            HttpResponse<Supplier<String>> deferredResponse =
                    client.send(colors, deferred);
            System.out.println("deferred text: " + deferredResponse.body().get());

            HttpRequest bad = HttpRequest.newBuilder(
                    URI.create(root + "/bad")).build();
            try {
                client.sendAsync(bad, info ->
                        BodySubscribers.mapping(
                                BodySubscribers.ofString(StandardCharsets.UTF_8),
                                Integer::parseInt)).join();
                System.out.println("bad mapping: unexpected success");
            } catch (CompletionException expected) {
                Throwable cause = expected;
                while (cause.getCause() != null) {
                    cause = cause.getCause();
                }
                System.out.println("bad mapping cause: " +
                        cause.getClass().getSimpleName());
            }
        } finally {
            server.stop(0);
        }
    }
}
```

**Compile and run with JDK 11+** (including the `jdk.httpserver` module used for the test server):

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 BodyMappingDemo.java
java --add-modules jdk.httpserver BodyMappingDemo
```

**Exact tested output:**

```text
colors status: 200
colors body: [red, green, blue]
sum body: 60
async length: 8
error status: 503
error body: TEMPORARILY UNAVAILABLE
deferred text: red, green , blue
bad mapping cause: NumberFormatException
```

### Result analysis

1. `/colors` returns spaced text `" red, green , blue "`. The `ofString(UTF_8)` subscriber produces `String`; the `split + trim + filter` mapper turns it into a three-element `List<String>`. Therefore `first.body()` has type `List<String>` and prints `[red, green, blue]`.
2. `/numbers` returns `"10,20,30"`; the mapper parses each item with `Integer.parseInt` and sums them, yielding `60`. This is a **`String → Integer`** conversion, not an HTTP status transformation.
3. `sendAsync(...)` uses a similar handler; the `String::length` mapper turns body `"10,20,30"` into `Integer 8`, and `join()` obtains `HttpResponse<Integer>` once completed.
4. `/error` returns **HTTP 503**; the mapper still uppercases the text so the body is `"TEMPORARILY UNAVAILABLE"`. `statusCode() == 503` **is not altered by mapping**, and Java does not automatically treat 503 as a parse error.
5. `ofInputStream()` combined with `mapping` returns **`Supplier<String>`** instead of reading the entire stream inside the mapping function. `deferredResponse.body().get()` then reads the data and closes the stream with `try-with-resources`. `trim()` removes leading/trailing whitespace without altering spaces around inner commas, yielding `"red, green , blue"`.
6. `/bad` returns `"not-an-integer"`; `Integer::parseInt` in the mapper throws `NumberFormatException`, and `CompletableFuture.join()` throws `CompletionException`. The test code walks `getCause()` to print the **root cause** class name.
7. The server listens only on **loopback**, on a random port (`0` when binding), and stops in `finally`, avoiding any Internet dependency.

**Demo limitations:** the `deferred` snippet calls `get()` exactly once, reads everything, and closes the `InputStream`. In real API design, clearly specify who owns and closes the stream; if you create a supplier and never call `get()` nor close the stream, response resources may not be released properly.

## 7. Mapping on completion values, not individual byte reads

`BodySubscriber<T>` is a `Flow.Subscriber<List<ByteBuffer>>`. It can receive multiple `onNext` notifications and produces its result via `getBody()`, which returns a `CompletionStage<T>`. `mapping` builds a new subscriber and transforms the upstream's body value once that value is ready.

This has several consequences:

- **`ofString` or `ofByteArray`:** must accumulate the entire body into a `String`/`byte[]`; only then does the mapper run on the complete object. Suitable for small/medium data and simple processing logic.
- **`ofInputStream`:** can provide the `InputStream` before the full body arrives; `mapping` can return a `Supplier<T>` early so the caller reads the stream as needed. This is an essential pattern for avoiding blocking the executor.
- **`ofPublisher`:** provides `Flow.Publisher<List<ByteBuffer>>` for controlled streaming consumption; mapping directly to an object from a publisher does not mean bytes have been consumed or the subscription closed.

If requirements demand **incremental chunk-by-chunk parsing**, backpressure control, large file downloads, or streaming without holding the whole body, consider a properly designed `BodySubscriber`/`Flow.Subscriber` or streaming API instead of defaulting to `ofString` and mapping large results.

### 7.1. Why shouldn't heavy work happen directly inside the mapper?

According to the Javadoc of `BodySubscribers.mapping`, the mapper runs on **`HttpClient`'s executor**. Thus it can accept an `InputStream` body, yet a **blocking** read/parse can occupy an executor thread for an unpredictable duration. Modern JDK documentation recommends, when mapping may block, **returning a `Supplier<U>` to defer the blocking operation to a caller-controlled thread**.

Concise illustrative example (a real pattern tested in section 6):

```java
BodyHandler<Supplier<String>> handler = info ->
        BodySubscribers.mapping(
                BodySubscribers.ofInputStream(),
                input -> (Supplier<String>) () -> {
                    try (InputStream in = input) {
                        return new String(in.readAllBytes(),
                                StandardCharsets.UTF_8);
                    } catch (IOException e) {
                        throw new UncheckedIOException(e);
                    }
                });
```

When used:

```java
HttpResponse<Supplier<String>> response = client.send(request, handler);
String text = response.body().get(); // May block here; stream is closed.
```

The snippets in this section are **not standalone** if separated from a class with required imports and `client`/`request` variables. A `Supplier` that closes the stream upon `get()` does not inherently support calling `get()` multiple times; in the example it is called **once**, and a release policy is needed if the supplier goes unused.

**Do not assume the mapper runs on the main thread** or always on the same thread as the `send` call. Avoid unsynchronized mutable shared state or updating UI elements directly from callbacks.

### 7.2. Should the mapping function have side effects?

Prefer **pure, easily testable** mappers: take the body value, return a new result. Do not use the mapper to trigger additional HTTP requests, perform non-idempotent writes, or mutate global variables without thread coordination. If requests are retried, each response has its own body-receiving pass, so side-effecting logic in a mapper can execute multiple times.

## 8. Parse errors, exceptions, and HTTP status codes

When a mapper fails:

```java
BodyHandler<Integer> parseInteger = info ->
        BodySubscribers.mapping(
                BodySubscribers.ofString(StandardCharsets.UTF_8),
                Integer::parseInt);
```

If the server returns a non-numeric string, `Integer.parseInt` throws `NumberFormatException`. The final result **has no valid body value** to return; the response completion pipeline can fail because of the mapper.

- With **`sendAsync`**, `CompletableFuture<HttpResponse<U>>` can complete **exceptionally**; `join()` raises `CompletionException` carrying the corresponding cause. The code in section 6 proves the root cause is `NumberFormatException`.
- With **`send`**, exceptions from body receipt/mapping can surface through `send`'s execution failure, often with a cause. Do not rely on `send` always throwing the exact unwrapped original exception class; inspect and handle the cause chain per the API and implementation contract.
- **HTTP 4xx/5xx statuses** do not automatically cause a mapper to fail. If a text body is returned while the mapper expects JSON/numbers, the parse failure is a **data conversion error**, independent of HTTP status.

A robust processing flow:

1. **Check status** via `ResponseInfo.statusCode()` inside the handler if branching body-reading strategies, or check `HttpResponse.statusCode()` after sending if the handler applies to both.
2. **Check media type** `Content-Type` before parsing sensitive formats if the API can return multiple response kinds; choose an explicit charset (e.g., UTF-8).
3. **Bound the size** of received data before parsing to avoid memory overload; `BodySubscribers.mapping` itself **does not limit received bytes**.
4. **Handle parse errors** at the application boundary, without conflating them with DNS, TLS, timeout, or HTTP status errors.
5. **Ensure resources are released** for streams/subscriptions when the mapper wraps closeable objects.

### 8.1. Do not confuse mapping with handling response status

`HttpResponse<Integer>` means **`body()` has type `Integer`**, not that `statusCode()` turned into `Integer` or that HTTP changed into another data type. `statusCode()` is always the HTTP status code as an `int` from the actual response.

For APIs where error bodies and success bodies have different schemas, define a clear result type (for instance, a sealed result in newer Java or a regular class in Java 11) rather than running the same success-JSON mapper across all statuses.

## 9. Comparing `BodySubscribers.mapping`, `thenApply`, and built-in `BodyHandlers`

| Approach | Where does transformation occur? | Result type | When appropriate? |
| --- | --- | --- | --- |
| `BodyHandlers.ofString(UTF_8)` | Body handler creates subscriber decoding to text | `HttpResponse<String>` | Only the raw response string is needed |
| `BodySubscribers.mapping(ofString(UTF_8), mapper)` | In the subscriber producing the body result | `HttpResponse<U>` | Want `response.body()` directly typed as `U` |
| `sendAsync(...).thenApply(resp -> ...)` | After the response future completes | `CompletableFuture<V>` | Want to inspect metadata, status, headers, or keep transformation at the app layer |
| `client.send(...); map(response.body())` | After synchronous send call | Code-defined type | Simple tasks, easy separation of network errors and parse errors |
| `BodyHandlers.ofFile(path)` / `ofInputStream()` | Handles body directly as file/stream | `HttpResponse<Path>` / `HttpResponse<InputStream>` | Large bodies or when read/close control is needed |

No single option is "always faster" in all cases. `mapping` shines when you want to **package reading and converting a body into a reusable `BodyHandler`**. `thenApply` is more flexible if logic combines `HttpResponse.statusCode()`, request URI, headers, or multiple async steps.

Example using `thenApply` (illustrative snippet needing `client` and `request`):

```java
CompletableFuture<Integer> countFuture = client
        .sendAsync(request, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8))
        .thenApply(response -> {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Unexpected status " + response.statusCode());
            }
            return response.body().length();
        });
```

Here `countFuture` holds only an `Integer`, **no longer an `HttpResponse<Integer>`**. By contrast, `BodySubscribers.mapping` normally preserves the `HttpResponse<U>` wrapper containing both status and headers alongside the mapped body.

## 10. Security, resources, and performance

- **Large bodies:** `BodySubscribers.ofString(UTF_8)` and `ofByteArray()` buffer contents. Never use them to parse unbounded bodies from untrusted sources; enforce appropriate byte and memory caps. If a proxy/API gateway exists, configure response limits there as well.
- **Malicious or malformed bodies:** parsers must validate schema and values. For JSON, use a maintained parser rather than hand-rolled regex/splits for complex JSON.
- **Encoding:** pass `StandardCharsets.UTF_8` explicitly when the endpoint uses UTF-8. Do not confuse `String.length()` with network byte count; do not rely on the OS default charset.
- **Blocking:** per current documentation, avoid blocking the `HttpClient` executor for long durations. With `ofInputStream`, offload potentially blocking parsing to a caller thread via `Supplier` or a dedicated coordination mechanism.
- **Resources:** `InputStream`, `Stream`, or publishers returned by subscribers may need to be drained, closed, or have their subscriptions canceled properly; do not leave unconsumed bodies dangling.
- **Thread safety:** mappers can execute asynchronously; do not update shared variables without synchronization; never assume `HttpClient` callbacks run on the main thread.
- **Information security:** do not print raw sensitive data, cookies, or tokens from bodies, headers, or exception messages into production logs.
- **Data types:** when a parser can fail, define an explicit exception policy and error result; do not silently turn all errors into `null`, which hides root causes.
- **Version compatibility:** `mapping` has existed since Java 11. Some newer `BodySubscribers` methods were added in later JDKs; do not assume every API in a newer JDK's Javadoc works on `--release 11`.

## 11. Common errors and fixes

| Misconception / error | Correct behavior |
| --- | --- |
| "Pass `BodySubscriber` directly to `HttpClient.send`" | `send` takes a `BodyHandler<T>`. Create the subscriber inside the handler, e.g., `info -> BodySubscribers.mapping(...)` |
| "`mapping` modifies status code or headers" | It transforms only the body value; status and headers still come from the server |
| "`mapping` always processes each byte chunk individually" | Mapper receives **object `T`** from upstream; if upstream uses `ofString`, the full `String` must be built |
| "`ofString` automatically parses JSON" | It only decodes text by charset; for DTOs, use an appropriate parser |
| "With `String::length`, the result is the response byte count" | `String.length()` counts UTF-16 code units, not HTTP bytes |
| "`sendAsync` fails on status 503" | HTTP 503 usually still yields a valid `HttpResponse`; the mapper can run normally |
| "Mapper throws `NumberFormatException` yet the body is still returned" | If mapping fails, receiving the result can complete exceptionally |
| "Mapping `InputStream` directly cannot block the executor" | Mapper runs on the executor; stream reads can block. Return `Supplier` to defer work when appropriate |
| "Returning a `Supplier` and never calling/closing the stream is safe" | The stream may hold resources. Callers must consume and close or cancel properly |
| "`mapping` automatically bounds body byte count" | No; you need an explicit data-limiting strategy |
| "Using `Integer::parseInt` on any error response" | Branch logic by status/media type instead of misparsing error bodies |
| "`thenApply` and `mapping` are completely identical" | `thenApply` transforms the outer response/future; `mapping` transforms body type inside the subscriber |
| "Reuse one subscriber instance across multiple responses" | Subscribers hold state for one data stream; create a new instance when the handler runs for each response |

## 12. Quick review

**Question 1:** What type does `BodySubscribers.mapping(BodySubscribers.ofString(UTF_8), String::length)` produce?  
**Answer:** `BodySubscriber<Integer>`. After `client.send(request, info -> ...)`, the response can be `HttpResponse<Integer>`.

**Question 2:** The body is `"10,20,30"`, and the mapper sums the integer items. What is `response.body()`?  
**Answer:** `60`, with type `Integer`; the HTTP status code remains unchanged.

**Question 3:** Does HTTP 503 necessarily make `BodySubscribers.mapping` throw an error?  
**Answer:** No. Mapping is independent of status; the mapper can read/transform error bodies. Handle status per the application contract.

**Question 4:** Why is `ofString(UTF_8)` unsuitable for huge bodies?  
**Answer:** It buffers all bytes and decodes them into one `String` before mapping, which can cause memory pressure.

**Question 5:** If a mapper needs to perform blocking `InputStream` reads, what should you keep in mind?  
**Answer:** The mapper runs on `HttpClient`'s executor; consider returning a `Supplier<U>` and reading/closing the stream safely on a caller thread.

**Question 6:** How does `sendAsync(...).thenApply(resp -> resp.body().length())` differ from `mapping(..., String::length)`?  
**Answer:** `thenApply` produces a future of the new value; `mapping` builds a subscriber so `HttpResponse.body()` holds the target type while retaining response metadata.

**Question 7:** What happens when `Integer.parseInt` in a mapper encounters `"not-an-integer"`?  
**Answer:** The mapper throws `NumberFormatException`, and body receipt fails; with `sendAsync(...).join()` in the example, `CompletionException` is thrown with root cause `NumberFormatException`.

## 13. Key takeaways

- **`BodySubscribers.mapping(upstream, mapper)`** is a supported Java 11+ API for **transforming a response body result from `T` to `U`**.
- Use inside a `BodyHandler`: `info -> BodySubscribers.mapping(BodySubscribers.ofString(UTF_8), mapper)`.
- On success, **`HttpResponse<U>.body()` carries the converted type**; status code, headers, and URI do not change.
- `ofString` and `ofByteArray` buffer the entire body; they are not automatically suitable for large data. `mapping` **does not parse JSON automatically** and enforces no size limit.
- Mappers run on **`HttpClient`'s executor**. For potentially blocking reads/parses on `InputStream`, consider returning **`Supplier<U>`** to move that work to the caller thread, and release the stream responsibly.
- Separate **HTTP status errors**, **I/O errors**, and **mapper conversion errors**. When needing to inspect all response metadata, `thenApply` on the future is sometimes a better fit.

**Official documentation:** [Oracle Java 11 — BodySubscribers.mapping](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html#mapping(java.net.http.HttpResponse.BodySubscriber,java.util.function.Function)); [Oracle Java 11 — BodySubscriber and getBody](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscriber.html); [Oracle Java 11 — BodyHandler/BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandler.html); [Oracle Java 26 — BodySubscribers.mapping and guidance to avoid blocking the executor](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html#mapping(java.net.http.HttpResponse.BodySubscriber,java.util.function.Function)); [JEP 321 — HTTP Client (Standard)](https://openjdk.org/jeps/321).