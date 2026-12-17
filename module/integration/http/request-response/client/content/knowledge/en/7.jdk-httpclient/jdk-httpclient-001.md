# HttpClient, HttpRequest, HttpResponse, and Their Builders

In modern Java, the **java.net.http** package provides the standard JDK HTTP client, available since Java 11. The three core objects are **HttpClient**, **HttpRequest**, and **HttpResponse**. To design a reliable client for service integration applications, you need to understand which object holds shared configuration, which object represents a single call, and which object represents the result. Separating these roles properly helps control timeouts, authentication, headers, body conversion, and connection management.

This lesson belongs to the **JDK HttpClient** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, focusing on how to create and coordinate these objects using the standard JDK API. These principles also serve as a foundation for comparing with Spring RestClient and WebClient when implementing an HTTP client with error handling, retries, observability, and network fault testing.

After this lesson, you will be able to:

- Distinguish the roles and lifecycles of HttpClient, HttpRequest, and HttpResponse.
- Configure an HttpClient using HttpClient.Builder and reuse the client across multiple requests.
- Build a request with URI, method, headers, body, and timeout using HttpRequest.Builder.
- Send synchronous requests with send() or asynchronous requests with sendAsync().
- Read status codes, headers, and bodies, and choose a BodyHandler matching how the data is consumed.
- Understand why the JDK does not have a public HttpResponse.Builder and know how to handle errors, streams, and wait times accurately.

## 1. How Do the Three Objects Work Together?

A typical HTTP call:

~~~text
                 SHARED CONFIGURATION
          HttpClient.Builder -> HttpClient
                                  |
                                  | send(request, bodyHandler)
                                  | or sendAsync(...)
                                  v
DESIGN A REQUEST              EXECUTION               RESULT
HttpRequest.Builder  ->  HttpRequest  ---------->  HttpResponse<T>
 (URI/method/header)    (built)                   (status, headers,
  (body/timeout)                                   body of type T)
~~~

| Object | Purpose | How to Create | Usage Scope |
| --- | --- | --- | --- |
| **HttpClient** | Manages configuration and executes HTTP calls; can reuse connections | HttpClient.newHttpClient() or HttpClient.newBuilder().build() | Typically shared across multiple requests |
| **HttpClient.Builder** | Configures the client: HTTP version, redirects, connect timeout, proxy, authenticator… | HttpClient.newBuilder() | Used during client initialization |
| **HttpRequest** | Describes a specific request: URI, method, headers, body publisher, timeout | HttpRequest.newBuilder().build() | Per operation type or per call |
| **HttpRequest.Builder** | Assembles the request before sending | HttpRequest.newBuilder() or newBuilder(URI) | Used when constructing a request |
| **HttpResponse<T>** | Holds status, headers, URI, version, and body processed as type T | Returned by HttpClient from send/sendAsync | Result of a single execution |
| **HttpResponse.BodyHandler<T>** | Selects how to receive the body: String, byte[], file, InputStream… | HttpResponse.BodyHandlers.* | Passed when sending the request |

**Key point:** The JDK provides **HttpClient.Builder** and **HttpRequest.Builder**, but **there is no public HttpResponse.Builder**. Responses are created by the HTTP stack after executing a request. When you need to return a simulated response in unit tests, you typically use a mock/fake HttpResponse or a mock HTTP server instead of looking for a response builder in the JDK.

Built HttpClient and HttpRequest objects are immutable in configuration from a usage perspective. You cannot modify the timeout or headers of an already built request; to change a request, create a new HttpRequest. Builders are meant for the assembly phase and should not have the same builder instance shared for concurrent modification by multiple threads.

## 2. Initializing HttpClient and Understanding Shared Configuration

The shortest way:

~~~java
import java.net.http.HttpClient;

HttpClient client = HttpClient.newHttpClient();
~~~

This uses the JDK's default values. For integration applications, you usually want more explicit control using **HttpClient.Builder**:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

The client in the example prefers HTTP/2 when the server and environment support it, limits the **connection establishment** time, and does not automatically follow redirects. Choosing Version.HTTP_2 is a preference, not a guarantee that every request will run over HTTP/2: protocol negotiation, proxies, and the server may cause the request to use HTTP/1.1. Check the version actually used via **response.version()**.

### Common HttpClient.Builder Configurations

| Method | Meaning | Practical Notes |
| --- | --- | --- |
| **version(HTTP_1_1 / HTTP_2)** | Selects the preferred HTTP version | Server/transport may use a different version |
| **connectTimeout(Duration)** | Limits time to establish a new connection | Not equivalent to the total request deadline |
| **followRedirects(policy)** | Controls redirects | NEVER, NORMAL, or ALWAYS; must consider access permissions and method |
| **proxy(ProxySelector)** | Configures proxy | Affects connection path, proxy authentication, and operations |
| **authenticator(Authenticator)** | Supports HTTP authentication mechanisms handled by Authenticator | Bearer tokens are usually attached in request headers |
| **cookieHandler(CookieHandler)** | Provides cookie management mechanism | No automatic session cookies unless appropriately configured |
| **sslContext(SSLContext)** | Selects SSL/TLS context | Keep certificate/hostname verification secure |
| **sslParameters(SSLParameters)** | Adjusts TLS parameters within supported bounds | Do not use to disable TLS verification |
| **executor(Executor)** | Executor for asynchronous/internal work depending on implementation | Requires managing executor lifecycle and capacity |

By default, HttpClient **does not automatically follow redirects** unless another policy is specified. With **Redirect.NORMAL**, the client avoids redirecting from HTTPS down to HTTP; **Redirect.ALWAYS** allows more types of redirects, so you must consider the risks of forwarding credentials and replaying the body. Always check the target address if the server could return a Location outside your trusted host list.

### Why Should You Reuse HttpClient?

HttpClient can reuse network connections and internal resources. Creating a new client per request easily incurs extra TCP/TLS overhead, loses connection reuse benefits, and makes it harder to control the total number of connections.

A common organizational pattern is to create **one preconfigured client per policy set** (for example, a client accessing the catalog service and a client accessing the payment service) and reuse them. You can send multiple HttpRequests using the same HttpClient from multiple threads, while each request keeps its own parameters.

Not all Java versions support the same client closing API: in **JDK 21**, HttpClient supports lifecycle management operations like close(); on older JDK versions, do not assume HttpClient can be used directly in try-with-resources. When writing a library supporting multiple Java versions, check the exact API on the minimum version the project uses. Even though you can close it on application shutdown, you should not close a shared client after every request.

## 3. HttpRequest.Builder: Describing a Specific Call

HttpRequest contains the **resource identifier**, **HTTP intent**, **metadata**, and **outgoing body**. Example:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;
import java.util.UUID;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products/42?locale=vi"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .header("X-Request-ID", UUID.randomUUID().toString())
        .GET()
        .build();
~~~

Here:

1. **uri(URI)** specifies where to send the request.
2. **timeout(Duration)** limits the wait time for a response for the request per JDK API semantics; it does not replace an overall deadline policy across multiple retries.
3. **header(name, value)** adds a header.
4. **GET()** selects the HTTP method.
5. **build()** creates an HttpRequest ready to be executed.

You can write **HttpRequest.newBuilder(uri)** if the URI is already available. A request can be reused to call again, but you must consider HTTP semantics (especially with POST), authentication state, request ID, and the replayability of the body publisher. In practice, you usually create a new request per call to carry the proper tracing context and deadline.

### URI: Build Properly, Encode Components Properly

**URI.create(...)** is suitable for valid, fixed URIs. If a query contains user-provided input, avoid raw string concatenation:

~~~java
String search = "sạc USB-C & phụ kiện";

// Avoid: &, spaces, and Unicode are not properly handled.
String unsafe = "https://api.example.com/v1/search?q=" + search;
~~~

You should use a URI builder that distinguishes **path segments** and **query parameters**, or encode each parameter according to API conventions. **URLEncoder** in the JDK serves the application/x-www-form-urlencoded (form) format, where spaces become **+** signs; it is not a general-purpose encoder for an entire URI.

Do not place passwords, access tokens, or personal data in the query string. If the URL is determined by untrusted input, restrict scheme/host/port and also handle redirects to prevent SSRF.

## 4. Choosing an HTTP Method and BodyPublisher

HttpRequest.Builder provides built-in helpers for common methods:

| API | Method | Body |
| --- | --- | --- |
| **GET()** | GET | No body sent |
| **DELETE()** | DELETE | No body sent with this convenience method |
| **POST(BodyPublisher)** | POST | Body provided by publisher |
| **PUT(BodyPublisher)** | PUT | Body provided by publisher |
| **method(name, BodyPublisher)** | Custom method, e.g., PATCH or HEAD | Must provide a suitable publisher, including noBody() |

JSON POST example:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

String json = """
        {"sku":"KB-01","quantity":2}
        """;

HttpRequest createOrder = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/orders"))
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
        .build();
~~~

**Version note:** The text block in the example uses Java 15+ syntax. If the project only uses **Java 11**, replace it with a regular string:

~~~java
String json = "{\"sku\":\"KB-01\",\"quantity\":2}";
~~~

**BodyPublishers** do not automatically infer a JSON Content-Type; the developer must declare the corresponding header. BodyPublisher describes how to send outgoing bytes; it is not a DTO serialization class. When using Java objects, serialize them using an appropriate JSON mapper and pass the serialized data.

Some common factories:

| BodyPublisher | Purpose | Notes |
| --- | --- | --- |
| **noBody()** | Request with no body | Commonly used for custom methods like HEAD |
| **ofString(text, charset)** | String with explicit charset | Set corresponding Content-Type |
| **ofByteArray(bytes)** | Small binary body | Control size in memory |
| **ofFile(path)** | Send file contents | File read errors may occur during sending |
| **ofInputStream(supplier)** | Obtain an InputStream to send body | Supplier must provide a valid stream; retries require replayability |
| **fromPublisher(publisher, length)** | Data from Flow.Publisher | Requires accurate length/flow control per API contract |

To create a HEAD request:

~~~java
HttpRequest head = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products/42"))
        .method("HEAD", HttpRequest.BodyPublishers.noBody())
        .build();
~~~

Do not assume that a GET must have a body or that a POST is strictly non-repeatable. **Safe** and **idempotent** are HTTP semantics; in retry design, you must also consider the API contract and the ability to recreate the body. A POST that creates an order can create duplicates when the client resends after a timeout if the server does not support idempotency keys.

## 5. Working with Headers: header() and setHeader()

The builder allows adding or replacing headers:

~~~java
HttpRequest.Builder builder = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/products"));

builder.header("Accept", "application/json");
builder.header("Accept", "application/problem+json");
builder.setHeader("X-Request-ID", "request-123");
~~~

- **header(name, value)** appends a value to the existing header list; the same name can have multiple values.
- **setHeader(name, value)** sets the header to the specified value, replacing any existing values for that header.
- **headers(name1, value1, name2, value2, ...)** lets you add multiple pairs; the number of arguments must be even.
- **request.headers()** returns the HttpHeaders of the built request; use **firstValue()**, **allValues()**, or **map()** to read them.

Header names are protocol control data, validated by the JDK, and certain headers are restricted from manual setting, such as connection-level headers managed by the HTTP stack. Do not try to attach Host, Content-Length, or Transfer-Encoding as free-form strings to interfere with message framing. If you have special requirements, check the API contract and official support.

**Accept** describes the desired representation in the response; **Content-Type** describes the request body you are sending. **Authorization** is sensitive information. Avoid logging raw request headers, especially Authorization, Cookie, and secret-identifying headers.

### Request Is a Description, Not an Executed Call

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/health"))
        .GET()
        .build();

// No network exchange happens here yet.
~~~

Only when executing **client.send(...)** or **client.sendAsync(...)** does the client begin processing the request and touching the network. This is an important boundary when placing latency measurement points or writing unit tests.

## 6. HttpResponse<T>: Result Created by the JDK

There is no public HttpResponse.Builder. You choose a **BodyHandler<T>** when sending, and the JDK creates the appropriate HttpResponse<T> after receiving the response.

~~~java
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

int status = response.statusCode();
String contentType = response.headers()
        .firstValue("Content-Type")
        .orElse("");
String body = response.body();
~~~

Important components of HttpResponse:

| API | Meaning |
| --- | --- |
| **statusCode()** | Received HTTP status, e.g., 200, 404, 503 |
| **headers()** | HttpHeaders of the response |
| **body()** | Data of type T determined by BodyHandler |
| **uri()** | URI of the final response; may differ from the initial URI after redirects |
| **version()** | Actual HTTP version of the response |
| **request()** | Request associated with the response |
| **previousResponse()** | Optional previous response in a redirect chain |
| **sslSession()** | Optional SSLSession information when available |

If you pass **BodyHandlers.ofString(...)**, the body type is String; if you pass **ofByteArray()**, the type is byte[]; if you pass **ofFile(path)**, the type is Path; if you pass **ofInputStream()**, the type is InputStream and the application must close the stream after reading.

**Error statuses do not automatically become Java exceptions.** A request where the server returns **404** or **503** can still produce a valid HttpResponse. Conversely, DNS failure, TLS handshake failure, connection refused, or timeout can throw an exception before any response exists.

### BodyHandlers Determine How the Body Is Received

| BodyHandler | Type T | When to Choose |
| --- | --- | --- |
| **ofString() / ofString(charset)** | String | Small JSON/text of reasonable size |
| **ofByteArray()** | byte[] | Small binary payload |
| **ofFile(path)** | Path | Download file directly to a controlled path |
| **ofInputStream()** | InputStream | Bounded reading or streaming |
| **ofLines()** | Stream<String> | Read line by line and close the stream after use |
| **discarding()** | Void | No need to store the body, only care about metadata |

Choosing a BodyHandler has implications for **memory and lifecycle**. Buffering handlers can consume a lot of RAM if the server returns a large payload; streaming handlers hand over ongoing reading responsibility to the application. Choose a handler matching the endpoint's size and characteristics, and enforce practical byte limits when the data source is not fully trusted.

### Do Not Parse Every Response as JSON

A 204 response has no body; a 304 response is used with caching; a proxy error might return HTML even though the normal API returns JSON. Safe procedure:

1. Read **statusCode()**.
2. Determine whether the response has a body according to the contract and method.
3. Check **Content-Type** before parsing.
4. Only convert the body to a DTO if the content type and status are valid.
5. For error statuses, map them to application errors; record status and request ID, but avoid putting sensitive data in logs.

## 7. Complete Example: Synchronous GET with Status Handling

The sample below uses Java 11+ without depending on Spring. The URL is an illustrative example and must be replaced with a working endpoint when running for real.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

public final class CatalogHttpClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String getProductJson(long productId)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.com/v1/products/" + productId))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
            );

            int status = response.statusCode();
            if (status == 204) {
                return null;  // Endpoint contract has no body.
            }

            if (status < 200 || status >= 300) {
                throw new IOException("Catalog API returned HTTP " + status);
            }

            String type = response.headers()
                    .firstValue("Content-Type")
                    .orElse("")
                    .toLowerCase(Locale.ROOT);
            if (!type.startsWith("application/json")) {
                throw new IOException("Invalid Content-Type: " + type);
            }

            // Return JSON; caller is responsible for parsing/validating with a mapper.
            return response.body();

        } catch (HttpTimeoutException ex) {
            throw new IOException("Catalog API timed out", ex);
        }
    }
}
~~~

The example intentionally returns a String to focus on HttpClient/HttpRequest/HttpResponse. In a real application, you should enforce a **body limit** before reading everything into RAM, use a JSON mapper to convert to a DTO, validate the schema, and manage an overall deadline matching the caller's request. You should not use BodyHandlers.ofString() for responses of uncontrolled size.

### InterruptedException Must Be Handled Properly

**client.send()** can throw InterruptedException when the thread is interrupted. If you catch this exception to translate it into another error, you must restore the interrupt flag:

~~~java
try {
    client.send(request, HttpResponse.BodyHandlers.discarding());
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("HTTP task was cancelled", ex);
}
~~~

This snippet abbreviates only the interruption handling; complete code must still handle IOException per the method contract. Avoid swallowing InterruptedException because doing so breaks the application's cancellation mechanism.

## 8. send() and sendAsync(): Same Model, Different Waiting Behavior

| Aspect | **send()** | **sendAsync()** |
| --- | --- | --- |
| Return type | HttpResponse<T> | CompletableFuture<HttpResponse<T>> |
| How it operates | Calling thread waits for the result | Calling thread receives a future and the result arrives later |
| I/O errors | Throws IOException | Future completes exceptionally |
| Interruption/cancellation | Has InterruptedException | CompletableFuture can be cancelled; cancellation must be managed |
| Coordination style | Sequential logic, synchronous applications | Composing steps with CompletionStage |

Asynchronous example:

~~~java
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

CompletableFuture<String> result = client
        .sendAsync(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
        .thenApply(response -> {
            if (response.statusCode() != 200) {
                throw new CompletionException(
                        new IllegalStateException(
                                "HTTP " + response.statusCode()));
            }
            return response.body();
        });

result.whenComplete((body, error) -> {
    if (error != null) {
        System.err.println("Error calling API: " + error.getMessage());
    } else {
        System.out.println("Received " + body.length() + " characters");
    }
});
~~~

**sendAsync() does not mean the server responds faster.** It prevents the calling thread from blocking while waiting. When data is needed immediately, calling join() can cause the current thread to block again; consider the overall architecture before converting an entire API to asynchronous calls.

A future can complete with a **CompletionException** wrapping the underlying cause. When logging or classifying retries, inspect the cause rather than just recording the wrapper name. When many requests run concurrently, set limits on task counts and timeouts; Future does not automatically establish retry, circuit breaker, or rate-limiting policies.

### Future Completion Time Depends on the BodyHandler

If you use a body-buffering handler like ofString(), the future typically completes once the body has been read into a String. If you use **ofInputStream()**, the future can complete as soon as the stream is ready, while the application still has to read and close the stream. Therefore, a completed future does not necessarily mean all response data has been consumed in every case.

## 9. Streaming Responses: Maintaining Proper Resource Ownership

When payloads are large or streaming processing is needed, use BodyHandlers.ofInputStream():

~~~java
import java.io.InputStream;
import java.io.IOException;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
);

try (InputStream bodyStream = response.body()) {
    if (response.statusCode() == 200) {
        byte[] prefix = bodyStream.readNBytes(1_024);
        System.out.println("Read first " + prefix.length + " bytes");
    } else {
        System.err.println("HTTP " + response.statusCode());
    }
}
~~~

**try-with-resources** ensures the stream is closed even when an exception occurs. This snippet demonstrates reading the prefix; closing before consuming the entire response may force the client to discard the connection rather than reuse it. When you need to read everything, stream to a destination with clear byte and time limits rather than buffering unboundedly into a byte array.

With **BodyHandlers.ofLines()**, you must close Stream<String> after use. With **ofFile(path)**, choose a safe destination path, check disk space, and clean up temporary files on error. If you do not need the body, use **discarding()** so the HTTP stack handles dropping the data instead of creating a stream and forgetting to close it.

Do not assume the client closes every InputStream when a callback finishes: once you select a handler that returns a stream, **the code receiving the stream is responsible for closing it** per the API contract. This is one of the common causes of connection pool exhaustion under high load.

## 10. How Do Timeouts, Network Errors, and HTTP Errors Differ?

JDK HttpClient has two common timeout levels:

- **HttpClient.Builder.connectTimeout(Duration)**: limits the time to establish a new connection. For reused connections, the new connect phase may not occur.
- **HttpRequest.Builder.timeout(Duration)**: request timeout per the JDK API. Do not treat this as an overall deadline covering everything downstream does with InputStream, JSON mappers, backoff, and retry attempts.

Do not confuse **HTTP 408 / 504** with **HttpTimeoutException**: 408 and 504 are statuses sent by a server/proxy; HttpTimeoutException is a client-side exception when exceeding the API time limit.

| Scenario | What You Receive | Handling Approach |
| --- | --- | --- |
| 200 OK | HttpResponse with status 200 | Validate body and format |
| 404 Not Found | HttpResponse with status 404 | Handle business/endpoint error |
| 429 Too Many Requests | HttpResponse with status 429 | Check Retry-After and rate-limit policy |
| 503 Service Unavailable | HttpResponse with status 503 | Consider transient error and idempotency |
| DNS cannot resolve | IOException or subtype | Classify as network error; no HTTP status |
| Untrusted TLS certificate | SSLHandshakeException/related IOException | Fix TLS trust; do not bypass certificate verification |
| Connection refused | Socket/connect-related IOException | Check network, host, port, proxy |
| Exceeded connect timeout | HttpConnectTimeoutException | Review connection establishment time |
| Exceeded request timeout | HttpTimeoutException | Review per-request timeout and total deadline |
| Thread interrupted during send() | InterruptedException | Preserve/restore interruption semantics |
| Body interrupted mid-stream | IOException or error reading stream | Close stream, classify incomplete response |

An exception does not prove the business request was not processed by the server. For example, a POST finished sending its body, but the network dropped before the client received the response: **you cannot infer the order was not created**. To retry safely, you need idempotent semantics or server-supported deduplication, along with an attempt budget and overall deadline. This lesson focuses on JDK objects; retry is a policy layer that must be designed separately.

## 11. Which Layer Handles Authentication, Cookies, Redirects, and TLS?

Some configurations belong on **HttpClient**, and some belong on **HttpRequest**:

| Need | Where to Place It? | Example |
| --- | --- | --- |
| Proxy for the service | HttpClient.Builder | proxy(selector) |
| HTTP Basic/Digest via Authenticator mechanism | HttpClient.Builder | authenticator(authenticator) |
| Cookie management via CookieHandler | HttpClient.Builder | cookieHandler(new CookieManager()) |
| TLS context/trust material | HttpClient.Builder | sslContext(context) |
| Policy for automatically following redirects | HttpClient.Builder | followRedirects(NEVER) |
| Bearer token for a single call | HttpRequest.Builder | header("Authorization", "Bearer ...") |
| Request Content-Type and Accept | HttpRequest.Builder | header(...) |
| Request ID/correlation ID | HttpRequest.Builder | setHeader("X-Request-ID", id) |

The JDK's Authenticator does not replace issuing and refreshing OAuth2 access tokens. For Bearer tokens, you usually need a separate layer to obtain a valid token and attach it to the appropriate request. Do not share Authorization, cookies, or sensitive information when redirecting to an untrusted host.

When deploying HTTPS, keep hostname verification and certificate trust chain checks enabled. Do not use an SSLContext that trusts all certificates just to get past environment errors. Monitor TLS errors and distinguish them from status errors returned by the application server.

## 12. Common Mistakes When Starting with JDK HttpClient

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating a new HttpClient per request | Loses connection reuse benefits, hard to control resources | Reuse clients per configuration profile |
| Sharing a mutable HttpRequest.Builder across threads | URI/header data may get mixed or race conditions occur | Create a separate builder per request |
| Thinking HttpRequest.build() already called the API | No network communication happens | Use send() or sendAsync() |
| Thinking HttpResponse has a standard builder | No such API exists | Receive response from send/sendAsync; mock/fake in tests |
| Setting Content-Type without serializing the body | Server receives malformed body format | Serialize DTO then choose the right BodyPublisher |
| Using ofString() for huge files/responses | Unbounded memory growth | Use stream/file and enforce size limits |
| Treating 404/500 as mandatory IOExceptions | Misses status handling | Read response.statusCode() |
| Forgetting to close ofInputStream()/ofLines() | Holds resources and can exhaust pools | Use try-with-resources |
| Setting only connectTimeout and assuming requests always finish on time | Requests can still wait a long time for response or body | Set request timeout/deadline and monitor streaming |
| Retrying POST on timeout without idempotency | May create duplicate operations | Check semantics and server contract |
| Logging full headers/bodies | Leaks tokens, cookies, personal data | Log only sanitized metadata |

## 13. Suggested HTTP Client Structure in an Application

Suppose an application integrates two services: catalog and payment. You can separate by configuration and responsibility:

~~~text
CatalogService                       PaymentService
      |                                    |
      v                                    v
CatalogApiClient                     PaymentApiClient
      |                                    |
      | Separate HttpRequest               | Separate HttpRequest
      | Accept, request timeout            | Authorization, idempotency key
      v                                    v
Shared HttpClient for catalog         HttpClient configured for payment
      |                                    |
      v                                    v
HttpResponse<T>                       HttpResponse<T>
      |                                    |
      v                                    v
Validate status/headers/body           Validate status/headers/body
      |                                    |
      v                                    v
DTO or integration error               Result or error needing reconciliation
~~~

Designing a wrapper around JDK HttpClient that accepts HttpClient via constructor makes it easy to swap during testing. Separate:

1. **Transport configuration:** HttpClient, SSL, proxy, connect timeout, redirects.
2. **Request building:** URI, method, headers, body, request timeout, request ID.
3. **Execution:** send/sendAsync with the appropriate BodyHandler.
4. **Response interpretation:** status, headers, body, and business errors.
5. **Reliability policies:** retries, total deadline, load limits, metrics, and tracing.

Separating responsibilities avoids "one HTTP calling method" that builds URLs, encodes tokens, logs bodies, retries, and parses JSON all at once. Each part is easier to test independently using a fake server or test double.

## 14. Testing the Objects and Send/Receive Flows

For integration testing, a mock HTTP server running on localhost lets you test all three objects with real requests without depending on external services. Recommended test cases:

| Case | Verification Target |
| --- | --- |
| GET 200 with JSON | Correct URI/method/Accept, response status/headers/body |
| POST 201 | BodyPublishers sends exact bytes, correct Content-Type |
| HEAD 200 | Does not attempt to parse a response body |
| 204 No Content | Handles empty result |
| 404 and 500 | Produces HttpResponse; error classification logic works |
| Duplicate header values | Distinguish header() vs setHeader(), firstValue/allValues |
| 302 or 307 redirect | Verify policy and final URI, no token leakage |
| Slow server response | Connect timeout differs from request timeout |
| Server drops connection during body | Body read error; stream is still closed |
| Large payload | Appropriate BodyHandler and memory limit |
| Many concurrent requests | HttpClient reuse, concurrency and executor control |
| sendAsync failure | Future completes exceptionally; cause classified accurately |

You do not need to build an HttpResponse.Builder when using a mock server; the JDK constructs the response from the HTTP bytes the mock server sends. If a unit test only needs to verify status-to-result mapping logic, you can decouple the decoding/mapping step to accept simple data (status, headers, bytes) for independent testing.

## 15. Checklist for Using HttpClient, HttpRequest, and HttpResponse

- [ ] Know how many HttpClients are created and where client lifecycle is managed.
- [ ] Explicitly configure connect timeout, preferred HTTP version, redirects, and proxy when needed.
- [ ] Create a new HttpRequest with safely encoded URI, correct method, and per-request timeout.
- [ ] Distinguish header() appending values from setHeader() replacing existing values.
- [ ] Choose an appropriate BodyPublisher and declare Content-Type matching the outgoing bytes.
- [ ] Choose a BodyHandler based on response size and consumption pattern.
- [ ] Inspect statusCode() and headers() before parsing the body.
- [ ] Do not treat HTTP 4xx/5xx as network errors; classify exceptions separately.
- [ ] Close InputStream/Stream bodies across all execution paths.
- [ ] Do not automatically retry requests with potential side effects without idempotency.
- [ ] Redact Authorization, Cookie, tokens, and personal data from logs.
- [ ] Include tests for timeouts, redirects, body errors, unsuccessful statuses, and concurrent load.

### Self-Check Questions

1. Why should you keep a shared HttpClient while typically creating a new HttpRequest for each call?
2. When calling HttpRequest.newBuilder().GET().build(), has the request been sent over the network yet?
3. If you want to replace an X-Request-ID value already set on a builder, should you use header() or setHeader()?
4. Why is there no public HttpResponse.Builder in the JDK? When is a response created?
5. send() returns an HttpResponse with status 503. Is the client guaranteed to receive an IOException?
6. When BodyHandler is ofInputStream(), does receiving HttpResponse mean the body has been completely read?
7. Which stages do the two timeout types on HttpClient.Builder and HttpRequest.Builder protect?
8. With sendAsync(), does a completed CompletableFuture guarantee the application has finished reading the body stream?

**Suggested Answers:** (1) Client holds shared configuration and reusable resources; request holds per-call parameters. (2) Not yet; you must call send/sendAsync. (3) setHeader(). (4) HttpClient creates the response during execution; BodyHandler chooses how to read the body. (5) No, 503 is a valid HTTP response. (6) No; you must read and close the stream. (7) Connect timeout limits establishing a new connection; request timeout limits waiting for a response per the API, without covering the entire business operation. (8) Not if the handler returns an InputStream for the caller to consume later.

### Official References

- [JDK 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): creating clients, send, sendAsync, and lifecycle.
- [JDK 21 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): shared transport configuration.
- [JDK 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html): immutable request description.
- [JDK 21 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): URI, method, headers, body, and request timeout.
- [JDK 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): status, headers, body, redirects, and response metadata.
- [JDK 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): choosing how to handle the body.

**Key Takeaway:** HttpClient is the executor and manager of shared configuration; HttpRequest is the built description of a single call; HttpResponse<T> is the result created by the JDK based on BodyHandler<T>. Separating these three roles properly helps design an HTTP client layer that is reusable, testable, and safe to operate under network failures.
