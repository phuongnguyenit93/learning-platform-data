# statusCode, headers, uri, request, and version in HTTP Response (Java 11+)

## 1. What does HttpResponse tell us besides the returned body?

When calling an HTTP API, an application needs to know more than the JSON string or file content returned by the server. An HTTP response has a **status code**, **headers**, **final URI**, **request associated with the response**, **actual HTTP protocol version**, and **body**.

Since **Java 11**, the standard HTTP Client resides in module `java.net.http`. When sending a request with `HttpClient.send(...)` or `sendAsync(...)`, the result is an `HttpResponse<T>` object:

```java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
```

This is an **illustrative code snippet** placed inside a method that declares or handles `IOException` and `InterruptedException`, with `client`, `request`, and the corresponding imports already present. `BodyHandlers.ofString(UTF_8)` chooses how to read the **body** into a `String`. It does **not** determine the status, headers, or version returned by the server.

Five essential accessors to master:

| API | Return type | Meaning |
| --- | --- | --- |
| `response.statusCode()` | `int` | HTTP status code of the response, e.g., 200, 302, 404, or 500. |
| `response.headers()` | `HttpHeaders` | Response header collection, supporting lookup by name and retrieving values. |
| `response.uri()` | `URI` | URI of the request this response corresponds to; **may be the final URI after redirects**. |
| `response.request()` | `HttpRequest` | Request associated with the response; **may differ from the initial request** if redirected. |
| `response.version()` | `HttpClient.Version` | HTTP version used for that response, such as `HTTP_1_1` or `HTTP_2`. |

Besides the five main accessors, `body()` returns type `T` according to the `BodyHandler`; `previousResponse()` provides metadata of the prior response if there was a redirect chain; `sslSession()` can provide TLS information when applicable.

**Point to remember:** `HttpResponse<T>` is the result of a **received HTTP exchange**, not a guarantee that the business operation succeeded. Status 404/500 can still return a normal `HttpResponse`. Meanwhile, DNS, TLS, timeout, or I/O errors can cause `send` to throw an exception instead of returning a response.

## 2. statusCode(): distinguishing HTTP responses from transport errors

### 2.1. Status code groups

`response.statusCode()` returns the integer the server uses to describe the HTTP protocol outcome. Common groups:

| Group | Examples | Meaning and typical handling |
| --- | --- | --- |
| `1xx` | 100 Continue | Provisional information during HTTP processing; not treated as a completed business result. |
| `2xx` | 200 OK, 201 Created, 204 No Content | Request was processed successfully according to the semantics of the specific code. |
| `3xx` | 301, 302, 303, 307, 308 | Redirection or location/cache-related status. May be followed automatically by the client depending on configuration. |
| `4xx` | 400, 401, 403, 404, 409, 429 | Issue with the request, permissions, resource, or rate limit; consult the API contract. |
| `5xx` | 500, 502, 503, 504 | Server or intermediary failed to fulfill the request as expected. |

Not every `2xx` has a body: `204 No Content` is typically used when there is **no response content**. `201` may indicate a newly created resource and include a `Location` header. Do not assume every `200` is valid JSON or every `204` must have a `String` containing content.

For APIs where success is defined by the `2xx` group:

```java
int status = response.statusCode();
if (status >= 200 && status < 300) {
    // Handle success cases according to the endpoint contract.
} else if (status == 404) {
    // Resource not found.
} else if (status == 429) {
    // Rate limited: apply the API's retry/backoff policy.
} else {
    // Handle remaining status codes.
}
```

This is an illustrative snippet inside a method that already has `response`. Classifying by range is a first step; **business meaning** must come from endpoint documentation: 202 may indicate incomplete processing, 206 is partial content, and 304 is not a response with a full body.

### 2.2. Status 404/500 does not automatically throw IOException

Suppose the server responds validly:

```http
HTTP/1.1 404 Not Found
Content-Type: text/plain; charset=utf-8

not found
```

When `client.send(...)` receives this response and the body handler processes the content, the call can complete normally:

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

System.out.println(response.statusCode()); // 404
System.out.println(response.body());       // not found
```

Conversely, connection loss, TLS certificate errors, timeouts, or cancellation/interruption can prevent a complete `HttpResponse` from being available to inspect status. Therefore, **do not use `catch(IOException)` as a substitute for checking the HTTP status code**.

Some other HTTP frameworks may automatically throw exceptions for 4xx/5xx, but that is not the default behavior of **`java.net.http.HttpClient`** when using standard body handlers.

### 2.3. Redirects can make the final status differ from intermediate statuses

If the client is configured to follow redirects:

```text
GET /start
     |
     v
HTTP 302  Location: /final
     |
     v
GET /final
     |
     v
HTTP 200
```

`response.statusCode()` for the initial send can be **200** (the final response), not 302. To inspect previous responses caused by redirects, use `response.previousResponse()` and walk the previous-response chain when needed.

Conversely, if the client **does not follow redirects** (for example `followRedirects(HttpClient.Redirect.NEVER)`), the 302 response can be returned directly to the caller. That is a client configuration choice, not a bug in reading status.

## 3. headers(): reading HTTP metadata properly

`response.headers()` returns `HttpHeaders`. This object supports common APIs:

```java
HttpHeaders headers = response.headers();

Optional<String> contentType = headers.firstValue("Content-Type");
List<String> tags = headers.allValues("X-Tag");
OptionalLong contentLength = headers.firstValueAsLong("Content-Length");
Map<String, List<String>> all = headers.map();
```

This is an **illustrative snippet** inside a method and requires importing `java.net.http.HttpHeaders`, `java.util.Optional`, `OptionalLong`, `List`, and `Map`. `HttpHeaders` is an **unmodifiable** view of response headers; to change outgoing request behavior, configure `HttpRequest`, rather than mutating the map from `response.headers()`.

### 3.1. Case-insensitive lookup on header names

HTTP header names are case-insensitive. Therefore:

```java
response.headers().firstValue("content-type");
response.headers().firstValue("Content-Type");
response.headers().firstValue("CONTENT-TYPE");
```

all look up the same header name semantically. This differs from the **values** of many headers, which must be parsed according to each header's own rules.

Do not write code requiring the names returned by `headers.map()` to preserve the exact casing sent by the server. When you need a specific header, `firstValue("...")` or `allValues("...")` is clearer than manually iterating the map and comparing keys with case-sensitive `String.equals`.

### 3.2. Headers can be absent or have multiple values

`firstValue(name)` returns `Optional<String>`; if the header is absent, the result is `Optional.empty()`. Safe usage:

```java
String type = response.headers()
        .firstValue("Content-Type")
        .orElse("(missing)");

List<String> values = response.headers()
        .allValues("Set-Cookie");
```

This snippet illustrates usage on an existing `response`. For multi-valued headers, **`firstValue` retrieves only one value**, not an inspection of all headers. `allValues` returns the list of values represented by the API; depending on the header's rules, a single value may contain a comma-separated list. **Do not split every header on commas mechanically**, especially headers like `Set-Cookie` which have their own syntax.

`firstValueAsLong(name)` is appropriate when a header value should be interpreted as an integer (for example `Content-Length` if the server actually supplies it). Do not assume `Content-Length` is always present: HTTP can transmit bodies via mechanisms that do not declare length upfront; for compressed content, `Content-Length` also does not indicate the decompressed data size.

### 3.3. Headers must be interpreted per the API contract

Commonly useful fields:

| Header | Example | How to interpret |
| --- | --- | --- |
| `Content-Type` | `application/json` | Media type of the **response body**; does not prove valid JSON. |
| `Content-Type` | `text/plain; charset=utf-8` | Text along with charset info if the media type defines that parameter. |
| `Location` | `/items/42` | May indicate a new location or redirect target depending on status (201, 3xx, etc.). |
| `Retry-After` | `120` | Suggests wait duration in an allowed format; may appear with 429/503. |
| `ETag` | `"v12"` | Value for conditional requests/caching; not a security signature. |
| `Content-Length` | `15` | Length of representation in bytes when the header is used. |
| `Cache-Control` | `max-age=60` | Caching directive to be interpreted per HTTP contract. |
| `Content-Encoding` | `gzip` | Indicates content coding applied to the representation, distinct from charset. |

**The response `Content-Type`** does not mean the request sent the same type. For instance, a request may have `Content-Type: application/json`, while the response returns `text/plain` describing an error. Request `Accept` states what the client prefers to receive; the response must still be checked directly.

For sensitive data such as `Set-Cookie` or headers containing authentication info, **do not print or log indiscriminately**; when error observability is needed, record header names and redacted details.

## 4. uri(): the URI associated with the response, especially after redirects

`response.uri()` returns a `java.net.URI` object. When there is no redirect, it is normally the URI from the sent request. If the client **follows redirects automatically**, this URI reflects the **final URI associated with the received response**.

Example:

```java
URI original = URI.create("https://example.com/start");
HttpRequest request = HttpRequest.newBuilder(original).GET().build();

// If the server redirects /start -> /final
// and the redirect policy permits following:
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

URI effective = response.uri(); // may be https://example.com/final
```

This is an **illustrative snippet** assuming the endpoint and redirect actually exist; it is not a self-contained runnable program. Do not use `response.uri()` to conclude that content is safe or that the URI is authorized: **the destination after a redirect may differ from the initial target**.

When comparing:

- `request.uri()` is the URI of the **first request object your code created**.
- `response.uri()` is the URI of the **received response** (possibly the final target after redirects).
- `response.request().uri()` is the URI of the **request accompanying the response**, so it may match the final URI rather than the initial request.

A URI is not a DNS-resolved network address, does not prove server identity, and is not identical to the hostname in a TLS certificate. In environments with restricted destination access, you must combine URL/redirect checks with appropriate network policies.

## 5. request(): the request corresponding to the response

`response.request()` returns the `HttpRequest` associated with the response; its properties can be accessed:

```java
HttpRequest returnedRequest = response.request();
String method = returnedRequest.method();
URI sentTo = returnedRequest.uri();
Optional<Duration> timeout = returnedRequest.timeout();
HttpHeaders requestHeaders = returnedRequest.headers();
```

This is an illustrative snippet inside a method; import the corresponding types.

**Not necessarily the same object as the initial `request`.** If redirects occurred, the HTTP client may create intermediate or final requests; `response.request()` corresponds to the final response. Moreover, redirects for HTTP methods such as POST have specific rules for 301/302/303/307/308 and client policies; **do not assume method/body remain unchanged across every redirect**.

An application wanting strict control over redirects can disable automatic following:

```java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

In that mode, the caller inspects 3xx statuses and `Location`, evaluating the new target before issuing the next request. When redirects are followed automatically, use `previousResponse()` if you need to trace the redirect chain.

**Do not treat `response.request().headers()` as a capture of the exact HTTP bytes sent on the wire.** Headers added by the library/infrastructure or low-level transport details are not necessarily reflected as on-the-wire packets. The request property is for inspecting the configuration/logic of the request tied to the response.

## 6. version(): the actual protocol used

`response.version()` returns an `HttpClient.Version` value:

- `HttpClient.Version.HTTP_1_1`.
- `HttpClient.Version.HTTP_2`.

Read it directly:

```java
System.out.println(response.version());
```

Common misconception:

```java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .build();
```

`version(HTTP_2)` is the **preferred** version for the client; it does not guarantee every server, proxy, or connection will actually use HTTP/2. With a server that only supports HTTP/1.1, the library may use HTTP/1.1 depending on conditions. Check `response.version()` when you need to know accurately which protocol handled the response.

The actual HTTP version can affect multiplexing behavior, framing, headers, and performance observability. However, **you must not infer data quality, security, or correctness solely from `HTTP_2`**. HTTPS/TLS, authentication, and response semantics are separate concerns.

When running the example in section 8, the program configures `HTTP_1_1` so the demo results are **deterministic** without depending on HTTP/2 negotiation with public endpoints.

## 7. previousResponse(): inspecting the redirect chain

Beyond the five main items in the topic, `previousResponse()` is an important supporting API for understanding why `statusCode()`, `uri()`, and `request()` differ from expectations:

```java
Optional<HttpResponse<String>> previous = response.previousResponse();

previous.ifPresent(prev -> {
    System.out.println(prev.statusCode());
    System.out.println(prev.uri());
});
```

This is an illustrative snippet for an existing `HttpResponse<String> response`; import `java.util.Optional`. If there is a redirect chain, each previous response can itself have its own `previousResponse()`. If none exists, the `Optional` is empty.

**The body of a previous response in this chain is `null` per the contract of `HttpResponse.previousResponse()`.** Do not call `previousResponse().get().body()` to retrieve the HTML page or message from a prior redirect hop. The final response uses `response.body()` produced by the current request's body handler.

Every response in the chain can carry its own status, headers, URI, request, and version. However, do not assume they represent every network attempt, retry, or a complete proxy trace: this is the HTTP response API and prior-response chain according to the Java HTTP Client.

## 8. Complete Java 11+ program: status, headers, redirect, request, and version

The program uses **`java.net.http.HttpClient` as the client** and a local HTTP server on `127.0.0.1` to produce deterministic test data. The server fixture uses `com.sun.net.httpserver.HttpServer` (module `jdk.httpserver` included in the JDK), not the client API of this lesson.

Execution flow:

1. `GET /start` returns `302 Location: /final`.
2. `HttpClient` configured with `Redirect.NORMAL` follows the redirect to `/final`.
3. `/final` returns status `200`, two `X-Tag` header values, and body `"Xin chao Java 11"`.
4. The program prints the response metadata, initial request, final request, and the `302` previous response.
5. Sends an additional `GET /missing` to demonstrate that status `404` is received as an `HttpResponse` rather than throwing an exception automatically.

Save as file **`HttpResponseMetadataDemo.java`**:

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

public class HttpResponseMetadataDemo {
    private static void reply(HttpExchange exchange, int status, String body)
            throws IOException {
        try {
            byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                    .set("Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(status, bytes.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(bytes);
            }
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/start", exchange -> {
            try {
                exchange.getResponseHeaders().set("Location", "/final");
                exchange.sendResponseHeaders(302, -1);
            } finally {
                exchange.close();
            }
        });
        server.createContext("/final", exchange -> {
            exchange.getResponseHeaders().set("X-Demo", "from-final");
            exchange.getResponseHeaders().add("X-Tag", "one");
            exchange.getResponseHeaders().add("X-Tag", "two");
            reply(exchange, 200, "Xin chao Java 11");
        });
        server.createContext("/missing",
                exchange -> reply(exchange, 404, "not found"));
        server.start();

        try {
            URI base = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort());
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3))
                    .followRedirects(HttpClient.Redirect.NORMAL)
                    .build();

            HttpRequest initial = HttpRequest.newBuilder(base.resolve("/start"))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();
            HttpResponse<String> response = client.send(
                    initial, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            System.out.println("status=" + response.statusCode());
            System.out.println("contentType=" + response.headers()
                    .firstValue("content-type").orElse("(missing)"));
            System.out.println("xDemo=" + response.headers()
                    .firstValue("X-DEMO").orElse("(missing)"));
            System.out.println("tagCount=" + response.headers()
                    .allValues("x-tag").size());
            System.out.println("initialPath=" + initial.uri().getPath());
            System.out.println("responsePath=" + response.uri().getPath());
            System.out.println("requestPath=" + response.request().uri().getPath());
            System.out.println("method=" + response.request().method());
            System.out.println("version=" + response.version());
            System.out.println("redirectStatus=" + response.previousResponse()
                    .map(HttpResponse::statusCode).orElse(-1));
            System.out.println("previousBodyNull=" + response.previousResponse()
                    .map(previous -> previous.body() == null).orElse(false));
            System.out.println("body=" + response.body());

            HttpRequest missing = HttpRequest.newBuilder(
                    base.resolve("/missing")).GET().build();
            HttpResponse<String> absent = client.send(
                    missing, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            System.out.println("missingStatus=" + absent.statusCode());
            System.out.println("missingBody=" + absent.body());
        } finally {
            server.stop(0);
        }
    }
}
```

Compile and run with a JDK whose compiler still supports Java 11:

```bash
javac -encoding UTF-8 --release 11 HttpResponseMetadataDemo.java
java HttpResponseMetadataDemo
```

**Actual verified output when run on JDK 24, compiled with `--release 11`:**

```text
status=200
contentType=text/plain; charset=utf-8
xDemo=from-final
tagCount=2
initialPath=/start
responsePath=/final
requestPath=/final
method=GET
version=HTTP_1_1
redirectStatus=302
previousBodyNull=true
body=Xin chao Java 11
missingStatus=404
missingBody=not found
```

### Explaining each important point

- `status=200` is the **final** response code after the redirect; `redirectStatus=302` records the previous response.
- `contentType=...` is looked up using lowercase `content-type`; the result still matches because header names are case-insensitive.
- `xDemo=from-final` is accessed using `X-DEMO`, which differs in casing from what the server set; it is the same header name semantically.
- `tagCount=2` proves `allValues("x-tag")` can collect multiple values for one header.
- `initialPath=/start` is the original request; `responsePath=/final` and `requestPath=/final` show the URI/request of the **final response**.
- `method=GET` reads the method from `response.request()`, rather than guessing from the body type.
- `version=HTTP_1_1` reflects the actual protocol of the response in this fixture.
- `previousBodyNull=true` illustrates the previous-response contract: the prior body is not stored in this response tree.
- `missingStatus=404`, yet `client.send` does not automatically throw `IOException` for an HTTP 404 response; `missingBody` is still readable.

Because the server runs on **loopback** and uses an OS-assigned ephemeral port, the example needs no Internet connection. It is not a production server template. A project that only acts as an HTTP client does not need to import `com.sun.net.httpserver`; in a modular project, the client needs `requires java.net.http;` and this fixture additionally needs `requires jdk.httpserver;`. The example uses the **classpath**, so it can be run with the exact two commands above.

## 9. Using the same metadata when sending asynchronously

`HttpClient.sendAsync(...)` returns `CompletableFuture<HttpResponse<T>>`. When the request succeeds, the **same accessors** are used:

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

future.thenAccept(res -> {
    System.out.println(res.statusCode());
    System.out.println(res.headers().firstValue("Content-Type"));
    System.out.println(res.uri());
    System.out.println(res.request().method());
    System.out.println(res.version());
});
```

This is an **illustrative snippet** inside a method; it requires importing `java.util.concurrent.CompletableFuture` and having `client` and `request`. `sendAsync` does not guarantee that a `thenAccept` callback has completed before subsequent code runs; the application must coordinate the `CompletableFuture` appropriately with the task lifecycle.

Network, timeout, or TLS errors can cause the future to **complete exceptionally**. If calling `join()`, the underlying exception may be wrapped in `CompletionException`; if calling `get()`, it may be wrapped in `ExecutionException`. **HTTP status 404/500 can still complete the future normally**, because a valid response was received.

Do not catch an arbitrary exception and replace it with a client-fabricated status `500`: doing so destroys the ability to distinguish **server sent a response** from **no valid response was received**.

## 10. Controlling timeouts, errors, and resources when reading HTTP responses

A synchronous request typically needs to distinguish:

```java
try {
    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    int status = response.statusCode();
    // Analyze status/headers/body per the application contract.
} catch (java.net.http.HttpConnectTimeoutException e) {
    // Timed out establishing a new connection.
} catch (java.net.http.HttpTimeoutException e) {
    // Timed out waiting for the request's response.
} catch (IOException e) {
    // Other I/O or TLS/connection errors.
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Stop or propagate to the orchestration layer.
}
```

This is an **illustrative snippet** inside a method with `client` and `request`. `HttpConnectTimeoutException` is a subtype of `HttpTimeoutException`, so it must be caught first; also configure `client.connectTimeout(...)` and `request.timeout(...)` as needed.

**Do not confuse status codes with timeouts.** `504 Gateway Timeout` is a status returned by a server/proxy, whereas `HttpTimeoutException` is a local error during request execution.

For large bodies, `BodyHandlers.ofString()` or `ofByteArray()` can hold the entire body in RAM. If the application only needs metadata, choose an appropriate body handler:

- `BodyHandlers.discarding()` when you want to **consume and discard** the body.
- `BodyHandlers.ofInputStream()` when you need streaming reads, to check total bytes, and to **close the stream** after use.
- `BodyHandlers.ofFile(path)` when downloading content to a file, needing resource-limit policies and handling partially written files.

Do not try to judge "the file has finished downloading" merely because response headers arrived. With `ofInputStream`, the body is processed further through the stream, and errors can occur while reading the stream. When memory safety is required, count bytes in the read loop and enforce a size limit before saving/parsing.

## 11. Safety when using URIs, headers, and redirects

### 11.1. Do not trust input URIs and redirect chains

For server-side applications that take a URL from a user and call `HttpClient`, **SSRF** risk is not solved merely by `response.uri()`. You must constrain protocol, host, port, IP/DNS address, and redirects, including the target at every hop. When targets must be strictly restricted, you can use `Redirect.NEVER` and evaluate `Location` before sending the next request.

Do not treat receiving `HTTP_2` or a seemingly valid `Content-Type` as a security guarantee. TLS/hostname verification, network policies, and actual data checks remain necessary.

### 11.2. Do not expose private headers

`headers.map()` may contain `Set-Cookie` and session-related information. Do not log full header maps or URI queries if they might contain tokens or personal data. `response.request()` may also contain headers sent by the application; logging must mask `Authorization`, cookies, and API keys.

### 11.3. Do not rely solely on Content-Type to process content

A response containing `Content-Type: application/json` does not prove the body is valid JSON. To handle it properly, you must:
1. Read `statusCode()`.
2. Inspect `headers()` to determine the actual media type, charset, or content encoding.
3. Bound the size and read the body using the right type.
4. Parse/validate the content against the business schema.
5. Handle errors explicitly without exposing unvalidated data.

Do not parse HTML or file uploads based purely on filename or headers. For JSON and text, choose the charset matching the format/protocol and avoid decoding arbitrary binary bytes into a `String`.

## 12. Common mistakes and fixes

| Misconception | Consequence | Correct usage |
| --- | --- | --- |
| `statusCode() == 200` means all business logic definitely succeeded | Body may violate schema or lack expected data. | Check status **and** content per the API contract. |
| `404` will throw `IOException` | Catch block is skipped; code treats error body as success. | Check `response.statusCode()`. |
| Always calling `response.headers().firstValue(...).get()` | Missing header causes `NoSuchElementException`. | Use `orElse`/`ifPresent` or handle empty `Optional`. |
| Looking up headers with case-sensitive `equals` | May miss headers with different casing. | Use `HttpHeaders` accessors; names are case-insensitive. |
| Taking `firstValue("Set-Cookie")` as all cookies | Header may have multiple values. | Use `allValues` or a proper cookie mechanism. |
| Assuming `Content-Length` always exists | Request/response may use other framing or omit this header. | Use `Optional` and measure actual bytes when needed. |
| `response.uri()` always equals the initial request URI | Redirects can change the URI. | Compare `initial.uri()` with `response.uri()`, check previous responses. |
| `response.request() == initial` is always true | Client may create new requests on redirects. | Use `response.request()` to get the request tied to the response. |
| `response.version()` always equals `client.version()` | The version chosen on the client is only a preference. | Use `response.version()` to know the protocol actually used. |
| `previousResponse().get().body()` reads the redirect body | Previous response body is `null` per the API contract. | Use previous response metadata; final body via `response.body()`. |
| `sendAsync` network error automatically returns status 500 | Future can complete exceptionally without a response. | Distinguish exceptions from `response.statusCode()`. |
| Logging `headers.map()` unfiltered | May leak cookies, tokens, private data. | Log only permitted fields with redaction. |
| Using `ofString` for unbounded content | May exhaust RAM. | Stream, limit bytes, set timeouts, and close resources. |

## 13. Self-practice with answers

**Question 1.** `statusCode()` returns 404, while `client.send(...)` does not throw an exception. Is there a contradiction?

**Answer:** No. 404 is a valid HTTP response carrying a resource error status. `IOException` describes I/O/transport errors and does not automatically represent 4xx/5xx statuses.

**Question 2.** In the redirect example from `/start` to `/final`, why is `response.uri().getPath()` `"/final"`?

**Answer:** Because the client followed the redirect and `response` is the **final** response. The initial request still has `initial.uri().getPath() == "/start"`.

**Question 3.** What is `response.request()` used for? Is it always the same reference as `initial`?

**Answer:** It returns the request associated with the response. On redirects, the client can create a different request, so do not assume the two references or URIs are identical.

**Question 4.** Can header `Content-Type` be looked up with `"content-type"` and `"CONTENT-TYPE"`?

**Answer:** Yes, lookups with `HttpHeaders` are case-insensitive on **header names**. However, the media type value must be interpreted according to its own syntax.

**Question 5.** If header `X-Tag` has two values, does `firstValue("X-Tag")` provide all of them?

**Answer:** No. Use `allValues("X-Tag")` to retrieve the header values represented by the HTTP Client.

**Question 6.** Does configuring `client.version(HTTP_2)` guarantee `response.version() == HTTP_2`?

**Answer:** No. The actual version still depends on server/proxy/connection capabilities; you must read `response.version()`.

**Question 7.** Can `previousResponse()` be used to read the body of a prior 302 response?

**Answer:** No. The previous response API stores related metadata, but the body of a previous response is `null`.

**Question 8.** When `BodyHandlers.ofInputStream()` returns a stream, does having the response mean the body has definitely finished downloading?

**Answer:** No. The caller must read, bound, and close the stream. I/O errors can still occur while reading.

**Question 9.** How do you distinguish status 504 from `HttpTimeoutException`?

**Answer:** 504 is a status inside an `HttpResponse` if returned by a gateway/server; `HttpTimeoutException` occurs in the client when the wait timeout expires, possibly without receiving a complete response.

**Question 10.** If you need to protect a system from redirecting to untrusted destinations, should you rely solely on `response.uri()` after the request is sent?

**Answer:** No. When auto-following redirects, the request to the new destination **has already happened**. You must validate addresses and redirects **before each send**, for example by disabling auto-follow and applying destination validation policies.

## 14. Summary and references

- **`statusCode()`** provides the HTTP code: 2xx, 3xx, 4xx, 5xx are not equivalent to exceptions from the HTTP client.
- **`headers()`** returns `HttpHeaders` for reading metadata; header names are case-insensitive, and headers can be missing or multi-valued.
- **`uri()`** represents the URI associated with the response; after redirects, it may be the **final URI**, not the initial URI.
- **`request()`** returns the `HttpRequest` associated with the response; redirects may cause the final request to differ from the original request.
- **`version()`** gives the actual HTTP version of the response, not a guarantee from the client's preferred version.
- **`previousResponse()`** lets you trace prior redirect responses; previous response bodies are `null` per the contract.
- **`body()`** returns content per the `BodyHandler`; checking status, media type, size, and data validity are separate steps.
- Use the **`java.net.http` APIs of Java 11+** properly, test with a local server, and avoid assuming features added only in later JDKs.

Official API documentation, still applicable:

- [Java SE 11 — HttpResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html).
- [Java SE 11 — HttpHeaders](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpHeaders.html).
- [Java SE 11 — HttpRequest](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html).
- [Java SE 11 — HttpClient and protocol version](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html).
- [Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html).
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).