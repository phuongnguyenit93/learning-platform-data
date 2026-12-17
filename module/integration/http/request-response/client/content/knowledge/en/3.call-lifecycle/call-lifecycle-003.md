# Receiving Status, Headers, Body, and Releasing Resources

An HTTP call completes properly only when the client processes the **status**, reads the required **headers**, consumes or discards the **body**, and releases the resources held by the response. If you merely obtain a response object and forget the body stream, the client can hold connections open too long, exhaust the connection pool, or slow down subsequent requests.

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, the response lifecycle bridges sending a request and returning a business result. JDK HttpClient, Spring RestClient, and Spring WebClient have different APIs, yet all must answer the same questions: how did the server respond, what shape is the body, who owns the body, when is the body considered finished, and what happens if reading fails or is canceled?

After this lesson, you will be able to:

- Read status and headers before deciding how to decode the response.
- Choose an appropriate body reading strategy: buffering in memory, writing to a file, streaming, or discarding.
- Distinguish HTTP error responses from connection errors and decoding errors.
- Manage response bodies in JDK HttpClient, Spring RestClient, and Spring WebClient.
- Release streams/buffers properly so connections can be reused and the system does not leak resources.

## 1. Response Lifecycle from Arrival to Completion

A response consists of status, headers, and body. Status and headers can usually be read as soon as the beginning of the response arrives; the body may already be buffered, still arriving, or empty. How the API grants access to the body determines when the call completes.

~~~text
Send request
    |
    v
Receive status + headers
    |
    v
Inspect status, Content-Type, Content-Length, Retry-After...
    |
    v
Choose body handling strategy
    |---- Read and decode
    |---- Stream / write to file
    |---- Intentionally discard
    |
    v
Body consumed or closed / released
    |
    v
Return business result, or map to error
    |
    v
Release resources; connection/stream can be reused
~~~

Not every request has a response body. For example:

- **204 No Content**: the server confirms success without sending content.
- **304 Not Modified**: the client uses a cached representation; the response carries no new representation.
- **HEAD**: the server returns metadata matching a GET without sending a response body.
- Some APIs return **202 Accepted** with a body describing a background task; others return an empty body. Follow the endpoint contract.

Conversely, a 400 or 500 error response may still carry a body containing an error code, message, or diagnostic details. Do not unconditionally discard error bodies if the application needs business error codes; likewise, do not assume every error body is JSON.

### Who Owns the Response Body?

A response body is usually a resource with a bounded lifecycle. When the body is already collected into a String, byte array, or object, the library may have consumed the data before returning the result. With InputStream, Stream, Flux, or DataBuffer, consumption continues after receiving metadata. In that case, application code must finish reading, closing, or releasing according to the API contract.

A simple rule to remember: **each body is consumed only once**. Reading the body to log it and then reading it again to parse usually fails because the stream is already exhausted. If you need both logging and business processing, read once into a bounded buffer and reuse that read data; do not duplicate a large body just to log it.

## 2. Read Status and Headers Before Decoding the Body

Status reports the HTTP-layer outcome. Headers describe how to interpret the body and related conditions. Before parsing JSON or converting bytes into an object, determine:

1. Is the status among the outcomes allowed by the endpoint?
2. Is special handling required for 204, 304, or a bodyless response?
3. Does Content-Type match the format the client expects?
4. Are there Content-Length, Content-Encoding, Content-Disposition, ETag, Retry-After, or request ID headers that need to be captured?
5. Could the body exceed memory limits or contain sensitive data?

| Header | Meaning When Receiving a Response |
| --- | --- |
| **Content-Type** | Representation format, such as application/json or application/problem+json |
| **Content-Length** | Byte length of the body if provided; not always present |
| **Content-Encoding** | How the body is encoded/compressed, such as gzip |
| **Content-Disposition** | Presentation hint or filename when downloading |
| **ETag** | Representation validator, useful for caching and conditional updates |
| **Retry-After** | Duration or timestamp the server suggests waiting before retrying |
| **WWW-Authenticate** | Challenge information when the server requires authentication |
| **Set-Cookie** | Cookies the server wants the client to store; may appear multiple times |
| **X-Request-ID**, **traceparent** | Correlation/tracing identifiers to link logs across services |

### Handling Multi-Valued Headers

Do not assume each header name has only a single value. For example, Set-Cookie can appear multiple times, each cookie having its own attributes. When the API provides a list of values, preserve each value separately according to the header's rules. Do not arbitrarily join all values with commas.

Header names are case-insensitive. When using a library API, prefer header accessor methods rather than manually converting a map to a string. Example with JDK HttpClient:

~~~java
HttpHeaders headers = response.headers();

String contentType = headers.firstValue("Content-Type").orElse("");
List<String> cookies = headers.allValues("Set-Cookie");
Optional<String> retryAfter = headers.firstValue("Retry-After");
~~~

If the client needs to forward headers to another service, do not blindly copy all incoming headers. Hop-by-hop headers and authentication headers must be handled across trust boundaries; do not forward cookies or Authorization to another host simply because they appeared in a response.

### Status Determines How the Body Is Interpreted

| Outcome | Recommended Handling |
| --- | --- |
| 200, 201 | Check media type and size limit, then decode representation |
| 202 | Read metadata/body describing the task if provided by the API contract |
| 204, 304, HEAD | Do not invoke JSON parser; handle metadata or empty result |
| 400, 401, 403, 404, 409, 422 | Map error by status and API error code; read only the needed portion of the body |
| 429, 503 | Record Retry-After if present; decide retry in the policy layer |
| 500, 502, 504 | Classify upstream/server failure; do not assume all operations are retryable |

JDK HttpClient does not automatically throw an exception simply because the server returned 404 or 500. Code must check statusCode(). Spring retrieve() has default handling for 4xx/5xx and throws a corresponding exception; WebClient also maps error statuses to WebClientResponseException. This difference matters when porting the same logic across libraries.

## 3. Choosing How to Receive the Body by Size and Purpose

There is no single best way to read a body for every endpoint. Choose based on size, content type, processing needs, and resource-bounding requirements.

| Receiving Mode | Suitable When | Risks / Things to Watch |
| --- | --- | --- |
| **String** | Small JSON/text, immediate parsing needed | Buffers entire body on heap; must use correct charset |
| **byte[]** | Small binary payloads or direct byte processing needed | Memory grows with body size |
| **Object/DTO** | API returns JSON/XML matching a known schema | Must verify status, media type, decoding errors, and validation |
| **InputStream** | Need incremental reads, byte limits, or sequential processing | Must close stream even when parsing fails |
| **File/Path** | Large file downloads | Must manage disk space, filenames, permissions, and temp file cleanup |
| **Flux/Publisher** | Large data or time-based streaming | Must consume/cancel properly, respect backpressure, and release buffers |
| **Discard/release** | Endpoint needs no response body | Discarding body must be intentional; still check status and headers |

### Reading in Full vs. Streaming

With String or byte[], the library usually reads the entire body before returning a result. This is simple and works well for small, bounded responses. If the server sends 200 MB of JSON or a large file, buffering everything onto the heap can create memory pressure, increase GC time, or cause an out-of-memory error.

With a stream, the application can process data incrementally. However, streaming does not guarantee safety automatically: code must still enforce total byte limits, time limits, mid-stream error handling, and stream closing. If you read only part of a stream and abort, the library may have to close the connection instead of reusing it; exact behavior depends on the transport.

### Content-Length Does Not Replace Read Limits

Content-Length is useful for detecting large payloads early, yet the header may be absent, especially with streamed transfers. The client needs to count actual bytes while reading and stop if the limit is exceeded. If content is compressed, limits should also apply to decompressed data because a small compressed payload can expand dramatically.

For JSON, verify Content-Type and charset against the API contract. application/problem+json is a JSON type used for structured errors; do not try to decode an HTML error page from a proxy as a success DTO. For file downloads, do not use the filename from Content-Disposition directly as a file path without validating characters, target directory, and write permissions.

## 4. Managing the Response Body in JDK HttpClient

JDK HttpClient splits body reception into BodyHandler and BodySubscriber. A BodyHandler is passed to send() or sendAsync() to decide the body type and how data is consumed. Choosing the handler determines whether the body is buffered in memory, written to a file, returned as a stream, or discarded.

| BodyHandler | Received Body Type | When to Use |
| --- | --- | --- |
| ofString() | String | Small text/JSON, using default UTF-8 or an explicit charset |
| ofByteArray() | byte[] | Small bounded binary payloads |
| ofFile(path) | Path | Downloading content to a file |
| ofInputStream() | InputStream | Sequential reading or enforcing byte limits |
| ofLines() | Stream<String> | Line-by-line processing; must close the stream |
| discarding() | Void | Only need status/headers and not the body |

### Reading Streamed Responses with try-with-resources

When using ofInputStream(), send() may return right after receiving response headers and provide an InputStream for the application to continue reading the body. Thus, receiving HttpResponse **does not mean the body has finished being read**.

The following example bounds the number of bytes read and always closes the stream. Success and error limits are separated to avoid reading an abnormal error body into memory:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpResponse;

static byte[] readAtMost(InputStream input, int maxBytes) throws IOException {
    byte[] bytes = input.readNBytes(maxBytes + 1);
    if (bytes.length > maxBytes) {
        throw new IOException("Response body exceeded allowed limit");
    }
    return bytes;
}

static void handle(HttpResponse<InputStream> response) throws IOException {
    int status = response.statusCode();
    String contentType = response.headers()
            .firstValue("Content-Type").orElse("");

    try (InputStream body = response.body()) {
        if (status == 204 || status == 304) {
            // No new representation to parse.
            return;
        }

        if (status >= 200 && status < 300) {
            byte[] bytes = readAtMost(body, 1_000_000);
            if (!contentType.startsWith("application/json")) {
                throw new IOException("Content-Type is not JSON");
            }
            // Example assumes API contract uses UTF-8.
            String json = new String(bytes, java.nio.charset.StandardCharsets.UTF_8);
            System.out.println("Received JSON with " + json.length() + " characters");
        } else {
            byte[] errorBytes = readAtMost(body, 16_384);
            // Map status and errorBytes to a sanitized internal error.
            System.err.println("HTTP status: " + status
                    + ", error bytes: " + errorBytes.length);
        }
    }
}
~~~

This snippet illustrates the stream lifecycle, not a complete JSON decoder. In a real application, parse using a JSON mapper, validate the schema, and never log sensitive error bodies. If the limit is exceeded, an exception is thrown inside the try block, yet close() is still invoked.

### Other Handlers and Completion Timing

- **ofString() / ofByteArray()**: the body is consumed before send() returns the response; convenient, but size must be bounded.
- **ofFile(path)**: data is written to a file; only use a validated target path, and manage temporary files and access permissions.
- **ofLines()**: returns Stream<String>; close the stream with try-with-resources after processing.
- **discarding()**: use when an endpoint needs no body, such as certain DELETE or HEAD calls. Still inspect status and headers.
- **ofInputStream()**: close the InputStream after reading or when deciding to cancel.

If you read only part of the body and close the stream, the client may not be able to reuse that HTTP/1.1 connection because unread data remains. When the body is fully read and the transport allows it, the connection can return to a reusable state. With HTTP/2, finishing or canceling the body frees the corresponding stream; the physical connection can keep serving other requests.

### Asynchronous Handling and Request Cancellation

With sendAsync(), the future completes according to the chosen body handler. If the handler returns an InputStream, the future may complete when the stream is ready while reading the stream remains the application's responsibility. Therefore, the callback handling the response must close the stream. If the task is canceled, inspect the cancellation behavior of both the future and the stream so background processing does not keep holding resources.

If you need a small result, choose a handler that collects a bounded body. If you need a stream, clearly define where ownership of the stream is received and where it is closed. Do not pass an InputStream across multiple layers without specifying which layer is responsible for closing it.

## 5. Managing Responses with Spring RestClient

RestClient is Spring Framework's synchronous fluent API. It fits when an application makes synchronous request/response HTTP calls and wants to convert bodies to DTOs via HttpMessageConverter.

### retrieve() When Converting the Body to a Data Type

Example reading a product:

~~~java
ResponseEntity<Product> entity = restClient.get()
        .uri("/v1/products/{id}", productId)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .toEntity(Product.class);

int status = entity.getStatusCode().value();
HttpHeaders headers = entity.getHeaders();
Product product = entity.getBody();
~~~

toEntity() returns status, headers, and the converted body. With body(Product.class), the application receives only the body; with toBodilessEntity(), it receives status and headers without requiring a body DTO. These choices make it explicit in code whether an endpoint needs response content.

By default, retrieve() handles 4xx/5xx statuses by throwing an exception in the RestClientResponseException family. You can customize this with onStatus():

~~~java
Product product = restClient.get()
        .uri("/v1/products/{id}", productId)
        .retrieve()
        .onStatus(HttpStatusCode::isError, (request, response) -> {
            throw new RemoteServiceException(
                    "Product service returned HTTP "
                            + response.getStatusCode().value());
        })
        .body(Product.class);
~~~

RemoteServiceException in the example is an application exception. If error content is needed, read a bounded amount and mask sensitive data inside the status handler. Do not read the response body in the handler and expect a downstream converter to read the same body again.

### exchange() When Custom Decisions on Status and Headers Are Needed

exchange() exposes the request and response to write logic based on status, headers, and body:

~~~java
Product product = restClient.get()
        .uri("/v1/products/{id}", productId)
        .exchange((request, response) -> {
            int status = response.getStatusCode().value();
            HttpHeaders headers = response.getHeaders();

            if (status == 204) {
                return null;
            }
            if (status < 200 || status >= 300) {
                throw new RemoteServiceException("HTTP " + status);
            }
            return response.bodyTo(Product.class);
        });
~~~

When using exchange(), the callback code is responsible for checking the status and deciding how to read the body; retrieve()'s default status handler mechanism is not automatically applied for that logic. Spring closes the response after the callback completes. Therefore, read/convert the body directly inside the callback and do not return a stream tied to the closed response outside the callback.

### When to Choose toBodilessEntity()?

For endpoints returning 204 or operations that only need status/headers, use the bodyless response form:

~~~java
ResponseEntity<Void> result = restClient.delete()
        .uri("/v1/products/{id}", productId)
        .retrieve()
        .toBodilessEntity();

if (result.getStatusCode().is2xxSuccessful()) {
    // Deletion succeeded according to the API contract.
}
~~~

Do not call body(String.class) just to get an empty string when the endpoint returns no content. Expressing intent accurately avoids unnecessary parsing and clarifies response-handling responsibilities.

## 6. Managing Responses with Spring WebClient

WebClient is a reactive API typically used with Reactor and an asynchronous transport. The body can be converted into a Mono<T> or Flux<T>. An important difference: creating a Mono/Flux does not mean the request has executed; the publisher runs only when subscribed.

### retrieve() for Standard Processing Flows

~~~java
Mono<Product> product = webClient.get()
        .uri("/v1/products/{id}", productId)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .onStatus(HttpStatusCode::isError, response ->
                response.bodyToMono(String.class)
                        .defaultIfEmpty("")
                        .map(body -> new RemoteServiceException(
                                "HTTP " + response.statusCode().value()
                                        + ": " + sanitize(body))))
        .bodyToMono(Product.class);
~~~

In this example, the error body is consumed inside onStatus() and mapped to an application exception. The success body is decoded into Product. sanitize() filters content before putting details into error messages/logs; tokens, cookies, or personal data should never be included in exception messages.

Commonly used options:

| API | Result | Purpose |
| --- | --- | --- |
| bodyToMono(Product.class) | Mono<Product> | A single object or empty |
| bodyToFlux(Product.class) | Flux<Product> | Multiple items, processed sequentially on demand |
| toEntity(Product.class) | Mono<ResponseEntity<Product>> | Need status, headers, and body |
| toBodilessEntity() | Mono<ResponseEntity<Void>> | Need metadata, no body needed |
| bodyToMono(byte[].class) | Mono<byte[]> | Small, bounded byte payload |

Body-collecting APIs such as String, byte[], or a single DTO fit size-controlled responses. For large responses, use Flux/streaming and configure appropriate codec memory limits. Never call collectList() on an unbounded or huge stream merely for convenience.

### exchangeToMono() and exchangeToFlux() When Branching by Status

When logic needs to read status and headers first before deciding how to decode, use exchangeToMono() or exchangeToFlux():

~~~java
Mono<Product> product = webClient.get()
        .uri("/v1/products/{id}", productId)
        .exchangeToMono(response -> {
            int status = response.statusCode().value();
            HttpHeaders headers = response.headers().asHttpHeaders();

            if (status == 204) {
                return response.releaseBody().then(Mono.empty());
            }
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(Product.class);
            }
            return response.createException()
                    .flatMap(error -> Mono.error(error));
        });
~~~

The callback can read headers, inspect status, and choose how to transform the body. When the publisher returned from the callback completes, WebClient automatically releases any unconsumed body. If you want to release explicitly before returning an empty result, call releaseBody() as shown. Do not pass a ClientResponse out of the callback to read arbitrarily after the callback ends.

### A Publisher Must Have a Consumer

This is a major difference from synchronous APIs:

~~~java
Mono<Product> result = webClient.get()
        .uri("/v1/products/{id}", productId)
        .retrieve()
        .bodyToMono(Product.class);

// The request runs when the publisher is subscribed.
result.subscribe(this::handleProduct, this::handleError);
~~~

In Spring WebFlux applications, normally **return the publisher** to the framework so it manages the subscription. In reactive services, chain publishers with map, flatMap, and onErrorResume instead of calling block() or manually calling subscribe() in the middle of a pipeline. Calling block() on an event loop can stall a thread serving many requests; calling subscribe() detaches the execution from the pipeline, making error tracking, cancellation, and lifecycle management difficult to control.

### When Handling DataBuffer Directly

Spring's standard decoders normally manage buffers when converting bodies into DTOs or common types. If an application receives DataBuffer directly via bodyToFlux(DataBuffer.class) or works at the connector level, it must release buffers after processing. Some transports use pooled/direct buffers; failing to release properly can leak off-heap memory.

Conceptual example:

~~~java
Flux<DataBuffer> buffers = response.bodyToFlux(DataBuffer.class);

Mono<Void> processing = buffers.doOnNext(buffer -> {
    try {
        // Read/write buffer within this processing scope.
    } finally {
        DataBufferUtils.release(buffer);
    }
}).doOnDiscard(DataBuffer.class, DataBufferUtils::release)
  .then();
~~~

This illustrates buffer ownership; real code must properly handle cases where downstream retains a buffer, transfers ownership, or cancels the publisher. Never release a buffer before an asynchronous operation has finished using it. Whenever possible, prefer bodyToMono(Dto.class) or bodyToFlux(Dto.class) so standard decoders manage buffer lifecycles.

## 7. What Happens if Reading the Body Fails or Is Canceled?

A response can be interrupted mid-read:

- The server closes the connection before sending the full body.
- A read timeout occurs mid-stream.
- JSON/XML is malformed or the charset is invalid.
- The body exceeds the size limit.
- The user cancels the request or the client hits its deadline.
- A reactive downstream cancels the subscription because it no longer needs data.

Distinguish three categories of errors:

| Error Category | Example | Is There an HTTP Response? |
| --- | --- | --- |
| **HTTP error status** | 404, 429, 503 | Yes; status and headers were received |
| **Transport/network** | DNS failure, TLS error, connection reset, timeout before response arrives | Possibly no |
| **Body/decode** | Malformed JSON, truncated body, charset/decompression error | Usually status/headers arrived, but the body did not complete |

Do not turn every failure into an "HTTP 500" message. If the client received 200 and then the body was truncated, that is an incomplete response—not the server returning status 500. Preserve status, request ID, and error category for accurate diagnosis.

### Cleanup Must Run Even When Exceptions Occur

With synchronous APIs, use try-with-resources for streams or resources that have close(). Do not place close() only at the end of the success branch; if the parser throws an exception, the resource must still be closed.

With reactive APIs, chain processing logic within the same publisher so cancellation propagates back upstream to the source. If managing DataBuffer manually, release it in both error and cancellation branches according to ownership rules. Do not fire off a side subscription to read the body and ignore its result or errors.

### Do Not Retry While the Old Response Still Holds Resources

If you decide to retry, first close/consume the current response. Only then wait for backoff and send the new request. This avoids holding a stream or connection throughout the wait period. Also check whether the request body can be replayed: a file stream or one-shot publisher cannot necessarily be sent again.

Retries still require idempotency and an overall deadline. Closing the response only releases resources; it does not prove the server has not executed the business operation.

## 8. Releasing the Body Enables Connection Reuse

HTTP clients typically reuse connections to reduce DNS, TCP, and TLS overhead. Reusability depends on the transport, protocol, pool policy, and connection health. Handling the response body is part of the connection lifecycle.

### HTTP/1.1

With HTTP/1.1, if a response body has not been fully read, the client cannot arbitrarily start another response on the same connection as though the leftover body did not exist. The client may have to drain the remainder or close the connection. Closing a stream early can cause that connection to be evicted from the pool.

### HTTP/2 and HTTP/3

HTTP/2 and HTTP/3 multiplex multiple streams over a single connection. When a response body is properly consumed or canceled, its stream can finish and release resources so other streams can proceed. That does not mean the application can ignore the body: an unreleased stream can still occupy resources or affect flow control.

### Practical Rules

1. Use a long-lived, shared HTTP client when the library/transport supports pooling; do not create a new client per request without reason.
2. Consume the body completely when data is needed and you want the transport to have the opportunity to reuse the connection.
3. Close the stream when stopping early; accept that the connection may be discarded rather than trying to hold onto an incomplete response.
4. For endpoints that need no body, choose a discarding handler or bodiless/release API.
5. Enforce limits on concurrent requests, body size, and processing time; a connection pool does not replace these bounds.
6. Monitor active connections, pool wait time, timeout errors, and response cancellation rates to catch leaks.

You cannot guarantee every body close keeps the connection or every full read definitely allows reuse. The server may send Connection: close, the idle timeout may expire, a proxy may drop the connection, or the transport may choose to discard a faulty connection.

## 9. Designing a Response Handler with Clear Responsibilities

A maintainable client layer should separate responsibilities:

- **Transport**: send requests and receive responses.
- **Response inspection**: read status, headers, request ID, and determine whether a body is expected.
- **Body decoding**: decode according to Content-Type and schema, with size limits.
- **Error mapping**: map status/error payloads into business or integration errors.
- **Resource lifecycle**: ensure streams/buffers are consumed, closed, or released.
- **Observability**: record duration, status, size, and errors without exposing sensitive data.

Do not let multiple layers read the same body. For instance, a logging layer reading the body first and a decoder layer reading it later causes an exhausted-stream error. Instead, the layer owning the response reads once and passes the parsed object or bounded data to the next layer.

### Internal Results Should Retain Enough Context

An integration result type might include:

| Field | Purpose |
| --- | --- |
| statusCode | Distinguish HTTP outcomes |
| requestId / traceId | Correlate logs across client, gateway, and server |
| Selected headers | Keep ETag, Retry-After, Content-Type, or needed metadata |
| data | Validated DTO or content |
| duration | Time taken by the call |
| errorCategory | Distinguish HTTP, network, timeout, and decode errors |

There is no need to retain all headers or raw bodies if the business layer does not use them. Storing minimal, selective data avoids accidentally leaking cookies, tokens, personal info, or large payloads into logs and caches.

## 10. Testing the Response Lifecycle

An HTTP client must be tested for both returned data and resource release. Test cases should simulate:

| Scenario | What to Verify |
| --- | --- |
| 200 valid JSON | Correctly reads status, headers, charset, and DTO |
| 201 with Location | Preserves the new resource URI |
| 202 with task body | Does not treat Accepted as business completion |
| 204, 304, and HEAD | Does not unnecessarily invoke the body parser |
| 400/422 with JSON error | Maps error and reads body once |
| 500 returning HTML or empty body | Does not assume every error is JSON |
| 429 with Retry-After | Preserves metadata and enforces retry policy in the right layer |
| Very large body or missing Content-Length | Enforces actual byte limit without unbounded heap buffering |
| Body truncated mid-stream | Reports the right body/transport error category and closes resources |
| Stream only partially read | Verifies stream is closed and connections do not leak |
| Reactive subscriber cancels mid-stream | Cancels upstream and releases DataBuffer |
| Multiple Set-Cookie headers | Preserves distinct values |
| Server closes connection after response | Client recovers per transport policy |
| Repeated calls with a small pool | Active streams/connections held do not grow unbounded |

You can use a mock HTTP server to control status, headers, body, latency, and connection drops. With Spring, test both retrieve() and exchange() paths since they have different status-handling rules. With WebClient, test both normally completing publishers and canceled publishers.

## 11. Checklist Before Putting Response Handling into Production

1. Have you identified all statuses the endpoint can return, including 204/304 and errors?
2. Are required headers read before the body is consumed?
3. Are Content-Type, charset, and schema verified before decoding?
4. Are body size limits enforced, including error bodies and decompressed data?
5. Have you chosen the right body mode: DTO, String, byte array, stream, file, or discard?
6. For synchronous streams, is close() executed in all success and error branches?
7. With RestClient exchange(), is the body processed inside the callback before the response closes?
8. With WebClient, is the publisher wired into the pipeline with cancellation handled?
9. If using DataBuffer directly, are ownership and release timing clear?
10. Is the response consumed/closed before retrying or returning control to the caller?
11. Do logs include status, duration, request ID, and error category while masking sensitive data?
12. Have you tested large bodies, truncated bodies, timeouts, cancellation, and connection pooling?

### Self-Check

1. JDK HttpClient uses BodyHandlers.ofInputStream(). Once send() returns HttpResponse, has the body been completely read?
2. An endpoint returns 204, yet the code always calls the JSON decoder. How should the handling change?
3. Why can reading Set-Cookie as a single value lose information?
4. How do RestClient retrieve() and exchange() differ in handling error statuses?
5. WebClient returns Mono<Product>, but there is no subscriber. Has the request definitely executed?
6. A WebClient pipeline receives DataBuffer directly. What can happen if buffers are not released?
7. A client reads only the first 1 KB of a 20 MB response and closes the stream. Can connection reuse be guaranteed?

**Suggested answers:** (1) No; with this handler, the application still must read and close the InputStream. (2) Check status/empty body first, use a bodyless API, or skip calling the decoder. (3) A response can have multiple Set-Cookie headers; each value must be preserved. (4) retrieve() provides default 4xx/5xx handling customizable via onStatus; exchange() leaves status checks to the callback. (5) No; reactive publishers execute when subscribed. (6) Pooled/direct memory can leak. (7) No; closing early can cause the transport to discard the connection, depending on protocol and implementation.

### References

- [Java SE — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): ways to receive and consume response bodies.
- [Java SE — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): HTTP response status, headers, and body.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, WebClient, and exchanging responses.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive response and body handling.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP response status, headers, and semantics.

Response handling is complete only when the application has extracted all required information and terminated ownership of the body. Making this step explicit helps HTTP clients return accurate results, avoid resource leaks, and maintain stable throughput under concurrent requests.
