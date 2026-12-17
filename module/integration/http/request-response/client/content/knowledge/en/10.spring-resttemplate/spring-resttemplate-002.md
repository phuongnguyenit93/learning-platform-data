# getForObject, getForEntity, postForEntity, and Convenience Methods

In a Java service-integration application, developers often simply need to "fetch an order", "create an order", or "check resource metadata". `RestTemplate` provides many convenience methods to express these operations without manually opening connections, building requests, and decoding responses. However, choosing the wrong method can cause the client to **lose necessary statuses/headers**, **mishandle empty bodies**, **miss HTTP errors**, or **fail to detect duplicate data-creation requests after a timeout**.

This lesson belongs to the **Spring RestTemplate** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, aiming to design reliable HTTP clients for service integration: URIs, headers, methods, responses, authentication, timeouts, retries, connection management, error handling, observability, and abnormal network testing. It focuses on **`getForObject`, `getForEntity`, `postForEntity`, and convenience methods** of Spring `RestTemplate`, while indicating when to use `exchange`, `execute`, or consider `RestClient`/`WebClient`.

## 1. Where RestTemplate Fits Among Java HTTP Clients

`RestTemplate` belongs to Spring Web (`org.springframework.web.client.RestTemplate`) and provides a **synchronous, blocking API**: the calling thread generally waits until sending the request, receiving the response, and reading/converting the body are complete. It uses a `ClientHttpRequestFactory` to execute I/O and `HttpMessageConverter` instances to convert between byte streams and Java objects.

```mermaid
flowchart LR
    A["Application / adapter"] --> B["RestTemplate"]
    B --> U["URI template processing"]
    B --> M["HttpMessageConverter"]
    B --> E["ResponseErrorHandler"]
    B --> F["ClientHttpRequestFactory"]
    F --> N["HTTP transport<br/>TLS, proxy, connection"]
    N --> S["Partner API"]
```

- **URI template:** substitutes variables like `{id}`, encodes, and builds the URI per API rules.
- **Message converter:** selects an encoder/decoder matching `Content-Type` and the Java class. JSON is typically handled by Jackson when the corresponding dependency and converter are present.
- **Response error handler:** by default, `4xx`/`5xx` responses are treated as errors and throw exceptions; the application does not receive a `ResponseEntity` by default on error statuses.
- **Request factory:** determines transport, timeouts, support for methods like PATCH, and connection management.

`RestTemplate` remains widely used in existing Spring applications. For new synchronous code on Spring Framework 6.1+, `RestClient` is a modern fluent API worth considering; `WebClient` fits when a reactive/non-blocking model is needed. You do not need to replace all `RestTemplate` usage just to call one convenience method, but there should be a clear operational and upgrade path.

## 2. Convenience API Selection Map

| Method | HTTP Method | Return Value | When to Use |
| --- | --- | --- | --- |
| `getForObject(url, Type.class, ...)` | GET | `T` or possibly `null` when no body | Only need the response content |
| `getForEntity(url, Type.class, ...)` | GET | `ResponseEntity<T>` | Need **status, headers, and body** |
| `postForObject(url, request, Type.class, ...)` | POST | `T` | POST returning a result whose body is needed, without metadata |
| `postForEntity(url, request, Type.class, ...)` | POST | `ResponseEntity<T>` | POST needing status `201`/`202`, `Location`, or headers |
| `postForLocation(url, request, ...)` | POST | `URI`, possibly `null` | Only interested in the `Location` of the created resource |
| `put(url, request, ...)` | PUT | `void` | PUT when response body/headers are not needed |
| `patchForObject(url, request, Type.class, ...)` | PATCH | `T` | Patch returning a body; **transport must support PATCH** |
| `delete(url, ...)` | DELETE | `void` | Only need to know DELETE completed without error |
| `headForHeaders(url, ...)` | HEAD | `HttpHeaders` | Only need metadata, no response body |
| `optionsForAllow(url, ...)` | OPTIONS | `Set<HttpMethod>` | Need to read methods from the `Allow` header |
| `exchange(...)` | Specified method | `ResponseEntity<T>` | Need custom request headers/body, HTTP method, flexible response type |
| `execute(...)` | Specified method | Determined by `ResponseExtractor<T>` | Need stream reading / low-level I/O control |

**Note:** "Method returns `void`" does not mean the server cannot return a body; it means this convenience API **does not expose the response body/headers to the caller**. If you need an ETag after PUT or details after DELETE, use `exchange` instead of `put`/`delete`.

### Quick Selection Rule

```mermaid
flowchart TD
    A["Need to call API with RestTemplate"] --> B{"Method and need?"}
    B -->|GET needing only DTO| C["getForObject"]
    B -->|GET needing status/header| D["getForEntity"]
    B -->|POST needing result + status/header| E["postForEntity"]
    B -->|POST needing only body| F["postForObject"]
    B -->|POST needing only Location| G["postForLocation"]
    B -->|PUT/DELETE needing no response metadata| H["put / delete"]
    B -->|HEAD / OPTIONS| I["headForHeaders / optionsForAllow"]
    B -->|Custom headers, PATCH, generic type,<br/>conditional request, response metadata| J["exchange"]
    B -->|Streaming / low-level control| K["execute"]
```

This diagram selects the **Java API** after the HTTP method is already known from the **endpoint's HTTP contract**. Never switch POST to PUT or PATCH merely because `RestTemplate` has an easier convenience method.

## 3. `getForObject`: Fetching the Body Concisely

Suppose a partner provides:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.partner.example
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v3"

{"id":"42","status":"PAID"}
```

Java can invoke:

```java
import org.springframework.web.client.RestTemplate;

RestTemplate restTemplate = new RestTemplate();
// API illustration only; in real deployments configure timeouts,
// request factory, and manage RestTemplate per application lifecycle.

OrderDto order = restTemplate.getForObject(
    "https://api.partner.example/v1/orders/{id}",
    OrderDto.class,
    "42");
```

`RestTemplate` substitutes `{id}` into the path, executes GET, and relies on a message converter to build `OrderDto`. In the example, `OrderDto` is an application-defined DTO. This style fits when:

- The endpoint only has a success result to map to an object.
- You do not need `ETag`, `Location`, `Retry-After`, `Cache-Control`, or a specific success status.
- You already have rules for **bodyless responses** or invalid DTOs.

### `getForObject` Can Return `null`

`getForObject` does not guarantee returning a non-null `OrderDto` instance. For example, a success status with an absent body can yield `null`. If the `GET /orders/{id}` contract requires `200` + JSON object, **do not treat `null` as "order does not exist"**. An API may use `404` for not-found; by default `RestTemplate` throws an exception before returning `null`.

```java
OrderDto order = restTemplate.getForObject(
    "https://api.partner.example/v1/orders/{id}",
    OrderDto.class,
    "42");

if (order == null) {
    throw new IllegalStateException(
        "Partner returned no order body on successful GET");
}
```

Even when the object is non-null, the application still needs to validate required fields, value types, enums, and business constraints. JSON `{}` can deserialize into an object with null fields; successful parsing **does not prove the response contract was satisfied**.

### `getForObject` Does Not Return Headers/Status

When you need an ETag for conditional updates or `Cache-Control`, use `getForEntity` rather than trying to infer metadata from the DTO.

## 4. `getForEntity`: Retrieving Status, Headers, and Body

`getForEntity` returns `ResponseEntity<T>`, which has three parts:

```text
ResponseEntity<OrderDto>
  ├── getStatusCode()   → HttpStatusCode
  ├── getHeaders()      → HttpHeaders
  └── getBody()         → OrderDto or null
```

Example:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;

ResponseEntity<OrderDto> response = restTemplate.getForEntity(
    "https://api.partner.example/v1/orders/{id}",
    OrderDto.class,
    "42");

int status = response.getStatusCode().value();
HttpHeaders headers = response.getHeaders();
String etag = headers.getETag();  // e.g. "\"order-v3\""
OrderDto order = response.getBody();

if (status == 200 && order == null) {
    throw new IllegalStateException("200 OK without required OrderDto");
}
```

**When is metadata needed?**

- `ETag` or `Last-Modified` for conditional reads and preventing lost updates.
- `Cache-Control`, `Expires` to participate in caching strategies.
- `Content-Type` when a contract supports multiple media types.
- Certain `2xx` statuses carry distinct meanings, such as `200` (content present), `202` (accepted), `204` (no content).

**Note on error statuses:** with the default `ResponseErrorHandler`, `getForEntity` usually **throws an exception for `4xx`/`5xx`**, rather than returning a `ResponseEntity<OrderDto>` containing `404` or `503`. To handle error statuses, catch the exception or use an intentional error handler strategy.

### Not Every Successful GET Must Have a Body

For example, a GET might receive `204 No Content` under a specific contract. Then `ResponseEntity` holds the status and headers while `getBody()` is `null`. This is not a JSON error if the endpoint permits `204`; conversely, `200` with no body violates an API requiring JSON.

With a conditional GET using `If-None-Match`, the server may return `304 Not Modified`; `304` has no body. That pertains to cache usage and status handling and should not be deserialized as a fresh DTO. To send conditional headers and decide status handling, `exchange` is usually a better fit than GET convenience methods.

## 5. `postForEntity`: Creating Resources or Sending Commands While Keeping Metadata

A POST can create an order, submit a business command, or initiate a job. Suppose the API specifies:

```http
POST /v1/orders HTTP/1.1
Host: api.partner.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-create-intent-42

{"customerId":"c-7","items":[{"sku":"SKU-1","quantity":1}]}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json

{"id":"42","status":"NEW"}
```

### 5.1. Sending the Body Directly

```java
import org.springframework.http.ResponseEntity;

CreateOrderRequest payload = new CreateOrderRequest(
    "c-7", /* items from business layer */ items);

ResponseEntity<OrderDto> created = restTemplate.postForEntity(
    "https://api.partner.example/v1/orders",
    payload,
    OrderDto.class);

int status = created.getStatusCode().value();
OrderDto result = created.getBody();
java.net.URI location = created.getHeaders().getLocation();
```

`CreateOrderRequest` and `OrderDto` are application DTOs. `RestTemplate` uses a message converter to serialize `payload` into the request body based on configuration/converters. For applications needing strict JSON, explicitly set `Content-Type` and `Accept` rather than relying on implicit selection.

### 5.2. Using `HttpEntity` to Attach Headers and Request Body

`HttpEntity<T>` holds **request headers + request body**:

```java
import java.util.UUID;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

HttpHeaders requestHeaders = new HttpHeaders();
requestHeaders.setContentType(MediaType.APPLICATION_JSON);
requestHeaders.setAccept(
    java.util.List.of(MediaType.APPLICATION_JSON));
requestHeaders.setBearerAuth(accessToken);
requestHeaders.set("Idempotency-Key", businessIntentKey);

HttpEntity<CreateOrderRequest> requestEntity =
    new HttpEntity<>(payload, requestHeaders);

ResponseEntity<OrderDto> response = restTemplate.postForEntity(
    "https://api.partner.example/v1/orders",
    requestEntity,
    OrderDto.class);

if (response.getStatusCode().value() == 201) {
    java.net.URI location = response.getHeaders().getLocation();
    // Persist order ID and Location per contract.
}
```

`accessToken` and `businessIntentKey` must be supplied by credential/business-intent management systems, **never hardcoded**. `Idempotency-Key` is an example partner-contract header; it is **not a built-in idempotency mechanism of HTTP or RestTemplate**. The server must implement and document deduplication.

### 5.3. Three POST Convenience Variants

| API | Result | When to Choose |
| --- | --- | --- |
| `postForObject(..., ResponseType.class)` | Body object | POST only needs response data; acceptable to discard metadata |
| `postForEntity(..., ResponseType.class)` | `ResponseEntity<ResponseType>` | Need status, headers, `Location`, and body |
| `postForLocation(..., request)` | `URI` or `null` | Only need the `Location` value, not detailed body/status |

Example:

```java
OrderDto bodyOnly = restTemplate.postForObject(
    "https://api.partner.example/v1/orders",
    requestEntity,
    OrderDto.class);

java.net.URI locationOnly = restTemplate.postForLocation(
    "https://api.partner.example/v1/orders",
    requestEntity);
```

**Do not** use `postForLocation` if the endpoint does not guarantee `Location` or if business logic must distinguish `201` from `202`. `postForEntity` is clearer whenever resource creation has multiple outcome states.

### 5.4. POST with Timeout: A Replayable Body Does Not Mean Safe Retry

If `POST /orders` is processed on the server but the response is lost, `RestTemplate` may report an I/O error. The client **does not know for sure whether the order was created**. Retry only when the API supports an idempotency key, intent-based reconciliation, or an equivalent business guarantee; a replayable body does not prevent duplicates on its own.

```mermaid
sequenceDiagram
    participant C as RestTemplate client
    participant S as Order API
    C->>S: POST /orders + Idempotency-Key K
    S->>S: Create order 42
    S--xC: 201 response lost
    Note over C: I/O error occurred,<br/>but order may already exist
    C->>S: Query by key or business ID
    S-->>C: Order 42 already created
```

If the provider allows resending the same key and payload, the client may retry **within bounds** per specification; otherwise, handle the unknown state instead of issuing a new request with a different key.

## 6. `put`, `delete`, and `patchForObject`

### 6.1. `put`: PUT Request, Discarding Response Metadata

```java
// replacement is a complete representation DTO prepared by the business layer.
UpdateProfileRequest replacement = profileStateFromBusiness;

restTemplate.put(
    "https://api.partner.example/v1/profiles/{id}",
    replacement,
    "42");
```

`put` returns `void`. This is convenient if you only need to know the request completed without needing the response. But if you must send `If-Match` or read a new ETag, use `exchange`.

**Semantics:** PUT represents creating/replacing state at a URI, usually not "editing one field". Omitted fields may be cleared or reset to defaults per the API contract. PUT is idempotent in HTTP regarding its **intended effect**, yet lost-update risks still exist when clients submit different versions.

### 6.2. `delete`: Returns Neither Body Nor Status to the Caller

```java
restTemplate.delete(
    "https://api.partner.example/v1/draft-orders/{id}",
    "42");
```

DELETE is idempotent under HTTP semantics, though a first delete might return `204` and a subsequent delete `404`. Default `RestTemplate` throws an exception on `404`; whether the application treats "already absent" as completed depends on the **business contract**, not on assuming `delete` returning `void` covers everything.

### 6.3. `patchForObject` and Request Factory Issues

`patchForObject` sends PATCH and reads a response body:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpEntity;
import org.springframework.http.MediaType;

HttpHeaders patchHeaders = new HttpHeaders();
patchHeaders.setContentType(
    MediaType.parseMediaType("application/merge-patch+json"));

HttpEntity<String> patch = new HttpEntity<>(
    "{\"note\":\"urgent\"}", patchHeaders);

OrderDto patched = restTemplate.patchForObject(
    "https://api.partner.example/v1/orders/{id}",
    patch,
    OrderDto.class,
    "42");
```

**Important:** `SimpleClientHttpRequestFactory` relies on `HttpURLConnection` in common JDK environments and may **not support PATCH**, causing errors like `ProtocolException: Invalid HTTP method: PATCH`. If PATCH is needed with `RestTemplate`, use a `ClientHttpRequestFactory` that supports it, such as `HttpComponentsClientHttpRequestFactory` with a compatible Apache HttpClient version, and verify dependencies/transport at runtime.

PATCH is not idempotent by default; patch document format (JSON Patch vs. JSON Merge Patch) and retry rules must follow the contract. With endpoints returning `204 No Content`, `patchForObject` may return `null`; when status/headers or `If-Match` are needed, use `exchange`.

## 7. `headForHeaders` and `optionsForAllow`

### HEAD: Reading Metadata Without Downloading Response Body

```java
import org.springframework.http.HttpHeaders;

HttpHeaders headers = restTemplate.headForHeaders(
    "https://api.partner.example/v1/files/{name}",
    "report.pdf");

long length = headers.getContentLength();
String etag = headers.getETag();
org.springframework.http.MediaType type = headers.getContentType();
```

`HEAD` has no response body. `Content-Length` on HEAD, if returned, describes the body of the corresponding GET—not bytes downloaded. `getContentLength()` may return `-1` when the header is missing, so do not treat negative values as resource size.

Not every API supports HEAD. If you encounter `405 Method Not Allowed`, check the endpoint contract; do not assume HEAD works on every route that supports GET.

### OPTIONS: Reading Advertised Methods

```java
import java.util.Set;
import org.springframework.http.HttpMethod;

Set<HttpMethod> allowed = restTemplate.optionsForAllow(
    "https://api.partner.example/v1/orders/{id}",
    "42");

boolean mayPatch = allowed.contains(HttpMethod.PATCH);
```

The result is based on the `Allow` header returned by the server. It can be useful in API discovery tools, but it does not replace permission checks, API versioning, and business contracts. A method listed in `Allow` **does not prove** the current user is authorized to invoke it or which request body will be accepted.

## 8. `exchange`: When Convenience Methods Aren't Enough

`exchange` is essential when you need any combination of:

- Sending `Authorization`, `If-Match`, `If-None-Match`, correlation headers, and custom media types.
- Using PUT/PATCH/DELETE while still receiving `ResponseEntity`.
- Receiving a generic response type like `List<OrderDto>`.
- Specifying method/URI/request body explicitly rather than relying on convenience shortcuts.

### 8.1. Conditional PUT with ETag

```java
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setIfMatch("\"profile-v3\"");
headers.setBearerAuth(accessToken);

HttpEntity<UpdateProfileRequest> entity =
    new HttpEntity<>(replacement, headers);

ResponseEntity<Void> updated = restTemplate.exchange(
    "https://api.partner.example/v1/profiles/{id}",
    HttpMethod.PUT,
    entity,
    Void.class,
    "42");

int status = updated.getStatusCode().value(); // e.g., 204.
String nextEtag = updated.getHeaders().getETag();
```

If the server already has a newer version, `If-Match` with a stale ETag can yield `412 Precondition Failed`. Default `RestTemplate` throws `HttpClientErrorException`, rather than returning a normal `ResponseEntity<Void>` with `412`. The client must reload state and resolve the conflict instead of dropping the precondition and retrying to "succeed".

### 8.2. Generic Responses Using `ParameterizedTypeReference`

You cannot use `List<OrderDto>.class` due to Java type erasure. For APIs returning a JSON array:

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

ParameterizedTypeReference<List<OrderDto>> listType =
    new ParameterizedTypeReference<List<OrderDto>>() {};

ResponseEntity<List<OrderDto>> response = restTemplate.exchange(
    "https://api.partner.example/v1/orders?status=PAID",
    HttpMethod.GET,
    HttpEntity.EMPTY,
    listType);

List<OrderDto> orders = response.getBody();
```

Unlike `OrderDto[].class`, `ParameterizedTypeReference` preserves full generic type information for the message converter. Both approaches are valid depending on the contract; never assume the response body is always non-null or always a valid array.

### 8.3. Conditional GET

```java
HttpHeaders conditionalHeaders = new HttpHeaders();
conditionalHeaders.setIfNoneMatch("\"order-v3\"");

ResponseEntity<OrderDto> response = restTemplate.exchange(
    "https://api.partner.example/v1/orders/{id}",
    HttpMethod.GET,
    new HttpEntity<Void>(conditionalHeaders),
    OrderDto.class,
    "42");
```

If the server returns `304 Not Modified`, the response has no body. A valid cached representation must be available to reuse; you cannot manufacture a fresh `OrderDto` from an empty body. Whether `304` surfaces via the error handler or is handled internally must be verified against your Spring/transport setup.

## 9. URI Templates, Path Variables, and Query Parameters

RestTemplate supports URI variables:

```java
// Varargs: positional variable substitution.
OrderDto first = restTemplate.getForObject(
    "https://api.partner.example/v1/orders/{id}",
    OrderDto.class,
    "42");

// Map: named variable substitution.
OrderDto second = restTemplate.getForObject(
    "https://api.partner.example/v1/orders/{id}",
    OrderDto.class,
    java.util.Map.of("id", "42"));
```

**Do not concatenate** user input directly into URLs or pre-encode and then pass through a template, as this risks query injection, improper escaping, or double encoding. If an API uses repeated parameters, preserve all values sharing a name rather than forcing them into `Map<String, String>`.

Example using `UriComponentsBuilder` to build an encoded `URI`:

```java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.UriComponentsBuilder;

URI uri = UriComponentsBuilder
    .fromUriString("https://api.partner.example")
    .path("/v1/orders")
    .queryParam("status", "PAID", "SHIPPED")
    .queryParam("q", "{term}")
    .encode()
    .buildAndExpand(Map.of("term", "C++ & Java"))
    .toUri();

ResponseEntity<OrderDto[]> result =
    restTemplate.getForEntity(uri, OrderDto[].class);
```

Here, calling `encode()` on the builder and expanding URI variables encodes `term` according to Spring settings; literal `+` signs must be encoded properly so servers using form-style query parsers do not mistake them for spaces. Passing a **`URI` object** instructs RestTemplate to use the prebuilt URI rather than re-processing a URL String as a URI template.

Two query forms:

```text
?status=PAID&status=SHIPPED
?status=PAID,SHIPPED
```

**They are not automatically equivalent.** List serialization (repeated keys vs. comma-separated), empty parameters, `null`, sort order, and absent values must follow the API contract; test the raw URI sent to an HTTP stub.

## 10. Exceptions and the Default `ResponseErrorHandler`

`RestTemplate` processes response statuses via `ResponseErrorHandler`. Typically `DefaultResponseErrorHandler` treats `4xx` and `5xx` as errors, throwing an exception before convenience methods return normally.

| Observation | Typical Exception | How to Handle |
| --- | --- | --- |
| `404 Not Found` | `HttpClientErrorException.NotFound` or superclass `HttpClientErrorException` | Map to not-found if specified by contract |
| `400`, `401`, `403`, `409`, `412`, `429` | `HttpClientErrorException` and subtypes where applicable | Use status/headers; distinguish invalid input, permissions, conflicts, quotas |
| `500`, `502`, `503`, `504` | `HttpServerErrorException` | Classify transient downstream failures, conditional retry |
| DNS, connect reset, TLS, read timeout | `ResourceAccessException` (often wrapping `IOException`) | No reliable HTTP status if no complete response arrived |
| No suitable converter, unreadable JSON/body | `RestClientException` and subtypes | Distinguish content-type, parse, or schema mismatches from HTTP errors |
| Successful response with empty body | May **not throw** and return `null` | Validate against endpoint contract |

### Example Preserving HTTP Error Status

```java
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientException;

try {
    ResponseEntity<OrderDto> response = restTemplate.getForEntity(
        "https://api.partner.example/v1/orders/{id}",
        OrderDto.class,
        "42");
    // Validate success status and body.
} catch (HttpStatusCodeException ex) {
    int httpStatus = ex.getStatusCode().value();
    HttpHeaders responseHeaders = ex.getResponseHeaders();
    String responseBody = ex.getResponseBodyAsString();
    // Retain status/headers for classification. Do not log raw error body.
} catch (ResourceAccessException ex) {
    // Transport/TLS/timeout. Do not fabricate HTTP 503 for I/O exceptions.
} catch (RestClientException ex) {
    // Conversion, request preparation, or other RestTemplate errors.
}
```

`HttpStatusCodeException` carries status, response headers, and possibly an error body; however, the error body may be empty, HTML, or invalid JSON. In large applications, standardize an error model distinguishing **HTTP error**, **transport failure**, **invalid remote response**, and **business error**, while preserving the root cause.

### Should You Replace `ResponseErrorHandler` to Receive Every Status?

You can, but do so deliberately. An error handler that **does not treat `404`/`503` as errors** causes `getForObject`/`getForEntity` to attempt parsing error responses using the success DTO type, potentially leading to nulls or confusing converter errors. If you need to handle all statuses manually, build an adapter using `exchange`/`execute` or a dedicated error handler with well-defined error DTOs and targeted tests.

**Do not change the global error handler on a shared RestTemplate just for one endpoint** if other adapters rely on default exception behavior.

## 11. Configuring RestTemplate for a Reliable HTTP Client

### 11.1. Timeouts and Request Factory

A `RestTemplate` created via the default constructor gets a framework/environment-dependent request factory. Never rely on environment default timeouts; set them according to SLOs and verify the active request factory.

Example with `SimpleClientHttpRequestFactory`:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

SimpleClientHttpRequestFactory requestFactory =
    new SimpleClientHttpRequestFactory();
requestFactory.setConnectTimeout(2_000); // milliseconds
requestFactory.setReadTimeout(5_000);    // milliseconds

RestTemplate restTemplate = new RestTemplate(requestFactory);
```

This sets transport **connect timeout** and **read timeout**. It is not an overall deadline for the entire integration work, including retries/backoff and business processing. If you need connection pooling, resource bounds, PATCH, proxy, or advanced TLS, use an appropriate request factory such as `HttpComponentsClientHttpRequestFactory` with compatible dependencies; configure connection pools and timeouts on the actual transport in use.

**Mind versions:** Request factory timeout configuration APIs can change across Spring and Apache HttpClient versions. Do not copy pool settings from another library without checking the version and how the request factory applies them.

### 11.2. Bean Reuse and Converter Configuration

A configured `RestTemplate` is usually created **once**, injected into adapters via dependency injection, and reused. Configure interceptors, message converters, error handlers, and request factories **before** concurrent requests run; avoid mutating a shared instance while active.

Important converters:

- JSON: `MappingJackson2HttpMessageConverter` when Jackson is configured.
- String/text: `StringHttpMessageConverter`.
- Binary/byte array: `ByteArrayHttpMessageConverter`.
- Form data: `FormHttpMessageConverter` or equivalent depending on configuration.

Converters choose how to handle payloads based on class and media type. Having Jackson does not replace schema validation; `200` JSON `{}` can still lack required fields. `Content-Type: text/html` from a gateway should never be forced to parse as `OrderDto`.

### 11.3. Interceptors, Authentication, and Observability

`ClientHttpRequestInterceptor` can inject headers, trace IDs, and measure latency. Never log raw `Authorization`, cookies, sensitive queries, or transaction bodies. If an interceptor reads the entire response body to log it, it can exhaust the stream before the message converter runs; buffering and memory limits must be designed carefully.

HTTPS/TLS is enforced by the request factory and HTTP transport; ensure server truststores/certificates, hostname validation, and mTLS if required by the partner. Never disable certificate verification just to silence `SSLHandshakeException`; that indicates a configuration or environment issue to investigate.

## 12. Rules for Handling Empty Responses, Wrong Content-Type, and Malformed JSON

Because convenience methods decode bodies automatically, adapters must actively distinguish:

| Response | With RestTemplate | Business Rule |
| --- | --- | --- |
| `GET 200` + valid JSON object | `getForObject` returns DTO | Validate business fields |
| `GET 200` + empty body | May return `null` | If contract requires DTO: **invalid remote response** |
| `GET 200` + JSON `null` | May yield `null` or converter result | Distinguish from no-content per contract |
| `GET 200` + `Content-Type: text/html` | May find no suitable converter | Investigate route, proxy, auth; do not parse HTML as DTO |
| `GET 200` + malformed JSON | Decode/conversion exception | Classify as **invalid response**, do not retry infinitely |
| `GET 404` + error JSON or empty body | Default handler throws HTTP exception | Preserve status; map to not-found if contracted |
| `POST 201` + `Location`, optional body | `postForEntity` provides status/headers | Do not require a DTO if the API only guarantees Location |
| `PUT/PATCH/DELETE 204` | Success with no content | Do not parse body; capture ETag/metadata via `exchange` if needed |
| `GET 503` + gateway HTML | HTTP server error exception | Preserve `503`, consider retry per contract and deadline |
| DNS/TLS/timeout failure | `ResourceAccessException` | No reliable HTTP status; handle transport separately |

When you want to inspect the raw bytes received rather than letting a converter decide, you can call `getForEntity(..., byte[].class)` and then check status, `Content-Type`, size, and parse manually. However, `byte[]` **buffers the entire body**; bound sizes and use streaming if the endpoint can return large files.

## 13. Optimizing DTO Types and Response Validation

### 13.1. Clear DTOs and Required-Field Validation

```java
public class OrderDto {
    public String id;
    public String status;
    // Constructors/getters/validation can be added as needed by the app.
}
```

If the server returns `{"id":null,"status":"PAID"}`, Jackson can map it to a non-null `OrderDto`. Therefore, perform explicit validation: `id` non-blank, `status` within valid enum values, numeric or date/time fields within constraints. Use Bean Validation / Jakarta Validation where appropriate, noting that `RestTemplate` deserializing a response **does not automatically guarantee business validation ran**.

### 13.2. When Responses Are Too Large

`getForObject(..., String.class)`, `getForObject(..., byte[].class)`, or huge DTO lists can keep the entire response in memory. For large downloads/streams, `RestTemplate.execute(...)` with a `ResponseExtractor` can read the response stream **inside the callback** and write to a managed destination.

Never return the raw `InputStream` from a `ResponseExtractor` to read after `execute` finishes: the response may already be closed. Read/write within the extractor scope, close streams/resources per contract, and enforce size limits.

Conceptual flow:

```text
RestTemplate.execute(...)
  -> ResponseExtractor
       -> inspect status + headers
       -> read stream in chunks
       -> write safely to temporary file
       -> verify checksum/size if supported by API
  -> close response and finish extractor
```

## 14. Testing with `MockRestServiceServer`

Spring's `MockRestServiceServer` verifies requests and simulates responses for a `RestTemplate`. It is suitable for asserting method, path, headers, body, JSON conversion, and default error-status behavior **without real network calls**.

### 14.1. JUnit 5: `getForEntity` Receiving Status, Headers, and Body

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

class RestTemplateConvenienceMethodsTest {
    public static class OrderDto {
        public String id;
        public String status;
    }

    @Test
    void getForEntityPreservesHeadersStatusAndBody() {
        RestTemplate client = new RestTemplate();
        MockRestServiceServer server =
            MockRestServiceServer.createServer(client);

        server.expect(requestTo(
                "https://api.partner.example/v1/orders/42"))
            .andExpect(method(HttpMethod.GET))
            .andRespond(withSuccess(
                "{\"id\":\"42\",\"status\":\"PAID\"}",
                MediaType.APPLICATION_JSON)
                .header("ETag", "\"order-v3\""));

        ResponseEntity<OrderDto> response = client.getForEntity(
            "https://api.partner.example/v1/orders/{id}",
            OrderDto.class,
            "42");

        assertEquals(200, response.getStatusCode().value());
        assertEquals("\"order-v3\"", response.getHeaders().getETag());
        assertNotNull(response.getBody());
        assertEquals("42", response.getBody().id);
        assertEquals("PAID", response.getBody().status);
        server.verify();
    }
}
```

This example requires `spring-test`, JUnit 5, and a JSON message converter (usually Jackson) on the test classpath. `MockRestServiceServer` verifies **contracts at the RestTemplate level** but does not test DNS/TLS, proxies, connection pooling, or real network timeouts. For those, use a loopback HTTP stub or a staging environment with real transport.

### 14.2. Recommended Test Matrix

| Case | Convenience API | Expectation |
| --- | --- | --- |
| GET `200` + JSON object | `getForObject` | DTO parsed, validation passes |
| GET `200` + `ETag` | `getForEntity` | Status, headers, and body read |
| GET `200` + empty body | `getForObject`/`getForEntity` | Adapter rejects `null` if contract requires object |
| GET `404` | `getForEntity` | Default handler throws `HttpClientErrorException` with status `404` |
| GET `503` + HTML | `getForEntity` | Preserves `503`, does not try to parse HTML into success DTO |
| POST `201` + `Location` | `postForEntity` | Reads status/Location/DTO; verifies JSON request |
| POST `202` without body | `postForEntity` | Distinguishes accepted from business completion |
| PUT `204` + ETag | `exchange` | Reads new ETag despite empty body |
| DELETE `404` when already deleted | `delete` | Classified per contract; does not assume `void` always means success |
| HEAD returning metadata | `headForHeaders` | Expects no response body |
| OPTIONS returning `Allow` | `optionsForAllow` | Correctly parses advertised method set |
| PATCH via supporting request factory | `patchForObject` | PATCH method actually sent, accurate media type |
| PATCH via unsupported factory | `patchForObject` | Clear transport error; never silently converts to POST |
| GET with repeated query + `+` char | `getForEntity(URI, ...)` | Raw URI preserves all parameters and encodes properly |
| Malformed JSON/schema | GET/POST | Classified as invalid remote response, not swallowed as null |
| DNS/TLS/connection reset/timeout | Any method | Distinguishes I/O from HTTP status; retries per idempotency |
| Concurrent calls/large response | GET/POST | No connection leaks, bounded timeouts and memory |

### 14.3. Distinguishing Java Method Testing from Real Connection Testing

`MockRestServiceServer` replaces request/response handling in tests, making it great for verifying converters and error handlers. To verify `SimpleClientHttpRequestFactory` vs. `HttpComponentsClientHttpRequestFactory`, or test timeouts, keep-alive, PATCH, TLS, proxies, and mid-body resets, you need a **real** HTTP/HTTPS stub alongside the production request factory. Passing mock-server tests alone does not prove the production request factory supports all transport behaviors.

## 15. Common Mistakes When Using Convenience Methods

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `getForObject` then needing ETag | Response metadata is lost | Switch to `getForEntity` or `exchange` |
| Treating `getForObject == null` as `404` | Hides contract-violating empty `200` | Check contract and classify response |
| Assuming `getForEntity` returns an object for `404` | Ignores default error handler | Catch `HttpStatusCodeException` or handle intentionally |
| Sending POST body without checking `Content-Type` | Server misinterprets format | Attach `HttpEntity` and media type |
| Retrying POST after timeout because JSON is replayable | Creates duplicate orders/payments | Idempotency key/reconciliation |
| Using `put` when ETag header is needed | Loses required metadata | Use `exchange` |
| Calling `patchForObject` on unsupported transport | `ProtocolException` or request failure | Use a factory supporting PATCH |
| Passing `204` through mandatory JSON parser | False errors on valid response | Use `Void.class` or bodyless handling |
| Concatenating URLs with raw input, double encoding | Broken queries, may turn data into parameters | URI builder + template variables |
| Parsing `List<OrderDto>` response via `List.class` | Loses generic element type | `ParameterizedTypeReference` |
| Configuring timeouts without confirming factory | Timeouts behave unexpectedly | Test with real transport |
| Logging response body/token when catching exception | Leaks partner/user data | Log only metadata + correlation ID |

## 16. Applied Exercise

A shipping application integrates with three endpoints:

1. `GET /shipments/42` returns `200` with `ShipmentDto`, `ETag`, and `Last-Modified`.
2. `POST /shipments` creates a shipment, returning either `201 Created` + `Location` or `202 Accepted` when processed in the background.
3. `DELETE /draft-shipments/42` usually returns `204`; occasionally `404` because the draft shipment was already deleted.

**Question 1:** Choose `getForObject` or `getForEntity` for endpoint (1)?

**Answer:** `getForEntity`, because you need to store `ETag`/`Last-Modified` alongside the DTO for conditional updates or cache management.

**Question 2:** Why is `postForEntity` better than `postForLocation` for endpoint (2)?

**Answer:** You need to distinguish `201` from `202` and may need the response body, not just `Location`.

**Question 3:** If POST times out after the server may have created the shipment, can you immediately retry?

**Answer:** Only if the contract supports idempotency/deduplication or you have a way to determine the first attempt's outcome. Otherwise, business state is unknown and requires reconciliation.

**Question 4:** Should every `HttpClientErrorException.NotFound` on DELETE be turned into success?

**Answer:** Only if the endpoint contract defines "resource already absent" as an acceptable outcome. Some `404`s indicate a wrong URI, token/permission issue, or invalid identifier and must be handled differently.

**Question 5:** If GET returns `200` with an empty body and `getForObject` returns `null`, can you instantiate `new ShipmentDto()`?

**Answer:** No, if the contract requires a JSON object. That is a contract-violating response and should be clearly classified as an error.

**Question 6:** If you need to send `PATCH` with `If-Match`, receive `204`, and still capture the new ETag, what should you use?

**Answer:** `exchange(HttpMethod.PATCH, HttpEntity, Void.class)` with a request factory that actually supports PATCH; read status/headers via `ResponseEntity<Void>`.

## 17. Checklist for Using RestTemplate in Service Integrations

- [ ] Choose the HTTP method per contract, then pick `getForObject`/`getForEntity`/`postForEntity`/`exchange` matching metadata needs.
- [ ] Understand that `getForObject` and `postForObject` can return `null`; validate bodies against status and contract.
- [ ] Use `getForEntity`/`postForEntity` when status, headers, ETag, Location, or distinct success codes are needed.
- [ ] Use `HttpEntity`/`HttpHeaders` for Authorization, Accept, Content-Type, and Idempotency-Key.
- [ ] For PUT/PATCH/DELETE needing conditional headers or response metadata, use `exchange`.
- [ ] Confirm the request factory supports PATCH and desired timeouts/connection pooling.
- [ ] Distinguish `HttpStatusCodeException`, `ResourceAccessException`, and decode/schema errors; never invent HTTP statuses for network errors.
- [ ] Do not retry side-effecting POST operations without idempotency/reconciliation; do not retry infinitely on `503`.
- [ ] Use URI templates/URI builders, encode data exactly once, and test repeated query parameters.
- [ ] For JSON arrays/generics, use `ParameterizedTypeReference` or valid array DTOs.
- [ ] Use a stably configured, reused `RestTemplate`; control timeouts/deadlines, body limits, and logged fields.
- [ ] Test statuses `200`/`201`/`202`/`204`/`404`/`409`/`412`/`429`/`503`, malformed JSON, empty bodies, and network errors with an appropriate transport.

**Key takeaway:** **`getForObject`** is minimal when only the body is needed; **`getForEntity`** preserves status/headers/body; **`postForEntity`** is especially useful for resource creation results and `Location`; convenience methods `put`, `delete`, `headForHeaders`, and `optionsForAllow` keep code concise when extra metadata is unnecessary. When you must control headers, conditional requests, generic responses, or streaming, choose **`exchange`/`execute`**. A reliable RestTemplate adapter always preserves HTTP contracts, classifies errors accurately, and governs timeouts, retries, connections, and sensitive data.
