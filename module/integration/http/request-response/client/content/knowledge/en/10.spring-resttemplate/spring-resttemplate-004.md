# ParameterizedTypeReference for Generic Data Types

When calling an API that returns a JSON list with Spring `RestTemplate`, the call `getForObject(url, List.class)` looks sufficient at first glance. However, if the data needs to be deserialized into `List<ProductDto>`, the decoder may produce only a `List<LinkedHashMap>`: the Java class literal `List.class` carries no information about the element type `ProductDto`. The same problem occurs with `Map<String, List<ProductDto>>`, an `ApiResult<T>` wrapper, or a paginated response `PageEnvelope<ProductDto>`.

**`ParameterizedTypeReference<T>` passes full generic type information to Spring's HTTP message converters.** Within the **Spring RestTemplate** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, this lesson explains type erasure, building type tokens, calling `exchange(...)` properly, handling responses and network errors, and testing generic payloads. This forms part of designing a reliable HTTP client alongside URIs, headers, methods, authentication, timeouts, retries, and connection management.

## 1. The Problem: JSON Returning a Collection of Products

An ordering application calls an inventory service:

~~~http
GET /api/stocks?warehouse=HCM HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
~~~

The server responds:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

[
  {"sku":"SKU-42","available":7},
  {"sku":"SKU-43","available":0}
]
~~~

Desired Java model (example using Java 17+, matching Spring Framework 6 projects):

~~~java
public record ProductDto(String sku, int available) {}
~~~

The expected result is **`List<ProductDto>`**, so code can access `products.get(0).available()` with compile-time type checking. If the list instead contains `Map` instances, errors only surface when casting or calling methods on elements: the code compiles but fails at runtime.

### Error-Prone Invocation

~~~java
RestTemplate restTemplate = new RestTemplate();

List<?> products = restTemplate.getForObject(
        "https://inventory.example/api/stocks?warehouse=HCM",
        List.class);

Object first = products.get(0);
System.out.println(first.getClass()); // Usually: LinkedHashMap with Jackson.
~~~

`List.class` describes the raw collection, not its elements. With a typical `MappingJackson2HttpMessageConverter`, inner JSON objects are decoded as `LinkedHashMap<String, Object>`. Do not work around this by casting the whole list:

~~~java
// DO NOT DO THIS: casting does not turn elements into ProductDto.
@SuppressWarnings("unchecked")
List<ProductDto> products = (List<ProductDto>)
        restTemplate.getForObject(url, List.class);

ProductDto first = products.get(0); // Likely ClassCastException.
~~~

This stems from **type erasure** combined with passing incomplete generic type information to the converter, not a bug unique to Jackson.

## 2. Why Isn't List.class Enough? Type Erasure in Java

At compile time, Java distinguishes:

~~~java
List<ProductDto> products;
List<String> names;
List<Map<String, Object>> rawRecords;
~~~

Yet when querying an instance's runtime class:

~~~java
List<ProductDto> products = List.of(new ProductDto("SKU-42", 7));
System.out.println(products.getClass()); // Some List implementation.
~~~

Type arguments are generally **erased from an instance's runtime type**. There is no valid `List<ProductDto>.class` expression in Java. `List.class` is the class token of raw type `List`; it carries no `ProductDto`.

On the other hand, Java reflection can retain certain **generic declarations** in `java.lang.reflect.Type`, specifically `ParameterizedType`:

| Form | Example | Runtime Type Information Representable |
| --- | --- | --- |
| `Class<?>` | `ProductDto.class` | A non-generic type or raw class |
| `Class<?>` | `List.class` | Collection without knowing element type |
| `ParameterizedType` | `List<ProductDto>` | Raw type `List` with type argument `ProductDto` |
| Nested `ParameterizedType` | `ApiResult<List<ProductDto>>` | Preserves every generic layer |
| `TypeVariable` | `T` in method `<T>` | A type variable not necessarily resolved to a concrete class |

**`ParameterizedTypeReference` is a "type token"**: it captures a concrete generic type declaration as a `Type` so JSON conversion libraries can decode each element accurately. It does not alter JVM type erasure and does not parse JSON itself.

~~~mermaid
flowchart TD
    A["JSON response body"] --> B["RestTemplate.exchange(...)"]
    B --> C["ParameterizedTypeReference<List<ProductDto>>"]
    C --> D["java.lang.reflect.Type"]
    D --> E["Generic-aware HttpMessageConverter"]
    E --> F["Jackson builds List of ProductDto elements"]
    F --> G["ResponseEntity<List<ProductDto>>"]
~~~

To decode JSON, you also need a converter supporting the media type and target type, such as a Jackson-based converter matching a `Content-Type: application/json` response.

## 3. Standard Syntax: exchange(...) + ParameterizedTypeReference

`RestTemplate.exchange(...)` provides overloads accepting `ParameterizedTypeReference<T>` to convey the full response type; shortcuts like `getForObject(..., Class<T>)` accept only class tokens.

Example calling a JSON API with a Bearer token and URI template:

~~~java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;

RestTemplate restTemplate = new RestTemplate(); // Build once and reuse in app.

HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.setBearerAuth(accessToken); // Acquire token per call, never hardcode.

HttpEntity<Void> entity = new HttpEntity<>(headers);

ParameterizedTypeReference<List<ProductDto>> responseType =
        new ParameterizedTypeReference<List<ProductDto>>() {};

ResponseEntity<List<ProductDto>> response = restTemplate.exchange(
        "https://inventory.example/api/stocks?warehouse={warehouse}",
        HttpMethod.GET,
        entity,
        responseType,
        "HCM");

List<ProductDto> products = response.getBody();
if (products == null) {
    throw new IllegalStateException("Inventory response has no body");
}

for (ProductDto product : products) {
    System.out.println(product.sku() + ": " + product.available());
}
~~~

This snippet assumes a method context where `accessToken`, DTO `ProductDto`, and imports exist. The `inventory.example` domain is illustrative only. In production, configure a request factory, timeout bounds, schema parsing/validation, and error classification.

Parameter breakdown:

| Parameter | Value | Role |
| --- | --- | --- |
| URL with `{warehouse}` | `.../stocks?warehouse={warehouse}` | Allows Spring to expand/encode parameter value per URI template |
| `HttpMethod.GET` | HTTP method | Read request, should have no side effects |
| `HttpEntity<Void>` | Headers, no body | Carries request `Accept` and `Authorization` |
| `ParameterizedTypeReference<List<ProductDto>>` | Type token | Tells converter to instantiate `ProductDto` elements |
| `"HCM"` | URI variable | Substitutes the declared placeholder |
| `ResponseEntity<List<ProductDto>>` | Status + headers + body | Decoded result; body may be absent |

**Two easily confused generic layers:** the `responseType` argument here is **`List<ProductDto>`**, not `ResponseEntity<List<ProductDto>>`. `exchange` wraps the decoded content into `ResponseEntity<T>` automatically. If the token contains `ResponseEntity<...>`, the converter attempts to deserialize the JSON body as a `ResponseEntity` object, violating the contract.

### Why the Empty Braces {}?

~~~java
new ParameterizedTypeReference<List<ProductDto>>() {}
~~~

This creates an **anonymous subclass** of `ParameterizedTypeReference`. Through the supertype declaration, Spring extracts the `Type` containing `List<ProductDto>`. Using a raw type `new ParameterizedTypeReference() {}` loses element information; omitting `{}` (`new ParameterizedTypeReference<List<ProductDto>>()`) fails because the class is abstract and cannot be instantiated directly.

Modern Java permits the diamond operator with anonymous classes, though writing the full type keeps examples explicit and less reliant on generic inference.

### Reusing Type Tokens Across Requests

For the same response contract, a type token holds no per-request state. It can be declared as a constant:

~~~java
private static final ParameterizedTypeReference<List<ProductDto>> PRODUCT_LIST =
        new ParameterizedTypeReference<List<ProductDto>>() {};
~~~

Place it inside a gateway and reuse it across calls. Creating a new token per call is rarely expensive, yet a constant ensures single-source type control and avoids repetition. **Never put authentication tokens or transaction data inside a type token**; those belong in per-request headers/bodies.

## 4. Comparing Ways to Receive Results

| Call Form | Expected Type | What Happens |
| --- | --- | --- |
| `getForObject(url, ProductDto.class)` | `ProductDto` | Correct for a single JSON object |
| `getForObject(url, ProductDto[].class)` | `ProductDto[]` | Correct for a simple JSON DTO array |
| `getForObject(url, List.class)` | `List<?>` | Loses element type; Jackson usually creates `Map` |
| `exchange(..., ProductDto.class)` | `ResponseEntity<ProductDto>` | Correct for a non-generic body |
| `exchange(..., new ParameterizedTypeReference<List<ProductDto>>() {})` | `ResponseEntity<List<ProductDto>>` | Preserves element type |
| `exchange(..., new ParameterizedTypeReference<ApiResult<List<ProductDto>>>() {})` | Nested generic wrapper | Preserves all type layers when converter supports it |

If an API strictly returns a **DTO array**, `ProductDto[].class` is valid and simple:

~~~java
ProductDto[] array = restTemplate.getForObject(url, ProductDto[].class);
List<ProductDto> products = array == null ? List.of() : List.of(array);
~~~

However, there is no `ApiResult<List<ProductDto>>.class` or `Map<String, List<ProductDto>>.class`. For generic types or multi-layer wrappers, `ParameterizedTypeReference` is clearer and scales better.

## 5. Nested Generics: Lists, Maps, Envelopes, Pagination

In service integrations, servers frequently wrap bodies with metadata, cursors, pagination, or grouped entries. A type token retains detailed types for the **entire data tree**, provided the DTOs and converter match.

### 5.1. Map Containing Lists

Suppose an API returns stock grouped by warehouse:

~~~json
{
  "HCM": [{"sku": "SKU-42", "available": 7}],
  "HN": [{"sku": "SKU-42", "available": 4}]
}
~~~

Java:

~~~java
ParameterizedTypeReference<Map<String, List<ProductDto>>> byWarehouse =
        new ParameterizedTypeReference<Map<String, List<ProductDto>>>() {};

ResponseEntity<Map<String, List<ProductDto>>> response =
        restTemplate.exchange(
                "https://inventory.example/api/stocks/grouped",
                HttpMethod.GET,
                entity,
                byWarehouse);

Map<String, List<ProductDto>> groups = response.getBody();
~~~

When converted properly, `groups.get("HCM").get(0)` is a `ProductDto` rather than a raw `Map`.

### 5.2. Generic Wrapper ApiResult<T>

Assumed contract:

~~~json
{
  "requestId": "req-173",
  "data": [
    {"sku": "SKU-42", "available": 7}
  ]
}
~~~

Example DTOs:

~~~java
// These records use Java 17+ with Jackson record support.
record ProductDto(String sku, int available) {}
record ApiResult<T>(String requestId, T data) {}
~~~

Token:

~~~java
ParameterizedTypeReference<ApiResult<List<ProductDto>>> type =
        new ParameterizedTypeReference<ApiResult<List<ProductDto>>>() {};

ResponseEntity<ApiResult<List<ProductDto>>> response =
        restTemplate.exchange(
                "https://inventory.example/api/stocks",
                HttpMethod.GET, entity, type);

ApiResult<List<ProductDto>> envelope = response.getBody();
if (envelope == null || envelope.data() == null) {
    throw new IllegalStateException("Missing inventory data");
}
ProductDto first = envelope.data().get(0);
~~~

Passing only `ApiResult.class` leaves `data` as `List<Map>` because type parameter `T` was never resolved to `List<ProductDto>`.

### 5.3. Paginated Responses

A server might return:

~~~json
{
  "items": [{"sku": "SKU-42", "available": 7}],
  "total": 125,
  "nextCursor": "next-10"
}
~~~

Application-controlled DTO:

~~~java
record PageEnvelope<T>(List<T> items, long total, String nextCursor) {}
~~~

Token:

~~~java
ParameterizedTypeReference<PageEnvelope<ProductDto>> pageType =
        new ParameterizedTypeReference<PageEnvelope<ProductDto>>() {};

ResponseEntity<PageEnvelope<ProductDto>> response =
        restTemplate.exchange(
                "https://inventory.example/api/stocks?limit={limit}",
                HttpMethod.GET, entity, pageType, 10);

PageEnvelope<ProductDto> page = response.getBody();
~~~

**It is best to use a DTO tailored to the actual JSON contract.** Do not assume paginated JSON automatically deserializes directly into Spring Data's `Page<T>` or `PageImpl<T>`: those types have specific interfaces, constructors, and serialization contracts. For external APIs, a `PageEnvelope<T>` DTO is cleaner, more stable, and easier to test.

### 5.4. Two Wrapper Layers

When an API returns `ApiResult<PageEnvelope<ProductDto>>`:

~~~java
ParameterizedTypeReference<ApiResult<PageEnvelope<ProductDto>>> nested =
        new ParameterizedTypeReference<
                ApiResult<PageEnvelope<ProductDto>>>() {};
~~~

`ParameterizedTypeReference` imposes no special limit on generic depth; constraints lie in whether the converter supports the `Type`, whether JSON structure matches the DTOs, and whether data is properly validated.

## 6. Using RequestEntity for Complex Requests

`exchange` has several overloads. To bundle URI, method, and headers into a single object, you can use `RequestEntity<?>`:

~~~java
import java.net.URI;
import org.springframework.http.RequestEntity;

RequestEntity<Void> request = RequestEntity
        .get(URI.create("https://inventory.example/api/stocks"))
        .accept(MediaType.APPLICATION_JSON)
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
        .build();

ParameterizedTypeReference<List<ProductDto>> type =
        new ParameterizedTypeReference<List<ProductDto>>() {};

ResponseEntity<List<ProductDto>> response =
        restTemplate.exchange(request, type);
~~~

`RequestEntity` carries **outgoing** request details, whereas `ParameterizedTypeReference` describes the **incoming** response body. They serve separate roles.

In a search POST returning generic data, the request has its own body:

~~~java
record SearchRequest(List<String> skus) {}

HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setBearerAuth(accessToken);

HttpEntity<SearchRequest> requestEntity =
        new HttpEntity<>(new SearchRequest(List.of("SKU-42")), headers);

ParameterizedTypeReference<ApiResult<List<ProductDto>>> responseType =
        new ParameterizedTypeReference<ApiResult<List<ProductDto>>>() {};

ResponseEntity<ApiResult<List<ProductDto>>> response =
        restTemplate.exchange(
                "https://inventory.example/api/stocks/search",
                HttpMethod.POST,
                requestEntity,
                responseType);
~~~

`HttpMessageConverter` serializes `SearchRequest` into the JSON request body, while the type token guides deserialization of the JSON response. Never infer that `ParameterizedTypeReference` governs request serialization or changes `Content-Type`.

If this POST has side effects and times out, verify retry and idempotency contracts; having a generic response DTO does not make POST safer to retry.

## 7. Creating ParameterizedTypeReference for Runtime-Known Types

In prior examples, generic types were written statically in source code. Sometimes a gateway receives `Class<E>` at runtime—for instance, to produce `List<ProductDto>` or `List<WarehouseDto>` using one helper method. You must then construct an actual `Type` referencing the concrete class.

`ParameterizedTypeReference.forType(Type)` accepts a `java.lang.reflect.Type`. Spring provides `ResolvableType` to compose or inspect complex types.

~~~java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.core.ResolvableType;

public static <E> ParameterizedTypeReference<List<E>> listOf(
        Class<E> elementType) {
    ResolvableType type = ResolvableType.forClassWithGenerics(
            List.class, elementType);
    return ParameterizedTypeReference.forType(type.getType());
}

ParameterizedTypeReference<List<ProductDto>> type =
        listOf(ProductDto.class);
~~~

The same idea extends to nested types:

~~~java
ResolvableType listType =
        ResolvableType.forClassWithGenerics(
                List.class, ProductDto.class);

ResolvableType envelopeType =
        ResolvableType.forClassWithGenerics(
                ApiResult.class, listType);

ParameterizedTypeReference<ApiResult<List<ProductDto>>> type =
        ParameterizedTypeReference.forType(envelopeType.getType());
~~~

This helps when writing a gateway supporting **multiple contracts whose element types are supplied at configuration time**. In most integrations with fixed endpoints, an explicit `static final` type token is easier to read and review than dynamic type assembly.

### Pitfall in Generic Methods

The following looks valid but lacks sufficient type information:

~~~java
// AVOID when a concrete ProductDto is needed in the runtime token.
public static <E> ParameterizedTypeReference<List<E>> badListType() {
    return new ParameterizedTypeReference<List<E>>() {};
}
~~~

`E` inside the method is a **TypeVariable**. An anonymous subclass here captures `List<E>` rather than `List<ProductDto>`, because at the method declaration site `E` is unbound to a concrete class. Jackson may treat elements as untyped objects. Pass a concrete `Class<E>` or `Type`/`ResolvableType` into a factory as shown above.

A related mistake:

~~~java
// INVALID: Java does not support generic class literals.
// Class<List<ProductDto>> type = List<ProductDto>.class;
~~~

### When Receiving a Type via Reflection

`ParameterizedTypeReference.forType(...)` also works when reflection supplies a `Type`:

~~~java
import java.lang.reflect.Type;

Type typeFromReflection = someMethod.getGenericReturnType();
ParameterizedTypeReference<?> token =
        ParameterizedTypeReference.forType(typeFromReflection);
~~~

This works only if `typeFromReflection` contains resolvable type arguments. If a method returns `List<E>` with an unresolved type variable `E`, wrapping it in `ParameterizedTypeReference` will not turn `E` into `ProductDto`.

## 8. The Converter Actually Converts JSON into Objects

The type token provides a **target type description**; Spring uses `HttpMessageConverter` to read bytes and build Java objects. For JSON, a Jackson-backed converter such as `MappingJackson2HttpMessageConverter` inspects generic types via `Type` handling.

~~~mermaid
sequenceDiagram
    participant A as InventoryGateway
    participant R as RestTemplate
    participant S as Inventory API
    participant C as HTTP message converter
    A->>R: exchange(request, ParameterizedTypeReference)
    R->>S: GET /api/stocks
    S-->>R: 200, application/json, body
    R->>C: Type = List<ProductDto> + response stream
    C-->>R: List containing ProductDto elements
    R-->>A: ResponseEntity<List<ProductDto>>
~~~

To ensure accurate mapping, verify:

| Component | Requirement | Symptom When Misconfigured |
| --- | --- | --- |
| Server `Content-Type` | Matches converter, e.g., `application/json` | `UnknownContentTypeException` or no matching converter |
| Jackson / modules | Converter is registered | Response cannot be read into DTO |
| DTO | Field names, types, constructors/records/accessors match | Deserialization errors, null/wrong fields |
| Generic token | Includes full `List<ProductDto>` or nested types | List of `Map`, `data` field loses type |
| JSON contract | Body matches agreed structure | JSON object when code expects array, or vice versa |
| Business validation | Checks values beyond structural mapping | DTO succeeds yet `available = -100` is invalid |

If an API returns `Content-Type: text/plain` for JSON-looking bodies, do not immediately hack converters to read all text as JSON. Verify the contract with the provider first. Likewise, successful parsing does not guarantee valid data: validate SKUs, stock quantities, date/time formats, enum values, and required fields.

### Do Not Confuse Spring's Type Token with Jackson's TypeReference

| Type | Package | Where Used Directly? |
| --- | --- | --- |
| `ParameterizedTypeReference<T>` | `org.springframework.core` | `RestTemplate.exchange(...)`, `RestClient`, `WebClient` |
| `TypeReference<T>` | `com.fasterxml.jackson.core.type` | `ObjectMapper.readValue(...)` |
| `JavaType` | `com.fasterxml.jackson.databind` | Type representation used by Jackson |
| `ResolvableType` | `org.springframework.core` | Inspecting/building generic structures, convertible to `Type` |

Standalone Jackson example:

~~~java
List<ProductDto> products = objectMapper.readValue(
        json,
        new com.fasterxml.jackson.core.type.TypeReference<List<ProductDto>>() {});
~~~

`ObjectMapper` and `json` are assumed initialized here. **Do not pass Jackson's `TypeReference` to `RestTemplate.exchange`**, because the overload expects Spring's `ParameterizedTypeReference`. You can fetch raw JSON via `String.class` and parse manually with Jackson, but when converters are configured, `ParameterizedTypeReference` avoids duplication and keeps standard Spring semantics.

## 9. Distinguishing HTTP Errors from Generic Decoding Errors

`exchange(...)` does not return a successful `ResponseEntity<T>` for every HTTP status. With the default error handler, `RestTemplate` usually throws an exception when the server returns 4xx or 5xx, **before** attempting to deserialize the body as the generic success type.

| Case | Typical Manifestation | Appropriate Handling |
| --- | --- | --- |
| 200 valid JSON array | `ResponseEntity<List<ProductDto>>` | Validate items and return result |
| 204 No Content | No body content | Do not parse a list; decide "empty" vs. "missing data" per contract |
| 400/422 | `HttpClientErrorException` or subtype | Validate inputs; do not retry the identical request |
| 401/403 | 4xx exception | Check token/permissions; do not log credentials |
| 404 | Default 4xx exception | Map to "not found" if defined by contract |
| 429 | 4xx exception, possibly with `Retry-After` | Bounded retry if allowed and deadline permits |
| 502/503/504 | `HttpServerErrorException` or subtype | May retry GET with backoff/jitter and limits |
| DNS, TCP, TLS, timeout | Usually `ResourceAccessException` | Classify as I/O; do not treat as HTTP 500 |
| 200 with malformed JSON | `HttpMessageConverter`/`RestClientException` error | Report upstream data error; do not retry unconditionally |
| 200 with invalid element fields | Converter may still instantiate DTO | Business validation must reject invalid records |

Example error handling at the gateway boundary:

~~~java
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

try {
    ResponseEntity<List<ProductDto>> result =
            restTemplate.exchange(url, HttpMethod.GET,
                    entity, PRODUCT_LIST);
    List<ProductDto> body = result.getBody();
    if (body == null) {
        throw new IllegalStateException("Inventory body absent");
    }
    // Validate elements before using.
} catch (RestClientResponseException e) {
    // Received an HTTP error status; getStatusCode() is available.
    // Do not log raw response bodies containing sensitive data.
    handleHttpError(e.getStatusCode(), e);
} catch (ResourceAccessException e) {
    // I/O errors, including some timeout/connect/TLS failures.
    handleTransportError(e);
} catch (RestClientException e) {
    // For example, converter errors or HTTP client configuration issues.
    handleClientError(e);
}
~~~

`handleHttpError`, `handleTransportError`, and `handleClientError` are placeholders for application logic, not Spring APIs. They should map exceptions to structured errors, preserve trace/correlation IDs, and retain original causes.

**Do not use the success generic token to deserialize error bodies.** If an error response uses a dedicated format like `{"code":"RATE_LIMIT","message":"..."}`, read it from the exception and parse with an appropriate error DTO, applying size bounds and redaction. If you customize `ResponseErrorHandler`, `exchange` behavior can differ from default, so test your application's error mapping explicitly.

## 10. Resources and Timeouts Still Matter Even When Generics Are Right

`ParameterizedTypeReference` solves only the **response type**. It does not govern connections, threads, timeouts, retries, or business safety.

`RestTemplate` is a **synchronous/blocking** client at the call site. If 300 servlet threads block waiting on a slow inventory API, accurate generic deserialization will not free those threads. You must manage:

- **Request factory:** choose a suitable transport (e.g., JDK HTTP, Apache HttpComponents depending on Spring version and needs) supporting required connection settings and pooling.
- **Connect/response timeouts:** avoid infinite network waits; distinguish pool lease wait from response wait per HTTP engine.
- **End-to-end operation deadline:** covers quota waits, connect, HTTP I/O, parsing, backoff, and application-driven retries.
- **Concurrency limits:** a huge JSON list multiplied across hundreds of active requests can consume heavy RAM even when mapped to exact DTOs.
- **Body size limits:** `List<ProductDto>` can grow huge; if the API supports pagination, fetch pages via cursor/limit. For massive payloads, consider streaming/`RestTemplate.execute` or a streaming-capable client.
- **Retry policy:** 429/503 and some I/O failures can be transient, but retries must be safe, bounded, and respect idempotency when side effects exist.

Create and configure `RestTemplate` once at application startup, then reuse it across the gateway. Spring permits sharing an instance after configuration finishes; **never concurrently modify converters, interceptors, or the request factory** while requests are in flight.

### Per-Request Security

In the `exchange` example, the Bearer token is placed on the request's `HttpEntity`, not inside `ParameterizedTypeReference`. Tokens may vary by user or expire; never store a mutable "current token" on a singleton gateway. Configure HTTPS, certificate/hostname verification, redirect policies, and destination host restrictions at the transport/gateway to avoid leaking tokens to untrusted hosts.

Logs/metrics should record **dependency name, method, route template, status or exception category, duration, and attempt count**—never log tokens, bodies with private data, or sensitive URL parameters.

## 11. Testing Generic Deserialization with MockRestServiceServer

With `spring-test`, `MockRestServiceServer` intercepts requests from a `RestTemplate` and supplies scripted statuses, headers, and JSON bodies. This verifies `HttpMessageConverter` selection and generic mapping **without calling a live service**.

JUnit 5 example (assuming static imports and `ProductDto` are declared):

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class InventoryGenericResponseTest {
    @Test
    void decodesArrayElementsAsProductDto() {
        RestTemplate template = new RestTemplate();
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(template).build();

        server.expect(requestTo("https://inventory.example/api/stocks"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                        "[{\"sku\":\"SKU-42\",\"available\":7}]",
                        MediaType.APPLICATION_JSON));

        ParameterizedTypeReference<List<ProductDto>> type =
                new ParameterizedTypeReference<List<ProductDto>>() {};

        ResponseEntity<List<ProductDto>> result = template.exchange(
                "https://inventory.example/api/stocks",
                HttpMethod.GET, null, type);

        List<ProductDto> body = result.getBody();
        assertNotNull(body);
        assertEquals(1, body.size());
        assertInstanceOf(ProductDto.class, body.get(0));
        assertEquals("SKU-42", body.get(0).sku());
        assertEquals(7, body.get(0).available());
        server.verify();
    }
}
~~~

This test uses the `ProductDto` record from earlier and requires a Jackson converter on the classpath. `assertInstanceOf(ProductDto.class, ...)` explicitly checks the **runtime element type**; checking only list size is insufficient because a list of `Map` objects can have the same size.

### Recommended Test Cases

| Case | Mock Response | Expectation |
| --- | --- | --- |
| Standard list | 200 + JSON array of two objects | `List<ProductDto>`, every field accurate |
| Empty list | 200 + `[]` | Empty list, not treated as an error by default |
| No body | 204 | Handles `null` per contract; does not dereference elements |
| Wrong data shape | 200 + JSON object instead of array | Deserialization/contract error surfaced clearly |
| Nested generic | 200 + `ApiResult<List<ProductDto>>` | `data.get(0)` has type `ProductDto` |
| Map of lists | 200 + JSON map of lists | `Map<String, List<ProductDto>>` properly typed |
| Pagination | 200 + `PageEnvelope<ProductDto>` | Metadata and `items` retain proper types |
| 400/401 | Error response | Error handler classifies; never casts error body to success DTO |
| 429/503 | Transient error response | Retry policy behaves properly, no infinite loop |
| JSON missing fields | 200 + missing/null field | Caught by validation when fields are required |
| Wrong Content-Type | 200 + incompatible media type | Converter failure or contract handling verified |
| Very large JSON body | Many items | Bounded body/pagination enforced, no excessive RAM usage |

`MockRestServiceServer` verifies request headers, status, JSON mapping, and error handling, yet **does not realistically simulate DNS, TCP resets, TLS, or pooling**. To test timeouts, cancellation, connection limits, and bad network conditions, use a mock HTTP server running over real transport such as WireMock or MockWebServer in an isolated environment.

## 12. Troubleshooting Guide When Generic Mapping Fails

When you encounter `ClassCastException: LinkedHashMap cannot be cast to ProductDto` or malformed nested generics, check in order:

1. **Which overload is called?** Both `getForObject(..., List.class)` and `exchange(..., List.class)` lose type arguments. Switch to `exchange(..., ParameterizedTypeReference<T>)`.
2. **Does the type token have a concrete type?** Inspect `responseType.getType()` in a debugger; expect `List<ProductDto>`, not `List<T>` with an unresolved `T`.
3. **Are all wrapper layers included?** `ApiResult<List<ProductDto>>` differs from `ApiResult.class` and from `List<ProductDto>`.
4. **Do DTOs match the JSON?** Verify field names, records/constructors, date/time types, enums, integers, and permitted nulls.
5. **Are Content-Type and converters right?** The response may be valid JSON, yet does Spring have the right converter registered?
6. **Is this a success or error response?** 401/503 responses are normally thrown by the error handler before success DTO deserialization runs.
7. **Does the test actually verify the element class?** Add `assertInstanceOf(ProductDto.class, list.get(0))` and a test for nested wrappers.

In production diagnostics, never log full bodies containing tokens, user data, or sensitive business records. Log only metadata like dependency, route template, `Content-Type`, status, target type, and trace ID.

### Common Anti-Patterns

| Anti-Pattern | Why It Is Wrong | Replacement |
| --- | --- | --- |
| Casting `(List<ProductDto>) getForObject(url, List.class)` | Cast does not convert `Map` elements into DTOs | `exchange` with full type token |
| `new ParameterizedTypeReference<List<T>>() {}` inside a generic method | `T` may still be a `TypeVariable` | Construct `Type` using `ResolvableType` and concrete `Class<T>` |
| Passing `ResponseEntity<List<ProductDto>>` into `exchange` | `exchange` already wraps the result in `ResponseEntity` | Use only `List<ProductDto>` as the body type |
| Passing `ApiResult.class` for `ApiResult<List<ProductDto>>` | Type lost on `data` field | Token must capture all generic layers |
| Using `ProductDto[].class` for wrapper-object APIs | JSON contract is an object, not an array | Wrapper DTO and type token |
| Catching all `RestClientException` and returning `List.of()` | Hides auth/upstream/JSON errors, turning failures into "empty" data | Classify errors and return meaningful results |
| Assuming the type token validates business rules | Deserialization does not ensure valid SKUs or quantities | Validate DTOs after mapping |
| Retrying arbitrary POSTs on generic parse failure | Can cause duplicate side effects without fixing schema mismatch | Fix contract/converter; use idempotency if retryable |

## 13. Reusable Application Gateway Example

Rather than letting controllers repeat `exchange(...)`, encapsulate tokens, URIs, and response handling inside a gateway with a clear business interface.

~~~java
import java.util.List;
import java.util.Objects;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;

public final class InventoryGateway {
    private static final ParameterizedTypeReference<
            ApiResult<List<ProductDto>>> STOCK_RESULT =
            new ParameterizedTypeReference<
                    ApiResult<List<ProductDto>>>() {};

    private final RestTemplate client;

    public InventoryGateway(RestTemplate client) {
        this.client = Objects.requireNonNull(client);
    }

    public List<ProductDto> getStocks(String warehouse, String token) {
        Objects.requireNonNull(warehouse, "warehouse");
        Objects.requireNonNull(token, "token");

        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        headers.setBearerAuth(token);

        ResponseEntity<ApiResult<List<ProductDto>>> response =
                client.exchange(
                        "https://inventory.example/api/stocks?warehouse={w}",
                        HttpMethod.GET,
                        new HttpEntity<Void>(headers),
                        STOCK_RESULT,
                        warehouse);

        ApiResult<List<ProductDto>> envelope = response.getBody();
        if (envelope == null || envelope.data() == null) {
            throw new IllegalStateException("Inventory data absent");
        }

        List<ProductDto> products = envelope.data();
        for (ProductDto product : products) {
            if (product == null || product.sku() == null
                    || product.sku().isBlank()
                    || product.available() < 0) {
                throw new IllegalStateException("Invalid stock record");
            }
        }
        return List.copyOf(products);
    }
}
~~~

This example assumes the **`ApiResult<List<ProductDto>>`** contract rather than the plain JSON array shown earlier. `ApiResult` and `ProductDto` are the previously defined records. The example domain does not resolve; real applications need configured base URIs/token sources, request factories, timeouts, retries, error classes, and observability. `List.copyOf` returns an unmodifiable list that rejects null elements, though it does not perform full business validation itself.

The gateway should be instantiated once with a configured `RestTemplate`. Each call builds fresh headers containing the appropriate user or service-account token. Never hold a "current token" in a mutable field on a singleton.

## 14. Relationship to RestClient and WebClient

`ParameterizedTypeReference` is not exclusive to `RestTemplate`. The same `List<ProductDto>` token works in other Spring clients:

| Client | Execution Model | Receiving Generic Responses |
| --- | --- | --- |
| `RestTemplate` | Synchronous, template API | `exchange(..., ParameterizedTypeReference<T>)` |
| `RestClient` (Spring Framework 6.1+) | Synchronous, fluent API | `retrieve().body(ParameterizedTypeReference<T>)` or `toEntity(...)` |
| `WebClient` | Non-blocking/reactive | `retrieve().bodyToMono(ParameterizedTypeReference<T>)` |

RestClient example:

~~~java
List<ProductDto> products = restClient.get()
        .uri("/api/stocks")
        .retrieve()
        .body(new ParameterizedTypeReference<List<ProductDto>>() {});
~~~

WebClient example:

~~~java
Mono<List<ProductDto>> products = webClient.get()
        .uri("/api/stocks")
        .retrieve()
        .bodyToMono(
                new ParameterizedTypeReference<List<ProductDto>>() {});
~~~

`RestClient` here assumes `baseUrl` and tokens/headers are already configured; `WebClient` returns a `Mono`, so do not call `block()` on an event-loop thread. Generic decoding characteristics are similar, while **threading, timeouts, connection pooling, and result handling** differ.

**Version note:** starting in Spring Framework 7.0, `RestTemplate` is marked deprecated to gradually transition toward `RestClient` and is slated for removal in a future version. This does not stop maintenance of existing apps still using RestTemplate; when writing new synchronous integrations in modern Spring, consider `RestClient`. This lesson remains essential for understanding generic response handling in existing projects and during API migrations.

## 15. Comprehensive Practice Exercise

**Assignment:** Implement `InventoryGateway` calling three endpoints:

1. `GET /api/stocks` returning JSON array `List<ProductDto>`.
2. `GET /api/stocks/by-warehouse` returning `Map<String, List<ProductDto>>`.
3. `GET /api/stocks/page?cursor=...` returning `ApiResult<PageEnvelope<ProductDto>>`.

**Functional requirements:** build the exact `ParameterizedTypeReference` for each response, keep `RestTemplate` reusable, encode URIs via templates/builders, attach per-request tokens, check for null bodies, and validate each DTO. Classify error statuses, timeouts, and data errors; log and emit metrics safely.

**Verification requirements:** using `MockRestServiceServer`, test valid 200, malformed JSON 200, 204, 401, 429, 503, nested generics, empty bodies, and pagination. At least one assertion must verify **`instanceof ProductDto`** on the deepest element. Add real HTTP transport tests if evaluating timeouts, connection pooling, or abnormal socket conditions.

| Endpoint | JSON Shape | Token to Pass | What to Verify |
| --- | --- | --- | --- |
| `/api/stocks` | DTO array | `List<ProductDto>` | Elements are `ProductDto` |
| `/api/stocks/by-warehouse` | Map of lists | `Map<String, List<ProductDto>>` | Both keys and element types accurate |
| `/api/stocks/page` | Wrapper + page | `ApiResult<PageEnvelope<ProductDto>>` | Metadata, page items, cursor accurate |

Next, create a generic method `getList(Class<E> elementType)` using `ResolvableType` and `ParameterizedTypeReference.forType(...)`. Compare it with an **incorrect** method using an anonymous `List<E>` token inside a generic method to explain why the compiler permits it yet runtime lacks a concrete `E`.

**Completion criteria:** no manual casting from `List<Map>` to `List<DTO>`; every response uses a type token matching the **exact JSON contract**; HTTP/I/O/deserialization errors are distinguished; calls enforce timeouts, security, and isolated tests.

### Self-Check Questions

1. Why can't `List.class` describe `List<ProductDto>`?
2. When is `getForObject(url, ProductDto[].class)` sufficient, and when is `ParameterizedTypeReference` needed?
3. Why does the anonymous subclass `new ParameterizedTypeReference<List<ProductDto>>() {}` retain the type argument?
4. In `exchange`, why don't you wrap `ResponseEntity<List<ProductDto>>` inside the token?
5. How do you declare type tokens for `Map<String, List<ProductDto>>` and `ApiResult<PageEnvelope<ProductDto>>`?
6. Why doesn't a `List<E>` token declared inside a generic method necessarily know `E` is `ProductDto`?
7. What Java type object does `ParameterizedTypeReference.forType(...)` expect, and how does `ResolvableType` help?
8. Why is HTTP 503 usually not deserialized into the success body even when the token is right?
9. If JSON maps into a DTO yet `available` is negative, what layer is responsible for catching the error?
10. How do you write a test proving the converter instantiated `ProductDto` rather than `LinkedHashMap`?
11. Why does a type token not replace timeouts, retries, connection pooling, and Bearer token protection?
12. When moving from RestTemplate to RestClient, how do type tokens and threading models change?

## 16. Official References

- [Spring Framework — ParameterizedTypeReference Javadoc](https://docs.spring.io/spring-framework/docs/6.1.10/javadoc-api/org/springframework/core/ParameterizedTypeReference.html): type tokens, `getType()`, and `forType(Type)`.
- [Spring Framework — RestTemplate Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestTemplate.html): `exchange` overloads accepting `ParameterizedTypeReference`, synchronous model, and configuration management.
- [Spring Framework — ResolvableType Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/core/ResolvableType.html): describing and building generic structures.
- [Spring Framework — REST Clients reference](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): message converters, RestTemplate, RestClient, WebClient, and API migration guidance.
- [Spring Framework — MockRestServiceServer Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html): testing HTTP clients with simulated responses.

When applying code snippets, verify APIs against your project's actual Java/Spring/Jackson versions. Record examples require Java 16+ (commonly Java 17 with Spring Framework 6+); older Java projects can use DTO classes with converter-compatible constructors/getters/setters instead of records.
