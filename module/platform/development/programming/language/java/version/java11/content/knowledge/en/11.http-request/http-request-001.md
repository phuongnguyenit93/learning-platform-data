# `HttpRequest.Builder` and the HTTP Request Creation Workflow in Java 11+

## 1. Concept and Objective

Since **Java 11**, Java has provided a standard HTTP Client API in the `java.net.http` module (JEP 321). The **`HttpRequest.Builder`** component is used to configure an HTTP request before packaging it into an `HttpRequest` object:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .GET()
        .build();
```

The snippet above **only creates the request**; it does not connect to the server yet. To send it, use **`HttpClient.send(...)`** or **`HttpClient.sendAsync(...)`** afterward.

Distinguish three responsibilities:

- **`HttpRequest.Builder`:** a **mutable** object for setting the URI, method, headers, body, timeout, and several other options. Configuration methods return the builder itself, enabling *method chaining*.
- **`HttpRequest`:** the built request, which is **immutable** in configuration. It can be used as input for appropriate send calls.
- **`HttpClient`:** the execution engine that connects, sends requests, receives responses, and shares resources. It has **its own `HttpClient.Builder`**, which is not the same type as `HttpRequest.Builder`.

`HttpRequest.Builder` is a supported API in modern JDKs, not a legacy API. This lesson covers the methods **available since Java 11** that remain applicable today.

## 2. Request Creation Workflow: From URI to `build()`

A typical workflow:

1. **Prepare the URI:** a valid target address, usually using `https://...`.
2. **Create the builder:** `HttpRequest.newBuilder(uri)` or `HttpRequest.newBuilder().uri(uri)`.
3. **Configure:** set the HTTP method, request headers, request body if any, request timeout, and options as needed.
4. **Call `build()`:** finalize the configuration into a new `HttpRequest`.
5. **Send when needed:** pass the `HttpRequest` to `HttpClient.send` or `sendAsync` and handle the `HttpResponse`.

GET example:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpRequest get = HttpRequest.newBuilder()
        .uri(URI.create("https://example.com/api/items"))
        .timeout(Duration.ofSeconds(8))
        .header("Accept", "application/json")
        .GET()
        .build();
```

This is an **illustrative snippet** placed inside a method/class with the indicated imports, not a standalone Java file. `GET()` can be omitted because **GET is the default method** when no other method is specified:

```java
HttpRequest alsoGet = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .build();
```

To verify you are not sending the wrong data: `get.method()` returns `"GET"`, `get.uri()` is the configured URI; the request has not been sent merely because `build()` ran.

## 3. Essential Methods of `HttpRequest.Builder`

| Group | Java 11 Method | Effect |
| --- | --- | --- |
| Destination | `uri(URI)` | Sets or replaces the target URI of the request |
| Header | `header(name, value)` | **Adds** a header value without removing existing values of the same name |
| Header | `headers(name1, value1, name2, value2, ...)` | Adds multiple name-value pairs; the number of arguments must be even |
| Header | `setHeader(name, value)` | **Replaces all previous values** of the header with the same name with the new value |
| Method | `GET()`, `DELETE()` | Sets GET or DELETE; these calls do not provide a request body |
| Method and body | `POST(BodyPublisher)`, `PUT(BodyPublisher)` | Sets POST/PUT and the body publisher |
| Custom method | `method(String, BodyPublisher)` | Sets the method and body publisher, e.g., a method permitted by the application/protocol |
| Timing | `timeout(Duration)` | Sets the timeout for the request |
| Protocol | `version(HttpClient.Version)` | Sets the **preferred HTTP version**, without guaranteeing the actual version |
| Before sending body | `expectContinue(boolean)` | Requests handling of the `100 Continue` mechanism before sending the body when appropriate |
| Finalizing configuration | `build()` | Returns **a new `HttpRequest`**, without performing a connection |
| Copying | `copy()` | Creates a **new builder** with the same configuration state as the current builder, which can be modified independently |

A configuration chain typically looks like this:

```java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://example.com/api/items"))
        .header("Accept", "application/json")
        .timeout(Duration.ofSeconds(8))
        .GET()
        .build();
```

**It is not necessary to call every method.** Choosing the URI, headers, method, and body depends on the HTTP API contract. Defaults or other options on `HttpClient` may apply when the builder does not set them.

## 4. HTTP Methods and Request Bodies

### 4.1. GET: The Default Method

```java
HttpRequest get = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .GET()
        .build();
```

By default configuration, GET has no body publisher. In the demonstration program in Section 6, `get.bodyPublisher().isPresent()` evaluates to `false`.

### 4.2. POST/PUT: Adding a `BodyPublisher`

For an API that accepts JSON:

```java
HttpRequest post = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .header("Content-Type", "application/json; charset=utf-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                "{\"id\":7}", java.nio.charset.StandardCharsets.UTF_8))
        .build();
```

**Explanation:**

- `POST(...)` both selects the `POST` method and attaches an **`HttpRequest.BodyPublisher`** responsible for emitting the request body bytes when sending.
- `BodyPublishers.ofString(text, UTF_8)` converts the string into UTF-8 bytes; the overload taking only `String` also defaults to UTF-8 since Java 11.
- `Content-Type` describes the data type sent to the server; **do not assume `ofString` automatically sets `Content-Type: application/json`**. Set the header according to the API contract.
- `Accept: application/json`, if present, indicates the response content type the client wants; it **does not replace** `Content-Type`, which describes the outgoing body.
- The actual outgoing body bytes are only produced when `HttpClient` begins sending the request; creating a `BodyPublisher` and calling `build()` does not mean it has been sent.

A similar PUT:

```java
HttpRequest put = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items/7"))
        .header("Content-Type", "text/plain; charset=utf-8")
        .PUT(HttpRequest.BodyPublishers.ofString("updated"))
        .build();
```

### 4.3. DELETE and Custom Methods

```java
HttpRequest delete = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items/7"))
        .DELETE()
        .build();

// Illustrates when the protocol requires another method and NO body:
HttpRequest custom = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .method("PATCH", HttpRequest.BodyPublishers.noBody())
        .build();
```

The `PATCH` snippet **does not mean every server supports PATCH**, nor does it mean PATCH should normally have no body. To send JSON with PATCH according to your API, choose an appropriate body publisher (such as `ofString(json, UTF_8)`). Some methods are restricted by the implementation; do not assume every string is a valid HTTP method.

### 4.4. Commonly Used BodyPublishers

| Creation Method | When to Use |
| --- | --- |
| `BodyPublishers.noBody()` | Sends no request body, often paired with `method(...)` |
| `BodyPublishers.ofString(text, UTF_8)` | Body is text, JSON, or XML with a specified charset |
| `BodyPublishers.ofByteArray(bytes)` | Binary body is already in a `byte[]` |
| `BodyPublishers.ofFile(path)` | Wants to send the contents of a file; handle exceptions/file access per the API |
| `BodyPublishers.ofInputStream(supplier)` | Wants to create a stream when sending; the supplier must provide a suitable stream on each retry attempt |

**Warning on resending:** an `HttpRequest` object can be used to send multiple times, but **the body publisher must support replaying data** for each subscription if retries/redirects occur. A one-shot source or mutating data can cause resending to fail or produce a different body. Check the reusability of the data source, not just the immutability of the request.

## 5. Headers: `header`, `headers`, and `setHeader`

These three methods are easily confused:

```java
HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .header("X-Trace", "first")
        .header("X-Trace", "second")
        .build();

// req.headers().allValues("X-Trace") is ["first", "second"].
```

Each call to `header(...)` **appends a value**, so a header can have multiple values.

```java
HttpRequest req2 = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .header("X-Trace", "first")
        .header("X-Trace", "second")
        .setHeader("X-Trace", "final")
        .build();

// req2.headers().allValues("X-Trace") is ["final"].
```

`setHeader(...)` **removes previous values of the same name on the builder** and replaces them with the new value. Header name lookup is case-insensitive according to HTTP rules; you can look up `allValues("x-trace")` even if it was written as `"X-Trace"`.

Adding multiple pairs at once:

```java
HttpRequest req3 = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .headers("Accept", "application/json",
                 "X-Env", "dev")
        .build();
```

`headers(String... headers)` requires a parameter sequence of **name, value, name, value...**. Passing an odd number of strings throws `IllegalArgumentException`.

**Not every header can be set manually.** Invalid names or values, or headers managed by the client itself (typically `Content-Length`), may be rejected with `IllegalArgumentException`. Authentication, cookies, and redirects also have configuration policies on `HttpClient`; do not cram every kind of information directly into request headers and expect the client to accept or handle it properly.

## 6. Complete Java 11 Example, No Internet Connection Needed

This example builds a GET, then reuses the builder for a POST and uses `copy()` to create a PUT. It only **inspects request metadata**, so the output is deterministic and does not depend on a server.

Create file **`RequestBuilderDemo.java`**:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class RequestBuilderDemo {
    public static void main(String[] args) {
        URI endpoint = URI.create("https://example.com/api/items");
        HttpRequest.Builder builder = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .header("X-Trace", "first")
                .header("X-Trace", "second");

        HttpRequest get = builder.build();
        System.out.println("GET method: " + get.method());
        System.out.println("GET path: " + get.uri().getPath());
        System.out.println("GET traces: " + get.headers().allValues("x-trace"));
        System.out.println("GET timeout seconds: "
                + get.timeout().orElseThrow().getSeconds());
        System.out.println("GET has body: " + get.bodyPublisher().isPresent());

        builder.setHeader("X-Trace", "final");
        builder.setHeader("Content-Type", "application/json; charset=utf-8");
        builder.POST(HttpRequest.BodyPublishers.ofString(
                "{\"id\":7}", StandardCharsets.UTF_8));
        HttpRequest post = builder.build();

        System.out.println("POST method: " + post.method());
        System.out.println("POST traces: " + post.headers().allValues("X-Trace"));
        System.out.println("POST body length: "
                + post.bodyPublisher().orElseThrow().contentLength());
        System.out.println("GET unchanged: " + get.method()
                + " " + get.headers().allValues("X-Trace"));

        HttpRequest put = builder.copy()
                .uri(URI.create("https://example.com/api/items/7"))
                .PUT(HttpRequest.BodyPublishers.ofString(
                        "updated", StandardCharsets.UTF_8))
                .build();
        System.out.println("COPY method and path: "
                + put.method() + " " + put.uri().getPath());

        HttpRequest sourceAgain = builder.build();
        System.out.println("SOURCE method and path: "
                + sourceAgain.method() + " " + sourceAgain.uri().getPath());

        try {
            HttpRequest.newBuilder().build();
            System.out.println("missing URI: unexpected");
        } catch (IllegalStateException expected) {
            System.out.println("missing URI: IllegalStateException");
        }

        try {
            HttpRequest.newBuilder(endpoint).timeout(Duration.ZERO);
            System.out.println("zero timeout: unexpected");
        } catch (IllegalArgumentException expected) {
            System.out.println("zero timeout: IllegalArgumentException");
        }
    }
}
```

Compile and run with JDK 11 or later:

```bash
javac --release 11 -encoding UTF-8 RequestBuilderDemo.java
java RequestBuilderDemo
```

**Exact verified output:**

```text
GET method: GET
GET path: /api/items
GET traces: [first, second]
GET timeout seconds: 8
GET has body: false
POST method: POST
POST traces: [final]
POST body length: 8
GET unchanged: GET [first, second]
COPY method and path: PUT /api/items/7
SOURCE method and path: POST /api/items
missing URI: IllegalStateException
zero timeout: IllegalArgumentException
```

Output explanation:

1. The initial builder had a URI, an 8-second timeout, and headers; no method was called, so `build()` created a **GET** without a body publisher.
2. `header("X-Trace", ...)` was called twice, so GET kept `[first, second]`; looking up `"x-trace"` in lowercase still yields both values.
3. Calling `setHeader("X-Trace", "final")` on the builder **after building GET**, then setting POST, results in the new POST request having only `[final]`. The earlier GET request still keeps `GET [first, second]` because **a built `HttpRequest` is immutable**.
4. The JSON `{"id":7}` has **8 UTF-8 bytes** in this ASCII example. `bodyPublisher().orElseThrow().contentLength()` returns `8`; knowing the body length does not mean the body has been sent.
5. `copy()` creates a copy of the current configuration; changing the URI and method to PUT on the copy does not alter the original builder. Thus the original builder still builds a POST with URI `/api/items`.
6. `HttpRequest.newBuilder().build()` lacks a URI and therefore throws `IllegalStateException`.
7. `timeout(Duration.ZERO)` is invalid and throws `IllegalArgumentException`; a request timeout must be **positive**.

No HTTP network request is sent in this program. All displayed information comes from `HttpRequest` objects constructed in memory.

## 7. Important Properties of Builder and Request

### 7.1. Builder Is Stateful and Not Thread-Safe

Methods such as `header`, `setHeader`, `uri`, `POST`, and `timeout` **mutate the builder itself** and return that same object. Therefore:

```java
HttpRequest.Builder builder = HttpRequest.newBuilder(
        URI.create("https://example.com/"));
builder.header("X-App", "demo");
HttpRequest first = builder.build();

builder.setHeader("X-App", "another");
HttpRequest second = builder.build();
```

`first` still has header `X-App: demo`; `second` has `X-App: another`.

**Do not share a builder being mutated concurrently by multiple threads**: `HttpRequest.Builder` is not synchronized. Create a separate builder for each request, or use `copy()` and mutate the copy when creating multiple similar requests.

### 7.2. `build()` Does Not Close the Builder

`build()` returns a new `HttpRequest` each time, but **does not make the builder immutable** and does not send the request itself. After `build()`, you can continue configuring the builder and build another request. If you need an independent request from the current configuration, `copy()` helps isolate changes for the next request.

### 7.3. `URI` and Query Data

`URI.create(...)` accepts a valid URI string, for example:

```java
URI uri = URI.create("https://example.com/search?q=java%2011");
```

The space in the query has been percent-encoded as `%20`. When parameters contain user data, **do not concatenate** unencoded strings directly into the URI. Encode **each query component** with an appropriate tool; `URLEncoder` is designed for form-encoding rules and should not be used indiscriminately on an entire URL because it can corrupt `://`, `/`, or `?`.

The builder only accepts URIs with a scheme supported by the HTTP client (typically `http`, `https`); unsupported schemes throw `IllegalArgumentException`. Malformed URIs may be rejected by `URI.create` before reaching the builder. Prefer `https` when transmitting sensitive data and validate user-supplied destinations to avoid sending requests to unintended hosts.

## 8. Timeout, HTTP Version, and `Expect: 100-continue`

### 8.1. Request Timeout

```java
HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .timeout(Duration.ofSeconds(8))
        .build();
```

`timeout(Duration)` is a **per-request timeout**, not the same concept as `HttpClient.Builder.connectTimeout(Duration)` which applies to connection establishment. According to the Javadoc, when a response does not arrive within the specified duration, `send` may throw `HttpTimeoutException`, while `sendAsync` completes exceptionally with the related exception. When no timeout is set on the request, the API imposes no finite time limit from this option; in real applications, choose a reasonable timeout.

`Duration.ZERO` or a negative duration is rejected with `IllegalArgumentException`.

### 8.2. HTTP Version Is Only a Preferred Value

```java
HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .version(java.net.http.HttpClient.Version.HTTP_2)
        .build();
```

This is the **preferred protocol version**, with no guarantee that HTTP/2 will be used: it depends on the server, TLS/ALPN, network environment, and client configuration. If `version` is not set on the request, the `HttpClient`'s default selection is used. After sending, check `HttpResponse.version()` to see the actual version used.

### 8.3. `expectContinue(true)`

```java
HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://example.com/upload"))
        .expectContinue(true)
        .POST(HttpRequest.BodyPublishers.ofString("payload"))
        .build();
```

This option expresses the desire for the server to send a preliminary response (such as `100 Continue` or an error code) before the client begins transmitting the body. It **does not guarantee the server will always return 100**, does not replace response handling, and does not need to be enabled for every POST. The default is `false`.

## 9. After `build()`: Sending the Request with `HttpClient`

`HttpRequest.Builder` **does not send data**. Once a request is configured, use `HttpClient`:

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

HttpClient client = HttpClient.newHttpClient();

// Assume the request variable is an already-built HttpRequest,
// and the endpoint is actually reachable.
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

System.out.println(response.statusCode());
System.out.println(response.body());
```

**This is an illustrative snippet, not a standalone program**: `request` must be declared, placed inside a method handling `IOException` and `InterruptedException`, and a real server is required to receive a response. No fixed HTTP status code or response body is assumed.

Asynchronous sending:

```java
java.util.concurrent.CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
```

`sendAsync` returns a `CompletableFuture`; both successful and failed completions must be handled explicitly, for example via `whenComplete(...)` or `handle(...)`. Do not assume callback timing order or response content before executing the request.

Differences:

| Stage | API | Performs Network I/O? |
| --- | --- | --- |
| Create and configure | `HttpRequest.newBuilder(...).header(...).POST(...)` | No |
| Package | `builder.build()` | No |
| Synchronous send | `client.send(request, BodyHandler)` | Yes, when executed |
| Asynchronous send | `client.sendAsync(request, BodyHandler)` | Yes, asynchronously |

`HttpClient` should be reused appropriately to leverage connections and resources. Do not create a new client for every iteration of a loop just because each request has its own builder.

## 10. Common Errors, Verification, and Fixes

| Symptom / Misconception | Cause | How to Fix |
| --- | --- | --- |
| `build()` throws `IllegalStateException` | Builder has no URI yet | Use `newBuilder(uri)` or `uri(uri)` before `build` |
| `URI.create(...)` throws an error | Malformed URI, e.g., contains unencoded spaces | Construct a valid URI; encode query/path components individually as needed |
| `uri(...)` rejects scheme | Not a supported HTTP scheme | Use a valid `http://` or `https://` URI |
| `header(...)` causes `IllegalArgumentException` | Invalid name/value or restricted header | Pass only valid standard headers; do not try to set `Content-Length` manually |
| Expected old header to be overwritten, but see two values | Used `header` multiple times | Use `setHeader` to replace all previous values |
| Expected to append a new header value, but old value disappeared | Used `setHeader` instead of `header` | Choose the right method based on the desired number of values |
| `headers(...)` reports an error | Odd number of strings or invalid name/value | Pass `name, value` pairs |
| `timeout(Duration.ZERO)` reports an error | Request timeout must be positive | Use `Duration.ofSeconds(...)` with a positive value |
| Called `build()`, but server does not receive request | `build` does not send HTTP | Call `client.send`/`sendAsync` on the built request |
| POST has JSON content, but server reports wrong format | Missing `Content-Type` or invalid JSON | Set header per contract and generate valid body using an appropriate serializer |
| Specified `HTTP_2`, but response is `HTTP_1_1` | `version` is a preference, not a guarantee | Check `response.version()` and server support conditions |
| Modified builder and noticed old request differs from new request | Builder is mutable, built request is immutable | Create a new builder or `copy()` for an independent configuration |
| Multiple threads create requests mixing up each other's configurations | Shared builder without synchronization | Give each thread/request its own builder; do not write concurrently |
| Retrying body from stream fails | `BodyPublisher` cannot replay the data source | Use a publisher capable of recreating data on each send |
| Secrets appear in logs | Printing raw URI, Authorization, or cookies | Mask/redact sensitive info; do not log full bodies/headers in production |

Regarding send errors: a validly constructed `HttpRequest` **does not guarantee** the request will succeed over the network. Connection refused, DNS, timeout, TLS, HTTP error statuses, body/charset issues, and retry policies are all part of the send/receive process and must be handled separately. Distinguish **request configuration errors** from **transport/response errors**.

## 11. Best Practices for Projects

1. **Build requests close to input data:** start with a trusted base URI, build encoded paths/queries, and determine method and body from the API contract.
2. **Separate layers of responsibility:** the function building `HttpRequest` does not need to make network calls; the layer using `HttpClient` handles sending, timeouts, statuses, and responses. This enables unit testing by inspecting `method()`, `uri()`, and `headers()` without Internet access.
3. **Choose headers purposefully:** `Accept` describes the desired response; `Content-Type` describes the body you send. Do not manually set `Content-Length` when the publisher/client manages it.
4. **Prefer HTTPS** and validate input URIs; server applications fetching arbitrary user-supplied URLs need anti-SSRF policies and destination allowlists where appropriate.
5. **Do not share a mutable builder across threads.** Reusing `HttpClient` is different from reusing `HttpRequest.Builder`.
6. **Control timeouts and body sources.** A request may be resent in some workflows; for file/stream bodies, ensure the data remains readable and is not unexpectedly modified.
7. **Do not log tokens or sensitive data:** if request debugging is needed, selectively log the method, endpoint stripped of sensitive query params, duration, and status; do not log raw `Authorization`, cookies, or payloads.
8. **Use current Java 11+ APIs:** `newBuilder`, `uri`, `header`, `setHeader`, `GET`, `POST`, `PUT`, `DELETE`, `method`, `timeout`, `version`, `expectContinue`, `copy`, and `build` are all supported. Newer APIs added in later JDKs are not required for this lesson.

## 12. Self-Check Exercises

**Exercise 1.** You need to send a GET to `https://example.com/api/items`, accept JSON, with a 10-second timeout. Describe the call chain.  
**Answer:**

```java
HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
        .header("Accept", "application/json")
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();
```

This snippet assumes `HttpRequest`, `URI`, and `Duration` are imported.

**Exercise 2.** How does `builder.header("X-Key", "a").header("X-Key", "b")` differ from `builder.setHeader("X-Key", "b")`?  
**Answer:** the two `header` calls add two values `a` and `b` for the same name; `setHeader` replaces previous values with a single value `b`.

**Exercise 3.** Does `HttpRequest.newBuilder().build()` send a request, and what error does it produce?  
**Answer:** it does not send; missing a URI causes `build` to throw `IllegalStateException`.

**Exercise 4.** Build a GET from a builder, then modify the builder to POST: does the GET change?  
**Answer:** no. A built `HttpRequest` is immutable; the builder can still be modified for the next request.

**Exercise 5.** Create a POST with a JSON body but forget `Content-Type`. Does `BodyPublishers.ofString(json)` automatically declare JSON?  
**Answer:** no. It converts the String into bytes (UTF-8 by default), while the content header must be set according to the API contract.

**Exercise 6.** Does `builder.version(HTTP_2)` guarantee the request uses HTTP/2?  
**Answer:** no. It is a preferred version; check `HttpResponse.version()` to see what was actually used after sending.

## 13. Key Takeaways

- **`HttpRequest.Builder`** is a mutable configuration object; **`HttpRequest` after `build()` is immutable**.
- Proper workflow: **URI → headers/method/body/timeout → `build()` → `HttpClient.send` or `sendAsync`**.
- **GET is the default**, POST/PUT require an appropriate `BodyPublisher`; `header` **appends** values, `setHeader` **replaces** previous values of the same name.
- `build()` **performs no network I/O**, it only creates a new request. `copy()` allows branching independent builder variants.
- `timeout` must be positive, `version` is only a protocol preference, and `expectContinue` is an option based on communication requirements.
- Validate URIs and headers, use HTTPS, set charsets and `Content-Type` deliberately, and handle retries and secrets properly.

**Official Documentation Still Applicable:** [JEP 321 — HTTP Client (Standard)](https://openjdk.org/jeps/321); [Java 11 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html); [Java 11 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html); [Java 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html); [Current Java — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html).