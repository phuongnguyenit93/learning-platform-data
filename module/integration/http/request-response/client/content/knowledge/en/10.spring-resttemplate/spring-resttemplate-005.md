# HttpMessageConverter and Content Conversion in Spring RestTemplate

## 1. Why Content Conversion Determines Whether an HTTP Client Is Reliable

When calling a remote service, Java applications work with DTOs such as `BookDto`, `OrderRequest`, or `ProblemDetail`, whereas HTTP transmits headers and byte streams. Between those two worlds, **`HttpMessageConverter`** is responsible for converting Java objects into HTTP request bodies and reading HTTP response bodies into the Java types requested by callers.

A call can have the exact right URL, HTTP method, timeout, and token yet still fail because:

- The request sets `Content-Type: application/json`, while the actual body is not JSON.
- The server returns `Content-Type: text/plain` even though the body is JSON, preventing a DTO converter match.
- The client requests `List<BookDto>` yet passes only `List.class`, turning elements into `Map` instead of DTOs.
- Jackson does not know how to deserialize a date/time type or property in the payload.
- URL-encoded form submissions are confused with multipart uploads.
- The client needs a detailed error response, but the error handler threw an exception before running the success-response converter.

This lesson belongs to the **Spring RestTemplate** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. In the context of designing reliable HTTP clients for service integration, we focus on selecting, configuring, and testing converters when working with URIs, headers, HTTP methods, and responses. Error handling, authentication, timeouts, retries, and connection management are cross-referenced wherever they affect bodies and API contracts.

**Learning outcomes:** after this lesson, you can explain the request/response conversion flow, distinguish `Accept` from `Content-Type`, choose converters for JSON, text, bytes, forms, and multipart, use generic types safely, customize Jackson without breaking shared configs, and test responses with unexpected content types.

> Technical scope: examples use Java 17, Spring Framework 6.x, and Spring Boot 3.x where Boot is mentioned. Exact class names, defaults, or packages may vary across versions; verify against the APIs used by your project. `RestTemplate` operates synchronously; converters do not make it non-blocking.

## 2. Where HttpMessageConverter Sits in the Call Lifecycle

```mermaid
flowchart TD
    A["Service calls RestTemplate"] --> B["Build URI, headers, HttpEntity"]
    B --> C["Select converter able to write Java type / media type"]
    C --> D["Serialize request body to bytes"]
    D --> E["ClientHttpRequestFactory sends HTTP"]
    E --> F["Receive status, headers, response body"]
    F --> G{"ResponseErrorHandler evaluates status"}
    G -->|"4xx/5xx treated as error"| H["Throw exception storing error details"]
    G -->|"Proceed"| I{"Body present and matching target type?"}
    I -->|"Yes"| J["Select converter to read body"]
    J --> K["Deserialize into DTO, String, byte[]..."]
    I -->|"No body"| L["Body result may be null"]
    H --> M["Adapter maps domain error"]
    K --> N["Service processes data"]
    L --> N
```

Each component has a distinct role:

| Component | Responsibility |
|---|---|
| `RestTemplate` | Coordinates HTTP method, URI, request/response extraction, and error handling |
| `HttpMessageConverter<T>` | Reads/writes the **body** between Java objects and HTTP payloads |
| `ClientHttpRequestFactory` | Provides HTTP transport; manages connections and timeouts depending on implementation |
| `ClientHttpRequestInterceptor` | Intercepts requests/responses, typically for auth, tracing, logging |
| `ResponseErrorHandler` | Decides which statuses are errors and how to report them |
| Underlying Jackson/codec | Parses/serializes JSON, XML, etc. per converter configuration |

**HttpMessageConverter does not** configure timeouts, retries, connection pools, or HTTP status policies. Nor does it determine the final URI. A production system must coordinate all these layers properly.

For responses, many `RestTemplate` operations check status via the error handler before decoding into a success DTO. With the default error handler, 4xx/5xx typically throws an exception containing raw status/headers/body.

## 3. Contract of HttpMessageConverter

The `org.springframework.http.converter.HttpMessageConverter<T>` interface defines these core operations:

- `canRead(Class<?> clazz, MediaType mediaType)`: can this converter read the response body into that Java type for this media type?
- `canWrite(Class<?> clazz, MediaType mediaType)`: can this converter write the Java object into a body with this media type?
- `getSupportedMediaTypes()`: media types advertised as supported by the converter.
- `read(...)`: reads an HTTP body into a Java object.
- `write(...)`: writes a Java object out to an HTTP body.

Some implementations also support generic types via `GenericHttpMessageConverter` or related extensions. This matters for `List<BookDto>`, `Map<String, BookDto>`, and nested types.

### 3.1. Converter Selection Works in Both Directions

When **sending a request with a body**, Spring uses the object type, configured media type, and registered converters to find one capable of writing; typically it tests converters in list order. The chosen converter writes the bytes and sets the relevant `Content-Type` header if absent.

When **reading a response**, Spring inspects the caller's requested result type and the response's `Content-Type` media type to select a matching reader. For generic results, full type metadata is supplied when the call supports `ParameterizedTypeReference`.

```mermaid
flowchart LR
    A["Java object + request Content-Type"] --> B{"converter.canWrite(...)"}
    B -->|Match| C["HTTP request body bytes"]
    D["HTTP response Content-Type + Java target type"] --> E{"converter.canRead(...)"}
    E -->|Match| F["Java DTO / collection / String"]
    B -->|None matches| G["Request conversion failure"]
    E -->|None matches| H["Response conversion failure"]
```

Not every converter supports both reading and writing for every media type. **Converter ordering matters** when multiple converters handle overlapping Java/media types. Placing an overly broad converter at the front of the list can shadow standard converters.

### 3.2. Accept Differs from Content-Type

| Header | Description | Example |
|---|---|---|
| `Content-Type` in **request** | Media type of the body the client **is sending** | `application/json`, `application/x-www-form-urlencoded` |
| `Accept` in **request** | Response media types the client **wants to receive** | `application/json`, `application/problem+json` |
| `Content-Type` in **response** | Media type of the body the server **returned** | `application/json; charset=UTF-8` |
| `Content-Encoding` | Content encoding such as HTTP compression, distinct from JSON/XML converters | `gzip` |

**Example:** To POST JSON yet receive plain text, a request can set `Content-Type: application/json` and `Accept: text/plain`. There is no rule requiring the two headers to match.

If the server ignores `Accept` and returns another media type, the outcome depends on the target Java type and registered converters; the client must handle mismatches per contract. HTTP codes `406 Not Acceptable` and `415 Unsupported Media Type` relate directly to content negotiation, though you cannot pinpoint the exact cause from the client side without inspecting the response and contract.

## 4. Common Converters in RestTemplate

`RestTemplate` registers a baseline set of converters by default; JSON/XML/JAXB converters are added **when corresponding dependencies are on the classpath**. Spring Boot may auto-configure additional ones via builders and customizers. Therefore, do not assume every application has an identical converter list.

| Converter | Common Data Types | Common Media Types | Notes |
|---|---|---|---|
| `ByteArrayHttpMessageConverter` | `byte[]` | `application/octet-stream` and matching byte types | Reads/writes raw bytes directly; enforce size limits in caller |
| `StringHttpMessageConverter` | `String` | `text/plain`; may accept broad media types | Reads/writes text; does not parse JSON into DTOs |
| `ResourceHttpMessageConverter` | `Resource` | Files/resources per contract | Useful when working with `Resource` abstractions |
| `FormHttpMessageConverter` | `MultiValueMap` | `application/x-www-form-urlencoded`, `multipart/form-data` when writing appropriately | Encodes form fields and parts |
| `AllEncompassingFormHttpMessageConverter` | Form and multipart | Form and multipart | Can leverage JSON/XML converters per part when dependencies exist |
| `MappingJackson2HttpMessageConverter` | DTOs, collections, maps | `application/json`, `application/*+json` | Uses Jackson, subject to classpath/configuration |
| XML/JAXB converters | POJO/XML or JAXB objects | `application/xml`, `text/xml` depending on converter | Requires appropriate XML dependencies and contract |

Example inspecting the **actual** list in an application:

```java
RestTemplate template = new RestTemplate();

for (HttpMessageConverter<?> converter : template.getMessageConverters()) {
    System.out.println(
        converter.getClass().getSimpleName() + " -> "
            + converter.getSupportedMediaTypes()
    );
}
```

This list helps diagnose why JSON parsing failed or why an unexpected converter ran. When an application configures multiple `RestTemplate` instances differently, inspect the exact instance executing the request.

### 4.1. Converters Are Selected by Target Type, Not Just JSON Payload

Suppose the server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"b-42","title":"Reliable HTTP"}
```

These two calls behave differently:

```java
BookDto book = template.getForObject(
    "https://catalog.example/books/{id}",
    BookDto.class, "b-42"
);

String raw = template.getForObject(
    "https://catalog.example/books/{id}",
    String.class, "b-42"
);
```

With `BookDto.class`, the JSON converter decodes the object. With `String.class`, the text converter reads the JSON payload as a **raw string** without converting it to `BookDto`. A transport-valid result can still violate business-code expectations.

## 5. Reading JSON from Responses into DTOs

### 5.1. Defining DTOs and Simple GET

Example using a Java record:

```java
public record BookDto(String id, String title, BigDecimal price) {}
```

Call:

```java
RestTemplate template = new RestTemplate();

BookDto book = template.getForObject(
    "https://catalog.example/api/books/{id}",
    BookDto.class,
    "b-42"
);

if (book == null) {
    throw new IllegalStateException("Upstream response has no body");
}
```

`getForObject` fits small, simple responses where status/headers aren't needed. `null` can occur when the body is empty or absent; handling must follow the endpoint contract. Not every successful response contains JSON.

### 5.2. GET with Accept and Metadata Inspection

When headers, status, and typed body are needed:

```java
HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.set("X-Correlation-Id", correlationId);

HttpEntity<Void> entity = new HttpEntity<>(headers);

ResponseEntity<BookDto> response = template.exchange(
    "https://catalog.example/api/books/{id}",
    HttpMethod.GET,
    entity,
    BookDto.class,
    "b-42"
);

HttpStatusCode status = response.getStatusCode();
String etag = response.getHeaders().getETag();
BookDto body = response.getBody();
```

`HttpEntity` holds outgoing headers and body (here empty); `ResponseEntity` adds status and response headers. Never use `Content-Type` on a GET request as a substitute for `Accept`.

### 5.3. JSON Arrays and ParameterizedTypeReference

With a JSON array:

```json
[
  {"id":"b-42","title":"Reliable HTTP","price":12.5},
  {"id":"b-43","title":"Networking","price":18.0}
]
```

If called with `List.class`, Java's generic type is erased at runtime and elements typically become `LinkedHashMap` (depending on the converter). Avoid casting individual elements to `BookDto`.

Instead, use `ParameterizedTypeReference`:

```java
ParameterizedTypeReference<List<BookDto>> bookListType =
    new ParameterizedTypeReference<>() {};

ResponseEntity<List<BookDto>> response = template.exchange(
    "https://catalog.example/api/books",
    HttpMethod.GET,
    HttpEntity.EMPTY,
    bookListType
);

List<BookDto> books = response.getBody();
if (books == null) {
    books = List.of();
}
```

Here `List.of()` is only an example policy for an absent body; for APIs guaranteeing a JSON array, an absent body should raise a contract error instead of silently turning into an empty list. `ParameterizedTypeReference` is equally useful for `ApiPage<BookDto>` or `Map<String, List<BookDto>>`.

### 5.4. JSON Deserialization and Out-of-Contract Data

Common issues:

- JSON field names differ from Java field names, requiring `@JsonProperty` or a naming strategy.
- ISO-8601 date/times require appropriate Jackson modules/configuration, especially for `java.time`.
- JSON `null` differs from an omitted field; business logic may need to distinguish them.
- Monetary amounts require `BigDecimal` instead of `double` when decimal precision matters.
- Unknown properties: ignore vs. reject policies must be consistent to avoid masking schema changes.
- Polymorphic objects, new enum constants, or missing required fields can trigger parse/validation failures.

These are fundamentally **data contract mismatches**, not TCP/HTTP failures. Retrying the exact same request rarely fixes them.

## 6. Sending JSON from Java Objects

### 6.1. POSTing a DTO as JSON

```java
public record CreateBookRequest(String title, BigDecimal price) {}

CreateBookRequest payload =
    new CreateBookRequest("HTTP Client", new BigDecimal("25.90"));

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));

HttpEntity<CreateBookRequest> entity =
    new HttpEntity<>(payload, headers);

ResponseEntity<BookDto> response = template.exchange(
    "https://catalog.example/api/books",
    HttpMethod.POST,
    entity,
    BookDto.class
);

BookDto created = response.getBody();
URI location = response.getHeaders().getLocation();
```

When writing the request, the matching Jackson converter serializes `CreateBookRequest` to JSON. When reading the response, the JSON converter parses the response body into `BookDto`. Both directions may share a converter while making independent type and media-type choices.

The server may return `201 Created` with `Location`, `200`, `202`, or `204` depending on contract. On a bodyless `204`, `created` can be `null`; do not assume the server always returns JSON just because the client sent JSON.

### 6.2. Be Careful Sending a String with application/json

An easily misunderstood case:

```java
String payload = "{\"title\":\"HTTP Client\"}";

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);

HttpEntity<String> entity = new HttpEntity<>(payload, headers);
template.postForEntity(url, entity, Void.class);
```

`StringHttpMessageConverter` can match `String` and write the raw string directly to the body. It does **not** necessarily serialize the string as a quoted, escaped JSON string literal as you might expect. If you pass an invalid JSON string with `application/json`, the header misrepresents the body.

**Rule:** pass DTOs when you want the serializer to generate JSON; send raw JSON `String` only when you explicitly manage formatting/encoding and validate the payload.

## 7. Reading and Writing Non-JSON Formats

### 7.1. Plain Text

```java
HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.TEXT_PLAIN));

ResponseEntity<String> response = template.exchange(
    "https://catalog.example/api/status",
    HttpMethod.GET,
    new HttpEntity<>(headers),
    String.class
);

String statusText = response.getBody();
```

`StringHttpMessageConverter` converts the body to a Java `String`. Text encoding depends on the response's charset and converter configuration; do not assume every service returns UTF-8 when charset is omitted. For critical text payloads, standardize charset in the contract and test non-ASCII/Unicode characters.

### 7.2. Binary Data

```java
HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.APPLICATION_OCTET_STREAM));

ResponseEntity<byte[]> response = template.exchange(
    "https://files.example/api/export/{id}",
    HttpMethod.GET,
    new HttpEntity<>(headers),
    byte[].class,
    exportId
);

byte[] bytes = response.getBody();
```

`ByteArrayHttpMessageConverter` loads the entire body into memory. Use only when sizes are known to be small or bounded. For large files, consider `RestTemplate.execute(...)` and consume `ClientHttpResponse.getBody()` as a stream inside the callback, or use a streaming-oriented client.

Conceptual pattern for **streaming while the response stays open**:

```java
template.execute(
    "https://files.example/api/export/{id}",
    HttpMethod.GET,
    request -> request.getHeaders()
        .setAccept(List.of(MediaType.APPLICATION_OCTET_STREAM)),
    response -> {
        try (InputStream in = response.getBody();
             OutputStream out = Files.newOutputStream(destination)) {
            in.transferTo(out);
        }
        return null;
    },
    exportId
);
```

This illustrative code omits status checks, size bounds, and rollback of failed partial files. In `RestTemplate`, the response/connection may be closed as soon as the callback returns, so **never** return an unread `InputStream` out of the callback. When writing downloaded files, verify length/checksum per contract if needed and always close streams.

### 7.3. Form URL-Encoded

When an endpoint expects `application/x-www-form-urlencoded`, send a `MultiValueMap<String, String>`:

```java
MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
form.add("grant_type", "client_credentials");
form.add("scope", "catalog.read");

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_FORM_URLENCODED);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));

HttpEntity<MultiValueMap<String, String>> entity =
    new HttpEntity<>(form, headers);

ResponseEntity<TokenResponse> response = template.exchange(
    "https://auth.example/oauth/token",
    HttpMethod.POST,
    entity,
    TokenResponse.class
);
```

`TokenResponse` is an example DTO. Real endpoints require proper client authentication, TLS, token handling, and redaction; never hardcode credentials in source code or logs. The form converter encodes key/value pairs in URL-encoded form format. It does **not** turn `MultiValueMap` into JSON simply because keys look like object fields.

### 7.4. Multipart/form-data

Multipart can combine text fields and files in one request:

```java
MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
parts.add("description", "Cover image");

FileSystemResource attachment =
    new FileSystemResource(Path.of("/data/book-cover.png"));
parts.add("file", attachment);

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.MULTIPART_FORM_DATA);

HttpEntity<MultiValueMap<String, Object>> entity =
    new HttpEntity<>(parts, headers);

ResponseEntity<UploadResult> result = template.exchange(
    "https://files.example/api/uploads",
    HttpMethod.POST,
    entity,
    UploadResult.class
);
```

This uses a hypothetical internal path and omits safe file-reading checks. With `FileSystemResource`, the converter can extract a filename. If using `ByteArrayResource`, provide an explicit filename when the API server expects one, as some resource types lack filenames by default.

**Do not manually set a multipart boundary in the header.** The converter generates an appropriate boundary when writing the body. Manually writing `Content-Type: multipart/form-data; boundary=...` that disagrees with actual body bytes prevents the server from parsing parts cleanly or at all.

Each part can carry its own content type via `HttpEntity<?>`. When uploading large payloads, inspect the request factory's streaming/buffering behavior and client/server size limits; never assume all converters stream without buffering the entire body in memory.

## 8. Customizing Jackson and Converters Properly

### 8.1. Centralize Configuration in One Place

In Spring Boot, Jackson's `ObjectMapper` is normally managed centrally to register modules, naming strategies, time formats, and serialization policies. Replacing it with an unaligned `new ObjectMapper()` can strip `java.time` support or shared JSON conventions.

Example on **Spring Boot 3.x** with `RestTemplateBuilder` and an `ObjectMapper` bean:

```java
@Configuration
class CatalogClientConfig {

    @Bean
    RestTemplate catalogRestTemplate(
            RestTemplateBuilder builder,
            ObjectMapper objectMapper) {

        RestTemplate template = builder.build();

        template.getMessageConverters().stream()
            .filter(MappingJackson2HttpMessageConverter.class::isInstance)
            .map(MappingJackson2HttpMessageConverter.class::cast)
            .forEach(converter ->
                converter.setObjectMapper(objectMapper));

        return template;
    }
}
```

Perform this setup at startup, **before concurrent use of the template**. If Boot already applies the standard `ObjectMapper`, extra wiring isn't needed; this example illustrates ensuring JSON converters use the managed mapper. Depending on Spring version, JSON converter names/APIs can vary; inspect the actual list before applying.

When adjusting converters, prefer customizing an existing converter or selectively modifying the list. **Do not** call `template.setMessageConverters(List.of(customJsonConverter))` if you still need text, bytes, forms, or multipart: doing so wipes out all remaining converters.

### 8.2. Jackson Modules and Date/Time Formatting

If a DTO contains:

```java
record AuditEvent(
    String id,
    Instant occurredAt,
    LocalDate businessDate
) {}
```

The application needs Jackson support for `java.time`, typically via `jackson-datatype-jsr310` or Spring Boot defaults when present on the classpath. Standalone Java mapper example:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
```

Disabling timestamps here is just an illustrative format choice; contracts may require epoch millis, ISO-8601, or specific timezone conventions. Confirm the exact API schema and configure it in one place. Avoid mutating a shared mapper across requests at runtime.

### 8.3. Custom Converters: Only When Truly Needed

A custom `HttpMessageConverter` helps when an API uses a format without a built-in converter, such as an internal binary protocol or custom delimiter format. You can extend `AbstractHttpMessageConverter<T>` and implement `supports`, `readInternal`, and `writeInternal`.

However, if a response is JSON with a vendor media type like `application/vnd.catalog.v2+json`, the Jackson converter typically already supports `application/*+json`. Test actual media types before writing a new converter.

Any custom converter must thoroughly address:

- Exact supported Java types and media types.
- Charset, field formatting, and size bounds.
- Parse errors, meaningful exceptions, and sensitive-data safety.
- Streaming capabilities and memory footprint.
- Tests for round-trip, empty bodies, malformed payloads, and content negotiation.

If a converter claims to support every object and every media type, it may be chosen prematurely and break other converters.

### 8.4. Converter Ordering Can Change Behavior

For example, `StringHttpMessageConverter` and `MappingJackson2HttpMessageConverter` interact differently with JSON payloads depending on the caller's target Java type. Placing a custom converter at the front of the list should be deliberate and tested for both reading and writing.

To prevent silent misconfiguration:

1. Print converter class names and supported media types at startup.
2. Send requests with DTOs, `String`, and `byte[]` across required media types.
3. Receive responses with `application/json`, `text/plain`, `application/problem+json`, and mismatched `Content-Type`.
4. Verify both resulting Java object types and actual outgoing request bytes.
5. Verify the converter does not alter unrelated endpoints sharing the client.

## 9. Content Conversion Errors Differ from HTTP Errors

There are at least four distinct failure categories:

| Category | Examples | Action |
|---|---|---|
| HTTP status error | 400, 401, 404, 409, 422, 500 | Inspect status/headers/error body; map per contract |
| No matching converter | Server sends `text/html` when caller expects `BookDto` | Check `Content-Type`, target type, converter list, and API contract |
| Converter parse failure | Broken JSON, unknown enum, unparseable date | Investigate schema/payload, Jackson config, and versions |
| Transport failure | DNS/TLS/timeout/reset | Classify as network failure; do not confuse with JSON parse error |

### 9.1. 4xx/5xx and DefaultResponseErrorHandler

With default `RestTemplate`, 4xx/5xx responses are detected by `DefaultResponseErrorHandler` and reported as exceptions such as `HttpClientErrorException` or `HttpServerErrorException`, carrying status, headers, and error body.

```java
try {
    BookDto book = template.getForObject(
        "https://catalog.example/api/books/{id}",
        BookDto.class,
        "missing-id"
    );
} catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    HttpHeaders headers = ex.getResponseHeaders();
    String errorBody = ex.getResponseBodyAsString();

    // Map domain error using status and documented schema.
    // Never log raw errorBody verbatim in production logs.
    handleRemoteHttpError(status, headers, errorBody);
}
```

Do not assume the converter configured for `BookDto` automatically parses error response bodies into DTOs. Error decoding can be done separately using `ObjectMapper` or a unified error conversion policy.

For APIs returning `application/problem+json` per RFC 9457, classify using HTTP status and stable `type`/error codes; `detail` is human-readable and subject to change. If an error body violates schema, preserve the actual HTTP status and request ID rather than letting a JSON parse exception mask the root cause.

### 9.2. Content-Type Mismatch with Target Type

An API promising a JSON DTO returns an HTML error page from a proxy:

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html><body>Temporarily unavailable</body></html>
```

`RestTemplate` will likely fail to find a converter reading `BookDto` from `text/html`, rather than returning a bogus `BookDto`. Diagnostics should examine:

- Actual status code.
- Server-supplied `Content-Type`.
- Sanitized response body (sensitive data masked).
- Expected Java type.
- Converters registered on the template.
- Whether a proxy/gateway rewrote the response.

**Do not** fix this by registering Jackson to accept `text/html` globally when the API is contracted to return JSON. Doing so hides server bugs and causes unexpected HTML pages to be misprocessed.

### 9.3. Responses Without a Body

`204 No Content` and most `HEAD` results carry no response body by HTTP semantics. Other endpoints may also return empty bodies. When calling with `BookDto.class`, the body result can be `null`.

Adapter design must distinguish "endpoint allows empty body" from "endpoint promises a body yet returned nothing". Avoid converting `null` into a default DTO across the board, as that suppresses contract violation signals.

### 9.4. When to Retry?

- Broken JSON, incompatible enums, missing converters, or wrong `Content-Type` are normally **contract/configuration issues**; retrying the same request won't fix them.
- 4xx must follow contract—e.g., bounded re-auth on 401, conflict resolution on 409, payload correction on 422.
- Network timeouts or 502/503/504 may be transient, yet retries require idempotency, attempt caps, backoff, jitter, and an overall deadline.
- A timeout after POST **does not prove** the server didn't write data; use an idempotency key or reconciliation.

## 10. Operational Considerations Related to Converters

### 10.1. Request/Response Bodies Can Be Large

Converters can allocate large byte arrays or object graphs in memory. For APIs returning thousands of records:

- Enforce maximum payload size per contract.
- Paginate or filter fields wherever possible.
- Use appropriate streaming mechanisms for large payloads.
- Avoid logging raw bodies.
- Monitor deserialization latency and GC/memory under load.

`RestTemplate` is a synchronous API; for long-lived streams/SSE with high fan-out, evaluate `WebClient` or another design rather than assuming swapping converters suffices.

### 10.2. Timeouts and Connection Pooling Are Not Handled by Converters

Connect, read, and pool-acquire timeouts belong to the transport/request factory. Parsing huge JSON consumes CPU after bytes arrive; connect timeout does not bound this phase. Business deadlines should encompass both HTTP waiting and decoding/validation when required.

`RestTemplate` and request factories should be reused across the application lifecycle. Never allocate fresh clients/pools/converters per request; never modify the converter list while concurrent calls are active.

### 10.3. Charsets, Compression, and Data Safety

- HTTP `Content-Type` charset affects text; modern JSON typically uses UTF-8 per JSON conventions.
- `Content-Encoding: gzip` is HTTP/transport-level compression; automatic decompression depends on the transport, not Jackson converters.
- Upstream JSON and error responses are **untrusted input**: enforce depth limits, size caps, and critical field validation.
- Keep access tokens, cookies, PII, raw bodies, and stack traces out of logs/metrics.
- Validate externally supplied URLs to prevent SSRF, even if the JSON body is completely valid.

## 11. Testing Converter Selection and Content Contracts

Unit testing a service with a mocked `BookDto` does not prove `RestTemplate` sends the right `Content-Type` or deserializes real responses properly. Test at the HTTP boundary. `MockRestServiceServer` fits quick RestTemplate tests; WireMock/MockWebServer helps when real socket/transport behavior is needed.

### 11.1. Testing GET JSON into DTO

```java
RestTemplate template = new RestTemplate();
MockRestServiceServer server =
    MockRestServiceServer.bindTo(template).build();

server.expect(requestTo(
        "https://catalog.example/api/books/b-42"))
    .andExpect(method(HttpMethod.GET))
    .andRespond(withSuccess(
        "{\"id\":\"b-42\",\"title\":\"HTTP Client\",\"price\":25.90}",
        MediaType.APPLICATION_JSON
    ));

BookDto actual = template.getForObject(
    "https://catalog.example/api/books/{id}",
    BookDto.class,
    "b-42"
);

assertNotNull(actual);
assertEquals("b-42", actual.id());
server.verify();
```

This snippet omits imports, JUnit setup, and static test imports. It verifies JSON can decode into `BookDto`, but does not prove timeouts/DNS/TLS work; network scenarios require real servers/proxies or fault injection.

### 11.2. Testing POST with Valid Request JSON

```java
RestTemplate template = new RestTemplate();
MockRestServiceServer server =
    MockRestServiceServer.bindTo(template).build();

server.expect(requestTo("https://catalog.example/api/books"))
    .andExpect(method(HttpMethod.POST))
    .andExpect(header(
        HttpHeaders.CONTENT_TYPE,
        org.hamcrest.Matchers.startsWith("application/json")
    ))
    .andExpect(content().json("""
        {"title":"HTTP Client","price":25.90}
        """))
    .andRespond(withSuccess(
        "{\"id\":\"b-42\",\"title\":\"HTTP Client\",\"price\":25.90}",
        MediaType.APPLICATION_JSON
    ));

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);

template.postForEntity(
    "https://catalog.example/api/books",
    new HttpEntity<>(
        new CreateBookRequest("HTTP Client", new BigDecimal("25.90")),
        headers
    ),
    BookDto.class
);

server.verify();
```

`content().json(...)` compares JSON structure without relying on field order; appropriate test matcher dependencies for your Spring version are required. `Content-Type` may include charset or parameters, so matchers should allow valid parameters.

### 11.3. Recommended Test Matrix

| Scenario | Simulation | Verification |
|---|---|---|
| Valid JSON object | 200 + `application/json` | Deserializes into expected DTO |
| Generic JSON array | 200 + `application/json` | `List<BookDto>` holds DTOs, not Maps |
| Malformed JSON | 200 + invalid JSON | Decode error reported, no bogus data returned |
| Wrong Content-Type | 200 + `text/html` | Mismatch reported per policy, not swallowed |
| Empty body | 204 | Empty body mapped per contract |
| Unicode/charset | `text/plain` + Unicode/Vietnamese chars | No lost or corrupted characters |
| New JSON field | Extra property | Unknown-field policy works properly |
| JSON with `Instant`/`LocalDate` | ISO-8601 | Jackson module/date policy works |
| Form URL-encoded | POST + `MultiValueMap` | Correct `Content-Type` and form bytes |
| Multipart | POST with file and text parts | Boundary, filename, part headers accurate |
| Large body | Payload near/over limit | Stays within memory budget, clear error |
| 400 + Problem Details | Upstream error | Preserves status/error code, not parsed as success DTO |
| 404 empty body | Error without JSON | Fallback retains status |
| 500 returning HTML | Gateway response | Raw HTML not exposed in user-facing error |

### 11.4. Testing Real Transport Behavior

`MockRestServiceServer` mocks request/response inside Spring, so it does not verify DNS, TCP, TLS handshakes, read timeouts, or connection pools. For these cases, use a socket-based HTTP stub or fault injection:

- Server delays before sending response headers.
- Sends headers promptly then trickles body bytes slowly.
- Closes connection mid-JSON producing an incomplete response.
- Returns huge bodies exposing memory/deserialization overhead.
- Returns redirects changing host/`Content-Type`.
- Returns error statuses with Problem Details or proxy HTML.

Observe HTTP status, exception type, elapsed time, attempt count, and connection cleanup. Never write tests that merely assert "an exception was thrown", as that fails to distinguish transport failures from converter errors.

## 12. Production Troubleshooting Procedure for Conversion Errors

When errors like "Could not extract response", "no suitable HttpMessageConverter", or mapping exceptions occur, inspect in order:

1. **Inspect the request:** HTTP method, route template, request DTO type, and actual `Content-Type`.
2. **Inspect the response:** status, actual `Content-Type`, body presence, size, and format.
3. **Check target Java type:** `BookDto`, `String`, `List<BookDto>`, or `byte[]`; was generic type preserved?
4. **Check converter list:** which converter handles that media type and Java type, and in what order?
5. **Check Jackson config:** `JavaTimeModule`, naming strategy, enums, unknown properties, field aliases, and date formats.
6. **Distinguish HTTP status errors:** did the error handler throw before success DTO decoding ran?
7. **Compare with upstream:** did the API/gateway alter content type, schema, encoding, or return HTML?
8. **Add a stub test:** reproduce the exact error headers/body and verify mapping after fixing.
9. **Evaluate retry:** retry only if there is evidence the fault is transient; do not retry JSON parse failures by default.

For instance, an error appears only after the server changes from `application/json` to `text/html` while keeping a JSON body. The durable fix is correcting or aligning the `Content-Type` contract with the server and adding a regression test. Adding a JSON converter handling all `text/html` just to "make it pass" can hide genuine HTML error responses from gateways.

## 13. Common Misconceptions

1. **"Request Content-Type dictates the server's response."** No. `Accept` requests a response format; the server chooses and writes the response `Content-Type`.
2. **"Having Jackson on the classpath means every response parses."** No. Java type, content type, schema, and converter config must still align.
3. **"`String.class` will automatically yield a DTO because the body is JSON."** No. It usually returns a raw string.
4. **"`List.class` and `List<BookDto>` are equivalent."** No. Generic types are erased and elements become Maps.
5. **"RestTemplate automatically turns every 4xx into a ProblemDetail."** No. The default error handler normally throws an exception before success deserialization.
6. **"Removing all converters except JSON makes things simpler."** That breaks text, bytes, forms, and multipart.
7. **"Adding a Jackson converter improves timeouts."** No. Network timeouts belong to the request factory; JSON deserialization adds CPU/memory work.
8. **"Reading large files via `byte[]` is always safe."** No. Huge bodies can exhaust memory; use streaming and size caps.
9. **"Manually setting multipart Content-Type with a boundary is enough."** The boundary must match the exact multipart bytes generated by the converter.
10. **"Retries fix schema-mismatch JSON errors."** Almost never; fix the contract or configuration instead.

## 14. Implementation Checklist

- [ ] Endpoint clearly defines request/response media types, charset, and whether body is required.
- [ ] Use DTOs and `ParameterizedTypeReference` whenever responses are generic.
- [ ] Request `Content-Type` accurately describes outgoing bytes; `Accept` reflects desired response formats.
- [ ] Jackson `ObjectMapper` is centrally managed, supporting date/time and naming strategies per contract.
- [ ] Default converters needed for `String`, `byte[]`, forms, and multipart are preserved.
- [ ] Converter list is never modified after `RestTemplate` begins serving concurrent requests.
- [ ] Size limits and streaming strategies are in place for large responses.
- [ ] Distinguish HTTP status errors, content-type mismatches, parse failures, and network failures.
- [ ] Error bodies are parsed safely while preserving the real status code.
- [ ] Never log tokens, cookies, PII, or raw sensitive bodies.
- [ ] Tests cover JSON DTOs, generic lists, malformed JSON, empty bodies, forms, multipart, and non-JSON content types.
- [ ] Timeouts, connection reuse, and retries are configured at the appropriate layer rather than confused with converters.

## 15. Self-Check Questions

1. Why does a response with a valid JSON body still fail to decode into `BookDto` if `Content-Type` is `text/html`?
2. When POSTing a `CreateBookRequest`, how do the roles of `Content-Type`, `Accept`, and converters differ?
3. When reading a JSON array, why does `List.class` tend to produce `List<LinkedHashMap>`? Which API preserves `List<BookDto>`?
4. If `getForObject(url, String.class)` returns JSON as a `String`, is that an error? When should you use a DTO class?
5. If an application replaces the entire converter list with a single Jackson converter, which operations break?
6. Why is a `404` response containing Problem Details not decoded into the success DTO by default?
7. When sending a multipart file, who generates the boundary? Why does `ByteArrayResource` sometimes need a filename?
8. An API returns a 200 MB image. Would you choose `byte[].class` or streaming? State the risks of each.
9. JSON contains `Instant` and `LocalDate`, yet deserialization fails. Which dependencies and configurations should you check?
10. Design a test ensuring the client does not silently accept an HTML response when the contract requires JSON.

## 16. References

- **Spring Framework — REST Clients:** RestTemplate, request/response extraction, HTTP messages, and converter config. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — HTTP Message Conversion:** converter list and read/write capabilities. https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html
- **Spring Framework — `HttpMessageConverter` Javadoc:** `canRead`, `canWrite`, `read`, `write` contract. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/converter/HttpMessageConverter.html
- **Spring Framework — `RestTemplate` Javadoc:** `getForObject`, `exchange`, `execute`, and converter list. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestTemplate.html
- **Spring Framework — `ParameterizedTypeReference` Javadoc:** representing generic types at invocation time. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/ParameterizedTypeReference.html
- **FasterXML Jackson — Databind:** JSON object mapping, mapper configuration, and modules. https://github.com/FasterXML/jackson-databind
- **RFC 9110 — HTTP Semantics:** `Content-Type`, `Accept`, `Content-Encoding`, HTTP statuses, and representations. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** standardizing error body descriptions. https://www.rfc-editor.org/rfc/rfc9457

**Key takeaway:** `HttpMessageConverter` handles conversion between **Java objects and HTTP bodies**. Accurate conversion requires aligning **Java types, request/response Content-Type, Accept, converter list, and schema**; a reliable client also requires managing HTTP errors, payload sizes, timeouts, retries, connection resources, and real contract tests.
