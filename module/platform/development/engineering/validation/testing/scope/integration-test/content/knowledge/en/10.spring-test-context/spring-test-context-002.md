# Initializing a Context from Clearly Scoped Configuration

When using Spring TestContext, many teams develop a habit of putting `@SpringBootTest` on every integration test class because "starting the whole application guarantees all beans are available." That approach can hide unnecessary dependencies, inflate CI runtimes, make a repository test depend on a message broker or payment gateway, and make configuration errors hard to pinpoint. Conversely, if you initialize too few beans or replace every dependency with a mock, the test may turn green while **failing to verify the real interaction** you need to protect.

**Initializing a context from clearly scoped configuration** means determining up front the system under test and which boundaries must use real implementations, then configuring Spring to supply only the components and properties needed for that scope. "Scope" here includes the **bean graph**, **profiles/properties**, **infrastructure**, **data lifecycle**, and **assertion targets**—not merely the number of annotations on the test class.

This lesson belongs to the **Spring TestContext** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The goal is to design integration tests that verify interactions across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation so they run reliably in CI.

## 1. Why Does ApplicationContext Scope Affect Test Quality?

Consider an ordering application with the following components:

```mermaid
flowchart LR
    HTTP["OrderController"] --> APP["OrderService"]
    APP --> REPO["OrderRepository"]
    REPO --> PG[("PostgreSQL")]
    APP --> PAY["PaymentGateway"]
    PAY --> EXT["Payment HTTP API"]
    APP --> OUT["OutboxWriter"]
    OUT --> PG
    OUT --> PUB["OutboxPublisher"]
    PUB --> MQ[("Message broker")]
    MQ --> CONS["InventoryConsumer"]
```

Three different test goals:

- **Testing service rules:** an order with `quantity = 0` is rejected. This may only require the service and controlled collaborators; no broker is needed.
- **Testing API → service → PostgreSQL:** `POST /orders` must persist an order against the real schema. This requires Spring MVC, service, repository, migrations, and PostgreSQL. Payment can be replaced with a controlled adapter if payment is not the target.
- **Testing outbox → broker → consumer:** requires real producer, serializer, broker, and consumer, along with the database if commits or business state must be observed.

Having every test share a broad `@SpringBootTest` carries real costs:

| Risk | Symptom |
|---|---|
| Too many unrelated beans | Tests start slowly; a failure in one external integration bean turns many unrelated tests red |
| Hard-to-control properties | Tests accidentally connect to staging or a developer's local database |
| Scattered mocks and stubs | It becomes unclear which paths represent real interactions |
| Context cache fragmentation | Minor annotation/property differences across classes create many separate contexts |
| Production configuration accidentally disabled | Tests pass because real security, migrations, or messaging were stripped out |
| Unclear scope visibility | An `HTTP 201` assertion is misinterpreted as "the entire payment flow ran" |

**The goal is not to make the context as tiny as possible at all costs.** The goal is to create the **smallest context that remains faithful** to the integration failure you need to detect, while explicitly stating what remains untested.

## 2. What Does Spring TestContext Actually Do?

The Spring TestContext Framework links the test framework lifecycle (such as JUnit Jupiter) with `ApplicationContext`:

1. Determines the context configuration to load.
2. Creates a new context or reuses one from the cache when appropriate.
3. Prepares the test instance and performs dependency injection.
4. Applies relevant `TestExecutionListener`s, such as test transaction management.
5. Executes each test method, handles callbacks, and cleans up test-lifecycle resources.
6. Marks the context "dirty" when requested so it is rebuilt instead of reused from cache.

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant X as SpringExtension/TestContext
    participant C as ApplicationContext
    participant D as Dependent DB/Broker
    J->>X: Prepare test instance
    X->>X: Resolve config + cache key
    alt No compatible context in cache
        X->>C: Create ApplicationContext
        C->>D: Initialize required connections
        C-->>X: Context ready
    else Compatible context already exists
        X->>X: Retrieve from cache
    end
    X->>J: Inject beans
    J->>C: Call service/controller in test
    C->>D: Real interaction per test scope
    D-->>C: Result
    C-->>J: Value or state
    J->>X: Finish test method
```

In Spring Boot, `@SpringBootTest` integrates with TestContext and Spring Boot's context creation mechanism. JUnit uses `SpringExtension` via meta-annotations on supported annotations like `@SpringBootTest`; in plain Spring Framework, `@SpringJUnitConfig` likewise combines the extension and context configuration.

Concepts to keep separate:

| Concept | Role | Should not be mistaken for |
|---|---|---|
| `ApplicationContext` | Registry of beans and dependency injection configuration | A fresh instance per test method |
| `SpringExtension` | Lifecycle bridge between JUnit Jupiter and Spring TestContext | A tool that automatically starts databases |
| `@ContextConfiguration` | Specifies how and from where to create the context | An annotation that guarantees a full-stack integration test |
| `@SpringBootTest` | Initializes a Spring Boot context from application configuration | Automatically starting a network HTTP server in all modes |
| `@ActiveProfiles` | Selects active profiles for the context | Proof that all beans point to test endpoints |
| `@TestPropertySource` | Supplies test-specific properties | A means to create real databases/brokers |
| `@DynamicPropertySource` | Registers dynamically computed properties, suited for containers | A mechanism that manages container lifecycles |
| `@DirtiesContext` | Signals the context can no longer be safely reused | The default way to clean up database records |

## 3. Choosing Configuration Sources Based on Test Goals

Before writing annotations, answer four questions:

1. **What inputs and outputs must be observed?** Calling a service, sending HTTP via MockMvc, or receiving an event from a broker?
2. **Which beans must be real?** Controller, transaction manager, repository, HTTP client, serializer, consumer?
3. **Which dependencies may be replaced?** An external payment gateway can use an HTTP stub, whereas the repository must not be mocked when testing PostgreSQL constraints.
4. **Which configuration sources own the setup?** Minimal Spring config, Boot root configuration, test slice, profiles, and dynamic properties?

| Goal | Reasonable starting configuration | Boundary verified |
|---|---|---|
| Verify wiring and interaction rules of a few beans | `@SpringJUnitConfig(classes = …)` | Dependency injection and interaction among imported beans |
| Verify MVC routing/binding/validation | `@WebMvcTest` with selected controllers | Spring MVC slice; remaining collaborators must be supplied appropriately |
| Verify JPA mappings/queries against real DB | `@DataJpaTest` + PostgreSQL Testcontainers | JPA/repository, schema, and DB within slice scope |
| Verify API → service → repository → DB | `@SpringBootTest` + `@AutoConfigureMockMvc` + PostgreSQL | Real application path through MVC inside the JVM |
| Verify HTTP server, filters, and network HTTP client | `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Embedded server running on a real port |
| Verify producer → broker → consumer | Spring context with matching producer/consumer + broker container | Messaging infrastructure and downstream state |
| Verify multi-service deployment/discovery | Controlled deployed stack | Network, runtime config, service-to-service |

Selection is not determined solely by annotation names. For example, `@WebMvcTest` loads web-related components, but by default does not supply real repository/service beans; if you are testing API → PostgreSQL, using it with a mocked repository misses the goal even though it is a valid Spring test.

## 4. Configuring a Minimal Context with `@SpringJUnitConfig`

When you only need Spring Framework and a handful of explicit beans, declare an explicit `@Configuration` to avoid triggering application-wide component scanning.

The example below uses two small beans to demonstrate interaction and wiring through the context—**it is not yet a database integration test**:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(classes = OrderRulesContextIT.TestConfig.class)
class OrderRulesContextIT {

    @Autowired
    OrderRules rules;

    @Test
    void rejectsQuantityOutsideConfiguredLimit() {
        assertThat(rules.accepts(0)).isFalse();
        assertThat(rules.accepts(3)).isTrue();
        assertThat(rules.accepts(6)).isFalse();
    }

    @Configuration(proxyBeanMethods = false)
    static class TestConfig {
        @Bean
        OrderRules orderRules() {
            return new OrderRules(5);
        }
    }

    static class OrderRules {
        private final int maxItems;

        OrderRules(int maxItems) {
            this.maxItems = maxItems;
        }

        boolean accepts(int quantity) {
            return quantity > 0 && quantity <= maxItems;
        }
    }
}
```

Key takeaways:

- `@SpringJUnitConfig` combines `SpringExtension` and `@ContextConfiguration` for JUnit Jupiter.
- `classes = …` explicitly defines the bean sources in the context.
- No `@SpringBootTest`, datasource, or broker is needed because those boundaries are not part of the test.
- Real interaction between JUnit and Spring DI is verified, but it **does not prove** HTTP, SQL, or transactions.
- You can substitute real imported adapters/services for the illustrative bean when designing a narrow-layer integration test.

### 4.1. `@ContextConfiguration` and `@Import`

You can combine `@ExtendWith(SpringExtension.class)` with `@ContextConfiguration(classes = …)`; `@SpringJUnitConfig` is a convenient composite annotation.

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.context.junit.jupiter.SpringExtension;

@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = OrderRulesContextIT.TestConfig.class)
class ExplicitContextTest {
    // Beans are created from TestConfig.
}
```

If a test needs several groups of real beans, declare a `@Configuration` and use `@Import` to include specific beans/configurations:

```java
@Configuration(proxyBeanMethods = false)
@Import({OrderRulesConfiguration.class, PricingAdapterConfiguration.class})
class SelectedComponentsConfig {
    // Do not use module-wide @ComponentScan just because 2 bean groups are needed.
}
```

Here `OrderRulesConfiguration` and `PricingAdapterConfiguration` are assumed configurations of the system. `@Import` does not automatically "discover every missing dependency": if a required bean is absent, Spring fails startup, exposing an incomplete configuration contract.

**Note:** for Spring Boot tests needing auto-configuration, JPA, migrations, or MVC, declaring plain `@ContextConfiguration` without the corresponding initializers may prevent those features from working. In those cases, choose an appropriate test slice or `@SpringBootTest` rather than accidentally rebuilding Boot wiring by hand.

## 5. `@SpringBootTest`: Selecting the Boot Root and Web Environment Explicitly

`@SpringBootTest` is appropriate when the test goal spans multiple application layers and requires real Spring Boot auto-configuration. An important step to avoid loading unintended configurations is explicitly specifying the **root configuration**.

Example:

```java
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
@ActiveProfiles("it")
class OrderApiIntegrationIT {
    // ...
}
```

`CheckoutApplication` is the assumed application bootstrap class, typically annotated with `@SpringBootApplication`. Passing `classes = CheckoutApplication.class` states the entry point clearly, though **it does not automatically shrink the component scan of the root class**. If the root class scans the entire application, the context will still load many beans.

### 5.1. Four Web Environment Modes

| `@SpringBootTest` mode | What is created | When to use |
|---|---|---|
| `MOCK` | Simulated web application context enabling in-process MVC testing when a web stack is present | Testing controller/filter/service via MockMvc without an HTTP socket |
| `RANDOM_PORT` | Starts an embedded web server on an available port | Testing HTTP over network loopback, real client, and server-thread transactions |
| `DEFINED_PORT` | Starts an embedded server on the configured port | Only when a fixed port is required and port conflicts are managed |
| `NONE` | Application context with no web environment | Testing services/repositories or batch jobs without an HTTP stack |

`@AutoConfigureMockMvc` is used when you want to test with `MockMvc` under `@SpringBootTest`. `MOCK` does not guarantee a `MockMvc` bean is available for injection in all setups.

**Transaction warning:** with `RANDOM_PORT`, requests are handled on a different server thread/transaction than the test thread. `@Transactional` on the test **will not roll back** changes committed by the server. This is critical when assuming data is clean after each test method.

### 5.2. Seeing Clearly What Is Excluded and What Still Runs

An API → service → PostgreSQL test may require:

- Spring MVC controllers and converters.
- Real auth/filters if they are part of the contract.
- Real service and repository.
- PostgreSQL migrations and transaction manager.
- A controlled payment adapter at the out-of-scope boundary.
- Producer/broker only when testing publish/consume.

If the root context contains schedulers, consumers, or background publishers outside the test goal, configure them to be **inactive in the test profile** or use a narrower context, while explicitly documenting the boundary. Avoid enabling a blanket "disable everything" property that strips out logic under test.

## 6. Test Slices: Narrow Scope While Preserving the Right Boundary

Spring Boot provides test slices to load only the configuration required for a particular functional layer.

### 6.1. `@WebMvcTest`

`@WebMvcTest(OrderController.class)` typically loads MVC infrastructure, the controller, and related web components. By default, it does not create full service/repository/application beans. If the controller requires `OrderService`, the test must supply the collaborator in a valid way (e.g., mock/override bean or import selected configuration).

```java
@WebMvcTest(controllers = OrderController.class)
class OrderControllerContractTest {
    // Verify routing, JSON, validation, response status.
    // OrderService must be supplied explicitly according to the test goal.
}
```

If all services are mocked, this is primarily a **web contract/slice test**, not PostgreSQL verification. It is valuable for fast feedback, but it does not replace API → DB tests.

### 6.2. `@DataJpaTest`

`@DataJpaTest` fits testing entity mappings, repositories, queries, database constraints, and JPA-layer transactions. Watch out for two defaults that can alter test semantics:

1. Depending on dependencies/configuration, Boot may replace the datasource with an embedded test database.
2. JPA slice tests are typically wrapped in a transaction that rolls back after each test.

To ensure you test against real PostgreSQL rather than an in-memory database, use:

```java
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class OrderRepositoryPostgresIT {
    // Combine with PostgreSQL Testcontainers connection properties.
}
```

`@AutoConfigureTestDatabase(replace = NONE)` only prevents automatic datasource replacement; it **does not start PostgreSQL**. You must supply the datasource, driver, and migrations from Testcontainers or a controlled test environment.

When testing real commits or post-transaction side effects, automatic slice rollback can hide errors that only occur at commit time. In that case, design a separate test using real transaction boundaries, or test with an appropriate context and execution path.

### 6.3. Slice or Full Boot Context?

| Question | Favor a slice | Favor a full/selected integration context |
|---|---|---|
| Only need HTTP binding/validation? | Yes, MVC slice | When crossing into real DB/service |
| Only need JPA mapping/queries? | Yes, JPA slice with matching DB engine | When service business transactions/callbacks are needed |
| Need multiple auto-config beans and a real request path? | Often insufficient | `@SpringBootTest` with documented scope/adapters |
| Need to send HTTP over the network? | MVC slice does not test networking | `RANDOM_PORT` or deployed stack |
| Need Kafka consumer processing events? | Web/JPA slices are insufficient | Context with real producer/consumer + broker |

A "slice" is a way to narrow test scope, not a mandatory standard for every integration test.

## 7. Profiles and Properties: Making the Context Reproducible

### 7.1. `@ActiveProfiles` Selects Environment Configuration

Example:

```java
@ActiveProfiles("it")
@SpringBootTest(classes = CheckoutApplication.class)
class OrderServiceIT {
    // Context runs with profile it.
}
```

The `it` profile can select dedicated beans and properties, such as a test payment adapter, log level, or migration rules. However, having a profile name alone **does not guarantee** the datasource points to a test container; verify the actual effective properties.

An example test profile file (shown for learning, not meant to be created outside the lesson):

```yaml
# src/test/resources/application-it.yml
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate

checkout:
  retry:
    max-attempts: 2
```

In this example, the PostgreSQL URL will be supplied dynamically via Testcontainers. Never put production passwords or secret URLs into test source code.

### 7.2. `@TestPropertySource` Applies Test-Specific Overrides

```java
@TestPropertySource(properties = {
    "checkout.retry.max-attempts=2",
    "checkout.order-expiry=PT10M"
})
class RetryPolicyIT {
    // ...
}
```

Properties from `@TestPropertySource` take high precedence in TestContext over many standard system configuration sources. Still, do not deduce the entire override order from a single example; Spring Boot includes other test/command-line property sources whose behavior can vary by startup mechanism. In tests, verify that the property was injected whenever it governs behavior.

If two classes define different properties, they may **not reuse the same cached context**, even when sharing the same `@SpringBootTest` root. That is a normal consequence of having genuinely different configurations.

### 7.3. `@DynamicPropertySource` for Dynamic Endpoints

Testcontainers typically assigns host ports dynamically. Use `@DynamicPropertySource` to connect the Spring context to the right container:

```java
@DynamicPropertySource
static void registerDbProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

The method must follow the signature and placement required by Spring TestContext, typically `static`. Suppliers retrieve container info lazily, so the container lifecycle must ensure the container is running when Spring accesses the property. Dynamic properties take precedence over `@TestPropertySource`; therefore, do not both register a dynamic JDBC URL and expect a static JDBC URL in `@TestPropertySource` to override it.

**Do not hardcode `localhost:5432`** just because a local run succeeded once: tests might accidentally hit a developer's database or collide on ports in CI.

## 8. Hands-On Example: API → Service → PostgreSQL Context

Assume the system has a Spring Boot root `CheckoutApplication`, an endpoint `POST /api/orders` accepting JSON `customerId`, `sku`, and `quantity`, returning `201 Created` with a UUID `id`, and a real repository `OrderRepository`. The test goal is to verify the request traverses controller/service and persists data in real PostgreSQL.

This is an **integration skeleton requiring existing domain code**: `CheckoutApplication`, `OrderRepository`, and the endpoint must be provided by the application; migrations/drivers, security, and external adapters must also be appropriately configured.

Typical test dependencies (e.g., Testcontainers Java 1.x and Spring Boot managed by compatible BOMs):

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // PostgreSQL driver must be on the test runtime classpath.
    // If using migrations, include Flyway/Liquibase accordingly.
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Test class:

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
import org.springframework.jdbc.core.JdbcTemplate;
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
    "checkout.payment.mode=stub",
    "spring.jpa.open-in-view=false"
})
class OrderApiPostgresContextIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @Test
    void createOrderPersistsThroughSelectedContext() throws Exception {
        String customerId = "it-" + UUID.randomUUID();

        String request = """
            {
              "customerId": "%s",
              "sku": "book-01",
              "quantity": 2
            }
            """.formatted(customerId);

        var response = mvc.perform(post("/api/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(request))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andReturn();

        String id = JsonPath.read(
            response.getResponse().getContentAsString(), "$.id");

        var persisted = orders.findById(UUID.fromString(id));

        assertThat(persisted).isPresent();
        assertThat(persisted.orElseThrow().getCustomerId())
                .isEqualTo(customerId);
    }
}
```

### 8.1. Where Was Scope Defined?

| Component | Configuration responsible |
|---|---|
| Root Boot context | `classes = CheckoutApplication.class` |
| Web stack without opening HTTP port | `webEnvironment = MOCK` |
| `MockMvc` support | `@AutoConfigureMockMvc` |
| Test profile | `@ActiveProfiles("it")` |
| Payment adapter policy | Property `checkout.payment.mode=stub` — **effective only if the application defines adapter selection** |
| Real PostgreSQL | `PostgreSQLContainer` |
| JDBC properties | `@DynamicPropertySource` |
| Entities/repository/transactions | Real Spring Boot/JPA or Spring Data configuration of the application |
| Observed result | `HTTP 201` and persisted record via the real repository |

The property `checkout.payment.mode=stub` is an **assumed application convention**, not a standard Spring Boot property. It only helps when application code defines clear configuration conditions and does not fake behavior the test intends to verify. In real systems, you might select adapters via bean configuration/`@Profile` or a test bean depending on the goal.

### 8.2. What Does This Test Not Yet Prove?

- `MockMvc` does not test TCP ports, TLS, reverse proxies, or a real HTTP client calling an embedded server.
- With no event/broker assertions, it does not prove the messaging path.
- A payment stub does not prove a real provider sandbox returns matching responses.
- It does not automatically prove race-condition safety or isolation under concurrent requests.

Explicitly recording **verified boundaries** and **unverified boundaries** prevents overestimating the coverage of an annotation beyond what it actually exercises.

## 9. Replacing Beans in Tests: Right Boundary, Without Losing Fidelity

When the Spring context needs an external dependency that the test does not aim to verify, you can provide a test implementation. Two common approaches:

1. **A deterministic fake/stub** at a clean interface, such as `PaymentGateway`.
2. **A mock bean** at a boundary outside the test target, such as a collaborator service in an MVC slice.

### 9.1. Configuring Test Beans via `@TestConfiguration`

Spring Boot provides `@TestConfiguration` for defining test-only beans. You can import it explicitly:

```java
@TestConfiguration(proxyBeanMethods = false)
class PaymentGatewayStubConfig {

    @Bean
    @Primary
    PaymentGateway paymentGateway() {
        return request -> PaymentResult.approved("stub-payment");
    }
}
```

This example assumes a `PaymentGateway` interface that accepts a request and returns `PaymentResult`, and that the app allows bean replacement in the chosen setup. `@Primary` only sets preference when **multiple beans of the same type** exist during type-based injection; it does not necessarily resolve bean name conflicts or cases requiring explicit qualifiers.

A test can add `@Import(PaymentGatewayStubConfig.class)` where appropriate. If each class defines a different test configuration, context cache keys can diverge, causing repeated startups. Placing shared test configurations in a clear scope saves time without sacrificing readability.

### 9.2. Mockito Beans and Version Compatibility

Some Spring Boot versions support `@MockBean`, while newer Spring Framework/Boot releases provide `@MockitoBean`. Annotation names, deprecations, and support depend on the version. Before choosing, check your project's framework version; **do not assume the two annotations are interchangeable without checking**.

Strategically:

- In an MVC slice, mocking a service can fit when checking only request binding and responses.
- In an API → DB integration test, mocking `OrderRepository` drops the database boundary the test is meant to verify.
- In an HTTP client test, mocking `PaymentClient.pay()` skips serialization, HTTP status mapping, and networking; using an HTTP stub over the real protocol is much better.

Whether using a mock or fake, state what is replaced and why. A test named `OrderDatabaseIT` that mocks the repository is a **mismatch between name, goal, and behavior**.

## 10. Context Caching: Why Full-Suite Runs Differ from Single-Class Runs

Spring TestContext caching allows reusing an `ApplicationContext` across test classes with equivalent configurations. This significantly reduces startup times, but requires understanding cache boundaries.

Factors that help identify a context include:

- Configuration classes/locations and context loaders.
- Active profiles.
- Test property sources or inline test properties.
- Context initializers and context hierarchies.
- Context customizers, including Boot test configs or bean override/dynamic mechanisms.

Therefore, two classes both annotated with `@SpringBootTest` but differing in `@ActiveProfiles`, properties, or mock setups may not share a context.

### 10.1. Context Caching Does Not Mean Database Caching Is Safe

A context may hold a connection pool to a PostgreSQL container. If Testcontainers/JUnit stops the container after test class A while Spring retains the cached context, class B receiving that cached context may connect to a closed port:

```mermaid
sequenceDiagram
    participant A as Test Class A
    participant TC as PostgreSQL Container
    participant CACHE as Spring Context Cache
    participant B as Test Class B
    A->>TC: Start container on mapped port X
    A->>CACHE: Create context with datasource port X
    A->>TC: Class A finishes -> Stop container
    B->>CACHE: Receive compatible cached context
    B->>CACHE: Datasource still points to port X
    B-->>B: Connection failure if container has stopped
```

Ways to handle this:

- Design **container lifecycles compatible with the context lifecycle** they serve.
- Group tests sharing the same configuration and container into an explicitly managed scope.
- When using suite-level containers, manage shutdown, versions, and data resets explicitly.
- Only use `@DirtiesContext` to evict contexts for a clear reason; overusing it erodes cache efficiency.
- When single classes pass but the full suite fails, inspect datasource/broker lifetimes and the cache before bumping timeouts.

**Especially with `@DynamicPropertySource`:** if subclasses inherit the same dynamic properties method while actual runtime values change between classes, ensure the context is recreated appropriately when old properties become invalid. Avoid treating a dynamic property supplier as a guarantee that an existing context will automatically switch datasources when a different container is provisioned.

### 10.2. `@DirtiesContext` Is Not Fixture Cleanup

`@DirtiesContext` marks a context as unsafe to reuse so it can be closed and rebuilt when needed. It does **not** automatically remove:

- Orders committed in a shared PostgreSQL instance.
- Messages published to a broker.
- Redis keys or files created by tests.
- Transactions executed by separate server threads or consumers.

Fixtures and side effects must have independent cleanup/isolation. Dirtying the context just to clear a few rows after every test slows the suite down significantly while leaving the data behind.

## 11. Transactions and Test Data in a Scoped Context

### 11.1. Test Transactions Differ from Business Transactions

In Spring TestContext, tests configured with transactions can run inside a **test-managed transaction** and roll back by default once the test method finishes.

This is convenient for testing a JPA repository within the same transaction, yet it does not prove that:

- A service will commit properly on an HTTP request in an independent server thread.
- Kafka/HTTP side effects are undone when the DB rolls back.
- A `REQUIRES_NEW` operation rolls back alongside the test transaction.
- Data is visible to other transactions before or after commit.

**If the goal is verifying commit timing**, let the application transaction actually commit and then observe the data in a separate transaction or through an independent endpoint. `@Transactional` on a test can prevent event listeners bound to `AFTER_COMMIT` from firing if the test transaction always rolls back.

### 11.2. Isolating Fixtures by Scope

| Resource | Typical strategy |
|---|---|
| PostgreSQL tables | Unique UUIDs/keys per test; query by ownership; ordered cleanup or separate DB/schema |
| Kafka/RabbitMQ | Unique event/correlation IDs; isolated topics/queues/groups per policy |
| Redis | Prefix by run/worker/test; never run `FLUSHDB` on a shared instance |
| HTTP stub | Stub mappings and request journal reset per test |
| File/object storage | Path prefix per invocation; delete only owned data |
| Schedulers/background tasks | Pause/coordinate tasks before cleaning state if possible |

Business-level fixture example:

```text
Given:
  customerId = it-<new UUID>
  orderId does not yet exist in test database
  payment adapter uses only the stub matching the test contract

When:
  POST /api/orders with quantity=2

Then:
  HTTP 201
  committed order has matching customerId and quantity
  no other records were created by the same request ID

Cleanup:
  delete test-owned data or drop dedicated database;
  do not TRUNCATE entire tables in a shared environment.
```

Under parallel execution, distinct names alone are insufficient if tests concurrently modify global state (schema, configuration, topics, static caches). Choose an appropriate isolation level or coordinate concurrency intentionally.

## 12. Context Hierarchies: Use Only When Real Boundaries Exist

Spring TestContext supports context hierarchies for architectures requiring parent/child contexts—for instance, a parent context with foundational beans and a child web context with MVC components.

```text
Parent ApplicationContext
  ├─ DataSource, transaction manager (by design)
  └─ Shared infrastructure beans
          |
          v
Child WebApplicationContext
  ├─ Controllers
  ├─ Handler mappings
  └─ Web-specific adapters
```

This hierarchy helps when the real application itself uses multiple contexts or when tests must reuse a parent along a real boundary. However, **do not introduce context hierarchies merely to "optimize" every Spring Boot test**. It complicates inheritance, bean lookup, and caching/dirtying scopes, whereas a test slice or explicit configuration is usually easier to maintain.

Similarly, multiple test classes extending a base test class with `@ContextConfiguration`, `@ActiveProfiles`, or `@TestPropertySource` must account for annotation inheritance/merging rules. A subclass adding another profile or dynamic property can produce a separate context or render a cached context incompatible with the parent's container.

## 13. Diagnosing Context Startup Failures or Misconfiguration

| Symptom | Hypothesis to check | Approach |
|---|---|---|
| `NoSuchBeanDefinitionException` | Narrow context lacks required bean declaration | Inspect dependency graph and add needed `@Import`/bean config |
| `NoUniqueBeanDefinitionException` | Multiple beans of the same type, ambiguous injection | Check `@Qualifier`, `@Primary`, and override strategy |
| `ApplicationContext` starts extremely slowly | Component scan/auto-config loads unrelated dependencies | Narrow root config/test slice; inspect context logs |
| `@WebMvcTest` lacks repository | Slice intentionally omits persistence | Switch to another test type when targeting API → DB |
| `@DataJpaTest` uses H2 instead of PostgreSQL | Datasource auto-replaced | `@AutoConfigureTestDatabase(replace = NONE)` and real PostgreSQL config |
| Property changes have no effect on test behavior | Property overridden or bean created from another config | Check property sources, active profiles, injected values |
| `Connection refused` in CI | Wrong datasource/broker endpoint, container not ready | Use dynamic properties, right mapped host/port, wait for health |
| Test class B fails after class A completes | Cached context still points to stopped container | Audit container lifetime and cache keys |
| `@DirtiesContext` used, yet DB remains dirty | It does not clean the database | Separate cleanup/isolation |
| Test passes with fake, yet deployment fails | Real boundary was never tested | Add suitable integration/contract/deployment tests |
| Transactional test passes, yet listener never runs | Test rolls back, no real commit occurs | Write a commit test at the right boundary |
| CI suite has many similar contexts | Profile/property/mock configs fragmented | Standardize config, leverage cache safely |

### 13.1. Sequential Debugging Workflow

1. **Inspect the deepest root cause** in the context loading exception, not just the top-level "Failed to load ApplicationContext" line.
2. Identify whether the test uses `@SpringJUnitConfig`, a slice, or `@SpringBootTest`, and which root class.
3. Inspect which real beans/mocks/stubs are loaded and which expected beans are missing.
4. Check active profiles, property source precedence, and actual connection details.
5. If using Testcontainers, verify image, startup, host, mapped port, container lifetime, and readiness.
6. If context caching is active, check which tests share configuration and whether the container is still alive.
7. If data fails, inspect transactions, isolation, and cleanup from other methods.
8. Only after identifying the cause should you adjust config or timeouts; preserve enough logs to reproduce.

## 14. Optimizing for CI Without Sacrificing Integration Boundaries

Clearly scoped context configuration lets you choose the right **feedback tier**:

| Tier | Context type | When to run | Value |
|---|---|---|---|
| Fast logic/wiring | `@SpringJUnitConfig` or Spring-free unit tests | Every commit | Fast feedback, easy failure isolation |
| Web contract | `@WebMvcTest` | Every PR | JSON, validation, routing, status |
| Persistence integration | `@DataJpaTest` + PostgreSQL container | Every DB-related PR | Queries, mappings, constraints/migrations |
| API → DB integration | `@SpringBootTest` + MockMvc + PostgreSQL | Key PRs | Behavior across multiple application layers |
| Messaging integration | Context with real producer/consumer + broker | Related PRs or pipelines | Serialization, publish/consume, retries |
| Deployed smoke | Deployed system with real networking | Post-deploy | Ingress config, security, and real connectivity |

Optimizing contexts is not just reducing bean counts:

- Share identical profiles/customizations across tests with truly identical needs to benefit from caching.
- Avoid creating new mock beans per class when a stable shared configuration works.
- Only use `@DirtiesContext` when a test mutates the context/singletons in ways that cannot be cleanly reset.
- Provision containers with lifecycles aligned with the contexts and schemas under test.
- Create small fixtures and unique IDs; do not load the entire production dataset per test.
- Use bounded polling for asynchronous processing instead of fixed sleeps.
- Track p50/p95 context startup and suite durations, monitoring flaky rates and rerun counts.
- Do not drop real PostgreSQL tests in favor of H2 if the risk involves PostgreSQL SQL dialects or transaction behavior.

Cramming everything into a single context to maximize cache hits reduces startup overhead but increases coupling and noise from unrelated dependencies. Balance **startup cost** against **diagnosability and fidelity**.

## 15. Practice Exercise: Designing Three Contexts for One Feature

**Scenario:** an application has `OrderController`, `OrderService`, `OrderRepository` backed by PostgreSQL, `PaymentGateway` over HTTP, and `OrderCreatedPublisher` over a broker. The team wants to test order creation, but CI currently boots every service for every test.

Design three test classes:

### A. Testing Request Validation

- Goal: `quantity = -1` returns an error code per the API contract.
- Scope: Spring MVC slice, controller, and validation; collaborators supplied per contract.
- No PostgreSQL or broker needed unless the test must prove no side effects occurred.
- Assertions: matching HTTP status and field errors; business steps are not invoked on invalid input.

### B. Testing API → DB

- Goal: creating a valid order returns `201` and commits a record in PostgreSQL.
- Scope: `@SpringBootTest(classes = CheckoutApplication.class)`, `@AutoConfigureMockMvc`, PostgreSQL Testcontainers.
- Payment is outside scope: adapter is controlled per contract.
- Assertions: HTTP response, persisted entity, constraints, and correct state.
- Isolation: unique customer ID/order ID, ownership-based cleanup.

### C. Testing Post-Commit Events

- Goal: `OrderCreated` is emitted only after the order-saving transaction completes per system design.
- Scope: service, outbox/publisher, real PostgreSQL, and real broker.
- Do not merely mock `publish()`; observe real events and transactions.
- Assertions: valid event reaches broker after commit; transaction rollback creates no corresponding event per outbox/design; consumer side effects are accurate if included in test.

A decision table:

| Test class | Context source | Required real beans | Replaceable dependencies | What it does not prove |
|---|---|---|---|---|
| A | `@WebMvcTest` | Controller, MVC/validation | Service depending on goal | Persistence and broker |
| B | `@SpringBootTest` | API/service/repository/DB | Payment HTTP stub | External provider and consumer |
| C | Selected messaging integration context | DB/outbox/producer/broker (consumer when needed) | Payment adapter if unrelated | Full network deployment |

### 15.1. Self-Checking Config When Changing an Annotation

Answer the following:

1. If you switch B to `@WebMvcTest` and mock the repository, does the test still prove data was committed?
2. If you add `@Transactional` to B, could it accidentally mask commit failures or `AFTER_COMMIT` events?
3. If test B passes alone but fails after class A, which context is cached and which container has stopped?
4. If you replace `@DynamicPropertySource` with `localhost:5432`, what risks appear on CI and developer machines?
5. If two classes share the same root config but use different `@TestPropertySource` values, what happens to the context cache?
6. If the real payment provider returns a malformed schema body while B uses a fake gateway, at which boundary do you need an extra test?

**Expected outcome:** each class should be describable in one sentence stating "which beans are real, which are replaced, which outcomes must be observed, and where external dependencies are provisioned." If you cannot answer that, the context scope is not clear enough.

## 16. Checklist Before Completing an Integration Test Using Spring TestContext

- [ ] Business/interaction boundaries to prove are clearly defined.
- [ ] `@SpringJUnitConfig`, slice, or `@SpringBootTest` is chosen by goal, not by habit.
- [ ] Context sources and root classes are explicitly specified where needed.
- [ ] Beans required for assertions use real implementations.
- [ ] Mocks/stubs/fakes sit strictly at permitted boundaries with a clear reason.
- [ ] Active profiles, test properties, and dynamic properties have clear owners without conflicting overrides.
- [ ] Database/broker containers use matching runtimes/versions and dynamic connection details.
- [ ] Web environment matches the goal: MockMvc or real network HTTP.
- [ ] Test does not mistake test-transaction rollback for rolling back all side effects.
- [ ] Spring context cache and container lifecycles can coexist safely.
- [ ] `@DirtiesContext` is not misused as database cleanup.
- [ ] Fixtures have unique IDs and cleanup strategies covering post-commit/async data.
- [ ] Running standalone and running in the full suite yield consistent results.
- [ ] JUnit/Gradle/Maven/CI run the required test groups rather than skipping tests due to missing infrastructure.
- [ ] Logs, correlation IDs, and diagnostic data exist for context, network, or transaction failures.
- [ ] Startup times, flaky rates, and real-boundary coverage are monitored over time.

## 17. Conclusion

**Initializing Spring TestContext from clearly scoped configuration** enables integration tests to verify real interactions while avoiding unnecessary dependencies. Define the goal first, select `@SpringJUnitConfig`, a test slice, or `@SpringBootTest` accordingly, manage profiles and dynamic properties, and ensure the beans and infrastructure within the test boundary actually run. Context caching, transactions, Testcontainers, and fixtures must share compatible lifecycles; otherwise, tests easily turn false green or fail intermittently in full-suite runs. When scope is explicit in both configuration and assertions, teams can build API–service–database–messaging test suites that are diagnosable, reproducible, and stable enough to run routinely in CI.
