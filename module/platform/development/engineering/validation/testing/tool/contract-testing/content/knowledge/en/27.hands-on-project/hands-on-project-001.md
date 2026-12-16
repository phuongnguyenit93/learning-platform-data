# Building an Order and Product Catalog Service Pair

## 1. Project Goal

In this hands-on project, you build two independent Java/Spring applications:

- **catalog-service** manages the product catalog and exposes product information over an HTTP API.
- **order-service** accepts orders, calls `catalog-service` to verify products and retrieve prices, then computes the total amount and creates the order.

`order-service` is the **consumer** of the `catalog-service` API; `catalog-service` is the **provider**. Both applications can be built, tested, and deployed independently. As a result, when the provider changes a path, status, header, or response field, the consumer can break even though each repository still builds successfully on its own.

The goal is to use contract testing to protect the boundary between the two services:

1. Write consumer interactions in `order-service` using Pact.
2. Publish the Pact to Pact Broker with explicit version and branch metadata.
3. Verify that `catalog-service` actually satisfies the Pact via provider verification.
4. Use Spring Cloud Contract to describe provider-owned contracts and generate tests/stubs for development when the team needs that workflow.
5. Integrate results into CI/CD and check deployability against currently running versions.

The **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module focuses on practicing contract testing automation in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract—from consumer interactions to provider verification, stub generation, data isolation, version management, and CI/CD. This lesson connects those techniques into a scalable project.

Upon completion, you will be able to explain the boundary between the two services, run consumer contract tests, verify the provider against real Spring Boot, manage fixtures/provider states, publish contract artifacts, and design a pipeline that prevents an incompatible version from being deployed.

## 2. Business Scenario

A customer places an order containing one or more SKUs. `order-service` does not own catalog data; it queries `catalog-service` to learn whether each product exists, is active for sale, and what its unit price is.

Example:

~~~text
Order creation request:
  SKU-123 x 2
  SKU-456 x 1

Catalog returns:
  SKU-123: 129000 VND, active=true
  SKU-456:  89000 VND, active=true

Order service computes:
  2 * 129000 + 1 * 89000 = 347000 VND
~~~

If a SKU does not exist, `order-service` rejects order creation. If the product exists but is `inactive`, `order-service` also rejects it according to business rules. The price is read from the catalog at order creation time and stored on the order line so already-created orders do not change when the catalog updates prices later.

This is a simplified learning model. Real-world commerce systems may require separate reservation, price quote, tax, promotion, currency conversion, inventory, and idempotency handling. Do not include all of those in the first project, because the primary objective is protecting the contract between `order-service` and `catalog-service`.

## 3. Overall Architecture

~~~mermaid
flowchart LR
    Client["API client"] --> Order["order-service"]
    Order -->|"GET /api/products/{sku}"| Catalog["catalog-service"]
    Order --> OrderDB[("Order database")]
    Catalog --> CatalogDB[("Catalog database")]
    PactTest["Pact consumer tests"] --> Mock["Pact mock provider"]
    Order -. "consumer contract" .-> Broker["Pact Broker"]
    Broker -. "pacts to verify" .-> CatalogTest["Catalog provider verification"]
    Catalog -. "verification result" .-> Broker
    SCC["Spring Cloud Contract"] --> Stubs["Versioned stub artifact"]
    Stubs -. "local consumer tests" .-> Order
~~~

Main flow:

1. The client sends `POST /api/orders` to `order-service`.
2. `order-service` calls `GET /api/products/{sku}` for each product to verify.
3. `catalog-service` returns product details or a `404` error.
4. `order-service` validates `active`, `currency`, and `quantity`, and computes the total amount.
5. `order-service` persists the order and returns `201 Created`.
6. Pact tests protect the interactions `order-service` needs from `catalog-service`.
7. Pact Broker stores Pacts and provider verification results so the pipeline can make deployment decisions.

Pact Broker is not on the business request path. At runtime, `order-service` still calls `catalog-service` directly over HTTP; the Broker stores and coordinates contract artifacts and verification results.

## 4. Division of Responsibility and Ownership

| Component | Responsibility | Contract to protect |
| --- | --- | --- |
| `catalog-service` | Look up products by SKU | GET product, success/error responses |
| `order-service` | Create orders and call catalog | Required request/response from catalog |
| Pact consumer test | Describe interactions `order-service` depends on | Method, path, headers, status, and body |
| Pact provider verification | Replay interactions against real `catalog-service` | Catalog satisfies published Pacts |
| Pact Broker | Store Pacts/versions/branches and verification results | Compatibility evidence |
| Spring Cloud Contract | Provider-owned HTTP contracts, generated tests, and stubs | Contract published by the provider |

The consumer owns the question: "What do I need the provider to return to fulfill my use case?" The provider owns the question: "What API do I commit to providing?" Both perspectives complement each other.

In this project, Pact is the primary consumer-driven workflow between `order-service` and `catalog-service`. Spring Cloud Contract is used as a supplementary provider-owned workflow to generate executable contract tests and stub artifacts. If the team decides both tools describe the same interaction, establish a synchronization process to avoid two conflicting sources of truth.

## 5. Recommended Repository Structure

You can use a monorepo for learning, while keeping each service's build lifecycle independent:

~~~text
order-catalog-contract-lab/
  pom.xml
  catalog-service/
    pom.xml
    src/main/java/com/acme/catalog/
      CatalogApplication.java
      api/ProductController.java
      application/ProductQueryService.java
      domain/Product.java
      infrastructure/ProductRepository.java
    src/main/resources/
      application.yml
    src/test/java/com/acme/catalog/
      ProductControllerTest.java
      CatalogProviderPactTest.java
      CatalogContractBase.java
    src/test/resources/contracts/
      product/
        get-product.groovy
  order-service/
    pom.xml
    src/main/java/com/acme/order/
      OrderApplication.java
      api/OrderController.java
      application/CreateOrderService.java
      catalog/CatalogClient.java
      domain/Order.java
    src/main/resources/
      application.yml
    src/test/java/com/acme/order/
      CreateOrderServiceTest.java
      CatalogClientPactTest.java
      OrderApiTest.java
~~~

Pact consumer tests belong in `order-service` because the consumer defines its needs. Provider verification belongs in `catalog-service` because the provider runs its real application to verify the Pact. SCC contract files belong in `catalog-service` if the catalog team owns the provider contract and publishes stubs.

Do not place Pact consumer tests inside `catalog-service` merely because it is the service being verified. Doing so reverses ownership and makes it unclear who is responsible for updating interactions.

## 6. Technologies and Dependencies

A suitable stack for this lab:

- Java 21 or the Java version supported by your project's Spring Boot release train;
- Spring Boot;
- Spring Web and Spring Validation;
- Spring Data JPA with H2 for tests or a dedicated database;
- Spring Kafka is not required for this HTTP project;
- Pact JVM JUnit 5 consumer and provider modules;
- Pact Broker;
- Spring Cloud Contract Maven plugin and verifier;
- Spring Cloud Contract Stub Runner for consumer tests that require provider stubs;
- Maven Surefire/Failsafe aligned with how unit and integration tests are organized.

Declare dependencies using the BOM/version matrix selected by the project. Do not randomly mix Spring Boot, Spring Cloud release train, Pact JVM, Avro, or Confluent versions just because each individual dependency has a newer release.

Example consumer dependency in `order-service`:

~~~xml
<dependency>
  <groupId>au.com.dius.pact.consumer</groupId>
  <artifactId>junit5</artifactId>
  <scope>test</scope>
</dependency>
~~~

Example provider verification dependency in `catalog-service`:

~~~xml
<dependency>
  <groupId>au.com.dius.pact.provider</groupId>
  <artifactId>junit5</artifactId>
  <scope>test</scope>
</dependency>
~~~

Example SCC verifier dependency:

~~~xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
~~~

`order-service` can also include `spring-cloud-starter-contract-stub-runner` in `test` scope if it needs to run stub artifacts published by `catalog-service`. Dependency and plugin versions should be managed in the parent POM or via dependency management.

## 7. Defining the catalog-service API

Endpoint:

~~~http
GET /api/products/{sku}
Accept: application/json
~~~

Success response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "name": "Mechanical Keyboard",
  "unitPrice": 129000.00,
  "currency": "VND",
  "active": true
}
~~~

Not-found response:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "PRODUCT_NOT_FOUND",
  "message": "Product was not found"
}
~~~

Contract decisions:

- `sku` is a string and appears in the path.
- `unitPrice` is a JSON number, handled in Java using `BigDecimal`.
- `currency` is a currency code, e.g., `VND`.
- `active` indicates whether the product is allowed to be ordered.
- Missing SKUs return `404` with an error body containing a stable `code`.
- `Content-Type` is `application/json` for both success and error responses.

Do not make the specific price `129000.00` an invariant for every product. The consumer needs to know the field is numeric with currency semantics; specific fixtures exist only to reproduce the interaction.

## 8. Model and Response DTO of catalog-service

The domain model can be simple:

~~~java
public record Product(
    String sku,
    String name,
    BigDecimal unitPrice,
    String currency,
    boolean active
) {}
~~~

DTO for the HTTP response:

~~~java
public record ProductResponse(
    String sku,
    String name,
    BigDecimal unitPrice,
    String currency,
    boolean active
) {
    static ProductResponse from(Product product) {
        return new ProductResponse(
            product.sku(),
            product.name(),
            product.unitPrice(),
            product.currency(),
            product.active()
        );
    }
}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/api/products")
class ProductController {
    private final ProductQueryService products;

    ProductController(ProductQueryService products) {
        this.products = products;
    }

    @GetMapping("/{sku}")
    ProductResponse get(@PathVariable String sku) {
        return ProductResponse.from(products.getRequired(sku));
    }
}
~~~

If `ProductQueryService` does not find the SKU, it throws a domain exception. `@RestControllerAdvice` translates that exception into `404` with `ErrorResponse`. Exception translation must be tested through an HTTP integration test, because testing the service directly does not verify the final HTTP status and body.

## 9. Data Fixtures for catalog-service

Create fixtures with stable identifiers:

| SKU | Name | Unit price | Currency | Active |
| --- | --- | ---: | --- | --- |
| `SKU-123` | Mechanical Keyboard | `129000.00` | `VND` | `true` |
| `SKU-456` | Wireless Mouse | `89000.00` | `VND` | `true` |
| `SKU-789` | Retired Headset | `250000.00` | `VND` | `false` |

States used in tests:

- `SKU-123` exists and is active;
- `SKU-789` exists but is inactive;
- `SKU-MISSING` does not exist.

Fixtures must be recreated or reset for each test or provider state. Do not depend on developer-local data or a staging database that others might modify.

## 10. Defining the order-service API

Order creation endpoint:

~~~http
POST /api/orders
Content-Type: application/json
~~~

Request:

~~~json
{
  "items": [
    {"sku": "SKU-123", "quantity": 2},
    {"sku": "SKU-456", "quantity": 1}
  ]
}
~~~

Response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "ORD-1001",
  "status": "CREATED",
  "currency": "VND",
  "total": 347000.00
}
~~~

If the catalog returns `404` for a SKU, `order-service` returns `422 Unprocessable Entity` with error code `PRODUCT_NOT_ORDERABLE`. If the product is inactive, `order-service` also rejects the request. Never persist a partial order when any line is invalid.

This is the inbound API of `order-service`; it is not the interaction that `order-service`'s Pact consumer test publishes for `catalog-service`. Pact in this project focuses on outbound requests from `order-service` to `catalog-service`.

## 11. Calling catalog-service Through an Adapter in order-service

Isolating the HTTP client behind an adapter lets you test business logic independently of HTTP details:

~~~java
public record CatalogProduct(
    String sku,
    String name,
    BigDecimal unitPrice,
    String currency,
    boolean active
) {}

public class CatalogClient {
    private final RestClient http;

    public CatalogClient(RestClient.Builder builder, String baseUrl) {
        this.http = builder.baseUrl(baseUrl).build();
    }

    public CatalogProduct getProduct(String sku) {
        return http.get()
            .uri("/api/products/{sku}", sku)
            .retrieve()
            .body(CatalogProduct.class);
    }
}
~~~

In a real application, the base URL is bound from configuration properties, such as `catalog.base-url`. Tests can instantiate the adapter with the Pact mock server or Stub Runner URL. Never hard-code `localhost` and a fixed port in production code.

HTTP errors should be handled in the adapter or an explicit mapping layer. For example, a `404` from catalog is mapped to `ProductNotOrderableException` in the application layer; `5xx`/timeouts are classified as dependency unavailable so the order API does not mistakenly return `PRODUCT_NOT_FOUND`.

## 12. Order Creation and Price Calculation Logic

Application service:

~~~java
public Order create(CreateOrderCommand command) {
    if (command.items().isEmpty()) {
        throw new InvalidOrderException("Order must contain items");
    }

    List<OrderLine> lines = new ArrayList<>();
    String currency = null;

    for (CreateOrderItem item : command.items()) {
        CatalogProduct product = catalogClient.getProduct(item.sku());

        if (!product.active()) {
            throw new ProductNotOrderableException(item.sku());
        }
        if (item.quantity() < 1) {
            throw new InvalidOrderException("Quantity must be positive");
        }
        if (currency != null && !currency.equals(product.currency())) {
            throw new MixedCurrencyOrderException();
        }

        currency = product.currency();
        BigDecimal lineTotal = product.unitPrice()
            .multiply(BigDecimal.valueOf(item.quantity()));
        lines.add(new OrderLine(
            product.sku(),
            product.name(),
            item.quantity(),
            product.unitPrice(),
            lineTotal,
            product.currency()
        ));
    }

    BigDecimal total = lines.stream()
        .map(OrderLine::lineTotal)
        .reduce(BigDecimal.ZERO, BigDecimal::add);

    return orderRepository.save(
        Order.created(lines, total, currency)
    );
}
~~~

This is Java-like pseudocode to clarify the flow; constructors and domain factories must match your project's actual models. The project should store a snapshot of product name, unit price, and currency on each order line so order history does not change when the catalog updates products.

## 13. First Consumer Contract: Product Exists

`order-service` needs an interaction:

~~~text
Given: SKU-123 exists and is active
Upon: GET /api/products/SKU-123
Expect:
  status = 200
  Content-Type = application/json
  body contains sku, name, unitPrice, currency, active
~~~

The Pact consumer test creates a mock provider from that interaction. `order-service` calls the real `CatalogClient` over HTTP to that mock server; the test does not directly invoke a fake method returning `CatalogProduct`.

Pact JVM JUnit 5 example:

~~~java
@ExtendWith(PactConsumerTestExt.class)
class CatalogClientPactTest {

    @Pact(consumer = "order-service", provider = "catalog-service")
    V4Pact productExists(PactDslWithProvider builder) {
        return builder
            .given("SKU-123 exists and is active")
            .uponReceiving("order service looks up an active product")
            .path("/api/products/SKU-123")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-123")
                .stringType("name", "Mechanical Keyboard")
                .decimalType("unitPrice", 129000.00)
                .stringValue("currency", "VND")
                .booleanType("active", true))
            .toPact(V4Pact.class);
    }

    @TestTemplate
    @PactTestFor(providerName = "catalog-service", pactMethod = "productExists")
    void readsProductFromCatalog(MockServer mockServer) {
        CatalogClient client = new CatalogClient(
            RestClient.builder(),
            mockServer.getUrl()
        );

        CatalogProduct product = client.getProduct("SKU-123");

        assertEquals("SKU-123", product.sku());
        assertEquals("Mechanical Keyboard", product.name());
        assertEquals(new BigDecimal("129000.0"), product.unitPrice());
        assertEquals("VND", product.currency());
        assertTrue(product.active());
    }
}
~~~

Pact DSL method signatures can vary slightly across major versions. Align imports and APIs with the Pact JVM version pinned in your project. The example illustrates the key elements: consumer/provider names, provider state, request, response, and the real HTTP client calling the mock server provided by Pact.

## 14. Do Not Over-Specify the Response

Consumer `order-service` needs `sku`, `name`, `unitPrice`, `currency`, and `active`. If the catalog response also contains:

~~~json
{
  "sku": "SKU-123",
  "name": "Mechanical Keyboard",
  "unitPrice": 129000.00,
  "currency": "VND",
  "active": true,
  "internalWarehouseCode": "WH-03",
  "searchRank": 12
}
~~~

`order-service` does not need to depend on `internalWarehouseCode` or `searchRank`. The Pact should describe only the fields the consumer actually uses. Locking down the entire payload and every auxiliary value makes it difficult for the provider to add metadata that does not affect consumers.

However, do not loosen the contract so much that required semantics are skipped. `unitPrice` must be a number; `currency` must be a code `order-service` supports; `active` must be a boolean. The contract balances protecting the consumer with allowing the provider to evolve.

## 15. Second Interaction: Missing SKU

`order-service` needs to know what format the provider returns for `404`:

~~~text
Given: SKU-MISSING does not exist
Upon: GET /api/products/SKU-MISSING
Expect:
  status = 404
  Content-Type = application/json
  body.code = PRODUCT_NOT_FOUND
~~~

Pact interaction:

~~~java
@Pact(consumer = "order-service", provider = "catalog-service")
V4Pact productMissing(PactDslWithProvider builder) {
    return builder
        .given("SKU-MISSING does not exist")
        .uponReceiving("order service looks up a missing product")
        .path("/api/products/SKU-MISSING")
        .method("GET")
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "PRODUCT_NOT_FOUND")
            .stringType("message", "Product was not found"))
        .toPact(V4Pact.class);
}
~~~

The consumer adapter must map `404` to a domain exception. Do not let HTTP exceptions leak across the entire application without a clear convention. Likewise, do not translate every error into `404`: a timeout or `503` does not mean the product does not exist.

## 16. Third Interaction: Inactive Product

`SKU-789` exists, with `active=false`:

~~~text
GET /api/products/SKU-789
-> 200
{
  "sku": "SKU-789",
  "name": "Retired Headset",
  "unitPrice": 250000.00,
  "currency": "VND",
  "active": false
}
~~~

In terms of the HTTP contract, this is still an existing product resource. `order-service` reads `active=false` and rejects order creation. Do not turn inactive products into `404` if the catalog defines the product as still existing and queryable.

Application service tests should verify:

- `CatalogClient` receives the inactive response;
- `order-service` throws `ProductNotOrderableException`;
- `orderRepository` does not save an order;
- The API returns the status and error body defined by `order-service`'s contract.

This demonstrates that the HTTP contract and the consumer's business rules are related, yet distinct.

## 17. Testing Provider State and Isolating Data

Pact provider verification must prepare the state required by each interaction. Provider state is per-interaction fixture setup, not shared production state.

Example in `catalog-service`:

~~~java
@State("SKU-123 exists and is active")
void activeProductExists() {
    productRepository.deleteAll();
    productRepository.save(new ProductEntity(
        "SKU-123",
        "Mechanical Keyboard",
        new BigDecimal("129000.00"),
        "VND",
        true
    ));
}

@State("SKU-MISSING does not exist")
void missingProduct() {
    productRepository.deleteBySku("SKU-MISSING");
}
~~~

This is illustrative. Annotation names and imports must follow the Pact provider JUnit 5 module. For database tests, run transaction/reset logic or use an isolated schema so state does not leak across interactions.

Principles:

- Fixture data uses deterministic SKUs;
- Each state can run independently;
- Do not rely on interaction execution order;
- Never connect to the production database;
- Never use a shared mutable singleton as state;
- Clean up after tests or create a fresh test database;
- Parallel tests must not write to the same fixture without isolation.

If the provider state `"SKU-123 exists"` passes only when another test ran beforehand, the suite is not properly isolated.

## 18. Provider Verification in catalog-service

Provider verification replays interactions published in Pact Broker against the real `catalog-service`. A JUnit 5 skeleton:

~~~java
@Provider("catalog-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CatalogProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-123 exists and is active")
    void activeProductExists() {
        // Prepare deterministic catalog fixture.
    }

    @State("SKU-MISSING does not exist")
    void missingProduct() {
        // Ensure this SKU is absent.
    }
}
~~~

Provider verification must target the Spring application running in the test context, not the Pact mock server. The Pact mock server serves consumer tests; provider verification calls `catalog-service`.

The Pact Broker URL and token are supplied through environment variables, a secret store, or appropriate system properties. Never hard-code credentials in source code, POMs, or test reports. Annotations and provider configuration must be pinned to the project's Pact JVM version.

## 19. Versioning and Branching Pacts

Pact documents must be published with metadata identifying which consumer version created them. Typically a commit SHA or immutable build version is used; the branch name tells the Broker which branch the contract belongs to.

Example metadata:

~~~text
consumer: order-service
consumer version: 8d7b1c4
branch: feature/catalog-price
provider: catalog-service
~~~

Provider verification must also publish the corresponding provider version. If you only publish Pacts without publishing verification results, the Broker has no evidence that a specific provider build verified those interactions.

Never publish every Pact under the same static version such as `local` or `latest`. Immutable versions enable build traceability and `can-i-deploy` decisions.

## 20. Pact Broker in the Development Lifecycle

~~~mermaid
sequenceDiagram
    participant O as order-service CI
    participant B as Pact Broker
    participant C as catalog-service CI
    O->>O: Run consumer Pact tests
    O->>B: Publish pact + consumer version/branch
    C->>B: Fetch pacts selected for verification
    C->>C: Start catalog Spring application
    C->>C: Verify interactions and provider states
    C->>B: Publish provider verification result
    O->>B: Query compatibility for deployment
    B-->>O: Compatible or not verified
~~~

The Broker manages:

- Consumer/provider participants;
- Pact versions;
- Branches and tags;
- Provider verification results;
- Deployment/release metadata if published by the pipeline;
- Compatibility queries for deployment decisions.

The Broker does not run tests itself and does not replace the CI runner. CI must supply the exact artifact/version and execute provider verification.

## 21. Consumer Version Selectors and Provider Verification

`catalog-service` does not necessarily have to verify every Pact ever published. It should select the consumer versions that remain relevant, for example:

- Consumer versions currently deployed;
- Consumer version on the `main` branch;
- Consumer branches marked by the team as requiring support;
- Pacts selected by release policy.

Selectors must reflect real deployments. If catalog verifies only the latest Pact, an older consumer running in production may be overlooked. If it verifies every historical Pact indefinitely, builds can be blocked by retired consumers.

Define a support window:

~~~text
Verify:
  - currently deployed consumer versions
  - main branch consumer version
  - explicitly supported release branches

Retire:
  - consumer versions no longer deployed or supported
~~~

Specific selectors are configured in Pact Broker / the Pact provider plugin per the version in use. Document the policy alongside release documentation so the team understands why a Pact is selected or excluded.

## 22. can-i-deploy and Deployment Safety

Before deploying a new `catalog-service` version, the pipeline can ask the Broker whether that provider version is compatible with currently deployed consumer versions. Before deploying `order-service`, the pipeline can check whether that version's consumer Pact has been verified by the provider.

~~~text
Build order-service v8d7b1c4
  -> publish pact
  -> catalog-service verifies pact
  -> publish verification result
  -> can-i-deploy order-service v8d7b1c4
  -> deploy only if compatible
~~~

~~~text
Build catalog-service v9f0a21d
  -> verify selected consumer pacts
  -> publish provider verification result
  -> can-i-deploy catalog-service v9f0a21d
  -> deploy only if compatible
~~~

A "not verified" result differs from "verified and failed". Neither should be treated as compatible; the pipeline should treat missing evidence according to a fail-safe policy. Never bypass the gate by setting wrong versions or using `latest`.

## 23. Spring Cloud Contract: Provider-Owned Contracts

In addition to Pact consumer-driven contracts, `catalog-service` can own an SCC contract to describe the provider API and generate tests and stubs. Example Groovy DSL:

~~~groovy
Contract.make {
    name "getProductBySku"
    request {
        method GET()
        urlPath("/api/products/SKU-123")
        headers {
            accept(applicationJson())
        }
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            name: "Mechanical Keyboard",
            unitPrice: 129000.00,
            currency: "VND",
            active: true
        )
    }
}
~~~

The SCC plugin can generate provider-side tests from the contract and package stub mappings into an artifact with the `stubs` classifier. Provider tests still require an appropriate base class/application setup and fixtures to execute requests.

This SCC contract belongs to `catalog-service` because the provider team owns the endpoint specification. It does not automatically replace the Pact published by `order-service`. Both workflows must be clearly understood:

- Pact: the consumer describes needed interactions; the provider verifies selected Pacts.
- SCC: the provider defines contracts; generated tests check the provider, and stub artifacts can be used by consumers.

If both check `GET /api/products/{sku}`, share fixtures and review changes in sync. Do not let Pact require `currency` while the SCC contract accidentally omits `currency`, or vice versa.

## 24. Using Stub Runner in order-service

The stub artifact built and published by `catalog-service` can be used to run `order-service` tests without starting the real `catalog-service`.

Example:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = {"com.acme:catalog-service:1.2.0:stubs"},
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class OrderCatalogStubTest {
    @Autowired
    StubFinder stubFinder;

    @Test
    void usesCatalogStub() {
        URL catalogUrl = stubFinder.findStubUrl(
            "com.acme", "catalog-service"
        );
        assertNotNull(catalogUrl);

        // Configure CatalogClient with catalogUrl and run order use case.
    }
}
~~~

The stub port is dynamic. Obtain the URL from `StubFinder` after the runner is ready; never hard-code `8080` or another fixed port. Artifact versions should be pinned in CI for reproducible tests, while the port changing across runs is expected.

Stub Runner is useful for local integration tests and tests needing deterministic responses. It does not replace provider verification against the real application: stubs only return declared responses without running catalog business logic or databases.

## 25. When to Use the Pact Mock Server vs. SCC Stubs

| Need | Suitable tool |
| --- | --- |
| Write interactions `order-service` needs | Pact consumer test |
| Verify `catalog-service` satisfies interactions | Pact provider verification |
| Store contract/version/verification evidence | Pact Broker |
| Provider publishes contracts and generates provider tests | Spring Cloud Contract |
| Generate an HTTP stub artifact from SCC contracts | SCC Stub Runner |
| Test `order-service` business logic independently | Unit test with fake `CatalogClient` |
| Verify `order-service` invokes proper HTTP client behavior | Pact mock server or SCC stub depending on test scope |

Do not use a fake object returning a Product DTO to claim the HTTP contract was tested. Do not use a stub artifact to claim the real provider implementation was verified.

## 26. Isolating Data Between Both Services

`catalog-service` and `order-service` should have independent databases and test fixtures. Consumer contract tests must not depend on the catalog database; the Pact mock provider returns the interaction response declared by the test.

Provider verification, on the other hand, requires real catalog fixtures so endpoints return authentic responses. The two test layers have different data setups:

| Test | Data | Source |
| --- | --- | --- |
| Order unit test | Fake `CatalogClient` | Test code |
| Pact consumer test | Mock provider response | Pact interaction |
| Pact provider verification | Product rows | Provider state |
| SCC provider test | Product rows | SCC base class/setup |
| Stub Runner consumer test | Stub mappings | Versioned SCC artifact |
| End-to-end test | Catalog + order data | Isolated test environment |

Do not share a mutable database between consumer and provider tests just to reduce setup. That creates coupling and makes results order-dependent.

## 27. Testing the order-service API

In addition to outbound contracts to catalog, `order-service` needs integration tests for its own inbound API:

- Valid `POST` order returns `201`;
- Missing items or invalid quantity returns `400`;
- Non-existent SKU returns `422`;
- Inactive product returns `422`;
- Catalog timeout/`5xx` returns an appropriate dependency error instead of pretending the SKU is missing;
- Mixed currencies are rejected or handled per explicit policy.

These tests verify `order-service`'s public behavior. If another consumer uses the order API, create a separate Pact with provider `order-service`; do not cram inbound interactions into the `order-service -> catalog-service` Pact.

## 28. Error Mapping and Timeouts

Catalog may return:

| Catalog outcome | Meaning | How `order-service` handles it |
| --- | --- | --- |
| `200 active=true` | Product can be ordered | Proceed with order calculation |
| `200 active=false` | Product not for sale | Reject order |
| `404 PRODUCT_NOT_FOUND` | SKU does not exist | Return business error `422` |
| `400` | Invalid SKU request per API | Investigate mapping/client input |
| `429` | Rate limited | Retry/backoff per policy |
| `5xx` | Provider encountered an error | Return dependency error or bounded retry |
| Timeout/network error | No response received | Do not conclude product does not exist |

Pact can describe the `404` response the consumer needs to handle. Timeouts are typically resilience behavior and should be verified with dedicated HTTP client/retry policy tests rather than assuming Pact response contracts cover network failures.

## 29. CI Pipeline for catalog-service

A provider pipeline:

~~~text
Checkout catalog-service
        |
        v
Compile + unit tests
        |
        v
Run SCC generated provider tests
        |
        v
Start Spring application for Pact verification
        |
        v
Fetch selected pacts from Pact Broker
        |
        v
Prepare provider states and verify interactions
        |
        v
Publish provider verification result
        |
        v
Package application + SCC stubs
        |
        v
can-i-deploy / deployment gate
~~~

Provider verification must know the provider version/branch being built. If the pipeline publishes verification under a different version from the artifact about to be deployed, the Broker may evaluate the wrong build.

## 30. CI Pipeline for order-service

Consumer pipeline:

~~~text
Checkout order-service
        |
        v
Compile + unit tests
        |
        v
Run Pact consumer tests with mock provider
        |
        v
Publish pact with commit version + branch
        |
        v
Run order API integration tests
        |
        v
can-i-deploy / deployment gate
~~~

Consumer tests must publish Pacts generated from the exact source revision. Do not publish stale Pacts left over in the target directory from an earlier build. Clean build outputs or ensure the plugin publishes only the current run's artifacts.

## 31. CI Secrets and Environments

Configurations to manage per environment:

~~~text
PACT_BROKER_URL
PACT_BROKER_TOKEN
CATALOG_BASE_URL
SPRING_PROFILES_ACTIVE
~~~

The Pact Broker token is stored in the CI secret store. Never commit tokens into `application.yml` in the repository or print them in test logs.

In Pact consumer tests, the base URL is the mock server URL created by Pact JVM. In provider verification, the target is the running Spring application. In Stub Runner tests, the base URL comes from `StubFinder`. These three addresses have different lifecycles; never reuse a single fixed `localhost` value across all tests.

## 32. Ordered Local Execution Workflow

A developer can follow these steps:

1. Build `catalog-service` and run unit/integration tests.
2. Run SCC contract tests and create the local stub artifact if using SCC.
3. Run `order-service` unit tests with a fake `CatalogClient`.
4. Run Pact consumer tests to generate Pact files.
5. Inspect Pact files to confirm consumer/provider, method/path/status/headers/body.
6. Run Pact provider verification on `catalog-service` with state fixtures.
7. Publish Pacts to the dev/test Pact Broker if testing the Broker workflow.
8. Run `order-service` stub integration tests against the pinned stub artifact.
9. Run `order-service` API integration tests.
10. Introduce a controlled breaking change to observe test failure.

These steps are procedural guidance, not results executed while writing this guide. Use the Maven wrapper and versions pinned by your team's repository when implementing the real project.

## 33. Breaking Change Experiment: Renaming unitPrice

Suppose `catalog-service` changes its response:

~~~json
{
  "sku": "SKU-123",
  "name": "Mechanical Keyboard",
  "price": 129000.00,
  "currency": "VND",
  "active": true
}
~~~

`order-service` still reads `unitPrice`. Possible consequences:

- Pact provider verification fails because the response lacks `unitPrice`;
- `order-service` deserializes `unitPrice` as `null` or errors depending on DTO/configuration;
- Business logic may throw an exception when computing totals.

Do not edit the Pact to rename `unitPrice` to `price` solely to make the build pass without an agreed consumer migration. The provider must preserve the contract or implement a compatibility window/versioning plan.

## 34. Non-Breaking Change Experiment: Adding description

`catalog-service` adds a `description` field to the response:

~~~json
{
  "sku": "SKU-123",
  "name": "Mechanical Keyboard",
  "description": "Compact mechanical keyboard",
  "unitPrice": 129000.00,
  "currency": "VND",
  "active": true
}
~~~

If `order-service` does not depend on `description`, the Pact interaction can still pass depending on matchers and strictness. This is the benefit of contracts focused on consumer needs.

However, if the consumer deserializer is configured strictly to reject unknown fields, runtime may still fail. Check your real application's Jackson configuration and generated DTO behavior rather than inferring solely from Pact matchers.

## 35. Versioning and Rollout

When changing an API:

1. Create a new consumer Pact when `order-service` genuinely needs new behavior.
2. Publish with a new consumer version/branch.
3. The provider verifies consumer versions that remain deployed or supported.
4. If the provider change is breaking, create a migration/versioning plan.
5. Deploy consumer and provider in a compatible order.
6. Record deployed versions in the Broker if the pipeline uses deployment records.
7. Run `can-i-deploy` before rollout.
8. Retire old contracts/versions only after old consumers are outside the support window.

Never use the `latest` branch alone as compatibility evidence. An older consumer version may still be running in production even though `main` has moved to the new API.

## 36. Test Matrix and Acceptance Criteria

| ID | Scenario | Expected evidence |
| --- | --- | --- |
| A1 | Consumer looks up active SKU | Pact interaction `GET`/200 generated |
| A2 | Consumer looks up missing SKU | Pact interaction `GET`/404 generated |
| A3 | Consumer looks up inactive SKU | Application rejects order creation |
| A4 | Provider state active product | Catalog returns proper `200` response |
| A5 | Provider state missing product | Catalog returns `404` error schema |
| A6 | Consumer publishes Pact | Broker records consumer version/branch |
| A7 | Provider verifies Pact | Broker records verification result for provider version |
| A8 | Breaking rename of `unitPrice` | Provider verification fails |
| A9 | Add unrelated optional field | Consumer keeps working if deserializer permits |
| A10 | Deployment gate | Blocks deployment without policy-compliant compatibility evidence |

The project meets its goals when:

- Both services run independently;
- `order-service` calls `catalog-service` through a real HTTP client;
- Pact consumer tests cover at least success and not-found interactions;
- Provider states create isolated, reproducible data;
- Provider verification runs against real `catalog-service`;
- Pacts are published with version and branch metadata;
- Verification results are published under the exact provider version;
- CI enforces a gate based on compatibility;
- SCC contracts can generate provider tests/stub artifacts if the team enables the SCC workflow;
- A breaking change can be reproduced and caught before deployment.

## 37. Common Failure Matrix

| Symptom | Cause | How to investigate |
| --- | --- | --- |
| Pact consumer test mismatches | Path, method, header, or body differs from interaction | Inspect mismatch report from mock server |
| Provider verification finds no Pact | Wrong Broker URL/token or selector | Check Broker config and selected Pacts |
| Provider state does not run | State name differs between Pact and method | Match state descriptions verbatim |
| Provider returns stale data | Fixture not reset or test uses shared DB | Create isolated state and clean up |
| Pact passes but order API errors | Wrong business logic or error mapping | Check service tests and API integration tests |
| `404` treated as timeout | Adapter catches exceptions too broadly | Classify HTTP statuses and network errors separately |
| Stub Runner cannot find artifact | Wrong group/artifact/version/classifier or repository | Verify artifact coordinates |
| Client calls wrong stub port | Hard-coded port | Obtain URL from `StubFinder` |
| `can-i-deploy` reports unverified | Missing verification result or version mismatch | Match consumer/provider versions |
| CI passes but old production consumer fails | Selector omits old deployed consumer | Select deployed versions properly |
| Pact and SCC conflict | Two contract sources out of sync | Define ownership and joint reviews |
| Flaky tests | Fixture/shared state or random data | Pin test data and isolate state |

## 38. Project Completion Checklist

- [ ] `catalog-service` and `order-service` are two independent applications.
- [ ] `GET` product API has clear success and not-found behavior.
- [ ] `order-service` calls `CatalogClient` over HTTP without accessing the catalog database.
- [ ] Base URL is configured per environment.
- [ ] Consumer Pact tests use the mock server and real client.
- [ ] Pact covers both active and missing products.
- [ ] Provider states are named consistently with the Pact.
- [ ] Provider verification runs against the real Spring application.
- [ ] Provider fixtures are reset and order-independent.
- [ ] Pact Broker stores Pacts by consumer version/branch.
- [ ] Provider verification results are published under provider version.
- [ ] Consumer selectors cover deployed and supported versions.
- [ ] `can-i-deploy` runs before deployment per policy.
- [ ] Tokens/credentials reside in the secret store.
- [ ] SCC contracts belong to provider ownership and have generated tests.
- [ ] Stub Runner uses explicit artifact versions and dynamic ports.
- [ ] Stub tests are not confused with provider verification.
- [ ] A breaking change is tested and detected.
- [ ] Non-breaking field additions are evaluated against the consumer deserializer.
- [ ] CI reports trace builds, contracts, and verifications.

## 39. Extending Beyond the First Project

Once the basic service pair is stable, you can expand step by step:

- Add a batch endpoint to look up multiple SKUs and reduce HTTP calls;
- Add an idempotency key for `POST /api/orders`;
- Add price quotes to lock pricing before order creation;
- Add `inventory-service` for stock reservation;
- Add an `OrderCreated` event via Kafka and messaging contracts;
- Use Testcontainers for database/Broker integration tests;
- Add security scopes for the catalog API;
- Add a second consumer such as `reporting-service` to practice multiple Pact consumers;
- Manage deployed versions and support windows in Pact Broker;
- Compare OpenAPI runtime validation with Pact consumer-driven contracts.

Each extension should have a clear contract goal. Do not add services just to increase count; add them when there is an independent boundary to protect.

## 40. Summary

**The `order-service` and `catalog-service` project demonstrates how contract testing protects a concrete service boundary using reproducible, verifiable interactions.** `order-service` defines its needs through Pact consumer tests; `catalog-service` proves its behavior via provider verification; Pact Broker stores version and verification evidence; and Spring Cloud Contract can supplement with provider-owned contracts and stub artifacts.

~~~text
order-service
  |
  | consumer Pact interaction
  v
Pact mock server
  |
  v
Publish pact + consumer version
  |
  v
Pact Broker
  |
  v
catalog-service provider verification
  |
  v
Publish verification + provider version
  |
  v
can-i-deploy
  |
  v
Safe deployment decision
~~~

Three principles to remember:

1. **Consumers test real needs.** Pacts should lock down only the response fields and behavior `order-service` actually uses.
2. **Provider verification runs the real application.** The mock server helps the consumer generate Pacts; it does not prove the `catalog-service` implementation is correct.
3. **Versions and data must be reproducible.** Isolated provider states, immutable Pact versions, selectors reflecting supported consumers, and deployment gates using exact build versions.

Upon completing the project, you have a foundation for scaling to multiple consumers/providers, HTTP and messaging contracts, schema evolution, and CI/CD compatibility checks while preserving clear ownership across services.
