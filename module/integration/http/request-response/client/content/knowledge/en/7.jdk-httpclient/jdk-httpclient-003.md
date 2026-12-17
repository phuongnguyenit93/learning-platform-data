# Building Requests with Method, Headers, and BodyPublisher

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, the goal is to design reliable HTTP clients for service integration applications: constructing valid URIs, methods, headers, and bodies; choosing timeouts, authentication, and response/error handling; and enabling observability and testing under abnormal network conditions. When using the JDK's `java.net.http` library, the most important part on the **request** side is coordinating three things: **`HttpRequest.Builder`**, **HTTP methods and headers**, and **`HttpRequest.BodyPublisher`**.

This lesson belongs to the **JDK HttpClient** chapter and dives deep into creating requests using Java 17+. Examples use `api.partner.example` purely for illustration; to run them in practice, replace it with a service or test server you control.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Create `HttpRequest` instances with `GET`, `POST`, `PUT`, `DELETE`, `HEAD`, and custom methods such as `PATCH`.
2. Distinguish `header()`, `headers()`, and `setHeader()`; properly use `Accept`, `Content-Type`, `Authorization`, and business headers.
3. Choose `BodyPublishers.noBody()`, `ofString()`, `ofByteArray()`, `ofFile()`, `ofInputStream()`, or `fromPublisher()` based on payload type and memory usage.
4. Distinguish **Java values**, **serialization**, **body bytes**, and **HTTP framing**; avoid sending fake JSON or miscalculating lengths.
5. Understand why a body stream might not be replayable on redirects, re-authentication, or retries.
6. Reuse `HttpClient`, create separate requests per call, set appropriate timeouts, and distinguish HTTP statuses from network errors.
7. Verify actual requests on the server: method, URI, raw body, headers, charset, and number of times the request was sent.

## 2. Mental Model: What Do Client, Request, and Publisher Handle?

Three common objects in the JDK:

| Component | Responsibility | How to Create or Use |
| --- | --- | --- |
| **`HttpClient`** | Executes HTTP exchanges; manages networking, connections, proxy, TLS, redirects, and preferred HTTP version per configuration | `HttpClient.newBuilder().build()`; call `send()` or `sendAsync()` |
| **`HttpRequest`** | Describes a request: URI, method, headers, body publisher, request timeout, HTTP version preference | `HttpRequest.newBuilder(uri)...build()` |
| **`HttpRequest.BodyPublisher`** | Supplies **bytes of the request body** when transport needs to send them; can stream data | Factories in `HttpRequest.BodyPublishers` |

~~~mermaid
flowchart LR
    A["Application data: DTO, String, file"] --> B["Serializer / convert to bytes"]
    B --> C["BodyPublisher"]
    D["URI + method + headers + timeout"] --> E["HttpRequest.Builder"]
    C --> E
    E --> F["Built HttpRequest"]
    F --> G["HttpClient.send / sendAsync"]
    G --> H["TCP/TLS + HTTP/1.1 or HTTP/2"]
    H --> I["Remote service"]
~~~

`HttpRequest.Builder` is a **mutable object during construction**, whereas `HttpRequest` after `build()` represents request metadata that cannot be changed through setters. That **does not guarantee external source data is immutable**: a publisher reading a file or stream can see data change between build time and send time. Therefore, you must control when the body is created and the lifecycle of the data source.

A request **is not sent automatically** when calling `build()`. Only when passing the request to `HttpClient.send(...)` or `sendAsync(...)` is the HTTP exchange executed.

## 3. Methods of HttpRequest.Builder

Basic example:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders/42"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();
~~~

`GET()`, `POST(publisher)`, `PUT(publisher)`, and `DELETE()` are convenience methods on the builder. For methods without a direct helper, use `method(String method, BodyPublisher publisher)`.

### 3.1. Method Selection Table

| Method | Typical Meaning | How to Create in JDK | Body and Retry Notes |
| --- | --- | --- | --- |
| **GET** | Retrieve a resource | `.GET()` | Typically has no body; safe and idempotent per HTTP semantics |
| **HEAD** | Retrieve response headers without response body | `.method("HEAD", BodyPublishers.noBody())` | Server sends no response body; often used to check metadata |
| **POST** | Send data to create/execute processing | `.POST(publisher)` | Can produce side effects; not inherently safe to retry |
| **PUT** | Replace/update a resource at URI per contract | `.PUT(publisher)` | Idempotent per HTTP semantics; body must match representation |
| **PATCH** | Partial update per patch document | `.method("PATCH", publisher)` | Not inherently idempotent; requires appropriate patch media type |
| **DELETE** | Request resource deletion | `.DELETE()` | Idempotent in semantics, though status/body across calls may differ |

**Safe** means the method has read-only semantics; **idempotent** means multiple equivalent requests have the same intended server-side effect as sending once. Idempotency does not promise identical responses/statuses across calls.

HTTP does not assign general semantics to a body on `GET` or `DELETE`. The JDK allows `method("GET", publisher)` or `method("DELETE", publisher)`, but many servers/proxies reject or interpret them differently; only use this if a **specific contract** clearly defines it and the network path has been tested. When refreshing resources, do not abuse GET with a body in place of POST.

### 3.2. Creating PUT, PATCH, DELETE, and HEAD

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

// Assume json has been syntactically created by a JSON serializer.
String json = "{\"status\":\"PAID\"}";

HttpRequest put = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders/42"))
        .header("Content-Type", "application/json")
        .PUT(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();

HttpRequest patch = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders/42"))
        .header("Content-Type", "application/merge-patch+json")
        .method("PATCH", HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();

HttpRequest delete = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders/42"))
        .DELETE()
        .build();

HttpRequest head = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders/42"))
        .method("HEAD", HttpRequest.BodyPublishers.noBody())
        .build();
~~~

Here `application/merge-patch+json` carries specific JSON Merge Patch semantics; it is **not equivalent** to `application/json-patch+json` (JSON Patch) or every other PATCH style. The body must match the media type and server contract.

### 3.3. A Method Is Part of the Contract, Not Just a Label

- `GET` must serve retrieval; if calling GET mutates data, that violates standard HTTP semantics and creates risks for caching/prefetching/retries.
- `POST` can create a resource, start a job, or invoke an action; its return value does not imply idempotency.
- `PUT` is idempotent in the sense of **intended effect** when repeating the same request; yet the server may still write logs or increment metrics each time.
- `PATCH` can be designed idempotently in some contracts, such as setting a field to a fixed value, but you cannot assume this for all patches.
- `DELETE` is idempotent regarding the effect of removing the resource; returning 204 once and 404 the next time can still be compliant.

Methods also affect **redirects**: 301/302 may convert POST to GET depending on client policy; 303 typically leads to GET; 307/308 require preserving method/body when following. When using a one-shot body, a 307/308 redirect may fail to replay.

## 4. Headers: Setting the Right Information Before Sending

Headers convey request metadata: desired response type, body type, authentication info, request conditions, and correlation ID.

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders"))
        .header("Accept", "application/json")
        .header("X-Correlation-Id", "req-7f12")
        .header("Authorization", "Bearer " + accessToken)
        .GET()
        .build();
~~~

The `accessToken` variable must come from an appropriate, validated credential provider. Do not hardcode real tokens or print full headers to logs, as `Authorization` can contain secrets.

### 4.1. `header()`, `setHeader()`, and `headers()` Differ

~~~java
HttpRequest.Builder builder = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/orders"));

builder.header("Accept", "application/json");
builder.header("Accept", "application/problem+json");

// setHeader replaces existing values with the same header name.
builder.setHeader("Accept", "application/json");

// headers accepts name/value pairs; the number of strings must be even.
builder.headers(
        "X-Correlation-Id", "req-7f12",
        "X-Client-Name", "order-service");

HttpRequest request = builder.GET().build();
~~~

| API | Behavior | When to Use |
| --- | --- | --- |
| `header(name, value)` | **Appends** a header value | Headers allowing multiple values or intentional appending |
| `setHeader(name, value)` | **Replaces** existing values of the same name | Need a single effective value, such as `Content-Type` or `Authorization` |
| `headers(name1, value1, ...)` | Adds multiple header pairs | Grouping metadata pairs when building |
| `request.headers()` | Reads `HttpHeaders` of the built request | Debugging/testing metadata; must redact secrets when logging |

HTTP header names are case-insensitive by protocol rules. Different headers have different rules for combining multiple values; **do not treat every repeated header name as a free-form list**. In particular, to avoid ambiguity in authentication or body type, set `Authorization` and `Content-Type` with only their expected single value.

The JDK validates header name/value syntax and restricts certain headers **managed by the HTTP client/transport itself**. For example, do not force `Host`, `Content-Length`, `Connection`, or `Transfer-Encoding`: they may be rejected or cause protocol conflicts. The set of restricted headers and handling details vary by JDK version; build requests via the provided API rather than trying to bypass restrictions.

### 4.2. `Content-Type` and `Accept` Are Not Synonyms

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
~~~

- **`Content-Type`** describes the **outgoing body**. If sending JSON bytes, use `application/json` per contract. If sending PDF bytes, use `application/pdf`.
- **`Accept`** describes the **desired response type**. You can request JSON while the outgoing body is PDF, or vice versa.
- **`Content-Encoding`** indicates which representation coding compresses the body, e.g., gzip; do not add it unless the bytes are actually compressed.
- **`Accept-Encoding`** specifies representation encodings the client can accept from the server; it does not mean the request body is compressed.
- **`Content-Length`** is measured in **bytes**, not `String.length()`; let transport determine framing.

With bodyless `GET()` or `DELETE()`, do not add `Content-Type: application/json` unless the contract requires it. `Accept: application/json` remains reasonable when expecting a JSON response.

### 4.3. Common Headers by Scenario

| Need | Header / API | Warning |
| --- | --- | --- |
| Expect JSON | `Accept: application/json` | Expresses preference only; does not guarantee server returns JSON |
| Send JSON | `Content-Type: application/json` | Must serialize body as valid UTF-8 JSON |
| Token authentication | `Authorization: Bearer ...` | Choose proper scope/origin; do not log secrets |
| Track request | `X-Correlation-Id` or `traceparent` per system standard | Do not use arbitrary user IDs that break log/metric structure |
| Deduplicate POST operations | `Idempotency-Key` (if API supports it) | Key must be reused with proper scope across attempts |
| Fetch only when ETag matches | `If-None-Match` or `If-Match` depending on intent | `304` and `412` have distinct semantics |
| Ask server for early confirmation before upload | `HttpRequest.Builder.expectContinue(true)` | Server-dependent and typically uses `100-continue`; does not replace validation |

Example enabling Expect/Continue for a large upload:

~~~java
HttpRequest upload = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/upload"))
        .expectContinue(true)
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofFile(
                java.nio.file.Path.of("data.bin")))
        .build();
~~~

`expectContinue(true)` allows the client to use the `100 Continue` mechanism to wait for a server signal before sending the body when supported. Servers may still respond differently; this mechanism can add a round trip and **does not guarantee** avoiding all wasted uploads. Do not manually add `Expect` in a way that conflicts with the builder.

## 5. How Does BodyPublisher Supply Bytes?

`BodyPublisher` is an interface extending `Flow.Publisher<ByteBuffer>`, using Java's reactive streams mechanism to supply byte buffers when the HTTP transport demands them. The JDK provides factories in `HttpRequest.BodyPublishers`:

| Factory | Body Source | Suitable For | Notes |
| --- | --- | --- | --- |
| `noBody()` | No body | GET/DELETE/HEAD or requests needing no content | Body length is 0 |
| `ofString(String)` | Java string, UTF-8 by default | Pre-serialized JSON or small plain text | Ensure string matches media type; overload accepts `Charset` |
| `ofByteArray(byte[])` | Byte array | JSON bytes, small protobuf, precomputed hash/checksum | Can increase memory usage; avoid mutating in-use source data |
| `ofByteArray(bytes, offset, length)` | Slice of byte array | Sending a slice of data | Verify offset/length bounds |
| `ofFile(Path)` | File on disk | Uploading existing binary or text files | File must remain present, stable, and readable while sending |
| `ofInputStream(Supplier<? extends InputStream>)` | Stream opened by supplier | Large bodies, on-demand stream sources | Supplier must create a **new stream** when transport requests it |
| `fromPublisher(Flow.Publisher<? extends ByteBuffer>)` | Publisher producing byte buffers | Integrating custom streaming pipelines | Responsible for framing/data source/backpressure |
| `fromPublisher(publisher, contentLength)` | Publisher with known byte length | Streaming source with exact known length | Declaring wrong length can fail the exchange |

Additionally, modern JDK versions offer `BodyPublishers.concat(...)` to concatenate publishers, useful for multi-part body scenarios. Manually building multipart from multiple publishers still requires honoring boundaries, CRLFs, part headers, and replay semantics; for complex multipart, prefer a tested encoder.

**`BodyPublisher` is not `BodyHandler`.** `BodyPublisher` emits bytes for the **request**, whereas `HttpResponse.BodyHandlers` specifies how to **receive/decode the response**. Example:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .POST(HttpRequest.BodyPublishers.ofString(
                "{\"sku\":\"CA-PHE\"}"))
        .build();

// BodyPublisher: emits request bytes.
// BodyHandler: chooses how to receive the response.
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

### 5.1. Known vs. Unknown Length

`BodyPublisher.contentLength()` returns the expected byte length, or `-1` when unknown ahead of time. For example, a publisher from a byte array usually has a known length; a publisher from a stream may have an unknown length.

Actual transmission depends on the HTTP protocol:

- With **HTTP/1.1**, transport may use `Content-Length` or `Transfer-Encoding: chunked` framing as appropriate.
- With **HTTP/2**, data is sent as DATA frames per protocol semantics; HTTP/1.1 transfer encoding headers must not be arbitrarily applied.
- **Never compute `Content-Length` from Unicode character counts** or override the value transport determines.

A request body longer or shorter than the `contentLength` declared by the publisher may be rejected or corrupt the exchange. Only use the length-specifying overload when you truly know **the exact number of bytes that will be emitted**.

## 6. Practice 1: GET with Query and Headers

A GET call typically has a URI with path/query and no body:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class GetOrdersExample {
    public static void main(String[] args) throws Exception {
        String keyword = "cà phê & trà";

        // Only encode the query VALUE, not the entire URL/path.
        String encodedKeyword = URLEncoder.encode(
                keyword, StandardCharsets.UTF_8)
                .replace("+", "%20");

        URI uri = URI.create(
                "https://api.partner.example/v1/orders"
                        + "?page=1&size=20&keyword=" + encodedKeyword);

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Method: " + request.method()); // GET
        System.out.println("URI: " + request.uri());
        System.out.println("HTTP status: " + response.statusCode());
    }
}
~~~

`URLEncoder` is designed for `application/x-www-form-urlencoded` form data and turns spaces into `+`. This example replaces `+` with `%20` for a predictable query value representation, but **never use `URLEncoder` to encode an entire URI or an arbitrary path segment**. In applications with complex queries/paths, use a component-aware URI builder and inspect values on the wire, especially for `/`, `%`, `&`, `+`, and Unicode characters.

Input data must be validated **before building the URI**: e.g., `page >= 1`, `size <= 100`, keyword within length limits. Encoding only preserves URI structure; **it does not prove the input is valid or that the caller is authorized to access the resource**.

## 7. Practice 2: POST JSON from a DTO

JDK HttpClient **does not include a high-level JSON serializer** as part of the `java.net.http` API. Therefore, you must serialize DTOs into JSON bytes yourself (e.g., using Jackson) and attach a suitable `BodyPublisher`.

The following example assumes the project includes Jackson `jackson-databind`:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class PostOrderExample {
    record OrderDraft(String sku, int quantity, String note) {}

    // Reusable after configuration is complete.
    private static final ObjectMapper JSON = new ObjectMapper();

    public static void main(String[] args) throws Exception {
        OrderDraft draft = new OrderDraft(
                "CA-PHE", 2, "Cà phê sữa, không đường");

        // Jackson creates UTF-8 JSON bytes, properly escaping JSON syntax.
        byte[] payload = JSON.writeValueAsBytes(draft);

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://api.partner.example/v1/orders"))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .header("Idempotency-Key", "order-42-request-1")
                .timeout(Duration.ofSeconds(8))
                .POST(HttpRequest.BodyPublishers.ofByteArray(payload))
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 201) {
            System.out.println("Order created");
        } else if (response.statusCode() >= 400) {
            // Do not log raw body if it contains sensitive information.
            throw new IllegalStateException(
                    "Partner returned HTTP " + response.statusCode());
        }
    }
}
~~~

Key takeaways:

1. `OrderDraft` is a **Java object**; `JSON.writeValueAsBytes(...)` creates **JSON bytes**. Calling `draft.toString()` and attaching `Content-Type: application/json` usually produces an invalid body.
2. `BodyPublishers.ofByteArray(payload)` supplies exact bytes, though RAM consumption must be considered for large payloads.
3. The `Idempotency-Key` header only works when the partner **defines and implements** the corresponding deduplication mechanism; adding the header alone does not make POST idempotent.
4. `send(...)` still returns an `HttpResponse` containing status 400/404/500. It **does not automatically throw an exception for error HTTP statuses**.
5. `BodyHandlers.ofString()` receives the response body as text and does not automatically convert JSON into `OrderResponse`; to get a DTO, deserialize properly and validate media type/schema.

**Avoid manual JSON string concatenation**:

~~~java
// Unsafe with quotes, backslashes, newlines, ...
String wrong = "{\"note\":\"" + userNote + "\"}";
~~~

Serializers handle escaping, numeric types, booleans, nulls, and Unicode characters per configuration. A Java `String` type does not guarantee valid JSON syntax.

## 8. Practice 3: Text, Binary, and File Uploads

### 8.1. Text with Explicit Charset

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

String note = "Cà phê sữa\nKhông đường";

HttpRequest textRequest = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/notes"))
        .header("Content-Type", "text/plain; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                note, StandardCharsets.UTF_8))
        .build();
~~~

UTF-8 can use multiple bytes per character; for example, `"cà phê"` has 6 UTF-16 code units but 8 UTF-8 bytes. Never manually set `Content-Length: 6`. For XML, CSV, text, or signed payloads, agree on charset, BOM, and line endings per the contract.

### 8.2. Sending Binary Data via Byte Array

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

byte[] data = Files.readAllBytes(Path.of("small-image.png"));

HttpRequest binaryRequest = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/images"))
        .header("Content-Type", "image/png")
        .POST(HttpRequest.BodyPublishers.ofByteArray(data))
        .build();
~~~

`Files.readAllBytes` fits small, bounded files. Do not read very large files into a byte array held in RAM if a streaming option exists. Strictly avoid `new String(bytes, UTF_8)` to handle binary files because decoding can corrupt data.

### 8.3. File Publisher Is Better Suited for Large Files

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.file.Path;

Path pdf = Path.of("reports", "monthly.pdf");

HttpRequest fileRequest = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/reports"))
        .header("Content-Type", "application/pdf")
        .timeout(java.time.Duration.ofSeconds(30))
        .POST(HttpRequest.BodyPublishers.ofFile(pdf))
        .build();
~~~

`BodyPublishers.ofFile(pdf)` reads data from the file via a mechanism managed by the HTTP client; it does not require the application to build a byte array of the entire content. At runtime, the file must exist, be readable, and **remain stable throughout transmission**. If the file changes between send attempts, the body may differ even though `HttpRequest` was already built earlier. Place the code in a method that handles/declares exceptions from creating the publisher.

**Multipart note:** `ofFile()` sends **raw file bytes as the body**. It **does not automatically generate** `multipart/form-data` with `boundary`, `Content-Disposition`, and parts. If the API requires multipart, use a proper multipart encoder; attaching a `multipart/form-data` header to `ofFile()` is insufficient.

## 9. Practice 4: BodyPublishers.ofInputStream and Replayability

For stream sources that the application wants to instantiate only when transport actually needs to send the body:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("exports", "large-data.bin");

HttpRequest streamed = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/imports"))
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                // Each time requested, open a NEW stream from the start.
                return Files.newInputStream(file);
            } catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
        }))
        .build();
~~~

**Why must the supplier create a new stream?** The HTTP client may need to re-emit the body upon authentication, redirects, or other implementation-permitted mechanisms. If the supplier returns **the same already-read `InputStream`**, subsequent emissions may send an empty body or missing data.

An example **not to use**:

~~~java
// Wrong: every supplier invocation returns the same one-shot stream.
InputStream input = Files.newInputStream(file);
var publisher = HttpRequest.BodyPublishers.ofInputStream(() -> input);
~~~

Beyond replayability, note:

- A stream can fail after sending part of the bytes; the server may have already processed the received portion.
- If the underlying file changes between opens, the subsequent body is no longer equivalent to the first.
- Not every publisher is replayable, especially live streams or stateful publishers.
- For POSTs with side effects, **a replayable body does not mean safe retries**; you still need idempotency or business state verification.
- On request cancellation or timeout, verify actual runtime behavior regarding resource closing, backpressure, and error handling; do not assume a custom publisher always manages lifecycle properly.

### 9.1. Custom Publisher from Flow.Publisher

When you already have a `Flow.Publisher<ByteBuffer>`, you can use:

~~~java
import java.nio.ByteBuffer;
import java.util.concurrent.Flow;
import java.net.http.HttpRequest;

Flow.Publisher<ByteBuffer> byteSource = obtainByteSource();

HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.fromPublisher(byteSource);

// Or when the EXACT number of emitted bytes is known:
// HttpRequest.BodyPublishers.fromPublisher(byteSource, byteLength);
~~~

`obtainByteSource()` in the example is an application function, not a JDK API. The source must comply with the `Flow.Publisher` contract: honor demand, emit readable `ByteBuffer`s, complete/cancel properly, and signal errors per protocol. If passing content length, actual emitted bytes must match exactly. This is advanced usage; when simply sending a `String` or file, prefer built-in publishers to reduce errors.

## 10. Timeouts and Expect/Continue When Building Requests

The JDK distinguishes settings at the **client** and **request** levels:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_2)
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .version(HttpClient.Version.HTTP_2)
        .GET()
        .build();
~~~

- `client.connectTimeout(...)` applies when a new connection must be established; **it does not bound total body reading time, pool waiting, or business retries**.
- `request.timeout(...)` applies a timeout to the request per JDK semantics; verify its effect on uploads/streaming and the JDK version in use.
- `request.version(...)` is the **HTTP version preference** for the request; client/server/proxy/TLS ALPN determine the actual version. To see which version was used, read `response.version()`.
- `followRedirects(NEVER)` lets the application inspect 3xx responses itself; when following is enabled, hops may alter method, body, origin, or require body replay.
- If there are multiple retries/backoffs, set a **deadline for the entire business operation**; do not infer that request timeout limits all attempts combined.

Do not create a new `HttpClient` per request. One `HttpClient` can be reused across many exchanges and manages connections more efficiently; manage client/pool lifecycles at application scope.

## 11. Inspecting Method, Headers, and BodyPublisher from a Request

A built `HttpRequest` provides useful metadata:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .header("Accept", "application/json")
        .GET()
        .build();

System.out.println("Method: " + request.method());
System.out.println("URI: " + request.uri());
System.out.println("Timeout: " + request.timeout());
System.out.println("Headers: " + request.headers().map().keySet());
System.out.println("Has body: " + request.bodyPublisher().isPresent());
~~~

**However, `HttpRequest` does not hold a copy of the emitted body bytes.** To prove the exact payload reaches the server, capture the **request on the wire** using a test HTTP server or upstream observability. Reading `bodyPublisher().isPresent()` only tells whether a publisher exists, not what body content it produces.

Do not log raw `request.headers().map()` when it contains `Authorization`, `Cookie`, or proprietary headers. For URIs with query tokens or personal data, log a **URI template** or a redacted version.

## 12. send and sendAsync Do Not Change Request Semantics

The same `HttpRequest` can be sent synchronously:

~~~java
HttpResponse<byte[]> response =
        client.send(request, HttpResponse.BodyHandlers.ofByteArray());
~~~

or asynchronously:

~~~java
CompletableFuture<HttpResponse<byte[]>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofByteArray());
~~~

The difference lies in **how the result is received and concurrency is managed**, not the meaning of the method, media type, or body. `sendAsync` returns a `CompletableFuture`; the application must handle completion, exceptions, cancellation, and timeouts per workflow. The body source must be safe when multiple requests run in parallel; do not replay a single-use stream across multiple `sendAsync` calls.

Outcome groups to distinguish:

| Scenario | What Happens | How to Handle |
| --- | --- | --- |
| Server returns `201 Created` | Successful `HttpResponse` with status | Parse body/status per contract |
| Server returns `400 Bad Request` or `415 Unsupported Media Type` | **Still produces an HttpResponse** | Fix method/headers/JSON/charset; do not retry verbatim |
| Server returns `401/403` | Auth/permission HTTP response | Refresh credentials or permissions per policy; avoid logging secrets |
| Server returns `429/503` | Response indicating overload/transient error | Consider `Retry-After`, idempotency, backoff, and deadline |
| DNS/TCP/TLS failure | No valid HTTP response received | Handle I/O exception, record failure phase |
| Request timeout | Timeout exception from HTTP client | Do not assume server did not process the body |
| `307/308` redirect | May need to replay method/body to new URI | Check policy, target, and replayability |

In particular, for `InterruptedException` in synchronous flows, restore the interrupt flag if catching to handle it:

~~~java
try {
    return client.send(request, HttpResponse.BodyHandlers.ofString());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw e;
}
~~~

This snippet is part of a method body assumed to declare `throws IOException, InterruptedException` or handle checked errors separately. With `sendAsync`, exceptions are typically surfaced via `CompletionException`/`ExecutionException` depending on how the future is awaited; inspect the root cause to classify. **HTTP status 500 does not automatically turn into `IOException`.**

## 13. Verifying Requests Through a Real HTTP Test Server

To verify exact method/headers/body, run against a local server that records raw HTTP requests. Mocking `HttpRequest.Builder` or inspecting a JSON string before sending is **not enough** to prove the final body matches `Content-Type`.

JUnit 5, JDK `HttpServer`, and Java 17+ example (the JDK includes the `jdk.httpserver` module; when using the module system, declare `requires jdk.httpserver;`). This test verifies a real POST and its body bytes on the server side:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class JdkRequestTest {
    @Test
    void sendsCorrectMethodHeadersAndUtf8Body() throws Exception {
        AtomicReference<String> receivedMethod = new AtomicReference<>();
        AtomicReference<String> receivedType = new AtomicReference<>();
        AtomicReference<byte[]> receivedBody = new AtomicReference<>();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/orders", exchange -> {
            receivedMethod.set(exchange.getRequestMethod());
            receivedType.set(exchange.getRequestHeaders()
                    .getFirst("Content-Type"));
            receivedBody.set(exchange.getRequestBody().readAllBytes());

            byte[] reply = "ok".getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(201, reply.length);
            try (var out = exchange.getResponseBody()) {
                out.write(reply);
            }
        });
        server.start();

        try {
            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/orders");

            String json = "{\"note\":\"Cà phê sữa\"}";
            byte[] bytes = json.getBytes(StandardCharsets.UTF_8);

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .header("Content-Type", "application/json")
                    .header("Accept", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofByteArray(bytes))
                    .build();

            HttpResponse<String> response = HttpClient.newHttpClient()
                    .send(request, HttpResponse.BodyHandlers.ofString());

            assertEquals(201, response.statusCode());
            assertEquals("POST", receivedMethod.get());
            assertEquals("application/json", receivedType.get());
            assertArrayEquals(bytes, receivedBody.get());
        } finally {
            server.stop(0);
        }
    }
}
~~~

This test proves **exact bytes arrived at the test server**. It does not yet prove JSON schema/DTO validity, timeouts, or retries; add corresponding tests when designing a real application.

### 13.1. Recommended Test Matrix

| Test Case | Input/Configuration | What to Verify |
| --- | --- | --- |
| Bodyless GET | `.GET()`, Accept JSON | Server receives GET, empty body |
| Vietnamese JSON POST | DTO with accents and emoji | Server receives valid UTF-8 JSON and Content-Type |
| PUT and PATCH | Bodies with different media types | Correct method and Content-Type, server parses body |
| Bodyless DELETE | `.DELETE()` | No implicit body or out-of-contract Content-Type |
| Duplicate header | `header()` twice then `setHeader()` | `setHeader()` replaces properly |
| Invalid header | Header with newline or invalid name | Builder rejects invalid input |
| File publisher | Sample PDF/PNG file | Server-side SHA-256 matches original file |
| One-shot body stream | InputStream returning same instance | Demonstrates replay risk; replace with supplier opening new stream |
| Large payload | Body exceeding business limit | Handled with bounds, no OOM |
| Server returns 400/415 | Malformed JSON or wrong media type | `send()` returns HttpResponse with status; no blind retries |
| Server drops connection mid-body | Close socket during upload | Controlled I/O error; do not assume no side effects occurred |
| Redirect 307/308 | POST body needs resending | Body is replayable or fails cleanly |
| Timeout | Server delays, or slow connection | Distinguish request timeout, connect timeout, and total deadline |

## 14. Common Mistakes

**"Setting `Content-Type: application/json` is enough to make the body JSON."** False. The header only describes the body; a serializer is needed to produce valid JSON.

**"POST with a body must use `.method("POST", ...)`."** The JDK already has `.POST(publisher)`; `.method(...)` is for custom methods like PATCH or when explicit control is needed.

**"`header()` overwrites the old value."** False. `header()` appends values; `setHeader()` replaces values of the same name.

**"You can force `Content-Length` using `String.length()`."** False. HTTP transmits bytes; UTF-8 has multi-byte characters and framing is managed by HTTP transport.

**"`ofInputStream(() -> oneStream)` is definitely safe on redirects."** No. An already-read stream does not rewind automatically; the supplier must create a fresh data source if replay is needed.

**"Once `HttpRequest` is built, the source file cannot change."** False. Immutable request metadata does not make external files/streams immutable.

**"`sendAsync` handles retries automatically and makes POST idempotent."** False. It coordinates asynchronous execution; retry policies and idempotency must be designed separately.

**"Seeing status 500 makes the JDK automatically throw `IOException`."** False. An HTTP 500 response is a received response; I/O exceptions relate to transport failures, not 5xx statuses.

**"Creating a new HttpClient for every request is safest."** No. Reusing a client uses connection resources efficiently; only create multiple clients when configurations or lifecycles genuinely differ.

## 15. Comprehensive Practice Exercise

Suppose you need to implement a client for a partner API with the following endpoints:

1. `GET /v1/orders/{id}`: URI with validated path ID, `Accept: application/json`, 5-second request timeout.
2. `POST /v1/orders`: accepts `OrderDraft` DTO, serializes to UTF-8 JSON, `Content-Type: application/json`, uses `Idempotency-Key` per contract.
3. `PATCH /v1/orders/{id}`: uses `.method("PATCH", publisher)` with `application/merge-patch+json`.
4. `POST /v1/reports`: uploads a PDF file using `BodyPublishers.ofFile()` or a supplier opening a new stream; never read the file as a `String`.
5. Write a test server recording method, URI, Content-Type, raw body bytes, and request count. Test HTTP 201, 400, 415, 307 redirect, and connection drop mid-upload.

**Self-Check Questions**

**Question 1.** How do `BodyPublisher` and `BodyHandler` differ?  
**Answer:** Publisher produces bytes **sent in the request**; handler determines how to **receive the response body**.

**Question 2.** Is calling `header("Accept", "application/json")` twice the same as `setHeader(...)`?  
**Answer:** No. `header()` appends values; `setHeader()` replaces existing values of the same name.

**Question 3.** Can you use `BodyPublishers.ofString(fileContent)` to upload a PNG?  
**Answer:** You should not. PNG is binary bytes; converting to String can corrupt contents. Use `ofFile()` or `ofByteArray()`.

**Question 4.** When the server returns 415, should you retry the exact same POST?  
**Answer:** No. 415 typically indicates an unsupported request media type; check `Content-Type` and body serialization.

**Question 5.** Why is a replayable body still not enough to automatically retry a payment POST?  
**Answer:** The server may have already processed the first request even if the client did not receive a response. You need an idempotency key or a status-verification mechanism, along with a retry budget and deadline.

> **Key Takeaway:** `HttpRequest.Builder` determines the **URI, method, headers, and request policy**; `BodyPublisher` supplies the **body bytes**; `HttpClient` executes the **network exchange**. Creating reliable requests means validating contracts, serializing data accurately, setting headers with accurate meaning, managing body replayability, and testing actual requests on the server side.
