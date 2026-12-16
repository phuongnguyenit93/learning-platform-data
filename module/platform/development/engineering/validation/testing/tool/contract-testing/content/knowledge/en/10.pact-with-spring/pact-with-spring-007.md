# Preserving Jackson Configuration and DTO Mapping Rules

## 1. Why Must Contract Tests Use the Same JSON Rules as the Live App?

In Java/Spring, an API contract is more than HTTP method, path, and status code. **Field names, JSON data types, date/time representation, enums, null values, and unknown-field handling policies** are also part of the interface. Jackson typically handles conversion between JSON on the wire and Java DTOs in Spring Boot.

When testing a consumer with Pact, we usually only need to swap the provider's HTTP address for the mock server. If the test also swaps how the HTTP client, `ObjectMapper`, or DTO is built, the test can pass even though the live consumer cannot parse responses. The same error occurs when provider verification uses a different mapper than the one controllers use at runtime.

This lesson belongs to the **Pact with Spring** chapter and uses two Spring Boot applications as a running example:

- `checkout-consumer` calls an HTTP API to fetch product details before placing an order.
- `product-provider` exposes `GET /products/{id}` and returns product information as JSON.

The goal is preserving the **production path from HTTP to DTO and back** when running Pact consumer tests, provider verification, Pact Broker workflows, and stubs in the Spring Cloud Contract ecosystem. That way, tests catch integration-breaking changes before deployment.

After this lesson, you should be able to distinguish wire data from internal DTOs, use Spring's mapper instead of creating custom mappers in tests, explain critical mapping rules, and know which test is responsible for catching each discrepancy.

## 2. A Concrete JSON and DTO Contract

The provider returns details for product `sku-42`:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "product_id": "sku-42",
  "display_name": "Mechanical Keyboard",
  "unit_price": 49.90,
  "in_stock": true,
  "updated_at": "2026-12-01T09:30:00Z"
}
```

On the consumer side, the DTO is:

```java
public record ProductDto(
        String productId,
        String displayName,
        BigDecimal unitPrice,
        boolean inStock,
        Instant updatedAt
) {}
```

If Jackson is configured with the `SNAKE_CASE` naming strategy, fields map as follows:

| JSON on the Wire | Java DTO | Rule to Preserve |
|---|---|---|
| `product_id` | `productId` (String) | Maps snake_case to camelCase |
| `display_name` | `displayName` (String) | Keeps exact field name consumer relies on |
| `unit_price` | `unitPrice` (BigDecimal) | JSON number to exact decimal value |
| `in_stock` | `inStock` (boolean) | JSON boolean, distinct from string `"true"` |
| `updated_at` | `updatedAt` (Instant) | ISO-8601 string to UTC instant |

The provider may use different entities, services, and DTOs from the consumer. Pact only checks **what the two applications exchange over HTTP**; it does not require class names or database structures on both sides to match. Avoid putting JPA entities or entire domain models directly into contracts merely for convenience in tests.

### Distinguishing the Two Mapping Directions

- **Serialize:** from Java DTO to JSON. On the provider, the controller returns `ProductResponse` and the HTTP message converter emits JSON for the consumer.
- **Deserialize:** from JSON to Java DTO. On the consumer, the HTTP client receives the body and Jackson constructs `ProductDto`.

A Jackson option may affect only one direction. For instance, `FAIL_ON_UNKNOWN_PROPERTIES` affects **reading** JSON; `WRITE_DATES_AS_TIMESTAMPS` mainly affects **writing** temporal values. When a failure occurs, identify which app is reading, which app is writing, and which converter was invoked.

## 3. Jackson Configuration Is Part of the Operational Contract

With Spring Boot 3.x/Jackson 2, an example centralized configuration in `application.yml`:

```yaml
spring:
  jackson:
    property-naming-strategy: SNAKE_CASE
    deserialization:
      fail-on-unknown-properties: false
    serialization:
      write-dates-as-timestamps: false
```

This is an **illustrative policy**. Real systems may require rejecting unknown fields or using different date formats; always preserve the production application's decisions. Never relax settings just to make a Pact test pass.

Spring Boot may also apply `Module` beans, `Jackson2ObjectMapperBuilderCustomizer`, DTO annotations, and HTTP message converter settings. Simply seeing a few lines in YAML does not prove a test uses the same mapper as the app. The execution path through the real HTTP client/controller is the essential check.

| Setting or Rule | Risk When Test and Production Diverge |
|---|---|
| Naming strategy | JSON `product_id` never populates `productId`, causing null or wrong values |
| Java Time module | Jackson cannot read `Instant`/`LocalDate` or formats date/times differently |
| Timezone and `@JsonFormat` | A timestamp is interpreted with the wrong offset or format |
| Number/coercion | Prices parsed via `double`, losing precision or accepting string types contrary to contract |
| `@JsonProperty` and `@JsonAlias` | Accidental field rename or hiding discrepancies in tests |
| `@JsonInclude` | Null fields omitted from responses when consumers expect them |
| Enum mapping | Consumer encounters unknown enum values or case mismatches |
| Unknown properties | Provider adding a field breaks deserialization in older consumers |
| Constructor/record mapping | Immutable class fails to instantiate due to missing creator or parameter name mismatch |

An application may use `@JsonProperty("sku")` on one exception field even if most DTOs use snake_case. In that case, both local annotations and global config must survive refactoring; neither cancels the other out automatically.

## 4. Mistake: Creating Separate Jackson and HTTP Clients in Pact Tests

The following example builds objects detached from Spring:

```java
// Error-prone approach that causes config drift:
ObjectMapper mapper = new ObjectMapper();
RestClient client = RestClient.builder()
        .baseUrl(pactMockServerUrl)
        .build();
```

`new ObjectMapper()` can miss the Java Time module, naming strategy, and customizers managed by Boot. `RestClient.builder()` can also omit converters, interceptors, or error policies applied by the real app. Consequently, the Pact test would verify a synthetic path different from production.

Instead, build a shared client creation pathway. Illustrative example using Spring Framework 6.1+ `RestClient`:

```java
public final class ProductClient {
    private final RestClient restClient;

    public ProductClient(RestClient restClient) {
        this.restClient = restClient;
    }

    public ProductDto getProduct(String id) {
        return restClient.get()
                .uri("/products/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(ProductDto.class);
    }
}
```

```java
@Component
public final class ProductClientFactory {
    private final RestClient.Builder configuredBuilder;

    public ProductClientFactory(RestClient.Builder configuredBuilder) {
        this.configuredBuilder = configuredBuilder;
    }

    public ProductClient create(String baseUrl) {
        RestClient client = configuredBuilder.clone()
                .baseUrl(baseUrl)
                .build();
        return new ProductClient(client);
    }
}

@Configuration(proxyBeanMethods = false)
class ProductClientConfiguration {
    @Bean
    ProductClient productClient(
            ProductClientFactory factory,
            @Value("${product.api.base-url}") String baseUrl) {
        return factory.create(baseUrl);
    }
}
```

In production, `product.api.base-url` points to the live provider. In Pact tests, we use **this exact factory** while passing the URL supplied by the Pact mock server. `RestClient.Builder` comes from the Spring context, retaining Boot-configured customizers and HTTP message converters. `clone()` creates a dedicated builder per base URL without mutating a shared builder.

If the application also configures authentication, interceptors, request customizers, retries, or error handlers in the factory, keep them in the shared path and override only mandatory test environment parameters. If the app uses `WebClient`, reuse Spring's `WebClient.Builder` and its codecs; do not assume `RestClient` converter settings apply automatically to every HTTP client.

## 5. Consumer Pact Tests Must Call Production Clients and DTOs

Pact spins up a mock HTTP server from consumer-defined interactions. Tests must execute **real client code**, decode responses with real Jackson config, and assert DTO results.

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        properties = "product.api.base-url=http://unused.invalid"
)
@ExtendWith(PactConsumerTestExt.class)
class ProductClientPactTest {
    @Autowired
    ProductClientFactory factory;

    @Pact(consumer = "checkout-consumer")
    RequestResponsePact productExists(PactDslWithProvider pact) {
        return pact
                .given("product sku-42 exists")
                .uponReceiving("a request for product sku-42")
                .path("/products/sku-42")
                .method("GET")
                .headers(Map.of("Accept", "application/json"))
                .willRespondWith()
                .status(200)
                .headers(Map.of("Content-Type", "application/json"))
                .body(new PactDslJsonBody()
                        .stringValue("product_id", "sku-42")
                        .stringValue("display_name", "Mechanical Keyboard")
                        .decimalType("unit_price", 49.90)
                        .booleanValue("in_stock", true)
                        .stringValue("updated_at",
                                "2026-12-01T09:30:00Z"))
                .toPact();
    }

    @Test
    @PactTestFor(
            providerName = "product-provider",
            pactMethod = "productExists"
    )
    void readsProductUsingConfiguredJackson(MockServer mockServer) {
        ProductClient client = factory.create(mockServer.getUrl());
        ProductDto product = client.getProduct("sku-42");

        assertEquals("sku-42", product.productId());
        assertEquals("Mechanical Keyboard", product.displayName());
        assertEquals(0,
                product.unitPrice().compareTo(new BigDecimal("49.90")));
        assertTrue(product.inStock());
        assertEquals(Instant.parse("2026-12-01T09:30:00Z"),
                product.updatedAt());
    }
}
```

This is an illustrative skeleton with Pact JVM/JUnit 5; projects must declare dependencies and imports matching their Pact/Spring versions. The test runs in sequence:

1. Pact starts the mock server and prepares the described HTTP response.
2. The application factory builds a client from the Spring-managed builder, changing only the base URL.
3. The client sends the exact method, path, and `Accept` header, then deserializes the body into `ProductDto`.
4. Assertions confirm product name, price, stock status, and timestamp were parsed accurately.
5. Pact exports the contract so the provider can verify it independently.

`decimalType("unit_price", 49.90)` illustrates a matcher for JSON decimals. The literal `49.90` in the DSL call is a double used as an example; **never use `double` to store money in business logic**. DTOs still use `BigDecimal`. `compareTo` in the assertion compares by numeric value, preventing `49.9` and `49.90` from failing solely due to scale differences; if scale is a real API requirement, test it explicitly.

The timestamp in the example is fixed for readability. For APIs with continuously changing timestamps, use a Pact format matcher rather than forcing the provider to always return a hardcoded timestamp. Only put constraints the consumer genuinely requires into the contract.

### Why Not Read JSON as a `String` or `Map` in Tests?

If a Pact test performs HTTP and merely asserts the body contains `"product_id"`, it can pass even when production fails to deserialize JSON into `ProductDto`. Likewise, a test-only DTO with custom annotations can hide that the production DTO lacks `SNAKE_CASE` settings. Therefore, let the **real client code and real DTO** decode the body.

## 6. Testing High-Risk Jackson Edge Cases Separately

A single Pact interaction cannot replace all JSON configuration tests. Cases like added fields, nulls, unknown enums, or timestamp formats should have dedicated tests using the application's mapper.

Example test reading JSON with an extra field via Spring's `ObjectMapper`:

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        properties = "product.api.base-url=http://unused.invalid"
)
class ProductDtoJacksonTest {
    @Autowired
    ObjectMapper objectMapper;

    @Test
    void readsWireJsonUsingApplicationMapper() throws Exception {
        String json = """
            {
              "product_id": "sku-42",
              "display_name": "Mechanical Keyboard",
              "unit_price": 49.90,
              "in_stock": true,
              "updated_at": "2026-12-01T09:30:00Z",
              "internal_note": "new provider field"
            }
            """;

        ProductDto product = objectMapper.readValue(
                json, ProductDto.class);

        assertEquals("sku-42", product.productId());
        assertEquals(new BigDecimal("49.90"), product.unitPrice());
        assertTrue(product.inStock());
        assertEquals(Instant.parse("2026-12-01T09:30:00Z"),
                product.updatedAt());
    }
}
```

This test follows the example policy `FAIL_ON_UNKNOWN_PROPERTIES=false`, so `internal_note` is ignored. If the application enforces a strict policy, write tests matching that policy. Do not add `internal_note` to the Pact contract if the consumer does not use it; doing so turns an unimportant field into a mandatory requirement for the provider.

### Annotations Are Intentional Exceptions

```java
public record PriceDto(
        @JsonProperty("sku") String productId,
        @JsonProperty("price_amount") BigDecimal amount,
        String currencyCode
) {}
```

With `SNAKE_CASE`, `currencyCode` maps to `currency_code`, whereas the two `@JsonProperty` fields keep the exact annotation names. Changing an annotation can be an API change even if Java field names and database columns stay untouched.

### Missing Fields, Nulls, and Default Values

`boolean inStock` is a primitive. Depending on mapper config and DTO instantiation, a missing/null field might default to `false` or throw an error. If "stock unknown" differs from "out of stock," consider `Boolean` with null checks or mandatory field validation.

For money, JSON number `49.90` differs from JSON string `"49.90"` even though Jackson can be configured to coerce types. Contracts should declare the exact wire type, while business validation checks non-negative amounts, currency codes, and valid ranges. Never rely on accidental coercion to confirm API compatibility.

## 7. Provider Verification Must Traverse Spring and the Real Serializer

Once consumers publish Pacts to Pact Broker, the provider must replay interactions against the running application in a test environment.

```mermaid
flowchart LR
    A[Pact interaction] --> B[HTTP request to Spring Boot]
    B --> C[Controller and service]
    C --> D[Provider response DTO]
    D --> E[Jackson HTTP message converter]
    E --> F[Actual JSON]
    F --> G[Pact compares with contract]
```

Illustrative provider verification structure:

```java
@Provider("product-provider")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ProductProviderVerificationTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product sku-42 exists")
    void productExists() {
        // Prepare product sku-42 in test database.
        // Use deterministic data; never read production database.
    }
}
```

Pact Broker URL/credentials and dependency declarations are configured per project. Because verification hits the provider over HTTP on a random port, responses pass through the Spring Boot-configured controller and Jackson converter. Provider states prepare stable data—**never replace responses with handwritten JSON**. If a test mocks out the serializer itself, it can miss the exact mapping bug it exists to catch.

Suppose the provider accidentally drops `SNAKE_CASE` config and returns:

```json
{
  "productId": "sku-42",
  "displayName": "Mechanical Keyboard",
  "unitPrice": 49.90,
  "inStock": true,
  "updatedAt": "2026-12-01T09:30:00Z"
}
```

Provider service unit tests may stay green, yet the Pact requires fields like `product_id` and `unit_price`. Provider verification will flag the mismatch. If the provider emits valid JSON yet the live consumer still fails, inspect the consumer's mapper/client. Both testing sides complement one another; neither replaces the other.

## 8. Spring Cloud Contract and Stubs Must Reflect Real Mapping Too

Spring Cloud Contract works differently from Pact: contracts are defined (usually in the provider source), generating provider tests and consumer stubs. Yet Jackson consistency matters just as much:

- Generated provider tests should run through real Spring controllers and converters, or through `MockMvc` configured by the Spring context. Building manual converters in tests can bypass production customizers.
- Stubs represent contracted responses and **do not automatically prove** the real provider serializes DTOs correctly. Generated provider tests confirm the implementation.
- Consumer tests using stubs must still run production HTTP clients and DTOs; switching to a custom mapper only verifies the test's mapping path.
- Stub artifacts must carry explicit versions matching the contract/provider version, avoiding silent overwrites of older stubs.

Consider changing `unit_price` to `price`: updating DTO, contract DSL, and stub together can make new tests pass while deployed consumers still read `unit_price`. Coordinate consumer/provider versions. With Pact, store verification results on the Broker and run `can-i-deploy` before release; with Spring Cloud Contract, manage stub/contract versions and the lifecycle of active consumers.

## 9. Matrix for Detecting Mapping-Breaking Changes

| Change | Consumer Pact Test | Provider Verification | Supplementary Mapper/DTO Test |
|---|---|---|---|
| Provider renames `product_id` to `productId` | Mock still simulates old API | Detects wrong wire field | Pinpoints provider naming strategy config |
| Consumer drops Java Time module | Fails to deserialize `Instant` | May pass since provider unchanged | Identifies missing mapper/module in consumer |
| Provider adds unused field | Usually unaffected when policy allows | May still pass | Checks unknown-properties policy |
| Provider changes number to string | Mock test simulates old contract | Type matcher can detect | Checks coercion and validation |
| Provider drops `in_stock` field | Mock still returns old field | Detects if contract requires field | Checks missing/null/false distinction |
| Changes `updated_at` format | Mock test may not reflect change | Detects if matcher/value constrains it | Checks timestamp parser and timezone |
| Consumer uses non-production DTO | Can create false green | Cannot see consumer code | Compares actual wiring and mapper |

To avoid brittle tests, include in contracts only fields the consumer genuinely relies on. To avoid overly loose tests, do not use catch-all type matchers when the consumer needs a specific type.

## 10. Common Errors and Root-Cause Analysis

**Pact consumer test passes, production throws `UnrecognizedPropertyException`:** check whether the consumer test uses the builder/mapper from the Spring context; inspect the unknown-field policy per profile. Never rely on assumed Jackson defaults.

**DTO receives null for `displayName`:** check whether real JSON has `display_name`, what naming strategy is active on the real mapper, and whether DTO annotations rename properties.

**`InvalidDefinitionException` for `Instant`:** the client/test may have instantiated `new ObjectMapper()` missing the Java Time module. Keep the proper mapper rather than changing temporal types to `String` just to pass tests.

**Provider verification passes yet consumer still fails to parse:** the provider may follow the JSON contract while the consumer uses the wrong converter, an incompatible DTO, or buggy post-deserialization mapping. You need consumer contract tests invoking the real client.

**Flaky tests passing sometimes and failing other times:** provider states may share data, duplicate IDs, or depend on clock time; or tests may mutate a singleton mapper bean. Use isolated fixtures, dedicated test DBs, and avoid mutating shared singletons per test.

**Local machine differs from CI:** compare JDK, Spring/Jackson versions, profiles, timezones, locales, Jackson module configurations, and dependencies. Use consistent data formats instead of relying on environment defaults.

When a test fails, ask three questions in order: *What is the actual JSON on the wire? Which real object/DTO is being read or written? Which mapper/converter processed it?* Never alter Pact matchers to "wave through" an unagreed API change.

## 11. Bringing DTO Mapping Preservation into CI/CD

```mermaid
flowchart TD
    A[Commit checkout-consumer] --> B[Mapper and DTO tests]
    B --> C[Pact consumer tests via Spring client]
    C --> D[Publish Pact and consumer version]
    D --> E[Pact Broker]
    F[Commit product-provider] --> G[Provider tests and DTO serialization]
    G --> H[Provider verification via Spring HTTP]
    E --> H
    H --> I[Publish verification result and provider version]
    I --> J[can-i-deploy for target environment]
    J --> K{Compatible?}
    K -->|Yes| L[Proceed with deploy per policy]
    K -->|No| M[Block and investigate mismatch]
```

A trustworthy pipeline needs to:

1. Separately test error-prone Jackson rules: snake_case, Java Time, enums, nulls, decimals, and added fields.
2. Run Pact consumer tests with production clients and DTOs, overriding only the endpoint and necessary environment settings.
3. Run provider verification through the Spring runtime to inspect bodies after Jackson serialization.
4. Publish Pacts and verification results with immutable version identifiers (such as commit SHA) and appropriate branch/environment tags.
5. Check deployability against relevant versions in the target environment; a published Pact alone does not prove the provider verified it.
6. Coordinate releases when changing formats, field names, or types: avoid dropping support for older consumers while they remain active.

The consumer reading the mock, the provider returning contracted JSON, and the two versions having Broker compatibility evidence are **three distinct proofs**. Review all three before major integration changes.

## 12. Self-Check Exercise

Across `checkout-consumer` and `product-provider`, perform in order:

1. Create `ProductDto` with `BigDecimal`, `Instant`, and `SNAKE_CASE` config as shown.
2. Create `ProductClientFactory` using Spring-managed `RestClient.Builder` for both production and tests.
3. Write the `GET /products/sku-42` Pact interaction and assertions for DTO values.
4. Run provider verification with state `product sku-42 exists` and deterministic test data.
5. Intentionally change provider output from `product_id` to `productId` and observe provider verification failing.
6. Restore the provider, then temporarily remove the naming strategy in the consumer test context and observe deserialization failures or wrong DTO values.
7. Add a JSON field unused by the consumer; verify the unknown-properties policy with a separate mapper test.
8. Explain which test catches each failure without editing contracts to hide mismatches.

You have met the objective when you can demonstrate: **Pact accurately describes the HTTP interaction; the consumer's Jackson parses responses using production config; the provider's Jackson produces contract-compliant JSON; and test data/versions can be verified independently in CI/CD.**
