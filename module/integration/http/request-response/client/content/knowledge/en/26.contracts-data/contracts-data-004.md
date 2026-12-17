# Generic Responses, Envelopes, and Nested Lists

An HTTP client receives valid JSON and HTTP `200 OK` from a partner service:

```json
{
  "code": "SUCCESS",
  "message": "OK",
  "requestId": "req-482",
  "data": {
    "items": [
      {"id": "o-101", "amount": 125000},
      {"id": "o-102", "amount": 87000}
    ],
    "nextCursor": null,
    "hasMore": false
  }
}
```

A developer declares `ApiEnvelope<PageData<OrderDto>>` but decodes using `ApiEnvelope.class`. The program still receives an `ApiEnvelope`; the `data` field may actually be a `LinkedHashMap`, and `items` an `ArrayList<LinkedHashMap>`. When the code calls `OrderDto order = result.data().items().get(0)`, it throws `ClassCastException` **after the HTTP request already succeeded**, potentially in a business layer far away from the HTTP call site.

Another project uses `new ParameterizedTypeReference<List<OrderDto>>() {}`, yet the server returns an **object envelope containing a List** rather than a top-level JSON array; the decoder reports a mapping error even though the inner `OrderDto` name is right. A third team decodes cleanly yet turns `data=[]` into "success" even when the response actually carried `code="TOKEN_EXPIRED"`. These issues belong to the **data contract between the HTTP client and upstream**, not transport failures.

This lesson belongs to the **Contracts and Data** chapter, module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. The goal is designing reliable HTTP clients for service integration—from URIs, headers, HTTP status, and body to timeouts/retries, connection management, observability, and network testing. Examples use **Java 21**, **Jackson 2.x**, **Spring Framework 6.1 / Spring Boot 3.3**, **JDK HttpClient**, **RestClient**, and **WebClient**. The direct focus is **generic responses, envelopes, nested generic types, and nested lists**.

**Guiding conclusion:** The expected Java type must describe the **exact JSON shape at every level**, including the `ApiEnvelope<...>` wrapper, `PageData<...>` object, `List<...>`, and `Map<...>`. When decoding, pass a **type token preserving generic parameters**, then verify the business contract; never use raw `Class` or unsafe casts that discard type information.

## 1. Four Contract Layers to Distinguish

A service integration call passes through at least four layers:

| Layer | Question to answer | Example |
|---|---|---|
| HTTP transport | Did the request connect, complete TLS, respect timeouts, and receive a response? | `SSLHandshakeException`, socket timeout |
| HTTP protocol | Do status, Content-Type, headers, and body follow HTTP semantics? | `200 OK`, `429 Too Many Requests` |
| Serialization/schema | Do the JSON object/array and fields map to the right Java types? | `ApiEnvelope<PageData<OrderDto>>` |
| Business contract | Is the response business-successful and scoped to the right request/user? | `code=SUCCESS`, `requestId`, `hasMore=false` |

**HTTP 200 does not guarantee business success.** Conversely, HTTP 404/409/422 can carry an error envelope **completely different** from the success-path DTO. Therefore, logic must classify status/transport first, parse the appropriate shape, validate the envelope, and only then pass data to the domain.

### 1.1. Terminology

- **Envelope/wrapper:** A JSON object wrapping data, status, or metadata; e.g. `{"code":"SUCCESS","data":...}`.
- **Payload:** The value under `data`, `result`, `payload`, or another name defined by the API.
- **Generic response:** A Java type such as `ApiEnvelope<T>`, allowing one response shell to carry multiple payload types.
- **Nested generic:** A structure like `ApiEnvelope<PageData<List<OrderDto>>>`.
- **Nested list:** A list containing lists, e.g. `List<List<OrderDto>>`; distinct from a flat `List<OrderDto>`.
- **Type erasure:** Java does not retain generic arguments at runtime when passing only `List.class` or `ApiEnvelope.class`.
- **Type token:** An object carrying a complete `Type` representation, such as Jackson `TypeReference<T>` or Spring `ParameterizedTypeReference<T>`.
- **Codec/message converter:** A layer converting JSON bytes to Java objects or vice versa; not a system that verifies business logic automatically.
- **Contract validation:** Checking schema/business invariants after deserialization; e.g. `hasMore=true` must have `nextCursor` per API contract.

## 2. Inspect the JSON Shape Before Choosing a Java Type

HTTP responses can have completely different shapes.

### 2.1. Top-level JSON array

```json
[
  {"id":"o-1","amount":1000},
  {"id":"o-2","amount":2000}
]
```

Appropriate target type: `List<OrderDto>`.

Do not use `ApiEnvelope<List<OrderDto>>` if the server has **no** object wrapper.

### 2.2. Envelope directly containing a list

```json
{
  "code": "SUCCESS",
  "data": [
    {"id":"o-1","amount":1000},
    {"id":"o-2","amount":2000}
  ]
}
```

Target type: `ApiEnvelope<List<OrderDto>>`. The outer layer is a JSON object; `data` is a JSON array.

### 2.3. Envelope containing a paginated object

```json
{
  "code": "SUCCESS",
  "data": {
    "items": [
      {"id":"o-1","amount":1000},
      {"id":"o-2","amount":2000}
    ],
    "hasMore": true,
    "nextCursor": "cursor-2"
  }
}
```

Target type: `ApiEnvelope<PageData<OrderDto>>`, assuming `PageData<T>` defines `List<T> items`.

This is **not** `ApiEnvelope<PageData<List<OrderDto>>>`. The second type makes `items` a **List<List<OrderDto>>**—meaning every element of `items` would itself have to be a JSON array.

### 2.4. Envelope containing groups (nested lists)

```json
{
  "code": "SUCCESS",
  "data": [
    [
      {"id":"o-1","amount":1000},
      {"id":"o-2","amount":2000}
    ],
    [
      {"id":"o-3","amount":3000}
    ]
  ]
}
```

Target type: `ApiEnvelope<List<List<OrderDto>>>`.

Do not force this into `ApiEnvelope<List<OrderDto>>`. The second-level JSON array carries group/batch meaning and must be preserved in the model or flattened intentionally **after** contract validation.

### 2.5. Envelope containing a map from region to list

```json
{
  "code": "SUCCESS",
  "data": {
    "north": [{"id":"o-1","amount":1000}],
    "south": [{"id":"o-2","amount":2000}]
  }
}
```

Target type: `ApiEnvelope<Map<String, List<OrderDto>>>`. The `north/south` keys are dynamic map keys, not an `items` field inside `PageData`.

### 2.6. Shape-to-Java-type reference table

| JSON at root | JSON inside data | Java target |
|---|---|---|
| `[...]` | No wrapper | `List<OrderDto>` |
| `{code,data}` | `{id,...}` | `ApiEnvelope<OrderDto>` |
| `{code,data}` | `[...]` | `ApiEnvelope<List<OrderDto>>` |
| `{code,data}` | `{items:[...],hasMore}` | `ApiEnvelope<PageData<OrderDto>>` |
| `{code,data}` | `[[...],[...]]` | `ApiEnvelope<List<List<OrderDto>>>` |
| `{code,data}` | `{north:[...],south:[...]}` | `ApiEnvelope<Map<String,List<OrderDto>>>` |
| `{code,data}` | `{items:[[...]],hasMore}` | `ApiEnvelope<PageData<List<OrderDto>>>` |
| `{data:{result:{...}}}` | Additional wrapper level | Model each wrapper level explicitly; never skip a level |

### 2.7. Multi-layer mapping diagram

```mermaid
flowchart TD
    A["HTTP 200 + application/json"] --> B["Root JSON object"]
    B --> C["ApiEnvelope<T>"]
    C --> D{"What is T according to JSON?"}
    D -->|"Order object"| E["OrderDto"]
    D -->|"Array of orders"| F["List<OrderDto>"]
    D -->|"Page object"| G["PageData<OrderDto>"]
    D -->|"Array of arrays"| H["List<List<OrderDto>>"]
    D -->|"Map group→orders"| I["Map<String,List<OrderDto>>"]
    G --> J["items: List<OrderDto>"]
    G --> K["hasMore, nextCursor"]
```

**Rule:** Draw the JSON tree and replace each object/array node with a matching Java type at the exact same level. Never guess generics from an endpoint name or a variable named `data`.

## 3. Java 21 Models for Envelopes and Page DTOs

Records offer a concise choice for immutable DTOs, working cleanly with Jackson in properly configured Spring Boot 3.3 applications.

```java
import java.math.BigDecimal;
import java.util.List;

public record OrderDto(
        String id,
        BigDecimal amount,
        String currency) {}

public record ApiEnvelope<T>(
        String code,
        String message,
        T data,
        String requestId) {}

public record PageData<T>(
        List<T> items,
        Boolean hasMore,
        String nextCursor,
        Integer totalPages) {}
```

Real systems may include `traceId`, `errors`, `timestamp`, or `meta`. Never add fields simply because "APIs usually have them"; treat the real schema as the source of truth.

### 3.1. Why use `BigDecimal` instead of `double` for money?

`double` is binary floating-point and cannot represent decimal amounts accurately. In orders/payments examples, use `BigDecimal` for monetary amounts when the contract defines decimal currency values, paired with scale, rounding, and currency rules. Huge JSON numbers can overflow `long`; choose types according to real data bounds.

### 3.2. `Boolean` instead of `boolean` for required metadata

When `boolean hasMore` is missing from JSON, it can deserialize to default `false` under some configurations, tricking the client into assuming EOF. `Boolean hasMore` allows detecting `null`/missing during validation:

```java
if (page.hasMore() == null) {
    throw new ContractViolation(
            "Missing hasMore on paginated response");
}
```

Similarly, `Integer totalPages` distinguishes missing from 0. However, switching to wrapper types alone **does not distinguish missing from explicit JSON null**; if the contract demands that distinction, check presence via the JSON tree/schema or a custom deserializer.

### 3.3. Immutability does not equal valid data

Records make APIs cleaner, yet Jackson can still instantiate:

```java
new PageData<OrderDto>(
        null, null, "cursor-X", -1);
```

Verify:

- `items != null` if required by schema.
- No null elements if forbidden by contract.
- `hasMore != null` and `nextCursor` consistency.
- `totalPages>=0` when present.
- `OrderDto.id` non-blank; `amount` within valid bounds.
- `requestId` present and properly formatted if required.

Never rely solely on the Java generic compiler to enforce JSON contracts.

## 4. Type Erasure: Why `LinkedHashMap cannot be cast` Happens

In Java:

```java
List<OrderDto> orders;
List<String> names;
```

Both lists share the raw runtime class `java.util.ArrayList`/`java.util.List`; generic arguments exist primarily in compile-time metadata and are absent from `List.class`.

### 4.1. Wrong: decoding with raw `ApiEnvelope.class`

```java
ObjectMapper mapper = new ObjectMapper();

ApiEnvelope<?> response = mapper.readValue(
        json, ApiEnvelope.class);

// In practice data is usually a Map (e.g. LinkedHashMap),
// not PageData<OrderDto>.
Object rawData = response.data();
```

When you subsequently cast:

```java
@SuppressWarnings("unchecked")
PageData<OrderDto> page =
        (PageData<OrderDto>) response.data();
// Can throw ClassCastException here because data is a Map.
```

For nested collections, casting the `List` itself sometimes succeeds because the raw `List` class matches, and the failure surfaces only **when reading an element**:

```java
@SuppressWarnings("unchecked")
List<OrderDto> orders = (List<OrderDto>) rawList;

// orders may actually contain LinkedHashMap instances.
// The bug surfaces only at get(0), stream map, or use site.
OrderDto first = orders.get(0);
```

**A compiler warning is not a decoding test.** Pass a complete type token instead of raw casts.

### 4.2. Raw `List.class` also drops element types

```java
List<?> values = mapper.readValue(jsonArray, List.class);
// For a JSON array of objects, elements are usually LinkedHashMaps.
```

`List.class` states only that the root is a list. It does not state whether each element is an `OrderDto` or a nested list. For JSON scalars/strings, Jackson maps primitive-like values to corresponding runtime types; not every element becomes a Map.

### 4.3. Generic helpers easily create false confidence

Wrong or misleading:

```java
public <T> ApiEnvelope<T> decode(
        String json, ObjectMapper mapper) throws Exception {
    return mapper.readValue(
            json, new TypeReference<ApiEnvelope<T>>() {});
}
```

Inside a generic method, `T` **remains an unresolved type variable at runtime**; the anonymous type token captures `ApiEnvelope<T>`, unaware that the caller wanted `T=PageData<OrderDto>`. Jackson may resolve `T` to `Object` and construct Maps/Lists. Never assume `new TypeReference<...>(){}` rescues type erasure when type parameters are not closed with concrete types.

**Solution:** Have the caller pass `TypeReference<ApiEnvelope<PageData<OrderDto>>>` or a `JavaType`/`ParameterizedTypeReference` holding concrete types; if writing a generic helper, accept the type token or `JavaType` from the caller.

## 5. Jackson `TypeReference`: Decoding Static Nested Generics

Jackson provides `com.fasterxml.jackson.core.type.TypeReference<T>` to preserve generic information inside an anonymous subclass.

### 5.1. `ApiEnvelope<PageData<OrderDto>>`

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

TypeReference<ApiEnvelope<PageData<OrderDto>>> type =
        new TypeReference<>() {};

ApiEnvelope<PageData<OrderDto>> envelope =
        mapper.readValue(json, type);

PageData<OrderDto> page = envelope.data();
OrderDto first = page.items().get(0);
```

Here the type token captures the full tree:

```text
ApiEnvelope
  └── T = PageData
      └── T = OrderDto
          └── items = List<OrderDto>
```

This is the right choice when the response type is **fixed at compile time**.

### 5.2. Envelope containing `List<OrderDto>`

```java
TypeReference<ApiEnvelope<List<OrderDto>>> type =
        new TypeReference<>() {};

ApiEnvelope<List<OrderDto>> result =
        mapper.readValue(json, type);
```

Clearly distinct from:

```java
TypeReference<List<ApiEnvelope<OrderDto>>> different =
        new TypeReference<>() {};
```

The second shape requires a top-level JSON array where **each element is an envelope**, rather than a single envelope wrapping a list.

### 5.3. Nested List and Map

```java
TypeReference<ApiEnvelope<List<List<OrderDto>>>> nested =
        new TypeReference<>() {};

ApiEnvelope<List<List<OrderDto>>> groups =
        mapper.readValue(nestedJson, nested);

TypeReference<ApiEnvelope<Map<String, List<OrderDto>>>> mapped =
        new TypeReference<>() {};

ApiEnvelope<Map<String, List<OrderDto>>> byRegion =
        mapper.readValue(mapJson, mapped);
```

Import `java.util.List/Map` and match the JSON input to the exact shape. If JSON `data` is an object with a `batches` field rather than an array, define a `BatchData<T>` record rather than forcing everything into nested Lists.

## 6. Jackson `JavaType`: When Payload Types Are Selected Dynamically

When a generic HTTP gateway receives `Class<T> dtoClass` or a caller-supplied `JavaType`, `TypeFactory` lets you build nested generic types **at runtime**.

### 6.1. Constructing `ApiEnvelope<PageData<OrderDto>>`

```java
import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.type.TypeFactory;

ObjectMapper mapper = new ObjectMapper();
TypeFactory types = mapper.getTypeFactory();

JavaType orderType = types.constructType(OrderDto.class);
JavaType pageType = types.constructParametricType(
        PageData.class, orderType);

JavaType envelopeType = types.constructParametricType(
        ApiEnvelope.class, pageType);

ApiEnvelope<?> envelope =
        mapper.readValue(json, envelopeType);
```

`JavaType` preserves the structure tree; `ApiEnvelope<?>` in the final snippet intentionally avoids claiming full static typing, yet the runtime object holds the right payload if mapping succeeds. When a typed API is needed, a helper can accept `Class<T>` and return `ApiEnvelope<PageData<T>>` with verified generic handling rather than arbitrary raw casts.

### 6.2. Nested List at runtime

```java
JavaType orderType = types.constructType(OrderDto.class);
JavaType orderList = types.constructCollectionType(
        List.class, orderType);
JavaType nestedLists = types.constructCollectionType(
        List.class, orderList);
JavaType envelope = types.constructParametricType(
        ApiEnvelope.class, nestedLists);

ApiEnvelope<?> output = mapper.readValue(json, envelope);
```

### 6.3. `Map<String,List<OrderDto>>`

```java
JavaType element = types.constructType(OrderDto.class);
JavaType listType = types.constructCollectionType(
        List.class, element);
JavaType mapType = types.constructMapType(
        Map.class, types.constructType(String.class), listType);

JavaType envelope = types.constructParametricType(
        ApiEnvelope.class, mapType);
```

Verify the `constructCollectionType`, `constructMapType`, and `constructParametricType` overloads for your Jackson version. Never use `Class.forName(payloadTypeFromRemote)` to dynamically choose classes to deserialize; that both fails to preserve generic types properly and widens security risk.

### 6.4. Generic helper accepting `JavaType` from caller

```java
public static Object decodeEnvelope(
        ObjectMapper mapper,
        String json,
        JavaType payloadType) throws IOException {

    JavaType envelopeType = mapper.getTypeFactory()
            .constructParametricType(
                    ApiEnvelope.class, payloadType);

    return mapper.readValue(json, envelopeType);
}
```

Returning `Object` is intentional in this illustrative helper to **avoid lying about static types**. In production, provide overloads taking `TypeReference<ApiEnvelope<T>>` and returning `ApiEnvelope<T>`, or a codec abstraction carrying the type token end-to-end so callers avoid unchecked casts.

**Remember across the two libraries:** Jackson `TypeReference` and Spring `ParameterizedTypeReference` are both type tokens, yet they are **different classes**; `JavaType` is Jackson's own type model. Choose the right API for the layer you are in.

## 7. Java 21 JDK `HttpClient`: HTTP Response and Jackson Are Two Separate Steps

JDK `java.net.http.HttpClient` handles HTTP transport but **does not automatically convert JSON into generic Java DTOs**. You obtain the response body with an appropriate `BodyHandler` and then pass it to Jackson.

### 7.1. Small JSON pages: `ofString` + `TypeReference`

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Objects;

public final class OrderJdkGateway {
    private static final TypeReference<
            ApiEnvelope<PageData<OrderDto>>> ORDER_PAGE_TYPE =
            new TypeReference<>() {};

    private final HttpClient http;
    private final ObjectMapper mapper;

    public OrderJdkGateway(HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    public PageData<OrderDto> firstPage() throws Exception {
        HttpRequest request = HttpRequest.newBuilder(
                    URI.create("https://orders.partner.example/v1/orders"))
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new UpstreamHttpFailure(response.statusCode());
        }

        ApiEnvelope<PageData<OrderDto>> envelope =
                mapper.readValue(
                        response.body(), ORDER_PAGE_TYPE);

        return EnvelopeValidator.requirePage(envelope);
    }
}
```

`UpstreamHttpFailure` and `EnvelopeValidator` are application-defined components; a validator is built later in this lesson. Key points for the JDK example:

- **HTTP status** must be verified before treating the body as a success envelope.
- `BodyHandlers.ofString()` **buffers the entire body**, suitable for size-bounded JSON, not files or arbitrary multi-GB responses.
- Request `timeout` **does not replace** an overall deadline covering pagination, retries, and processing.
- If the server returns 204/empty body when the contract requires an envelope, treat it as a contract error.
- Content-Type must match `application/json` or the contracted media type; an HTML 502 body from a gateway is not JSON.
- Raw exceptions must not print URLs, queries, Authorization/Cookie headers, or bodies containing PII.
- `HttpClient` should be reused; never build a new pool per page or request.
- JSON bodies may contain records belonging to another tenant; validate ownership/authorization separately.

### 7.2. Bounding response size before deserializing

`HttpResponse.BodyHandlers.ofByteArray()` and `ofString()` buffer the entire body before `ObjectMapper` runs. Checking `response.body().length()` **afterward** can be too late if the server sends a massive payload.

For untrusted responses, use a size-capped body handler/subscriber or read through a bounded `InputStream`. Conceptual example:

```java
HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream input = response.body()) {
    if (response.statusCode() != 200) {
        throw new UpstreamHttpFailure(response.statusCode());
    }

    // LimitedInputStream is an application helper you must implement
    // or source from an equivalent library enforcing the cap.
    InputStream limited = new LimitedInputStream(
            input, 2L * 1024 * 1024);

    ApiEnvelope<PageData<OrderDto>> envelope =
            mapper.readValue(limited, ORDER_PAGE_TYPE);

    return EnvelopeValidator.requirePage(envelope);
}
```

Here `LimitedInputStream` is pseudocode/an application helper, **not a standard JDK class**. The implementation must throw on overflow rather than silently returning a fake EOF at byte 2 MiB; silent truncation can trick parsers into thinking JSON is complete or hiding trailing content. JDK `ofInputStream()` requires callers to drain or close the stream; try-with-resources ensures closing on every path.

### 7.3. Do not conflate transport, decode, and business failures

| Failure | Stage | Example |
|---|---|---|
| Transport | Before a valid response arrives | DNS, TLS handshake, connect timeout |
| HTTP | Error status code received | 401, 429, 503 |
| Decode | Body mismatches type or JSON syntax | Root array instead of object, String instead of BigDecimal |
| Contract | DTO decoded, yet fields are nonsensical | `code=SUCCESS` with `data=null` |
| Business | Envelope reports application failure | `code=TOKEN_EXPIRED` inside HTTP 200 |

Retry policies must also distinguish these groups; schema mapping errors cannot be cured by back-to-back network retries.

## 8. Spring `RestClient` 6.1: `ParameterizedTypeReference` Right at the HTTP Boundary

Spring `RestClient.ResponseSpec` provides overloads:

- `body(Class<T>)` and `body(ParameterizedTypeReference<T>)`.
- `toEntity(Class<T>)` and `toEntity(ParameterizedTypeReference<T>)`.

When the response wraps a generic envelope, use the **`ParameterizedTypeReference`** overload, never `ApiEnvelope.class`.

### 8.1. Reading `ApiEnvelope<PageData<OrderDto>>`

```java
import java.util.Objects;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

public final class PartnerOrderRestGateway {
    private static final ParameterizedTypeReference<
            ApiEnvelope<PageData<OrderDto>>> ORDER_PAGE_TYPE =
            new ParameterizedTypeReference<>() {};

    private final RestClient client;

    public PartnerOrderRestGateway(RestClient client) {
        this.client = client;
    }

    public PageData<OrderDto> getFirstPage() {
        ApiEnvelope<PageData<OrderDto>> envelope =
                client.get()
                        .uri("/v1/orders?limit=100")
                        .accept(org.springframework.http.MediaType.APPLICATION_JSON)
                        .retrieve()
                        .body(ORDER_PAGE_TYPE);

        return EnvelopeValidator.requirePage(envelope);
    }

    public ResponseEntity<ApiEnvelope<PageData<OrderDto>>> 
            getFirstPageWithHeaders() {
        return client.get()
                .uri("/v1/orders?limit=100")
                .retrieve()
                .toEntity(ORDER_PAGE_TYPE);
    }
}
```

This assumes `RestClient` has `baseUrl("https://orders.partner.example")` and a custom `EnvelopeValidator`. To inspect response headers/status, `toEntity(...)` returns `ResponseEntity<T>` while preserving generic types. Under `body(...)`, the contract allows returning `null` when there is no body, so the validator must check for null.

### 8.2. Wrong: `body(ApiEnvelope.class)` followed by generic cast

```java
ApiEnvelope raw = client.get()
        .uri("/v1/orders")
        .retrieve()
        .body(ApiEnvelope.class);

// An unsafe cast cannot fix runtime types.
@SuppressWarnings("unchecked")
ApiEnvelope<PageData<OrderDto>> wrong =
        (ApiEnvelope<PageData<OrderDto>>) raw;
```

The cast succeeds due to erasure, yet `data` remains a `LinkedHashMap`. Failures surface when accessing `PageData`—far from the decode site.

### 8.3. Nested lists via `RestClient`

```java
private static final ParameterizedTypeReference<
        ApiEnvelope<List<List<OrderDto>>>> GROUPED_ORDERS_TYPE =
        new ParameterizedTypeReference<>() {};

ApiEnvelope<List<List<OrderDto>>> result =
        client.get()
                .uri("/v1/orders/groups")
                .retrieve()
                .body(GROUPED_ORDERS_TYPE);
```

If JSON returns `data:{"groups":[...]}` instead of `data:[[...]]`, that type is **wrong**. Model `ApiEnvelope<GroupData<OrderDto>>`; a generic token preserves types but does not reshape JSON.

### 8.4. URI encoding and pagination metadata

For cursors containing `+`, `/`, `=`, or Unicode characters, never concatenate raw strings:

```java
ApiEnvelope<PageData<OrderDto>> response =
        client.get()
                .uri(builder -> builder
                        .path("/v1/orders")
                        .queryParam("limit", 100)
                        .queryParam("cursor", cursor)
                        .build())
                .retrieve()
                .body(ORDER_PAGE_TYPE);
```

This snippet assumes `cursor` is non-null; for the first page, avoid appending a null query parameter or use conditional builder logic per contract. The URI template/builder must apply encoding matching the server's policy. Beyond generic decoding, validate `hasMore/nextCursor`, page limits, and snapshot consistency.

### 8.5. HTTP error handlers do not replace business validation

By default, RestClient usually throws `RestClientResponseException` for HTTP statuses >=400. An HTTP 200 response containing `ApiEnvelope(code="FAILED",data=null)` **is not automatically turned into an exception**; business fields must be validated explicitly.

If an API returns errors with a different shape:

```json
{
  "error": {
    "code": "RATE_LIMIT",
    "detail": "Try later"
  }
}
```

Do not force the error body into `ApiEnvelope<PageData<OrderDto>>` expecting the generic DTO to sort it out. Branch on HTTP status and Content-Type, then decode the matching error DTO within a byte limit.

## 9. Spring `RestTemplate` and HTTP Interface: Preserving Types in Signatures

### 9.1. `RestTemplate` `exchange(ParameterizedTypeReference)`

In legacy Spring `RestTemplate` codebases, avoid:

```java
// Drops generic arguments:
ApiEnvelope body = restTemplate.getForObject(
        url, ApiEnvelope.class);
```

Use `exchange(...)` with a type token instead:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

ParameterizedTypeReference<
        ApiEnvelope<PageData<OrderDto>>> type =
        new ParameterizedTypeReference<>() {};

ResponseEntity<ApiEnvelope<PageData<OrderDto>>> response =
        restTemplate.exchange(
                "https://orders.partner.example/v1/orders",
                HttpMethod.GET,
                null,
                type);

ApiEnvelope<PageData<OrderDto>> envelope =
        response.getBody();
```

Do not construct a new `RestTemplate` per call; reuse application-configured request factories and timeouts.

### 9.2. HTTP Interface declaring concrete types

A Spring HTTP Interface can declare:

```java
import org.springframework.web.service.annotation.GetExchange;

public interface OrderPartnerApi {
    @GetExchange("/v1/orders")
    ApiEnvelope<PageData<OrderDto>> orders();
}
```

The proxy adapter (RestClient/WebClient) inspects the method's generic return type to decode the structure properly, provided codecs/converters and signatures are configured appropriately. **Keep concrete nested types in the method contract.** If an interface method returns raw `ApiEnvelope` or `Object`, type information will not magically materialize at runtime.

If a generic method like `<T> ApiEnvelope<T> fetch(...)` passes no runtime type token, the proxy cannot infer the payload type from a business parameter such as the string `"orders"`.

### 9.3. `ResponseEntity<T>` is not `ApiEnvelope<T>`

The two wrappers serve different roles:

| Wrapper | Layer | Contains |
|---|---|---|
| `ResponseEntity<T>` | Spring HTTP | HTTP status, headers, body T |
| `ApiEnvelope<T>` | Application/partner contract | code, message, data, requestId |
| `PageData<T>` | Pagination contract | items, nextCursor, hasMore |
| `Mono<T>` / `Flux<T>` | Reactive delivery | One or more signals/items |

You can have `ResponseEntity<ApiEnvelope<PageData<OrderDto>>>`, yet you must never confuse HTTP status `response.getStatusCode()` with business status `response.getBody().code()`.

## 10. Spring `WebClient`: `bodyToMono` with Full Generic Types

WebClient decodes responses via `bodyToMono(ParameterizedTypeReference<T>)` or `bodyToFlux(ParameterizedTypeReference<T>)`, depending on **root shape** and streaming semantics.

### 10.1. Envelope + page

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class PartnerOrderReactiveGateway {
    private static final ParameterizedTypeReference<
            ApiEnvelope<PageData<OrderDto>>> PAGE_TYPE =
            new ParameterizedTypeReference<>() {};

    private final WebClient webClient;

    public PartnerOrderReactiveGateway(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<PageData<OrderDto>> getPage() {
        return webClient.get()
                .uri("/v1/orders?limit=100")
                .retrieve()
                .bodyToMono(PAGE_TYPE)
                .switchIfEmpty(Mono.error(
                        new ContractViolation(
                                "Expected envelope body")))
                .map(EnvelopeValidator::requirePage);
    }
}
```

`ContractViolation` and `EnvelopeValidator` are application-defined. `switchIfEmpty` matters because `Mono.empty()` can represent an empty-body response; **never confuse `Mono.empty` with an envelope containing `data=[]`**.

### 10.2. When the root is a genuine JSON array

```json
[
  {"id":"o-1","amount":1000,"currency":"VND"},
  {"id":"o-2","amount":2000,"currency":"VND"}
]
```

If the server returns a **top-level array**, the options are:

```java
Mono<List<OrderDto>> all =
        webClient.get()
                .uri("/v1/orders")
                .retrieve()
                .bodyToMono(
                    new ParameterizedTypeReference<List<OrderDto>>() {});

Flux<OrderDto> elements =
        webClient.get()
                .uri("/v1/orders")
                .retrieve()
                .bodyToFlux(OrderDto.class);
```

`bodyToFlux(OrderDto.class)` can emit top-level array elements incrementally depending on the decoder. `bodyToMono(List<OrderDto>)` must materialize the whole list. For very large arrays, choose streaming/NDJSON or pagination per contract rather than blindly raising memory limits.

### 10.3. If the root is an envelope, you cannot call `bodyToFlux(OrderDto.class)` directly

With JSON:

```json
{
  "code": "SUCCESS",
  "data": [
    {"id":"o-1","amount":1000,"currency":"VND"}
  ]
}
```

`bodyToFlux(OrderDto.class)` cannot jump straight into the `data` field like a JSONPath expression. Decode the envelope first:

```java
Flux<OrderDto> orders = webClient.get()
        .uri("/v1/orders")
        .retrieve()
        .bodyToMono(
            new ParameterizedTypeReference<
                ApiEnvelope<List<OrderDto>>>() {})
        .switchIfEmpty(Mono.error(
            new ContractViolation("Missing envelope")))
        .map(EnvelopeValidator::requireOrderList)
        .flatMapMany(Flux::fromIterable);
```

**Memory note:** This approach materializes the entire `data` list before emitting items. `flatMapMany(Flux::fromIterable)` does not turn decoding a huge envelope array into byte streaming. If responses are huge, require API pagination or NDJSON/SSE, or use a custom streaming parser that handles envelope boundaries with memory bounds.

### 10.4. Error paths with `exchangeToMono`

```java
Mono<ApiEnvelope<PageData<OrderDto>>> result =
        webClient.get()
                .uri("/v1/orders")
                .exchangeToMono(response -> {
                    if (!response.statusCode().is2xxSuccessful()) {
                        int status = response.statusCode().value();
                        return response.releaseBody()
                                .then(Mono.error(
                                    new UpstreamHttpFailure(status)));
                    }
                    return response.bodyToMono(PAGE_TYPE)
                            .switchIfEmpty(Mono.error(
                                new ContractViolation(
                                    "Missing success body")));
                });
```

This deliberately drops the error body, suitable when detailed error codes are unnecessary; if error responses must be parsed, use a **dedicated error type** and enforce a size limit. Never buffer unbounded error bodies just to log them. `exchangeToMono` returns a publisher tied to the response lifecycle; do not retain `ClientResponse` or `DataBuffer` outside its scope.

## 11. `Mono`, `Flux`, `List<T>`, and `PageData<T>` Are Not Interchangeable

Consider four types:

- `Mono<ApiEnvelope<List<OrderDto>>>`: one response body containing a list; typically aggregates the list.
- `Flux<OrderDto>`: multiple elements emitted incrementally, without inherent envelope metadata.
- `Mono<ApiEnvelope<PageData<OrderDto>>>`: one envelope containing a page with items and cursor.
- `Flux<ApiEnvelope<PageData<OrderDto>>>`: multiple **HTTP/page-level envelopes** in sequence, typically orchestrated per request by the application.

Choosing `Flux` does not change the server's root JSON shape. A root JSON object must be decoded as an object first; streaming `data.items` out of a massive JSON envelope requires a suitable format/parser or a revised API contract.

### 11.1. Memory and codec limits

In Spring Framework 6.1, many default codecs enforce buffering limits (often 256 KiB by default for certain aggregate/decode paths). `DataBufferLimitException` can be a **local decoder error**, not an HTTP 413 from the server.

Example WebClient configuration for small JSON pages exceeding 256 KiB:

```java
WebClient client = WebClient.builder()
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(2 * 1024 * 1024))
        .build();
```

Never raise `maxInMemorySize` to several gigabytes to "fix" missing pagination. Bound per-page payloads, item counts, total pages, and total items, and use streaming sinks where needed. A nested `List<List<OrderDto>>` can hold millions of elements even though the Java code is a single clean line.

### 11.2. A reactive error is not an Empty List

`Mono.empty()` means the publisher emitted no value. `Mono.just(new ApiEnvelope<>(..., List.of(), ...))` means **there is an envelope with an empty list**. `Mono.error(...)` means a failure occurred.

Code like:

```java
.onErrorResume(ex ->
        Mono.just(new ApiEnvelope<>(
                "SUCCESS", "fallback",
                List.<OrderDto>of(), "fallback")))
```

turns network, codec, and business errors into fake successful data. Fall back only when the business contract **officially accepts** default data, and record provenance/fallback status rather than attaching a forged `SUCCESS` code.

## 12. Envelope Business Status Must Be Validated Independently

An API can return:

```json
{
  "code": "SESSION_EXPIRED",
  "message": "Please login again",
  "requestId": "req-912",
  "data": null
}
```

Even with HTTP status 200, callers **must not** treat `data` as valid.

Illustrative validation class:

```java
import java.util.List;

public final class EnvelopeValidator {
    private EnvelopeValidator() {}

    public static PageData<OrderDto> requirePage(
            ApiEnvelope<PageData<OrderDto>> envelope) {

        if (envelope == null) {
            throw new ContractViolation(
                    "Response envelope is absent");
        }
        if (!"SUCCESS".equals(envelope.code())) {
            throw new UpstreamBusinessFailure(envelope.code());
        }

        PageData<OrderDto> page = envelope.data();
        if (page == null || page.items() == null) {
            throw new ContractViolation(
                    "Success page is missing items");
        }
        if (page.hasMore() == null) {
            throw new ContractViolation(
                    "Missing hasMore");
        }
        if (page.hasMore() &&
                (page.nextCursor() == null
                    || page.nextCursor().isBlank())) {
            throw new ContractViolation(
                    "hasMore=true without nextCursor");
        }
        if (!page.hasMore() &&
                page.nextCursor() != null) {
            throw new ContractViolation(
                    "Conflicting nextCursor at EOF");
        }
        if (page.totalPages() != null
                && page.totalPages() < 0) {
            throw new ContractViolation(
                    "totalPages cannot be negative");
        }
        if (page.items().stream().anyMatch(
                item -> item == null
                        || item.id() == null
                        || item.id().isBlank())) {
            throw new ContractViolation(
                    "Invalid order item");
        }
        return page;
    }

    public static List<OrderDto> requireOrderList(
            ApiEnvelope<List<OrderDto>> envelope) {

        if (envelope == null) {
            throw new ContractViolation("Missing envelope");
        }
        if (!"SUCCESS".equals(envelope.code())) {
            throw new UpstreamBusinessFailure(envelope.code());
        }
        if (envelope.data() == null) {
            throw new ContractViolation(
                    "Success data list is null");
        }
        return List.copyOf(envelope.data());
    }
}
```

`ContractViolation` and `UpstreamBusinessFailure` are application-defined exceptions; never print raw upstream error messages or data containing secrets.

**Important:** The validator's check `hasMore=false ⇒ nextCursor=null` is an **illustrative contract**, not a rule to apply blindly to every API. Some APIs emit a next token even when the flag is false. Derive validations from the specific partner schema and contract.

### 12.1. HTTP status and business code form two failure axes

| HTTP | Envelope | Appropriate handling |
|---|---|---|
| 200 | SUCCESS + valid data | Process |
| 200 | SUCCESS + invalid missing/null data | ContractViolation |
| 200 | TOKEN_EXPIRED | Auth/session flow for the exact identity |
| 200 | RATE_LIMITED | Retry if permitted by contract, within deadline |
| 201 | SUCCESS + entity | Process per create contract |
| 204 | Empty body | Valid when endpoint requires no envelope |
| 400/422 | Problem/Error DTO | Client validation/business error |
| 401/403 | Auth error | Never retry with another user's credentials |
| 404 | Not found | Never turn into `data=[]` unless contracted |
| 429 | Error envelope or alternate body | Rate limit, Retry-After |
| 500/502/503/504 | Gateway/server error | Conditional retry within budget |

When a response pairs HTTP 200 with a business error, do not conflate it with HTTP 503 in metrics, exceptions, or retries. Track both `http.status_code` and `upstream.business_code`.

## 13. Distinguishing Missing, Null, Empty Array, Empty Object, and No Body

These responses are **not equivalent**:

```json
{"code":"SUCCESS","data":[]}
```

```json
{"code":"SUCCESS","data":null}
```

```json
{"code":"SUCCESS"}
```

```json
{"code":"SUCCESS","data":{}}
```

```http
HTTP/1.1 204 No Content
```

### 13.1. Rules for each case

| Received form | JSON/HTTP meaning | Required action |
|---|---|---|
| `data: []` | Valid list with zero elements | May be success-empty if contract permits |
| `data: null` | Field present with JSON null value | Enforce nullable contract |
| `data` field missing | Schema omitted the field | Distinguish optional from contract error |
| `data: {}` | Empty object, **not an array** | Valid only when payload type is a matching object |
| `data: [[]]` | List containing **one** empty list | Distinct from outer empty list `[]` |
| `data: [null]` | List containing a null element | Validate if null elements are forbidden |
| 204 No Content | HTTP response with no body | Do not attempt to parse a required envelope |
| 200 with zero-byte body | HTTP success without JSON | Likely a contract error |
| `data: ""` | Empty string, not a list | Type mismatch when expecting a list |

### 13.2. When you must distinguish missing from explicit null, inspect the JSON tree

Jackson maps many missing properties and explicit nulls to `null` in a Java record. If the contract assigns them different meanings, inspect before converting to a DTO:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonNode root = mapper.readTree(json);

if (root == null || !root.isObject()) {
    throw new ContractViolation(
            "Expected a JSON object envelope");
}

JsonNode data = root.get("data");

if (data == null) {
    throw new ContractViolation(
            "Required field data is missing");
}
if (data.isNull()) {
    throw new ContractViolation(
            "data is present but null");
}
if (!data.isArray()) {
    throw new ContractViolation(
            "Expected data array");
}
```

In this example, the target is `ApiEnvelope<List<OrderDto>>`, so `data` must be an array. For `ApiEnvelope<PageData<OrderDto>>`, `data` must be an object. If an API allows `data=null` when `code=NOT_FOUND`, branch on business status **before** requiring non-null payload.

**Never normalize every null into an empty list** silently: it erases the difference between "no data" and "server violated the contract".

### 13.3. An empty collection does not automatically mean pagination EOF

A `PageData<OrderDto>` can carry `items=[]` alongside `hasMore=true` and a valid `nextCursor`. Keep fetching if the contract allows it. An empty payload inside an envelope does not prove all pages were retrieved.

### 13.4. `Optional<T>` is not an automatic fix for JSON missing fields

You can use `Optional<T>` in domain APIs, though Jackson needs appropriate modules/configuration for Java 8 types; furthermore, `Optional.empty()` still collapses missing and explicit null. For wire DTO contracts, nullable references + validation or `JsonNode` presence checks are usually clearer when precision is needed.

## 14. Nested Lists: Preserving Groups vs. Intentional Flattening

A two-dimensional JSON array:

```json
{
  "code": "SUCCESS",
  "data": [
    [{"id":"a","amount":10,"currency":"VND"}],
    [],
    [
      {"id":"b","amount":20,"currency":"VND"},
      {"id":"c","amount":30,"currency":"VND"}
    ]
  ]
}
```

Java representation:

```java
ApiEnvelope<List<List<OrderDto>>> envelope = ...;

List<List<OrderDto>> groups = envelope.data();

// There are 3 groups; the 2nd group is empty.
int groupCount = groups.size();
int secondGroupSize = groups.get(1).size();
```

If converted into a flat list:

```java
List<OrderDto> flattened = groups.stream()
        .flatMap(List::stream)
        .toList();
```

The result contains three orders `[a,b,c]` but **loses the three-group boundaries** and any record of the empty group. This is acceptable only when the domain contract has no need for batch/region/category grouping.

### 14.1. `List<PageData<T>>` differs from `PageData<List<T>>`

Two types:

```java
ApiEnvelope<List<PageData<OrderDto>>> manyPages;
ApiEnvelope<PageData<List<OrderDto>>> pageOfGroups;
```

Corresponding shapes:

```json
{
  "data": [
    {"items":[{"id":"a"}],"hasMore":true},
    {"items":[{"id":"b"}],"hasMore":false}
  ]
}
```

and:

```json
{
  "data": {
    "items": [
      [{"id":"a"}],
      [{"id":"b"}]
    ],
    "hasMore": false
  }
}
```

These simplified JSON snippets illustrate shape only and omit envelope fields. **They are not interchangeable.** Check the exact placement of `[]` and `{}` at every level.

### 14.2. Prefer typed group objects when groups carry business meaning

If each group has a `warehouseId` or `date`, never use `List<List<OrderDto>>` and infer meaning by index.

```json
{
  "code": "SUCCESS",
  "data": {
    "groups": [
      {
        "warehouseId": "W1",
        "orders": [{"id":"a","amount":10,"currency":"VND"}]
      },
      {
        "warehouseId": "W2",
        "orders": []
      }
    ]
  }
}
```

Cleaner model:

```java
public record WarehouseOrders<T>(
        String warehouseId,
        List<T> orders) {}

public record GroupedOrders<T>(
        List<WarehouseOrders<T>> groups) {}

// Target type:
ApiEnvelope<GroupedOrders<OrderDto>> typedResult;
```

A nested list does not state what a group represents; when the JSON contract includes metadata, preserve that metadata in a DTO.

### 14.3. Null lists, empty lists, and ordering

- `data=[]`: 0 groups.
- `data=[[]]`: 1 group with 0 orders.
- `data=[null]`: 1 null group; validate per contract.
- `data=[[],[]]`: 2 empty groups, potentially meaningful by position.
- `data=[[a],[a]]`: duplicate item across two groups; do not auto-dedupe if allowed by domain.
- Ordering of groups/items may matter (priority, chronological batches); `Map`/`Set` are not drop-in replacements.

Never run `Stream.flatMap(List::stream)` on potentially null inner lists before validation; it will throw an NPE. Converting null to empty is valid only if the contract explicitly defines it.

## 15. Maps of Lists and Dynamic Fields: `Map` Is Not a Universal Response DTO

Given payload:

```json
{
  "code": "SUCCESS",
  "data": {
    "north": [
      {"id":"a","amount":10,"currency":"VND"}
    ],
    "south": []
  }
}
```

Target type:

```java
ApiEnvelope<Map<String, List<OrderDto>>> data =
        mapper.readValue(
            json,
            new TypeReference<
                ApiEnvelope<Map<String, List<OrderDto>>>>() {});
```

Yet with JSON:

```json
{
  "code": "SUCCESS",
  "data": {
    "groups": {
      "north": [{"id":"a","amount":10,"currency":"VND"}]
    },
    "totalCount": 1
  }
}
```

`data` is no longer directly a region → list Map; it has `groups` and `totalCount` fields. Define:

```java
public record GroupedMap<T>(
        Map<String, List<T>> groups,
        Integer totalCount) {}

// Target type:
ApiEnvelope<GroupedMap<OrderDto>> result;
```

### 15.1. Why `Map<String,Object>` should stay confined to controlled areas

```java
Map<String, Object> generic = mapper.readValue(
        json, new TypeReference<>() {});
```

This fits JSON inspection, dynamic metadata, or compatibility shims, yet internal values become `Map/List/String/Number` rather than domain DTOs. Errors pile up in manual casts. For APIs with stable schemas, use strongly typed DTOs.

If you genuinely must handle dynamic schemas:

1. Check root/object/array and field types via `JsonNode`.
2. Bound depth, size, and key count.
3. Convert subtrees only using **allowlisted schemas/JavaTypes**.
4. Return field-level errors without logging raw PII.
5. Never enable arbitrary polymorphic class deserialization from remote data.

### 15.2. Map keys are untrusted data for file paths or metrics

Dynamic keys can be oversized, hold special characters, or be user-controlled upstream. Never use them directly as local filenames, SQL identifiers, or metric labels; enforce length/charset/cardinality limits and authorize group ownership.

## 16. Error Contracts Can Differ in Shape from Success Envelopes

A partner may use a success envelope:

```json
{
  "code":"SUCCESS",
  "data":{"items":[{"id":"o-1"}],"hasMore":false}
}
```

while HTTP 422 returns:

```json
{
  "error": {
    "type": "VALIDATION_ERROR",
    "message": "Invalid filter",
    "violations": [
      {"field":"fromDate","reason":"must precede toDate"}
    ]
  }
}
```

Other systems use a unified envelope for both success and error, or RFC 9457 Problem Details on 4xx/5xx responses. **Never assume a single response shape across every status.**

### 16.1. Model success and error separately

```java
import java.util.List;

public record FieldViolation(
        String field, String reason) {}

public record ErrorDetails(
        String type,
        String message,
        List<FieldViolation> violations) {}

public record ErrorEnvelope(ErrorDetails error) {}
```

The HTTP layer branches on status and Content-Type, then decodes a typed error within a size cap. In RestClient/RestTemplate/WebClient error handlers, use the right error type or an `exchange` callback when custom status/body handling is needed; never read a response twice without managing buffering and lifecycle.

### 16.2. Never turn HTTP exceptions into empty generic payloads

```java
// WRONG:
try {
    return fetchPage();
} catch (Exception ex) {
    return new ApiEnvelope<>(
            "SUCCESS", "No data", List.of(), "fallback");
}
```

When upstream times out, fails TLS, returns 503, or sends invalid JSON, that is not "an empty page". Hiding failures stops pagination prematurely and leaves data incomplete while appearing successful.

### 16.3. Classifying typed failures

| Type | Example | Suggested retry policy |
|---|---|---|
| TransportFailure | DNS, TCP reset, read timeout | Conditional retry on safe GET within deadline |
| HttpFailure | HTTP 429/503 | Conditional retry, Retry-After |
| DecodeFailure | Malformed JSON, wrong root shape | Generally do not retry blindly |
| ContractViolation | SUCCESS with null/missing data | Never convert to empty |
| BusinessFailure | code=SESSION_EXPIRED | Refresh for exact user/tenant, bounded |
| AuthorizationFailure | HTTP 401/403 | Never fall back to another user |
| DataSizeExceeded | Oversized body/nesting/records | Protect resources, fail closed |
| PartialProcessing | Persisted some items then failed | Reconciliation/idempotency/checkpointing |

A business code `RATE_LIMITED` inside HTTP 200 needs its own policy; do not downgrade it into a fake HTTP 429 in metrics. Retain both the real HTTP status and the business code.

## 17. Schema Evolution: Adding Fields Does Not Automatically Break Contracts

An API may evolve from:

```json
{"code":"SUCCESS","data":{"items":[],"hasMore":false}}
```

to:

```json
{
  "code":"SUCCESS",
  "apiVersion":"v2",
  "data":{
    "items":[],
    "hasMore":false,
    "nextCursor":null,
    "watermark":"2026-12-11T10:00:00Z"
  }
}
```

If v2 only **adds optional fields**, clients can be forward-compatible; changing `data` from an object to an array or changing numeric `amount` into an object is a **breaking change** for existing mappings.

### 17.1. `@JsonProperty` when wire names differ from Java names

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record SnakeCasePage<T>(
        @JsonProperty("items")
        List<T> items,

        @JsonProperty("has_more")
        Boolean hasMore,

        @JsonProperty("next_cursor")
        String nextCursor) {}
```

When an API sends snake_case, configured annotations or naming strategies map it into Java records. Never rename fields in code without checking the wire JSON keys.

### 17.2. `@JsonAlias` for deliberate transitions

```java
import com.fasterxml.jackson.annotation.JsonAlias;

public record VersionedPage<T>(
        List<T> items,

        @JsonAlias({"has_more", "hasNext"})
        Boolean hasMore,

        @JsonAlias({"next_cursor", "cursorNext"})
        String nextCursor) {}
```

Use aliases only when both names genuinely share **identical semantics**. If upstream changes the meaning of `hasNext`, an annotation cannot bridge the contract difference.

### 17.3. Unknown fields: strict or tolerant?

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record CompatibleEnvelope<T>(
        String code, T data, String requestId) {}
```

Allow skipping new fields on a DTO when appropriate, yet still validate critical fields. Ignoring all unknown fields can mask a typo or silent rename of a crucial field—for instance, `hasMore` becoming `moreItems`, leaving the `Boolean` null for the validator to catch.

When writing strict contract tests, inspect `FAIL_ON_UNKNOWN_PROPERTIES` on the actual ObjectMapper. Jackson's defaults and Spring Boot's auto-configured mapper **do not necessarily behave identically**; never extrapolate from a standalone mapper you instantiated yourself.

### 17.4. Version-aware schemas

When two API versions differ in shape, options include:

- Separate DTOs and HTTP adapters for v1 and v2.
- Explicit API version negotiation headers or paths.
- Adapting both into a **stable domain model**.
- JSON Schema validation at the boundary.
- Avoiding dozens of `Object` fields just to sidestep versioned contracts.

Test backward and forward compatibility against real JSON fixtures and breaking changes. Never use type erasure, raw Maps, or casts to ignore version differences.

### 17.5. Serialization round-trips do not prove upstream compatibility

A unit test calling `mapper.writeValueAsString(dto)` followed by `readValue(..., type)` can pass simply because encode and decode share the same wrong configuration. Maintain **independent contract fixtures** from upstream or mock servers plus negative cases, not just self-serialized round-trips.

## 18. Bounded Generic Helpers: Pass the Type Token from the Boundary

A proper generic helper **receives its type token from the caller** rather than constructing `new TypeReference<ApiEnvelope<T>>(){}` with an unresolved `T`.

### 18.1. Jackson helper with `TypeReference<T>`

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.Objects;

public final class JsonDecoder {
    private final ObjectMapper mapper;

    public JsonDecoder(ObjectMapper mapper) {
        this.mapper = Objects.requireNonNull(mapper);
    }

    public <T> T decode(
            String json, TypeReference<T> type)
            throws IOException {

        Objects.requireNonNull(type);
        return mapper.readValue(json, type);
    }
}
```

The caller passes a **concrete nested type**:

```java
ApiEnvelope<PageData<OrderDto>> result =
        decoder.decode(
                json,
                new TypeReference<
                    ApiEnvelope<PageData<OrderDto>>>() {});
```

### 18.2. Spring helper with `ParameterizedTypeReference<T>`

```java
import java.util.Objects;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.client.RestClient;

public final class GenericRestReader {
    private final RestClient client;

    public GenericRestReader(RestClient client) {
        this.client = client;
    }

    public <T> T get(
            String relativePath,
            ParameterizedTypeReference<T> type) {

        Objects.requireNonNull(type);
        return client.get()
                .uri(relativePath)
                .retrieve()
                .body(type);
    }
}
```

Caller:

```java
ApiEnvelope<PageData<OrderDto>> result =
        reader.get(
                "/v1/orders",
                new ParameterizedTypeReference<
                    ApiEnvelope<PageData<OrderDto>>>() {});
```

**Important:** `relativePath` must accept only allowlisted route paths—never let users pass arbitrary absolute URLs leading to SSRF. The helper solves type retention only; **it does not handle** HTTP errors, content size, business status, authorization, or retries.

### 18.3. Why not turn the helper into arbitrary `Object`?

```java
Object result = reader.get(
        path, new ParameterizedTypeReference<Object>() {});
```

Forcing callers to cast to DTOs defeats type safety. Use concrete `T` or validated dynamic models. When DTOs vary by a trusted discriminator, model sealed/named allowlisted variants rather than opening dynamic class loading from JSON input.

## 19. Deserialization Security: Generic Types Must Not Be Solved with Arbitrary Default Typing

An anti-pattern when encountering Maps instead of DTOs is enabling arbitrary polymorphic deserialization:

```java
// DO NOT enable broad default typing just to fix generic mapping!
// mapper.activateDefaultTyping(...);
```

Jackson setups such as `@JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)` or default typing driven by remote JSON classnames widen the attack surface against untrusted data. Never read a classname from a `payloadType` field and call `Class.forName(...)` to deserialize arbitrary classes.

**Right approach:** pass concrete type tokens like `ApiEnvelope<PageData<OrderDto>>` or use an allowlisted DTO registry per endpoint/API version; if polymorphism is required, use discriminators and bounded security-reviewed subtypes.

### 19.1. Parser and body limits

An envelope can hold arrays nested hundreds of thousands of levels deep or gigantic strings:

```json
{
  "code": "SUCCESS",
  "data": [[[[[[{"id":"o-1"}]]]]]]
}
```

Small inputs are valid JSON, yet extreme depth or massive lists can exhaust CPU, heap, or stack. Enforce:

- Maximum actual HTTP body bytes (not just Content-Length).
- Maximum decoded bytes when compressed.
- Maximum JSON nesting depth, string length, and number length where supported.
- Maximum list element count and map key count.
- Maximum pages, total items, and overall deadline.
- Maximum error body preview size; never log full raw JSON.
- Bounded concurrent HTTP calls, connection pool leases, and retry attempts.

With Jackson 2.17 in many Spring Boot 3.3 setups, you can use Jackson core's `StreamReadConstraints`; verify your exact project version:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory jsonFactory = JsonFactory.builder()
        .streamReadConstraints(
                StreamReadConstraints.builder()
                        .maxNestingDepth(100)
                        .maxStringLength(1_000_000)
                        .build())
        .build();

ObjectMapper boundedMapper = new ObjectMapper(jsonFactory);
```

This configures **parser limits** only; it does not bound network bytes or total `List` elements on its own. A freshly constructed `ObjectMapper` also lacks Spring Boot's auto-registered modules and naming strategies; in production, configure the managed mapper properly rather than creating one per request.

### 19.2. Nested data may contain secrets or PII

Never log an entire `ApiEnvelope<List<OrderDto>>`, as DTOs often hold emails, addresses, payment values, or access tokens in metadata. Log status, logical operation, validated `requestId`, schema version, item/group counts, and error category. Never log raw `Authorization`, `Cookie`, cursors, or response bodies.

### 19.3. Input contracts are not authorization

An envelope with `code=SUCCESS` and properly decoded data can still carry another tenant's items if upstream, caching, or auth misbehaved. Verify the expected tenant, account, or resource owner at the domain layer when business rules demand it; type safety does not replace access control.

## 20. Timeouts, Retries, Caching, and Identity When Reading Generic Envelopes

Type tokens solve decoding, yet a reliable HTTP integration client must also uphold **cross-call contracts**.

### 20.1. Per-call vs. operation deadlines

One page of `ApiEnvelope<PageData<OrderDto>>` may fetch in 1 second, while a 500-page job needs its own deadline. Distinguish:

| Limit | What it protects | Replaceable by a type token? |
|---|---|---|
| Connect timeout | Waiting for TCP connection | No |
| Pool acquire timeout | Waiting for a pool lease | No |
| Response/read timeout | Waiting for network response/chunks | No |
| Retry backoff budget | Retry count and wait duration | No |
| Overall pagination deadline | Entire fetch/decode/aggregate/persist cycle | No |
| JSON body bytes/depth | Decoder memory/CPU | No |
| Max pages/items | Total work | No |

A huge nested JSON response may not finish decoding when response headers arrive. Never record an operation as completed based solely on time-to-headers.

### 20.2. Retries do not cure type mismatches

If Jackson reports a root array while the client expects `ApiEnvelope<PageData<OrderDto>>`, 10 retries will almost certainly fail if the server contract changed. Likewise, `code=INVALID_FILTER` or `data=null` from a missing parameter requires fixing the request or schema.

Retries can be valid for transient 429/503, connection resets, or temporary upstream failures on safe operations within deadline, provided:

- You always retry **with the exact same cursor, filter, and snapshot** if the previous page did not validate/commit.
- You never convert failures into `code=SUCCESS` with `data=List.of()`.
- You apply backoff/jitter, `Retry-After`, `maxAttempts`, and an overall retry budget.
- You never reuse another user's session cookie or token.
- For POST operations with side effects, verify idempotency/reconciliation rather than retrying blindly.
- You close/consume old responses before retrying so connection pool leases do not leak.

### 20.3. Generic envelopes and HTTP caching

An endpoint `GET /v1/orders` may return:

```json
{
  "code":"SUCCESS",
  "data":{"items":[{"id":"o-1"}],"hasMore":false},
  "requestId":"req-a"
}
```

Two users call the same URI and receive different data. If a Spring Cache or Redis key uses only the path or page number, accurate generic decoding can still return **someone else's data**. Cache keys for personalized responses must include identity/tenant, authorization scope, query filters, snapshot/cursor, and API version—or **disable caching** for sensitive data.

HTTP `Cache-Control: private/no-store` governs HTTP caching semantics; custom application caches do not automatically honor all of those directives. Never cache raw session tokens or full envelopes containing secrets.

### 20.4. Connection pooling does not mean shared cookies/sessions

JDK HttpClient, Apache HC5, and Reactor Netty reuse transports and pools, yet outbound credentials belong strictly on each request. A singleton client with a global `CookieManager` storing multiple users' cookies risks cross-user leakage. Generic DTOs do not verify upstream identity; sensitive use cases must validate the expected owner/tenant or isolate identity scopes.

### 20.5. Do not buffer full error bodies just to classify them

An API might return HTTP 502 with a multi-megabyte HTML page instead of a JSON envelope. Error handlers must not read the entire body into a `String` or logs. Separate status, Content-Type, and a bounded safe preview, then throw a typed failure. With WebClient, codec memory limits do not cover every byte path across all branches; with RestClient/JDK, select bounded handlers deliberately.

## 21. Contract Tests Must Decouple JSON Fixtures from Java DTOs

A test doing only:

```java
String json = mapper.writeValueAsString(
        new ApiEnvelope<>(
                "SUCCESS", "OK",
                new PageData<>(
                        List.of(new OrderDto(
                                "o-1",
                                new BigDecimal("100.00"),
                                "VND")),
                        false, null, 1),
                "test"));

ApiEnvelope<PageData<OrderDto>> parsed =
        mapper.readValue(json, ORDER_PAGE_TYPE);
```

can pass because encode and decode share **one** configuration, even if upstream actually sends `payload` instead of `data`, snake_case, or a different nested array.

**Independent contract fixtures** should come from OpenAPI/schemas, mock servers, or approved sample responses; test both valid shapes and malformed shapes.

### 21.1. Core fixture suite

**F1 — Valid envelope + page:**

```json
{
  "code":"SUCCESS",
  "message":"OK",
  "requestId":"req-1",
  "data":{
    "items":[
      {"id":"o-1","amount":125000.50,"currency":"VND"},
      {"id":"o-2","amount":87000,"currency":"VND"}
    ],
    "hasMore":false,
    "nextCursor":null,
    "totalPages":1
  }
}
```

**F2 — Empty success page:**

```json
{
  "code":"SUCCESS",
  "message":"OK",
  "requestId":"req-empty",
  "data":{
    "items":[],
    "hasMore":false,
    "nextCursor":null,
    "totalPages":0
  }
}
```

**F3 — Empty page with more pages remaining:**

```json
{
  "code":"SUCCESS",
  "message":"OK",
  "requestId":"req-mid",
  "data":{
    "items":[],
    "hasMore":true,
    "nextCursor":"cursor-X",
    "totalPages":null
  }
}
```

**F4 — API success with null data:**

```json
{"code":"SUCCESS","message":"OK","data":null}
```

**F5 — Business error inside HTTP 200:**

```json
{"code":"TOKEN_EXPIRED","message":"Please login again","data":null}
```

**F6 — Data is a genuine nested list:**

```json
{
  "code":"SUCCESS",
  "data":[
    [{"id":"o-1","amount":100,"currency":"VND"}],
    [],
    [{"id":"o-2","amount":200,"currency":"VND"}]
  ]
}
```

**F7 — JSON root array when client expects an object:**

```json
[{"id":"o-1","amount":100,"currency":"VND"}]
```

**F8 — Wrong item shape:**

```json
{
  "code":"SUCCESS",
  "data":{
    "items":[["o-1","o-2"]],
    "hasMore":false,
    "nextCursor":null
  }
}
```

Also test missing fields, explicit null, unknown fields, empty objects, numeric overflow, invalid decimals, excessive depth, giant strings, 204, malformed HTML/JSON, and permission/tenant mismatches.

## 22. JUnit 5: Verifying Generic Type Retention and Null/Empty Cases

The following tests use `ObjectMapper` and the `ApiEnvelope<T>`, `PageData<T>`, and `OrderDto` records declared earlier; they assume `ContractViolation` and `UpstreamBusinessFailure` are application-defined runtime exceptions.

### 22.1. Nested `PageData<OrderDto>` preserves runtime element types

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;

class EnvelopeContractTest {
    private final ObjectMapper mapper = new ObjectMapper();

    private static final TypeReference<
            ApiEnvelope<PageData<OrderDto>>> PAGE_TYPE =
            new TypeReference<>() {};

    @Test
    void decodesTypedPageItems() throws Exception {
        String json = """
            {
              "code":"SUCCESS",
              "data":{
                "items":[
                  {"id":"o-1","amount":125000.50,"currency":"VND"}
                ],
                "hasMore":false,
                "nextCursor":null,
                "totalPages":1
              }
            }
            """;

        ApiEnvelope<PageData<OrderDto>> result =
                mapper.readValue(json, PAGE_TYPE);

        PageData<OrderDto> page =
                EnvelopeValidator.requirePage(result);

        assertEquals(1, page.items().size());
        assertInstanceOf(OrderDto.class, page.items().get(0));
        assertEquals("o-1", page.items().get(0).id());
        assertEquals(
                new BigDecimal("125000.50"),
                page.items().get(0).amount());
    }

    @Test
    void emptyPageIsDistinctFromMissingPage() throws Exception {
        String empty = """
            {
              "code":"SUCCESS",
              "data":{"items":[],"hasMore":false}
            }
            """;

        PageData<OrderDto> page =
                EnvelopeValidator.requirePage(
                        mapper.readValue(empty, PAGE_TYPE));

        assertTrue(page.items().isEmpty());

        String missing = """
            {
              "code":"SUCCESS",
              "data":null
            }
            """;

        assertThrows(
                ContractViolation.class,
                () -> EnvelopeValidator.requirePage(
                        mapper.readValue(missing, PAGE_TYPE)));
    }

    @Test
    void emptyNonterminalPageKeepsNextCursor() throws Exception {
        String json = """
            {
              "code":"SUCCESS",
              "data":{
                "items":[],
                "hasMore":true,
                "nextCursor":"cursor-X"
              }
            }
            """;

        PageData<OrderDto> page =
                EnvelopeValidator.requirePage(
                        mapper.readValue(json, PAGE_TYPE));

        assertTrue(page.items().isEmpty());
        assertTrue(page.hasMore());
        assertEquals("cursor-X", page.nextCursor());
    }

    @Test
    void successCodeIsRequired() throws Exception {
        String json = """
            {"code":"SESSION_EXPIRED","data":null}
            """;

        assertThrows(
                UpstreamBusinessFailure.class,
                () -> EnvelopeValidator.requirePage(
                        mapper.readValue(json, PAGE_TYPE)));
    }
}
```

These tests use Java 21 text blocks (supported since earlier Java versions) and no JS/TypeScript type syntax. In real projects, import the exact DTO and exception packages.

### 22.2. Proving raw types lose generic arguments

```java
@Test
void rawEnvelopeCreatesMapInsteadOfPage() throws Exception {
    String json = """
        {
          "code":"SUCCESS",
          "data":{
            "items":[{"id":"o-1","amount":1,"currency":"VND"}],
            "hasMore":false
          }
        }
        """;

    ApiEnvelope<?> raw =
            mapper.readValue(json, ApiEnvelope.class);

    assertInstanceOf(
            java.util.LinkedHashMap.class, raw.data());

    ApiEnvelope<PageData<OrderDto>> typed =
            mapper.readValue(json, PAGE_TYPE);

    assertInstanceOf(
            PageData.class, typed.data());
    assertInstanceOf(
            OrderDto.class, typed.data().items().get(0));
}
```

This test can live in the same test class above. The goal is demonstrating that **raw casts cannot fix lost runtime types**.

### 22.3. Nested List: group counts and empty groups must be preserved

```java
@Test
void decodesNestedListsWithoutFlattening() throws Exception {
    String json = """
        {
          "code":"SUCCESS",
          "data":[
            [{"id":"a","amount":10,"currency":"VND"}],
            [],
            [{"id":"b","amount":20,"currency":"VND"}]
          ]
        }
        """;

    TypeReference<ApiEnvelope<List<List<OrderDto>>>> type =
            new TypeReference<>() {};

    ApiEnvelope<List<List<OrderDto>>> value =
            mapper.readValue(json, type);

    assertEquals(3, value.data().size());
    assertTrue(value.data().get(1).isEmpty());
    assertInstanceOf(
            OrderDto.class, value.data().get(0).get(0));
}
```

If you flatten before asserting, the test cannot detect dropped empty groups. Assert the original structure before business logic chooses to flatten.

### 22.4. Wrong shape must raise a mapping error, not a fake empty list

```java
import com.fasterxml.jackson.core.JsonProcessingException;

@Test
void rejectsArrayWhenEnvelopeExpected() {
    String json = """
        [{"id":"o-1","amount":1,"currency":"VND"}]
        """;

    assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue(json, PAGE_TYPE));
}
```

If an implementation catches mapping errors and returns `List.of()`, this test fails and catches the risk of silent data loss.

### 22.5. Verifying JSON field presence

```java
@Test
void missingFieldDiffersFromNullField() throws Exception {
    JsonNode missing = mapper.readTree(
            "{\"code\":\"SUCCESS\"}");
    JsonNode explicitNull = mapper.readTree(
            "{\"code\":\"SUCCESS\",\"data\":null}");

    assertNull(missing.get("data"));
    assertNotNull(explicitNull.get("data"));
    assertTrue(explicitNull.get("data").isNull());
}
```

This demonstrates Jackson tree APIs; add `import com.fasterxml.jackson.databind.JsonNode`. DTOs with nullable properties may not retain presence information, so test field-level presence validation when the contract demands it.

## 23. Testing Spring Generic Decoding Right at the HTTP Boundary

Unit testing `ObjectMapper` alone is valuable but insufficient: verify that **RestClient/WebClient converters/codecs actually receive the right type token** and handle HTTP statuses/errors properly.

### 23.1. RestClient `MockRestServiceServer` or HTTP mock server

With Spring Test, you can bind `MockRestServiceServer` to `RestClient.Builder` depending on version; test objectives:

1. Mock `200 application/json` containing a nested envelope fixture.
2. Call `restClient.get().retrieve().body(PAGE_TYPE)`.
3. Assert `data.items.get(0) instanceof OrderDto`, not a Map.
4. For 422 error, assert typed HTTP exception/error handler.
5. For empty response, assert null/contract violation.
6. For wrong root shape, assert decode failure.
7. For oversized response, assert size/codec exception.

Spring Framework 6.1 example:

```java
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

@Test
void restClientPreservesEnvelopeGenericArguments() {
    RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://orders.partner.example");

    MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

    server.expect(requestTo(
            "https://orders.partner.example/v1/orders"))
            .andRespond(withSuccess(
                    """
                    {
                      "code":"SUCCESS",
                      "data":{
                        "items":[
                          {"id":"o-1","amount":1,"currency":"VND"}
                        ],
                        "hasMore":false
                      }
                    }
                    """,
                    MediaType.APPLICATION_JSON));

    RestClient client = builder.build();

    ParameterizedTypeReference<
            ApiEnvelope<PageData<OrderDto>>> type =
            new ParameterizedTypeReference<>() {};

    ApiEnvelope<PageData<OrderDto>> result =
            client.get()
                    .uri("/v1/orders")
                    .retrieve()
                    .body(type);

    assertInstanceOf(
            OrderDto.class,
            result.data().items().get(0));

    server.verify();
}
```

Also import JUnit's `assertInstanceOf`. `MockRestServiceServer.bindTo(RestClient.Builder)` requires the matching `spring-test` 6.1.x module. The test verifies Spring client semantics without external networking; real integration tests are still needed for TLS, proxies, pooling, and timeouts.

### 23.2. `WebClient` has its own reactive decoders and limits

A reactive integration test with a fake exchange function or mock HTTP server should assert:

```java
StepVerifier.create(
        webClient.get()
                .uri("/v1/orders")
                .retrieve()
                .bodyToMono(PAGE_TYPE)
                .map(EnvelopeValidator::requirePage))
        .assertNext(page -> {
            assertEquals(1, page.items().size());
            assertInstanceOf(
                    OrderDto.class, page.items().get(0));
        })
        .verifyComplete();
```

Here `PAGE_TYPE` is Spring's `ParameterizedTypeReference<ApiEnvelope<PageData<OrderDto>>>`, distinct from Jackson's `TypeReference`. Do not mix the two types across APIs. Also test `Mono.error` and cancellation, not only `verifyComplete()`.

### 23.3. Testing converter mismatches on wrong `Content-Type`

The same JSON body paired with `Content-Type: text/html` may prevent Spring from choosing the expected JSON message converter/decoder. Explicitly test:

- 200 + `application/json` → decodes envelope.
- 200 + `application/problem+json` → follows error/problem contract or permitted media type.
- 200 + `text/html` containing a login page → fails contract, never treated as success.
- 200 + empty bytes → missing body per contract.
- 204 No Content → skips decoding if permitted by endpoint.
- 422 + JSON error object → decodes separate error DTO or typed exception.
- 503 + HTML gateway page → HTTP failure, never parses success envelope.

Never disable Content-Type validation by forcing the mapper to parse every String unless a third-party protocol truly mandates it and strict allowlists/size caps are in place.

## 24. Fault-Injection Matrix for Generic Responses, Envelopes, and Nested Lists

| Scenario | Response/behavior | Expected result |
|---|---|---|
| Valid root array | `[OrderDto,OrderDto]` | `List<OrderDto>` |
| Valid root envelope | `{code,data:[...]}` | `ApiEnvelope<List<OrderDto>>` |
| Envelope + page | `data:{items:[...]}` | `ApiEnvelope<PageData<OrderDto>>` |
| Nested groups | `data:[[...],[]]` | Preserves group count and empty group |
| Map of lists | `data:{"north":[...]}` | Map values contain `OrderDto` |
| Wrong root | Array instead of envelope object | Decode error |
| Wrong element | `items:[[...]]` instead of object | Mapping/contract failure |
| Raw `ApiEnvelope.class` | `data` becomes Map | Test catches missing type token |
| `TypeReference` in generic method | `T` not concrete | Helper does not return fake typed objects |
| Missing `data` | No `data` field | Contract error if required |
| Null `data` | `data:null` | Distinct from `data:[]` |
| Empty array `data` | `data:[]` | Success-empty if allowed by contract |
| Empty object `data` | `data:{}` | Valid only when payload expects an object |
| List containing null | `data:[null]` | Enforce nullability |
| Nested empty list | `data:[[]]` | 1 group, 0 items |
| Decimal money | `125000.50` | `BigDecimal` without losing decimals |
| Numeric overflow | Oversized item ID/amount | Reject or use suitable type |
| Missing `Boolean hasMore` | Field absent | Never default to false/EOF |
| Empty page + `hasMore=true` | Valid next cursor | Continue pagination |
| Business error in HTTP 200 | `code TOKEN_EXPIRED` | Business failure, not SUCCESS |
| HTTP 422 + error shape | No success data | Error DTO/typed failure |
| HTTP 503 + HTML | Gateway failure | Never convert to empty JSON list |
| HTTP 204 | No body | Follow endpoint contract |
| Unknown optional field | Adds `watermark` | Tolerant mode passes if permitted |
| Renamed critical field | `hasMore`→`has_more` | Alias/naming strategy or contract failure |
| Giant error body | >2 MiB | Bounded error capture |
| Giant success body | 100 MB JSON | Per-page byte/codec limit |
| Deeply nested arrays | Many levels | Max nesting depth enforced |
| Invalid/truncated JSON | Connection reset mid-body | Decode/transport failure |
| Wrong Content-Type | HTML login page | Do not decode success envelope |
| Timeout mid-pagination | Page N fails to arrive | Do not commit complete |
| Retry 429/503 | Subsequent 200 with same cursor | Do not skip page |
| Auth changed mid-pagination | Alice→Bob cookies | Prevent identity/cache leakage |
| URI-only caching | Two tenants on same endpoint | Never return cross-user envelope |
| Cancel reactive decode | Downstream disposes | Release response/buffers |
| Multiple parallel requests | 100 concurrent | Client thread-safe, no shared mutable type state |
| API v1/v2 schema split | Envelope fields differ | Version-aware decoders and tests |

**An HTTP 200 plus asserting a non-empty List is insufficient.** Tests must verify element runtime classes, nesting levels, metadata, authorization scopes, error handling, and resource budgets.

## 25. Comprehensive Case Study: `OrderService` Calling Orders, Pricing, and Inventory

A Java 21/Spring Boot 3.3 integration app calls three downstream HTTP APIs whose envelopes look similar yet carry distinct payload shapes:

| Upstream | JSON contract | Java target |
|---|---|---|
| Orders | `{code,data:{items:[Order],hasMore,nextCursor}}` | `ApiEnvelope<PageData<OrderDto>>` |
| Pricing | `{code,data:{region:[Price],...}}` | `ApiEnvelope<Map<String,List<PriceDto>>>` |
| Inventory | `{code,data:{groups:[{warehouseId,orders:[Order]}]}}` | `ApiEnvelope<GroupedOrders<OrderDto>>` |

Suppose Orders returns:

```json
{
  "code":"SUCCESS",
  "message":"OK",
  "requestId":"order-req-17",
  "data":{
    "items":[
      {"id":"o-100","amount":149900.25,"currency":"VND"}
    ],
    "hasMore":true,
    "nextCursor":"cursor-2",
    "totalPages":null
  }
}
```

Pricing returns:

```json
{
  "code":"SUCCESS",
  "requestId":"pricing-req-9",
  "data":{
    "north":[
      {"sku":"SKU-1","unitPrice":19900.50,"currency":"VND"}
    ],
    "south":[]
  }
}
```

Inventory returns:

```json
{
  "code":"SUCCESS",
  "requestId":"stock-req-3",
  "data":{
    "groups":[
      {
        "warehouseId":"W1",
        "orders":[
          {"id":"o-100","amount":149900.25,"currency":"VND"}
        ]
      },
      {"warehouseId":"W2","orders":[]}
    ]
  }
}
```

### 25.1. DTO types per API

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

public record PriceDto(
        String sku,
        BigDecimal unitPrice,
        String currency) {}

public record OrderDto(
        String id,
        BigDecimal amount,
        String currency) {}

public record WarehouseOrders<T>(
        String warehouseId,
        List<T> orders) {}

public record GroupedOrders<T>(
        List<WarehouseOrders<T>> groups) {}

public record ApiEnvelope<T>(
        String code,
        String message,
        T data,
        String requestId) {}

public record PageData<T>(
        List<T> items,
        Boolean hasMore,
        String nextCursor,
        Integer totalPages) {}
```

Declarations in this block repeat the lesson's models as a standalone example; in a real project, **never create duplicate classes with the same name**—place shared DTOs in an appropriate shared package.

### 25.2. Defining fixed type tokens

```java
import org.springframework.core.ParameterizedTypeReference;

public final class PartnerTypes {
    private PartnerTypes() {}

    public static final ParameterizedTypeReference<
            ApiEnvelope<PageData<OrderDto>>> ORDERS =
            new ParameterizedTypeReference<>() {};

    public static final ParameterizedTypeReference<
            ApiEnvelope<Map<String, List<PriceDto>>>> PRICES =
            new ParameterizedTypeReference<>() {};

    public static final ParameterizedTypeReference<
            ApiEnvelope<GroupedOrders<OrderDto>>> INVENTORY =
            new ParameterizedTypeReference<>() {};
}
```

Immutable type tokens can be safely reused per endpoint. Never create **one raw universal envelope** and cast its result to 3 different types.

### 25.3. Gateway preserving HTTP and business failures

```java
public final class PartnerGateways {
    private final RestClient ordersClient;
    private final RestClient pricingClient;
    private final RestClient inventoryClient;

    public PartnerGateways(
            RestClient ordersClient,
            RestClient pricingClient,
            RestClient inventoryClient) {
        this.ordersClient = ordersClient;
        this.pricingClient = pricingClient;
        this.inventoryClient = inventoryClient;
    }

    public PageData<OrderDto> orders() {
        ApiEnvelope<PageData<OrderDto>> response =
                ordersClient.get()
                        .uri("/v1/orders?limit=100")
                        .retrieve()
                        .body(PartnerTypes.ORDERS);

        return EnvelopeValidator.requirePage(response);
    }

    public Map<String, List<PriceDto>> prices() {
        ApiEnvelope<Map<String, List<PriceDto>>> response =
                pricingClient.get()
                        .uri("/v1/prices")
                        .retrieve()
                        .body(PartnerTypes.PRICES);

        if (response == null
                || !"SUCCESS".equals(response.code())
                || response.data() == null) {
            throw new ContractViolation(
                    "Pricing envelope failed");
        }
        return response.data();
    }

    public GroupedOrders<OrderDto> inventory() {
        ApiEnvelope<GroupedOrders<OrderDto>> response =
                inventoryClient.get()
                        .uri("/v1/warehouse/orders")
                        .retrieve()
                        .body(PartnerTypes.INVENTORY);

        if (response == null
                || !"SUCCESS".equals(response.code())
                || response.data() == null
                || response.data().groups() == null) {
            throw new ContractViolation(
                    "Inventory envelope failed");
        }
        return response.data();
    }
}
```

This is a condensed example showing type-token selection; production must **distinguish `BusinessFailure` from `ContractViolation`** rather than collapsing them into one exception as `prices()` and `inventory()` do above, plus add element validation, scope/tenant checks, status errors, memory budgets, timeouts, and appropriate retries.

### 25.4. End-to-end processing flow

```mermaid
flowchart TB
    O["OrderService request, authenticated tenant"] --> V["Verify tenant + operation scope"]
    V --> G["PartnerGateways"]
    G --> GO["Orders REST client"]
    G --> GP["Pricing REST client"]
    G --> GI["Inventory REST client"]
    GO --> DO["Decode ApiEnvelope<PageData<OrderDto>>"]
    GP --> DP["Decode ApiEnvelope<Map<String,List<PriceDto>>>"]
    GI --> DI["Decode ApiEnvelope<GroupedOrders<OrderDto>>"]
    DO --> C["Validate HTTP status + business code + schema"]
    DP --> C
    DI --> C
    C --> B["Translate to internal domain models"]
    B --> S["Bounded aggregation or sink/checkpoint"]
    G -.-> R["Timeouts, retry, TLS, pools, auth, limits"]
    C -.-> M["Metrics: status, code, element counts, schema version"]
```

### 25.5. Specific failures that can occur

**Scenario A — Orders returns `data=[]` instead of a page object:** Jackson was given `ApiEnvelope<PageData<OrderDto>>`, so it must report a decode mismatch. Never coerce it into `List.of()` and return an empty report.

**Scenario B — Pricing map gains a `meta` field:** If upstream changes `data` from a region → list map to `{regions:{...},version:2}`, `Map<String,List<PriceDto>>` no longer fits; create a new versioned DTO instead of casting `Object`.

**Scenario C — Inventory includes warehouse W2 with `orders=[]`:** This is a valid warehouse with 0 orders. Flattening lists drops W2; flatten only if the business does not need empty groups preserved.

**Scenario D — Orders returns `code=SESSION_EXPIRED` in HTTP 200:** Halt the business flow and refresh the exact user/tenant session if allowed. Never treat null `data` as an empty page, and never retry infinitely.

**Scenario E — Orders 503 on page 5:** Keep page 5's cursor with bounded backoff/retry. Never advance the checkpoint or mark export complete while failing.

**Scenario F — Pricing response served from another tenant's cache:** The generic type is right, yet the data belongs to the wrong principal/tenant. Fix cache keys and authorization; decoding cleanly is never enough.

**Scenario G — Huge envelope:** Even in a single HTTP response, nested Lists can consume vast heap; enforce max encoded/decoded bytes, max elements, and concurrency. For large datasets, use pagination or a matching streaming contract.

### 25.6. Translating wire DTOs to domain models

Do not let the domain layer depend directly on every partner generic type. The gateway should:

1. Verify HTTP status and media type.
2. Decode with concrete type tokens.
3. Validate business code, schema invariants, and identity scope.
4. Translate DTOs to domain results with explicit error or completeness flags.
5. Enforce resource limits and mark partial if pages remain.
6. Never leak raw response objects or exceptions through public APIs.
7. Track schema versions and correlation IDs without secrets.

When upstream renames an envelope field, only the adapter/schema mapping changes; business rules remain untouched.

## 26. Review Checklist for Generic Responses and Nested Collections

- [ ] Verified whether the real JSON root is an object or an array.
- [ ] Accurately modeled every envelope, page, List, Map, and DTO layer.
- [ ] Did not confuse `ApiEnvelope<List<T>>` with `List<ApiEnvelope<T>>`.
- [ ] Did not confuse `PageData<T>` with `PageData<List<T>>`.
- [ ] Nested `List<List<T>>` matches exact array nesting depth.
- [ ] When each group carries metadata, used a typed group DTO rather than list indices.
- [ ] Used Jackson `TypeReference<T>` with concrete generic arguments.
- [ ] For dynamically chosen types, used `JavaType`/`TypeFactory` appropriately.
- [ ] Never constructed `TypeReference<ApiEnvelope<T>>` inside a generic helper with unresolved `T`.
- [ ] Never relied on `ApiEnvelope.class`/`List.class` plus unchecked casts.
- [ ] Spring RestClient uses `body(ParameterizedTypeReference)` or `toEntity(...)`.
- [ ] Spring WebClient uses `bodyToMono`/`Flux` matching the JSON root shape.
- [ ] Never used `bodyToFlux(T.class)` expecting it to unwrap an envelope's `data` field.
- [ ] Never called unbounded `collectList()` and labeled it streaming.
- [ ] Verified HTTP status, Content-Type, and business envelope code independently.
- [ ] HTTP 4xx/5xx responses have matching error DTOs/handlers rather than forcing success DTOs.
- [ ] HTTP 200 with a business error is never recorded as success.
- [ ] Distinguished missing fields, JSON null, empty arrays, empty objects, and absent HTTP bodies.
- [ ] Used nullable wrappers for required metadata to detect missing fields.
- [ ] When distinguishing null from missing is needed, checked `JsonNode`/schema/presence.
- [ ] Validated `hasMore/nextCursor` or page metadata per contract.
- [ ] Money, IDs, and dates use types with proper precision and range.
- [ ] Tested JSON field naming, naming strategies, and `@JsonProperty`.
- [ ] Configured strict or tolerant unknown-field handling deliberately.
- [ ] Never enabled arbitrary polymorphic default typing for untrusted JSON.
- [ ] Never resolved arbitrary classnames/subtypes from remote payloads.
- [ ] Bounded network bytes, JSON depth, item counts, groups, and memory.
- [ ] Enforced timeouts, retries, deadlines, and pool concurrency limits.
- [ ] Verified identity/tenant/session and ensured cache keys prevent cross-user leaks.
- [ ] Logs/traces exclude raw bodies, Cookies, Authorization headers, and PII.
- [ ] Maintained independent contract fixtures rather than only self-round-trip tests.
- [ ] Unit tests assert actual element runtime types are DTOs, not `LinkedHashMap`.
- [ ] Tested nested groups preserve empty groups and ordering.
- [ ] Tested malformed, wrong-shape, null, missing, business-error, and HTTP-error cases.
- [ ] Tested RestClient/WebClient converters select the right type token.
- [ ] Tested network resets, 429/503, timeouts, and giant JSON.
- [ ] Provided version-aware adapters or explicit failure when schemas change.

## 27. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `ApiEnvelope.class` for generic payloads | `data` becomes raw Map/List | `TypeReference`/`ParameterizedTypeReference` |
| Using `List.class` for orders | Elements become Maps | `List<OrderDto>` type token |
| Casting `ApiEnvelope<?>` to `ApiEnvelope<PageData<T>>` | Late runtime `ClassCastException` | Decode with the right type upfront |
| Creating type token with unresolved `T` | Still loses generic argument | Caller passes concrete type |
| Using `List<T>` for JSON object envelope | Root mismatch | Model `ApiEnvelope<List<T>>` |
| Using `PageData<List<T>>` for `items=[objects]` | Wrong nested List depth | `PageData<T>` |
| Using `List<T>` for JSON `[[...]]` | Nested type mismatch | `List<List<T>>` |
| Flattening nested groups before validation | Drops groups and empty groups | Validate structure before transforming |
| Using `Map<String,Object>` everywhere | Unchecked casts everywhere | Typed DTOs/schemas |
| Creating and configuring `ObjectMapper` per request | Drops modules/config, adds overhead | Reuse configured mapper |
| Treating HTTP 200 business errors as success | Null data/NPE, wrong business flow | Validate `envelope.code` |
| Forcing 422 error bodies into success DTO | Mapping failure hides HTTP error | Typed error branch |
| Treating missing `Boolean` as false | Pagination stops early | `Boolean` + validation |
| Turning null `data` into empty list silently | Erases contract distinction | Nullability/presence policy |
| Ignoring `Content-Type` | HTML login page parsed as JSON | Media-type contract checks |
| Converting JSON amounts to `double` | Monetary precision loss | `BigDecimal` |
| Raising `maxInMemorySize` without bounds | Heap/direct-memory exhaustion | Bounded pages/bytes/streaming |
| Checking `Content-Length` only after download | Too late | Cap actual read bytes |
| Enabling broad Jackson default typing | Widens deserialization attack surface | Concrete type tokens/allowlists |
| Using raw cursors as metric labels | Leaks tokens/explodes cardinality | Redact/safe fingerprint |
| Retrying every mapping failure | Request storms without fixing schema | Typed failures |
| Retrying page then advancing cursor wrongly | Missing or duplicate records | Commit before checkpointing |
| Caching responses by URI alone | Cross-user/tenant data leaks | Key cache by identity or disable cache |
| Testing encode→decode with the same mapper | Hides real shape mismatches | Independent JSON fixtures |
| Asserting only `response.status==200` | Misses wrong element runtime classes | Assert schema/DTOs/metadata |
| Not testing empty groups | Loses nested group semantics | Assert original group count |
| Ignoring 204/no body | `NullPointerException` | Endpoint-specific contract |
| Turning HTTP wrappers into domain models | Couples domain to upstream schema | Adapt to domain models |

## 28. Self-Check Questions

1. How do generic responses and envelopes differ?
2. Why does HTTP 200 not prove business code `SUCCESS`?
3. Why does `ApiEnvelope.class` fail to preserve `PageData<OrderDto>` at runtime?
4. Where does `LinkedHashMap cannot be cast to OrderDto` usually come from?
5. Why can unchecked casts not recover lost generic types?
6. What root JSON shape does `TypeReference<ApiEnvelope<List<OrderDto>>>` require?
7. How does `List<ApiEnvelope<OrderDto>>` differ from `ApiEnvelope<List<OrderDto>>`?
8. At which array level do `PageData<OrderDto>` and `PageData<List<OrderDto>>` differ?
9. How does `List<List<OrderDto>>` represent a two-dimensional JSON array?
10. With `data=[[]]`, how many groups exist?
11. What information can flattening a nested list lose?
12. When groups carry `warehouseId`, should you use `List<List<T>>` or a typed group DTO?
13. How does `Map<String,List<OrderDto>>` differ from `GroupedMap<OrderDto>`?
14. How do Jackson `TypeReference`, `JavaType`, and Spring `ParameterizedTypeReference` differ?
15. When should you use `TypeFactory.constructParametricType`?
16. Why can `new TypeReference<ApiEnvelope<T>>(){}` inside a generic method be insufficient?
17. Does JDK `HttpClient` decode JSON into generic DTOs automatically?
18. What are the pros and cons of `BodyHandlers.ofString()` when responses can be very large?
19. How do RestClient `body(Class<T>)` and `body(ParameterizedTypeReference<T>)` differ?
20. What additional data does RestClient `toEntity(ParameterizedTypeReference<T>)` return?
21. Which layers of meaning exist inside `ResponseEntity<ApiEnvelope<T>>`?
22. How does Spring HTTP Interface preserve nested generic types through method signatures?
23. When WebClient receives a top-level JSON array, when should you use `bodyToFlux(T.class)`?
24. Why can `bodyToFlux(OrderDto.class)` not automatically unwrap the `data` field of an envelope object?
25. How much data can `bodyToMono(ApiEnvelope<List<T>>)` buffer?
26. How does `Mono.empty()` differ from an envelope with `data=[]`?
27. How does JSON `data=null` differ from a missing `data` field?
28. How do you use `JsonNode` to distinguish explicit null from missing?
29. Why do many wire contracts need `Boolean hasMore` instead of primitive `boolean`?
30. If `hasMore=true` and `nextCursor` is missing, should that be treated as EOF?
31. May a JSON object `{}` substitute for an array `[]`?
32. When JSON amounts include fractional digits, should you use `BigDecimal` or `double`?
33. When an API renames `has_more` to `hasMore`, what mapping options exist?
34. Why can `@JsonIgnoreProperties(ignoreUnknown=true)` both help and hide bugs?
35. Why is enabling arbitrary Jackson default typing not a valid fix for generic mapping?
36. How should an HTTP 422 response with a different error DTO than the success envelope be decoded?
37. Should generic decode errors be retried infinitely?
38. Do body size limits and `maxInMemorySize` replace `maxItems`/`maxPages`?
39. Why can a URI-only cache key leak data even when the decoder is accurately typed?
40. How does an independent contract test differ from round-tripping a DTO through the same `ObjectMapper`?
41. What bug does JUnit asserting `instanceof OrderDto` catch?
42. Why must nested-group tests assert that empty groups remain present?
43. Which metrics help detect schema regressions?
44. Should an SSE/NDJSON endpoint be forced into `Mono<ApiEnvelope<List<T>>>`?
45. In the Orders/Pricing/Inventory case study, why did each endpoint require its own type token?

## 29. References and API Documentation

The sources below match Java 21, Jackson 2.x, Spring Framework 6.1, and Spring Boot 3.3. Javadoc URLs serve to verify **API signatures**, not to replace real upstream JSON contracts.

- **Java SE 21:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html), [HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html). The JDK HTTP client does not parse JSON into domain DTOs automatically.
- **Jackson Databind:** [ObjectMapper Javadoc](https://fasterxml.github.io/jackson-databind/javadoc/2.17/com/fasterxml/jackson/databind/ObjectMapper.html), `readValue(String,TypeReference)`, `readValue(String,JavaType)`, `treeToValue`, and `convertValue`.
- **Jackson Core:** [TypeReference](https://www.javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/2.17.2/com/fasterxml/jackson/core/type/TypeReference.html), [StreamReadConstraints](https://www.javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/2.17.2/com/fasterxml/jackson/core/StreamReadConstraints.html). Adds parser limits, though it does not replace total HTTP body size budgets.
- **Spring Framework 6.1:** [RestClient.ResponseSpec](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestClient.ResponseSpec.html) with `body(ParameterizedTypeReference)` and `toEntity(ParameterizedTypeReference)`.
- **Spring Framework 6.1:** [WebClient.ResponseSpec](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/reactive/function/client/WebClient.ResponseSpec.html) with `bodyToMono/Flux(ParameterizedTypeReference)`.
- **Spring Core:** [ParameterizedTypeReference](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/core/ParameterizedTypeReference.html); Spring client type token, distinct from `com.fasterxml.jackson.core.type.TypeReference`.
- **Spring REST Clients Reference:** [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html), covering RestClient, RestTemplate, HTTP Interface, and converter handling.
- **Spring WebClient Reference:** [WebClient Body](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-body.html), codecs, Mono/Flux, and generic body extraction.
- **Spring Boot 3.3:** [Spring Boot 3.3 Reference](https://docs.spring.io/spring-boot/3.3/reference/index.html), covering Jackson module registration, HTTP clients, and versioned app configuration.
- **HTTP status/content contracts:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110), HTTP semantics/status/media types; [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457), Problem Details for HTTP APIs.
- **OpenAPI 3.1 Specification:** [OpenAPI Specification](https://spec.openapis.org/oas/v3.1.0.html), describing generic-looking envelope schemas via concrete schemas/composition per endpoint.

**Version note:** Spring Boot 3.3 manages dependency versions via its BOM; when upgrading Jackson/Spring or swapping message converters, verify overloads, field naming, enum/date modules, codec limits, and test behavior in your real runtime. Never treat a Java snippet as a substitute for the partner's contract and schema tests.

**Takeaway:** For every level of JSON object and array, the Java type must mirror that exact depth. With **generic responses, envelopes, and nested lists**, never pass `ApiEnvelope.class` or `List.class` into a decoder and cast afterward; pass Jackson `TypeReference`/`JavaType` or Spring `ParameterizedTypeReference` containing the complete `ApiEnvelope<PageData<OrderDto>>`, `ApiEnvelope<List<List<OrderDto>>>`, or `ApiEnvelope<Map<String,List<OrderDto>>>`. After deserializing, separate **HTTP failures, decode/schema failures, and business failures**, check `null`/missing/empty, metadata, identity, and sizes. Test with independent JSON fixtures, assert actual element types, preserve empty groups, and never silently convert failures into empty lists. A trustworthy HTTP client does not merely parse JSON—it **proves the decoded data conforms to the contract and belongs to the right principal**.
