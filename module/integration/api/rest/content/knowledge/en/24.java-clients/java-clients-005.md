# Serializing Requests and Deserializing Generic Response Types

## 1. Problem: valid JSON yet the Java client reads the wrong type

A Java client sends order search criteria to a REST API:

```http
POST /orders/search HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
Content-Type: application/json

{"statuses":["PAID"],"limit":2}
```

The server returns a page of results wrapped in an envelope:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "data": {
    "items": [
      {"id":"ord-42","amount":150000.50,"status":"PAID"},
      {"id":"ord-43","amount":20000.00,"status":"PAID"}
    ],
    "nextCursor":"c_9a"
  },
  "requestId":"req-73"
}
```

At the HTTP level, the request has the right media type and the response is valid JSON. Yet a client calling `mapper.readValue(body, ApiEnvelope.class)` may get `data` as a `LinkedHashMap`, and `items` as a `List<LinkedHashMap>`, **not** `Page<OrderView>`. When casting each element to `OrderView`, the application easily hits a `ClassCastException` far away from the HTTP call.

The root cause is **Java type erasure**: the generic type arguments in `ApiEnvelope<Page<OrderView>>` are not always retained in full at runtime. The client must supply **complete type information** to the JSON deserializer—using Jackson's `TypeReference`, `JavaType`, or Spring's `ParameterizedTypeReference`.

This lesson belongs to the **Java Clients** chapter of module `INTEGRATION_API_REST`, tying into resource design, URIs, HTTP methods/statuses, data contracts, pagination, caching, idempotency, OpenAPI, authentication/authorization, errors, and Java/Spring testing. The goal is not merely "parsing JSON into objects" but building a client that upholds the **contract on the wire**, including errors and incompatible data cases.

After this lesson, you will be able to explain serialization/deserialization mechanics, preserve nested generic types, make HTTP calls with JDK `HttpClient` and Spring `RestClient`/`WebClient`, handle statuses/errors and security, and test round-trips as well as contracts against JSON fixtures.

## 2. Distinguishing serialization, deserialization, and HTTP binding

```mermaid
flowchart LR
    R["Java request DTO"] -->|serialize| J["JSON bytes"]
    J -->|HTTP POST + headers| S["REST server"]
    S -->|status + headers + body| B["Response JSON bytes"]
    B -->|deserialize with generic type| V["ApiEnvelope<Page<OrderView>>"]
```

| Stage | Example | Risk if confused |
| --- | --- | --- |
| **Serialize** | Java `SearchOrdersRequest` → JSON body | Wrong field names, enums/dates/numbers, or leaking sensitive fields |
| **HTTP transport** | `POST`, URI, `Content-Type`, `Accept`, token | Server 400/401/415/406 or duplicate writes on retry |
| **Deserialize** | JSON body → `ApiEnvelope<Page<OrderView>>` | Erasure, mistyped data, nulls, unexpected fields |
| **Validate contract** | Check status/headers and schema | A DTO that deserializes cleanly can still violate business rules |
| **Domain mapping** | Convert DTO into internal logic | Trusting client/server data across a trust boundary |

The request `Content-Type` specifies the **format of bytes being sent**; `Accept` tells the server which response media types the client wants to receive. The server may use `application/problem+json` for errors even when successes use `application/json`. Neither header **carries** Java types like `Page<OrderView>`.

The client should decide how to proceed based on **status + headers first**, and only then decode the body using the corresponding response schema. HTTP 204 having no body is normal; do not attempt to deserialize an empty string into a required object.

## 3. Designing DTOs so JSON mapping is verifiable

The examples use Java 17+ records and Jackson 2.12+ (which supports Java records). Define models separately from persistence/JPA entities:

```java
import java.math.BigDecimal;
import java.util.List;

record SearchOrdersRequest(List<String> statuses, int limit) {}

record OrderView(
    String id,
    BigDecimal amount,
    String status
) {}

record Page<T>(
    List<T> items,
    String nextCursor
) {}

record ApiEnvelope<T>(
    T data,
    String requestId
) {}
```

`SearchOrdersRequest` is the search operation's request body, not a place to store HTTP status. `OrderView` describes **one JSON item**; `Page<T>` holds the list and cursor; `ApiEnvelope<T>` holds the payload and requestId. The response JSON is represented by the complete type:

```java
ApiEnvelope<Page<OrderView>>
```

**Why use `BigDecimal` for monetary amounts?** JSON has numbers but no Java Decimal type. Using `double` risks binary floating-point rounding errors in monetary calculations; however, even though `BigDecimal` preserves decimal digits, the system must still agree on currency units, scale, rounding, and business rules. Do not treat a Java type alone as proof that a payment contract is sound.

### DTOs are not a security contract

Request DTOs should contain only fields the client is allowed to send. Never put `tenantId`, `role`, or `isAdmin` in a DTO and trust them for authorization. The server must derive tenant/identity from verified authentication. On the client, never log raw requests/responses containing tokens, PII, or payment data just to debug JSON.

## 4. Jackson ObjectMapper: intentional request serialization

Jackson `ObjectMapper` is widely used in Java applications. Configure it to match the JSON contract and reuse the configured mapper:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();

SearchOrdersRequest request =
    new SearchOrdersRequest(List.of("PAID"), 2);

String json = mapper.writeValueAsString(request);
// {"statuses":["PAID"],"limit":2}
```

This example uses Jackson Databind with the `jackson-datatype-jsr310` module; imports are omitted. In Spring Boot, prefer reusing the **application-configured ObjectMapper**, avoiding creating separate mappers per call that accidentally diverge on naming, dates, custom modules, or unknown-fields policy.

**Controlling serialization:**

- `@JsonProperty("external_name")` defines the property name when JSON differs from the Java field; renaming a field changes the contract.
- `@JsonIgnore` can exclude a field from JSON, though it **does not replace** designing minimal request DTOs.
- `@JsonInclude` affects omitting nulls/empties: servers may distinguish a **missing field** from a **field present with value null**.
- `@JsonFormat` and date/time modules govern timestamp formatting; prefer ISO 8601 timestamps with offsets when the contract specifies an exact instant.
- Enums serialize by name by default; if JSON requires snake-case or stable codes, map explicitly and test.

Never enable Jackson default typing on JSON from untrusted endpoints allowing arbitrary Java class instantiation. If polymorphic DTOs are needed, use an explicit subtype allowlist and stable type tags.

### Timestamp examples must be explicit about timezones

```java
record CreatedOrder(
    String id,
    OffsetDateTime createdAt
) {}
```

JSON `"createdAt":"2026-11-18T09:30:00+07:00"` carries an explicit offset. `LocalDateTime` **carries no offset/timezone**, so client and server can interpret it differently across timezones. Standardize mapping rules and test DST/UTC boundaries where relevant.

## 5. Java type erasure: the cause of `LinkedHashMap`

In Java, both `List<OrderView>` and `List<String>` have the raw runtime class `List.class`. Calling:

```java
List<?> raw = mapper.readValue(jsonArray, List.class);
Object first = raw.get(0);
// Usually a LinkedHashMap, not an OrderView.
```

Jackson has no knowledge of `OrderView` because only `List.class` was passed. Likewise, `ApiEnvelope.class` lacks the runtime type argument for `data`. Casts like `(List<OrderView>) raw` only alter **compile-time declarations**; they do not convert elements into `OrderView`. The code compiles with an unchecked warning and fails later on access.

### Approach 1 — TypeReference for types known at compile time

```java
TypeReference<List<OrderView>> listType =
    new TypeReference<List<OrderView>>() {};

List<OrderView> orders =
    mapper.readValue(jsonArray, listType);
assert orders.get(0) instanceof OrderView;
```

The anonymous subclass `new TypeReference<...>() {}` captures a **type token** by recording its generic superclass. Crucially, the concrete type must appear in the signature:

```java
TypeReference<ApiEnvelope<Page<OrderView>>> envelopeType =
    new TypeReference<ApiEnvelope<Page<OrderView>>>() {};

ApiEnvelope<Page<OrderView>> envelope =
    mapper.readValue(jsonResponse, envelopeType);

OrderView first = envelope.data().items().get(0);
String nextCursor = envelope.data().nextCursor();
```

With two levels of nesting, `TypeReference` preserves both `Page<OrderView>` and `ApiEnvelope<...>`. Sample snippets often miss this when showing only a flat `List<OrderView>`.

### Do not naively use TypeReference<T> inside a generic method

```java
// DOES NOT retain concrete type information at runtime:
static <T> T unsafeRead(String json, ObjectMapper mapper)
        throws JsonProcessingException {
    return mapper.readValue(json, new TypeReference<T>() {});
}
```

Here `T` is still an **erased type variable**. `Page<OrderView>` cannot be inferred from a Java call at runtime. Utility APIs must **accept a type token from the caller** or an already-constructed `JavaType`.

## 6. JavaType: deserializing generic types determined at runtime

When the element type is only known at runtime (e.g., an SDK handling multiple resource types), Jackson's `TypeFactory` builds the type tree:

```java
TypeFactory factory = mapper.getTypeFactory();
JavaType orderType = factory.constructType(OrderView.class);
JavaType pageType = factory.constructParametricType(
    Page.class, orderType);
JavaType envelopeType = factory.constructParametricType(
    ApiEnvelope.class, pageType);

ApiEnvelope<Page<OrderView>> value =
    mapper.readValue(jsonResponse, envelopeType);
```

`JavaType` describes the elements inside generic wrappers. An alternative for lists/maps:

```java
JavaType ordersType = factory.constructCollectionType(
    List.class, OrderView.class);
JavaType byIdType = factory.constructMapType(
    Map.class, String.class, OrderView.class);
```

Never build class names from JSON into `Class.forName(...)` to instantiate subtypes: that is a security vulnerability. Allowed types must be controlled by the application/SDK. An `ObjectReader` created via `mapper.readerFor(envelopeType)` can be reused after configuration to reduce type-mismatch bugs.

| Case | Recommended type token |
| --- | --- |
| Single `OrderView` | `OrderView.class` |
| `List<OrderView>` | `TypeReference<List<OrderView>>` |
| `Page<OrderView>` | `TypeReference<Page<OrderView>>` |
| `ApiEnvelope<Page<OrderView>>` | `TypeReference<ApiEnvelope<Page<OrderView>>>` |
| Element type determined at runtime | `JavaType` from `TypeFactory` |
| Spring generic response body | `ParameterizedTypeReference<...>` |

**Distinction:** `Class<T>` suffices for non-generic types; `TypeReference<T>`/`JavaType` preserve type arguments. Pick at least one approach that **actually retains runtime type info**, rather than changing syntax while still passing a raw class underneath.

## 7. JDK HttpClient: serialize manually, preserve generic types manually

JDK `java.net.http.HttpClient` (Java 11+) provides HTTP transport, **not a JSON object mapper**. Paired with Jackson, the client explicitly performs four steps: serialize JSON, send HTTP, check status/media type, then deserialize with a type token.

```java
class OrderSearchHttpClient {
    private static final TypeReference<
        ApiEnvelope<Page<OrderView>>> RESPONSE_TYPE =
        new TypeReference<ApiEnvelope<Page<OrderView>>>() {};

    private final HttpClient http;
    private final ObjectMapper mapper;
    private final URI searchUri;

    OrderSearchHttpClient(
        HttpClient http, ObjectMapper mapper, URI searchUri
    ) {
        this.http = http;
        this.mapper = mapper;
        this.searchUri = searchUri;
    }

    ApiEnvelope<Page<OrderView>> search(
        SearchOrdersRequest query, String accessToken
    ) throws IOException, InterruptedException {
        String payload = mapper.writeValueAsString(query);
        HttpRequest request = HttpRequest.newBuilder(searchUri)
            .timeout(Duration.ofSeconds(10))
            .header("Authorization", "Bearer " + accessToken)
            .header("Accept", "application/json")
            .header("Content-Type", "application/json; charset=UTF-8")
            .POST(HttpRequest.BodyPublishers.ofString(
                payload, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));
        if (response.statusCode() != 200) {
            throw decodeApiFailure(response, mapper);
        }
        requireJsonContentType(response.headers());
        return mapper.readValue(response.body(), RESPONSE_TYPE);
    }
}
```

`decodeApiFailure` and `requireJsonContentType` are **unimplemented helpers**; they must check status, media type, and cap error body size as covered next. `HttpClient` should be shared/lifecycle-managed to reuse connections. `searchUri` must come from a trusted endpoint and be constructed with a properly encoding URI builder, never concatenating raw user input or arbitrary URLs into an HTTP client carrying an Authorization token.

A synchronous client may suit small batches, but every `BodyHandlers.ofString` call **buffers the entire response in RAM**. For oversized bodies, enforce limits at the gateway/client or use a streaming parser/bounded body handler.

### When status is not successful

JDK HttpClient **does not throw an exception when the server returns 400 or 500**. It returns an `HttpResponse`; the application must check status before assuming the JSON matches the success type. If the server returns `204 No Content`, the client API can return `Optional.empty()`/`void` per contract; never parse an empty response into `ApiEnvelope<T>`.

## 8. Spring RestClient: preserving types with ParameterizedTypeReference

Spring Framework 6.1+ provides synchronous `RestClient`. With a configured JSON message converter, `body(query)` serializes the request and `retrieve().body(type)` deserializes the response:

```java
final class SpringOrderSearch {
    private static final ParameterizedTypeReference<
        ApiEnvelope<Page<OrderView>>> TYPE =
        new ParameterizedTypeReference<
            ApiEnvelope<Page<OrderView>>>() {};

    private final RestClient restClient;
    SpringOrderSearch(RestClient restClient) {
        this.restClient = restClient;
    }

    ApiEnvelope<Page<OrderView>> search(
        SearchOrdersRequest query, String token) {
        return restClient.post().uri("/orders/search")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .headers(h -> h.setBearerAuth(token))
            .body(query).retrieve().body(TYPE);
    }
}
```

Initialize via `RestClient.builder().baseUrl("https://api.example.test").build()`; in Spring Boot, prefer the shared pre-configured builder/converters, including connect/read timeouts and observability. Reuse the client and send tokens only to trusted origins. `ParameterizedTypeReference` retains the full `ApiEnvelope<Page<OrderView>>` for the decoder. Calling `body(ApiEnvelope.class)` instead can yield `data` as a `LinkedHashMap` again.

To access HTTP headers/status, replace `body(TYPE)` with `toEntity(TYPE)`:

```java
ResponseEntity<ApiEnvelope<Page<OrderView>>> response =
    restClient.post().uri("/orders/search")
        .contentType(MediaType.APPLICATION_JSON)
        .body(query).retrieve().toEntity(TYPE);
HttpStatusCode status = response.getStatusCode();
String etag = response.getHeaders().getETag();
```

`ResponseEntity<T>` is **Spring's HTTP client wrapper**, whereas `ApiEnvelope<T>` is **JSON on the wire**: do not confuse the two layers. By default `retrieve()` turns 4xx/5xx into errors; 204 normally yields a null body, not an empty object.

## 9. Spring WebClient: generic types in Mono

With WebFlux, `WebClient` needs the same type token, but returns reactive results:

```java
final class ReactiveOrderSearch {
    private static final ParameterizedTypeReference<
        ApiEnvelope<Page<OrderView>>> TYPE =
        new ParameterizedTypeReference<
            ApiEnvelope<Page<OrderView>>>() {};

    private final WebClient client;
    ReactiveOrderSearch(WebClient client) { this.client = client; }

    Mono<ApiEnvelope<Page<OrderView>>> search(
        SearchOrdersRequest query, String token) {
        return client.post().uri("/orders/search")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .headers(h -> h.setBearerAuth(token))
            .bodyValue(query).retrieve().bodyToMono(TYPE);
    }
}
```

`Mono<ApiEnvelope<Page<OrderView>>>` models **a single JSON document containing one page**, not `Flux<OrderView>`. Use `bodyToFlux` only when the response truly decodes into a sequence of items, such as NDJSON—not to "turn on backpressure" for a single envelope. Inside reactive handlers, return/chain the `Mono` without calling `block()` on the event loop; control byte caps, timeouts, and concurrency.

**Choosing an API client:** JDK `HttpClient` is an HTTP transport requiring a separate mapper; Spring `RestClient` uses synchronous converters; `WebClient` uses Mono/Flux; legacy `RestTemplate.exchange(...)` also supports `ParameterizedTypeReference`. Any choice still requires checking the JSON contract and type tokens.

## 10. Status and errors: never parse Problem Details as success

A server may return errors following RFC 9457:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.test/problems/invalid-query",
 "title":"Truy vấn không hợp lệ","status":422,
 "detail":"limit phải từ 1 đến 100",
 "code":"orders.query.invalid"}
```

This is **not** `ApiEnvelope<Page<OrderView>>`. `code` is an application-defined extension, not a mandatory standard field.

```java
record ApiProblem(String type, String title, int status,
                  String detail, String code) {}
```

**Client flow:** inspect HTTP status first; check Content-Type; on 2xx read the success schema, and on 204 read no body; on 4xx/5xx parse `ApiProblem` only when the media type is compatible with `application/problem+json`. If a proxy sends HTML 502 or an oversized body, raise an upstream error with status and a safe message instead of dumping raw bodies or stack traces into logs.

JDK `HttpClient` returns `HttpResponse` for 4xx/5xx as well, so helper `decodeApiFailure` must branch; Spring `RestClient/WebClient.retrieve()` errors on 4xx/5xx by default and supports custom status handlers. 401/403 concern permissions; 409 conflicts; 422 validation; 429/503 may include `Retry-After`. Retries need deadlines/backoff and idempotency—**never retry every POST by default**. Never trust a JSON `status` field over the real HTTP status.

## 11. Nulls, missing fields, numbers, and dates

Successful deserialization **does not prove the entire JSON satisfies the OpenAPI schema**. Cases needing explicit decisions:

| On the wire | Risk in Java | Handling |
| --- | --- | --- |
| Missing field | Record constructor receives `null` or primitive default `0` | Validate required fields and distinguish missing vs. null when needed |
| `"nextCursor":null` | May validly indicate the last page | Declare nullable/optional explicitly per contract |
| Decimal money amount | `double` loses precision, `BigDecimal` has scale | Use `BigDecimal` and business rules |
| Oversized numeric value | `int/long` overflow or parser rejection | Pick right type/bounds and validate |
| Timestamp without offset | `LocalDateTime` loses absolute instant semantics | Standardize ISO 8601/UTC-offset |
| New enum value | `IllegalArgumentException`/mapping failure | Versioning or intentional unknown handling |
| New JSON field | Fails strict mapper or is ignored | Define backward compatibility policy and test |
| Duplicate JSON keys | Parser may silently accept the last value | Enable duplicate detection if contract/security requires it |
| Deeply nested JSON | CPU/stack/memory exhaustion | Bound nesting depth, size, and timeout |
| Empty body / 204 | Jackson reports end-of-input | Return `void/Optional` by status |

**Unknown properties policy:** for servers with evolving contracts, clients typically tolerate new fields to preserve compatibility; for sensitive or internal APIs, strict mode can help detect drift. Do not pick one global mode blindly without considering each endpoint's needs. Enforce consistently through Jackson/Spring converter configuration and contract tests rather than per-DTO annotations alone.

**Two-way validation:** the server must validate JSON requests before processing. The client should also verify critical response invariants—such as `data != null` on 200, non-null `items`, `limit` within bounds, valid `id` format, and safe handling of `nextCursor`. Bean Validation `@NotNull` **does not run automatically** just because Jackson created a DTO; invoke a validator at the appropriate boundary if required by the contract.

## 12. Security when serializing/deserializing network data

The Java client is a trust boundary: a server or proxy may be misconfigured, compromised, or return off-contract bodies. Generic type tokens **only express the expected shape**; they do not verify authorization or safety of the data.

| Risk | Control |
| --- | --- |
| **Dangerous polymorphic deserialization** | Never enable default typing for untrusted input; use an explicit subtype allowlist if truly needed |
| **Oversized/deep JSON** | Cap response bytes, nesting depth, item counts, and timeouts; avoid unbounded `collectList()` |
| **Sending tokens to wrong origin** | HTTPS, trusted base URL/host allowlist; guard cross-origin redirects and cookie/token forwarding |
| **Secrets leaked in logs** | Never log Authorization, refresh tokens, raw PII requests/responses, or exceptions containing full bodies |
| **Server returns cross-tenant data** | Never trust wire tenant fields in place of auth; server checks ACLs, client can assert tenant/order invariants |
| **Retries creating duplicate side effects** | Retry only safe methods or operations with an idempotency key and explicit policy |
| **Bad JSON metadata** | Verify Content-Type, status, required fields, numeric/date types, and error contracts |

For resource-creating POSTs, a timeout **does not prove the server has not processed it**. Never auto-retry without an idempotency contract; when using `Idempotency-Key`, keep the exact same key and semantic payload across attempts. 429/503 may carry `Retry-After`, but still enforce deadlines and backoff rather than retrying infinitely.

When downloading binary files, avoid passing bytes through a JSON mapper: stream them, verify `Content-Type`, `Content-Length`/Range/checksum per contract, and control save paths. When decoding JSON collections of hundreds of thousands of items, prefer pagination/cursors, or NDJSON + a streaming decoder; a generic type token **does not save RAM** if the client loads the whole body into a `String`.

## 13. OpenAPI describes concrete shapes; Java clients pick generic wrappers

`Page<T>` is a Java abstraction; HTTP carries only JSON. OpenAPI must describe the concrete shape of the endpoint, for example:

```yaml
components:
  schemas:
    Order:
      type: object
      required: [id, amount, status]
      properties:
        id: {type: string}
        amount: {type: number}
        status: {type: string}
    OrderSearchResult:
      type: object
      required: [data, requestId]
      properties:
        requestId: {type: string}
        data:
          type: object
          required: [items]
          properties:
            nextCursor: {type: string, nullable: true}
            items:
              type: array
              items: {$ref: '#/components/schemas/Order'}
```

This Schema Object snippet follows OpenAPI 3.0.x and must be embedded in a document containing `openapi/info/paths` along with actual request/status/security definitions. Clients can map `OrderSearchResult` onto `ApiEnvelope<Page<OrderView>>`, while code generators may emit different class names: **Java type names are not the wire contract**. Test JSON fixtures against the schema when upgrading versions or swapping SDKs.

## 14. Testing Jackson and HTTP contracts

### Unit test: TypeReference preserves nested types

```java
@Test
void readsOrderViewRatherThanRawMap() throws Exception {
    String json = """
        {"data":{"items":[{"id":"ord-42","amount":150000.50,
        "status":"PAID"}],"nextCursor":null},"requestId":"req-73"}
        """;
    TypeReference<ApiEnvelope<Page<OrderView>>> type =
        new TypeReference<ApiEnvelope<Page<OrderView>>>() {};

    ApiEnvelope<Page<OrderView>> result = mapper.readValue(json, type);
    OrderView order = result.data().items().get(0);
    assertEquals("ord-42", order.id());
    assertEquals(new BigDecimal("150000.50"), order.amount());

    ApiEnvelope<?> raw = mapper.readValue(json, ApiEnvelope.class);
    assertInstanceOf(LinkedHashMap.class, raw.data());
}
```

### Spring RestClient: sends expected JSON, receives generic object

```java
@Test
void postsSearchAndDecodesPage() {
    RestClient.Builder builder = RestClient.builder()
        .baseUrl("https://api.example.test");
    MockRestServiceServer server =
        MockRestServiceServer.bindTo(builder).build();
    String body = """
        {"data":{"items":[{"id":"ord-42","amount":150000.50,
        "status":"PAID"}],"nextCursor":null},"requestId":"req-73"}
        """;
    server.expect(requestTo("https://api.example.test/orders/search"))
        .andExpect(method(HttpMethod.POST))
        .andExpect(content().json(
            "{\"statuses\":[\"PAID\"],\"limit\":2}"))
        .andRespond(withSuccess(body, MediaType.APPLICATION_JSON));

    ApiEnvelope<Page<OrderView>> actual =
        new SpringOrderSearch(builder.build()).search(
            new SearchOrdersRequest(List.of("PAID"), 2),
            "test-token");
    assertEquals("ord-42", actual.data().items().get(0).id());
    server.verify();
}
```

The sample targets Java 17+/JUnit 5/Spring Test with RestClient; imports and `mapper` are configured in the test class. Beyond mocks, test against a real server/proxy for TLS, charsets, timeouts, and redirects. **Required negative cases:** raw class → map, nested generics/cursor, 204, 422 Problem Details, 401/403/429/503, nulls/unknown fields/enums, monetary amounts/offsets, oversized JSON bodies, POST retry with same key, and cross-origin redirects without token leaks. Assert request bytes/headers and error codes as well, not just output objects.

## 15. Practical exercise: order search client with nested types

**Prompt:** Implement a Java SDK calling `POST /orders/search`, receiving `ApiEnvelope<Page<OrderView>>`, paginating via `nextCursor`, and displaying PAID orders; the server may return errors using Problem Details.

**Deliverables:**

1. Design request/response records; clearly specify `BigDecimal amount`, `limit`, nullable `nextCursor`, and status enum or string.
2. Serialize `SearchOrdersRequest` with Jackson; explain why `mapper.readValue(body, ApiEnvelope.class)` is insufficient and replace it with `TypeReference<ApiEnvelope<Page<OrderView>>>`.
3. Write a JDK `HttpClient` checking HTTP status/media type before deserializing. Set timeouts, use a trusted base URL, and never log tokens.
4. Write a Spring `RestClient` with `ParameterizedTypeReference`; write a `WebClient` variant returning `Mono<ApiEnvelope<Page<OrderView>>>` without calling `block()` inside reactive handlers.
5. Handle 200, 204, 401, 422, 429, 503, null cursors, and off-contract JSON; bound memory for oversized responses.
6. Write Jackson unit tests and HTTP contract tests covering request JSON, generic deserialization, Problem Details, retry/idempotency, and redirects/credentials.

**100-point rubric:** JSON/DTOs and type erasure 25; Jackson TypeReference/JavaType 20; JDK/Spring clients 20; status/errors/security 20; tests/operability 15.

## 16. Self-check questions

1. Why is `List.class` insufficient to deserialize `List<OrderView>`?
2. Which type layers does `TypeReference<ApiEnvelope<Page<OrderView>>>` preserve?
3. Why can `new TypeReference<T>() {}` inside a generic method still lack concrete type info?
4. When should you pick `JavaType` instead of `TypeReference`?
5. Does JDK `HttpClient` automatically serialize POJOs into JSON?
6. How does Spring `ResponseEntity<T>` differ from `ApiEnvelope<T>`?
7. How does `WebClient.bodyToMono(type)` differ from `bodyToFlux(OrderView.class)`?
8. Why must you check for 422 before deserializing into the success type?
9. Does Jackson automatically run Bean Validation after deserialization?
10. Why can a large JSON body still cause OOM even when using the right type token?
11. When a POST times out, why must retries consider idempotency?
12. When a response contains null/unknown fields or new enum values, where is the line between compatibility and a contract error?

**Key takeaway:** serialization turns DTOs into JSON bytes; deserialization turns JSON bytes into **fully specified Java types**. For `List<T>`, `Page<T>`, or nested wrappers, Java type erasure makes raw `Class` insufficient: use **Jackson `TypeReference`/`JavaType`** or **Spring `ParameterizedTypeReference`**. Always verify HTTP status/media type, bound resources, protect tokens, and test real JSON before treating any response as valid data.
