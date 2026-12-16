# `@SpringBootTest` and the Scope of Application Configuration Loaded

An integration test may only need to verify that `POST /api/orders` writes the right data to PostgreSQL, yet placing `@SpringBootTest` on the test class can simultaneously initialize the payment HTTP client, Kafka consumer, scheduler, cache, and dozens of unrelated beans. The test fails when Kafka is not running, even though all that needs to be verified is database mapping and transactions. Conversely, replacing all collaborators with mocks for fast startup may let the test pass without verifying real interactions.

**The core issue is not whether “`@SpringBootTest` loads everything or a subset” in absolute terms.** This annotation initializes a Spring Boot `ApplicationContext` from the **selected configuration source**; the beans actually loaded depend on component scan, imports, auto-configuration, conditional properties, profiles, and test overrides.

In the **Spring Boot and Test Slices** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, this lesson guides selecting configuration scope to integration-test interactions across APIs, services, databases, messaging, and external dependencies. The examples use JUnit Jupiter, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation strategies for a stable test suite in CI.

**After this lesson, learners should be able to:**

- Explain how `@SpringBootTest` discovers and loads application configuration.
- Distinguish root configuration, component scan, and auto-configuration from annotation attributes.
- Choose `webEnvironment`, a test slice, or a dedicated context according to the boundary under test.
- Provide PostgreSQL/broker details from Testcontainers without hardcoding endpoints.
- Recognize when context caching, test transactions, or mocks undermine the meaning of an integration test.
- Organize data and pipelines so that tests are independent and reproducible.

## 1. Define the test boundary before choosing an annotation

Suppose we have an order-processing application:

```mermaid
flowchart LR
    CLIENT["HTTP client"] --> CTRL["OrderController"]
    CTRL --> SERVICE["OrderService"]
    SERVICE --> REPO["OrderRepository"]
    REPO --> DB[("PostgreSQL")]
    SERVICE --> PAY["PaymentGateway adapter"]
    PAY --> EXT["External payment HTTP"]
    SERVICE --> OUT["OutboxWriter"]
    OUT --> DB
    OUT --> PUB["Outbox publisher"]
    PUB --> BROKER[("Kafka / RabbitMQ")]
    BROKER --> CONSUMER["Inventory consumer"]
```

Not every test needs to start every component in the diagram.

| Test objective | Boundaries that must be real | Components that can be replaced or omitted |
|---|---|---|
| Verify JSON, routing, validation | Spring MVC infrastructure and controller | Service, repository, broker if out of scope |
| Verify calculations in `OrderService` | Service and genuinely involved collaborators | HTTP network, database if logic is completely pure |
| Verify API → service → PostgreSQL | MVC, service, repository, database engine, transaction/migration | Payment adapter via stub when not testing payment |
| Verify HTTP client → payment contract | Real HTTP client, serialization/status mapping, HTTP stub over socket | Database and broker if unrelated |
| Verify outbox → broker → consumer | Transaction/outbox, serializer, broker, consumer, target database | HTTP controller if unrelated |
| Verify ingress, TLS, service discovery | Deployed services and corresponding network/configuration | Some data edge cases can be verified at a lower layer |

**Principle:** a test is valuable when it keeps real dependencies at the *boundary where defects need to be caught*, while not accidentally depending on systems outside that boundary.

Adding `@SpringBootTest` does not automatically turn a test into an end-to-end test. You need to look at the beans, execution path, and assertions. For example, when the repository is a mock, a test using the full Spring context still does not verify SQL, migrations, or PostgreSQL transactions.

## 2. Where does `@SpringBootTest` initialize the context from?

`@SpringBootTest` is an annotation for Spring Boot-based integration tests that integrates with Spring TestContext. It initializes the context using Spring Boot's mechanism, then allows JUnit to inject beans and execute tests.

In a typical application:

```java
package com.example.checkout;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.SpringApplication;

@SpringBootApplication
public class CheckoutApplication {

    public static void main(String[] args) {
        SpringApplication.run(CheckoutApplication.class, args);
    }
}
```

`@SpringBootApplication` essentially combines these features:

1. `@SpringBootConfiguration`: marks the Spring Boot configuration root.
2. `@EnableAutoConfiguration`: enables auto-configuration based on dependencies, properties, and conditions.
3. `@ComponentScan`: discovers components in the appropriate package according to scan rules.

Those features largely determine the bean graph that gets created. A test such as:

```java
@SpringBootTest
class CheckoutContextIT {

    @Autowired
    OrderService orderService;
}
```

usually uses the Boot configuration found via the test class's package hierarchy when the author does not explicitly specify `classes`. Boot locates an appropriate `@SpringBootConfiguration` configuration class by walking up the package tree in typical setups.

### 2.1. Which package a test is placed in can change discovery

A common layout:

```text
src/main/java/
  com/example/checkout/CheckoutApplication.java
  com/example/checkout/orders/OrderService.java
  com/example/checkout/payments/PaymentGateway.java

src/test/java/
  com/example/checkout/orders/OrderPersistenceIT.java
```

With this structure, a test in a subpackage can usually find the root application in the parent package. However, if the test is placed in an unrelated package, Boot may fail to find the configuration and report an error such as “Unable to find a @SpringBootConfiguration”.

Do not fix discovery errors by arbitrarily component-scanning the entire classpath. Specify the appropriate root class explicitly or organize test packages consistently.

### 2.2. Specifying `classes` selects the *configuration source*, not necessarily a narrowed bean graph

```java
@SpringBootTest(classes = CheckoutApplication.class)
class OrderPersistenceIT {
    // Uses the explicitly specified CheckoutApplication root.
}
```

The snippet above clarifies the configuration source, **but it can still load all beans component-scanned by `CheckoutApplication` and all auto-configurations whose conditions match**. You cannot infer that the test contains only `OrderService` and `OrderRepository`.

To genuinely narrow the context, you need to pick a narrower configuration source, use appropriate test slices, adjust configuration conditions, or import selected beans.

### 2.3. Configuration nested inside the test class also affects discovery

Spring Boot and Spring TestContext have conventions for configuration nested inside a test class. A nested class annotated with `@Configuration` can be used as the test configuration source; conversely, `@TestConfiguration` is intended for test-supporting beans and has discovery/combination behavior suited for testing.

If you define a nested configuration just to add a fake bean, use `@TestConfiguration` and import it explicitly when needed, instead of accidentally replacing the root application configuration with a nested `@Configuration`. This avoids situations where a test appears to load the application but actually loads only a few self-defined beans.

## 3. Which components are loaded into the context?

A simplified view:

```mermaid
flowchart TD
    A["@SpringBootTest"] --> B["Select root config: classes / discovery"]
    B --> C["Component scan / explicit @Import"]
    B --> D["@EnableAutoConfiguration"]
    E["Profiles + properties"] --> C
    E --> D
    C --> F["Bean definitions and conditions"]
    D --> F
    G["Test customizers / bean overrides"] --> F
    F --> H["ApplicationContext used in test"]
    H --> I["Controller, service, repository, client, listener..."]
```

Key configuration sources:

| Source | Impact | Question to answer |
|---|---|---|
| Root `@SpringBootConfiguration` | Starting point for building the context | Is the test using the right application root? |
| `@ComponentScan` | Registers stereotype components | Does it load unnecessary consumers/schedulers? |
| `@Import` / `@Bean` | Loads specific beans/configs | Is any real bean being replaced by a fake? |
| Auto-configuration | Creates infrastructure based on classpath and conditions | Does it auto-create a datasource, Kafka listener, or security filter? |
| `@Profile` / `@ConditionalOnProperty` | Enables/disables beans per environment | Does the test profile remove a path that needs to be verified? |
| `@TestConfiguration` | Adds test-specific configuration | Is it imported properly without replacing the wrong bean? |
| Test-time bean overrides | Replaces collaborators in the context | Is it mistakenly mocking a repository/producer that is the test target? |
| Resource/property sources | Defines endpoints, schemas, retries, feature flags | Are values coming from the test or an external environment? |

**Do not judge scope solely by bean count.** A context with 200 beans that makes no external network calls can be more stable than a 30-bean context that starts a Kafka consumer depending on staging; what matters is that dependencies and side effects are controlled.

## 4. Main attributes of `@SpringBootTest`

Several attributes directly affect how the context is created:

| Attribute | Role | Notes |
|---|---|---|
| `classes` | Specifies the configuration used to build the context | Does not narrow scanning if a broad root is chosen |
| `webEnvironment` | Chooses the web context/server model | `MOCK` differs from `RANDOM_PORT` in network and transaction behavior |
| `properties` / `value` | Sets properties directly on the test | May prevent different classes from sharing a cached context |
| `args` | Provides command-line arguments for the application in tests | Differs from annotations that only set environment properties |
| `useMainMethod` | Controls how the `main` method is used during startup, on supported Boot versions | Only needed when `main` behavior is part of the configuration under test |

Example:

```java
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK,
    properties = {
        "checkout.payment.mode=stub",
        "checkout.retry.max-attempts=2"
    }
)
@ActiveProfiles("it")
class CheckoutIntegrationIT {
    // ...
}
```

`checkout.payment.mode` is a **hypothetical application property**, not a standard Spring Boot property. It only takes effect if production/test configuration code uses this property to select an adapter.

### 4.1. `webEnvironment = MOCK`

This is the default value used in typical web scenarios for `@SpringBootTest`. With the servlet web stack, it creates a mock web environment and does not open a real HTTP server port like `RANDOM_PORT`.

Combined with `@AutoConfigureMockMvc`, the test sends requests via `MockMvc` to the in-process Spring MVC infrastructure:

```java
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrderApiMockMvcIT {

    @Autowired
    MockMvc mockMvc;
}
```

`MockMvc` verifies request mapping, JSON conversion, filters/handlers, validation, and the service path loaded in the context. It does **not** verify TCP ports, reverse proxies, TLS, or every behavior specific to a real HTTP server. If using the reactive stack, use the corresponding test tools and account for differences between servlet and reactive stacks.

### 4.2. `webEnvironment = RANDOM_PORT`

In this mode, Spring Boot starts an embedded server on an available port; the test can send HTTP requests over the loopback network.

```java
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderApiHttpIT {

    @LocalServerPort
    int port;

    // Can use an appropriate HTTP client / TestRestTemplate / WebTestClient
    // to send requests to the server at the assigned port.
}
```

The `@LocalServerPort` import depends on the corresponding Spring Boot version. Projects using different annotations/HTTP clients should choose according to their version and web stack.

**Important difference:** requests run in a separate server thread/transaction; `@Transactional` on a test method usually cannot roll back transactions already committed by the server. Therefore, fixtures and cleanup must be designed as for a genuinely running application.

### 4.3. `webEnvironment = DEFINED_PORT` and `NONE`

- **`DEFINED_PORT`** opens the server on the configured port. It can be suitable when a test must use a fixed port, but it easily collides across multiple CI workers; prefer `RANDOM_PORT` if a fixed port is not required.
- **`NONE`** initializes an application context without a web environment. Suitable when testing services, repositories, batch jobs, or application logic that does not need an HTTP stack.

| Objective | Mode to consider | What not to infer |
|---|---|---|
| Controller/service via `MockMvc` | `MOCK` + `@AutoConfigureMockMvc` | That HTTP sockets/TLS were tested |
| Real HTTP client calling embedded server | `RANDOM_PORT` | Automatic DB rollback after the test |
| Service requiring a predetermined port | `DEFINED_PORT` | No risk of port collision |
| Service/repository without web | `NONE` | No other auto-configuration is created |

## 5. Differences between `@SpringBootTest` and test slices

A test slice initializes only a functional portion of the application to reduce cost and clarify scope. A slice is not a form of `@SpringBootTest` that “automatically shrinks” via an attribute; it uses a set of annotations/auto-configurations tailored to a specific purpose.

| Annotation | Typical scope | When suitable |
|---|---|---|
| `@WebMvcTest` | MVC controllers, converters, validation, filters, and related infrastructure | HTTP/controller contract in the servlet stack |
| `@DataJpaTest` | JPA entities, repositories, and related persistence components | Mapping, queries, and constraints at the JPA layer |
| `@JdbcTest` | JDBC/`JdbcTemplate` infrastructure and slice test transactions | SQL/JDBC mapping |
| `@JsonTest` | JSON serialization/deserialization | Verifying DTO format, Jackson modules/config |
| `@RestClientTest` | Client-side REST components with appropriate HTTP stub support | Contract with an HTTP dependency |
| `@SpringBootTest` | Boot context according to the chosen root/configuration | Interactions across multiple real application layers |

A slice usually **does not initialize all services/repositories**. For example:

```java
@WebMvcTest(OrderController.class)
class OrderControllerWebSliceTest {

    // Controller and web infrastructure are loaded.
    // OrderService must be provided via a valid mechanism
    // such as a mock bean or intentional configuration import.
}
```

When `OrderService` is mocked, this test is suitable for checking JSON/HTTP, but it does not prove PostgreSQL constraints or transactions.

### 5.1. `@DataJpaTest` and the embedded database trap

`@DataJpaTest` is useful when testing a real repository, but depending on the classpath and Boot configuration, it may replace the datasource with an embedded database. If the goal is **PostgreSQL-specific SQL**, prevent unintended datasource replacement:

```java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryPostgresIT {
    // Requires real PostgreSQL configuration (e.g., Testcontainers)
    // and appropriate migrations/schema.
}
```

`replace = NONE` does not start PostgreSQL by itself; it only instructs the test mechanism not to replace the datasource automatically. A JDBC driver, configured endpoint, and migrations are still required.

Persistence slice tests are also typically managed by default test transaction rollback; if you want to verify **post-commit** behavior, design specifically for it rather than inferring from assertions executed inside an uncommitted transaction.

### 5.2. Do not replace integration tests with loading multiple slices

You might have a web slice test checking HTTP 201 and a JPA slice test checking `save`, yet those two tests may still miss a bug when the **real service connects both boundaries**—for instance, mapping a field incorrectly before saving to the DB. In that case, add a few `@SpringBootTest` tests with the real service and repository to protect the cross-layer path.

Conversely, there is no need to start the full context just to check every malformed JSON variant; test slices give faster feedback and clearer fault localization.

## 6. Practical example: API → service → PostgreSQL with `@SpringBootTest`

Suppose the application has:

- `CheckoutApplication` as the root Boot configuration.
- `POST /api/orders` accepting `customerId`, `sku`, `quantity` and returning `201 Created` with a UUID `id`.
- `OrderController` calling the real `OrderService`.
- `OrderService` writing `OrderEntity` through `OrderRepository`.
- Migrations creating the schema and constraints in PostgreSQL.
- A payment adapter configurable in a controlled way so it does not call a real provider.

This is an **illustrative integration test skeleton**; the domain classes and endpoints above must exist in the project. If the application requires authentication/security, the test must use the corresponding security policy rather than disabling it just to get HTTP 201.

A typical dependency configuration, with versions managed by the project's appropriate Spring Boot BOM/dependency management:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")

    // Illustrative artifact names for Testcontainers Java 1.x;
    // verify artifact/package names if the project uses another major version.
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // PostgreSQL JDBC driver must be present on the test/application runtime classpath.
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Example test class:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
@ActiveProfiles("it")
@TestPropertySource(properties = {
    "checkout.payment.mode=stub"
})
class OrderApiPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orderRepository;

    @Test
    void createsAndPersistsOrder() throws Exception {
        String customerId = "it-" + UUID.randomUUID();
        String request = """
            {
              "customerId": "%s",
              "sku": "book-01",
              "quantity": 2
            }
            """.formatted(customerId);

        var result = mvc.perform(post("/api/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(request))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andReturn();

        String id = JsonPath.read(
            result.getResponse().getContentAsString(), "$.id");

        var persisted = orderRepository.findById(
            UUID.fromString(id)
        );

        assertThat(persisted).isPresent();
        assertThat(persisted.orElseThrow().getCustomerId())
                .isEqualTo(customerId);
    }
}
```

### 6.1. Which path was verified?

```text
MockMvc request
    -> Spring MVC request mapping + conversion
    -> Real OrderController
    -> Real OrderService
    -> Real OrderRepository
    -> Real PostgreSQL in Testcontainers
    -> Read data back from repository
```

Important assumptions:

- `checkout.payment.mode=stub` is a **hypothetical application-specific property**; it only works when the code has matching bean configuration. You cannot use an arbitrary property to automatically replace a payment gateway.
- `@SpringBootTest(classes = CheckoutApplication.class)` may create many other beans; you must check for unintentionally started schedulers/consumers.
- `@AutoConfigureMockMvc` does not open a real server port; to verify HTTP networking, use `RANDOM_PORT`.
- `@DynamicPropertySource` supplies the actual URL/credentials of the PostgreSQL container, avoiding accidental connection to a personal database.
- For tests verifying a commit, **do not put `@Transactional` on the test merely to roll back data** if doing so undermines the objective. Use appropriate fixtures/cleanup mechanisms.

### 6.2. What has not been proven

The test above does not automatically prove:

- That the external payment gateway returns the expected data over HTTP.
- That the Kafka broker or inventory consumer processes events.
- That TLS, reverse proxy, ingress, and service discovery are correct when deployed.
- Race conditions or consistency under concurrent requests.

Each risk category requires targeted integration/contract/deployment tests at its respective boundary. Name the test and write Given–When–Then descriptions to match the **actual behavior executed**, not merely the annotation.

## 7. To truly narrow the context: choose a dedicated test root or intentional imports

If an application has hundreds of beans and the `CheckoutApplication` root scans the entire module, passing that same root to `classes` **does not create a narrow context**. When you need a small Boot context that still uses auto-configuration, you can declare a dedicated root for tests.

Illustrative structure:

```java
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.Import;

@SpringBootConfiguration
@EnableAutoConfiguration
@Import({
    OrderService.class,
    JdbcOrderRepository.class,
    OrderTransactionConfiguration.class
})
class OrderPersistenceTestApplication {
    // Does not declare application-wide @ComponentScan.
    // Only imports the beans/configs needed for the boundary under test.
}
```

Then:

```java
@SpringBootTest(
    classes = OrderPersistenceTestApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class SelectedOrderServiceIT {
    // ...
}
```

The classes `OrderService`, `JdbcOrderRepository`, and `OrderTransactionConfiguration` are **hypothetical names**. If they require other beans, those must be imported/configured completely. In addition, `@EnableAutoConfiguration` can still create many infrastructure beans depending on classpath, properties, and conditions; a dedicated test root reduces component scanning but does not mean only those three beans exist. Do not blindly exclude auto-configurations and accidentally drop the transaction manager or message serialization you need to verify.

### 7.1. When should you avoid creating a separate test root?

A narrow root reduces dependencies, yet it can **drift** from production configuration if you manually assemble the entire repository, transaction manager, and mappings. When the goal is to verify the real application's auto-configuration, use the real root or a Spring Boot-supported test slice.

Practical rule of thumb:

- **Narrow component wiring:** explicit configuration/imports.
- **Narrow MVC/JPA/JSON functionality:** prefer the appropriate test slice.
- **Multi-layer flows and real Boot wiring:** `@SpringBootTest` from the application root.
- **Deployment/network configuration:** test in an environment with deployed services.

## 8. `@TestConfiguration`, bean overrides, and the limits of mocks

An application may require a payment gateway to instantiate `OrderService`, while the test only aims to verify PostgreSQL. You can replace the adapter at an **out-of-scope boundary** with an implementation that has deterministic behavior.

Example test configuration:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class PaymentStubConfiguration {

    @Bean
    @Primary
    PaymentGateway paymentGateway() {
        return request ->
            PaymentResult.approved("stub-payment-id");
    }
}
```

Import into the test class:

```java
@Import(PaymentStubConfiguration.class)
@SpringBootTest(classes = CheckoutApplication.class)
class OrderPersistenceWithStubIT {
    // ...
}
```

`PaymentGateway` and `PaymentResult` are example application interfaces/types. `@Primary` only sets injection precedence when multiple beans share the same type; if the app uses qualifiers, bean name conflicts, or other conditions, handle those via the appropriate mechanism. Do not copy a configuration and assume it will certainly replace every payment implementation.

### 8.1. `@MockBean` and `@MockitoBean` depend on the version

Some Spring Boot versions use `@MockBean` to replace beans in the context. Newer Spring Framework/Boot releases provide `@MockitoBean`; supported APIs and deprecation paths differ by version. Choose the annotation matching the **actual project version**, and do not mix examples from two major/framework versions without checking.

More important than the annotation name is **where the mock is placed**:

| Where to mock? | For API → PostgreSQL goal | Reason |
|---|---|---|
| `OrderRepository` | Inappropriate | Loses the SQL and transaction boundary under test |
| `OrderService` | Inappropriate | Loses the business flow under test |
| Out-of-scope `PaymentGateway` | May be appropriate | Avoids real provider dependency when not testing the HTTP contract |
| Message publisher | Only when messaging is out of scope | Cannot be used to claim the broker was verified |
| Clock/ID generator | May be appropriate when stable data is needed | Does not erase other behaviors that need to be measured |

Mocks/overrides change bean definitions and can affect the **context cache key**. Scattering different mock configurations across classes also prevents contexts from being shared, making the suite slower.

### 8.2. An HTTP stub differs from mocking an HTTP client method

If you are testing status-code error handling, malformed JSON responses, or payment API retries, keep the **real HTTP client** and use an HTTP stub such as WireMock/MockWebServer to return responses over the HTTP protocol. Directly mocking `PaymentClient.charge()` to return a valid object bypasses serialization, URL, headers, and timeouts—fine for a unit test, but insufficient for an integration test at the HTTP boundary.

## 9. Profiles, properties, and bean loading conditions

A `@SpringBootTest` can yield a completely different bean graph if profiles or properties change.

```java
@ActiveProfiles("it")
@SpringBootTest(
    classes = CheckoutApplication.class,
    properties = {
        "checkout.outbox.enabled=true",
        "checkout.payment.mode=stub"
    }
)
class CheckoutProfileIT {
    // ...
}
```

Verify:

- Which beans carry `@Profile("it")` or conditional properties.
- Whether any scheduler/consumer runs automatically when the context starts.
- Whether the transaction manager and datasource are initialized for the right database.
- Whether feature flags disable a code branch the test intends to verify.
- Whether tests with different properties accidentally create separate cached contexts.

### 9.1. Properties can come from many places

| Source | Example | When to use |
|---|---|---|
| `application.yml` | Application defaults | General non-sensitive configuration |
| `application-it.yml` | Retry policy, log level, test feature flags | Version-controlled test configuration |
| `@ActiveProfiles` | `it` | Selecting the context's configuration/profile set |
| `@SpringBootTest(properties = …)` | Inline properties per test class | Scenario-specific branches |
| `@TestPropertySource` | Properties or dedicated source file for Spring tests | Intentional overrides, requires understanding precedence |
| `@DynamicPropertySource` | JDBC URL/port provisioned at runtime | Testcontainers, dynamic HTTP stub ports |
| Environment/CI secret | Sandbox token/credentials | Sensitive data or per-job execution |

Never put production tokens or connection strings with real passwords into test sources. When a provider sandbox is needed, obtain secrets from an authorized CI mechanism; do not print token contents into test reports.

### 9.2. `@DynamicPropertySource` for Testcontainers

```java
@DynamicPropertySource
static void properties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Dynamically supplied properties are read by Spring when building the context; this mechanism has its own precedence in Spring TestContext and is typically higher than ordinary test property sources. Do not expect a static JDBC URL in a profile file to override a dynamic source if both are used without understanding their order.

Some Spring Boot versions support `@ServiceConnection` combined with the Spring Boot Testcontainers dependency to supply connection details for recognized containers:

```java
// Illustration for Spring Boot versions supporting ServiceConnection:
// @Container
// @ServiceConnection
// static PostgreSQLContainer<?> postgres =
//         new PostgreSQLContainer<>("postgres:16-alpine");
```

Choose `@DynamicPropertySource` or service connection according to the application's version and configuration, and avoid having two sources control the same datasource unintentionally. `@ServiceConnection` does not automatically supply every custom application property.

## 10. Component scan, auto-configuration, and startup side effects

Not every failure caused by `@SpringBootTest` happens inside a test method. Some beans act **as soon as the context initializes**:

- `@PostConstruct` or initialization callbacks make network connections.
- Schedulers are enabled and execute periodic jobs.
- Kafka/Rabbit listeners start consuming messages.
- `ApplicationRunner`/`CommandLineRunner` seeds data.
- Database migrations run before tests begin.
- Cache warmers or HTTP clients check dependencies.
- Health checks or service discovery registrations make network calls.

Consequently, even if a test method only calls a repository, a broad root context can still produce out-of-scope side effects.

### 10.1. How to keep them under control?

1. Prefer a **test slice or narrow context** if the flow under test does not use external components.
2. If the full root is required, use clearly defined properties/bean conditions to disable only components genuinely outside the target.
3. Keep real components when they belong to the boundary under verification; for instance, a consumer test should not disable the Kafka listener.
4. Use test adapters at the external service boundary; do not mock the repository/transaction manager when testing the database.
5. Log key beans/configs or write assertions confirming the right implementation was loaded to avoid “false green” tests.

**Do not** add a property like “disable-all-integrations=true” and still call the test a full integration test. A test's name must reflect the real scope created.

## 11. Context cache: performance and container lifecycle risks

Spring TestContext caches `ApplicationContext` instances that have compatible configurations. Caching prevents multiple test classes from repeatedly restarting the application context.

Factors that can affect the cache key include:

- Root configuration classes/locations.
- Active profiles.
- Inline test properties and corresponding property sources.
- Context initializers/customizers.
- Bean overrides/mocks in tests.
- Context hierarchy and other configurations the framework treats as context-defining.

When two tests both use `@SpringBootTest` but differ in profiles or mock definitions, they may not share a context. Conversely, a test expecting different infrastructure may still receive a **cached context** if the framework considers the configurations compatible.

### 11.1. Failure between `static @Container` and a cached Spring context

Consider two test classes using compatible configurations:

```mermaid
sequenceDiagram
    participant A as Test Class A
    participant PG as PostgreSQL Container
    participant CACHE as Spring Context Cache
    participant B as Test Class B
    A->>PG: Start container at mapped port 32xxx
    A->>CACHE: Create context/DataSource using port 32xxx
    A->>PG: Test class finishes; container stops
    B->>CACHE: Receive cached context
    B->>CACHE: DataSource still points to port 32xxx
    B-->>B: Connection refused or timeout
```

With the JUnit Jupiter Testcontainers extension, a `static @Container` typically has a **per-test-class** lifecycle. Meanwhile, the Spring context can live in the cache across multiple classes. This can cause failures when running the entire suite that do not appear when running a class in isolation.

The solution is to choose a consistent lifecycle model:

- Class-scoped containers where the context is not reused after the container stops.
- Suite/group-scoped containers whose lifecycle is explicitly managed by code to match the context cache.
- Refreshing the context when connection detail values change and a cached context is no longer valid.
- Using `@DirtiesContext` only when truly necessary, because it increases startup time and does not clean data outside the context.

If multiple tests share a container, reset fixtures and isolate keys/transactions appropriately. **A longer-lived container does not mean cleaner data.**

### 11.2. `@DirtiesContext` does not clean the database

`@DirtiesContext` tells Spring TestContext to discard or close the context at the specified time. It does not automatically delete:

- Orders committed in PostgreSQL.
- Messages in Kafka/RabbitMQ.
- Redis keys or object storage.
- HTTP requests already sent to a provider.
- Independent transactions executed by consumers/schedulers.

Cleanup and isolation must be managed separately, even when a fresh context is created for each class.

## 12. Transactions: `@Transactional` on a test is not a promise of full rollback

Spring TestContext can open a **test-managed transaction** and roll it back after the test method if the test is configured with `@Transactional` under appropriate conditions.

This can work well for repository/JPA slice tests, but distinctions must be made:

| Scenario | Can it be rolled back by the test transaction? | What to check |
|---|---|---|
| Test calls repository on the same thread/transaction | Usually yes | Flush/constraints and post-test state |
| `MockMvc` calls synchronous application logic on the same thread | May join the test transaction depending on config | Does the test prove a real commit? |
| `RANDOM_PORT`, server thread handles the request | Not automatically | Committed data needs separate cleanup |
| Service uses `REQUIRES_NEW` | May commit separately | Transaction boundary and final data |
| Kafka consumer/`@Async` processes a message | Not automatically | Worker side effects and transactions |
| Outbound HTTP request to payment stub/provider | No | Provider/stub state and retries |
| Outbox listener triggers after commit | Test rollback may prevent the callback from running | Verify post-commit behavior separately |

If a test needs to prove **`@TransactionalEventListener(AFTER_COMMIT)` or transactional outbox**, do not run the test inside a transaction that always rolls back and then conclude that no event emitted is correct. Trigger a real commit and observe events/state in the appropriate transaction/consumer.

### 12.1. Isolating data does not rely solely on rollback

A good fixture has:

- A dedicated UUID/correlation ID per test invocation.
- Dedicated databases/schemas or resources when needed.
- Queries and cleanup **by ownership** rather than `TRUNCATE` on shared resources.
- Bounded-timeout waiting for async processing before cleanup.
- Idempotency keys reused **within the same retry scenario**, yet distinct across independent logical requests.
- Cleanup mechanisms for aborted jobs or orphaned test containers.

Example:

```text
Given:
  customerId = it-<UUID>
  requestId = dedicated <UUID>
  database migrated on PostgreSQL Testcontainers

When:
  POST /api/orders, quantity=2

Then:
  HTTP 201
  order committed with the test's customerId/requestId
  if asserting outbox: exactly one outbox event for requestId

Cleanup:
  delete rows and side effects owned by the test's requestId
  or destroy the dedicated database/container per lifecycle
```

When multiple CI workers run in parallel against a shared database/broker, `SELECT COUNT(*) FROM orders` is easily polluted by other workers' data. Query by ID/tenant/test scope or use completely isolated resources if aggregate counts must be measured.

## 13. `@SpringBootTest` combined with messaging and HTTP dependencies

A broad Boot context may initialize real listeners and clients. Before deciding to replace them with fakes, distinguish which boundary needs verification.

### 13.1. Producer/consumer with a real broker

When the goal is to verify publish/consume:

1. Start a compatible broker via Testcontainers or a controlled test environment.
2. Provide dynamic bootstrap servers/AMQP endpoints from the container to the Spring context.
3. Enable the relevant real producer, serializer, listener, and consumer.
4. Emit a message with a dedicated `eventId` and `correlationId`.
5. Wait for the final state in the database or consumer observable.
6. Verify duplicates, retries, and dead-letter flows if required by the contract.

Conceptual asynchronous assertion example:

```java
// After publishing OrderCreated with a unique orderId:
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(
            reservationRepository.existsByOrderId(orderId)
        ).isTrue()
    );
```

This snippet requires Awaitility and the system's beans/fixtures; 15 seconds is illustrative and must be tuned for CI. **Do not use fixed `Thread.sleep`** to “hope for luck” when consumers process asynchronously.

### 13.2. HTTP dependencies via stubs

For the payment HTTP client, keep the real client if you want to check:

- URL, method, headers, and body serialization.
- Response status mapping.
- Timeouts, retries, and idempotency.
- Missing JSON fields, wrong types, or default values.
- Not marking `PAID` when the provider returns an error response.

You can use WireMock/MockWebServer on a dynamic port, supplying the base URL via test properties or dynamic properties. A method-level mock returning `PaymentResult.approved()` may be fine for a unit test, but it does not test the HTTP protocol.

### 13.3. Do not go “full stack” for every scenario

When testing `@SpringBootTest` API → PostgreSQL, you can leave messaging out of scope if that business path does not need event verification. When testing the broker, there is no need to start the web server. Splitting tests this way is usually less flaky, reports failures more clearly, and reduces CI execution time.

## 14. Diagnosing when the context differs from expectations

| Symptom | Possible cause | How to check |
|---|---|---|
| `@SpringBootConfiguration` not found | Test is outside an appropriate package hierarchy or root is unspecified | Check package and `classes` |
| Root loaded but key bean missing | Bean excluded by profile/condition or scan/import is wrong | Check profiles, conditions, configuration, and bean graph |
| `NoUniqueBeanDefinitionException` | Multiple beans of the same type | Check qualifiers, bean names, `@Primary`/overrides |
| `@WebMvcTest` missing repository | Slice only loads web components | Switch to an integration context when DB is needed |
| `@DataJpaTest` runs H2 instead of PostgreSQL | Datasource was auto-replaced | Check `@AutoConfigureTestDatabase(replace = NONE)` and datasource |
| Test passes but external payment provider fails | Test uses a fake/method mock | Add HTTP contract/sandbox tests |
| Test fails when Kafka is down even though only testing JPA | Root starts unrelated listeners/beans | Narrow test slice/context or explicit conditions |
| `Connection refused` to PostgreSQL in CI | Hardcoded URL, container not ready, or container stopped | Check dynamic JDBC URL, readiness/lifetime |
| Single class passes, full suite fails | Context cache uses a stopped container's endpoint or duplicate fixtures | Check cache and resource lifecycles |
| Transactional test does not emit `AFTER_COMMIT` events | Test rolls back instead of committing | Test transaction boundaries with an appropriate test |
| `RANDOM_PORT` test leaves data behind | Server commits outside the test transaction | Use cleanup or a dedicated DB |
| CI is too slow across many classes | Context variants from differing profiles/mocks/props | Standardize configurations where safe, measure startup |
| `@DirtiesContext` used but data remains | Annotation does not clear DB/broker | Clean up state separately by ownership |

**Ordered debugging procedure:**

1. Confirm which root and web environment `@SpringBootTest` is using.
2. Inspect the root cause exception of `Failed to load ApplicationContext`, not just the wrapper line.
3. Check whether profiles/properties and conditions enable the right beans.
4. Check which beans are replaced by mocks/fakes; compare against the boundary under test.
5. If a database/broker is involved, verify container runtime, readiness, host/mapped port, and schema.
6. Check context cache/lifecycle when failures only happen when running multiple classes.
7. Check transactions, fixtures, and side effects when data assertions fail.
8. Do not increase timeouts or add mocks before identifying the root cause.

## 15. Strategy for running `@SpringBootTest` in CI

A good pipeline does not need to force every test onto one context. Instead, tier tests by value and cost:

| Tier | Test type | Scope/infrastructure | Suggested cadence |
|---|---|---|---|
| Fast unit/bean | Unit or Spring context with few selected beans | No external infrastructure | Every commit |
| Web/JSON contract | `@WebMvcTest`, `@JsonTest` | Web/serialization slice | Every PR |
| Persistence integration | `@DataJpaTest` + PostgreSQL | Real engine/constraints/migrations | Every PR |
| API → DB integration | `@SpringBootTest` + MockMvc + PostgreSQL | Controller/service/repository/DB | Every PR on critical paths |
| Messaging integration | Context selecting producer/consumer + broker | Real broker, async side effects | Relevant PRs or integration pipeline |
| Deployment smoke | Deployed services | Network/TLS/service discovery | Post-deploy |

Operational principles:

- Measure context and suite startup times, especially p50/p95 rather than guessing.
- Keep context configurations identical **when test boundaries and conditions are genuinely identical** to leverage caching.
- Do not start a broker for every validation test if the broker is not part of the target.
- Pin compatible image/container versions and run real migrations on the test DB.
- Use independent fixtures and wait for async processing via final conditions.
- Do not enable container reuse in CI just to save time without a clear reset/ownership strategy.
- Collect logs, test reports, and container diagnostics before cleanup.
- Run Docker-dependent groups on runners with appropriate permissions/container runtime; missing infrastructure must fail loudly rather than silently skipping tests.

## 16. Exercise: three context scopes for one business flow

**Scenario:** A Checkout API must create an order, save to PostgreSQL, call a payment adapter, and emit `OrderCreated` after commit. Currently all tests use `@SpringBootTest` from the application root; CI starts Kafka and the payment mock even for JSON validation tests.

### Design requirements

Create three test groups:

**Group A — Web contract:**

- Use `@WebMvcTest(OrderController.class)`.
- Verify that JSON missing `quantity` or with invalid types returns error codes per the API contract.
- Real controller and validation; service has a properly configured collaborator for the web slice.
- Do not start PostgreSQL/Kafka just to test binding.

**Group B — API → DB integration:**

- Use `@SpringBootTest(classes = CheckoutApplication.class, webEnvironment = MOCK)` and `@AutoConfigureMockMvc`.
- Real PostgreSQL via Testcontainers; migrations run before assertions.
- Real `OrderService` and repository; payment adapter is controlled because it is not the target yet.
- Assert HTTP response **and** committed data, not just mock verification.

**Group C — Outbox → messaging:**

- Context contains the relevant real outbox/publisher, broker, and consumer.
- Create events with dedicated correlation IDs; verify events are sent after commit.
- Exercise transaction rollback and duplicate delivery per the contract.
- Do not start an HTTP server if the goal does not require HTTP.

Expected outcome table:

| Group | Annotation/context source | Key real beans | What remains untested |
|---|---|---|---|
| A | `@WebMvcTest` | MVC, controller, converters/validation | Repository transactions and broker |
| B | `@SpringBootTest` + MockMvc | MVC, service, repository, PostgreSQL | Real HTTP provider, broker consumer |
| C | Scoped messaging integration context | Outbox, publisher, broker, target consumer/DB | Full network deployment if stack is not run |

### 16.1. Self-check scenario

After designing, answer:

1. If test B is changed to `@WebMvcTest` and the repository is mocked, can it still verify PostgreSQL constraints?
2. If you add `@SpringBootTest(classes = CheckoutApplication.class)`, does Spring Boot automatically stop scanning the payments package?
3. If test B has `@Transactional` on the method, can it still accurately verify `AFTER_COMMIT` behavior?
4. If two classes share a cached context but the first class's container has stopped, what happens?
5. If test C enables a real listener but shares a Kafka topic/group with another worker, what must be done to isolate it?
6. If test A is fast and B is slow, what should be optimized before deciding to drop real PostgreSQL?
7. If `@SpringBootTest(properties = "checkout.payment.mode=stub")` has no code reading that property, does it replace the payment adapter?

A solid design can describe for each group: **goal, context source, real beans, replaced dependencies, owned data, and assertions at the final boundary**.

## 17. Checklist before finalizing an integration test

- [ ] Defined the real fault/interaction that needs to be caught.
- [ ] Know whether `@SpringBootTest` gets its root class from `classes` or configuration discovery.
- [ ] Reviewed the scope of component scan, imports, auto-configuration, and conditional beans.
- [ ] Do not mistake `classes = Application.class` for automatically narrowing the entire bean graph.
- [ ] Chose `MOCK`, `RANDOM_PORT`, `DEFINED_PORT`, or `NONE` appropriate to the objective.
- [ ] When using `MockMvc`, do not claim TCP/TLS/reverse proxy was verified.
- [ ] Test slices are used when only narrow MVC/JPA/JSON/HTTP client behavior is needed.
- [ ] Repositories/services/consumers that need real testing are not accidentally mocked.
- [ ] Profiles/properties/bean overrides have clear ownership without unexplained conflicts.
- [ ] PostgreSQL/broker containers use dynamic connection details, not hardcoded host ports.
- [ ] Real migrations/schema are executed when testing persistence.
- [ ] Context cache and Testcontainers lifecycles are compatible, especially across the full suite.
- [ ] `@DirtiesContext` is not used as a data-cleanup mechanism.
- [ ] Test-managed transactions do not mask real commits/events/side effects.
- [ ] Fixtures have dedicated IDs; cleanup deletes only test-owned data.
- [ ] Async tests have bounded waits, event/correlation IDs, and diagnostics on timeout.
- [ ] CI tiers tests by infrastructure level, not skipping tests merely because a runner lacks Docker.
- [ ] Test reports explicitly state which boundaries were and were not verified.

## Conclusion

`@SpringBootTest` **initializes a Spring Boot ApplicationContext from the selected configuration**, rather than automatically establishing a “sufficiently real” test scope for every goal. The root class, component scan, auto-configuration, profiles, conditional beans, and test overrides determine which components actually appear. To test a narrow boundary, consider test slices or selective bean configuration; to test multiple layers from API → service → database, use `@SpringBootTest` with the right real dependencies for the goal. Combining an appropriate web environment, Testcontainers connection details, transactions, fixtures, and lifecycle-consistent context caching enables teams to build integration tests that deliver the required fidelity while staying fast and stable enough to run routinely in CI.
