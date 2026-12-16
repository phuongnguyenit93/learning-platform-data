# Proxies, Internal Calls, and Cases Where Declarative Behavior Is Not Applied

## 1. Annotations Do Not Execute Behavior on Their Own

In Spring, many features are described using annotations:

- `@Transactional` declares transaction boundaries.
- `@Async` declares that a method executes asynchronously.
- `@Cacheable` declares that results can be stored in a cache.
- `@Retryable` from Spring Retry declares retry policies when calls fail.
- `@PreAuthorize` declares authorization conditions before invoking a method.

Annotations provide metadata for Spring to construct behavior. In the proxy-based AOP model, Spring creates a proxy wrapping a bean. The proxy receives calls, runs matching interceptors, and only then forwards to the target object.

Therefore, having an annotation on a method is not enough to guarantee declarative behavior is applied. Calls must go through the right proxy, the bean must be Spring-managed, the advisor must be configured, and the method must fall within the scope the proxy can intercept.

A common mistake is calling a method annotated with `@Transactional` from another method in the same class and expecting a new transaction. Internal calls normally go straight to `this` on the target object, bypassing the proxy. The annotation remains in metadata, yet the interceptor is never invoked.

## 2. The Path of a Call Through a Proxy

Suppose a controller calls a Spring-managed service:

~~~text
Controller
   |
   | calls service.process()
   v
Spring proxy
   |
   +--> Transaction interceptor
   |
   +--> Security interceptor
   |
   +--> Cache / Retry / other advisors
   |
   v
Target object
   |
   v
Actual method execution
~~~

The proxy creates a boundary where behavior can be inserted before and after the method:

1. Receive the call.
2. Find the interceptor chain applicable to the method.
3. Run interceptors in configured order.
4. Invoke the method on the target.
5. Handle the return value or exception.
6. Return the result to the caller.

For example, a transaction interceptor can open a transaction before calling the target, commit when the method succeeds, or roll back according to policy on an exception.

A proxy does not turn methods into a self-executing declarative language. It is a mechanism that executes metadata by wrapping method invocations.

Spring AOP proxies primarily support method-execution join points on managed beans. They do not intercept field reads/writes, constructor object creation, static calls, or arbitrary method calls across the JVM. To intercept broader points, a different mechanism such as AspectJ weaving is required.

## 3. Self-Invocation: Internal Calls Bypass the Proxy

Example:

~~~java
@Service
public class OrderService {

    public void createOrder() {
        saveOrder();
    }

    @Transactional
    public void saveOrder() {
        // Write order data.
    }
}
~~~

If a caller invokes `createOrder` through the Spring proxy, the proxy sees only the `createOrder` call. While the target executes `createOrder`, calling `saveOrder()` is equivalent to `this.saveOrder()`. That is a direct call on the target object.

Actual call path:

~~~text
Caller
  |
  v
Proxy.createOrder()
  |
  v
Target.createOrder()
  |
  | this.saveOrder()
  v
Target.saveOrder()

Does not go back through the proxy
~~~

Consequently, the transaction interceptor is not triggered separately for `saveOrder`. If `createOrder` has no transaction and there is no transaction from the caller, `saveOrder` can run without the declared transaction.

If `createOrder` is already marked `@Transactional` and the external call passes through the proxy, `saveOrder` still runs inside the existing transaction. However, that does not prove the annotation on `saveOrder` was applied; it is merely running inside the context opened by the outer call.

This distinction matters when testing propagation, isolation, timeout, or rollback rules.

## 4. Example with `@Transactional` and Propagation

~~~java
@Service
public class PaymentService {

    public void pay() {
        reserve();
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void reserve() {
        // Reserve funds.
    }
}
~~~

The author may expect `REQUIRES_NEW` to start an independent transaction. Yet if `pay` calls `reserve` via `this`, the call never enters the transaction proxy. `REQUIRES_NEW` is not applied at that point.

If `pay` is already running inside an outer transaction, `reserve` continues using the existing transaction because there is no interceptor to suspend it and create a new one. If `pay` has no transaction, `reserve` does not automatically open one merely because the annotation exists.

Propagation is a policy of the transaction interceptor when the interceptor receives a call. It is not an instruction automatically executed by the JVM when a method begins.

## 5. Fixing Self-Invocation: Splitting Bean Boundaries

A clear design approach is moving the method with its own transaction boundary into another bean:

~~~java
@Service
public class ReservationWriter {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void reserve(Order order) {
        // Reserve funds in a new transaction.
    }
}

@Service
public class PaymentService {
    private final ReservationWriter reservationWriter;

    public PaymentService(ReservationWriter reservationWriter) {
        this.reservationWriter = reservationWriter;
    }

    public void pay(Order order) {
        reservationWriter.reserve(order);
    }
}
~~~

`PaymentService` calls `ReservationWriter` through a Spring-injected reference. That reference can be a proxy. Calls cross `ReservationWriter`'s proxy, giving the transaction interceptor the opportunity to apply `REQUIRES_NEW`.

Advantages:

- Transaction boundaries appear explicitly in the application structure.
- Each bean has a single, easy-to-test responsibility.
- No need to obtain a proxy to oneself.
- Less coupling to AOP implementation details.

Splitting beans helps only if the call actually goes through a Spring-managed bean. Instantiating `ReservationWriter` manually with `new` still bypasses the proxy.

## 6. Another Fix: Placing the Transaction on the Outer Method

If the entire operation belongs in a single transaction, place the annotation on the entry point called by other beans:

~~~java
@Service
public class OrderService {

    @Transactional
    public void createOrder() {
        validate();
        saveOrder();
        writeAuditRecord();
    }

    private void validate() {
        // Validate domain data.
    }

    private void saveOrder() {
        // Persist order.
    }

    private void writeAuditRecord() {
        // Persist audit record.
    }
}
~~~

Here, the proxy opens a transaction before invoking `createOrder`. Internal helper calls run inside the already-opened transaction. Helper methods do not each need their own annotation when they share a single transaction boundary.

This works well when the steps form one atomic unit of work. If one step needs an independent transaction or a separate retry policy, create a distinct proxy boundary or use an explicit coordination mechanism.

## 7. Self-Injection and `AopContext`

A bean can inject its own proxy to call through the proxy:

~~~java
@Service
public class ReportService {
    private final ReportService self;

    public ReportService(@Lazy ReportService self) {
        this.self = self;
    }

    public void generate() {
        self.writeReport();
    }

    @Transactional
    public void writeReport() {
        // Persist report.
    }
}
~~~

Another option is retrieving the current proxy via `AopContext.currentProxy()` if proxy exposure is configured:

~~~java
((ReportService) AopContext.currentProxy()).writeReport();
~~~

These approaches can work around self-invocation in certain cases, but couple code directly to proxies and AOP configuration. Self-injection can make the dependency graph harder to follow; `AopContext.currentProxy()` can throw an exception if the proxy is not exposed or the call does not run inside an appropriate AOP context.

Prefer extracting a collaborator or placing transaction boundaries on outer public methods. Use self-proxying only with a clear architectural reason and thorough tests.

## 8. AspectJ Weaving Differs from Proxy-Based AOP

Proxy-based Spring AOP intercepts calls crossing a proxy. AspectJ weaving can weave advice into bytecode at compile time or load time, depending on configuration.

With weaving, advice can apply at join points inside the same object without callers going through a Spring proxy. Consequently, self-invocation can be handled in the AspectJ model when pointcuts and weaving are configured properly.

| Characteristic | Spring AOP Proxy | AspectJ Weaving |
| --- | --- | --- |
| Mechanism | Proxy wrapping the bean | Weaving advice into bytecode |
| Self-invocation | Not intercepted in proxy mode | Can be intercepted if the join point is woven |
| Join point scope | Mainly method execution on Spring bean proxies | Broader, per the AspectJ pointcut language |
| Configuration | Proxy creator and advisors | Compile-time or load-time weaving |
| Operational complexity | Usually simpler | Requires build agents/weavers and matching classloading setup |

Do not enable weaving just to hide unclear bean boundaries. Weaving is useful when an application genuinely needs broader join points than proxies offer, but increases build, debugging, and operational complexity.

## 9. JDK Dynamic Proxies vs. CGLIB Proxies

Spring AOP typically uses two common proxy families:

**JDK dynamic proxies** generate an object implementing the target's interfaces. Callers normally interact through an interface.

~~~java
public interface OrderOperations {
    void submit(Order order);
}

public class OrderService implements OrderOperations {
    @Override
    public void submit(Order order) {
    }
}
~~~

A JDK proxy intercepts calls to methods declared on the interface. It is not a subclass of `OrderService`. If code asks to inject the concrete `OrderService` type directly while the bean is wrapped in a JDK proxy, type assignment can fail. Injecting via `OrderOperations` avoids coupling to the concrete class.

**CGLIB proxies** generate a subclass of the target class and override overridable methods to intercept calls.

~~~text
OrderService
    ^
    |
GeneratedOrderServiceProxy
    |
    +--> interceptor chain
    |
    +--> target method
~~~

Proxy selection depends on Spring configuration, the target class, interfaces, and class-based proxy options. Do not rely on assuming every application always uses the same proxy type.

With plain AOP configuration, `proxyTargetClass=false` lets Spring use JDK proxies when the target implements suitable interfaces; `proxyTargetClass=true` requests class-based proxies. Spring Boot may choose different defaults from plain Spring Framework via auto-configuration. Inspect actual configuration and injected bean types rather than guessing from class names.

## 10. Limitations of Class-Based Proxies

Because CGLIB creates a subclass, it needs the ability to override methods:

- `final` classes cannot be subclassed.
- `final` methods cannot be overridden to insert interceptors.
- `private` methods cannot be overridden.
- Constructors and `static` methods are not method-execution points interceptable by normal proxies.

Spring Framework supports class-based proxying for methods with suitable visibility; exact details for `protected` and package-private methods depend on version and configuration. `public` methods are the least surprising choice for declarative entry points.

With JDK proxies, callers can only invoke methods exposed on the interfaces implemented by the proxy. A method existing only on the concrete class does not appear on the JDK proxy.

If a `final` or `private` method carries `@Transactional`, the annotation may show up in reflection, yet the proxy cannot intercept calls to that method as intended. Design proxyable entry points and watch for startup warnings.

## 11. Objects Created Manually with `new` Have No Spring Proxy

Example:

~~~java
OrderService service = new OrderService(repository);
service.submit(order);
~~~

This object was created directly by application code and never passed through the container. Spring does not automatically wrap it with transaction, cache, async, or security proxies.

Similarly, an object instantiated inside a method with `new` does not automatically receive Spring post-processors or advisors:

~~~java
public void run() {
    ReportWorker worker = new ReportWorker();
    worker.generate();
}
~~~

If `ReportWorker` needs dependency injection or AOP, let Spring manage it and inject it via constructor. Do not expect annotations to trigger behavior on arbitrary Java objects.

## 12. Constructors and `@PostConstruct` Are Not Normal Proxy Entry Points

During bean creation, the target must be instantiated before the finished proxy is exposed to other beans. Constructors run on the target object, not through an outer proxy.

~~~java
@Component
public class StartupService {
    public StartupService() {
        initialize();
    }

    @Transactional
    public void initialize() {
        // This constructor call is not intercepted by the proxy.
    }
}
~~~

Calling `initialize` from the constructor is self-invocation on the target. The transaction interceptor is not applied.

`@PostConstruct` is likewise a bean initialization lifecycle callback. Do not call methods needing proxy advice from this callback assuming the proxy already wraps the target. The callback runs during initialization before the final proxied bean is published in normal post-processing.

If a startup task needs transactions, move it to another bean and run it after the context has initialized, such as via `ApplicationRunner` or `ApplicationReadyEvent` in a Spring Boot application. Avoid running initialization work multiple times across instances or restarts when unintended.

## 13. `@Transactional`: Conditions for Transactions to Work

A typical transactional call requires:

1. The bean is Spring-managed.
2. Transaction management is enabled or configured by the application platform.
3. A transaction manager matching the resource exists.
4. The call crosses the proxy in proxy mode.
5. The method falls within the scope the proxy can intercept.
6. Metadata is found and interpreted under the right rules.

Example:

~~~java
@Service
public class InventoryService {

    @Transactional
    public void decrement(String sku, int quantity) {
        // Read and update inventory.
    }
}
~~~

Callers must obtain `InventoryService` from the Spring container. Calling an instance made with `new`, or calling `decrement` from another method on the same target via `this`, may leave transaction advice unexecuted.

### Default Rollback

Under Spring's normal transaction defaults, `RuntimeException` and `Error` roll back the transaction; checked exceptions do not automatically roll back unless `rollbackFor` is configured accordingly. You can specify:

~~~java
@Transactional(rollbackFor = IOException.class)
public void importFile() throws IOException {
    // Persist imported data.
}
~~~

Therefore, seeing `@Transactional` applied does not mean every exception rolls back. Read the rollback rules, propagation, isolation, and transaction manager in use.

## 14. Annotations on Interfaces vs. Implementations

Java does not inherit annotations from interfaces to classes via `@Inherited`. `@Inherited` applies only to class-to-subclass inheritance.

Some proxies or metadata lookups can inspect annotations on interface methods, but placing annotations on interfaces can behave differently when switching proxy types or moving to weaving. For clear contracts, place transaction annotations and important metadata on concrete implementation methods or classes that Spring actually inspects.

Example:

~~~java
public interface PaymentOperations {
    void capture(Payment payment);
}

@Service
public class PaymentService implements PaymentOperations {
    @Override
    @Transactional
    public void capture(Payment payment) {
        // Capture payment.
    }
}
~~~

When annotations appear across interfaces, superclasses, and implementations, check the merged annotation rules of your Spring version. Do not assume core Java reflection and Spring metadata lookup share identical merging rules.

## 15. Spring Reads Annotations More Richly Than Core Reflection

Spring provides utilities such as `AnnotatedElementUtils` and `MergedAnnotations` for metadata discovery, supporting meta-annotations, composed annotations, aliases, and merging rules.

Composed annotation example:

~~~java
@Transactional(readOnly = true)
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
public @interface ReadOnlyService {
}
~~~

The framework can interpret `ReadOnlyService` as a transaction configuration synthesized from the underlying annotation.

`@AliasFor` can map attributes of a composed annotation to attributes of a meta-annotation. When using it, declare paired aliases accurately and inspect metadata with Spring APIs rather than merely calling `getDeclaredAnnotation` on the class.

Crucially, Spring must actively interpret metadata and build advisors. Java reflection only returns annotation descriptors; it does not inherently know that `ReadOnlyService` means starting a read-only transaction.

## 16. `@Async` Also Depends on Proxy Boundaries

Example:

~~~java
@Service
public class EmailService {

    public void sendWelcomeEmail(User user) {
        sendAsync(user);
    }

    @Async
    public void sendAsync(User user) {
        // Send email in an executor thread.
    }
}
~~~

If `sendWelcomeEmail` calls `sendAsync` via `this`, the call bypasses the async proxy. The method may execute synchronously on the current thread.

Extracting a bean:

~~~java
@Service
public class AsyncEmailSender {
    @Async
    public CompletableFuture<Void> send(User user) {
        // Send email.
        return CompletableFuture.completedFuture(null);
    }
}

@Service
public class EmailService {
    private final AsyncEmailSender sender;

    public EmailService(AsyncEmailSender sender) {
        this.sender = sender;
    }

    public void sendWelcomeEmail(User user) {
        sender.send(user);
    }
}
~~~

Calling through the bean proxy allows the async interceptor to submit work to the configured executor.

### Thread Boundaries and Transactions

Normal Spring transactions are bound to the executing thread and corresponding resource context. When `@Async` dispatches work to another thread, the caller's transaction does not automatically travel with it.

If the async task requires a transaction, the method running on the worker thread can start its own transaction when that call crosses a transaction interceptor. Do not assume the caller's transaction wraps asynchronous work.

Other contexts such as `SecurityContext`, tracing, or MDC also require dedicated propagation policies across executors. Context propagation must be configured and tested, not assumed from `@Async`.

## 17. `@Cacheable` and Self-Invocation

~~~java
@Service
public class CatalogService {

    public Product loadForPage(String id) {
        return findProduct(id);
    }

    @Cacheable("products")
    public Product findProduct(String id) {
        return repository.findById(id).orElseThrow();
    }
}
~~~

If `loadForPage` calls `findProduct` internally, the cache interceptor is not invoked in proxy mode. The repository may be queried on every call.

Extracting a bean:

~~~java
@Service
public class CachedProductReader {
    @Cacheable("products")
    public Product findProduct(String id) {
        return repository.findById(id).orElseThrow();
    }
}
~~~

A bean calling `CachedProductReader` via proxy goes through cache advice. Still verify keys, cache manager, cache names, `condition`, `unless`, and invalidation. Even a proxied call can skip caching if conditions do not match or the cache is misconfigured.

## 18. `@Retryable` and Transaction Advisor Order

Retries and transactions are often combined, yet interceptor ordering can alter semantics:

- Retry outside transaction: each attempt can cross the transaction interceptor and receive a fresh transaction.
- Transaction outside retry: multiple attempts can execute inside the same transaction; after one failure, the transaction may already be marked rollback-only and subsequent attempts will not work as expected.

This is a conceptual model; actual order depends on advisor ordering and specific configuration.

`@Retryable` belongs to the Spring Retry project, not the transaction/cache annotations in Spring Framework core. Applications need the Spring Retry dependency and retry enablement, typically via `@EnableRetry`, before expecting the annotation to create an advisor.

Example:

~~~java
@Retryable(maxAttempts = 3)
@Transactional
public void charge() {
    // Call an external or database operation.
}
~~~

Do not deduce interceptor order from annotation order in source code. Inspect advisor order, retry policies, and transaction managers. For write operations, retries also require idempotency keys or duplicate-prevention mechanisms to avoid charging twice.

Self-invocation to a `@Retryable` method also bypasses retry advice in proxy mode.

## 19. Method Security Such as `@PreAuthorize`

Method security is typically implemented via advisors/proxies:

~~~java
@Service
public class AdminService {

    @PreAuthorize("hasRole('ADMIN')")
    public void deleteUser(String userId) {
        // Delete user.
    }
}
~~~

Calls from another bean through the proxy are checked before the target runs. If an internal method calls `deleteUser` via `this`, security advice can be skipped.

In modern Spring Security configurations, enable method security, typically via `@EnableMethodSecurity`. Having the annotation without enabling method security leaves no matching advisor to evaluate expressions.

Do not establish security boundaries solely on the assumption that every caller goes through a proxy. Authorization design must guard all real entry paths, including message listeners, scheduled jobs, controllers, batch tasks, and internal service calls.

If a method is protected only when called through a proxy yet can be invoked directly through another path, that is a design flaw. Place permission checks at trustworthy boundaries or call through protected collaborators.

## 20. One Bean Can Have Multiple Advisors

A method may simultaneously carry transaction, security, retry, cache, metrics, or tracing advice. Spring builds an interceptor chain and runs them in order.

~~~text
Caller
  |
  v
Proxy
  |
  v
Security advice
  |
  v
Retry advice
  |
  v
Transaction advice
  |
  v
Target method
~~~

This is merely an illustrative order. Changing the order changes semantics:

- Security outside transaction can deny early without opening a transaction.
- Retry outside transaction can open a new transaction per attempt.
- Cache outside transaction can return cache hits without opening a transaction.
- Metrics outside retry can measure the full retry sequence; metrics inside can measure each individual attempt.

When multiple annotations affect one method, inspect advisor ordering instead of reading each annotation in isolation.

## 21. `@Configuration` and `proxyBeanMethods`

Spring has a dedicated proxy mechanism for full `@Configuration` classes to ensure calls between `@Bean` methods return the same managed bean when required.

Example:

~~~java
@Configuration
public class AppConfig {

    @Bean
    public Engine engine() {
        return new Engine();
    }

    @Bean
    public Car car() {
        return new Car(engine());
    }
}
~~~

In full configuration mode, Spring enhancement can intercept calling `engine()` from `car()` and return the registered singleton bean instead of creating a new `Engine`.

If using:

~~~java
@Configuration(proxyBeanMethods = false)
public class AppConfig {
    // @Bean methods
}
~~~

Spring does not intercept inter-bean method calls under full configuration semantics. Calling `engine()` inside `car()` is a normal Java call and may instantiate a new instance.

In lite configuration, such as `@Component` containing `@Bean` methods, do not assume full configuration enhancement is active. Avoid cross-method calls by declaring dependencies as method parameters:

~~~java
@Configuration(proxyBeanMethods = false)
public class AppConfig {

    @Bean
    public Engine engine() {
        return new Engine();
    }

    @Bean
    public Car car(Engine engine) {
        return new Car(engine);
    }
}
~~~

The container resolves the `Engine` parameter from the bean registry. This is explicit and works reliably even when `proxyBeanMethods=false`.

## 22. Other Reasons Advice Does Not Run

Self-invocation is not the only cause. Check:

- Was the bean created by the Spring container?
- Are transaction/AOP/async/cache/method security features enabled?
- Are `@EnableAsync`, `@EnableCaching`, `@EnableTransactionManagement`, or `@EnableMethodSecurity` declared on suitable configuration?
- For `@Retryable`, are the Spring Retry dependency and `@EnableRetry` present?
- Does a matching advisor exist for the method and pointcut?
- Is the method invoked through the right proxy reference?
- Is the proxy JDK or CGLIB?
- Is the method declared on an interface exposed by a JDK proxy?
- Is the class or method `final`/`private`, preventing class-based proxy overriding?
- Is the annotation placed where metadata lookup actually reads it?
- Are multiple proxy configurations or advisor orders conflicting?
- Was the bean fetched from `ApplicationContext` or constructed via `new`?
- Did the call occur inside a constructor or initialization callback?
- Is the transaction manager, executor, or cache manager misconfigured?

If a method runs without a transaction, check the transaction manager and managed resources. If `@Async` runs synchronously, check async enablement, proxy boundaries, and the executor. If cache misses unexpectedly, check cache keys and conditions.

## 23. Inspecting at Runtime Whether a Proxy Exists

Spring provides utilities to inspect proxies:

~~~java
Object bean = applicationContext.getBean(OrderOperations.class);

boolean proxy = AopUtils.isAopProxy(bean);
boolean jdkProxy = AopUtils.isJdkDynamicProxy(bean);
boolean cglibProxy = AopUtils.isCglibProxy(bean);
Class<?> targetClass = AopUtils.getTargetClass(bean);
~~~

These APIs are helpful in diagnostics and tests. Do not build business logic around checking whether a proxy class name contains `CGLIB` or `jdk.proxy`.

To inspect the advisor chain, you can check whether the bean implements `Advised` and inspect advisors while debugging. This is a diagnostic tool and should not become a dependency of business code.

Do not unwrap proxies to invoke targets directly in production in order to bypass interceptors. Doing so can disable transactions, security, or caching.

## 24. Testing Proxy Behavior

Unit tests constructing objects directly:

~~~java
OrderService service = new OrderService(repository);
service.createOrder();
~~~

test only the object's logic. They do not test Spring proxies, advisors, transaction managers, or async executors.

To test declarative behavior, write integration tests initializing a Spring context and obtaining beans from the container:

~~~java
@SpringJUnitConfig(TestConfiguration.class)
class OrderServiceIntegrationTest {

    @Autowired
    OrderOperations orderOperations;

    @Test
    void shouldUseTransactionalProxy() {
        orderOperations.submit(new Order());
        // Verify persisted state and transaction outcome.
    }
}
~~~

Tests should verify observable behavior:

- Transactions commit or roll back per rules.
- Self-invocation includes or excludes advice as designed.
- Async tasks execute on the expected executor thread.
- Cache hits reduce repository calls.
- Retries run the expected number of times without duplicating unintended side effects.
- Security rejects unauthorized callers.

Do not just assert `AopUtils.isAopProxy` returns `true`. Having a proxy does not prove the right advisor was applied.

## 25. Beware of Transactions in Tests

A test annotated with `@Transactional` can open a transaction around the test method and roll back afterward. That can make observed outcomes differ from production requests.

For instance, a test calling a service and reading data in the same transaction can see uncommitted data even if the service's transaction would not have committed or joined an outer transaction. To test real commit boundaries, design tests that observe from a separate transaction or manage test transactions explicitly.

Do not add `@Transactional` to every test merely for data cleanup when the test is verifying commits, propagation, or transaction boundaries.

## 26. Using `TransactionTemplate` When Explicit Boundaries Are Needed

When splitting beans does not fit or a transaction must wrap conditional code blocks, `TransactionTemplate` is a clear programmatic option:

~~~java
public class ImportService {
    private final TransactionTemplate transactionTemplate;

    public ImportService(TransactionTemplate transactionTemplate) {
        this.transactionTemplate = transactionTemplate;
    }

    public void importBatch(List<Row> rows) {
        transactionTemplate.executeWithoutResult(status -> {
            validate(rows);
            persist(rows);
        });
    }
}
~~~

`TransactionTemplate` invokes the transaction manager directly and makes callback scope explicit. It helps when transaction boundaries depend on runtime conditions or a workflow needs multiple transactional segments.

Programmatic transactions do not completely replace declarative transactions. They are an option when boundaries are clearest directly inside control flow instead of relying on proxies.

## 27. Choosing Between Proxies and Weaving

Choose based on needs:

| Need | Approach to Consider |
| --- | --- |
| Transactions on service entry points | Proxy-based `@Transactional` |
| Caching or async across beans | Call through Spring-managed collaborators |
| Separate transaction for one business step | Split bean or `TransactionTemplate` |
| Advice that must apply even on self-invocation | AspectJ weaving if genuinely needed |
| Fixed metadata needing early checks | Annotation processor or startup validation |
| Logic confined to one object needing no interception | Direct method calls without AOP |

Proxies usually fit boundaries between beans. When an internal method needs an independent transaction, that often signals a business boundary that should be cleanly separated.

## 28. Investigation Checklist When Annotations Have No Effect

When `@Transactional`, `@Async`, `@Cacheable`, `@Retryable`, or `@PreAuthorize` does not behave as expected, check in order:

1. Which reference is the caller invoking: bean proxy or manually instantiated target?
2. Is the call an external call or a `this`-call?
3. Check whether the bean is managed by Spring.
4. Identify the proxy type and interfaces exposed by the proxy.
5. Check whether the method can be intercepted by the proxy.
6. Check whether the annotation is placed on the implementation or where Spring actually reads it.
7. Check whether the feature is enabled and corresponding dependencies exist.
8. Check whether the advisor/pointcut matches the method.
9. Check ordering when multiple advisors apply.
10. Check transaction manager, executor, cache manager, or security context.
11. Check constructors, `@PostConstruct`, and lifecycle timing.
12. Write an integration test verifying the actual runtime effect.

## 29. Combined Example: Clear Boundaries for Transactions and Retries

Suppose each attempt must have its own transaction. Retry can be placed on the coordinating service and transaction on the bean executing one attempt:

~~~java
@Service
public class PaymentAttempt {

    @Transactional
    public void chargeOnce(Payment payment) {
        // One attempt with one transaction.
    }
}

@Service
public class PaymentCoordinator {
    private final PaymentAttempt attempt;

    public PaymentCoordinator(PaymentAttempt attempt) {
        this.attempt = attempt;
    }

    @Retryable(maxAttempts = 3)
    public void charge(Payment payment) {
        attempt.chargeOnce(payment);
    }
}
~~~

Each retry calls `PaymentAttempt` through its proxy, so transaction advice can run per attempt. Verify the actual order of retry and transaction advisors under your configuration, and ensure `chargeOnce` has idempotency or business keys if operations can repeat.

Replacing `attempt.chargeOnce` with `this.chargeOnce` in the same class prevents transaction advice on `chargeOnce` from firing via proxy. The two-bean structure keeps boundaries easy to observe.

## 30. Conclusion

In proxy-based Spring AOP, annotations are metadata used by the framework to build interceptor chains. Declarative behavior applies only when calls pass through the right proxy, the bean is Spring-managed, and the method falls within interceptable scope.

Self-invocation, objects created with `new`, constructors, `@PostConstruct`, `private`/`final` methods, and differences between JDK and CGLIB proxies can all keep advice from running as expected. `@Transactional`, `@Async`, `@Cacheable`, `@Retryable`, and method security are all affected by invocation boundaries, even as each feature carries its own configuration and semantics.

Maintainable designs typically place declarative boundaries at entry points between beans, use collaborators for independent transactions or async tasks, and test with real beans inside a Spring context. When self-invocation join points or broader scope than proxies are needed, consider AspectJ weaving or explicit programmatic APIs like `TransactionTemplate`. Never infer behavior from an isolated annotation; inspect the actual call path and observable effects.
