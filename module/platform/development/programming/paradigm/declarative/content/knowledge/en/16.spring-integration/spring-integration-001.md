# Declaring Components and Letting the Container Manage Instantiation

## Objectives

After this lesson, you will be able to:

- Explain Inversion of Control (IoC) and the role of the Spring container.
- Distinguish declaring a bean from manually creating objects with `new`.
- Understand `BeanDefinition` as metadata describing how a bean is created and managed.
- Declare components using stereotype annotations, component scanning, `@Configuration`, and `@Bean`.
- Use dependency injection to describe relationships between components.
- Describe the main phases in the bean lifecycle.
- Distinguish singleton, prototype, and web scopes.
- Understand conditions for activating configuration by profile and auto-configuration.
- Recognize bean conflicts, circular dependencies, lazy initialization, and common startup errors.
- Test the `ApplicationContext` to verify that the container creates the right components and wires dependencies properly.

## 1. From Manual Object Instantiation to Declaring Components

In an imperative style, a class often decides how to create its own dependencies:

~~~java
public class OrderService {
    private final OrderRepository repository;

    public OrderService() {
        this.repository = new JdbcOrderRepository();
    }
}
~~~

`OrderService` chooses the implementation itself and instantiates the repository itself. This approach is easy to start with, but the business class becomes tightly coupled to a specific way of instantiation. If you want to replace the repository with a test double in tests, switch to another implementation, or add environment-specific configuration, the initialization code must change.

Spring allows declaring components and letting the container manage object creation along with dependencies:

~~~java
@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }
}
~~~

Another component provides the implementation of `OrderRepository`. Spring finds a matching bean, creates the object, and passes the dependency into the constructor.

`OrderService` only describes that it needs an `OrderRepository`. It does not need to know whether the repository is created using JDBC, JPA, a mock, or some factory.

This is **Inversion of Control (IoC)**: control over creating and wiring objects is transferred from the application class to the container. **Dependency Injection (DI)** is one way of implementing IoC, in which dependencies are supplied from outside the object.

### 1.1. Why Is This Declarative?

Application code declares:

- Which components need to be managed.
- Which dependencies a component needs.
- Which configuration applies in a specific environment.
- The desired scope and lifecycle of the bean.

The container reads the metadata, resolves dependencies, and performs instantiation according to Spring's rules.

Developers still write constructors, methods, and business logic. The declarative nature lies in describing component relationships and wiring so that the container executes them.

### 1.2. What Is a Bean?

In Spring, a **bean** is an object instantiated, configured, and lifecycle-managed by the Spring IoC container.

Not every object in an application is a bean. An object created with `new` inside a regular method will not automatically be managed by the container. It can use injected beans, but it does not itself receive Spring's full lifecycle callbacks, proxies, or scopes unless registered through an appropriate mechanism.

## 2. The IoC Container: BeanFactory and ApplicationContext

The Spring IoC container is responsible for reading configuration, creating beans, resolving dependencies, and managing the lifecycle.

Two important abstractions:

- **BeanFactory**: the core container foundation providing bean registration, lookup, and creation capabilities.
- **ApplicationContext**: extends `BeanFactory` capabilities while integrating environment, resource loading, event publication, message sources, and many other application services.

In modern Spring applications, `ApplicationContext` is the container interface typically used directly or initialized by the framework on the developer's behalf.

Example of initializing a context in a Spring Framework application:

~~~java
ApplicationContext context =
    new AnnotationConfigApplicationContext(AppConfig.class);

OrderService service = context.getBean(OrderService.class);
~~~

In Spring Boot, calling `SpringApplication.run(...)` creates and refreshes the `ApplicationContext` based on the application class, configuration, and runtime environment.

### 2.1. What Does the Container Manage?

The container can:

1. Read configuration from annotations, Java configuration, XML, or imported sources.
2. Create metadata describing beans.
3. Determine which beans need to be created.
4. Find suitable dependencies for each injection point.
5. Create objects and inject dependencies.
6. Invoke lifecycle callbacks.
7. Apply `BeanPostProcessor`s, including proxy creation mechanisms.
8. Manage scopes and destroy beans when appropriate.

The container can also report errors when a bean is missing, multiple indistinguishable beans exist, or configuration is invalid.

### 2.2. The Container Is Not a Global Service Locator

You can call `context.getBean(...)`, but if every class looks up dependencies itself from `ApplicationContext`, the application is relying heavily on a service locator.

Dependency injection through constructors is usually easier to read and test:

~~~java
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }
}
~~~

The constructor makes it clear what the class needs in order to work. Bean lookup should be concentrated at the composition root or where dynamic lookup is genuinely needed, rather than scattered across business logic.

## 3. BeanDefinition: The Recipe for Creating a Bean

The container does not just hold a list of objects. Before creating a bean, Spring typically builds metadata describing the bean, called a **BeanDefinition**.

A `BeanDefinition` can contain information such as:

- Bean class or factory method.
- Scope.
- Constructor arguments and property values.
- Dependencies or dependent bean names.
- Lazy initialization.
- Init method and destroy method.
- Qualifier metadata and other configuration attributes.

You can visualize it as:

~~~text
Component annotation / @Bean / XML / Import
                    |
                    v
             BeanDefinition
                    |
                    v
          Dependency resolution
                    |
                    v
             Bean instance
                    |
                    v
        Post-processors and lifecycle
                    |
                    v
             Managed bean
~~~

A `BeanDefinition` is a description of how to create and configure a bean. It is not the created object itself.

### 3.1. Sources of BeanDefinitions

Spring can register bean definitions from many sources:

- Component scanning finding classes with stereotype annotations.
- Java configuration with `@Configuration` and `@Bean` methods.
- XML bean definitions in legacy applications.
- `@Import` or `ImportSelector`.
- Spring Boot auto-configuration.
- `BeanDefinitionRegistryPostProcessor` or framework extension mechanisms.

Different sources can register beans into the same `ApplicationContext`. Therefore, when duplicate bean names or multiple implementations of the same type exist, you need to understand the corresponding registration and resolution rules.

## 4. Component Scanning and Stereotype Annotations

Spring provides annotations to mark a class as a component that can be discovered by the container.

~~~java
@Component
public class CurrencyFormatter {
}
~~~

Common specialized stereotypes:

| Annotation | Typical Role |
|---|---|
| `@Component` | General Spring component |
| `@Service` | Business logic or service component |
| `@Repository` | Data access component; can participate in exception translation |
| `@Controller` | MVC component handling web requests |
| `@RestController` | Controller returning response bodies by default |

Specialized annotations are stereotypes based on `@Component`. They help readers recognize the class's role and support corresponding integration mechanisms.

Example:

~~~java
@Repository
public class JdbcOrderRepository implements OrderRepository {
    // Data access via JDBC
}

@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }
}
~~~

### 4.1. Component Scanning

Component scanning allows Spring to find classes marked with stereotypes within configured package scopes.

~~~java
@Configuration
@ComponentScan(basePackages = "com.example.orders")
public class AppConfig {
}
~~~

In Spring Boot, `@SpringBootApplication` includes `@ComponentScan`. The application class's package is typically the default scan root, so placing the application class in the root package of the application makes subpackages convenient to discover.

### 4.2. Scanning Too Broadly or Too Narrowly

If scanning is too narrow:

- Required beans may not be discovered.
- Constructor injection reports missing dependencies.
- Some controllers, repositories, or configurations are not registered.

If scanning is too broad:

- Unrelated beans may be registered.
- Bean name conflicts may arise.
- Startup scanning takes longer.
- Internal components or configurations of other modules may be pulled in unintentionally.

Packages should be organized along application boundaries, and scan scopes should be declared intentionally.

### 4.3. Bean Names and Conflicts

If no name is specified, Spring usually derives the bean name from the class name according to bean naming rules. You can specify a name explicitly:

~~~java
@Component("isoCurrencyFormatter")
public class CurrencyFormatter {
}
~~~

If two classes in different packages are registered with the same bean name, the context may encounter a conflict. Do not resolve this by arbitrarily enabling bean overriding; review the scan scope, bean names, and configuration intent.

## 5. Java Configuration with @Configuration and @Bean

When you need explicit control over how an object is created, you can declare a `@Bean` method inside a configuration class:

~~~java
@Configuration
public class BillingConfiguration {

    @Bean
    public Clock billingClock() {
        return Clock.systemUTC();
    }

    @Bean
    public BillingService billingService(
            InvoiceRepository repository,
            Clock billingClock) {
        return new BillingService(repository, billingClock);
    }
}
~~~

Spring registers two beans:

- `billingClock`.
- `billingService`.

Parameters of the `@Bean` method are resolved from the container. This is a way to declare dependency relationships without manually invoking the repository constructor inside `BillingService`.

### 5.1. When to Use @Component and When to Use @Bean?

Use stereotypes like `@Component` and `@Service` when the class is owned by the application and can be annotated directly.

Use `@Bean` when:

- You need to instantiate a third-party class whose source cannot be modified.
- You need to call a factory method or constructor with special arguments.
- You need to choose an implementation based on configuration.
- You want to centralize wiring declarations in a configuration class.
- You need to define a bean with a custom return type or lifecycle.

Both approaches register beans in the container. There is no need to turn every class into `@Component` or put everything into `@Bean`; choose whichever expresses intent most clearly.

### 5.2. @Configuration and proxyBeanMethods

By default, a `@Configuration` class uses full configuration mode with method proxying so that calls between `@Bean` methods are routed through the container.

~~~java
@Configuration
public class FullConfiguration {

    @Bean
    public Clock clock() {
        return Clock.systemUTC();
    }

    @Bean
    public ReportService reportService() {
        return new ReportService(clock());
    }
}
~~~

In full configuration, calling `clock()` from a `@Bean` method is proxied to return the container-managed bean rather than creating a new instance on every call.

If you use:

~~~java
@Configuration(proxyBeanMethods = false)
public class LiteConfiguration {
    // ...
}
~~~

then `@Bean` methods are not intercepted under the full configuration mechanism. Direct Java calls between methods may create new objects like regular method calls.

In lite mode or when you want to avoid relying on method proxying, inject dependencies via method parameters:

~~~java
@Configuration(proxyBeanMethods = false)
public class BillingConfiguration {

    @Bean
    public Clock billingClock() {
        return Clock.systemUTC();
    }

    @Bean
    public BillingService billingService(
            InvoiceRepository repository,
            Clock billingClock) {
        return new BillingService(repository, billingClock);
    }
}
~~~

Using parameters makes dependencies explicit and works well in both full and lite configuration.

## 6. Dependency Injection

Dependency Injection is the mechanism by which the container supplies required objects to a bean. Spring supports three main injection styles:

- Constructor injection.
- Setter injection.
- Field injection.

### 6.1. Constructor Injection

~~~java
@Service
public class InvoiceService {
    private final InvoiceRepository repository;
    private final Clock clock;

    public InvoiceService(
            InvoiceRepository repository,
            Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }
}
~~~

Advantages:

- Required dependencies are stated explicitly.
- Fields can be `final`.
- Objects cannot be created in a state missing required dependencies.
- Unit tests can easily instantiate the object by passing fakes or mocks.
- Avoids relying on reflection to write private fields.

If a class has only one constructor, Spring can use that constructor without requiring `@Autowired` (from Spring Framework 4.3 onward).

### 6.2. Setter Injection

Setter injection is suitable for optional dependencies or those that need to be changed after object creation in a specific design.

~~~java
@Component
public class NotificationService {
    private TemplateRenderer renderer;

    @Autowired
    public void setRenderer(TemplateRenderer renderer) {
        this.renderer = renderer;
    }
}
~~~

Avoid using setters for all required dependencies because the object can exist in an incompletely configured state.

### 6.3. Field Injection

~~~java
@Component
public class LegacyReportService {
    @Autowired
    private ReportRepository repository;
}
~~~

Field injection is concise, but it hides dependencies inside internal declarations. It also makes standalone unit testing harder and prevents declaring fields as `final` in the normal way.

For new code, constructor injection is usually a good default choice.

## 7. Resolving Dependencies When Multiple Beans Share a Type

The container must choose a suitable bean for each injection point. If there is only one compatible bean, resolution is usually straightforward. If multiple implementations share the same type, additional information is needed.

Example:

~~~java
public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

@Component
public class CardPaymentGateway implements PaymentGateway {
    // ...
}

@Component
public class BankTransferGateway implements PaymentGateway {
    // ...
}
~~~

If a constructor requires `PaymentGateway`, Spring may fail because there are multiple candidates.

### 7.1. @Qualifier

~~~java
@Service
public class CheckoutService {
    private final PaymentGateway gateway;

    public CheckoutService(
            @Qualifier("cardPaymentGateway")
            PaymentGateway gateway) {
        this.gateway = gateway;
    }
}
~~~

`@Qualifier` narrows candidates by qualifier metadata or the corresponding bean name.

### 7.2. @Primary

You can mark one bean as the preferred candidate:

~~~java
@Primary
@Component
public class CardPaymentGateway implements PaymentGateway {
    // ...
}
~~~

When multiple candidates match, the primary bean can be chosen as the default. A `@Qualifier` at the injection point can still explicitly select another bean.

### 7.3. Injecting a Collection or Map

If multiple implementations are needed at once:

~~~java
@Service
public class PaymentRouter {
    private final List<PaymentGateway> gateways;

    public PaymentRouter(List<PaymentGateway> gateways) {
        this.gateways = gateways;
    }
}
~~~

Spring can inject all compatible beans. `@Order` or `Ordered` can be used to order elements in collections sorted by Spring's supported mechanism.

`@Order` is not a general directive to control bean instantiation order. It does not replace the dependency graph or `@DependsOn`.

### 7.4. Optional Dependencies and Deferred Lookup

For optional dependencies or when a bean needs to be obtained later, you can use:

- `Optional<T>` where appropriate.
- `ObjectProvider<T>` for on-demand lookup.
- Corresponding provider abstractions.
- `@Lazy` at the injection point or bean definition.

Example:

~~~java
@Component
public class ExportCoordinator {
    private final ObjectProvider<ExportEngine> engineProvider;

    public ExportCoordinator(ObjectProvider<ExportEngine> engineProvider) {
        this.engineProvider = engineProvider;
    }

    public void export(ExportRequest request) {
        ExportEngine engine = engineProvider.getObject();
        engine.run(request);
    }
}
~~~

`ObjectProvider` is useful when a dependency may be absent, multiple beans exist, or obtaining the instance needs to be deferred. Do not use dynamic lookup to hide required dependencies of a class.

## 8. Bean Lifecycle

A bean has a lifecycle orchestrated by the container. For a typical singleton, the general flow is:

~~~text
Register BeanDefinition
        |
        v
Instantiate bean
        |
        v
Populate dependencies / properties
        |
        v
Aware callbacks
        |
        v
BeanPostProcessor before initialization
        |
        v
Initialization callbacks
        |
        v
BeanPostProcessor after initialization
        |
        v
Bean ready for use
        |
        v
Context shutdown
        |
        v
Destroy callbacks
~~~

This is a general model. Specific bean types, scopes, factories, and proxy mechanisms differ in details.

### 8.1. Instantiate

The container creates the instance using the declared constructor or factory method.

If the constructor needs dependencies, Spring must resolve and create the appropriate dependencies before completing creation of the dependent bean.

### 8.2. Populate Dependencies

Spring assigns dependencies via constructors, setters, or fields according to registered metadata.

With constructor injection, dependencies are present as soon as the object is created. With property injection, the container populates properties after the constructor runs.

### 8.3. Aware Callbacks

A bean can implement interfaces such as `BeanNameAware` or `BeanFactoryAware` to receive certain container information.

This is a low-level integration mechanism. Business services generally do not need to depend directly on `BeanFactory` or `ApplicationContext` when constructor injection meets their needs.

### 8.4. BeanPostProcessor

`BeanPostProcessor` lets the framework or application intervene on a bean before and after initialization callbacks.

Features such as AOP proxies, transaction advice, or certain annotation mechanisms are implemented via post-processing.

Therefore, the final object that other components receive may be a proxy wrapping the target object, not necessarily the original instance.

### 8.5. Initialization Callbacks

Spring supports several ways to declare actions after dependencies have been injected:

- `@PostConstruct`.
- `InitializingBean.afterPropertiesSet()`.
- Custom init method in `@Bean` or bean configuration.

Example:

~~~java
@Component
public class CatalogCache {

    @PostConstruct
    public void initialize() {
        // Validate or prepare required internal data
    }
}
~~~

With Spring Framework 6, `@PostConstruct` and `@PreDestroy` belong to the `jakarta.annotation` package, because the Spring 6 ecosystem moved to the Jakarta EE namespace.

Avoid placing heavy initialization work, unbounded network calls, or operations that can hang for a long time inside callbacks if they slow down startup and make retries hard to manage. Use an application runner, lifecycle component, or separate startup task depending on requirements.

### 8.6. Destroy Callbacks

When the container closes, singleton beans can receive destroy callbacks:

- `@PreDestroy`.
- `DisposableBean.destroy()`.
- Custom destroy method.

Example:

~~~java
@Component
public class MessageClient {

    @PreDestroy
    public void close() {
        // Release resources owned by the bean
    }
}
~~~

Only release resources that the bean actually owns. Do not close a shared client managed by another bean.

Prototype beans are a special case: Spring creates and configures prototypes, but generally does not fully manage destroy callbacks after handing the object to the caller. The caller must release any resources held by the prototype if applicable.

## 9. Dependency Graph and Instantiation Order

When bean A requires bean B via constructor or required dependency, Spring must create B before finishing A.

You can visualize this as:

~~~text
DataSource
    |
    v
OrderRepository
    |
    v
OrderService
    |
    v
OrderController
~~~

The container uses dependency relationships to determine a valid creation order. Independent beans may not need a fixed order relative to each other.

### 9.1. @DependsOn

Sometimes one bean must wait for another bean to be initialized due to a behavioral condition, even without injecting that bean directly.

~~~java
@Bean
public MetricsRegistry metricsRegistry() {
    return new MetricsRegistry();
}

@Bean
@DependsOn("metricsRegistry")
public MetricsExporter metricsExporter() {
    return new MetricsExporter();
}
~~~

`@DependsOn` declares an initialization ordering relationship. It is suitable for behavioral dependencies with a clear reason, and should not replace normal dependency injection.

When singletons are managed with a `DependsOn` relationship, destruction order is reversed accordingly so that the dependent bean is destroyed before the bean it depends on.

### 9.2. @Order Does Not Control Instantiation Order

`@Order` typically affects ordering inside collections or certain supported component-ordering mechanisms. It is not a general mechanism to require bean A to initialize before bean B.

If B needs A, declare the actual dependency. If only a behavioral ordering is needed, consider `@DependsOn` or an appropriate lifecycle API.

## 10. Scope: Within What Boundary Does a Bean Exist?

Scope determines the boundary within which the container manages bean instances.

### 10.1. Singleton

Singleton is Spring's default scope.

~~~java
@Component
public class CurrencyCatalog {
}
~~~

Within an `ApplicationContext`, a singleton bean typically has one shared instance for its corresponding injection points.

A Spring singleton does not mean only one instance across the entire JVM. Two separate `ApplicationContext`s can have two instances of the same bean definition.

Because a singleton is used by multiple requests or threads, the bean should generally be stateless or manage mutable state with proper synchronization.

### 10.2. Prototype

~~~java
@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
public class CsvExportJob {
}
~~~

Prototype instructs the container to create a new instance each time the bean is requested from the container through the corresponding mechanism.

If a prototype is injected directly into a singleton, that dependency is typically resolved once when the singleton is created. It does not automatically create a new prototype every time a singleton method runs.

If a new instance is needed per invocation, use `ObjectProvider`, a provider, or a scoped proxy as designed.

### 10.3. Request and Session Scopes

In web applications, Spring supports scopes such as:

- Request: one instance per HTTP request.
- Session: one instance per HTTP session.
- Application: `ServletContext` scope.
- WebSocket: WebSocket session scope in appropriate configurations.

Web scopes require a web-aware `ApplicationContext` and the corresponding request environment. Do not inject a request-scoped bean directly into a singleton without an appropriate proxy/provider mechanism.

### 10.4. Scoped Proxy

A singleton may need to use a bean with a shorter scope. A scoped proxy acts as an intermediary and forwards calls to the instance in the current active scope.

Understand that a proxy is a layer of indirection. In tests without a request context, accessing a request-scoped bean may fail because no active scope exists.

## 11. Eager Initialization and Lazy Initialization

By default, non-lazy singleton beans are typically created when `ApplicationContext` refresh completes so configuration errors are caught early.

Bean creation can be deferred:

~~~java
@Component
@Lazy
public class LargeReportEngine {
}
~~~

Or at the injection point:

~~~java
@Service
public class ReportFacade {

    private final LargeReportEngine engine;

    public ReportFacade(@Lazy LargeReportEngine engine) {
        this.engine = engine;
    }
}
~~~

Lazy initialization can reduce startup time if a bean is expensive and not always needed. However, it can also push missing-dependency or initialization errors to the first request that uses the bean.

In Spring Boot, lazy initialization can be enabled application-wide via configuration, but doing so changes when many errors are detected. Weigh startup speed against fail-fast capability.

## 12. Environment-Specific Configuration: Profiles and Conditions

An application may need different implementations depending on the environment.

Example:

~~~java
@Configuration
@Profile("development")
public class DevelopmentPaymentConfiguration {

    @Bean
    public PaymentGateway paymentGateway() {
        return new FakePaymentGateway();
    }
}
~~~

~~~java
@Configuration
@Profile("production")
public class ProductionPaymentConfiguration {

    @Bean
    public PaymentGateway paymentGateway(
            PaymentClient client) {
        return new RemotePaymentGateway(client);
    }
}
~~~

When the matching profile is active, the corresponding configuration is included in the context.

### 12.1. Activating Profiles

Profiles can be activated via environment configuration, environment variables, or startup arguments depending on the platform.

Example in application configuration:

~~~yaml
spring:
  profiles:
    active: development
~~~

In production, the profile is usually set by the deployment environment rather than committing a hardcoded active value in shared configuration.

### 12.2. Conditional Configuration

Spring Boot provides conditions such as `@ConditionalOnProperty`, `@ConditionalOnClass`, and `@ConditionalOnMissingBean`.

Example:

~~~java
@Configuration
@ConditionalOnProperty(
    prefix = "feature.invoice-export",
    name = "enabled",
    havingValue = "true"
)
public class InvoiceExportConfiguration {

    @Bean
    public InvoiceExporter invoiceExporter() {
        return new InvoiceExporter();
    }
}
~~~

The bean definition is registered only when the configuration condition matches.

Conditions are evaluated during configuration processing, before the corresponding bean is instantiated. Thus, a configuration condition is not an `if` statement re-evaluated on every method call.

### 12.3. Profiles Do Not Replace Secret Configuration

Profiles can select configurations for development or production, but passwords or private keys should not be embedded in classes or profile files committed to the repository. Secrets must come from a secret manager or environment security mechanism.

## 13. Spring Boot Auto-Configuration

Spring Boot builds on Spring Framework and adds auto-configuration to automatically register many beans based on the classpath, properties, and existing beans.

For example, when appropriate dependencies are present and required settings are declared, Boot can configure a `DataSource` or MVC infrastructure without requiring the user to create every bean manually.

Auto-configuration typically relies on:

- Metadata importing auto-configuration classes.
- Conditional annotations.
- Classpath detection.
- Environment properties.
- Bean definitions already registered by the application.

### 13.1. @SpringBootApplication

`@SpringBootApplication` is a composite annotation that includes these key capabilities:

- `@SpringBootConfiguration`.
- `@EnableAutoConfiguration`.
- `@ComponentScan`.

It marks the configuration entry point of a Boot application, enabling auto-configuration and component scanning from the default package.

~~~java
@SpringBootApplication
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

### 13.2. Conditional Auto-Configuration

An auto-configuration can apply only when required classes are on the classpath and the application has not already declared an alternative bean.

~~~java
@AutoConfiguration
@ConditionalOnClass(RemoteClient.class)
public class RemoteClientAutoConfiguration {

    @Bean
    @ConditionalOnMissingBean
    public RemoteClient remoteClient() {
        return new RemoteClient();
    }
}
~~~

This illustrative example shows that auto-configuration can "back off" when the application already supplies the corresponding bean. As a result, Boot provides convenient defaults while still letting the application customize them.

Specific annotations and import mechanisms depend on the Spring Boot version. In modern Boot, the list of auto-configurations is registered via corresponding import metadata; do not assume it relies solely on ordinary component scanning.

### 13.3. Auto-Configuration Does Not Mean the Container Guesses Everything

Boot auto-configures only within the scope of the written conditions. If a dependency, property, or condition is missing, auto-configuration may not activate.

When a bean does not appear, check:

- Is the dependency on the classpath?
- Do the property name and type match?
- Are the conditional annotations satisfied?
- Did an application-declared bean cause auto-configuration to back off?
- Was the auto-configuration excluded?

You can enable the debug condition evaluation report or use the Actuator conditions endpoint in a secured environment to understand why a configuration was applied or skipped.

## 14. Circular Dependencies and Redesigning

A circular dependency occurs when A needs B and B in turn needs A.

~~~text
OrderService -> PricingService
      ^               |
      |               v
      +---------------+
~~~

With constructor injection, Spring cannot create A without B and cannot create B without A. The context typically fails with a circular reference error.

Some setter/field circular dependencies among singletons could previously be handled by Spring in certain situations through an early reference mechanism, but this support is fragile and may not work with all bean types or proxies. Spring Boot disallows circular references by default starting from version 2.6.

### 14.1. Breaking Dependency Cycles

- Extract shared logic into a third service.
- Invert the dependency direction using an interface or domain event.
- Move workflow coordination into an application service.
- Use `ObjectProvider` or lazy resolution if it is genuinely a valid deferred dependency.
- Redefine the responsibility boundaries of the two beans.

Do not use `@Lazy` to mask a circular dependency design if the two components actually need to call each other continuously. Look for the mixed responsibility relationship.

## 15. When Should ApplicationContext Be Used Directly?

Some infrastructure components may need access to `ApplicationContext`, such as a plugin registry or a tool that needs to look up beans by name.

However, business services should generally receive dependencies via constructors rather than implementing `ApplicationContextAware` or calling `getBean` in multiple places.

Compare:

~~~java
@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }
}
~~~

and the lookup approach:

~~~java
@Service
public class OrderService implements ApplicationContextAware {
    private ApplicationContext context;

    @Override
    public void setApplicationContext(ApplicationContext context) {
        this.context = context;
    }

    public void process() {
        OrderRepository repository =
            context.getBean(OrderRepository.class);
    }
}
~~~

The second approach makes dependencies harder to see from the constructor, increases coupling to Spring, and makes unit tests more complex.

Use `ApplicationContext` directly when a genuine container capability is needed, not as the default way to obtain every dependency.

## 16. Testing Configuration and the Bean Container

An application can compile successfully yet still fail when `ApplicationContext` initializes due to missing beans, candidate conflicts, or wrong configuration conditions.

Therefore, context testing at an appropriate level is necessary.

### 16.1. Unit Tests Without a Container

For classes using constructor injection, you can test directly:

~~~java
@Test
void calculatesTotal() {
    OrderRepository repository = new InMemoryOrderRepository();
    Clock clock = Clock.systemUTC();

    OrderService service = new OrderService(repository, clock);

    // Assert business outcome
}
~~~

Unit tests focus on the class's logic and do not need to start Spring.

### 16.2. Context Tests

You can use `@SpringBootTest` to initialize the full application context:

~~~java
@SpringBootTest
class OrderContextTest {

    @Autowired
    ApplicationContext context;

    @Test
    void orderServiceIsRegistered() {
        assertThat(context.getBean(OrderService.class))
            .isNotNull();
    }
}
~~~

Context tests help verify component scanning, configuration, and dependency resolution.

Do not use full context tests for every small piece of logic because startup takes time. Choose slice tests or small configuration tests when possible.

### 16.3. Slice Tests

Spring Boot provides test slices such as:

- `@WebMvcTest`: focuses on the MVC layer.
- `@DataJpaTest`: focuses on the JPA/data layer.
- Other slices depending on module and version.

Slices load only a portion of configuration for faster testing. If a controller needs a service, an appropriate mock or test bean can be provided in the test context.

### 16.4. Testing Auto-Configuration

For auto-configuration, `ApplicationContextRunner` helps build a small context and vary classpath/property/bean inputs to verify conditions.

You should verify:

- Do enable/disable properties work properly?
- When a class is missing from the classpath, is the configuration skipped?
- Does an application-provided bean cause auto-configuration to back off?
- Is the default bean created when there is no override?
- Does the context start with minimal configuration?

### 16.5. Testing Profiles

Initialize the context with different profiles and verify that the right implementation is registered. Also verify that no two beans for the same role cause unintended ambiguity.

## 17. Diagnosing Startup Failures

Some common errors:

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| `NoSuchBeanDefinitionException` | Bean is not registered or outside scan scope | Package scan, profile, condition, import |
| `NoUniqueBeanDefinitionException` | Multiple beans of the same type | Qualifier, Primary, bean name |
| `BeanCurrentlyInCreationException` | Circular dependency or accessing a bean too early | Constructor graph, lifecycle callbacks, proxy |
| `UnsatisfiedDependencyException` | Missing dependency or failure creating dependency | Root cause in nested exception |
| `BeanCreationException` | Constructor, factory method, or init callback failed | Deepest exception and bean definition |
| `ClassNotFoundException` / `NoClassDefFoundError` | Missing dependency or wrong classpath | Build dependencies, runtime packaging |

When reading a stack trace, look for the deepest root cause instead of stopping at the outer wrapper exception. Spring typically wraps the underlying error in bean creation or dependency injection exceptions.

### 17.1. Observing Beans and Conditions

You can use:

- Spring startup logs.
- Boot's debug condition evaluation report.
- Actuator `beans` or `conditions` endpoints in a secured environment.
- `ApplicationContext` APIs in tests.
- Debugger breakpoints in constructors, factory methods, or `BeanPostProcessor`s.
- Application startup metrics or startup endpoints appropriate for the version.

Actuator endpoints can expose bean names, configuration, and internal structure. Enable and protect them only according to operational policy.

## 18. Common Misconceptions

**"`@Component` causes the object to be created immediately when the class is loaded."** False. The annotation provides metadata for component scanning to register a bean definition; creation time depends on scope, laziness, and the refresh process.

**"Every object in the application is a Spring bean."** False. Objects created with `new` in regular code are not automatically managed by the container.

**"`@Autowired` is the only way to inject dependencies."** False. Constructor injection works without the annotation when a class has only one constructor.

**"Singleton means one instance across the entire JVM."** False. A Spring singleton is one instance per bean definition within a single container.

**"`@Order` controls bean instantiation order."** False. It primarily controls ordering in supported sorting mechanisms; the dependency graph determines prerequisite relationships.

**"`@DependsOn` replaces dependency injection."** False. It expresses behavioral ordering when there is no direct dependency; it does not supply objects to the bean.

**"`@Lazy` always makes startup faster with no side effects."** False. It can defer initialization errors until first use.

**"Spring always resolves circular dependencies automatically."** False. Constructor cycles cannot be resolved normally; support for some other circular references is limited and Spring Boot disallows them by default from version 2.6.

**"`@Configuration` and `@Component` have the same `@Bean` method semantics."** Not completely. Full `@Configuration` proxies methods by default; lite configuration does not intercept method calls in the same way.

**"Spring Boot auto-configuration creates every needed bean."** False. It applies only when the defined conditions are satisfied.

**"Context tests can replace all unit tests."** False. Context tests verify wiring and integration; unit tests remain better suited for pure logic and run fast.

## 19. Workflow for Designing Spring Components

When adding a component to an application, follow these steps:

1. **Define responsibility**: what job does the class do and which module does it belong to?
2. **List required dependencies**: express them in the constructor.
3. **Choose registration style**: stereotype if the class is application-owned; `@Bean` if a factory or custom creation configuration is needed.
4. **Determine package scan/import**: ensure the component is discovered in the right `ApplicationContext`.
5. **Resolve implementations**: use `@Qualifier` or `@Primary` if multiple candidates exist.
6. **Choose scope**: default singleton, prototype, or web scope based on actual lifecycle.
7. **Define lifecycle callbacks**: use init/destroy only when genuinely needed to manage resources or initialization invariants.
8. **Define conditions**: profiles or conditional beans for environment differences.
9. **Check the dependency graph**: eliminate circular dependencies and avoid unnecessary ordering directives.
10. **Test logic and context**: unit tests for business logic, context tests for wiring.
11. **Observe startup**: read the condition report and root cause when a bean is not created.
12. **Document the contract**: state which beans are provided, what conditions activate them, and which scope is used.

## Conclusion

Spring turns object instantiation and wiring into a declarative model through the IoC container. Developers register beans with stereotype annotations, Java configuration, or other configuration sources; the container builds `BeanDefinition`s, resolves dependencies, and manages instance lifecycles.

Constructor injection makes relationships between components explicit. Scopes define instance boundaries, lifecycle callbacks manage initialization and resource cleanup, and profiles and conditional configuration select beans per environment. Spring Boot auto-configuration adds conditional defaults while letting the application override them with its own beans.

To keep configuration predictable, clearly define where beans are registered, required dependencies, scopes, activation conditions, and metadata consumers. Testing the `ApplicationContext` alongside unit tests catches wiring errors early, keeps module boundaries clear, and lets the container fulfill the orchestration role the application declared.
