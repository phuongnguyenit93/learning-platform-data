# Java 11 Hands-on: Reusable HTTP Client with Timeouts and Typed Response Handling

## Objectives and Scenario

You are building a Java application that frequently calls REST APIs. Each call needs a bounded wait time, must return typed Java data, must distinguish HTTP errors from network errors, and should share connection configuration. This lesson practices with the standard `java.net.http` API introduced in Java 11, which remains well suited for current Java versions.

After this lesson, you will be able to:

- Create **one shared `HttpClient`**, rather than re-creating it for each request; create a separate `HttpRequest` per call.
- Configure **connect timeout** on the client and **request timeout** on the request, understanding when each timeout takes effect.
- Use `HttpResponse<T>`, `BodyHandler<T>`, and `BodySubscribers.mapping(...)` to transform the body into a typed object while preserving the status code and error information.
- Handle `200`, `404`, timeouts, I/O exceptions, and asynchronous flows; replace the example decoder with JSON decoding when working with real REST APIs.

## 1. Distinguishing Client, Request, and Response

| Component | Role | Recommended lifecycle |
| --- | --- | --- |
| `HttpClient` | Manages shared configuration: connections, TLS, proxy, redirects, HTTP/1.1 or HTTP/2; can reuse connections | Create once per configuration profile and share across multiple calls |
| `HttpRequest` | URI, method, headers, body, and timeout for **a single request** | Create per operation; the object is immutable after `build()` |
| `HttpResponse<T>` | Status, headers, URI, protocol, and body of type `T` | Received per `send` / `sendAsync` call |
| `BodyHandler<T>` | Chooses how to consume/convert the body once status and headers arrive | Determined by expected data type and API contract |

`HttpClient` is immutable after `build()` and can be used concurrently by multiple threads. An instance typically manages its own connection pool, so creating a new client for every request reduces opportunities for connection reuse. Store the client in a long-lived service or pass it via constructor (dependency injection). Do not share a `HttpRequest.Builder` being mutated across threads.

In projects targeting Java 11, **do not write `try (HttpClient client = ...)`**: lifecycle management methods such as `HttpClient.close()` were added in newer JDKs and are not part of the Java 11 API. The example below compiles with `--release 11`.

## 2. Two Different Timeouts

| Setting | Where is it set? | Effect |
| --- | --- | --- |
| `HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(1))` | Client | Limits establishing a **new connection**. If an existing pooled connection is reused, this setting does not act as a timer for that request. Exceeding it can throw `HttpConnectTimeoutException`. |
| `HttpRequest.newBuilder(uri).timeout(Duration.ofMillis(250))` | Each request | Limits request execution duration. If it expires, `send` throws `HttpTimeoutException`; `sendAsync` completes exceptionally. Omitting this timeout can allow operations to wait indefinitely. |

Values must be positive `Duration`s. A request timeout **is not equivalent to a separate per-packet "read timeout" setting**. The API contract guarantees a limit until a response is received; the JDK HTTP Client implementation also applies it across response body consumption for body subscribers that accumulate data. When streaming very large bodies or long-lived feeds, design explicit time bounds and stream cancellation/closing separately.

`HttpConnectTimeoutException` is a subclass of `HttpTimeoutException`: when distinct handling is needed, catch the connect timeout exception before the general timeout exception.

## 3. Complete Program, Runnable Offline on Java 11+

To ensure reproducible results without depending on the Internet or tokens, the program starts a small local HTTP server on `127.0.0.1`. The simulated endpoint returns `text/plain` data with three fields `id|name|active`. This is **only an exercise format** to clearly show the mechanism of converting a string to `Profile`, not a JSON parsing technique. Section 5 shows how to switch to JSON for a real API.

Create **`HttpClientPractice.java`**:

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
import java.util.function.Function;

public class HttpClientPractice {
    static final class Profile {
        final int id;
        final String name;
        final boolean active;

        Profile(int id, String name, boolean active) {
            this.id = id;
            this.name = name;
            this.active = active;
        }

        static Profile parse(String text) {
            String[] parts = text.split("\\|", -1);
            if (parts.length != 3 ||
                    (!parts[2].equals("true") && !parts[2].equals("false"))) {
                throw new IllegalArgumentException("Invalid profile payload");
            }
            return new Profile(Integer.parseInt(parts[0]), parts[1],
                    Boolean.parseBoolean(parts[2]));
        }
    }

    static final class ApiResult<T> {
        final T data;
        final String errorText;

        private ApiResult(T data, String errorText) {
            this.data = data;
            this.errorText = errorText;
        }

        static <T> ApiResult<T> success(T value) {
            return new ApiResult<>(value, null);
        }

        static <T> ApiResult<T> failure(String errorText) {
            return new ApiResult<>(null, errorText);
        }
    }

    static final class ApiClient {
        private final HttpClient httpClient;
        private final Duration requestTimeout;

        ApiClient(Duration connectTimeout, Duration requestTimeout) {
            this.httpClient = HttpClient.newBuilder()
                    .connectTimeout(connectTimeout)
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();
            this.requestTimeout = requestTimeout;
        }

        private HttpRequest request(URI uri) {
            return HttpRequest.newBuilder(uri)
                    .timeout(requestTimeout)
                    .header("Accept", "text/plain")
                    .GET()
                    .build();
        }

        private static <T> HttpResponse.BodyHandler<ApiResult<T>> handler(
                Function<String, T> decoder) {
            return info -> HttpResponse.BodySubscribers.mapping(
                    HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8),
                    raw -> info.statusCode() == 200
                            ? ApiResult.success(decoder.apply(raw))
                            : ApiResult.failure(raw));
        }

        <T> HttpResponse<ApiResult<T>> get(URI uri, Function<String, T> decoder)
                throws IOException, InterruptedException {
            return httpClient.send(request(uri), handler(decoder));
        }

        <T> CompletableFuture<HttpResponse<ApiResult<T>>> getAsync(
                URI uri, Function<String, T> decoder) {
            return httpClient.sendAsync(request(uri), handler(decoder));
        }
    }

    private static void reply(HttpExchange exchange, int code, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(code, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/users/42", ex -> reply(ex, 200, "42|Linh|true"));
        server.createContext("/users/0", ex -> reply(ex, 404, "user not found"));
        server.createContext("/slow", ex -> {
            try {
                Thread.sleep(800);
                reply(ex, 200, "99|Slow|true");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } catch (IOException e) {
                // Client may have closed the timed-out connection.
            }
        });
        server.start();

        try {
            String base = "http://127.0.0.1:" + server.getAddress().getPort();
            ApiClient api = new ApiClient(Duration.ofSeconds(1), Duration.ofMillis(250));

            HttpResponse<ApiResult<Profile>> ok =
                    api.get(URI.create(base + "/users/42"), Profile::parse);
            System.out.println("OK " + ok.statusCode() + " -> "
                    + ok.body().data.id + " / " + ok.body().data.name);

            HttpResponse<ApiResult<Profile>> missing =
                    api.get(URI.create(base + "/users/0"), Profile::parse);
            System.out.println("ERROR " + missing.statusCode() + " -> "
                    + missing.body().errorText);

            HttpResponse<ApiResult<Profile>> async =
                    api.getAsync(URI.create(base + "/users/42"), Profile::parse).join();
            System.out.println("ASYNC " + async.statusCode() + " -> "
                    + async.body().data.active);

            try {
                api.get(URI.create(base + "/slow"), Profile::parse);
            } catch (HttpTimeoutException timeout) {
                System.out.println("TIMEOUT request");
            }
        } finally {
            server.stop(1);
        }
    }
}
```

Run from the directory containing the file, with JDK 11 or later:

```bash
javac --release 11 --add-modules jdk.httpserver HttpClientPractice.java
java --add-modules jdk.httpserver HttpClientPractice
```

Verified output when running the program on JDK 24 targeting Java 11 compilation mode:

```text
OK 200 -> 42 / Linh
ERROR 404 -> user not found
ASYNC 200 -> true
TIMEOUT request
```

`jdk.httpserver` is only used to simulate a local server; it is not a required part of a client application calling an external REST API. In a real application, replace the loopback URI with a trusted HTTPS endpoint.

## 4. Tracing the Flow and Classifying Outcomes

1. `new ApiClient(...)` creates exactly **one** `HttpClient` and stores it in the `httpClient` field; all `get` / `getAsync` calls are sent through that instance.
2. `request(uri)` builds a new `HttpRequest`, applying the 250 ms timeout and `Accept` header. Each request is independent and can have its own URI, timeout, and token.
3. `handler(decoder)` receives `ResponseInfo`, then `BodySubscribers.ofString(UTF_8)` collects the body and `mapping` converts the string into **`ApiResult<T>`**. Thus the return type is **`HttpResponse<ApiResult<Profile>>`**, type-checked by the compiler.
4. Only status **`200`** is decoded into a `Profile`. Status `404` keeps the raw error string in `errorText`. Choosing `200` is the contract of this illustrative endpoint; other APIs may accept `201`, `204`, or any `2xx`, though `204` has no body to parse.
5. `statusCode()` still provides the HTTP status independently of the decoded data. Do not access `body().data` before confirming the response succeeded.
6. `sendAsync` returns a `CompletableFuture`. `join()` in the demo is only for printing deterministic output; in a non-blocking program, continue processing with `thenApply` / `thenCompose` / `exceptionally` or `whenComplete`.

**Distinguishing three error categories:**

- **HTTP 4xx/5xx:** the server returned a valid response. `send` / `sendAsync` does not automatically turn these statuses into Java exceptions. Inspect `statusCode()` and the error body, then decide the business response—for instance, 404 not found, 401 re-authenticate, 429 check `Retry-After`.
- **I/O or timeout:** no complete response was obtained as required; `send` may throw `IOException`, `HttpTimeoutException`, or `HttpConnectTimeoutException`. `InterruptedException` should be propagated or the interrupt flag restored if caught for handling.
- **Malformed response:** `Profile.parse` may throw `IllegalArgumentException` / `NumberFormatException`. If an error occurs inside `BodySubscribers.mapping`, body completion can fail; with `sendAsync`, the future completes exceptionally. That is a data error and should not be reported as 404 or a timeout.

An exception-handling pattern outside `ApiClient` (without swallowing interrupts):

```java
try {
    HttpResponse<ApiResult<Profile>> response = api.get(uri, Profile::parse);
    if (response.statusCode() == 200) {
        Profile profile = response.body().data;
        // Use profile; data is already typed.
    } else {
        // Record status and business error code; avoid logging tokens/secrets.
        String error = response.body().errorText;
    }
} catch (java.net.http.HttpConnectTimeoutException e) {
    // Establishing a new connection timed out.
} catch (java.net.http.HttpTimeoutException e) {
    // Request timed out.
} catch (IOException e) {
    // DNS, TLS, socket, or other read/write error.
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Stop work or propagate error to caller.
}
```

The snippet above is **code placed inside a method where `api` and `uri` are already initialized**, not a standalone Java file. Depending on the API contract, handle `errorText` and parse errors with more specific error/domain types.

## 5. When a REST API Returns JSON: Decoding to a Typed DTO

Java 11 includes `HttpClient` but **does not provide a built-in general-purpose JSON object mapper**. For JSON REST APIs, you can use Jackson Databind 2.x, which is actively maintained and compatible with Java 11. The Maven dependency example below uses the Jackson 2.21 LTS line, patch 2.21.8 (released October 2026); if your project uses a BOM to manage Jackson, prefer letting the BOM align **all modules to the same version**.

```xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.21.8</version>
</dependency>
```

Model for the JSON example `{"id":42,"name":"Linh","active":true}` (file **`UserDto.java`**):

```java
public class UserDto {
    public int id;
    public String name;
    public boolean active;

    public UserDto() {
    }
}
```

Create `ObjectMapper` once, configure it completely, and only then share it. Change `Accept: text/plain` in the `request` method to **`Accept: application/json`** to inform the server of the expected format. The call snippet below goes **inside a method** that has an `api` variable of type `ApiClient` from Section 3:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpResponse;
import java.util.function.Function;

// Imports belong at the top of the file; lines below belong inside a method.
ObjectMapper mapper = new ObjectMapper(); // In practice, inject a shared instance.
Function<String, UserDto> decodeJson = json -> {
    try {
        return mapper.readValue(json, UserDto.class);
    } catch (JsonProcessingException e) {
        throw new IllegalArgumentException("Invalid JSON response", e);
    }
};

HttpResponse<ApiResult<UserDto>> response = api.get(
        URI.create("https://api.example.com/users/42"), decodeJson);
if (response.statusCode() == 200) {
    UserDto user = response.body().data;
    System.out.println(user.name);
} else {
    System.err.println("HTTP " + response.statusCode());
}
```

`api.example.com` is illustrative only and **does not need to be run** in the offline exercise. For JSON arrays or generic types, Jackson needs `TypeReference<List<UserDto>>` or `JavaType` to preserve element types; do not pass `List.class` and blindly cast each element. In real applications, check `Content-Type`, required schema/fields, and invalid-data handling. Depending on the API, limit body size and decouple heavy decoding from network receive callbacks.

## 6. Scaling Up, Observability, and Common Mistakes

- **Sharing a client per configuration:** a service can hold a `private final HttpClient` created in its constructor or DI container. Do not instantiate per call and do not mutate a client after `build()`; when a different proxy or certificate is needed, intentionally create a separate client.
- **Per-endpoint timeouts:** you can set `Duration.ofSeconds(2)` for fast endpoints and longer durations for heavy endpoints. Modify `request(uri)` to accept a `Duration` parameter and call `timeout(...)`; do not share a mutable builder.
- **Asynchronous execution:** `sendAsync` does not block the calling thread. HTTP 4xx/5xx errors are still normal responses, whereas timeout/I/O/parse failures fail the `CompletableFuture`; `join()` typically wraps the cause in a `CompletionException`. Do not assume `CompletableFuture.orTimeout(...)` replaces `HttpRequest.timeout(...)` at the HTTP layer.
- **Controlled retries:** only retry transient errors and operations that are safe/idempotent per the API contract; limit retry attempts, use exponential backoff, and honor `Retry-After` on 429/503. Avoid automatically retrying side-effecting POSTs without an idempotency key.
- **Status and decoding:** `BodyHandlers.ofString()` also reads the body for 4xx/5xx. If you decode JSON into a success DTO before checking the status, an error JSON with a different schema can be misinterpreted as a decoding error, masking the HTTP status code. The `ApiResult<T>` pattern keeps the two branches separate.
- **Resources:** `ofString` / `ofByteArray` buffer the body in memory, suitable for small bounded payloads. For large responses, use streaming/file strategies and fully read or properly close the stream to release the connection. Streams from `BodyHandlers.ofInputStream()` must be closed when finished.
- **Practical security:** use HTTPS for external services, validate input URIs to prevent unintended requests to internal addresses, attach appropriate tokens per request, and avoid logging sensitive headers or full responses containing personal data. Follow redirects only when the API and authentication policy allow it.
- **Testing:** use a mock HTTP server to test 200 + DTO, 404 + error body, 204 empty body, invalid JSON, timeout, cancellation, and async requests. Verify reuse by checking that the same client instance is injected/shared; do not assert that the pool will always reuse a single TCP connection under all conditions.

## 7. Self-Practice Exercises and Completion Criteria

1. Change `requestTimeout` into a per-call parameter, setting 100 ms for `/slow` and 2 s for `/users/42`; observe different timeouts even while sharing one client.
2. Add an endpoint `/users/43` with different profile data. Call both requests concurrently with `getAsync(...)`, using `thenCombine(...)` to combine results without calling `join()` early on each branch.
3. Add a `204 No Content` response and adjust `ApiResult<T>` to represent a bodyless success without parsing an empty string.
4. In a project with Jackson, build a DTO matching a real endpoint contract, change `Accept` to `application/json`, and test both valid and invalid JSON. Access the DTO only on valid statuses, and clearly classify errors into HTTP / transport / decoding.

**Acceptable completion** is achieved when the program reuses a single `HttpClient` across multiple calls, distinguishes the two timeouts, does not parse error responses using the success schema, keeps status paired with typed data, handles async execution and interrupts properly, and avoids APIs introduced only in newer Java versions if targeting Java 11.

## Standard References

- [Oracle Java 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html).
- [Oracle Java 11 — HttpRequest.Builder and timeout](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html).
- [Oracle Java 11 — HttpResponse, BodyHandler, and BodySubscribers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html) and [BodySubscribers.mapping](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html).
- [FasterXML — Jackson 2.21 (LTS) and JDK compatibility](https://github.com/FasterXML/jackson/wiki/Jackson-Release-2.21).