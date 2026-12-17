# Fluent API for GET, POST, PUT, PATCH, and DELETE

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must construct the right URI, method, headers, and body, accurately recognize responses/errors, and enforce authentication, timeouts, retries, and connection management per service contract. **Spring RestClient** provides a synchronous *fluent*-style API: you read a chain of calls almost like a sentence describing an HTTP request, rather than manually constructing requests and handling byte streams on every call.

This lesson belongs to the **Spring RestClient** chapter and focuses on the five common methods: **GET, POST, PUT, PATCH, and DELETE**. Examples run on Java 17+ and Spring Framework 6.1+ (`RestClient` was introduced in Spring Framework 6.1). The host `https://api.partner.example` is only an illustrative address; real applications require actual endpoints, authentication, and API contracts.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the call chain structure `RestClient.builder() → get()/post()/put()/patch()/delete() → uri()/headers()/body() → retrieve()/exchange()`.
2. Construct GET requests with path variables, query parameters, and `Accept`; avoid unsafe URI string concatenation.
3. Construct POST/PUT/PATCH requests with DTOs, `Content-Type`, and JSON message converters matching the contract.
4. Construct DELETE requests, handle responses without a body, and understand that idempotency does not mean identical status codes on every call.
5. Distinguish `retrieve().body()`, `retrieve().toEntity()`, `retrieve().toBodilessEntity()`, and `exchange()`.
6. Classify 4xx/5xx, network/timeout, and redirect errors, avoiding retrying unsafe write operations.
7. Choose an appropriate `ClientHttpRequestFactory` (JDK, Apache HttpClient 5, etc.) and understand that transport behavior is not solely determined by the fluent API.
8. Write unit/integration tests verifying methods, URIs, headers, bodies, and error scenarios before deploying the client to production.

## 2. How Spring RestClient works

`RestClient` resides in `org.springframework.web.client`. It is a **synchronous HTTP client**: terminal calls such as `retrieve().body(...)` or `exchange(...)` execute I/O and typically block the calling thread until a result or error occurs. Support for HTTP/2, connection pooling, TLS, proxies, or redirects depends on the configured underlying **HTTP request factory/engine**.

~~~mermaid
flowchart LR
    A["Business logic: get/create/update/delete order"] --> B["RestClient fluent API"]
    B --> C["URI builder, headers, body"]
    C --> D["HttpMessageConverter: JSON/text/binary"]
    D --> E["ClientHttpRequestFactory"]
    E --> F["JDK HttpClient / Apache HttpClient 5 / other engine"]
    F --> G["Partner service"]
    G --> H["HTTP status + headers + response bytes"]
    H --> I["retrieve / exchange"]
    I --> J["DTO, ResponseEntity, or exception"]
~~~

Layers to understand separately:

| Layer | Question it answers | Example |
| --- | --- | --- |
| **Fluent request spec** | Which method, URI, headers, and body to send? | `.post().uri("/orders").body(dto)` |
| **HTTP message converter** | How are Java DTOs converted to/from bytes? | Jackson JSON converter, String converter |
| **ClientHttpRequestFactory** | How are connections, timeouts, proxies, TLS, and redirects executed? | `JdkClientHttpRequestFactory` or `HttpComponentsClientHttpRequestFactory` |
| **Response spec** | How are body, headers, status read, and errors mapped? | `retrieve().toEntity(OrderView.class)` |
| **Business logic** | When to retry, use idempotency keys, check permissions? | Service/gateway policy |

Setting `Content-Type: application/json` does not automatically turn a `String` or DTO into valid JSON. A **message converter** must support the data type and corresponding media type. Likewise, seeing a `200` response does not prove the data parsed into the expected schema.

## 3. Initializing and reusing RestClient

### 3.1. Simple RestClient

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .defaultHeader(
                HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
        .build();
~~~

`baseUrl(...)` is applied to relative URIs. `defaultHeader(...)` supplies a default header when the request has not set that header per builder rules. Do not put per-user/tenant tokens into default headers of a **shared client** if credentials change per request.

Once built, `RestClient` can be shared across calls to avoid repetitive configuration. However, connection policies depend on the engine; creating a new `RestClient` for every API call is usually unnecessary and makes pool/transport resource management difficult.

### 3.2. Choosing a transport explicitly

To use the JDK HttpClient underneath:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdkClient);

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(factory)
        .build();
~~~

In production, add response/read timeouts, a business deadline, and pool policies if supported by the backend. **`connectTimeout` is not the deadline for the entire call**; do not conclude a request will always finish within two seconds merely because the connect timeout is two seconds.

If the application uses Apache HttpClient 5:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

CloseableHttpClient apache = HttpClients.custom()
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();

// Close apache/connection manager on application shutdown.
~~~

`RestClient` does not replace engine lifecycle management. For long-term use, declare the transport/client as managed beans with shutdown cleanup when the application stops. Retry, redirect, and PATCH behavior can differ between `JdkClientHttpRequestFactory`, Apache factory, and other factories; test with the exact production backend.

### 3.3. Do not confuse with other APIs

| API | Style | When appropriate |
| --- | --- | --- |
| **RestClient** | Synchronous, fluent | Synchronous Spring MVC/worker applications; readable chains and converters |
| **RestTemplate** | Synchronous, methods like `getForObject`/`exchange` | Legacy code or existing systems; `RestClient` offers a more modern fluent API |
| **WebClient** | Reactive, `Mono`/`Flux` | Reactive applications requiring backpressure/async pipelines |
| **JDK HttpClient** | Standard JDK HTTP client | Direct control over requests/`BodyPublisher` without high-level Spring APIs |

Method names like `post()` may look similar, but **execution models are not the same**. `RestClient` is a blocking API; do not assume it becomes non-blocking just because the chain resembles `WebClient`.

## 4. Fluent syntax: from request spec to response spec

A typical chain:

~~~java
OrderView order = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(OrderView.class);
~~~

Each part has a distinct role:

1. `get()` chooses HTTP method **GET** and creates a request spec.
2. `uri("/v1/orders/{id}", "A-42")` resolves the path variable via the URI template.
3. `accept(MediaType.APPLICATION_JSON)` requests the server to return JSON.
4. `retrieve()` opens the response spec using default handling (including error status handling).
5. `body(OrderView.class)` executes the call and uses a converter to decode the body into a DTO.

For methods with a body, you typically add `contentType(...)` and `body(...)` **before** `retrieve()`. A chain without a corresponding terminal operation does not necessarily perform an HTTP exchange.

~~~mermaid
flowchart TD
    A["Shared RestClient"] --> B{"Choose HTTP method"}
    B --> C["get / post / put / patch / delete"]
    C --> D["uri + headers + accept / contentType"]
    D --> E{"Has request body?"}
    E -- Yes --> F["body(dto / text / resource)"]
    E -- No --> G["No body attached"]
    F --> H{"How to handle response"}
    G --> H
    H --> I["retrieve().body / toEntity / toBodilessEntity"]
    H --> J["exchange((request,response) -> ...)"]
    I --> K["Decode + default status handling"]
    J --> L["Full control reading status/body in callback"]
~~~

## 5. GET: retrieving resources and query parameters

### 5.1. GET a single order

~~~java
import org.springframework.http.MediaType;

OrderView found = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(OrderView.class);
~~~

A successful response may be `200 OK` containing a JSON object. If the endpoint returns `204 No Content`, `body(OrderView.class)` may return `null`. Establish the contract: does a single-order lookup require a body, or is absence allowed?

**GET is a safe and idempotent method** under HTTP semantics. However, it still requires authorization, timeouts, and avoiding infinite retries. Do not send a GET body unless explicitly specified by the API, as proxies/servers may handle it inconsistently.

### 5.2. GET a paginated list

~~~java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;

List<OrderView> orders = restClient.get()
        .uri(builder -> builder
                .path("/v1/orders")
                .queryParam("page", 1)
                .queryParam("size", 20)
                .queryParam("status", "PAID")
                .build())
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(new ParameterizedTypeReference<List<OrderView>>() {});
~~~

For the generic type `List<OrderView>`, use `ParameterizedTypeReference` so the converter knows the element type. `List.class` only conveys the raw type, which can cause elements to map to generic structures like `Map` instead of `OrderView`.

Before building the URI, validate `page >= 1` and that `size` is within server-allowed bounds. Do not silently "fix" `size=0` to a default if the contract treats it as invalid.

### 5.3. Queries containing special characters

Suppose the keyword is `"cà phê & bánh"`. Do not concatenate `"?keyword=" + keyword` because `&` alters query structure. Use a **URI template variable** so the builder encodes the value in context:

~~~java
import java.util.Map;

String keyword = "cà phê & bánh";

List<OrderView> result = restClient.get()
        .uri(builder -> builder
                .path("/v1/orders")
                .queryParam("keyword", "{keyword}")
                .build(Map.of("keyword", keyword)))
        .retrieve()
        .body(new ParameterizedTypeReference<List<OrderView>>() {});
~~~

Actual encoding behavior depends on the `UriBuilderFactory`/encoding mode configuration. Under standard Spring configuration, URI variable values are encoded so that `&` does not create an extra query key. **Do not pre-percent-encode and then ask the builder to encode again**, as that easily creates double encoding (e.g., `%20` becomes `%2520`). Test against a real server to confirm the decoded keyword retains its exact meaning.

For `tenantId`/`orderId` in paths, always validate the value domain; encoding does not replace authorization checks or prevent path segment injection.

## 6. POST: creating resources or executing operations

POST typically carries a request body and can cause side effects. Suppose the API accepts JSON:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-order-A42

{"sku":"CA-PHE","quantity":2,"note":"Cà phê sữa"}
~~~

### 6.1. POST a DTO via a message converter

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

CreateOrderRequest input = new CreateOrderRequest(
        "CA-PHE", 2, "Cà phê sữa");

ResponseEntity<OrderView> response = restClient.post()
        .uri("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .header("Idempotency-Key", "create-order-A42")
        .body(input)
        .retrieve()
        .toEntity(OrderView.class);

int status = response.getStatusCode().value();
OrderView created = response.getBody();
java.net.URI location = response.getHeaders().getLocation();
~~~

`.body(input)` does not call `toString()` to produce JSON. Spring selects an **`HttpMessageConverter`** based on the object, media type, and converters on the classpath. With the Jackson converter, records/DTOs are serialized to JSON; if an appropriate converter is missing, the operation may fail before or when sending the request.

**`201 Created`** is commonly used when creating a resource. `Location`, if present, may indicate the URI of the newly created resource; **201 + Location is not a redirect**. Do not assume every successful POST returns 201 and a JSON object: the server may return 200/202/204 depending on the contract.

### 6.2. Why use `toEntity` instead of `body`?

`retrieve().body(OrderView.class)` returns the decoded value without preserving full status/header metadata for the caller. `retrieve().toEntity(OrderView.class)` returns `ResponseEntity<OrderView>` containing **status, headers, and body**.

Resource-creating POSTs commonly need to handle:

- `201`: extract the resource and `Location`.
- `202`: the job was accepted but may not be finished yet; read the job ID/URL per contract.
- `204`: succeeded without a body; do not attempt to parse JSON.
- `409` or `422`: state/data errors per contract.
- Timeout after POST: the server may already have created the resource; do not retry blindly.

### 6.3. `Idempotency-Key` and retries

`Idempotency-Key` is useful if **the server implements** duplicate-request recognition. A POST with a body may be technically replayable, yet **does not automatically become idempotent**. When retrying the same operation, keep the exact same key, payload, scope, and retry budget; avoid generating a new key on each attempt.

For payment/order-creation POSTs, when the client hits a timeout after sending the body, you cannot infer that the server did not write data. Query the status or rely on contract-backed idempotency before retrying.

## 7. PUT: replacing resource state per contract

PUT means setting the representation of the target resource. It is **idempotent in intended effect** under HTTP: repeating the same request produces an equivalent replacement effect, even if subsequent status codes/metrics/logs differ.

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

ReplaceOrderRequest replacement = new ReplaceOrderRequest(
        "CA-PHE", 3, "Ít đá");

ResponseEntity<Void> response = restClient.put()
        .uri("/v1/orders/{id}", "A-42")
        .contentType(MediaType.APPLICATION_JSON)
        .body(replacement)
        .retrieve()
        .toBodilessEntity();

System.out.println("HTTP " + response.getStatusCode().value());
~~~

Use `toBodilessEntity()` when only status/headers are needed and parsing a response body is unnecessary. A server returning `204 No Content` is a common case; **do not force every PUT to return 204**. If the server returns JSON of the updated resource, `toEntity(OrderView.class)` can be chosen.

### 7.1. PUT is not PATCH

Do not casually send only a single field via PUT if the contract defines PUT as a **full replacement**. A representation missing fields may be interpreted as clearing/resetting omitted fields. Conversely, some real-world APIs define PUT in custom ways; the client must follow the actual contract rather than inferring.

### 7.2. Protecting concurrent updates with ETag

Suppose the caller read the resource with ETag `"v7"` and wants to avoid overwriting newer updates:

~~~java
ResponseEntity<Void> response = restClient.put()
        .uri("/v1/orders/{id}", "A-42")
        .header("If-Match", "\"v7\"")
        .contentType(MediaType.APPLICATION_JSON)
        .body(replacement)
        .retrieve()
        .toBodilessEntity();
~~~

The server may return **412 Precondition Failed** if the ETag no longer matches. ETag/`If-Match` only work properly if the server issues and validates validators per contract; do not fabricate ETags from arbitrary timestamps and treat them as optimistic concurrency guarantees.

## 8. PATCH: partial updates by media type

PATCH sends a **patch document** describing changes; syntax and semantics depend on `Content-Type`. There is no single way to apply PATCH across all servers.

Two common media types:

| Media type | Payload shape | Semantics example |
| --- | --- | --- |
| **`application/merge-patch+json`** | JSON object containing fields to change | `{"status":"PAID"}` overwrites status field; `null` removes the field per Merge Patch spec |
| **`application/json-patch+json`** | Array of operations (add/remove/replace/test, etc.) | `[{"op":"replace","path":"/status","value":"PAID"}]` |

### 8.1. PATCH with JSON Merge Patch

~~~java
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

ResponseEntity<Void> changed = restClient.patch()
        .uri("/v1/orders/{id}", "A-42")
        .contentType(
                MediaType.parseMediaType("application/merge-patch+json"))
        .body(Map.of("status", "PAID"))
        .retrieve()
        .toBodilessEntity();
~~~

This is only a valid patch when the server API supports **JSON Merge Patch**. If a field must be set to `null`, do not use `Map.of(...)` because Java forbids null values in `Map.of`; use a DTO/`Map` that explicitly represents null and ensure the serializer is configured not to silently omit that field.

### 8.2. PATCH with JSON Patch

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.http.MediaType;

var operations = List.of(
        Map.of("op", "replace", "path", "/status", "value", "PAID"));

ResponseEntity<Void> updated = restClient.patch()
        .uri("/v1/orders/{id}", "A-42")
        .contentType(
                MediaType.parseMediaType("application/json-patch+json"))
        .body(operations)
        .retrieve()
        .toBodilessEntity();
~~~

The path `/status` is a **JSON Pointer** inside the target document to be patched, not the HTTP request's URI path. The server must still validate operations, permissions, schema, and race conditions.

**PATCH is not inherently idempotent.** A patch that "increments quantity by one" produces a different effect on every send, whereas "replace status with PAID" may be idempotent by design. Check the specific semantics, `If-Match` mechanism, or idempotency before retrying.

### 8.3. PATCH and request factory selection

Spring's `RestClient.patch()` is a high-level API. The ability to **actually send PATCH** depends on `ClientHttpRequestFactory`. Some implementations based on `HttpURLConnection` have restrictions on PATCH, whereas JDK `HttpClient` or Apache HttpClient 5 support custom methods more reliably.

If you encounter an exception like "Invalid HTTP method: PATCH" or similar, check the **actual factory/transport**, rather than unilaterally changing the contract by turning PATCH into POST. Do not send `X-HTTP-Method-Override` unless the partner specifies that mechanism.

## 9. DELETE: deletion requests and bodiless responses

~~~java
import org.springframework.http.ResponseEntity;

ResponseEntity<Void> removed = restClient.delete()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .toBodilessEntity();

System.out.println("Delete status = "
        + removed.getStatusCode().value());
~~~

DELETE typically has no request body in standard REST APIs. Some systems define DELETE with a body, though general HTTP semantics give no standardized meaning to a DELETE body; do not attach a body unless required by the contract. If sending a DELETE with a body is mandatory, `restClient.method(HttpMethod.DELETE)` provides a request spec for the explicit method, but backend and server support must be verified.

DELETE is idempotent in **intended effect**: after deletion, the resource no longer exists. However:

- The first call may return `204 No Content`.
- The second call may return `404 Not Found`.
- A service using soft-delete may have specific semantics for permissions and recoverability.

Do not treat 404 after DELETE as always meaning "delete failed". Depending on the contract, the application may consider "already absent" to be the desired state, but that decision must be explicit. Do not apply that rule blindly to every DELETE endpoint in the system.

## 10. Summary table of the five HTTP methods

| Method | Fluent chain | Common request body | Common response | Things to watch out for |
| --- | --- | --- | --- | --- |
| **GET** | `.get()` | Typically none | `.body(Dto.class)` / `.toEntity(...)` | Path/query encoding, caching, 404 |
| **POST** | `.post()` | DTO/JSON, form, file per contract | `.toEntity(Dto.class)` | 201/202, Location, idempotency |
| **PUT** | `.put()` | Full representation | `.toBodilessEntity()` or DTO | Idempotent, ETag, field overwriting |
| **PATCH** | `.patch()` | Patch document with right media type | `.toBodilessEntity()` or DTO | Not inherently idempotent, factory method support |
| **DELETE** | `.delete()` | Typically none | `.toBodilessEntity()` | Idempotent in effect, 204/404 |

**Sharing the same fluent API does not mean all five methods share the same retry policy.** Request semantics and body replayability determine when retries are permitted.

## 11. Headers, authentication, and bodies in the fluent API

### 11.1. Adding headers per call

~~~java
String token = credentialProvider.getAccessToken();
String correlationId = "req-7f12";

OrderView order = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .headers(headers -> {
            headers.setBearerAuth(token);
            headers.set("X-Correlation-Id", correlationId);
        })
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(OrderView.class);
~~~

`credentialProvider.getAccessToken()` in the example is an **assumed application API**; replace it with your real credential mechanism. `setBearerAuth(token)` takes the **token string**, not the full `"Bearer ..."` header value. The token must have the right scope/audience and must not be logged.

Use `headers(headers -> ...)` when setting multiple headers and wanting `set(...)`/`setBearerAuth(...)` semantics. Calls to `header(name, values...)` can append headers; avoid creating multiple `Authorization` values from defaults and per-request headers combining. Avoid overriding `Host`, `Content-Length`, and transport-managed headers.

### 11.2. Do not confuse Accept and Content-Type

~~~java
restClient.post()
        .uri("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .body(input)
        .retrieve()
        .toBodilessEntity();
~~~

- `Content-Type` describes the **request body**: JSON here.
- `Accept` describes the **response representation** the client expects to receive.
- `.body(input)` uses a converter to produce bytes. If no serializer is available or the content type is wrong, the server may return `415` or the client throws a converter error.
- When sending `text/plain`, select an explicit charset. For PDF files, do not convert bytes into text to send "for convenience".

### 11.3. Streaming bodies and multipart

Not every request carries small JSON. For multipart, a converter supporting `multipart/form-data` is needed and should generate the boundary:

~~~java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
parts.add("description", "Báo cáo tháng");
parts.add("file", new FileSystemResource(
        Path.of("reports", "monthly.pdf")));

ResponseEntity<Void> uploaded = restClient.post()
        .uri("/v1/reports")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(parts)
        .retrieve()
        .toBodilessEntity();
~~~

This snippet illustrates the fluent API for a multipart body; check size limits, each part's media type, and field names against the contract. For large uploads, choose an appropriate streaming strategy and transport; do not buffer the entire payload in RAM by default solely for retries.

## 12. Handling responses: body, entity, bodiless, and exchange

### 12.1. `retrieve()` for common cases

`retrieve()` creates a `ResponseSpec` and exposes terminal methods:

~~~java
// Only need DTO:
OrderView a = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .body(OrderView.class);

// Need status/headers and DTO:
ResponseEntity<OrderView> b = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .toEntity(OrderView.class);

// Only need status/headers, do not parse body:
ResponseEntity<Void> c = restClient.delete()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .toBodilessEntity();
~~~

`ResponseEntity<T>` holds status, headers, and body. Do not use `toBodilessEntity()` if business JSON in the response must be read. Conversely, do not parse a `204 No Content` as a required DTO.

By **default**, `retrieve()` raises an exception for **4xx/5xx** statuses (such as subclasses of `RestClientResponseException`), unless a custom handler is registered. A 404 response does not automatically turn into `null` just because the method return type is a DTO. **HTTP status and transport exceptions are two different things.**

### 12.2. `onStatus()` for custom error handling

~~~java
OrderView result = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new IllegalArgumentException(
                            "Order không tồn tại");
                })
        .body(OrderView.class);
~~~

`onStatus` maps a specific status to an appropriate exception. In a real application, define dedicated exceptions (such as `OrderNotFoundException`) and stable error codes rather than throwing arbitrary `IllegalArgumentException`s.

Handlers can also read the error body per contract, but **must bound size and respect charset/media type**. Do not log raw response bodies if they may contain sensitive data. If all 4xx/5xx errors should follow one consistent policy, consider `defaultStatusHandler` when configuring the builder and ensure no overlap with per-call handlers.

### 12.3. `exchange()` when full status control is needed

Unlike `retrieve()`, `exchange((request, response) -> ...)` passes the raw response to a callback. **Status handlers attached to `retrieve` do not apply to `exchange`**: you must inspect the status and read the body yourself if needed.

~~~java
import java.util.Optional;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

Optional<OrderView> maybeOrder = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .exchange((request, response) -> {
            int code = response.getStatusCode().value();

            if (code == 404 || code == 204) {
                return Optional.empty();
            }
            if (code < 200 || code >= 300) {
                throw new IllegalStateException(
                        "Partner returned HTTP " + code);
            }

            // Read immediately while the callback still owns the response.
            try (var inputStream = response.getBody()) {
                return Optional.of(
                        mapper.readValue(inputStream, OrderView.class));
            }
        });
~~~

This snippet assumes non-204 2xx responses contain valid JSON. Production code must verify `Content-Type`, maximum response body size, and schema before parsing. `exchange` **does not automatically turn 404 into an error** as `retrieve()` does by default; returning `Optional.empty()` on the `404` branch is an **intentional business decision**.

Do not return the raw `InputStream` out of `exchange` to read after the callback finishes: the response is closed per API lifecycle. When streaming large files, process data inside the exchange/stream callback scope, enforce byte limits, and manage resources appropriately.

### 12.4. Terminal operation selection table

| Need | API | Appropriate use case |
| --- | --- | --- |
| Only extract DTO body | `retrieve().body(OrderView.class)` | GET returning JSON with default status handling |
| Extract generic body | `retrieve().body(new ParameterizedTypeReference<List<OrderView>>() {})` | Lists/generic results |
| Extract headers/status too | `retrieve().toEntity(OrderView.class)` | POST 201 with `Location`/ETag |
| Only care about status/headers | `retrieve().toBodilessEntity()` | PUT/PATCH/DELETE returning 204 |
| Handle 404 as empty, selectively read body | `exchange((req,res) -> ...)` | Contract requires special status control |
| Custom error mapping | `retrieve().onStatus(...)` | Translating statuses to business exceptions |

## 13. DTOs and a business client class: a unified example

Place a dedicated class to hide HTTP details from the business layer. Below is a self-contained example for **all five methods**, using Spring `RestClient`, Java records, and JSON converters available in the application:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Objects;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

record OrderView(
        String id, String sku, int quantity, String status) {}

record CreateOrderRequest(
        String sku, int quantity, String note) {}

record ReplaceOrderRequest(
        String sku, int quantity, String note) {}

public final class PartnerOrdersClient {
    private final RestClient client;

    public PartnerOrdersClient(RestClient client) {
        this.client = Objects.requireNonNull(client);
    }

    public OrderView get(String id) {
        validateId(id);
        OrderView result = client.get()
                .uri("/v1/orders/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(OrderView.class);
        return Objects.requireNonNull(
                result, "API GET trả body rỗng");
    }

    public List<OrderView> list(int page, int size) {
        if (page < 1 || size < 1 || size > 100) {
            throw new IllegalArgumentException("Sai phân trang");
        }

        List<OrderView> result = client.get()
                .uri(builder -> builder
                        .path("/v1/orders")
                        .queryParam("page", page)
                        .queryParam("size", size)
                        .build())
                .retrieve()
                .body(
                        new ParameterizedTypeReference<
                                List<OrderView>>() {});
        return Objects.requireNonNull(
                result, "API danh sách trả body rỗng");
    }

    public ResponseEntity<OrderView> create(
            CreateOrderRequest input, String idempotencyKey) {
        Objects.requireNonNull(input);
        if (input.sku() == null || input.sku().isBlank()
                || input.quantity() <= 0) {
            throw new IllegalArgumentException("Đơn hàng sai dữ liệu");
        }
        if (idempotencyKey == null || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException("Thiếu idempotency key");
        }

        return client.post()
                .uri("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", idempotencyKey)
                .body(input)
                .retrieve()
                .toEntity(OrderView.class);
    }

    public ResponseEntity<Void> replace(
            String id, ReplaceOrderRequest replacement) {
        validateId(id);
        Objects.requireNonNull(replacement);
        return client.put()
                .uri("/v1/orders/{id}", id)
                .contentType(MediaType.APPLICATION_JSON)
                .body(replacement)
                .retrieve()
                .toBodilessEntity();
    }

    public ResponseEntity<Void> updateStatus(
            String id, String status) {
        validateId(id);
        if (status == null
                || !List.of("NEW", "PAID", "CANCELLED")
                        .contains(status)) {
            throw new IllegalArgumentException("Status không hợp lệ");
        }
        return client.patch()
                .uri("/v1/orders/{id}", id)
                .contentType(
                        MediaType.parseMediaType(
                                "application/merge-patch+json"))
                .body(Map.of("status", status))
                .retrieve()
                .toBodilessEntity();
    }

    public ResponseEntity<Void> delete(String id) {
        validateId(id);
        return client.delete()
                .uri("/v1/orders/{id}", id)
                .retrieve()
                .toBodilessEntity();
    }

    private static void validateId(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new IllegalArgumentException("Order ID không hợp lệ");
        }
    }
}
~~~

**Intentional scope limitation of the example:** DTOs and validation only illustrate a simple order contract; there is no bearer-token provider, circuit breaker, structured business error mapping, quota, or overall deadline yet. In real use, add those policies at the appropriate boundaries.

Even though this class hides HTTP details, it still does not ensure the caller is authorized to access `id`: the server must authenticate and authorize independently. An ID regex only blocks malformed input, not unauthorized access.

## 14. Configuring network errors and timeouts at the right layer

`RestClient` expresses HTTP requests; it **does not automatically provide a complete business retry policy**. Timeouts and retries span multiple layers:

| Situation | What to distinguish | Handling direction |
| --- | --- | --- |
| DNS/connect/TLS failure | No valid HTTP response received | Classify transport error and active backend |
| Connect timeout | Time to establish new connection | Configure in transport/connection manager |
| Pool acquire timeout | Waiting to lease a connection from pool | Distinguish from TCP connect timeout |
| Read/response timeout | Waiting for response/bytes from downstream | May happen after server already processed the body |
| `400`/`415` | Server received request but data/media type invalid | Fix request; normally do not retry |
| `401`/`403` | Authentication/authorization issue | Check credentials/scope; avoid logging tokens |
| `404` | Resource does not exist | Can map to empty Optional per contract |
| `429`/`503` | Upstream rate-limited/unavailable | Backoff, `Retry-After`, retry budget, and idempotency |
| `301/302/303/307/308` | Redirect to another URI | Check method/body, origin, credentials, and policy |
| Network reset after POST | Unknown whether server executed | Do not retry blindly; idempotency/status check |

### 14.1. Catching HTTP errors separately from transport errors

~~~java
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

try {
    OrderView result = restClient.get()
            .uri("/v1/orders/{id}", "A-42")
            .retrieve()
            .body(OrderView.class);
} catch (RestClientResponseException ex) {
    // Server returned an HTTP status (4xx or 5xx with default handling).
    int code = ex.getStatusCode().value();
    System.err.println("HTTP status=" + code);
} catch (ResourceAccessException ex) {
    // I/O error (e.g., connection/timeout), does not inherently have an HTTP status.
    System.err.println("Transport failure="
            + ex.getClass().getSimpleName());
}
~~~

This example is only for classification; real applications should not use `System.err` as an observability system. Use a structured logger, redact sensitive info, and record route templates, correlation IDs, and error classes. Do not turn every failure into HTTP 500 in the client layer, as that erases the difference between upstream statuses and connection failures.

### 14.2. Retries must consider both semantics and body replayability

For an idempotent GET, **certain transient errors** can be retried within limits. For an order-creation POST, even if the JSON serializer can regenerate the bytes, the server may have created the order and lost the response. An idempotency key must be supported by the server and used consistently. PUT is HTTP-idempotent yet can still cause concurrency conflicts; PATCH is not inherently idempotent.

If both the underlying Apache HttpClient and an upper-level Resilience4j/application wrapper retry, total HTTP attempts can **multiply** unexpectedly. Cap attempts, enforce backoff/jitter and a shared deadline; measure actual physical requests instead of only counting fluent API calls.

## 15. URIs, redirects, and secrets: trust boundaries

`RestClient.baseUrl` comes from trusted configuration. Do not accept an arbitrary **full URL** from a caller and pass it to `uri(URI)` or a URI builder without validation, due to **SSRF** risk and sending Authorization headers to untrusted destinations.

Minimum policies:

- Validate allowed schemes, hostnames, and ports; in fixed integrations use an explicit upstream allowlist.
- Restrict cross-origin redirects and **HTTPS → HTTP downgrades**; re-evaluate credentials/scopes when the destination changes.
- Do not put tokens in query strings; prefer `Authorization` or contract-compliant auth mechanisms.
- Do not log raw URIs containing emails, tokens, or personal data; use **URI templates** and correlation IDs.
- Check timeouts and redirect hop counts; redirects can produce **multiple physical requests** for a single business call.
- Distinguish `201 Created + Location` from `3xx + Location`: only the latter triggers redirect handling.

Spring's fluent API does not automatically enforce all of these; they depend on the factory, credential management, and application policy.

## 16. Testing fluent requests with MockRestServiceServer

**Spring Test** provides `MockRestServiceServer` to verify requests produced by `RestClient` without needing a real network server. This tests **request specifications and message conversion** at the Spring layer, distinct from testing raw sockets, DNS/TLS, or connection pooling.

Example using JUnit 5, Spring Test, and JSON converters (typically included in a Spring Boot Web/Jackson setup):

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class PartnerOrdersClientTest {

    @Test
    void postSendsJsonAndReadsCreatedOrder() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.partner.example");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        RestClient restClient = builder.build();

        server.expect(
                    requestTo("https://api.partner.example/v1/orders"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON))
                .andExpect(content().json(
                        "{\"sku\":\"CA-PHE\","
                                + "\"quantity\":2,"
                                + "\"note\":\"Cà phê sữa\"}"))
                .andRespond(withStatus(HttpStatus.CREATED)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body("{\"id\":\"A-42\","
                                + "\"sku\":\"CA-PHE\","
                                + "\"quantity\":2,"
                                + "\"status\":\"NEW\"}"));

        PartnerOrdersClient client =
                new PartnerOrdersClient(restClient);

        var created = client.create(
                new CreateOrderRequest(
                        "CA-PHE", 2, "Cà phê sữa"),
                "create-order-A42");

        assertEquals(HttpStatus.CREATED, created.getStatusCode());
        assertNotNull(created.getBody());
        assertEquals("A-42", created.getBody().id());
        server.verify();
    }
}
~~~

What gets verified:

1. `POST` is actually issued in the Spring layer.
2. `Content-Type` is compatible with `application/json`; the body is serialized properly as JSON with Vietnamese UTF-8.
3. The application reads the `201` response into `OrderView` via the converter.
4. `server.verify()` confirms expectations were met.

This test opens no real network connections. It **does not verify** pooling, TLS, HTTP/2, redirects, network timeouts, transport-added headers, or socket-level request bodies. To verify those layers, integration tests with a **real HTTP test server** such as WireMock, MockWebServer, or a loopback server are required.

### 16.1. Testing GET path variables and queries

~~~java
server.expect(requestTo(
            "https://api.partner.example/v1/orders/A-42"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withSuccess(
                "{\"id\":\"A-42\","
                        + "\"sku\":\"CA-PHE\","
                        + "\"quantity\":2,"
                        + "\"status\":\"NEW\"}",
                MediaType.APPLICATION_JSON));

OrderView order = client.get("A-42");
assertEquals("A-42", order.id());
server.verify();
~~~

This is an **extension inside a test** that already initialized `server`/`client` (use a separate server or reset expectations to avoid mixing with the POST test). When testing complex queries, verify the encoded URI and especially **decoded values** on the server, rather than strictly comparing a fixed-order query string if the contract does not require ordering.

### 16.2. Verifying default mapping of 404 to an exception

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

server.expect(requestTo(
            "https://api.partner.example/v1/orders/missing"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withStatus(HttpStatus.NOT_FOUND)
                .contentType(MediaType.APPLICATION_JSON)
                .body("{\"code\":\"ORDER_NOT_FOUND\"}"));

assertThrows(
        org.springframework.web.client.HttpClientErrorException.NotFound.class,
        () -> restClient.get()
                .uri("/v1/orders/{id}", "missing")
                .retrieve()
                .body(OrderView.class));
server.verify();
~~~

When using `retrieve()` by default, 404 raises an exception; if `Optional.empty()` is desired, map it intentionally via `exchange()`/an appropriate handler. Do not rely on `null` returned by a parser for an empty body to implicitly represent 404.

## 17. Testing real networks and abnormal scenarios

Use a loopback HTTP server/proxy to test what `MockRestServiceServer` cannot verify. A practical matrix:

| Scenario | Check | What to assert |
| --- | --- | --- |
| GET 200 JSON | URI/path/headers on server | Receive DTO matching schema |
| GET with Unicode query | Keyword `"cà phê & bánh"` | Server receives one exact keyword value |
| POST 201 | Raw JSON request bytes, `Location` | Correct method/body, read response entity |
| PUT 204 | Body and status | Does not attempt to parse body when empty |
| PATCH merge-patch | Method and `Content-Type` | Payload is a patch document, not a disguised PUT |
| DELETE 204/404 | Send count and policy | Proper delete semantics, 404 handled per contract |
| 400/415 | Error response | `retrieve()` produces status error; does not retry bad data |
| 429/503 | `Retry-After` | Retry respects budget/backoff, avoids request storms |
| Connection reset | Server closes socket mid-body/response | Transport error, do not assume POST did not execute |
| Slow response | Delayed headers/body | Phase-appropriate timeouts and overall deadline |
| Redirect 302/307/308 | Server redirects to new URI | Method/body/headers at target match policy |
| TLS failure | Untrusted test certificate | Never disable TLS verification just to "pass tests" |
| Binary/multipart body | Hash/part metadata | Raw bytes and boundary are intact |
| Concurrent requests | Small pool and slow downstream | Distinguish queue/pool wait from response delay |

### 17.1. Common testing mistakes

- **Asserting only response 200:** fails to verify method, query, `Content-Type`, or actual body.
- **Mocking RestClient directly:** tests mapping logic while skipping serializer/URI template and status handling.
- **Enabling auto-redirect on transport without logging destination requests:** can miss POST→GET conversions or credential leaks.
- **Testing timeouts with arbitrary sleeps:** prone to flakiness; use a server with controlled delays, reasonable timeouts, and time bounds.
- **Failing to consume/close body streams when using `exchange`:** can exhaust the pool.
- **Unlimited retries on 503:** tests may pass while causing overload in production.
- **Using one builder/client for two tenants with a default bearer token:** risks authorization leakage across calls.

## 18. Common misconceptions when using the fluent API

**"RestClient is reactive because it has a fluent chain."** No. It is a **synchronous** HTTP client; `WebClient` uses the reactive model.

**"`.body(dto)` definitely generates JSON."** No. It depends on available converters and `Content-Type`; Jackson or an appropriate converter must be present, and the DTO must adhere to the schema.

**"GET with a body is normal because the builder supports it."** GET generally has no defined body semantics; many intermediaries do not support it. Use only if explicitly specified by the API.

**"PUT and PATCH are the same if the body only contains the status field."** No. PUT normally represents replacing resource state, whereas PATCH is a patch document with specific media types/semantics.

**"DELETE returning 404 on the second call means it isn't idempotent."** No. Idempotency concerns the intended effect, not requiring identical response statuses.

**"`retrieve()` will return an empty DTO when the server returns 404."** No. By default 4xx/5xx statuses map to exceptions.

**"`exchange()` also automatically runs `retrieve`'s `onStatus`."** No. When using `exchange`, you must manually control status inspection and body reading.

**"Creating a new RestClient per call isolates requests."** The request spec is already per call; the client should be shared within an appropriate scope and the transport lifecycle managed.

**"Configuring only `connectTimeout` is enough."** No. Response/read timeouts, pool wait if applicable, overall deadline, and retry budget are also required.

**"HTTP 503 is an `IOException`."** No. It is an HTTP response status; network errors are transport errors (or application-mapped exceptions).

**"201 + Location is a redirect."** No. 201 indicates a created resource; 3xx statuses are redirects.

## 19. Comprehensive practical exercise

Suppose you need to implement a partner order client. Do the following:

1. Create a shared `RestClient` with a configured base URL and explicit request factory; configure appropriate timeouts and redirect policies.
2. Implement `GET /orders/{id}` returning `OrderView`, `GET /orders?page=&size=` returning `List<OrderView>`, and validate parameters before I/O.
3. Implement `POST /orders` accepting a DTO, passing `Idempotency-Key` per contract, and using `toEntity(OrderView.class)` to get status and `Location`.
4. Implement `PUT /orders/{id}` replacing the full representation with `If-Match` to prevent lost updates.
5. Implement `PATCH /orders/{id}` using the proper `application/merge-patch+json` or `application/json-patch+json` and verify the transport supports PATCH.
6. Implement `DELETE /orders/{id}` with `toBodilessEntity()`, making an explicit decision on 404 handling.
7. Write `MockRestServiceServer` tests covering all five methods, JSON bodies, headers, and 404/415 statuses.
8. Write additional network tests with a test server/proxy to simulate timeouts after POST, 307 redirects, read timeouts, connection resets, and assert the actual HTTP request count.
9. Emit metrics by method, URI template, status, dependency, and duration; mask Authorization, tokens, and personal data.
10. Identify the layer owning retries, max attempts, backoff/jitter, and **overall deadline**, especially for POST/PATCH.

**Self-check questions**

**1.** What does a fluent chain for a GET returning a DTO typically end with?  
**Answer:** `restClient.get().uri(...).retrieve().body(Dto.class)`.

**2.** When should `toEntity(Dto.class)` be used?  
**Answer:** When status/headers are needed in addition to the body, such as `201 Created` and `Location`.

**3.** Why does `toBodilessEntity()` fit a PUT/DELETE returning 204?  
**Answer:** 204 has no response body; you still obtain status/headers without forcing JSON parsing.

**4.** Is `PATCH` inherently idempotent like `PUT`?  
**Answer:** No. It depends on the patch operations, concurrency preconditions, and server contract.

**5.** To treat GET 404 as `Optional.empty()`, what should be done?  
**Answer:** Handle it explicitly using `exchange()` or an appropriate status handler; `retrieve()` throws an exception for 404 by default.

**6.** Why can `RestClient.patch()` fail even though the fluent API is valid?  
**Answer:** The underlying request factory/transport may not support the PATCH method; choose an appropriate backend.

**7.** Why not automatically retry POST when the client times out?  
**Answer:** The server may have executed the POST before the response was lost; an idempotency key/status lookup and retry bounds are needed.

> **Remember:** Spring `RestClient` provides a **synchronous fluent API** to clearly express **GET, POST, PUT, PATCH, and DELETE**. Choose the proper URI, body, and HTTP semantics; use `retrieve()` for standard handling and `exchange()` when status control is required; and test both converters and transport to ensure the client operates reliably on real networks.
