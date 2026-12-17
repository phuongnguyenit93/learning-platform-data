# retrieve, body, toEntity, and toBodilessEntity in Spring RestClient

## 1. Context and objectives

When integrating a REST API, business code typically needs one of three outcomes:

- **Data** from the body: loading a product, reading order details, or retrieving a list.
- **Data alongside HTTP metadata**: getting status, ETag, Location, rate-limit headers, or cache information.
- **Only the HTTP outcome**: calling DELETE, updating a resource without returning a representation, or checking HEAD.

Spring `RestClient` provides a fluent interface to express these needs. The three terminal operations `retrieve().body(...)`, `retrieve().toEntity(...)`, and `retrieve().toBodilessEntity()` are closely related, yet **differ in return type and intended purpose**. Choosing the wrong one can cause the client to miss status/headers, misinterpret an empty body as an error, or write redundant logic.

This lesson belongs to the **Spring RestClient** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, supporting the goal of designing reliable HTTP clients for service integration: from URIs, HTTP methods, headers, and responses to authentication, timeouts, retries, connection management, error handling, observability, and abnormal network testing. Examples use Java 17, Spring Framework 6.1+, and common APIs in Spring Boot 3.2+. For projects on other Spring versions, consult the exact version's Javadoc before copying code.

**After this lesson**, you will be able to:

1. Explain the role of `retrieve()` and why choosing one terminal operation is mandatory.
2. Choose properly between `body`, `toEntity`, and `toBodilessEntity` according to the API contract.
3. Handle DTOs, generic collections, 201/202/204 responses, HTTP headers, and empty bodies.
4. Distinguish HTTP status errors from deserialization/body errors and transport errors.
5. Design appropriate status handlers, timeouts, telemetry, and tests for each result type.

## 2. RestClient is a synchronous HTTP client with a fluent API

`RestClient` is a **synchronous** HTTP abstraction in Spring Framework; requests execute through a `ClientHttpRequestFactory` and its corresponding HTTP transport. The fluent interface makes the HTTP method, URI, headers, body, and response reading explicit in code.

Example of initializing a reusable client:

```java
RestClient catalogClient = RestClient.builder()
    .baseUrl("https://catalog.example")
    .defaultHeader(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
    .build();
```

A basic GET:

```java
BookDto book = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .body(BookDto.class);
```

Key concepts:

| Component | Role |
|---|---|
| `get()`, `post()`, `put()`, `delete()`... | Selects the HTTP method |
| `uri(...)` | Specifies the resource, using URI templates and parameter encoding |
| `header(...)`, `headers(...)`, `accept(...)` | Configures request headers |
| `contentType(...)` | Formats the outgoing **request body** |
| `body(object)` on request spec | Sets the **request body** (typically serializing a DTO to JSON) |
| `retrieve()` | Creates a `ResponseSpec` to specify how the response is handled |
| `body(Class)` on `ResponseSpec` | Reads the **response body** into a Java object |
| `toEntity(Class)` | Retrieves a `ResponseEntity<T>` containing status, headers, and body |
| `toBodilessEntity()` | Retrieves a `ResponseEntity<Void>` containing status and headers, without reading body as an object |

**Note the two methods sharing the name `body`:** `.body(createRequest)` **before `retrieve()`** sets the outgoing payload; `.retrieve().body(BookDto.class)` reads the incoming payload. The two operations are not interchangeable.

## 3. What do retrieve() and terminal operations do?

`retrieve()` creates a `ResponseSpec` object describing how to obtain the response. **Calling `retrieve()` alone does not send the request**: to have an actual effect, a terminal operation such as `body(...)`, `toEntity(...)`, or `toBodilessEntity()` must be called.

```java
RestClient.ResponseSpec spec = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve();

// At this point, no BookDto call has been executed yet.
// Pick ONE terminal operation to execute the request:
BookDto book = spec.body(BookDto.class);
```

Do not reuse the same `ResponseSpec` to call `body(...)` and then `toEntity(...)` expecting to "keep reading" the same HTTP response. Each terminal operation represents an execution/response-consumption cycle; if both DTO and headers are needed, choose `toEntity(...)` upfront rather than reading the body and calling again.

General lifecycle:

```mermaid
flowchart TD
    A["Build RestClient request: method, URI, headers"] --> B{"Has request body?"}
    B -->|Yes| C["Serialize request body via HttpMessageConverter"]
    B -->|No| D["Request without body"]
    C --> E["retrieve() creates ResponseSpec"]
    D --> E
    E --> F{"Terminal operation"}
    F -->|"body(T)"| G["HTTP call + status handling + deserialize body"]
    F -->|"toEntity(T)"| H["HTTP call + status handling + status/headers/body"]
    F -->|"toBodilessEntity()"| I["HTTP call + status handling + status/headers"]
    G --> J["T or null if response has no body"]
    H --> K["ResponseEntity<T>"]
    I --> L["ResponseEntity<Void>"]
```

Terminal operations use the configured message converters, status handlers, and transport. Choosing a terminal operation **does not replace** connect/read timeouts, retry policies, or authentication.

## 4. Comparing the three ways to read a response

| Requirement | `body(Class<T>)` | `toEntity(Class<T>)` | `toBodilessEntity()` |
|---|---|---|---|
| Return type | `T`, may be `null` if no body | `ResponseEntity<T>` | `ResponseEntity<Void>` |
| Read body into Java object | Yes | Yes | No |
| Get HTTP status | Not via return value | Yes: `getStatusCode()` | Yes: `getStatusCode()` |
| Get response headers | Not via return value | Yes: `getHeaders()` | Yes: `getHeaders()` |
| Generic response | Has overload taking `ParameterizedTypeReference<T>` | Has overload taking `ParameterizedTypeReference<T>` | No type needed |
| Common examples | GET JSON to DTO | POST 201 + Location; GET + ETag | DELETE 204; HEAD; PUT without body |
| Default 4xx/5xx | Raises error via status handler | Raises error via status handler | Raises error via status handler |

You cannot assume `body(...)` always returns a non-null object just because the status is 2xx: `204 No Content` and certain valid responses have empty bodies. Conversely, `toEntity(...)` and `toBodilessEntity()` preserve HTTP metadata that callers need to distinguish states.

## 5. retrieve().body(...) — getting data directly

### 5.1. Reading a DTO

Suppose catalog returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"b-42","title":"Reliable HTTP","price":125000}
```

Define the DTO:

```java
record BookDto(String id, String title, BigDecimal price) {}
```

Execute GET:

```java
BookDto result = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(BookDto.class);
```

An appropriate `HttpMessageConverter` (such as the Jackson JSON converter when present and configured) is used to read `application/json` into `BookDto`. This request remains synchronous/blocking: the calling thread waits until the terminal operation finishes or errors.

**When to use:** the endpoint guarantees a representation and the business layer does not care directly about status/headers; the HTTP adapter validates the data contract and returns a typed DTO to the caller.

### 5.2. `body(String.class)` and `body(byte[].class)`

`body` does not mean "always parse JSON". The target Java type determines the converter:

```java
String rawText = catalogClient.get()
    .uri("/api/health-text")
    .retrieve()
    .body(String.class);

byte[] payload = catalogClient.get()
    .uri("/api/small-file")
    .retrieve()
    .body(byte[].class);
```

With `String.class`, the result is a string; JSON inside a string does not automatically become a DTO. With `byte[].class`, the response is typically loaded into memory. When downloading large files, choose an appropriate streaming strategy to avoid reading the entire payload into RAM just to write it to disk.

### 5.3. Generic types with `ParameterizedTypeReference`

Array-shaped JSON response:

```json
[
  {"id":"b-42","title":"Reliable HTTP","price":125000},
  {"id":"b-43","title":"Networking","price":99000}
]
```

To preserve the element type:

```java
List<BookDto> books = catalogClient.get()
    .uri("/api/books")
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(new ParameterizedTypeReference<List<BookDto>>() {});
```

Do not use `List.class` and then cast elements to `BookDto`: generic type erasure usually causes converters to produce `List<Map>`/`LinkedHashMap`. Likewise, for `PageResponse<BookDto>` or `Map<String, List<BookDto>>`, use `ParameterizedTypeReference` instead of raw types.

### 5.4. Body may be null

When the server returns `204 No Content` or a response without a body, `body(BookDto.class)` can return `null`:

```java
BookDto body = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .body(BookDto.class);

if (body == null) {
    throw new UpstreamContractException(
        "Catalog API promised a book representation");
}
```

`UpstreamContractException` is an application-defined domain exception. This pattern is only valid if the contract **promises a body**. If the API allows 204, `null` may be a valid result; in that case, `toEntity(...)` helps inspect the status before deciding.

## 6. retrieve().toEntity(...) — getting status, headers, and body

`toEntity(Class<T>)` returns `ResponseEntity<T>`. It preserves response metadata alongside the decoded content.

### 6.1. Reading ETag with a DTO

```java
ResponseEntity<BookDto> response = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .toEntity(BookDto.class);

HttpStatusCode status = response.getStatusCode();
HttpHeaders headers = response.getHeaders();
String etag = headers.getETag();
BookDto book = response.getBody();
```

When using optimistic concurrency, the application can keep the ETag from a GET response and send it back in the `If-Match` header on an update operation. The ETag is server-issued; do not fabricate or alter it when sending it back.

`ResponseEntity` is especially useful when:

- ETag/Last-Modified is needed for caching and conditional requests.
- `Location` is needed after resource creation.
- Status 200/201/202/204 is needed to pick a business branch.
- Custom headers defined by the integration contract must be read.
- HTTP details must be retained at an adapter layer before converting to a domain result.

### 6.2. POST returning 201 Created and Location

```java
record CreateBookRequest(String title, BigDecimal price) {}

CreateBookRequest command = new CreateBookRequest(
    "HTTP Client",
    new BigDecimal("125000")
);

ResponseEntity<BookDto> response = catalogClient.post()
    .uri("/api/books")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .body(command)                // Send request body
    .retrieve()
    .toEntity(BookDto.class);     // Read response metadata and body

if (response.getStatusCode().value() == 201) {
    URI createdResource = response.getHeaders().getLocation();
    BookDto created = response.getBody();
    // Persist createdResource and created per contract.
}
```

`Location` can be used to access the newly created resource per contract. However, a 201 status does not guarantee every API returns a identically structured body; if an API returns 201 + Location with an empty body, `ResponseEntity<BookDto>.getBody()` may be `null`.

**Mistake:** calling `body(BookDto.class)` and then trying to read `Location` from the DTO. `Location` is a **response header**; if needed, read it directly from `ResponseEntity` or use another response-access mechanism.

### 6.3. `toEntity` with a generic body

```java
ResponseEntity<List<BookDto>> response = catalogClient.get()
    .uri("/api/books")
    .retrieve()
    .toEntity(new ParameterizedTypeReference<List<BookDto>>() {});

List<BookDto> books = response.getBody();
String etag = response.getHeaders().getETag();
```

If an endpoint permits an empty body, interpret it based on status and contract. Do not automatically replace `null` with an empty list when the two states carry different business meanings.

### 6.4. Handling 202 Accepted

`202 Accepted` indicates the request was accepted for processing, without guaranteeing completion yet. The API may return a job ID or a `Location` to query status.

Example:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/jobs/job-8

{"jobId":"job-8","state":"QUEUED"}
```

The client can use `toEntity(JobAcceptedDto.class)` if both job info and `Location` are needed:

```java
ResponseEntity<JobAcceptedDto> accepted = catalogClient.post()
    .uri("/api/reports")
    .body(new ReportRequest("monthly"))
    .retrieve()
    .toEntity(JobAcceptedDto.class);

if (accepted.getStatusCode().value() == 202) {
    URI statusUri = accepted.getHeaders().getLocation();
    JobAcceptedDto job = accepted.getBody();
    // Only poll per workflow, backoff, and deadline defined by the API.
}
```

`JobAcceptedDto` and `ReportRequest` here are illustrative DTOs. Do not treat 202 as proof that the task has reached final completion.

## 7. retrieve().toBodilessEntity() — getting only status and headers

When the response body is not needed, use `toBodilessEntity()`:

```java
ResponseEntity<Void> response = catalogClient.delete()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .toBodilessEntity();

HttpStatusCode status = response.getStatusCode();
HttpHeaders headers = response.getHeaders();
```

No step maps a response body to a DTO in this result. Spring/transport still must finish handling the response and resources properly when the operation completes. The client should not assume ignoring the body automatically means the socket can always be reused: that also depends on the transport and pending data state.

### 7.1. DELETE 204 No Content

```http
HTTP/1.1 204 No Content
ETag: "books-list-v9"
```

If the API only needs confirmation that deletion succeeded, `ResponseEntity<Void>` is the natural choice:

```java
ResponseEntity<Void> result = catalogClient.delete()
    .uri("/api/books/{id}", id)
    .retrieve()
    .toBodilessEntity();

if (result.getStatusCode().value() != 204) {
    // Distinguish other success statuses per contract.
}
```

Some APIs may return `200` instead of `204` for DELETE; that is a contract decision. `toBodilessEntity()` does **not** coerce statuses to 204 and does **not** bypass default 4xx/5xx handling.

### 7.2. HEAD to retrieve headers

HTTP HEAD requests the server to send metadata equivalent to the corresponding GET under protocol semantics, but **without sending a response body**.

```java
ResponseEntity<Void> head = catalogClient.head()
    .uri("/api/files/{id}", "file-22")
    .retrieve()
    .toBodilessEntity();

MediaType contentType = head.getHeaders().getContentType();
long contentLength = head.getHeaders().getContentLength();
String etag = head.getHeaders().getETag();
```

`getContentLength()` may return a value indicating the header is absent; do not assume a file has size 0 merely because `Content-Length` is missing. With HEAD, statuses can still be 404, 401, 403, etc., and errors are still processed through the default status handler.

### 7.3. PUT returning no representation

```java
ResponseEntity<Void> updated = catalogClient.put()
    .uri("/api/books/{id}", "b-42")
    .contentType(MediaType.APPLICATION_JSON)
    .body(new UpdateBookRequest("Reliable HTTP, 2nd edition"))
    .retrieve()
    .toBodilessEntity();
```

The `UpdateBookRequest` DTO is application-defined. `PUT` may return a body per contract; if the server returns an important body (such as a new version), `toEntity(UpdateBookResponse.class)` is more appropriate.

### 7.4. Why not use `body(Void.class)` everywhere?

`body(Void.class)` expresses the intent not to receive a Java body, yet only yields a `Void` result and does not directly provide status/headers. `toBodilessEntity()` exposes both status and metadata. When the caller cares about status, `ResponseEntity<Void>` is clearer in intent.

## 8. Selecting a terminal operation by scenario

| Scenario | Choice | Explanation |
|---|---|---|
| GET 200 JSON DTO; metadata unimportant | `body(BookDto.class)` | Directly retrieves DTO |
| GET JSON list | `body(new ParameterizedTypeReference<List<BookDto>>() {})` | Preserves generic type |
| GET JSON + ETag | `toEntity(BookDto.class)` | Provides DTO, status, and headers |
| POST creating resource, returning 201 + Location + JSON | `toEntity(BookDto.class)` | Keeps Location and representation |
| POST returning only 201 + Location | `toBodilessEntity()` | Reads status and Location without needing a DTO |
| Background POST returning 202 + job descriptor | `toEntity(JobAcceptedDto.class)` | Reads job descriptor and headers |
| DELETE returning 204 | `toBodilessEntity()` | Does not assume a response body |
| HEAD checking metadata | `toBodilessEntity()` | Only headers are needed |
| Valid 204 and 200-with-body are two branches | `toEntity(BookDto.class)` | Distinguishes status and body |
| Streaming or reading body chunk by chunk | Consider `exchange(...)`/appropriate streaming mechanism | Terminal reading entire DTO may be unsuitable |

Decision question: **Does downstream logic need the status or response headers?** If yes, prefer `toEntity`. If no body is needed, use `toBodilessEntity`. Only use `body` when truly only the decoded value is required.

## 9. Request headers, content type, and response conversion

### 9.1. Accept and Content-Type

Two frequently confused headers:

- Request `Content-Type` describes the body the client is sending, e.g., `application/json`.
- Request `Accept` describes the response media types the caller hopes to receive, e.g., `application/json`.

```java
ResponseEntity<BookDto> result = catalogClient.post()
    .uri("/api/books")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .header("X-Correlation-Id", correlationId)
    .body(new CreateBookRequest(
        "HTTP Client", new BigDecimal("125000")))
    .retrieve()
    .toEntity(BookDto.class);
```

`HttpMessageConverter` writes the request body based on the Java type and content type, and reads the response based on the expected type and actual `Content-Type` returned by the server. `Accept` does not guarantee the server always returns the right type: the client should treat wrong content types or malformed JSON as contract violations when appropriate.

### 9.2. URI templates and encoding

```java
BookDto book = catalogClient.get()
    .uri(uriBuilder -> uriBuilder
        .path("/api/books/{id}")
        .queryParam("lang", "vi")
        .build(bookId))
    .retrieve()
    .body(BookDto.class);
```

URI templates and builders handle encoding in context. Avoid direct string concatenation with user input. If the base URL or host is controlled by external data, an allowlist is required to reduce server-side request forgery (SSRF) risk.

### 9.3. Authentication and correlation

```java
ResponseEntity<BookDto> result = catalogClient.get()
    .uri("/api/books/{id}", bookId)
    .headers(h -> {
        h.setBearerAuth(accessToken);
        h.set("X-Correlation-Id", correlationId);
    })
    .retrieve()
    .toEntity(BookDto.class);
```

In production code, tokens should be issued and refreshed via a shared auth component or interceptor rather than passed ad hoc from every call site. Do not log `Authorization`, refresh tokens, cookies, or bodies containing sensitive data. Correlation IDs support lookup; if the system uses distributed tracing, follow agreed propagation standards.

## 10. Handling HTTP statuses: both body and entity can throw errors

### 10.1. Default behavior

For `retrieve()`, Spring `RestClient` treats 4xx/5xx as errors by default, typically throwing a subtype of `RestClientException`, notably `RestClientResponseException` carrying status, headers, and readable error content. This applies to **all three terminal operations**.

The following example does not automatically return a `ResponseEntity<BookDto>` with status 404 when using the default handler:

```java
ResponseEntity<BookDto> result = catalogClient.get()
    .uri("/api/books/{id}", "missing")
    .retrieve()
    .toEntity(BookDto.class);
```

It typically throws an exception. Therefore, **`toEntity` does not mean automatically ignoring HTTP errors**. If 404 should be treated as a normal business state, decide explicitly how to map it.

### 10.2. Mapping 404 to a domain exception

```java
BookDto book = catalogClient.get()
    .uri("/api/books/{id}", bookId)
    .retrieve()
    .onStatus(
        status -> status.value() == 404,
        (request, response) -> {
            throw new BookNotFoundException(bookId);
        })
    .body(BookDto.class);
```

`BookNotFoundException` is an application-defined exception. This handler changes behavior for 404, while other error statuses can still use default handlers.

Note that 404 does not always mean "server error". It may indicate the resource genuinely does not exist, is hidden by security policy, an incorrect ID, or an obsolete route; interpret per contract.

### 10.3. Shared handler on the builder

When multiple endpoints share the same error policy, centralize configuration on `RestClient.Builder`:

```java
RestClient client = RestClient.builder()
    .baseUrl("https://catalog.example")
    .defaultStatusHandler(
        HttpStatusCode::is5xxServerError,
        (request, response) -> {
            throw new UpstreamUnavailableException(
                response.getStatusCode().value());
        })
    .build();
```

`UpstreamUnavailableException` is a custom exception. A default handler on the builder can apply broadly across all calls of the client; design ordering/precedence carefully if both per-request handlers and shared handlers exist. Do not turn every 5xx status into an unconditional retry: retries require idempotency, an attempt budget, backoff, and a deadline.

### 10.4. Reading and normalizing Problem Details

When an API returns `application/problem+json` per RFC 9457, the error body may carry `type`, `title`, `status`, `detail`, and extensions like `code`. The actual HTTP status remains the primary classification source.

Error handling example:

```java
try {
    return catalogClient.get()
        .uri("/api/books/{id}", bookId)
        .retrieve()
        .body(BookDto.class);
} catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    String requestId = ex.getResponseHeaders() == null
        ? null
        : ex.getResponseHeaders().getFirst("X-Request-Id");

    // Use stable error code from body if parseable.
    // If body is invalid, retain HTTP status and requestId.
    throw mapToCatalogException(
        status, requestId, ex.getResponseBodyAsString(), ex);
}
```

`mapToCatalogException` is an application helper and must avoid logging/exposing sensitive raw error bodies. Do not compare localized `detail` strings for business decisions; prefer stable error codes published in the API contract.

### 10.5. `exchange(...)` differs from `retrieve(...)`

`RestClient` also provides `exchange((request, response) -> ...)` for lower-level response processing. **Status handlers attached to `retrieve()` do not run automatically when using `exchange()`**; the callback must handle errors and read/release the response properly.

```java
int status = catalogClient.get()
    .uri("/api/books/{id}", bookId)
    .exchange((request, response) -> {
        HttpStatusCode code = response.getStatusCode();
        // Here the application decides directly how to handle the status.
        return code.value();
    });
```

This example only reads the status, and is not a general pattern for ignoring all response bodies. Use `exchange` when streaming, special responses, or status logic cannot be cleanly expressed by `retrieve`; if only status/headers are needed, `toBodilessEntity` is usually clearer.

## 11. Successful statuses whose bodies differ from GET 200

| Status | Typical meaning | Appropriate terminal operation |
|---|---|---|
| 200 OK | Operation completed; may have representation | `body` or `toEntity` depending on metadata need |
| 201 Created | Resource created, may have `Location` and representation | `toEntity` if body needed; `toBodilessEntity` if only metadata needed |
| 202 Accepted | Accepted for processing, completion not guaranteed yet | `toEntity(JobDto.class)` or `toBodilessEntity` per contract |
| 204 No Content | No response body | `toBodilessEntity()` if status needed; `body(T)` may be null |
| 205 Reset Content | Protocol-defined no content; client may need to reset UI | `toBodilessEntity()` |
| 206 Partial Content | Partial representation, typically with range headers | `toEntity` if `Content-Range`/`ETag` needed |
| 304 Not Modified | Used with conditional requests and caches; carries no representation body like 200 | `toBodilessEntity()` or explicitly designed cache logic |

With 304 or some 3xx codes, behavior can be affected by the **HTTP transport's redirect/caching policy** and `RestClient` configuration. Do not treat every 3xx as a 4xx/5xx error; nor automatically treat 304 as a contract-violating empty JSON body. Design conditional GETs and caching appropriately for statuses, validators, transport, and HTTP rules.

### 11.1. 204 in an endpoint with two success outcomes

Suppose an API allows 200 with a DTO when changes exist and 204 when there is no new data. Use:

```java
ResponseEntity<SyncResultDto> result = catalogClient.post()
    .uri("/api/sync")
    .retrieve()
    .toEntity(SyncResultDto.class);

if (result.getStatusCode().value() == 204) {
    return SyncOutcome.noChanges();
}

SyncResultDto dto = result.getBody();
if (dto == null) {
    throw new UpstreamContractException(
        "Expected SyncResultDto on non-empty success");
}
return SyncOutcome.updated(dto);
```

`SyncResultDto`, `SyncOutcome`, and the exception are application-defined types. The key point is that **status and body together participate in business interpretation**, rather than always assuming a 2xx response must have a DTO.

### 11.2. Requests using HEAD

For HEAD, the response body is absent by protocol definition:

```java
ResponseEntity<Void> result = catalogClient.head()
    .uri("/api/books/{id}", bookId)
    .retrieve()
    .toBodilessEntity();

String etag = result.getHeaders().getETag();
```

`ResponseEntity<Void>` expresses the intent accurately; asking for `BookDto.class` and receiving `null` only makes the logic harder to understand.

## 12. Reliability also depends on timeouts, retries, and connection lifecycle

Choosing `body` or `toEntity` does not ensure a request finishes on time. Limits must be designed at both the HTTP transport and business layers:

| Limit | What does it protect? | Notes |
|---|---|---|
| Connect timeout | Establishing a new connection | Does not bound the entire request |
| Pool-acquire timeout | Waiting for an idle connection | Configuration depends on request factory/transport |
| Response/read timeout | Waiting for response data per transport semantics | Distinct from total deadline and depends on HTTP client |
| Business deadline | Entire business operation | May cover decoding, retries, and other calls |
| Retry budget | Attempt count and total retry duration | Prevents load amplification; POST needs idempotency |
| Response size limit | Memory when reading body | `body(byte[].class)` or huge JSON can exhaust heap |

`RestClient` uses `ClientHttpRequestFactory` to choose the transport. Example with JDK HttpClient:

```java
HttpClient jdkClient = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(500))
    .build();

JdkClientHttpRequestFactory factory =
    new JdkClientHttpRequestFactory(jdkClient);
factory.setReadTimeout(Duration.ofSeconds(2));

RestClient catalogClient = RestClient.builder()
    .baseUrl("https://catalog.example")
    .requestFactory(factory)
    .build();
```

The API and semantics of `setReadTimeout` depend on the Spring/JDK version; verify with documentation and targeted delay tests. If choosing Apache HttpComponents or another transport, configure pool acquisition, connection, TLS, and response timeouts at the corresponding layer.

**Do not create a new RestClient/connection pool for each request.** Manage one or a few shared clients per upstream at startup; avoid mutating message converters/interceptors while concurrent calls are in flight.

### 12.1. Retries do not depend on the terminal operation type

- `body(...)` encountering 503 does not automatically mean it should be retried.
- `toEntity(...)` encountering 409/412 usually requires resolving state/ETag rather than retrying the same request.
- `toBodilessEntity()` sending a POST can trigger server work even without reading a response body; on timeout, server state may be indeterminate.
- 401 may allow a bounded token refresh; 403 is usually an authorization issue.
- 400/422 usually require fixing the request or data.

Retries must consider HTTP method, idempotency contract, ability to replay the request body, remaining timeout, and backoff. If a write command was already executed by the server but the response was lost, uncontrolled retries can cause duplicate transactions.

## 13. Observing outcomes and data contracts

An HTTP adapter should record:

- Upstream name, HTTP method, and route template.
- Status code/error category if a response was received.
- Transport error kind if there is **no** HTTP response (DNS/TLS/timeout/reset).
- Total call duration, attempt/retry count, and timeout budget.
- Request ID/trace ID for correlating logs and distributed traces.
- Actual `Content-Type` and contract error codes if needed to diagnose deserialization.

Do not use full URLs containing IDs, tokens, or query strings as metric labels. Avoid logging `Authorization`, cookies, or sensitive bodies. Spring's Micrometer Observation/OpenTelemetry instrumentation can be used, supplemented with adapter observations when distinguishing empty-body contracts, 202 statuses, or schema-invalid responses.

### 13.1. Distinguishing three failure categories

| Situation | Example | Issue category |
|---|---|---|
| HTTP response received, status is error | 404, 409, 422, 503 | HTTP/application contract |
| HTTP 2xx response received, content invalid | 200 + HTML instead of JSON, malformed JSON | Deserialization/contract violation |
| HTTP exchange did not complete | DNS, connect timeout, TLS failure, connection reset | Transport/network |

A catch-all `catch (Exception) { return null; }` destroys these distinctions. The client should map failures into diagnosable domain errors with clear retry decisions.

## 14. Testing each terminal operation

`MockRestServiceServer` can verify outbound requests/responses of `RestClient.Builder`. When simulating socket errors, real delays, or dropped connections, use an HTTP stub server like WireMock/MockWebServer or fault injection.

### 14.1. Testing `body(Class)`: GET JSON to DTO

```java
RestClient.Builder builder = RestClient.builder()
    .baseUrl("https://catalog.example");

MockRestServiceServer server = MockRestServiceServer
    .bindTo(builder)
    .build();

RestClient client = builder.build();

server.expect(requestTo("https://catalog.example/api/books/b-42"))
    .andExpect(method(HttpMethod.GET))
    .andRespond(withSuccess(
        "{\"id\":\"b-42\",\"title\":\"Reliable HTTP\",\"price\":125000}",
        MediaType.APPLICATION_JSON
    ));

BookDto result = client.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .body(BookDto.class);

assertNotNull(result);
assertEquals("b-42", result.id());
server.verify();
```

This test snippet omits imports and JUnit setup; `BookDto` is the DTO declared earlier. The test verifies mapping and request path, not real TLS/connect timeouts.

### 14.2. Testing `toEntity`: 201 and Location

```java
RestClient.Builder builder = RestClient.builder()
    .baseUrl("https://catalog.example");

MockRestServiceServer server = MockRestServiceServer
    .bindTo(builder)
    .build();

server.expect(requestTo("https://catalog.example/api/books"))
    .andExpect(method(HttpMethod.POST))
    .andRespond(
        withStatus(HttpStatus.CREATED)
            .location(URI.create("https://catalog.example/api/books/b-42"))
            .contentType(MediaType.APPLICATION_JSON)
            .body("""
                {"id":"b-42","title":"Reliable HTTP","price":125000}
                """)
    );

RestClient client = builder.build();

ResponseEntity<BookDto> response = client.post()
    .uri("/api/books")
    .contentType(MediaType.APPLICATION_JSON)
    .body(new CreateBookRequest(
        "Reliable HTTP", new BigDecimal("125000")))
    .retrieve()
    .toEntity(BookDto.class);

assertEquals(HttpStatus.CREATED, response.getStatusCode());
assertEquals(
    URI.create("https://catalog.example/api/books/b-42"),
    response.getHeaders().getLocation()
);
assertEquals("b-42", response.getBody().id());
server.verify();
```

To ensure the request JSON is also correct, add `content().json(...)` and `Content-Type` assertions per contract. When a 201 response has no body, asserting `response.getBody().id()` is inappropriate; tests must reflect that contract.

### 14.3. Testing `toBodilessEntity`: DELETE 204

```java
RestClient.Builder builder = RestClient.builder()
    .baseUrl("https://catalog.example");

MockRestServiceServer server = MockRestServiceServer
    .bindTo(builder)
    .build();

server.expect(requestTo("https://catalog.example/api/books/b-42"))
    .andExpect(method(HttpMethod.DELETE))
    .andRespond(withStatus(HttpStatus.NO_CONTENT));

RestClient client = builder.build();

ResponseEntity<Void> response = client.delete()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .toBodilessEntity();

assertEquals(HttpStatus.NO_CONTENT, response.getStatusCode());
assertNull(response.getBody());
server.verify();
```

### 14.4. Testing that 404 must throw an error by default

```java
RestClient.Builder builder = RestClient.builder()
    .baseUrl("https://catalog.example");

MockRestServiceServer server = MockRestServiceServer
    .bindTo(builder)
    .build();

server.expect(requestTo("https://catalog.example/api/books/missing"))
    .andRespond(withStatus(HttpStatus.NOT_FOUND));

RestClient client = builder.build();

assertThrows(RestClientResponseException.class, () ->
    client.get()
        .uri("/api/books/{id}", "missing")
        .retrieve()
        .toEntity(BookDto.class)
);

server.verify();
```

This test verifies `toEntity` does **not** automatically treat 404 as a normal `ResponseEntity<BookDto>` when using default status handling. With custom status handlers, update assertions to match the new contract.

### 14.5. Test matrix to cover

| Case | Simulated response | What to assert |
|---|---|---|
| GET valid schema JSON | 200, application/json | `body(BookDto.class)` returns proper DTO |
| Generic JSON array | 200, application/json | `body(ParameterizedTypeReference)` preserves element type |
| GET with ETag | 200, ETag + JSON | `toEntity` retains header and DTO |
| POST creating resource | 201, Location + JSON | `toEntity` keeps status, Location, body |
| POST accepted | 202, Location + job descriptor | Does not mistake 202 for completion |
| DELETE | 204 without body | `toBodilessEntity` returns status, null body |
| HEAD | 200 with headers, no body | `toBodilessEntity` extracts metadata |
| Unexpected empty body | 200 lacking promised JSON | Adapter raises contract error, does not return fake DTO |
| 404, 409, 422 | 4xx + Problem Details | Proper status handler/domain exception |
| 503 | 503 or gateway HTML | Upstream error group, bounded retry |
| Malformed JSON | 200 + invalid JSON | Clear decode error, never swallowed |
| Wrong Content-Type | 200 + text/html | Proper converter/contract error |
| Slow headers/slow body | Server with controlled delays | Transport timeouts/deadlines trigger |
| Connection reset | Server drops socket | Distinguishes transport failure from HTTP error |

Do not assert only that "an exception occurred": verify **status, exception type, body presence/absence, headers, attempt count, and elapsed time**. `MockRestServiceServer` does not fully simulate DNS, TCP, TLS, or real connection pooling, so choose appropriate network testing tools when needed.

## 15. Common RestClient usage mistakes

1. **Calling only `retrieve()` and ignoring `ResponseSpec`.** Without a terminal operation, the request is not executed.
2. **Confusing `body(requestDto)` with `retrieve().body(ResponseDto.class)`.** One writes the request, the other reads the response.
3. **Calling `body(...)` and then `toEntity(...)` on the same spec.** This is not how you re-read metadata from the same response.
4. **Using `body` when ETag or Location is needed.** Must use `toEntity` or `toBodilessEntity`.
5. **Using `toBodilessEntity` when the response body holds important data.** There will be no DTO to process.
6. **Assuming `toEntity` always returns a `ResponseEntity` even on HTTP 4xx/5xx.** Default status handling still raises errors.
7. **Using `List.class` for JSON array DTOs.** Loses generic element type; use `ParameterizedTypeReference`.
8. **Assuming every 2xx has a body.** 204/205/HEAD and other contracts allow absent bodies.
9. **Ignoring response `Content-Type`.** JSON converters cannot validate HTML/text responses violating the contract.
10. **Omitting timeouts and retry limits.** A blocking terminal operation can hold a thread longer than the SLO.
11. **Creating a new `RestClient` per request.** Hard to reuse connections, standardize auth, instrumentation, and timeouts.
12. **Logging raw bodies/`Authorization`.** Risks data leakage and increases observability costs.

## 16. Project adoption checklist

- [ ] Confirm whether the endpoint needs the body, HTTP metadata, or only status results.
- [ ] Use `body(Class)` when only the DTO is needed; `ParameterizedTypeReference` when generic types are needed.
- [ ] Use `toEntity` when status, headers, and body are needed.
- [ ] Use `toBodilessEntity` for HEAD, DELETE, and PUT/POST needing no response representation.
- [ ] Understand that `retrieve()` alone does not execute the request.
- [ ] Do not treat the same `ResponseSpec` as a multi-readable response.
- [ ] Have clear contracts for 200/201/202/204/205/304, empty bodies, and Location/ETag.
- [ ] Set `Accept`, `Content-Type`, and URI templates per API contract.
- [ ] Classify 4xx/5xx, decode errors, and transport errors separately.
- [ ] Use `onStatus` or `defaultStatusHandler` for stable error mapping.
- [ ] Do not carelessly retry POSTs or retry past the business deadline.
- [ ] Manage `RestClient`/request factory, connection pooling, and timeouts over the application lifecycle.
- [ ] Record metrics/traces without tokens, sensitive URLs, or raw bodies.
- [ ] Test all three terminal operations and responses with varying statuses/bodies.
- [ ] Use network stubs to test slow headers, slow bodies, resets, TLS, and real timeouts.

## 17. Self-check exercises

1. What type does `retrieve()` return? If you only write `client.get().uri("/books").retrieve();`, is the request sent?
2. For a GET returning 200 JSON and an ETag, why is `toEntity(BookDto.class)` better than `body(BookDto.class)`?
3. A POST returns 201 and `Location` without a body. Which terminal operation should be chosen?
4. Does `toBodilessEntity()` ignore HTTP 404 errors and return status 404 without throwing an exception? Explain the default behavior.
5. If `body(BookDto.class)` returns `null`, what scenarios could have occurred and what needs to be verified?
6. If GET returns a JSON array and you want `List<BookDto>`, should you use `List.class` or `ParameterizedTypeReference`?
7. An API returns 202 Accepted with a job ID. Why shouldn't you immediately display "task completed"?
8. How do `Content-Type` and `Accept` differ when a client POSTs JSON?
9. When should `exchange()` be used instead of `retrieve()`? Why do custom status handlers from `retrieve()` not automatically apply inside `exchange()`?
10. Design a test clearly showing that `toBodilessEntity` preserves status/headers, while `body` only returns a Java object.
11. If a POST request times out after the server already created the resource, what must be in place before retrying?
12. With `RestClient` used inside a Spring MVC application, does switching from `body` to `toEntity` make the request non-blocking?

## 18. References

- **Spring Framework — REST Clients:** `RestClient`, `retrieve`, `body`, `toEntity`, `toBodilessEntity`, default status handling, and `exchange`. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — RestClient Java API:** request spec, response spec, and status handlers by version. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html
- **Spring Framework — RestClient.ResponseSpec:** reference signatures for `body`, `toEntity`, `toBodilessEntity`. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.ResponseSpec.html
- **Spring Framework — ResponseEntity:** status, headers, typed body. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html
- **Spring Framework — HTTP Message Conversion:** converter selection rules for reading/writing JSON, String, binary, and other media types. https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html
- **Spring Framework — Testing Client Applications:** `MockRestServiceServer` for Spring HTTP clients. https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html
- **RFC 9110 — HTTP Semantics:** 200/201/202/204/205/304, HEAD, Location, ETag, and content negotiation. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** error body format suitable for error contract mapping. https://www.rfc-editor.org/rfc/rfc9457

**Key takeaway:** `retrieve()` selects response handling, while the terminal operation determines what the application receives: **`body` = data; `toEntity` = status + headers + data; `toBodilessEntity` = status + headers**. All three use synchronous HTTP transport and status handlers, so reliability still depends on the API contract, timeouts, safe retries, connection management, and testing.
