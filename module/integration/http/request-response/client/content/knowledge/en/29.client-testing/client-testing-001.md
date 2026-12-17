# Distinguishing Data Mapping Tests from Real HTTP Tests

An integration service calls a partner API to fetch orders. The unit test for the mapper converting JSON into `Order` passes, yet when deployed, the client sends the wrong path, misses the `Authorization` header, misreads `Content-Type`, or handles `404` as an empty order. The issue does not lie in the mapping logic but at the **HTTP boundary** — the part that the mapper unit test never touched.

Conversely, a test that starts a fake HTTP server, makes a call over a real socket, and only asserts `status == 200` can prove that the request reaches the server, yet **does not prove** that converting from DTO to domain is correct regarding currency, status, missing fields, or invalid data. The two types of tests answer different questions and must complement each other.

This lesson belongs to the **Client Testing** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on designing reliable HTTP clients: URI, headers, methods, responses, authentication, timeouts, retries, connection management, error handling, observability, and testing abnormal network scenarios using JDK `HttpClient`, Spring `RestClient`/`WebClient`, and related HTTP clients. `SPECIAL_NOTE` has no additional requirements.

> **Principle:** Data mapping tests verify **"given the input passed to the mapper, is the output correct?"**. Real HTTP tests verify **"does the application send/receive the correct HTTP request/response over a real network stack?"**. Running HTTP to a **stub on loopback** is already a real HTTP test; there is no need to call the Internet or a production partner.

## 1. Four Testing Layers to Distinguish

| Layer | System under test | Opens a socket? | Primary proof | Does not prove on its own |
| --- | --- | --- | --- | --- |
| **Mapping unit test** | DTO → domain, domain → DTO functions | No | Mapping rules, validation, enums, nulls, numbers | URI, method, headers, status, timeout |
| **Serialization test** | Jackson `ObjectMapper`/JSON codec | No | JSON ↔ DTO, field names, data types, unknown/missing fields | `Content-Type` on the wire, HTTP error handling |
| **Mock HTTP-exchange test** | `RestClient`/`RestTemplate` with `MockRestServiceServer`; mocked `ExchangeFunction` | Usually no | HTTP request constructed at the framework level: method, URI, headers, body; response handling | TCP/TLS, actual HTTP parser, network events |
| **Real HTTP socket test** | Client + request factory/connector + local HTTP stub | **Yes** | Serialization on the wire, URL encoding, headers, status, body, transport interaction | Production partner contract, Internet routing, real DNS/TLS if only testing HTTP |

A fifth layer — **contract tests or end-to-end tests with the partner** — needs to verify that the real upstream itself still complies with the API contract; it is not a requirement for every PR to run thousands of calls out to the Internet.

### 1.1. Execution Path Diagram

```mermaid
flowchart TB
    S["OrderService"] --> M["OrderMapper"]
    S --> G["PartnerOrderGateway"]
    G --> C["RestClient / WebClient / JDK HttpClient"]
    C --> T["HTTP transport: URI, headers, body, TCP"]
    T --> R["Real partner"]
    U["Mapper unit test"] -. "Calls function only" .-> M
    V["JSON codec test"] -. "JSON <-> DTO" .-> M
    W["Mock exchange test"] -. "Mock framework boundary" .-> C
    X["Local HTTP test"] -. "Socket to stub" .-> T
    Y["Contract/E2E test"] -. "Approved test environment" .-> R
```

A test named `integrationTest` does not necessarily use a real network. **Classify by actual I/O**: is there a TCP connection to a listening test server, or is the HTTP exchange intercepted before transport?

### 1.2. Failure Matrix to Distinguish

| Observed failure | Mapping unit test | Serialization test | Mock exchange test | Real socket test |
| --- | --- | --- | --- | --- |
| `"PAID"` wrongly mapped to `CANCELLED` | Yes | Not necessarily | Yes if asserting domain deeply | Yes if asserting domain deeply |
| `total` using `double` causes precision loss | Possibly | Yes | Possibly | Possibly |
| JSON field `order_id` does not match `orderId` | No if DTO is provided directly | **Yes** | Yes if using real converter | **Yes** |
| GET mistakenly sent as POST | No | No | **Yes** | **Yes** |
| Query parameter gets double-encoded | No | No | Possibly | **Yes at actual transport** |
| Missing Bearer header | No | No | **Yes** | **Yes** |
| JSON parse fails due to invalid Content-Type | No | No | Depends on mock/framework converter | **Yes** |
| `404` mapped incorrectly | No | No | **Yes** | **Yes** |
| Socket reset, connect refused, read timeout | No | No | Does not simulate real I/O | **Can simulate** |
| TLS hostname verification, proxy CONNECT | No | No | No | Requires proper HTTPS/proxy test stub |
| Upstream contract has changed | Uncertain | Only if fixture is updated | Only if fixture is updated | Only if stub reflects new contract |

## 2. Running Example Design: Orders API

Assume the partner returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord-42",
  "state": "PAID",
  "amount": "125.50",
  "currency": "VND",
  "buyer_id": "buyer-7"
}
```

Illustrative contract:

- `GET /v1/orders/{id}` returns `200` and JSON when found.
- `404` means resource not found or not visible according to the partner's contract.
- `429` may include `Retry-After`.
- `503` means upstream is temporarily unavailable.
- `Authorization: Bearer <token>` must be attached to the right origin.
- `Accept: application/json` and `Content-Type` must be handled appropriately.
- Monetary data must not go through `float`/`double` if precision is required.

From this example, we will write **mapping tests first**, then construct requests through a Spring client and a local HTTP server to prove the entire path down to the socket.

### 2.1. Wire Contract DTO and Domain Model

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.math.BigDecimal;
import java.util.Objects;

@JsonIgnoreProperties(ignoreUnknown = true)
public record PartnerOrderDto(
    String id,
    String state,
    BigDecimal amount,
    String currency,
    @JsonProperty("buyer_id") String buyerId
) {}

public enum OrderStatus {
    CREATED, PAID, CANCELLED
}

public record Money(BigDecimal amount, String currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        if (currency.isBlank()) {
            throw new IllegalArgumentException("Empty currency");
        }
    }
}

public record Order(
    String id, OrderStatus status, Money total, String buyerId
) {}
```

The types above are presented as separate Java files when placed into a project (each `public` top-level type resides in a file of the same name). `@JsonIgnoreProperties` allows the partner to add fields without breaking the consumer if the contract permits it. `@JsonProperty("buyer_id")` makes the wire field name explicit; do not assume Jackson `snake_case` is enabled globally.

### 2.2. Mapping Rules Separated from the HTTP Client

```java
import java.util.Locale;
import java.util.Objects;

public final class PartnerOrderMapper {
    public Order toDomain(PartnerOrderDto dto) {
        Objects.requireNonNull(dto, "dto");
        String id = requireText(dto.id(), "id");
        String buyer = requireText(dto.buyerId(), "buyer_id");
        String currency = requireText(dto.currency(), "currency")
            .toUpperCase(Locale.ROOT);
        if (!currency.equals("VND") && !currency.equals("USD")) {
            throw new IllegalArgumentException("Unsupported currency");
        }
        if (dto.amount() == null) {
            throw new IllegalArgumentException("Missing amount");
        }

        OrderStatus status = switch (requireText(dto.state(), "state")) {
            case "CREATED" -> OrderStatus.CREATED;
            case "PAID" -> OrderStatus.PAID;
            case "CANCELLED" -> OrderStatus.CANCELLED;
            default -> throw new IllegalArgumentException(
                "Unknown partner order state");
        };
        return new Order(
            id, status, new Money(dto.amount(), currency), buyer);
    }

    private static String requireText(String raw, String field) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return raw.trim();
    }
}
```

The illustrative mapping rules are placed in a plain Java class: unaware of URLs, `RestClient`, `HttpHeaders`, or HTTP status. Deciding to reject unknown `state` values helps detect contract drift instead of silently assigning a wrong default status; if the business domain has an `UNKNOWN` sentinel, define the contract clearly.

## 3. Mapping Unit Tests: Fast, Accurate, No Spring Context Needed

### 3.1. Valid Data Cases

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class PartnerOrderMapperTest {
    private final PartnerOrderMapper mapper = new PartnerOrderMapper();

    @Test
    void convertsPaidOrderAndPreservesDecimalAmount() {
        PartnerOrderDto wire = new PartnerOrderDto(
            "ord-42", "PAID", new BigDecimal("125.50"),
            "vnd", "buyer-7");

        Order result = mapper.toDomain(wire);

        assertEquals("ord-42", result.id());
        assertEquals(OrderStatus.PAID, result.status());
        assertEquals(new BigDecimal("125.50"), result.total().amount());
        assertEquals("VND", result.total().currency());
        assertEquals("buyer-7", result.buyerId());
    }

    @Test
    void rejectsUnknownStateInsteadOfMisclassifyingOrder() {
        PartnerOrderDto wire = new PartnerOrderDto(
            "ord-42", "PARTIALLY_REFUNDED",
            new BigDecimal("125.50"), "VND", "buyer-7");

        assertThrows(IllegalArgumentException.class,
            () -> mapper.toDomain(wire));
    }

    @Test
    void rejectsMissingAmountAndNegativeMoney() {
        assertThrows(IllegalArgumentException.class,
            () -> mapper.toDomain(new PartnerOrderDto(
                "ord-42", "PAID", null, "VND", "buyer-7")));
        assertThrows(IllegalArgumentException.class,
            () -> mapper.toDomain(new PartnerOrderDto(
                "ord-42", "PAID", new BigDecimal("-1.00"),
                "VND", "buyer-7")));
    }
}
```

These three tests have no `@SpringBootTest`, no server, no network, or external dependencies. When the mapper is a plain Java class, using a mocking framework to create `PartnerOrderDto` usually makes tests harder to understand; construct real objects directly.

### 3.2. Choosing the Right Assertions

Verify domain values that truly matter: status, monetary amount, currency, ID, null handling, and invariants. Do not rely solely on `assertNotNull(result)`; it lets faulty mappings slip through. When checking `BigDecimal`, understand that `equals` considers scale (`125.50` differs from `125.5` under equals); if business logic only needs numeric equality, use `compareTo` or an appropriate matcher. In the example, preserving the exact scale from the input is part of the contract, so `equals` is intentional.

### 3.3. What Do Mapping Tests *Not* Prove?

`PartnerOrderMapperTest` cannot detect:

- Jackson failing to deserialize `buyer_id`.
- The server returning `text/plain` while the application expects JSON.
- The client mistakenly sending `/v1/order/42` instead of `/v1/orders/42`.
- Query parameter `include=items` being missing or encoded improperly.
- Authorization token not being attached.
- `404`/`429`/`503` being swallowed or mapped to the wrong exception.
- Connect/read timeout, connection reset, TLS errors, redirect behavior.

Those are failures of the **HTTP contract, serialization codec, and client transport**. Write additional tests at the appropriate layers rather than forcing the mapper to be responsible for the network.

## 4. JSON Codec Tests: The Intermediate Layer Often Forgotten

JSON serialization/deserialization testing checks real JSON but **still does not open an HTTP connection**. It differs from mapping tests because Jackson can use naming strategies, annotations, custom modules, number coercion, or date/time formats.

### 4.1. JSON ↔ DTO with Jackson

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class PartnerOrderJsonTest {
    private final ObjectMapper json = new ObjectMapper();

    @Test
    void readsWireNameBuyerIdAndUnknownField() throws Exception {
        String payload = """
            {
              "id": "ord-42",
              "state": "PAID",
              "amount": "125.50",
              "currency": "VND",
              "buyer_id": "buyer-7",
              "future_field": "ignored"
            }
            """;

        PartnerOrderDto dto =
            json.readValue(payload, PartnerOrderDto.class);

        assertEquals("buyer-7", dto.buyerId());
        assertEquals("PAID", dto.state());
        assertEquals(new BigDecimal("125.50"), dto.amount());
    }

    @Test
    void missingRequiredDomainFieldFailsAtMappingBoundary()
            throws Exception {
        String payload = """
            {"id":"ord-42","state":"PAID","currency":"VND",
             "buyer_id":"buyer-7"}
            """;

        PartnerOrderDto dto =
            json.readValue(payload, PartnerOrderDto.class);

        assertThrows(IllegalArgumentException.class,
            () -> new PartnerOrderMapper().toDomain(dto));
    }
}
```

**Two layers must be distinguished:** Jackson can deserialize a payload missing `amount` into a DTO with a `null` field; the mapper enforces business validation. Conversely, malformed JSON can fail in Jackson before the mapper is even called. Do not label both situations "mapping error" and only test for one exception type.

In Spring Boot, the `ObjectMapper`/codec may be customized (Java Time module, naming strategy, deserialization features). Unit tests using `new ObjectMapper()` do not prove Boot's configuration; if mapping depends on those settings, add tests using the `ObjectMapper` from the Spring context or use HTTP exchange tests with the real converter.

### 4.2. Which Fixtures to Choose?

JSON fixtures should represent the **wire contract** documented by the partner, including:

| Case | Goal |
| --- | --- |
| Complete, properly typed body | Golden path |
| New unknown field | Forward compatibility, if the client allows it |
| Missing required field | Distinguish parsing into DTO vs. domain validation |
| `null`, empty string, whitespace | Validation policy |
| Very large decimal, exact decimal places | No loss of precision |
| Unknown state/enum | Detect contract drift |
| UTF-8/Unicode | Do not corrupt names/addresses |
| Date/time and timezone | ISO-8601, offset, UTC, DST (if model has timestamps) |
| Empty/large array | Body limits, allocation, parsing |
| Invalid JSON | Decode error separate from HTTP error |

If a fixture is generated via `ObjectMapper.writeValueAsString(dto)` from the production code itself and then reused to test `readValue`, both sides can share the same wrong naming convention while the test still passes. At least one fixture should be an **independent payload** taken from a reviewed API contract, not self-generated by the code under test.

## 5. Placing Mapping Inside the HTTP Adapter: Clear Separation of Responsibilities

In a testable design, the HTTP adapter is responsible for:

1. Selecting origin/URI/method/query.
2. Attaching properly scoped headers (e.g., `Accept`, Bearer token).
3. Sending the request using a transport configured with timeout/redirect/proxy.
4. Classifying HTTP statuses and network errors.
5. Deserializing JSON into the partner DTO.
6. Calling the mapper to convert DTO to domain.

The mapper **does not make network calls**, and the HTTP adapter **does not implement complex business logic with scattered if/else chains**. Both components can be tested separately, and then the integration path is tested.

### 5.1. Complete RestClient Gateway Example

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import java.util.Objects;

@FunctionalInterface
public interface OrdersTokenProvider {
    String accessToken();
}

public final class PartnerOrdersHttpGateway {
    private final RestClient http;
    private final PartnerOrderMapper mapper;
    private final OrdersTokenProvider tokens;

    public PartnerOrdersHttpGateway(
            RestClient http,
            PartnerOrderMapper mapper,
            OrdersTokenProvider tokens) {
        this.http = Objects.requireNonNull(http);
        this.mapper = Objects.requireNonNull(mapper);
        this.tokens = Objects.requireNonNull(tokens);
    }

    public Order fetch(String orderId) {
        PartnerOrderDto dto = http.get()
            .uri(builder -> builder
                .path("/v1/orders/{id}")
                .queryParam("expand", "items")
                .build(orderId))
            .accept(MediaType.APPLICATION_JSON)
            .headers(headers ->
                headers.setBearerAuth(tokens.accessToken()))
            .retrieve()
            .body(PartnerOrderDto.class);

        if (dto == null) {
            throw new IllegalStateException(
                "Partner returned no order representation");
        }
        return mapper.toDomain(dto);
    }
}
```

`OrdersTokenProvider` and `PartnerOrdersHttpGateway` should be placed in separate Java files according to the top-level `public` class rule. The example uses a token provider scoped for the partner and does **not** take Bearer tokens from raw user input. In production, attach tokens by principal/audience, use HTTPS, safe redirect policies, finite deadlines, and contract-compliant error handling.

`RestClient.retrieve()` throws `RestClientResponseException` by default for HTTP error statuses under Spring's default configuration, without calling the mapper to build a domain DTO. Transport errors may be wrapped as `ResourceAccessException` or a related exception. Depending on how `onStatus`/interceptors are configured, behavior varies; tests must reflect the actual configuration.

### 5.2. Easily Confused Boundaries

| Stage | Error type | Appropriate test |
| --- | --- | --- |
| Valid DTO → wrong domain | Mapper logic | Unit mapper |
| Wrong JSON field name, wrong date format | Codec | JSON test and HTTP integration |
| Wrong HTTP `Content-Type` | Converter/content negotiation | HTTP mock exchange or socket |
| `Authorization` not attached to GET | Request construction | Mock exchange + socket |
| `404` converted into empty domain | Status/error handling | Mock exchange + socket |
| DNS/TCP/TLS failure | Transport/network | Real socket/TLS/network fault test |
| Real partner changed contract | Upstream contract | Contract tests and approved external test |

## 6. MockRestServiceServer: Testing HTTP Contracts in Spring Without Opening Sockets

`MockRestServiceServer` (Spring Test) binds to a `RestClient.Builder` or `RestTemplate`, intercepting requests at the request factory layer. It allows asserting method, URL, headers, and body, and producing fake responses with matching status/content type — **without needing a TCP listener**. This is a very useful test for client behavior, but it should not be called a network integration test.

### 6.1. JUnit Test with RestClient.Builder and Mock Exchange

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class OrdersGatewayMockExchangeTest {
    @Test
    void constructsGetRequestAndMapsResponseWithoutNetwork() {
        RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://orders.partner.example");

        MockRestServiceServer mockHttp =
            MockRestServiceServer.bindTo(builder).build();

        mockHttp.expect(requestTo(
                "https://orders.partner.example"
                    + "/v1/orders/ord-42?expand=items"))
            .andExpect(method(HttpMethod.GET))
            .andExpect(header(
                HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE))
            .andExpect(header(
                HttpHeaders.AUTHORIZATION, "Bearer test-token"))
            .andRespond(withSuccess(
                """
                {"id":"ord-42","state":"PAID","amount":"125.50",
                 "currency":"VND","buyer_id":"buyer-7"}
                """,
                MediaType.APPLICATION_JSON));

        PartnerOrdersHttpGateway gateway =
            new PartnerOrdersHttpGateway(
                builder.build(),
                new PartnerOrderMapper(),
                () -> "test-token");

        Order result = gateway.fetch("ord-42");

        assertEquals("ord-42", result.id());
        assertEquals(OrderStatus.PAID, result.status());
        assertEquals("buyer-7", result.buyerId());
        mockHttp.verify();
    }
}
```

This test can catch URI, method, `Accept`, `Authorization`, JSON body, and mapping bugs when executed through Spring converters. However, `MockRestServiceServer` **does not prove** DNS resolution, TCP connection, TLS handshake, proxy, connection pool, actual HTTP/1.1 serialization, or response streaming.

If a REST client is created with a builder and mock binding happens **after** `build()`, the mock server may not attach to the instance you intend to test. Bind to the builder before building, or use a configuration pattern supported by Spring Test.

### 6.2. Mocking HTTP Response Status, Different from Mapper Exception

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

class OrdersGatewayHttpErrorTest {
    @Test
    void maps404AsHttpErrorBeforeDomainMapping() {
        RestClient.Builder builder =
            RestClient.builder().baseUrl(
                "https://orders.partner.example");
        MockRestServiceServer mockHttp =
            MockRestServiceServer.bindTo(builder).build();

        mockHttp.expect(requestTo(
                "https://orders.partner.example"
                    + "/v1/orders/missing?expand=items"))
            .andRespond(withStatus(HttpStatus.NOT_FOUND));

        PartnerOrdersHttpGateway gateway =
            new PartnerOrdersHttpGateway(
                builder.build(),
                new PartnerOrderMapper(),
                () -> "test-token");

        RestClientResponseException ex = assertThrows(
            RestClientResponseException.class,
            () -> gateway.fetch("missing"));

        assertEquals(404, ex.getStatusCode().value());
        mockHttp.verify();
    }
}
```

Here, `404` is tested via HTTP response status, not by constructing an empty `new PartnerOrderDto(...)` and letting the mapper throw an error. The two failure modes are different; if the adapter maps `404` to a domain `OrderNotFoundException`, test that exception type while still constructing an **HTTP 404 response** at the boundary.

### 6.3. @RestClientTest and Spring Boot Test Slices

In Spring Boot 3.2+ applications, `@RestClientTest` can configure a test slice for REST client adapters and supports `MockRestServiceServer` through Spring test auto-configuration. This is useful when you want to use the **Spring Boot context's ObjectMapper, converters, interceptors, and builder customizers**, rather than creating a completely standalone `RestClient.builder()`.

However, regardless of whether a test has `@RestClientTest` or `@SpringBootTest`, if `MockRestServiceServer` intercepts the request at the request factory, there is **still no real HTTP wire exchange**. Annotation names or the number of beans started do not determine whether a test opens a socket.

In a Spring Boot test slice, ensure the partner URL is overridden to a fake endpoint, credentials are test credentials, and no client bean silently calls the Internet due to a different builder/qualifier.

## 7. MockWebServer: Real Local HTTP Server, Requests Go Through a Real Socket

OkHttp's `MockWebServer` provides a listening HTTP server inside the test process. It returns enqueued responses and records actual requests as `RecordedRequest`. When `RestClient` calls `http://127.0.0.1:<ephemeral-port>`, it performs I/O over a **real network transport**, even though everything stays on loopback.

Points to distinguish:

- **Real:** socket, HTTP request line, headers, body encoding, status, response parsing, connector/request factory, some timeout behavior.
- **Simulated:** response content and remote server behavior determined by the test, not the production partner.
- **Not necessarily tested:** TLS, proxy, real DNS, HTTP/2, connection pool saturation, or cloud network paths if using only an HTTP/1.1 loopback server.

### 7.1. Illustrative Maven Dependencies

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>com.squareup.okhttp3</groupId>
    <artifactId>mockwebserver</artifactId>
    <version>4.12.0</version>
    <scope>test</scope>
  </dependency>
</dependencies>
```

This is an example using OkHttp 4.x-style `MockWebServer` API; use a version compatible with your BOM/build and codebase. Do not add HTTP testing libraries to the production classpath just to test a local server. With WebClient, the corresponding reactive dependencies and `reactor-test` (usually from starter-test or explicitly added per project) are required; see section 9.

### 7.2. Testing GET via RestClient to a Real Socket

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class OrdersGatewayRealHttpTest {
    @Test
    void sendsGetAndReadsJsonThroughRealHttpSocket()
            throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {"id":"ord-42","state":"PAID","amount":"125.50",
                 "currency":"VND","buyer_id":"buyer-7"}
                """));
        upstream.start();

        try {
            RestClient client = RestClient.builder()
                .baseUrl(upstream.url("/").toString())
                .build();
            PartnerOrdersHttpGateway gateway =
                new PartnerOrdersHttpGateway(
                    client,
                    new PartnerOrderMapper(),
                    () -> "wire-test-token");

            Order result = gateway.fetch("ord-42");

            assertEquals("ord-42", result.id());
            assertEquals(OrderStatus.PAID, result.status());
            assertEquals(0,
                result.total().amount()
                    .compareTo(new java.math.BigDecimal("125.50")));

            RecordedRequest sent = upstream.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(sent, "Expected HTTP request at test server");
            assertEquals("GET", sent.getMethod());
            assertEquals(
                "/v1/orders/ord-42?expand=items", sent.getPath());
            assertEquals("Bearer wire-test-token",
                sent.getHeader("Authorization"));
            assertEquals("application/json",
                sent.getHeader("Accept"));
            assertEquals(1, upstream.getRequestCount());
        } finally {
            upstream.shutdown();
        }
    }
}
```

Unlike `MockRestServiceServer`, this test will fail if the client cannot open a TCP connection to the local stub or if the transport sends the wrong request-target. It also verifies that the JSON body passes through the real converter. However, `RestClient.builder()` here is the Framework builder; if you want to test Spring Boot customizations, inject the builder from the context and override `baseUrl` to point to MockWebServer instead of replacing the builder with a static builder.

**Do not assert full raw request headers by byte order**: HTTP headers carry no business-significant ordering, and the transport may automatically add `Host`, `User-Agent`, `Content-Length`, and encoding headers. Assert only the fields in the contract.

### 7.3. Testing POST Serialization on the Wire, Not by String Comparison of JSON

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record CreateOrderRequest(BigDecimal amount, String currency) {}

class OrderPostWireTest {
    @Test
    void serializesPostBodyAndContentTypeOverHttp()
            throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.enqueue(new MockResponse().setResponseCode(201));
        upstream.start();

        try {
            RestClient client = RestClient.builder()
                .baseUrl(upstream.url("/").toString())
                .build();

            var response = client.post()
                .uri("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .body(new CreateOrderRequest(
                    new BigDecimal("12.50"), "VND"))
                .retrieve()
                .toBodilessEntity();

            assertEquals(HttpStatus.CREATED, response.getStatusCode());
            RecordedRequest sent = upstream.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("POST", sent.getMethod());
            assertEquals("/v1/orders", sent.getPath());
            assertTrue(sent.getHeader("Content-Type")
                .startsWith("application/json"));

            JsonNode body = new ObjectMapper().readTree(
                sent.getBody().readUtf8());
            assertEquals("VND", body.get("currency").asText());
            assertEquals(0, body.get("amount")
                .decimalValue().compareTo(
                    new BigDecimal("12.50")));
        } finally {
            upstream.shutdown();
        }
    }
}
```

JSON object member order is not meaningful; comparing strings like `{"amount":12.50,"currency":"VND"}` can produce false negatives when the serializer changes property order, whitespace, or number representation. Parse JSON into a tree or DTO and assert the important fields.

For bodies with large streams, multipart, gzip, or chunked transfer, add corresponding tests; a simple JSON POST test does not represent all body publishers.

## 8. When Do You Need WireMock, and When Is MockWebServer Enough?

`MockWebServer` fits tests with sequential request/response flows, `RecordedRequest` assertions, and TCP-level fault injection. `WireMock` fits when you need matching rules by URL, header, body, scenarios/stateful stubs, response templating, and HTTP proxy/recording depending on the configured version/features.

| Criterion | MockRestServiceServer | MockWebServer | WireMock |
| --- | --- | --- | --- |
| Opens real HTTP socket | No | Yes | Yes when running server |
| Spring RestClient/RestTemplate integration | Directly via request factory | Via localhost URL | Via localhost URL |
| Assert request URI/method/headers | Yes | Yes via RecordedRequest | Yes via request verification |
| Assert structured JSON body | Has matchers | Can parse RecordedRequest | Has JSON matchers |
| Complex stubs/scenarios | Limited | Self-written queue/Dispatcher | Supports matching, scenarios |
| Low-level network fault injection | Does not reproduce real socket | SocketPolicy/response delays | Depends on capabilities/version |
| Test TLS, port, transport | No | Yes with HTTPS config | Yes with HTTPS config |
| Verify production upstream contract | Not by itself | Not by itself | Not by itself |

**Choose by purpose**, not by which tool seems "fancier." A mapper unit test should need none of the three; a DNS/TLS test must go through the corresponding network stack; a contract test still requires an independent contract.

### 8.1. Avoid Depending on Request Order When Concurrency Is Nondeterministic

`MockWebServer.enqueue(...)` works well with predictable sequential request flows. If the HTTP client executes multiple calls in parallel, arrival order may vary due to scheduling. In that case:

- Use a `Dispatcher` that routes responses by controlled path/method.
- Assert the set of requests, attempt counts, and request IDs rather than thread ordering.
- Do not rely on `Thread.sleep` expecting request A to arrive before request B.
- Bound the number of requests; set timeouts on `takeRequest` so tests do not hang indefinitely.

For WireMock, matching priority and scenario state also need to be deterministic; do not create stubs with overlapping matchers whose selection order is nondeterministic.

## 9. WebClient: Real HTTP via Reactor Netty, Not Just StepVerifier on a Fake Mono

`WebClient` is a reactive facade; you can use `MockWebServer` to verify that a request is actually sent when subscription happens. `StepVerifier` tests `Mono`/`Flux` signals, but **StepVerifier alone does not prove networking**: if `Mono.just(dto)` is returned by a mock, it is still a test without HTTP.

### 9.1. Testing WebClient with a Local Socket Server

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveOrdersRealHttpTest {
    @Test
    void subscribesAndFetchesThroughActualHttpTransport()
            throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {"id":"ord-42","state":"PAID","amount":"125.50",
                 "currency":"VND","buyer_id":"buyer-7"}
                """));
        upstream.start();

        try {
            WebClient web = WebClient.builder()
                .baseUrl(upstream.url("/").toString())
                .build();
            PartnerOrderMapper mapper = new PartnerOrderMapper();

            Mono<Order> operation = web.get()
                .uri("/v1/orders/{id}", "ord-42")
                .accept(MediaType.APPLICATION_JSON)
                .header("Authorization", "Bearer test-token")
                .retrieve()
                .bodyToMono(PartnerOrderDto.class)
                .map(mapper::toDomain);

            // Not subscribed yet => operation is just a publisher description.
            assertEquals(0, upstream.getRequestCount());

            StepVerifier.create(operation)
                .assertNext(order -> {
                    assertEquals("ord-42", order.id());
                    assertEquals(OrderStatus.PAID, order.status());
                })
                .expectComplete()
                .verify(Duration.ofSeconds(5));

            RecordedRequest sent = upstream.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("GET", sent.getMethod());
            assertEquals("/v1/orders/ord-42", sent.getPath());
            assertEquals("Bearer test-token",
                sent.getHeader("Authorization"));
            assertEquals(1, upstream.getRequestCount());
        } finally {
            upstream.shutdown();
        }
    }
}
```

This test verifies reactive subscription, codec, and HTTP transport over a local socket. It requires `spring-boot-starter-webflux` (or Spring WebFlux + Reactor Netty) and `reactor-test` in test scope. Using plain Framework `WebClient.builder()` does not yet prove customizers/`ObservationRegistry` managed by Boot; for Boot integration tests, inject `WebClient.Builder` from the context and configure the local base URL.

### 9.2. Testing HTTP `503` Error Separately from Decode Errors

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.test.StepVerifier;

// Assume upstream has already enqueued HTTP 503 beforehand.
StepVerifier.create(web.get()
        .uri("/v1/orders/{id}", "ord-42")
        .retrieve()
        .bodyToMono(PartnerOrderDto.class))
    .expectErrorSatisfies(error -> {
        assertInstanceOf(WebClientResponseException.class, error);
        WebClientResponseException http =
            (WebClientResponseException) error;
        assertEquals(503, http.getStatusCode().value());
    })
    .verify(Duration.ofSeconds(5));
```

The snippet above is a **test fragment** using a pre-constructed `web` and an upstream pre-enqueued with `503` in setup; it is not a standalone JUnit test class. With a `200` body containing invalid JSON, the error usually originates in the codec, not a 503 `WebClientResponseException`; write two separate tests and assert the appropriate exception category.

### 9.3. Cancellation and Backpressure

`WebClient` supports cancellation, yet whether `cancel()` stops an in-flight network operation or one that has already received a response depends on the connector, lifecycle, and subscriber. When testing:

1. Have the stub keep the response body incomplete or send a multi-chunk stream.
2. Subscribe and receive partial data.
3. Cancel the subscription.
4. Verify no further signals are emitted and resources are released according to the transport.

Do not claim `dispose()` or `cancel()` always equals an immediate TCP socket close; HTTP/2 multiplexing can cancel a stream while keeping the connection. Test via pool/stream metrics and application behavior instead of asserting only a single exception type.

## 10. JDK HttpClient: Network Tests Still Use the Same Server Stub

Spring is not required to test real HTTP. Java 17 `java.net.http.HttpClient` can send requests to `MockWebServer` on loopback and assert `RecordedRequest`.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class JdkHttpClientRealHttpTest {
    @Test
    void sendsGetWithExpectedHeaderAndStatus()
            throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"ord-42\"}"));
        upstream.start();

        try {
            HttpClient http = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(2))
                .build();

            HttpRequest request = HttpRequest.newBuilder(
                    upstream.url("/v1/orders/ord-42").uri())
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer wire-test-token")
                .GET()
                .build();

            HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertTrue(response.body().contains("ord-42"));

            RecordedRequest sent = upstream.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("/v1/orders/ord-42", sent.getPath());
            assertEquals("Bearer wire-test-token",
                sent.getHeader("Authorization"));
        } finally {
            upstream.shutdown();
        }
    }
}
```

JDK `HttpClient` does not automatically deserialize JSON into a domain DTO; `BodyHandlers.ofString()` only returns a string. If the adapter uses Jackson to parse, test that step separately or through the adapter's test; do not treat `contains("ord-42")` as proof of JSON mapping.

### 10.1. Why Not Use the Real Partner for All Unit Tests?

When tests call the Internet or partner staging directly:

- DNS, network ACLs, proxies, certificates, and rate limits can make tests unstable.
- Data changes and account/token states expire.
- Side effects of POST/PUT/DELETE can pollute the environment.
- Tests struggle to reproduce rare faults such as a reset right after the request body finishes sending.
- Parallel CI runs can increase cost or exceed quotas.

A local server stub enables testing **transport behavior without depending on partner availability**. Contract/E2E tests should be separated into their own suite, using test accounts with clear owners and rate budgets.

## 11. HTTP Status and JSON Must Be Tested Across the Right Boundary

A common anti-pattern:

```java
// Not a test for HTTP 404 handling:
PartnerOrderDto dto = new PartnerOrderDto(
    null, null, null, null, null);
assertThrows(IllegalArgumentException.class,
    () -> mapper.toDomain(dto));
```

The code above only checks an invalid DTO. To test HTTP `404`, you need:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"type":"about:blank","title":"Not Found","status":404}
```

and then have **the actual client read this response** via `MockRestServiceServer` or `MockWebServer`. Only when status handling has executed can you assert a domain `NotFound` or `RestClientResponseException` matching the contract.

### 11.1. Four Error Types Commonly Mixed Up

| Type | Triggering input | Possible exception/signal | Proper test |
| --- | --- | --- | --- |
| HTTP status error | `404/429/503` response | `RestClientResponseException` / `WebClientResponseException` or domain-mapped error | Server stub returns status |
| JSON decoder error | `200` response, invalid JSON body | Jackson/codec exception, possibly wrapped | Server stub returns invalid body + `application/json` |
| Domain validation error | Valid JSON, but unknown state or null amount | `IllegalArgumentException` or custom mapper error | Pure mapper test, or end-to-end HTTP integration |
| Transport error | No response, TCP refused/timeout/TLS fail | `IOException`, `ResourceAccessException`, `WebClientRequestException` depending on transport | Real-socket fault setup |

Do not force every error into `500` or just assert `Exception.class`: tests pass easily while misclassifying errors, hurting retries and monitoring.

### 11.2. Content-Type and Body Semantics

A `200` response with `Content-Type: text/plain` whose body looks like JSON does not mean Spring converters are required to deserialize it into a DTO. When building stubs, test these cases:

- Exact `application/json`.
- `application/problem+json` for error responses per contract.
- Missing `Content-Type`.
- `text/plain` even when the body looks like JSON.
- `204 No Content` or `HEAD` with no body.
- Empty `200` body vs. JSON literal `null`.
- Truncated/malformed UTF-8 or wrong body length.

**Do not arbitrarily force JSON parsing** if the server reports a different Content-Type disallowed by the contract; doing so can mask upstream drift or unexpected behavior.

### 11.3. Header Case, Repeated Headers, and Redirects

HTTP header names are case-insensitive. `Set-Cookie` can appear multiple times and must not be blindly joined with commas; `Retry-After` can be delta-seconds or an HTTP-date; `Location` can be relative or change origin.

HTTP socket tests help verify that the adapter sees the right headers, yet security rules still need explicit design: do not copy Bearer tokens/Cookies to an unfamiliar origin on redirect. For clients carrying credentials, disable automatic redirects and test per-hop target validation.

## 12. Testing Timeouts, Retries, and Network Faults: Cannot Be Replaced by Mapper Tests

A mapper unit test running in a few microseconds cannot reproduce a connect timeout or socket reset. To test network behavior, you need to control **server behavior and client timeout policy** over a real transport or an appropriate network fault proxy.

### 12.1. Scenarios Worth Testing

| Scenario | Stub setup | Assertion |
| --- | --- | --- |
| Connection refused | Connect to a local port with no listener under controlled setup | Transport error occurs, no fabricated HTTP status |
| Delay before response headers | `MockResponse.setHeadersDelay(...)` | Overall/request deadline and appropriate exception |
| Body delay after headers | `setBodyDelay(...)`, streaming/throttle | Read/body deadline, resources not held forever |
| Socket disconnect before request | `SocketPolicy.DISCONNECT_AT_START` | Transport error, not turned into `404` |
| Disconnect after request body sent | Appropriate SocketPolicy/dispatcher | Mutation outcome may be unknown; do not blindly retry |
| HTTP `429` + `Retry-After` | Enqueue 429 then 200 | Retry governed by policy, not automatic for all methods |
| HTTP `503` then `200` | Enqueue statuses in sequence | Bounded attempts, backoff, and final outcome |
| HTTP `404` | Enqueue 404 | Do not retry 404 unless policy has a reason |
| Oversized response | Large body/stream | Body-size cap and cleanup |
| Slow chunked stream | Throttle body | Streaming resources/cancellation |
| HTTPS → HTTP redirect | HTTPS stub + HTTP target | Block downgrade/credential leak |

`SocketPolicy` and delay APIs depend on the MockWebServer version; tests should only rely on behavior actually supported by the transport and MockWebServer version. Do not claim a test with `setHeadersDelay` verified **connect timeout**: the TCP connection may already have succeeded, and the client is only waiting for response headers.

### 12.2. JDK HttpClient Request Timeout vs. Connect Timeout

```java
HttpClient http = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(1))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest req = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(3))
    .GET()
    .build();
```

`connectTimeout` bounds the connection establishment phase (when applicable); `HttpRequest.timeout` bounds the request according to JDK semantics. A local MockWebServer that delays headers is typically suitable for testing request timeout, **not proving connect timeout**. To test connect timeout reliably, use a controlled network path/proxy or connect-layer fault injection; do not rely on an "unresponsive" Internet address because CI environments may return different errors.

### 12.3. Retries: Verify the Actual Number of Requests Sent

A proper retry test does not just assert the final `200` result. It must assert:

- The upstream stub receives the exact expected number of attempts (`getRequestCount()` or recorded requests).
- Important headers and the idempotency key remain intact across retries.
- Permanent errors or policy errors are not retried.
- Backoff is bounded and the total deadline is not exceeded indefinitely.
- No duplicate side effects for POST/PUT/PATCH when the outcome is uncertain.
- No double-retrying across two different layers causing amplification (client, SDK, Spring Retry, Resilience4j).

For example, if `GET` is allowed to retry `503` once: enqueue `503` then `200`, invoke the operation once, expect a successful result and **two** requests at the stub. If the implementation does not promise retries inside the adapter, the test should assert only one request and leave the separate retry layer to be tested independently.

**Do not use `Thread.sleep` with exact millisecond timings to prove backoff.** Prefer an injected scheduler/clock/fake sleeper for retry policy unit tests; use a few integration tests over real HTTP to verify plumbing.

## 13. Real Fault Injection Example: Server Delays Response Headers

The test below uses JDK `HttpClient`, a local socket, and `MockWebServer` to check **request timeout**, not the mapper. The server accepts the connection and waits before returning response headers:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class JdkRequestTimeoutRealHttpTest {
    @Test
    void timesOutWhenLocalServerDelaysResponseHeaders()
            throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.enqueue(new MockResponse()
            .setHeadersDelay(3, TimeUnit.SECONDS)
            .setResponseCode(200)
            .setBody("too slow"));
        upstream.start();

        try {
            HttpClient http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    upstream.url("/slow").uri())
                .timeout(Duration.ofMillis(400))
                .GET()
                .build();

            assertThrows(HttpTimeoutException.class,
                () -> http.send(
                    request, HttpResponse.BodyHandlers.ofString()));
        } finally {
            upstream.shutdown();
        }
    }
}
```

The test intentionally sets the delay much larger than the deadline to reduce flakiness. Even so, overloaded CI environments can cause timing anomalies; if you need to verify exact backoff/deadline budgets, use fake clock/scheduler unit tests rather than trying to prove absolute milliseconds over the network. Some HTTP transports wrap timeouts in different exceptions; assert the exception type for **the transport you are using**, rather than copying `HttpTimeoutException` directly to Spring `WebClient`.

### 13.1. Timeouts Must Not Mask Mapping Errors

Never catch every `Exception` from a gateway and return `new Order("", CREATED, ...)` to "keep the system running." Doing so tricks the caller into thinking the request succeeded and may cache fake results. Instead:

- Mapping error → detect contract drift/data quality issues.
- HTTP status error → status-aware error mapping.
- Transport timeout → transient/unknown outcome depending on the operation.
- Authentication error → check token/scope, do not retry blindly.
- Validation error → reject invalid data.

Separating tests by error taxonomy helps retry policies and circuit breakers make the right decisions.

## 14. Testing HTTPS, Proxy, and Security: Local HTTP Is Not Enough

A request succeeding over HTTP loopback does not prove production uses HTTPS/proxy safely. HTTPS requires TLS handshake, certificate chain, hostname verification, and possibly client authentication; proxies require testing a real HTTP forward proxy or `CONNECT` tunneling.

### 14.1. Security Matrix Beyond the Mapper

| Requirement | Appropriate test | What to avoid |
| --- | --- | --- |
| TLS trust chain | HTTPS test server with certificate signed by a test CA | Trust-all `X509TrustManager` |
| Hostname verification | Server certificate with matching/mismatching SAN for hostname | Disabling hostname verifier to make tests pass |
| mTLS client auth | HTTPS origin requiring client cert, scoped test SSLContext | Using production private keys in CI |
| HTTP proxy | Proxy stub recording absolute-form request-target | Treating mock exchange as a proxy test |
| HTTPS via HTTP proxy | Proxy stub recording `CONNECT host:port`; full tunnel if needed | Treating `CONNECT 200` as the API response |
| Cross-origin redirect | Two servers/ports, assert unfamiliar host does not receive `Authorization` | Copying old headers to the new URL |
| Signed URL | Host allowlist, redact URL query/logs | Writing raw signed URLs into test reports |
| SSRF prevention | User-controlled URL, redirects to loopback/private/metadata addresses rejected by policy | Checking only `startsWith("https://trusted")` |
| Cookie sharing | Two principals/hosts/ports, cookie jar isolation | Using a single global cookie store across all tenants |

Use a **dedicated test CA and certificates for the suite**, and never disable TLS verification in tests and treat that as verifying trust policy. A local HTTP test that does not open TLS cannot verify handshakes or certificate rejection; a test title like `"httpsClientTest"` is no substitute for a real handshake.

### 14.2. Verify Secret Headers Reach Only the Right Place

When testing redirects or proxies, inspect `RecordedRequest` on **both servers**: source receives the proper Authorization; destination outside the allowlist receives no request or no credentials (per policy). Do not merely assert that an exception was thrown, because the secret might have been sent **before** the app threw the exception.

For requests with multiple sensitive headers, use a checklist:

- `Authorization`, `Proxy-Authorization`, `Cookie`.
- `X-Api-Key` or custom token headers.
- HMAC signatures, idempotency keys, and tenant metadata.
- `traceparent`/`baggage` if the application has a propagation policy.

Never dump `RecordedRequest.getHeaders()` in full into CI logs when it contains reusable test credentials or real secrets; assertions should read individual headers and emit redacted failure messages.

## 15. Keeping Tests Independent, Repeatable, and Leak-Free

### 15.1. Allocate Dynamic Ports, Do Not Hardcode Fixed Ports

Calling `MockWebServer.start()` with no arguments picks an available port on loopback. Pass `server.url("/")` into the client. Never hardcode `http://localhost:8080` across tests running in parallel; if the port is already occupied by another service, tests can fail or worse, call a real process by mistake.

### 15.2. Startup, Enqueue, Execute, Assert, Shutdown

A basic socket test should follow this lifecycle:

```text
Create local stub
  -> Configure responses/dispatcher
  -> Start on ephemeral port
  -> Build actual HTTP client with stub base URL
  -> Invoke operation
  -> Assert domain result and recorded wire request
  -> Close response body / cancel stream if applicable
  -> Shutdown server in finally
```

`MockRestServiceServer` does not need socket shutdown because there is no socket server; you still must call `verify()` to check that expected requests were made.

### 15.3. Do Not Use `Thread.sleep` to Wait for Requests

With `MockWebServer`, use `takeRequest(timeout, TimeUnit)` and `assertNotNull`. With reactive streams, use `StepVerifier.verify(Duration)`; with asynchronous JDK calls, use `CompletableFuture.orTimeout(...)` or an appropriate test deadline. These mechanisms have bounded wait times and fail clearly instead of hanging CI indefinitely.

### 15.4. Do Not Share Mutable State Between Tests

- Do not share a `MockWebServer` without resetting its dispatcher/queue between tests unless there is clear lifecycle isolation.
- Do not reuse a cookie jar or auth token state from tenant A for tenant B.
- Do not mutate global `System.setProperty("http.proxyHost", ...)` in parallel tests.
- Do not rely on test execution order (`@Order`) to pass data.
- Do not hold a shared mutable `RestClient.Builder` and swap its base URL across concurrent tests.
- Do not hardcode current dates/times or expiring tokens; use a fake clock/credentials.

### 15.5. Response Body Management and Connection Reuse

With streaming `WebClient`, JDK `BodyHandlers.ofInputStream()`, or OkHttp `ResponseBody`, callers must consume or close/cancel per the API. Forgetting to close streams can exhaust the connection pool under load tests. Add resource cleanup assertions whenever a use case involves streaming/cancellation; a simple GET `String` test does not adequately detect memory/connection leaks.

### 15.6. Use Synthetic Data Only

Fixtures must not contain production access tokens, API keys, session cookies, real PII, payment details, or valid signed URLs. Use fake test secrets, dedicated test CAs/keypairs, and synthetic IDs. Forbid printing secrets into failure output when tests fail; build logs and CI artifacts can be widely shared.

## 16. Contract Tests, Schemas, and Testing Against Real Upstreams

Even when a `MockWebServer` test is thorough, it only returns **fixtures defined by the team itself**. If the partner changes its contract and fixtures are not updated, tests stay green. That is the gap **contract verification** addresses.

### 16.1. Three Levels of Contract Verification

| Level | Implementation | What it verifies |
| --- | --- | --- |
| Consumer fixture/schema test | Validated JSON samples, JSON Schema/OpenAPI examples | Client parsing/mapping matches the agreed contract |
| Consumer-driven contract test | Pact or similar tool, provider verification | Provider still fulfills the interactions the consumer expects |
| Provider sandbox/E2E test | Calling authorized sandbox/staging with test account | Real upstream routing, auth, deployment, and behavior |

No tool automatically replaces contract synchronization. Nor should a team declare "contract tests pass" just because it wrote mock responses matching its own code without provider verification.

### 16.2. Do Not Turn PR CI Into an Internet Experiment

Tests that run on every PR should:

- Require no DNS/Internet.
- Require no real partner secrets.
- Create no external side effects.
- Run in parallel, with deadlines and cleanup.

Provider sandbox/E2E tests run on a schedule, after contract changes, or at a release gate with clear ownership. If an upstream sandbox is unstable, it should not unnecessarily block every mapper unit test and PR; importantly, **do not hide failures of the external suite** when it is a release requirement.

### 16.3. Schema Validation Does Not Replace Business Rules

A JSON Schema can check that `id` is a string and `amount` is a number, yet it does not know whether `PAID` is compatible with the current business state, whether the currency is accepted, whether total is non-negative, or which tenant owns the data. Pure mapper/domain tests and authorization checks in adapters/services are still required.

## 17. Layering Test Suites in CI/CD

Suggestion:

| Suite | When to run | Main focus | Speed/failure area |
| --- | --- | --- | --- |
| Mapper + domain unit tests | Every commit/PR | DTO/domain conversion, invariants | Very fast, no I/O |
| JSON serialization tests | Every commit/PR | Jackson annotations, codec config | Fast, no I/O |
| Spring mocked exchange tests | Every PR | Headers, URI, status handling | Fast, no socket |
| Local real HTTP socket tests | Every PR; reasonable count | Actual request/response, codec, errors | Fast to medium |
| Fault-injection/network tests | PR or nightly depending on cost | Timeouts, resets, retries, cancellation, TLS | Medium, watch flakiness |
| Consumer/provider contract tests | CI contract stage, release gate | Consumer/provider consistency | Depends on provider verifier |
| Upstream staging E2E | Release gate or scheduled | Auth, routing, real integration behavior | Slow, external environment |
| Load/soak tests | Dedicated/periodic | Pool, concurrency, resource leaks | High cost |

This is a layering approach to catch errors at the closest layer, not a fixed test count quota. A system with financial/mTLS integrations may need more real-socket fault tests than an API reading a public catalog.

### 17.1. Use Tags/Naming to Avoid Misunderstanding Tests

Example convention:

```text
PartnerOrderMapperTest          # pure mapping unit
PartnerOrderJsonTest            # codec unit
OrdersGatewayMockExchangeTest   # Spring request-factory mock
OrdersGatewayRealHttpTest       # real local HTTP socket
ReactiveOrdersRealHttpTest      # reactive + real HTTP
OrdersProviderContractTest      # provider contract verification
OrdersSandboxE2ETest            # approved partner sandbox
```

A test name reflecting its **boundary** matters more than a generic `"integration"` label. In JUnit 5, you can use `@Tag("unit")`, `@Tag("http-local")`, `@Tag("contract")`, `@Tag("external")`, `@Tag("slow")` to configure Maven Surefire/Failsafe or Gradle test suites per pipeline.

### 17.2. Coverage by Requirements, Not Just Code Percentage

A mapper with 100% line coverage that does not test unknown enums/nulls/precision can still fail in production. An HTTP adapter with 100% line coverage achieved by mocking the gateway still does not prove request-target, headers, or timeouts. Evaluate against a **behavioral coverage matrix**:

- Correct domain data metrics.
- JSON codec matches wire format.
- URI/method/query/header match contract.
- Clear status/error taxonomy.
- Correct timeout/retry/budget/cancel behavior.
- TLS/proxy/security boundaries where applicable.
- Consumer/provider contract verified.

## 18. Playbook: Mapper Tests Are Green, Yet Production Integration Fails

Assume after deployment, `PartnerOrdersHttpGateway.fetch("ord-42")` throws `RestClientException`, while all mapper unit tests pass.

### Step 1. Identify the Layer Where It Occurs

Do not change the mapper immediately. From the exception and redacted response metadata, determine whether the failure happened at:

1. URI/HTTP request construction.
2. DNS/TCP/proxy/TLS connection.
3. HTTP response status/error handling.
4. Content-Type/JSON deserialization.
5. Domain mapping/validation.
6. Retry/backoff/deadline or resource cleanup.

**Observation order matters.** If there is no HTTP response yet, fixing `@JsonProperty` will not solve connection refusal. If the response is `200` and JSON parsing fails, increasing connect timeout will not fix a wire schema mismatch.

### Step 2. Reproduce at the Closest Layer to the Failure

| Symptom | Test to add |
| --- | --- |
| `buyerId` is null even though JSON has `buyer_id` | Independent JSON codec test |
| DTO is right but `OrderStatus` is wrong | Mapper unit test |
| Partner returns `404` instead of `200` | Mock exchange + local HTTP request assertion |
| Missing Authorization | Mock exchange and `RecordedRequest` over socket |
| Wrong `Content-Type` | HTTP response stub with wrong header |
| DNS/TLS/proxy failure | Transport-specific fault test |
| Duplicate POST after retry | Real socket attempts + idempotency policy test |
| Timeout only when downloading large body | Streaming/body timeout + cleanup test |
| Works locally, fails behind corporate proxy | Proxy integration/egress environment test |

Do not start with E2E calls to production when a local fixture or socket stub suffices to reproduce; equally, do not use a mapper unit test to "verify a fix" for a network bug.

### Step 3. Verify the Client Actually Running

A Spring Boot application may inject a `RestClient` configured with timeouts, auth, TLS, Micrometer, and proxy; yet the test creates a fresh `RestClient.builder()`, bypassing production configuration. When that happens, the test does not reflect the actual instance.

For changes in:

- `ClientHttpRequestFactory`/Apache HC5/JDK HttpClient.
- Reactor Netty connector/connection pool.
- HTTP proxy selector.
- SSLContext/truststore/mTLS.
- Interceptor/ExchangeFilterFunction/Auth token provider.
- ObservationRegistry/tracing.

have at least one **Spring context integration test** that obtains the configured bean/builder, overrides the URL to a local stub, and checks the actual request/response. Pure mapper tests should still run independently without booting the whole context.

### Step 4. Inspect the Actual Request at the Stub

Take `RecordedRequest` and compare it against the contract:

- HTTP method and path.
- Query param names, repeated params, encoding, and default values.
- Properly scoped Authorization; do not log tokens.
- Content negotiation (`Accept`, `Content-Type`).
- Correlation/idempotency headers if required by contract.
- JSON body and charset.
- Retry/request count and redirect target.

Do not compare only exception messages. A test that knows "status 404" without checking the request path can miss the root cause: the client encoded `ord/42` into a different segment.

### Step 5. Check the Real HTTP Path

If local HTTP stubs pass while production fails:

1. Compare hostname/scheme/port, DNS, and proxy route.
2. Check TLS chain, SNI, mTLS, corporate interception.
3. Check HTTP version/ALPN, max body, compression, and transfer encoding.
4. Check timeout budget, pool saturation, and retries.
5. Check actual partner contract/sandbox responses (authorized).
6. Compare traces/metrics between adapter and transport, without logging raw secrets.

Only after identifying the gap between the test environment and production should you expand the fixtures or network test harness.

### Step 6. Lock Down Regressions at the Right Layer

If the bug was a missing annotation on `buyer_id`, add a **JSON codec test**. If the bug was the mapper misinterpreting `PAID`, add a **pure mapper test**. If the bug was missing `Authorization`, add an **HTTP request assertion**. If the bug was retrying after `503` causing two payments, add a **network attempts + idempotency test**. One bug may require tests at multiple layers, but each test should have its own focused purpose to aid diagnosis when it fails.

## 19. Common Mistakes

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Mocking `PartnerOrderDto`, calling mapper, and calling it an "API test" | Never touches HTTP contract | Label clearly as mapper unit; add HTTP boundary tests |
| Mocking `RestClient` to return a successful DTO | Does not check converter/URI/headers | Use `MockRestServiceServer` or local socket |
| Having `@SpringBootTest` and assuming all HTTP is real | Requests may be mocked at the factory | Verify whether a listening port/TCP exchange exists |
| Calling production partner in tests to be "most realistic" | Flaky, side effects, secret/rate-limit risks | Loopback stub for CI; E2E sandbox in separate suite |
| Generating JSON fixtures with the serializer under test | Both sides can share the same wrong schema | Independent contract fixtures |
| Asserting only `200` | Mapper/response body may be wrong | Assert domain invariants and wire requests |
| Asserting only `notNull` on domain object | Wrong enum/money/ID still passes | Assert key fields |
| Comparing raw JSON strings character-by-character | Fails when property order/whitespace changes | Parse JSON tree/DTO |
| Using `double` for monetary values | Precision loss | `BigDecimal` + decimal tests |
| Converting `404` into a null DTO and testing the mapper | Does not test HTTP status behavior | Stub returns real HTTP 404 |
| Having `MockRestServiceServer` test TLS | No handshake/socket | HTTPS stub + test CA |
| Calling `StepVerifier` on `Mono.just(dto)` and calling it HTTP integration | No network | WebClient to local server and `RecordedRequest` |
| Treating loopback socket as partner E2E | Does not prove the real provider follows contract | Contract verification/sandbox tests |
| Treating `setHeadersDelay` as connect timeout | TCP connect already completed | Test request/read timeout separately |
| Asserting timeout at an exact millisecond count | Flaky under high CI load | Bounded deadline and fake clock for policy |
| `Thread.sleep` to wait for async requests | Races, flakiness, slow tests | `takeRequest(timeout)` / `StepVerifier.verify(Duration)` |
| Sharing fixed `localhost:8080` across tests | Port collisions/calling wrong service | Ephemeral port and per-test stub |
| Enqueuing the wrong number of stub requests | Hanging tests or wrong order on retries | Assert request count, use appropriate dispatcher |
| Enabling trust-all TLS in tests | Hides certificate validation bugs | Test CA + proper cert validation |
| Not shutting down servers/cancelling streams | Socket/thread/resource leaks | `finally` / lifecycle cleanup |
| Using production API keys or PII in tests | Exposed via CI logs/fixtures | Synthetic credentials and fake data |
| Testing only the first request, not retries | Retries may alter headers/body/token | Assert every attempt on the wire |
| Asserting an overly broad exception class | Misclassifications still pass | Assert intentional status/error category |
| Not testing URI encoding/query arrays | Wrong resource gets called | Assert `RecordedRequest.getPath()` |
| Replacing builder in test with a fresh static builder | Bypasses Boot configuration | Inject real builder/bean in integration tests |
| Sharing mutable cookie/token/clock state across tests | Races and cross-test contamination | Per-test isolated dependencies |
| Testing HTTP/1.1 and assuming HTTP/2 multiplexing is fine | Different transport semantics | Add targeted HTTP/2/concurrency tests |

## 20. Practice Exercises with Answers

**Scenario 1.** A `PartnerOrderMapper` unit test with `new PartnerOrderDto("42","PAID",...)` passes. Does this tell you whether the HTTP client attaches the right `Authorization`?

**Answer:** No. The mapper never sees headers. Use `MockRestServiceServer` or a real HTTP stub to assert `RecordedRequest.getHeader("Authorization")`.

**Scenario 2.** A test uses `MockRestServiceServer.bindTo(builder)` and `mockHttp.verify()`. Does it make a TCP call to `orders.partner.example`?

**Answer:** No. MockRestServiceServer intercepts the request at the Spring request-factory boundary. It tests request construction/status/codec, not transport sockets, DNS, or TLS.

**Scenario 3.** A test starts `MockWebServer` on an ephemeral port and `RestClient` sends a request to `127.0.0.1`. Is this real HTTP? Is it the real production upstream?

**Answer:** There is a real HTTP exchange over a real socket; the upstream is still a **local stub**, not the production partner. It tests the transport boundary with controlled data, without proving the provider contract is implemented correctly.

**Scenario 4.** You compare `ObjectMapper.writeValueAsString(dto)` against JSON read back by that same `ObjectMapper`. Why is that insufficient?

**Answer:** Serializer and deserializer may both use the wrong naming convention compared to the partner. You need independent JSON fixtures from the API contract and explicit assertions on field names/types.

**Scenario 5.** The mapping unit test takes `PAID` and returns `OrderStatus.PAID` properly. Yet production receives `text/plain` even though the body looks like JSON. Which kind of test is needed?

**Answer:** An HTTP exchange/socket test with real `Content-Type` and converter configuration. Mapper unit tests cannot detect `Content-Type` mismatches.

**Scenario 6.** You need to test that `RestClient` throws `OrderNotFoundException` when the partner returns 404. What is the right test input?

**Answer:** Stub an HTTP 404 at the boundary. Do not substitute a null DTO. Assert the exception mapping along with the proper request URL/headers.

**Scenario 7.** A `Mono<Order>` has not been subscribed to yet. Does the upstream receive an HTTP request?

**Answer:** In a typical WebClient reactive chain, no. `StepVerifier`/a subscriber triggers the exchange; verify `upstream.getRequestCount()` before and after subscription.

**Scenario 8.** A test sets `setHeadersDelay(3s)` and a client timeout of 400ms. Does this prove a 400ms connect timeout?

**Answer:** No. TCP connect may already have succeeded; the test is checking the request/response wait deadline, not specifically the connect phase.

**Scenario 9.** A team uses `assertEquals("{\"amount\":12.50,\"currency\":\"VND\"}", rawBody)`. Why is this bad?

**Answer:** JSON property order and whitespace are not meaningful. Use a JSON tree/DTO and assert the numeric amount, currency, and contract fields.

**Scenario 10.** A GET request gets `503` once and then `200`, and the adapter retries once. Is asserting only the final successful domain result enough?

**Answer:** Not yet. Assert that the stub received two requests with the correct URI/headers/idempotency context and retry budget; otherwise, tests can miss retry storms or improper retries.

**Scenario 11.** Local HTTP tests pass, yet production hits `PKIX path building failed`. Is the mapper buggy?

**Answer:** There is no evidence of a mapper bug. You need HTTPS tests with a test CA/chain/SNI and truststore checks, without enabling trust-all.

**Scenario 12.** A `@SpringBootTest` builds its own `RestClient` using `RestClient.create()`, while the production bean uses the auto-configured builder. Does this test verify the production transport configuration?

**Answer:** Unlikely. The test must obtain the actual bean/builder from the context and override the base URL, rather than replacing the whole client implementation differently.

**Scenario 13.** The partner changes response `state=PAID` to `state=SETTLED`. Old stubs still return PAID and CI stays green. What type of test is missing?

**Answer:** Contract verification with the provider or sandbox E2E/schema monitoring. Local fixtures alone do not detect provider drift.

**Scenario 14.** Two network tests share the same server and queued responses. When run in parallel, test A's request gets B's response. How do you fix this?

**Answer:** Give each test its own independent stub/ephemeral port or a deterministic `Dispatcher`, rather than relying on enqueue order across threads.

## 21. Production HTTP Client Adoption Checklist

### Mapping and JSON

- [ ] Pure Java mapper is separated from the HTTP adapter and has tests needing no Spring context.
- [ ] Mapping unit tests assert all key domain fields/invariants, not just non-null objects.
- [ ] Numeric/`BigDecimal`, null/missing, unknown enums, Unicode, and validation failures are covered.
- [ ] JSON fixtures are independent of production serializers and reflect the partner's naming/type contract.
- [ ] Jackson annotations/naming modules/custom time settings are tested with the actual `ObjectMapper`/codec.
- [ ] JSON decoding errors, domain mapping errors, and HTTP status errors are distinguished.

### HTTP Request/Response

- [ ] Mock-exchange tests cover method, URI, query params, header scope, body serialization, and status mapping.
- [ ] Spring `MockRestServiceServer` tests are honestly described as **not opening sockets**.
- [ ] At least one local real-socket test uses the real client/request factory/connector.
- [ ] Local HTTP stubs use ephemeral ports, explicit response fixtures, and cleanup in `finally`.
- [ ] `RecordedRequest` checks request-line/path/query/Authorization/Accept/Content-Type appropriately.
- [ ] Request body tests compare structural JSON rather than raw strings.
- [ ] Tests cover `200/201/204/404/409/429/503` according to the partner's actual contract.
- [ ] Tests cover missing/invalid `Content-Type`, malformed/empty JSON, and oversized/streamed bodies where applicable.
- [ ] Cross-origin redirects do not leak secrets, and URI/host allowlists are enforced.

### Network, Reliability, Security

- [ ] Tests distinguish connect timeout, request/read timeout, and overall logical deadline.
- [ ] Controlled tests cover delay, reset, cancellation, and reconnect where the use case requires.
- [ ] Retry tests assert **actual attempt count**, preserve idempotency keys, and enforce bounded budgets.
- [ ] Real HTTPS tests verify certificate/hostname/mTLS with a test CA; no trust-all.
- [ ] Proxy `CONNECT` and route selection are tested separately if deployment uses a proxy.
- [ ] Streaming responses are consumed/closed/cancelled to avoid leaking connections.
- [ ] Tests do not share mutable tokens/cookies/proxies/global system properties outside controlled policies.
- [ ] PR suites make no external Internet/production calls; no real credentials or PII.

### CI and Contracts

- [ ] Suites are clearly categorized: mapping unit, codec, mock exchange, local socket, contract, sandbox E2E, load.
- [ ] Spring context tests obtain the actual Boot-managed HTTP client bean/builder.
- [ ] Tests do not rely on fixed ports, thread ordering, `Thread.sleep`, or external networks.
- [ ] Async/reactive tests have wait timeouts and resource cleanup.
- [ ] Consumer/provider contracts are verified at the appropriate stage; do not rely solely on consumer-authored fixtures.
- [ ] Test names and failure messages reflect the exact boundary for fast diagnosis.
- [ ] Logs/test reports redact Authorization, cookies, API keys, signed URLs, and PII.
- [ ] Regression tests are added at the layer closest to the root cause when fixing bugs.

## 22. Self-Check Before Concluding Tests "Cover HTTP"

When reading a test named `OrdersIntegrationTest`, ask yourself:

1. Is the input a **DTO object**, a **JSON string**, a **mocked framework response**, or **HTTP bytes over a socket**?
2. Is there code creating a listening server and pointing the client at that port?
3. Did the request go through the transport run in production or was it mocked at the request factory?
4. Is there a `RecordedRequest` or equivalent mechanism capturing the **actual request**?
5. Does the test assert method, path, query, headers, body, status, and errors per contract?
6. Does the test prove mapper/domain invariants independently, or only assert HTTP status?
7. If the test stubs the upstream, how has the contract fixture been verified against the provider?
8. Which network/TLS/proxy errors have been simulated, and which remain outside coverage?

Answering these eight questions clearly helps teams avoid two extremes: **"green mapper tests mean API integration is safe"** and **"opening an HTTP socket means all mapping/business rules are right."**

**Takeaway:** **Mapping unit tests** prove DTO/domain transformation rules; **JSON codec tests** prove wire representations can be parsed/serialized; **mock HTTP-exchange tests** prove Spring clients build requests and handle responses at the framework level; **local HTTP tests** prove the client actually goes over a socket to a stub, not the production partner. Choose the right layer for each failure mode, assert both **domain results** and **actual HTTP requests** when needed, and use independent contract/E2E tests to verify compatibility with upstreams. Do not replace real HTTP tests with mapper mocks, nor drop unit mapping tests just because you have MockWebServer.
