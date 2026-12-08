# Composing Components at the Composition Root and Lifecycle Management

In the **Dependency Organization and Application Composition** chapter, this lesson explains where components are connected into a runnable application and how the lifecycles of those objects are managed. For the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, the goal is organizing software with layered architecture: presentation, application, business, and data access layers each have distinct responsibilities and must be wired according to a consistent dependency graph.

A class can be well-designed, yet the application remains hard to change if it creates dependencies itself with `new`, looks up objects via a service locator, or manages connections and threads itself. When object creation is scattered across the codebase, swapping implementations, configuring per environment, and testing become difficult. The **composition root** is the place responsible for assembling the application's object graph. There, concrete implementations are chosen, dependencies are passed to consumers, and lifecycles are handed to an appropriate management mechanism.

After this lesson, you will be able to:

- Explain the composition root and its role in layered architecture.
- Recognize the dependency graph and determine where components should be created, configured, and connected.
- Use constructor injection and Spring configuration to compose an application.
- Choose suitable scopes and lifecycles for services, adapters, and shared resources.
- Manage initialization, resource closing, and avoid bugs caused by mutable singletons or circular dependencies.
- Test wiring configuration without forcing unit tests to boot the entire application.

## 1. From Individual Classes to a Composed Application

A layered application typically has many collaborating components. For example, an order placement request flows from controller to application service, through a storage contract, to a JPA adapter:

~~~mermaid
flowchart TD
    C[OrderController] --> U[PlaceOrderService]
    U --> P[OrderRepository port]
    P --> A[JpaOrderRepository adapter]
    A --> D[(Database)]
~~~

The diagram depicts usage relationships. However, when the program starts, who creates `OrderController`, who supplies `PlaceOrderService`, which implementation satisfies `OrderRepository`, and where does database configuration come from? Decisions about creating and connecting these objects belong to **composition** — component assembly.

The dependency graph is the set of objects and relationships an object needs to carry out its responsibilities. If `OrderController` needs `PlaceOrder`, and `PlaceOrderService` needs `OrderRepository`, the graph looks like:

~~~text
OrderController
    -> PlaceOrder
        -> OrderRepository
            -> JpaOrderRepository
                -> DataSource
~~~

An application can have hundreds or thousands of beans, yet business classes should not decide how to construct all dependencies they use. They declare their needs via constructors or an appropriate contract; the composition mechanism is responsible for supplying concrete objects.

## 2. What Is a Composition Root?

A composition root is the point or codebase region at the application startup boundary where components are created and connected into a complete dependency graph. It is the right place to decide:

- Which concrete implementation to use for an interface or port.
- How to supply configuration, endpoints, connection details, and environment values.
- Creating shared objects and selecting their scopes/lifecycles.
- Enabling or swapping adapters based on environment or deployment mode.
- Connecting frameworks, logging, metrics, schedulers, and application-wide resources.

In a plain Java program, the composition root can be `main` or a bootstrap class instantiating objects via constructors. With Spring Boot, the composition root is formed by the startup class, `@Configuration` classes, `@Bean` methods, component scanning, and auto-configuration. There does not have to be just a single configuration file; what is needed is an easily identifiable region responsible for wiring the application.

Plain Java example:

~~~java
public final class Application {
    public static void main(String[] args) {
        var dataSource = createDataSourceFromEnvironment();
        var orderRepository = new JdbcOrderRepository(dataSource);
        var placeOrder = new PlaceOrderService(orderRepository);
        var controller = new OrderController(placeOrder);

        var server = new HttpServerAdapter(controller);
        server.start();
    }
}
~~~

This is illustrative code in which helper functions and adapter types are abbreviated. The key point is that `Application` knows concrete implementation classes and connects them. `PlaceOrderService` does not create `JdbcOrderRepository` itself; `OrderController` does not create `PlaceOrderService` itself. Thus, wiring decisions stay concentrated at the application boundary.

The composition root typically depends on more concrete details than business modules. This is normal: its job is precisely connecting those details. Inner layers preserve proper contracts and dependency directions so they are not pulled into frameworks or storage mechanisms.

## 3. Constructor Injection Makes Dependencies Explicit

An object should declare required dependencies via its constructor. This clarifies the preconditions for the object to operate, ensures it is constructed in a valid state, and makes dependencies easy to swap in tests.

~~~java
public interface OrderRepository {
    void save(Order order);
}

public interface PlaceOrder {
    OrderReceipt execute(PlaceOrderCommand command);
}

public final class PlaceOrderService implements PlaceOrder {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public OrderReceipt execute(PlaceOrderCommand command) {
        var order = Order.create(command);
        orders.save(order);
        return new OrderReceipt(order.id());
    }
}
~~~

In the example, `PlaceOrderService` declares that it needs `OrderRepository`. It does not know whether the repository is implemented with JDBC, JPA, or a test fake. The dependency is `final`, so it cannot be arbitrarily replaced after the object is constructed.

`Order`, `PlaceOrderCommand`, and `OrderReceipt` types represent the application's model. The example focuses on how dependencies are injected rather than describing complete ordering rules.

### Why Is Constructor Injection Usually the Default Choice?

- **Explicit dependencies:** looking at the constructor reveals what the object needs.
- **Valid state:** the object cannot be instantiated missing required dependencies without deliberately supplying values.
- **Easy to test:** tests can pass fakes or mocks directly.
- **Immutability:** dependencies can be held in `final` fields.
- **Detecting overloaded design:** a constructor with too many parameters is often a sign the class is taking on too many responsibilities or needs meaningful dependency grouping.

Field injection obscures dependencies and makes instantiating objects outside a container inconvenient. Setter injection is better suited for genuinely optional dependencies or ones needing changes after creation, yet should not be used for required dependencies just to avoid declaring constructors.

## 4. Composing with Spring Boot

The Spring IoC container manages beans and resolves dependencies based on bean definitions. A startup class typically carries `@SpringBootApplication`, which includes configuration, auto-configuration, and component scanning across selected packages.

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
~~~

Spring discovers registered components and creates beans following the dependency graph. Stereotypes like `@Service`, `@Repository`, `@Component`, and `@RestController` can be used on suitable classes. Configuration classes use `@Configuration` and `@Bean` to explicitly register components requiring explicit construction, especially when implementation classes live in external libraries or need parameterized instantiation.

Example configuring a storage port:

~~~java
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderConfiguration {

    @Bean
    OrderRepository orderRepository(DataSource dataSource) {
        return new JdbcOrderRepository(dataSource);
    }

    @Bean
    PlaceOrder placeOrder(OrderRepository orderRepository) {
        return new PlaceOrderService(orderRepository);
    }
}
~~~

Here, `OrderConfiguration` is part of the composition root. It selects `JdbcOrderRepository` to implement `OrderRepository` and creates `PlaceOrderService`. Spring can also create `DataSource` automatically from configuration if the matching dependencies and properties are present.

In a project using component scanning, `PlaceOrderService` can be annotated `@Service` and `JdbcOrderRepository` annotated `@Repository`; in that case, there is no need to re-declare them with `@Bean`. Choose one consistent registration style per bean to avoid creating duplicate beans for the same role or causing injection ambiguity.

### When Multiple Implementations Exist

If both `JdbcOrderRepository` and `JpaOrderRepository` exist, Spring needs to know which implementation is chosen for an injection point. `@Primary`, `@Qualifier`, profiles, or conditional configuration can be used. For example:

~~~java
@Configuration
class PersistenceConfiguration {

    @Bean
    @Primary
    OrderRepository orderRepository(JpaOrderRepository repository) {
        return repository;
    }
}
~~~

`@Primary` picks the preferred bean when multiple candidates match. `@Qualifier` is useful when a consumer needs to specify a bean by name or qualifier. Profiles and conditional configuration suit swapping adapters per environment, yet that selection should be expressed at the composition root. Do not place `if (environment == "production")` branches inside business services to select repositories themselves.

## 5. Environment Configuration and the Dependency Graph

The composition root is also where external configuration meets components. Database URLs, pool sizes, timeouts, external service endpoints, and adapter toggle flags should come from environment configuration or a secret manager per operational policy.

With Spring Boot, related configuration can be grouped into a `@ConfigurationProperties` type instead of reading environment variables scattered across services:

~~~java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders.client")
public record OrdersClientProperties(
        String baseUrl,
        Duration connectTimeout,
        Duration readTimeout
) {}
~~~

~~~yaml
orders:
  client:
    base-url: https://orders.internal
    connect-timeout: 2s
    read-timeout: 5s
~~~

The application needs to register properties via `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties` as appropriate. This example illustrates configuration structure; production values should be supplied via secure configuration systems, and passwords or tokens should never be committed to the repository.

Validate required configuration immediately at startup. If an endpoint or credential is missing, the application should fail fast with a message clear enough for operations to fix the configuration. Avoid letting a service start successfully only to discover missing configuration when the first request arrives.

Profiles such as `dev`, `test`, or `prod` can select different configurations and adapters. However, profiles should not become a mechanism for hiding completely different architectures nobody understands. Limit differences to reasonable deployment decisions, such as a local database versus a shared database, or a real email-sending adapter versus a stub adapter.

## 6. Bean Scopes and Lifecycles in Spring

Creating objects correctly is not enough; you must determine how long objects live and who is responsible for destroying them. Scope determines how the container creates and shares instances.

| Scope | Lifespan | Usage Examples and Notes |
|---|---|---|
| `singleton` | One instance per bean definition within one Spring container | Stateless services, repositories, shared adapters. Must be safe when invoked concurrently by multiple threads. |
| `prototype` | Container creates a new instance each time the bean is requested | Objects holding per-operation state; container does not fully manage destruction steps after handing the instance to the consumer. |
| `request` | One instance for the lifecycle of an HTTP request | Contexts or components genuinely bound to a web request. Unsuitable as a default for schedulers or batch jobs. |
| `session` | One instance per HTTP session | User-session-scoped data; requires considering memory, distribution, and state suitability. |

Spring uses singleton scope by default. This does not mean the object is a JVM-wide singleton; it is one instance per bean definition within each container. When an application has multiple processes or containers, each container holds its own instance.

### Singletons Must Be Safe for Concurrent Requests

A singleton service should usually be stateless: per-call data lives in local variables or immutable input objects, not stored in shared mutable fields.

~~~java
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
class TaxCalculator {
    BigDecimal calculate(Order order) {
        var rate = resolveRate(order.region());
        return order.subtotal().multiply(rate);
    }
}
~~~

In this example, `rate` is a local variable so each invocation has its own value. Conversely, if a service stores `currentOrder` in an instance field and mutates it per request, two threads can overwrite each other's data. Do not store request data, current actor, or intermediate results in fields of singleton beans.

### Prototype Injected into a Singleton

If a prototype bean is injected directly into a singleton, that dependency is typically resolved when the singleton is created and the same instance is retained. To obtain a fresh instance each time it is needed, use `ObjectProvider`, `Provider`, or an injected factory:

~~~java
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.config.ConfigurableBeanFactory;
import org.springframework.context.annotation.Scope;
import org.springframework.stereotype.Component;

@Component
class ReportCoordinator {
    private final ObjectProvider<ReportJob> jobs;

    ReportCoordinator(ObjectProvider<ReportJob> jobs) {
        this.jobs = jobs;
    }

    void createReport() {
        var job = jobs.getObject();
        job.run();
    }
}

@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
class ReportJob {
    void run() {
        // Executes a single report generation.
    }
}
~~~

The container creates a new `ReportJob` on each `getObject()` call. However, for prototype beans, Spring does not automatically invoke full destruction callbacks after handing the instance to the consumer. If the object must close resources, the consumer or factory must have explicit ownership and cleanup rules. Do not use prototype scope merely to avoid managing state; stateless design is usually simpler.

### Request Scope and Background Tasks

Request-scoped beans only have a valid context while handling a web request. If a singleton or scheduled job needs request-derived data, pass required values as an explicit command/context. Do not let background jobs implicitly depend on `HttpServletRequest`, sessions, or request-scoped beans.

## 7. Initialization and Resource Release

Some beans hold only pure logic, whereas data adapters, HTTP clients, schedulers, executors, or message consumers may own resources that must be closed properly. Lifecycles typically have these stages:

1. Construct the object and inject dependencies.
2. Execute initialization steps once dependencies are ready.
3. Bean serves the application within its chosen scope.
4. When the container shuts down, execute destruction callbacks and release resources owned by the bean.

With Spring beans, `@PostConstruct` can be used for initialization and `@PreDestroy` for cleanup:

~~~java
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
class MessageConsumer {
    private final BrokerClient client;

    MessageConsumer(BrokerClient client) {
        this.client = client;
    }

    @PostConstruct
    void start() {
        client.connectAndSubscribe();
    }

    @PreDestroy
    void stop() {
        client.close();
    }
}
~~~

The example assumes `BrokerClient` provides the corresponding methods and this bean owns the connection lifecycle. If the client is shared and managed by another bean, it should not be closed from the consumer. Each resource needs one clear owner to avoid double-closing or closing while another component is still using it.

For objects created with `@Bean`, you can declare `destroyMethod` or let Spring infer closing methods like `close`/`shutdown` in supported cases:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ClientConfiguration {
    @Bean(destroyMethod = "close")
    ExternalClient externalClient(ClientProperties properties) {
        return new ExternalClient(properties.endpoint());
    }
}
~~~

For short-lived resources like `InputStream`, `ResultSet`, or file handles within a single method, `try-with-resources` is usually better suited than bean lifecycle callbacks. Do not hold a short-lived resource inside a singleton if each invocation can open and close it itself.

### Do Not Make Application Startup Depend on Unnecessarily Long Tasks

`@PostConstruct` should be reserved for fast initialization needed for the bean to become ready. Do not place a multi-million-row import process or long synchronous task inside this callback, because it slows startup and makes retries/observability hard. Long background tasks should be coordinated by jobs or runners with dedicated state, logging, checkpoints, and error policies.

If a service must verify external dependencies at startup, consider appropriate health checks and readiness policies. Do not silently ignore required connection failures and let the application accept traffic while unable to serve.

## 8. Common Design Mistakes When Wiring Dependencies

### Instantiating Dependencies Inside Services

~~~java
class PlaceOrderService {
    private final OrderRepository orders = new JdbcOrderRepository(
            DataSourceFactory.fromEnvironment());
}
~~~

The service chooses storage technology and opens connections itself. This mixes application logic with infrastructure configuration, is hard to swap, and leaves resource management unclear. Pass `OrderRepository` into the constructor and construct the adapter at the composition root.

### Service Locator Hiding Dependencies

~~~java
class PlaceOrderService {
    OrderRepository repository() {
        return ApplicationContextHolder.getBean(OrderRepository.class);
    }
}
~~~

Source code does not reveal what the service needs; dependencies are fetched implicitly at runtime. This forces tests to set up a container and prevents reading the constructor from showing operating preconditions. Use direct injection or an explicit factory if creating dependencies is genuinely part of the use case.

### Circular Dependencies

If `OrderService` needs `CustomerService` and `CustomerService` in turn needs `OrderService`, the graph has a cycle. Spring may report startup failures, or lazy/proxy mechanisms may mask the issue. Cycles usually indicate misplaced responsibilities or two components coupled too tightly. Split smaller contracts, lift orchestration into an application service, or place shared rules into an appropriate model.

Do not resolve circular dependencies by mechanically adding `@Lazy`. Lazy can be useful for intentional initialization boundaries, yet it does not fix broken responsibility relationships.

### A Configuration Class Becomes a Home for Business Logic

Configuration should construct and wire beans, not calculate order prices, decide approval permissions, or enforce domain rules. If business logic sits inside `@Bean` methods, it becomes hard to test through proper contracts and gets tied to application startup time.

### Inappropriate Scopes

Putting per-request mutable data in a singleton can cause race conditions. Using request scope for components invoked by a scheduler can fail due to no active scope. Using prototype without closing resources can cause leaks. Choose scopes according to actual data lifecycles and resource ownership responsibilities.

## 9. Testing the Composition Root and Dependency Graph

Testing class behavior should be separated from testing application wiring:

| Scope | What to Verify | How to Test |
|---|---|---|
| Service unit test | Application logic works with dependency contracts | Instantiate service directly, pass fake repository, verify outcome. |
| Configuration test | Correct beans are registered and dependencies resolve | Use a small Spring test context to check beans of needed configurations. |
| Context smoke test | Application starts with target configuration set | Use `@SpringBootTest` or an appropriate context runner supplying test config. |
| Profile/conditional test | Environment selects the right adapter | Verify the bean created for the corresponding profile or property. |
| Lifecycle test | Resources initialize and close properly | Use a fake client recording init/destroy callbacks when the context closes. |
| Architecture test | Dependency direction is not violated | Verify controllers do not depend on persistence adapters or business modules do not import Spring Web. |

There is no need to boot the entire Spring context for every unit test. Pure service tests are usually faster and require only fake dependencies. Conversely, certain errors appear only at the composition root—such as missing beans, multiple beans of the same type without qualifiers, wrong component scan packages, or misconfigured profiles—which require context tests to catch.

For Spring-managed resources, verify that closing the context invokes destruction callbacks when appropriate. For prototypes, test the cleanup policy owned by the consumer because the container does not complete destruction lifecycles of handed-out instances itself.

## 10. Process for Designing a Composition Root

When composing a layered application, you can follow this sequence:

1. Identify entry points: HTTP server, worker, CLI, batch, or test harness.
2. Identify contracts each adapter needs to invoke and dependencies required by use cases.
3. Choose implementations for each port, such as JPA repository, JDBC adapter, or test fake.
4. Group configuration by responsibility and obtain values from appropriate configuration sources.
5. Choose scopes and determine who owns and who closes each resource.
6. Register beans in bootstrap/configuration, preferring constructor injection.
7. Verify the dependency graph contains no unintended cycles and does not leak lower-layer details.
8. Write unit tests for behavior and context tests for wiring, profiles, and lifecycles.

The composition root can differ between a web application and a worker. One Spring Boot system might have a single context holding both controllers and schedulers; another deployment might use two entry points or two profiles to register only necessary adapters. Choose an organization matching actual deployment, without forcing every application into a single bootstrap template.

## 11. Design Self-Review

When reviewing a change to dependencies or lifecycles, ask yourself:

1. Are required dependencies declared explicitly in constructors?
2. Where is the composition root responsible for selecting and creating concrete implementations?
3. Does any business class instantiate JDBC/JPA clients itself, read environment variables, or access a service locator?
4. Do beans have scopes matching data lifecycles and thread concurrency?
5. Do any singletons hold per-request mutable state?
6. Where are resources created, who owns them, and who is responsible for closing them?
7. Are there circular dependencies or profile configurations preventing beans from registering properly?
8. Are there unit tests for behavior and context tests for critical wiring?

If a component must know how to create or locate other components to work, examine whether wiring can move back to the composition root. If a bean holds resources, determine lifecycle and ownership before choosing callbacks. If the graph has cycles, review responsibilities and dependency directions before adding lazy mechanisms.

## Conclusion

The composition root is where the application selects implementations, supplies configuration, and connects dependencies into a runnable graph. In Spring, this region typically consists of bootstrap and bean configurations; business classes declare needs via constructors and do not look up or create infrastructure dependencies themselves. Scopes must fit data lifecycles, singletons must be concurrency-safe, and resources must have an owner responsible for initialization and closing. Combining a clear composition root, constructor injection, and configuration testing makes a layered application easy to swap, easy to test, and reliable to operate.
