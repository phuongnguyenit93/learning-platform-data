# Spring Proxies, Self-Invocation, and When Transactions Fail to Activate

In a Spring application using Hibernate/JPA, many developers simply add `@Transactional` to manage commits, rollbacks, and the persistence context without manually writing `beginTransaction()` or `commit()`. This approach is very convenient, yet it comes with an important architectural condition: **when using Spring transaction management in default proxy mode, the method call must pass through the Spring AOP proxy for the transaction interceptor to have a chance to run.**

A classic bug:

~~~java
@Service
public class OrderService {

    public void placeOrder(OrderRequest request) {
        saveOrder(request);
    }

    @Transactional
    public void saveOrder(OrderRequest request) {
        // JPA persist, update, or query.
    }
}
~~~

It is easy to assume `saveOrder()` always has a transaction because it is annotated with `@Transactional`. However, `placeOrder()` internally calls `this.saveOrder()` on the same object, which can **go straight to the target method without passing through the proxy**. If `placeOrder()` was not invoked under an existing transaction, logic expecting a transaction in `saveOrder()` may not receive the desired transaction boundary.

The bug becomes even subtler when the inner method uses:

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeAudit() { ... }
~~~

If invoked internally, Spring has no opportunity to handle `REQUIRES_NEW`. If an outer transaction already exists, `writeAudit()` may still execute in **the old transaction** instead of a separate one, leading everyone to believe transaction separation succeeded.

This lesson explains Spring transaction proxies, self-invocation, cases where `@Transactional` is not activated, JDK vs CGLIB proxy differences, method visibility, propagation, Spring Data JPA/Hibernate, diagnostic signs, design solutions, and how to write integration tests verifying transaction behavior.

---

## 1. Understanding What @Transactional Does

`@Transactional` is metadata describing **transactional intent** on a class or method. In Spring transaction management with AOP proxies, a transaction interceptor reads this metadata when a method is invoked through the proxy and coordinates with an appropriate `PlatformTransactionManager` to:

1. Decide whether to start a new transaction, join an existing one, or adjust scope according to `Propagation`.
2. Apply supported attributes such as isolation, timeout, and read-only.
3. Invoke the business method.
4. When the method finishes, request commit or rollback based on the outcome and rollback rules.
5. Clean up resources/thread-bound transaction context per the transaction manager's contract.

Example:

~~~java
@Service
public class PaymentService {

    private final PaymentRepository repository;

    public PaymentService(PaymentRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void capture(Long paymentId) {
        Payment payment = repository.findById(paymentId)
            .orElseThrow();
        payment.capture();
    }
}
~~~

If `capture()` is called through the Spring proxy and the transaction manager is configured properly, Hibernate can manage the entity in the persistence context and flush changes when the transaction finishes. You do not need to call `repository.save(payment)` just to trigger dirty checking on a managed entity, provided mappings and transaction boundaries are appropriate.

### 1.1. @Transactional Is Not a Special Java Keyword

The Java compiler does not automatically insert begin/commit instructions merely upon seeing an annotation. If you create a new instance with `new` or call a method without interception, the annotation may have no effect at all.

### 1.2. One Annotation Does Not Mean a New Transaction

Even when the interceptor runs, the result still depends on `propagation`:

- `REQUIRED` (default): join an existing transaction or create a new one.
- `REQUIRES_NEW`: suspend the outer transaction (if any) and open an independent transaction.
- `SUPPORTS`: join if one exists, or run non-transactionally if none exists.
- `MANDATORY`: require an existing transaction, otherwise throw an error.
- `NOT_SUPPORTED`: run non-transactionally, suspending any existing outer transaction.
- `NEVER`: require that no transaction exists.
- `NESTED`: savepoint/nested transaction mechanism when supported by the manager/resource.

Therefore, the right question is not merely "did the annotation activate?" but **did the interceptor handle the method, is a transaction active, and which transaction is the method participating in?**

## 2. What Is a Spring AOP Proxy?

When configuring transaction management, Spring can create a **proxy object** wrapping the bean that needs interception.

~~~mermaid
sequenceDiagram
    participant C as Controller / Other Bean
    participant P as Spring AOP Proxy
    participant T as OrderService target
    participant TM as TransactionManager
    participant DB as Hibernate / Database

    C->>P: placeOrder(...)
    P->>TM: begin/join per @Transactional
    P->>T: invoke business method
    T->>DB: entity operations / SQL
    DB-->>T: result
    T-->>P: return
    P->>TM: commit or rollback
    P-->>C: return / exception
~~~

The proxy is the object Spring hands to other beans during dependency injection in the corresponding AOP model. The transaction interceptor sits **on the path through the proxy**.

### 2.1. Proxy Object and Target Are Not the Same Concept

Typically:

- **Proxy:** the entry point responsible for applying transaction advice, security advice, and other interceptors.
- **Target:** the instance containing the actual business methods.

In many cases, calling a method on the proxy reaches the target. However, from inside the target, the `this` keyword points to the currently executing target itself, and does not automatically "loop back" to the proxy.

### 2.2. Proxy-Based AOP Only Intercepts Eligible Calls Through the Proxy

Two call paths:

~~~text
Bean A  --->  proxy(OrderService) ---> TransactionInterceptor ---> target.method()
                                  [@Transactional is processed]

target.placeOrder()
   |
   +---- this.saveOrder() ------------------------> target.saveOrder()
                                  [bypass proxy]
~~~

This is why self-invocation is well known in Spring. You must understand **the actual call path**, not just read annotations.

### 2.3. Configuring @EnableTransactionManagement

In plain Spring Java applications:

~~~java
@Configuration
@EnableTransactionManagement
public class PersistenceConfig {
    // DataSource, EntityManagerFactory, and transaction manager
    // must be configured appropriately.
}
~~~

In Spring Boot with Spring Data JPA or the appropriate starter, transaction infrastructure is normally auto-configured; adding `@EnableTransactionManagement` manually is not strictly required.

If transaction management is not enabled or no suitable transaction manager exists, annotations may go unprocessed or configuration errors may occur. Do not assume self-invocation is the cause before verifying that transaction infrastructure is working.

## 3. What Is Self-Invocation?

Consider the service:

~~~java
@Service
public class InventoryService {

    public void reserveMany(List<ReservationRequest> requests) {
        for (ReservationRequest request : requests) {
            reserveOne(request); // equivalent to this.reserveOne(...)
        }
    }

    @Transactional
    public void reserveOne(ReservationRequest request) {
        // Load Stock, check quantity, reduce inventory.
    }
}
~~~

If a controller calls `reserveMany()` (non-transactional), the call enters the target through the proxy, which finds no transaction advice to apply to `reserveMany()`. Inside, `reserveOne()` is invoked via `this`, so the annotation on `reserveOne()` **has no opportunity to trigger the interceptor**.

### 3.1. Why Doesn't this Route Through the Proxy?

Inside the target, a Java method invocation on `this` directly invokes the method on the current object. Spring AOP at the proxy does not intercept that call site.

This is not a Hibernate or JPA bug. Hibernate simply sees whether or not a Spring-established transaction/persistence context is present.

### 3.2. Different Method in the Same Class Is Still Self-Invocation

The following call patterns share the same nature:

~~~java
public void a() {
    b();
}

public void a() {
    this.b();
}

public void a() {
    helper();
}

private void helper() {
    b();
}
~~~

Merely changing `b()` to `this.b()` does not fix it. Extracting a private helper and calling the transactional method from that private helper does not route the call through the proxy either.

### 3.3. Self-Invocation Can Span Multiple Layers

Example:

~~~java
@Service
public class BillingService {

    public void charge() {
        validate();
    }

    private void validate() {
        persistCharge();
    }

    @Transactional
    public void persistCharge() {
        // ...
    }
}
~~~

Even across a chain of methods, all calls inside the same target never return to the proxy.

## 4. Three Scenarios to Distinguish: None, Existing, and New Transaction

Simply saying "self-invocation prevents transactions from running" can be misleading. Let us distinguish:

### 4.1. Case A — No Outer Transaction

~~~java
@Service
public class OrderService {

    public void checkout(OrderRequest request) {
        save(request); // internal call
    }

    @Transactional
    public void save(OrderRequest request) {
        // DB operations.
    }
}
~~~

If `checkout()` is called from a controller with no active transaction, `save()` does not open a transaction on its own because the proxy is bypassed.

Consequences may include:

- JPA `flush()`/DML needing a transaction throws `TransactionRequiredException`.
- Hibernate entity changes fail to commit as expected.
- A repository method opens its own separate transaction, hiding the missing service boundary.
- Operations execute in separate transactions instead of one unified business transaction.

### 4.2. Case B — An Outer Method Already Has a Transaction

~~~java
@Service
public class OrderService {

    @Transactional
    public void checkout(OrderRequest request) {
        save(request);
    }

    @Transactional
    public void save(OrderRequest request) {
        // ...
    }
}
~~~

When an external caller invokes `checkout()` through the proxy, a transaction opens. The internal call to `save()` still bypasses `save()`'s own interceptor, **yet save's body still executes inside the active transaction created by checkout**.

Therefore, saying "save has no transaction" here is **wrong**. More accurately: **save's annotation is not applied separately**. If `save` had different settings, those settings would be ignored.

### 4.3. Case C — Inner Method Requests REQUIRES_NEW

~~~java
@Service
public class OrderService {

    @Transactional
    public void checkout(OrderRequest request) {
        saveOrder(request);
        writeAudit(request); // self-invocation
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeAudit(OrderRequest request) {
        // Insert audit row.
    }
}
~~~

If `writeAudit()` is invoked internally, `REQUIRES_NEW` **is not activated**. `writeAudit()`'s body may still run inside `checkout()`'s transaction.

If `checkout()` rolls back, the audit row may roll back too, contrary to the expectation that "audit is a separate transaction."

### 4.4. Scenario Table

| Caller goes through proxy? | Outer method has transaction? | Inner method called via this? | Outcome |
| --- | --- | --- | --- |
| Yes | No | Yes, inner `@Transactional(REQUIRED)` | Inner annotation bypassed; may have no transaction |
| Yes | Yes | Yes, inner `@Transactional(REQUIRED)` | Runs in outer transaction; inner advice does not run |
| Yes | Yes | Yes, inner `@Transactional(REQUIRES_NEW)` | **Does not open a new transaction** |
| Yes | Yes | Yes, inner `@Transactional(NOT_SUPPORTED)` | **Does not suspend outer transaction** |
| Yes | Yes | Yes, inner `@Transactional(MANDATORY)` | No separate MANDATORY check; body still has outer transaction |
| Yes | No | Yes, inner `@Transactional(MANDATORY)` | Inner interceptor throws no exception; body may run without transaction |
| Yes | Any | No, calls another bean via proxy | Target method interceptor can apply propagation properly |
| No | No | Calling annotated method directly on `new` object | Annotation is not handled by a proxy |

Short rule: **Self-invocation bypasses advice, not necessarily an already-active transaction.**

## 5. Business Example: Order and Audit Must Separate Transactions

Suppose the requirements are:

- Placing an order executes in the main transaction.
- Writing an audit event about the order attempt must be saved independently, even if the order transaction rolls back.
- Auditing must not weaken the Order transaction boundary.

A design that **fails expectations**:

~~~java
@Service
public class CheckoutService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void placeOrder(OrderRequest request) {
        em.persist(Order.create(request));

        writeAudit(request); // self-invocation: REQUIRES_NEW is ignored.

        verifyBusinessConstraints(request);
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeAudit(OrderRequest request) {
        em.persist(AuditRecord.forAttempt(request));
    }
}
~~~

If `verifyBusinessConstraints()` throws a runtime exception, the entire main transaction rolls back. Because `writeAudit()` did not open a separate transaction, the audit record can roll back too.

### 5.1. Better Design: Extract a Separate Bean

~~~java
@Service
public class AuditWriter {

    private final AuditRepository auditRepository;

    public AuditWriter(AuditRepository auditRepository) {
        this.auditRepository = auditRepository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(OrderAttempt attempt) {
        auditRepository.save(AuditRecord.from(attempt));
    }
}
~~~

~~~java
@Service
public class CheckoutService {

    private final OrderRepository orderRepository;
    private final AuditWriter auditWriter;

    public CheckoutService(
            OrderRepository orderRepository,
            AuditWriter auditWriter) {
        this.orderRepository = orderRepository;
        this.auditWriter = auditWriter;
    }

    @Transactional
    public void placeOrder(OrderRequest request) {
        Order order = Order.create(request);
        orderRepository.save(order);

        auditWriter.recordAttempt(
            OrderAttempt.from(order, request)
        );

        verifyBusinessConstraints(order);
    }
}
~~~

Flow:

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant P as CheckoutService proxy
    participant S as CheckoutService target
    participant A as AuditWriter proxy
    participant DB as Database

    C->>P: placeOrder()
    P->>DB: BEGIN T1
    P->>S: business method
    S->>A: recordAttempt()
    A->>DB: suspend T1; BEGIN T2
    A->>DB: INSERT audit; COMMIT T2
    A-->>S: return
    S->>S: business validation throws
    S-->>P: exception
    P->>DB: ROLLBACK T1
~~~

### 5.2. Notes on Independent Auditing

`REQUIRES_NEW` typically requires a separate transaction/connection; the outer transaction can hold one connection while the inner transaction needs another. Size the pool appropriately, especially under concurrent requests.

Furthermore, an audit saying "order failed" written **before knowing the full outcome of T1** can carry wrong semantics. If the requirement is to emit an event **only when the order commits**, a transactional outbox inside T1 is usually more appropriate than writing the event with `REQUIRES_NEW`.

Do not choose propagation before defining exact audit/event semantics.

### 5.3. Errors in AuditWriter Can Affect the Outer Transaction

If `AuditWriter.recordAttempt()` throws an exception and `CheckoutService` does not handle it, the exception passes through the outer method's proxy, causing T1 to roll back per rollback rules.

T2 rolling back does not necessarily force T1 to roll back if the error is caught and handled per an appropriate policy, though business code must make that choice explicit. Do not treat `REQUIRES_NEW` as a mechanism that "cannot possibly affect other transactions."

## 6. Spring AOP Chooses JDK Dynamic Proxy or Class-Based Proxy

Spring typically uses one of two proxy types:

1. **JDK dynamic proxy:** implements one or more interfaces.
2. **Class-based proxy (usually based on CGLIB):** creates a subclass of the target class to intercept eligible methods.

Both rely on the call path passing through the proxy, so **both share the self-invocation limitation** in proxy-based mode.

### 6.1. JDK Dynamic Proxy

Interface example:

~~~java
public interface OrderOperations {
    void submit(OrderRequest request);
}
~~~

Implementation:

~~~java
@Service
public class OrderService implements OrderOperations {

    @Override
    @Transactional
    public void submit(OrderRequest request) {
        // ...
    }
}
~~~

The JDK proxy implements `OrderOperations`; another bean injecting `OrderOperations` and calling `submit()` can be intercepted.

Keep in mind:

- Methods **not exposed through the proxy interface** generally cannot be invoked through the JDK proxy by casting to the implementation.
- A JDK proxy is not a subclass of the implementation.
- From inside the target, `this.otherMethod()` still bypasses the proxy.

### 6.2. Class-Based / CGLIB Proxy

Spring can use class-based proxies when appropriate, notably in many default Boot setups.

~~~java
@Service
public class OrderService {

    @Transactional
    public void submit(OrderRequest request) {
        // ...
    }
}
~~~

The proxy is a subclass of `OrderService` and can intercept overridable methods supported by Spring AOP.

Important limitations:

- A `final class` cannot be subclassed in the standard CGLIB way.
- A `final method` cannot be overridden to intercept.
- A `private method` cannot be overridden and does not receive proxy advice.
- Methods not visible to the generated subclass under JVM rules cannot be intercepted either.
- Self-invocation on the target is still not solved by switching from JDK proxy to CGLIB.

### 6.3. Does Choosing a Class-Based Proxy Solve Self-Invocation?

**No.** Setting `proxyTargetClass = true` changes the proxy type; it does not turn `this.method()` inside the target into a call to the proxy.

Example:

~~~java
@EnableTransactionManagement(proxyTargetClass = true)
@Configuration
public class Config {
}
~~~

forces class-based proxies in that configuration, yet internal method calls still require another solution.

### 6.4. Proxy Type Affects DI and Casting

If Spring creates a JDK proxy for an interface, the following code may fail:

~~~java
@Autowired
private OrderService concreteType;
~~~

when the actual bean is a proxy implementing only `OrderOperations`. Injecting the interface is generally safer:

~~~java
@Autowired
private OrderOperations orderOperations;
~~~

With class-based proxies, the concrete type can usually be injected as a subclass, though you should not rely on this detail as a default contract if the application could change proxy strategy.

## 7. Method Visibility: public, protected, package-private, private

A common misconception is "every `@Transactional` on any method works."

In proxy-based Spring, that is untrue.

### 7.1. Public Methods Are the Safest and Clearer Choice

~~~java
@Service
public class TransferService {

    @Transactional
    public void transfer(TransferCommand command) {
        // ...
    }
}
~~~

If the method is invoked via a Spring proxy and transaction infrastructure is sound, this is the clearest case and generally portable across proxy strategies.

### 7.2. Private Methods

~~~java
@Service
public class TransferService {

    public void transfer() {
        debitAndCredit();
    }

    @Transactional
    private void debitAndCredit() {
        // ...
    }
}
~~~

An annotation on a private method **cannot have Spring proxy advice applied** in normal proxy setups. Private methods cannot be overridden for CGLIB interception and are not interface-based proxy entry points.

If the transaction boundary sits on a private helper, move it to a public method invoked via a proxy or extract a bean.

### 7.3. Protected and Package-Private: Depends on Version/Proxy

Since Spring Framework 6, proxy-based transactional support with class-based proxies can support `protected` and package-private methods under default transaction attribute handling in eligible cases.

With JDK interface proxies, methods exposed via interfaces are normally public. For a design that stays clear across versions/proxies, **use public transactional service methods**.

Do not state as an absolute rule that "every non-public @Transactional is ignored" across all Spring versions; visibility rules changed in newer releases.

### 7.4. Final Methods/Classes

~~~java
@Service
public final class FinalService {

    @Transactional
    public void execute() {
        // ...
    }
}
~~~

A class-based proxy cannot subclass a `final class`. A `final` method cannot be overridden either. With JDK dynamic proxies based on interfaces, interception happens at interface entry points differently, so behavior should not be inferred solely from the class being `final`.

Because of these differences, avoid putting `final` on Spring service classes/methods needing class-based advice unless you have explicitly verified the proxy strategy.

### 7.5. Kotlin Is a Special Case

In Kotlin, classes and methods are **`final` by default**. Spring Kotlin projects typically use the `kotlin-spring` / all-open plugin to open classes carrying Spring stereotypes when subclass proxying is needed.

If you forget to configure it, a Kotlin class annotated with `@Service` may fail to proxy as expected, especially when not using JDK interface proxies. Check build configuration, proxy types, and integration tests. Do not assume an annotation on a Kotlin method automatically bypasses `final` restrictions.

## 8. Placing Annotations on Interface vs Implementation?

Spring can detect transaction metadata on classes/methods in many scenarios, yet **placing `@Transactional` on the concrete implementation class/method is usually clearer** for proxy modes and tooling.

Preferred example:

~~~java
public interface AccountOperations {
    void transfer(Long from, Long to, BigDecimal amount);
}
~~~

~~~java
@Service
public class AccountService implements AccountOperations {

    @Override
    @Transactional
    public void transfer(
            Long from, Long to, BigDecimal amount) {
        // ...
    }
}
~~~

Do not rely on every Spring AOP/AspectJ configuration treating interface-only annotations identically.

### 8.1. Class-Level @Transactional

~~~java
@Service
@Transactional(readOnly = true)
public class CatalogService {

    public ProductView getProduct(Long id) {
        // Read-only transaction expectation.
    }

    @Transactional
    public void changePrice(Long id, BigDecimal price) {
        // Override class-level readOnly rule.
    }
}
~~~

A class-level annotation provides default transaction attributes; a method-level annotation can override them on the corresponding method when advice is applied.

If `getProduct()` internally calls `changePrice()`, the override on `changePrice()` **is not applied separately** via the proxy. The body may still run in `getProduct()`'s read-only transaction.

### 8.2. Do Not Rely on Inheritance/Overrides Without Verification

Transaction attribute resolution follows precedence rules across classes/methods/interfaces and depends on proxy strategy. In complex hierarchies, always test which methods are actually intercepted and which transaction attributes take effect. Avoid spreading transaction contracts across many hard-to-read inheritance layers.

## 9. Objects Not Managed by Spring

`@Transactional` is just an annotation on a class. If you instantiate manually:

~~~java
OrderService service = new OrderService(repository);
service.submit(request);
~~~

this object does not automatically get a Spring AOP proxy. There is no reason for a transaction interceptor to run merely because a method carries the annotation.

Similarly:

- Objects created in static factories outside the container.
- Helpers instantiated with `new` inside a service.
- Classes manually wired with dependencies that are not Spring beans.
- JPA entities or DTOs having `@Transactional` methods not managed by a proxy.
- An instance obtained through a mechanism that does not go through a Spring proxy.

### 9.1. Design Rule

Place transaction boundaries in the **Spring-managed application/service layer**, then pass domain entities through that transaction. Entities should not try to open their own transactions.

### 9.2. Do Not Manually Create Proxies to Bypass Architecture

Spring has `ProxyFactory` and AOP extensions, but they should only be used when actually building infrastructure. For application code, extracting service beans or using `TransactionTemplate` is usually clearer.

## 10. @PostConstruct and Initialization Lifecycle

A common pitfall:

~~~java
@Service
public class SeedService {

    @PostConstruct
    public void initialize() {
        seedData(); // self-invocation and lifecycle timing.
    }

    @Transactional
    public void seedData() {
        // Persist seed records.
    }
}
~~~

Two factors are involved:

1. `initialize()` internally calls `seedData()`, bypassing the proxy.
2. `@PostConstruct` executes during bean initialization; the transaction proxy may not yet be ready for self-calls through the bean in the usual way.

### 10.1. Fix: ApplicationRunner Calling Another Service Bean

~~~java
@Component
public class SeedRunner implements ApplicationRunner {

    private final SeedWriter writer;

    public SeedRunner(SeedWriter writer) {
        this.writer = writer;
    }

    @Override
    public void run(ApplicationArguments args) {
        writer.seedData();
    }
}
~~~

~~~java
@Service
public class SeedWriter {

    private final ProductRepository repository;

    public SeedWriter(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void seedData() {
        // Write seed data.
    }
}
~~~

The call `writer.seedData()` through the injected bean can pass through the proxy after the context is initialized.

### 10.2. Note on Startup Migrations

Seed/migration data requires idempotency and should not blindly run on every app restart. For schema migrations, use tools like Flyway/Liquibase; for business seed data, maintain unique keys and version/migration states. Transactional proxies only solve boundaries, not safe repeatability of startup jobs.

## 11. @Async, CompletableFuture, and Thread Boundaries

Spring transaction context is normally bound to the executing thread. If a method opens a transaction and launches a task on another thread:

~~~java
@Transactional
public void createOrder(OrderRequest request) {
    orderRepository.save(Order.create(request));

    CompletableFuture.runAsync(() -> {
        sendConfirmation(request);
    });
}
~~~

Do not assume an async task automatically **inherits the caller thread's transaction**. It may run before the outer transaction commits, or on a thread lacking the required `EntityManager`/transaction context.

### 11.1. Do Not Pass Managed Entities Casually Across Threads

Hibernate `Session`/JPA `EntityManager` should not be shared across multiple concurrent threads as a common context. If an async task needs to read an entity, pass the ID or an immutable DTO and open a separate transaction/persistence context in the worker.

### 11.2. @Async Is Also AOP Proxy-Based in Common Configurations

~~~java
@Service
public class NotificationService {

    @Async
    public void sendAsync(Long orderId) {
        // ...
    }
}
~~~

If another method in the same bean calls `this.sendAsync()`, the async advice may also be bypassed and the method runs synchronously. This belongs to the same family of Spring AOP proxy issues.

### 11.3. Separate Transaction for the Async Worker

One approach:

~~~java
@Service
public class NotificationWorker {

    @Transactional(readOnly = true)
    public NotificationData loadData(Long orderId) {
        // Return immutable DTO.
        return ...;
    }
}
~~~

An async component calls `NotificationWorker` via a Spring-managed bean, opening a transaction on the worker thread. If notifications must fire **only after the order commits**, consider `@TransactionalEventListener(phase = AFTER_COMMIT)` or a transactional outbox, depending on reliability requirements.

### 11.4. TransactionalEventListener and Self-Invocation Are Different Issues

`@TransactionalEventListener` has a lifecycle tied to transaction events, not an automatic workaround for catching internal `@Transactional` calls. Understand event publication conditions inside transactions and semantics if published outside transactions; add an outbox when durable delivery/retries are required.

## 12. Spring Data JPA Can Mask Boundary Bugs

A particularly dangerous situation occurs when a service's `@Transactional` is bypassed, yet repository methods still open transactions on their own.

Example:

~~~java
@Service
public class CheckoutService {

    private final OrderRepository repository;

    public CheckoutService(OrderRepository repository) {
        this.repository = repository;
    }

    public void checkout(OrderRequest request) {
        saveInternal(request); // self-invocation.
    }

    @Transactional
    public void saveInternal(OrderRequest request) {
        repository.save(Order.create(request));
        repository.save(OrderLog.create(request));
    }
}
~~~

Many Spring Data JPA repository methods carry default transaction metadata, typically on the `SimpleJpaRepository` implementation. If the service transaction does not activate, each `save()` can create or join **its own transaction**, allowing the first statement to commit and then the second to fail and roll back—leaving the first committed.

### 12.1. Why Might Tests Still See Data Saved?

Because repository `save()` has its own transaction, the operation still persists. That does not prove **both saves ran in the same atomic transaction**.

### 12.2. Test Atomicity, Not Just Row Counts

A good test:

1. Calls the public service API along the real path from a controller or another bean.
2. Lets the first operation write successfully.
3. Intentionally triggers an exception on the second operation.
4. Verifies whether both changes rolled back as required.
5. Confirms transaction boundaries using diagnostics if needed.

If you only test "saving one Order succeeds," self-invocation can slip by with green tests.

### 12.3. Repository Methods Are Separate Proxies

A service method bypassing transaction advice **does not mean subsequent repository calls have no advice**. Repositories are separate Spring proxy beans; repository methods can apply their own transactions.

This is why you must model the **transaction of the entire use case**, rather than guessing from a single annotation.

## 13. Propagation Configurations Under Self-Invocation

Each propagation mode carries different risks when advice does not run:

| Propagation on inner method | Intent when called via proxy | When called via `this` |
| --- | --- | --- |
| `REQUIRED` | Join/create transaction | Does not create a transaction; only uses existing one |
| `REQUIRES_NEW` | Suspend outer, open new transaction | Does not suspend; body may run inside outer |
| `MANDATORY` | Error if no transaction exists | Check does not run; may silently lack transaction |
| `SUPPORTS` | Join if present, run non-transactionally if none | No separate metadata applied; uses current context |
| `NOT_SUPPORTED` | Suspend outer transaction, run non-transactionally | Does not suspend; body may run inside outer |
| `NEVER` | Error if transaction exists | Check does not run; body may run inside outer transaction |
| `NESTED` | Create savepoint if supported | Does not create nested/savepoint |
| `REQUIRED(readOnly=true)` | Join/create transaction with matching hint | Inner hint not applied separately |
| `REQUIRED(timeout=...)` | Apply timeout when creating transaction | Inner timeout not set separately |

**Note:** When a `REQUIRED` method joins an existing transaction, some inner attributes do not necessarily alter the already-created physical transaction (e.g., outer isolation/read-only). With self-invocation, however, the inner interceptor does not run at all, so propagation checks/validations are also bypassed. Distinguish these two phenomena.

## 14. @Transactional(readOnly = true) Is Not Absolute Database Write Protection

A code path:

~~~java
@Service
@Transactional(readOnly = true)
public class CatalogService {

    public ProductView show(Long id) {
        adjustCounter(id); // self-invocation.
        return loadView(id);
    }

    @Transactional
    public void adjustCounter(Long id) {
        // Update statistics.
    }
}
~~~

If `show()` is invoked through the proxy, the outer method's read-only transaction can be created. Internally called `adjustCounter()` does not apply its `@Transactional` override.

In Spring + Hibernate, `readOnly=true` is normally a hint used by the transaction manager/ORM to optimize flushing/dirty checking under eligible conditions. It **does not guarantee** every database will reject an SQL `UPDATE`, nor that every query type behaves identically.

Therefore:

- Do not use `readOnly` as a write-permission authorization mechanism.
- Do not expect an inner annotation to "turn off readOnly" if invoked via self-invocation.
- If a write transaction is needed, design a separate public write boundary invoked through a proxy.

## 15. Rollback Rules and Checked Exceptions

By default in traditional proxy-based Spring transaction management, `@Transactional` rolls back when a method throws:

- `RuntimeException`.
- `Error`.

**Checked exceptions** normally do not trigger rollback by default unless configured otherwise.

~~~java
@Transactional(rollbackFor = IOException.class)
public void importFile(InputStream input) throws IOException {
    // ...
}
~~~

### 15.1. Under Self-Invocation, Inner rollbackFor Is Ignored

~~~java
@Transactional
public void run() throws IOException {
    parseAndWrite();
}

@Transactional(rollbackFor = IOException.class)
public void parseAndWrite() throws IOException {
    // ...
}
~~~

If `parseAndWrite()` is invoked internally from `run()`, the `rollbackFor = IOException.class` rule on the inner method is not applied. If the checked `IOException` exits `run()` and the outer transaction only has default rollback rules, the outer transaction may **commit** (or still roll back for another reason), contrary to expectations.

Fix this by putting the rollback rule on **the actual intercepted public boundary**, or extracting the method to a separate bean.

### 15.2. Catching Exceptions Without Rethrowing Changes the Outcome

~~~java
@Transactional
public void process() {
    try {
        repository.save(entity);
        externalOperation();
    } catch (RuntimeException ex) {
        log.warn("Ignored", ex);
    }
}
~~~

If the exception is swallowed, the outer method's interceptor sees a normal return and may try to commit. However, if a resource/inner transactional method already marked the transaction rollback-only, committing may throw `UnexpectedRollbackException`.

Do not try to control rollback purely by catching or swallowing exceptions. Establish a clear transaction policy, handle errors at the right layer, and set appropriate rollback rules.

### 15.3. Not Just Self-Invocation

Even a proxied call can commit when a checked exception escapes if `rollbackFor` or another matching rollback configuration is absent. When debugging, distinguish "the interceptor did not run" from "the interceptor ran, but the rollback policy did not match expectations."

## 16. Multiple Transaction Managers and Wrong Manager

An application may have multiple transaction managers:

- A JPA transaction manager for one `EntityManagerFactory`.
- A JDBC transaction manager for another `DataSource`.
- A transaction manager for a message broker or auxiliary system.

Example:

~~~java
@Transactional(transactionManager = "ordersTransactionManager")
public void writeOrder() {
    // ...
}
~~~

If a bean is called through a proxy yet the chosen manager does not manage the resource used by the code, you might see an active transaction while the data does not participate in the expected boundary.

### 16.1. Active Transaction Does Not Mean the Right Database

`TransactionSynchronizationManager.isActualTransactionActive()` indicates there is transaction synchronization/an actual transaction per Spring's thread-bound information. It does not prove it is the **right transaction manager for the EntityManagerFactory in use**.

In multi-datasource systems, verify:

- The transaction manager's qualifier/bean name.
- The corresponding `EntityManagerFactory`/`DataSource`.
- Routing datasources and connection binding.
- The actual execution path.

### 16.2. One Transaction Manager Does Not Make Multiple Databases Atomic by Default

A `JpaTransactionManager` managing one database does not automatically create a distributed ACID transaction across two different databases. If a use case needs to write to multiple DBs/brokers, design an outbox/saga or appropriate transaction coordination.

## 17. Fix 1 — Extract the Transactional Method to a Separate Bean

This is generally the recommended approach because it **makes transaction boundaries explicit in the architecture**.

Wrong:

~~~java
@Service
public class ReportService {

    public void generate() {
        saveBatch();
    }

    @Transactional
    public void saveBatch() {
        // ...
    }
}
~~~

Better:

~~~java
@Service
public class ReportBatchWriter {

    @Transactional
    public void saveBatch() {
        // ...
    }
}
~~~

~~~java
@Service
public class ReportService {

    private final ReportBatchWriter writer;

    public ReportService(ReportBatchWriter writer) {
        this.writer = writer;
    }

    public void generate() {
        writer.saveBatch();
    }
}
~~~

Benefits:

- `writer.saveBatch()` passes through the injected proxy.
- Transaction scope sits at a clear service boundary.
- Unit/integration tests can directly invoke the bean proxy.
- Reduced coupling to Spring AOP internals.
- Easier to change propagation and verify the transaction manager.

### 17.1. Do Not Split Just to "Dodge this" and Harm Domain Design

A new bean should carry a coherent responsibility, such as `ImportChunkWriter`, `AuditWriter`, or `BillingTransactionService`. Do not create dozens of tiny beans with no semantic boundary just because every method has an annotation. Consider putting the transaction on a public orchestration method if the business operation is naturally one unified transaction.

## 18. Fix 2 — Put @Transactional on the Outer Method

If the true goal is a single transaction for the entire use case, move the annotation to the entry point:

~~~java
@Service
public class RegistrationService {

    @Transactional
    public void register(RegisterCommand command) {
        validate(command);
        createUser(command);
        createProfile(command);
    }

    private void validate(RegisterCommand command) {
        // ...
    }

    private void createUser(RegisterCommand command) {
        // Persist entity.
    }

    private void createProfile(RegisterCommand command) {
        // Persist entity.
    }
}
~~~

The private helpers participate in `register()`'s transaction. There is no need to put `@Transactional` on helpers, because the transaction boundary is the **register operation**.

Advantages:

- Clean and clear.
- Guarantees atomicity for the whole use case.
- Avoids `REQUIRES_NEW` connection overhead.
- Easy to reason about rollback rules.

Do not apply this when a helper genuinely needs an independent transaction or a different propagation from the outer method.

### 18.1. Long Transactions Can Backfire

Do not wrap entire HTTP calls, 30-minute file processing, or chains of slow external APIs in a transaction just to "be safe." Long transactions hold resources and locks, increasing contention. Separate non-DB steps and keep transaction boundaries short enough for business invariants.

## 19. Fix 3 — TransactionTemplate

If you need transaction control **inside the same class** without relying on proxy self-calls, use a programmatic transaction boundary:

~~~java
@Service
public class InventoryImportService {

    private final TransactionTemplate template;
    private final InventoryRepository repository;

    public InventoryImportService(
            PlatformTransactionManager txManager,
            InventoryRepository repository) {
        this.template = new TransactionTemplate(txManager);
        this.repository = repository;

        this.template.setPropagationBehavior(
            TransactionDefinition.PROPAGATION_REQUIRES_NEW
        );
    }

    public void importOne(ImportRecord record) {
        template.executeWithoutResult(status -> {
            InventoryItem item = toEntity(record);
            repository.save(item);
        });
    }

    private InventoryItem toEntity(ImportRecord record) {
        // Validate and map input.
        return ...;
    }
}
~~~

Required imports include:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;
~~~

Here, the transaction starts when code invokes `template.executeWithoutResult()`, regardless of whether the method went through a Spring proxy.

### 19.1. TransactionTemplate Is Not for Every Use Case

It exposes transaction APIs directly in service code, increasing Spring coupling, yet is useful when:

- Conditional transaction boundaries are needed.
- Per-chunk transactions are needed inside a loop.
- Orchestration and persistence must be clearly separated.
- Extracting a separate bean is awkward or unreasonable.

You still must handle the right transaction manager for the resource, exceptions, rollback, idempotency, and `REQUIRES_NEW` limits.

### 19.2. TransactionTemplate with Per-Chunk Processing

~~~java
for (List<ImportRecord> chunk : chunks) {
    transactionTemplate.executeWithoutResult(status -> {
        for (ImportRecord record : chunk) {
            entityManager.persist(toEntity(record));
        }
        entityManager.flush();
        entityManager.clear();
    });
}
~~~

To ensure each `executeWithoutResult` gets its own transaction, check the template's propagation and avoid wrapping the entire loop in an unintended outer transaction. If `PROPAGATION_REQUIRED` is used inside an outer transaction, the calls will join that same outer transaction.

### 19.3. TransactionTemplate Callback Return Is Not "Commit Complete"

In `TransactionTemplate.execute(...)`, the callback runs **inside the transaction**; commit happens after the callback returns and before `execute(...)` returns normally in a standard local transaction. Do not record a `COMMITTED` state inside the callback based solely on flush; if synchronous ledger tracking is needed, write within the same transaction or record after `execute(...)` returns.

## 20. Fix 4 — Calling Through Own Proxy (Use with Caution)

Techniques exist such as injecting a proxy of the bean itself or using `AopContext.currentProxy()`.

Self-injection example:

~~~java
@Service
public class FileService {

    private final FileService selfProxy;

    public FileService(@Lazy FileService selfProxy) {
        this.selfProxy = selfProxy;
    }

    public void importFiles(List<FileInput> files) {
        for (FileInput file : files) {
            selfProxy.importOne(file);
        }
    }

    @Transactional
    public void importOne(FileInput file) {
        // ...
    }
}
~~~

This technique only works when bean injection actually receives a **suitable Spring proxy**; it can introduce circular dependency/lifecycle complexity and depends on proxy type. Some Spring Boot versions restrict circular references by default.

**Do not treat self-injection as the first choice.** Extracting a bean or using `TransactionTemplate` is usually clearer and less surprising.

### 20.1. AopContext.currentProxy()

Commonly seen example:

~~~java
((FileService) AopContext.currentProxy()).importOne(file);
~~~

To work, `exposeProxy` must be enabled and the current call must already be inside an eligible AOP invocation context; it depends on Spring AOP internals, casting/proxy type, and configuration. Heavy use makes business code harder to test and tightly coupled to the framework.

Prefer refactoring service structure over relying on `AopContext` for ordinary transactions.

### 20.2. Calling via applicationContext.getBean()

Fetching the bean from `ApplicationContext` and calling the method can go through the proxy, yet turns business classes into service locators and hides dependencies. Avoid using this as a default fix for self-invocation.

## 21. Fix 5 — AspectJ Weaving Mode (Special Case)

Spring transaction management can use AspectJ-based weaving instead of proxy interception when configured appropriately.

In AspectJ mode, advice can be woven directly into bytecode, so **self-invocation can be intercepted** when weaving is actually applied. This is an important difference from proxy mode.

Illustrative configuration:

~~~java
@Configuration
@EnableTransactionManagement(
    mode = AdviceMode.ASPECTJ
)
public class TransactionConfig {
}
~~~

Supporting dependencies such as `spring-aspects` and corresponding compile-time or load-time weaving setup are required. Merely switching the enum to `ASPECTJ` **does not guarantee** classes are woven.

### 21.1. Trade-Offs of AspectJ

Pros:

- Can intercept self-invocation via bytecode weaving.
- Certain join points beyond public proxy entry points can be advised depending on configuration/weaving capabilities.

Cons:

- More complex build/runtime setup.
- Requires verifying class loading/weaving actually happens.
- Harder tooling and debugging.
- Can have broad impact if pointcuts are loosely defined.
- The team must understand the AspectJ lifecycle and deployment environment.

Do not adopt AspectJ solely to fix one `this.method()` call when extracting a bean is simpler.

### 21.2. Do Not Confuse AspectJ with CGLIB

- **CGLIB/class-based Spring AOP proxy:** still a proxy; standard self-invocation still bypasses it.
- **AspectJ weaving:** modifies/instruments bytecode per aspect, capable of catching self-calls when properly set up.

## 22. Debugging: Checking Whether a Bean Is a Proxy

Spring provides a utility:

~~~java
import org.springframework.aop.support.AopUtils;

Object bean = applicationContext.getBean(OrderService.class);

System.out.println(AopUtils.isAopProxy(bean));
System.out.println(AopUtils.isJdkDynamicProxy(bean));
System.out.println(AopUtils.isCglibProxy(bean));
~~~

**Note:** With a JDK dynamic proxy, looking up the bean by its concrete implementation type may fail; look it up by interface type instead:

~~~java
OrderOperations bean =
    applicationContext.getBean(OrderOperations.class);

System.out.println(AopUtils.isAopProxy(bean));
~~~

### 22.1. isAopProxy(true) Does Not Prove Every Method Has Transaction Advice

A bean being a proxy does not mean **every method** receives transaction advice. Verify:

- Does the method actually carry valid transaction metadata?
- Was the method invoked through the proxy or via self-invocation?
- Does the proxy type expose/override that method?
- Did the transaction interceptor run?
- Which transaction manager was selected?
- Does propagation create a new transaction or join an existing one?

### 22.2. Use AopUtils for Diagnostics, Not Business Logic

Never write business rules like "if the bean is CGLIB start a transaction, if JDK do otherwise." Proxy type is an infrastructure detail; the service contract should be consistent and tested.

## 23. Checking Active Transaction Directly Inside a Method

You can use:

~~~java
import org.springframework.transaction.support.TransactionSynchronizationManager;

boolean active =
    TransactionSynchronizationManager.isActualTransactionActive();

boolean synchronizationActive =
    TransactionSynchronizationManager.isSynchronizationActive();

boolean readOnly =
    TransactionSynchronizationManager.isCurrentTransactionReadOnly();
~~~

Place development logging:

~~~java
public void printTransactionState(String marker) {
    log.info(
        "{}: active={}, readOnly={}, name={}",
        marker,
        TransactionSynchronizationManager.isActualTransactionActive(),
        TransactionSynchronizationManager.isCurrentTransactionReadOnly(),
        TransactionSynchronizationManager.getCurrentTransactionName()
    );
}
~~~

### 23.1. A Self-Contained Example Proving Self-Invocation

~~~java
@Service
public class TransactionProbe {

    public void outer() {
        inner();
    }

    @Transactional
    public void inner() {
        boolean active =
            TransactionSynchronizationManager
                .isActualTransactionActive();

        System.out.println("Transaction active = " + active);
    }
}
~~~

When `outer()` is called from another bean with no outer transaction and Spring uses proxy mode, the internal call to `inner()` typically prints `false`.

When `inner()` is called **directly through the proxy**, the method runs in a transaction created by the interceptor and prints `true`.

If `outer()` is called while another transaction is already active, `inner()` may print `true` **even though the inner annotation was bypassed**. Thus tests must isolate scope and verify the exact conditions.

### 23.2. TransactionSynchronizationManager Does Not Prove a New Transaction

`isActualTransactionActive() == true` only confirms a transaction is active in the Spring context; it does not prove `REQUIRES_NEW` created an independent transaction or that the transaction uses the right resource.

To test `REQUIRES_NEW`, write a test verifying **outcome/commit separation**, or use diagnostics aware of the specific transaction manager and transaction/connection identity.

### 23.3. TransactionName Is Not a Unique ID

`getCurrentTransactionName()` is useful for logging, yet the name is usually method-based and not a unique transaction ID. Do not use the name to prove two distinct transactions were created.

## 24. Logging Spring's Transaction Interceptor

In local/test environments, you can increase log verbosity:

~~~yaml
logging:
  level:
    org.springframework.transaction.interceptor: TRACE
    org.springframework.orm.jpa: DEBUG
    org.springframework.jdbc.datasource: DEBUG
    org.hibernate.SQL: DEBUG
~~~

Depending on Spring/Hibernate version and transaction manager, logs can reveal transaction creation, joining, commit, rollback, SQL, or resource handling.

Not all loggers print identical detail across every version. Combine logs with tests to determine:

1. Which methods are intercepted.
2. Where transactions begin.
3. Which methods join existing transactions.
4. When rollback/commit is requested.
5. When SQL appears relative to flush/commit.

### 24.1. Do Not Enable Bind TRACE Uncontrolled

Hibernate 6 supports:

~~~properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Bind logs can expose emails, card numbers, tokens, or user data. Enable only in secure environments or use masking/sampling.

### 24.2. SQL UPDATE Does Not Prove Commit

Hibernate can emit an `UPDATE` at flush while the transaction subsequently rolls back. If a test merely searches for `UPDATE` in logs and claims "the transaction worked," that conclusion lacks evidence.

### 24.3. A Passing SELECT Query Does Not Prove a Write Transaction Is Active

A `SELECT` query can execute outside a transaction depending on ORM/JDBC/driver capabilities. Therefore, testing "repository.findById throws no exception" is insufficient to prove `@Transactional` applied.

## 25. Integration Test to Detect Self-Invocation

Spring Boot example:

~~~java
@SpringBootTest
class TransactionProbeIT {

    @Autowired
    private TransactionProbe probe;

    @Test
    void externalCallShouldStartTransaction() {
        // Call via injected bean, not new().
        probe.inner();
    }
}
~~~

The snippet above illustrates the entry point. To assert behavior, either assert inside the method or return the transaction state to the test.

You can design a probe returning a boolean:

~~~java
@Service
public class TransactionProbe {

    public boolean direct() {
        return transactionalMethod();
    }

    @Transactional
    public boolean transactionalMethod() {
        return TransactionSynchronizationManager
            .isActualTransactionActive();
    }
}
~~~

Test:

~~~java
@SpringBootTest
class TransactionProbeIT {

    @Autowired
    TransactionProbe probe;

    @Test
    void directExternalCallIsTransactional() {
        assertThat(probe.transactionalMethod()).isTrue();
    }

    @Test
    void selfInvocationBypassesTransactionalProxy() {
        assertThat(probe.direct()).isFalse();
    }
}
~~~

**Test conditions:** Do not put `@Transactional` on the test class/method, do not run inside an outer transaction, `TransactionProbe` must be a Spring-managed proxy, with a matching transaction manager and standard proxy mode.

### 25.1. @Transactional on Tests Can Mask the Issue

Spring Test can create a transaction for the test method itself:

~~~java
@SpringBootTest
@Transactional
class TransactionProbeIT {
    // ...
}
~~~

Then `probe.direct()` sees an active transaction even though the inner annotation is bypassed, because **the test already opened a transaction beforehand**.

This is a common reason why tests "confirm transaction active" while production still fails.

### 25.2. Spring Data Repositories Can Mask Bugs

If a test only verifies `repository.save()` wrote successfully, repository methods may have opened their own transactions. You must test **atomicity of the entire service use case**, not just the effect of one repository call.

### 25.3. Testing REQUIRES_NEW by Outcome

A stronger business test:

1. Outer service starts a transaction and calls an inner writer.
2. Inner writer saves an audit row in `REQUIRES_NEW`.
3. Outer service throws a runtime exception to roll back.
4. Query the DB in a new transaction/`EntityManager`.
5. The audit row must exist if it truly committed independently; the order row must have rolled back.

If the inner writer is a self-call, the audit usually rolls back with the outer transaction and the test catches the wrong transaction boundary.

### 25.4. Check Commit-Time Exceptions, Not Just Inside the Body

When using `@Transactional`, commit is normally performed by the interceptor after the business method returns. If the method body catches exceptions internally to convert statuses, it cannot catch exceptions raised at the commit boundary. Tests must invoke **through the proxy**, assert outcomes/exceptions from the outer call, and inspect DB state.

## 26. Distinguishing Three Commonly Confused Error Categories

### 26.1. Transaction Advice Was Not Activated

Symptoms:

- `TransactionSynchronizationManager.isActualTransactionActive()` is `false` in a method expecting `REQUIRED` (when no outer transaction exists).
- Transaction interceptor logs do not show that method.
- The method was invoked via `this.method()`, a `new` object, or a private method.
- `REQUIRES_NEW` does not create a separate transaction during self-invocation.

Fix: fix the call path/proxy/lifecycle or move the boundary.

### 26.2. Interceptor Ran, Yet Did Not Create a New Transaction

Example:

~~~java
@Transactional(propagation = Propagation.SUPPORTS)
public void readOptional() {
    // ...
}
~~~

If no existing transaction is present, the interceptor may handle the method yet run without an actual transaction under `SUPPORTS` semantics. `isActualTransactionActive() == false` here **is not proof that the proxy was bypassed**.

Similarly, a `NOT_SUPPORTED` method handled properly by the proxy intentionally runs without a transaction.

### 26.3. Transaction Ran, Yet Rollback/Commit Differed from Expectations

Possible causes:

- Checked exceptions do not roll back by default.
- Exceptions were caught/suppressed.
- Inner transaction marked rollback-only → outer commit hits `UnexpectedRollbackException`.
- Bulk DML did not follow entity lifecycle.
- Wrong transaction manager.
- Timeout/isolation/readOnly did not match contract.
- Failure occurred at flush/commit after the method body.

Debug layer by layer rather than slapping `@Transactional` onto more methods.

## 27. Hibernate/JPA: Persistence Context Does Not Mean Transaction

In Spring + JPA, `EntityManager`/persistence context manages entity lifecycles (managed, detached, removed). Transactions govern commit/rollback and database synchronization.

An entity can be loaded into a persistence context without guaranteeing every operation runs inside an expected active transaction.

### 27.1. Lazy Loading Is Not Proof of a Transaction

An application with Open Session in View (OSIV) enabled can keep the `EntityManager` open throughout an HTTP request to support lazy access in the view layer. Then a lazy getter can execute SQL after the service transaction.

This **does not prove** the service method had an active transaction when business logic executed. OSIV also easily hides N+1 queries during serialization and loose boundaries.

### 27.2. Writing Entities Requires an Explicit Transaction

For write use cases, place `@Transactional` on a public Spring-managed service boundary or use `TransactionTemplate`; test rollback/atomicity by outcome.

### 27.3. Flush Timing Delays Errors

~~~java
@Transactional
public void updateOrder(Long id) {
    Order order = repository.findById(id).orElseThrow();
    order.changeStatus(OrderStatus.COMPLETED);
    // Not guaranteed to issue SQL right at the setter.
}
~~~

Hibernate may flush at commit. If an optimistic conflict/constraint fails, the exception surfaces after the method body, when the interceptor performs completion.

Do not conclude that no exception at the setter means commit will succeed.

## 28. Propagation.REQUIRES_NEW and Resource Exhaustion

One reason not to put `REQUIRES_NEW` casually on every inner method: the outer transaction keeps holding its resource while the inner transaction needs its own resource.

~~~text
Thread 1: T1 holds connection A → needs new T2 connection
Thread 2: T1 holds connection B → needs new T2 connection
Pool size = 2 → no connections left for T2
~~~

Depending on the transaction manager/connection pool, this can lead to starvation or deadlock-like waits.

With many concurrent requests, the pool needs enough headroom for nested transactions, or the design should avoid opening unnecessary nested independent transactions.

### 28.1. REQUIRES_NEW Is Not a Savepoint

`REQUIRES_NEW` has an independent physical transaction. `NESTED` typically uses a savepoint within the same transaction/resource when supported by the manager, not two independent commits.

`JpaTransactionManager` and JPA semantics do not guarantee every `NESTED` use case works like a JDBC savepoint; verify support and your specific transaction manager. Do not swap `REQUIRES_NEW` for `NESTED` expecting the same commit independence.

## 29. @Transactional and Transaction-Bound Resources in Multi-Threaded Jobs

For an import of 100,000 records, a coordinator typically splits into chunks:

~~~java
for (List<ImportRecord> chunk : chunks) {
    writeChunk(chunk); // if in the same class: may bypass REQUIRES_NEW!
}
~~~

If `writeChunk` is annotated with `@Transactional(REQUIRES_NEW)` yet invoked internally, it may:

- Create no transaction at all if the coordinator is non-transactional.
- Run inside one long outer transaction if the coordinator is already transactional.
- Lack per-chunk checkpoints.
- Roll back the entire job instead of one chunk if the last chunk fails.
- Have repository methods open individual transactions per `save`, breaking chunk atomicity.

The solution is typically an `ImportChunkWriter` bean with a public transactional `writeChunk`, or `TransactionTemplate` per chunk. Worker threads must not share an `EntityManager` and should have their own connections/transactions.

### 29.1. Batch Size Does Not Define Transactions

`hibernate.jdbc.batch_size = 50` only groups JDBC statements; it does not start a new transaction every 50 records. To get a transaction every 500 records, design a real boundary; an annotation hit by self-invocation can break the whole job model.

### 29.2. Unknown Commits and Idempotency

Even when `REQUIRES_NEW` applies properly, a commit may succeed while the caller times out. Chunk retries must have business keys/idempotency/ledgers to avoid duplicates. Proxy transactions do not guarantee exactly-once processing.

## 30. A Reference Architecture for Spring + Hibernate

For an ordering system, a maintainable organization:

~~~text
REST Controller
    |
    v
CheckoutApplicationService (@Transactional)
    |-- OrderRepository
    |-- InventoryRepository
    |-- PaymentPolicy (domain logic)
    |-- OutboxRepository (same transaction)
    |
    +-- AuditAttemptWriter (@Transactional(REQUIRES_NEW), separate bean)
~~~

Division of responsibilities:

- **Controller:** request parsing, authentication, response mapping; does not carry complex transaction boundaries.
- **Application service:** primary business transaction, coordinates repositories and domain model.
- **Domain service/entity:** enforces business rules, does not arbitrarily open its own transactions.
- **Repository:** persistence operations; does not replace the atomic service boundary.
- **Outbox:** durable events in the same transaction as primary data when after-commit messaging is required.
- **Independent writer:** uses `REQUIRES_NEW` only when semantics genuinely require an independent transaction.
- **Async worker:** uses its own transaction on its own thread with idempotent processing.

This is a reference structure, not a mandate that every project must have each separate class. What matters is that **proxy call paths and transaction ownership remain clear**.

## 31. Anti-Patterns to Avoid

| Anti-pattern | Why It Is Dangerous | Alternative |
| --- | --- | --- |
| `this.transactionalMethod()` | Bypasses proxy advice | Public outer boundary, separate bean, or `TransactionTemplate` |
| `@Transactional` on private method | Standard proxies do not intercept | Place on public service method |
| `@Transactional` on object created with `new` | No Spring proxy | Use Spring-managed beans |
| Switching to CGLIB to fix self-calls | CGLIB is still a proxy | Fix the call path |
| `@Transactional` inside `@PostConstruct` | Lifecycle/proxy not ready, often self-call | `ApplicationRunner` + another bean |
| Inner `REQUIRES_NEW` called via `this` | No independent transaction | Call via another proxied bean |
| Swallowing exceptions in transactional method | Can commit wrongly or hit rollback-only | Clear rollback/error policy |
| Only checking `isActualTransactionActive()` in `@Transactional` test | Test transaction masks bugs | Test without outer transaction |
| Only verifying `repository.save()` succeeds | Repository opens its own transaction | Test atomicity of multiple writes |
| Injecting concrete type when proxy is JDK interface | Type mismatch | Inject interface |
| Transactions on unconfigured Kotlin final classes with class proxy | Cannot subclass/intercept | `kotlin-spring`/all-open or interface strategy |
| Treating `readOnly` as write protection | Hint is not authorization | Enforce permissions and DB constraints |
| Using `AopContext.currentProxy()` throughout domain code | Couples to AOP internals, hard to test | Separate bean/`TransactionTemplate` |
| Putting `@Transactional` on every helper | Blurry boundaries and prone to self-calls | One clear public orchestration boundary |
| Transactions enclosing long-running external calls | Holds locks/resources too long | Split steps, outbox/saga |
| Calling `@Async` internally expecting another thread | Async proxy may be bypassed | Call async bean through proxy |

## 32. Step-by-Step Diagnostic Procedure

When `@Transactional` appears "not working," walk through in order:

1. **Is the bean managed by Spring?** Does it have `@Service`/`@Component` and is it injected rather than created with `new`?
2. **Is transaction infrastructure enabled?** Is there a matching transaction manager for JPA/`DataSource`?
3. **Is the method called through the proxy?** Or via `this.method()`, private helper, constructor, `@PostConstruct`?
4. **What is the proxy type?** JDK interface or class-based? Is the method visible/non-final?
5. **Is `@Transactional` actually recognized on the method?** Which class/interface/method holds the annotation?
6. **What is the propagation?** `REQUIRED`, `REQUIRES_NEW`, `SUPPORTS`, `NOT_SUPPORTED`...?
7. **Is there an outer transaction?** Especially in tests or upstream callers.
8. **Is the active transaction on the right resource?** Does the system have multiple managers?
9. **What are the rollback rules?** Checked exceptions, catch/swallow, rollback-only?
10. **When do flush/commit happen?** SQL being emitted is not proof of commit.
11. **Do repositories have their own transactions?** They may mask a missing service boundary.
12. **Does the test follow the real caller path?** Invoke the bean through the proxy and assert DB outcomes.
13. **Is there an async/thread hop?** Thread-bound transactions do not propagate automatically.
14. **Is OSIV enabled?** An open `EntityManager` does not prove an active transaction.
15. **If `REQUIRES_NEW`:** does the audit/inner change truly commit independently when the outer one rolls back?

Only after diagnosing should you pick the refactor: public outer transaction, separate bean, `TransactionTemplate`, or appropriate AspectJ weaving.

## 33. Practice Exercises

### Exercise 1 — Basic Self-Invocation

A service has an unannotated `outer()` calling `this.inner()` marked `@Transactional(REQUIRED)`. No outer transaction exists. When calling `outer()` through the proxy, does `inner()` open a transaction on its own? Explain.

### Exercise 2 — Outer Transaction Masking Bugs

A service has `outer()` marked `@Transactional` calling `inner()` marked `@Transactional(REQUIRED)` via `this`. When `inner()` calls `isActualTransactionActive()`, it returns `true`. Does that prove the inner annotation ran?

### Exercise 3 — REQUIRES_NEW Not Working

Transactional `checkout()` calls `this.writeAudit()` with `REQUIRES_NEW`, then throws an exception. The audit row rolls back too. Rewrite it using two beans and explain.

### Exercise 4 — NOT_SUPPORTED

An outer transaction calls an inner method marked `NOT_SUPPORTED` via `this`. Does the inner method run outside the transaction? If not, how to fix?

### Exercise 5 — JDK vs CGLIB

A bean implements interface `PaymentOperations` and Spring uses a JDK dynamic proxy. Why might injecting the concrete class fail? Does switching to class-based proxies fix self-invocation?

### Exercise 6 — Private Methods

A private method marked `@Transactional` is called by a public method. Why does proxy mode not intercept private methods? Name two solutions.

### Exercise 7 — Kotlin Final

Why can Kotlin Spring services run into proxy issues due to final classes/methods? Which plugin is commonly used? When do JDK interface proxies alter the analysis?

### Exercise 8 — @PostConstruct

A bean calls a transactional method from `@PostConstruct`. Why should you not rely on that call to open a transaction? Design it using `ApplicationRunner` and a separate bean.

### Exercise 9 — Checked Exceptions

An outer `@Transactional` method calls an inner `@Transactional(rollbackFor = IOException.class)` method via `this`. The inner method throws `IOException`. Why might the outer transaction commit? How do you change the rollback rule?

### Exercise 10 — Catching Exceptions

A transactional service catches `RuntimeException` and returns normally. What might the transaction manager do? When does `UnexpectedRollbackException` occur?

### Exercise 11 — Repositories Masking Bugs

Service self-invocation leaves the use case without an enclosing transaction, yet two `repository.save()` calls still persist. Why? Write an integration test rolling back both operations to detect this.

### Exercise 12 — TransactionTemplate

Write `TransactionTemplate.executeWithoutResult()` with `REQUIRES_NEW` propagation to process each chunk; why does this not depend on self-invocation?

### Exercise 13 — isActualTransactionActive()

A test class annotated with `@Transactional` checks an internally called inner method and sees `true`. Why can this test be a false positive? Fix the test.

### Exercise 14 — Multiple Managers

A service uses JPA transaction manager A, while a repository writes to `DataSource` B. Why is `isActualTransactionActive() == true` insufficient to confirm B's operation belongs to transaction A?

### Exercise 15 — OSIV

A lazy getter works in a controller after a service method returns. Does that prove service `@Transactional` was activated? Explain.

### Exercise 16 — Thread Hop

A transactional method calls `CompletableFuture.runAsync()`, and the task accesses a managed entity. What risks relate to `EntityManager` and transaction context? Propose passing IDs/DTOs and opening a dedicated transaction.

### Exercise 17 — AspectJ

How does AspectJ weaving differ from proxy-based Spring AOP regarding self-invocation? Why is merely changing `mode=ASPECTJ` insufficient to guarantee it works?

### Exercise 18 — Business Rollback Sequence

Order transaction T1 calls `AuditWriter` T2 (`REQUIRES_NEW`); T2 commits, T1 rolls back. Which rows remain afterward? How could the outcome change if `AuditWriter` throws an uncaught exception?

### Exercise 19 — Debug Logs

Enable transaction interceptor `TRACE` and Hibernate SQL `DEBUG`; an `UPDATE` appears in the log, yet the transaction rolls back. Why does SQL in the log not prove data committed?

### Exercise 20 — Choosing the Right Design

A batch job needs a transaction every 500 items. Discuss whether to use `@Transactional(REQUIRES_NEW)` on a writer bean or `TransactionTemplate`, and explain why putting the annotation on a same-class method called via `this` is insufficient.

### Answer Hints

- **Exercise 1:** No; self-invocation bypasses proxy transaction advice.
- **Exercise 2:** No; it may be due to an already-open outer transaction.
- **Exercise 3:** Extract `AuditWriter` into a bean and call via proxy; T2 can commit independently.
- **Exercise 4:** No; `NOT_SUPPORTED` does not suspend on self-call; call via proxy/`TransactionTemplate`.
- **Exercise 5:** A JDK proxy implements the interface, not necessarily subclassing the concrete class; CGLIB does not fix self-calls.
- **Exercise 6:** Private methods cannot be overridden/intercepted via proxy; put boundary on public method or extract a bean.
- **Exercise 7:** Kotlin classes are final by default; `kotlin-spring`/all-open supports class-based proxies; JDK proxies via interfaces have different mechanics.
- **Exercise 8:** Lifecycle/initialization timing and self-calls make advice unreliable; use a runner calling a writer proxy.
- **Exercise 9:** The inner rollback rule is bypassed; outer needs `rollbackFor` or a redesigned method boundary.
- **Exercise 10:** If the exception is swallowed, the interceptor may try to commit; rollback-only can lead to `UnexpectedRollbackException`.
- **Exercise 11:** Repositories carry their own transactional metadata; test atomicity of the service operation.
- **Exercise 12:** `TransactionTemplate` programmatically opens boundaries inside the callback.
- **Exercise 13:** An existing test transaction masks the bug; test without outer `@Transactional` and call the bean via proxy.
- **Exercise 14:** An active transaction does not prove the right resource/manager.
- **Exercise 15:** No; an open OSIV/persistence context differs from an active transaction.
- **Exercise 16:** Transactions are normally thread-bound; `EntityManager` cannot be shared across threads; the worker needs its own context.
- **Exercise 17:** Weaving can intercept self-calls when actually woven; requires matching dependencies/configuration.
- **Exercise 18:** Committed T2 can remain while T1 rolls back; an uncaught exception can trigger T1 rollback.
- **Exercise 19:** Flush emits SQL, yet commit may still roll back.
- **Exercise 20:** Either a writer bean or `TransactionTemplate` can work; weigh structure, resource pool, and idempotency.

---

## Summary

**Spring `@Transactional` in proxy mode only applies when an eligible method invocation passes through the Spring AOP proxy.** Internal calls via `this.method()` normally bypass the called method's advice. However, distinguish:

- **Without an outer transaction:** an inner `REQUIRED` method may run with no transaction.
- **With an outer transaction:** the inner method runs inside the outer transaction, yet separate attributes such as `REQUIRES_NEW`, `NOT_SUPPORTED`, `rollbackFor`, `timeout`, or `readOnly` **are not applied** when bypassing the proxy.
- **Unproxiable methods or unmanaged objects:** private/final class-based limitations, `new`, initialization lifecycle, and proxy strategies can also prevent advice from running.

The best solution is usually **placing the transaction on a public entry point actually invoked through the proxy**, or **extracting the transactional operation into another Spring bean**. `TransactionTemplate` fits when you want programmatic boundary control; AspectJ weaving is a specialized choice requiring proper setup. Do not rely on SQL appearing in logs, `repository.save()` succeeding, or an active transaction inside a test already wrapped in an outer transaction to conclude transactions work properly. Verify **atomicity, rollback, propagation, and database outcomes** via integration tests along actual call paths.
