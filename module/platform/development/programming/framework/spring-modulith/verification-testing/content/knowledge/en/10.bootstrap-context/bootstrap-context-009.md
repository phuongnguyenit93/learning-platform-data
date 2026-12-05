# Web Layer, Database, and Messaging Adapters

## 1. Why Can a Module Test Still Involve Web, Database, and Messaging?

A Spring Modulith application normally divides business functionality into application modules, yet each module can contain multiple kinds of components: business services, REST controllers, Spring Data repositories, event listeners, Kafka/RabbitMQ adapters, and infrastructure configurations. When running `@ApplicationModuleTest`, ask not only **which modules are bootstrapped**, but also **which adapters inside that module will become beans and what infrastructure they need**.

For example, the `orders` module has an ordering service. If a `@RestController`, `JpaRepository`, and `@KafkaListener` exist in the same module, bootstrapping the module can pull in MVC, database, and messaging infrastructure. Conversely, if an adapter sits in another module or is excluded by `@Profile`/`@ConditionalOnProperty`, it may be absent from the test context. Hence, “small module test” **does not mean** “tests never need a database or broker”.

This lesson belongs to the **Bootstrap context** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The focus is developing skills to verify architectural boundaries with `ApplicationModules` and dependency rules; using `@ApplicationModuleTest` to test events, data, web, and integrations; and combining those checks into a CI quality gate preventing invalid dependencies and regressions.

After this lesson, you should be able to distinguish:

- Module business beans from web/persistence/messaging adapters and Spring Boot auto-configured infrastructure.
- HTTP testing via `MockMvc` from testing against a real HTTP server.
- Real JPA/repository testing from using fakes or persistence mocks.
- Internal Spring application events from messages sent over a message broker.
- Module boundary errors from runtime configuration errors of an adapter.

## 2. Three Layers to Observe in `ApplicationContext`

Imagine an `orders` module with three parts:

```text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderApplicationService.java
│   ├── OrderAccepted.java
│   ├── web/
│   │   └── OrderRestController.java
│   ├── persistence/
│   │   ├── OrderEntity.java
│   │   └── OrderJpaRepository.java
│   └── messaging/
│       └── OrderMessageAdapter.java
├── inventory/
│   └── StockAvailability.java
└── notifications/
    └── OrderAcceptedListener.java
```

Suppose Spring Modulith recognizes `orders`, `inventory`, and `notifications` as application modules from the direct sub-packages of `com.example.shop`. In this layout, `orders.web`, `orders.persistence`, and `orders.messaging` are **sub-packages inside the `orders` module**, not automatically three independent application modules.

With `@ApplicationModuleTest` placed in `com.example.shop.orders` and defaulting to `STANDALONE`, Spring Modulith selects `orders` as the target module. However, which adapters are actually present still depends on bean registration mechanisms and Spring conditions:

| Layer | Example | Why does it enter the context? |
| --- | --- | --- |
| **Business module** | `OrderApplicationService`, `OrderPolicy` | Beans within the module scope selected by Spring Modulith; Spring conditions must hold |
| **Module-owned adapters** | `OrderRestController`, `OrderJpaRepository`, `OrderMessageAdapter` | Corresponding scanning/registration mechanisms, profiles, conditionals, and module test config |
| **Framework infrastructure** | `DispatcherServlet`, `DataSource`, `EntityManagerFactory`, listener containers | Spring Boot / Spring Framework auto-configuration, dependencies, conditions, and test configuration |

**Do not infer from the classpath that an adapter is active.** Having Kafka libraries on the classpath does not mean a listener container is running; having a JPA entity does not mean the repository instantiates; having a `@RestController` does not mean the test started a real HTTP server.

### Two-Way Responsibility Diagram

```mermaid
flowchart TB
    CLIENT[HTTP client] --> W[orders.web controller]
    W --> S[orders application service]
    S --> P[orders.persistence adapter]
    S --> E[Spring application event]
    E -.-> N[notifications listener]
    M[orders.messaging adapter] --> BROKER[(Kafka / RabbitMQ)]
    S -.-> M
    S -->|API| I[inventory module]
```

These arrows represent possible interactions in the **full application**. In a `STANDALONE` `@ApplicationModuleTest`, `notifications`'s listener and `inventory`'s implementation are not automatically loaded as `orders` business beans. Adapters in `orders.web` or `orders.persistence`, on the other hand, can be registered because they live inside the target module itself, provided configurations/conditions permit.

## 3. Three Bootstrap Modes: What Changes and What Does Not?

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

// Default: orders module.
@ApplicationModuleTest
class OrdersStandaloneTest {
}

// orders module + modules that orders directly depends on.
@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersDirectDependenciesTest {
}

// orders module + direct and transitive dependencies.
@ApplicationModuleTest(mode = BootstrapMode.ALL_DEPENDENCIES)
class OrdersAllDependenciesTest {
}
```

The classes above illustrate bootstrap scope and contain no assertions yet. When switching modes, the set of **business application modules** changes; Spring Boot still evaluates conditions for web, JDBC, JPA, Kafka, and RabbitMQ according to actual configurations.

| Mode | Selected application modules | Automatically creates HTTP server, database, or broker? |
| --- | --- | --- |
| `STANDALONE` | Module containing the test | **No.** Infrastructure dependencies still need proper configuration |
| `DIRECT_DEPENDENCIES` | Target module and direct dependencies | **No.** Only widens bootstrapped modules |
| `ALL_DEPENDENCIES` | Target module and transitive dependencies | **No.** Does not provision external services |

In our example, if `orders` requires `StockAvailability` from `inventory`, a `STANDALONE` test typically needs a mock/fake to satisfy the constructor. Yet if `orders` has its own database-backed repository, mocking `StockAvailability` **does not make that repository disappear**. Similarly, a Kafka-sending adapter inside `orders` can still be registered and require Kafka infrastructure even when `inventory` is mocked.

That is why, upon encountering `Failed to load ApplicationContext`, you should never assume “enabling `ALL_DEPENDENCIES` fixes everything”. Identify the exact missing bean and whether it belongs to **another module** or **the current module's infrastructure**.

## 4. Web Layer: Are Controllers Tested in Module Tests?

### 4.1. Three Levels of Web Testing

A REST controller can be tested at several levels:

| Approach | Scope | Suitable when |
| --- | --- | --- |
| Plain JUnit + Mockito | No Spring `ApplicationContext` | Only testing mapping logic / HTTP responses of the controller as a plain Java class |
| `@WebMvcTest` | Spring MVC slice, primarily selected controllers and web components | Checking binding, validation, HTTP statuses, and serialization of the web layer; **does not replace Spring Modulith module verification** |
| `@ApplicationModuleTest` + `@AutoConfigureMockMvc` | Module test per `BootstrapMode`, adding `MockMvc` | Testing real controllers and services of the module in an intentionally bounded context |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Test running a web server on a random port | Testing the full HTTP stack at application integration scope; requires matching infrastructure |

`@SpringBootTest` typically defaults its web environment to `MOCK` when a servlet stack is present: it creates a mock servlet context without **opening a real HTTP port**. `MockMvc` dispatches requests through the in-JVM MVC infrastructure rather than an external socket connection from a client.

Because `@ApplicationModuleTest` builds on Spring Boot test infrastructure, you can pair it with `@AutoConfigureMockMvc` in Spring MVC projects. However, the module's controller must be registered and all its dependencies must instantiate; `MockMvc` does not materialize missing business beans by itself.

### 4.2. Example: Controller and Service in the Same `orders` Module

Public API of the `inventory` module:

```java
// com/example/shop/inventory/StockAvailability.java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean isAvailable(String sku, int quantity);
}
```

Event belonging to the `orders` module:

```java
// com/example/shop/orders/OrderAccepted.java
package com.example.shop.orders;

public record OrderAccepted(
    String orderId, String sku, int quantity) {
}
```

Real service in the target module:

```java
// com/example/shop/orders/OrderApplicationService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final StockAvailability stock;
    private final ApplicationEventPublisher events;

    public OrderApplicationService(
            StockAvailability stock,
            ApplicationEventPublisher events) {
        this.stock = stock;
        this.events = events;
    }

    public String place(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }
        if (!stock.isAvailable(sku, quantity)) {
            throw new IllegalStateException(
                "Product not available");
        }

        // Deterministic SKU-based ID solely for easy verification in this lesson.
        String orderId = "ORD-" + sku;
        events.publishEvent(new OrderAccepted(
            orderId, sku, quantity));
        return orderId;
    }
}
```

Controller in `orders.web`:

```java
// com/example/shop/orders/web/OrderRestController.java
package com.example.shop.orders.web;

import com.example.shop.orders.OrderApplicationService;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderRestController {

    private final OrderApplicationService orders;

    public OrderRestController(OrderApplicationService orders) {
        this.orders = orders;
    }

    public record PlaceOrderRequest(
        String sku, int quantity) {
    }

    @PostMapping
    public ResponseEntity<Map<String, String>> place(
            @RequestBody PlaceOrderRequest request) {
        String id = orders.place(
            request.sku(), request.quantity());

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(Map.of("orderId", id));
    }
}
```

The controller merely accepts the request, invokes the use case, and maps the result to HTTP. Stock logic stays inside the service via `inventory`'s API. Placing the controller in `orders.web` does not make it a new module; it is an inbound adapter of `orders`.

### 4.3. Module Test Verifying HTTP with `MockMvc`

The following example uses Spring Framework 6.2+ for `@MockitoBean`. Older Spring Boot projects can use the compatible `@MockBean`.

```java
// src/test/java/com/example/shop/orders/OrdersWebModuleTest.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@ApplicationModuleTest
@AutoConfigureMockMvc
class OrdersWebModuleTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    StockAvailability stock;

    @Test
    void returns201ForAvailableProduct() throws Exception {
        given(stock.isAvailable("SKU-1", 2))
            .willReturn(true);

        mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"sku":"SKU-1","quantity":2}
                """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.orderId")
                .value("ORD-SKU-1"));
    }
}
```

What this test means:

1. `orders` is selected as the target module; `OrderApplicationService` and the `orders.web` controller are real beans when properly registered.
2. `@MockitoBean` supplies `StockAvailability` in the context without loading the real `inventory` module.
3. `@AutoConfigureMockMvc` configures MVC invocation tooling without starting an HTTP server on a real port.
4. Assertions verify the path from HTTP JSON through the controller to `orders` logic and the HTTP response.

**Assumptions:** the project has Spring MVC, and security configuration does not block the sample request. When using Spring Security, `MockMvc` may run the security filter chain and return `401`/`403` when authentication or a CSRF token is missing. In that case, configure `spring-security-test`, `@WithMockUser`, and `csrf()` according to application policy; never disable security blindly just to get a `201` status.

**Limitations:** this test does not prove real HTTP networking, TLS, reverse proxies, or out-of-JVM database/message-broker behavior. Nor does it test that `inventory`'s real implementation works.

## 5. Common Web-Layer Errors When Bootstrapping a Module

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Cannot inject `MockMvc` | Missing `@AutoConfigureMockMvc` or missing MVC test support | Check Spring MVC dependencies and test annotations |
| Endpoint returns `404` | Controller not registered, package outside module, or wrong path | Check controller bean, `@RequestMapping`, and module scope |
| Endpoint returns `401`/`403` | Spring Security filter chain is active | Use proper test authentication / CSRF support |
| Endpoint returns `415` | `Content-Type` does not match endpoint | Send `application/json` or expected media type |
| Endpoint returns `400` | Invalid JSON binding or validation | Check DTO, validation annotations, and message converters |
| Test fails before performing request | Service or controller constructor missing a bean | Mock/fake out-of-module collaborators or configure real dependencies |
| Controller present, yet fails to render JSON | Missing or mismatched message converter | Check Jackson and MVC auto-configuration |
| Have `MockMvc`, yet want to test real networking | Chose the wrong test level | Use an integration test running a server with `RANDOM_PORT` |

Tests using only `@WebMvcTest(OrderRestController.class)` can be faster, yet typically mock the service and do not verify bootstrapping the full `orders` module. To protect module boundaries, run `ApplicationModules.verify()` and matching module tests, not just web slices.

## 6. Database Layer: Repositories and Entities Differ from Ordinary Components

In Spring, data-related components are registered via several mechanisms:

- `@Entity` is JPA metadata; **it does not turn an entity into a singleton Spring bean**.
- `JpaRepository` is an interface; Spring Data creates repository proxies when repository infrastructure is enabled and the package is recognized.
- `@Repository` on a JDBC adapter is a Spring component if within scan scope and matching conditions.
- `DataSource`, `EntityManagerFactory`, and transaction managers normally come from Spring Boot auto-configuration or manual configuration.
- Flyway/Liquibase migrations, schemas, JDBC drivers, and test databases sit outside Spring Modulith's module boundary concept.

Thus, a `STANDALONE` `orders` test may skip `inventory` services while **still requiring a DataSource** used by a repository in `orders.persistence`.

### 6.1. Example Entity and Repository Belonging to `orders`

```java
// com/example/shop/orders/persistence/OrderEntity.java
package com.example.shop.orders.persistence;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String sku;
    private int quantity;

    protected OrderEntity() {
    }

    public OrderEntity(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

Repository:

```java
// com/example/shop/orders/persistence/OrderJpaRepository.java
package com.example.shop.orders.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderJpaRepository
        extends JpaRepository<OrderEntity, Long> {
}
```

These two files represent only the data portion of the example. A real application defines entity relationships, constraints, indexes, migrations, and transaction rules as appropriate. A repository interface is a **Spring Data contract**—ordinary component scanning alone does not turn it into a bean without repository infrastructure.

### 6.2. Testing a Real Database with Module Tests and Testcontainers

To test the repository, instead of mocking `OrderJpaRepository` itself, you can start a PostgreSQL test container and use explicit transactions/fixtures.

```java
// src/test/java/com/example/shop/orders/OrdersPersistenceModuleTest.java
package com.example.shop.orders;

import com.example.shop.orders.persistence.OrderEntity;
import com.example.shop.orders.persistence.OrderJpaRepository;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.transaction.annotation.Transactional;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ApplicationModuleTest
@Transactional
class OrdersPersistenceModuleTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Autowired
    OrderJpaRepository repository;

    @Autowired
    EntityManager entityManager;

    @Test
    void persistsAndReadsOrder() {
        OrderEntity stored = repository.saveAndFlush(
            new OrderEntity("SKU-1", 2));

        Long id = stored.getId();
        entityManager.clear();

        OrderEntity found = repository.findById(id)
            .orElseThrow();

        assertThat(found.getSku()).isEqualTo("SKU-1");
        assertThat(found.getQuantity()).isEqualTo(2);
    }
}
```

**Prerequisites for this example to run:** the project has Spring Data JPA, PostgreSQL driver, Testcontainers/JUnit dependencies, and a compatible container runtime; `orders` entities/repositories are detected by Spring; and the `orders` table is created by migrations or test-dedicated schema setup. The code does not generate migrations on its own.

Here:

1. `@ApplicationModuleTest` selects `orders`; you do not need to load all of `inventory` to test `orders`'s repository.
2. `@DynamicPropertySource` supplies the container's dynamically assigned JDBC URL and credentials.
3. `@Transactional` applies a transaction to the test method and normally rolls back test changes when Spring Test manages the transaction; rollback does not automatically cover work executed outside the test transaction/thread.
4. `saveAndFlush(...)` pushes the write through JPA; `entityManager.clear()` prevents reading back the same managed entity from the first-level persistence context.
5. Assertions verify a real JPA write/read path rather than merely checking that the repository bean exists.

Note: this test illustrates **`orders` persistence**. If `OrderApplicationService` or other beans in the same module require `StockAvailability` with no implementation in `STANDALONE`, you still must supply a fake/mock or select a different bootstrap mode so the context starts. `@DynamicPropertySource` does not solve missing beans from dependent modules.

### 6.3. Why `@DataJpaTest` Alone Cannot Replace Module Tests

`@DataJpaTest` is a JPA **test slice**: it focuses on entities/repositories and required persistence infrastructure, typically omitting module services and controllers. It is great for testing queries, mappings, and constraints in a narrow scope.

However, `@DataJpaTest` **does not verify application module boundaries**. When you need to know that the `orders` module bootstraps and use cases work with the real repository, `@ApplicationModuleTest` is the module-level choice; when testing a single repository in isolation, `@DataJpaTest` can be simpler.

Avoid arbitrarily combining two heavy bootstrap annotations on one test class just to get both speed and breadth. Separating tests by objective is easier to maintain.

## 7. Database Adapters and Transactions: Subtle Traps

| Scenario | Why does it matter? | How to check |
| --- | --- | --- |
| Entity scanned, yet repository missing | Entity scanning differs from repository scanning | Check Spring Data config and repository package |
| Repository bean exists, yet schema does not exist | Spring startup does not guarantee migrations/schemas succeeded in every setup | Execute real read/write statements; check Flyway/Liquibase |
| Transaction rolls back, yet event still causes side effects | Async listeners or external systems do not roll back with the test | Separate local transactions from external side effects |
| Using H2 instead of production PostgreSQL | SQL dialects/constraints can differ | Use Testcontainers when high parity is needed |
| Mocking repository in a “JPA integration” test | No real SQL executes | Keep real repository bean and prepare database |
| Test passes only when reading an entity just saved | May be reading from the first-level cache | `flush()`, `clear()`, or use a separate read transaction/path |
| Data leaks between tests | Transaction does not span async tasks or other setups | Isolate fixtures/DB updates; perform deterministic cleanup |

The effect of `@Transactional` also depends on transaction boundaries. An asynchronous event handler or logic using `REQUIRES_NEW` can commit independently of the test transaction. Therefore, never treat test rollback as a universal cleanup strategy for all integration tests.

For module tests involving database-backed event publication, consider **the transaction manager, event publication repository, and storage backend**. Excluding `DataSourceAutoConfiguration` to dodge a bootstrap error may strip away the exact infrastructure the test needs to verify.

## 8. Messaging Adapters: Distinguishing Internal Events from Message Brokers

In Spring Modulith, a domain event published via `ApplicationEventPublisher` differs fundamentally from a message sent over Kafka or RabbitMQ.

| Aspect | Spring application event | Message broker |
| --- | --- | --- |
| Publishing mechanism | `ApplicationEventPublisher.publishEvent(...)` | `KafkaTemplate`, `RabbitTemplate`, or messaging adapter API |
| Underlying transport | Inside the current `ApplicationContext` | Through an external broker system outside the JVM |
| Consumers | `@EventListener`, `@ApplicationModuleListener` in the context | Registered consumers/listener containers connected to the broker |
| Execution prerequisites | Listener bean present in context; mind transaction/async semantics | Broker, topic/queue, serialization, connection, consumer group, retries |
| Appropriate tests | `PublishedEvents`, `Scenario`, listener integration tests | Mock at port when testing internal logic; broker/test-container integration tests when testing real adapters |

Spring Modulith supports cross-module event handling and event publication management capabilities. However, **not every `ApplicationEventPublisher` event automatically turns into a Kafka message**. An adapter or externalization mechanism must be configured and registered appropriately.

### 8.1. Module Test Verifying Event Publication

Using the `OrderApplicationService.place(...)` example from the web section, we can use Spring Modulith Test's `PublishedEvents`:

```java
// src/test/java/com/example/shop/orders/OrdersEventsModuleTest.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
class OrdersEventsModuleTest {

    @Autowired
    OrderApplicationService orders;

    @MockitoBean
    StockAvailability stock;

    @Test
    void publishesOrderAccepted(PublishedEvents events) {
        given(stock.isAvailable("SKU-7", 1))
            .willReturn(true);

        orders.place("SKU-7", 1);

        assertThat(events.ofType(OrderAccepted.class))
            .anySatisfy(event -> {
                assertThat(event.orderId())
                    .isEqualTo("ORD-SKU-7");
                assertThat(event.sku()).isEqualTo("SKU-7");
                assertThat(event.quantity()).isEqualTo(1);
            });
    }
}
```

This test verifies that **the real `orders` bean publishes the event with the expected payload**. It does not require `notifications`'s listener bean to be present; nor does it require Kafka or RabbitMQ unless the application pulls a mandatory broker adapter into the context. `PublishedEvents` observes event publication within test scope; it does not assert that out-of-JVM consumers succeeded.

### 8.2. Listener in Another Module

Suppose `notifications` has a listener:

```java
// com/example/shop/notifications/OrderAcceptedListener.java
package com.example.shop.notifications;

import com.example.shop.orders.OrderAccepted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderAcceptedListener {

    private final NotificationPort notifications;

    OrderAcceptedListener(NotificationPort notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderAccepted event) {
        notifications.sendOrderAccepted(
            event.orderId(), event.sku());
    }
}
```

Here `NotificationPort` is an interface owned by `notifications`. Spring Modulith's `@ApplicationModuleListener` combines transactional and asynchronous event-listener semantics; actual execution depends on compatible transaction, executor, and event publication infrastructure configuration.

Because `OrderAcceptedListener` belongs to `notifications`, a `STANDALONE` `orders` test **should not expect this listener to be loaded**. To verify cross-module event processing, write a module test in `notifications` or an integration test containing the real listener bean in the context. Use Spring Modulith Test's `Scenario` tool to await conditions/events when needed, avoiding flaky `Thread.sleep(...)` calls for asynchronous handling.

If `notifications` depends on `orders`'s event API, a `notifications` test can select `DIRECT_DEPENDENCIES` to load the required dependent modules; the exact mode must follow the actual dependency graph. Having the listener present is not enough: add assertions verifying `NotificationPort` was invoked or notification state was updated.

## 9. Kafka/Rabbit Adapters: How to Bring Infrastructure into Module Tests?

Suppose `orders` also publishes events to Kafka. An adapter might implement a port:

```java
// com/example/shop/orders/messaging/OrderMessages.java
package com.example.shop.orders.messaging;

import com.example.shop.orders.OrderAccepted;

public interface OrderMessages {
    void publish(OrderAccepted event);
}
```

Implementation using Spring Kafka:

```java
// com/example/shop/orders/messaging/KafkaOrderMessages.java
package com.example.shop.orders.messaging;

import com.example.shop.orders.OrderAccepted;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
@Profile("kafka-integration")
class KafkaOrderMessages implements OrderMessages {

    private final KafkaTemplate<String, OrderAccepted> kafka;
    private final String topic;

    KafkaOrderMessages(
            KafkaTemplate<String, OrderAccepted> kafka,
            @Value("${orders.events.topic}") String topic) {
        this.kafka = kafka;
        this.topic = topic;
    }

    @Override
    public void publish(OrderAccepted event) {
        kafka.send(topic, event.orderId(), event);
    }
}
```

`@Profile("kafka-integration")` is an intentional way to register the adapter only when the corresponding profile is active. The `KafkaTemplate` bean depends on Kafka configuration, serializers, and matching conditions. **The code above is an example message-publishing adapter**—it does not provision a Kafka broker, schema registry, delivery guarantees, or topics by itself.

If the real `OrderApplicationService` is designed to depend on `OrderMessages`, a `STANDALONE` test without the Kafka profile enabled must provide a fake/mock `OrderMessages` to start. If the port is not needed for the use case under test, it is better not to force infrastructure adapter initialization just to test an internal rule.

### Three Ways to Test Adapters

**Tier 1 — Business logic test with a mocked port:** the `orders` test uses `@MockitoBean OrderMessages` to verify the service passes the right event to the port. Real Kafka does not run. Note: if the service never calls `OrderMessages`, verifying the port means nothing unless the port is wired into the production flow.

**Tier 2 — Adapter mapping/serialization test:** test the `KafkaOrderMessages` bean with a mocked `KafkaTemplate` or specialized test setup. Verify topic, key, and payload/serializer against the contract. This tests adapter code without proving a broker received the message.

**Tier 3 — Broker integration test:** run Kafka/RabbitMQ via Testcontainers or a controlled test service, activate the adapter profile, supply bootstrap servers/connection properties, and test real producers and consumers, retries, transactions, and serialization. The test must assert observable post-consumption effects, not merely call `send(...)`.

A consumer such as `@KafkaListener` or `@RabbitListener` runs only when the listener bean is loaded, listener infrastructure is enabled, and the broker connection succeeds. If the consumer resides in `notifications` while the test is `STANDALONE` on `orders`, do not assume the consumer appears automatically just because Kafka dependencies were added to the build.

## 10. Profiles and Properties Help Separate Adapters During Bootstrap

For the same module, configuration can be split as follows:

| Profile/condition | Desired adapter beans | Test type |
| --- | --- | --- |
| `module-test` | Fake/mock ports, real service | Logic and module boundary tests |
| `db-integration` | Real repository/DataSource, test database | Persistence tests |
| `kafka-integration` | Kafka producer/consumer adapters and test broker | Messaging integration tests |
| Production profile | Real adapters per deployment config | Running the live application |

Profile names are conventions in this example, not mandatory Spring Modulith names.

Example enabling a profile and supplying properties from a test:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@ActiveProfiles("kafka-integration")
@TestPropertySource(properties = {
    "orders.events.topic=orders-test"
})
class OrdersKafkaAdapterTest {
    // Needs broker/container, adapter, and concrete assertions.
}
```

Here `@ActiveProfiles` decides which beans satisfy `@Profile`; `@TestPropertySource` supplies the topic value. Neither **changes `BootstrapMode` by itself**, starts a Kafka broker, or guarantees the adapter already has a matching `KafkaTemplate` bean.

With Kafka/Rabbit test containers, dynamic broker addresses/ports across runs can be supplied via `@DynamicPropertySource` or `@ServiceConnection` as supported by your Spring Boot and Testcontainers versions. Never hardcode fixed localhost/port pairs that cause CI failures when no broker exists there.

## 11. Connecting Web → Database → Messaging: Avoid One Test Trying to Prove Everything

A `POST /orders` request may traverse a controller, service, repository, event publisher, and messaging adapter. Generally, split testing into layers with clear responsibilities:

```mermaid
flowchart TD
    API[HTTP / MockMvc test] --> S[orders module logic]
    S --> DB[Repository integration test]
    S --> EV[PublishedEvents test]
    EV --> LI[Listener integration test]
    LI --> MSG[Broker integration test]
    V[ApplicationModules.verify] -.-> API
    V -.-> S
    V -.-> DB
    V -.-> MSG
```

A typically valuable strategy is:

1. **Architecture tests:** catch inverted code dependencies, illegal internal package access, or boundary/named-interface violations.
2. **Module behavior tests:** use `STANDALONE` with fakes/mocks at out-of-module ports; verify logic and event payloads.
3. **Web adapter tests:** use `@AutoConfigureMockMvc` with the real controller; verify routing, DTOs, statuses, and appropriate authentication/validation.
4. **Database integration tests:** use real repositories, migrations, and a test database; verify SQL/JPA/transactions.
5. **Messaging integration tests:** use real adapters against a test broker; verify producers/consumers and completion timing.
6. **Selective end-to-end tests:** a few business flows spanning multiple adapters, without duplicating every test case across every layer.

**No single annotation turns a module test into all verification layers at once.** `@ApplicationModuleTest` picks the module boundary; `@AutoConfigureMockMvc` adds web tooling; `@DynamicPropertySource` supplies infrastructure properties; `@TestConfiguration`/`@MockitoBean` add test beans. The final result depends on how they are combined.

## 12. Auto-Configuration: Don't Randomly Disable Adapters

Spring Boot provides auto-configurations for MVC, JPA/JDBC, Kafka, and RabbitMQ. They create beans only when matching conditions hold. A module test can be affected if classpath dependencies trigger additional configurations.

Examples of relevant auto-configuration areas:

| Infrastructure | Conditions/config to investigate | When NOT to exclude? |
| --- | --- | --- |
| MVC | Web stack, servlet context, security, message converters | When testing a REST controller with `MockMvc` |
| JDBC/JPA | Driver, `spring.datasource.*`, entity/repository scan, transaction manager | When verifying repositories, transactions, or migrations |
| Kafka | `spring.kafka.*`, producer/consumer factories, listener containers, serializers | When verifying real Kafka producers/consumers |
| RabbitMQ | `spring.rabbitmq.*`, connection factory, listener containers, converters | When verifying real Rabbit adapters |
| Event publication registry | Storage backend, transactions, Modulith events config | When verifying persistence of event publications |

For pure-logic module tests, unnecessary auto-configurations can be excluded **once you understand the dependencies of context beans**. For integration tests, excluding JPA or messaging auto-configuration destroys the very layer under test.

Enable `debug=true` in test properties to inspect the Conditions Evaluation Report, or query `ConditionEvaluationReport` via Spring Boot's API to see which auto-configurations matched. This distinguishes two cases:

- **Adapter lacks a bean:** could be due to profiles, properties, module scope, or auto-configuration conditions.
- **Adapter has a bean, yet initialization fails:** could be an unready database, stopped broker, missing serializer/driver, or another dependency.

A bean from another module being absent solely due to `BootstrapMode.STANDALONE` is a **module scope** matter—do not try to fix it by enabling every auto-configuration.

## 13. When a Test Has Web, JPA, and Kafka Together, Where Do Failures Surface First?

When `@ApplicationModuleTest` bootstraps, Spring builds the context before executing `@Test`. If an adapter is selected yet lacks a dependency, the test can fail even if the test case never calls that adapter.

For example:

- `OrderRestController` requires `OrderApplicationService`, which requires `StockAvailability` from `inventory`. Under `STANDALONE`, a missing mock/fake fails the entire test class, even a test just checking a URL.
- `OrderJpaRepository` requires a database/schema, yet `spring.datasource.url` points to a nonexistent host. Context startup fails while building JPA or touching the repository; mocking HTTP collaborators will not help.
- `KafkaOrderMessages` is enabled by a profile yet lacks `KafkaTemplate` or producer configuration, failing bean creation. Disabling the Kafka profile may fit module behavior tests, yet not Kafka integration tests.
- An async listener receives an event after transaction commit, while the test finishes or rolls back before the listener runs. A “listener not invoked” failure may stem from test transactions/timing rather than module dependencies.

Therefore, the right fix is **separating test goals, controlling which beans are selected, and provisioning infrastructure at the right layer**. Never resolve errors by scanning the whole application or flipping every test to `ALL_DEPENDENCIES`.

### Quick Diagnostic Table

| Symptom | Area to inspect | Helpful action |
| --- | --- | --- |
| `MockMvc` missing from context | Web test setup | `@AutoConfigureMockMvc`, Spring MVC dependency |
| `404` despite controller in code | Component/module scope | Controller bean, package, mapping |
| `403` from `MockMvc` | Security filters/CSRF | Test authentication and CSRF support |
| `NoSuchBeanDefinitionException` for stock API | Module boundary | `STANDALONE`, mock/fake, dependency graph |
| `EntityManagerFactory` fails to create | JPA/DB | Driver, URL, migrations, entity scan |
| Repository passes with mock, real SQL fails | Test level | Use real repository and database integration |
| Kafka producer bean missing | Messaging auto-config | Profiles, factories, serializers, classpath |
| Kafka listener receives no messages | Broker and listener infra | Bean presence, topic/group, connection, polling, and timeout |
| `PublishedEvents` sees event, email not sent | Publishing vs. handling difference | Listener module, transactions, async, `NotificationPort` |
| Fails in CI, passes locally | Environment/fixtures | Profiles, properties, container availability, timeouts, cleanup |

## 14. Architectural Boundaries Are Not Automatically Protected by Runtime Tests

An MVC/JPA/Kafka test can pass even if `orders` directly accesses an implementation class in `inventory.internal` in violation of rules. Spring can instantiate beans or mocks to satisfy dependencies without making code dependencies architecturally sound.

Spring Modulith provides `ApplicationModules` to detect boundary-violating dependencies:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check evaluates the module model and dependency rules without needing `MockMvc`, a `DataSource`, or a Kafka broker to run. Conversely, `ApplicationModules.verify()` does not verify REST endpoint mappings, SQL queries, or Kafka producers.

Keep the distinctions sharp:

| Question | Appropriate test |
| --- | --- |
| Does `orders` use only valid APIs of `inventory`? | `ApplicationModules.verify()` |
| Does `OrderApplicationService` handle out-of-stock responses properly? | `@ApplicationModuleTest` with mocked `StockAvailability` |
| Does `POST /orders` return the contract JSON/status? | Module test + `@AutoConfigureMockMvc` or MVC slice |
| Does the repository read/write cleanly on PostgreSQL? | JPA integration test with a test database |
| Is `OrderAccepted` published with the expected payload? | `PublishedEvents` in a module test |
| Does the Kafka/Rabbit consumer process real messages? | Messaging integration test with real listener and broker |

## 15. Designing a CI Quality Gate for All Three Adapter Types

An effective CI pipeline has clear ordering and responsibilities. For example:

1. **Fast architecture verification:** `ApplicationModules.of(ShopApplication.class).verify()` catches invalid dependencies right before resource-heavy integration tests.
2. **Module tests:** run `@ApplicationModuleTest` in `STANDALONE` for critical use cases, mocking/faking only out-of-scope APIs; assert business outcomes and event payloads.
3. **Web tests:** verify mappings, validation, authentication, and JSON on key endpoints with `MockMvc`.
4. **Persistence tests:** run with matching schemas/migrations and test database; verify reads/writes/transactions and cleanup.
5. **Messaging tests:** run real adapters against a test broker with bounded timeouts and producer/consumer assertions; avoid depending on leftover messages from prior runs.
6. **Selected integration flows:** connect HTTP → service → database/event/broker according to business risk, without needing to run every permutation on every commit if too slow.

Notes when putting tests in CI:

- **Reproducibility:** test profiles, JDBC URLs, Kafka bootstrap servers, and test secrets must be isolated from production.
- **Isolation:** test databases, topics/queues, and consumer groups must never accidentally be shared with other environments.
- **Bounded timeouts:** for async/event processing, use condition-awaiting tools like Spring Modulith `Scenario` or an awaiting library; avoid flaky `Thread.sleep`.
- **Report failures at the right layer:** architecture errors are not fixed by changing profiles; database errors are not fixed by mocking every repository; listener failures require checking transactions and broker setup.
- **Speed:** keep module logic tests fast, reserving containers for persistence/messaging flows that genuinely need verification.
- **Observability:** on failure, preserve root-cause logs and helpful auto-configuration condition info without leaking credentials.

A trustworthy quality gate does more than count passing tests; it clarifies **which tests guard boundaries, which guard functionality, and which guard integration**.

## 16. Practice Exercise: Deciding Which Adapters Must Appear

Consider the shop application with `orders`, `inventory`, and `notifications`. `orders` contains `OrderApplicationService`, `OrderRestController`, and `OrderJpaRepository`; `notifications` contains `OrderAcceptedListener`; a Kafka adapter sits in `orders.messaging` and activates only under the `kafka-integration` profile.

Examine each scenario and choose a sensible test setup:

| Goal | Reasonable test organization |
| --- | --- |
| Verify `OrderApplicationService` rejects negative quantities | Service/module test, no HTTP request or Kafka needed; satisfy dependencies so context starts |
| Verify JSON and status of `POST /orders` | `@ApplicationModuleTest` + `@AutoConfigureMockMvc`, mock `StockAvailability`, configure security appropriately |
| Verify `orders` repository SQL | Appropriate `@ApplicationModuleTest` or `@DataJpaTest`, real entity/repository, PostgreSQL test DB and migrations |
| Verify `OrderAccepted` was published | `PublishedEvents` on the real service |
| Verify `notifications` handles `OrderAccepted` | Test in `notifications` or integration test loading the real listener, asserting state/port calls |
| Verify Kafka producer/consumer | Activate the matching adapter profile, configure test broker, and await bounded outcome |
| Prevent `orders` from calling `inventory.internal` | `ApplicationModules.verify()` with declared module rules |

### Self-Check Questions

1. Does `@ApplicationModuleTest` in `STANDALONE` automatically exclude controllers, repositories, and messaging adapters located inside `orders` itself?
2. Does `@AutoConfigureMockMvc` cause the application to open a real HTTP port?
3. Why can an endpoint return `403` in `MockMvc` even when the JSON body and controller are valid?
4. Is a `JpaRepository` interface registered via ordinary component scanning like `@Service`?
5. If `OrderJpaRepository` is mocked, do test results prove SQL works on PostgreSQL?
6. Does `@Transactional` on a test guarantee that all async listeners or broker-published messages roll back?
7. Is `PublishedEvents` enough to conclude that `notifications`'s listener sent an email or a Kafka consumer read the message?
8. Why is having a `KafkaTemplate` bean insufficient to prove a Kafka broker is connected cleanly and consumers are working?
9. When you want to test `orders` with the real `inventory`, which mode may fit and what else must be prepared?
10. If HTTP, JPA, and Kafka integration tests all pass, why is `ApplicationModules.verify()` still needed?

**Suggested answers:** (1) not automatically; adapters belonging to the module can be registered when conditions match; (2) no, `MockMvc` runs inside the JVM; (3) security/CSRF filters may reject the request; (4) no, Spring Data registers repository proxies via its own mechanism; (5) no; (6) no, async tasks and external transactions can commit independently; (7) no, it only proves the event was published; (8) the bean can exist even if the broker or listener is misconfigured; (9) `DIRECT_DEPENDENCIES` if it is a direct dependency, along with real beans/infrastructure/fixtures; (10) runtime tests do not verify all static inter-module dependencies.

## 17. Pre-Completion Checklist for a Module Test with Adapters

- [ ] Identified the right **target module** and `BootstrapMode`.
- [ ] Identified which controllers, repositories, producers, and consumers are **real beans** created in the context.
- [ ] Mocked/faked only collaborators genuinely outside the test goal; avoided mocking the target module's own logic.
- [ ] Web tests include proper status, body, validation, and security assertions; did not confuse `MockMvc` with a real HTTP server.
- [ ] Persistence tests use real repositories with clear schema/fixtures/transactions/cleanup when the database is the target.
- [ ] Event tests distinguish **event published** from **listener/broker processed**.
- [ ] Messaging tests use real broker/serializer/topic/consumer setup when integration is the target.
- [ ] When context fails before assertions, traced missing beans, profiles, properties, and auto-configuration.
- [ ] Running `ApplicationModules.verify()` independently to prevent cross-boundary dependency violations.
- [ ] CI runs test layers with reproducible environments, bounded timeouts, and no production infrastructure.

**Takeaway:** **`@ApplicationModuleTest` selects the module**, **Spring Boot and application configuration determine which adapters/infrastructure become beans**, and **test assertions determine what is actually verified**. Web, database, and messaging should be tested at tiers matching each adapter's risks; `ApplicationModules.verify()` adds architectural protection that runtime tests cannot replace.
