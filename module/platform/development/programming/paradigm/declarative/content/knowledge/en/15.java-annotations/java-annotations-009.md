# Hidden Dependencies When Actual Behavior Is Provided by a Framework

In Java, an annotation can cause a class to be registered as a bean, a method to execute inside a transaction, a call to run asynchronously, or a field to map to a database column. Looking at source code, you only see an `@...` marker; actual behavior also depends on the framework, configuration, classpath, container lifecycle, and how the framework interprets that metadata.

This is a form of **hidden dependency**: source code does not visibly show every component and condition required for the behavior to work. For example, a method with `@Transactional` only runs in a transaction when invoked through the mechanism configured by the framework; an `@Autowired` field is only assigned when the object is instantiated and managed by the corresponding container; `@Cacheable` takes effect only when caching infrastructure is enabled and the call passes through an appropriate interceptor.

Annotations are metadata. A framework or library reads that metadata and supplies behavior according to its contract. Therefore, understanding annotations requires understanding both the declaration and the execution mechanism: who reads the annotation, when it is read, what objects are created, whether calls pass through proxies, what configuration is required, and what conditions cause the behavior to be bypassed.

## 1. From Annotations to Framework-Provided Behavior

Consider a service in a Spring application:

```java
@Service
public class OrderService {
    @Transactional
    public void placeOrder(CreateOrderCommand command) {
        // validate order and persist data
    }
}
```

Inside the method body there are no explicit commands such as `beginTransaction()`, `commit()`, or `rollback()`. However, when invoked through a Spring proxy with transaction management configured, the framework can open a transaction before calling the method, commit on success, and roll back according to defined rules if an eligible exception occurs.

We can model the call path as follows:

```mermaid
flowchart TD
    A[Application calls OrderService] --> B[Spring proxy/interceptor]
    B --> C[Read @Transactional metadata]
    C --> D[Transaction manager starts transaction]
    D --> E[Run target method]
    E --> F{Outcome}
    F -->|Success| G[Commit]
    F -->|Rollback-eligible error| H[Rollback]
    G --> I[Return result to caller]
    H --> I
```

The diagram is a general model of proxy-based transaction management. Details can differ when using AspectJ weaving, reactive transactions, or other mechanisms.

An annotation does not open a transaction on its own. It describes metadata for the framework to process. If the class is not container-managed, no proxy is applied, transaction infrastructure is not enabled, or the call takes an unintercepted path, actual behavior may differ from what the author expects.

## 2. Explicit Dependencies and Hidden Dependencies

An explicit dependency appears in constructor signatures or method parameters:

```java
public final class OrderService {
    private final OrderRepository repository;
    private final PaymentGateway paymentGateway;

    public OrderService(
            OrderRepository repository,
            PaymentGateway paymentGateway) {
        this.repository = repository;
        this.paymentGateway = paymentGateway;
    }
}
```

Readers immediately see that `OrderService` requires a repository and a payment gateway. A dependency injection container can supply these two objects, yet the dependency contract remains visible in the constructor.

Conversely, field injection:

```java
@Service
public class OrderService {
    @Autowired
    private OrderRepository repository;
}
```

shows an annotation without exposing the full dependencies in an initialization signature. The object can be instantiated in an uninjected state; if constructed via `new OrderService()` outside the container, the field may remain null.

Other hidden dependencies are not object references at all:

- **Runtime infrastructure:** transaction manager, cache provider, executor, message broker, or servlet container.
- **Initialization pipeline:** component scanning, configuration classes, auto-configuration, and lifecycle callbacks.
- **Invocation mechanism:** proxies, interceptors, aspects, or bytecode weaving.
- **Execution context:** security context, request context, locale, tenant, or thread-local state.
- **Metadata and classpath:** annotation processors, reflection, module access, and compatible libraries.
- **External configuration:** properties, profiles, environment variables, or bean conditions.

Hidden dependencies are not inherently bad design. Frameworks reduce boilerplate and let policies be expressed at a high level. Risks arise when execution conditions are poorly understood, untested, or undocumented.

## 3. Containers and Object Lifecycles

In frameworks with dependency injection, a container is typically responsible for instantiating, configuring, wiring, and managing the lifecycle of registered objects. In Spring, such objects are commonly called beans.

A general lifecycle flow might include:

1. Discovering declared configurations and components.
2. Reading annotation metadata or Java/XML configuration.
3. Creating bean definitions and resolving dependencies.
4. Instantiating instances.
5. Injecting dependencies and applying post-processing steps.
6. Creating proxies if needed for AOP or cross-cutting features.
7. Invoking post-initialization lifecycle callbacks.
8. Managing beans during application runtime and calling shutdown callbacks when closing the context.

This is a general model; exact ordering and extension points depend on the framework, version, and bean kind.

### 3.1. Why Direct Instantiation Can Bypass the Framework

```java
OrderService service = new OrderService(repository, paymentGateway);
service.placeOrder(command);
```

If `OrderService` is created directly with `new`, it does not automatically become a Spring bean. Container-backed mechanisms such as field injection, lifecycle callbacks, transaction proxies, or method validation may not be applied.

A plain Java object can still work normally if all dependencies are passed explicitly and no container features are required. However, if the design expects the framework to supply behavior, the object must go through the framework's management lifecycle.

### 3.2. Component Scanning and Registration Conditions

Annotations such as `@Component`, `@Service`, `@Repository`, or `@Controller` can mark a class for component scanning discovery. Yet discovery still depends on scanned packages, filters, profiles, conditions, and application configuration.

A class bearing `@Service` outside the scan scope may not be registered. A bean may be excluded because a configuration condition is not satisfied. Therefore, one should not infer that "having the annotation" guarantees "the bean definitely exists in the context".

## 4. Dependency Injection: Annotations Do Not Replace Dependency Contracts

Dependency injection (DI) shifts responsibility for creating and supplying dependencies from the consuming class to a container or composition root.

### 4.1. Constructor Injection

```java
@Service
public class InvoiceService {
    private final InvoiceRepository repository;
    private final TaxCalculator taxCalculator;

    public InvoiceService(
            InvoiceRepository repository,
            TaxCalculator taxCalculator) {
        this.repository = repository;
        this.taxCalculator = taxCalculator;
    }
}
```

Constructor injection makes dependencies explicit, allows using `final`, prevents objects from existing validly without required dependencies, and makes construction straightforward in unit tests.

In Spring, if a bean has only a single constructor, many modern versions can use that constructor without requiring `@Autowired`; verify exact rules against the framework version in use.

### 4.2. Field Injection

```java
@Autowired
private InvoiceRepository repository;
```

Field injection is concise yet hides dependencies from constructors, makes constructing complete objects harder in unit tests, and lets instances exist before fields are injected. It is also inconvenient for immutable objects.

### 4.3. Setter Injection

```java
@Autowired
public void setClock(Clock clock) {
    this.clock = clock;
}
```

Setter injection can suit optional dependencies or dependencies changeable over a lifecycle, though valid states before and after calling the setter must be specified. For required dependencies, constructors usually express contracts more clearly.

### 4.4. Optional Dependencies

If a component genuinely works without a dependency, model that explicitly using `Optional<T>`, conditional configuration, or a default implementation. Avoid leaving fields null and making every method guess whether the dependency exists.

## 5. Proxies and Interceptors: Behavior Lives on the Call Path

Many framework annotations are enforced via proxies or interceptors. A proxy sits between caller and target object, intercepts calls, applies policies, and forwards execution.

Behaviors commonly applied this way:

- Transaction management.
- Method security.
- Caching.
- Async execution.
- Retries and circuit breakers.
- Method validation.
- Method-level logging or metrics.

This introduces a key consequence: behavior depends on the **call path**, not solely on the annotation on the method.

### 5.1. Self-Invocation Can Bypass Proxies

```java
@Service
public class ReportService {
    public void generateAll() {
        generateOne();
    }

    @Transactional
    public void generateOne() {
        // persist report data
    }
}
```

In Spring's default proxy-based AOP model, calling `this.generateOne()` from inside the same object does not pass through the outer proxy. Therefore, `@Transactional` on `generateOne()` may not take effect when invoked via this self-invocation path.

A clearer design often moves the transactional work into a separate bean and calls it through a dependency:

```java
@Service
public class ReportWriter {
    @Transactional
    public void generateOne() {
        // persist report data
    }
}

@Service
public class ReportService {
    private final ReportWriter writer;

    public ReportService(ReportWriter writer) {
        this.writer = writer;
    }

    public void generateAll() {
        writer.generateOne();
    }
}
```

Calls from one bean to another can pass through container-provided proxies. Other approaches such as AspectJ weaving have different application semantics; proxy self-invocation rules should not be assumed for every AOP mechanism.

### 5.2. Final Methods, Private Methods, and Proxy Limits

Interceptability depends on proxy type and weaving strategy. Interface-based proxies, subclass proxies, and AspectJ have different limitations. For example, subclass proxies cannot override `final` methods; some proxy mechanisms do not intercept private methods as expected.

When an annotation appears to have no effect, check proxy type, method visibility, final classes, proxy configuration, and the actual call path rather than only looking at annotation placement.

## 6. Transaction Annotations: Declarative Policies and Limitations

`@Transactional` describes transaction attributes for a method or class according to framework rules.

```java
@Transactional(
    readOnly = true,
    timeout = 5,
    rollbackFor = IOException.class
)
public Invoice findInvoice(long id) throws IOException {
    return repository.findById(id).orElseThrow();
}
```

Common attributes include propagation, isolation, timeout, read-only, and rollback rules. Exact semantics depend on the transaction manager and framework.

### 6.1. Rollback Rules

In Spring by default, transactions typically roll back on `RuntimeException` and `Error`, whereas checked exceptions do not trigger rollback automatically unless configured. Thus, declaring `throws IOException` does not mean a transaction rolls back whenever that exception occurs.

If business rules require rollback on checked exceptions, declare explicit rollback rules and test them. Also note that catching and swallowing an exception inside the method can prevent the interceptor from knowing the operation needs rollback, unless the transaction is marked rollback-only via an appropriate mechanism.

### 6.2. Propagation and Existing Transactions

Propagation modes such as `REQUIRED`, `REQUIRES_NEW`, or `MANDATORY` decide whether a method joins an existing transaction or requires a separate one. Do not choose propagation out of habit; specify business boundaries, error handling, and side effects when an inner transaction fails.

### 6.3. Read-Only Is Not Necessarily an Absolute Write Barrier

`readOnly = true` may serve as an optimization hint for the transaction manager or persistence provider. Do not assume it blocks every write operation at the database level. To protect data, use database permissions, transaction policies, and appropriate constraints.

## 7. Other Annotations Also Have Infrastructure Dependencies

Annotations are often the declarative surface of a larger mechanism. Examples:

| Annotation/group | Expected behavior | Dependencies to check |
|---|---|---|
| `@Cacheable` | Retrieve or store results in cache | Cache abstraction, cache manager, key strategy, cache provider |
| `@Async` | Execute work on another executor | Async infrastructure, executor, proxy, and return type |
| `@Scheduled` | Run method on a schedule | Scheduling infrastructure, scheduler, time zone, and lifecycle |
| `@PreAuthorize` | Check permissions before invoking method | Method security, authentication context, expression handler |
| `@Valid` | Trigger object validation | Validation provider, cascade rules, and validation call point |
| `@Entity` | Map class as an ORM entity | Persistence unit, entity scanning, provider, and schema mapping |
| `@PostConstruct` | Invoke post-initialization callback | Container supporting lifecycle and initialization ordering |

Do not infer that these annotations work merely because the annotation classes can be imported. Behavior also requires the corresponding module, starter, provider, or configuration.

## 8. Async and Scheduled: Execution Context Changes

`@Async` can run a method on another executor. This changes threads, completion order, and context propagation.

```java
@Service
public class NotificationService {
    @Async
    public CompletableFuture<Void> sendAsync(Notification notification) {
        gateway.send(notification);
        return CompletableFuture.completedFuture(null);
    }
}
```

For this behavior to work, the application must enable async processing and have an appropriate executor. Verify:

- Is the method invoked via a proxy or self-invocation?
- Which executor is used and what are its queue limits?
- Where are exceptions delivered—to the caller or a handler?
- Are security context, tracing context, or MDC propagated to the new thread?
- Is the caller's transaction propagated to the async thread? Usually one should not assume that.

`@Scheduled` similarly depends on a scheduler and timing configuration. Define time zones, overrun behavior when a run exceeds the interval, error handling, and multiple instances running the same schedule. Scheduling annotations do not create distributed locks across replicas on their own.

## 9. Annotation-Based Validation and Method Security

Validation annotations can describe constraints on fields or parameters:

```java
public record CreateUserRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @NotNull
    @Email
    String email
) {}
```

These annotations are metadata for a Bean Validation provider. They are checked only when a validator call site or framework integration triggers validation, such as `@Valid` at a request boundary or enabled method validation.

Likewise, method security annotations:

```java
@PreAuthorize("hasAuthority('ORDER_WRITE')")
public void cancelOrder(long orderId) {
    // cancel order
}
```

require method security infrastructure and a valid security context. If the method is invoked via an unintercepted path, or executed in a context without the expected authentication, results can differ. Annotations also do not replace resource-ownership or tenant checks if the expression does not encode those conditions.

## 10. ORM Annotations and Persistence Context Dependencies

Annotations such as `@Entity`, `@Id`, `@Column`, and `@OneToMany` describe how an ORM maps objects to relational data.

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(nullable = false)
    private String orderNumber;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
    private List<OrderLine> lines = new ArrayList<>();
}
```

Annotations have meaning only within a configured persistence provider and persistence unit. Behavior also depends on fetch strategies, cascades, owning sides, dirty checking, transaction boundaries, and entity state.

### 10.1. Lazy Loading Depends on the Persistence Context

A `LAZY` association may load only when accessed. If the persistence context has already closed before access, the application can encounter lazy initialization failures. Hence, a getter that looks like a simple field read can issue queries and depend on an open session/context.

### 10.2. Cascades Are Relationship Side Effects

`CascadeType.REMOVE` or `CascadeType.ALL` can propagate operations on a parent entity to child entities. Without understanding mappings, a delete call can affect more records than anticipated.

### 10.3. Mapping Annotations Do Not Guarantee Production Schemas

`@Column(nullable = false)` describes mapping and may participate in schema generation, yet does not guarantee the production schema enforces that constraint if the application does not manage DDL itself. Manage schemas with migrations and verify actual database constraints.

## 11. Annotation Processing: Compile Time and Runtime Differ

Annotations can be handled at multiple stages:

- **Compile-time:** annotation processors read metadata during compilation and generate code or report errors.
- **Build-time:** plugins or compiler extensions analyze classes and produce artifacts.
- **Runtime:** frameworks use reflection or prepared metadata to create beans, proxies, mappings, or callbacks.

Retention policy determines whether an annotation stays present in class files or at runtime:

| Retention | Existence timing | Example purpose |
|---|---|---|
| `SOURCE` | Only in source code, discarded at compile | Annotations for compile-time tooling |
| `CLASS` | Stored in class file, not required to be readable via runtime reflection | Metadata for bytecode/build tools |
| `RUNTIME` | Readable via reflection at runtime | Runtime frameworks needing annotation inspection |

Custom annotation example:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Audited {
    String action();
}
```

If a framework needs to read `@Audited` via reflection, `RUNTIME` is the appropriate retention. If an annotation only serves a code-generating processor at compile time, `SOURCE` may suffice.

### 11.1. Annotation Processors Are Not Runtime Frameworks

An annotation processor can generate implementations or check types during compilation. When the program runs, behavior may come from generated code rather than reflection reading annotations. Conversely, a runtime annotation may generate zero code at compile time and only be read by a framework at startup.

When debugging, identify whether an annotation relies on a compile-time or runtime mechanism before hunting for container or classpath bugs.

## 12. Auto-Configuration and Environment Conditions

In frameworks such as Spring Boot, auto-configuration can register beans based on the classpath, properties, existing beans, or environment conditions.

Conceptual example:

```java
@Configuration
@ConditionalOnClass(DataSource.class)
@ConditionalOnProperty(
    name = "app.reporting.enabled",
    havingValue = "true"
)
class ReportingConfiguration {
    @Bean
    ReportService reportService(DataSource dataSource) {
        return new ReportService(dataSource);
    }
}
```

A bean is registered only if the corresponding conditions hold. Therefore, the mere presence of a class or annotation in source code is not enough to assert the bean exists at runtime.

When an application behaves differently across local, test, and production environments, inspect active profiles, properties, dependency versions, classpath, and condition evaluations. Auto-configuration condition reports or context bean listings help identify why a bean was created or excluded.

## 13. Configuration and Precedence Affect Annotation Behavior

An annotation may supply defaults while the framework also reads external configuration. For example, `@Scheduled` may use a cron expression from properties; `@Cacheable` may rely on configured cache names and key strategies; `@Transactional` depends on the chosen transaction manager.

Questions to answer:

- When multiple beans implement the same interface, which bean gets injected?
- When multiple transaction managers exist, which manager does the annotation select?
- Which profile is active?
- Which properties override default values?
- When multiple advisors/interceptors apply, in what order do they run?
- Was a bean excluded from the context by a condition?

Annotations such as `@Primary`, `@Qualifier`, `@Order`, or bean configuration can resolve part of selection, yet exact semantics depend on the framework and extension point type. Do not rely on classpath scan order or implicit bean names if stable behavior is required.

## 14. Making Hidden Dependencies Visible

You do not need to abolish annotations to keep systems understandable. Practices that clarify dependencies include:

### 14.1. Keep Business Dependencies in Constructors

Declare required repositories, gateways, clocks, executors, or policies in constructors. This shows what a component needs to operate, even when a framework supplies the instances.

### 14.2. Separate Framework Configuration from Business Logic

Place `@Configuration`, bean factories, and wiring in the composition layer. Business classes can remain plain Java objects receiving dependencies via constructors without needing to know how the container instantiates them.

### 14.3. Set Clear Boundaries for Cross-Cutting Behavior

If transactions, retries, caching, or security are critical requirements, state them clearly at API/service boundaries and test real call paths. Avoid stacking multiple annotations with overlapping effects on a single method without documenting ordering and semantics.

### 14.4. Configure Critical Infrastructure Explicitly

For executors, cache managers, transaction managers, or schedulers, consider declaring named, explicitly configured beans rather than relying completely on auto-configuration when the application has specific needs.

### 14.5. Document Behavior Provenance

Operational documentation should identify which annotations activate behaviors, which modules supply infrastructure, which configuration flags enable them, and how to observe when they are inactive.

## 15. Testing Annotation-Driven Behavior

A unit test calling a method directly does not necessarily verify proxies, transactions, or lifecycles. Choose test types matching the mechanism being verified.

| Test type | Suitable for testing | Example |
|---|---|---|
| Plain unit test | Business logic and constructor dependencies | Instantiate service with `new` and fake repository |
| Container test | Bean discovery, injection, qualifiers, and conditions | Boot a small application context |
| Proxy integration test | Transaction, cache, async, security interceptors | Call bean retrieved from context, not self-instantiated |
| Database integration test | Mappings, lazy loading, constraints, and real transactions | Use DB compatible with deployment environment |
| Lifecycle test | Init/destroy callbacks and resource cleanup | Start and close context |
| Build-time test | Annotation processors and generated code | Compile fixtures and inspect generated source |

### 15.1. Testing Real Transactions

To verify `@Transactional`, do not check only that the annotation is present. You can:

1. Retrieve the bean from the application context.
2. Call the method through the bean/proxy.
3. Trigger an exception matching a rollback scenario.
4. Re-read data from an independent transaction or connection.
5. Verify commit/rollback according to contract.

Tests should also cover self-invocation, propagation, and checked exceptions if they affect business logic.

### 15.2. Testing Bypassed Annotations

Scenarios to test:

- Instantiating the object directly with `new` instead of the container.
- Calling the method internally within the same bean.
- Disabling feature properties or switching profiles.
- Missing required providers or starters.
- Using `final` methods or visibility incompatible with the proxy strategy.
- Running async and checking exception/context propagation.
- Closing the persistence context and accessing lazy relationships.

These tests expose dependencies on call paths and environments rather than proving only the happy path.

## 16. Diagnosing When an Annotation Does Not Produce Expected Behavior

When an annotation appears ignored, check in order:

1. Does the annotation come from the right library and version?
2. Is the module or starter providing the feature on the runtime classpath?
3. Does the annotation have retention matching the reading mechanism?
4. Is the class component-scanned or registered in the context?
5. Was the bean actually created by the container?
6. Is the corresponding infrastructure enabled (e.g., transaction, cache, async, or method security)?
7. Do properties, profiles, and conditions allow the bean/feature to run?
8. Does the call pass through a proxy/interceptor?
9. Do method/class visibility and modifiers match the proxy strategy?
10. Is there self-invocation or direct instantiation via `new`?
11. Are multiple beans or advisors causing the framework to pick another component?
12. Are tests verifying actual behavior or only checking annotations via reflection?

In Spring, context diagnostics, condition evaluation reports, bean listings, transaction logs, or proxy inspection can pinpoint causes. Avoid turning on logs containing sensitive data in production merely for diagnostics.

## 17. When Do Annotations Make Design Hard to Understand?

Annotations can cut boilerplate, yet overuse scatters behavior and makes tracing difficult:

- One method carries annotations creating transactions, retries, caching, and async execution without documented interceptor ordering.
- Business classes rely on request contexts or static holders not visible in constructors.
- Overly broad component scanning registers unintended beans.
- Auto-configuration changes behavior based on classpath without per-profile tests.
- Custom annotations nest meta-annotations deeply, hiding which behaviors are activated.
- ORM mappings hold cascade/fetch behaviors with major side effects only noticed during queries or deletes.

In such situations, consider extracting configuration classes, using explicit adapters or services, reducing cross-cutting concerns per method, and documenting activation conditions. The goal is preserving declarative benefits without obscuring runtime contracts.

## 18. Checklist for Reviewing Framework-Provided Hidden Dependencies

1. Is this annotation purely metadata or linked to generated code/processors?
2. Which component reads the annotation, and does it read at compile time, startup, or runtime?
3. Does the annotation have appropriate retention and target?
4. Is the class/bean discovered and managed by the framework?
5. Are business dependencies visible via constructors?
6. Is behavior applied via proxy, interceptor, weaving, or callback?
7. Do actual calls pass through that mechanism?
8. Are there self-invocations, `new` calls, private/final methods, or class modifiers bypassing proxies?
9. Which infrastructure, providers, classpath entries, and configurations are mandatory?
10. How does behavior vary by profile, tenant, thread, or request context?
11. Are there side effects, transaction boundaries, or resource lifecycles needing explicit documentation?
12. Do tests verify behavior through real containers/proxies and bypassed cases?
13. When an annotation fails to activate, are logs and diagnostics sufficient to locate the cause?
14. Can dependencies be made more explicit via constructors, configuration classes, or adapters?

Annotations help express policies and behavior at a high level, yet actual framework-provided behavior is always conditional: the container must recognize the object, infrastructure must be configured, metadata must be read at the right time, and calls must flow through the corresponding execution mechanism. By making these conditions explicit, keeping business dependencies clear, and testing across real runtime paths, you can leverage the declarativeness of Java frameworks while keeping systems understandable, predictable, and maintainable.
