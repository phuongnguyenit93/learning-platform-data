# The Role of Jackson-Based HTTP Message Converters

In Spring MVC, controllers typically work with Java objects: they accept a request DTO, call a service, and return a response DTO. Clients, on the other hand, send and receive data over HTTP as bytes. The HTTP message converter is the intermediary layer that transforms between the two sides: reading an HTTP body into a Java object and writing a Java object to an HTTP body.

For JSON, Spring typically uses `MappingJackson2HttpMessageConverter`. This converter integrates Jackson's `ObjectMapper` into the Spring MVC request/response lifecycle. As a result, controllers can use `@RequestBody`, `@ResponseBody`, or `ResponseEntity` without manually reading streams, calling `readValue()`, or writing JSON in every endpoint.

Understanding the role of the converter explains why the same DTO can be read or written differently depending on `Content-Type`, `Accept`, `ObjectMapper` configuration, converter ordering, and endpoint media types. This lesson walks through the read/write flow, how Spring selects a converter, how to configure Jackson in Spring Boot, error handling, testing, and security and performance considerations.

## 1. HTTP Bodies and Java Objects Are Different Data Forms

HTTP transmits data in request and response bodies as bytes. For example, a client sends:

~~~http
POST /api/orders
Content-Type: application/json

{
  "customerId": "CUS-100",
  "quantity": 2
}
~~~

The controller wants to receive an object:

~~~java
@PostMapping("/api/orders")
public OrderResponse create(@RequestBody CreateOrderRequest request) {
    return orderService.create(request);
}
~~~

There is a conversion step here:

~~~text
HTTP request bytes
       |
       v
HTTP message converter
       |
       v
Jackson ObjectMapper
       |
       v
CreateOrderRequest
       |
       v
Controller / application service
~~~

When returning a response, the conversion direction reverses:

~~~text
OrderResponse
       |
       v
Jackson ObjectMapper
       |
       v
HTTP message converter
       |
       v
HTTP response bytes
~~~

The converter is responsible for bridging Spring's HTTP abstraction with the library handling a specific format. The controller simply declares the expected data type and lets Spring perform the conversion.

## 2. What Is HttpMessageConverter?

`HttpMessageConverter<T>` is a strategy interface in the Spring Framework. Each converter supports one or more Java types and media types.

Main responsibilities:

- Determine which Java types and media types the converter can read.
- Read the body of an `HttpInputMessage` into a Java object.
- Determine which Java types and media types the converter can write.
- Write a Java object to an `HttpOutputMessage`.
- Expose the list of supported media types.

Common converters include:

| Converter | Format or Data Type |
|---|---|
| `StringHttpMessageConverter` | Plain text strings |
| `ByteArrayHttpMessageConverter` | Byte arrays |
| `ResourceHttpMessageConverter` | Spring Resource |
| `FormHttpMessageConverter` | Form data |
| `MappingJackson2HttpMessageConverter` | JSON via Jackson 2 |
| `Jaxb2RootElementHttpMessageConverter` | XML via JAXB when configured |
| `ProtobufHttpMessageConverter` | Protocol Buffers when the corresponding module is present |

Spring can register multiple converters in the same application. A converter is selected based on data type, media type, and its position in the converter list.

## 3. What Does MappingJackson2HttpMessageConverter Do?

`MappingJackson2HttpMessageConverter` is the converter that integrates Jackson Databind with Spring MVC. It uses an `ObjectMapper` to read JSON into Java objects and serialize Java objects to JSON.

Main tasks:

1. Recognize supported JSON media types.
2. Check whether a Java type can be deserialized/serialized.
3. Read the HTTP input stream through Jackson's parser and Databind.
4. Write objects to the HTTP output stream using Jackson's generator.
5. Work with Jackson's mapper configuration, modules, serializers, deserializers, and annotations.
6. Report conversion errors for Spring MVC to handle at the web layer.

In Spring Framework 6.x, the class is still named `MappingJackson2HttpMessageConverter` when the application uses Jackson 2. The number 2 in the class name distinguishes the Jackson 2 integration line. If a project upgrades to a newer generation of Jackson or Spring, check the corresponding converter in the active version instead of assuming APIs from old class names.

## 4. Where Does the Converter Sit in the Spring MVC Lifecycle?

For controllers using `@RequestBody`, Spring MVC invokes the message converter reading mechanism to turn the request body into a method parameter. For controllers returning an object via `@ResponseBody` or `ResponseEntity`, Spring invokes the message converter writing mechanism to produce the response body.

Request flow:

~~~text
Client
  |
  | HTTP request + Content-Type
  v
DispatcherServlet
  |
  v
HandlerMapping / HandlerAdapter
  |
  v
RequestResponseBodyMethodProcessor
  |
  v
HttpMessageConverter selection
  |
  v
MappingJackson2HttpMessageConverter
  |
  v
ObjectMapper.readValue(...)
  |
  v
Controller method argument
~~~

Response flow:

~~~text
Controller return value
  |
  v
ResponseBody / ResponseEntity handling
  |
  v
Content negotiation
  |
  v
HttpMessageConverter selection
  |
  v
MappingJackson2HttpMessageConverter
  |
  v
ObjectMapper.writeValue(...)
  |
  v
HTTP response body
~~~

Internal component names help visualize the mechanism, though applications rarely need to call `RequestResponseBodyMethodProcessor` directly. Use controller annotations and configure converters through Spring MVC's public extension points.

## 5. Reading Requests with @RequestBody

Example DTO:

~~~java
public class CreateOrderRequest {
    private String customerId;
    private int quantity;

    public String getCustomerId() {
        return customerId;
    }

    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    public OrderResponse create(
            @Valid @RequestBody CreateOrderRequest request) {
        return orderService.create(request);
    }
}
~~~

When a request arrives with `Content-Type: application/json`, Spring looks for a converter that can read `CreateOrderRequest` from that media type. The Jackson converter reads the body and instantiates the DTO before the controller method is invoked.

If the JSON is malformed or cannot be mapped to the Java type, the error occurs during the conversion step. The controller method is typically not executed. This is an important point when designing error handling: request parse errors differ from business errors that occur after the controller has received the DTO.

`@RequestBody` requires a body to be present by default. If the body may be absent, use `required = false` and handle `null` explicitly. Do not assume an empty body automatically becomes an empty object.

## 6. Writing Responses with @ResponseBody and @RestController

`@ResponseBody` instructs Spring to write the return value to the HTTP response body via a message converter. `@RestController` combines `@Controller` and `@ResponseBody` for controller methods.

~~~java
@GetMapping(
    value = "/{id}",
    produces = MediaType.APPLICATION_JSON_VALUE
)
public OrderResponse get(@PathVariable String id) {
    return orderService.findById(id);
}
~~~

If the method returns `OrderResponse`, the Jackson converter serializes the object to JSON. Spring sets response headers matching the selected media type.

With `ResponseEntity`, the controller can control status and headers:

~~~java
@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
public ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {

    OrderResponse response = orderService.create(request);

    return ResponseEntity
        .status(HttpStatus.CREATED)
        .body(response);
}
~~~

`ResponseEntity` does not serialize JSON itself. It provides the status, headers, and body; the body is still written to the HTTP response by the appropriate converter.

## 7. What Do Content-Type and Accept Decide?

Two HTTP headers are directly tied to converters:

- `Content-Type`: the actual format of the request body.
- `Accept`: the formats the client can accept in the response.

Example request:

~~~http
POST /api/orders
Content-Type: application/json
Accept: application/json
~~~

Spring uses `Content-Type` to find a converter capable of reading the body. When writing a response, Spring considers the return type, the media types the endpoint can produce, and the client's `Accept` header.

If the client sends `Content-Type: text/plain` when the endpoint only accepts JSON, Spring typically returns `415 Unsupported Media Type`. If the client requests a response media type the endpoint cannot produce, Spring may return `406 Not Acceptable`.

Do not confuse the headers:

| Header | Meaning | Impact |
|---|---|---|
| `Content-Type` | How the current body is encoded | Selects the converter reading the request |
| `Accept` | Which response format the client accepts | Content negotiation and selecting the writing converter |
| `Content-Length` | Number of bytes in the body if provided | Helps size control; not a media type |
| `Content-Encoding` | How the body is encoded/compressed at transport layer | Needs appropriate decoding before parsing content |

## 8. JSON Media Types Supported by the Converter

The Jackson converter normally supports `application/json` and media types matching `application/*+json`, such as:

- `application/json`
- `application/problem+json`
- `application/vnd.acme.order+json`

Media types with `+json` are useful when an API uses vendor-specific media types or specialized JSON standards. They still indicate JSON content while carrying distinct semantics or versioning.

You can restrict an endpoint's media types:

~~~java
@PostMapping(
    value = "/orders",
    consumes = "application/vnd.acme.order+json",
    produces = "application/vnd.acme.order+json"
)
public OrderResponse createPartnerOrder(
        @RequestBody CreateOrderRequest request) {
    return orderService.create(request);
}
~~~

If the converter supports this media type and the endpoint declares compatibility, Spring can use Jackson to read and write it. Check actual converter configuration and content negotiation when using custom media types.

Do not declare `produces`/`consumes` just to "force JSON" without understanding what headers clients send. Treat media types as part of the API contract.

## 9. How Does Spring Select a Converter?

Conceptually, Spring evaluates:

1. The Java type to read or write.
2. The request media type or negotiated response media type.
3. Whether the converter returns true for `canRead(...)` or `canWrite(...)`.
4. The converter's position in the list.
5. Additional details such as generic type, target type, and handler conditions.

The first matching converter can be used. Therefore, registration order matters when multiple converters support the same media type or data type.

For example, `StringHttpMessageConverter` and Jackson can both participate in text-related cases. A method returning `String` is normally handled as plain text rather than a JSON object serialized into a JSON string literal. If you need to return a JSON string literal, carefully check the response type and contract, or return a DTO containing a string field.

Never add a broad catch-all converter accepting `*/*` at the front of the list without understanding its impact. An overly broad converter can hijack requests/responses that specialized converters are supposed to handle.

## 10. Converters Support Generic Types

APIs frequently return collections or generic types:

~~~java
@GetMapping
public List<OrderResponse> list() {
    return orderService.findAll();
}
~~~

Jackson needs to know the element type to serialize accurately. Spring provides abstractions supporting generic types, such as `GenericHttpMessageConverter`, so the converter receives type information like `List<OrderResponse>` rather than only raw `List`.

For generic request bodies, you can declare:

~~~java
@PostMapping("/bulk")
public BulkResult createBulk(
        @RequestBody List<CreateOrderRequest> requests) {
    return orderService.createBulk(requests);
}
~~~

Spring passes the generic type information to a supporting converter, and Jackson maps each element according to `CreateOrderRequest`.

When using a generic wrapper:

~~~java
public class ApiEnvelope<T> {
    private T data;
    private String requestId;

    // Getters and setters.
}
~~~

Spring/Jackson must retain generic type metadata to deserialize `ApiEnvelope<CreateOrderRequest>` properly. Avoid taking a raw `Class` and calling `readValue` in a way that erases type parameters. In manual code, use `TypeReference<T>` or `JavaType` when needed.

## 11. ObjectMapper Is the Core of the Converter

The Jackson converter does not define all JSON rules itself. It uses `ObjectMapper` to determine:

- Which properties are serialized/deserialized.
- Naming strategy.
- Date/time format.
- Enum representation.
- Null handling.
- Unknown property policy.
- Custom serializers/deserializers.
- Jackson modules.
- Polymorphic type handling.
- Parser constraints.
- Serialization features.

For instance, the same DTO can produce different output if the mapper uses a different naming strategy:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();
~~~

The Java property `customerId` will be mapped according to snake_case rules, such as `customer_id`, unless overridden by annotations.

Therefore, when a JSON request fails to map or a response has an unexpected format, inspect the mapper the converter is actually using. A `new ObjectMapper()` in a unit test may differ from the mapper configured by Spring Boot in the application.

## 12. Spring Boot Auto-Configures Jackson

In a Spring Boot application with the web starter, auto-configuration normally creates a mapper and registers the corresponding JSON message converter. Boot can also auto-detect Jackson modules on the classpath and apply settings from application properties.

Example:

~~~yaml
spring:
  jackson:
    property-naming-strategy: SNAKE_CASE
    default-property-inclusion: NON_NULL
    deserialization:
      fail-on-unknown-properties: true
    serialization:
      write-dates-as-timestamps: false
~~~

Exact property names and binding depend on the Spring Boot version. Check the configuration metadata/Javadoc for your project's version, especially when using multiple mappers or custom converters.

When Boot already configures a mapper, do not create a new `ObjectMapper` inside a controller or service just to parse a request. Doing so can bypass modules, naming strategies, customizers, security constraints, and serializers used by the application.

## 13. Customizing the Mapper with Jackson2ObjectMapperBuilderCustomizer

In Spring Boot, `Jackson2ObjectMapperBuilderCustomizer` is a convenient extension point for adding configuration to the builder used by Boot:

~~~java
@Configuration
public class JacksonConfiguration {
    @Bean
    Jackson2ObjectMapperBuilderCustomizer jacksonCustomizer() {
        return builder -> {
            builder.featuresToDisable(
                SerializationFeature.WRITE_DATES_AS_TIMESTAMPS
            );
            builder.featuresToEnable(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
            );
        };
    }
}
~~~

This approach fits well when adding shared rules for the Boot-created mapper. If custom serializers/deserializers or modules are needed, register the corresponding module via the builder or as a bean as supported by Boot.

Do not duplicate full mapper configuration across multiple places. A consistent JSON policy prevents unexpected request and response behavior across controllers.

## 14. Providing a Custom ObjectMapper

If the application needs full control over the mapper, it can declare an `ObjectMapper` bean:

~~~java
@Configuration
public class JacksonConfiguration {
    @Bean
    ObjectMapper apiObjectMapper() {
        return JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
            .build();
    }
}
~~~

When Spring Boot or Spring MVC uses this bean for the converter, those rules apply to the application's JSON. However, declaring your own mapper can alter or replace part of auto-configuration. Verify that required modules, customizers, and features remain intact.

If you only want to change a few features, a customizer is usually less invasive than building a brand-new mapper.

The mapper should be fully configured before use. Then reuse the singleton bean; do not modify the mapper's configuration while requests are running.

## 15. Customizing Converters via WebMvcConfigurer

`WebMvcConfigurer` allows the application to customize the HTTP message converter list.

If you only want to modify default converters already registered by Spring, `extendMessageConverters` is usually more appropriate:

~~~java
@Configuration
public class WebConfiguration implements WebMvcConfigurer {
    private final ObjectMapper objectMapper;

    public WebConfiguration(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public void extendMessageConverters(
            List<HttpMessageConverter<?>> converters) {

        for (HttpMessageConverter<?> converter : converters) {
            if (converter instanceof MappingJackson2HttpMessageConverter jackson) {
                jackson.setObjectMapper(objectMapper);
            }
        }
    }
}
~~~

This snippet illustrates attaching the application's mapper to Jackson converters. If the application already injects the right default mapper, there is no need to reassign it redundantly.

`configureMessageConverters` is used when you want to configure the converter list yourself. In many Spring MVC configurations, adding converters manually this way means the application may take responsibility for registering all required converters. Choose the extension point based on your goal:

- `extendMessageConverters`: modify or supplement after default converters are created.
- `configureMessageConverters`: take more direct control over the converter list.

Do not register the same converter multiple times or place a general Jackson converter ahead of a specialized converter without checking order.

## 16. Adding a Converter for a Vendor Media Type

Suppose a partner API uses `application/vnd.acme.order+json` and needs a separate mapper. You can create a dedicated converter:

~~~java
@Bean
MappingJackson2HttpMessageConverter partnerJsonConverter(
        @Qualifier("partnerObjectMapper") ObjectMapper partnerMapper) {

    MappingJackson2HttpMessageConverter converter =
        new MappingJackson2HttpMessageConverter(partnerMapper);

    converter.setSupportedMediaTypes(
        List.of(MediaType.valueOf("application/vnd.acme.order+json"))
    );

    return converter;
}
~~~

Then register the converter at the right position in the list. Because the default Jackson converter can also match `application/*+json`, the specialized converter must appear before the general converter if it should be chosen for that vendor media type.

A configuration might use:

~~~java
@Override
public void extendMessageConverters(
        List<HttpMessageConverter<?>> converters) {
    converters.add(0, partnerJsonConverter);
}
~~~

The snippet above assumes `partnerJsonConverter` has been injected into the configuration. In real code, use constructor injection instead of instantiating beans or retrieving dependencies unclearly.

Do not create a separate mapper just to rename one field if `@JsonProperty`, a mix-in, or a view can express the contract more simply. More mappers mean more policies to test and document.

## 17. Converter Ordering and Common Configuration Errors

Suppose a custom converter declares support for `*/*`. If placed at the front of the list, it can intercept JSON, text, or binary payloads before the proper converter. The result may be misformatted responses or unreadable requests.

When adding a converter, check:

- `canRead(targetType, contentType)`.
- `canWrite(returnType, acceptType)`.
- `getSupportedMediaTypes()`.
- Converter position in the list.
- Whether default converters are still registered.
- Whether endpoint media types are compatible.
- Whether generic types are preserved.

If an `application/json` request ends up handled as a `String` or byte array, check which converter was selected. Do not rush to edit Jackson DTOs when the real issue is converter ordering.

## 18. Validation Runs After the Converter Reads the DTO

The Jackson converter is responsible for converting JSON into an object. Bean Validation is a separate step, typically triggered when the controller places `@Valid` or `@Validated` appropriately.

~~~java
public class CreateOrderRequest {
    @NotBlank
    private String customerId;

    @Min(1)
    @Max(100)
    private int quantity;

    // Getters and setters.
}
~~~

Controller:

~~~java
@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
public OrderResponse create(
        @Valid @RequestBody CreateOrderRequest request) {
    return orderService.create(request);
}
~~~

Flow:

~~~text
JSON bytes
   |
   v
Jackson converter
   |
   v
CreateOrderRequest
   |
   v
Bean Validation
   |
   +--> valid --> controller method
   |
   +--> invalid --> validation exception
~~~

If JSON is malformed or mapping fails, Bean Validation has no valid object to inspect yet. Only if JSON is valid—for example with `quantity` equal to 0—does validation detect the violation.

Do not use `FAIL_ON_UNKNOWN_PROPERTIES` as a substitute for validation. Unknown property policy determines how unrecognized fields are handled; validation checks whether mapped data satisfies constraints.

## 19. Distinguishing Conversion Errors from Business Errors

Errors can occur at different stages:

| Scenario | Stage | Typical HTTP Response |
|---|---|---|
| Malformed JSON syntax | Jackson converter reading request | `400 Bad Request` |
| JSON cannot map to DTO type | Jackson converter reading request | `400 Bad Request` |
| Request lacks compatible Content-Type | Converter selection | `415 Unsupported Media Type` |
| Client requests unsupported media type | Content negotiation | `406 Not Acceptable` |
| DTO violates Bean Validation | Validation after deserialization | `400 Bad Request` |
| Business rule rejects operation | Service/domain | Depends on API contract, e.g., `409` or `422` |
| Response serialization fails | Converter writing response | Server error; response may have already started |

The final HTTP status depends on exception handling configuration and the API contract. The table above reflects common design conventions, not a guarantee that every application returns these exact codes automatically.

## 20. Handling Errors with @RestControllerAdvice

Jackson parse errors are typically wrapped by Spring in `HttpMessageNotReadableException`. Response writing errors may be represented as `HttpMessageNotWritableException`. Input errors can be handled centrally:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ApiError> handleUnreadable(
            HttpMessageNotReadableException exception) {

        ApiError error = new ApiError(
            "INVALID_REQUEST_BODY",
            "The request body is invalid"
        );

        return ResponseEntity.badRequest().body(error);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ApiError> handleValidation(
            MethodArgumentNotValidException exception) {

        ApiError error = new ApiError(
            "VALIDATION_FAILED",
            "One or more request fields are invalid"
        );

        return ResponseEntity.badRequest().body(error);
    }
}

public record ApiError(String code, String message) {
}
~~~

Never return `exception.getMessage()`, its cause, or a stack trace directly to clients. Parser messages can expose property names, input values, or internal implementation details. For diagnostics, log safely with a request ID and the exception object at the appropriate boundary.

`HttpMediaTypeNotSupportedException` and `HttpMediaTypeNotAcceptableException` can be handled separately if the API wants a consistent error schema for 415 and 406.

## 21. Preserving the Root Exception in Logs

Converters can wrap Jackson exceptions in Spring exceptions. When logging at the boundary, pass the exception object to retain the cause chain:

~~~java
logger.warn(
    "Could not read request body; requestId={}",
    requestId,
    exception
);
~~~

Do not log only:

~~~java
logger.warn("Could not read request body: {}", exception.getMessage());
~~~

The second form drops the stack trace and technical cause. However, avoid logging the same stack trace at every layer; pick the boundary responsible for full logging to prevent duplicate logs.

Never log raw request bodies if they could contain passwords, tokens, personal data, or very large payloads. Request ID, endpoint, media type, error category, and parser location are usually more useful.

## 22. Configuring Read Limits for JSON Requests

The Jackson converter uses `ObjectMapper` and `JsonFactory` underneath. You can set `StreamReadConstraints` to bound nesting depth, string length, and number length on supporting Jackson versions:

~~~java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(32)
    .maxStringLength(65_536)
    .maxNumberLength(128)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

If this mapper is used by the converter, parser limits apply to requests the converter reads. Integrate the mapper into Spring Boot or converter configuration using the appropriate extension point.

These limits do not bound total request bytes, array element counts, concurrent requests, or processing time. Those limits must be enforced at the proxy/server, upload boundary, service, executor, or stream wrapper.

Do not create a new mapper per request to apply quotas. Configure a mapper/converter per policy and reuse it.

## 23. Security When Deserializing Requests

HTTP requests are untrusted data. The Jackson converter is the boundary where external data enters Java objects; therefore deserialization settings must be reviewed as part of API security.

Key principles:

- Use dedicated request DTOs instead of deserializing directly into JPA entities or internal objects.
- Expose only fields clients are allowed to send.
- Do not enable global polymorphic default typing on untrusted payloads.
- If using polymorphic deserialization, restrict subtypes with an allowlist or an explicit type discriminator design.
- Configure unknown property policy according to the contract.
- Validate required fields, ranges, and formats.
- Bound nesting depth, string tokens, and number tokens.
- Bound total request bytes at the HTTP layer.
- Never log or return raw payloads and stack traces.
- Never let client-sent fields directly decide role, owner, balance, or access permissions.

The converter performs data binding only; it does not replace authorization. A successfully deserialized DTO must still undergo permission checks before the service modifies data.

## 24. Performance and Streaming Through the Converter

`MappingJackson2HttpMessageConverter` works with HTTP streams and Jackson parsers/generators. It does not need to construct an intermediate JSON string for every request/response like calling `writeValueAsString()` and writing the string to a socket.

However, distinguish stream serialization from already-materialized source data:

~~~java
@GetMapping("/orders")
public List<OrderResponse> list() {
    return orderService.findAll();
}
~~~

The converter can serialize the list to the response stream, yet `List<OrderResponse>` already exists in memory before the converter writes. Using a converter does not automatically turn a large collection into a database cursor or bounded-memory stream.

For very large exports, you can use `StreamingResponseBody` to stream the response:

~~~java
@GetMapping(
    value = "/orders/export",
    produces = MediaType.APPLICATION_JSON_VALUE
)
public StreamingResponseBody export() {
    return output -> {
        try (JsonGenerator generator =
                objectMapper.getFactory().createGenerator(output);
             Stream<Order> orders = orderService.streamOrders()) {

            generator.writeStartArray();

            for (Order order : (Iterable<Order>) orders::iterator) {
                objectMapper.writeValue(generator, order);
            }

            generator.writeEndArray();
            generator.flush();
        }
    };
}
~~~

This is an illustrative example. In real applications, check servlet output stream ownership, data source transaction/cursor lifetimes, exceptions after the response has started, and how the container manages stream closing. You can use `SequenceWriter` instead of a generator loop when emitting same-typed objects in sequence.

When streaming a response, an error after part of the body has been sent can leave the client with incomplete JSON. If complete output must be guaranteed before publishing, write to temporary file/object storage first and return a link once export succeeds.

## 25. Converters and multipart/form-data

`MappingJackson2HttpMessageConverter` specializes in JSON bodies. It does not replace converters for multipart form uploads.

A multipart endpoint can accept JSON metadata in one part and a file in another:

~~~java
@PostMapping(
    value = "/imports",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
public ImportResponse importFile(
        @RequestPart("metadata") ImportMetadata metadata,
        @RequestPart("file") MultipartFile file) {
    return importService.importFile(metadata, file);
}
~~~

Spring uses a multipart resolver to split the parts. The `metadata` part can be converted via the Jackson message converter if its media type and Java type match. The `file` part is handled as multipart/resource data via its corresponding abstraction.

Bound upload sizes at the servlet/container level, Spring Boot multipart properties, and proxy infrastructure. `StreamReadConstraints` only governs certain JSON properties inside the `metadata` part; it does not limit uploaded file size.

## 26. Testing Converters in Spring MVC

Unit tests on DTOs or `ObjectMapper` do not prove Spring MVC picked the right converter. Have MVC tests verifying the entire request/response path.

Example with `MockMvc`:

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void readsJsonRequestAndWritesJsonResponse() throws Exception {
        given(orderService.create(any()))
            .willReturn(new OrderResponse("ORD-1", "CREATED"));

        mockMvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "CUS-100",
                      "quantity": 2
                    }
                    """))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON
            ))
            .andExpect(jsonPath("$.id").value("ORD-1"))
            .andExpect(jsonPath("$.status").value("CREATED"));
    }
}
~~~

This test verifies the controller receives the JSON request and returns the JSON response through the MVC test configuration. For endpoints returning `201 Created`, assert the matching status instead of `isOk()`.

Add tests for:

- Malformed JSON returning 400 per the error contract.
- Unsupported `Content-Type` returning 415.
- Incompatible `Accept` returning 406.
- Validation failure returning the right error schema.
- Vendor media types accepted when declared by the endpoint.
- Custom mapper used by the converter.
- Correct date/time, enum, naming strategy, and null policies.
- Generic responses preserving element types.
- Responses not leaking stack traces or causes.

## 27. Testing the Converter Directly

When isolating the converter, you can instantiate `MappingJackson2HttpMessageConverter` and use Spring Test's `MockHttpInputMessage`/`MockHttpOutputMessage`.

Read example:

~~~java
@Test
void jacksonConverterReadsJson() throws Exception {
    ObjectMapper mapper = new ObjectMapper();
    MappingJackson2HttpMessageConverter converter =
        new MappingJackson2HttpMessageConverter(mapper);

    MockHttpInputMessage input = new MockHttpInputMessage(
        """
        {"customerId":"CUS-1","quantity":2}
        """.getBytes(StandardCharsets.UTF_8)
    );

    input.getHeaders().setContentType(MediaType.APPLICATION_JSON);

    CreateOrderRequest request = (CreateOrderRequest)
        converter.read(CreateOrderRequest.class, input);

    assertEquals("CUS-1", request.getCustomerId());
    assertEquals(2, request.getQuantity());
}
~~~

Write example:

~~~java
@Test
void jacksonConverterWritesJson() throws Exception {
    MappingJackson2HttpMessageConverter converter =
        new MappingJackson2HttpMessageConverter(new ObjectMapper());

    OrderResponse response = new OrderResponse("ORD-1", "CREATED");
    MockHttpOutputMessage output = new MockHttpOutputMessage();

    converter.write(response, MediaType.APPLICATION_JSON, output);

    String json = output.getBodyAsString(StandardCharsets.UTF_8);

    assertTrue(json.contains("\"id\":\"ORD-1\""));
}
~~~

Direct tests are useful for converter behavior and media types. MVC tests are still needed to confirm Spring chooses the right converter in the live list.

Specific methods and overloads may vary slightly across Spring Framework versions; adjust to the APIs of your project's dependencies.

## 28. When Do You Need a Custom HttpMessageConverter?

Do not create a custom converter just to change an annotation or date format. Leverage `ObjectMapper`, Jackson modules, serializers/deserializers, or media type configuration first.

A custom converter is appropriate when:

- The format is not supported by default converters.
- The protocol requires custom framing or envelopes.
- You need to read/write a specialized type through the HTTP abstraction.
- You need to enforce a distinctly different parse/serialize policy.
- You need to integrate a format library other than Jackson.

If a custom converter merely wraps `ObjectMapper.readValue()` and `writeValue()` without properly handling media types, charsets, generic types, stream ownership, or I/O errors, it can lose behavior already provided by Spring.

When implementing `HttpMessageConverter`, define `canRead`, `canWrite`, supported media types, `read`, and `write` consistently. Consider generic type handling if the converter must support `List<T>` or generic wrappers.

## 29. Common Misconceptions

### Thinking @RequestBody calls Jackson directly

Spring MVC selects an appropriate converter; the Jackson converter then calls Databind. Converter selection also depends on media types and Java types.

### Thinking the ObjectMapper bean is automatically used everywhere

A converter may be configured with a different mapper, especially when the application registers multiple converters. Inspect which mapper the converter actually holds.

### Confusing Content-Type with Accept

`Content-Type` describes the request body; `Accept` describes the response format the client wants. The two headers affect different directions of conversion.

### Creating a new ObjectMapper inside a controller

A new mapper may lack modules, naming strategies, customizers, and parser constraints. Inject the configured mapper or let the default converter use the application's mapper.

### Registering a custom converter at the front of the list without limiting media types

An overly broad converter can hijack requests/responses meant for specialized converters. Check `canRead`, `canWrite`, and ordering.

### Thinking the converter turns a large collection into a streaming data source

The converter writes JSON to a stream, but a `List` returned from a service can still be fully materialized in memory. Use cursors/streams and `StreamingResponseBody` when a streaming source is required.

### Thinking the converter runs Bean Validation automatically

Deserialization and validation are separate steps. Use `@Valid` or explicit validation logic.

### Returning raw Jackson errors to clients

Parser messages can leak internal details or input values. Use stable error codes/messages and log internal causes carefully.

### Using configureMessageConverters for a minor tweak

This can inadvertently alter the default converter list. If you only want to adjust existing converters, consider `extendMessageConverters`.

### Thinking multipart files are also read by the Jackson converter

Multipart requests are handled by the multipart mechanism; Jackson may handle individual JSON parts, not uploaded file contents in general.

## 30. Workflow for Working with Jackson HTTP Message Converters

1. Identify which Java types the endpoint accepts or returns.
2. Identify `Content-Type`, `Accept`, `consumes`, and `produces`.
3. Verify which converter supports those types and media types.
4. Check converter ordering when multiple compatible converters exist.
5. Determine which `ObjectMapper` the converter actually uses.
6. Configure modules, naming, date/time, null, enum, and unknown-property policies on the right mapper.
7. Use dedicated request/response DTOs and validate after deserialization.
8. Set parser limits and total request limits at the right layers.
9. Translate parse/validation errors into stable public responses.
10. Do not expose causes, stack traces, or raw payloads to clients.
11. Use `extendMessageConverters` when only modifying default converters; configure the full list only when you genuinely want full control.
12. When adding a converter, restrict its media types and verify ordering.
13. Use `StreamingResponseBody` or a dedicated export protocol when response data is too large to materialize.
14. Test with `MockMvc` to verify the full MVC conversion path.
15. Test status codes, media types, bodies, custom mappers, and error cases.

## 31. Quick Reference

| Need | Component / Approach |
|---|---|
| Convert HTTP body to/from object | `HttpMessageConverter` |
| JSON via Jackson 2 | `MappingJackson2HttpMessageConverter` |
| Read controller parameter | `@RequestBody` |
| Write return value | `@ResponseBody`, `@RestController` |
| Control status/headers/body | `ResponseEntity<T>` |
| Specify request format | `Content-Type` |
| Negotiate response format | `Accept`, `produces` |
| Customize mapper in Boot | `Jackson2ObjectMapperBuilderCustomizer` |
| Modify default converters | `WebMvcConfigurer.extendMessageConverters` |
| Control converter list directly | `configureMessageConverters` |
| Validate DTO after deserialization | `@Valid` and Bean Validation |
| Handle parse errors | `HttpMessageNotReadableException` |
| Handle serialization errors | `HttpMessageNotWritableException` |
| Test full MVC conversion | `MockMvc` / `@WebMvcTest` |
| Test converter directly | `MockHttpInputMessage`, `MockHttpOutputMessage` |
| Very large responses | Cursor/stream and `StreamingResponseBody` |

## 32. Conclusion

HTTP message converters are the bridge between HTTP bytes and Java objects in Spring MVC. `MappingJackson2HttpMessageConverter` uses `ObjectMapper` to read JSON for `@RequestBody` and write JSON for `@ResponseBody` or `ResponseEntity`. Spring chooses a converter based on data types, `Content-Type`, `Accept`, endpoint media types, and the order of registered converters.

Configure the shared mapper using Spring Boot's mechanisms, verify which mapper each converter actually uses, and only add specialized converters when there is a distinct media type or format contract. Separate parsing from Bean Validation and business logic; handle errors with stable responses; enforce resource limits at both the parser and HTTP/application layers; and test with `MockMvc` to validate the full request/response pipeline. For large datasets, remember that a converter can write to a stream, but it does not automatically turn an already-materialized collection into a streaming source.
