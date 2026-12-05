# Proxy mechanics, self-invocation, and when @Transactional does not apply

A method annotated with `@Transactional` can still run without creating a transaction as intended. The cause usually lies not in the database, but in the call path: an object not managed by Spring, a call that does not go through the proxy, or a method outside the interception capabilities of the proxy type in use.

In Spring Data JPA, this situation is even easier to misread because repositories can have transactions of their own. Data still gets saved, leading the author to think the service transaction is working, while multiple steps in the use case do not actually sit inside the same rollback boundary.

This lesson uses Spring Framework 6.2, Spring Data JPA 3.5, and imperative JPA transactions as its baseline. The examples focus on standard proxy mode and do not assume AspectJ weaving or reactive transactions.

## 1. @Transactional is metadata that requires infrastructure processing

The annotation does not rewrite method bytecode to open a transaction on every Java call. In proxy mode, Spring uses AOP infrastructure and a transaction interceptor to apply metadata on intercepted calls.

General flow:

```text
Caller
   |
   v
Spring proxy của service
   |
   v
Transaction interceptor
   |
   +--> xác định transaction manager và thuộc tính
   +--> mở transaction hoặc tham gia scope hiện có
   |
   v
Method trên target object
   |
   v
Interceptor xử lý kết quả / exception
   |
   v
Commit hoặc rollback theo transaction và quy tắc áp dụng
```

The infrastructure must be enabled, beans and the transaction manager must be configured properly, and the call must travel along an advised path. Spring Boot with the appropriate starter and conditions can auto-configure this part; simply seeing a dependency or annotation is not enough to conclude the entire call path is valid.

Spring Framework describes the annotation as metadata, with proxy mode only handling calls entering through the corresponding proxy. [Spring Framework 6.2: Using Transactional](https://docs.spring.io/spring/reference/6.2/data-access/transaction/declarative/annotations.html).

## 2. Injected objects and target objects have different roles

Suppose a controller or another service receives `OrderService` via constructor injection:

```java
@Service
public class OrderService {

    @Transactional
    public void placeOrder() {
        // Thao tác JPA của use case.
    }
}
```

The injected reference can be a proxy managing transactions, not just a plain `OrderService` instance. When the caller invokes `placeOrder()` through that reference, the interceptor gets a chance to run.

However, if code manually instantiates:

```java
OrderService service = new OrderService();
service.placeOrder();
```

then this object does not automatically have a Spring-created transaction proxy. The `new` snippet only illustrates the difference; in a real service with dependencies, the constructor would also require the corresponding arguments.

Do not try to solve this by adding more annotations onto an object still created outside the container. You must bring the object and call path into the appropriate infrastructure or deliberately use programmatic transactions.

A plain Java method still executes normally without advice. Therefore, the program may not fail immediately and may only exhibit an incorrect transaction boundary when an error occurs mid-way.

## 3. Self-invocation bypasses advice on the inner method

Example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderWorkflow {

    public void submit() {
        persistOrder();
    }

    @Transactional
    public void persistOrder() {
        // Các thao tác cần nằm trong transaction.
    }
}
```

If the caller has no transaction and calls `submit()` on the proxy:

```text
Caller -> proxy.submit -> target.submit
                              |
                              v
                         target.persistOrder
                         lời gọi nội bộ qua this
```

The call to `persistOrder()` inside the target does not go back through the proxy. The transaction advice attached to that method has no opportunity to create a scope according to the annotation.

Whether written explicitly as `this.persistOrder()` or simply `persistOrder()`, both are internal calls following the same rule. Changing the method to public also does not make an internal call go through the proxy.

Spring AOP explicitly notes that self-invocation via the `this` reference, whether explicit or implicit, bypasses advice. [Spring Framework: Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/6.2/core/aop/proxying.html).

## 4. Bypassing the annotation does not mean there is definitely no transaction

Consider another case:

```java
@Transactional
public void submit() {
    persistOrder();
}

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void persistOrder() {
    // ...
}
```

If `submit()` is called through the proxy, an outer transaction has already been created or joined according to the configuration. The internal call still executes within that call stack, so the inner work may be running inside the outer transaction.

What gets bypassed is **the advice and attributes of the inner method**, not an action that automatically turns off an already existing transaction.

In the example, you must not assume an independent `REQUIRES_NEW` exists just because the inner method carries that annotation. It may still be using the outer transaction because it does not pass through the interceptor again.

| Call pattern | Is there an outer scope? | Key takeaway |
|---|---|---|
| Caller -> proxy of transactional method | Depends on caller | Advice processes metadata of the invoked method. |
| Non-transactional method -> internal annotated method | No other scope | The internal annotation does not create a transaction in proxy mode. |
| Transactional method -> internal method with different annotation | Outer transaction exists | Work may run inside the outer transaction; inner attributes are not automatically applied. |
| Bean A -> proxy of Bean B with transactional method | Depends on propagation | Metadata of Bean B has the chance to be applied. |

When diagnosing, ask "which transaction attributes are applied and at which boundary?", rather than merely checking a boolean indicating whether a transaction is active.

## 5. Repository-owned transactions can mask a service bug

Suppose a use case creates an order and then performs a step that can fail. Abbreviated code:

```java
@Service
public class OrderWorkflow {

    private final PurchaseOrderRepository repository;

    public OrderWorkflow(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    public void submit(String number) {
        saveThenFail(number);
    }

    @Transactional
    public void saveThenFail(String number) {
        repository.save(new PurchaseOrder(number));
        throw new IllegalStateException("Later step failed");
    }
}
```

`PurchaseOrder` and the repository are application domain types; the example only demonstrates the call path. Assume the caller has no outer transaction and the repository uses an appropriate default transaction configuration.

The flow can be:

```text
submit không có service transaction
       |
       v
self-call saveThenFail: annotation bị bỏ qua
       |
       v
repository.save đi qua repository proxy
       |
       v
repository mở và hoàn tất transaction riêng
       |
       v
service ném exception sau khi repository đã trả về
```

The order row may already have been committed before the failure in the later step. A runtime exception at this point cannot turn back time to roll back an already completed transaction.

Spring Data JPA provides transaction configuration for inherited CRUD methods from the base implementation; the outer service transaction, when present and properly joined, is what groups the steps into a unit of work. [Spring Data JPA: Transactionality](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/transactions.html).

This is why "save succeeded" does not prove `@Transactional` on the service took effect. You must test a rollback scenario or verify participation in the proper transaction scope.

## 6. Usually the best fix: place the boundary at the business entry point

If the entire submit operation must be atomic within the same transaction, place the annotation on the public method that callers actually invoke through the proxy:

```java
@Service
public class OrderWorkflow {

    private final PurchaseOrderRepository repository;

    public OrderWorkflow(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void submit(String number) {
        persistOrder(number);
        performNextStep();
    }

    private void persistOrder(String number) {
        repository.save(new PurchaseOrder(number));
    }

    private void performNextStep() {
        // Công việc thuộc cùng ranh giới nghiệp vụ.
    }
}
```

Private helpers do not need their own annotation if the goal is to execute within the established outer transaction. They do not "lose the transaction" just because they are private; they execute on the call stack inside the entry point's scope.

Transaction scope must still remain reasonable. Do not stretch a database transaction across slow network calls or interactive user steps just to put an entire workflow in a single method. For side effects outside the database, a JPA transaction does not automatically provide distributed rollback.

If an operation truly needs a different boundary, express that boundary explicitly rather than scattering annotations on every helper.

## 7. Extract to another bean when separate advice is needed

Example of an intentionally designed independent recording component:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IndependentRecordService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(String requestCode) {
        // Ghi bản ghi có vòng đời transaction độc lập theo yêu cầu nghiệp vụ.
    }
}
```

The caller injects this bean and invokes it through its proxy:

```java
@Service
public class RequestWorkflow {

    private final IndependentRecordService recordService;

    public RequestWorkflow(IndependentRecordService recordService) {
        this.recordService = recordService;
    }

    @Transactional
    public void execute(String requestCode) {
        recordService.recordAttempt(requestCode);
        // Các bước thuộc transaction ngoài.
    }
}
```

This is not a rule that every logging operation needs REQUIRES_NEW. Splitting transactions allows parts to commit/roll back independently; it changes the workflow's atomicity and can require additional connections/resources.

Spring Framework distinguishes REQUIRED, which joins an existing transaction, from REQUIRES_NEW, which uses an independent physical transaction. You can only rely on that distinction when the call actually passes through the corresponding advice. [Spring Framework: Transaction Propagation](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/declarative/tx-propagation.html).

Do not use REQUIRES_NEW as a default patch for every rollback issue. First determine whether that piece of work needs to be business-independent.

## 8. TransactionTemplate for explicit programmatic boundaries

When you need to express a transaction block in code, you can use `TransactionTemplate` instead of relying on self-invocation:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class ProgrammaticOrderService {

    private final TransactionTemplate transactions;
    private final PurchaseOrderRepository repository;

    public ProgrammaticOrderService(
            PlatformTransactionManager transactionManager,
            PurchaseOrderRepository repository) {
        this.transactions = new TransactionTemplate(transactionManager);
        this.repository = repository;
    }

    public void submit(String number) {
        transactions.executeWithoutResult(status -> {
            repository.save(new PurchaseOrder(number));
            // Những bước cần tham gia cùng scope này.
        });
    }
}
```

The template makes the transaction boundary explicit at the callback, without needing a local call to go out and come back through the proxy for a helper annotation to take effect.

The template still uses the configured propagation, rollback rules, and transaction manager. It does not create an independent transaction by default if the caller already has one and propagation requires joining. If there are multiple managers, you must select the right resource according to the application architecture.

Do not mix both annotations and templates just to "make sure there is a transaction" without knowing which scope they join or create. A simple boundary with clear ownership is usually easier to test.

## 9. Visibility and final depend on proxy type and version

Spring AOP can use interface-based proxies or class-inheriting proxies. Application configuration and Spring Boot can influence the choice; do not infer the proxy type solely from whether a class has an interface.

| Case | Key point |
|---|---|
| Public method on a service bean | Clear choice, easy to use at business boundaries. |
| Method of a JDK interface proxy | Must be public and declared on the proxied interface. |
| Protected/package-visible with class proxy | Spring 6 supports some cases by default; requires proper visibility and metadata configuration. |
| Private method | Cannot be overridden by a class proxy to apply advice in the standard way. |
| Final method with class proxy | Cannot be overridden to intercept that method. |
| Final class with class proxy | Cannot create a subclass proxy under that mechanism. |
| Final implementation via interface proxy | Must examine the interface call path; do not mechanically apply subclass restrictions to every proxy. |

Spring Framework 6.2 describes support for protected/package-visible methods since Spring 6 for class-based proxies, whereas interface proxies require public methods on the interface. [Spring Framework: Method Visibility](https://docs.spring.io/spring/reference/6.2/data-access/transaction/declarative/annotations.html).

Therefore, the statement "@Transactional only works on public methods across all versions and configurations" is overly broad. Nevertheless, designing transactions at public service boundaries is usually still clearer and more stable than relying on visibility subtleties.

Even when a method is supported by the proxy, internal calls remain a separate issue. Changing visibility does not fix self-invocation.

## 10. Other call paths that make transactions behave unexpectedly

### Objects not managed by Spring

Code using `new`, a library instantiating objects itself, or a callback holding an unproxied target can bypass the infrastructure. Verify the reference the caller actually uses, not just the annotation on the class.

### Bean initialization phase

Do not rely on a bean's own transaction proxy inside `@PostConstruct` or a local call before the object is fully proxied. When startup work needs a transaction, use an appropriate lifecycle component that invokes an already-ready transactional service via dependency injection.

### Thread switching

Imperative JPA transactions are normally bound to the current execution thread/context. Opening a transaction on the parent thread does not automatically propagate the same physical transaction to an executor task or callback on another thread.

A method called through a proxy on a worker thread can open its own transaction according to configuration, but that is not automatically an atomic continuation of the parent transaction. If using `@Async`, you must also examine the advice path and self-invocation of the async mechanism itself.

### Wrong transaction manager

A proxy may report an active transaction yet use a manager that does not manage the EntityManager/DataSource the JPA operation actually needs. With multiple persistence units, check qualifiers, repository configuration, and the real participating resources.

### Annotation infrastructure not enabled or altered

The annotation is present, yet transaction management configuration was not loaded, the bean belongs to a different context, or a customization altered metadata/advice—all can cause behavior to differ from expectations.

### Method or interface annotation with the wrong contract

Use the annotation recognized by the infrastructure with the desired attributes. Do not look only at the short name `Transactional`: annotations from different APIs have different scopes and attributes. Also compare how interface metadata is handled if switching from proxy mode to weaving.

## 11. Cases where the transaction did run, yet users think it did not

Not all data remaining after an error is a proxy bug.

### Exception caught and does not cross the rollback boundary as intended

```java
@Transactional
public void execute() {
    try {
        doWork();
    } catch (SomeBusinessException ex) {
        // Ghi nhận và trả về bình thường.
    }
}
```

If the interceptor only sees the method return normally and the transaction has not been marked rollback-only by another mechanism, you cannot assume it will automatically roll back simply because an exception was caught inside.

Conversely, if a participating scope or the provider already marked it rollback-only, catching the exception does not heal the transaction. When the outer scope tries to commit, you may receive `UnexpectedRollbackException` depending on the situation. [Spring Framework: REQUIRED and Rollback-only](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/declarative/tx-propagation.html).

### Rollback rules do not match the error type

Under standard default configuration, runtime exceptions and Errors trigger rollback, whereas checked exceptions do not automatically follow the same rule. A project may configure custom rollback rules or a different default policy, including the capabilities introduced in Spring 6.2.

Therefore, before concluding the annotation is not working, inspect the actual exception that escaped, rollbackFor/noRollbackFor, and the application's policy. Do not look solely at a log message.

### Side effects outside the database transaction

An HTTP call already made, an email already sent, or a message already received by another system is not automatically undone by a JPA rollback. You must design appropriate integration patterns such as job states, an outbox, or coordination mechanisms as required; that is not an inherent capability of the annotation.

### Confusing flush with commit

Seeing INSERT/UPDATE in logs does not prove a commit occurred. Not seeing SQL immediately after a setter also does not prove there is no transaction. SQL emission and persistence context synchronization have their own timing.

## 12. Observing proxies and transactions at the right places

In a diagnostic environment you can inspect:

```java
AopUtils.isAopProxy(service);
AopUtils.isJdkDynamicProxy(service);
AopUtils.isCglibProxy(service);
```

You need to import `org.springframework.aop.support.AopUtils`. These checks indicate what kind of reference is being inspected, without proving by themselves that every method has the right transaction advice.

Inside a method under investigation in the imperative model, you can read:

```java
TransactionSynchronizationManager.isActualTransactionActive();
TransactionSynchronizationManager.isCurrentTransactionReadOnly();
TransactionSynchronizationManager.getCurrentTransactionName();
```

You need to import `org.springframework.transaction.support.TransactionSynchronizationManager`. This is diagnostic data for the current execution context, not a mechanism to scatter across the domain model for business decisions.

Place observation checkpoints at meaningful locations:

```text
Caller trước khi gọi service
Service entry point
Method được gọi nội bộ hoặc bean được gọi tiếp
Trước/sau thao tác repository
Kết quả commit/rollback ở ranh giới ngoài
```

An active boolean in an inner method does not prove it has REQUIRES_NEW. It could merely be seeing the outer transaction. To verify independence, you must also observe commit/rollback outcomes and resources/scopes according to the contract.

Do not unwrap the target and call it while checking proxy behavior. That action alters the very call path you need to diagnose.

## 13. Example testing self-invocation with a simple probe

Illustrative bean:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Service
public class TransactionProbeService {

    public boolean throughLocalCall() {
        return transactionalCheck();
    }

    @Transactional
    public boolean transactionalCheck() {
        return TransactionSynchronizationManager.isActualTransactionActive();
    }
}
```

Integration test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
class TransactionProxyTest {

    @Autowired
    TransactionProbeService service;

    @Test
    void distinguishesProxyCallFromLocalCall() {
        assertThat(TransactionSynchronizationManager.isActualTransactionActive())
                .isFalse();

        assertThat(service.throughLocalCall()).isFalse();
        assertThat(service.transactionalCheck()).isTrue();

        assertThat(TransactionSynchronizationManager.isActualTransactionActive())
                .isFalse();
    }
}
```

The test assumes the application has an appropriate transaction manager configured, the probe bean is scanned, and there is no test-managed transaction wrapping the method. If `@Transactional` is added to the test, the local call can also see the test's transaction and the result will no longer illustrate the same conditions.

The probe only checks interception and active status. A business test also needs to trigger an error after a write operation, then read the database in an appropriate verification scope to confirm actual rollback.

## 14. Verifying rollback without test transactions hiding bugs

Slice tests like `@DataJpaTest` normally have a test-level transaction and rollback. That is useful for test data, yet can hide the fact that a service does not establish its own transaction boundary.

A procedure to verify service rollback should establish:

1. Whether the test caller has an outer transaction matching the scenario under test.
2. The service is injected and invoked through its proxy.
3. Fixtures are prepared in a separate transaction, with explicit cleanup if the test has no default rollback.
4. The first operation writes data, and a later operation throws an exception matching the rollback rule.
5. The exception crosses the service boundary as designed.
6. The database outcome is read from a separate verification context/transaction, avoiding looking at old managed objects.

If verifying a genuine REQUIRES_NEW, you also need evidence that the inner and outer outcomes can commit/roll back independently per the contract. Simply counting annotations or asserting active status is insufficient.

Do not use a preemptive timeout that moves execution onto another thread while assuming it remains inside the test transaction bound to the current thread. Thread boundaries are part of the test conditions.

## 15. Fixes that easily make the design worse

### Annotating every method

Does not fix self-invocation because the call path still does not cross the proxy. It also prevents readers from seeing where the real unit of work is.

### Forcing REQUIRES_NEW everywhere

Can split an atomic business operation into multiple independent commits and increase connection demand. Do not use it as a universal cure for rollback issues.

### Self-injecting or calling AopContext in every helper

There are ways to call back into the proxy via a self-reference or `AopContext`, yet they introduce dependencies on how beans/proxies are configured and can cause circular dependencies. Refactoring the boundary or using a template usually expresses intent more clearly.

If the architecture genuinely chooses these techniques, specific configuration, lifecycle handling, and testing are required; do not drop them in as a blind patch.

### Switching to AspectJ with just an annotation

AspectJ weaving applies advice at the bytecode level and does not share the same self-invocation limitation as proxy mode, yet it requires compile-time/load-time weaving infrastructure and proper configuration. It does not come for free simply by rewriting `@Transactional`. [Spring Framework: Proxying versus Weaving](https://docs.spring.io/spring-framework/reference/6.2/core/aop/proxying.html).

### Adding save/flush as a substitute for transactions

Save or flush does not group preceding/following steps into the same service transaction. If the issue is the boundary and call path, fix them at that boundary.

## 16. Evidence-based diagnostic checklist

| Question | If unclear, what to check? |
|---|---|
| Using proxy mode or weaving? | Actual transaction management configuration. |
| Is the bean managed by Spring? | Where the object is created, injection, and which context holds it. |
| Does the caller hold a proxy or target? | Reference type and call path. |
| Is the method supported by the proxy type? | Interface, visibility, final, and framework version. |
| Is there self-invocation? | Call graph, explicit/implicit this. |
| Does an outer transaction already exist? | Caller checkpoint and active state inside. |
| Does the manager manage the right resource? | Qualifier, EntityManagerFactory, and DataSource. |
| Is there a thread switch? | Executor, async, callbacks, and where the scope starts. |
| Which exception actually escapes the boundary? | Catch/translate, checked/unchecked, rollback rules. |
| Did part of the work commit independently? | Repository scope, REQUIRES_NEW, or side effects outside JPA. |
| Does the test create a transaction itself? | Test annotations and fixture lifecycle. |

Do not start by changing database isolation or increasing timeouts if you do not yet know whether the proxy ran. Those parameters solve different problems and can make diagnosis harder.

## 17. Self-check questions

**Does calling a public method with @Transactional via this always create a transaction?**

No in standard proxy mode. Public visibility does not make self-invocation go back through the proxy.

**Does self-invocation definitely mean the inner method has no transaction at all?**

No. It may be running inside an outer transaction; what is bypassed is the inner method's advice and attributes.

**Why does a successful save not prove the service transaction took effect?**

The repository can open and commit a transaction for its own method. The remaining steps of the service may not belong to the same rollback scope.

**Can you put the transaction at the entry point and use private helpers?**

Yes. Helpers still execute inside the established outer scope; they do not need separate advice unless a different boundary is required.

**Is merely asserting that a transaction is active enough to prove REQUIRES_NEW?**

No. Active status can come from the outer transaction. You must verify independence through outcomes and the appropriate scope.

**Does a caught exception always cause the transaction to commit?**

Not always. If the transaction is already rollback-only, catching the exception does not clear that state. You must check the source of the error and transaction rules.

**Why can a test with @Transactional mask a service proxy bug?**

Because the method under test can participate in the existing test transaction even if the service annotation is not applied as in production.

Proxy mechanics are only reliable when the call path and transaction boundaries are clearly defined. Identify the entry point, any existing transaction, the manager handling the resources, and exceptions crossing the scope before concluding that transactions do not work. When these factors are verified through real behavior, the annotation becomes an explainable contract rather than merely a marker to look at in source code.