# Proxies, Self-Invocation, and Why Transactions Do Not Apply

## Lesson Objectives

In a Spring Data Neo4j (SDN) application, `@Transactional` is typically placed on a service to group multiple graph read/write operations into a single unit of work. However, there are cases where a method is annotated yet no transaction is opened, propagation does not behave as expected, or data does not roll back when an error occurs.

A major cause is Spring AOP's proxy mechanism. In the default proxy mode, a transaction is only applied when a call goes through the Spring-created proxy. When a method in a bean calls another method on the same bean using `this.method()`, that internal call bypasses the proxy, so the transaction interceptor is not triggered for the called method.

This lesson explains how proxies work, analyzes self-invocation, identifies the limitations of JDK proxies and class-based proxies, and demonstrates how to structure services and transactions so Neo4j operations have clear boundaries.

## 1. How Does Spring Apply @Transactional via Proxies?

Spring manages declarative transactions through a transaction interceptor. With proxy mode configured, the container creates a proxy wrapping a bean that has transactional methods. When another bean calls a method through the proxy, the interceptor:

1. Reads the metadata of `@Transactional`.
2. Locates the appropriate transaction manager.
3. Opens a new transaction or joins an existing transaction according to propagation.
4. Invokes the real method on the target object.
5. Commits or rolls back based on the execution result and rollback rules.

The call flow can be visualized as:

```mermaid
sequenceDiagram
    participant C as Caller / Controller
    participant P as Spring Proxy
    participant I as Transaction Interceptor
    participant S as Service Target
    participant N as Neo4j

    C->>P: placeOrder()
    P->>I: Intercept method
    I->>N: Begin transaction
    I->>S: Invoke target method
    S->>N: Save order / update graph
    S-->>I: Return or throw
    alt Success
        I->>N: Commit
    else RuntimeException or Error
        I->>N: Rollback
    end
    I-->>P: Return result
    P-->>C: Result
```

The crucial point is that the caller receives a proxy from the Spring container rather than calling the target object directly. The proxy is where the transaction interceptor gets the chance to run before the actual method executes.

Example service:

```java
@Service
public class OrderService {

    private final OrderRepository orderRepository;

    public OrderService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional
    public void placeOrder(Order order) {
        orderRepository.save(order);
    }
}
```

When a controller injects `OrderService` from Spring and calls `placeOrder()`, the call goes through the proxy. If the Neo4j transaction manager is configured properly, the save operation executes within the transaction managed by the interceptor.

In a Spring Boot application using SDN, auto-configuration usually provides the transaction infrastructure for Neo4j. If configuring manually, you need `Neo4jTransactionManager` and must enable transaction management with `@EnableTransactionManagement` when the application setup requires it. If the application has multiple transaction managers, specify the manager for Neo4j explicitly so the method does not use the wrong resource.

## 2. What Is Self-Invocation?

Self-invocation occurs when one method calls another method on the same object. Example:

```java
@Service
public class OrderService {

    @Transactional
    public void placeOrder(Order order) {
        saveOrder(order);
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void saveOrder(Order order) {
        // Save order.
    }
}
```

When a controller calls `placeOrder()` on the injected bean, the external call passes through the proxy and `placeOrder()`'s transaction is applied. Inside `placeOrder()`, however, the call `saveOrder(order)` is a direct call on the same target object. It does not go back through the proxy.

Therefore, the annotation on `saveOrder()` is not read by the interceptor on that internal call. `Propagation.REQUIRES_NEW` is not applied: the method does not create an independent transaction as the annotation suggests.

This is a common point of confusion: self-invocation does not necessarily cause all inner operations to run without a transaction. In the example above, `placeOrder()` already opened a transaction through the proxy, so `saveOrder()` still executes inside the existing transaction. What gets bypassed is `saveOrder()`'s own transaction metadata, such as `REQUIRES_NEW`, `readOnly`, isolation, or timeout.

If the outer method has no transaction, an internal call will not open a transaction just because the inner method has `@Transactional`. Underlying repository operations may have their own transactions per repository defaults, but that does not create a single service transaction encompassing all the logic.

## 3. Comparing External Calls and Self-Invocation

Consider two scenarios:

```java
@Service
public class CustomerService {

    @Transactional
    public void updateProfile(String id) {
        // Call from another bean enters through the proxy.
        updateGraph(id);
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void updateGraph(String id) {
        // Internal call from updateProfile().
    }
}
```

| Call Pattern | Goes Through Proxy? | Called Method's Transaction Annotation |
|---|---:|---|
| Controller calls `customerService.updateProfile(id)` | Yes | Applied |
| Another bean calls `customerService.updateGraph(id)` via dependency injection | Yes | Applied |
| `updateProfile()` calls `this.updateGraph(id)` | No | Ignored on this call |
| Method calls `updateGraph(id)` without `this` prefix | No | Also self-invocation |

Whether you explicitly write `this.updateGraph(id)` or simply `updateGraph(id)` does not change the underlying behavior. Both invoke directly on the current object.

For the transaction interceptor to run, the call must originate from outside the target object and pass through the proxy. Thus, merely seeing an annotation on a method is not enough to conclude a transaction was applied.

## 4. What Is Bypassed When Self-Invocation Occurs?

When a transactional method is invoked internally, the interceptor does not process that method's metadata. The impact depends on the existing transaction context.

### Own Propagation Is Not Applied

Example where both the outer and inner methods have transactions:

```java
@Transactional
public void checkout() {
    // Transaction T1 already exists.
    this.writeAuditRecord();
}

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeAuditRecord() {
    // Intended to create an independent transaction T2.
}
```

Because the `writeAuditRecord()` call bypasses the proxy, Spring does not suspend T1 and does not open T2. The inner code runs in the existing transaction T1. If `checkout()` rolls back, the audit change rolls back with the same transaction.

If the business logic genuinely requires the audit record to persist independently even when checkout fails, ensure `REQUIRES_NEW` is applied via a proxied call or use an explicit transaction boundary.

### Own readOnly, Isolation, and Timeout Are Not Applied

Attributes such as:

- `readOnly = true`
- `isolation = ...`
- `timeout = ...`
- `rollbackFor = ...`
- `noRollbackFor = ...`

are all metadata processed by the transaction interceptor. When self-invocation skips the interceptor, the called method's own attributes have no effect on that call.

For example, if the outer method is running in a write transaction, an internal method annotated with `@Transactional(readOnly = true)` does not convert the active transaction to read-only. Conversely, if the outer method has no transaction, a read-only annotation on an internal method does not open a transaction either.

### Propagations Requiring Transaction Checks May Not Be Enforced

`MANDATORY` and `NEVER` are clear examples. When called through a proxy, Spring checks for an existing transaction according to propagation. With self-invocation, the interceptor does not run, so these checks are skipped as well.

Do not rely on an annotation on an internal method as an enforcement check if all call paths remain inside the same class.

## 5. Extracting a Service into a Separate Bean Is the Clearer Fix

A common design pattern is moving work that requires its own transaction into another Spring bean. The service then calls through an injected dependency, and the call goes through the collaborator bean's proxy.

```java
@Service
public class OrderService {

    private final OrderRepository orderRepository;
    private final InventoryService inventoryService;

    public OrderService(
            OrderRepository orderRepository,
            InventoryService inventoryService) {
        this.orderRepository = orderRepository;
        this.inventoryService = inventoryService;
    }

    @Transactional
    public void checkout(Order order) {
        orderRepository.save(order);
        inventoryService.reserve(order);
    }
}
```

The bean handling inventory:

```java
@Service
public class InventoryService {

    private final InventoryRepository inventoryRepository;

    public InventoryService(InventoryRepository inventoryRepository) {
        this.inventoryRepository = inventoryRepository;
    }

    @Transactional
    public void reserve(Order order) {
        // Check and update inventory.
        inventoryRepository.reserveFor(order);
    }
}
```

With the default `REQUIRED` propagation, `InventoryService.reserve()` joins `OrderService.checkout()`'s transaction if both use the same Neo4j transaction manager. If one operation fails and an exception rolls back the transaction, changes within that same transaction roll back together.

If the business workflow needs an independent transaction, place `REQUIRES_NEW` on the collaborator bean's method:

```java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeIndependentAudit(Order order) {
    auditRepository.save(AuditRecord.from(order));
}
```

Now the call from the other bean passes through the proxy of `InventoryService` or `AuditService`, so propagation is processed. Remember that an independent transaction can commit even if the outer transaction rolls back. Only use `REQUIRES_NEW` when the business logic truly requires that independence; if all changes must be atomic together, use `REQUIRED`.

Splitting beans also clarifies responsibilities: one service coordinates the use case, while the collaborator service owns a distinct group of business operations. This is usually the easiest approach to read and test.

## 6. Using TransactionTemplate When Explicit Boundaries Are Needed

If you do not want to extract a processing block into a separate bean, you can use `TransactionTemplate`. This is a programmatic transaction API; the callback executes in a transaction managed by the template, so it does not depend on self-invocation.

Configuring the template with the Neo4j transaction manager:

```java
@Configuration
public class TransactionConfiguration {

    @Bean
    TransactionTemplate neo4jTransactionTemplate(
            PlatformTransactionManager transactionManager) {
        return new TransactionTemplate(transactionManager);
    }
}
```

If the application has multiple transaction managers, inject the specific bean managing Neo4j rather than using an unqualified parameter. The example above assumes only one matching `PlatformTransactionManager` exists.

Using it in a service:

```java
@Service
public class OrderService {

    private final TransactionTemplate transactionTemplate;
    private final OrderRepository orderRepository;
    private final InventoryRepository inventoryRepository;

    public OrderService(
            TransactionTemplate transactionTemplate,
            OrderRepository orderRepository,
            InventoryRepository inventoryRepository) {
        this.transactionTemplate = transactionTemplate;
        this.orderRepository = orderRepository;
        this.inventoryRepository = inventoryRepository;
    }

    public void checkout(Order order) {
        transactionTemplate.executeWithoutResult(status -> {
            orderRepository.save(order);
            inventoryRepository.reserveFor(order);
        });
    }
}
```

Operations inside the callback join the same transaction opened by the template. If the callback throws an unchecked exception or sets rollback-only, the transaction rolls back according to Spring's rules.

Propagation, isolation, or timeout can be configured on the template itself before execution. This approach fits when the transaction boundary is part of an algorithm and must be controlled right at the call site.

## 7. Self-Injection and AopContext: Know How to Evaluate Them, Not as a First Choice

There are ways to force internal calls back through a proxy, but they couple code more tightly to AOP mechanics.

### Injecting the Bean's Own Proxy

Some applications inject the bean's own proxy via a lazy reference or provider and invoke methods on that reference. Because the call goes through the proxy, the interceptor can run.

However, self-injection introduces a conceptual circular dependency, blurs the distinction between target object and proxy, and complicates testing. Constructor self-injection can also cause circular initialization issues. When transaction boundaries need to be separated, a dedicated collaborator bean is usually easier to understand.

### Using AopContext.currentProxy()

Spring can expose the current proxy so code can retrieve it and call back through it:

```java
@EnableAspectJAutoProxy(exposeProxy = true)
@Configuration
class AopConfiguration {
}
```

```java
public void checkout(Order order) {
    OrderService proxy = (OrderService) AopContext.currentProxy();
    proxy.writeAuditRecord(order);
}
```

This ties business code to Spring AOP and only works when the proxy is exposed for the current call. If the method was not invoked through a proxy, `currentProxy()` has no proxy to return. Therefore, this is typically a last resort when bean structure cannot be changed.

Do not use `AopContext.currentProxy()` as the default fix for every self-invocation. Prefer separating responsibilities or using `TransactionTemplate`.

## 8. AspectJ Mode Can Intercept Self-Invocation

Proxy mode only intercepts calls going through a proxy. Spring also supports transaction aspects via AspectJ weaving. When the aspect is woven into bytecode, advice can apply to internal calls within the same object.

Transaction management configuration can choose AspectJ mode:

```java
@Configuration
@EnableTransactionManagement(mode = AdviceMode.ASPECTJ)
public class TransactionConfiguration {
}
```

This approach requires the corresponding dependencies and weaving configuration, such as Spring Aspects with compile-time weaving or load-time weaving. Simply changing the `mode` attribute without configuring weaving will not make self-invocation work automatically.

AspectJ mode fits systems already using weaving or requiring AOP across internal calls on a broad scale. For typical SDN applications, proxy mode and clean bean design are usually simpler.

## 9. JDK Proxies, Class-Based Proxies, and Method Visibility

Spring AOP can create proxies in two primary ways:

| Proxy Type | How It Works | What to Watch Out For |
|---|---|---|
| JDK dynamic proxy | Creates a proxy object implementing the bean's interfaces | Calls must go through methods declared on an interface |
| Class-based proxy (CGLIB) | Creates a subclass of the bean class to override methods | The class and methods must be overridable; private/final methods cannot be intercepted this way |

With a JDK proxy, callers must invoke methods exposed on the interface through the interface proxy. `@Transactional` can be placed on the implementation's methods; Spring's transaction infrastructure can inspect metadata on the target class. For good compatibility between proxy mode and AspectJ mode, place the annotation on the implementation class's methods rather than only on the interface.

With a class-based proxy, the class must not be `final`; methods must not be `final` or `private`. Modern Spring versions also support protected and package-visible methods in class-based proxies, but public methods remain the most portable choice across proxy configurations and versions.

To avoid differences across environments, prefer:

- Placing `@Transactional` on public service methods.
- Invoking services through Spring-injected beans.
- Not instantiating services with `new`.
- Not calling transactional methods from constructors or initialization methods before the proxy is ready.
- Not marking classes/methods `final` when class-based proxies are needed.

Placing the annotation on a private method or final method cannot force an internal call to go through a proxy. Changing visibility alone does not solve the fundamental nature of self-invocation either.

## 10. Other Reasons Why Transactions Are Not Applied

Self-invocation is a common cause, but not the only one.

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Method has the annotation but opens no transaction | Bean is not managed by Spring | Check whether the bean is injected from the container or created with `new` |
| Only calls from other classes have transactions | Self-invocation | Check whether the call passes through a proxy |
| Private/final method is not intercepted | Proxy limitation | Use a proxiable method and call through the bean |
| Annotation has no effect in manually configured app | Transaction management not enabled | Check `@EnableTransactionManagement` or auto-configuration |
| Transaction opens but queries run on another database | Wrong transaction manager selected | Explicitly specify the transaction manager managing Neo4j |
| Some operations commit individually | Repository operations have separate transactions or service boundary does not cover them | Check transaction context and where annotations are placed |
| Exception occurs yet data still commits | Exception does not trigger rollback by default or was caught | Check exception type and rollback rules |
| Class-level annotation behaves unexpectedly | Method-level override or proxy type | Inspect metadata on both class and method |

With SDN, the transaction manager must manage the proper Neo4j resources. If the application has only one transaction manager, `@Transactional` is usually enough for Spring to select it. If JPA/JDBC or multiple databases are also present, specify the manager by its actual bean name, such as the `transactionManager` attribute of `@Transactional`.

## 11. Transaction Does Not Roll Back: Checking Rollback Rules

By default, Spring rolls back a transaction when a method throws a `RuntimeException` or `Error` out of the interceptor-managed boundary. Checked exceptions do not automatically trigger rollback under default rules; applications can change the default policy at the transaction management level in Spring versions supporting rollback configuration for all exceptions.

Example:

```java
@Transactional
public void createOrder(Order order) throws IOException {
    orderRepository.save(order);
    throw new IOException("External validation failed");
}
```

With a checked exception like `IOException`, the default transaction may commit instead of rolling back. If the business logic requires rollback, declare it explicitly:

```java
@Transactional(rollbackFor = IOException.class)
public void createOrder(Order order) throws IOException {
    orderRepository.save(order);
    throw new IOException("External validation failed");
}
```

Also note that if the method catches an exception and does not rethrow it, the interceptor sees the method complete normally and may commit. If you want rollback after catching an error, rethrow an appropriate exception or mark the transaction as rollback-only through the corresponding transaction status mechanism.

Distinguish two categories of causes:

- **Transaction was not opened:** usually related to proxies, self-invocation, bean lifecycle, or transaction manager.
- **Transaction opened but did not roll back:** usually related to exception type, rollback rules, caught exceptions, or the transaction being marked with another state.

## 12. Testing Self-Invocation and Transaction Boundaries

A unit test calling `new OrderService(...)` directly does not test Spring's proxy transactions. You need an integration test that boots the application context so calls pass through the bean proxy with a real transaction manager or matching test infrastructure.

Self-invocation can be tested by observing propagation. For instance, the outer method opens a transaction, and the inner method is marked `REQUIRES_NEW` and invoked internally. If the inner method truly went through a proxy, the outer transaction would be suspended while the inner method ran. If self-invocation bypasses the proxy, both operations use the outer transaction.

Test skeleton:

```java
@SpringBootTest
class TransactionProxyTest {

    @Autowired
    private OrderService orderService;

    @Test
    void shouldInvokeServiceThroughSpringProxy() {
        assertTrue(AopUtils.isAopProxy(orderService));

        // Call use case from injected bean.
        // Verify graph state after commit or rollback.
    }
}
```

To test real rollback behavior with Neo4j:

1. Create initial test data.
2. Call the service method through the injected bean.
3. Have the method throw an unchecked exception after writing multiple changes.
4. Re-read the graph in a new transaction.
5. Verify all changes belonging to the transaction rolled back.
6. Write dedicated tests for checked exceptions with and without `rollbackFor`.
7. Write dedicated tests for `REQUIRES_NEW` to verify the independent transaction commits when the outer transaction rolls back, if that is the desired behavior.

If specifically verifying self-invocation, you can record transaction identity or use a test callback/hook to observe the transaction context in the outer and inner methods. Avoid asserting only that the method ran; what must be proved is that the interceptor applied the right propagation and the graph has the right state after commit/rollback.

## 13. Diagnostic Process When @Transactional Has No Effect

When observing partial commits or incorrect propagation, check in order:

1. **Verify the bean:** Is the service created by Spring and injected from the container?
2. **Verify the proxy:** Is the bean actually a proxy under the running configuration?
3. **Verify the call path:** Did the caller invoke through the proxy, or is the method calling itself via `this`?
4. **Verify the method:** Does the method have visibility and modifiers compatible with the proxy type?
5. **Verify the transaction manager:** Is the selected manager the Neo4j manager?
6. **Verify propagation:** What transaction currently exists, and should the method join, create a new one, or reject it?
7. **Verify rollback rules:** Is the exception checked or unchecked, and was it caught inside the method?
8. **Verify repositories:** Do repository methods have their own default transactions that make external observations misleading?
9. **Verify tests:** Is graph state re-read after the transaction finishes?

Do not fix this by adding `@Transactional` to every method. Identify the exact business boundary requiring atomicity, then place the annotation on the method invoked through a proxy or use a programmatic transaction API.

## 14. Common Mistakes

| Mistake | Cause | Resolution |
|---|---|---|
| Calling `this.inner()` and expecting `REQUIRES_NEW` to work | Self-invocation bypasses proxy | Move the inner method to another bean or use TransactionTemplate |
| Inner method is annotated yet opens no transaction | Call does not go through proxy | Call from another bean or move the transaction boundary outward |
| Thinking self-invocation always runs outside all transactions | Overlooking an existing transaction | Distinguish the inner method's interceptor from the outer method's transaction context |
| Placing `@Transactional` on private methods | Proxies do not intercept private methods | Place transaction boundaries on suitable methods invoked through a proxy |
| Instantiating a service with `new` | Object is not proxied by Spring | Inject the bean from the application context |
| Using `REQUIRES_NEW` when wanting all changes to roll back together | Independent transaction can commit on its own | Use `REQUIRED` when shared atomicity is needed |
| Catching an exception and returning normally | Interceptor sees no error to roll back by default | Rethrow the exception or mark rollback-only |
| Checked exception does not roll back | Default rules primarily roll back RuntimeException/Error | Declare an appropriate `rollbackFor` |
| Multiple transaction managers exist without specifying one | Method may pick a manager not managing Neo4j | Specify the Neo4j manager explicitly per app configuration |
| Switching to AspectJ mode without enabling weaving | Aspect is not woven into classes | Configure dependencies and compile/load-time weaving completely |

## 15. Self-Check

1. Which component does Spring use to apply `@Transactional` in proxy mode?
2. Why can a call from a controller through an injected bean open a transaction?
3. What is self-invocation and why does `this.method()` bypass the transaction interceptor?
4. When the outer method has already opened a transaction, which transaction does a self-invoked inner method run in?
5. Why does `Propagation.REQUIRES_NEW` on an internally called method have no effect?
6. How do JDK proxies and class-based proxies differ in which methods they intercept?
7. Why are private or final methods unsuitable for class-based proxies?
8. When should a method be extracted into a separate bean?
9. How does `TransactionTemplate` solve self-invocation?
10. How does AspectJ mode differ from proxy mode?
11. Why might checked exceptions not roll back a transaction by default?
12. When an application has multiple transaction managers, what must be checked?

Create two services for order placement and audit logging. Have the order service open a transaction, then call the audit service with `REQUIRES_NEW` propagation. Test the case where the order transaction rolls back while the audit still commits. Next, turn the audit call into a self-invocation within the same class and observe that `REQUIRES_NEW` is no longer applied. Finally, try using `TransactionTemplate` to define an explicit transaction boundary.

## References

- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Framework — Understanding the Spring Transaction Abstraction](https://docs.spring.io/spring-framework/reference/data-access/transaction/strategies.html)
- [Spring Framework — @Transactional Annotation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Framework — Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html)
- [Spring Data Neo4j — Transactions](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
