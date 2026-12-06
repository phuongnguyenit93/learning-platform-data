# Jackson, ObjectMapper, and DTO Serialization Rules

## 1. JSON Is a Contract, Not Just Object Conversion Output

In a REST API, two server versions can both return **200 OK** while emitting different JSON: one version outputs **`created_at`** as an ISO 8601 string, another outputs a numeric timestamp; one keeps properties with `null` values, another omits them completely. Clients can break even when business logic has not changed.

**Jackson** is the standard library for converting between JSON and Java objects. In **Spring MVC**, Jackson's `ObjectMapper` is typically used via **`MappingJackson2HttpMessageConverter`**. Sound API design requires more than merely serializing a DTO: it demands **clear rules for field naming, data types, optional/null handling, date-times, enums, and which fields may be exposed**.

This lesson belongs to the **Spring MVC** chapter of the **INTEGRATION_API_REST** module. Learners connect the REST contract (resources, URIs, HTTP methods/statuses), DTOs, authentication/authorization, error handling, OpenAPI, and testing with Java/Spring.

After this lesson, you should be able to:

- Explain the **HttpMessageConverter → ObjectMapper** flow for requests and responses.
- Separate **request DTOs and response DTOs** instead of exposing JPA entities.
- Apply **@JsonProperty, @JsonAlias, @JsonInclude, @JsonIgnore**, and date/enum/number rules.
- Distinguish **missing, null, default**, and Bean Validation behavior.
- Configure `ObjectMapper` safely and consistently with Spring MVC.
- Write **@JsonTest**, **MockMvc**, and cross-check OpenAPI to keep the wire contract stable.

Examples use **Java 17+, Spring Boot 3.x, Spring MVC, Jackson, and Jakarta Validation**. Exact versions/modules must be verified in your real project.

## 2. How Does Spring MVC Convert HTTP Bodies?

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant M as Spring MVC
    participant J as Jackson converter
    participant V as Bean Validation
    participant S as Service
    C->>M: POST /orders + Content-Type application/json
    M->>J: @RequestBody: read JSON bytes
    J-->>M: CreateOrderRequest
    M->>V: @Valid request DTO
    V-->>M: Valid or errors
    M->>S: createForUser
    S-->>M: OrderResponse
    M->>J: Serialize DTO
    J-->>C: 201 + Content-Type application/json + JSON
~~~

**@RequestBody** instructs MVC to read the HTTP body into a Java type. **@ResponseBody**, **@RestController**, or **ResponseEntity** allows a Java value to be written as the response body. Spring picks an **HttpMessageConverter** based on Java type, media type, and configuration; when Jackson handles JSON, that converter delegates to `ObjectMapper`.

Request:

~~~http
POST /api/v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "product_id": "prod-42",
  "quantity": 2,
  "shipping_address_id": "addr-8"
}
~~~

Response:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/ord-501
Content-Type: application/json
Cache-Control: no-store

{
  "id": "ord-501",
  "product_id": "prod-42",
  "quantity": 2,
  "status": "PENDING",
  "created_at": "2026-11-18T09:30:00Z"
}
~~~

**ObjectMapper does not decide HTTP statuses, access permissions, or transactions.** It only reads/writes representations. Those responsibilities belong to controllers/services, Spring Security, and the data layer.

| Layer | Decisions |
| --- | --- |
| **HTTP contract** | URI/method, Content-Type/Accept, 201/400/415, Location, Cache-Control. |
| **JSON/DTO contract** | Field names, required/optional, types, nullability, date-times, enums. |
| **Business/security** | Who may create an order, who controls IDs and status, who may read the result. |

## 3. Separating Input and Output DTOs

Never bind JSON directly onto a persistence entity and save it. An entity may contain **id, tenantId, ownerId, role, status, createdAt**, whereas clients must not be granted control over those fields.

Use Java records for clear DTOs:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record CreateOrderRequest(
    @JsonProperty("product_id")
    @NotBlank String productId,

    @NotNull @Min(1) Integer quantity,

    @JsonProperty("shipping_address_id")
    @NotBlank String shippingAddressId
) {}

public record OrderResponse(
    String id,

    @JsonProperty("product_id")
    String productId,

    int quantity,
    OrderStatus status,

    @JsonProperty("created_at")
    Instant createdAt
) {}

public enum OrderStatus {
    PENDING, CONFIRMED, CANCELLED
}
~~~

A **Request DTO** contains only fields the caller is permitted to propose. A **Response DTO** contains only fields the client is allowed to see. Modern Jackson supports Java records; with Java 17 + Jackson managed by Boot 3, records can be deserialized via their canonical constructor without writing setters.

Illustrative controller:

~~~java
@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest body,
            Authentication caller) {

        OrderResponse created =
            service.createForAuthorizedUser(caller, body);

        return ResponseEntity
            .created(URI.create("/api/v1/orders/" + created.id()))
            .cacheControl(CacheControl.noStore())
            .body(created);
    }
}
~~~

**OrderService** is an application component you must implement; it extracts tenant and permissions from the verified identity and enforces business rules and transactions. **@Valid** only validates constraints on the DTO—it **does not replace authorization or unique constraints**. For POST requests using session cookies and CSRF protection, requests must also satisfy the application's CSRF policy.

## 4. JSON Field Names and Common Annotations

A Java field **productId** may map to JSON **product_id**. Pick a public naming convention and keep it stable within an API version.

| Annotation/Config | Effect | What to Avoid |
| --- | --- | --- |
| **@JsonProperty("product_id")** | Sets field name when reading and writing JSON. | Renaming properties without updating OpenAPI/clients. |
| **@JsonAlias("productId")** | Accepts an alias **during deserialization**; does not change output name. | Keeping conflicting names that make requests ambiguous. |
| **@JsonIgnore** | Excludes a property from Jackson binding per annotation semantics. | Treating this as your sole authorization mechanism. |
| **@JsonInclude(NON_NULL)** | Omits properties whose Java value is null during serialization. | Erasing the distinction between absent and explicit null. |
| **@JsonFormat** | Customizes formatting for date/time or other types. | Using inconsistent formats across the same data type. |
| **@JsonCreator** | Controls how a type is constructed from JSON. | Creating ambiguous constructor mappings unnecessarily. |

When migrating a field name, you can accept the old form:

~~~java
public record CreateOrderRequest(
    @JsonProperty("product_id")
    @JsonAlias("productId")
    @NotBlank String productId,

    @NotNull @Min(1) Integer quantity,

    @JsonProperty("shipping_address_id")
    @NotBlank String shippingAddressId
) {}
~~~

Requests sending **productId** are readable, while JSON responses publish **product_id**. If a client sends **both `product_id` and `productId`**, define explicit behavior—ideally rejecting ambiguous payloads at the contract/validation layer rather than relying on "last field wins."

You can configure **PropertyNamingStrategies.SNAKE_CASE** globally on the mapper, though global naming shifts easily break older endpoints. On projects with deployed contracts, local annotations or version-scoped mapping are easier to control.

## 5. Missing, Null, Empty, and Default Values

These three inputs do not carry identical semantics:

~~~json
{"product_id":"prod-42","quantity":2}
~~~

~~~json
{"product_id":"prod-42","quantity":2,"shipping_address_id":null}
~~~

~~~json
{"product_id":"prod-42","quantity":2,"shipping_address_id":""}
~~~

| Value | Meaning |
| --- | --- |
| **Missing property** | Client omitted the field. Server may apply a default or reject as missing per schema. |
| **Explicit null** | Client explicitly sent `null`; may differ from missing. |
| **Empty string** | Syntactically valid string, yet may violate `@NotBlank`. |
| **0** | Numeric zero; not missing and may violate minimum bounds. |

Using **Integer + @NotNull + @Min(1)** for `quantity` distinguishes an omitted field from a valid number. With primitive **int**, missing/null values can turn into **0** depending on config, hiding omission.

**@JsonProperty(required = true)** is not a universal substitute for Bean Validation: its enforcement depends on creator binding, deserialization path, and mapper settings. Declare **required** in OpenAPI, enforce `@NotNull`/`@NotBlank`, and test **missing field**, **null field**, and **empty field** requests.

For output:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record TrackingResponse(String orderId, String trackingCode) {}
~~~

If `trackingCode` is null, the property can be **omitted from JSON**. That differs from JSON containing **`"trackingCode": null`**. When an empty collection carries meaning, emit **`items: []`** instead of using `NON_EMPTY` and dropping the property entirely.

**Special note for PATCH:** if the contract distinguishes **missing = keep existing** from **null = clear**, ordinary nullable record DTOs lose that distinction. Consider **JSON Merge Patch**, `JsonNode` presence checks, or a tri-state wrapper rather than reusing a create DTO for PATCH.

## 6. Instant and Consistent Date-Time Formatting

Business timestamps such as **createdAt, completedAt, paidAt** should use an absolute point-in-time type like **Instant**:

~~~java
public record OrderResponse(
    String id,
    @JsonProperty("created_at") Instant createdAt
) {}
~~~

Desired JSON example:

~~~json
{"id":"ord-501","created_at":"2026-11-18T09:30:00Z"}
~~~

With **JavaTimeModule** (`jackson-datatype-jsr310`) and text date serialization enabled, `Instant` serializes as ISO 8601. Spring Boot normally auto-configures Jackson/Java Time when matching dependencies are present, yet you must **inspect the live mapper and test output**. Manually instantiated **`new ObjectMapper()`** instances may lack required modules or settings.

Pick Java time types by meaning:

- **Instant:** absolute moment, easy to standardize in UTC.
- **OffsetDateTime:** moment with an offset; decide whether to preserve the offset on serialization.
- **LocalDate:** calendar date such as birthdate or delivery date, not a timestamp.
- **LocalDateTime:** carries no timezone; never use it for global events without explicit context.

Avoid returning ambiguous strings like **18/11/2026 16:30** without timezone info. **`@JsonFormat(pattern = ..., timezone = "UTC")`** works when the contract requires it, but scattering custom formats across DTOs creates inconsistency. Test by parsing timestamps rather than assuming a fixed number of fractional-second digits.

## 7. Numbers, Money, Enums, and Collections

**Never use `double` as the source of truth for money.** Money can be represented as an integer in the contract-defined minor unit:

~~~java
public record MoneyResponse(
    String currency,
    long amountMinor
) {}
~~~

~~~json
{"currency":"VND","amountMinor":120000}
~~~

When using **BigDecimal**, align scale/rounding and whether JSON represents it as a number or string. JavaScript `Number` cannot accurately represent every 64-bit integer (safe integer limit is around $2^{53}-1$). For very large numbers, consider **string** representation and document it in the schema.

Enums serialize by default using the **Java constant name**, e.g., **"PENDING"**; never emit **ordinals 0/1/2**, because reordering enum constants alters meaning. When wire values must stay decoupled from Java names, use explicit mapping (e.g., `@JsonValue`/`@JsonCreator`) and test round-trips. Older clients may fail to recognize newly added enum values; adding statuses requires a compatibility strategy.

For collections:

- Represent empty arrays as **[]** when the schema expects an array, rather than silently turning them into `null` or omitting them.
- JSON object keys are strings; never rely casually on `toString()` of enums or arbitrary objects as map keys.
- Never promise deterministic order when returning an unordered `Set`; API sorting must be deterministic in business logic or SQL.
- Do not stuff large binary blobs into base64 JSON when a binary media type is more appropriate.

## 8. Configure ObjectMapper Once, Use It Consistently

**ObjectMapper** is designed to be shared across requests **once configuration is complete**. Never call **`new ObjectMapper()`** inside controllers per request: a fresh mapper can differ from Spring MVC's configured `JavaTimeModule`, naming, null handling, enum rules, or custom serializers.

In Spring Boot 3.x, Jackson can be customized via **Jackson2ObjectMapperBuilderCustomizer** in compatible setups:

~~~java
@Configuration
public class JsonConfiguration {
    @Bean
    Jackson2ObjectMapperBuilderCustomizer jsonCustomizer() {
        return builder -> {
            builder.featuresToDisable(
                SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
            builder.featuresToEnable(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
        };
    }
}
~~~

This example picks **string date-times** and **strict unknown fields**. That is an illustrative API choice; enabling `FAIL_ON_UNKNOWN_PROPERTIES` app-wide can break clients sending extension fields. If the app manually defines an `ObjectMapper`, `HttpMessageConverter`, or multiple mappers, verify the customizer actually applies to the HTTP converter.

You can inject the configured mapper:

~~~java
@Service
public class AuditJsonWriter {
    private final ObjectMapper mapper;

    public AuditJsonWriter(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public String write(Object value) throws JsonProcessingException {
        return mapper.writeValueAsString(value);
    }
}
~~~

Audit/event payloads may have a different contract from HTTP JSON APIs; when they differ, use an `ObjectWriter`/`ObjectReader` or a separate mapper with fixed configuration. **Never mutate a shared mapper per request**: changing settings concurrently across threads leads to unpredictable behavior.

## 9. Which HTTP Branch Do Parse, Deserialize, and Validation Errors Belong To?

| Scenario | Failing Step | Typical Response |
| --- | --- | --- |
| Malformed JSON syntax | Jackson parser | **400 Bad Request** |
| Valid JSON that cannot map to DTO | Jackson deserializer | **400 Bad Request** |
| DTO reads cleanly, `@NotBlank`/`@Min` fails | Bean Validation | **400** in common Spring MVC configs |
| `Content-Type: text/plain`, endpoint accepts JSON only | Request media type | **415 Unsupported Media Type** |
| `Accept` demands XML, server returns JSON only | Response negotiation | **406 Not Acceptable** where applicable |
| Response serialization fails due to cyclic refs or mapper bug | Server-side serialization | **5xx**, never disguise as a 400 client error |

Example:

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json

{"product_id":"prod-42","quantity":"two","shipping_address_id":"addr-8"}
~~~

With `quantity` typed as **Integer**, `"two"` normally fails JSON reading. However, Jackson has configurable **type coercion**; `"2"` may be accepted as an integer. If the API requires strict JSON numbers, configure coercion and test accordingly; **`FAIL_ON_UNKNOWN_PROPERTIES` does not govern this coercion**.

Error responses can follow **Problem Details (RFC 9457)**:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-request",
  "title": "Invalid request body",
  "status": 400,
  "detail": "Field quantity must be a valid integer."
}
~~~

Use **@RestControllerAdvice** or a unified handler for **HttpMessageNotReadableException** and **MethodArgumentNotValidException**. Never leak raw payloads containing PII, Java class names, SQL, or stack traces to clients. Also never catch every `JsonProcessingException` and return 400: **serializer errors while writing responses** are server responsibility.

## 10. JSON Binding Does Not Replace Authorization

Dangerous example:

~~~java
@GetMapping("/users/{id}")
public UserEntity get(@PathVariable String id) {
    return repository.findById(id).orElseThrow();
}
~~~

An entity may carry **passwordHash, role, secrets, audit fields**, or lazy/bidirectional relationships. Serializing JPA entities directly risks data leaks, lazy-loading exceptions, N+1 queries, or infinite recursion. Relying on **@JsonIgnore** on a few fields is brittle as the entity evolves.

Use a **field-allowlisted response DTO** and enforce permissions first:

~~~java
public record PublicUserResponse(String id, String displayName) {}

@GetMapping("/users/{id}")
public PublicUserResponse get(
        @PathVariable String id, Authentication caller) {

    UserEntity user = service.findVisibleUser(caller, id);
    return new PublicUserResponse(
        user.getPublicId(), user.getDisplayName());
}
~~~

Security rules:

1. **Separate input DTOs and output DTOs**; never bind JSON directly into entities and save. Derive tenant/owner/role/status from the principal and business logic.
2. **Authorize in the service/repository** before constructing a representation; DTOs are not an authorization control.
3. Enforce limits on **body bytes, element counts, JSON depth, and string lengths** at ingress/parser matching your Jackson version to mitigate DoS.
4. Decide how to handle **duplicate keys**. JSON with two conflicting `quantity` values is dangerous for transactions. Enable **strict duplicate detection** on Jackson's `JsonFactory` and test it rather than silently letting the last key win.
5. Avoid **polymorphic default typing** on untrusted input or deserialization driven by client-chosen Java class names; use allowlisted DTOs/discriminators if polymorphism is required.
6. Never log payloads holding tokens, PII, or secrets. Cap length and redact when logging parse errors.

Example of a client attempting to inject unauthorized fields:

~~~json
{
  "product_id": "prod-42",
  "quantity": 2,
  "shipping_address_id": "addr-8",
  "tenant_id": "another-tenant",
  "status": "CONFIRMED"
}
~~~

In a strict API, **unknown fields are rejected** per contract. In a tolerant API, extra fields may be ignored, yet **must never touch domain entities**. In both cases, Spring Security and the service determine tenant and status. Return **Cache-Control: no-store** for sensitive responses per policy instead of expecting `@JsonIgnore` to protect caches.

## 11. Expressing the Same Contract in OpenAPI 3.1

The JSON Schema must match the DTOs, not merely say "application/json."

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/v1/orders:
    post:
      summary: Create order
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrder'
      responses:
        '201':
          description: Order created
          headers:
            Location:
              required: true
              schema: { type: string, format: uri-reference }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          description: Invalid JSON or input
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '401': { description: Unauthenticated }
        '403': { description: Not permitted to create }
        '415': { description: Unsupported request media type }
  /api/v1/orders/{id}:
    get:
      summary: Get order
      security: [{bearerAuth: []}]
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
      responses:
        '200':
          description: Order detail
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '404': { description: Not found or not disclosed }
        '406': { description: Requested response media type not supported }
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateOrder:
      type: object
      additionalProperties: false
      required: [product_id, quantity, shipping_address_id]
      properties:
        product_id: { type: string, minLength: 1 }
        quantity: { type: integer, minimum: 1 }
        shipping_address_id: { type: string, minLength: 1 }
    Order:
      type: object
      required: [id, product_id, quantity, status, created_at]
      properties:
        id: { type: string }
        product_id: { type: string }
        quantity: { type: integer, minimum: 1 }
        status:
          type: string
          enum: [PENDING, CONFIRMED, CANCELLED]
        created_at:
          type: string
          format: date-time
    Problem:
      type: object
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
~~~

**additionalProperties: false** expresses a strict request contract. If the runtime JSON deserializer silently ignores unknown fields, OpenAPI and code are out of sync. JSON Schema **required** does not automatically make Spring reject missing fields; Bean Validation and tests must verify it.

If the response **created_at** is typed as string/date-time, do not switch it to an epoch number without updating the schema and clients. **OrderStatus** is an enum in the spec, so Jackson must not serialize ordinals or a different string. OpenAPI security schemes describe authentication, while actual enforcement still comes from Spring Security/services.

## 12. @JsonTest for Verifying Java ↔ JSON

Spring Boot's **@JsonTest** verifies serializers/deserializers with `JacksonTester` without starting all of MVC.

~~~java
@JsonTest
class OrderJsonTest {
    @Autowired
    private JacksonTester<CreateOrderRequest> requestJson;

    @Autowired
    private JacksonTester<OrderResponse> responseJson;

    @Test
    void parsesSnakeCaseRequest() throws Exception {
        String raw = """
            {"product_id":"prod-42",
             "quantity":2,
             "shipping_address_id":"addr-8"}
            """;

        CreateOrderRequest dto = requestJson.parseObject(raw);

        assertThat(dto.productId()).isEqualTo("prod-42");
        assertThat(dto.quantity()).isEqualTo(2);
        assertThat(dto.shippingAddressId()).isEqualTo("addr-8");
    }

    @Test
    void writesInstantAsText() throws Exception {
        OrderResponse dto = new OrderResponse(
            "ord-501", "prod-42", 2, OrderStatus.PENDING,
            Instant.parse("2026-11-18T09:30:00Z"));

        var output = responseJson.write(dto);
        assertThat(output)
            .extractingJsonPathStringValue("@.created_at")
            .isEqualTo("2026-11-18T09:30:00Z");
    }
}
~~~

Import `JacksonTester`, AssertJ, JUnit, and required dependencies. If runtime mappers use custom modules/converters not loaded by the slice test, include that configuration or test within a full MVC context.

**@JsonTest does not run @Valid** as the controller pipeline does: a record with a missing field can deserialize with `null` and only fail when MVC invokes Bean Validation. Therefore, both pure JSON tests and HTTP tests are necessary.

| Jackson Test Scenario | What to Verify |
| --- | --- |
| `snake_case` and supported aliases | Parses accurately, serializes canonical name |
| `Instant` and `LocalDate` | Never emits unexpected epoch numbers |
| Optional nulls and empty collections | Field presence/omission follows policy |
| Unrecognized enum value | Rejected or handled per published versioning rule |
| Quotes, Unicode, newlines | Escaped and round-tripped cleanly |
| `BigDecimal` or large `long` | Precision holds for supported clients |
| Unknown/duplicate keys | Strict/tolerant policy enforced |
| Secret entity fields | Absent from response DTO |

## 13. MockMvc Testing Along the HTTP Path

A JSON slice test does not verify **status, Content-Type, Location, authentication, or error mapping**. Use MockMvc to test the HTTP contract:

~~~java
@Test
void validJsonCreatesOrder() throws Exception {
    mockMvc.perform(post("/api/v1/orders")
            .with(user("buyer").roles("BUYER"))
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .content("""
                {"product_id":"prod-42",
                 "quantity":2,
                 "shipping_address_id":"addr-8"}
                """))
        .andExpect(status().isCreated())
        .andExpect(header().exists("Location"))
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON))
        .andExpect(jsonPath("$.product_id").value("prod-42"))
        .andExpect(jsonPath("$.quantity").value(2))
        .andExpect(jsonPath("$.created_at").isString())
        .andExpect(jsonPath("$.tenant_id").doesNotExist());
}

@Test
void malformedJsonGets400() throws Exception {
    mockMvc.perform(post("/api/v1/orders")
            .with(user("buyer").roles("BUYER"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"quantity\":"))
        .andExpect(status().isBadRequest());
}

@Test
void wrongContentTypeGets415() throws Exception {
    mockMvc.perform(post("/api/v1/orders")
            .with(user("buyer").roles("BUYER"))
            .contentType(MediaType.TEXT_PLAIN)
            .content("quantity=2"))
        .andExpect(status().isUnsupportedMediaType());
}
~~~

This is a skeleton: supply product/address fixtures, imports, JSON mapper, and Security config matching the real app. **`user(...)`** comes from `spring-security-test`; if the API uses session cookies with CSRF protection, POST tests require an appropriate CSRF token, while Bearer token APIs must be tested against real config. Never disable security just to make tests pass.

Additional tests should cover:

1. Missing/null `quantity`, `quantity=0`, and blank `shipping_address_id` → **400**, Problem Details, and no record persisted.
2. Unauthorized caller or wrong tenant → **401/403** per security scheme, no unauthorized reads/writes.
3. `Accept` requesting only an unsupported media type → **406** when strict negotiation is used.
4. Input containing `tenant_id`/`owner_id`/`status` → no mass assignment; rejected if strict.
5. Response `Instant` parses cleanly; enum/field names match OpenAPI with no internal fields exposed.
6. `201` only after commit; `Location` points to the right URI. When upgrading Jackson/Spring, re-run null/coercion/time regression tests.
7. If multiple `ObjectMapper`/converters exist, call the real HTTP endpoint to ensure runtime JSON matches tested config.

**MockMvc cannot replace every integration test**: to prove real transactions, authz, and uniqueness constraints, also test against a production-like server and database.

## 14. Serializer Changes Can Be Breaking Changes

| Change | Potential Consequence |
| --- | --- |
| Renaming a Java property without `@JsonProperty` | Unexpected JSON field rename. |
| Enabling `NON_NULL` globally | Properties previously serialized as `null` vanish. |
| Changing `Instant` string to epoch number | Clients fail to parse; OpenAPI drifts. |
| Using enum ordinals | Adding/reordering constants shifts meaning. |
| Enabling `FAIL_ON_UNKNOWN_PROPERTIES` globally | Older clients sending extension fields start getting 400. |
| Changing coercion policy | Numeric strings that previously worked now fail, or vice versa. |
| Letting deserializers accept class names from JSON | Expands attack surface and couples clients to Java classes. |

The change flow should be **wire contract → DTO/mapper → OpenAPI → @JsonTest → MockMvc → integration test**. When renaming a field, you can run a transition period accepting the old alias while outputting only the canonical name. If behavior is incompatible, plan explicit versioning/migration rather than treating JSON format as a private backend implementation detail.

## 15. Exercise: Delivery Booking API

Design **POST /api/v1/delivery-bookings** accepting JSON:

~~~json
{
  "order_id": "ord-501",
  "delivery_date": "2026-11-20",
  "time_slot": "MORNING",
  "note": null
}
~~~

Requirements: `order_id` is required and bookings are allowed only for orders owned/authorized for the caller; `delivery_date` is a **LocalDate**; `time_slot` is an enum **MORNING/AFTERNOON**; `note` may be missing/null per a documented rule. Response includes **booking_id, status, created_at** in `snake_case`, where `created_at` is an `Instant` formatted as an ISO UTC string. Clients must not set **tenant_id, owner_id, or status**.

Tasks:

1. Define request/response record DTOs, Jackson annotations, and Bean Validation.
2. Write the Spring controller accepting JSON, returning **201 Created + Location**, and an authorizing service.
3. Decide strict vs. tolerant unknown-field handling, missing vs. `null` handling, and invalid enum handling; explain duplicate JSON key risks.
4. Write an OpenAPI 3.1 schema with appropriate `required`, `date`/`date-time`, enum, and nullability.
5. Write **@JsonTest** cases for `snake_case`, `LocalDate`, `Instant`, enum, null/missing `note`, and Unicode.
6. Write at least **8 MockMvc/integration tests** covering 201, 400, 401/403, 415, headers, no mass assignment, and two-tenant isolation.
7. Write a short ADR covering JSON conventions, rationale for strict/tolerant choice, and how to prevent breaking changes during Jackson upgrades.

**Deliverables:** DTOs, controller/service skeleton, OpenAPI, HTTP transcript, test matrix, and serialization decision table.

## 16. Checklist and Conclusion

| Question | What to Prove |
| --- | --- |
| Are runtime and test `ObjectMapper` consistent? | Naming, time, enums, and nulls serialize identically. |
| Are input and output DTOs separated? | Entities and server-owned fields are never bound from client input. |
| Are required, missing, and null clear? | Schema and `@Valid` have matching tests. |
| Are numbers, times, and enums stable? | No precision loss or silent wire-format drift. |
| Is there a policy for unknown/duplicate JSON keys? | Ambiguous payloads cannot distort business logic. |
| Are JSON serialization and security separated? | Authn/authz, body limits, and no leaked entity fields. |
| Are error HTTP statuses accurate? | 400/406/415 and Problem Details if published. |
| Are both JSON and HTTP tested? | `@JsonTest`, MockMvc, and OpenAPI/runtime alignment. |

**Conclusion:** **ObjectMapper performs the conversion; DTOs define the public data contract.** A reliable REST API stabilizes field names, types, null/missing semantics, date-times, enums, and security; then verifies them via OpenAPI and HTTP tests instead of treating Jackson defaults as an immutable promise.
