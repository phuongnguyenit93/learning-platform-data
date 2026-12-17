# CloseableHttpClient, Requests, and Response Handlers

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, an HTTP client must construct accurate URIs, headers, methods, and bodies; read responses properly; enforce timeouts, retries, and connection limits; and clearly handle HTTP errors versus network failures. When using **Apache HttpClient 5**, the three core components of the classic API are **`CloseableHttpClient`**, the **request**, and **`HttpClientResponseHandler`**.

This lesson belongs to the **Apache HttpClient 5** chapter, explaining how to create, reuse, and close the client; how to represent requests with `HttpGet`, `HttpPost`, and `HttpEntity`; and how to process responses inside a handler to avoid holding network resources for too long. Examples use Java 17+ and Apache HttpClient 5.x; the address `api.partner.example` is illustrative only.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **client**, **request**, **response**, **entity**, and **response handler** in the classic API.
2. Create a `CloseableHttpClient` with a clear lifecycle, shared across requests, managing a connection pool.
3. Construct GET/POST/PUT/PATCH/DELETE requests with appropriate URIs, headers, and JSON/text/binary bodies.
4. Use `HttpClientResponseHandler<T>` to convert responses into business data and release connections properly.
5. Distinguish 2xx/3xx/4xx/5xx response statuses from DNS/TCP/TLS/timeout errors.
6. Recognize the limitations of `BasicHttpClientResponseHandler` and when a custom handler is needed.
7. Configure timeouts, redirects, retries, observability, and test slow upstreams or dropped connections.

## 2. Component map

Apache HttpClient 5 provides both **classic (synchronous)** and **async** APIs. This lesson uses the classic API in `org.apache.hc.client5.http.*` and `org.apache.hc.core5.http.*`. The `org.apache.http.*` packages belong to the older HttpClient 4.x branch and should not be mixed into HttpClient 5 examples.

| Component | Role | Representative types/APIs |
| --- | --- | --- |
| **HTTP client** | Executes HTTP exchanges, manages connection setup/reuse, redirects, and client-level retries per configuration | `CloseableHttpClient`, `HttpClients.custom()` |
| **Request** | Holds method, URI, headers, and optional entity | `HttpGet`, `HttpPost`, `HttpPut`, `HttpPatch`, `HttpDelete` |
| **Request body entity** | Provides body bytes and metadata such as content type/length | `HttpEntity`, `StringEntity`, `ByteArrayEntity`, `FileEntity` |
| **Response** | Status line/code, headers, and response entity | `ClassicHttpResponse` |
| **Response handler** | Reads the response and returns application data while letting the execute API manage resource release | `HttpClientResponseHandler<T>` |
| **Connection manager** | Manages the pool, total/per-route connection limits, and connection lifecycle | `PoolingHttpClientConnectionManager` |
| **Request config** | Configures settings such as pool connection wait time and response timeout | `RequestConfig` |

Overview diagram:

~~~mermaid
flowchart TD
  A["Business code"] --> B["HttpGet / HttpPost + URI, headers, entity"]
  B --> C["CloseableHttpClient.execute(request, handler)"]
  C --> D["Connection manager / HTTP transport"]
  D --> E["HTTP server or proxy"]
  E --> F["ClassicHttpResponse: code, headers, entity"]
  F --> G["HttpClientResponseHandler<T>"]
  G --> H["DTO / result / business exception"]
  H --> A
  G -. "Processing complete, release resources" .-> D
~~~

**Difference from JDK HttpClient:** JDK uses `HttpRequest.BodyPublisher` to supply the request body; Apache HttpClient 5 classic uses **`HttpEntity`**. The two APIs are not directly interchangeable, even though both can send JSON bytes, text, or files. `CloseableHttpClient` here is a **synchronous client**; when async flows and HTTP/2 options in Apache HttpClient 5 are needed, refer to the corresponding async/transport API rather than assuming the classic client automatically provides HTTP/2 multiplexing.

## 3. Adding the dependency and understanding packages

Depending on the project, declare the Maven dependency:

~~~xml
<dependency>
    <groupId>org.apache.httpcomponents.client5</groupId>
    <artifactId>httpclient5</artifactId>
    <version><!-- 5.x version managed by the project --></version>
</dependency>
~~~

Or Gradle:

~~~groovy
dependencies {
    implementation("org.apache.httpcomponents.client5:httpclient5:<version-5.x>")
}
~~~

Use **a single stable version managed by the project/BOM**, aligned with a compatible transitive `httpcore5`. The examples below use common HttpClient 5 classic APIs; TLS configuration, detailed timeouts, and deprecated APIs can vary across 5.x versions. Do not pull in HttpClient 4.x dependencies just because class names sound similar.

Commonly used imports:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.classic.methods.HttpPost;
import org.apache.hc.core5.http.ClassicHttpResponse;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.HttpClientResponseHandler;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.http.io.entity.StringEntity;
~~~

## 4. Lifecycle of CloseableHttpClient

### 4.1. Using try-with-resources for short-lived tasks

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.BasicHttpClientResponseHandler;

public class QuickFetch {
    public static void main(String[] args) throws Exception {
        try (CloseableHttpClient client = HttpClients.createDefault()) {
            HttpGet request = new HttpGet(
                    "https://api.partner.example/v1/health");

            String body = client.execute(
                    request, new BasicHttpClientResponseHandler());

            System.out.println(body);
        }
    }
}
~~~

`HttpClients.createDefault()` creates a client with library defaults. `CloseableHttpClient` is a resource that **must be closed** when no longer needed. In short-lived tasks, `try-with-resources` releases the connection manager and owned resources upon completion.

**In long-running server applications**, do not place `try (CloseableHttpClient ...)` *inside every API-calling method*. Doing so repeatedly creates and closes pools, defeating connection reuse. Instead, create a client scoped to the component/service, reuse it across requests, and close it on application shutdown. Pool lifecycle depends on whether the client **owns** the manager or is configured with a shared manager.

### 4.2. Configuring the connection pool and timeouts

Example of configuring a shared client with a pool; these numbers are for learning only and require workload measurement before applying:

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

var connectionManager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(2))
        .setResponseTimeout(Timeout.ofSeconds(5))
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(connectionManager)
        .setDefaultRequestConfig(requestConfig)
        .disableRedirectHandling()
        .build();

// Keep the client shared in the application; call client.close() on shutdown.
~~~

- `setMaxConnTotal(100)` caps the manager's total connections; `setMaxConnPerRoute(20)` caps connections per route. A *route* may include target, proxy, and related configuration, not merely each URI path.
- `setConnectionRequestTimeout(...)` limits how long to **wait to acquire a connection from the pool**. It is **not** a TCP connect timeout.
- `setResponseTimeout(...)` controls the response wait time according to the version/transport semantics. It **does not automatically bound the entire operation** across redirects, retries, long uploads, and application processing.
- **Connect timeout** for establishing connections should be configured at the connection/connection-manager layer appropriate for your HttpClient 5 version. Do not conflate it with pool acquire timeout.
- `disableRedirectHandling()` lets examples inspect 3xx responses explicitly; if redirects are enabled, the subsequent request's method, body, and credentials must be verified.
- Increasing the pool does not inherently make a service faster: if the downstream is saturated, raising concurrent connections can increase latency and errors.

When managed in Spring, `CloseableHttpClient` can be declared as a bean with a lifecycle destroy hook when the context closes. If the manager is shared and managed independently, clearly decide **who is responsible for closing** it to prevent premature closure or socket leaks.

### 4.3. When to create requests

One `CloseableHttpClient` can be reused across many calls. Each exchange should have its **own request instance** containing its URI, headers, and entity, especially in multithreaded code. Do not share a mutable `HttpPost` and concurrently modify headers/body from multiple threads. Do not create a new client just to “make a new request”; client lifecycle and request lifecycle are two separate things.

## 5. Building GET requests and safe URIs

~~~java
import java.net.URI;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.net.URIBuilder;

URI uri = new URIBuilder("https://api.partner.example/v1/orders")
        .addParameter("page", "1")
        .addParameter("size", "20")
        .addParameter("keyword", "cà phê & trà")
        .build();

HttpGet request = new HttpGet(uri);
request.setHeader("Accept", "application/json");
request.setHeader("X-Correlation-Id", "req-84a2");
~~~

**URIBuilder** adds query values as data, avoiding string concatenation like `"?keyword=" + userInput` where `&`/`#`/`+` get misinterpreted. When path variables or hosts are influenced by input, validate first, construct URIs by component, and enforce a scheme/host allowlist; encoding is not a substitute for validation or SSRF protection.

### 5.1. `setHeader` vs. `addHeader`

~~~java
HttpGet request = new HttpGet(uri);

// Append multiple values when the header allows it.
request.addHeader("Accept", "application/json");
request.addHeader("Accept", "application/problem+json");

// Replace any previous values with the same name.
request.setHeader("Accept", "application/json");
~~~

`setHeader` replaces existing values of the same name, whereas `addHeader` appends values. Use `setHeader` for headers that need a single unambiguous effective value such as `Authorization`, `Content-Type`, or correlation IDs. Do not arbitrarily force `Content-Length`, `Host`, or `Transfer-Encoding`; the transport must manage framing and special headers. Repeated headers can carry different meanings depending on each header's specification.

### 5.2. Authentication does not belong in the body

~~~java
request.setHeader("Authorization", "Bearer " + accessToken);
~~~

Tokens must come from a trusted credential source with the right scope and audience. Do not log raw `Authorization` headers or queries containing tokens. When redirecting to another origin, do not automatically forward credentials to the new target unless explicitly allowed. Apache HttpClient has dedicated authentication mechanisms and credentials providers; this example only illustrates an application-supplied bearer token.

## 6. Building POST requests with JSON and HttpEntity

In the Apache classic API, a request body is usually an **`HttpEntity`**. You can use `StringEntity` when you already have valid JSON text, `ByteArrayEntity` for raw bytes, or `FileEntity` when uploading a file. Use a JSON serializer when starting from a DTO to avoid escaping bugs.

### 6.1. POST JSON with Jackson and StringEntity

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.hc.client5.http.classic.methods.HttpPost;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.entity.StringEntity;

record CreateOrder(String sku, int quantity, String note) {}

ObjectMapper mapper = new ObjectMapper();
String json = mapper.writeValueAsString(
        new CreateOrder("CA-PHE", 2, "Cà phê sữa \"ít đá\""));

HttpPost post = new HttpPost(
        "https://api.partner.example/v1/orders");

post.setHeader("Accept", "application/json");
post.setHeader("Idempotency-Key", "order-42-attempt-group");
post.setEntity(new StringEntity(json, ContentType.APPLICATION_JSON));
~~~

`StringEntity` encodes the JSON string into bytes using the `ContentType` charset; `ContentType.APPLICATION_JSON` represents JSON with the library's appropriate encoding. If you need exact byte control or request signing, serialize **directly to UTF-8 bytes** and use `ByteArrayEntity`. **Never** build JSON via `"{\"note\":\"" + input + "\"}"`, because quotes, backslashes, and control characters produce invalid JSON.

Having an entity and a `Content-Type: application/json` header does not prove the body matches the contract. You must validate schema, data types, null policies, date/time formats, decimals, and size limits.

### 6.2. POSTing pre-serialized bytes

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.entity.ByteArrayEntity;

byte[] jsonBytes = json.getBytes(StandardCharsets.UTF_8);

HttpPost post = new HttpPost(
        "https://api.partner.example/v1/orders");

post.setEntity(new ByteArrayEntity(
        jsonBytes, ContentType.APPLICATION_JSON));
~~~

A byte-backed entity knows its length up front; the HTTP transport manages length and framing. **Never compute `Content-Length` using `String.length()`**: Vietnamese characters and emojis often occupy more UTF-8 bytes than UTF-16 code units.

To send plain text, use `ContentType.TEXT_PLAIN.withCharset(StandardCharsets.UTF_8)`; to send a PDF file, choose `application/pdf` and preserve raw bytes. Never convert binary files into a `String` and re-encode them.

### 6.3. Other methods

Apache HttpClient 5 provides request classes such as `HttpPut`, `HttpPatch`, `HttpDelete`, and `HttpHead`. Example:

~~~java
import org.apache.hc.client5.http.classic.methods.HttpPatch;
import org.apache.hc.client5.http.classic.methods.HttpDelete;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.entity.StringEntity;

HttpPatch patch = new HttpPatch(
        "https://api.partner.example/v1/orders/42");

patch.setEntity(new StringEntity(
        "{\"status\":\"PAID\"}",
        ContentType.create("application/merge-patch+json")));

HttpDelete delete = new HttpDelete(
        "https://api.partner.example/v1/orders/42");
~~~

PATCH is not idempotent by default; DELETE is idempotent in terms of HTTP's **intended effect**, though the response on a repeat call may differ from the first. Do not attach a body to GET/DELETE solely because the API technically allows it; verify semantics and compatibility with servers, gateways, and proxies.

## 7. What problem does a response handler solve?

After the server returns a response, the client must read the status, headers, and **response entity**. The entity may hold data arriving from the socket or a stream source. If the caller keeps the response/stream without consuming or closing it, the connection may not be returned to the pool promptly.

Apache HttpClient 5 recommends using **`HttpClientResponseHandler<T>`** via the `client.execute(request, handler)` overload. The client invokes the handler and then handles consuming/releasing the entity and resources per the API contract, even if the handler exits via an appropriate exception.

Comparison:

| Approach | Who handles the response? | What must be done with resources? | Recommendation |
| --- | --- | --- | --- |
| `execute(request, handler)` | Callback/handler returns `T` | Read and transform data **inside the handler**; the execute API cleans up resources | **Preferred for standard calls** |
| Open/raw response API | Caller interacts with response directly | Caller is responsible for closing response and handling entity | Use only when special streaming/lifecycle control is required |
| `BasicHttpClientResponseHandler` | Built-in handler returning `String` | Library handles entity; body is buffered into a String | Convenient for small text responses; statuses >=300 throw an exception |
| Custom handler | Application handles status, headers, DTOs, business errors | Consume or parse inside callback, never return an open stream outside | Suitable for real-world API integrations |

**Never return an `InputStream` directly from a handler** for the caller to read later. Once `execute` finishes, the connection/entity may already be released; that stream is no longer guaranteed to be usable. If true streaming is needed, use the appropriate API/lifecycle and manage resource closing deliberately.

### 7.1. BasicHttpClientResponseHandler

~~~java
import org.apache.hc.client5.http.impl.classic.BasicHttpClientResponseHandler;

String text = client.execute(
        new HttpGet("https://api.partner.example/v1/status"),
        new BasicHttpClientResponseHandler());
~~~

`BasicHttpClientResponseHandler` is convenient when an endpoint returns text with a small payload size. For status codes **300 and above**, this handler may throw `HttpResponseException` instead of returning the body normally; thus unfollowed 3xx statuses can also be treated as errors under the built-in handler's behavior. This **differs** from reading every response status in a custom handler.

Do not choose the Basic handler when you need to parse structured JSON error bodies, inspect detailed status/headers, or handle very large binary responses. Because it returns `String`, the client must read the data into memory and decode text.

### 7.2. Custom handler inspecting status, headers, and entity

~~~java
import org.apache.hc.core5.http.ClassicHttpResponse;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.HttpClientResponseHandler;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import java.nio.charset.StandardCharsets;

HttpClientResponseHandler<String> handler =
        (ClassicHttpResponse response) -> {
            int status = response.getCode();
            HttpEntity entity = response.getEntity();

            // Example for a small UTF-8 JSON/text response contract.
            String body = entity == null
                    ? ""
                    : EntityUtils.toString(entity, StandardCharsets.UTF_8);

            if (status >= 200 && status < 300) {
                return body;
            }

            if (status == 404) {
                throw new IllegalArgumentException("Order not found");
            }
            if (status == 429 || status == 503) {
                throw new IllegalStateException(
                        "Upstream temporarily busy: HTTP " + status);
            }

            throw new IllegalStateException(
                    "Upstream returned HTTP " + status);
        };

String body = client.execute(
        new HttpGet("https://api.partner.example/v1/orders/42"),
        handler);
~~~

In the handler above:

1. `response.getCode()` provides the actual HTTP status, including 3xx/4xx/5xx if the transport **does not** automatically follow or convert the response.
2. `response.getEntity()` can be `null` (e.g., 204 No Content). Do not assume every 2xx includes JSON.
3. `EntityUtils.toString(...)` reads the **entire entity** into a String; only suitable for bounded payloads known to be text with an appropriate charset.
4. The example deliberately **does not log the error body** because it may contain sensitive data; in production, use an exception that clearly classifies the status and upstream error code.
5. Throwing an exception inside the handler is how HTTP errors are translated into application errors. It does not turn HTTP 503 into a network error: the status remains an HTTP signal.

`EntityUtils.toString(entity, StandardCharsets.UTF_8)` uses the default charset when the content type does not specify one; if the response declares another charset, the method may apply that charset. In systems requiring UTF-8 JSON and a strict schema, **check `Content-Type` and decode according to contract**, rather than reading arbitrary binary payloads into a String.

### 7.3. Returning a DTO instead of a String

For JSON responses whose media type has been checked, you can parse directly inside the handler:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.HttpClientResponseHandler;

record OrderView(String id, String status) {}

ObjectMapper mapper = new ObjectMapper();

HttpClientResponseHandler<OrderView> jsonHandler = response -> {
    int status = response.getCode();

    if (status == 404) {
        throw new IllegalArgumentException("Order not found");
    }
    if (status < 200 || status >= 300) {
        throw new IllegalStateException(
                "Unexpected HTTP status " + status);
    }

    HttpEntity entity = response.getEntity();
    if (entity == null) {
        throw new IllegalStateException(
                "Successful response is missing JSON body");
    }

    // Parser reads data while the handler still holds the response.
    try (var input = entity.getContent()) {
        return mapper.readValue(input, OrderView.class);
    }
};

OrderView order = client.execute(
        new HttpGet("https://api.partner.example/v1/orders/42"),
        jsonHandler);
~~~

`mapper.readValue` parses JSON from the response stream **within the handler lifecycle**. The snippet uses a simple DTO and omits `Content-Type` checking and byte limits to focus on the mechanics; production code needs both. When the server returns 204, do not force deserialization into a DTO: handle it as a bodyless state per contract.

`ObjectMapper` can be reused once configured; avoid creating a new mapper per request. Serialization/deserialization rules must stay compatible with the external API.

### 7.4. Do not hold streaming data too long

If a response body is large or a stream does not finish quickly, reading everything via `EntityUtils.toString(...)` or Jackson into a large DTO can consume excessive RAM and hold the connection for a long time. Set byte-read limits, timeouts, and an appropriate strategy for streaming to a file or sink.

A handler should only return a **completed result**; if you want to return a stream to the caller, manage the raw response lifecycle explicitly and ensure the caller closes it. Do not use a handler and keep the stream after `execute` returns.

## 8. Raw response APIs and resource release

Sometimes you need to process a response chunk by chunk, inspect special metadata, or control how the response is closed. Apache HttpClient 5 classic provides a low-level API to obtain an open response (such as `executeOpen(...)` in supported versions). With this form, the caller must close the response and consume/close the entity properly.

Illustrative example:

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpResponse;
import org.apache.hc.core5.http.io.entity.EntityUtils;

// Use when direct response management is required; handler API remains preferred.
HttpGet get = new HttpGet(
        "https://api.partner.example/v1/orders/42");

try (CloseableHttpResponse response =
             client.executeOpen(null, get, null)) {
    int status = response.getCode();

    if (response.getEntity() != null) {
        String body = EntityUtils.toString(response.getEntity());
        // Process body inside try block before response closes.
    }

    System.out.println("Status: " + status);
}
~~~

If data has not been fully read or an entity still holds an active stream, **closing the response** releases resources but may prevent the connection from being reused; this is reasonable to avoid holding sockets forever. When optimizing pooling, design body consumption to finish within allowed limits. Never rely on the garbage collector to “close sockets automatically.”

Overloads of `execute(...)` that directly return a response may be deprecated in 5.x versions; use the **handler API** for normal operations and consult your version's API when low-level control is mandatory.

## 9. Distinguishing HTTP statuses from execution errors

An **HTTP status** is part of a received response. A **network exception** indicates a problem while attempting to exchange the request/response. The two groups require different handling.

| Signal | Examples | Proper handling |
| --- | --- | --- |
| **2xx** | 200 OK, 201 Created, 204 No Content | Process body/status per contract; do not assume every 2xx has JSON |
| **3xx** | 301/302/303/307/308 | Check redirect policy and `Location`; following may change method/URI/body |
| **4xx** | 400, 401, 403, 404, 415 | Usually input/auth/permission/media-type issue; classify at business layer, avoid identical retries |
| **429** | Too Many Requests | Inspect `Retry-After`, concurrency limits, retry budget |
| **5xx** | 500/502/503/504 | May be transient; conditional retry honoring idempotency |
| **DNS/TCP/TLS** | Host resolution failure, connect fail, cert error | I/O/transport exception; no valid HTTP status exists |
| **Pool wait too long** | All connections busy | Connection acquire timeout; investigate pool saturation |
| **Read/response timeout** | Upstream responds slowly or hangs | Exception; do not conclude the server did not process the request |
| **Disconnect after POST** | Server received body, client lost response | Business state may be unknown; requires idempotency or status check |

Inside a custom handler, `response.getCode()` lets you classify the response. `HttpClientResponseHandler` can throw `IOException` or `HttpException` (per API). During `execute`, network errors can also occur **before the handler is ever invoked**. Do not “catch every exception and turn it into HTTP 500”: doing so erases diagnostics between partner errors and network failures.

### 9.1. Retries do not depend solely on status

For an idempotent `GET`, retrying certain transient errors within a budget can make sense. For `POST /payments`, a timeout occurring after the body reached the server could mean the payment succeeded upstream even though the client never received the response. Resending risks creating a second transaction.

- Use `Idempotency-Key` **only when the partner API supports it and defines its semantics**.
- Bound retry attempts, backoff duration, and total deadline.
- Distinguish automatic HTTP-engine retries from application-layer retries; if both run unchecked, actual requests can exceed expectations.
- The body entity must be replayable when resending; one-shot streams are unsafe to resend.
- `429`/`503` may include `Retry-After` as delta-seconds or an HTTP-date; never assume it is always an integer.

`HttpClients.custom().disableAutomaticRetries().build()` is the option when you want to **explicitly** enforce retry policy at the business layer. Never enable all automatic retries indiscriminately while handling POSTs with side effects.

## 10. Redirects, authentication, and sensitive data

If redirect handling is enabled, a 3xx response can trigger a new request to another URI. For `301/302`, `POST` may turn into `GET` per client policy; `303` directs to GET to retrieve a result; `307/308` require preserving method/body when following.

In multi-service or multi-tenant environments, verify:

1. Does `Location` switch to a new scheme, hostname, or port?
2. Can credentials be sent to the new target, or must they be stripped/regenerated?
3. Is the body stream replayable? Did the POST already cause side effects?
4. Is an HTTPS → HTTP downgrade blocked?
5. Are redirect hops, budgets, and host allowlists enforced?
6. Do proxies/cookies alter the effective origin or credential scope?

The configuration example uses `disableRedirectHandling()` so the response handler sees 3xx statuses. For integrations involving sensitive data, it is generally better to validate the target before following rather than trusting arbitrary `Location` values.

Never log bearer tokens, cookies, sensitive response contents, or URLs with secret query parameters. Tracing should use URI templates, status, dependency name, duration, and correlation IDs; avoid turning full URLs or raw bodies into metric labels.

## 11. Using Apache HttpClient 5 beneath Spring RestClient

One strength of choosing Apache HttpClient 5 is using it as the transport for **Spring RestClient** via `HttpComponentsClientHttpRequestFactory`. Spring still provides URI templates, converters, and status handling, while Apache manages connections, pools, and transport per configuration.

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

CloseableHttpClient apache = HttpClients.custom()
        .disableRedirectHandling()
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(new HttpComponentsClientHttpRequestFactory(apache))
        .build();

String json = restClient.get()
        .uri("/v1/orders/{id}", 42)
        .retrieve()
        .body(String.class);

// In a real app: manage the apache/factory bean lifecycle on shutdown.
~~~

**Do not mix response handling mechanisms across the two layers:** When calling `RestClient.retrieve()`, Spring selects message converters and maps 4xx/5xx to exceptions by default. You do **not** pass `HttpClientResponseHandler` directly to `RestClient`. Apache's response handler is used when calling **`CloseableHttpClient.execute(...)`**; Spring's handling lives in Spring's API (`retrieve()`, `onStatus(...)`, or `exchange(...)`).

If a Spring application only needs synchronous REST APIs, `RestClient` can reduce status/JSON boilerplate while `HttpComponentsClientHttpRequestFactory` still lets you configure pools and proxies at the transport layer. Choose the appropriate layer to avoid duplicating retries, redirects, and error handling across both layers.

## 12. Operational observability: pool, latency, and errors

A well-written response handler reduces the risk of holding connections after processing a response. Still, effectiveness depends on traffic, connection counts, body sizes, and processing time inside the handler.

Metrics to monitor:

| Metric | Operational meaning | Signals to distinguish |
| --- | --- | --- |
| Connections leased/available/pending | In use, idle, and waiting on pool | Sustained high pending may mean small pool, slow body reading, or slow downstream |
| Pool wait time | Latency before acquiring a connection | Not the same as connect timeout |
| Connect/TLS duration | Cost of opening a new connection | Keep-alive and connection reuse can reduce this cost |
| Response latency | Time waiting for/receiving response | Check exact timeout semantics |
| 4xx/429/5xx by upstream | Contract mismatch, throttling, partner errors | Classify so 400/401 are not blindly retried |
| DNS/TCP/TLS exceptions | Connection-layer errors | May have no HTTP status |
| Redirect/retry count | Extra requests generated beyond business calls | Can multiply load on upstream |
| Body bytes / duration | Upload/download size and connection hold time | Large/streaming bodies can hold connections long |

Never use raw URI queries, tokens, or user IDs as high-cardinality metric tags. Use service name, method, status class, URI template, and classified error types.

If a service frequently exhausts its pool, investigate **whether the handler properly consumes bodies**, whether response streams are held too long, whether timeouts are excessive, and whether concurrency exceeds upstream capacity. Do not keep increasing `maxConnTotal` while ignoring the root cause.

## 13. Testing with a local HTTP server

A unit test mocking a handler can verify status mapping, but **does not prove** that the method, headers, and body are actually sent over the wire. Use a loopback test server to observe real requests and run the handler against real responses.

Java 17+ example using `jdk.httpserver` (with the Java module system, `requires jdk.httpserver;` may be needed):

~~~java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import org.apache.hc.client5.http.classic.methods.HttpPost;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.HttpClientResponseHandler;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.http.io.entity.StringEntity;

public class ApacheClientProbe {
    public static void main(String[] args) throws Exception {
        AtomicReference<String> method = new AtomicReference<>();
        AtomicReference<String> contentType = new AtomicReference<>();
        AtomicReference<byte[]> receivedBody = new AtomicReference<>();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/orders", exchange -> {
            method.set(exchange.getRequestMethod());
            contentType.set(exchange.getRequestHeaders()
                    .getFirst("Content-Type"));
            receivedBody.set(exchange.getRequestBody().readAllBytes());

            byte[] reply = "{\"id\":\"A-42\"}"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json; charset=UTF-8");
            exchange.sendResponseHeaders(201, reply.length);
            try (var out = exchange.getResponseBody()) {
                out.write(reply);
            }
        });
        server.start();

        try (CloseableHttpClient client = HttpClients.custom()
                .disableRedirectHandling()
                .build()) {

            String json = "{\"note\":\"Cà phê sữa\"}";
            HttpPost post = new HttpPost("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/orders");

            post.setHeader("Accept", "application/json");
            post.setEntity(new StringEntity(
                    json, ContentType.APPLICATION_JSON));

            HttpClientResponseHandler<String> handler = response -> {
                if (response.getCode() != 201) {
                    throw new IllegalStateException(
                            "Unexpected status: " + response.getCode());
                }
                return EntityUtils.toString(
                        response.getEntity(), StandardCharsets.UTF_8);
            };

            String response = client.execute(post, handler);

            if (!"POST".equals(method.get())) {
                throw new AssertionError("Wrong HTTP method");
            }
            if (contentType.get() == null
                    || !contentType.get().startsWith("application/json")) {
                throw new AssertionError("Wrong Content-Type");
            }
            byte[] expected = json.getBytes(StandardCharsets.UTF_8);
            if (!java.util.Arrays.equals(
                    expected, receivedBody.get())) {
                throw new AssertionError("Request body was altered");
            }
            if (!"{\"id\":\"A-42\"}".equals(response)) {
                throw new AssertionError("Wrong response");
            }

            System.out.println("PASS");
        } finally {
            server.stop(0);
        }
    }
}
~~~

This test verifies **POST, Content-Type, raw UTF-8 bytes, and the response handler**. A compatible Apache HttpClient 5 dependency is required; the loopback server is an isolated test and does not call real hosts. For advanced tests, add a thread pool and test multiple requests to verify reuse and pool limits, without drawing artificial benchmark conclusions from an overly simplistic server.

### 13.1. Error and lifecycle test matrix

| Scenario | Test server setup | What to verify |
| --- | --- | --- |
| 200 JSON | Return valid JSON body | Handler parses into DTO, closes resources |
| 204 No Content | No entity | Handler returns appropriate result, no `null` dereference |
| 400 error JSON | Return 400 with error code | Classified as validation error, no futile retry |
| 404 | Resource does not exist | Can map to `Optional.empty()` per contract |
| 429/503 | Return status and `Retry-After` | Bounded retry policy, backoff, and idempotency |
| 3xx | Return 307/308 with `Location` | Handler observes 3xx when redirects off; if enabled, verify target request |
| Slow response | Delay before headers/body | Correct phase timeout, pool released |
| Connection reset | Close socket mid-exchange | Exception classified; request may have reached server |
| Large body | Return multiple MBs | No unbounded `EntityUtils.toString` |
| Small pool | Many concurrent requests, few connections | Pending observed, clear connection acquire timeout |
| Handler throws exception | Handler throws intentionally | Resources cleaned up per handler execute API |
| Non-replayable POST body | Use one-shot stream | Retry/redirect does not yield empty body or duplicate side effects |

For real network faults, use an HTTP test server/proxy capable of simulating timeouts, slow bodies, and half-close/reset. Simply mocking `client.execute(...)` cannot test connection pools or sockets.

## 14. Common mistakes

**“Every request needs a new `CloseableHttpClient`.”** The client owns configuration and connections; it should be reused across many exchanges and closed at the end of its lifecycle.

**“A response handler is just syntactic convenience.”** The handler also defines **response ownership boundaries**: finish processing and return a completed value, after which the execute API can clean up resources.

**“Using `BasicHttpClientResponseHandler` returns a String for all 3xx/4xx/5xx.”** No. This handler throws errors for non-success statuses according to its rules; use a custom handler when detailed classification is needed.

**“`EntityUtils.toString` works for every response.”** No. It reads the entire body and decodes text, making it unsuitable for binary files, large streams, or other content types.

**“HTTP 503 is automatically an IOException.”** 503 is a response status; IOException indicates an execution problem during the HTTP exchange. A handler may explicitly translate status 503 into a business exception.

**“Just closing the client is enough; no need to worry about the body.”** Closing the client at application shutdown does not substitute for consuming/closing entities on each exchange. Responses holding resources too long can exhaust the pool.

**“Increasing `maxConnTotal` fixes every timeout.”** No. You must distinguish pool wait, connect, TLS, response delay, throughput, large bodies, and downstream overload.

**“Apache HttpClient 5 is just HttpClient 4 with a different package.”** Class/package structures, timeout APIs, connection managers, and response handlers have changed. Use proper 5.x examples and avoid mixing `org.apache.http.*` imports from 4.x.

## 15. Hands-on exercise

You are building an order-integration client for a partner:

1. Create a shared `CloseableHttpClient` with a pool of at most 40 connections total, at most 10 per route, 1-second pool wait timeout, and 5-second response timeout. Choose an explicit redirect policy.
2. Build `GET /v1/orders/{id}` using `HttpGet` and `URIBuilder` when query parameters are present, setting `Accept` and a correlation ID.
3. Build `POST /v1/orders` from a DTO converted to UTF-8 via a JSON serializer; attach `StringEntity`/`ByteArrayEntity` and an appropriate `Content-Type`.
4. Write `HttpClientResponseHandler<OrderView>`: 200 returns a DTO, 204 handles bodyless state per contract, 404 returns a not-found state, 429/503 produce retry-eligible errors; remaining errors carry clear codes.
5. Write a local HTTP server receiving real requests and returning 200, 204, 400, 429, and 503 in turn; add slow responses, mid-stream connection drops, and large bodies.
6. Measure pool leased/pending counts, distinguish response statuses from exceptions, and prove completed responses do not hold sockets.
7. Plug the client into Spring `RestClient` via `HttpComponentsClientHttpRequestFactory`, then compare: where Jackson/status mapping is handled by Spring, and where Apache manages connections.

**Self-check questions**

**Question 1.** Should `CloseableHttpClient` be created per request or shared?  
**Answer:** Usually shared across the application/service scope and closed on shutdown to reuse the connection pool.

**Question 2.** How does `HttpClientResponseHandler<T>` differ from the caller holding `CloseableHttpResponse`?  
**Answer:** The handler processes the response and returns completed data within the scope of `execute`; the execute API manages entity/connection cleanup. With a raw response, the caller must close it promptly.

**Question 3.** If the server returns 404, does `execute(request, customHandler)` throw `IOException` by default?  
**Answer:** No. It is an HTTP response; the handler reads the status and decides whether to return data or throw a business error. The Basic handler has its own exception-throwing policy.

**Question 4.** Is `setConnectionRequestTimeout(2s)` the same as a TCP connect timeout?  
**Answer:** No. It bounds the time waiting for a connection from the pool; TCP connect timeout bounds the connection establishment step.

**Question 5.** Why shouldn't `entity.getContent()` be returned outside the handler?  
**Answer:** Once `execute` finishes, response resources may already be released; the stream is no longer guaranteed to be usable. Parse or consume data inside the handler, or manage a raw response when streaming is needed.

> **Key takeaway:** `CloseableHttpClient` owns HTTP operations and connection lifecycles; the request defines **URI, method, headers, and entity**; `HttpClientResponseHandler` is where you **read status, decode body, map errors, and terminate response ownership**. Good design requires reusing the client, bounding resources, and testing requests/responses over real connections.
