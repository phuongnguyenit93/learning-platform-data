# Dependency Injection: Describing Dependencies and How the Container Builds the Object Graph

A Spring application typically consists of many collaborating objects: controllers receiving requests, services handling business logic, repositories accessing data, and clients calling external services. If each class created the objects it needed using the `new` keyword, the source code would have to know how to instantiate, configure, and connect every component. When the creation of one dependency changes, many classes may need to be modified.

Dependency Injection (DI) solves this problem by letting an external component supply dependencies to an object. In Spring, that component is the **IoC container**, typically accessed through `ApplicationContext`. Developers declare which objects are managed by the container and which dependencies they need; Spring reads the bean definitions, resolves dependencies, and builds the object graph.

This is an example of declarative programming: a class describes what it needs through its constructor or bean configuration, while the container is responsible for finding and providing matching objects. The business class focuses on its work instead of orchestrating the entire object creation process.

## 1. From Manual Object Creation to Dependency Injection

Suppose an order service needs a repository to read orders and a payment gateway to process payments.

With manual dependency creation:

~~~java
public class OrderService {
    private final OrderRepository repository;
    private final PaymentGateway paymentGateway;

    public OrderService() {
        this.repository = new JdbcOrderRepository();
        this.paymentGateway = new HttpPaymentGateway();
    }
}
~~~

The `OrderService` class decides the concrete implementations. That creates several constraints:

- Hard to replace `JdbcOrderRepository` with an in-memory implementation during testing.
- Hard to choose a different payment gateway per environment.
- The business class must know how to create and configure the HTTP client.
- Resource management, configuration, and lifecycle are scattered.

With constructor DI:

~~~java
public class OrderService {
    private final OrderRepository repository;
    private final PaymentGateway paymentGateway;

    public OrderService(
            OrderRepository repository,
            PaymentGateway paymentGateway) {
        this.repository = repository;
        this.paymentGateway = paymentGateway;
    }
}
~~~

`OrderService` only declares the two dependencies it needs. Another component creates the appropriate objects and passes them into the constructor.

In a Spring application, the container can perform this automatically when `OrderService` is registered as a bean and its dependencies are also registered.

## 2. How Are IoC and DI Related?

**Inversion of Control (IoC)** is the principle of transferring control over part of the lifecycle or integration flow from application classes to a framework or container.

**Dependency Injection** is a technique for implementing IoC: an object receives its dependencies from outside instead of looking them up or creating them itself.

You can distinguish them as follows:

| Concept | Question Answered |
|---|---|
| IoC | Who controls creating, wiring, or invoking components? |
| DI | How are dependencies supplied to an object? |
| IoC container | Which component manages bean definitions, creates beans, and wires dependencies? |
| Bean | An object instantiated and managed by the Spring container according to application configuration |

DI is not a separate kind of container. It is the way the container supplies dependencies to beans.

Spring also applies IoC at other points, such as when the framework invokes a controller on an HTTP request, invokes lifecycle callbacks, or coordinates transactions through proxies. DI is a key part of that model.

## 3. Beans and ApplicationContext

In Spring, a **bean** is an object instantiated, configured, and managed by the IoC container. `ApplicationContext` is a type of IoC container that provides additional capabilities such as resource management, events, and internationalization integration.

An application can declare beans via:

- Component scanning with stereotype annotations.
- Methods annotated with `@Bean` in `@Configuration` classes.
- XML configuration in legacy applications or modules.
- Configuration imported or registered by frameworks and libraries.
- Auto-configuration in Spring Boot.

Spring builds beans from these definitions. An object created with `new` in application code does not automatically become a bean; the container does not automatically know about it unless it is registered or brought under management via an appropriate mechanism.

### 3.1. Component Scanning

Commonly used annotations:

| Annotation | Typical Role |
|---|---|
| `@Component` | General Spring component |
| `@Service` | Business logic component |
| `@Repository` | Data access component |
| `@Controller` | MVC controller |
| `@RestController` | Controller returning REST-style responses |
| `@Configuration` | Class declaring beans using `@Bean` methods |

Example:

~~~java
import org.springframework.stereotype.Repository;
import org.springframework.stereotype.Service;

@Repository
class JdbcOrderRepository implements OrderRepository {
    // Data operation implementation.
}

@Service
class OrderService {
    private final OrderRepository repository;
    private final PaymentGateway paymentGateway;

    OrderService(
            OrderRepository repository,
            PaymentGateway paymentGateway) {
        this.repository = repository;
        this.paymentGateway = paymentGateway;
    }
}
~~~

When component scanning discovers matching classes, Spring registers bean definitions for them. When the container creates `OrderService`, it finds beans matching the two constructor parameters and passes those objects in.

Spring Boot typically places the class annotated with `@SpringBootApplication` in the root package. Component scanning by default scans that package and its subpackages. If a component lies outside the scan area, you must configure scanning or register the bean another way.

### 3.2. Stereotypes Express Roles

`@Service` and `@Repository` are stereotypes based on `@Component`. They help readers recognize a class's responsibility and let Spring apply appropriate integration behaviors.

For example, `@Repository` can also participate in translating certain data-access exceptions into Spring's consistent exception hierarchy when persistence exception translation is configured.

Do not attach an annotation merely to get a class scanned. Choose the stereotype that accurately reflects the component's responsibility.

## 4. Constructor Injection

Constructor injection passes dependencies through constructor parameters:

~~~java
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    private final OrderRepository orderRepository;
    private final PaymentGateway paymentGateway;

    public CheckoutService(
            OrderRepository orderRepository,
            PaymentGateway paymentGateway) {
        this.orderRepository = orderRepository;
        this.paymentGateway = paymentGateway;
    }
}
~~~

If a bean has only one constructor, Spring can use that constructor without `@Autowired`. When multiple constructors exist, you must indicate which constructor the container should use according to Spring's rules, usually with `@Autowired` or a suitable factory configuration.

### 4.1. Why Is Constructor Injection Usually Preferred?

- Dependencies are exposed publicly in the class's instantiation API.
- The object cannot be validly created without required dependencies.
- Fields can be declared `final`.
- The object is easy to test by passing mocks or fakes.
- Reflection is not needed to assign private fields after instantiation.
- Reduces partially initialized states.

Example of a unit test without starting Spring:

~~~java
OrderRepository repository = new InMemoryOrderRepository();
PaymentGateway gateway = new FakePaymentGateway();

CheckoutService service = new CheckoutService(repository, gateway);
~~~

The class is tested like an ordinary Java object. This helps separate business logic tests from container integration tests.

### 4.2. Setter Injection

Setter injection passes dependencies through setters:

~~~java
@Component
class ReportService {
    private ReportExporter exporter;

    @Autowired
    public void setExporter(ReportExporter exporter) {
        this.exporter = exporter;
    }
}
~~~

This approach can suit optional dependencies or dependencies that may change after bean creation. However, the object can exist in an incompletely set-up state if the setter has not been called, or it could be mutated unintentionally.

For required dependencies, constructor injection usually expresses a clearer contract.

### 4.3. Field Injection

Spring can inject directly into fields:

~~~java
@Component
class ReportService {
    @Autowired
    private ReportExporter exporter;
}
~~~

Field injection is concise, but has several drawbacks:

- Dependencies are hidden from the constructor.
- Hard to instantiate the object standalone in unit tests.
- Dependency fields cannot normally be declared `final`.
- The object is only ready after the container injects fields.

Therefore, constructor injection is typically the default choice for required dependencies.

## 5. How Does Spring Resolve Dependencies by Type?

When injecting a parameter, Spring looks for bean candidates compatible with the required type. For example, if a constructor takes `OrderRepository`, the container looks for beans assignable to `OrderRepository`.

If there is only one matching bean, selection is straightforward. If multiple beans share the same type, Spring needs more information to choose.

### 5.1. Multiple Implementations for the Same Interface

Suppose there are two payment gateways:

~~~java
@Component
class CardPaymentGateway implements PaymentGateway {
    // Card payment.
}

@Component
class BankTransferGateway implements PaymentGateway {
    // Bank transfer payment.
}
~~~

If a constructor requires `PaymentGateway`, the container has two candidates. Spring may fail with an error indicating it cannot determine a unique bean (`NoUniqueBeanDefinitionException`) if there is no selection rule.

### 5.2. Using @Qualifier

Candidates can be marked with a qualifier:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;

@Component
@Qualifier("card")
class CardPaymentGateway implements PaymentGateway {
    // ...
}

@Component
@Qualifier("bank-transfer")
class BankTransferGateway implements PaymentGateway {
    // ...
}
~~~

When injecting:

~~~java
@Service
class CheckoutService {
    private final PaymentGateway paymentGateway;

    CheckoutService(
            @Qualifier("card") PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }
}
~~~

`@Qualifier` narrows the set of bean candidates using a label or matching metadata. It is useful when an interface has multiple implementations and the consuming class needs to select a specific one explicitly.

### 5.3. Using @Primary

If one implementation is the default choice, you can mark it:

~~~java
@Component
@Primary
class CardPaymentGateway implements PaymentGateway {
    // ...
}
~~~

When multiple candidates share the same type, the `@Primary` bean is preferred when an injection point needs a single bean. An explicit `@Qualifier` can still select a candidate by qualifier.

Do not use `@Primary` to hide a design with multiple implementations that lacks a clear selection rule. If each use case needs a different type, qualifiers or a dedicated factory are usually easier to understand.

If a class needs to work with all implementations, it can inject a collection:

~~~java
@Component
class PaymentRouter {
    private final List<PaymentGateway> gateways;

    PaymentRouter(List<PaymentGateway> gateways) {
        this.gateways = List.copyOf(gateways);
    }
}
~~~

Spring can provide a list of beans compatible with the element type. When you need to identify each implementation, you can inject a `Map` with bean names as keys. If ordering in the collection matters, declare and test the order using mechanisms like `@Order` or `Ordered` rather than relying on package scan order.

## 6. Declaring Beans with @Configuration and @Bean

Component scanning works well when classes can carry stereotypes themselves. However, many objects do not belong to the application's source code—such as `HttpClient`, `DataSource`, or third-party libraries—and cannot be directly annotated with `@Component`.

Spring lets you register them using `@Bean` methods:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class HttpClientConfiguration {
    @Bean
    HttpClient paymentHttpClient() {
        return HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
    }
}
~~~

A method annotated with `@Bean` returns an object that Spring will register and manage according to the corresponding bean definition.
`HttpClient` has been part of the JDK since Java 11; on older Java versions, the application needs a different HTTP client and a corresponding bean configuration.

A `@Bean` method can receive dependencies through its parameters:

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway(HttpClient paymentHttpClient) {
        return new HttpPaymentGateway(paymentHttpClient);
    }
}
~~~

Spring finds a matching `HttpClient` bean, invokes the factory method, and registers the resulting `PaymentGateway`. The dependency relationship is expressed in the method signature; the author does not need to look up the bean manually from `ApplicationContext`.

### 6.1. When to Use @Component vs. @Bean?

| Situation | Typical Approach |
|---|---|
| Application-owned class with a clear role | `@Component`, `@Service`, `@Repository` |
| Need to configure how third-party objects are created | `@Configuration` and `@Bean` |
| Need to create a bean based on parameters or configuration logic | `@Bean` factory method |
| Need to vary beans by profile | `@Profile` on component or bean definition |
| Need to integrate libraries or configuration modules | `@Import` or appropriate auto-configuration mechanisms |

You do not need to put `@Component` on every class. An object can be created by a factory method and still be a Spring-managed bean.

### 6.2. Declaring Dependencies via @Bean Parameters

Dependencies of a factory method should be declared in its parameter list:

~~~java
@Bean
PaymentGateway paymentGateway(
        HttpClient paymentHttpClient,
        PaymentProperties properties) {
    return new HttpPaymentGateway(
        paymentHttpClient,
        properties.endpoint(),
        properties.timeout()
    );
}
~~~

The container resolves the parameters before calling the method. This makes dependencies clear and helps Spring build the proper instantiation order.

## 7. Typed Configuration with @ConfigurationProperties

Configuration data can also be represented as a typed bean instead of reading individual environment properties scattered across business classes.

Example with Spring Boot and Java 17 or later:

~~~java
import java.net.URI;
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "payment")
public record PaymentProperties(
    URI endpoint,
    Duration timeout
) {}
~~~

`application.yaml` file:

~~~yaml
payment:
  endpoint: https://payments.example.test
  timeout: 3s
~~~

Configuration properties can be registered with `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(PaymentProperties.class)` in a configuration class.

Then inject `PaymentProperties` into a service or factory method:

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway(
            HttpClient paymentHttpClient,
            PaymentProperties properties) {
        return new HttpPaymentGateway(
            paymentHttpClient,
            properties.endpoint(),
            properties.timeout()
        );
    }
}
~~~

A properties bean groups related values into an explicit type. Validation can be added to configuration using Bean Validation if the application includes the corresponding dependencies.

## 8. The Container Builds the Object Graph

A Spring application does not just have a single standalone bean. Each bean can depend on several other beans; those dependencies in turn have their own dependencies. This set of relationships forms the **object graph**.

Example:

~~~text
ApplicationContext
       |
       +----------------------+
       |                      |
       v                      v
CheckoutController       PaymentConfiguration
       |                      |
       v                      v
CheckoutService          PaymentGateway
       |                      ^
       +----------+-----------+
                  |
                  v
             OrderRepository
~~~

This is a conceptual diagram; the actual graph depends on each application's bean definitions and dependencies.

A graph is often described with beans as nodes and dependency relationships as edges. If A needs B, there is an edge A → B under the convention "A depends on B".

### 8.1. Creating Beans According to Dependencies

When the container needs to create a bean, it must resolve its dependencies before or during the creation of that bean. With constructor injection, Spring needs the matching objects available in order to call the constructor.

Example:

~~~text
CheckoutService needs:
  - OrderRepository
  - PaymentGateway

PaymentGateway needs:
  - HttpClient
  - PaymentProperties

Dependency order:
  HttpClient ------------------+
  PaymentProperties ----------+--> PaymentGateway
  OrderRepository ----------------> CheckoutService
  PaymentGateway ------------------> CheckoutService
~~~

The container manages creation and wiring according to the declared dependencies. Non-lazy singleton beans are usually initialized while `ApplicationContext` is being refreshed; lazy beans may be created when needed.

### 8.2. The Graph Need Not Consist Only of Concrete Classes

Dependencies can be declared in terms of interfaces. `CheckoutService` depends on `PaymentGateway` rather than `CardPaymentGateway`. Thus, the implementation can be changed via configuration without modifying the business class.

Spring can also inject a proxy instead of the direct target object when a feature like transactions or AOP requires it. Therefore, the object received via DI is sometimes a wrapper performing additional behavior before or after calling the real bean.

## 9. Bean Lifecycle

The container does more than create objects. It also manages several phases in the bean lifecycle:

1. Read and register bean definitions.
2. Create instances when needed.
3. Supply dependencies.
4. Perform pre-initialization container processing steps.
5. Invoke appropriate initialization callbacks.
6. Bean is ready to serve.
7. When the context closes, invoke destroy callbacks for beans whose lifecycle is managed by the container accordingly.

This is a general model. `BeanPostProcessor`s, proxies, lazy initialization, and scopes can make real-world details more complex.

### 9.1. Initialization and Destruction Callbacks

In modern Spring Framework, Jakarta callbacks can be used:

~~~java
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;

import org.springframework.stereotype.Component;

@Component
class CacheWarmup {
    @PostConstruct
    void initialize() {
        // Prepare required local state.
    }

    @PreDestroy
    void shutdown() {
        // Release resources owned by the bean.
    }
}
~~~

These annotations belong to Jakarta Annotations; the project needs the corresponding API on the classpath. `initMethod` and `destroyMethod` on `@Bean` can be used as an alternative depending on the case.

Avoid putting overly heavy initialization work or unstable network dependencies inside callbacks if doing so can prevent the entire application from starting. If asynchronous preparation or retries are required, design a separate operational mechanism.

## 10. Bean Scope

Scope determines the boundary and manner in which the container creates instances for a bean.

| Scope | Meaning |
|---|---|
| `singleton` | One instance per bean definition in a container |
| `prototype` | Container creates a new instance each time the bean is requested from the container |
| `request` | One instance within the scope of one HTTP request |
| `session` | One instance within the scope of one HTTP session |
| `application` | One instance within the scope of `ServletContext` |
| `websocket` | One instance within the scope of a WebSocket session |

Singleton is the default scope. It does not mean a single instance across the entire JVM; there can be multiple `ApplicationContext`s, each managing its own instances.
Web scopes such as `request`, `session`, `application`, and `websocket` require an appropriate web environment. They are not available in a plain Spring application without a web context.

### 10.1. Singletons and Thread Safety

A singleton service is usually shared across many requests. Therefore, request-specific data should not be stored in mutable fields of a singleton:

~~~java
@Service
class UnsafeReportService {
    private String currentUser;

    void generateFor(String user) {
        this.currentUser = user;
        // Another request may overwrite currentUser.
    }
}
~~~

Instead, per-request data should be passed via parameters or stored in an object with an appropriate scope. Singletons should prefer being stateless or only holding shared state that is explicitly synchronized and managed.

### 10.2. Prototypes Injected into Singletons

If a prototype bean is injected directly into a singleton, injection normally happens once when the singleton is created. The singleton holds a reference to that instance; it does not automatically receive a new prototype on every method call.

If a new instance is needed on demand, `ObjectProvider` can be used:

~~~java
import org.springframework.beans.factory.ObjectProvider;

@Component
class JobRunner {
    private final ObjectProvider<JobContext> jobContextProvider;

    JobRunner(ObjectProvider<JobContext> jobContextProvider) {
        this.jobContextProvider = jobContextProvider;
    }

    void run() {
        JobContext context = jobContextProvider.getObject();
        // Use context for this run.
    }
}
~~~

The container resolves `JobContext` when `getObject` is called. `ObjectProvider` respects the target bean's scope: if `JobContext` is a singleton, repeated calls still return the same instance; to create a new instance on each call, `JobContext` must be declared `prototype`. Remember that Spring does not fully manage destruction callbacks for prototype beans after handing the instance to the client; the client must release resources itself if the object requires it.

## 11. Optional and Deferred Dependencies

Not every dependency is mandatory. Optionality can be expressed with `Optional` or `@Nullable`:

~~~java
import java.util.Optional;

@Component
class NotificationService {
    private final Optional<PushSender> pushSender;

    NotificationService(Optional<PushSender> pushSender) {
        this.pushSender = pushSender;
    }
}
~~~

If `PushSender` is not registered, the `Optional` can be empty. The class must clearly define behavior when the dependency is absent.

When you need on-demand resolution or multiple instances, `ObjectProvider` is usually more suitable. `@Lazy` can defer initializing a bean or resolving a dependency, but should not be used merely to hide a poorly designed dependency graph.

## 12. Circular Dependencies

A healthy dependency graph can normally be ordered without creating cycles. For example:

~~~text
OrderService --> PaymentService --> OrderService
~~~

`OrderService` needs `PaymentService`, and `PaymentService` in turn needs `OrderService`. This is a circular dependency.

With constructor injection, Spring cannot create either object first because each constructor needs the other object. The container typically reports an error indicating a bean is currently in creation or a circular dependency exists.

Setter or field injection may allow the container to resolve certain singleton cycles in some configurations, but should not be relied upon as an architectural solution. Modern Spring Boot discourages circular references by default and may reject them depending on configuration.

Better ways to handle this:

- Extract shared responsibilities into a third service.
- Move one direction of coordination up to an application service layer.
- Use events to reduce direct coupling if the interaction fits an asynchronous model.
- Re-examine module boundaries and the responsibilities of both classes.

Do not add `@Lazy` or setter injection just to make a cycle start up. First determine why the two components must know about each other directly.

## 13. How Does DI Help Testing?

When dependencies are declared through interfaces and constructors, business classes can be tested independently:

~~~java
class FakePaymentGateway implements PaymentGateway {
    @Override
    public PaymentResult charge(Order order) {
        return PaymentResult.approved();
    }
}

OrderRepository repository = new InMemoryOrderRepository();
PaymentGateway gateway = new FakePaymentGateway();
CheckoutService service = new CheckoutService(repository, gateway);
~~~

Unit tests do not need `ApplicationContext`, component scanning, or starting the entire system.

### 13.1. Container Integration Testing

When you need to verify bean definitions and wiring, you can start a Spring context:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest
class CheckoutServiceIntegrationTest {
    @Autowired
    CheckoutService checkoutService;

    @Test
    void contextCreatesCheckoutService() {
        assertNotNull(checkoutService);
    }
}
~~~

This test verifies that Spring can create and inject the bean within the application context. It does not replace unit tests for business logic.

### 13.2. When Should Configuration Be Tested Separately?

Configuration should be tested when:

- Multiple implementations share the same interface.
- `@Qualifier` or `@Primary` is used.
- Beans depend on profiles or environment conditions.
- Factory methods contain logic to choose implementations.
- Special scopes or lifecycles are used.
- Third-party libraries need to be configured with `@Bean`.

A good test should verify that the intended bean is selected and dependencies are genuinely wired properly.

## 14. Profiles and Bean Creation Conditions

An application may use different implementations by environment:

~~~java
import org.springframework.context.annotation.Profile;

@Component
@Profile("development")
class FakePaymentGateway implements PaymentGateway {
    // Used for development environment.
}

@Component
@Profile("production")
class LivePaymentGateway implements PaymentGateway {
    // Connects to the real payment gateway.
}
~~~

When the corresponding profile is activated, Spring registers the matching bean. Ensure every environment configuration supplies all dependencies that services require.

Spring Boot also has bean creation conditions in auto-configuration, such as registering a bean only if a class is present or if the application has not already declared a bean of the same type. This allows libraries to integrate in a customizable way.

When there are many conditional configurations, test important profiles or condition combinations. Do not assume a bean always exists simply because it is declared in a class.

## 15. DI Does Not Mean Every Object Must Be a Bean

The container suits components that have a lifecycle, configuration, or dependency relationships requiring shared management:

- Services.
- Repositories.
- Controllers.
- Clients connecting to services.
- Integration components.
- Factories or adapters.

Small value objects that live only within a method or are created from specific data can still use `new`:

~~~java
Money total = new Money(150_000);
OrderLine line = new OrderLine(productId, quantity, total);
~~~

There is no need to register every DTO, value object, or temporary variable as a bean. Doing so can create a complex `ApplicationContext` with no benefit.

A good sign is that a bean represents a component with a clear responsibility or that needs to be shared/lifecycle-managed. Pure data objects should usually be instantiated directly where they are used.

## 16. DI and Service Locator

DI supplies dependencies through constructors, setters, or declared injection mechanisms. Service Locator requires an object to ask a registry for its dependencies when needed.

Service Locator example:

~~~java
class CheckoutService {
    void checkout() {
        PaymentGateway gateway =
            ApplicationContextHolder.getBean(PaymentGateway.class);
        // ...
    }
}
~~~

`ApplicationContextHolder` here is a hypothetical application-written utility for illustration; it is not a default API recommended by Spring to call from business classes. The dependency is hidden inside the method. Readers must know about this utility to understand what the class needs.

With DI:

~~~java
class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }
}
~~~

The dependency is visible in the constructor. The class does not need to know about the container or registry.

Service Locator can be useful at certain special integration boundaries, but if used widely it makes business code implicitly dependent on the container and hard to test in isolation.

## 17. Limitations and Caveats When Using Spring DI

**Component scan does not find a bean.** Check the root package, scan scope, profiles, and annotations; or register the bean using `@Bean`.

**Multiple beans of the same type.** Use `@Qualifier` or `@Primary` with clear selection rules.

**Bean created with `new` yet Spring injection is expected.** That object is not managed by the container; let Spring create it or pass dependencies explicitly.

**Constructor has too many parameters.** The class may be taking on too many responsibilities. Do not create a wrapper object holding dozens of dependencies just to shorten the constructor without improving the design.

**Circular dependencies.** Review dependency direction and responsibility boundaries before using `@Lazy` or setters.

**Singleton holding per-request state.** Multiple threads can share the instance; pass data through parameters or choose an appropriate scope.

**Prototype expected to self-destroy.** The client receiving a prototype must take responsibility for releasing resources if any.

**Using `ApplicationContext` everywhere to fetch beans.** This turns DI into Service Locator and hides dependencies.

**Bean initialization causing major side effects.** Opening connections, calling APIs, or loading heavy data in callbacks can cause context startup to fail or become slow.

**Confusing DI with transaction management.** DI supplies objects; transactions are a separate Spring integration behavior, typically applied via proxies or corresponding management mechanisms.

## 18. Process for Designing a Dependency Graph

You can design along these steps:

1. Identify the responsibilities and boundaries of each component.
2. Define interfaces for dependencies whose implementations need to be swapped or mocked.
3. Declare required dependencies through constructors.
4. Register application-owned components with appropriate stereotypes.
5. Register library objects or custom configurations with `@Bean`.
6. Use `@Qualifier` or `@Primary` when multiple beans share a type.
7. Choose scopes based on lifecycle and state-sharing characteristics.
8. Avoid cycles and keep the dependency graph clearly directed.
9. Separate bean initialization from business tasks with side effects.
10. Unit test independently and test wiring in a Spring context.

## 19. How Does DI Express Declarative Thinking?

When writing:

~~~java
@Service
class InvoiceService {
    private final InvoiceRepository repository;
    private final TaxCalculator taxCalculator;

    InvoiceService(
            InvoiceRepository repository,
            TaxCalculator taxCalculator) {
        this.repository = repository;
        this.taxCalculator = taxCalculator;
    }
}
~~~

The class only describes the two dependencies it needs. It does not specify whether the repository is created using JDBC or JPA, does not instantiate `TaxCalculator` itself, and does not decide the initialization order of the entire application.

Spring reads bean definitions, finds matching implementations, resolves dependencies, and manages lifecycles. The annotations and constructor signature are descriptions for the container to interpret.

This does not make the entire program declarative. Methods that calculate taxes, save invoices, and handle errors can still be imperative code. DI only declares how components are connected; it does not replace business logic.

## 20. Conclusion

Dependency Injection is an IoC technique in which an object receives dependencies from outside. Spring provides an IoC container to manage bean definitions, create instances, resolve dependencies, and control lifecycles. Component scanning and `@Bean` are two common ways to declare beans; constructor injection expresses required dependencies clearly and supports standalone testing.

When multiple implementations exist, bean selection must be specified via `@Qualifier` or `@Primary`. Scope determines instance boundaries; lifecycle determines initialization and destruction; circular dependencies are usually a sign to re-examine dependency direction. Seen through declarative programming, a class describes what it needs, and Spring builds the corresponding object graph. This model reduces coupling to implementation creation and makes the application structure easier to substitute, test, and maintain.
