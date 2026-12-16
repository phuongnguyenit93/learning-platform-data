# Resolving Multiple Beans of the Same Type, Dependency Cycles, and Configuration Errors

In Spring, a component typically declares that it needs a dependency by type or by role. The Spring container finds a matching bean, creates the object, wires dependencies, and manages the lifecycle. This style is declarative: the application class describes what it needs, while the container resolves how to supply the dependency.

When an application has only one bean per type, resolution is usually straightforward. When multiple implementations share the same interface, configurations vary by profile, modules register beans on their own, or services reference each other, the container must resolve multiple choices and validate the dependency graph. If the configuration contract is unclear, the application may fail to start or select the wrong implementation.

This article explains how Spring finds a bean for an injection point, how to use qualifiers and `@Primary` to express intent, how to handle optional dependencies and collections, why circular dependencies occur, and how to read configuration errors when `ApplicationContext` starts up. The goal is to design a clear dependency graph, make it predictable which bean gets selected, and keep errors at the right boundaries.

## 1. The Spring Container as a Dependency Resolver

A Spring application can declare services:

~~~java
public interface PaymentGateway {
    Receipt charge(PaymentRequest request);
}

@Service
public class CardPaymentGateway implements PaymentGateway {
    public Receipt charge(PaymentRequest request) {
        // Send request to card payment gateway.
        return new Receipt("card");
    }
}

@Service
public class CheckoutService {
    private final PaymentGateway gateway;

    public CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }
}
~~~

`CheckoutService` declares that it needs a `PaymentGateway`. It does not instantiate `CardPaymentGateway` itself and does not manage the implementation's lifecycle. The Spring container reads metadata from component scanning, configuration classes, and bean definitions; it then creates beans and resolves constructor parameters.

### 1.1. Bean Definition vs. Bean Instance

Two concepts to distinguish:

- **Bean definition:** metadata describing how to create a bean, its type, name, scope, conditions, and related attributes.
- **Bean instance:** the actual object created and managed by the container.

A bean definition can come from:

- Component scanning with `@Component`, `@Service`, `@Repository`, or `@Controller`.
- Methods annotated with `@Bean` in `@Configuration` or appropriate Spring configuration.
- Programmatic `BeanDefinition` registration via APIs.
- Auto-configuration or integration libraries.

When the container initializes, it uses these definitions to build the dependency graph. Bean resolution is part of object creation, not an arbitrary lookup on every method call.

### 1.2. Dependency Graph

If A needs B and B needs C, the graph is directed:

~~~mermaid
flowchart LR
    A["CheckoutService"] --> B["PaymentGateway"]
    B --> C["HttpClient"]
~~~

The container must create and configure dependencies in a valid order. With default eager singletons, many beans are initialized during `ApplicationContext` refresh; with lazy beans, creation may be deferred until first access.

### 1.3. Constructor Injection Makes the Contract Explicit

Constructor injection shows required dependencies right in the constructor signature:

~~~java
@Service
public class CheckoutService {
    private final PaymentGateway gateway;
    private final OrderRepository orders;

    public CheckoutService(
            PaymentGateway gateway,
            OrderRepository orders) {
        this.gateway = gateway;
        this.orders = orders;
    }
}
~~~

`final` fields can be initialized once. An object cannot be validly constructed if a required dependency is missing. With a single constructor, Spring automatically uses that constructor for autowiring; normally `@Autowired` is not needed on the constructor.

## 2. What Happens When Multiple Beans Share the Same Type?

Suppose the system has two implementations:

~~~java
@Component
public class CardPaymentGateway implements PaymentGateway {
    // ...
}

@Component
public class BankTransferGateway implements PaymentGateway {
    // ...
}
~~~

And a service requests a `PaymentGateway`:

~~~java
public CheckoutService(PaymentGateway gateway) {
    this.gateway = gateway;
}
~~~

The container finds two candidates matching the type. Without enough information to select a single candidate, creating `CheckoutService` fails with the commonly seen `NoUniqueBeanDefinitionException`, wrapped by `UnsatisfiedDependencyException` or `BeanCreationException` depending on the initialization path.

### 2.1. Resolution Starts from Type

Spring first searches for bean candidates compatible with the dependency type. Type checking can use generic metadata, not just the raw class name.

Example:

~~~java
public interface Store<T> {
    T load(String id);
}

@Component
public class CustomerStore implements Store<Customer> {
    public Customer load(String id) {
        return new Customer(id);
    }
}

@Component
public class InvoiceStore implements Store<Invoice> {
    public Invoice load(String id) {
        return new Invoice(id);
    }
}
~~~

An injection point declaring `Store<Customer>` can be distinguished by Spring from `Store<Invoice>` thanks to generic type information, provided the generic type is preserved in metadata that the container can analyze.

### 2.2. `@Bean` Return Types Also Affect Resolution

Declare concrete/specific return types whenever possible:

~~~java
@Configuration
public class PaymentConfiguration {
    @Bean
    PaymentGateway cardGateway(CardClient client) {
        return new CardPaymentGateway(client);
    }
}
~~~

If a method declares a return type that is too general, such as `Object`, the container may not be able to infer the full bean type before the instance is created. Declaring an appropriate return type makes type matching and auto-configuration conditions more accurate.

## 3. Selecting a Bean with `@Qualifier`

`@Qualifier` narrows the candidate set by a label or qualifier metadata:

~~~java
@Component
@Qualifier("card")
public class CardPaymentGateway implements PaymentGateway {
    // ...
}

@Component
@Qualifier("bank")
public class BankTransferGateway implements PaymentGateway {
    // ...
}

@Service
public class CheckoutService {
    private final PaymentGateway gateway;

    public CheckoutService(@Qualifier("card") PaymentGateway gateway) {
        this.gateway = gateway;
    }
}
~~~

At this injection point, the service asks for a `PaymentGateway` carrying the `card` qualifier. The qualifier describes the role appropriate for the usage site.

### 3.1. A Qualifier Need Not Be a Bean Name

The string value in `@Qualifier` is often used as a qualifier value. Spring can also use the bean name as a fallback when matching qualifiers, but designs should treat qualifiers as semantic labels rather than accidentally depending on class names or method names.

For example, you can define a typed qualifier:

~~~java
@Target({ElementType.FIELD, ElementType.PARAMETER, ElementType.TYPE, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
@Qualifier
public @interface CardChannel {
}
~~~

Then attach it to the bean:

~~~java
@Component
@CardChannel
public class CardPaymentGateway implements PaymentGateway {
    // ...
}
~~~

The injection point can use `@CardChannel`. A custom annotation reduces typos and makes the meaning of the selection clearer when the system has multiple adapters.

### 3.2. A Bean Can Carry Multiple Qualifiers

Qualifiers can express multiple role attributes, such as deployment region, payment channel, or tenant type. Spring treats qualifiers on the injection point as conditions to filter candidates.

~~~java
@Target({ElementType.TYPE, ElementType.METHOD, ElementType.PARAMETER, ElementType.FIELD})
@Retention(RetentionPolicy.RUNTIME)
@Qualifier
public @interface Region {
    String value();
}
~~~

A bean can be annotated with `@Region("apac")`, and the injection point requests the same qualifier. For multidimensional metadata, custom annotations can carry attributes so contracts are easy to check.

### 3.3. Qualifiers Should Express the Dependency's Role

Names like `primaryGateway` or `fastGateway` can be useful if they represent stable roles. Avoid qualifiers tied to temporary implementation details, such as a concrete class name, when the consumer only cares about capability or policy.

## 4. Choosing a Default Candidate with `@Primary`

If one implementation should be preferred for single-valued injection points, it can be marked with `@Primary`:

~~~java
@Component
@Primary
public class CardPaymentGateway implements PaymentGateway {
    // ...
}

@Component
public class BankTransferGateway implements PaymentGateway {
    // ...
}
~~~

When a consumer requests `PaymentGateway` without a specific qualifier, the primary bean is preferred among matching candidates.

### 4.1. `@Primary` and `@Qualifier` Solve Different Needs

- `@Primary` selects a default candidate when multiple matching candidates exist.
- `@Qualifier` selects by a specific role at the injection point.

An injection point with a qualifier can filter out non-matching beans before priority is considered. If multiple beans carry the same qualifier and there is no unique resolution rule, an ambiguity error can still occur.

### 4.2. `@Primary` Does Not Remove the Other Beans

Non-primary beans still exist in `ApplicationContext` and can still be requested via qualifiers, names, or appropriate lookup mechanisms. `@Primary` is not a mechanism to disable other implementations.

### 4.3. `@Primary` Is Primarily for Single-Valued Dependencies

For single-bean dependencies, `@Primary` helps choose the preferred candidate. For collections like `List<PaymentGateway>`, `Set<PaymentGateway>`, or `PaymentGateway[]` arrays, Spring includes all matching candidates; `@Primary` does not reduce the collection to a single element.

## 5. Bean Names, Parameter Names, and Precedence

Spring can use an injection point's parameter name as a fallback signal when multiple beans share the same type. For example, a constructor parameter named `cardPaymentGateway` can match a bean with the same name if no stronger instruction is present.

~~~java
public CheckoutService(PaymentGateway cardPaymentGateway) {
    this.gateway = cardPaymentGateway;
}
~~~

Do not rely on parameter names as the sole mechanism for an important contract. Parameter name discovery requires proper compilation metadata, typically the `-parameters` flag; names can be lost during variable renaming or build changes.

### 5.1. `@Order` Does Not Select a Single-Valued Bean

`@Order` or `Ordered` typically controls the order of beans inside collections or when a specific Spring mechanism needs to sort multiple components. It is not a substitute for `@Primary` to select one bean for a single-valued dependency.

~~~java
@Component
@Order(1)
public class CardPaymentGateway implements PaymentGateway {
    // ...
}

@Component
@Order(2)
public class BankTransferGateway implements PaymentGateway {
    // ...
}
~~~

When injecting `List<PaymentGateway>`, elements can be sorted by order value; lower values have higher sorting priority. This order should not be confused with singleton instantiation order.

### 5.2. `@Priority`

In some situations, Jakarta `@Priority` also participates in selecting or ordering candidates according to the rules of the Spring mechanism in use. Check the specific API and integration version. If the goal is to declare a default bean for a dependency, `@Primary` is usually easier to read.

## 6. When a Consumer Needs Multiple Beans of the Same Type

A consumer does not always need exactly one implementation. Sometimes it needs to iterate through all handlers or choose at runtime based on data.

### 6.1. Injecting a `List` or `Set`

~~~java
@Component
public class PaymentRouter {
    private final List<PaymentGateway> gateways;

    public PaymentRouter(List<PaymentGateway> gateways) {
        this.gateways = List.copyOf(gateways);
    }
}
~~~

Spring supplies all compatible candidates. They can be ordered with `@Order` or `Ordered` if processing order matters.

### 6.2. Injecting a `Map` Keyed by Bean Name

~~~java
@Component
public class PaymentRouter {
    private final Map<String, PaymentGateway> gateways;

    public PaymentRouter(Map<String, PaymentGateway> gateways) {
        this.gateways = Map.copyOf(gateways);
    }

    public PaymentGateway gatewayFor(String beanName) {
        return gateways.get(beanName);
    }
}
~~~

With `Map<String, T>`, keys are bean names and values are bean instances. This is useful for an internal registry, but if keys are used as public business identifiers, define a registry with explicit domain keys rather than forcing the domain to depend on bean names.

### 6.3. Injecting `ObjectProvider`

`ObjectProvider` allows deferring resolution and inspecting candidate counts:

~~~java
@Component
public class OptionalPaymentFeature {
    private final ObjectProvider<PaymentGateway> gateways;

    public OptionalPaymentFeature(ObjectProvider<PaymentGateway> gateways) {
        this.gateways = gateways;
    }

    public void process(PaymentRequest request) {
        PaymentGateway gateway = gateways.getIfUnique();
        if (gateway != null) {
            gateway.charge(request);
        }
    }
}
~~~

`ObjectProvider` offers operations such as `getObject`, `getIfAvailable`, `getIfUnique`, and `stream`. `getIfAvailable` returns `null` if no bean exists, but still throws an error if multiple candidates exist without resolving to a unique bean. `getIfUnique` returns the bean if a unique candidate exists under resolution rules; if none exists or no unique candidate can be determined, the result is `null`. Use this API when optionality is part of the contract, not merely to hide missing required configuration errors.

### 6.4. `Optional`, `@Nullable`, and `required=false`

For dependencies that may be absent, express optionality explicitly with `Optional<T>`, `@Nullable`, or `ObjectProvider<T>`. `@Autowired(required = false)` also exists for field or method injection, but can leave objects constructed in a hard-to-notice state missing dependencies.

If a dependency is truly required, let startup fail early. If it is optional, model the absent state explicitly and define behavior when no bean exists.

## 7. `@Bean` Methods and Dependency Resolution

Parameters of a `@Bean` method are also autowired by Spring:

~~~java
@Configuration
public class CheckoutConfiguration {
    @Bean
    CheckoutService checkoutService(
            @Qualifier("card") PaymentGateway gateway,
            OrderRepository orders) {
        return new CheckoutService(gateway, orders);
    }
}
~~~

The container resolves parameters before invoking the bean creation method. Thus, qualifiers and resolution rules apply similarly to constructor injection.

### 7.1. Avoid Calling `@Bean` Methods Directly Like Regular Factories

In a `@Configuration` class in full configuration mode, Spring can proxy `@Bean` methods to ensure calls between `@Bean` methods return container-managed beans. In lite configuration, such as a `@Component` containing `@Bean` methods, direct Java calls between methods can create new objects under ordinary method-call semantics.

If one bean needs another bean, declaring the dependency via `@Bean` method parameters is clearer:

~~~java
@Bean
PaymentRouter paymentRouter(List<PaymentGateway> gateways) {
    return new PaymentRouter(gateways);
}
~~~

This keeps dependencies in metadata that the container can inspect and resolve.

## 8. Profiles and Bean Registration Conditions

Many applications want only one implementation active in a given environment:

~~~java
@Configuration
@Profile("production")
class ProductionPaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway() {
        return new CardPaymentGateway();
    }
}
~~~

Another configuration can supply a mock implementation for development or test. Profiles determine which bean definitions are registered in the running context.

### 8.1. Profiles Do Not Automatically Prevent Conflicts

If two profiles are active together and both register `PaymentGateway` while a consumer requests a single bean, the context can still be ambiguous. Ensure profiles are mutually exclusive, use qualifiers, or define an intentional `@Primary`.

### 8.2. Conditional Beans

Spring Boot auto-configuration frequently uses conditions such as `@ConditionalOnClass`, `@ConditionalOnMissingBean`, `@ConditionalOnProperty`, or `@ConditionalOnBean` to register beans when the environment meets criteria.

~~~java
@Configuration
class OptionalClientConfiguration {
    @Bean
    @ConditionalOnProperty(
            prefix = "payments",
            name = "enabled",
            havingValue = "true")
    PaymentClient paymentClient() {
        return new PaymentClient();
    }
}
~~~

If the condition does not match, the bean definition may not be registered. A consumer requiring that bean unconditionally will cause the context to fail unless a fallback or matching condition exists.

### 8.3. Conditions Must Be Consistent with Consumers

If `PaymentClient` is created only when `payments.enabled=true`, consumers depending on it must also be appropriately conditional or accept an optional dependency. If only the provider bean is conditional while the consumer is always created, `NoSuchBeanDefinitionException` is the expected result.

## 9. What Is a Circular Dependency?

A dependency graph should be orderable for bean creation. A dependency cycle appears when one bean needs another bean, and that bean in turn needs the first bean.

~~~mermaid
flowchart LR
    A["OrderService"] --> B["PaymentService"]
    B --> C["InventoryService"]
    C --> A
~~~

Constructor cycle example:

~~~java
@Service
public class OrderService {
    public OrderService(PaymentService paymentService) {
    }
}

@Service
public class PaymentService {
    public PaymentService(OrderService orderService) {
    }
}
~~~

To create `OrderService`, Spring needs `PaymentService`. To create `PaymentService`, Spring in turn needs `OrderService`. Neither bean can complete its constructor before the other exists.

### 9.1. Constructor Cycles Cannot Be Solved by Partial Object Creation

Constructor injection requires dependencies to be available before the constructor finishes. With a pure constructor cycle, the container cannot create a complete instance to supply to the other. Spring typically throws `BeanCurrentlyInCreationException` and context startup fails.

### 9.2. Setter or Field Cycles May Be Handled in Some Cases

For singletons, Spring Framework has an early reference mechanism allowing certain property/setter injection cycles to be resolved by exposing an early reference before the bean finishes initialization.

However, this capability depends on scope, how the bean is created, proxies, and version/configuration. It is not a general guarantee for every cycle. Prototype beans or cycles involving complex factories typically cannot be handled the same way.

### 9.3. Modern Spring Boot Rejects Circular References by Default

Since version 2.6, Spring Boot disallows circular references in `ApplicationContext` by default. Some configurations can re-enable them via `spring.main.allow-circular-references`, but that should only be an intentional transitional measure while untangling legacy systems. New designs should eliminate dependency cycles.

## 10. How to Eliminate Circular Dependencies

Circular dependencies usually indicate that responsibilities between components have not been separated properly or that a direction of control is inverted.

### 10.1. Extract a Coordinating Service

Suppose `OrderService` needs `PaymentService`, while `PaymentService` needs to call `OrderService` to update status. You can create a coordinating service:

~~~mermaid
flowchart TD
    A["CheckoutCoordinator"] --> B["OrderService"]
    A --> C["PaymentService"]
    B --> D["OrderRepository"]
    C --> E["PaymentGateway"]
~~~

`CheckoutCoordinator` drives the workflow. `OrderService` manages orders; `PaymentService` executes payments. The two services do not need to call back into each other.

### 10.2. Use Events to Invert Dependency Direction

If a component only needs to notify about an occurrence, it can publish an event instead of calling the back-referencing service directly:

~~~java
public record PaymentCompleted(String orderId) {
}

@Service
public class PaymentService {
    private final ApplicationEventPublisher events;

    public PaymentService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void complete(String orderId) {
        // Complete payment operation.
        events.publishEvent(new PaymentCompleted(orderId));
    }
}

@Component
public class OrderPaymentListener {
    public void onPaymentCompleted(PaymentCompleted event) {
        // Update order status.
    }
}
~~~

In a real application, the listener must be registered with `@EventListener` or an appropriate listener mechanism. Internal Spring events run synchronously by default; if asynchronous or durable processing is needed, executor, transaction, and delivery semantics must be designed separately.

### 10.3. Use Interfaces Pointing Toward Abstractions

If module A needs to call a capability provided by module B, have A depend on a stable interface. The implementation can live in an integration module. This reduces circular dependencies between modules and keeps architectural boundaries clear.

### 10.4. `ObjectProvider` or `@Lazy` Only Defers the Resolution Point

`ObjectProvider` and `@Lazy` can defer fetching a dependency:

~~~java
@Service
public class PaymentService {
    private final ObjectProvider<OrderService> orders;

    public PaymentService(ObjectProvider<OrderService> orders) {
        this.orders = orders;
    }
}
~~~

This sometimes breaks an initialization cycle because the dependency is only requested when a method runs. However, the logical graph still has a cycle. If two services call back and forth, the application can still suffer recursion, coupling, or runtime errors. Use them as an explicit lifecycle decision, not to conceal a circular design.

## 11. `@Lazy` and Bean Lifecycle

`@Lazy` can be placed on a bean definition to defer initialization or on an injection point to create a lazy proxy for the dependency.

~~~java
@Service
public class ReportService {
    private final HeavyAnalyticsService analytics;

    public ReportService(@Lazy HeavyAnalyticsService analytics) {
        this.analytics = analytics;
    }
}
~~~

The proxy lets `ReportService` be created without needing to create `HeavyAnalyticsService` right when the constructor runs. When the proxy is used, the target is resolved.

### 11.1. Lazy Is Not a Fix for All Cycles

If methods of two beans call back and forth, the proxy only defers the point of access. The call cycle still exists. Moreover, missing-bean or ambiguity errors may surface later, on first access rather than at startup.

### 11.2. Lazy Changes When Errors Are Detected

Eager initialization typically surfaces configuration errors early during `ApplicationContext` refresh. Lazy initialization can delay errors until the first request touching the bean. This affects error detection during deployments and health checks.

Use lazy initialization only when the startup benefit is meaningful and tests exercise that bean before release.

## 12. Scope and Circular Dependencies

Spring supports multiple scopes such as singleton, prototype, and web request/session scopes in appropriate environments.

### 12.1. Singleton

A singleton is one instance per bean definition in a container. The early reference mechanism can support certain setter/field cycles between singletons, though proxies and post-processors can complicate the process.

### 12.2. Prototype

Prototype creates a new instance every time the container is asked for the bean. The container does not fully manage its lifecycle after handing the object to the caller. Prototype dependency cycles generally cannot be resolved by early singleton references and can lead to `BeanCurrentlyInCreationException`.

### 12.3. Scoped Proxy

A singleton can reference a request-scoped bean via a scoped proxy. The proxy represents the target in the current active scope. This is a lifecycle mechanism, not a qualifier or a way to resolve multiple beans of the same type.

Do not assume every proxy resolves circular dependencies. Scoped proxies, AOP proxies, and lazy proxies serve different purposes.

## 13. Common Configuration Errors

Spring has distinct exceptions describing bean resolution and creation failures.

| Error | Typical Meaning |
|---|---|
| `NoSuchBeanDefinitionException` | No matching bean found for the requested type/qualifier |
| `NoUniqueBeanDefinitionException` | Multiple candidates exist but no single bean can be chosen |
| `UnsatisfiedDependencyException` | A bean's dependency cannot be supplied; often wraps a deeper cause |
| `BeanCreationException` | Bean instantiation or initialization failed |
| `BeanCurrentlyInCreationException` | A bean currently in creation was requested in an unresolvable cycle |
| `BeanDefinitionOverrideException` | Duplicate bean definition name when overriding is disallowed |

The exception name is a clue to narrow down the issue, but the actual cause usually lies in the deepest cause or injection point details in the stack trace.

### 13.1. `NoSuchBeanDefinitionException`

Example:

~~~text
No qualifying bean of type 'PaymentGateway' available
~~~

Check:

- Is the bean component-scanned?
- Is the configuration class imported?
- Does the active profile exclude that bean?
- Do conditional annotations match?
- Is the bean type compatible with the injection point?
- Did qualifiers filter out all candidates?

### 13.2. `NoUniqueBeanDefinitionException`

Example:

~~~text
expected single matching bean but found 2: cardGateway,bankGateway
~~~

Check:

- Does the consumer truly need a single implementation?
- If one bean is needed, which `@Qualifier` or `@Primary` expresses intent?
- If all are needed, should `List` or `Map` be injected?
- Are two configuration classes both registering the same abstraction?
- Which profiles or auto-configurations are active together?

Do not fix this by renaming beans arbitrarily. Different names do not remove ambiguity when both match by type.

### 13.3. `UnsatisfiedDependencyException`

This is typically an outer wrapper exception showing which bean could not be created because which dependency failed. Read the `Caused by` chain to find the root error, such as a missing bean, multiple candidates, constructor failure, or an exception in a factory method.

### 13.4. `BeanCurrentlyInCreationException`

This error typically suggests a circular dependency or a bean being requested while it has not finished being created. Check the dependency chain in the message, constructors, and methods calling into the container during initialization.

## 14. Reading Spring Boot's Condition Report

Auto-configuration can create or skip beans based on classpath, properties, other beans, and profiles. When a bean does not appear, you need to know which condition did not match.

Run the application with condition evaluation debugging:

~~~shell
java -jar app.jar --debug
~~~

Spring Boot can print the Condition Evaluation Report, showing which auto-configurations matched or did not match and why.

For applications with Actuator and appropriate endpoint configuration, the `conditions` endpoint can provide further details on auto-configuration conditions. Restrict access to diagnostic endpoints in production environments.

### 14.1. Checking Component Scanning

By default, `@SpringBootApplication` enables component scanning from the application class's package and its subpackages. If an implementation lies outside the scan area, the bean is not registered even with the right annotations.

You can use `@Import` or intentional scan configuration. Avoid widening scans to the entire classpath if that causes modules to accidentally register unrelated beans.

### 14.2. Checking Profiles and Properties

Record active profiles, property sources, and the condition report when investigating errors. A local configuration may work while production fails due to missing properties or a different profile.

## 15. Testing Bean Resolution

Tests should verify both that the context starts and which implementation is actually injected.

### 15.1. Testing Qualifiers

~~~java
@SpringBootTest
class CheckoutServiceTest {
    @Autowired
    CheckoutService checkoutService;

    @Test
    void usesConfiguredGateway() {
        assertThat(checkoutService.gatewayType()).isEqualTo("card");
    }
}
~~~

This is a conceptual example; the service needs to expose behavior or be tested via business outcomes. Avoid inspecting private fields just to see which bean was injected if public behavior can verify it.

### 15.2. Testing `@Primary` and Multiple Candidates

Create a test configuration with two beans implementing the same interface, mark one `@Primary`, and assert that a single-valued consumer receives the intended implementation. Add a test for `List` to verify both are still present.

### 15.3. Testing Profiles and Conditions

With Spring Boot, `ApplicationContextRunner` is useful for testing auto-configuration and conditions. You can run contexts with different properties and assert whether a bean is registered or absent.

~~~java
new ApplicationContextRunner()
    .withUserConfiguration(OptionalClientConfiguration.class)
    .withPropertyValues("payments.enabled=true")
    .run(context -> {
        assertThat(context).hasSingleBean(PaymentClient.class);
    });
~~~

Test the `payments.enabled=false` case separately to verify the bean is absent. If a consumer has a mandatory dependency, verify that the context fails as designed or that the consumer is also conditional.

### 15.4. Testing Circular Dependencies

A small context test can verify that the graph has no cycles. When testing startup failures, create a dedicated context with minimal configuration and assert the specific exception or root cause; avoid leaving a cycle in the main test suite where it makes messages hard to read.

## 16. Workflow for Investigating Startup Failures

When a Spring `ApplicationContext` fails to start:

1. Identify the first bean reported as failing to create.
2. Read the injection point and requested dependency type.
3. Find the list of candidates and corresponding qualifiers.
4. Check `@Primary`, bean names, generic types, and collection ordering if relevant.
5. Check profiles, component scanning, and conditional configuration.
6. Read the deepest cause instead of only looking at the outermost exception.
7. If it is a cycle, draw the dependency graph and trace the path back to the initial bean.
8. Fix the bean structure or contract, then add a context test to prevent regression.

~~~mermaid
flowchart TD
    A["ApplicationContext startup failed"] --> B["Read root cause and injection point"]
    B --> C{"No candidates?"}
    C -->|Yes| D["Check scan, import, profile, conditions"]
    C -->|No| E{"Multiple candidates?"}
    E -->|Yes| F["Qualifier / Primary / collection"]
    E -->|No| G{"Circular dependency?"}
    G -->|Yes| H["Draw dependency graph and separate responsibilities"]
    G -->|No| I["Check constructor, factory method, post-processor"]
    D --> J["Add context test"]
    F --> J
    H --> J
    I --> J
~~~

## 17. Useful Design Principles

- Declare required dependencies through constructors.
- Use interfaces at module and adapter boundaries.
- Use qualifiers when a consumer has a specific role.
- Use `@Primary` for an intentional default choice.
- Use collections when all implementations are needed.
- Use `ObjectProvider` or `Optional` when a dependency is genuinely optional.
- Apply profiles and conditions consistently across both providers and consumers.
- Keep the dependency graph acyclic.
- Do not use `@Lazy` or setter injection to mask an unexamined cycle.
- Test `ApplicationContext` with important profile/property combinations.
- Log and report conditions sufficiently for diagnosis without exposing secrets.

## 18. Self-Check Exercises

### Exercise 1: Two Implementations

A `NotificationSender` interface has `EmailSender` and `SmsSender`. Design a consumer that requires SMS using a qualifier and a default consumer using email via `@Primary`.

### Exercise 2: Bean Names and Qualifiers

Explain why renaming classes or `@Bean` methods is not a sustainable way to resolve ambiguity. When should a custom qualifier be used?

### Exercise 3: One Bean or All Beans?

A system has multiple `PriceRule` beans sharing an interface and needs to apply all rules in order. Choose the injection type and how to declare ordering.

### Exercise 4: Optional Dependencies

A module can integrate `MetricsExporter` if the bean exists. Compare `Optional`, `ObjectProvider`, and `@Autowired(required=false)`, then choose one.

### Exercise 5: Constructor Cycle

`OrderService` needs `PaymentService` and `PaymentService` needs `OrderService`. Draw the dependency graph and propose how to separate responsibilities or use events.

### Exercise 6: Conditional Beans

`PaymentClient` is created only when `payments.enabled=true`, yet `CheckoutService` always requires `PaymentClient`. Explain the failure when the property is false and propose two ways to fix it.

### Exercise 7: Analyzing Startup Failures

Given the error `expected single matching bean but found 2`, list the information to inspect before changing configuration.

## 19. Takeaways

The Spring container resolves dependencies from bean definitions and injection points. When multiple beans share a type, clarify whether the consumer needs a default bean, a specific role, or the entire set of implementations. `@Primary` and `@Qualifier` serve single-valued selection; collections and `ObjectProvider` serve multi-bean needs or intentional deferral.

Circular dependencies reflect a cyclic dependency graph. Constructor cycles cannot complete via partial object creation; setter/field cycles are only supported in certain singleton cases and should not be an architectural foundation. When startup fails, read the root cause, injection point, profiles, and condition report to determine why candidates are missing, ambiguous, or cannot be created. Keep the dependency graph clearly directed and test `ApplicationContext` to catch configuration errors early.
