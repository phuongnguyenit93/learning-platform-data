# BodyPublishers.noBody and HTTP Requests Without a Body (Java 11)

Since **Java 11**, the standard `java.net.http` package provides `HttpClient`, `HttpRequest`, `HttpResponse`, and `BodyPublisher` implementations for sending HTTP requests. Not every request needs a payload: a GET command usually only queries data; a DELETE usually identifies the resource via URI; some POST endpoints only trigger an action and require no body. When you need to create a **request with an empty body**, use:

```java
HttpRequest.BodyPublishers.noBody()
```

This is a factory method that returns an `HttpRequest.BodyPublisher` which **emits no content bytes**. This API was introduced with the standard Java 11 HTTP Client and remains usable on modern JDKs.

Short example:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.invalid/jobs/7/trigger"))
        .POST(HttpRequest.BodyPublishers.noBody())
        .build();
```

This is a **code snippet inside a method**, requiring imports for `java.net.URI` and `java.net.http.HttpRequest`. It builds a **POST request without a body**; it does not send the request over the network yet. It is only actually sent when using `HttpClient.send` or `sendAsync`, and the server must support the corresponding endpoint contract.

**Distinguish from the start:** having no *request body* does **not** mean having no URI, headers, method, or response body; nor does it mean the endpoint is read-only or safe to call repeatedly. `noBody()` only determines the **request content** part.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Understand the role of `HttpRequest.BodyPublisher` and `BodyPublishers.noBody()`.
2. Properly construct `GET`, `DELETE`, `POST`, `PUT`, and custom-declared methods such as `PATCH`/`HEAD` when **the server contract allows no body**.
3. Understand why `POST(noBody())` is still a POST and can modify system state.
4. Distinguish between **providing no publisher**, **a publisher that emits no bytes**, and **a publisher of an empty string**.
5. Inspect `bodyPublisher()`, `contentLength()`, and understand the limitations of that inspection.
6. Use a real `HttpClient`, verify the HTTP status, and distinguish between the request body and the response body.
7. Know when to set `Content-Type`, authorization, timeouts, retry control, and how to test without depending on an external network.
8. Avoid using APIs added after Java 11 when the target of the exercise is Java 11 compatibility.

## 2. Where Does `BodyPublisher` Fit in the HTTP Client?

An HTTP call flow consists of three steps:

```text
HttpRequest.Builder
     |
     +-- URI / method / headers / timeout
     |
     +-- BodyPublisher  <-- source of bytes for the REQUEST body
             |
             v
         HttpRequest
             |
             v
       HttpClient.send / sendAsync
             |
             v
        HTTP response
             |
             +-- statusCode / headers
             |
             +-- BodyHandler  <-- how to receive the RESPONSE body
```

`BodyPublisher` and `BodyHandler` serve **two different data directions**:

- `HttpRequest.BodyPublisher` produces **outbound** data: the bytes of the request.
- `HttpResponse.BodyHandler<T>` instructs how to handle **inbound** data: for example, receiving a `String`, `byte[]`, `InputStream`, or discarding the response body.
- `BodyPublishers.noBody()` belongs to the **request**; `HttpResponse.BodyHandlers.discarding()` belongs to the **response**. The two calls are not interchangeable.

According to the Java 11 API, `BodyPublisher` extends `Flow.Publisher<ByteBuffer>`. For a body with data, the HTTP Client receives byte buffers from the publisher to send. `noBody()` is a publisher that completes immediately and **provides no body content**. Because it reports a length of 0, the HTTP Client may not need to subscribe to retrieve data.

### Meaning of `contentLength()`

`HttpRequest.BodyPublisher.contentLength()` returns the expected number of bytes:

| Value | Meaning |
| --- | --- |
| `0` | Body has length 0; may be from `noBody()` or another empty publisher. |
| Positive number | Body length in bytes is known in advance. |
| Negative number | Body length is not known in advance; the HTTP Client chooses an appropriate sending mechanism. |

For `HttpRequest.BodyPublishers.noBody()`, `contentLength()` returns **0**.

**Do not equate the value 0 with a specific header on the wire.** The Java API guarantees the publisher provides no payload; it does not promise that every JDK/protocol/server will represent the request with the exact same sequence of headers, such as always including or always omitting `Content-Length: 0`. In particular, transport details differ between HTTP/1.1 and HTTP/2. If an integration protocol requires exact framing/header formatting, verify it with an integration test against the corresponding server.

## 3. Which Methods Use `noBody()`?

`HttpRequest.Builder` in Java 11 has the following methods:

| How to build the request | Needs `BodyPublisher` passed? | Notes |
| --- | --- | --- |
| `builder.GET()` | **No** | Default GET, suitable for reading resources; no need to write `noBody()`. |
| `builder.DELETE()` | **No** | Standard DELETE shortcut with no request body. |
| `builder.POST(BodyPublishers.noBody())` | **Yes** | Builds a POST that emits no request payload. Only appropriate when the endpoint allows it. |
| `builder.PUT(BodyPublishers.noBody())` | **Yes** | PUT without a payload if the endpoint contract permits; many real-world PUT APIs require a representation. |
| `builder.method("PATCH", BodyPublishers.noBody())` | **Yes** | Can create a custom-declared method; PATCH usually requires a change document, so follow the contract. |
| `builder.method("HEAD", BodyPublishers.noBody())` | **Yes** | **Java 11-compatible** way to create HEAD; a HEAD response contains no message body per HTTP semantics. |
| `builder.method("DELETE", BodyPublishers.noBody())` | **Yes** | Explicitly specifies an empty publisher; usually simpler to use `DELETE()`. |

**Compatibility detail:** the convenience method `HttpRequest.Builder.HEAD()` was added **after Java 11**. Therefore, in lessons targeting Java 11, use `method("HEAD", BodyPublishers.noBody())`. For GET and DELETE, `GET()`/`DELETE()` have existed since Java 11 and do not require you to pass a publisher.

Some methods may be restricted by the implementation, and some URIs/requests may not be accepted by the server. Being able to build an `HttpRequest` does not mean the server will return success.

### Example of an HTTP Action Name Without a Body

Suppose a server defines:

```text
POST /jobs/7/retry

Request body: none
Response: 202 Accepted
```

A Java 11 client can build:

```java
HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://api.example.invalid/jobs/7/retry"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.noBody())
        .build();
```

This is an illustrative snippet, not an executable endpoint. **The job ID is in the URI**, while whether the server allows retrying depends on the job state, authorization, and API contract. Even without a body, the request can modify data or execute a task.

## 4. Example 1 — Complete Program Inspecting Requests, Without Network

To observe the difference between builders without calling a real server, create the file **`NoBodyRequestDemo.java`**:

```java
import java.net.URI;
import java.net.http.HttpRequest;

public class NoBodyRequestDemo {
    private static void describe(String label, HttpRequest request) {
        boolean hasPublisher = request.bodyPublisher().isPresent();
        String detail = hasPublisher
                ? "publisher=" + request.bodyPublisher()
                        .get().contentLength()
                : "publisher=absent";

        System.out.println(label + " method="
                + request.method() + " " + detail);
    }

    public static void main(String[] args) {
        URI uri = URI.create("https://example.invalid/items/7");

        HttpRequest get = HttpRequest.newBuilder(uri)
                .GET()
                .build();

        HttpRequest delete = HttpRequest.newBuilder(uri)
                .DELETE()
                .build();

        HttpRequest post = HttpRequest.newBuilder(uri)
                .POST(HttpRequest.BodyPublishers.noBody())
                .build();

        HttpRequest put = HttpRequest.newBuilder(uri)
                .PUT(HttpRequest.BodyPublishers.noBody())
                .build();

        HttpRequest patch = HttpRequest.newBuilder(uri)
                .method("PATCH", HttpRequest.BodyPublishers.noBody())
                .build();

        HttpRequest head = HttpRequest.newBuilder(uri)
                .method("HEAD", HttpRequest.BodyPublishers.noBody())
                .build();

        describe("GET", get);
        describe("DELETE", delete);
        describe("POST", post);
        describe("PUT", put);
        describe("PATCH", patch);
        describe("HEAD", head);

        System.out.println("No-body length: " +
                HttpRequest.BodyPublishers.noBody().contentLength());
        System.out.println("Empty-string length: " +
                HttpRequest.BodyPublishers.ofString("").contentLength());
    }
}
```

Compile using a compiler that supports Java 11 level:

```sh
javac --release 11 -encoding UTF-8 NoBodyRequestDemo.java
java NoBodyRequestDemo
```

**Stdout with the standard JDK HTTP Client:**

```text
GET method=GET publisher=absent
DELETE method=DELETE publisher=absent
POST method=POST publisher=0
PUT method=PUT publisher=0
PATCH method=PATCH publisher=0
HEAD method=HEAD publisher=0
No-body length: 0
Empty-string length: 0
```

Line-by-line explanation:

1. `GET()` and `DELETE()` set the method without requiring you to declare a `BodyPublisher`, so `bodyPublisher()` on those requests may return `Optional.empty()`; the program prints `publisher=absent`.
2. `POST(noBody())`, `PUT(noBody())`, and `method(..., noBody())` set **a specific publisher**, and that publisher has `contentLength() == 0`.
3. `noBody()` and `ofString("")` both report a body length of **0 bytes**. A value of 0 is **not sufficient** to conclude whether they produce different HTTP headers when actually sending the request.
4. This demo **only builds requests and performs no I/O**. The domain `example.invalid` intentionally does not point to a reachable API, giving the lesson deterministic output.

### `bodyPublisher()` Returns an `Optional`

`HttpRequest.bodyPublisher()` has the type:

```java
Optional<HttpRequest.BodyPublisher>
```

It indicates whether the request has a **publisher configured**. This is not a way to check whether the server received a body, whether the HTTP client sent the request, or whether a `Content-Length` header appeared on the wire. Separate three questions:

- **Was a publisher attached to the builder?** Check `bodyPublisher().isPresent()`.
- **How many bytes does the publisher intend to emit?** Check `contentLength()` if present.
- **What request did the server actually receive?** Integrate with a test server, trace HTTP traffic, or check appropriate logs.

Do not call `request.bodyPublisher().get()` when the `Optional` might be empty, as that throws `NoSuchElementException`. The example above checks `isPresent()` first.

## 5. How Do `noBody()`, `ofString("")`, and `null` Differ?

| Expression | Author's intent | Publisher length | Recommendation |
| --- | --- | ---: | --- |
| `BodyPublishers.noBody()` | **No request content** | 0 | Preferred when the endpoint genuinely takes no body |
| `BodyPublishers.ofString("")` | Has an **empty string representation** | 0 | Use when the contract specifies sending an empty string payload |
| `BodyPublishers.ofByteArray(new byte[0])` | Has a 0-length binary representation | 0 | Use if the semantics of an empty binary payload need to be expressed |
| `BodyPublishers.ofString("{}")` | Empty JSON object as a string | 2 UTF-8 bytes | **Not** equivalent to no body; `{}` is valid data |
| `BodyPublishers.ofString("null")` | Text containing the word `null` | 4 UTF-8 bytes | Also **not** equivalent to an empty body |
| `POST(null)` | Cannot create a valid publisher | N/A | Do not use; the publisher parameter must be non-null |

**Note on semantic limits:** at the HTTP message level, a 0-byte representation and emitting no payload bytes can look identical in many situations. The distinction here is primarily about **intent and API contract**. Do not assume every server can distinguish between these cases solely based on which Java method constructed the request. Test against the real system if the contract distinguishes between "absent body" and "empty body".

### Why Not Use `"{}"` Instead of `noBody()`?

An API accepting `POST /tasks/7/run` with **no body** may reject a request carrying `{}` because the endpoint does not define a JSON schema. Conversely, another endpoint might require a valid JSON object, which could be `{}`. Choose the publisher according to the **endpoint contract**, not by gut feeling such as "POST always has JSON" or "send `{}` for an empty POST just to be safe".

When using `noBody()` without sending a representation, you usually **do not need to set `Content-Type: application/json`**, because there is no JSON body to describe. An `Accept: application/json` header may still be needed if you want a JSON **response**. Some APIs require specific headers even with an empty body; follow the documentation of that specific API.

## 6. Example 2 — Sending an HTTP POST Without a Body to a Local Server

To observe a real request without depending on external services, the program below opens an HTTP/1.1 server **only on loopback `127.0.0.1`**, receives one request, and returns `204 No Content`. The server uses standard Java SE socket APIs; this code is a **minimal test**, not a full production HTTP server.

Create the file **`LocalNoBodyRoundTrip.java`**:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class LocalNoBodyRoundTrip {
    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getByName("127.0.0.1");

        try (ServerSocket listener =
                     new ServerSocket(0, 1, loopback)) {

            ExecutorService executor =
                    Executors.newSingleThreadExecutor();

            try {
                Future<String> requestLine = executor.submit(() -> {
                    try (Socket socket = listener.accept()) {
                        socket.setSoTimeout(3000);
                        BufferedReader reader = new BufferedReader(
                                new InputStreamReader(
                                        socket.getInputStream(),
                                        StandardCharsets.US_ASCII));

                        String firstLine = reader.readLine();
                        if (firstLine == null) {
                            throw new IllegalStateException(
                                    "Missing request line");
                        }

                        String line;
                        while ((line = reader.readLine()) != null
                                && !line.isEmpty()) {
                            // Consume HTTP request headers.
                        }

                        byte[] reply = (
                                "HTTP/1.1 204 No Content\r\n" +
                                "Content-Length: 0\r\n" +
                                "Connection: close\r\n" +
                                "\r\n")
                                .getBytes(StandardCharsets.US_ASCII);
                        socket.getOutputStream().write(reply);
                        socket.getOutputStream().flush();
                        return firstLine;
                    }
                });

                URI uri = URI.create(
                        "http://127.0.0.1:"
                                + listener.getLocalPort()
                                + "/tasks/7/run");

                HttpRequest request = HttpRequest.newBuilder(uri)
                        .timeout(Duration.ofSeconds(3))
                        .POST(HttpRequest.BodyPublishers.noBody())
                        .build();

                HttpClient client = HttpClient.newBuilder()
                        .version(HttpClient.Version.HTTP_1_1)
                        .connectTimeout(Duration.ofSeconds(2))
                        .build();

                HttpResponse<Void> response = client.send(
                        request, HttpResponse.BodyHandlers.discarding());

                System.out.println("Method: " + request.method());
                System.out.println("Request-body bytes: " +
                        request.bodyPublisher().get().contentLength());
                System.out.println("Server saw: " +
                        requestLine.get(3, TimeUnit.SECONDS));
                System.out.println("Response status: " +
                        response.statusCode());

            } finally {
                executor.shutdownNow();
            }
        }
    }
}
```

Compile and run:

```sh
javac --release 11 -encoding UTF-8 LocalNoBodyRoundTrip.java
java LocalNoBodyRoundTrip
```

**Successful stdout when the OS permits loopback HTTP:**

```text
Method: POST
Request-body bytes: 0
Server saw: POST /tasks/7/run HTTP/1.1
Response status: 204
```

Analysis:

1. `ServerSocket(0, 1, loopback)` picks an OS-assigned free port and listens only on the loopback address, without needing to know a specific port beforehand.
2. The server thread reads the **request line and HTTP headers** up to the blank line; because this is `POST(noBody())`, there are no body bytes to process.
3. `HttpClient.Version.HTTP_1_1` is selected so the simple server can observe a standard HTTP/1.1 request line. Other HTTP versions have their own framing, unsuitable for this very minimal test parser.
4. `request.bodyPublisher().get().contentLength()` returns 0 because `noBody()` was explicitly attached.
5. The server sends status `204` with an empty response body; the client reads using `BodyHandlers.discarding()`, so the result type is `HttpResponse<Void>`.
6. The request is still a **POST**; the server receives the path `/tasks/7/run` and can apply its own business logic.

The program requires no Internet, external DNS, or API account. However, OS/container security policies may block opening a loopback port; in that case the program may throw an I/O error instead of printing four lines. The example primarily illustrates the boundary between **request body** and **response body**; the socket parser here does not handle chunking, TLS, multiple requests, or all protocol cases, so do not use it as a production server.

### Sending a Request Without Caring About the Response Body

In the program above:

```java
HttpResponse<Void> response =
        client.send(request, HttpResponse.BodyHandlers.discarding());
```

This means: **still receive the HTTP response and status**, but do not retain the response body as a `String` or byte array.

If the API returns errors with a body containing an error code that needs parsing, do not blindly use `discarding()` for all statuses. Choose an appropriate `BodyHandler`, inspect `statusCode()`, and bound the amount of response body received. `noBody()` on the request side **does not force** the response side to be empty.

## 7. HTTP Method and Business Contract Still Matter

A request without a body still has an **HTTP method**, **URI**, **query parameters**, **headers**, and **effects**. For example:

```text
GET    /items/7                 -> view item
DELETE /items/7                 -> delete item (if permitted)
POST   /jobs/7/retry            -> request job retry
POST   /payments/7/capture      -> financial operation, has side effects
HEAD   /items/7                 -> retrieve metadata over HTTP
```

These are **routing examples only**, not a universal standard across all systems.

- **GET** in HTTP semantics is a data retrieval method. Use `builder.GET()` unless the contract has a special requirement. Do not use GET to trigger arbitrary side effects.
- **DELETE** identifies the resource to delete via URI; `builder.DELETE()` is convenient when there is no request payload. Whether DELETE is truly idempotent at the system level must be understood according to the contract and server behavior.
- **POST** can lack a body and still invoke an operation with side effects, so do not automatically retry without an appropriate idempotency mechanism.
- **PUT** usually sends a new representation of a resource. Use `PUT(noBody())` only when the endpoint truly defines an empty request; many APIs will reject it with `400`, `411`, `415`, or `422` depending on the contract.
- **PATCH** normally carries an update document. `method("PATCH", noBody())` is valid builder syntax, but only makes sense if the API actually permits a bodyless patch.
- **HEAD** is defined to retrieve resource metadata without a content body in the response. Java 11 can call `method("HEAD", noBody())`; do not confuse it with the `Builder.HEAD()` JDK API added later.

**Core point:** `BodyPublishers.noBody()` only states **send no request content**. Whether the request has business meaning or gets rejected is decided by the server and integration contract.

### Status Must Be Checked Separately

`HttpClient.send(...)` does not automatically throw an `IOException` when the server returns status `400` or `503`. It can return an `HttpResponse<T>` containing that status. Example snippet inside a method:

```java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

if (response.statusCode() == 204) {
    // Operation succeeded, response has no content body.
} else if (response.statusCode() >= 200
        && response.statusCode() < 300) {
    // Succeeded per contract, process response if needed.
} else {
    // Interpret error per API docs, do not treat as IOException.
}
```

This snippet requires `client` and `request` variables, `HttpResponse` and `StandardCharsets` imports, as well as handling `IOException`/`InterruptedException` from `send`; **it is not a standalone program**. Status `202 Accepted` may indicate the server only accepted the task and **has not finished it yet**; do not automatically equate every 2xx with a final result.

## 8. Which Headers Are Still Needed When There Is No Body?

Having no payload does not mean omitting all headers. Depending on the API, you may need:

| Header | May be needed with `noBody()`? | Purpose |
| --- | --- | --- |
| `Authorization` | **Yes**, if endpoint requires it | Proves permission to invoke the operation |
| `Accept` | **Yes** | Desired format of the **response** |
| `If-Match` | **Yes** | Precondition to help avoid operating on a stale resource version |
| `Idempotency-Key` | **Yes** if API supports it | Helps the server recognize repeated calls of an operation with side effects |
| `X-Request-ID` or trace ID | **Yes** if policy requires it | Tracks requests across systems |
| `Content-Type` | Usually **not needed** when there is no representation | Describes the media type of the **request body** if present |
| `Content-Length` | Managed by the HTTP Client per protocol | Should not be manually set to "force" an empty body; many headers are restricted from manual setting |

Do not put access tokens in the URL query if avoidable, as URLs may appear in logs, history, and monitoring systems. Do not log full headers containing secrets. Configure access control and TLS per application policy.

### `Content-Length: 0` Is Not the Only Contract

`BodyPublisher.contentLength() == 0` is Java-side information. It **does not guarantee** that raw HTTP on the wire must always display an exact `Content-Length: 0` line; it can vary by method, protocol, and implementation. Over HTTP/2, requests are not represented as an equivalent sequence of HTTP/1.1 lines.

If a server or proxy behaves specially when the `Content-Length` header is **absent** versus set to 0, write an **integration/contract test** that inspects the request on the server side; do not infer it from `HttpRequest.bodyPublisher()`.

## 9. Further Comparison of Available `BodyPublishers`

| Factory | Content sent | Suitable scenario |
| --- | --- | --- |
| **`noBody()`** | Emits no request content | Request requires no body |
| `ofString("hello")` | UTF-8 bytes of the string | Small text/JSON body |
| `ofString(json, StandardCharsets.UTF_8)` | Bytes in a specific charset | Avoid relying on default charset assumptions |
| `ofByteArray(bytes)` | Bytes in the array | Existing binary payload |
| `ofFile(path)` | Data from file | Sending a file when API allows, requires managing file/permissions |
| `ofInputStream(supplier)` | Data read from stream | Large/streaming body, handling resend capability |
| `fromPublisher(flowPublisher)` | Reactive data source | Integrating a `Flow.Publisher` pipeline per contract |

All factories in the table belong to the `HttpRequest.BodyPublishers` API usable in Java 11. The choice depends on the **data to send** and the **server contract**. `noBody()` is not a "shortcut" to replace every publisher that carries data.

**When is `ofString("")` needed?** When the endpoint requires **an empty string representation**. If the endpoint simply states "no request body", `noBody()` expresses intent more clearly. If the endpoint expects an empty JSON object, you must send `{}` with an appropriate media type rather than substituting `noBody()`.

**When should an empty publisher not be used?** When a POST/PUT/PATCH endpoint requires mandatory metadata in JSON, multipart, or binary bytes. Sending `noBody()` in that case may cause the server to reject the request or execute unintended behavior.

## 10. Using `noBody()` in Services and Adapters

In a layered application, a common boundary is:

```text
Application service
     |
     v
Business gateway ("retryJob")
     |
     v
HTTP adapter (path, method, auth, status)
     |
     v
HttpClient + HttpRequest.BodyPublishers.noBody()
     |
     v
External API
```

Business code can call:

```java
retryJobGateway.retry(jobId);
```

This is an **illustrative line of code**, not a standalone program. The domain layer does not need to know whether the underlying operation uses `POST(noBody())` or another communication API.

Example of a small HTTP adapter:

```java
public final class RetryJobHttpGateway {
    private final HttpClient client;
    private final URI baseUri;

    public RetryJobHttpGateway(HttpClient client, URI baseUri) {
        this.client = client;
        this.baseUri = baseUri;
    }

    public boolean retry(long jobId)
            throws IOException, InterruptedException {
        if (jobId <= 0) {
            throw new IllegalArgumentException("Invalid jobId");
        }

        URI target = baseUri.resolve("jobs/" + jobId + "/retry");
        HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(5))
                .POST(HttpRequest.BodyPublishers.noBody())
                .build();

        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());

        return response.statusCode() == 202;
    }
}
```

This is an **illustrative class**, omitting imports (requires `IOException`, `URI`, `HttpClient`, `HttpRequest`, `HttpResponse`, `Duration`) or an application with `main`; it also needs a policy for handling other HTTP statuses. The `boolean` in the example only means "the server returned `202`", **not** a guarantee that the job has finished running.

The HTTP adapter layer is where you decide which endpoints use `noBody`, which send JSON, and how to interpret statuses. Do not place these transport details inside entities or business rules.

## 11. Asynchronous Requests with `sendAsync`

The same bodyless `HttpRequest` can be sent asynchronously:

```java
CompletableFuture<HttpResponse<Void>> result =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.discarding());
```

This is a snippet inside a method, requiring imports for `CompletableFuture` and `HttpResponse`. In Java 11, `sendAsync` returns `CompletableFuture<HttpResponse<T>>`; the body publisher on the request side is still `noBody()`.

When checking the result:

```java
result.thenApply(HttpResponse::statusCode)
      .thenAccept(code -> {
          if (code == 202) {
              System.out.println("Accepted");
          } else {
              System.out.println("HTTP status: " + code);
          }
      });
```

This is also an **illustrative snippet**, without a step keeping the program waiting for the future to complete and without handling exceptional states. In real applications, asynchronous errors must be handled with `handle`, `whenComplete`, or an appropriate mechanism; do not look solely at `thenAccept` and assume every request always completes successfully.

**Distinguishing errors:**

- Codes `400`, `401`, `404`, `409`, `429`, `503` are **HTTP statuses**, to be interpreted per endpoint.
- DNS, connection, TLS, timeout, or response-reading errors can cause `send` to throw `IOException` or cause the `sendAsync` future to complete exceptionally.
- `send` can throw `InterruptedException`; if caught and wrapped into another error type, you should usually call `Thread.currentThread().interrupt()` before propagating.
- `noBody()` does not prevent connection errors, authorization failures, timeouts, or invalid response data.

## 12. Retry, Idempotency, and Business Consequences

A `POST(noBody())` request can trigger an operation with side effects such as retrying a job, processing a payment, sending an email, or changing state. Therefore, **having no body does not mean the operation is harmless**.

Suppose a client sends a POST to trigger an action, but the connection drops before receiving the response. There are at least two possibilities: the server has not processed it yet, or the server already processed it and the response was lost. Automatically resending could **execute it twice**.

A robust design needs to determine:

1. Is the endpoint idempotent? Does repeating the same request cause additional side effects?
2. Does the API support `Idempotency-Key`, version preconditions, request IDs, or status polling for results?
3. Which HTTP statuses/network errors are safe to retry? Is there a `Retry-After` header on `429` or `503`?
4. What are the limits on **retry attempts, total deadline**, and concurrent requests?
5. If the server accepted the request without finishing (`202`), where will the application check its status?

Place retries in the adapter/gateway or orchestration layer that understands the operation; **do not** blindly retry every `POST(noBody())`. `DELETE()` can also involve side effects, especially when external systems do not guarantee strict adherence to HTTP semantics.

## 13. Testing Bodyless Request Behavior

A good test suite splits into two layers:

### Fast, Network-Free Tests

Use `NoBodyRequestDemo` or an equivalent unit test to verify:

- `request.method()` equals the expected method.
- `request.uri()` matches the endpoint.
- Headers set by the adapter are correct.
- For `POST(noBody())`, `bodyPublisher()` is present and `contentLength() == 0`.
- The application handles `202`, `204`, `4xx`/`5xx` per contract.

These tests do not prove the request reached the server or that headers on the wire match expectations.

### Integration Tests with a Test HTTP Server

Use a local server like `LocalNoBodyRoundTrip` or a project-supported mock HTTP server to verify:

- HTTP method and URI actually received.
- Request has no content bytes.
- Auth and headers are handled as expected.
- Response status, timeouts, and connection errors.
- HTTP/1.1/HTTP/2 if the system requires both.
- Operations with side effects have duplicate-processing protection on retry.

For production APIs, prefer local integration/contract tests with test data and controlled environments; do not make every unit test depend on live services or sensitive tokens.

## 14. Common Mistakes and How to Fix Them

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Calling `POST()` with no arguments like `GET()` | Java 11 `POST` requires a `BodyPublisher` | Use `POST(BodyPublishers.noBody())` |
| Passing `null` to represent no body | Publisher must be a valid object | Use `BodyPublishers.noBody()` |
| Using `ofString("{}")` for every empty POST | `{}` is still a JSON payload | Choose according to the API contract |
| Assuming `noBody()` automatically sets all right headers | The API only guarantees the publisher emits no content | Set required headers; verify wire format with integration tests |
| Treating `noBody()` and `BodyHandlers.discarding()` as the same | One belongs to the request, the other to the response | Distinguish outbound and inbound directions |
| Calling `request.bodyPublisher().get()` on GET | The `Optional` may be empty | Check `isPresent()` or use `map`/`orElse` |
| Using `Builder.HEAD()` and compiling with `--release 11` | `HEAD()` was added after Java 11 | Use `method("HEAD", noBody())` |
| Assuming `POST(noBody())` is a read-only operation | Method can still have side effects per contract | Evaluate idempotency, authorization, and retries |
| Ignoring status because response has no body | Errors like `401`, `409`, `503` can still occur | Check `response.statusCode()` |
| Assuming `Content-Length` always has one fixed header form | Wire formatting is decided by client/protocol | Use server-side tests if the contract requires it |
| Setting `Content-Type: application/json` without a payload | Can cause misinterpretation of representation | Only set when the contract requires it |
| Not setting timeouts | Request can hang indefinitely | Set appropriate timeout, deadline, and cancellation policy |
| Logging URLs/tokens on bodyless POST | URLs/headers can still be sensitive | Redact or avoid logging secrets |
| Thinking a 0-length publisher prevents a large response body | Response is handled by a separate `BodyHandler` | Bound response body size if input is untrusted |
| Testing by inspecting request and claiming server received it | No network I/O occurred | Verify further with local integration tests |

## 15. Practice Exercises

**Exercise 1 — Distinguish requests.** Run `NoBodyRequestDemo.java`. Explain why `GET()`/`DELETE()` do not require passing a publisher, while `POST()` and `PUT()` require a publisher. Explain why `POST(noBody())` and `POST(ofString(""))` both have a body length of 0 but express different intents.

**Exercise 2 — Right method, right contract.** Suppose an endpoint requires `POST /tasks/15/start` with **no body**, returning `202 Accepted`. Write an `HttpRequest` using `POST(noBody())`, setting a timeout and necessary `Accept` header. Explain why you should not send `{}` if the API does not expect JSON.

**Exercise 3 — HEAD on Java 11.** Write a HEAD request compatible with `--release 11` and use `BodyHandlers.discarding()` for the response. Explain why `HttpRequest.Builder.HEAD()` is not used in a Java 11 exercise.

**Exercise 4 — Practical loopback.** Run `LocalNoBodyRoundTrip.java`. Read the request line and status `204`; try changing the method from `POST` to `PUT`. The demo server may still return `204` because the simple server does not validate the method, whereas in production a server must validate methods and policies.

**Exercise 5 — Separate response.** An endpoint accepts `POST(noBody())` but returns JSON `{"jobId":"7","status":"queued"}`. Choose `BodyHandlers.ofString(UTF_8)` to receive the body, and check the status before parsing JSON. Explain why `noBody()` does not prevent the response from having content.

**Exercise 6 — Safe retry.** Suppose `POST(noBody())` triggers sending an email; the client times out after the server already processed it. Propose an idempotency key or status-checking mechanism before retrying. Explain why an empty body does not make an operation automatically idempotent.

### Completion Checklist

- [ ] Know that `BodyPublishers.noBody()` belongs to Java 11's `java.net.http` API and returns a `BodyPublisher` emitting no request content.
- [ ] Can construct `POST(noBody())`, `PUT(noBody())`, `method("PATCH", noBody())` when the contract permits.
- [ ] Know that `GET()` and `DELETE()` do not require a publisher; `HEAD` in Java 11 is written via `method("HEAD", noBody())`.
- [ ] Distinguish request `BodyPublisher` from response `BodyHandler`.
- [ ] Correctly read `bodyPublisher()` as an `Optional` and `noBody()`'s `contentLength() == 0`.
- [ ] Do not infer exact wire headers solely from `contentLength()`.
- [ ] Distinguish no body, empty string, and JSON `{}`.
- [ ] Verify status, timeouts, retries, idempotency, and security when sending requests.
- [ ] Compile examples with a compiler supporting `--release 11` on an actively maintained JDK.

## 16. Official References

1. [Java SE 11 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html) — `noBody()`, `ofString`, `ofByteArray`, `ofFile`, `fromPublisher`.
2. [Java SE 11 — HttpRequest.BodyPublisher](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html) — `contentLength()`, `Flow.Publisher<ByteBuffer>`, and empty body semantics.
3. [Java SE 11 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html) — `GET`, `DELETE`, `POST`, `PUT`, and `method`.
4. [Java SE 11 — HttpRequest](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html) — `method()`, `uri()`, `bodyPublisher()`, and timeout.
5. [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html) — `send`, `sendAsync`, connections, and configuration.
6. [Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — `discarding()`, `ofString`, and response handling.
7. [Java SE 25 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html) — API continues to be present in current LTS JDK releases.

**Guiding principle:** when an HTTP contract requires **no request body**, `HttpRequest.BodyPublishers.noBody()` is the clear choice for builders requiring a publisher. It **does not determine the method, headers, HTTP status, or response body**; the full effect and validity of the request still depend on the URI, method, authorization, and server contract.