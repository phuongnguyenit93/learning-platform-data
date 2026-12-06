# HTTP Testing to Verify Actual Configuration Is Applied

An `ObjectMapper` configured properly in a unit test does not prove that the Spring application uses that exact configuration when receiving and returning HTTP traffic. In Spring MVC, JSON requests/responses typically pass through an `HttpMessageConverter` selected by `DispatcherServlet` and the handler adapter. In Spring WebFlux, JSON passes through encoders/decoders in the codec stack. The `ObjectMapper` bean injected into a service can differ from the mapper used by the converter or codec.

Therefore, to verify real Jackson configuration, send HTTP requests through Spring's test infrastructure and inspect both the JSON response and the binding result of the JSON request. Tests must traverse the controller, content negotiation, and the application's converter/codec. Whenever possible, use the full application context so production configuration stays intact.

This lesson uses Spring Boot, Spring MVC, and Jackson 2 as its primary examples, with a corresponding section for WebFlux near the end. Class or package names may change when a project moves to another major version of Spring or Jackson, so use the APIs matching your actual dependency tree.

## 1. Why Testing ObjectMapper Alone Is Insufficient

The following unit test checks only a mapper created directly:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();

String json = mapper.writeValueAsString(value);
~~~

It does not prove that:

- Spring Boot loaded properties from `application.yml` or `application.properties`.
- Jackson customizers or module beans were registered.
- The MVC converter uses the expected mapper.
- The endpoint actually picks the JSON converter for `Content-Type` and `Accept`.
- Request bodies deserialize using the exact same rules tested in the unit test.
- Another converter with higher precedence did not intercept the request first.
- Profiles or test configurations did not override production settings.

HTTP integration tests exercise the full critical path:

~~~text
HTTP request JSON
       |
       v
DispatcherServlet / HandlerAdapter
       |
       v
Selected HttpMessageConverter
       |
       v
Jackson ObjectMapper
       |
       v
Controller argument
       |
       v
Application logic
       |
       v
Controller return value
       |
       v
HttpMessageConverter
       |
       v
HTTP response JSON
~~~

With WebFlux, the corresponding path runs through `WebHandler` and codec readers/writers instead of MVC `HttpMessageConverter`s.

## 2. Spring Boot Configuration to Verify

Suppose the application needs `snake_case`, Java Time support, and omitting null properties when serializing.

Configured via `application.yml`:

~~~yaml
spring:
  jackson:
    property-naming-strategy: SNAKE_CASE
    default-property-inclusion: non_null
    serialization:
      write-dates-as-timestamps: false
    deserialization:
      adjust-dates-to-context-time-zone: false
~~~

Or via Java configuration:

~~~java
@Configuration
public class JacksonConfiguration {

    @Bean
    Jackson2ObjectMapperBuilderCustomizer jacksonCustomizer() {
        return builder -> {
            builder.propertyNamingStrategy(
                    PropertyNamingStrategies.SNAKE_CASE
            );
            builder.serializationInclusion(JsonInclude.Include.NON_NULL);
            builder.featuresToDisable(
                    SerializationFeature.WRITE_DATES_AS_TIMESTAMPS,
                    DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE
            );
        };
    }
}
~~~

Spring Boot normally registers Jackson `Module` beans and classpath-detected modules automatically via auto-configuration. If the application declares custom `ObjectMapper` or converter beans, behavior can change. Verify your project's actual configuration before writing expected JSON.

Avoid configuring the exact same feature simultaneously in YAML, customizers, `ObjectMapper` beans, and converter beans without a clear reason. Multiple configuration sources make it hard for tests to pinpoint which source determined the final behavior.

## 3. Creating DTOs with Easily Distinguishable Properties

Use DTOs whose Java names differ from JSON names to verify naming strategies. Include a nullable property and a date/time value to verify multiple rules within one HTTP contract.

~~~java
public record CustomerResponse(
        Long customerId,
        String displayName,
        String nickname,
        Instant createdAt
) {}
~~~

Request DTO:

~~~java
public record CreateCustomerRequest(
        String displayName,
        Instant createdAt
) {}
~~~

With `snake_case`, expected properties are `customer_id`, `display_name`, and `created_at`. If `NON_NULL` is active, a `null` `nickname` will be absent from the response.

Example controller:

~~~java
@RestController
@RequestMapping("/api/customers")
public class CustomerController {

    private final CustomerService service;

    public CustomerController(CustomerService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public CustomerResponse get(@PathVariable Long id) {
        return service.find(id);
    }

    @PostMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE
    )
    public CustomerResponse create(
            @RequestBody CreateCustomerRequest request
    ) {
        return service.create(request);
    }
}
~~~

The service can be the real implementation in full integration tests or mocked in MVC-focused tests. If the goal is verifying Jackson HTTP binding, mocking the service suffices; if the goal also covers persistence or business flows, use the integration context and backing dependencies.

## 4. Using @SpringBootTest and MockMvc to Verify the MVC Converter

For Spring MVC, a strong option is combining the full application context with `MockMvc`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class CustomerHttpJacksonTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    CustomerService customerService;

    @Test
    void serializesResponseUsingConfiguredJacksonRules() throws Exception {
        Instant createdAt =
                Instant.parse("2026-11-12T10:30:00.123456789Z");

        given(customerService.find(42L)).willReturn(
                new CustomerResponse(
                        42L,
                        "Nguyen An",
                        null,
                        createdAt
                )
        );

        mockMvc.perform(get("/api/customers/42")
                        .accept(MediaType.APPLICATION_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON
                ))
                .andExpect(jsonPath("$.customer_id").value(42))
                .andExpect(jsonPath("$.display_name").value("Nguyen An"))
                .andExpect(jsonPath("$.nickname").doesNotExist())
                .andExpect(jsonPath("$.created_at")
                        .value("2026-11-12T10:30:00.123456789Z"));
    }
}
~~~

This test passes through Spring MVC request handling and response conversion. It verifies the JSON that an HTTP client actually receives, rather than serializing the DTO with a mapper instantiated inside the test.

Common static imports:

~~~java
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
~~~

If your Spring Boot version no longer provides the older mock-bean annotation, use that version's corresponding mock-bean mechanism or a test configuration substituting the service bean.

## 5. Verifying Deserialization from HTTP Requests

Testing only GET responses is insufficient. Naming strategies, custom deserializers, enum handling, and date formats also govern request binding.

~~~java
@Test
void deserializesRequestBodyUsingConfiguredJacksonRules() throws Exception {
    Instant createdAt =
            Instant.parse("2026-11-12T10:30:00.123456789Z");

    given(customerService.create(any(CreateCustomerRequest.class)))
            .willAnswer(invocation -> {
                CreateCustomerRequest request = invocation.getArgument(0);
                return new CustomerResponse(
                        42L,
                        request.displayName(),
                        null,
                        request.createdAt()
                );
            });

    String requestJson = """
            {
              "display_name": "Nguyen An",
              "created_at": "2026-11-12T10:30:00.123456789Z"
            }
            """;

    mockMvc.perform(post("/api/customers")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_JSON)
                    .content(requestJson))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.display_name").value("Nguyen An"))
            .andExpect(jsonPath("$.created_at")
                    .value("2026-11-12T10:30:00.123456789Z"));

    ArgumentCaptor<CreateCustomerRequest> captor =
            ArgumentCaptor.forClass(CreateCustomerRequest.class);

    then(customerService).should().create(captor.capture());

    assertEquals("Nguyen An", captor.getValue().displayName());
    assertEquals(createdAt, captor.getValue().createdAt());
}
~~~

Crucially, the request JSON uses `display_name` and `created_at`, not camelCase Java names. If the Jackson naming strategy was not applied to the converter, Spring may return HTTP 400 due to failed binding or pass `null` to the service.

Additional static imports:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.then;
import static org.mockito.Mockito.verify;
import org.mockito.ArgumentCaptor;
~~~

For records or DTOs with required creators, missing fields can cause binding failures depending on features and parameter types. Design tests according to the specific contract.

## 6. Testing JSON Contracts Without Depending on Property Order

By contract, JSON objects do not enforce property ordering. Normally use `jsonPath` to verify fields, values, null/missing states, and types.

Example:

~~~java
.andExpect(jsonPath("$.customer_id").value(42))
.andExpect(jsonPath("$.nickname").doesNotExist())
~~~

Compare full JSON strings only when key order or lexical representation is genuinely part of the contract—such as digital signatures or non-compliant legacy consumers. In typical cases, compare JSON trees:

~~~java
MvcResult result = mockMvc.perform(get("/api/customers/42")
        .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andReturn();

JsonNode actual = objectMapper.readTree(
        result.getResponse().getContentAsString()
);

assertEquals(42L, actual.path("customer_id").asLong());
assertEquals("Nguyen An", actual.path("display_name").asText());
assertFalse(actual.has("nickname"));
~~~

If you want to distinguish missing from explicit `null`, assert both conditions:

~~~java
assertFalse(actual.has("nickname")); // missing

// If the contract requires the property present with null:
// assertTrue(actual.has("nickname"));
// assertTrue(actual.get("nickname").isNull());
~~~

The `ObjectMapper` injected into the test here is used solely to parse the response for assertions. The response body itself was produced by the HTTP converter.

## 7. Verifying the Mapper Bean and MVC Converters

You can inject the mapper and handler adapter to inspect what Spring configured:

~~~java
@Autowired
ObjectMapper objectMapper;

@Autowired
RequestMappingHandlerAdapter handlerAdapter;

@Test
void mvcHasJacksonJsonConverter() {
    List<MappingJackson2HttpMessageConverter> converters =
            handlerAdapter.getMessageConverters().stream()
                    .filter(MappingJackson2HttpMessageConverter.class::isInstance)
                    .map(MappingJackson2HttpMessageConverter.class::cast)
                    .toList();

    assertFalse(converters.isEmpty());
}
~~~

You can verify that the converter supports `application/json`:

~~~java
@Test
void jacksonConverterSupportsApplicationJson() {
    List<MappingJackson2HttpMessageConverter> converters =
            handlerAdapter.getMessageConverters().stream()
                    .filter(MappingJackson2HttpMessageConverter.class::isInstance)
                    .map(MappingJackson2HttpMessageConverter.class::cast)
                    .toList();

    assertTrue(converters.stream().anyMatch(converter ->
            converter.canWrite(CustomerResponse.class,
                    MediaType.APPLICATION_JSON)
    ));
}
~~~

If the application has multiple Jackson converters, verifying existence alone does not prove which converter handles the endpoint. Converter order, supported media types, target class, and request `Content-Type` all affect selection.

Some applications intentionally attach a distinct mapper to a specific converter. Therefore, do not always assert that every converter holds the exact same instance as the `ObjectMapper` bean. Verify against your intended design and use HTTP contract tests to confirm end-to-end behavior.

You can inspect each converter's mapper when debugging:

~~~java
for (HttpMessageConverter<?> converter :
        handlerAdapter.getMessageConverters()) {
    if (converter instanceof MappingJackson2HttpMessageConverter jackson) {
        ObjectMapper converterMapper = jackson.getObjectMapper();
        // Inspect relevant features/modules when needed.
    }
}
~~~

Do not rely solely on inspecting converter internals. A converter can exist and hold the right features yet still not be picked for the tested request.

## 8. When to Use @WebMvcTest?

`@WebMvcTest` creates a test slice for the MVC layer. It loads only part of the application context and is well-suited for fast tests of controllers, binding, and response serialization.

~~~java
@WebMvcTest(CustomerController.class)
@Import(JacksonConfiguration.class)
class CustomerControllerSliceTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    CustomerService service;
}
~~~

If `JacksonConfiguration` is not imported or falls outside the scanned slice, the test may run with default settings and produce results different from production. Therefore:

- Use `@WebMvcTest` for controller-focused tests.
- Explicitly `@Import` required Jackson configuration if the slice does not load it.
- Use `@SpringBootTest` when verifying auto-configuration, property files, profiles, and full application setup.
- Never treat a slice test as complete proof that the production context uses the same mapper.

A practical strategy is having many fast `@WebMvcTest` suites alongside at least one full-context integration suite locking down actual HTTP configuration.

## 9. Verifying Configuration from application.yml

When Jackson configuration lives in YAML, tests must load the right profiles and property sources. Example:

~~~yaml
spring:
  jackson:
    property-naming-strategy: SNAKE_CASE
    default-property-inclusion: non_null
~~~

Full context test:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class JacksonApplicationConfigurationTest {
    @Autowired
    MockMvc mockMvc;
}
~~~

Check whether `application-test.yml` overrides properties. Inline test properties in annotations, CI environment variables, or test configurations can also override YAML.

When a test does not reflect production settings, check:

1. Active profiles.
2. Property source precedence.
3. Custom `ObjectMapper` beans.
4. `Jackson2ObjectMapperBuilderCustomizer`.
5. `Module` beans.
6. Custom `HttpMessageConverter`s.
7. Test slice exclusions/imports.

Never add a new test-only configuration just to make a test pass if it diverges from production. The goal is verifying the configuration the application actually deploys.

## 10. Verifying Custom Serializers/Deserializers Through Endpoints

Suppose the application defines `Money` with a custom serializer writing an object:

~~~java
public record Money(String currency, BigDecimal amount) {}
~~~

Serializer:

~~~java
public class MoneySerializer extends StdSerializer<Money> {
    public MoneySerializer() {
        super(Money.class);
    }

    @Override
    public void serialize(
            Money value,
            JsonGenerator gen,
            SerializerProvider provider
    ) throws IOException {
        gen.writeStartObject();
        gen.writeStringField("currency", value.currency());
        gen.writeNumberField("amount", value.amount());
        gen.writeEndObject();
    }
}
~~~

Registered via a `Module` bean:

~~~java
@Bean
Module moneyModule() {
    SimpleModule module = new SimpleModule("money-module");
    module.addSerializer(Money.class, new MoneySerializer());
    module.addDeserializer(Money.class, new MoneyDeserializer());
    return module;
}
~~~

Endpoint returning a DTO containing `Money`:

~~~java
public record InvoiceResponse(String invoiceId, Money total) {}
~~~

HTTP test:

~~~java
mockMvc.perform(get("/api/invoices/INV-1")
        .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.total.currency").value("VND"))
        .andExpect(jsonPath("$.total.amount").value(125000));
~~~

This test proves the module affects actual responses. Include matching POST/PUT tests to verify the custom deserializer runs on incoming requests.

## 11. Verifying Java Time Over HTTP

Unit tests for `JavaTimeModule` do not prove the production converter registered the module. Create an endpoint returning `Instant`/`OffsetDateTime` and inspect the HTTP body:

~~~java
public record EventResponse(
        String eventId,
        Instant occurredAt
) {}
~~~

HTTP test:

~~~java
mockMvc.perform(get("/api/events/evt-1")
        .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.occurred_at")
                .value("2026-11-12T10:30:00.123456789Z"));
~~~

If an endpoint accepts timestamps in requests, send an independent JSON fixture and capture the Java value passed to the service. Assert `Instant` or `OffsetDateTime` per contract, not just status 200.

If the application must preserve offsets, assert the offset. If only the absolute instant matters, assert `Instant`. If a region `ZoneId` is required, the JSON must carry enough information and tests must verify the resulting `ZoneId` after deserialization.

## 12. Verifying Content Negotiation and Media Types

Spring selects converters based on data types, `Content-Type`, `Accept`, and endpoint mappings.

Response:

~~~java
mockMvc.perform(get("/api/customers/42")
        .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON
        ));
~~~

Request:

~~~java
mockMvc.perform(post("/api/customers")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .content(requestJson))
        .andExpect(status().isOk());
~~~

Also test:

- Unsupported `Content-Type`.
- `Accept` incompatible with `produces`.
- Empty body.
- Malformed JSON syntax.
- JSON with wrong field types.
- JSON missing required properties.
- Requests specifying a charset if supported by the endpoint.

Not every error is a Jackson error. For instance, `406` relates to response content negotiation; `415` relates to unsupported request media types; `400` can represent parse, binding, or validation errors.

## 13. Distinguishing Parse Errors, Binding Errors, and Validation Errors

HTTP tests should verify that the application responds intentionally to each input failure:

| Scenario | Issue | Typical Outcome |
|---|---|---|
| Malformed JSON syntax | Parser cannot read it | `400 Bad Request` |
| Valid JSON with wrong field type | Jackson cannot bind | `400 Bad Request` |
| Invalid creator/target type | Misconfigured model/deserializer | Usually `400` or server error depending on exception handling |
| Bean Validation fails | Object binds yet violates constraints | `400` or contract status |
| Unsupported `Content-Type` | No matching converter | `415 Unsupported Media Type` |
| Incompatible `Accept` | No selectable representation | `406 Not Acceptable` |

If a creator error is caused by a server misconfiguration, do not blindly convert it into a client error. Exception handlers must classify causes accurately. HTTP tests should lock down statuses and error responses per the application contract.

Malformed JSON syntax example:

~~~java
mockMvc.perform(post("/api/customers")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{ invalid json"))
        .andExpect(status().isBadRequest());
~~~

Wrong field type example:

~~~java
String invalidType = """
        {
          "display_name": "An",
          "created_at": 12345
        }
        """;
~~~

Expected status depends on DTO types, deserializers, and error handling; write tests against your application's actual contract.

## 14. Verifying Enums and Unknown Properties

If the application defines an enum:

~~~java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
~~~

HTTP tests should cover both valid and invalid values. Settings like `READ_UNKNOWN_ENUM_VALUES_AS_NULL` or `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` alter behavior.

Similarly, `FAIL_ON_UNKNOWN_PROPERTIES` determines whether extra fields are rejected:

~~~java
String payloadWithExtraField = """
        {
          "display_name": "An",
          "created_at": "2026-11-12T10:30:00Z",
          "unexpected": true
        }
        """;
~~~

If the API is strict, assert the contract error. If the API is forward-compatible and ignores unknown fields, assert the request still binds and the extra field does not leak into the domain unexpectedly.

Do not inspect the `ObjectMapper` feature directly alone. Send payloads through the endpoint to confirm the converter enforces the same behavior.

## 15. Verifying Null, Missing, and Inclusion Over HTTP

Suppose a response has a null `nickname`. With `NON_NULL` enabled, the property is omitted:

~~~java
.andExpect(jsonPath("$.nickname").doesNotExist());
~~~

If the contract requires explicit `null`:

~~~java
.andExpect(jsonPath("$.nickname").value(nullValue()));
~~~

For PATCH requests, distinguish missing fields from explicit `null`. Plain DTOs can lose presence information. Test with `JsonNode` or a tri-state model if the API defines these semantics:

- Missing: keep existing value.
- Null: clear value.
- Value: replace value.

HTTP integration tests are ideal for verifying these semantics because the real parser processes the request body and passes the representation to the controller.

## 16. Testing the Active Converter When Multiple Converters Exist

An application may register converters for JSON, XML, String, byte arrays, or custom formats. Ordering and supported media types determine which converter is selected.

You can inspect the converter list:

~~~java
@Autowired
RequestMappingHandlerAdapter adapter;

@Test
void listsConfiguredMessageConverters() {
    List<HttpMessageConverter<?>> converters =
            adapter.getMessageConverters();

    assertTrue(converters.stream().anyMatch(
            MappingJackson2HttpMessageConverter.class::isInstance
    ));
}
~~~

If the application has custom converters, verify they are positioned before or after Jackson converters as intended. Testing an endpoint response with a specific `Content-Type` verifies actual selection better than inspecting the list alone.

Never add a test-only converter just so tests can find one. Test the application's real configuration and verify with real requests.

## 17. Testing WebFlux with WebTestClient

In Spring WebFlux, JSON is normally handled by `HttpMessageReader`/`Writer` and codecs rather than MVC `MappingJackson2HttpMessageConverter`.

Example using `WebTestClient` with the full context:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class CustomerWebFluxJacksonTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void usesConfiguredJsonCodec() {
        webTestClient.get()
                .uri("/api/customers/42")
                .accept(MediaType.APPLICATION_JSON)
                .exchange()
                .expectStatus().isOk()
                .expectHeader().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON
                )
                .expectBody()
                .jsonPath("$.customer_id").isEqualTo(42)
                .jsonPath("$.display_name").isEqualTo("Nguyen An");
    }
}
~~~

Codecs can be customized via `WebFluxConfigurer` or `ServerCodecConfigurer`. To verify behavior, send requests/responses through `WebTestClient` and assert the JSON contract.

Do not use MVC converter tests to conclude WebFlux codecs are configured. The two stacks use separate infrastructure even though both rely on Jackson.

## 18. How MockMvc, WebTestClient, and Real HTTP Differ

| Tool | Execution Path Tested | Best For |
|---|---|---|
| `MockMvc` with web application context | `DispatcherServlet`, controllers, MVC converters, and configured filters | Fast Spring MVC integration tests |
| `WebTestClient` `bindToApplicationContext` | WebFlux application pipeline in test context | WebFlux integration tests |
| `WebTestClient`/RestAssured over `RANDOM_PORT` | Real HTTP server, sockets, and server stack | End-to-end HTTP checks close to runtime |
| Testing `ObjectMapper` directly | Mapper API in isolation | Serializer/deserializer unit tests; does not verify HTTP integration |

`MockMvc` does not open a real network socket, yet it still runs requests through MVC infrastructure. When you need to verify the embedded server, port binding, filter chains, or container settings, use `RANDOM_PORT` with an HTTP client.

You do not need a real server for every test. Pick the tool matching the behavior layer you want to lock down.

## 19. Using @JsonTest for Serializer-Focused Tests, Not as a Replacement for HTTP Tests

Spring Boot provides `@JsonTest` to test JSON serialization/deserialization in a test slice:

~~~java
@JsonTest
class CustomerJsonTest {

    @Autowired
    JacksonTester<CustomerResponse> json;

    @Test
    void serializesCustomer() throws Exception {
        CustomerResponse response = new CustomerResponse(
                42L,
                "Nguyen An",
                null,
                Instant.parse("2026-11-12T10:30:00Z")
        );

        assertThat(json.write(response))
                .hasJsonPathStringValue("$.display_name");
    }
}
~~~

`@JsonTest` is helpful for testing DTOs, annotations, serializers/deserializers, and JSON slice configuration. It does not prove an endpoint's MVC converter or WebFlux codec uses the same configuration. Keep both serializer-focused tests and HTTP integration tests when HTTP contracts matter.

## 20. Avoiding Testing Configuration with the Wrong Context

Common reasons HTTP tests pass while production differs:

- Using `@WebMvcTest` and forgetting to import customizers/configurations.
- Test profile `application-test.yml` differing from production.
- Tests declaring `@TestConfiguration` that creates a new mapper.
- Multiple `ObjectMapper` beans with unexpected `@Primary` resolution.
- Custom converters holding their own mappers.
- WebFlux and MVC both on the classpath, testing the wrong stack.
- Tests using `standaloneSetup` instead of an application context.
- Tests invoking controller methods directly.
- Test JSON fixtures generated with the same mapper under test, letting writer and reader mask a broken contract together.

To reduce these risks, use independent literal JSON fixtures for requests. For responses, assert fields and formats as an external client observes them. For compatibility tests, store versioned fixtures rather than serializing inputs with the mapper under test.

## 21. Verifying the Mapper Bean as a Supplemental Test

You can inject `ObjectMapper` to check configured features and modules:

~~~java
@SpringBootTest
class JacksonBeanConfigurationTest {

    @Autowired
    ObjectMapper mapper;

    @Test
    void mapperHasExpectedNamingStrategy() {
        assertEquals(
                PropertyNamingStrategies.SNAKE_CASE,
                mapper.getPropertyNamingStrategy()
        );
    }

    @Test
    void mapperHasJavaTimeSupport() throws Exception {
        Instant instant = Instant.parse("2026-11-12T10:30:00Z");

        String json = mapper.writeValueAsString(instant);

        assertEquals("\"2026-11-12T10:30:00Z\"", json);
    }
}
~~~

This tests bean configuration and helps diagnose why an HTTP contract test fails. Still, it cannot replace HTTP tests because converters/codecs may hold a different mapper.

Some customizers or builders may produce mappers with equivalent behavior but different object identities. Asserting behavior is usually more resilient than asserting identical object references, unless the design strictly requires sharing a single mapper instance.

## 22. Verifying Multiple ObjectMapper Configurations by Media Type

If the application intentionally uses distinct mappers across converters, test each corresponding endpoint and media type—for instance, public JSON endpoints using `snake_case` while internal endpoints use another converter. Do not force every converter to share one naming strategy if separation is intentional.

However, multiple mappers increase complexity. Document which endpoint uses which converter, why the difference exists, and test each path's contract separately.

When differences apply only to specific types or properties, consider mix-ins, annotations, or `ObjectWriter`/`ObjectReader` instead of adding multiple global converters.

## 23. Testing Request Bodies with Charsets and Unicode Data

HTTP JSON normally uses UTF-8. Tests should include Unicode characters to catch encoding/decoding bugs:

~~~java
String requestJson = """
        {
          "display_name": "Nguyễn An – 東京",
          "created_at": "2026-11-12T10:30:00Z"
        }
        """;

mockMvc.perform(post("/api/customers")
        .contentType(MediaType.APPLICATION_JSON)
        .characterEncoding(StandardCharsets.UTF_8.name())
        .content(requestJson))
        .andExpect(status().isOk());
~~~

Check the actual Java string received by the service, not only the HTTP status. If the application handles non-ASCII characters, response body tests should also verify they are preserved intact.

## 24. Testing Jackson Binding Errors and Error Responses

Applications can standardize errors with `@ControllerAdvice`:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ApiError> handleUnreadable(
            HttpMessageNotReadableException exception
    ) {
        return ResponseEntity.badRequest().body(
                new ApiError("INVALID_JSON", "Request body is invalid")
        );
    }
}
~~~

Test:

~~~java
mockMvc.perform(post("/api/customers")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{ invalid"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("INVALID_JSON"));
~~~

Never return stack traces, internal class names, or sensitive raw payloads to clients. Server logs can retain exception causes and correlation IDs per security policy.

If an exception stems from server misconfiguration—such as a missing deserializer for a required type—classify it appropriately; do not always return an `"invalid client JSON"` code when the client cannot fix the issue.

## 25. Real HTTP Tests Over a Random Port

When you need to test the embedded server, use `RANDOM_PORT`:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CustomerRealHttpTest {

    @LocalServerPort
    int port;

    @Test
    void returnsConfiguredJsonOverHttp() {
        RestClient client = RestClient.create();

        String body = client.get()
                .uri("http://localhost:" + port + "/api/customers/42")
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(String.class);

        assertNotNull(body);
        assertTrue(body.contains("customer_id"));
    }
}
~~~

This example uses Spring Framework's `RestClient` on versions providing that API. On older versions, use `TestRestTemplate`, `WebTestClient`, or the project's existing HTTP client.

For stronger assertions, parse the response with `JsonNode` and assert fields, types, and values. Avoid checking only `body.contains(...)` when full JSON structure can be verified.

`RANDOM_PORT` is slower than `MockMvc` yet additionally exercises server startup, port binding, and the real HTTP stack.

## 26. A Useful Test Matrix for HTTP Jackson Configuration

| Configuration to Verify | Request Test | Response Test |
|---|---|---|
| Naming strategy | Send `snake_case`, verify DTO/service receives values | Verify properties emit in `snake_case` |
| `JavaTimeModule` | Send ISO timestamp | Verify ISO timestamp output |
| Offset/timezone | Send non-UTC offset | Assert `Instant` and offset per contract |
| Null inclusion | Send explicit `null` if supported | Check whether null fields are omitted or kept |
| Unknown properties | Send unknown fields | Assert accept/reject per policy |
| Enum policy | Send valid and invalid enums | Verify enum representation |
| Custom serializer | Not directly applicable | Verify output shape |
| Custom deserializer | Verify service receives expected domain value | Not directly applicable |
| Polymorphic typing | Send valid and unknown discriminators | Verify type metadata if required by contract |
| Content negotiation | Vary `Content-Type` and `Accept` | Verify status and response media type |
| Validation | Send bindable payload failing constraints | Verify status and error body |

You do not need to cram every configuration into one test. Separating tests by behavior makes it clear which feature broke when a failure occurs.

## 27. Investigation Workflow When HTTP Tests Do Not Use Expected Configuration

When HTTP tests behave differently from mapper unit tests:

1. Confirm whether the test runs MVC or WebFlux.
2. Confirm the request has `Content-Type: application/json` and an appropriate `Accept`.
3. Check endpoint `consumes`/`produces`.
4. Inspect converters/codecs registered in the context.
5. Inspect converter ordering and which mapper each converter uses.
6. Inspect the `ObjectMapper` bean, customizers, and module beans.
7. Check active profiles and property source precedence.
8. Check whether a test slice excluded required configurations.
9. Use independent JSON fixtures so writer and reader do not hide bugs together.
10. Inspect exception causes and HTTP error handlers.

If a custom converter is configured, fix the exact bean/configuration in use. Never add a second customizer without understanding precedence, as it may merely mask the problem inside tests.

## 28. Testing Habits That Create a False Sense of Security

### Serializing only with a self-created mapper

The test bypasses Spring completely and never verifies HTTP converters.

### Asserting only features on the mapper bean

Converters may be holding a different mapper.

### Testing only GET endpoints

Response serialization can pass while request deserialization is broken.

### Using only @WebMvcTest

Slices can omit production auto-configuration or required beans.

### Generating request JSON with the same ObjectMapper under test

If writer and reader both misinterpret a format consistently, round-trip tests still pass. Use literal JSON or independent contract fixtures.

### Asserting only status 200

An endpoint can return wrong property names, date formats, or null policies while still returning 200.

### Inspecting only the converter list

A converter's presence does not prove Spring picks it for a given request.

## 29. Suggested Test Suite Structure

A Spring MVC project can structure tests into three layers:

~~~text
Jackson unit tests
  - individual serializers/deserializers
  - annotations, modules, precision, and edge cases

MVC slice tests
  - @WebMvcTest
  - per-controller request binding and response JSON
  - import required Jackson configuration

Full application HTTP tests
  - @SpringBootTest + @AutoConfigureMockMvc
  - real application.yml / profiles / customizers / modules / converters
  - representative endpoints covering critical contracts
~~~

If the application uses WebFlux, replace the MVC layer with `WebTestClient` and verify the codec stack. When embedded server verification is required, add selective `RANDOM_PORT` tests rather than booting a real server for every case.

This layered structure keeps feedback fast in lower layers while still proving the deployed configuration actually works end-to-end across the HTTP pipeline.

## 30. Key Takeaways

To verify that Jackson configuration in Spring is actually applied, test JSON through HTTP endpoints. In Spring MVC, requests and responses flow through `HttpMessageConverter`; in WebFlux, they flow through codec encoders/decoders. Testing the `ObjectMapper` bean alone is only supplemental because converters/codecs may use different mappers.

Use `@SpringBootTest` with `MockMvc` to verify the full MVC context; use `@WebMvcTest` for controller slices with all required config imported; use `WebTestClient` for WebFlux and `RANDOM_PORT` when an embedded server is needed. Test both request deserialization and response serialization, `Content-Type`/`Accept`, naming strategies, Java Time, null inclusion, custom modules, and binding errors.

Use independent JSON fixtures, assert fields/values/types against the contract, and inspect converters/codecs when diagnosing issues. Never rely solely on mapper beans, converter lists, status 200, or round-trips using the same mapper. Strong HTTP contract tests prove clients can send JSON the application understands and receive the JSON the API promises.
