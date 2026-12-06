# Integrating DTOs into Spring Applications and Verifying HTTP Data

In a Spring application, Jackson is typically invoked automatically at the HTTP boundary. When a controller receives a request with a JSON body, Spring uses a suitable `HttpMessageConverter` to read bytes and convert JSON into a Java DTO. When a controller returns an object, the converter uses Jackson again to write the object into the response body. Consequently, a DTO may work fine when calling `ObjectMapper` directly yet fail over HTTP due to converter configuration, `Content-Type`, `Accept` headers, validation, or Spring exception handling.

Proper integration requires looking at the entire data flow: HTTP request enters controller, Jackson deserializes into request DTO, Bean Validation checks data, service runs business logic, response DTO is created, and Jackson serializes into the HTTP response. Verification must run through the exact Spring MVC/WebFlux pipeline used by the application, alongside independent fixtures to confirm the wire contract.

This article focuses on Spring Boot/Spring MVC and how Jackson handles DTOs over HTTP. Exact APIs can vary across Spring Framework, Spring Boot, and Jackson versions; use the versions managed by your project's dependency management.

## 1. DTO Flow Through HTTP in Spring MVC

A JSON request enters a Spring MVC application along this general flow:

~~~text
HTTP client
    |
    v
Servlet container
    |
    v
DispatcherServlet
    |
    v
HandlerMapping / HandlerAdapter
    |
    v
HttpMessageConverter
    |
    v
Jackson ObjectMapper
    |
    v
Request DTO
    |
    v
Bean Validation
    |
    v
Controller / Service
    |
    v
Response DTO
    |
    v
Jackson ObjectMapper
    |
    v
HttpMessageConverter
    |
    v
HTTP response body
~~~

Spring MVC uses `HttpMessageConverter` to convert between HTTP bodies and Java objects. For JSON, the converter typically used in Jackson 2 ecosystems is `MappingJackson2HttpMessageConverter`.

Controllers do not need to call `mapper.readValue()` manually for standard request bodies. Spring reads the body, picks a converter based on media type, and binds to the handler parameter type.

## 2. DTOs as the API Data Boundary

A DTO (Data Transfer Object) describes data sent or received across a boundary. In web applications, you should usually have:

- Request DTO: data the client is allowed to send.
- Response DTO: data the server commits to returning.
- Domain/entity model: data and rules internal to the application.

Example:

~~~text
HTTP JSON
    |
    v
CreateOrderRequest
    |
    v
Application service
    |
    v
Order domain/entity
    |
    v
OrderResponse
    |
    v
HTTP JSON
~~~

DTOs control the wire contract independently of database schemas and domain models. Returning JPA entities directly can accidentally expose internal fields, lazy relationships, persistence layout, or let clients write unauthorized fields.

## 3. Why Should You Avoid Accepting JPA Entities Directly?

Example entity:

~~~java
@Entity
public class UserEntity {
    @Id
    private Long id;
    private String email;
    private String passwordHash;
    private boolean admin;
    private Instant createdAt;
}
~~~

If the entity serves as a `@RequestBody` parameter, clients can send fields the application never intended to let them modify, such as `admin` or `passwordHash`. This is mass assignment: input data binds directly to an object carrying broader write privileges than the API contract.

Entities may also contain bidirectional relationships, lazy proxies, or large collections causing serializers to hit cycles, trigger unintended queries, or produce massive responses.

Create request DTOs with only fields clients may submit and response DTOs with only fields the API publishes. The service handles mapping between DTOs and domain/entities.

## 4. Designing Request DTOs

An order creation request:

~~~java
public record CreateOrderRequest(
    @NotBlank String customerReference,
    @NotEmpty List<@Valid CreateOrderLineRequest> lines,
    @Size(max = 500) String note
) {
}
~~~

~~~java
public record CreateOrderLineRequest(
    @NotBlank String sku,
    @Positive int quantity
) {
}
~~~

Request DTOs contain only inputs accepted by the endpoint. Server-managed fields like database `id`, `createdAt`, payment status, or internal flags must not appear in requests simply because the entity has them.

With Java records, Jackson needs a record-supporting version. Records are supported in modern Jackson releases; if your project uses an older version, check constructor/parameter-name module requirements or use regular class DTOs.

## 5. Designing Response DTOs

A response DTO can be:

~~~java
public record OrderResponse(
    long id,
    String customerReference,
    String status,
    List<OrderLineResponse> lines,
    Instant createdAt
) {
}
~~~

~~~java
public record OrderLineResponse(
    String sku,
    int quantity,
    BigDecimal unitPrice
) {
}
~~~

Response DTOs explicitly define fields returned to clients. When domain models change, API responses can remain unchanged if the contract does not need to change.

Never return internal fields like password hashes, access tokens, internal notes, or operational metadata merely because the entity exposes getters for them.

## 6. Controllers with `@RestController`

Example controller:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        OrderResponse response = orderService.create(request);
        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(response);
    }
}
~~~

`@RestController` combines `@Controller` and `@ResponseBody` for handler methods. `@RequestBody` instructs Spring to read the HTTP body into a Java type. `@Valid` triggers Bean Validation on the bound object.

`ResponseEntity` lets the endpoint control status, headers, and body. When returning `OrderResponse`, Spring selects an `HttpMessageConverter` to serialize the object.

## 7. How Does Spring Choose an `HttpMessageConverter`?

Spring MVC maintains a list of `HttpMessageConverter`s. When reading requests, the framework considers parameter type, `Content-Type`, and converters capable of reading that type. When writing responses, it considers return type, `Accept` header, and media types writable by converters.

For JSON, `MappingJackson2HttpMessageConverter` uses Jackson. Other converters may handle `String`, byte arrays, form data, resources, XML, or other formats if registered.

Therefore, `ObjectMapper` working when called directly does not guarantee controllers use the same mapper. Spring may be using a converter with a differently configured mapper, or a request's `Content-Type` may prevent the JSON converter from being selected.

## 8. `Content-Type` and `Accept` Are Different Headers

`Content-Type` describes the format of the request body sent by the client:

~~~http
Content-Type: application/json
~~~

`Accept` describes the response format the client wants to receive:

~~~http
Accept: application/json
~~~

Never use these two headers interchangeably:

- Wrong or unsupported `Content-Type` can cause `415 Unsupported Media Type`.
- Incompatible `Accept` for the response can cause `406 Not Acceptable`.
- Malformed JSON or binding failures usually cause `400 Bad Request` when default error handling is kept.

When testing HTTP, specify both headers explicitly so tests do not rely on client or framework defaults.

## 9. Declaring `consumes` and `produces`

Endpoints can declare media types:

~~~java
@PostMapping(
    path = "/api/orders",
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaType.APPLICATION_JSON_VALUE
)
public OrderResponse create(
        @Valid @RequestBody CreateOrderRequest request) {
    return orderService.create(request);
}
~~~

`consumes` restricts which request body media types the handler accepts. `produces` restricts which response media types the handler can emit.

If an endpoint only supports JSON, explicit declarations clarify the contract and help Spring route accurately. If supporting multiple formats, design converters and test every media type.

## 10. Example HTTP Request and Response

Request:

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "customerReference": "WEB-2026-100",
  "lines": [
    {
      "sku": "BOOK-01",
      "quantity": 2
    }
  ],
  "note": "Deliver after 5 PM"
}
~~~

Response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "id": 501,
  "customerReference": "WEB-2026-100",
  "status": "PENDING",
  "lines": [
    {
      "sku": "BOOK-01",
      "quantity": 2,
      "unitPrice": 125000.00
    }
  ],
  "createdAt": "2026-11-12T10:15:30Z"
}
~~~

Request and response can have different structures. Clients do not need to send `id`, `status`, `unitPrice`, or `createdAt` when those are server-generated data.

## 11. Configuring `ObjectMapper` in Spring Boot

Spring Boot normally auto-configures Jackson and registers mappers/converters based on classpath dependencies. Use the Spring Boot–managed configuration so HTTP converters and other beans share the same policies.

Avoid manually instantiating an `ObjectMapper` inside controllers or services:

~~~java
ObjectMapper mapper = new ObjectMapper();
~~~

That mapper may lack `JavaTimeModule`, naming strategies, custom serializers, mix-ins, or features configured on Spring's HTTP mapper.

When customization is needed, use Spring Boot's Jackson configuration mechanisms instead of creating ad-hoc mappers.

## 12. Customizing Jackson with `Jackson2ObjectMapperBuilderCustomizer`

In Spring Boot using Jackson 2, you can provide a customizer:

~~~java
@Configuration
public class JacksonConfiguration {

    @Bean
    Jackson2ObjectMapperBuilderCustomizer jacksonCustomizer() {
        return builder -> {
            builder.featuresToDisable(
                SerializationFeature.WRITE_DATES_AS_TIMESTAMPS
            );
        };
    }
}
~~~

This example requests dates/times to be written as text instead of numeric timestamps when supported by modules and types. Java Time modules and other defaults can be auto-registered by Spring Boot depending on classpath/version.

Do not declare an extra `ObjectMapper` bean arbitrarily. Defining a custom `ObjectMapper` bean can cause Spring Boot's auto-configuration to back off or alter the mapper used by converters. If replacing the entire mapper, configure all required modules and converters completely.

## 13. Using the Spring-Managed Jackson Configuration

Services can inject the mapper for internal data handling:

~~~java
@Service
public class EventPayloadService {
    private final ObjectMapper objectMapper;

    public EventPayloadService(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }
}
~~~

If the mapper bean is shared with MVC converters, services and HTTP share the same naming/date/null policies. However, if a service needs a different format for events or persistence, create an intentional mapper profile with an explicit name.

Never mutate a mapper after it begins serving. Configure mappers before the application accepts requests to prevent cross-thread behavioral drift.

## 14. Registering Custom Modules

If you have custom serializers/deserializers, register the module on the mapper configuration Spring uses:

~~~java
public class MoneyJacksonModule extends SimpleModule {
    public MoneyJacksonModule() {
        addSerializer(Money.class, new MoneySerializer());
        addDeserializer(Money.class, new MoneyDeserializer());
    }
}
~~~

Spring Boot can auto-register `Module` beans onto the auto-configured mapper depending on configuration/version. Follow the declaration style matching your Spring Boot version.

After registering, test with `MockMvc` to confirm the HTTP converter actually uses the module. Unit tests on a standalone mapper only confirm the module works when attached to that mapper.

## 15. Never Mix Jackson Versions Haphazardly

Spring Boot dependency management normally pins Jackson versions compatible with the Boot release. Never bump `jackson-databind` alone while leaving `jackson-core` and dataformat modules on an incompatible version.

Make sure to:

- Use Spring Boot's BOM/dependency management if applicable to your project.
- Inspect the dependency tree when multiple Jackson versions appear.
- Align Core, Databind, Annotations, and related modules.
- Override versions only with clear justification and compatibility testing.

For Jackson 2 applications, the converter is typically named `MappingJackson2HttpMessageConverter`. APIs may change in newer Spring/Jackson generations; consult Javadocs for your exact version rather than copying snippets from unrelated projects.

## 16. Validating DTOs with Jakarta Bean Validation

With Spring Boot 3 and Spring Framework 6, validation normally uses the `jakarta.validation` package:

~~~java
public record CreateCustomerRequest(
    @NotBlank
    @Size(max = 100)
    String name,

    @NotBlank
    @Email
    String email,

    @Min(18)
    int age
) {
}
~~~

Place `@Valid` on the `@RequestBody` parameter:

~~~java
@PostMapping
public CustomerResponse create(
        @Valid @RequestBody CreateCustomerRequest request) {
    return customerService.create(request);
}
~~~

Spring binds JSON into the DTO first, then runs Bean Validation. If constraints fail, MVC typically throws `MethodArgumentNotValidException` and skips invoking the controller body.

On older Spring Boot versions, projects may use `javax.validation` instead of `jakarta.validation`. Never mix both namespaces in the same validation setup.

## 17. Distinguishing Parse Errors from Validation Errors

Two cases:

Mistyped JSON:

~~~json
{
  "name": 123,
  "email": "mai@example.test"
}
~~~

Bindable JSON violating constraints:

~~~json
{
  "name": " ",
  "email": "not-an-email"
}
~~~

The first case may fail during Jackson databinding depending on coercion policies. The second case typically constructs the DTO cleanly and then fails Bean Validation.

Distinguish:

- JSON syntax error: parser cannot parse syntax.
- Binding/type error: valid JSON cannot map to the DTO.
- Validation error: DTO constructed yet violates constraints.
- Business rule error: structurally valid data violates domain rules.

These categories can carry distinct HTTP statuses and error bodies per the API contract.

## 18. Handling Validation Errors with `@RestControllerAdvice`

Errors can be standardized:

~~~java
public record ApiError(
    String code,
    String message,
    List<FieldViolation> violations
) {
}

public record FieldViolation(
    String field,
    String message
) {
}
~~~

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiError> handleValidation(
            MethodArgumentNotValidException ex) {

        List<FieldViolation> violations =
            ex.getBindingResult()
                .getFieldErrors()
                .stream()
                .map(error -> new FieldViolation(
                    error.getField(),
                    error.getDefaultMessage()
                ))
                .toList();

        ApiError body = new ApiError(
            "VALIDATION_FAILED",
            "Request data is invalid",
            violations
        );

        return ResponseEntity.badRequest().body(body);
    }
}
~~~

Messages returned to clients should be stable, understandable, and free of stack traces or sensitive data. For multilingual APIs, use message codes and `MessageSource` instead of hardcoding display strings.

## 19. Handling Malformed JSON and Binding Errors

Spring MVC typically wraps body read failures in `HttpMessageNotReadableException`. Handle it cleanly:

~~~java
@ExceptionHandler(HttpMessageNotReadableException.class)
public ResponseEntity<ApiError> handleUnreadableBody(
        HttpMessageNotReadableException ex) {

    ApiError body = new ApiError(
        "INVALID_REQUEST_BODY",
        "Request body is malformed or has an unsupported value",
        List.of()
    );

    return ResponseEntity.badRequest().body(body);
}
~~~

Never return raw exception messages to clients. Exception messages may expose internal class names, property names, input snippets, or implementation details.

Internal logs can capture exception classes, causes, and trace IDs per policy; never log entire request bodies.

## 20. Standardizing Error Responses

An API can use a consistent error envelope:

~~~json
{
  "code": "VALIDATION_FAILED",
  "message": "Request data is invalid",
  "violations": [
    {
      "field": "email",
      "message": "must be a well-formed email address"
    }
  ]
}
~~~

Parse, validation, business, and not-found errors can share the same envelope structure while varying codes and statuses.

With Spring Framework 6's `ProblemDetail`, you can standardize on Problem Details for HTTP APIs. Pick one contract and enforce it consistently across endpoints; never let each controller invent a different error JSON shape.

## 21. Mapping Business Errors to HTTP Statuses

Common status mappings:

| Scenario | Typical Status |
|---|---:|
| Resource created successfully | 201 Created |
| Read/update succeeded | 200 OK |
| Deleted successfully without body | 204 No Content |
| Malformed JSON or unbindable request | 400 Bad Request |
| Unauthenticated | 401 Unauthorized |
| Forbidden | 403 Forbidden |
| Resource not found | 404 Not Found |
| State conflict or duplicate | 409 Conflict |
| Unsupported `Content-Type` | 415 Unsupported Media Type |
| Incompatible `Accept` | 406 Not Acceptable |
| Internal error | 500 Internal Server Error |

Exact status codes depend on endpoint semantics and the API contract. Never return 200 for errors merely because the controller received the request.

## 22. Nested DTOs and `@Valid` Cascading

Validation on a parent DTO does not automatically validate child object fields without cascade validation:

~~~java
public record CreateOrderRequest(
    @NotBlank String customerReference,
    @NotEmpty List<@Valid CreateOrderLineRequest> lines
) {
}
~~~

`@Valid` on generic elements validates every item in the `List`. `@Valid` can also sit on nested object fields/properties:

~~~java
public record AddressRequest(
    @NotBlank String city,
    @NotBlank String countryCode
) {
}

public record CreateCustomerRequest(
    @NotBlank String name,
    @Valid AddressRequest address
) {
}
~~~

If `address` is mandatory, add `@NotNull`. `@Valid` only validates the nested object when present; it does not enforce presence by itself.

## 23. Checking Collection and String Sizes

Bean Validation can cap sizes:

~~~java
public record SearchRequest(
    @Size(max = 100) List<@NotBlank String> tags,
    @Size(max = 200) String query
) {
}
~~~

`@Size` limits element counts or string lengths after object creation. It does not substitute for HTTP body byte limits, because Jackson must still read the body before validation executes.

To protect resources:

- Cap request body sizes at servers/gateways.
- Configure parser limits for nesting/tokens where appropriate.
- Cap collection sizes at validation/business layers.
- Enforce timeouts and rate limits.

## 24. Null, Missing, and Default Rules in DTOs

JSON distinguishes missing properties from null properties:

~~~json
{"name": "Mai"}
~~~

~~~json
{"name": "Mai", "email": null}
~~~

In mutable DTOs with field initializers, missing properties may preserve initialized values while explicit null overwrites them with null. In record/constructor-based DTOs, behavior depends on creators and configuration.

Do not rely on implicit defaults for API-critical values. Explicitly define:

- Required vs. optional fields.
- Whether null is accepted.
- Whether missing applies defaults.
- What empty strings/lists mean.
- Whether responses omit nulls or emit nulls explicitly.

## 25. Controlling Response Nulls with `@JsonInclude`

You can use:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record CustomerResponse(
    long id,
    String name,
    String middleName
) {
}
~~~

When `middleName` is `null`, the property can be omitted from JSON. If the API contract requires the property to always appear with `null`, do not use `NON_NULL` there.

Avoid global `NON_NULL` if some endpoints need to distinguish null from missing. Configure per class/property or use separate response DTOs.

## 26. JSON Property Names and Naming Strategies

Java may use camelCase:

~~~java
public record CustomerResponse(
    String firstName,
    String postalCode
) {
}
~~~

while the API expects snake_case:

~~~json
{
  "first_name": "Mai",
  "postal_code": "550000"
}
~~~

Mapper-wide naming strategy:

~~~java
builder.propertyNamingStrategy(
    PropertyNamingStrategies.SNAKE_CASE
);
~~~

Or explicit per-property names:

~~~java
public record CustomerResponse(
    @JsonProperty("first_name") String firstName,
    @JsonProperty("postal_code") String postalCode
) {
}
~~~

Global naming strategies affect all DTOs handled by that mapper. If only one contract uses special names, explicit annotations or a separate mapper profile may be easier to control.

## 27. Aliases for Legacy Names as APIs Evolve

When older clients send legacy property names, use `@JsonAlias`:

~~~java
public record CustomerRequest(
    @JsonProperty("displayName")
    @JsonAlias({"name", "display_name"})
    String displayName
) {
}
~~~

`@JsonAlias` accepts additional input names during deserialization. When serializing, the primary name follows the property name/`@JsonProperty`.

Aliases should have a deprecation plan documented in API migration notes. Never accumulate aliases indefinitely without knowing which clients still rely on them.

## 28. Enums in HTTP DTOs

Enums serialize by name by default:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

JSON:

~~~json
{
  "status": "PAID"
}
~~~

If the API uses lowercase codes, use `@JsonValue` or custom serializers:

~~~java
public enum OrderStatus {
    PENDING("pending"),
    PAID("paid"),
    CANCELLED("cancelled");

    private final String wireValue;

    OrderStatus(String wireValue) {
        this.wireValue = wireValue;
    }

    @JsonValue
    public String wireValue() {
        return wireValue;
    }
}
~~~

HTTP tests must verify both reading and writing enums per contract. Define behavior for unknown enum values: reject, map to `UNKNOWN`, or handle via custom deserializer.

## 29. Dates and Times in Requests/Responses

Choose Java types reflecting semantics:

- `Instant` for absolute points in time.
- `OffsetDateTime` when retaining submitted offsets.
- `LocalDate` for calendar dates without time of day.
- `LocalDateTime` when business logic genuinely deals with local wall-clock times with separate timezone context.

Response example:

~~~json
{
  "createdAt": "2026-11-12T10:15:30Z",
  "businessDate": "2026-11-12"
}
~~~

Never use `LocalDateTime` to represent a global point in time when the API lacks a timezone rule. A string without an offset can be interpreted differently across regions.

## 30. Java Time Configuration and Date Formatting

In Spring Boot, `JavaTimeModule` is typically managed by Jackson auto-configuration when the dependency is present. If manually configuring mappers, ensure the module is registered.

Disable numeric timestamp output:

~~~java
builder.featuresToDisable(
    SerializationFeature.WRITE_DATES_AS_TIMESTAMPS
);
~~~

Custom format:

~~~java
public record ReportRequest(
    @JsonFormat(pattern = "yyyy-MM-dd")
    LocalDate reportDate
) {
}
~~~

Use custom formats only when required by the API contract. ISO-8601 is generally easiest for cross-platform clients.

## 31. `BigDecimal` for Monetary Data

Request:

~~~json
{
  "amount": 123456.7800,
  "currency": "VND"
}
~~~

DTO:

~~~java
public record MoneyRequest(
    @NotNull BigDecimal amount,
    @NotBlank String currency
) {
}
~~~

`BigDecimal` avoids binary floating-point errors from `double`. However, JSON numbers do not force every client to preserve scale/trailing zeros. If scale is part of the contract, test serializers/parsers and clients; consider decimal strings under an explicit schema if lexical preservation is required.

Never use `double` for money just for JavaScript client convenience. Explicitly define precision, scale, rounding modes, and allowed ranges.

## 32. Controlling Numeric Types and Overflow

If a DTO declares `int`:

~~~java
public record QuantityRequest(int quantity) {
}
~~~

JSON numbers outside `int` bounds may raise Jackson mapping errors or coerce depending on settings/version. Never assume every mapper handles overflow identically.

For large integers, use `long` or `BigInteger` per domain range. For decimals, use `BigDecimal`. Add validation like `@Positive`, `@DecimalMin`, or custom constraints post-binding.

Test boundary values:

- `Integer.MIN_VALUE` / `MAX_VALUE`.
- `Long.MIN_VALUE` / `MAX_VALUE`.
- Out-of-range numbers for target types.
- High-digit decimals.
- `null` and strings in place of numbers.

## 33. Unknown Properties and Client Compatibility

When clients send new fields, servers can:

- Reject unknown properties.
- Ignore unknown fields.
- Capture fields in an extension map via `@JsonAnySetter`.

Example:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public record PartnerWebhook(
    String eventId,
    String eventType
) {
}
~~~

With records, class-level annotations apply as supported by your Jackson version. Test actual runtime behavior.

Never enable ignoring unknown fields globally just to suppress errors without reviewing the contract. For internal endpoints needing to catch producer schema errors, strict mode helps. For partner webhooks requiring forward compatibility, tolerant mode may fit better. Test and document explicitly.

## 34. Polymorphic DTOs Over HTTP

When requests have multiple subtypes, JSON needs an explicit discriminator:

~~~json
{
  "type": "card",
  "amount": 250000,
  "lastFour": "1234"
}
~~~

Model example:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "type"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPaymentRequest.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransferRequest.class, name = "bank-transfer")
})
public sealed interface PaymentRequest
    permits CardPaymentRequest, BankTransferRequest {
}
~~~

~~~java
public record CardPaymentRequest(
    BigDecimal amount,
    String lastFour
) implements PaymentRequest {
}
~~~

Allow only explicitly permitted subtypes. Avoid enabling broad default typing on untrusted HTTP inputs; arbitrary type metadata expands deserialization attack surfaces.

## 35. Content Negotiation When Supporting Multiple Formats

If an endpoint supports JSON and XML, Spring needs matching converters and the endpoint can declare multiple media types:

~~~java
@PostMapping(
    consumes = {
        MediaType.APPLICATION_JSON_VALUE,
        MediaType.APPLICATION_XML_VALUE
    },
    produces = {
        MediaType.APPLICATION_JSON_VALUE,
        MediaType.APPLICATION_XML_VALUE
    }
)
public OrderResponse create(
        @RequestBody CreateOrderRequest request) {
    return orderService.create(request);
}
~~~

This is conceptual; for XML to work, corresponding XML modules/converters and XML DTO mappings are needed. Adding `APPLICATION_XML_VALUE` alone does not automatically enable XML support for every DTO.

Test each `Content-Type`/`Accept` pair and confirm the right converter is chosen. If the API only supports JSON, declare JSON explicitly and return 415/406 appropriately for unsupported formats.

## 36. HTTP Status 415 on Wrong `Content-Type`

Suppose a client sends:

~~~http
POST /api/orders
Content-Type: text/plain

{"customerReference":"WEB-1","lines":[]}
~~~

The body looks like JSON yet `Content-Type` is `text/plain`. Spring may not select a JSON converter for `@RequestBody` and will return 415.

This is an HTTP protocol error, not a JSON syntax error. Tests must verify accurate `Content-Type` enforcement.

## 37. HTTP Status 406 on Incompatible `Accept`

If an endpoint only produces `application/json` yet the client sends:

~~~http
Accept: application/xml
~~~

Spring can return `406 Not Acceptable` because no matching converter/representation exists.

Do not force returning JSON regardless of `Accept` if the API contract respects content negotiation. If the API strictly always emits JSON, document that and verify framework behavior.

## 38. Empty Response Bodies and Status 204

Deletion endpoint:

~~~java
@DeleteMapping("/{id}")
public ResponseEntity<Void> delete(@PathVariable long id) {
    orderService.delete(id);
    return ResponseEntity.noContent().build();
}
~~~

`204 No Content` carries no response body. Jackson does not need to serialize `null` as JSON.

Tests should assert status 204 and an empty body. Never expect `Content-Type: application/json` when there is no response representation body.

## 39. Testing HTTP with `MockMvc`

`MockMvc` executes Spring MVC request handling inside a mock servlet environment without opening a real network port. It still exercises controllers, argument resolvers, message converters, validation, and exception handling when tests are configured appropriately.

Test setup example:

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderService orderService;
}
~~~

The mock bean annotation name depends on your Spring Boot/Spring Framework version. Older projects use `@MockBean`. Use the API from your project's managed version.

## 40. Testing POST Requests Through `MockMvc`

~~~java
@Test
void createsOrderFromJson() throws Exception {
    given(orderService.create(any(CreateOrderRequest.class)))
        .willReturn(new OrderResponse(
            501L,
            "WEB-2026-100",
            "PENDING",
            List.of(),
            Instant.parse("2026-11-12T10:15:30Z")
        ));

    mockMvc.perform(post("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "customerReference": "WEB-2026-100",
                  "lines": [
                    {"sku": "BOOK-01", "quantity": 2}
                  ]
                }
                """))
        .andExpect(status().isCreated())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON
        ))
        .andExpect(jsonPath("$.id").value(501))
        .andExpect(jsonPath("$.status").value("PENDING"));
}
~~~

This test passes through Spring MVC's HTTP message conversion. It proves the JSON request binds into the request DTO and the response DTO serializes to JSON.

If your Java version lacks text blocks, use concatenated strings or fixture resources. Avoid generating request bodies with the mapper under test.

## 41. Using Independent Fixtures in `MockMvc`

Instead of embedding long JSON inside tests:

~~~java
String requestJson = Fixtures.readUtf8(
    "http/order/create-v1-valid.json"
);

mockMvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .content(requestJson))
    .andExpect(status().isCreated());
~~~

Expected responses can be compared against fixtures:

~~~java
String expected = Fixtures.readUtf8(
    "http/order/create-v1-response.json"
);

mockMvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .content(requestJson))
    .andExpect(status().isCreated())
    .andExpect(content().json(expected));
~~~

`content().json` typically performs structural JSON comparison with strictness options depending on Spring Test version. When checking for unexpected fields or specific node types, add `JsonNode`/`JsonPath` assertions.

## 42. Testing Validation with `MockMvc`

Invalid fixture:

~~~json
{
  "customerReference": " ",
  "lines": [
    {"sku": "", "quantity": 0}
  ]
}
~~~

Test:

~~~java
mockMvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(invalidJson))
    .andExpect(status().isBadRequest())
    .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
    .andExpect(jsonPath("$.violations").isArray());
~~~

Verify the service was never called:

~~~java
verifyNoInteractions(orderService);
~~~

This confirms requests are rejected at the validation boundary before reaching business logic.

## 43. Testing Malformed JSON with `MockMvc`

Malformed fixture:

~~~json
{"customerReference":"WEB-1","lines":[
~~~

Test:

~~~java
mockMvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(malformedJson))
    .andExpect(status().isBadRequest());
~~~

If the application has `@RestControllerAdvice`, verify error codes and response shapes. Do not assert exact parser messages, as they can change across Jackson versions.

## 44. Testing Wrong `Content-Type`

~~~java
mockMvc.perform(post("/api/orders")
        .contentType(MediaType.TEXT_PLAIN)
        .content(validJson))
    .andExpect(status().isUnsupportedMediaType());
~~~

This test confirms the endpoint rejects `text/plain`. Having JSON-shaped content in the body does not override the declared `Content-Type`.

## 45. Testing Unsupported `Accept`

~~~java
mockMvc.perform(get("/api/orders/501")
        .accept(MediaType.APPLICATION_XML))
    .andExpect(status().isNotAcceptable());
~~~

The result depends on `produces` and registered converters. If the application includes an XML converter, XML may be a valid representation and tests should assert XML instead of 406.

## 46. Testing Field Names and Property Presence

Using JsonPath:

~~~java
mockMvc.perform(get("/api/customers/42")
        .accept(MediaType.APPLICATION_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.firstName").value("Mai"))
    .andExpect(jsonPath("$.passwordHash").doesNotExist());
~~~

If the API uses snake_case:

~~~java
.andExpect(jsonPath("$.first_name").value("Mai"))
~~~

Tests should assert both required fields and absent fields. Explicit checks for sensitive fields prevent accidental exposure when DTOs or mappers change.

## 47. Testing Null and Missing in Responses

If response policies require omitting nulls:

~~~java
mockMvc.perform(get("/api/customers/42"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.middleName").doesNotExist());
~~~

If nulls must be emitted:

~~~java
.andExpect(jsonPath("$.middleName").value(nullValue()))
~~~

Matcher syntax requires appropriate Hamcrest imports. The key is distinguishing an absent property from a property present with `null`.

## 48. Testing Dates/Times and Timezones Over HTTP

Response fixture:

~~~json
{
  "createdAt": "2026-11-12T10:15:30Z"
}
~~~

Test:

~~~java
mockMvc.perform(get("/api/orders/501"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.createdAt")
        .value("2026-11-12T10:15:30Z"));
~~~

Do not use current time in expected values. Pin `Instant` in mocked services and assert the exact wire format.

## 49. Testing `BigDecimal` Over HTTP

Response fixture:

~~~json
{
  "amount": 123.4500
}
~~~

When comparing numeric values alone, JsonPath or `JsonNode` compares appropriately. If scale/trailing zeros belong to the contract, inspect raw numeric tokens or use `String` representations per API rules.

Never use Java `double` in tests to construct expected amounts. Use `new BigDecimal("123.4500")` to avoid injecting binary rounding errors into test data.

## 50. Differences Between `@WebMvcTest` and `@SpringBootTest`

`@WebMvcTest` focuses on the web slice:

- Controllers.
- Selected MVC configuration.
- `HttpMessageConverter`s.
- Validation and controller advice per test configuration.

Service dependencies are normally mocked.

`@SpringBootTest` loads a broader application context and suits verifying real integrated wiring:

- Production `ObjectMapper` bean.
- Custom modules.
- Converter configuration.
- Controller advice.
- Filters/interceptors.
- Security chains if enabled in tests.

Slice tests are fast and focused. Full-context tests are slower yet verify more real wiring. Use both with clear goals.

## 51. Real HTTP Tests Using a Random Port

When testing the real server/container and network boundary, start Spring Boot on a random port:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpIntegrationTest {

    @Autowired
    TestRestTemplate restTemplate;
}
~~~

Sending requests via client:

~~~java
HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));

HttpEntity<String> request =
    new HttpEntity<>(requestJson, headers);

ResponseEntity<String> response = restTemplate.postForEntity(
    "/api/orders",
    request,
    String.class
);
~~~

This test hits a real HTTP server running on a random port. It catches issues in filters, server settings, compression, or converter wiring that `MockMvc` might not fully exercise.

## 52. `WebTestClient` in Reactive Applications

In Spring WebFlux applications, requests/responses go through codecs rather than Spring MVC `HttpMessageConverter`s. `WebTestClient` is the fitting HTTP testing tool:

~~~java
webTestClient.post()
    .uri("/api/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .bodyValue(request)
    .exchange()
    .expectStatus().isCreated()
    .expectHeader().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON
    )
    .expectBody()
    .jsonPath("$.status").isEqualTo("PENDING");
~~~

WebFlux has its own codec configuration and backpressure model. Do not apply MVC `MappingJackson2HttpMessageConverter` config directly to WebFlux. Configure `Jackson2JsonEncoder`/`Decoder` via WebFlux codecs for your exact version.

## 53. Testing Client Serialization Independently

When a service calls another API via `RestClient`, `WebClient`, or `RestTemplate`, the client also has a serialization boundary:

~~~text
Service DTO
    |
    v
HTTP client converter/codec
    |
    v
Request bytes
    |
    v
Remote API
~~~

Client tests should verify:

- Method and URL.
- `Content-Type` and `Accept`.
- Request DTO serializes accurately.
- Response JSON deserializes accurately.
- Error statuses are handled cleanly.

You can use `MockRestServiceServer` for `RestTemplate`/`RestClient` on supported versions, `WebClient` mock servers, or WireMock/MockWebServer for HTTP integration. Specific tools depend on your project's HTTP client stack.

## 54. Never Test Only by Calling Controller Methods Directly

A unit test calling:

~~~java
OrderResponse response = controller.create(request);
~~~

only tests method logic. It skips:

- `HttpMessageConverter`.
- Jackson HTTP serialization/deserialization.
- Content negotiation.
- MVC-triggered request validation.
- Controller advice and exception resolvers.
- Filters and interceptors.

Controller unit tests still help test orchestration logic, yet do not prove DTOs survive HTTP intact. Keep at least one layer of `MockMvc` or HTTP integration tests for contracts.

## 55. Verifying the HTTP Mapper Matches the Injected Mapper

In some tests, injecting `ObjectMapper` lets you compare output:

~~~java
String direct = objectMapper.writeValueAsString(responseDto);
~~~

Yet actual MVC responses also depend on converters. To verify:

1. Call the endpoint with `MockMvc`.
2. Capture the response body.
3. Parse the response body into `JsonNode` or compare against fixtures.
4. Check `Content-Type` and status.

Never assume HTTP converters use the same mapper simply because an `ObjectMapper` bean exists in the context; prove it via actual HTTP requests or inspect converter configuration in tests.

## 56. Using `@JsonTest` for DTO-Level Tests

Spring Boot offers `@JsonTest` to test serialization/deserialization under the Jackson slice config:

~~~java
@JsonTest
class OrderResponseJsonTest {

    @Autowired
    JacksonTester<OrderResponse> json;

    @Test
    void writesExpectedResponse() throws Exception {
        OrderResponse response = OrderFixtures.response();

        assertThat(json.write(response))
            .isEqualToJson(
                Fixtures.readUtf8(
                    "http/order/order-response-v1.json"
                )
            );
    }
}
~~~

`@JsonTest` fits verifying DTOs and mapper configuration. It does not replace `MockMvc` tests because it skips routes, statuses, `Content-Type`, and full MVC request handling.

## 57. Verifying Custom Serializers Over HTTP

Suppose `Money` has a custom serializer:

~~~java
public record Money(BigDecimal amount, String currency) {
}
~~~

The API may require:

~~~json
{
  "amount": "123.4500",
  "currency": "VND"
}
~~~

DTO:

~~~java
public record PaymentResponse(Money total) {
}
~~~

Serializer unit tests verify `Money` mapping. `MockMvc` tests verify the serializer is registered on the mapper used by MVC converters. Testing only the custom serializer in isolation can miss failing to register the module inside the application context.

## 58. DTO and Nested Entity Mapping

Services should translate domain/entities into response DTOs:

~~~java
public OrderResponse toResponse(Order order) {
    List<OrderLineResponse> lines = order.getLines()
        .stream()
        .map(line -> new OrderLineResponse(
            line.getSku(),
            line.getQuantity(),
            line.getUnitPrice()
        ))
        .toList();

    return new OrderResponse(
        order.getId(),
        order.getCustomerReference(),
        order.getStatus().name(),
        lines,
        order.getCreatedAt()
    );
}
~~~

Test this mapping separately to confirm domain data converts accurately to response DTOs. Then run HTTP tests to confirm DTOs write properly.

Separating mapping tests from HTTP serialization tests isolates failures:

- Domain-to-DTO mapping bugs.
- Jackson serialization bugs.
- Spring converter misconfiguration.

## 59. Never Call Services or Repositories Inside Custom Serializers

Serializers/deserializers should focus purely on representation conversion. If a serializer queries the database for customer names or calls a service for permissions, every response write can cause N+1 queries or unstable latency.

Load required data in the service and pass it into response DTOs. Jackson only converts DTOs into wire data.

This keeps serialization easy to test, easy to benchmark, and free of side effects when mappers run.

## 60. Testing Empty Body Errors

Requests with a mandatory `@RequestBody` and empty body trigger body read errors:

~~~http
POST /api/orders
Content-Type: application/json
Content-Length: 0
~~~

Tests should verify status codes and error envelopes per contract. If an endpoint intentionally allows optional bodies, use `required = false` or design a separate endpoint explicitly.

Never let an empty body silently construct an all-null DTO and execute business logic.

## 61. Testing Oversized Request Bodies

Bean Validation executes only after Jackson binds the object. Therefore, `@Size` on fields does not protect the application from huge bodies prior to parsing.

Place limits at:

- Reverse proxies/API gateways.
- Servlet containers/request handlers.
- Multipart/file upload configurations.
- Message brokers.
- Bounded input streams or body-reading layers.

In addition to body size, bound nesting depth, string lengths, number lengths, and collection sizes.

Integration tests should confirm oversized requests are rejected with appropriate statuses and never reach service logic.

## 62. Testing Unicode and Escaping

HTTP fixtures should include Unicode data:

~~~json
{
  "name": "Nguyễn Thị Mai",
  "city": "Đà Nẵng",
  "note": "A & B < C"
}
~~~

Tests confirm:

- UTF-8 is handled properly.
- Vietnamese diacritics are preserved.
- JSON escaping is valid.
- Strings are not double-encoded or double-decoded.

Do not compare responses byte-for-byte unless canonical encoding is required. Parsing JSON and comparing values is usually more resilient.

## 63. Preventing Double-Encoded JSON

A common mistake is serializing an object to a JSON `String` and returning that `String` from a controller:

~~~java
@GetMapping
public String get() throws JsonProcessingException {
    return mapper.writeValueAsString(response);
}
~~~

Spring may treat `String` as plain response text via the `String` converter or handle media types based on configuration. When controllers return objects:

~~~java
@GetMapping
public OrderResponse get() {
    return response;
}
~~~

Spring uses the JSON converter to serialize exactly once.

Only serialize to `String` manually when an endpoint genuinely intends to return raw JSON text with explicitly controlled `Content-Type`/headers. Normally, return DTOs.

## 64. Avoid Returning `JsonNode` When the Contract Is a Stable DTO

Controllers can return `JsonNode` for dynamic responses:

~~~java
public JsonNode getDynamicPayload() {
    return dynamicPayload;
}
~~~

This fits when data genuinely has a dynamic schema or acts as a JSON proxy. However, for stable API contracts, strongly typed response DTOs make it:

- Easier to validate and document.
- Easier to refactor.
- Safer via compile-time checking.
- Free of accidental dynamic fields.

When returning `JsonNode`, test schema/shape and enforce size/nesting limits as needed.

## 65. Testing Unknown Fields in HTTP Requests

Create a fixture:

~~~json
{
  "customerReference": "WEB-1",
  "lines": [],
  "admin": true
}
~~~

If the API is strict, tests expect 400 due to unknown properties. If tolerant, tests verify `admin` is ignored and cannot elevate privileges. Client-supplied fields must never flip sensitive flags.

For request DTOs, strictness is a contract choice. For versioned partner webhooks/events, tolerant mode aids forward compatibility. Test and document explicitly.

## 66. Testing Request DTO Backward Compatibility

When adding new fields:

- Do old payloads lacking the new field still deserialize?
- Are defaults for new fields accurate?
- Does explicit null behave differently from missing?
- Do older responses remain unaffected?
- Can older clients understand new responses?

Preserve request fixtures from previous API versions and run them against the current mapper. If the API versions via paths/headers, organize fixtures by version.

Never overwrite old fixtures with the new shape and lose proof of backward compatibility.

## 67. Testing Response Contracts After DTO Changes

When adding fields to response DTOs, strict clients can break. Testing full expected responses catches newly introduced fields.

If a new field is a breaking change, consider API versioning or compatible rollouts. If additive fields are allowed, update contract fixtures and docs.

Never rename JSON fields or enum wire values simply because Java properties were refactored. Wire names are external contracts.

## 68. API Versioning and Version-Specific DTOs

Separate DTOs per API version:

~~~java
public record OrderResponseV1(
    long id,
    String status
) {
}

public record OrderResponseV2(
    long id,
    String status,
    Instant createdAt
) {
}
~~~

Domain services can share a single internal model, while mappers project into version-specific response DTOs.

Avoid overloading a single DTO with hidden flags for every version if doing so obscures wire contracts. Version-specific DTOs clarify each API's fields and defaults.

## 69. `Content-Length` and Streaming Responses

When streaming responses directly to an `OutputStream`, the server may not know `Content-Length` before serializing. HTTP servers/containers can use chunked transfer encoding or protocol-appropriate framing.

Do not buffer huge responses just to manually set `Content-Length` if the server can stream. If clients or gateways demand `Content-Length`, weigh buffering costs and enforce size caps.

Streaming responses reduce serialized byte buffering, yet source object graphs can still sit on the heap. For huge datasets, stream item-by-item rather than building a giant `List` and serializing it.

## 70. Streaming JSON Over HTTP

For large array responses, `StreamingResponseBody` can be used in Spring MVC:

~~~java
@GetMapping(
    value = "/api/orders/export",
    produces = MediaType.APPLICATION_JSON_VALUE
)
public StreamingResponseBody export() {
    return outputStream -> {
        try (JsonGenerator generator =
                 jsonFactory.createGenerator(outputStream)) {
            generator.writeStartArray();
            for (OrderExportRow row : exportService.streamRows()) {
                mapper.writeValue(generator, row);
            }
            generator.writeEndArray();
        }
    };
}
~~~

This is an illustrative example. Verify generator and stream closing under framework ownership, mid-stream failure handling, and transaction/cursor lifecycles. `StreamingResponseBody` runs on an async executor; configure appropriate thread pools and timeouts.

When using repository `Stream`s, close streams and release resources cleanly after writing responses. Never hold database cursors open after clients disconnect.

## 71. Distinguishing Spring MVC vs. WebFlux When Configuring Jackson

Spring MVC:

- Servlet requests/responses.
- `HttpMessageConverter`.
- `MappingJackson2HttpMessageConverter` for Jackson 2.
- `MockMvc` for HTTP slice tests.

Spring WebFlux:

- Reactive requests/responses.
- `HttpMessageReader`/`HttpMessageWriter` and codecs.
- `Jackson2JsonDecoder`/`Encoder` in typical Jackson 2 setups.
- `WebTestClient` for testing.

Never copy MVC converter configurations blindly to WebFlux. Pick APIs matching your active stack.

## 72. Testing HTTP Clients and Servers with Shared Fixtures

In service-to-service systems, one fixture can serve both sides:

- Server tests load fixtures to verify endpoints accept requests.
- Client tests compare client-emitted requests against fixtures.

However, never use output from the client implementation as the expected input for server tests if both share a potentially buggy DTO/configuration. Fixtures must come from contracts or reviewed examples.

Organize fixtures by direction:

~~~text
http/
  order/
    client-request/
    server-request/
    server-response/
    client-response/
~~~

## 73. Testing Response Headers Beyond `Content-Type`

APIs may require:

- `Location` on resource creation.
- `Cache-Control`.
- `ETag`.
- Correlation/request IDs.
- `Content-Disposition` on file downloads.
- `Retry-After` on rate limits.

Jackson only handles bodies. HTTP tests must assert headers and statuses alongside bodies.

Resource creation example:

~~~java
return ResponseEntity
    .created(URI.create("/api/orders/" + response.id()))
    .body(response);
~~~

Test:

~~~java
.andExpect(status().isCreated())
.andExpect(header().string("Location", "/api/orders/501"))
~~~

## 74. Never Let Error Handlers Accidentally Return Status 200

If controller advice catches an exception and returns an error object without setting status, the framework might return 200 depending on method signature.

Use `ResponseEntity` or `@ResponseStatus` to set status explicitly:

~~~java
return ResponseEntity
    .status(HttpStatus.BAD_REQUEST)
    .body(error);
~~~

Tests must assert both status and error body. Clients typically drive retry, auth, and validation behavior from status codes, not just JSON body text.

## 75. Security and Jackson Polymorphism Over HTTP

Never enable broad default typing for untrusted HTTP payloads without an allowlist and safe design. Type metadata allows input to influence instantiated Java types; broad configurations open deserialization vulnerabilities.

When polymorphism is needed:

- Use explicit base types.
- Declare permitted subtypes.
- Use stable discriminators.
- Reject unknown subtypes per policy.
- Test payloads carrying unknown type IDs.

Request DTOs should be simple types with no dangerous behavior inside constructors/setters.

## 76. Never Let HTTP Data Choose Arbitrary Classes

Avoid designs like:

~~~json
{
  "@class": "some.runtime.Type",
  "value": "..."
}
~~~

if type IDs can point to arbitrary classes. APIs should publish an approved subtype set and map discriminators solely to safe DTOs.

For external webhooks or events, authenticate senders and verify schemas/versions before business processing. Jackson deserialization never substitutes for authentication/authorization.

## 77. Request Bodies and Logging

Never log full request/response bodies by default. Payloads can hold:

- PII.
- Tokens or credentials.
- Payment data.
- Internal secrets.
- User content.

Log controlled metadata:

- route/operation.
- content type.
- body size.
- duration.
- status.
- correlation id.
- error category.

When debugging payloads, use controlled sampling and redaction, short retention, and restricted access. Never let exception messages or parser snippets leak body contents unintentionally.

## 78. Verifying Actual `ObjectMapper` Config in Integration Tests

To check the mapper bean:

~~~java
@SpringBootTest
class JacksonConfigurationTest {

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void usesExpectedDateConfiguration() throws Exception {
        Instant instant = Instant.parse("2026-11-12T10:15:30Z");
        String json = objectMapper.writeValueAsString(instant);
        assertEquals("\"2026-11-12T10:15:30Z\"", json);
    }
}
~~~

This tests the mapper bean directly. `MockMvc`/HTTP tests are still needed to confirm MVC converters enforce the same policy.

If the application defines multiple mappers, inject via qualifiers or explicit bean names. Never assume a single `ObjectMapper` bean exists if custom mapper profiles exist.

## 79. Inspecting Registered `HttpMessageConverter`s

In MVC configuration tests, you can inspect `RequestMappingHandlerAdapter` or converter lists to see which converters Spring uses. However, black-box `MockMvc` tests are usually more valuable because they verify end-to-end observable results.

When registering custom converters:

~~~java
@Configuration
public class WebConfiguration implements WebMvcConfigurer {

    @Override
    public void extendMessageConverters(
            List<HttpMessageConverter<?>> converters) {
        // Modify existing converters or add an intentional converter.
    }
}
~~~

Prefer extending existing converters when keeping default converters. Overriding `configureMessageConverters` can alter the default converter list depending on configuration; understand the impact before using it.

## 80. Using a Custom `ObjectMapper` for a Dedicated Converter

If an endpoint requires a distinct format, create a dedicated converter with its own mapper and restrict its media types or target types. Avoid two converters capable of reading/writing the same types and media types with conflicting configs, as converter ordering will affect outcomes.

Multi-mapper configurations should clarify:

- Which mapper serves the public API?
- Which mapper serves partner formats?
- Which mapper serves internal events?
- Which converter selects which mapper?
- Which endpoint accepts which media types?

Test over HTTP to confirm converter routing is unambiguous.

## 81. Testing That Responses Omit Internal Fields

A safety test:

~~~java
mockMvc.perform(get("/api/customers/42")
        .accept(MediaType.APPLICATION_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value(42))
    .andExpect(jsonPath("$.email").value("mai@example.test"))
    .andExpect(jsonPath("$.passwordHash").doesNotExist())
    .andExpect(jsonPath("$.admin").doesNotExist());
~~~

If internal fields are later added to entities or response DTOs, this test catches accidental public exposure.

## 82. Verifying HTTP Response Collection Shapes

If an API returns a list:

~~~json
[
  {"id": 1, "status": "PENDING"},
  {"id": 2, "status": "PAID"}
]
~~~

Tests should verify the root is an array, element count, and order when meaningful:

~~~java
mockMvc.perform(get("/api/orders"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$").isArray())
    .andExpect(jsonPath("$.length()").value(2))
    .andExpect(jsonPath("$[0].id").value(1));
~~~

Never accidentally wrap responses in `{ "items": [...] }` when the contract specifies a root array, or vice versa.

## 83. Testing Unknown Enum and Discriminator Errors

Fixtures:

~~~json
{
  "status": "UNKNOWN_NEW_STATUS"
}
~~~

or:

~~~json
{
  "type": "unregistered-payment",
  "amount": 100
}
~~~

Tests must verify the API returns the expected status/error code and does not invoke services when mapping fails. Never fall back from unknown subtypes to a default subtype without an explicit policy.

When forward compatibility is needed, use an `UNKNOWN` enum constant or string wrapper; define behavior explicitly.

## 84. Producer-Consumer Contract Testing

When multiple services exchange JSON, HTTP fixtures can become part of contract tests:

- Producer tests verify response JSON.
- Consumer tests verify request/response fixtures read cleanly.
- Contract tests verify field names, types, required/optional flags, and enum values.

OpenAPI schemas, JSON Schema, or contract-testing tools can be used depending on ecosystem. Jackson unit tests only confirm mapping; they do not prove producer and consumer agree on the full API.

## 85. Checking OpenAPI and DTO Annotations

When using springdoc or Swagger/OpenAPI, DTO annotations can generate schemas/docs. However, Jackson annotations and OpenAPI schema annotations serve different purposes.

Verify generated docs match real wire behavior:

- Field names.
- Required/optional status.
- Nullability.
- Enum values.
- Date/time formats.
- Nested objects and arrays.
- Discriminators.

OpenAPI schemas can misdescribe wire behavior if relying solely on Java names or missing schema annotations. Tests and reviews should inspect both schemas and HTTP fixtures.

## 86. Testing `Content-Type` and Charsets

JSON over HTTP normally uses UTF-8. Clients should send `application/json`. If a charset is specified, servers/frameworks handle it per media-type rules and version.

Never convert bodies to `String` using the OS default charset. When reading fixture bytes in tests, specify UTF-8 explicitly.

Unicode tests catch charset decoding bugs, double encoding, or corrupted characters in responses.

## 87. Testing Gzip and Compression

If server/client enables gzip:

- `Content-Type` still describes representation, e.g., `application/json`.
- `Content-Encoding` describes compression, e.g., `gzip`.
- `Content-Length`, if sent, reflects compressed bytes.

Compression operates outside the Jackson serializer. Uncompressed JSON bytes and compressed HTTP bytes are two different metrics.

Integration tests can send `Accept-Encoding: gzip` and assert `Content-Encoding` if the server supports compression. Never compare compressed bytes directly against text JSON fixtures.

## 88. Testing Requests Interrupted Mid-Stream by Clients

For large bodies or streaming requests, clients can close connections while the server is still reading. Parsers may throw `IOException` or servlet containers may report client aborts.

The application must:

- Not misclassify every `IOException` as malformed JSON.
- Release streams/resources.
- Never execute business logic on incomplete bodies.
- Log error categories and trace IDs.
- Avoid infinite retries on disconnected requests.

Disconnect integration tests are harder in `MockMvc`; use real HTTP clients and server tests when streaming flows are critical.

## 89. Testing Timeouts and Request Limits

HTTP latency can come from:

- Clients sending bodies slowly.
- Servers waiting on bodies.
- Jackson parsing/binding.
- Validation.
- Service/database execution.
- Jackson serialization.
- Clients reading responses slowly.

Set timeouts at server/client layers and measure segments separately. The Jackson parser is not a network timeout mechanism. For large request bodies, enforce both size limits and read timeouts.

## 90. Testing Response Serialization Failures

Successful deserialization does not guarantee response serialization succeeds. Custom serializers can throw exceptions, lazy entities can hit closed database sessions, or object graphs can contain cycles.

Response tests should invoke real endpoints with representative data and verify:

- Accurate status.
- Accurate body.
- Accurate `Content-Type`.
- Zero serialization exceptions.
- Zero leaked internal fields.

If a serialization exception occurs after response writing starts, the server may no longer be able to return a standard error JSON. Avoid opening response streams prematurely before fallible steps finish when contracts require consistent error bodies.

## 91. Testing Circular References

Bidirectional entities:

~~~text
Order -> Customer -> Orders -> Order -> ...
~~~

Direct serialization can trigger recursion or require reference annotations. DTOs produce explicitly directed response graphs without mirroring all persistence relationships.

When reference metadata is genuinely needed, use appropriate Jackson annotations like `@JsonManagedReference`/`@JsonBackReference` or `@JsonIdentityInfo` after designing the contract. Test JSON output to confirm no infinite loops occur and clients understand the shape.

## 92. Testing Lazy Loading and N+1 Queries During Serialization

Jackson calls getters to read properties. If entity getters touch lazy relationships, serialization can trigger database queries.

Consequences:

- Response latency scales with item count.
- N+1 query storms.
- `LazyInitializationException` when sessions close.
- Unexpectedly huge payloads.

Mapping entities to DTOs inside the transaction/service layer keeps fetched data controlled. Never let Jackson drive database queries by traversing entity graphs.

## 93. Testing Immutable DTOs and Constructors

Immutable DTOs limit invalid states:

~~~java
public record CustomerRequest(
    @NotBlank String name,
    @Email String email
) {
}
~~~

Jackson uses creators/constructors to instantiate records. HTTP tests should check:

- Property names match component names or `@JsonProperty`.
- Missing/null behavior.
- Type coercion.
- Post-construction validation.

If using immutable classes with custom constructors, `@JsonCreator` and `@JsonProperty` or parameter metadata may be needed depending on compiler flags and Jackson version.

## 94. Testing Read-Only and Write-Only Fields

A field may appear only in requests or only in responses:

- Passwords may be accepted on account creation yet never returned.
- `createdAt` is returned only by server management.

Separate DTOs are the clearest approach. Jackson also offers `JsonProperty.Access.READ_ONLY`/`WRITE_ONLY` in certain designs:

~~~java
public class AccountDto {
    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String password;

    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    private Instant createdAt;
}
~~~

When sharing a bidirectional DTO, test both requests and responses to confirm fields never leak in the wrong direction. For sensitive data, separate DTOs are easier to audit.

## 95. Testing Endpoint-Specific Naming and Formatting

A global mapper applies naming strategies/date formats across endpoints. If a partner needs a custom format, never mutate the global mapper just for that endpoint.

Options:

- Create a DTO with explicit annotations.
- Create a dedicated mapper profile.
- Create a dedicated converter for a custom media type.
- Use an endpoint adapter mapping internal DTOs to partner DTOs.

Endpoint tests must confirm the intended mapper/converter is selected.

## 96. Separating Mapping Unit Tests from HTTP Integration Tests

A balanced test suite can include:

| Test Type | What It Verifies |
|---|---|
| DTO mapping tests | Domain/entity → request/response DTO |
| Jackson DTO tests | DTO ↔ JSON via `ObjectMapper` |
| MVC slice tests | Routes, converters, validation, statuses, JSON bodies |
| Full HTTP integration tests | Server, filters, security, network behavior |
| Contract tests | Producer/consumer schema alignment |

Not every test case needs a full application context. Pick the smallest test proving the target behavior, backed by integration tests guarding critical HTTP paths.

## 97. Reference Package Structure

~~~text
com.example.orders/
  api/
    OrderController.java
    request/
      CreateOrderRequest.java
      CreateOrderLineRequest.java
    response/
      OrderResponse.java
      OrderLineResponse.java
    error/
      ApiError.java
      ApiExceptionHandler.java
  application/
    OrderService.java
  domain/
    Order.java
    OrderLine.java
  infrastructure/
    persistence/
      OrderEntity.java
      OrderRepository.java
    jackson/
      JacksonConfiguration.java
~~~

This package layout is a suggestion, not a strict mandate. What matters is keeping clear boundaries between API DTOs, domain models, and persistence models.

## 98. Reference Test Structure

~~~text
src/test/java/com/example/orders/
  api/
    OrderControllerTest.java
    OrderHttpIntegrationTest.java
    ApiExceptionHandlerTest.java
  api/request/
    CreateOrderRequestJsonTest.java
  api/response/
    OrderResponseJsonTest.java
  application/
    OrderServiceTest.java

src/test/resources/http/orders/
  request/
    create-v1-valid.json
    create-v1-invalid.json
    create-v1-unknown-field.json
  response/
    create-v1-201.json
    validation-error-v1.json
~~~

Request and response fixtures are separated. DTO tests focus on Jackson mapping; controller tests focus on HTTP contracts.

## 99. Example End-to-End Flow in a Test

An integration test can:

1. Load a valid create request fixture.
2. Send a POST with `Content-Type` and `Accept` set to `application/json`.
3. Verify the controller received the right DTO by inspecting service invocations or responses.
4. Assert status 201.
5. Assert `Content-Type`.
6. Compare response JSON against an independent fixture.
7. Assert the `Location` header if the endpoint creates a resource.
8. Verify zero internal fields appear.

This exercises the entire HTTP path seen by clients. With mocked services/databases, this is an MVC integration test; with a real database and server, it is a full integration test.

## 100. Checklist When Adding DTOs to a New Endpoint

Before releasing an endpoint:

- Define separate request and response DTOs.
- Never bind directly onto entities holding internal fields.
- Define required, optional, nullable, and default fields.
- Define JSON property names and enum wire values.
- Choose numeric/date types matching semantics.
- Add validation and cascade validation for nested objects.
- Choose an unknown-property policy.
- Configure `ObjectMapper` via Spring management.
- Confirm custom modules are active on HTTP converters.
- Declare `consumes`/`produces`.
- Handle malformed bodies, validation failures, and business errors.
- Return stable status codes and error envelopes.
- Enforce request size and parser limits.
- Maintain independent read and write fixtures.
- Test using `MockMvc` or `WebTestClient` matching your stack.
- Test `Content-Type`, `Accept`, nulls, unknown fields, and Unicode.
- Verify responses leak no internal fields.
- Verify OpenAPI/schemas if contracts are published.

## 101. HTTP Data Verification Workflow

A repeatable workflow for each endpoint:

1. Write request DTOs from the contract.
2. Write response DTOs from the contract.
3. Define mappings to and from domain/entities.
4. Configure validation and error handling.
5. Verify Spring's mappers/converters use the right modules and naming/date policies.
6. Prepare independent request fixtures.
7. Prepare independent expected response fixtures.
8. Write DTO-level Jackson tests.
9. Write `MockMvc`/`WebTestClient` tests for valid requests.
10. Test malformed JSON, type mismatches, validation, unknown properties, and null/missing cases.
11. Test `Content-Type`, `Accept`, and status codes.
12. Test response headers and excluded internal fields.
13. Run full HTTP integration tests for critical flows.
14. Verify contract/schema and client compatibility.

Diagram:

~~~text
API contract
    |
    v
Request DTO + Response DTO
    |
    v
Spring Jackson configuration
    |
    v
Controller + validation + service
    |
    v
HTTP fixture tests
    |
    v
MockMvc / WebTestClient
    |
    v
Full HTTP integration / contract tests
~~~

## 102. Common Integration Mistakes

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Request JSON does not bind | Wrong `Content-Type` or mismatched converter | Check request headers and converters |
| Fields always null | Wrong property name, creator, or mapper config | Deserialize fixture and inspect DTO |
| Date/time fails | Missing Java Time module or format mismatch | Test Spring mapper and HTTP |
| Unknown field causes 400 | Strict policy enabled | Clarify tolerant/strict contract |
| Validation does not run | Missing `@Valid` or validation dependency | Test `MockMvc` with invalid fixture |
| Response field missing | `@JsonInclude`, view, or DTO mapping | Compare against response fixture |
| Response leaks internal field | Returned entity or overly broad DTO | Assert field absence |
| 415 | Unsupported request `Content-Type` | Check `consumes`/converters |
| 406 | `Accept` incompatible with `produces` | Check `Accept` and response converters |
| Response JSON double-quoted | Controller returned JSON as `String` | Return DTO for converter serialization |
| Latency spikes on serialize | Lazy loading or custom serializer I/O | Profile and check DTO mapping |
| Direct tests pass yet HTTP fails | Tests bypassed `HttpMessageConverter` | Use `MockMvc`/HTTP tests |

## 103. Practical Principles

- Use separate DTOs for requests and responses at the HTTP boundary.
- Let Spring `HttpMessageConverter` handle Jackson mapping.
- Use the Spring Boot–managed `ObjectMapper` configured before serving requests.
- Never create new mappers in controllers or per request.
- Keep Jackson versions aligned via dependency management.
- Declare `Content-Type`, `Accept`, `consumes`, and `produces` explicitly.
- Separate parse errors, binding errors, validation errors, and business errors.
- Use `@Valid` on request DTOs and cascade validation onto nested objects/collections.
- Define missing, null, empty, default, and unknown-property rules clearly.
- Use `BigDecimal` for accurate decimals and date/time types reflecting timezone semantics.
- Never enable broad polymorphic default typing on untrusted HTTP input.
- Never return entities directly or let Jackson trigger lazy database access.
- Standardize error responses and HTTP statuses.
- Test DTOs with independent fixtures.
- Test controllers through `MockMvc` or `WebTestClient`, not just direct method calls.
- Assert statuses, headers, `Content-Type`, and response bodies.
- Test required fields, forbidden fields, Unicode, enums, dates/times, and numeric boundaries.
- Enforce body size limits at transport and parser structure limits appropriately.
- Never log full payloads or sensitive data.
- Maintain fixtures per API/schema version to guard compatibility.

Integrating DTOs with Spring is only complete when data flows over HTTP exactly matching the contract clients observe. DTOs define the data shape, Jackson translates between wire formats and Java, and Spring picks converters, runs validation, and produces HTTP responses. By configuring mappers inside the application context, separating request/response DTOs, handling errors explicitly, and verifying with fixtures through `MockMvc` or HTTP integration tests, boundary-only bugs are caught before release.
