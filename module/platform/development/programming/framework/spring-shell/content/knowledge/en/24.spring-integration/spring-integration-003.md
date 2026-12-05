# Calling Proxied Beans to Keep Mechanisms Like Transactions Working

A Spring Shell command can invoke repositories, services, and business components just like the rest of a Spring application. The key point is that these objects must be managed by Spring and calls must go through the bean reference provided by the container. When a bean has `@Transactional`, `@Async`, `@Cacheable`, or another AOP mechanism, Spring can wrap the target bean with a proxy to perform additional behavior before or after a method invocation.

If a command instantiates a service manually with `new`, it gets a plain Java object rather than a Spring-managed proxy. If one method in the same bean calls another method using `this`, that internal call also bypasses the proxy in default proxy mode. As a result, the annotation may still be present in source code, yet the corresponding advice does not execute on that call.

With Spring Shell 3.x, a `@ShellComponent` class is a Spring component and can use constructor injection. A command should receive its service through the constructor, then invoke business methods on the injected bean. When the service is configured with transactions properly, calls from the command pass through the proxy and the transaction interceptor can open, commit, or roll back the transaction.

This lesson helps you:

- Understand why Spring AOP needs proxies and interceptors to apply transactions.
- Call services from commands using constructor injection.
- Distinguish between a Spring-managed bean, target object, and proxy reference.
- Recognize when `new`, `this`, and self-invocation bypass the proxy.
- Place transaction boundaries on business services.
- Understand the basic differences between JDK dynamic proxies and CGLIB proxies.
- Verify transactions and proxies at runtime.
- Handle rollbacks, checked exceptions, and calls running on another thread.

> Examples focus on Spring Shell 3.3.x, Spring Boot 3.3.x, and Spring Framework 6.1.x. Spring Shell 3.3 uses the legacy `@ShellComponent`, `@ShellMethod`, and `@ShellOption` model.

## 1. Why must commands call beans through Spring?

Spring Shell registers commands from Spring-managed beans. In the legacy annotation model, `@ShellComponent` is a stereotype annotation meta-annotated with `@Component`; methods annotated with `@ShellMethod` are recognized by Spring Shell as commands.

Therefore, commands can receive dependencies via constructor injection like a regular Spring component:

~~~java
@ShellComponent
public class OrderCommands {

    private final OrderService orderService;

    public OrderCommands(OrderService orderService) {
        this.orderService = orderService;
    }

    @ShellMethod(key = "orders create", value = "Create an order.")
    public String create(
            @ShellOption("--customer-id") long customerId) {
        OrderReceipt receipt = orderService.create(customerId);
        return "Created order " + receipt.orderNumber();
    }
}
~~~

`OrderCommands` does not need to know how transactions are opened. It simply calls `OrderService`. The container supplies the appropriate implementation for that dependency; if transaction advice is applied to the service, the injected reference may be a proxy.

Call flow:

~~~mermaid
flowchart TD
    A[User calls orders create] --> B[Spring Shell locates command bean]
    B --> C[OrderCommands.create]
    C --> D[Injected OrderService reference]
    D --> E[Transaction proxy]
    E --> F[TransactionInterceptor]
    F --> G[PlatformTransactionManager starts transaction]
    G --> H[OrderService target method]
    H --> I[Repositories and business services]
    I --> J[Commit or rollback]
    J --> K[Result returns to command]
    K --> L[Spring Shell displays result]
~~~

The proxy sits between the caller and the target object. It intercepts the call first, runs the matching interceptors, and only then forwards to the actual method. When the method finishes, the interceptor can commit the transaction; when an exception matching rollback rules occurs, the interceptor asks the transaction manager to roll back before propagating the exception back to the caller.

## 2. Distinguishing bean, target object, and proxy

Three concepts are often loosely called “the service”, yet each has a distinct role:

| Concept | Meaning |
|---|---|
| Bean | Object created or registered by the Spring container whose lifecycle is container-managed |
| Target object | Object that executes the actual business logic |
| Proxy | Intermediary object that intercepts calls and applies interceptors/advice before forwarding to the target |

For example, `DefaultOrderService` is the target class. When transaction management is enabled and the bean has eligible transactional methods, Spring can create a proxy wrapping the target. The command is injected with the reference exposed by the container, so calls go through the proxy.

`@Transactional` is only metadata describing transaction policy. Merely adding the annotation to a Java class instantiated with `new` does not automatically give that object transactions. Transaction infrastructure must be active and the bean must be managed in the application context.

### Creating objects directly with new bypasses the container

Incorrect example:

~~~java
@ShellComponent
public class OrderCommands {

    @ShellMethod(key = "orders create")
    public String create(long customerId) {
        OrderService service = new DefaultOrderService();
        OrderReceipt receipt = service.create(customerId);
        return receipt.orderNumber();
    }
}
~~~

`new DefaultOrderService()` creates a target object directly. Spring has no opportunity to apply dependency injection, transaction interceptors, cache advice, or other proxies to this instance. The service's own dependencies will not be automatically injected either.

Use constructor injection:

~~~java
@ShellComponent
public class OrderCommands {

    private final OrderService orderService;

    public OrderCommands(OrderService orderService) {
        this.orderService = orderService;
    }

    @ShellMethod(key = "orders create")
    public String create(long customerId) {
        OrderReceipt receipt = orderService.create(customerId);
        return receipt.orderNumber();
    }
}
~~~

In this example, Spring resolves `OrderService` from the application context. If the bean is proxied, `orderService` is the reference needed to pass through the configured advice.

## 3. Placing transactions on business services

Commands should focus on receiving options, invoking business logic, and converting results into display output. Transaction boundaries generally fit better on services because a business operation can be invoked from multiple commands or other channels such as REST APIs, schedulers, or message listeners.

Example service:

~~~java
public interface OrderService {
    OrderReceipt create(long customerId);
}
~~~

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DefaultOrderService implements OrderService {

    private final OrderRepository orderRepository;
    private final InventoryService inventoryService;

    public DefaultOrderService(
            OrderRepository orderRepository,
            InventoryService inventoryService) {
        this.orderRepository = orderRepository;
        this.inventoryService = inventoryService;
    }

    @Override
    @Transactional
    public OrderReceipt create(long customerId) {
        Order order = Order.newOrder(customerId);
        orderRepository.save(order);
        inventoryService.reserveFor(order);
        return new OrderReceipt(order.getOrderNumber());
    }
}
~~~

When `OrderCommands` calls `orderService.create(customerId)`, the call passes through `DefaultOrderService`'s proxy. The transaction interceptor begins a transaction before invoking the target method. Repository operations execute within the same transaction if they participate in the same transaction manager and execution context.

When the method returns normally, the interceptor commits the transaction before returning to the command. If the method throws a runtime exception or error, Spring rolls back the transaction by default and propagates the exception outward.

### A transaction manager must be configured

For `@Transactional` to work, the application needs transaction management enabled and a transaction manager matching its data access technology.

In manually configured Spring Framework applications, annotation-driven transaction management can be enabled with:

~~~java
@Configuration
@EnableTransactionManagement
public class TransactionConfiguration {
}
~~~

At the same time, a suitable `PlatformTransactionManager` must be present, such as `DataSourceTransactionManager` for JDBC or the transaction manager provided by JPA.

In Spring Boot, data access starters such as `spring-boot-starter-jdbc` or `spring-boot-starter-data-jpa` typically provide auto-configuration for the `DataSource`, repositories, and transaction manager when configuration conditions are met. `spring-shell-starter` by itself does not create a database or transaction manager. Check the application's dependencies and auto-configuration before assuming transactions are ready.

Example dependencies for an application using JPA:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
</dependencies>
~~~

This example illustrates only the two main dependency groups. The application still requires datasource configuration, entities, repositories, and a Spring Shell version compatible with the Spring Boot version in use.

## 4. What happens when calling through a proxy?

Suppose the command calls:

~~~java
orderService.create(customerId);
~~~

With a transaction proxy, the typical sequence is:

1. The command invokes the method on the proxy reference.
2. The proxy looks up interceptors applicable to the method.
3. `TransactionInterceptor` reads `@Transactional` metadata.
4. The transaction manager begins or joins a transaction according to propagation settings.
5. The proxy invokes the method on the target object.
6. The target executes business logic and calls repositories.
7. When the target returns, the interceptor commits the transaction.
8. The result returns to the command so Spring Shell can display it.

If the target throws an exception, the interceptor evaluates rollback rules. By default, `RuntimeException` and `Error` trigger a rollback; checked exceptions do not automatically roll back unless `rollbackFor` is configured.

~~~mermaid
sequenceDiagram
    participant U as User
    participant S as Spring Shell
    participant C as OrderCommands
    participant P as OrderService proxy
    participant T as TransactionManager
    participant O as OrderService target
    participant R as Repository
    U->>S: orders create --customer-id 42
    S->>C: create(42)
    C->>P: create(42)
    P->>T: begin/join transaction
    P->>O: create(42)
    O->>R: save(order)
    R-->>O: saved
    O-->>P: OrderReceipt
    P->>T: commit
    P-->>C: OrderReceipt
    C-->>S: message
    S-->>U: Display result
~~~

Passing through the proxy is a prerequisite for interceptors to run. Simply seeing an annotation in source code is not enough to confirm a transaction has started.

## 5. Self-invocation: calling a method via this

In default proxy mode, Spring only intercepts external calls passing through the proxy. When a method on the target calls another method on the same target using `this`, the call does not go back through the proxy.

Example:

~~~java
@Service
public class ImportService {

    public void importAll() {
        // Direct call on the target object.
        this.importOne();
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void importOne() {
        // Save a batch of data.
    }
}
~~~

If a caller invokes `importAll()` through the proxy, the external call to `importAll()` can be intercepted. However, when `importAll()` calls `this.importOne()`, the proxy never receives that second call. Thus `REQUIRES_NEW` on `importOne()` is not applied to this internal invocation.

This is a common reason why propagation, isolation, or rollback rules on a method do not take effect as expected.

### Extracting the method into another bean

A straightforward design is moving the unit of work that needs its own transaction into another service:

~~~java
@Service
public class ImportCoordinator {

    private final ImportUnitService importUnitService;

    public ImportCoordinator(ImportUnitService importUnitService) {
        this.importUnitService = importUnitService;
    }

    public void importAll(List<ImportRow> rows) {
        for (ImportRow row : rows) {
            importUnitService.importOne(row);
        }
    }
}
~~~

~~~java
@Service
public class ImportUnitService {

    private final ImportRepository repository;

    public ImportUnitService(ImportRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void importOne(ImportRow row) {
        repository.save(row);
    }
}
~~~

`ImportCoordinator` calls `ImportUnitService` through an injected dependency. Because this is a call between two beans, it goes through `ImportUnitService`'s proxy. Each call can open a new transaction under `REQUIRES_NEW`.

Spring also supports self-injection or `AopContext.currentProxy()` in certain cases, but those approaches tightly couple the class to AOP mechanics. Splitting responsibilities into appropriate beans is usually easier to read and test.

## 6. JDK dynamic proxy and CGLIB proxy

Spring AOP has two common ways to create proxies:

| Proxy type | How it works | Things to note |
|---|---|---|
| JDK dynamic proxy | Creates a proxy object implementing the target's interfaces | Callers should generally inject via the interface; only calls through proxied interfaces are supported |
| CGLIB proxy | Creates a subclass of the target class at runtime | Cannot override `final` classes or methods; `private` methods cannot be intercepted |

If a service implements an interface, Spring may use a JDK proxy depending on configuration. If class-based proxying is used, Spring creates a subclass using CGLIB. Spring Boot may default to class-based proxies depending on the application's AOP configuration; avoid relying on a specific proxy type if your design can inject via interfaces.

Example:

~~~java
public interface CustomerService {
    Customer findById(long id);
}

@Service
public class DefaultCustomerService implements CustomerService {

    @Override
    @Transactional(readOnly = true)
    public Customer findById(long id) {
        // Query data.
    }
}
~~~

The command should depend on `CustomerService`:

~~~java
@ShellComponent
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }
}
~~~

When using a JDK proxy, the injected reference might not be an instance of `DefaultCustomerService`. Therefore, injecting by interface keeps the command independent of the concrete implementation class.

### Methods unsuitable for proxying

- `private` methods cannot be overridden for CGLIB interception.
- `final` methods cannot be overridden in a class-based proxy.
- `final` classes cannot be subclassed by CGLIB.
- With JDK proxies, methods must be invoked through the proxied interface.
- Keep transactional methods `public` and invoke them via the bean reference.

Spring Framework 6 additionally supports `protected` or package-visible methods for class-based proxies in some configurations; however, using `public` methods keeps behavior clearer and more consistent across proxy types.

## 7. Other AOP mechanisms also require calls through the proxy

Transactions are the most visible example, yet the principle of calling beans through a proxy applies to many mechanisms built on Spring AOP:

| Mechanism | Effect when call is intercepted |
|---|---|
| `@Transactional` | Opens, joins, commits, or rolls back a transaction |
| `@Cacheable` | Checks the cache before running the method and stores results per configuration |
| `@CacheEvict` | Evicts cache entries based on conditions |
| `@Async` | Dispatches execution to a configured executor |
| `@Retryable` | Retries the call upon errors matching the retry policy |
| `@PreAuthorize` | Checks access permissions before running the method when method security is enabled |

These annotations do not work merely by being written on a method. The bean must be Spring-managed, the corresponding infrastructure must be enabled, and the call must pass through the proxy in proxy mode.

### Do not assume transactions propagate across threads

With imperative transactions using `PlatformTransactionManager`, transaction state is typically bound to the executing thread. If a transactional method spawns work onto a new thread, that new thread does not automatically join the original thread's transaction.

For example, `@Async` can offload a method to another executor. Do not assume an open transaction in a command automatically spans asynchronous work. Design separate transactions for background tasks or use coordination mechanisms suited to your data model.

## 8. Rollback and exceptions when commands call services

Spring transaction defaults:

| Outcome from service method | Default behavior |
|---|---|
| Normal return | Commits if transaction is not marked rollback-only |
| Throws `RuntimeException` | Rolls back |
| Throws `Error` | Rolls back |
| Throws checked exception | Does not automatically roll back |

If a checked exception must trigger a rollback, declare it explicitly:

~~~java
@Transactional(rollbackFor = ImportFormatException.class)
public void importFile(Path file) throws ImportFormatException {
    // Read and save data.
}
~~~

The command can catch exceptions after the service call passes through the proxy:

~~~java
@ShellMethod(key = "orders create")
public String create(long customerId) {
    try {
        OrderReceipt receipt = orderService.create(customerId);
        return "Created order " + receipt.orderNumber();
    }
    catch (OrderRejectedException ex) {
        return "Cannot create order: " + ex.getMessage();
    }
}
~~~

The exception has already exited the transactional method and been processed by the transaction interceptor before returning to the command. Thus, the command can translate the error into a friendly message after rollback has already happened. If the service itself catches the exception inside the transaction and returns normally, the transaction may commit unless the code marks it rollback-only or throws an appropriate exception.

## 9. Checking whether a bean is proxied and a transaction is active

You can check for a proxy at runtime using `AopUtils.isAopProxy(...)`:

~~~java
import org.springframework.aop.support.AopUtils;

boolean proxied = AopUtils.isAopProxy(orderService);
~~~

A `true` result indicates the reference is a Spring AOP proxy. It does not prove a specific transaction is active, because the proxy could exist for another advice or the invoked method might not match transaction metadata.

To check for an active transaction inside a service:

~~~java
import org.springframework.transaction.support.TransactionSynchronizationManager;

public OrderReceipt create(long customerId) {
    boolean active =
            TransactionSynchronizationManager.isActualTransactionActive();

    if (!active) {
        throw new IllegalStateException("No active transaction.");
    }

    // Execute business logic.
}
~~~

This check is useful for diagnostics or testing. In normal business code, avoid using it as a substitute for clear transaction design.

### Testing rollback through the injected bean

A Spring context test can invoke the service bean and verify that data is not persisted after a runtime exception:

~~~java
@SpringBootTest
class OrderServiceIntegrationTest {

    @Autowired
    private OrderService orderService;

    @Autowired
    private OrderRepository orderRepository;

    @Test
    void rollsBackWhenReservationFails() {
        long before = orderRepository.count();

        assertThatThrownBy(() -> orderService.createWithFailure(42L))
                .isInstanceOf(InventoryUnavailableException.class);

        assertThat(orderRepository.count()).isEqualTo(before);
    }
}
~~~

In this example, the test invokes the Spring-injected reference. `createWithFailure` should save a record and then throw `InventoryUnavailableException`, a runtime exception. Inspecting database state after the exception exits the service verifies that the transaction proxy rolled back. Do not annotate the test method with `@Transactional` in this example, so the test's own transaction does not mask the commit/rollback boundary being verified on the service.

## 10. Common issues

| Symptom | Possible cause | Solution |
|---|---|---|
| `@Transactional` has no effect | Service was created with `new` or is not a Spring bean | Register the service as a bean and inject it from the container |
| Command calls service but data does not roll back | Method was not called through the proxy, or exception does not match rollback rules | Check the proxy, call path, and exception type |
| Method has `@Transactional` but opens no transaction | Transaction management or transaction manager is not configured | Check data dependencies, `PlatformTransactionManager`, and transaction infrastructure |
| Internal method lacks `REQUIRES_NEW` | Self-invocation via `this` bypasses the proxy | Move method to another bean or call through the proxy reference |
| Injecting implementation fails with type mismatch | Bean is wrapped in a JDK proxy exposing only the interface | Inject via interface or deliberately configure class-based proxying |
| `final` method is not intercepted | CGLIB cannot override `final` methods | Remove `final` from methods/classes requiring proxying or choose another design |
| `private` method does not run advice | Private methods cannot be overridden by a proxy | Place advice boundaries on `public` methods invoked externally |
| Checked exception does not roll back | Default rules only roll back on `RuntimeException` and `Error` | Declare `rollbackFor` when business logic requires rollback |
| Command catches exception yet transaction still commits | Exception was caught inside the service before reaching the transaction interceptor | Let the exception propagate out or mark rollback-only |
| `@Async` task is not inside the command's transaction | Work executes on a different thread | Create a dedicated transaction for the asynchronous task |
| `AopUtils.isAopProxy` returns `false` | Bean has no applicable advice or is not proxied | Check bean type, annotations, infrastructure, and context scanning |

## 11. Checklist for integrating commands with proxied beans

- Register commands with `@ShellComponent` and services with `@Service` or `@Bean`.
- Use constructor injection for repositories and services.
- Never instantiate services manually with `new` inside commands.
- Place transaction boundaries on business services.
- Ensure a transaction manager and annotation-driven transaction management are configured.
- Invoke transactional methods through Spring-injected bean references.
- Avoid self-invocation for methods requiring distinct propagation or advice.
- Use interfaces when commands should remain independent of specific proxy types.
- Check method visibility and avoid `final`/`private` at proxy boundaries.
- Specify rollback rules for checked exceptions.
- Do not assume imperative transactions propagate to new threads.
- Test with a Spring context and verify actual database rollback.

## 12. Hands-on exercise

Create an `orders create --customer-id <id>` command with a business operation that writes data:

1. Create `OrderCommands` using `@ShellComponent`, receiving `OrderService` via constructor.
2. Create `DefaultOrderService` as a Spring bean using `@Service`.
3. Declare `@Transactional` on the service's `create(...)` method.
4. Call a repository to save the order and call `InventoryService` to reserve inventory.
5. Configure a transaction manager appropriate for the JDBC or JPA setup in use.
6. Run the command successfully and verify the order is saved.
7. Trigger an `InventoryUnavailableException` after saving the order; verify the order data is rolled back.
8. Try replacing constructor injection with `new DefaultOrderService(...)` and observe that the transaction proxy is no longer applied.
9. Create a `@Transactional(propagation = REQUIRES_NEW)` method called via `this`, then move that method to a separate bean and compare behavior.
10. Use `AopUtils.isAopProxy(...)` to inspect the injected service reference.
11. Use `TransactionSynchronizationManager.isActualTransactionActive()` inside the service to verify an active transaction.
12. Test a checked exception and configure `rollbackFor` when business logic requires rollback.

Once finished, explain the path from the command method through the service proxy to the transaction manager, and why an internal call within the same bean does not trigger advice a second time.

## References

- [Spring Shell 3.3 – Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): creating commands and using `@ShellComponent`.
- [Spring Shell 3.3 – Legacy Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html): how `@ShellComponent` and `@ShellMethod` register commands from Spring beans.
- [Spring Framework – Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html): enabling transaction management, rollback rules, method visibility, and self-invocation limitations.
- [Spring Framework – Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html): JDK dynamic proxies, CGLIB, and how calls go through or bypass proxies.
- [Spring Framework – Declarative Transaction Implementation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-decl-explained.html): roles of `TransactionInterceptor`, AOP proxies, and the transaction manager.
- [Spring Framework – EnableTransactionManagement API](https://docs.spring.io/spring-framework/docs/6.1.15/javadoc-api/org/springframework/transaction/annotation/EnableTransactionManagement.html): enabling annotation-driven transaction management.
- [Spring Framework – Transactional API](https://docs.spring.io/spring-framework/docs/6.1.15/javadoc-api/org/springframework/transaction/annotation/Transactional.html): transaction attributes, propagation, and rollback rules.
