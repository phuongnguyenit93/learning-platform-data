# Naming Strategy, Content Negotiation, and Encoding

An API can work properly when a developer invokes a Java service directly, yet fail once data crosses HTTP: the client sends `customer_name` while the Java DTO expects `customerName`, the server returns JSON even though the client only accepts XML, or the string `"Đặng Thị Ánh"` gets corrupted in transit across request, response, and database. These are **data contract failures at integration boundaries**, not necessarily bugs in business algorithms.

In the **Data and Contracts** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, this lesson brings together three aspects that must be designed and tested together:

1. **Naming strategy:** field-naming conventions in the JSON contract and how they map to Java models, database columns, or other system data.
2. **Content negotiation:** how client and server agree on request/response data types via `Content-Type`, `Accept`, media types, wildcards, and quality factors.
3. **Encoding:** how Unicode characters, JSON bytes, URL paths, queries, and form parameters are encoded, decoded, and preserved across layers.

The module focuses on testing real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, and transactions in CI. Therefore, this article not only describes Jackson/Spring MVC annotations, but also provides **assertions at the right boundaries**: HTTP request → DTO → service → database → HTTP response.

## 1. Three Contract Layers on the Same Path

Consider an order creation API with the request body:

```http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "customer_name": "Nguyễn Thị Ánh",
  "product_code": "sach-tieng-viet",
  "quantity": 2
}
```

Server responds:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/orders/9f15d2c3-0713-4dcf-8ce0-601f45987f0b

{
  "order_id": "9f15d2c3-0713-4dcf-8ce0-601f45987f0b",
  "customer_name": "Nguyễn Thị Ánh",
  "product_code": "sach-tieng-viet",
  "quantity": 2
}
```

As a request passes through the system:

```mermaid
flowchart LR
    CLIENT["HTTP client"] --> HEADERS["Method / URI / headers"]
    HEADERS --> MVC["Spring MVC routing"]
    MVC --> CONVERTER["Jackson JSON converter"]
    CONVERTER --> DTO["Java DTO: customerName"]
    DTO --> SERVICE["OrderService"]
    SERVICE --> REPO["Repository / SQL"]
    REPO --> PG[("PostgreSQL: customer_name")]
    SERVICE --> RESPONSE["Response DTO"]
    RESPONSE --> JSON["JSON serialization + UTF-8"]
    JSON --> CLIENT
```

| Layer | Illustrative Value | Contract to Protect |
|---|---|---|
| HTTP request media type | `Content-Type: application/json` | Server knows how to parse the incoming body |
| HTTP response preference | `Accept: application/json` | Server offers a representation accepted by client |
| JSON field name | `customer_name` | Client/server agree on public field names |
| Java property | `customerName` | Application code keeps idiomatic internal naming |
| Database column | `customer_name` | ORM/SQL maps to the migrated column accurately |
| Unicode text | `Nguyễn Thị Ánh` | Character values are preserved per contract |
| Resource URI | `/api/v1/orders/{uuid}` | ID/path are encoded and decoded per rules |

**Critical distinction:** looking textually identical does not merge these layers into one. That JSON and the database both use `customer_name` is merely a design choice; they have **separate contracts**, separate lifecycles, and separate mapping mechanisms.

## 2. Naming Strategy: Wire Field Names Are Part of the API Contract

**Naming strategy** determines how programming-language property names are represented externally.

| Java Property | camelCase JSON | snake_case JSON | kebab-case JSON |
|---|---|---|---|
| `customerName` | `customerName` | `customer_name` | `customer-name` |
| `orderId` | `orderId` | `order_id` | `order-id` |
| `createdAt` | `createdAt` | `created_at` | `created-at` |
| `productCode` | `productCode` | `product_code` | `product-code` |

All of these can be valid if client and server agree. There is no rule that REST APIs **must always** use snake_case, nor that Java field names **must match** JSON field names.

Several principles:

- Pick a consistent convention for the public API, favoring ecosystem norms and published contracts.
- Keep business logic independent of wire-format names; use DTOs/mappers when needed.
- Never rename `customer_name` to `customerName` merely because a Java property was refactored.
- Test both **serialization** (Java → JSON) and **deserialization** (JSON → Java).
- If supporting two names during a transition period, explicitly define the timeline and behavior when a client sends both.
- Never stack conflicting naming configurations across multiple layers without understanding precedence.

### 2.1. JSON Field Names Are Case-Sensitive

`customer_name`, `Customer_Name`, `customerName`, and `CUSTOMER_NAME` are distinct JSON keys. Jackson can be configured with case-insensitive matching features, yet **you should not rely on those settings if the API contract requires exact names**.

Tests must verify the official name emitted in responses. If the contract permits only `customer_name`, intentionally decide whether requests using `customerName` are rejected, ignored, or accepted as an alias.

### 2.2. Naming Strategy Does Not Solve Validation

JSON with accurate field names can still carry invalid values:

```json
{
  "customer_name": "",
  "product_code": "book-01",
  "quantity": 0
}
```

Naming only helps the mapper locate the right field. To block empty strings or invalid quantities, appropriate schema/Bean Validation or business validation is required.

Conversely, a misnamed field can become `null` in the DTO; without validation, the request may travel deep into the service and fail unexpectedly. Therefore, naming tests must accompany **required field**, **null**, and **unknown property** tests.

## 3. Per-DTO Jackson Configuration with `@JsonNaming`

With compatible Spring Boot 3.x/Spring MVC/Jackson versions, `PropertyNamingStrategies.SnakeCaseStrategy` can be used.

Example request DTO (placed in an appropriate separate Java file):

```java
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public record CreateOrderRequest(
    @NotBlank String customerName,
    @NotBlank String productCode,
    @NotNull @Min(1) Integer quantity
) {}
```

Response DTO:

```java
import java.util.UUID;

import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;

@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public record OrderResponse(
    UUID orderId,
    String customerName,
    String productCode,
    int quantity
) {}
```

Corresponding mapping:

```text
JSON request                      Java record
-----------------------------------------------
customer_name    ------------->  customerName
product_code     ------------->  productCode
quantity         ------------->  quantity

Java response                     JSON response
-----------------------------------------------
orderId          ------------->  order_id
customerName     ------------->  customer_name
productCode      ------------->  product_code
quantity         ------------->  quantity
```

`@JsonNaming` keeps the naming convention explicit per DTO. When only certain public APIs need snake_case while others use camelCase, this is usually easier to control locally than changing the global `ObjectMapper`.

### 3.1. Application-Wide Configuration via Spring Boot

If the entire JSON HTTP API shares one convention, you can configure:

```yaml
# Example application.yml for a compatible Spring Boot project.
spring:
  jackson:
    property-naming-strategy: SNAKE_CASE
```

When using a global convention:

- Check your Spring Boot implementation/version using this property.
- Evaluate impact on every DTO serialized/deserialized by that mapper, not just one endpoint.
- Inspect clients, event payloads, cache serialization, or adapters sharing the same `ObjectMapper`.
- Avoid accidentally renaming fields of external contracts that rely on camelCase.
- Distinguish JSON field names from ORM/database naming strategies.

**Never combine global `SNAKE_CASE` with ad-hoc differing naming annotations.** Establish one convention with clear ownership, explicit exceptions, and tests covering those exceptions.

### 3.2. `@JsonProperty` for Explicit Field Names

For a special field that breaks the convention:

```java
public record ExternalOrderResponse(
    @JsonProperty("external_id") String partnerOrderId,
    @JsonProperty("created_at") String createdAt
) {}
```

`@JsonProperty` declares the public JSON name for that property. This is helpful when a partner's contract is fixed upfront. However, repeating this annotation on every field instead of using a shared naming strategy can make code harder to maintain than necessary.

### 3.3. `@JsonAlias` for Controlled Support of Legacy Inputs

If an API is migrating from camelCase to snake_case:

```java
@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public record CreateOrderRequest(
    @JsonAlias("customerName")
    String customerName,
    String productCode,
    Integer quantity
) {}
```

`@JsonAlias` allows accepting alternative names during **deserialization**; it does not make responses emit both names simultaneously. In the example above, the canonical serialization name is still governed by the primary naming strategy/annotation.

Define clearly:

- Which name is canonical in responses?
- How long are aliases accepted?
- If a request contains **both** `customer_name` and `customerName` with differing values, how does the server handle it?
- Is usage of legacy names monitored?
- When is alias support removed?

Do not rely on JSON property order to resolve naming conflicts accidentally; if sending both names simultaneously matters, enforce an explicit validation/decoder policy.

## 4. Testing Naming at Two Different Layers

You do not need to spin up PostgreSQL to verify every Jackson detail. You can separate:

1. **Serializer/DTO tests:** use `ObjectMapper` or `@JsonTest` to verify JSON field names, values, aliases, and unknown-field policies.
2. **HTTP integration tests:** use `MockMvc`/`WebTestClient` to ensure Spring actually applies that converter/configuration when handling requests/responses.

### 4.1. Standalone Serializer Test

```java
import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class OrderJsonContractTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void responseUsesSnakeCasePropertyNames() throws Exception {
        OrderResponse response = new OrderResponse(
            UUID.fromString("9f15d2c3-0713-4dcf-8ce0-601f45987f0b"),
            "Nguyễn Thị Ánh",
            "sach-tieng-viet",
            2
        );

        JsonNode json = mapper.readTree(
            mapper.writeValueAsString(response)
        );

        assertThat(json.has("order_id")).isTrue();
        assertThat(json.has("orderId")).isFalse();
        assertThat(json.get("customer_name").asText())
            .isEqualTo("Nguyễn Thị Ánh");
        assertThat(json.get("product_code").asText())
            .isEqualTo("sach-tieng-viet");
    }
}
```

The illustrative snippet assumes `OrderResponse` has `@JsonNaming` as in Section 3. If DTOs depend on Java time types or special Jackson modules, `new ObjectMapper()` may **not match** the mapper configured by Spring Boot. When verifying real Boot configuration, prefer injecting `ObjectMapper` from `@JsonTest` or the application context, and check module/date settings accordingly.

### 4.2. Testing the Deserialization Direction Too

```java
@Test
void requestReadsCanonicalSnakeCaseNames() throws Exception {
    String json = """
        {
          "customer_name": "Đặng Thị Ánh",
          "product_code": "ca-phe",
          "quantity": 2
        }
        """;

    CreateOrderRequest request =
        mapper.readValue(json, CreateOrderRequest.class);

    assertThat(request.customerName())
        .isEqualTo("Đặng Thị Ánh");
    assertThat(request.productCode()).isEqualTo("ca-phe");
    assertThat(request.quantity()).isEqualTo(2);
}
```

Testing read/write in a serializer unit test isolates mapper bugs. However, it does not yet prove that the `POST /api/v1/orders` route has the right `consumes`, handles request headers properly, or runs validation.

## 5. Database Naming Is a Separate Contract

A JPA entity may use Java camelCase and SQL snake_case columns:

```java
@Entity
@Table(name = "purchase_orders")
class OrderEntity {

    @Id
    private UUID id;

    @Column(name = "customer_name", nullable = false)
    private String customerName;

    @Column(name = "product_code", nullable = false)
    private String productCode;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    // Constructor, getters, setters...
}
```

Spring Data JPA/Hibernate has concepts of **implicit naming strategy** and **physical naming strategy** to determine table/column names when omitted explicitly. Exact configuration depends on the Spring Boot/Hibernate version.

| Component | Naming Mechanism |
|---|---|
| JSON property | Jackson `@JsonNaming`, `@JsonProperty`, global `ObjectMapper` |
| Java DTO | Record component/field/getter names |
| Java entity | Property names mapped by JPA/Hibernate |
| Database table/column | `@Table`, `@Column`, ORM naming strategies, and migrations |
| Kafka event schema | JSON/Avro/Protobuf schema, serializer, and separate contract |
| External HTTP provider | Provider's contract, not necessarily matching internal APIs |

**Never treat a Jackson test as proof that Hibernate used the right column.** When the target is API → PostgreSQL, run real migrations/ORM and read the row back from the corresponding database engine.

A common mistake: refactoring `OrderEntity.customerName` to `buyerName` and letting physical naming derive column `buyer_name`, while database migrations still use `customer_name`. Serializer tests stay green; only persistence tests catch the bug.

### 5.1. Do Not Expose JPA Entities Directly as Public JSON Contracts Without Good Reason

Exposing entities directly easily causes:

- API field names changing when entities are refactored.
- Lazy-loading/N+1 queries during response serialization.
- Accidental leakage of internal fields like audit IDs, credentials, or relationships.
- JSON cycles between entities.
- Coupling between database schemas, transactions, and versioned HTTP APIs.

Separate DTOs keep public contract naming and versioning independently protected. Mapper/service tests still must ensure fields move accurately from DTOs to entities.

## 6. Content Negotiation: `Content-Type` and `Accept` Have Different Meanings

These two headers are often confused:

- **Request `Content-Type`:** describes the representation of the **body the client is sending** so the server selects the right parser. For example, `application/json`.
- **Request `Accept`:** describes the response representations **the client can accept**. For example, `application/json` or `application/problem+json` per contract.
- **Response `Content-Type`:** identifies the body type the server **actually returned**.

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant M as Spring MVC / Converters
    participant S as Controller
    C->>M: POST /orders \n Content-Type: application/json \n Accept: application/json
    M->>M: Select route matching consumes JSON
    M->>M: Deserialize JSON into DTO
    M->>S: create(CreateOrderRequest)
    S-->>M: OrderResponse
    M->>M: Select acceptable representation
    M-->>C: 201 / Content-Type: application/json / JSON body
```

Sending `Content-Type: application/json` does not force the server to return JSON if `Accept` disallows JSON. Conversely, `Accept: application/json` does not enable the server to parse a request body sent with `Content-Type: text/plain`.

### 6.1. Valid and Invalid HTTP Examples

| Request | `Content-Type` | `Accept` | Expectation for JSON-Only Endpoint |
|---|---|---|---|
| Valid JSON POST | `application/json` | `application/json` | Controller can process |
| JSON POST, client accepts anything | `application/json` | `*/*` | JSON can be returned |
| JSON POST, no Accept header | `application/json` | None | Usually JSON can be returned |
| Text body POST | `text/plain` | `application/json` | Typically 415 |
| JSON POST, XML-only accepted | `application/json` | `application/xml` | Typically 406 |
| JSON POST with Accept JSON + XML | `application/json` | `application/xml, application/json` | JSON can be returned |
| GET with no body | No request body Content-Type needed | `application/json` | JSON response if endpoint supports it |
| Malformed JSON POST | `application/json` | `application/json` | Typically 400 at parse step |

This reflects common behavior without custom exception handlers/converters. Actual results must be verified in the application context alongside the project's security and media-type configurations.

### 6.2. `consumes` Differs from `produces`

Spring MVC example:

```java
@RestController
@RequestMapping(
    path = "/api/v1/orders",
    produces = MediaType.APPLICATION_JSON_VALUE
)
class OrderController {

    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        OrderResponse response = service.create(request);

        return ResponseEntity
            .created(URI.create(
                "/api/v1/orders/" + response.orderId()
            ))
            .body(response);
    }
}
```

Here:

- `@PostMapping(consumes = application/json)` constrains the request body media type the route accepts.
- `@RequestMapping(produces = application/json)` constrains the response representation supported by the handler.
- `@RequestBody` uses `HttpMessageConverter` (typically the Jackson JSON converter) to parse.
- `@Valid` triggers Bean Validation if an appropriate validator is configured.
- `ResponseEntity.created(...)` produces HTTP 201 and `Location`.

**`consumes` is not JSON schema validation.** A structurally invalid JSON request still matches the route and is only rejected at the deserialization/validation step.

## 7. Quality Factors, Wildcards, and Representation Selection

Clients can send multiple media ranges with preference weights:

```http
Accept: application/xml;q=0.8, application/json;q=0.6
```

Quality factor `q` ranges from 0 to 1; `q=0` indicates that media range is unacceptable. Wildcards such as `application/*` or `*/*` allow broader media categories.

Examples:

| Accept | General Meaning |
|---|---|
| `application/json` | Accepts JSON |
| `application/xml, application/json` | Accepts XML and JSON (no explicit q specified) |
| `application/xml;q=0.9, application/json;q=0.3` | Prefers XML over JSON, yet JSON remains acceptable |
| `application/json;q=0` | Does not accept JSON within that media range context |
| `application/*` | Accepts matching subtypes under `application` |
| `*/*` | Permits any server-supported media type |

If a server **only supports JSON**, a request preferring XML while still allowing JSON with `q > 0` can succeed with JSON. Do not write a test expecting 406 simply because JSON has a lower `q` than XML. Conversely, if the server offers no representation matching `Accept`, 406 is the usual outcome.

**Caution:** real representation selection algorithms also consider media-range specificity, parameters, and framework settings. If an API supports multiple formats, write a **contract matrix with explicit inputs and expectations**, rather than testing "Accept XML picks XML" by intuition.

### 7.1. `Vary: Accept` When Caching Multiple Representations

If the same URL can return multiple formats based on `Accept`, HTTP caches must know which headers vary the response. `Vary: Accept` is a mechanism expressing this.

Tests may assert `Vary` if caching/content negotiation is an important part of the contract. However, avoid adding or requiring `Vary: Accept` on endpoints returning only a single representation; evaluate against your actual caching strategy and response types.

### 7.2. Media-Type Versioning: When Is It Needed?

Some APIs use versioned media types:

```http
Accept: application/vnd.example.order-v2+json
```

This is an optional versioning strategy, not mandatory for REST. If a project versions via URL `/api/v2`, do not invent custom media types for the same purpose.

When using `+json` media types, never assume handlers with `produces = application/json` automatically serve every vendor JSON media type. Converters, mappings, and real tests must be configured accordingly.

## 8. Distinguishing 400, 406, 415, and Business Errors

| Scenario | Layer Usually Detecting It | Typical Status |
|---|---|---|
| Malformed JSON body | HttpMessageConverter/Jackson | 400 |
| Syntactically valid JSON, wrong data type | Jackson/coercion/conversion | 400 or per policy |
| Missing required JSON field | Validation/application contract | 400 or 422 per contract |
| `Content-Type` header mismatches `consumes` | Route/media-type matching | 415 |
| `Accept` header mismatches `produces` | Route/media-type matching | 406 |
| URL has no handler | Routing | 404 |
| Path has handler, wrong HTTP method | Routing | 405 |
| Business duplicate key | Service/database and error translation | May be 409 if contract defines it |
| Real database/messaging failure | Infrastructure/service error path | 5xx/4xx per policy, never mask errors |

When errors occur, do not assert only `status().is4xxClientError()`. Assert the exact status and public error code if the application defines an error schema. A test expecting 400 for invalid JSON that actually receives 401 from Spring Security **does not prove the parser ran**.

### 8.1. Error Representations Also Need Negotiation

Spring may use `ProblemDetail` and media type `application/problem+json` in certain configurations, or custom JSON responses from `@RestControllerAdvice`. Field names, status, and `Content-Type` of error responses must be tested **against the actual error contract**; never assume they always match success responses.

Example custom error contract response:

```json
{
  "code": "INVALID_REQUEST",
  "message": "Required fields are missing",
  "fields": [
    {"name": "customer_name", "reason": "must not be blank"}
  ]
}
```

Here `customer_name` is the wire-format name; avoid accidentally leaking Java field name `customerName` if the error contract specifies consistent JSON naming.

### 8.2. Distinguishing Unsupported Media Type from Invalid Body

Request:

```http
POST /api/v1/orders HTTP/1.1
Content-Type: text/plain
Accept: application/json

{"customer_name":"An","product_code":"b1","quantity":2}
```

The body **looks like JSON**, yet the header declares `text/plain`. On a route with `consumes = application/json`, the server may return 415 before inspecting JSON syntax. Tests should assert the right failure layer and ensure the service is not called when that is the policy.

Conversely, a request with `Content-Type: application/json` and body `"{broken"` usually reaches deserialization and returns 400, not 415.

## 9. JUnit and `@WebMvcTest` Example Testing All Three Layers

To isolate HTTP concerns from the database, a `@WebMvcTest` uses the real controller, Jackson converter, and validation, while supplying a mocked `OrderService` at the out-of-scope boundary.

### 9.1. Service Interface Needed for the Example

```java
public interface OrderService {
    OrderResponse create(CreateOrderRequest request);
}
```

Using the controller and request/response DTOs from Sections 3 and 6, write the test:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Mockito;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(controllers = OrderController.class)
@Import(OrderContractMvcIT.TestBeans.class)
class OrderContractMvcIT {

    private static final UUID ID = UUID.fromString(
        "9f15d2c3-0713-4dcf-8ce0-601f45987f0b"
    );

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderService service;

    @BeforeEach
    void clearStubbingAndInteractions() {
        Mockito.reset(service);
    }

    @Test
    void snakeCaseAndUtf8RoundTripThroughMvc() throws Exception {
        String name = "Nguyễn Thị Ánh ☕";
        String json = """
            {
              "customer_name": "Nguyễn Thị Ánh ☕",
              "product_code": "sach-tieng-viet",
              "quantity": 2
            }
            """;

        when(service.create(any(CreateOrderRequest.class)))
            .thenReturn(new OrderResponse(
                ID, name, "sach-tieng-viet", 2
            ));

        mvc.perform(post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .characterEncoding(StandardCharsets.UTF_8.name())
                .content(json.getBytes(StandardCharsets.UTF_8)))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                "Location", "/api/v1/orders/" + ID
            ))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON
            ))
            .andExpect(jsonPath("$.order_id").value(ID.toString()))
            .andExpect(jsonPath("$.customer_name").value(name))
            .andExpect(jsonPath("$.product_code")
                .value("sach-tieng-viet"))
            .andExpect(jsonPath("$.quantity").value(2))
            .andExpect(jsonPath("$.orderId").doesNotExist());

        ArgumentCaptor<CreateOrderRequest> captor =
            ArgumentCaptor.forClass(CreateOrderRequest.class);

        verify(service).create(captor.capture());
        assertThat(captor.getValue().customerName())
            .isEqualTo(name);
        assertThat(captor.getValue().productCode())
            .isEqualTo("sach-tieng-viet");
        assertThat(captor.getValue().quantity()).isEqualTo(2);
    }

    @Test
    void textPlainRequestDoesNotMatchJsonConsumes() throws Exception {
        mvc.perform(post("/api/v1/orders")
                .contentType(MediaType.TEXT_PLAIN)
                .accept(MediaType.APPLICATION_JSON)
                .content("not json"))
            .andExpect(status().isUnsupportedMediaType());

        verifyNoInteractions(service);
    }

    @Test
    void xmlOnlyAcceptDoesNotMatchJsonProduces() throws Exception {
        mvc.perform(post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_XML)
                .content("""
                    {"customer_name":"An",
                     "product_code":"b1","quantity":2}
                    """))
            .andExpect(status().isNotAcceptable());

        verifyNoInteractions(service);
    }

    @Test
    void jsonIsAllowedEvenWhenXmlHasHigherPreference()
            throws Exception {

        when(service.create(any(CreateOrderRequest.class)))
            .thenReturn(new OrderResponse(ID, "An", "b1", 2));

        mvc.perform(post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .header(
                    "Accept",
                    "application/xml;q=0.9, application/json;q=0.5"
                )
                .content("""
                    {"customer_name":"An",
                     "product_code":"b1","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON
            ));

        verify(service).create(any(CreateOrderRequest.class));
    }

    @Test
    void invalidJsonDoesNotCallService() throws Exception {
        mvc.perform(post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"customer_name":"An",
                     "product_code":"b1","quantity":"bad-int"}
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestBeans {
        @Bean
        OrderService orderService() {
            return Mockito.mock(OrderService.class);
        }
    }
}
```

**Conditions for applying:** the example targets Spring Boot 3.x/JUnit Jupiter with compatible dependencies such as Spring MVC Test, Jackson, Mockito, and Jakarta Bean Validation. An appropriate validation provider (e.g., Spring Boot validation starter) must be declared for `@NotBlank`/`@Min` to take effect. When the project uses Spring Security, configure authentication/CSRF per the API contract so requests are not blocked before binding.

Several Java classes are presented across separate snippets; when implementing, place each public top-level class/record in its properly named file and add imports.

### 9.2. What This Test Has and Has Not Proven

**Verified:**

- `POST` requests match the route with matching media types.
- UTF-8 bytes in the request are decoded into the right Java string.
- JSON field `customer_name` maps into `customerName`.
- JSON response uses `order_id` and `customer_name` per naming strategy.
- Response returns `201`, `Location`, and matching JSON.
- Invalid `Accept` and `Content-Type` headers are handled at the MVC layer.
- Type-invalid JSON requests do not reach the service.

**Not verified:**

- Whether the real service committed a database transaction.
- Whether SQL mapping to column `customer_name` is correct.
- Whether a broker received an event after commit.
- Real HTTP sockets, reverse proxies, and TLS.
- Charset/content negotiation when requests traverse real ingress or another service.

Unverified items belong to separate integration tests; do not try to cram all of them into narrow MVC cases.

## 10. Encoding: Java Strings Are Not Synonymous with HTTP Bytes

In Java, `String` represents Unicode character sequences using UTF-16, whereas HTTP bodies are transmitted as **bytes**. Jackson and the HTTP stack must convert between byte sequences and characters, normally using UTF-8 for network JSON exchange.

```mermaid
flowchart LR
    S["Java String: 'Đặng Thị Ánh'"] --> J["Jackson JSON serialization"]
    J --> U["UTF-8 byte sequence"]
    U --> H["HTTP / network"]
    H --> R["JSON parser decode UTF-8"]
    R --> D["Java DTO String"]
    D --> P["Database driver / storage encoding"]
    P --> DB[("PostgreSQL text")]
```

Distinctions to remember:

- **Unicode code point** and **UTF-8 byte** are not the same unit.
- A Vietnamese character can occupy multiple bytes in UTF-8.
- A symbol like `☕` or emoji can take multiple bytes; Java UTF-16 also involves surrogate pairs for certain code points.
- Length measured by `String.length()` is not necessarily the number of user-perceived characters.
- Data can be misencoded once and stay corrupted across layers; tests must send exact bytes and verify output values.

### 10.1. UTF-8 with JSON

JSON exchanged outside closed ecosystems should use UTF-8 per modern interoperability standards. For `application/json`, appending `charset=UTF-8` is unnecessary solely to indicate UTF-8 JSON; what matters most is that **bytes are encoded accurately** and the server parses properly.

Java example generating bytes:

```java
String json = """
    {
      "customer_name":"Đặng Thị Ánh",
      "product_code":"sach",
      "quantity":2
    }
    """;

byte[] requestBytes =
    json.getBytes(StandardCharsets.UTF_8);
```

With `MockMvc`, use `content(requestBytes)` to test the exact byte sequence you intend to send. You can combine `characterEncoding(StandardCharsets.UTF_8.name())` when request configuration explicitly requires it. Never encode bytes using the system's default charset and expect other CI machines to interpret them identically.

### 10.2. Verify Unicode by **JSON Value**, Not Just Raw Substring Search

Some JSON serializers emit Unicode characters literally:

```json
{"customer_name":"Nguyễn Thị Ánh"}
```

Or via JSON-equivalent escape sequences:

```json
{"customer_name":"Nguy\u1ec5n Th\u1ecb \u00c1nh"}
```

Both representations decode to the same string value. Therefore:

- When the contract only specifies **JSON values**, use JSONPath/Jackson `JsonNode` to compare decoded strings.
- When the contract requires **byte-for-byte encoding**, explicitly test bytes, charsets, normalization, and escaping policies.
- Never assume raw response bytes always contain unescaped Vietnamese characters; a serializer may escape Unicode and remain semantically right.

Example verifying response bytes:

```java
var result = mvc.perform(post("/api/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(requestBytes))
    .andExpect(status().isCreated())
    .andReturn();

byte[] responseBytes =
    result.getResponse().getContentAsByteArray();

JsonNode body = objectMapper.readTree(responseBytes);

assertThat(body.get("customer_name").asText())
    .isEqualTo("Đặng Thị Ánh");
```

This snippet assumes the test service is configured to return a matching `OrderResponse`. `objectMapper` should be the Spring context mapper when testing real Jackson config, or an independent mapper when targeting pure JSON contracts.

## 11. Unicode Normalization: Visually Identical Strings Are Not Necessarily Equal

Some Unicode characters can be represented in:

- **Precomposed form** (e.g., an accented character represented as a single code point).
- **Decomposed form** (a base character followed by combining marks).

Consequently, two strings can look like the same text yet fail code-point/binary equality.

Example checking normalization in Java:

```java
import java.text.Normalizer;

String composed = "\u00E9";   // é
String decomposed = "e\u0301"; // e + combining acute

assertThat(composed).isNotEqualTo(decomposed);

String normalized =
    Normalizer.normalize(decomposed, Normalizer.Form.NFC);

assertThat(normalized).isEqualTo(composed);
```

**Do not auto-normalize every input in tests if the production contract does not do so.** Decide explicitly:

- Does the API intentionally normalize inputs at a specific boundary?
- Does the database use collations/unique constraints that affect comparisons?
- Do search or deduplication treat NFC/NFD as equivalent?
- If the contract requires preserving user data verbatim, would normalization alter meaning?

An integration test case can submit both composed/decomposed strings and verify database and responses against the **defined business rules**. If no rule exists, that is a contract design question to clarify, not a reason to alter test inputs silently.

### 11.1. Testing Special Characters and Length Boundaries

Useful test data matrix:

| Data | Bugs It Can Reveal |
|---|---|
| `Nguyễn Thị Ánh` | UTF-8/Unicode round-trip |
| `Đặng Thị Ánh ☕` | Non-ASCII and multi-byte |
| `e\u0301` and `\u00E9` | Normalization |
| `O'Connor` | SQL escaping/query parameterization |
| `A&B` | URL/form encoding |
| `A+B` | Distinguishing literal plus from space in queries |
| `100%` | Percent encoding |
| `<script>...` | Escaping at response/rendering layer; do not conflate JSON with HTML |
| `` | Empty string/null/absent must have distinct semantics |

Unicode tests do not replace SQL/HTML security checks. For instance, single quotes are valid data and must reach the DB via **prepared statements/ORM parameterization**, never manual SQL string concatenation.

## 12. URL Encoding: Path, Query, and Form Follow Different Rules

HTTP URIs have distinct parts:

```text
https://api.example.test/api/v1/products/cafe%20sua?q=c%C3%A0%20ph%C3%AA
                         |________________| |_______________________|
                          encoded path      encoded query value
```

Do not confuse:

- **JSON body encoding:** strings inside JSON are encoded into UTF-8 bytes.
- **Percent encoding in URIs:** bytes/characters of URI components are represented as `%HH` where required.
- **Form encoding (`application/x-www-form-urlencoded`):** encodes space as `+`, requiring literal plus to be `%2B`.
- **Path variable decoding:** also affected by servlet containers, proxies, routers, and slash/encoded-slash policies.

### 12.1. The Plus Sign in Queries Is a Trap

Suppose a client wants to search for the exact string `C++`:

```text
Logical value: C++
URL query encoded under form conventions: q=C%2B%2B
Unsafe if written manually: q=C++
```

Some query decoders following form conventions interpret `+` as a space. If tests only send `q=abc`, this bug never surfaces.

Rules:

- Use standard URI builders/encoders per component; never concatenate raw unencoded inputs into URLs.
- Test values containing `+`, `&`, `?`, `%`, Unicode, and spaces.
- Never double-encode already encoded values: turning `%2B` into `%252B` is a frequent bug.
- Clarify whether a test supplies a **logical value** to a mock request builder or tests a raw encoded URI over the network.

### 12.2. Path Variables Containing Slashes

For example, a valid product code contains `/`, like `chapter/1`. It cannot act as an ordinary path segment if the route uses `/products/{code}`, because slashes separate segments.

Encoded slashes `%2F` may also be blocked or handled differently by servlet containers/proxies for routing/security reasons. Therefore:

- If identifiers can contain slashes, consider avoiding slashes in path resource IDs or using another contract-clear mechanism.
- Never assume `@PathVariable` always receives a literal slash simply by percent-encoding it.
- When verifying real proxy/container routing, in-memory `MockMvc` is insufficient to prove deployed network behavior.
- Avoid decoding URIs multiple times across layers, which can cause route bypasses or corrupted data.

### 12.3. Path/Query Encoding and Business Logic

Example endpoint:

```java
@GetMapping(path = "/api/v1/products", produces = "application/json")
List<ProductResponse> search(@RequestParam String q) {
    return productService.search(q);
}
```

Tests must prove the service receives the **properly decoded logical value**, not a literal percent-encoded string or a version missing diacritics.

`MockMvcRequestBuilders.get("/api/v1/products").param("q", "C++")` can test MVC argument binding, yet that tests **pre-set request parameter values**; to verify an **HTTP client's URI encoder**, construct encoded URIs using the real client/URI builder library and pass the request across an appropriate HTTP boundary.

## 13. API-to-Database Encoding: Testing Round-Trips on Real PostgreSQL

`@WebMvcTest` checks JSON wire/DTOs with a mocked repository. To confirm Unicode strings survive **API → service → PostgreSQL → response**, an integration test with a real DB engine is needed.

Spring Boot + PostgreSQL Testcontainers example, assuming the app has:

- `OrdersApplication` as the Spring Boot root.
- Real `OrderController`, `OrderService` using the DTOs above.
- `OrderRepository` using an entity with UUID `id` and `customerName`.
- PostgreSQL migrations with proper schema and encoding.
- Security/publisher/payment adapters configured within test scope.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest(
    classes = OrdersApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
@Testcontainers
class OrderContractPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @Test
    void preservesVietnameseTextAcrossHttpAndPostgres()
            throws Exception {

        String name = "Đặng Thị Ánh ☕";
        String product = "sach-tieng-viet";
        String json = """
            {
              "customer_name": "Đặng Thị Ánh ☕",
              "product_code": "sach-tieng-viet",
              "quantity": 2
            }
            """;

        var response = mvc.perform(post("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_JSON)
                    .characterEncoding(StandardCharsets.UTF_8.name())
                    .content(json.getBytes(StandardCharsets.UTF_8)))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.customer_name").value(name))
            .andReturn();

        String idText = JsonPath.read(
            response.getResponse().getContentAsString(
                StandardCharsets.UTF_8
            ),
            "$.order_id"
        );
        UUID id = UUID.fromString(idText);

        var saved = orders.findById(id);
        assertThat(saved).isPresent();
        assertThat(saved.orElseThrow().getCustomerName())
            .isEqualTo(name);
        assertThat(saved.orElseThrow().getProductCode())
            .isEqualTo(product);
    }
}
```

This is an **illustrative skeleton**, requiring real domain code, schema, dependencies, and driver setup. Testcontainers Java 1.x and 2.x may use different artifact/module names; pick versions compatible with your Spring Boot/JUnit setup. The PostgreSQL JDBC driver must be on the runtime classpath, and a container runtime must be available locally or in CI.

### 13.1. Be Careful with Response Encoding Assumptions in Tests

`MockHttpServletResponse.getContentAsString(StandardCharsets.UTF_8)` is useful for reading responses under a known charset. However, when verifying raw response bytes at the network layer, `MockMvc` does not open a real HTTP socket. For bugs involving real servlet containers, proxies, compression, or charset transformations, use `RANDOM_PORT`/deployed HTTP tests and inspect raw client body bytes.

Similarly, JSON strings can be Unicode-escaped and still yield the same decoded value. For standard JSON contracts, comparing decoded values via JSONPath/JsonNode is cleaner evidence than comparing raw source strings.

### 13.2. Transactions and Fixtures When Writing Real Data

If a test method has `@Transactional` and `MockMvc` executes synchronously on the same thread, repository assertions may read **uncommitted data** inside the test-managed transaction. When proving committed state, do not wrap the entire test in a rollback transaction; let the service transaction finish and read in an appropriate transaction.

When multiple tests/CI workers share a DB:

- Generate a dedicated `orderId`, external reference, or customer business key per invocation.
- Query by the newly created order's ID rather than `COUNT(*)` across shared tables.
- Clean up data by ownership or use separate databases/containers with clear lifecycles.
- If async outbox/consumers exist, wait for side effects to finish before deleting fixtures.
- Never `TRUNCATE` entire tables in a shared DB.
- Ensure Spring context caching does not reuse a datasource pointing to a stopped container.

**Exact conclusion from the test above:** JSON field names and Unicode strings flow through API → Java service → PostgreSQL rows read back by the test. Proving real HTTP networking or broker consumers requires additional tests at those boundaries.

## 14. Testing Negotiation and Encoding in WebFlux

In Spring WebFlux apps, `WebTestClient` is the equivalent tool for checking response statuses, headers, and bodies. It can bind to an application context/controller for in-memory testing or connect to a running embedded server.

Illustrative example:

```java
webTestClient.post()
    .uri("/api/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .bodyValue(new CreateOrderRequest(
        "Nguyễn Thị Ánh", "sach-tieng-viet", 2
    ))
    .exchange()
    .expectStatus().isCreated()
    .expectHeader().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON
    )
    .expectBody()
    .jsonPath("$.customer_name").isEqualTo("Nguyễn Thị Ánh")
    .jsonPath("$.order_id").exists();
```

With `bodyValue(new CreateOrderRequest(...))`, `WebTestClient` serializes the Java object using client codecs, which may share the configured naming strategy. That risks hiding incompatibilities with **external non-Java clients** unless raw request JSON is tested. To test canonical wire contracts, include tests sending **raw JSON bytes/strings with exact field names**.

For streaming such as NDJSON/SSE, content negotiation also governs the stream type:

- `application/x-ndjson` may be used for newline-delimited JSON objects in some APIs.
- `text/event-stream` is typically used for Server-Sent Events.
- `application/json` generally represents a finite object/array, not automatically matching NDJSON/SSE.

If a response is an asynchronous stream, use `returnResult(...).getResponseBody()` with Reactor `StepVerifier` to assert items and cancellation. **Never call `collectList()` on an infinite stream** without bounding termination.

### 14.1. WebFlux and Spring MVC Are Not Automatically Equivalent Across Converters

Both support codecs/converters and HTTP media types, yet process requests differently: Spring MVC uses the servlet stack and `HttpMessageConverter`; WebFlux uses reactive codecs and `HttpMessageReader/Writer`.

When migrating from MVC to WebFlux, re-run HTTP-layer contract tests rather than swapping annotations and assuming error messages, charsets, or coercions behave identically.

## 15. Naming Strategies for Messaging and External Contracts

An HTTP API may use snake_case while Kafka events or a payment partner use camelCase. Sharing a single global `ObjectMapper` across all adapters can cause unintended breaking changes:

```json
{
  "orderId": "9f15d2c3-0713-4dcf-8ce0-601f45987f0b",
  "eventType": "OrderCreated",
  "schemaVersion": 2
}
```

Switching the app-wide serializer to snake_case turns the event into:

```json
{
  "order_id": "9f15d2c3-0713-4dcf-8ce0-601f45987f0b",
  "event_type": "OrderCreated",
  "schema_version": 2
}
```

These two payloads are **not inherently equivalent** to consumers. If the event schema published camelCase names, changing global naming causes consumers to read missing fields.

Good organization practices:

- Define separate DTOs/schemas for HTTP APIs, events, and external providers.
- Configure serializers/`ObjectMapper` per adapter contract as needed.
- Use contract tests for producers/consumers and required fields.
- Never let renaming a Java property automatically break a message wire schema.
- Establish schema versioning/compatibility policies when events serve multiple consumers.
- With Protobuf/Avro, separate language-representation field naming from field numbers/schema evolution rules; do not apply Jackson JSON rules blindly across all formats.

### 15.1. What Should Messaging Integration Tests Assert?

If the order API emits `OrderCreated` after commit:

1. Create a fixture with a dedicated `orderId`/`correlationId`.
2. Call the API with canonical JSON and Unicode text if the event carries that field.
3. Wait for outbox/publisher or broker acknowledgment per contract.
4. Consume the event using a real test consumer from the appropriate broker.
5. Assert event field names or schema decoding, Unicode values, IDs, and `schemaVersion`.
6. Do not verify only that a mock producer was invoked.
7. Clean up topics/queues/state by ownership and avoid collisions across parallel workers.

These assertions exceed `@WebMvcTest` scope; they require Spring TestContext, a broker container or real service, and timeout-bounded async waiting.

## 16. Evolving Contracts Without Breaking Clients

Changing naming conventions or representations should never happen silently inside a refactoring pull request.

### 16.1. A camelCase → snake_case Transition Plan

| Phase | Server Reads Request | Server Emits Response | Testing |
|---|---|---|---|
| Current state | camelCase | camelCase | Current snapshot/contract tests |
| Compatibility phase | camelCase + snake_case if designed | Canonical per published version | Test both canonical and alias |
| New version | snake_case | snake_case | Test new API version/representation |
| Legacy removal | Deprecation policy enforced | Canonical names only | Negative tests for legacy input if required |

If endpoints already version via URL, two clean DTO/version mappings can be maintained. Avoid keeping aliases indefinitely, as they increase ambiguity—especially when requests supply both old and new names.

### 16.2. Good Contract Tests Are Not Full-Response Raw Snapshots

Comparing an entire raw JSON snapshot is brittle against field ordering, compatible field additions, or adjusted error messages. Instead, specify **invariants**:

- Official field names and required data types.
- Values/structures that must remain unchanged.
- Null/absent semantics where contracted.
- Media types and statuses.
- Stable public error fields.
- Compatibility policy when adding fields.
- ID/Unicode preservation across boundaries.

If JSON property ordering **carries no business meaning**, never treat ordering changes as breaking changes simply because raw strings differ. A JSON object is a set of name/value pairs; never infer business semantics from property order.

## 17. Essential Contract Test Matrix

| ID | Scenario | Boundary | Key Assertion |
|---|---|---|---|
| C01 | Serialize Java camelCase to snake_case | Jackson DTO | `customer_name` present, `customerName` absent |
| C02 | Deserialize snake_case request | Jackson DTO | Java `customerName` matches |
| C03 | Request sends old camelCase name | Jackson/MVC | Follows policy: alias or 4xx |
| C04 | Both old alias and new field appear | JSON contract | No accidental order-based ambiguity |
| C05 | Missing `quantity` field | Validation | 400/422 per contract, service not run |
| C06 | `Content-Type: text/plain` on JSON-only POST | MVC media match | 415, service not run |
| C07 | `Accept: application/xml`, JSON-only server | MVC media match | 406 |
| C08 | Accept prefers XML, JSON still `q > 0` | Content negotiation | JSON accepted when route supports it |
| C09 | Missing Accept or `*/*` | Content negotiation | JSON response if server supports it |
| C10 | Malformed JSON with JSON Content-Type | Jackson parse | 400, no side effects |
| C11 | Vietnamese diacritics and symbols | UTF-8 body/DTO/response | Exact decoded value preserved |
| C12 | Unicode NFC and NFD | Normalization policy | Handled per contract, no silent data loss |
| C13 | Query `C++` | URI encoding | Controller receives literal `C++` |
| C14 | Query with `&`, `%`, space, emoji | URI encoding | No lost/split values |
| C15 | Path with encoded slash | Router/server | Handled per URI/security policy |
| C16 | JSON request → PostgreSQL | Full integration | Real row preserves Unicode/naming mapping |
| C17 | Response returns `Location` | HTTP contract | ID/path matches entity |
| C18 | Error body uses public field name | Error contract | `customer_name`, no internal names leaked |
| C19 | Event producer serializer | Messaging | Event field names/schema correct |
| C20 | Multi-worker test execution | Fixtures/CI | No colliding business keys, no cross-test deletion |

Some cases are **unit/serializer tests** (C01–C02), many are **MVC/web slice tests** (C03–C11, C17–C18), and cases requiring databases/brokers are **integration tests** (C16, C19, C20). Do not boot the entire stack for every invalid input when a slice test suffices to catch regressions.

## 18. Debugging by Failure Symptom

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Response has `customerName` instead of `customer_name` | Mapper lacks chosen strategy/DTO | Check `@JsonNaming`, `ObjectMapper` bean, actual DTO |
| Snake_case request arrives at service as null | Wrong property name, unknown fields, alias, or mapper | Capture DTO, check validation/JSON parsing |
| `ObjectMapper` test passes, HTTP test fails | Test mapper differs from Spring's mapper | Use `@JsonTest`/Spring context or inspect converter |
| 415 on "valid JSON" request | Actual `Content-Type` is not JSON | Check headers, `consumes` |
| 406 when client sends XML-only Accept | Handler only supports JSON | Check `produces` and converters |
| 400 instead of 415 | Right Content-Type, yet body failed parsing | Inspect resolved exception |
| Vietnamese diacritics lost in response | Misencoded/decoded bytes or misunderstood JSON escaping | Compare decoded JSON, inspect bytes/charset |
| Query `C++` turns into `C  ` | Plus signs not percent-encoded properly | Inspect raw URI and decoding |
| `%2F` causes 404/400 | Encoded slash handled by container/proxy | Check deployment path rules |
| PostgreSQL field wrong or empty | DTO→entity mapping/SQL column differs from contract | Test API→DB with Testcontainers |
| Consumer breaks on event after refactor | Global Jackson naming affected event schema | Contract test message serializer |
| Passes solo, fails parallel in CI | Colliding fixtures or shared-state cleanup | Scope ID/run/worker, DB/container lifecycle |
| Test returns 401 instead of binding error | Security filter blocked before MVC | Supply proper auth; never disable blindly |

### 18.1. Ordered Diagnostic Procedure

1. Record the **HTTP method, encoded URI, `Content-Type`, `Accept`, and response status**.
2. Check whether a handler was selected or blocked by security/filters.
3. Inspect which Spring MVC `HttpMessageConverter` or WebFlux codec handled the type.
4. Inspect post-deserialization DTO values via captors/assertions at the controller→service boundary.
5. Compare JSON output **by parsed tree**, not solely raw strings.
6. For Unicode bugs, check bytes/charset/URI encoding and normalization, not just Java strings printed in logs.
7. If DB/messaging is involved, inspect real records/schemas in Testcontainers or the broker.
8. When failing only in CI, inspect versions, default locale/charset, fixtures, transactions, context caching, and timing.

Never patch a missing `customer_name` in a DTO by adding a mock repository: that is an HTTP→Java boundary bug requiring assertions at that exact layer.

## 19. Hands-On Exercise: Protecting a Multilingual API

**Context:** an order creation API accepts Vietnamese customer names, uses snake_case over HTTP, Java camelCase internally, and a PostgreSQL column `customer_name`. A legacy partner still sends camelCase; the team is considering alias support during a transition phase. The service only returns JSON; internal callbacks/events have their own JSON schema.

### Requirements

1. Design request/response DTOs with `@JsonNaming(SnakeCaseStrategy.class)`.
2. Write a serializer test proving `customer_name` is serialized and `customerName` is absent from the response.
3. Write a `@WebMvcTest` sending JSON as UTF-8 bytes, capture `CreateOrderRequest`, and verify the name `Đặng Thị Ánh ☕`.
4. Test that `Content-Type: text/plain` returns 415 when the endpoint only `consumes = application/json`.
5. Test that `Accept: application/xml` returns 406 when the endpoint only `produces = application/json`.
6. Test that `Accept: application/xml;q=0.9, application/json;q=0.5` can still receive JSON.
7. Design a test for requests containing both `customer_name` and `customerName` while the alias is supported, stating the conflict-handling policy.
8. Write an API → PostgreSQL test with Testcontainers verifying Unicode round-tripping through the real entity.
9. Create a query test with `C++` and `cà phê + sữa` at the HTTP network/client boundary, avoiding manual string concatenation.
10. Test the event serializer separately so API JSON naming changes do not break the event contract.
11. Organize test/worker-scoped fixture IDs and bounded cleanup for parallel CI runs.

### 19.1. A Given–When–Then Pattern

```text
Given:
  Spring MVC with real OrderController,
  request/response DTOs using snake_case,
  PostgreSQL Testcontainers with migrations applied,
  fresh external order reference for this invocation.

When:
  POST /api/v1/orders
  Content-Type: application/json
  Accept: application/json
  UTF-8 JSON body containing "customer_name":"Đặng Thị Ánh ☕".

Then:
  HTTP 201, Content-Type compatible with application/json,
  JSON returns "customer_name" and "order_id" (no "orderId"),
  controller/service receives exact Unicode customerName,
  PostgreSQL row stores exact Unicode value,
  transactions/cleanup adhere to test ownership.
```

### 19.2. Self-Assessment

1. Why does `@JsonNaming` on a DTO not determine PostgreSQL column names?
2. Does `@JsonAlias` make responses emit both old and new keys?
3. How do request `Content-Type` and request `Accept` differ?
4. When `Accept` prefers XML while still permitting JSON, why can a JSON-only server return 201?
5. At which processing layer do malformed JSON bodies and `Content-Type: text/plain` requests differ?
6. Why does `MockMvc` verify request DTOs without proving real HTTP client URL encoding?
7. Why must `+` be handled carefully when encoding `C++` in a query?
8. NFC/NFD representations look identical; under which rule should tests compare them?
9. How can changing global Jackson naming break a Kafka event contract?
10. Why can a `@Transactional` test using `MockMvc` read a row without proving a commit?
11. When multiple CI workers write to a database, why is sharing `externalRef = "test-order"` unsafe?
12. If a JSON serializer escapes Unicode characters, does the decoded JSON value necessarily change?

## 20. Pre-CI Checklist for Contract Tests

- [ ] Canonical naming convention defined for every public API/version.
- [ ] JSON naming distinguished from Java field naming and database physical naming.
- [ ] Tests cover both serialization **and** deserialization for important field names.
- [ ] Alias/deprecation policy is clear, including when both field names appear together.
- [ ] No global mapper strategy accidentally alters external contracts or event schemas.
- [ ] Tests cover required JSON fields, nulls, absent fields, wrong types, and validation.
- [ ] Tests cover valid/invalid `Content-Type` and `Accept` at the HTTP layer.
- [ ] Tests cover wildcards/quality factors when an API supports multiple representations.
- [ ] Assertions verify 400/406/415 and confirm the service does not run when requests are rejected before the controller.
- [ ] Error bodies/media types are checked per contract, including `application/problem+json` if used.
- [ ] Vietnamese and Unicode request/response data are properly UTF-8 encoded/decoded.
- [ ] JSON comparisons use semantic JSON comparison unless wire bytes themselves are the contract.
- [ ] Normalization policy is defined when NFC/NFD/collation affects business behavior.
- [ ] URI paths/queries/forms are encoded via proper mechanisms, never manual string concatenation.
- [ ] Tests cover `+`, `&`, `%`, spaces, Unicode, and path edge cases where relevant.
- [ ] MVC/WebFlux tests verify real converters/codecs inside the application context.
- [ ] Critical data paths have API → service → PostgreSQL Testcontainers tests.
- [ ] Tests requiring committed state do not read entities inside uncommitted test transactions.
- [ ] Messaging/external HTTP contracts have separate DTO/serializer tests if using different naming strategies.
- [ ] Fixtures use isolated IDs and ownership-based cleanup for independent parallel CI execution.
- [ ] Narrow tests run fast; database/broker tests spin up infrastructure only when genuinely needed.
- [ ] CI logs sufficient HTTP statuses/headers, correlation IDs, and mapping results without exposing secrets/PII.

## Conclusion

**Naming strategy, content negotiation, and encoding** form an end-to-end contract from HTTP bytes to Java models and stored data. Naming strategies govern wire field names without dictating Java names or SQL columns; `Content-Type` describes the request body while `Accept` specifies acceptable response representations; encoding determines whether Unicode and URIs retain their exact values across boundaries.

A reliable integration test suite checks **names and values** on DTOs, **status/media types** on HTTP, **Unicode/URI encoding** at the byte level where required, and **real data** in PostgreSQL or event schemas when in scope. Combining JUnit, Spring TestContext, MockMvc/WebTestClient, Testcontainers, isolated fixtures, and properly scoped transactions enables teams to catch contract regressions early, avoid false positives, and run stably in CI.
