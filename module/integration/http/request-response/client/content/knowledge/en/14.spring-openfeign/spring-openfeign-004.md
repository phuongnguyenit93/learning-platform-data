# Encoder, Decoder, and Return-Type Handling in Spring Cloud OpenFeign

## 1. Problem: A Java Interface Does Not Eliminate the HTTP Contract

Spring Cloud OpenFeign allows an application to declare an HTTP client as a Java interface with `@FeignClient`, `@GetMapping`, `@PostMapping`, and Spring MVC-style annotations. Instead of invoking HTTP directly via `RestTemplate` or `RestClient` at every call site, business code invokes a method such as `catalogClient.getBook("b-42")`.

However, a Java method declaring return type `BookDto` is not enough to ensure requests are properly formatted and responses are decoded accurately. An actual HTTP call still requires bidirectional conversion:

1. **Encoder:** turns a Java request body into bytes according to `Content-Type`, e.g., `CreateBookRequest` into JSON.
2. **Decoder:** reads an HTTP response body into the declared Java type, e.g., JSON into `BookDto` or `List<BookDto>`.
3. **ErrorDecoder:** handles unsuccessful statuses under Feign's error pipeline, typically converting 4xx/5xx responses into appropriate exceptions.

Without clearly separating these three roles, developers easily run into issues such as JSON sent as malformed text, `List<Map>` instead of `List<BookDto>`, lost `Location`/`ETag` headers, 404 arbitrarily treated as `null`, or decoder errors retried as network failures.

This lesson belongs to the **Spring Cloud OpenFeign** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. The module focuses on designing reliable HTTP clients for integration applications: URIs, headers, methods, responses, authentication, timeouts, retries, connection pooling, observability, and abnormal network testing. This part dives into **Encoder, Decoder, and return types**, while highlighting connections to layers outside payload conversion.

**Learning outcomes:** after this lesson, you will be able to trace the Feign flow from interface to transport and back; choose return types matching responses; configure converters without breaking default features; handle 404/204 and 4xx/5xx errors cleanly; and test HTTP contracts, media types, and request counts.

> **Version scope:** examples use Java 17, Spring Boot 3.x, Spring Cloud OpenFeign 4.x, and a compatible Feign Core. Current documentation describes Spring Cloud OpenFeign as feature-complete; for new projects, consider Spring HTTP Service Clients. Even so, the examples below remain useful for systems using `@FeignClient`. Always cross-check API signatures, BOMs, and defaults against your actual dependency versions.

## 2. Conversion Flow: Contract → Encoder → Transport → Decoder

```mermaid
flowchart TD
    A["Invoke method on @FeignClient"] --> B["SpringMvcContract / RequestTemplate"]
    B --> C["Expand path, query, headers"]
    C --> D{"Request body present?"}
    D -->|Yes| E["Encoder: Java object -> HTTP body"]
    D -->|No| F["No body encoding needed"]
    E --> G["Feign Client / HTTP transport"]
    F --> G
    G --> H["Receive status, headers, body"]
    H --> I{"Status / return type"}
    I -->|"2xx with response body"| J["Decoder: body -> Java return type"]
    I -->|"2xx no-content / void"| K["Complete without DTO"]
    I -->|"4xx/5xx"| L["ErrorDecoder -> exception"]
    I -->|"404 + dismiss404 (policy)"| M["Configured 404 decode branch"]
    J --> N["DTO / List / ResponseEntity / ..."]
    K --> O["void / null per contract"]
    L --> P["Domain error / FeignException"]
    M --> Q["Verify empty-body and return type"]
```

In a typical Spring Cloud OpenFeign client:

- `SpringMvcContract` interprets interface annotations and constructs the request template (method, URI, query, headers, body mapping).
- `SpringEncoder` converts the **request body** from a Java object to an HTTP representation using Spring's `HttpMessageConverter`s.
- `ResponseEntityDecoder` wraps `SpringDecoder` to support `ResponseEntity<T>` and response metadata.
- `SpringDecoder` uses `HttpMessageConverter`s to read the body into the target Java type.
- `ErrorDecoder` receives error responses and returns an exception; it is **distinct** from the `Decoder` used for normal data.
- Underneath sits the concrete HTTP client (Feign default, OkHttp, or Apache HttpClient 5 depending on classpath/configuration), responsible for connections, pooling, and byte exchange.

Spring Cloud OpenFeign documentation describes the default decoder as `ResponseEntityDecoder` wrapping `SpringDecoder`, and the default encoder as `SpringEncoder`. Some versions/configurations also include decorators such as `OptionalDecoder`. Consequently, overriding the `Decoder` bean does not merely change JSON parsing—it can also strip support for `ResponseEntity`/`Optional` and other parts of the decoder chain.

**Key takeaway:** `Contract` governs how annotations map to an HTTP request; `Encoder` handles the **outgoing** body; `Decoder` handles the **incoming** body; `ErrorDecoder` handles responses classified by Feign as errors.

## 3. Initializing a Feign Client with an Explicit Contract

### 3.1. Dependency and Enabling Clients

In a Spring Cloud application, add the `spring-cloud-starter-openfeign` starter and import a Spring Cloud BOM compatible with your Spring Boot version. Do not guess versions from online snippets: consult the release train compatibility matrix.

Enable scanning in the application configuration:

```java
@SpringBootApplication
@EnableFeignClients(clients = CatalogFeignClient.class)
public class IntegrationApplication {
    public static void main(String[] args) {
        SpringApplication.run(IntegrationApplication.class, args);
    }
}
```

Note: `@EnableFeignClients` supports specifying classes or packages to locate interfaces. The example lists the class explicitly to avoid accidentally scanning unrelated clients.

### 3.2. Illustrative Interface

```java
@FeignClient(
    name = "catalogApi",
    url = "${clients.catalog.base-url}"
)
public interface CatalogFeignClient {

    @GetMapping(
        value = "/api/books/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    BookDto find(@PathVariable("id") String id);

    @GetMapping(
        value = "/api/books",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    List<BookDto> list();

    @GetMapping(
        value = "/api/books/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<BookDto> findWithMetadata(
        @PathVariable("id") String id
    );

    @PostMapping(
        value = "/api/books",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<BookDto> create(
        @RequestBody CreateBookRequest command
    );

    @DeleteMapping("/api/books/{id}")
    void delete(@PathVariable("id") String id);
}
```

Illustrative DTOs:

```java
public record BookDto(
    String id,
    String title,
    BigDecimal price
) {}

public record CreateBookRequest(
    String title,
    BigDecimal price
) {}
```

Configuration:

```yaml
clients:
  catalog:
    base-url: https://catalog.example

spring:
  cloud:
    openfeign:
      client:
        config:
          catalogApi:
            connectTimeout: 1500
            readTimeout: 3000
            dismiss404: false
```

The timeout numbers are illustrative only, **not** universal recommendations. `name`/`contextId` determine where per-client configs attach; if multiple clients share a `name` but need different configs, consider explicit `contextId` and configuration keys.

Call:

```java
BookDto book = catalogFeignClient.find("b-42");
```

The Feign proxy executes a synchronous HTTP exchange and decodes the response before the method returns. Declaring an interface does not make it reactive/non-blocking.

## 4. Encoder: Converting a Java Request Body to Bytes

### 4.1. Responsibility and Signature

Feign Core defines `feign.codec.Encoder` with the primary method:

```java
void encode(
    Object object,
    Type bodyType,
    RequestTemplate template
) throws EncodeException;
```

The encoder receives the Java object, type information, and request template, then sets the necessary body/headers. `SpringEncoder` uses `HttpMessageConverter`s to serialize JSON, text, binary, or other formats when a matching converter exists.

Things that are **not** the primary responsibility of an Encoder:

- Building routes/paths/queries: largely handled by `Contract`, URI templates, `@PathVariable`, `@RequestParam`, or `@SpringQueryMap`.
- Fetching Bearer tokens and signing requests: usually handled by `RequestInterceptor` or auth infrastructure.
- TCP/TLS connections and timeouts: handled by HTTP transport and Feign `Request.Options`/configuration.
- Retry decisions: handled by `Retryer`/resilience policies.

### 4.2. JSON with @RequestBody and consumes

```java
@PostMapping(
    value = "/api/books",
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaType.APPLICATION_JSON_VALUE
)
BookDto create(@RequestBody CreateBookRequest command);
```

With:

```java
new CreateBookRequest(
    "HTTP Client", new BigDecimal("125000")
)
```

The HTTP request may look like:

```http
POST /api/books HTTP/1.1
Host: catalog.example
Content-Type: application/json
Accept: application/json

{"title":"HTTP Client","price":125000}
```

`consumes` indicates the request media type expected by the endpoint and is used by Feign's contract when constructing the request; `produces` relates to the expected response media type, typically setting `Accept`. The actual response `Content-Type` is still supplied by the server. Do not confuse the two directions.

**Important:** field names, decimal numbers, dates/times, enums, `null` values, and unknown properties depend on the JSON/Jackson contract. Testing DTO round-trips inside Java alone is insufficient; assert the exact JSON bytes received by upstream.

### 4.3. Do Not Confuse @RequestParam with @RequestBody

Example:

```java
@GetMapping("/api/books")
List<BookDto> search(
    @RequestParam("q") String query,
    @RequestParam("page") int page
);
```

These two parameters are primarily used to build a **query string**. They are not a JSON body for `SpringEncoder` to serialize. When complex filtering via a query object is needed:

```java
public record BookFilter(String author, Integer page) {}

@GetMapping("/api/books")
List<BookDto> search(@SpringQueryMap BookFilter filter);
```

`@SpringQueryMap` uses query-map encoding, which differs from the body `Encoder`. Never place sensitive data such as tokens or passwords in URL queries, as they are easily recorded in access logs and browser history.

### 4.4. Text and Binary Requests

If the API genuinely expects plain text:

```java
@PostMapping(
    value = "/api/notes",
    consumes = MediaType.TEXT_PLAIN_VALUE
)
void createNote(@RequestBody String note);
```

If the API expects raw bytes:

```java
@PostMapping(
    value = "/api/files/raw",
    consumes = MediaType.APPLICATION_OCTET_STREAM_VALUE
)
void uploadBytes(@RequestBody byte[] content);
```

Do not send a `String` containing JSON while declaring `text/plain` if the server requires `application/json`. For large binary/file payloads, consider memory limits, streaming, and the real transport; `byte[]` already holds the entire payload on the heap.

### 4.5. Form URL-Encoded and Multipart Are Not Plain JSON

Form URL-encoded:

```http
POST /oauth/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=catalog.read
```

Multipart:

```http
POST /api/uploads HTTP/1.1
Content-Type: multipart/form-data; boundary=generated-boundary

--generated-boundary
Content-Disposition: form-data; name="file"; filename="cover.png"
Content-Type: image/png

...binary bytes...
--generated-boundary--
```

These cases require converters/encoders supporting the exact media types and parameter bindings. For multipart in Spring, a sample interface is:

```java
@PostMapping(
    value = "/api/uploads",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
UploadResult upload(@RequestPart("file") MultipartFile file);
```

`UploadResult` is an application-defined DTO. Depending on Spring Cloud OpenFeign and dependencies, multipart may require a `Resource` representation or compatible form encoder; do not assume every file upload can be replayed or streamed. **Test boundary, part name, filename, part `Content-Type`, and size** against a real HTTP stub.

In modern Spring Cloud OpenFeign versions, `SpringEncoder` supports forms via the form writer infrastructure. However, older online examples using `SpringFormEncoder` may belong to other versions/dependencies; do not copy such setups without verifying the BOM and auto-configured encoder.

### 4.6. Charset in SpringEncoder

Spring Cloud OpenFeign documentation states that `SpringEncoder` defaults charset to `null` for binary content types and uses UTF-8 for others. A configuration option exists to derive charset from `Content-Type`:

```yaml
spring:
  cloud:
    openfeign:
      encoder:
        charset-from-content-type: true
```

Do not enable this merely because "UTF-8 is always better": the choice must match the media type and contract. For JSON, follow the encoding declared by the API; for legacy text with other charsets, test at the byte level including Vietnamese/Unicode characters.

## 5. Decoder: Converting a Response Body to a Java Type

### 5.1. Responsibility and Signature

Feign Core defines `feign.codec.Decoder`:

```java
Object decode(
    Response response,
    Type type
) throws IOException, FeignException;
```

In the decoded response branch, `Decoder` receives the HTTP response and the **full Java type** declared by the client method. This explains why an interface declaring `List<BookDto>` typically preserves element types rather than turning into `List<Map>` as happens with APIs taking a raw `Class<?>`.

`SpringDecoder` uses Spring-managed `HttpMessageConverter`s. It must find a converter capable of reading the **actual media type** and **target type**.

| Return Type in Interface | Assumed Response Body | Desired Outcome |
|---|---|---|
| `BookDto` | JSON object | DTO |
| `List<BookDto>` | JSON array | `List` containing `BookDto` |
| `Map<String, BookDto>` | JSON object with object values | `Map` with `BookDto` values |
| `PageEnvelope<BookDto>` | JSON object with items and pagination | Application-defined wrapper |
| `String` | Raw text/JSON string | Java `String` |
| `byte[]` | Binary | Byte array |
| `ResponseEntity<BookDto>` | 200 + JSON + headers | Status + headers + DTO |
| `void` or `Void` | 204 / no body needed | No DTO to process |

The exact converters available depend on the classpath, Spring Boot auto-configuration, and custom configuration. For JSON, Jackson usually handles mapping; for raw binary, text, or XML, other converters apply.

### 5.2. Generic Collections and Type Erasure

Example response:

```json
[
  {"id":"b-42","title":"Reliable HTTP","price":125000},
  {"id":"b-43","title":"Networking","price":99000}
]
```

Correct:

```java
@GetMapping("/api/books")
List<BookDto> list();
```

Avoid declaring:

```java
@GetMapping("/api/books")
List listRaw(); // Carries no element type information.
```

With a raw `List`, Jackson may produce `LinkedHashMap` elements instead of `BookDto`. The problem is not the network: it is **failing to pass sufficient type information to the decoder**.

For wrappers, define a structured DTO:

```java
public record PageEnvelope<T>(
    List<T> items,
    int page,
    int size,
    long total
) {}

@GetMapping("/api/books")
PageEnvelope<BookDto> page(@RequestParam("page") int page);
```

`PageEnvelope` is an application-defined type and works only if the API returns compatible JSON. Do not assume any JSON object with `content`/`totalElements` fields automatically fits Spring Data's `Page<T>`. Jackson support for Spring Data `Page`/`Sort` depends on versions and dependencies; for public APIs, an explicit wrapper DTO is usually easier to control.

### 5.3. Media Type Determines Converter Selection

Suppose the server returns valid JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"b-42","title":"Reliable HTTP","price":125000}
```

The decoder can convert the body into `BookDto`.

If the server returns the exact same body with header:

```http
Content-Type: text/html
```

reading it as `BookDto` may fail because the JSON converter does not accept that media type. This is a **content contract violation**, not a reason to globally force Jackson to parse all `text/html` across the application.

When debugging decode failures, record:

- Actual HTTP status.
- Response `Content-Type` and charset.
- Target Java type.
- Converter list / `ObjectMapper` configuration.
- Raw body **bounded in size and scrubbed of sensitive data**, if policy permits.
- Which upstream/gateway generated the response.

### 5.4. Syntactically Valid JSON That Still Fails to Map

Common cases:

- Java record field names differ from JSON field names, requiring `@JsonProperty` or a naming strategy.
- `Instant` or `LocalDate` missing the required Jackson module.
- JSON enum introduces a new value unknown to the application.
- API changes a required field to `null`.
- Monetary values read as `double` lose precision; prefer `BigDecimal` when needed.
- JSON truncated by a network drop, or server returns an HTML error page with status 200.
- Nested generic / polymorphic types lacking appropriate Jackson metadata.

`DecodeException` or equivalent conversion exceptions indicate a mapping issue. **Blindly retrying the same response** rarely helps if the contract is broken or the server deployment is incompatible.

## 6. ResponseEntityDecoder: Preserving Status and Headers

Spring Cloud OpenFeign wraps `SpringDecoder` in `ResponseEntityDecoder` by default to support the `ResponseEntity<T>` return type.

### 6.1. Retrieving Both Body and ETag

```java
@GetMapping("/api/books/{id}")
ResponseEntity<BookDto> findWithMetadata(
    @PathVariable("id") String id
);
```

Usage:

```java
ResponseEntity<BookDto> response =
    catalogFeignClient.findWithMetadata("b-42");

HttpStatusCode status = response.getStatusCode();
String etag = response.getHeaders().getETag();
BookDto body = response.getBody();
```

`ResponseEntityDecoder` recognizes the `ResponseEntity<T>` wrapper, delegates body decoding to the underlying decoder, and constructs a response entity carrying status, headers, and body. Do not treat this wrapper as a way to bypass `ErrorDecoder`: error statuses are still routed by Feign through the error path before reaching the success decoder.

### 6.2. POST 201 Created and Location

```java
@PostMapping(
    value = "/api/books",
    consumes = MediaType.APPLICATION_JSON_VALUE
)
ResponseEntity<BookDto> create(@RequestBody CreateBookRequest body);
```

The server may return:

```http
HTTP/1.1 201 Created
Location: /api/books/b-42
Content-Type: application/json

{"id":"b-42","title":"HTTP Client","price":125000}
```

Client:

```java
ResponseEntity<BookDto> result =
    catalogFeignClient.create(command);

if (result.getStatusCode().value() == 201) {
    URI location = result.getHeaders().getLocation();
    BookDto created = result.getBody();
}
```

If the interface returns `BookDto` instead of `ResponseEntity<BookDto>`, the adapter loses direct access to `Location` and other response metadata. Choose the return type based on the **caller's actual needs**.

### 6.3. 202 Accepted Is Not a Completed Result

An API accepting a report-generation command may return `202 Accepted` with `Location` pointing to a job:

```http
HTTP/1.1 202 Accepted
Location: /api/jobs/j-81
Content-Type: application/json

{"jobId":"j-81","status":"QUEUED"}
```

The contract should declare:

```java
@PostMapping("/api/reports")
ResponseEntity<JobAcceptedDto> createReport(
    @RequestBody ReportCommand command
);
```

`JobAcceptedDto` and `ReportCommand` are example DTOs. Do not equate 202 with "report generated successfully"; poll or use callbacks per the published workflow with backoff and a deadline.

## 7. void, Void, 204 No Content, and Empty Bodies

### 7.1. When No Body Is Needed

For DELETE:

```java
@DeleteMapping("/api/books/{id}")
void delete(@PathVariable("id") String id);
```

If the API guarantees `204 No Content` and the caller only needs to know no exception was thrown, `void` can be appropriate. However, `void` gives the caller no visibility into status codes or response headers.

When distinguishing 200 from 204 or reading validators:

```java
@DeleteMapping("/api/books/{id}")
ResponseEntity<Void> deleteWithStatus(
    @PathVariable("id") String id
);
```

With `ResponseEntity<Void>`, status and headers are preserved while the body type is `Void`. This is a better choice if the caller needs `ETag`, `Location`, or metadata even when the server returns no representation.

### 7.2. Do Not Treat Every Empty Body as an Error

HTTP 204, HEAD, and certain other responses are valid with no body. If an interface declares `BookDto` while the server returns 204, default behavior typically finds no object to decode and may return `null` depending on Feign/decoder/return type.

That **does not automatically prove** the API is broken. Check the endpoint contract:

- If 204 is a valid outcome, use a return type or response wrapper able to distinguish statuses.
- If the endpoint promises 200 + JSON DTO, a 204 is a contract violation the adapter should report.
- If status/headers matter, `ResponseEntity<BookDto>` or `ResponseEntity<Void>` is clearer.
- For primitive return types such as `int`/`boolean`, test empty bodies explicitly because they cannot return `null` like object wrappers.

### 7.3. String.class Is Not a JSON DTO

```java
@GetMapping("/api/health")
String health();
```

If the response body contains JSON, return type `String` normally yields the **raw string** per converter rather than mapping into a domain DTO. Use `String` only when the contract expects text or when the adapter intentionally processes raw payloads; do not mask schema issues by always returning `String` and parsing ad hoc outside the contract.

## 8. Optional<T> and 404: Do Not Assume Automatic Optional.empty()

`Optional<BookDto>` can be used as a return type in Feign configurations that include `OptionalDecoder`. However, **HTTP 404 does not automatically become `Optional.empty()`** simply because the method declares `Optional`.

By default, 404 is treated as an error response and routed through `ErrorDecoder`. Spring Cloud OpenFeign provides the `dismiss404` policy to route 404 through the decode path (some older versions called it `decode404`). When enabled:

```java
@FeignClient(
    name = "catalogApi",
    url = "${clients.catalog.base-url}",
    dismiss404 = true
)
interface OptionalCatalogClient {
    @GetMapping("/api/books/{id}")
    Optional<BookDto> find(@PathVariable("id") String id);
}
```

Or via client configuration:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogApi:
            dismiss404: true
```

**Important warnings:**

1. `dismiss404` is a **Feign client-level** policy, not a per-method annotation.
2. When enabled, 404 may be passed to the decoder; the final result depends on return type, body, and the actual decoder stack. Test for `Optional.empty()`, `null`, or decode exceptions in your exact version/config.
3. If the API returns 404 with Problem Details, this option can feed the error body into the `BookDto` decoder, causing mapping errors; do not enable it across all endpoints without testing.
4. If 404 hides a resource due to security policy, do not assume every 404 means nonexistent data without reviewing the contract.
5. For clients with many methods, consider splitting client configs or catching `FeignException.NotFound` in the adapter where "not found is a normal outcome" instead of altering the entire client.

Example handling in the adapter while preserving default behavior:

```java
public Optional<BookDto> findBook(String id) {
    try {
        return Optional.ofNullable(catalogFeignClient.find(id));
    } catch (FeignException.NotFound ex) {
        return Optional.empty(); // Only when the API defines 404 => absent.
    }
}
```

This code is semantically safe when the contract specifies 404 as "resource does not exist." If the client uses fallbacks/circuit breakers, verify the exception is not wrapped by another layer before catching it.

## 9. ErrorDecoder and Decoder Handle Two Separate Paths

### 9.1. ErrorDecoder Receives Error Statuses

`ErrorDecoder` has the signature:

```java
Exception decode(String methodKey, Response response);
```

When Feign classifies a response as an error, it invokes `ErrorDecoder` to produce an exception. Feign Core's default typically throws `FeignException` subtypes carrying the status code, or a retryable exception under specific rules. In Spring Cloud OpenFeign, `Retryer.NEVER_RETRY` is the documented default bean, which **differs from plain Feign Core's default retry behavior**.

Although `ErrorDecoder` usually receives non-2xx responses, remember special cases like `dismiss404`, raw `feign.Response`, and version-specific behavior. Never claim every 3xx/4xx follows the exact same branch in every configuration.

### 9.2. Implementing ErrorDecoder by HTTP Status

Simple example without reading the error body:

```java
public final class CatalogErrorDecoder implements ErrorDecoder {

    private final ErrorDecoder fallback = new ErrorDecoder.Default();

    @Override
    public Exception decode(String methodKey, Response response) {
        return switch (response.status()) {
            case 404 -> new CatalogNotFoundException(methodKey);
            case 409 -> new CatalogConflictException(methodKey);
            case 422 -> new CatalogValidationException(methodKey);
            default -> fallback.decode(methodKey, response);
        };
    }
}
```

The domain exceptions in the example are application-defined classes; `ErrorDecoder.Default` is common in Feign Core, though newer versions may recommend `DefaultErrorDecoder`. Use the exact class present in your dependency version.

Register the configuration **for a single client only**:

```java
public class CatalogFeignConfig {
    @Bean
    ErrorDecoder catalogErrorDecoder() {
        return new CatalogErrorDecoder();
    }
}
```

```java
@FeignClient(
    name = "catalogApi",
    url = "${clients.catalog.base-url}",
    configuration = CatalogFeignConfig.class
)
public interface CatalogFeignClient {
    // Endpoint methods...
}
```

**Do not place client-specific configuration in a package scanned globally by `@ComponentScan` if that causes `Decoder`/`Encoder`/`ErrorDecoder` beans to become defaults for every Feign client.** Spring Cloud OpenFeign builds an isolated configuration context per client; place dedicated configs outside the global scan scope or control bean visibility explicitly.

### 9.3. Reading Problem Details in ErrorDecoder

When an API returns `application/problem+json` per RFC 9457, the body may contain:

```json
{
  "type": "https://api.example/problems/validation",
  "title": "Validation failed",
  "status": 422,
  "code": "QUANTITY_LIMIT_EXCEEDED",
  "errors": [
    {"field": "quantity", "code": "MUST_BE_POSITIVE"}
  ]
}
```

Guidelines:

- Use the **actual HTTP status** and stable `code`/`type` fields to classify errors.
- Do not match on `title`/`detail` for business decisions, as they may be localized.
- Bound the maximum bytes read from error bodies; never parse or log unbounded bodies.
- The body stream may be readable only once; if you read it in `ErrorDecoder`, ensure it is closed and never pass an already-consumed body to another decoder as if it were intact.
- If the error body is empty, HTML from a proxy, or malformed JSON, the fallback exception must still preserve status, request ID, and upstream name.
- Never place tokens, cookies, SQL, stack traces, or PII into exception messages or logs.

In OpenFeign, `ErrorDecoder` returns an `Exception`, not a Java DTO. If business logic genuinely treats an HTTP status as a normal *result*, design an appropriate policy (such as catching 404 in the adapter) instead of trying to make `ErrorDecoder` return a success object.

### 9.4. 200 Responses Containing Business Errors

Some upstreams return HTTP 200 with a JSON body containing `success=false` or `errorCode`. By HTTP status, this is a successful response; `ErrorDecoder` is not the intended place to detect it.

A cleaner contract is for upstream to return proper HTTP error statuses. If that cannot be changed, decode into an explicit envelope and **validate in the adapter layer**:

```java
public record ApiEnvelope<T>(
    boolean success,
    String errorCode,
    T data
) {}

@GetMapping("/api/books/{id}")
ApiEnvelope<BookDto> findEnvelope(
    @PathVariable("id") String id
);
```

The application checks `success` and `errorCode` to map into a domain outcome. Never override the global `Decoder` merely to intercept an idiosyncratic format from a single endpoint.

## 10. Special Return Types: byte[], Resource, and feign.Response

### 10.1. Small Downloads with byte[] or ResponseEntity<byte[]>

```java
@GetMapping(
    value = "/api/files/{id}",
    produces = MediaType.APPLICATION_OCTET_STREAM_VALUE
)
ResponseEntity<byte[]> downloadSmall(
    @PathVariable("id") String id
);
```

This suits files of known small size. The caller receives `byte[]` on the heap along with metadata like `Content-Type`, `Content-Length`, and checksum headers if present. For files hundreds of MBs in size, this can cause OOM; use streaming and size caps instead.

### 10.2. Returning Raw Response to Control Streaming

Feign Core supports return type `feign.Response`. For large downloads:

```java
@GetMapping("/api/files/{id}")
Response downloadRaw(@PathVariable("id") String id);
```

Reading and closing properly:

```java
try (Response response = fileClient.downloadRaw(fileId)) {
    if (response.status() != 200 || response.body() == null) {
        throw new IOException(
            "Unexpected file response: " + response.status()
        );
    }

    try (InputStream in = response.body().asInputStream();
         OutputStream out = Files.newOutputStream(destination)) {
        in.transferTo(out);
    }
}
```

`fileClient` and `destination` come from the application layer; the snippet omits partial-download handling, checksums, max size enforcement, and cleanup of incomplete files on error. `feign.Response` implements `Closeable` in common Feign Core versions; use try-with-resources to release the response body and socket.

**Important:** raw `Response` bypasses normal DTO decoding and behaves differently from object return types in how Feign handles errors. Do not rely on annotations alone: explicitly check `response.status()` and test actual exception behavior in your version, and never omit `close()`.

### 10.3. Does Resource Imply Streaming?

The `Resource` type may be supported by an `HttpMessageConverter`, but do not assume every `Resource` returned by Feign streams cleanly, maintains socket lifetimes accurately, or avoids buffering the full body. Actual behavior depends on the decoder, converter, and underlying HTTP client.

If reliable streaming is needed, use a return type/method with an explicit resource contract and test under large payloads, timeouts, and cancellation. Never return an `InputStream` backed by a response after its scope has closed.

## 11. When Is Customizing Encoder or Decoder Needed?

**Prefer built-in configuration**; write custom codecs only when the API genuinely diverges from standard conventions.

Legitimate needs include:

- Upstream uses a proprietary media type and format with no existing converter.
- JSON has non-standard field naming/date formats that cannot be changed on the API.
- Domain-specific binary formats other than JSON/XML.
- An endpoint wraps responses in a specialized envelope needing custom schema decoding.
- Enforcing strict body-size limits or `Content-Type` validation before DTO decoding.

### 11.1. Tune Jackson Before Replacing Decoder

If the problem is `Instant` or `LocalDate`, check Spring Boot's `ObjectMapper`/`HttpMessageConverters` and Jackson Java Time modules. Replacing the entire `Decoder` just to support a date type can break `ResponseEntity`, `Optional`, HATEOAS, or page converters.

If needed for a single upstream, consider configuring a dedicated `HttpMessageConverter`/`ObjectMapper` inside that client's Feign configuration, verifying bean scope so other clients are unaffected.

### 11.2. Decorate Instead of Dropping Chain Features

A decorator can delegate actual decoding to the underlying decoder:

```java
public final class ValidatingDecoder implements Decoder {
    private final Decoder delegate;

    public ValidatingDecoder(Decoder delegate) {
        this.delegate = delegate;
    }

    @Override
    public Object decode(Response response, Type targetType)
            throws IOException, FeignException {
        Object result = delegate.decode(response, targetType);
        // Perform safe invariant checks if contract specifies them.
        return result;
    }
}
```

To register a decorator cleanly, preserve the **entire default decoder chain of your version** (including `ResponseEntity`/`Optional` handling if present). Never define a `Decoder` bean that injects `Decoder` circularly into its own constructor. Construct it from explicit factories/converters or use the extension points supported by your Spring Cloud version.

Conceptually, if **rebuilding** the chain for a specific client:

```java
Decoder springDecoder = new SpringDecoder(messageConverters);
Decoder entityDecoder = new ResponseEntityDecoder(springDecoder);
Decoder validated = new ValidatingDecoder(entityDecoder);
```

This is a **component assembly sketch**, not drop-in code guaranteed to safely replace defaults in every version. If your project requires `OptionalDecoder`, `HttpMessageConverterCustomizer`, or HATEOAS/Spring Data support, include those layers in the chain. `messageConverters` is a Spring-managed `ObjectFactory<HttpMessageConverters>`.

### 11.3. Customization Precedence and Context Scope

Spring Cloud OpenFeign creates a dedicated ensemble of components per Feign client. `Encoder`/`Decoder` can be swapped via:

- `@Bean`s inside a configuration class referenced by `@FeignClient(configuration=...)`.
- Properties `spring.cloud.openfeign.client.config.<clientName>.encoder` / `decoder`.
- Extension points/Feign builder customizers supported by your version.

Example:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogApi:
            decoder: com.example.feign.CatalogDecoder
            encoder: com.example.feign.CatalogEncoder
```

Classes referenced by property must be matching beans or have a no-arg constructor per documentation. **Do not** leave example class names in config if those classes do not exist in your project. When both Java bean config and properties exist, precedence depends on `spring.cloud.openfeign.client.default-to-properties`; by default properties typically win. Test that the final config applies to the intended client without inadvertently altering global codecs.

### 11.4. Common Mistakes When Customizing Codecs

- Replacing `Decoder` with a plain Jackson decoder: `ResponseEntity<T>` stops working as a Spring wrapper.
- Adding a converter accepting `*/*` too broadly: swallows HTML error bodies instead of reporting a contract mismatch.
- Creating a fresh `ObjectMapper` lacking `JavaTimeModule`: breaks `Instant` support.
- Double-encoding a `String` containing JSON: server receives a JSON string literal instead of a JSON object.
- Reading the response body in a logger/filter before the decoder reads it: the stream is already consumed.
- Having a custom `ErrorDecoder` put the entire response body into the exception: leaks PII or secrets.
- Changing shared encoder/decoder globally when only one upstream uses a custom format: breaks other clients.

## 12. HTTP Methods, Headers, and Data-Type Contracts

| API Contract | Annotation/Client | Appropriate Return Type | Notes |
|---|---|---|---|
| GET 200 + JSON object | `@GetMapping` | `BookDto` | Requires JSON converter |
| GET 200 + JSON array | `@GetMapping` | `List<BookDto>` | Preserves generic element type |
| GET 200 + JSON + ETag | `@GetMapping` | `ResponseEntity<BookDto>` | Reads headers as well |
| POST 201 + Location + JSON | `@PostMapping` | `ResponseEntity<BookDto>` | Reads `Location` and DTO |
| POST 202 + job descriptor | `@PostMapping` | `ResponseEntity<JobAcceptedDto>` | Do not treat as business completion |
| DELETE 204 | `@DeleteMapping` | `void` or `ResponseEntity<Void>` | Depends on whether status/headers are needed |
| HEAD with metadata | `@RequestMapping(method=HEAD)` | `ResponseEntity<Void>` | Expects no response body |
| GET text/plain | `@GetMapping` | `String` | Does not auto-parse into DTO |
| GET small file | `@GetMapping` | `byte[]` / `ResponseEntity<byte[]>` | Enforce size bounds |
| GET large file | `@GetMapping` | `feign.Response` with close | Streaming and manual status check |
| GET 404 is valid absent | `@GetMapping` | `Optional<BookDto>` + policy/test | Do not assume 404 decodes automatically |
| POST 422 validation error | `@PostMapping` | Domain exception from `ErrorDecoder` | Do not decode error body as success DTO |

One interface can declare multiple return types, but **each method must fit its specific contract**. There is no single "best" return type for every REST API.

## 13. Testing Encoder with Real Requests

Unit-testing an encoder directly on a simple object does not prove the Feign proxy builds the right URI, method, `Content-Type`, and body. Use WireMock or MockWebServer and call the real interface.

### 13.1. Testing POST JSON

Suppose the stub expects:

```http
POST /api/books HTTP/1.1
Content-Type: application/json

{"title":"HTTP Client","price":125000}
```

The test should assert:

1. Method is `POST` and path is `/api/books`.
2. `Content-Type` is `application/json` (allowing charset parameter if permitted by contract).
3. `Accept` matches the media type promised by the server.
4. JSON body has accurate field names, number formats, null policy, and encoding.
5. Server returns 201 + JSON and the Java return type reads accurately.
6. No duplicated or leaked `Authorization`/correlation headers or sensitive data.

Illustrative WireMock pseudocode:

```java
stubFor(post(urlEqualTo("/api/books"))
    .willReturn(aResponse()
        .withStatus(201)
        .withHeader("Content-Type", "application/json")
        .withHeader("Location", "/api/books/b-42")
        .withBody("""
            {"id":"b-42","title":"HTTP Client","price":125000}
            """)));

ResponseEntity<BookDto> created = client.create(
    new CreateBookRequest(
        "HTTP Client", new BigDecimal("125000"))
);

assertEquals(201, created.getStatusCode().value());
assertEquals("b-42", created.getBody().id());

verify(postRequestedFor(urlEqualTo("/api/books"))
    .withHeader("Content-Type", containing("application/json"))
    .withRequestBody(matchingJsonPath("$.title",
        equalTo("HTTP Client"))));
```

This is an **illustrative WireMock/JUnit snippet**: server setup, imports, and `@FeignClient` configuration pointing to the dynamic port are omitted. Matchers must be adapted to your project's WireMock version. Against real servers, testing slow networks or TCP resets requires fault injection rather than just mocking decoders.

### 13.2. Testing Forms and Multipart

For URL-encoded forms, verify the raw body bytes contain properly encoded keys and values. For multipart, verify:

- `Content-Type: multipart/form-data` and an actual boundary.
- Each part's name, filename, and media type.
- Actual transmitted file bytes, not just filename.
- Body/streams are closed and retry behavior aligns with design.
- Size caps prevent OOM and excessive waits.

**Never** assert only HTTP 200 for uploads: a server might accept the request without receiving the expected file part.

## 14. Testing Decoder and Return Types

### 14.1. Response Matrix to Cover

| Simulated Response | Return Type | What to Verify |
|---|---|---|
| 200 `application/json` object | `BookDto` | Accurate field mapping |
| 200 `application/json` array | `List<BookDto>` | Elements are `BookDto`, not `Map` |
| 200 JSON envelope | `PageEnvelope<BookDto>` | Pagination and items accurate |
| 200 `application/json` + ETag | `ResponseEntity<BookDto>` | Headers, status, and DTO preserved |
| 201 + Location + JSON | `ResponseEntity<BookDto>` | `Location` accurate |
| 202 + job descriptor | `ResponseEntity<JobAcceptedDto>` | Outcome not marked complete |
| 204 no body | `void` / `ResponseEntity<Void>` | Does not attempt JSON parsing |
| 200 `text/plain` | `String` | Accurate charset and Unicode |
| 200 `application/octet-stream` | `byte[]` | Byte-for-byte match with stub |
| 200 malformed JSON body | `BookDto` | Decode failure, no fake object returned |
| 200 `text/html` instead of JSON | `BookDto` | Reports content contract mismatch |
| 404 + Problem Details | `BookDto` | Default error path, no DTO returned |
| 404 + `dismiss404` | `Optional<BookDto>` | Exact empty/null/exception behavior for your version |
| 409 / 422 + Problem Details | Domain exception | Accurate error code and status |
| 503 + HTML proxy page | Upstream exception | Does not log raw HTML or retry endlessly |
| 200 empty body | `BookDto` | Adapter catches contract violation if API promises a body |
| 200 JSON date-time | DTO with `Instant` | Correct mapper/module |
| Very large body | `byte[]` / stream | Memory budget, cleanup, and deadline |

### 14.2. Testing That Errors Are Not Blindly Retried

In Spring Cloud OpenFeign, documentation specifies the default retry bean as `Retryer.NEVER_RETRY`, differing from Feign Core's default. Tests must verify the actual count of HTTP requests sent for:

- 400/422 validation: normally once.
- 401: if token refresh exists, retry only when credentials can genuinely be refreshed and the request is replayable.
- 403: do not repeat with the same permissions.
- 409/412: requires conflict/validator resolution.
- 429/503: bounded backoff/retry per contract with finite attempts.
- Network reset after POST: server state is uncertain; requires idempotency keys/deduplication.

Do not merely assert that the method throws an exception: assert the **actual request count** on the stub to catch hidden retries or double retries across Feign, Spring Retry, and Resilience4j.

### 14.3. Testing Empty Bodies and Non-Standard Responses

Proxies/gateways may return responses lacking `Content-Type`, HTML when upstream is down, or truncated JSON. The decoder must fail cleanly without swallowing status or logging raw sensitive bodies.

For error responses, `ErrorDecoder` should preserve the actual HTTP status even when Problem Details JSON is malformed. If the JSON body contains a `status` contradicting the HTTP response status, record a contract violation and rely on the actual HTTP status.

## 15. Timeouts, Retries, Pooling, and Observability Outside Encoder/Decoder

A client with working codecs is still unreliable if transport lacks proper timeouts or connection pooling.

### 15.1. Per-Client Timeout Configuration

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogApi:
            connectTimeout: 1500
            readTimeout: 3000
```

Values normally represent milliseconds per configuration docs, though exact versions and HTTP client backends must be verified. `connectTimeout` bounds the connection phase; `readTimeout` governs waiting for responses under transport semantics without replacing the **total business deadline**.

If Feign runs on OkHttp or Apache HC5, connection pooling, TLS, proxies, redirects, and pending acquisition belong to that client backend. `Encoder`/`Decoder` do not control those resources.

### 15.2. Logging and Observability

OpenFeign integrates logging and can use Micrometer Observation when dependencies and registries are available. Capture:

| Field/Metric | Purpose |
|---|---|
| Upstream client name | Identify the dependent service |
| Method and route template | Identify operation without URL IDs |
| HTTP status or error group | Measure error rates |
| Encode/decode failure category | Separate JSON issues from network errors |
| Request duration and attempt count | Track p95/p99 and retries |
| Correlation/trace ID | Link logs and traces |
| Payload size bucket | Detect oversized responses without storing raw bodies |

Feign logging at `FULL` logs request/response headers and bodies; **never enable it indiscriminately in production** when `Authorization`, cookies, PII, or financial data are present. Redact sensitive data, apply sampling, and cap sizes.

### 15.3. Retry Budgets and Idempotency

A POST processed by the server whose response is lost can surface as a network error in Feign. Uncontrolled retries can create duplicate resources. Use idempotency keys or reconciliation workflows when supported by the contract.

If custom retries are enabled, verify whether Spring Retry, circuit breakers, or load balancers also retry. All attempts and backoff must fit within the total business deadline. Never use `ErrorDecoder` to blindly retry all 5xx statuses indiscriminately.

## 16. Practical Troubleshooting Scenarios

### 16.1. POST Succeeds but Location Is Lost

**Symptom:** client declares `BookDto create(...)`, server returns 201 and `Location`, but business logic needs the new resource URL.

**Cause:** return type keeps only the DTO.

**Fix:** declare `ResponseEntity<BookDto>`, check status, and read `getHeaders().getLocation()`. Do not infer URIs from IDs if the contract mandates using the server-issued URL.

### 16.2. JSON Array Becomes Map Instead of BookDto

**Symptom:** client declares raw `List` or wrapper `Object`; caller casts elements to `BookDto` and hits `ClassCastException`.

**Cause:** generic type erasure.

**Fix:** change return type to `List<BookDto>` or `PageEnvelope<BookDto>` and test that elements are genuinely DTOs.

### 16.3. Server Returns 422 but Client Reports DecodeException

**Symptom:** custom decoder attempts to parse all responses into `CreateBookResponse`, including Problem Details bodies on 422.

**Cause:** mixing the error path with the success decode path, or custom config replacing the default `ErrorDecoder`.

**Fix:** use `ErrorDecoder` to map 422 by status/Problem Details; keep the success decoder strictly for contract success representations and include a fallback for malformed JSON errors.

### 16.4. Swapping Decoder for Dates Breaks ResponseEntity

**Symptom:** `BookDto` parses with a new `JacksonDecoder`, but `ResponseEntity<BookDto>` is no longer constructed properly.

**Cause:** replacing the decoder chain dropped `ResponseEntityDecoder`.

**Fix:** configure Jackson through Spring-managed converters or re-wrap the full decoder stack appropriate for your version. Test direct DTOs, `ResponseEntity`, and `Optional`.

### 16.5. Large File Download Spikes Heap Usage

**Symptom:** endpoint returns 200 MB, Feign interface declares `byte[]`; heap usage and GC pause times spike.

**Cause:** entire body must be buffered into a byte array.

**Fix:** use `feign.Response` and stream the file inside a try-with-resources block with byte limits, checksums, timeouts, and error cleanup. Verify response streams close so connections can be reused.

### 16.6. 404 Unconditionally Converted to Empty

**Symptom:** `dismiss404=true` is enabled on a multi-endpoint client where some APIs return 404 with an error body describing authorization or deleted resources.

**Cause:** client-wide 404 policy does not match per-endpoint semantics.

**Fix:** split clients/policies or keep 404 as an exception and map to `Optional.empty()` only on methods where not-found is a valid absent outcome. Test both empty-body 404 and Problem Details 404.

## 17. Common Design Mistakes

1. **Assuming `Encoder` controls URL and query strings.** In reality `RequestTemplate`/`Contract`, `@PathVariable`, `@RequestParam`, and `@SpringQueryMap` handle those; body encoders do not replace them.
2. **Confusing `Decoder` with `ErrorDecoder`.** `Decoder` reads success response bodies per return type; `ErrorDecoder` constructs exceptions for HTTP errors.
3. **Believing all 4xx responses go directly to the DTO decoder.** Errors normally route through `ErrorDecoder`, with 404 configurable.
4. **Using `String` on every endpoint "to be safe."** Loses schema validation and forces manual JSON parsing.
5. **Declaring raw `List`.** Loses generic element types.
6. **Using `BookDto` when `ETag` or `Location` is required.** Choose `ResponseEntity<BookDto>` instead.
7. **Replacing `Decoder` with plain `JacksonDecoder` without wrappers.** Breaks `ResponseEntity`/`Optional` support.
8. **Putting custom Feign config in a shared component-scan package.** Can affect every Feign client.
9. **Enabling `dismiss404` without tests.** Does not guarantee every 404 becomes `Optional.empty()`.
10. **Using `void` and then trying to read status/headers.** That return type carries no metadata.
11. **Reading huge files as `byte[]`.** Risks OOM and GC pauses.
12. **Keeping raw `feign.Response` without closing.** Leaks response bodies and connections.
13. **Enabling `FULL` logging with sensitive payloads.** Risks leaking tokens and bodies.
14. **Trying to solve 422 via retries.** Without changing the payload, validation errors persist.
15. **Assuming Feign always retries automatically.** Spring Cloud OpenFeign defaults to `Retryer.NEVER_RETRY` per documentation, unlike Feign Core.
16. **Assuming declarative Feign is non-blocking.** Standard Spring Cloud OpenFeign clients are synchronous.
17. **Broadening converters/media types to `*/*` and swallowing HTML errors.** Hides upstream bugs and causes invalid decoding.
18. **Writing an `ErrorDecoder` that reads bodies unboundedly.** Risks memory exhaustion, secret logging, and draining the stream for downstream handlers.

## 18. Pre-Production Checklist

- [ ] Spring Boot/Spring Cloud/OpenFeign/Feign Core dependencies align with the BOM.
- [ ] Interfaces explicitly declare HTTP methods, paths, `@PathVariable`, queries, and body bindings.
- [ ] `consumes`/`produces` match request `Content-Type` and `Accept`.
- [ ] JSON mapper supports Java Time, enums, nulls, numbers, and naming policies per schema.
- [ ] Return types (DTO, generic collection, `ResponseEntity`, `Void`, `Optional`, or raw `Response`) are chosen intentionally.
- [ ] `ResponseEntity<T>` preserves status, headers, `Location`, and `ETag` when needed.
- [ ] 204/HEAD/empty bodies are tested and never forced through JSON parsing.
- [ ] 404/`dismiss404`/`Optional` behavior is tested per endpoint.
- [ ] HTTP 4xx/5xx responses are mapped via `ErrorDecoder` or adapters while preserving status and error codes.
- [ ] Custom `Decoder` configurations preserve the default decoder chain.
- [ ] Custom Feign configs are scoped to the target client without affecting others.
- [ ] Forms/multipart are tested with real bytes, boundaries, and filenames.
- [ ] Large payloads enforce memory bounds or streaming with proper cleanup.
- [ ] Connect/read timeouts, connection pools, and total business deadlines are defined.
- [ ] Retries have bounded attempts, backoff, idempotency, and attempt observability.
- [ ] Logs/metrics never expose tokens, cookies, PII, or raw bodies.
- [ ] Stub tests cover 200, 201, 202, 204, 400, 401, 403, 404, 409, 412, 422, 429, and 503.
- [ ] Real transport tests cover slow headers, slow bodies, socket resets, and TLS.
- [ ] Methods returning raw `Response` always close streams/responses.
- [ ] HTTP contracts are verified against upstream after any `Encoder`/`Decoder` change.

## 19. Self-Check Exercises

1. In Spring Cloud OpenFeign, how do `SpringEncoder` and `SpringDecoder` differ?
2. What is the role of `ResponseEntityDecoder`? If replaced with a plain JSON decoder, what capabilities may be lost?
3. Why are `@RequestParam` and `@SpringQueryMap` not equivalent to `@RequestBody`?
4. Can return type `List<BookDto>` preserve generic element types? When does raw `List` cause problems?
5. If GET returns 200 JSON + `ETag`, do you choose `BookDto` or `ResponseEntity<BookDto>`? Explain.
6. For POST 201 + `Location` with an empty body, which return type is appropriate?
7. When an API returns 204, why can return type `BookDto` be an unclear design?
8. Does `Optional<BookDto>` automatically convert HTTP 404 into empty? What policy does `dismiss404` change?
9. Why is `ErrorDecoder` the right place for 422 handling while `Decoder` generally is not?
10. When a server returns HTTP 200 with `Content-Type: text/html` and an HTML body, what should a client expecting `BookDto` do?
11. Design an `ErrorDecoder` mapping 409 and 412 to two distinct domain exceptions without logging the body.
12. When writing a custom `Decoder` for a vendor format, how do you preserve `ResponseEntity`/`Optional` handling?
13. Why should a 500 MB file not be read via `byte[]`, and why must `feign.Response` be closed?
14. How does Spring Cloud OpenFeign's default retry behavior differ from Feign Core? Why must HTTP attempt counts be tested?
15. Why doesn't a Feign declarative API mean a non-blocking reactive client?
16. List at least eight test cases for an endpoint group covering GET DTO, POST JSON, and DELETE.

## 20. References

- **Spring Cloud OpenFeign — Reference:** client-specific configuration, `SpringEncoder`, `ResponseEntityDecoder`, `SpringDecoder`, timeouts, `dismiss404`, and `Retryer`. https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html
- **Spring Cloud OpenFeign — Version 4.1 Reference:** default beans and named client configuration. https://docs.spring.io/spring-cloud-openfeign/reference/4.1/spring-cloud-openfeign.html
- **Spring Cloud OpenFeign — Source:** configuration and implementations may change across versions. https://github.com/spring-cloud/spring-cloud-openfeign
- **OpenFeign — Main Repository:** Feign Core, `Encoder`/`Decoder`, `ErrorDecoder`, `Response`, `Retryer`, and transport modules. https://github.com/OpenFeign/feign
- **Feign Core — ErrorDecoder:** error response handling, 404, and exceptions. https://github.com/OpenFeign/feign/blob/master/core/src/main/java/feign/codec/ErrorDecoder.java
- **Feign Core — Response:** body stream and `close` lifecycle. https://github.com/OpenFeign/feign/blob/master/core/src/main/java/feign/Response.java
- **Spring Framework — HTTP Message Conversion:** converter selection by Java type and media type. https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html
- **RFC 9110 — HTTP Semantics:** `Content-Type`, `Accept`, statuses 201/202/204/404/409/412/422, and response metadata. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** standard error body format. https://www.rfc-editor.org/rfc/rfc9457

**Key takeaway:** `Encoder` handles **Java object → request body**, `Decoder` handles **response body → Java return type**, and `ErrorDecoder` handles **HTTP error → exception**. In Spring Cloud OpenFeign, choosing the contract-appropriate return type (DTO, generic, `ResponseEntity`, `void`, `Optional`, or raw `Response`) matters just as much as configuring JSON. A reliable client also requires timeouts, retries/idempotency, connection lifecycle management, safe logging, and real HTTP testing.
