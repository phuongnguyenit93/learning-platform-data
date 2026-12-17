# RestTemplate.exchange with HttpEntity, ResponseEntity, and Arbitrary HTTP Methods

In a service-integration application, not every HTTP call is simply a **GET** that returns a single DTO. Some endpoints require **PUT** to replace a resource, **PATCH** for partial updates, **DELETE** to remove resources, **HEAD** to read metadata, or **POST** to submit data and receive both status and headers. Many APIs also require **Authorization**, **If-Match**, **Idempotency-Key**, **Accept**, **Content-Type**, and handling responses such as **201 Created**, **204 No Content**, **409 Conflict**, and **429 Too Many Requests**.

In Spring **RestTemplate**, the **exchange(...)** method is a general-purpose API that handles all these cases. Rather than requesting only a body, **exchange** lets you specify the HTTP method, represent the request with **HttpEntity**, and receive the complete **ResponseEntity** containing **status, headers, and body**.

This lesson belongs to the **Spring RestTemplate** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module scope is building reliable HTTP clients for service integration: URIs, headers, methods and responses, authentication, timeouts, retries, connection management, observability, and abnormal network testing. This material focuses on using **exchange** in line with HTTP contracts and clarifies what belongs to RestTemplate versus business code or the HTTP transport.

After this lesson, you will be able to:

- Understand the relationship among **HttpMethod**, **HttpEntity&lt;?&gt;**, **RequestEntity&lt;?&gt;**, and **ResponseEntity&lt;T&gt;**.
- Send GET/POST/PUT/PATCH/DELETE/HEAD requests with custom headers/bodies and read **status**, **response headers**, and **body**.
- Use **Class&lt;T&gt;** or **ParameterizedTypeReference&lt;T&gt;** to decode responses, including **List&lt;DTO&gt;**.
- Understand how **DefaultResponseErrorHandler** causes 4xx/5xx to throw exceptions, unlike normal `ResponseEntity` returns.
- Choose between **String templates** and **prebuilt URIs**, avoiding path variable encoding bugs and untrusted URIs.
- Distinguish how **ClientHttpRequestFactory** determines PATCH support, redirects, timeouts, pooling, and streaming.
- Test requests/responses at the Spring level with **MockRestServiceServer** and test real transport behavior with a mock HTTP server.

> **Example environment:** Java 17+ with Spring Framework 6.x and an appropriate JSON message converter such as Jackson. DTOs are written as **records**. Exact APIs and settings may vary by Spring version and request factory. **RestTemplate** is a synchronous HTTP client still common in existing applications; for new Spring code, **RestClient** provides a modern fluent API, while **WebClient** fits reactive needs. Those choices do not alter the HTTP semantics of **exchange**.

## 1. Simplified Model of exchange

Calling **exchange** can be viewed as passing four pieces of information to the HTTP transport:

~~~text
DESTINATION      METHOD          REQUEST                  RESPONSE TYPE
URI / template   HttpMethod      HttpEntity<Req>          Class<Res>
                                 headers + body           or ParameterizedTypeReference<Res>
     |                |               |                           |
     +----------------+---------------+---------------------------+
                                      |
                         RestTemplate.exchange(...)
                                      |
                       ClientHttpRequestFactory
                                      |
                              HTTP request/response
                                      |
                            ResponseEntity<Res>
                           status + headers + body
~~~

Under the hood, **RestTemplate** uses **HttpMessageConverter** to serialize the request body and deserialize the response body, while **ClientHttpRequestFactory** creates transport-level requests. Thus, your code only shows **exchange**, yet connection behavior, redirects, PATCH, and timeouts depend on the configured factory.

Common signature:

~~~java
ResponseEntity<T> exchange(
    String url,
    HttpMethod method,
    HttpEntity<?> requestEntity,
    Class<T> responseType,
    Object... uriVariables);
~~~

Where:

| Element | Meaning | Example |
| --- | --- | --- |
| **url** | URI template; if it contains variables, RestTemplate expands them via `UriTemplateHandler`. | **https://api.example.com/v1/items/{id}** |
| **method** | HTTP method chosen by the application. | **HttpMethod.GET**, **POST**, **PUT**, **PATCH**, **DELETE**, **HEAD**, **OPTIONS** |
| **requestEntity** | Headers and body; body may be absent. | **HttpEntity&lt;CreateItem&gt;** |
| **responseType** | Target type the converter must produce from the response body. | **ItemDto.class**, **String.class**, **Void.class** |
| **uriVariables** | Values expanding the URI template. | **Map.of("id", "SKU-42")** |
| **ResponseEntity&lt;T&gt;** | Result containing status, headers, and body of type **T** if not intercepted by error handler. | **getStatusCode()**, **getHeaders()**, **getBody()** |

### 1.1. Key Overloads to Know

| Call Form | When to Use |
| --- | --- |
| **exchange(String, HttpMethod, HttpEntity&lt;?&gt;, Class&lt;T&gt;, Object...)** | URL template, positional variables, single DTO. |
| **exchange(String, HttpMethod, HttpEntity&lt;?&gt;, Class&lt;T&gt;, Map&lt;String, ?&gt;)** | URL template, explicitly named variables. |
| **exchange(URI, HttpMethod, HttpEntity&lt;?&gt;, Class&lt;T&gt;)** | Prebuilt and controlled encoded URI. |
| **exchange(..., ParameterizedTypeReference&lt;T&gt;, ...)** | Generic responses such as **List&lt;ItemDto&gt;** or **Page&lt;ItemDto&gt;**. |
| **exchange(RequestEntity&lt;?&gt;, Class&lt;T&gt;)** | `RequestEntity` already encapsulates URL, method, headers, and body. |

You do not need to convert every GET into `exchange`. Methods like **getForObject** or **getForEntity** remain useful when sufficient. **exchange** fits when you need unified control over method, headers, body, or the full response.

## 2. What Are HttpEntity and ResponseEntity?

**HttpEntity&lt;T&gt;** represents the **body and headers** of an HTTP message. When used as **requestEntity**, type **T** is the outgoing body type (or **Void** when the request has no body).

~~~java
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;

HttpHeaders headers = new HttpHeaders();
headers.setAccept(java.util.List.of(MediaType.APPLICATION_JSON));
headers.setBearerAuth("example-access-token");

HttpEntity<Void> requestEntity = new HttpEntity<>(null, headers);
~~~

In this example, the token merely illustrates the API; never hardcode production credentials. **setBearerAuth(...)** sets the **Authorization: Bearer ...** header—it **does not fetch tokens**, refresh tokens, or verify destination trust.

**ResponseEntity&lt;T&gt;** builds on the body/headers model of `HttpEntity` and adds the **status code**. It is the standard object for reading responses:

~~~java
ResponseEntity<String> response = /* result of exchange */;

int code = response.getStatusCode().value();
HttpHeaders responseHeaders = response.getHeaders();
String contentType = responseHeaders.getFirst(HttpHeaders.CONTENT_TYPE);
String body = response.getBody();
~~~

On Spring 6+, **getStatusCode()** returns **HttpStatusCode**, not necessarily the familiar **HttpStatus** enum. **getBody()** may return **null** when the response has no body, such as **204 No Content**.

### 2.1. Three Commonly Confused Types

| Type | Has URL? | Has Method? | Has Headers/Body? | Has Status? |
| --- | --- | --- | --- | --- |
| **HttpEntity&lt;T&gt;** | No | No | Yes | No |
| **RequestEntity&lt;T&gt;** | Yes | Yes | Yes | No |
| **ResponseEntity&lt;T&gt;** | Does not represent request URL | Does not represent request method | Yes | Yes |

Note: **ResponseEntity** represents a response, whereas **RequestEntity** describes a complete request. When calling **exchange(RequestEntity, ...)**, **URL and HttpMethod are not passed again** as separate arguments.

### 2.2. Headers-Only, Body-Only, Headers and Body

~~~java
HttpEntity<Void> headersOnly =
        new HttpEntity<>(null, headers);

HttpEntity<String> bodyOnly =
        new HttpEntity<>("{\"active\":true}");

HttpEntity<String> both =
        new HttpEntity<>("{\"active\":true}", headers);
~~~

**HttpEntity** does not choose the endpoint, method, or retry count. It is simply the request content that `RestTemplate` pairs with URL/method and converters. To avoid multi-threading issues, create dedicated headers/entities per call and **do not mutate them once the request begins executing**.

## 3. GET with Authorization, Accept, and Path Variables

Suppose the partner API specifies:

~~~http
GET /v1/products/SKU-42 HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer <token>
X-Request-Id: req-42
~~~

First define the DTO:

~~~java
record ProductDto(String id, String name, long stock) {}
~~~

Then invoke **exchange**:

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;

RestTemplate restTemplate = new RestTemplate(); // Demo; inject bean in production.

HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.setBearerAuth(token); // token comes from a credential provider.
headers.set("X-Request-Id", requestId);

HttpEntity<Void> request = new HttpEntity<>(null, headers);

ResponseEntity<ProductDto> response = restTemplate.exchange(
        "https://api.example.com/v1/products/{id}",
        HttpMethod.GET,
        request,
        ProductDto.class,
        Map.of("id", productId));

if (!response.getStatusCode().is2xxSuccessful()) {
    throw new IllegalStateException("Unexpected status");
}

ProductDto product = response.getBody();
if (product == null) {
    throw new IllegalStateException("Missing product response body");
}
~~~

In the example, **token**, **requestId**, and **productId** are supplied by the application, not global Java variables. Normally, `RestTemplate` should be injected with centrally configured request factory/timeouts rather than calling **new RestTemplate()** per request.

**GET can use HttpEntity with a null body and headers.** Never convert a bodyless GET into a POST solely to attach a token. With **String templates**, variables are processed by the URI template handler; however, you must understand your version/configuration's path variable encoding policy (Section 8).

### 3.1. Reading ETag, Last-Modified, and Content-Type

~~~java
HttpHeaders incoming = response.getHeaders();

String etag = incoming.getETag();
long lastModifiedMillis = incoming.getLastModified();
MediaType responseType = incoming.getContentType();
long contentLength = incoming.getContentLength();
~~~

These values are **metadata** for caching, conditional requests, or observability. **getContentLength()** can be **-1** when size information is absent; never use it as a hard upper bound on bytes read. For small JSON payloads, converters may buffer the body in memory; enforce response size limits for untrusted upstreams.

### 3.2. Conditional GET with If-None-Match

~~~java
HttpHeaders conditional = new HttpHeaders();
conditional.setIfNoneMatch("\"product-v3\"");
conditional.setAccept(List.of(MediaType.APPLICATION_JSON));

HttpEntity<Void> conditionalRequest =
        new HttpEntity<>(null, conditional);
~~~

The server may return **304 Not Modified** when the condition matches. **304 carries no new body**, so do not parse **ProductDto** from a null body; reuse previously cached data per HTTP semantics. How `RestTemplate` surfaces `304` to the caller depends on the request factory and error handler, so verify against actual endpoint responses.

## 4. POST: HttpEntity with JSON Body, ResponseEntity with Status and Location

Create the DTOs:

~~~java
record CreateOrderRequest(String customerId, long amount) {}
record OrderDto(String id, String customerId, String status) {}
~~~

Send the POST:

~~~java
HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.setBearerAuth(token);
headers.set("Idempotency-Key", idempotencyKey);

CreateOrderRequest payload = new CreateOrderRequest("CUS-7", 100);
HttpEntity<CreateOrderRequest> request =
        new HttpEntity<>(payload, headers);

ResponseEntity<OrderDto> response = restTemplate.exchange(
        "https://api.example.com/v1/orders",
        HttpMethod.POST,
        request,
        OrderDto.class);

if (response.getStatusCode().value() == 201) {
    java.net.URI createdAt = response.getHeaders().getLocation();
    OrderDto createdOrder = response.getBody();
    // Validate createdAt/createdOrder per API contract.
}
~~~

On POST, a converter (e.g., Jackson) serializes **CreateOrderRequest** to JSON when **Content-Type** matches. **ResponseEntity** lets you read **201 Created**, **Location**, and body together; methods returning only the DTO discard header metadata unless obtained elsewhere.

**Idempotency-Key** works only if the upstream supports it. If an order-creation POST returns **504** or the client disconnects, never assume the server did not create the order. Retrying with the **same logical key** or reconciling state must follow the upstream contract.

### 4.1. Sending a Pre-Serialized Body

~~~java
String json = "{\"customerId\":\"CUS-7\",\"amount\":100}";

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);

HttpEntity<String> request = new HttpEntity<>(json, headers);

ResponseEntity<String> response = restTemplate.exchange(
        "https://api.example.com/v1/orders",
        HttpMethod.POST,
        request,
        String.class);
~~~

This is useful when you need to send an exact pre-formatted JSON string. When the body is a **String**, the application must guarantee valid JSON, charset, and `Content-Type`; `RestTemplate` does not validate JSON schemas merely because the header says JSON.

## 5. Choosing HttpMethod: PUT, PATCH, DELETE, HEAD, OPTIONS

**exchange** lets you pick any HTTP method via **HttpMethod**, provided the underlying request factory/transport supports it. Whether an HTTP method carries a body, is idempotent, or requires concurrency control follows HTTP semantics and API contracts.

| Method | Common Purpose | Body | Idempotency & Key Notes |
| --- | --- | --- | --- |
| **GET** | Read resource | Usually none | Safe and idempotent per HTTP; protect caches/URIs/credentials. |
| **POST** | Create/trigger task | Usually yes | Not idempotent by default; verify deduplication. |
| **PUT** | Create/replace state at a specific URI | Usually yes | Semantically idempotent; may need `If-Match` to prevent overwrites. |
| **PATCH** | Partial update | Usually yes | Not idempotent by default; patch format and request factory matter. |
| **DELETE** | Delete resource | Usually none, API-dependent | Semantically idempotent; second call's status may differ from first. |
| **HEAD** | Retrieve metadata without body | No | Useful for checking `ETag`/`Content-Length`. |
| **OPTIONS** | Discover capabilities or communication options | API-dependent | Read `Allow` and metadata if supported by server. |

### 5.1. PUT: Full Replacement and Version Checks

~~~java
record ReplaceProductRequest(String name, long stock) {}

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setIfMatch("\"product-v3\"");

HttpEntity<ReplaceProductRequest> request =
        new HttpEntity<>(
                new ReplaceProductRequest("New name", 12),
                headers);

ResponseEntity<Void> response = restTemplate.exchange(
        "https://api.example.com/v1/products/{id}",
        HttpMethod.PUT,
        request,
        Void.class,
        Map.of("id", "SKU-42"));

if (response.getStatusCode().value() != 204
        && !response.getStatusCode().is2xxSuccessful()) {
    throw new IllegalStateException("Unexpected update response");
}
~~~

**If-Match** enforces a version/ETag precondition when supported by the upstream. When the precondition fails, the server may return **412 Precondition Failed**; that is a **version conflict**, not an error to blindly retry with the same payload.

With **Void.class**, RestTemplate does not attempt to build a DTO from the body. This fits when only status/headers matter (such as `204 No Content`); do not assume responses always have a body.

### 5.2. PATCH: Must Choose a Supporting Request Factory

~~~java
record PatchProductRequest(Long stock) {}

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.valueOf(
        "application/merge-patch+json"));

HttpEntity<PatchProductRequest> request =
        new HttpEntity<>(new PatchProductRequest(20L), headers);

ResponseEntity<Void> response = patchRestTemplate.exchange(
        "https://api.example.com/v1/products/{id}",
        HttpMethod.PATCH,
        request,
        Void.class,
        Map.of("id", "SKU-42"));
~~~

In this example, **patchRestTemplate** is a `RestTemplate` configured with a PATCH-capable transport. **application/merge-patch+json** is only valid if the endpoint uses **JSON Merge Patch**; some APIs use **application/json-patch+json** with an array of JSON Patch operations. Those two formats are not interchangeable. How the server applies PATCH depends on its contract; never assume PATCH is idempotent or safely retryable.

Practical note: request factories backed by traditional **java.net.HttpURLConnection** do not support PATCH like standard methods. You can use an Apache HttpClient-backed factory:

~~~java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

RestTemplate patchRestTemplate =
        new RestTemplate(new HttpComponentsClientHttpRequestFactory());
~~~

This requires a **Spring-compatible Apache HttpClient** on the classpath (for Spring 6, the HttpClient 5 generation). **Transport support for PATCH** does not mean the target API supports the method or patch format; still check for 405, 415, and other 4xx statuses.

### 5.3. DELETE: Reading Status Even When Body Is Empty

~~~java
ResponseEntity<Void> deleted = restTemplate.exchange(
        "https://api.example.com/v1/products/{id}",
        HttpMethod.DELETE,
        new HttpEntity<Void>(null, authHeaders),
        Void.class,
        Map.of("id", "SKU-42"));

int status = deleted.getStatusCode().value();
// For example, endpoint allows 204, or 202 for asynchronous processing.
~~~

Here **authHeaders** is an `HttpHeaders` configured from a trusted credential source. **202 Accepted** may mean the server only accepted the task and hasn't finished deleting yet. Do not treat 202 as a guarantee of immediate deletion. A repeated DELETE may receive `404` on the second attempt while remaining idempotent with respect to state.

### 5.4. HEAD and OPTIONS

~~~java
ResponseEntity<Void> head = restTemplate.exchange(
        "https://api.example.com/v1/files/{id}",
        HttpMethod.HEAD,
        new HttpEntity<Void>(null, authHeaders),
        Void.class,
        Map.of("id", "file-42"));

long fileSize = head.getHeaders().getContentLength();
String etag = head.getHeaders().getETag();
~~~

HEAD has no response body, though the server may return `Content-Length` describing the representation GET would send. If the value is **-1**, the size is unknown. Likewise, **OPTIONS** may return an `Allow` header, though not every server implements it under the same contract; never treat OPTIONS as security proof for granting access.

## 6. RequestEntity: When URL and HttpMethod Live in the Same Object

**RequestEntity** extends `HttpEntity` with a **URL** and **HTTP method**. It is useful when an application wants to build a complete request object and pass it to `RestTemplate`.

~~~java
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.RequestEntity;
import org.springframework.http.ResponseEntity;

URI uri = URI.create("https://api.example.com/v1/orders");

RequestEntity<CreateOrderRequest> request =
        RequestEntity.post(uri)
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", idempotencyKey)
                .body(new CreateOrderRequest("CUS-7", 100));

ResponseEntity<OrderDto> response =
        restTemplate.exchange(request, OrderDto.class);
~~~

Compared to the four-argument overload, **RequestEntity** bundles URL, method, headers, and body into one object. It also supports arbitrary methods:

~~~java
RequestEntity<PatchProductRequest> patch =
        RequestEntity.method(HttpMethod.PATCH, patchUri)
                .contentType(MediaType.valueOf(
                        "application/merge-patch+json"))
                .body(new PatchProductRequest(15L));

ResponseEntity<Void> result =
        patchRestTemplate.exchange(patch, Void.class);
~~~

**RequestEntity is not ResponseEntity.** It does not yet contain a status, response headers, or response body; those exist only once the HTTP exchange produces a response.

If a URI is built from input data, construct a **safe URI first** before passing it to **RequestEntity**; holding a URL in `RequestEntity` does not automatically validate host, scheme, port, or path encoding.

## 7. ResponseEntity: Status, Headers, and Body May Not Be Uniform

An API may return:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ORD-42
ETag: "order-v1"

{"id":"ORD-42","customerId":"CUS-7","status":"NEW"}
~~~

If the response passes through a suitable converter:

~~~java
ResponseEntity<OrderDto> response = /* exchange(...) */;

int status = response.getStatusCode().value();
URI location = response.getHeaders().getLocation();
String etag = response.getHeaders().getETag();
OrderDto order = response.getBody();
~~~

The application must inspect **status before interpreting the body**. Not all **2xx** codes mean the same thing:

| Status | Typical Meaning | Handling ResponseEntity |
| --- | --- | --- |
| **200 OK** | Representation returned. | Read DTO if `Content-Type`/body match. |
| **201 Created** | New resource created. | Read `Location`, body/`ETag` if contract provides them. |
| **202 Accepted** | Accepted for processing, possibly incomplete. | Poll status via job/status endpoint per contract. |
| **204 No Content** | Succeeded with no body. | Use **Void.class** or accept **getBody() == null**. |
| **206 Partial Content** | Returns partial resource per `Range`. | Check `Content-Range`, do not treat as complete file. |
| **304 Not Modified** | No new body, use validator/cache. | Treat as conditional response, do not parse empty DTO. |
| **3xx redirect** | Suggests next URI depending on status/`Location`. | Actual behavior depends on request factory; guard destination and credentials. |

**ResponseEntity does not guarantee the body always decodes cleanly.** If the upstream returns malformed JSON, an unexpected type, or a truncated body, `RestTemplate` can throw a read/converter exception before returning a `ResponseEntity` to the caller.

### 7.1. Why Must the Response Type Match the Format?

~~~java
ResponseEntity<ProductDto> typed =
        restTemplate.exchange(uri, HttpMethod.GET, request, ProductDto.class);

ResponseEntity<String> raw =
        restTemplate.exchange(uri, HttpMethod.GET, request, String.class);
~~~

These two statements **execute two separate HTTP calls** if run sequentially. Use **String.class** when you want to process raw text per contract; use **ProductDto.class** when a JSON converter can decode it directly. If the returned body is XML, CSV, PDF, or binary, supply an appropriate response type and message converter; you cannot pass a Java DTO and expect `RestTemplate` to translate arbitrary formats.

## 8. Generics: ParameterizedTypeReference Instead of List.class

Suppose the upstream returns a JSON list:

~~~json
[
  {"id":"SKU-1","name":"Pen","stock":20},
  {"id":"SKU-2","name":"Notebook","stock":10}
]
~~~

If you write **List.class**, element type information is lost to type erasure. For generic DTOs, use **ParameterizedTypeReference**:

~~~java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

ParameterizedTypeReference<List<ProductDto>> type =
        new ParameterizedTypeReference<List<ProductDto>>() {};

ResponseEntity<List<ProductDto>> response = restTemplate.exchange(
        "https://api.example.com/v1/products",
        HttpMethod.GET,
        new HttpEntity<Void>(null, headers),
        type);

List<ProductDto> products = response.getBody();
if (products == null) {
    products = List.of();
}
~~~

The **anonymous subclass** preserves **List&lt;ProductDto&gt;** type information for compatible converters, avoiding unexpected **List&lt;Map&gt;** results. It also works with:

~~~java
record Page<T>(List<T> items, int page, int totalPages) {}

ParameterizedTypeReference<Page<ProductDto>> pageType =
        new ParameterizedTypeReference<Page<ProductDto>>() {};

ResponseEntity<Page<ProductDto>> page = restTemplate.exchange(
        "https://api.example.com/v1/products?page={page}",
        HttpMethod.GET,
        new HttpEntity<Void>(null, headers),
        pageType,
        Map.of("page", 0));
~~~

**Important:** a generic type token only tells the converter the expected structure; it does not guarantee full validation of upstream data. The application still must verify required fields, enums, item counts, size bounds, and business rules.

## 9. URI Templates, Path Variables, and Trust Boundaries

RestTemplate supports **String template** URLs:

~~~java
ResponseEntity<ProductDto> response = restTemplate.exchange(
        "https://api.example.com/v1/products/{id}",
        HttpMethod.GET,
        entity,
        ProductDto.class,
        Map.of("id", productId));
~~~

However, encoding of **/**, **%**, **?**, **#**, Unicode, or already percent-encoded data depends on **UriTemplateHandler** and the encoding mode. A raw ID like **SKU/42** must not accidentally become two path segments, nor should already-encoded data be double-encoded. If the API has a strict ID contract, **validate** it before building the URI.

For consistent control, use **DefaultUriBuilderFactory** with an explicit encoding mode:

~~~java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.DefaultUriBuilderFactory;

DefaultUriBuilderFactory factory =
        new DefaultUriBuilderFactory("https://api.example.com");
factory.setEncodingMode(
        DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

URI productUri = factory
        .uriString("/v1/products/{id}")
        .build(Map.of("id", productId));

ResponseEntity<ProductDto> response = restTemplate.exchange(
        productUri,
        HttpMethod.GET,
        entity,
        ProductDto.class);
~~~

**TEMPLATE_AND_VALUES** mode separates the URI template from expansion values; for raw path variables, reserved characters can be encoded to keep the value as data. When using the **URI** overload, `RestTemplate` treats the URI as already constructed and does not re-run template expansion as the `String` overload does.

Safety principles:

1. **Base URL** is trusted per-upstream configuration; users supply only data such as IDs, filters, or pagination.
2. **Do not pass arbitrary full URLs** to `RestTemplate` when business logic only needs an ID. If unavoidable, enforce SSRF defenses and IP/redirect checks at the connection layer.
3. **Never concatenate IDs directly into URLs** if they can contain URI delimiters; use templates/builders and encode at the right layer only.
4. **Test encoded slashes** against the real upstream/proxy; not every router permits **%2F** inside a single path segment.
5. **Verify the target host on every redirect** if authority can change, especially before sending `Authorization`/`Cookie`.

Example check on a built URI:

~~~java
if (!"https".equalsIgnoreCase(productUri.getScheme())
        || !"api.example.com".equalsIgnoreCase(productUri.getHost())) {
    throw new IllegalArgumentException("Unexpected upstream destination");
}
~~~

This check only illustrates a URI allowlist and is **insufficient** to protect a system accepting dynamic URLs against DNS rebinding/SSRF. Actual resolved IP addresses and egress network policies must be enforced separately whenever destinations are not fixed.

## 10. HTTP Errors and Transport Errors: Why exchange Might Not Return ResponseEntity

**RestTemplate** typically uses **DefaultResponseErrorHandler**. By default, **4xx** and **5xx** responses are treated as errors, so **exchange** usually throws an exception instead of returning a normal **ResponseEntity&lt;T&gt;**.

| Upstream Outcome | Typical Behavior |
| --- | --- |
| **200/201/204** | Returns `ResponseEntity` with status, headers, and body if present. |
| **304/3xx** | Depends on transport/redirect policy; do not blindly assume a success DTO. |
| **400/401/404/409/412/429** | **HttpClientErrorException** or subclass of **RestClientResponseException**. |
| **500/502/503/504** | **HttpServerErrorException** or subclass. |
| DNS/TCP/TLS/connect/read timeout | Typically **ResourceAccessException** wrapping the underlying transport cause; **no HTTP status**. |
| Converter/JSON parse error | Read/conversion exception; should not automatically retry like HTTP 503. |

Clear error-handling example:

~~~java
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

try {
    ResponseEntity<ProductDto> result = restTemplate.exchange(
            productUri,
            HttpMethod.GET,
            entity,
            ProductDto.class);

    ProductDto product = result.getBody();
    // Validate status/body and return business result.

} catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    HttpHeaders responseHeaders = ex.getResponseHeaders();
    String retryAfter = responseHeaders == null
            ? null
            : responseHeaders.getFirst("Retry-After");

    // Map 401/404/409/429/503... per contract.
    // Do not log sensitive bodies or retry all 4xx/5xx blindly.
    throw new UpstreamHttpException(status, retryAfter, ex);

} catch (ResourceAccessException ex) {
    // Error during I/O send/receive: DNS, connect, TLS, timeout...
    throw new UpstreamTransportException(ex);
}
~~~

Here **UpstreamHttpException** and **UpstreamTransportException** are application-defined business exceptions. Never write a generic `catch (Exception)` that turns every failure into HTTP 503 or retries infinitely.

**RestClientResponseException** stores error response details (status, headers, and possibly body). Bound error body sizes and omit credentials/PII from logs. A `429` response may carry **Retry-After**, yet that hint does not authorize retrying non-idempotent POSTs.

### 10.1. What If You Want 4xx/5xx Statuses Inside ResponseEntity?

You can configure a custom **ResponseErrorHandler** that avoids throwing for statuses the application wishes to inspect. However, this is a **policy change on RestTemplate** that can affect every endpoint sharing that client, so it must be designed explicitly and tested. Never disable all error handling merely to avoid writing `catch` blocks.

In most existing integrations, it is more maintainable to keep the default, catch **RestClientResponseException**, and standardize the gateway's error model. Choosing to return all statuses as values requires explicit specification and verifying whether converters can read error bodies.

### 10.2. Retrying by Status and Method

| Error | Handling Guidance |
| --- | --- |
| **408** | Server timed out waiting for complete request; consider retrying GET or safe methods per contract. |
| **429** | Parse `Retry-After`; apply rate limiting, backoff/jitter, no immediate retry. |
| **502/503/504** | Bounded retry when transient and operation is idempotent; enforce deadline. |
| **500** | Do not retry all cases by default; may repeat due to payload or server bug. |
| **401/403/400/404** | Usually resolve auth/permissions/input/resource; do not retry identically. |
| **409/412** | State/version conflict; read fresh state or adjust business action. |
| **Client timeout with no response** | Uncertain whether server committed; especially dangerous for POST. |

For write operations, an **idempotency key** or status reconciliation matters more than HTTP status alone. If `RestTemplate` is retried via an interceptor or retry library, ensure the request body is identically replayable and **total retry duration never exceeds the deadline**.

## 11. ClientHttpRequestFactory Determines PATCH, Timeouts, Pooling, and Redirects

**RestTemplate** is a high-level synchronous API. It does not determine every HTTP wire-protocol detail itself; behavior depends on **ClientHttpRequestFactory**.

| Factory / Transport | Capabilities & Notes |
| --- | --- |
| **SimpleClientHttpRequestFactory** | Uses traditional JDK HTTP API; easy basic setup but lacks features like PATCH. |
| **HttpComponentsClientHttpRequestFactory** | Uses Apache HttpClient; suitable for PATCH, pooling, and deeper transport customization. |
| **Other request factories** | Timeout, redirect, streaming, TLS, and proxy behaviors differ; verify against Spring version and actual implementation. |

Simple timeout configuration example:

~~~java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(2_000);
factory.setReadTimeout(5_000);

RestTemplate restTemplate = new RestTemplate(factory);
~~~

This uses the simple request factory for GET/POST/PUT and should not be used for PATCH if the transport lacks support. **Connect timeout** and **read timeout** do not necessarily cover DNS, pool wait, body streaming, and application-level retries. When using Apache HttpClient, configure **connection request timeout**, connect timeout, response timeout, and pool bounds matching its version.

### 11.1. RestTemplate Is Synchronous, Not One Connection per Request

One `RestTemplate` can be reused and share a request factory/pool. **exchange** blocks the calling thread until `RestTemplate` finishes processing, while the underlying transport can reuse connections across multiple exchanges.

Do not create a brand-new `RestTemplate` with a new factory/pool for every request. Conversely, if a single `RestTemplate` serves multiple upstreams with differing credentials and TLS policies, shared configuration becomes hard to govern. Organize **separate gateways per upstream**, keeping `RestTemplate` and transport configurations consistent.

**RestTemplate** is usually shared once configured; avoid mutating interceptors, `errorHandler`, or `messageConverters` while threads are actively using it.

### 11.2. Redirects and Authentication Must Follow Policy

Servers may return **301, 302, 303, 307, 308** with a **Location** header. Whether the client follows redirects automatically depends on the request factory/transport and HTTP method. If the new URI crosses origins, never forward `Authorization`, `Cookie`, or body solely because `Location` is present.

To **validate target hosts per hop**, usually disable auto-follow at the transport level and validate the new URI (scheme, host, port, path, egress) before issuing the next request. Checking only the final `ResponseEntity` from `exchange` cannot stop a request already dispatched to an unintended host.

### 11.3. Streaming and Body Sizes

Small JSON DTOs work nicely with message converters; very large request/response bodies can introduce buffering in converters, interceptors, or factories. **ResponseEntity&lt;byte[]&gt;** loads everything into memory and risks heap spikes. For large files and controlled streaming, choose an appropriate API/transport; in some cases use **RestTemplate.execute(...)** with a response extractor and streaming body handling, or move to a suitable client such as `WebClient`.

Never manually set **Content-Length** to `String.length()`. HTTP transport/serializers must rely on actual encoded byte length; servers/proxies may reject chunked bodies if they require a known content length.

## 12. Interceptors, Logging, and Observing an exchange

**ClientHttpRequestInterceptor** can attach headers/tracing and observe requests at the RestTemplate layer:

~~~java
import org.springframework.http.client.ClientHttpRequestInterceptor;

ClientHttpRequestInterceptor correlation = (request, body, execution) -> {
    request.getHeaders().set("X-Client-Id", "integration-catalog");
    return execution.execute(request, body);
};

restTemplate.getInterceptors().add(correlation);
~~~

Create/configure interceptors **before** `RestTemplate` is used concurrently. If an interceptor reads or buffers the entire request/response body for logging, it can break streaming, increase memory usage, or leak data. Never log **Authorization**, Cookies, API keys, full signed URLs, or sensitive payloads.

Useful observability signals:

| Signal | Purpose |
| --- | --- |
| **Upstream name + route template + HTTP method** | Group endpoints without exploding metric cardinality per ID. |
| **Final status and exception class** | Distinguish 429/503 from connect timeouts or JSON parse errors. |
| **Elapsed time** | Captures transport, serialization/deserialization, and possibly gateway retries. |
| **Connection/pool wait** | Detect connection exhaustion or queued requests. |
| **Retry count and Retry-After applied** | Detect retry storms and quota adherence. |
| **Upstream correlation/request ID** | Correlate logs across systems. |
| **Response size, codec failure** | Spot oversized payloads, truncated/missing bodies, format mismatches. |

When instrumenting at the **logical request** level, distinguish a single exchange's latency from the entire retry/redirect chain. Never treat transport-level exchange success counts as business completions if validation or status checks remain.

## 13. Testing exchange with MockRestServiceServer

**MockRestServiceServer** from **spring-test** attaches to a `RestTemplate` to assert expected URI, method, headers, body, and return simulated responses. It tests **RestTemplate + HttpMessageConverter + gateway code** without real network calls.

JUnit 5 example for Spring 6:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

class ProductGatewayTest {
    record ProductDto(String id, String name) {}

    @Test
    void getWithHeadersAndDecodeResponse() {
        RestTemplate client = new RestTemplate();
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(client).build();

        server.expect(requestTo(
                    "https://api.example.com/v1/products/SKU-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("Accept", "application/json"))
                .andRespond(withSuccess(
                        "{\"id\":\"SKU-42\",\"name\":\"Notebook\"}",
                        MediaType.APPLICATION_JSON));

        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        HttpEntity<Void> entity = new HttpEntity<>(null, headers);

        ResponseEntity<ProductDto> result = client.exchange(
                "https://api.example.com/v1/products/{id}",
                HttpMethod.GET,
                entity,
                ProductDto.class,
                Map.of("id", "SKU-42"));

        assertEquals(200, result.getStatusCode().value());
        assertNotNull(result.getBody());
        assertEquals("SKU-42", result.getBody().id());
        server.verify();
    }
}
~~~

If the test environment lacks an appropriate JSON converter, DTO deserialization fails; supply Jackson/message converters matching the application's dependencies. **MockRestServiceServer does not run over real sockets/TLS/networks** and typically replaces the request factory with a mock. Therefore it **does not prove connect/read timeouts, pooling, PATCH support, or redirect behavior of the production request factory**.

### 13.1. Which Branches Should Be Tested?

| Scenario | What to Verify |
| --- | --- |
| GET 200 JSON | URL, method, `Accept`, `Authorization` (no token logged), DTO, and status. |
| POST 201 + Location | Request body/`Content-Type`, `Location`, DTO, `Idempotency-Key`. |
| PUT 204 | Does not parse empty body; status and `If-Match` correct. |
| PATCH | Exact HTTP method, patch `Content-Type`; also test with a PATCH-capable transport. |
| DELETE 202/204 | Distinguishes accepted from completed; does not require a body when absent. |
| HEAD | `Content-Length`/`ETag` headers, does not attempt to read body. |
| List&lt;ProductDto&gt; | `ParameterizedTypeReference` decodes proper element types. |
| HTTP 400/401/404/409 | Error handler throws expected exception, gateway maps business error. |
| HTTP 429 + Retry-After | No immediate retry; parses hint and enforces retry limit. |
| HTTP 502/503/504 | Retries only if policy/method permits; total deadline not exceeded. |
| Malformed JSON or unexpected Content-Type | Separate decode error, not misclassified as HTTP 503. |
| URL with slash, `%`, Unicode in ID | Encoded URI preserves template and host without dropping path prefix. |
| Duplicate headers or cross-origin token | Never copies credentials to another host. |
| Large/interrupted response body | Transport/streaming layer reports error, does not treat HTTP 200 as complete download. |

### 13.2. Testing 429 Errors in Spring

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;

import org.springframework.http.HttpStatus;
import org.springframework.web.client.HttpClientErrorException;

server.expect(requestTo("https://api.example.com/v1/products"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withStatus(HttpStatus.TOO_MANY_REQUESTS)
                .header("Retry-After", "30"));

HttpClientErrorException ex = assertThrows(
        HttpClientErrorException.class,
        () -> client.exchange(
                "https://api.example.com/v1/products",
                HttpMethod.GET,
                new HttpEntity<Void>(null, new HttpHeaders()),
                String.class));

assertEquals(429, ex.getStatusCode().value());
assertEquals("30", ex.getResponseHeaders().getFirst("Retry-After"));
server.verify();
~~~

This is an **additional test snippet** assuming `server` and `client` were already initialized in the test. Do not chain it immediately after the GET 200 test if `server` was already verified or holds different expectations without resetting. Point of the test: **exchange does not return a normal ResponseEntity&lt;String&gt; when the default error handler sees 429**, yet the exception carries status/headers for policy handling.

### 13.3. Testing Real Transport for Operational Requirements

When you must verify timeouts, connection resets, multi-host redirects, PATCH, or TLS, use a socket-backed mock HTTP server like **MockWebServer/WireMock** configured with a **production-like ClientHttpRequestFactory**. Test sending `200` then cutting the body, slow `503` responses, long `429 Retry-After`, `204` bodyless responses, and redirects to forbidden hosts.

Inspecting only the final `ResponseEntity` cannot prove a request was never sent to a host outside the allowlist. For redirect/SSRF tests, count requests received by the disallowed host and assert **zero**.

## 14. Example Design of a Production-Style Integration Gateway

A gateway exposes a clean business API, hiding `RestTemplate` from calling services:

~~~java
import java.net.URI;
import java.util.List;
import java.util.Map;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.util.DefaultUriBuilderFactory;

public final class ProductGateway {
    public record ProductDto(String id, String name, long stock) {}

    private final RestTemplate client;
    private final DefaultUriBuilderFactory uriFactory;

    public ProductGateway(RestTemplate client) {
        this.client = client;
        this.uriFactory =
                new DefaultUriBuilderFactory("https://api.example.com");
        this.uriFactory.setEncodingMode(
                DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);
    }

    public ProductDto findOne(String rawId, String bearerToken) {
        if (rawId == null || !rawId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid product ID");
        }
        URI uri = uriFactory.uriString("/v1/products/{id}")
                .build(Map.of("id", rawId));

        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        headers.setBearerAuth(bearerToken);

        ResponseEntity<ProductDto> result = client.exchange(
                uri, HttpMethod.GET,
                new HttpEntity<Void>(null, headers),
                ProductDto.class);

        if (!result.getStatusCode().is2xxSuccessful()
                || result.getBody() == null) {
            throw new IllegalStateException("Unexpected product response");
        }
        return result.getBody();
    }

    public List<ProductDto> findAll(String bearerToken) {
        URI uri = uriFactory.uriString("/v1/products").build();

        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        headers.setBearerAuth(bearerToken);

        ParameterizedTypeReference<List<ProductDto>> type =
                new ParameterizedTypeReference<List<ProductDto>>() {};

        ResponseEntity<List<ProductDto>> result = client.exchange(
                uri, HttpMethod.GET,
                new HttpEntity<Void>(null, headers),
                type);

        List<ProductDto> body = result.getBody();
        if (body == null) {
            throw new IllegalStateException("Missing product list");
        }
        return body;
    }
}
~~~

This example illustrates **separating the gateway from business logic**; it does not yet implement token providers, error mapping, metrics, logging, retries, deadlines, or environment-specific URL configuration. For production, inject the base URL from trusted config instead of hardcoding, obtain credentials from a managed provider, use a request factory with proper timeouts/pooling, and define an explicit exception contract for callers.

## 15. Production Checklist Before Using exchange

1. **Determine URL and method** from the API contract; never feed untrusted full URLs directly into the transport.
2. **Build HttpEntity appropriately:** headers-only for GET/DELETE, body+headers for POST/PUT/PATCH.
3. **Set Accept and Content-Type accurately:** `Accept` specifies desired response format; `Content-Type` describes the request body.
4. **Use RequestEntity when bundling URL + method + headers + body**, without confusing it with `ResponseEntity`.
5. **Choose the right responseType:** **Void.class** when no body is needed, **Class&lt;T&gt;** for a single DTO, **ParameterizedTypeReference** for generics.
6. **Interpret status/headers/body by semantics**; `201`/`202`/`204`/`206`/`304` are not interchangeable variants of `200` JSON.
7. **Account for the default error handler:** 4xx/5xx usually throw **RestClientResponseException**; transport timeouts are a separate category.
8. **Do not auto-retry every failure:** consider `408`/`429`/`5xx`, `Retry-After`, idempotency, body replayability, deadlines, and rate limits.
9. **Pick an appropriate ClientHttpRequestFactory:** PATCH, timeouts, pools, TLS, proxies, and redirects must all be tested.
10. **Finish configuring RestTemplate before sharing**; avoid mutating converters/interceptors across concurrent requests.
11. **Do not buffer/log unbounded bodies**; enforce request/response limits and protect credentials and personal data.
12. **Test at two layers:** `MockRestServiceServer` for Spring semantics and a socket-backed server for transport/network behavior.

**Key takeaway:** **exchange** is RestTemplate's flexible method because it combines **URL + HttpMethod + HttpEntity + response type** and returns **ResponseEntity**. Using these classes properly enforces tight control over headers, bodies, and statuses; yet true integration reliability also comes from **safe URIs, error mapping, idempotency, timeouts, request factories, pooling, observability, and network fault testing**.

### References

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestTemplate, RestClient, converters, error handling.
- [Spring Framework — RestTemplate API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestTemplate.html) — exchange overloads and HTTP methods.
- [Spring Framework — HttpEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/HttpEntity.html) — request or response headers/body.
- [Spring Framework — RequestEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/RequestEntity.html) — method, URL, headers, body.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html) — status, headers, and body.
- [Spring Framework — ParameterizedTypeReference](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/ParameterizedTypeReference.html) — preserving generic types at runtime.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — testing REST clients without real networking.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — methods, statuses, conditional requests, retries, and idempotency.
