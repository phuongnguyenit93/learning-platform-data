# Content-Length, Chunked Transfer, and HTTP Client Library Limits

When sending an HTTP request with a body, an application must let the receiver know **how many bytes belong to the body** and **when the body ends**. In HTTP/1.1, two common mechanisms are the **Content-Length** field and **Transfer-Encoding: chunked**. In HTTP/2 and HTTP/3, bodies are carried inside protocol frames/streams, so body termination works differently from HTTP/1.1. These differences directly affect sending JSON, uploading files, streaming data, reusing persistent connections, setting timeouts, and handling errors.

This lesson belongs to the **HTTP Requests** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Within the scope of designing reliable HTTP clients for service-integration applications, learners will use **JDK HttpClient**, **Spring RestClient**, and **Spring WebClient** to send bodies of known or unknown length while recognizing what the library handles automatically. These rules must coordinate with URIs, headers, methods, authentication, retries, connection management, observability, and testing abnormal network conditions.

By the end of this lesson, you should be able to:

- Understand that **Content-Length** measures **octets (bytes)** of HTTP message content—not Java character count, JSON object size, or total TCP/TLS wire bytes.
- Explain **chunked transfer coding** and why individual chunk sizes are not business message boundaries.
- Distinguish framing in **HTTP/1.1** from **HTTP/2/HTTP/3**.
- Know when a body publisher, message converter, or connector can determine length upfront and when it must stream with unknown length.
- Avoid bugs such as **wrong Content-Length**, declaring **Content-Length and Transfer-Encoding** together, sending non-replayable bodies, and buffering excessively large payloads.
- Design and test requests against servers/proxies with size limits, no chunked support, dropped connections, or slow responses.

## 1. Why Does HTTP Need Body Boundaries?

Consider a reused HTTP/1.1 connection sending multiple requests. If the first request carries a body, the receiver must know which bytes belong to that request's body and which byte starts the next request. Reading too few bytes corrupts content; reading too many misinterprets payload bytes as another request.

Example request containing the ASCII content **hello**:

~~~http
POST /messages HTTP/1.1
Host: api.example.com
Content-Type: text/plain; charset=utf-8
Content-Length: 5

hello
~~~

The value **5** counts the five bytes of **hello**, excluding the request line, headers, blank separator line, or outer TLS overhead. On HTTP/1.1 connections, the receiver uses framing info to tell where the message ends and safely continue reusing the connection.

Not every HTTP request has a body. **GET** usually sends no body; **POST/PUT/PATCH** usually do, yet the method alone does not dictate that a body must exist or have a fixed size. How bodies are transmitted also depends on the HTTP version, client API, and upstream capabilities.

### 1.1. Do Not Confuse Four Types of Size

| Quantity | What Does It Measure? | Example |
| --- | --- | --- |
| **String length** | Language/runtime character units; Java's **String.length()** counts UTF-16 code units. | A string with Vietnamese diacritics can take more UTF-8 bytes than UTF-16 units. |
| **Content-Length** | Number of **octets** in the HTTP message content per the field's semantics. | JSON after serialization, UTF-8 encoding, and (if applied) content encoding. |
| **Wire data size** | Includes HTTP/1.1 chunked framing bytes, headers, HTTP/2 frames, and TLS/TCP overhead depending on where measured. | Usually larger than the declared body length. |
| **Decoded object size** | Data the application works with after decompression and JSON parsing. | Can be dramatically larger than the compressed body sent on the wire. |

**Content-Length is not a resource limit.** It expresses framing and validates length; the application must still enforce body size policies, memory bounds, read rates, and processing deadlines.

## 2. Content-Length: Content Bytes, Not Character Count

In HTTP, **Content-Length** is a non-negative decimal integer indicating the octet count of the message content when properly declared. Example:

~~~http
POST /messages HTTP/1.1
Host: api.example.com
Content-Type: text/plain; charset=utf-8
Content-Length: 8

cà phê
~~~

The text **cà phê** has six visible characters yet occupies **8 bytes in UTF-8**: **c** (1) + **à** (2) + space (1) + **p** (1) + **h** (1) + **ê** (2). If a developer takes **String.length() = 6** and sets **Content-Length: 6**, the server may read only six bytes, receive a truncated body, or break request boundaries.

In Java, compute actual bytes after choosing the charset:

~~~java
import java.nio.charset.StandardCharsets;

String text = "cà phê";
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

System.out.println(text.length()); // 6 UTF-16 code units
System.out.println(bytes.length);  // 8 UTF-8 bytes
~~~

For JSON, never infer length from field counts, array counts, or pre-serialization string length. A library may escape characters, change encodings, inject fields, or apply compression:

~~~java
String json = "{\"name\":\"cà phê\"}";
byte[] payload = json.getBytes(StandardCharsets.UTF_8);

// This is the actual UTF-8 body length if sending these exact bytes.
int bodyByteCount = payload.length;
~~~

Points to remember:

1. **Content-Length** must reflect the **actual body data sent**. If using **Content-Encoding: gzip**, the length must be the byte count of the **compressed body**, not the original text.
2. **Chunked** adds framing bytes such as hex chunk sizes and **CRLF** delimiters; they **must not be added into Content-Length** because Content-Length is not used alongside chunked framing in valid HTTP/1.1 messages.
3. If the body is a stream of unknown length, the client **must not guess** a number. Let the library pick valid framing or build a fixed-length body if required by upstream.
4. A **Content-Length** in a response does not guarantee the application receives the whole body: the connection can drop mid-stream. Check for errors while reading the body and never treat truncated data as success.

### 2.1. Zero Content-Length vs No Body

**Content-Length: 0** describes content of zero length. A bodyless request is sometimes sent with this value; other times the library omits Content-Length depending on request semantics and protocol.

In particular, responses to **HEAD**, **1xx**, **204 No Content**, and **304 Not Modified** **have no message body** per HTTP semantics, even though responses like HEAD/304 may include a Content-Length reflecting the content size that **would appear** on a matching GET response. Therefore, **never inspect Content-Length alone to conclude a response carries a body**.

## 3. HTTP/1.1: Two Common Framing Mechanisms

HTTP/1.1 must clearly identify where a body ends in a byte stream. Key cases:

| HTTP/1.1 Case | How End of Body Is Detected | Notes |
| --- | --- | --- |
| Valid **Content-Length: N**, no Transfer-Encoding | After exactly **N bytes** of content. | Useful when size is known upfront; helps detect missing/extra data. |
| Valid **Transfer-Encoding: chunked** | After a **zero-size final chunk** and terminating trailers. | Fits unknown upfront lengths or progressive streaming. |
| Request with neither Content-Length nor Transfer-Encoding | Under standard framing rules, **body length is 0**. | Do not treat requests as "read until socket close." |
| Valid response with neither mechanism and allowed to carry a body | May use **connection close** to signal end of body. | Hard to tell normal completion from dropped connections; prevents connection reuse. |
| Responses to HEAD, 1xx, 204, 304 | No body per protocol rules. | Do not apply regular body-reading logic just because Content-Length is present. |
| 2xx response to a successful CONNECT | Connection becomes a tunnel. | Stop interpreting subsequent bytes as a regular HTTP response body. |

These are core framing concepts rather than the full message-length algorithm in RFC 9112. A proxy may read a client body under one mechanism and forward it to the origin using another. Thus, framing headers observed at an endpoint may **differ** from headers on an earlier hop before the proxy.

### 3.1. Closing the Connection Is Not a Good Request Streaming Strategy

Waiting for connection close to mark end of body **is not** a normal HTTP/1.1 request framing strategy. When request body length is unknown, HTTP/1.1 clients normally use **chunked**; some legacy upstreams, proxies, or gateways may refuse it.

For close-delimited **responses**, the receiver reads until the connection closes, making it hard to distinguish an intentional close after sending all bytes from a mid-stream network drop. Consequently, responses should use explicit framing whenever possible, and clients must still check for I/O errors while reading.

## 4. How Does Transfer-Encoding: chunked Work?

**Chunked transfer coding** is how HTTP/1.1 splits a body into **chunks at the HTTP framing layer**. Each chunk consists of:

1. A line containing the chunk size in **hexadecimal**, optionally followed by chunk extensions.
2. **CRLF**, followed by the exact number of data bytes in that chunk.
3. **CRLF** terminating the chunk.
4. A **zero-size chunk** ending the data sequence, optionally followed by trailers and a final empty line.

Example at the **wire** level. The **\r\n** markers below denote **two CRLF bytes**, not literal backslash, r, n characters:

~~~text
POST /ingest HTTP/1.1\r\n
Host: api.example.com\r\n
Content-Type: text/plain\r\n
Transfer-Encoding: chunked\r\n
\r\n
5\r\n
hello\r\n
6\r\n
world!\r\n
0\r\n
\r\n
~~~

Here:

- **5** is hex for the 5 bytes of **hello**.
- **6** is the 6 bytes of **world!**.
- **0** ends the transmission; there is no **Content-Length** in this message.
- After **chunked decoding**, the application receives one continuous body: **helloworld!**.

Wire chunk sizes **are not a contract for business message boundaries**. Sending two JSON objects as two chunks does not guarantee the server receives two separate objects. Proxies may dechunk, rechunk, or buffer and retransmit; HTTP/2 and HTTP/3 have no chunked transfer coding at all. When distinct messages are needed, use **NDJSON, multipart, length-prefixing, SSE**, or an appropriate data protocol.

### 4.1. Chunked vs Multipart vs TCP Packets

| Technique | Layer / Meaning | Preserves Business Message Boundaries? |
| --- | --- | --- |
| **Transfer-Encoding: chunked** | HTTP/1.1 body framing. | **No**; chunks can be re-segmented by intermediaries. |
| **multipart/form-data** | **Body content format** containing multiple delimited parts. | Preserves part boundaries per the multipart format. |
| **NDJSON** | JSON lines separated by newlines at the application layer. | Can preserve them if the receiver parses lines per spec. |
| **TCP segment** | Network transport unit. | **No**; apps read a byte stream and must not infer messages from segments. |
| **HTTP/2 DATA frame** | HTTP/2 framing unit. | **No**; frame boundaries are not business data boundaries. |

**Chunked does not mean asynchronous or reactive.** Blocking clients can emit chunked bodies; reactive clients can send fixed Content-Length bodies. Conversely, a large body with Content-Length can still be written progressively across multiple write calls.

### 4.2. Trailers and Library Support

Chunked encoding allows trailer fields after the final chunk. They can carry metadata only known after streaming finishes, yet **not every client, server, proxy, or API framework supports reading/sending trailers uniformly**. Never design security checks or business confirmations relying solely on trailers without end-to-end testing.

Notably, **Transfer-Encoding** is hop-by-hop framing info for one HTTP/1.1 leg; it can be altered by intermediaries. Never treat its presence as proof that the destination server saw the exact same chunk boundaries the client sent.

## 5. HTTP/2 and HTTP/3 Do Not Use Chunked Transfer Coding

In **HTTP/2**, bodies are carried in **DATA frames**, and stream completion is signaled via the **END_STREAM** flag rather than a zero-size HTTP/1.1 chunk. In **HTTP/3**, bodies are likewise carried in DATA frames over QUIC streams and ended via stream termination.

Therefore:

- **Never send Transfer-Encoding: chunked in HTTP/2 or HTTP/3**. Chunked transfer coding belongs to HTTP/1.1; HTTP/2 forbids Transfer-Encoding and does not use it to frame requests.
- **Content-Length may still appear** in HTTP/2 and HTTP/3. When present, it must match the total content bytes received per protocol rules.
- If total length is unknown when starting, the client can emit DATA frames incrementally and close the stream **without declaring Content-Length**.
- **DATA frames** are not HTTP/1.1 "chunks." Do not equate each frame with one data event or one application object.
- Gateways translating HTTP/2/3 to HTTP/1.1 must pick valid framing on **each leg**, such as determining Content-Length or using chunked when appropriate.

Diagram of the same unknown-length body across versions:

~~~mermaid
flowchart TB
    A["Body generated progressively by app"] --> B{"HTTP Version"}
    B -->|"HTTP/1.1"| C["Transfer-Encoding: chunked"]
    C --> D["Chunks + final 0 chunk"]
    B -->|"HTTP/2"| E["DATA frames + END_STREAM"]
    B -->|"HTTP/3"| F["DATA frames on QUIC stream"]
    D --> G["Server receives logical body"]
    E --> G
    F --> G
~~~

Configuring a client to "prefer HTTP/2" **does not guarantee every connection uses HTTP/2**: the actual version depends on the server, TLS/ALPN, proxies, and fallback. In tests, observe the **negotiated HTTP version**, not just client settings.

## 6. At Which Layer Do HTTP Client Libraries Decide Framing?

Applications usually build a **body** and hand it to an HTTP client. The client/connector chooses how to transmit bytes based on protocol version, HTTP method, body publisher, request factory, and connection capabilities.

| Layer | What Does It Know? | Typical Role |
| --- | --- | --- |
| Business code | DTO, file, byte[], publisher/stream. | Chooses data, format, validation, size policies. |
| Serializer/message converter/codec | How to convert DTOs into JSON/XML/bytes. | Encodes data; may know size if buffered or pre-serialized. |
| Body publisher / output stream | Ready bytes or progressively generated bytes; may or may not know total length. | Supplies data and, in some APIs, declares body length. |
| HTTP client/connector | HTTP version, connection, request headers, streaming support. | Selects Content-Length/chunked/DATA frames and sends bytes. |
| Proxy/gateway/server | Incoming connection framing and infrastructure policy. | May buffer, translate protocols, reframe, or reject requests. |

Three practical rules follow from this:

**First:** when using high-level APIs, let the library **automatically set Content-Length or Transfer-Encoding**. Never manually add both headers "just in case."

**Second:** never assume **a small DTO always produces Content-Length**. Some libraries/connectors buffer to learn the size before sending, while others stream with unknown length; interceptors, filters, or proxies can also alter transmission.

**Third:** "streaming" is an **end-to-end path property**. If a logging layer, retry interceptor, JSON serializer, or proxy buffers the entire body, the application loses memory-efficiency benefits even if the outer API accepts a Publisher.

## 7. JDK HttpClient: `BodyPublisher` and `contentLength()`

JDK **java.net.http.HttpClient** encapsulates outbound bodies in **HttpRequest.BodyPublisher**. Every publisher exposes **contentLength()**:

- Returns a **non-negative** number if exact total byte count is known (including **0** for an empty body).
- Returns **-1** if length is unknown.

This value helps the library pick valid framing; it **does not mean the application should manually set the Content-Length header**.

### 7.1. Known-Length Body

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .version(HttpClient.Version.HTTP_1_1)
        .build();

String json = "{\"message\":\"cà phê\"}";

HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8);

System.out.println(body.contentLength()); // Actual UTF-8 byte count

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.com/v1/messages"))
        .header("Content-Type", "application/json; charset=utf-8")
        .timeout(Duration.ofSeconds(5))
        .POST(body)
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

**ofString** knows the exact byte length after encoding with the specified charset; **ofByteArray** knows the array length; **noBody()** has length 0. For **ofFile(Path)**, the library can determine file size for fixed-length sending per its implementation, though the file can still change while sending; when integrity matters, keep the file immutable during the request.

In the snippet, **HTTP_1_1** is specified to illustrate framing; never guess the negotiated protocol without observing the connection. **api.example.com** is a placeholder address.

### 7.2. Unknown-Length Body

**BodyPublishers.ofByteArrays** accepts an **Iterable<byte[]>** consumed to produce the body. Total byte count is not necessarily known when creating the publisher:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.util.List;

Iterable<byte[]> pieces = List.of(
        "dòng thứ nhất\n".getBytes(StandardCharsets.UTF_8),
        "dòng thứ hai\n".getBytes(StandardCharsets.UTF_8));

HttpRequest.BodyPublisher streamingBody =
        HttpRequest.BodyPublishers.ofByteArrays(pieces);

System.out.println(streamingBody.contentLength()); // -1: unknown

HttpRequest streamingRequest = HttpRequest.newBuilder(
                URI.create("https://api.example.com/v1/ingest"))
        .header("Content-Type", "text/plain; charset=utf-8")
        .POST(streamingBody)
        .build();
~~~

On HTTP/1.1, a body publisher with unknown length normally leads the client to use **Transfer-Encoding: chunked**. On HTTP/2, data goes out in DATA frames without chunked coding. Never add **Transfer-Encoding** manually in code to "enable streaming"; verify behavior against the actual protocol version and implementation.

The JDK also provides **BodyPublishers.ofInputStream(Supplier&lt;? extends InputStream&gt;)** and **BodyPublishers.fromPublisher(Flow.Publisher&lt;? extends ByteBuffer&gt;)**. With **fromPublisher(publisher, contentLength)**, supplying a length is a **promise of the exact byte count the publisher will emit**: declaring the wrong count can cause transfer failure, corrupted bodies, or hangs. Only use the length-taking overload when the exact emitted byte count is guaranteed.

### 7.3. Never Manually Set Content-Length on `HttpRequest.Builder`

**JDK HttpClient** restricts certain headers at the builder level, typically including **Content-Length**, because transport manages it. The following is **not** how to do it:

~~~java
// Avoid: Content-Length is determined by BodyPublisher and the HTTP client.
HttpRequest.newBuilder(uri)
        .header("Content-Length", "123")
        .POST(HttpRequest.BodyPublishers.ofString(json))
        .build();
~~~

Under normal JDK configuration, adding a restricted header throws **IllegalArgumentException**. Never bypass restricted-header checks to hack framing; the sustainable approach is choosing a BodyPublisher that expresses the true length or streaming semantics.

### 7.4. `Expect: 100-continue` Is Not `Content-Length`

When sending a large body, the client may want to wait for the server's response to the headers before transmitting the body. The JDK supports:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .expectContinue(true)
        .POST(body)
        .build();
~~~

This involves **Expect: 100-continue** and the interim **100 Continue** response. It can avoid uploading a large body when the server rejects the request upfront, though actual behavior depends on server/proxy/client support and timeouts. **100 Continue does not declare total body length**, does not replace Content-Length/chunked, and should not serve as the sole size-control mechanism.

## 8. Spring RestClient: Message Converters and Request Factories

**Spring RestClient** offers a synchronous API, while Content-Length calculation and body transmission depend on the **HttpMessageConverter**, **ClientHttpRequestFactory**, and underlying HTTP implementation.

Example sending a DTO as JSON (assuming a JSON converter such as Jackson is present):

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record EventPayload(String message) {}

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

restClient.post()
        .uri("/v1/events")
        .contentType(MediaType.APPLICATION_JSON)
        .body(new EventPayload("Đơn hàng mới"))
        .retrieve()
        .toBodilessEntity();
~~~

**RestClient** delegates to a matching converter to turn **EventPayload** into bytes. Some setups buffer to learn size before sending; others stream with unknown length. **Do not assume Content-Length is always present just because the body is a DTO.** Inspect the request factory and capture real requests on a test server.

If you already hold the exact content as `byte[]`:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.http.MediaType;

byte[] payload =
        "{\"message\":\"cà phê\"}".getBytes(StandardCharsets.UTF_8);

restClient.post()
        .uri("/v1/events")
        .contentType(MediaType.APPLICATION_JSON)
        .body(payload)
        .retrieve()
        .toBodilessEntity();
~~~

**byte[]** has a known size and is reasonable when the upstream **requires** a known request length. However, creating `byte[]` keeps the whole payload in memory. For multi-gigabyte files, avoid loading the entire file into RAM just to generate Content-Length; prefer file streaming with known size or an upload protocol supported by the partner.

### 8.1. When RestClient Needs to Stream

RestClient can write streaming bodies via APIs matching your Spring version and chosen request factory. However, **not every factory supports streaming, buffering, replay, and redirects identically**. When streaming large bodies:

1. Pick a request factory/underlying client with documented behavior.
2. Verify whether the source has a known size and is re-readable.
3. Avoid interceptors that log full bodies or serializers that buffer unboundedly.
4. Verify actual **HTTP version**, **Content-Length/Transfer-Encoding**, byte count received on the server, and cancellation behavior.

For systems needing heavy streaming or explicit backpressure, **WebClient** often provides a cleaner API; imperative systems can still use appropriate client streaming without rewriting the architecture to reactive.

## 9. Spring WebClient: Publishers Do Not Guarantee `Content-Length`

**Spring WebClient** expresses bodies through codecs, **BodyInserter**, and Publishers. The reactive API supports progressive emission and Publisher backpressure, yet **it does not guarantee the connector will not buffer** or that **each `onNext` equals one chunk on the wire**.

### 9.1. Small, Known-Size Body

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .build();

String json = "{\"message\":\"cà phê\"}";

Mono<Void> response = webClient.post()
        .uri("/v1/events")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(json)
        .retrieve()
        .bodyToMono(Void.class);
~~~

**bodyValue** passes a value to the codec. It is not a command forcing chunked or Content-Length; final framing is managed by the client/connector. In a typical WebClient call, the request executes when the Publisher is **subscribed**, not when the **response** variable is created.

### 9.2. Incrementally Generated Body

Example sending chunks as **DataBuffer**. Strings here only illustrate a source; real applications may read files or stream incoming data:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<DataBuffer> content = Flux.just(
        "dòng thứ nhất\n",
        "dòng thứ hai\n")
        .map(text -> DefaultDataBufferFactory.sharedInstance.wrap(
                text.getBytes(StandardCharsets.UTF_8)));

Mono<Void> upload = webClient.post()
        .uri("/v1/ingest")
        .contentType(MediaType.TEXT_PLAIN)
        .body(BodyInserters.fromDataBuffers(content))
        .retrieve()
        .bodyToMono(Void.class);
~~~

For an unknown-length source, **Reactor Netty** typically uses chunked framing on HTTP/1.1, and no chunked coding on HTTP/2. **One `DataBuffer` does not equal one HTTP/1.1 chunk** nor one HTTP/2 DATA frame. Transports, flush strategies, and proxies may coalesce or split buffers.

When manually creating **DataBuffer** bodies, understand buffer ownership and lifecycles; custom producers must handle both errors and subscription cancellation to prevent resource leaks. Never unsafely reuse a buffer whose ownership was handed to the transport.

### 9.3. Backpressure Is Part of the Pipeline, Not an Automatic Upload Limit

Backpressure lets subscribers signal readiness for more items, yet **it does not cap total bytes**, **does not ensure the server consumes one `onNext` at a time**, and **does not replace timeouts**. HTTP clients still need bounds on concurrent requests, buffers, connection pools, timeouts, and retries.

For example, a **Flux** backed by a large file avoids holding the whole file in RAM, yet calling **collectList()**, buffering the body for logging, or materializing a `byte[]` before sending destroys all streaming benefits.

## 10. Clients Can Use Content-Length on Responses, Yet Reading Is Still a Separate Choice

The same framing rules apply when clients **receive responses**. Servers may return bodies with Content-Length, HTTP/1.1 chunked, or HTTP/2/3 DATA frames.

JDK HttpClient provides **BodyHandler**s for different consumption strategies:

| Body Handler | Application Behavior | When Appropriate |
| --- | --- | --- |
| **BodyHandlers.ofString()** | Collects body into a **String**. | Small JSON/text responses once bounded safely. |
| **BodyHandlers.ofByteArray()** | Collects into a **byte[]**. | Small payloads needing binary bytes in memory. |
| **BodyHandlers.ofFile(path)** | Writes body to a file. | File downloads; enforce write permissions, disk space, and content checks. |
| **BodyHandlers.ofInputStream()** | Exposes a stream for incremental reads. | Large responses; caller must read and close the stream properly. |
| **BodyHandlers.ofPublisher()** | Exposes a Publisher of received buffers. | Streaming pipelines; handle backpressure, errors, and cancellation. |

Example streaming response consumption:

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/v1/export")).GET().build();

HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream input = response.body()) {
    // Read and process incrementally without holding everything in RAM.
    input.transferTo(outputStream);
}
~~~

In this snippet, **client** is an initialized JDK HttpClient and **outputStream** is an output stream opened and managed by the caller. It illustrates consumption only, without size/time limits or storage path checks. Production code must check **status**, bound total bytes read, and close both source and sink on failure.

**A response with Content-Length can still truncate early**; receiving response metadata does not mean the full body arrived. With **ofInputStream**, errors can surface while the caller is mid-read. Furthermore, middleware/connectors may auto-decompress content; the **decompressed body length** seen by the app may differ from the Content-Length transmitted over the wire.

## 11. Library and Server Limits: Real-World Failures

Not every server accepts all framing styles. Some API gateways, load balancers, legacy services, or upload policies require known lengths upfront or reject oversized bodies.

| Symptom | Likely Causes | Resolution Path |
| --- | --- | --- |
| **411 Length Required** | Server demands Content-Length, but request uses unknown-length transfer such as HTTP/1.1 chunked. | Send a body with known length, use a supported endpoint/protocol, or adjust server config; never fabricate a number. |
| **413 Content Too Large** | Body exceeds server/proxy limit; checked upfront or mid-stream. | Enforce limits on the client, use business-level multi-part/chunked upload if supported, monitor limits at every tier. |
| **400 Bad Request** | Malformed framing, wrong Content-Length, invalid Transfer-Encoding, or proxy incompatibility. | Inspect wire request, HTTP version, intermediaries, body publisher, and framing config. |
| Connection reset mid-upload | Server aborted, timed out, rejects chunked, or network failed. | Classify transport failure; do not retry write operations by default. |
| Server hangs waiting for request end | Publisher never completed, declared wrong length, or network stalled. | Set deadlines/timeouts; verify publisher completion and emitted byte count. |
| Memory spikes on large uploads | Serializer/interceptor/connector buffered the whole body. | Use a streaming source and inspect buffering at every layer. |
| **Content-Length** absent even for JSON | Converter/connector chose streaming or another protocol version. | Check actual version and wire capture; do not assume a bug solely from the missing header. |
| Body read failure despite HTTP 200 | Truncated body, decompression error, or mid-stream close. | Check body-read exceptions; verify length and guard against incomplete results. |

### 11.1. Body Limits Differ Across Layers

An application path can enforce different limits at each hop:

~~~text
HTTP client  ->  corporate proxy  ->  API gateway  ->  target service
     |                 |                   |                 |
   buffer           max body           body limit       parser limit
   timeout          timeout            timeout          validation
~~~

**Content-Length: 1000000** does not force a gateway to accept one million bytes. The gateway may enforce a tighter cap, compress/decompress payloads, or drop the connection. Conversely, a body lacking Content-Length can still exceed limits once the server reads past the threshold.

For large documents/uploads, also weigh:

- **Total size** of the body, bytes buffered in memory, and actual bytes sent.
- **Decompressed size** and safeguards against high-expansion compressed payloads.
- **Transmission time** and minimum throughput if guarding against slow peers tying up connections.
- **Disk space**, temporary files, and temp-file retention.
- **Connection/pool occupancy** during slow uploads.
- **Concurrent request caps** and upstream rate limits.

## 12. Framing Security: Content-Length and Transfer-Encoding Must Not Conflict

In HTTP/1.1, messages carrying both **Content-Length** and **Transfer-Encoding** can be parsed differently by proxies and origin servers, a well-known root cause of **HTTP request smuggling/desynchronization**. Under HTTP/1.1 framing rules, Transfer-Encoding takes precedence when they conflict, yet messages should never contain both; intermediaries should reject or strip ambiguous framing per standard rather than forwarding indiscriminately.

**Invalid example that must never be produced:**

~~~http
POST /v1/ingest HTTP/1.1
Host: api.example.com
Content-Length: 10
Transfer-Encoding: chunked

...
~~~

If two components along a proxy/server chain disagree on body boundaries, trailing bytes can be interpreted as a smuggled second request. Systems translating **HTTP/2 → HTTP/1.1** must likewise enforce consistent framing when rewriting requests.

Rules for **application HTTP clients**:

1. **Never set both Content-Length and Transfer-Encoding manually.**
2. **Never guess a custom Content-Length** when the serializer/body publisher has not fixed the exact output bytes.
3. **Never rely on proxies to fix broken framing.** Fix and upgrade the library/HTTP stack when anomalies arise.
4. **Never loosen ambiguous header handling to support legacy servers.** Fix the contract or transport.
5. When traversing protocol-converting proxies, test end-to-end over both **HTTP/1.1 and HTTP/2**, not just a single hop.

This is a practical reason to use **high-level HTTP client APIs** instead of hand-rolling socket framing or forcing restricted headers.

## 13. Streaming, Retries, and Redirects: Check Body Replayability

A body of known length **is not automatically replayable**. An unknown-length body **is not necessarily single-use**. Replayability depends on the data source:

| Body Source | Length Known? | Replayable? | Notes |
| --- | --- | --- | --- |
| Immutable **byte[]** | Yes | Usually yes | Consumes RAM equal to body size. |
| Fixed-encoded **String** | Yes | Usually yes | Keep identical charset/serializer. |
| Stable file on disk | Usually knowable | Usually yes if re-openable and unmodified | Watch file mutations, permissions, and I/O cost. |
| Single-read **InputStream** | Usually unknown | Usually no | Cannot auto-retry/redirect without a stream factory. |
| Publisher reading a live queue | Usually unknown | Design-dependent, often no | Retries may emit different or incomplete data. |
| Publisher recreated from immutable source | Known or unknown | Possible | Each subscription must emit identical byte streams. |

Scenarios requiring extra care:

**Retries:** A large upload POST loses connection after sending 90% of the body. The client cannot tell how much the server processed, and retrying may duplicate records. Retry only when the endpoint is safe or provides a reliable **idempotency key**; bound attempts, backoff, and total deadline.

**307/308 Redirects:** These codes require preserving the HTTP method when following redirects automatically; for POST/PATCH, that means replaying the body to a new URI. Verify the **redirect target** and permission to forward body/credentials, and replay only if the body is truly replayable.

**Authentication challenges/proxy negotiation:** Some HTTP clients replay a request after auth handshakes or connection changes. Single-read sources can fail here; test against real transport and upstream auth flows.

**Timeouts/cancellation:** A streaming source may still be reading a file or emitting data when the client cancels. The producer must stop and close resources cleanly; client-side cancellation does not guarantee server-side business rollback.

### 13.1. Streaming Is Not Business-Level File Chunking

When a partner asks for "chunked uploads," verify whether they mean:

- **HTTP/1.1 chunked transfer coding**: framing of **one single request**, offering no resume capability.
- **Multipart body**: multiple parts inside **one request**, each with its own metadata.
- **Resumable/chunked upload protocol**: **multiple requests**, each carrying an offset/chunk ID or upload session; resumable after network errors if defined by the API.

If **resumable uploads** after drops are needed, enabling `Transfer-Encoding: chunked` **does not solve** the problem. You must implement the upload protocol supported by the server.

## 14. Testing Content-Length and Chunked Over Simulated Networks

Unit tests can verify byte serializers and **BodyPublisher.contentLength()**, yet confirming actual wire framing requires **integration tests against an HTTP test server or proxy**. Use **MockWebServer**, **WireMock**, or a test server inspecting request headers/bodies; when absolute byte-level framing verification is needed, use raw HTTP/1.1 capture or a low-level test server.

### 14.1. Minimum Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Known-length ASCII body | Server receives exact bytes; valid Content-Length when used. |
| UTF-8 body with Vietnamese/emoji | Does not confuse **String.length()** with sent byte count. |
| JSON via converter | Wire bytes match serialized payload; no wrong Content-Length forced. |
| Unknown-length streaming body on HTTP/1.1 | Client uses valid framing; server receives all bytes and detects end of body. |
| Same source over HTTP/2 | No **Transfer-Encoding: chunked**; stream terminates cleanly. |
| Server returns **411 Length Required** | Caller receives a semantic error without infinite retries. |
| Server returns **413 Content Too Large** | Request stops, resources release, error is classified. |
| Server closes connection mid-upload | Client reports I/O/timeout failure; never treats upload as succeeded. |
| Publisher emits fewer bytes than declared length | Mismatch/hang is bounded by timeout and never treated as success. |
| Interceptor or proxy buffers body | Observe memory and time-to-first-byte; verify streaming actually streams. |
| Retry/307/308 with one-shot stream | Never silently sends corrupted data or leaks body to unauthorized host. |
| Large request bodies, high concurrency | Pool/memory/queue limits hold without unbounded resource growth. |

### 14.2. Unit Test Example Checking Exact Byte Count

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class BodyLengthTest {
    @Test
    void utf8LengthIsMeasuredInBytes() {
        String data = "cà phê";
        long expected = data.getBytes(StandardCharsets.UTF_8).length;

        HttpRequest.BodyPublisher publisher =
                HttpRequest.BodyPublishers.ofString(
                        data, StandardCharsets.UTF_8);

        assertEquals(8, expected);
        assertEquals(expected, publisher.contentLength());
    }
}
~~~

This test verifies **publisher length**, not that the request actually traveled over HTTP/1.1 with Content-Length. To test framing, send requests to a test server and inspect actual headers and bytes.

### 14.3. Raw Wire Testing Differs from Application Body Testing

Most HTTP server frameworks **automatically decode chunked encoding** before invoking handlers. A handler therefore sees **helloworld!** without knowing whether the client sent two 5/6-byte chunks or one single chunk. If a test must verify **Transfer-Encoding**, inspect headers at the right hop; if it must verify **wire chunk sizes**, use raw capture or a low-level test server.

Similarly, a proxy can convert chunked into Content-Length. Observing the origin server then only proves **the origin received a valid request**, not that the client originally sent the same framing.

### 14.4. Testing Truncated Responses

Suppose a test server declares **Content-Length: 1000** but sends only 100 bytes before closing the connection. The client must raise an error when reading the missing bytes or report failure via its body handler API. Never use **200 OK** alone to assume a body succeeded while ignoring read errors.

With WebClient, verify Publisher completion errors; with JDK **ofInputStream()**, check exceptions inside the stream read loop; with RestClient, verify exceptions from the message converter/transport rather than status alone.

## 15. Production Observability and Troubleshooting

When size or framing failures arise, first determine **whether the client actually used HTTP/1.1, HTTP/2, or HTTP/3**, whether a proxy sits in between, and which publisher/converter built the body. Useful telemetry fields:

- **Logical request size** (if known) and **actual uploaded bytes** observed.
- **HTTP protocol version** per available hop.
- **Content-Length presence**, **chunked presence** on HTTP/1.1, without recording sensitive headers.
- Timings for **serialization**, pool wait, connect, upload, response wait, and response body read.
- Rates of **411**, **413**, framing **400**, timeouts, connection resets, and cancellations.
- Active uploads, buffer sizes, queue depth, and retry/redirect counts.

When logging, exclude bodies containing tokens, passwords, or personal data. Never dump full byte streams into logs to debug framing unless specifically needed under strict redaction. Key metric labels by normalized endpoint/template rather than dynamic IDs or exact byte sizes that explode cardinality.

An effective diagnostic workflow:

1. **Confirm status and failure timing**: failed right after headers (early 411/413), mid-upload, or while reading response.
2. **Confirm source bytes**: how large is the payload after serialization/encoding/compression?
3. **Confirm transport**: BodyPublisher/BodyInserter type, request factory, HTTP version, proxies.
4. **Inspect boundaries**: who set Content-Length? Chunked or DATA frames? Did a layer rebuffer/reframe?
5. **Check limits**: server, proxy, client memory, deadlines, and replayability.
6. **Reproduce against a mock upstream**: small/large bodies, UTF-8, streams, mid-flight disconnects, and concurrency.

## 16. Choosing How to Send Bodies by Scenario

| Practical Need | Recommended Choice | Additional Checks |
| --- | --- | --- |
| Small JSON, typical DTO | **RestClient/WebClient** serializer/codec or **JDK ofString**. | Charset, Content-Type, byte size, response limits. |
| Small binary payload already in RAM | **byte[]** or fixed-length BodyPublisher. | Do not mutate bytes after computing length; memory and timeouts. |
| Large file, upstream supports streaming | File stream/body publisher or WebClient Publisher. | HTTP/1.1 chunked or HTTP/2 support, buffering, upload limits, and cancellation. |
| Legacy server requiring Content-Length | Build a body of **genuinely known length** and matching transport. | Never force a guessed header; consider fixed-size file sources. |
| Upload needing resume after failure | Server-defined resumable upload protocol. | Offsets, chunk IDs, checksums, idempotency, and expiry. |
| Request subject to retry/redirect | Replayable body source and clear auth/target policy. | Side effects, idempotency key, deadline, and allowed hosts. |
| Very large response | Streaming body handler, output stream, or bounded Flux. | Resource closing, truncated-body errors, backpressure, disk quotas. |

### Self-Check Questions

1. Why is the **Content-Length** of `"cà phê"` equal to **8** in UTF-8 rather than **6**?
2. When a client sends **Transfer-Encoding: chunked** in HTTP/1.1, what signals the end of the body?
3. Why can **Transfer-Encoding: chunked** not be enabled on HTTP/2?
4. When JDK **BodyPublisher.contentLength() == -1**, should the application manually add an estimated Content-Length header?
5. A proxy accepts chunked encoding while the origin does not: why can the framing seen by the origin differ from what the client sent?
6. An upload request times out after transmitting nearly the entire body: when is retrying safe without duplicating side effects?
7. Why is receiving **200 OK** not enough to conclude a response with a large Content-Length was completely read?

**Closing principle:** Let the HTTP layer manage framing from **actual body bytes**, using Content-Length when length is known and protocol-native framing when streaming. Avoid hand-crafting Content-Length/Transfer-Encoding and test through the exact client, connector, HTTP version, and proxy your system uses. Streaming, timeouts, retries, and resource limits must be designed together so requests stay safe when networks or upstreams misbehave.

### References

- [RFC 9110 — HTTP Semantics, Content-Length](https://www.rfc-editor.org/rfc/rfc9110#section-8.6) — Content-Length semantics and special cases.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — message body length determination and chunked transfer coding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — DATA frames, stream termination, and header rules.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) — message framing over QUIC streams.
- [Java SE 21 — HttpRequest.BodyPublisher](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html) — contentLength API and body emission.
- [Java SE 21 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html) — ofString, ofByteArray, ofByteArrays, ofInputStream, fromPublisher.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, WebClient, message converters, and sending bodies.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — BodyInserters, reactive bodies, streaming, and codecs.
