# Verifying Metadata Against Runtime Behavior Instead of Reading Annotations Alone

In Spring, annotations and declarative configuration normally describe the role of a class, bean, method, or policy that an application wants applied. Yet the mere presence of an annotation in source code does not prove the corresponding behavior is active. Spring must discover the metadata, turn it into bean definitions or processing rules, create objects, run post-processors, and sometimes wrap objects in proxies. Only when calls pass through the right mechanism do behaviors like transactions, caching, or async execution take effect.

Therefore, when investigating a Spring application, verify at least three layers:

1. **Declarative metadata:** annotations, attributes, profiles, and external configuration.
2. **Runtime structure:** bean definitions, bean instances, dependencies, and proxies/advisors.
3. **Observable behavior:** whether calls enter interceptors, transactions open, caches are used, and outputs match expectations.

This article focuses on tracing from metadata to actual behavior, while highlighting cases where annotations are present yet Spring does not apply the effect developers expect.

## 1. Annotations Mean Something Only When Spring Has a Consumer

A Java annotation is just metadata. Spring Framework or Spring Boot must have a component that reads that metadata and turns it into behavior.

Example:

~~~java
@Service
public class OrderService {
    public void placeOrder() {
        // business processing
    }
}
~~~

`@Service` does not create an object by itself. Component scanning finds classes carrying matching stereotype annotations and registers bean definitions in `ApplicationContext`. The container then creates beans according to definitions and manages dependencies, scopes, and lifecycles.

Similarly:

| Metadata | Spring Consumer | Behavior That Can Be Created |
|---|---|---|
| `@Component`, `@Service`, `@Repository` | Component scanner and container | Register bean |
| `@Configuration`, `@Bean` | Configuration class parser | Register bean definitions from methods |
| `@Autowired` | Dependency injection infrastructure | Resolve and assign dependencies |
| `@Transactional` | Transaction infrastructure and AOP proxy | Wrap calls in a transaction |
| `@Async` | Async infrastructure and proxy | Dispatch calls to an executor |
| `@Cacheable` | Cache interceptor and `CacheManager` | Read/write cache around calls |
| `@Profile`, `@Conditional` | Environment and condition evaluation | Select configurations/beans to register |

If a package is not scanned, a condition is unsatisfied, or infrastructure is not enabled, metadata can sit on a class without creating the corresponding bean or interceptor.

## 2. From Metadata to `ApplicationContext`

`ApplicationContext` does not just read annotations and immediately invoke methods. During startup, Spring builds a bean model and prepares object-management mechanisms.

A conceptual flow:

~~~text
Application starts
       |
       v
Load configuration sources
       |
       v
Parse @Configuration / @ComponentScan / @Import
       |
       v
Register BeanDefinitions
       |
       v
Evaluate profiles and conditions
       |
       v
Run BeanFactoryPostProcessors
       |
       v
Instantiate beans and inject dependencies
       |
       v
Run BeanPostProcessors
       |
       v
Wrap selected beans with proxies if needed
       |
       v
ApplicationContext ready
~~~

The detailed order has many branches and differs across configuration styles. The diagram shows that metadata must pass through processing stages before becoming runtime beans or behaviors.

### `BeanDefinition` vs. Bean Instance

A `BeanDefinition` is the description the container uses to create and manage a bean. It can hold:

- Bean class or factory method.
- Scope such as singleton, prototype, or custom scope.
- Lazy initialization.
- Constructor arguments and property values.
- `depends-on` relationships.
- Init method and destroy method.
- Primary, qualifiers, and related metadata.

A bean instance is the actual object created from the definition. A bean definition can exist while the object is not yet instantiated if lazy; instantiation can also fail due to missing dependencies or constructor errors.

When debugging, distinguish:

| Question | Where to Inspect |
|---|---|
| Did Spring detect this class? | Component scan and `BeanDefinition` |
| How is the bean created? | `BeanDefinition`, factory method, and constructor |
| Has the bean been instantiated? | `ApplicationContext` and lifecycle |
| Is the bean wrapped in a proxy? | Runtime bean instance |
| Is the method intercepted? | Proxy, advisors, and actual call path |

Simply searching for annotations in source code does not answer these questions.

## 3. Component Scanning and Java Configuration

Spring typically registers beans from component scanning, `@Bean` methods, or import mechanisms.

### Component Scanning

~~~java
@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

`@SpringBootApplication` is a composite annotation combining configuration, auto-configuration, and component scanning roles. By default, component scanning usually starts from the package containing the application class and traverses subpackages.

A class outside the scan scope can carry `@Service` yet remain unregistered. Scan scopes can be declared explicitly:

~~~java
@SpringBootApplication(
    scanBasePackages = {
        "com.example.shop",
        "com.example.shared"
    }
)
public class ShopApplication {
}
~~~

When investigating a missing bean, inspect the application class package, `scanBasePackages`, include/exclude filters, and import configuration before concluding an annotation failed.

### Registering Beans with `@Bean`

~~~java
@Configuration
public class PaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway() {
        return new HttpPaymentGateway();
    }
}
~~~

Here Spring reads method metadata and registers a bean definition with factory method `paymentGateway`. The bean is created when the container needs an instance according to its scope and lifecycle.

Dependencies can be injected via method parameters:

~~~java
@Bean
PaymentService paymentService(
        PaymentGateway gateway,
        AuditService auditService) {
    return new PaymentService(gateway, auditService);
}
~~~

This exposes dependencies right in the factory method signature and lets the container resolve dependencies along the bean graph.

### Full Configuration vs. Lite Configuration

With default `@Configuration`, Spring can use CGLIB enhancement to handle calls between `@Bean` methods so beans are retrieved via the container. However, if configuration uses:

~~~java
@Configuration(proxyBeanMethods = false)
public class LiteConfiguration {
    @Bean
    Engine engine() {
        return new Engine();
    }

    @Bean
    Vehicle vehicle() {
        return new Vehicle(engine());
    }
}
~~~

then calling `engine()` directly inside `vehicle()` is an ordinary Java call. It may create a fresh `Engine` instead of fetching the singleton bean from the container. Inject via parameters instead:

~~~java
@Bean
Vehicle vehicle(Engine engine) {
    return new Vehicle(engine);
}
~~~

This is a clear example of declarative metadata differing from runtime behavior: both have `@Bean`, yet `proxyBeanMethods` determines how calls between factory methods are processed.

## 4. `BeanFactoryPostProcessor` and `BeanPostProcessor`

These two post-processor types play distinct roles and are often where Spring infrastructure turns metadata into behavior.

### `BeanFactoryPostProcessor`

`BeanFactoryPostProcessor` operates on bean metadata before application beans are instantiated en masse. It can read or modify `BeanDefinition`s.

`BeanDefinitionRegistryPostProcessor` is a variant able to register additional `BeanDefinition`s. Spring's annotation-configuration machinery uses this phase to parse configurations and register beans.

For example, `ConfigurationClassPostProcessor` processes Java configuration, `@ComponentScan`, `@Import`, and `@Bean` methods to register bean definitions.

### `BeanPostProcessor`

`BeanPostProcessor` operates on objects during bean creation, before and after initialization callbacks. It can inspect, enrich, or return a wrapped object.

Spring's infrastructure components use this mechanism to create proxies for beans requiring AOP, transactions, async, or other features.

### Why Distinguish the Two?

| Component | Primary Target | Timing |
|---|---|---|
| `BeanFactoryPostProcessor` | `BeanDefinition` and `BeanFactory` metadata | Before application beans are instantiated |
| `BeanDefinitionRegistryPostProcessor` | Registry of `BeanDefinition`s | Definition registration phase |
| `BeanPostProcessor` | Bean instance | During bean initialization |

If a bean definition looks right yet the final instance behaves differently, inspect how `BeanPostProcessor`s and proxy creators modified the object.

## 5. Configuration Conditions: Annotations Can Be Intentionally Skipped

Spring Boot auto-configuration uses conditions to register configuration only when the environment matches.

Example:

~~~java
@Configuration
@ConditionalOnProperty(
    prefix = "payment",
    name = "enabled",
    havingValue = "true"
)
public class PaymentAutoConfiguration {
    @Bean
    PaymentGateway paymentGateway() {
        return new HttpPaymentGateway();
    }
}
~~~

If `payment.enabled` does not equal `true` per the declared condition, the configuration is not applied. The class and annotations still exist in bytecode, yet the bean may be absent from the context.

Common conditions:

- `@ConditionalOnClass`: applies only when required classes are on the classpath.
- `@ConditionalOnMissingBean`: registers configuration only if no matching bean exists yet.
- `@ConditionalOnBean`: requires another bean to already be registered.
- `@ConditionalOnProperty`: depends on properties in `Environment`.
- `@Profile`: applies only under active profiles.

### Auto-Configuration Can Back Off

Many auto-configurations are designed to back off when the application already supplies a custom bean. For example, `@ConditionalOnMissingBean` lets applications replace default implementations.

Thus, not seeing a default bean is not necessarily an error. An application-registered bean may have caused the condition to stop matching.

### Configuration Ordering Matters

Some conditions depend on bean definitions already registered at evaluation time. Auto-configurations can declare before/after ordering to control that relationship. If a custom configuration registers beans late or in the wrong phase, condition outcomes may differ from expectations.

Do not rely on file order or annotation order in source code. Use Spring-supported ordering/import mechanisms and inspect the condition evaluation report.

## 6. `@Transactional`: Metadata Only Works Through Transaction Infrastructure

Example:

~~~java
@Service
public class OrderService {
    @Transactional
    public void placeOrder(Order order) {
        orderRepository.save(order);
        inventoryService.reserve(order);
    }
}
~~~

`@Transactional` describes transaction attributes. Spring's transaction infrastructure reads that metadata and builds advisors/interceptors around matching calls. Interceptors coordinate with the corresponding `PlatformTransactionManager` or `ReactiveTransactionManager`.

A proxied call can follow this flow:

~~~text
Caller
  |
  v
Spring AOP proxy
  |
  v
Transaction interceptor
  |
  +--> Begin/join transaction
  |
  v
OrderService method
  |
  v
Commit or roll back according to outcome
~~~

The method body does not manually invoke begin/commit. The transaction interceptor handles that based on metadata and the transaction manager.

### Conditions to Verify

- Is transaction management enabled or auto-configured?
- Does a matching transaction manager exist in the context?
- Is the bean created and managed by Spring?
- Does the call pass through the proxy?
- Is the method within supported proxy/advisor scope?
- Was an exception caught and swallowed before the interceptor observed it?
- Do rollback rules match the exception type?

### Self-Invocation

~~~java
public void processBatch() {
    saveOne(); // direct call on this
}

@Transactional
public void saveOne() {
    // write data
}
~~~

In proxy-based AOP, calling `saveOne()` from `processBatch()` runs directly on the current object without crossing the proxy. Therefore, `@Transactional` on `saveOne()` is generally not triggered for self-invocation.

Common solutions include placing the transaction boundary on a method invoked via a bean proxy, moving the method to another bean, or using an explicit transaction design. Do not self-inject your own proxy merely to mask unclear business boundaries.

### Default Rollback Rules

Under standard transaction declarations, Spring defaults to rolling back on unchecked exceptions (`RuntimeException`) and `Error`; checked exceptions do not automatically trigger rollback under default rules. You can declare explicitly:

~~~java
@Transactional(rollbackFor = IOException.class)
public void importOrders() throws IOException {
    // ...
}
~~~

Test success cases, unchecked exceptions, and checked exceptions. Do not assume every exception rolls back merely because a method carries `@Transactional`.

## 7. Proxy Types and Invocation Limits

Spring AOP typically uses one of two proxy types:

- JDK dynamic proxies implement the target's interfaces.
- Class-based proxies use subclassing, typically via CGLIB.

Proxy type affects which methods can be intercepted:

| Case | What to Watch For |
|---|---|
| JDK proxy | Callers usually interact through interfaces implemented by the proxy |
| Class-based proxy | Cannot subclass `final` classes; `final` methods cannot be overridden to intercept |
| `private` methods | Not join points overridable by a proxy subclass |
| Self-invocation | Does not cross the proxy in standard proxy mode |
| Objects made with `new` | Not managed by the container; no Spring proxy |

Do not look only at annotations on the target class. Verify whether the object callers actually receive is a proxy and whether calls cross that proxy.

You can inspect:

~~~java
Object bean = applicationContext.getBean("orderService");

System.out.println(AopUtils.isAopProxy(bean));
System.out.println(AopUtils.isJdkDynamicProxy(bean));
System.out.println(AopUtils.isCglibProxy(bean));
~~~

If the bean is `Advised`, you can list applied advisors:

~~~java
if (bean instanceof Advised advised) {
    for (Advisor advisor : advised.getAdvisors()) {
        System.out.println(advisor);
    }
}
~~~

This is a diagnostic tool. Do not write business logic that depends on whether a bean is a proxy.

## 8. `@Async`: Annotated Methods May Not Run on Another Thread

Example:

~~~java
@Configuration
@EnableAsync
public class AsyncConfiguration {
}

@Service
public class NotificationService {
    @Async
    public CompletableFuture<Void> sendNotification(String recipient) {
        notificationClient.send(recipient);
        return CompletableFuture.completedFuture(null);
    }
}
~~~

`@EnableAsync` registers the infrastructure needed to process `@Async`. When calls pass through the proxy, the interceptor dispatches work to a configured `TaskExecutor` or appropriate default executor.

### Reasons `@Async` Has No Effect

- Async processing is not enabled.
- The bean is not Spring-managed.
- The call is a self-invocation.
- The method is invoked via a non-proxied path.
- The executor is misconfigured or rejects tasks.
- Callers misunderstand return types and completion timing.

With `void`-returning methods, exceptions thrown inside tasks are not propagated directly back to callers like synchronous calls; configure async exception handling. With `Future`/`CompletableFuture`, callers observe outcomes or errors through the future.

Async does not automatically guarantee durable task persistence. If the process stops, tasks queued in an in-memory executor can be lost. Work needing delivery guarantees should use queues or durable job persistence.

## 9. `@Cacheable`: Verify Both Proxies and Cache Backends

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
}

@Service
public class CatalogService {
    @Cacheable(cacheNames = "products", key = "#p0")
    public Product findProduct(String productId) {
        return productRepository.findById(productId);
    }
}
~~~

Spring's Cache abstraction reads `@Cacheable` metadata and wraps the method in an interceptor. The interceptor uses `CacheManager` to locate the cache, build keys, read entries, or invoke the method and store results.

The example uses `#p0` to reference the first parameter without depending on whether `productId` is retained in bytecode. If using `#productId`, ensure parameter-name metadata is preserved by the compiler or discoverable by Spring.

An annotation present while caching does not work can stem from:

- Caching is not enabled.
- The bean is unmanaged or not called through its proxy.
- `CacheManager` lacks the matching cache or is misconfigured.
- Key expression mismatches parameters.
- Caching is bypassed by `condition`/`unless`.
- The method is invoked internally.
- A method with side effects is cached as though it were a pure read.

Caching suits results reusable by key with clear invalidation policies. Do not cache state-mutating methods merely for speed.

## 10. Multiple Annotations on One Method: Advice Order Is Part of Behavior

A method can carry `@Transactional`, `@Async`, `@Cacheable`, or custom annotations together. Processing order cannot be inferred from the order annotations are written in source code.

Spring AOP builds an advisor/interceptor chain. Order depends on `order`/`Ordered` settings, advisor types, and framework mechanisms.

For instance, combining async and transactions can create major differences:

- If a transaction wraps submitting the task, the transaction may end before work on the other thread executes.
- If a transaction opens inside the async worker thread, it is a distinct transaction from the caller's.
- Thread-bound transactions do not automatically transfer to new threads.

Therefore, decide whether the transaction belongs to submission or to the background work itself. You can place a dedicated worker bean with `@Transactional` so the transaction opens on the executing thread.

With multiple advisors:

1. Identify which interceptors are actually registered.
2. Inspect chain order on the runtime proxy.
3. Write integration tests verifying transactions, threads, and side effects.
4. Avoid combining annotations when ordering and failure boundaries cannot be clearly explained.

## 11. Composed Annotation Metadata and Lookup Rules

Spring supports meta-annotations and composed annotations. For example, `@RestController` combines controller semantics with response body semantics; `@SpringBootApplication` combines core configuration annotations.

Custom annotations can be defined:

~~~java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Service
public @interface DomainService {
}
~~~

A class carrying `@DomainService` can be recognized by component scanning as a service stereotype via its meta-annotation.

Spring also has a merged-annotation system handling meta-annotations, `@AliasFor` attributes, and hierarchy lookup rules. This is far richer than calling `getAnnotation` directly on a class and assuming you see all metadata.

When debugging custom annotations, verify:

- Is the annotation placed on annotation types with the right `@Target`?
- Does Spring's consumer support meta-annotations at that location?
- Are `@AliasFor` mappings required?
- How is metadata prioritized across class, superclass, interface, and method?
- Are there conflicting declarations?

Do not assume every annotation inherits like Java's `@Inherited`. Spring's merged metadata lookup rules are a framework-specific contract.

## 12. External Configuration and Annotations Are Distinct Metadata Sources

Annotations usually hold static metadata bound to code. External configuration supplies values changeable per environment or at deployment time.

Example:

~~~java
@ConfigurationProperties(prefix = "payment")
public class PaymentProperties {
    private boolean enabled;
    private Duration timeout = Duration.ofSeconds(3);

    // getters and setters
}
~~~

For Spring Boot to register this class, enable properties scanning with `@ConfigurationPropertiesScan` or register explicitly via `@EnableConfigurationProperties(PaymentProperties.class)`. Placing `@ConfigurationProperties` on a class alone does not mean every package is automatically scanned.

~~~yaml
payment:
  enabled: true
  timeout: 2s
~~~

`@ConfigurationProperties` describes how data binds from `Environment` into a typed object. `enabled` and `timeout` values come from external configuration rather than being hardcoded in annotations.

`@ConditionalOnProperty` also uses `Environment` to decide whether to register configuration. When debugging, check:

- Did the property come from a file, environment variable, command line, or another source?
- Which profile is active?
- Did another source override the value?
- What is the effective value after binding?
- By what rule did the condition evaluate the property?

Do not dump the entire `Environment` or configuration properties into logs because they can contain secrets. Use secured diagnostic endpoints/tools exposing only non-sensitive details.

## 13. Inspecting `ApplicationContext` and `BeanDefinition`

When a bean does not appear as expected, inspect the context in tests or diagnostic code:

~~~java
ConfigurableApplicationContext context =
    (ConfigurableApplicationContext) applicationContext;
ConfigurableListableBeanFactory beanFactory =
    context.getBeanFactory();

String[] names = beanFactory.getBeanDefinitionNames();

for (String name : names) {
    BeanDefinition definition =
        beanFactory.getBeanDefinition(name);

    System.out.println(
        name + " -> " + definition.getBeanClassName()
    );
}
~~~

Not every `BeanDefinition` has a direct `beanClassName`; factory methods or suppliers can be used. When needed, inspect:

- `getFactoryBeanName()`
- `getFactoryMethodName()`
- `getScope()`
- `isLazyInit()`
- `getResourceDescription()`
- `getRole()`

To inspect the actual bean instance:

~~~java
Object bean = applicationContext.getBean("paymentGateway");
System.out.println(bean.getClass().getName());
~~~

The instance class may be a proxy or wrapper class instead of the original implementation class. That is why both definitions and instances must be checked.

## 14. Spring Boot Runtime Observability Tools

Spring Boot provides several ways to inspect registered configuration and beans.

### Condition Evaluation Report

Starting the application with debug enabled displays the auto-configuration condition report. It shows which configurations matched, which did not, and which conditions caused exclusions.

This is a good starting point when an auto-configured bean is missing.

### Spring Boot Actuator

If Actuator is added and endpoints are exposed and secured properly, several endpoints assist diagnostics:

| Endpoint | Diagnostic Data |
|---|---|
| `/actuator/beans` | Beans registered in the context |
| `/actuator/conditions` | Condition evaluation outcomes |
| `/actuator/mappings` | Request mappings |
| `/actuator/configprops` | Bound configuration properties |
| `/actuator/env` | Environment properties and sources |

These endpoints can expose bean names, internal configuration, or sensitive data. Never open them publicly without restriction; expose only what is needed with proper authentication, authorization, and masking.

### Logging

For deeper tracing, enable selective logging for relevant Spring packages:

- `org.springframework.context.annotation`
- `org.springframework.beans.factory.support`
- `org.springframework.aop`
- `org.springframework.transaction`
- `org.springframework.cache`
- `org.springframework.scheduling`

Avoid leaving `TRACE` enabled across all of Spring in production long-term. Excessive logging adds overhead and obscures relevant signals.

## 15. Testing Metadata and Runtime Behavior

A unit test asserting only that an annotation exists is insufficient. Verify that `ApplicationContext` actually creates the right beans, proxies, and runtime behaviors.

### Context Tests

For auto-configuration, `ApplicationContextRunner` helps spin up a lightweight context and vary properties and classpath conditions without booting the whole application.

~~~java
new ApplicationContextRunner()
    .withUserConfiguration(PaymentAutoConfiguration.class)
    .withPropertyValues("payment.enabled=true")
    .run(context -> {
        assertThat(context)
            .hasSingleBean(PaymentGateway.class);
    });
~~~

Include cases where the property is disabled or missing to confirm the bean is not registered.

### Proxy Tests

~~~java
@SpringBootTest
class OrderServiceIntegrationTest {
    @Autowired
    OrderService orderService;

    @Test
    void serviceIsManagedAndProxiedWhenRequired() {
        assertThat(AopUtils.isAopProxy(orderService)).isTrue();
    }
}
~~~

This test makes sense only when `OrderService` genuinely requires an advisor that creates a proxy. Do not assert that every service must be a proxy.

### Transaction Behavior Tests

You can inspect active transaction status inside a method:

~~~java
boolean transactionActive =
    TransactionSynchronizationManager
        .isActualTransactionActive();
~~~

Invoke the method via an injected bean from the context and test success paths, exceptions, and self-invocation if the architecture involves them. Tests must not merely call `new OrderService()` since unmanaged instances bypass Spring proxies.

### Async and Cache Tests

- For `@Async`, verify execution runs on a different thread from the caller when required; test errors via `Future` or `AsyncUncaughtExceptionHandler`.
- For `@Cacheable`, verify subsequent calls return cached results, keys are accurate, and cache invalidation works.
- With multiple advisors, verify ordering and transaction boundaries through observable outcomes rather than relying solely on proxy class names.

## 16. Workflow for Tracing from Annotation to Behavior

When an annotation does not produce the expected effect, trace in order:

1. Identify whether the annotation belongs to Java, Spring Framework, Spring Boot, or another library.
2. Read its definition, target, retention, attributes, and meta-annotations.
3. Locate the consumer: scanner, configuration parser, condition, post-processor, advisor, or interceptor.
4. Check whether the class falls under component scan/import scope.
5. Check profiles, properties, and condition evaluation.
6. Confirm the `BeanDefinition` is registered and inspect its source/factory method.
7. Confirm the bean instance is created with the right dependencies injected.
8. Check whether the bean is proxied and inspect its advisor chain.
9. Verify actual calls cross the proxy rather than hitting self-invocation.
10. Check the executor, transaction manager, cache manager, or infrastructure required by the interceptor.
11. Observe side effects and final outcomes via integration tests.
12. Document activation conditions and behavioral limits so others can reproduce them.

This workflow separates four failure categories:

- Metadata was not discovered.
- Metadata was discovered, but conditions did not match.
- Bean was created, but infrastructure/proxies were not applied.
- Proxy exists, yet call paths or runtime dependencies did not trigger behavior as intended.

## 17. Design Principles So Metadata Never Obscures Behavior

- Use annotations for concise, stable intent with clear consumers.
- Keep environment-varying settings in configuration properties or appropriate configuration sources.
- Avoid deeply nested composed annotations whose names obscure their effects.
- Document bean registration conditions and interceptor application conditions.
- Design bean boundaries so calls needing AOP actually cross proxies.
- Never assume annotation source order determines advice order.
- Cover critical transaction, async, and cache behavior in integration tests.
- Provide observability into bean definitions, proxies, and condition reports.
- Secure diagnostic endpoints and never log secrets.
- Explicitly note differences between declared metadata and runtime-verified behavior.

## Conclusion

In Spring, annotations only describe metadata; the container and infrastructure decide how they turn into beans, proxies, or interceptors. You must trace the full path from component scanning and configuration parsing, through `BeanDefinition`, condition evaluation, post-processors, bean instances, and proxies, to real method calls. `@Transactional`, `@Async`, and `@Cacheable` all rely on matching infrastructure and call paths; self-invocation, objects made with `new`, unmet conditions, or missing managers/executors can stop annotations from producing expected behavior. Inspect both metadata and runtime objects, using condition reports, Actuator, logging, and integration tests to verify behavior. When declarations trace cleanly to consumers and observable results, Spring integration preserves declarative benefits without turning the framework into an opaque black box.
