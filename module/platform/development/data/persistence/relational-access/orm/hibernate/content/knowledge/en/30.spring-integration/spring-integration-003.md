# @Transactional and Boundary Placement at the Application Service in Spring and Hibernate ORM

When combining Spring with Hibernate/JPA, the `@Transactional` annotation often appears on services, repositories, or sometimes even controllers. However, what determines correctness is not "whether an annotation is present," but whether **the transaction boundary encompasses an entire business use case that must succeed or fail together**.

Suppose the system receives an order:

1. Validate the customer and shopping cart.
2. Create the order.
3. Deduct inventory.
4. Write a pending outbox event record.
5. Return the order ID.

If creating the order commits while deducting inventory fails, the database can fall into an inconsistent state. If each repository operation commits separately, annotations on repositories do not guarantee the entire workflow is atomic.

In common Spring architectures, the **application service** is the appropriate place to put a transaction boundary for each synchronous, short use case that primarily operates on the same transactional resource:

```text
Controller / API adapter
        |
        v
Application Service
  @Transactional
        |
        +-- Check data and permissions
        +-- Load aggregate / entity
        +-- Perform domain operation
        +-- Call required repositories
        +-- Write outbox/audit in the same DB transaction
        |
        v
  Commit or rollback
        |
        v
Controller returns response
```

This is a **design principle**, not a rule that every service method must carry `@Transactional`. The transaction boundary must fit business atomicity, resource characteristics, operation duration, and the Spring mechanisms in use.

This lesson explains the full mechanics of `@Transactional` with Hibernate ORM, why it belongs at the application service, propagation/isolation/rollback/readOnly/timeout attributes, Spring proxies and self-invocation, persistence context, dirty checking, lazy loading, Spring Data JPA, transaction errors, concurrency, external side effects, testing, and how to design safe multi-step workflows.

---

## 1. What Problem Do Database Transactions Solve?

A transaction groups multiple read/write statements into a bounded unit of work:

```sql
BEGIN;

INSERT INTO orders (...);
UPDATE inventory SET available = available - 1 WHERE ...;
INSERT INTO outbox_events (...);

COMMIT;
```

If an error occurs before commit, the system can roll back:

```sql
ROLLBACK;
```

The commonly referenced ACID properties:

| Property | Practical Meaning |
|---|---|
| Atomicity | Changes within the same transaction commit or roll back together |
| Consistency | Enforced constraints and rules keep data transitioning between valid states |
| Isolation | Concurrent transactions observe/affect one another according to the isolation level |
| Durability | After a successful commit, the database guarantees persistence per its mechanisms |

**Transactions do not automatically replace business validation.** For instance, the database cannot guess that "a customer can only place an order when the account is not locked" if the application or schema has not expressed that rule.

### 1.1. Three Boundaries to Distinguish

- **Transaction boundary**: where commit/rollback happens.
- **Persistence context boundary**: where Hibernate manages entity instances, loaded state, and dirty checking.
- **HTTP request boundary**: the span during which the server receives and returns an HTTP response.

These three boundaries can be related, but **do not coincide by default**.

For example, when Open Session in View (OSIV) is enabled, the `EntityManager` may remain open throughout the request while the business transaction only spans the service method. An open persistence context does not mean all subsequent statements remain in the same transaction.

## 2. What Is Spring @Transactional?

In Spring, the common annotation is:

```java
import org.springframework.transaction.annotation.Transactional;
```

It declares transaction metadata for Spring transaction infrastructure to apply around appropriate method invocations.

Example:

```java
@Service
public class CustomerApplicationService {

    private final CustomerRepository customers;

    public CustomerApplicationService(CustomerRepository customers) {
        this.customers = customers;
    }

    @Transactional
    public Long registerCustomer(RegisterCustomerCommand command) {
        Customer customer = new Customer(
            command.email(),
            command.displayName()
        );

        customers.save(customer);
        return customer.getId();
    }
}
```

In the common proxy-based Spring transaction management model:

1. Caller invokes the method through a **Spring-managed proxy**.
2. The transaction interceptor reads the `@Transactional` configuration.
3. Spring finds or creates a transaction according to the propagation policy.
4. The method executes within the appropriate transaction.
5. On normal completion, a new transaction created by the interceptor is committed.
6. If an exception matches the rollback rules, the transaction is rolled back or marked rollback-only.
7. `EntityManager`/Connection/resources are managed by the transaction manager.

**The annotation does not inject `BEGIN`/`COMMIT` into method bytecode on its own.** A transaction manager, proxy/advice, and an invocation passing through the appropriate interception mechanism are required.

### 2.1. @Transactional Is Not a Hibernate API

Spring manages the transaction boundary; Hibernate ORM performs mapping, entity lifecycle, dirty checking, and SQL.

In a typical Spring Boot + Spring Data JPA application:

```text
Spring @Transactional
        |
        v
TransactionInterceptor
        |
        v
JpaTransactionManager
        |
        v
EntityManager / Hibernate Session
        |
        v
JDBC Connection / Database Transaction
```

A matching `PlatformTransactionManager` (e.g., `JpaTransactionManager` for JPA) must be configured. If multiple transaction managers exist, the method must select the right one via configuration/qualifier.

### 2.2. Spring @Transactional vs Jakarta @Transactional

Applications may encounter:

```java
org.springframework.transaction.annotation.Transactional
```

and:

```java
jakarta.transaction.Transactional
```

The two annotations do not have identical support or attributes. For example, Spring's annotation includes `readOnly`, `timeout`, `isolation`, `rollbackFor`, and `propagation` per the Spring API. Do not mix imports and assume identical syntax/semantics.

This lesson uses **Spring `@Transactional`** to illustrate specific attributes.

## 3. What Is an Application Service and Why Does It Usually Hold the Transaction Boundary?

An **application service** orchestrates a use case: receiving validated commands/inputs, checking permissions and policies, invoking domain objects and repositories, persisting needed results, and returning a response/DTO. It differs from:

- **Controller**: adapts requests/responses for a transport such as HTTP.
- **Domain entity/domain service**: expresses business rules without needing to know about HTTP or Spring's transaction manager.
- **Repository**: abstracts persistence access without necessarily knowing the entire use case.
- **Infrastructure adapter**: sends emails, calls payment gateways, publishes messages.

Example:

```text
POST /orders
     |
     v
OrderController
     |
     v
PlaceOrderService.place(command)  @Transactional
     |
     +-- customerRepository.find(...)
     +-- inventoryRepository.find(...)
     +-- inventory.reserve(quantity)
     +-- orderRepository.save(order)
     +-- outboxRepository.save(event)
     |
     v
Return OrderReceipt
```

Placing `@Transactional` on `place` lets Spring create **one shared transaction** for repository calls participating with the same resource and matching propagation.

### 3.1. Why Not Put Transactions Only at Repositories?

Suppose:

```java
public Long placeOrder(PlaceOrderCommand command) {
    Order order = orders.save(newOrder(command));
    inventory.decrease(command.productId(), command.quantity());
    outbox.save(newOrderEvent(order));
    return order.getId();
}
```

Without an outer service transaction, each repository call may start its own transaction (or some calls may require the caller to supply one). If `orders.save` commits and then `inventory.decrease` fails, there is no standard database mechanism left to roll back the previously committed order.

With:

```java
@Transactional
public Long placeOrder(PlaceOrderCommand command) {
    Order order = orders.save(newOrder(command));
    inventory.decrease(command.productId(), command.quantity());
    outbox.save(newOrderEvent(order));
    return order.getId();
}
```

the JPA operations join the same transaction opened by the service (when using the same transaction manager/resource and not intentionally separated by propagation such as `REQUIRES_NEW`).

### 3.2. One Use Case, One Meaningful Boundary

A service method can be named to reflect the business action:

```java
placeOrder(...)
cancelOrder(...)
approveInvoice(...)
transferOwnership(...)
deactivateCustomer(...)
```

When reading the code, others recognize which steps must be atomic.

There is no need to wrap every small helper in a transaction:

```java
normalizeEmail(...)
validateQuantity(...)
calculateTotal(...)
```

Pure Java helpers with no database access can run before the transaction to shorten connection/lock hold times, provided the validation does not need to read transactional state.

## 4. Atomic Example: Placing an Order and Deducting Inventory

Minimal model:

```java
@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    private Long productId;

    @Column(nullable = false)
    private int available;

    @Version
    private long version;

    protected InventoryItem() {}

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        if (available < quantity) {
            throw new InsufficientInventoryException(productId);
        }
        available -= quantity;
    }
}
```

Order entity:

```java
@Entity
@Table(name = "orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false)
    private Long customerId;

    @Column(nullable = false)
    private String status;

    protected PurchaseOrder() {}

    public PurchaseOrder(Long customerId) {
        this.customerId = customerId;
        this.status = "PLACED";
    }

    public Long getId() {
        return id;
    }
}
```

Illustrative service:

```java
@Service
public class PlaceOrderService {

    private final EntityManager em;
    private final OutboxWriter outbox;

    public PlaceOrderService(
            EntityManager em,
            OutboxWriter outbox) {
        this.em = em;
        this.outbox = outbox;
    }

    @Transactional
    public Long place(PlaceOrderCommand command) {
        InventoryItem inventory = em.find(
            InventoryItem.class,
            command.productId()
        );

        if (inventory == null) {
            throw new ProductNotFoundException(
                command.productId()
            );
        }

        inventory.reserve(command.quantity());

        PurchaseOrder order = new PurchaseOrder(
            command.customerId()
        );

        em.persist(order);

        outbox.recordOrderPlaced(
            order.getId(),
            command.customerId()
        );

        return order.getId();
    }
}
```

Exceptions, commands, and `OutboxWriter` are application components you need to define. It is assumed `OutboxWriter` writes the outbox record using **the same EntityManager/database transaction**, rather than publishing directly over the network.

### 4.1. When Does Dirty Checking Happen?

`inventory` is loaded under the transaction, so it is managed in the persistence context. Calling `inventory.reserve(...)` modifies the `available` field; Hibernate can detect this and generate an SQL `UPDATE` on flush.

`order` is moved to managed state via `persist`, and an `INSERT` executes on flush per the generator/mapping.

The service does not need to call `inventoryRepository.save(inventory)` for Hibernate to recognize changes on a **managed entity**.

### 4.2. @Version Protects One Class of Conflict

Two transactions loading inventory with 1 unit remaining can both call `reserve(1)` in Java. With `@Version`, Hibernate typically checks the version when updating a managed entity; one transaction can hit an optimistic locking conflict instead of both succeeding in deducting stock.

This is one layer of concurrency protection, not a promise that all business invariants are solved. Under high contention, consider pessimistic locking or atomic conditional SQL updates.

### 4.3. Errors Can Surface at Commit

`place` can finish its Java code while the transaction interceptor encounters an `OptimisticLockException` or constraint violation during flush/commit after the method body has already returned the ID.

Therefore, "the method reached return" does not mean data committed successfully. The caller only observes a successful outcome after the proxy finishes the transaction without raising an exception.

## 5. Persistence Context Inside a Transaction

Spring JPA integration typically binds an appropriate `EntityManager` to the active transaction. Entities loaded inside it are **managed**:

```java
@Transactional
public void changeCustomerName(Long customerId, String name) {
    Customer customer = em.find(Customer.class, customerId);

    if (customer == null) {
        throw new CustomerNotFoundException(customerId);
    }

    customer.rename(name);
    // Calling em.merge(customer) is not required.
}
```

At flush, Hibernate checks changes and generates SQL. When the transaction ends, the transaction-scoped context is typically closed/released under Spring's management.

### 5.1. Identity Map

Within the same context:

```java
Customer a = em.find(Customer.class, 10L);
Customer b = em.find(Customer.class, 10L);

System.out.println(a == b); // Usually true.
```

This is the first-level cache/identity map. It helps Hibernate consistently manage an entity identity within a unit of work.

### 5.2. Do Not Keep a Managed Entity Beyond the Transaction Expecting Dirty Checking

```java
Customer customer = service.loadCustomer(id);

// If loadCustomer has already ended its transaction/context:
customer.rename("New name");

// No UPDATE occurs automatically just because the object used to be managed.
```

Once detached, setters no longer automatically produce SQL. The usually safe approach is to call a transactional application service method, load the managed aggregate within that method, and apply changes.

### 5.3. OSIV Makes Intuition Harder

If Open Session in View is enabled, the `EntityManager` may remain open until the request finishes; entities might not detach immediately when the service method returns. However, the transaction has ended, and lazy loads in controllers/serializers can issue SQL outside the business boundary.

**Do not rely on OSIV** to hide services returning entities without a prepared fetch plan or to perform business updates outside `@Transactional`.

## 6. Flush, Commit, and Rollback Are Three Different Operations

In a service:

```java
@Transactional
public void createCustomer(RegisterCommand command) {
    Customer customer = new Customer(command.email());
    em.persist(customer);

    em.flush();

    // SQL INSERT may have executed,
    // but the transaction has not committed yet.
}
```

`flush()` instructs Hibernate to synchronize pending changes to the database within the transaction; it does not make data committed to other transactions.

### 6.1. Reasons to Call Flush Explicitly

Flushing may be needed to:

- Detect constraint violations earlier in the workflow.
- Ensure prior SQL modifications have executed before a dependent step.
- Retrieve information required by generators/mappings after `INSERT`.
- Establish a synchronization point before bulk DML or chunk-wise `clear`.

Do not call flush after every setter just to "make sure it saves," as that increases round-trips and undermines batching efficiency.

### 6.2. Exceptions During Flush

If `em.flush()` throws a constraint violation, do not catch it and keep using the `EntityManager`/transaction as if nothing happened. The transaction may be rollback-only or the persistence context may no longer be usable.

Normally, roll back the unit of work and open a new transaction/context for a proper retry.

### 6.3. What If There Is No @Transactional?

Operations like `persist`, `remove`, and `executeUpdate` may require an active transaction under JPA semantics. Without a valid boundary, you may encounter `TransactionRequiredException` or unexpected behavior.

Do not assume Spring will always create a transaction automatically for arbitrary `EntityManager` calls outside a service.

## 7. Why Should Transaction Boundaries Not Extend to Controllers?

Discouraged default example:

```java
@RestController
public class OrderController {

    @Transactional
    @PostMapping("/orders")
    public OrderResponse place(@RequestBody OrderRequest request) {
        // Validate HTTP, query DB, call services,
        // map response, and more.
    }
}
```

A controller is an HTTP adapter. Putting transactions here can cause:

- Boundaries to depend on transport rather than the use case.
- Database transactions to remain open during HTTP mapping/serialization/logic.
- Business use cases invoked from schedulers/queues to lack equivalent boundaries.
- Controllers to be harder to unit-test and reuse.
- Unclear ownership of the rollback policy.

Clearer pattern:

```java
@RestController
public class OrderController {

    private final PlaceOrderService service;

    @PostMapping("/orders")
    public ResponseEntity<OrderResponse> place(
            @RequestBody OrderRequest request) {

        Long id = service.place(request.toCommand());

        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(new OrderResponse(id));
    }
}
```

Here, the service owns the atomic database unit; the controller handles the HTTP response.

### 7.1. Where Does Authorization Live?

Authentication may be performed by a Spring Security filter before the controller. The application service should still receive a verified principal/tenant context and check resource-level business permissions inside the use case.

Do not treat `@Transactional` as authorization. A transaction does not stop a query missing a tenant predicate from reading another organization's data.

## 8. Why Are Transactions Only at Repositories Insufficient?

Spring Data JPA typically provides transaction metadata for inherited methods like `save`, `delete`, and `findById` on `SimpleJpaRepository` (with read/write defaults). However, **atomicity across multiple repository operations must be decided by an outer boundary**.

Example:

```java
public void transferBalance(
        Long fromId,
        Long toId,
        BigDecimal amount) {

    Account from = accounts.findById(fromId).orElseThrow();
    from.debit(amount);
    accounts.save(from);

    Account to = accounts.findById(toId).orElseThrow();
    to.credit(amount);
    accounts.save(to);
}
```

Without an outer transaction, each repository operation may execute in its own transaction. After the repository `find` completes, the entity may be detached; changes in the service are not necessarily dirty-checked as you think.

Set the boundary:

```java
@Transactional
public void transferBalance(
        Long fromId,
        Long toId,
        BigDecimal amount) {

    Account from = accounts.findById(fromId).orElseThrow();
    Account to = accounts.findById(toId).orElseThrow();

    from.debit(amount);
    to.credit(amount);
}
```

Both accounts are loaded and modified within the same persistence context. When the transaction flushes, Hibernate synchronizes changes; versioning/locking or database constraints must guard concurrent transfers.

### 8.1. Not Every Custom Repository Method Is Transactional

In Spring Data JPA, query methods you declare yourself may not automatically inherit the same transaction configuration as inherited CRUD methods; verify annotations and service boundaries.

Do not write a non-transactional service merely because "the repository interface extends JpaRepository."

### 8.2. save Is Not Commit

`repository.save(entity)` within an outer transaction normally calls `persist` or `merge` based on newness detection, without forcing an immediate transaction commit. When `save` returns, SQL may remain pending until flush/commit.

`saveAndFlush` triggers a flush, yet still **is not equivalent to commit**.

### 8.3. Managed Entities Do Not Need to Be Saved Again Just to Be Persisted

If `Customer` is already managed and its fields change, dirty checking detects it inside an appropriate transaction.

However, if you receive a detached entity (e.g., mapped from a request), `save` may invoke `merge` and **return a managed copy**, without making the passed-in object managed. For partial updates, loading the managed entity and applying commands is usually safer than merging an object full of null fields.

## 9. Spring Proxy: @Transactional Takes Effect Only When Intercepted

In commonly used proxy-based Spring transaction management, Spring wraps the bean in a proxy.

```text
OtherBean
    |
    v
TransactionalProxy
    |
    +-- Begin / join transaction
    |
    v
TargetService.method()
    |
    +-- Repository / Hibernate
    |
    v
Proxy commit / rollback
```

When a caller invokes through the proxy, transaction advice has a chance to apply.

### 9.1. Self-Invocation: this.method() Bypasses the Proxy

Buggy example:

```java
@Service
public class ImportService {

    public void importAll(List<Row> rows) {
        for (Row row : rows) {
            saveOne(row); // Internal call on the same instance.
        }
    }

    @Transactional
    public void saveOne(Row row) {
        // DB writes...
    }
}
```

Calling `saveOne(row)` happens directly on the target object without passing through the transaction proxy. Therefore, the annotation on `saveOne` may **not be applied**.

### 9.2. Fix: Place the Boundary at the Public Entry Point

If the whole import needs one transaction:

```java
@Service
public class ImportService {

    @Transactional
    public void importAll(List<Row> rows) {
        for (Row row : rows) {
            saveOneInternal(row);
        }
    }

    private void saveOneInternal(Row row) {
        // DB writes participate in importAll's transaction.
    }
}
```

If each chunk needs a separate transaction, extract it into a separate Spring bean or use programmatic `TransactionTemplate`.

### 9.3. Do Not Self-Inject by Default

Some code injects its own proxy to call methods. This introduces coupling, circular dependency risks, and confusion. Usually it is cleaner to extract a separate service or restructure the use case.

### 9.4. Visibility and Final Methods

With proxy mode:

- Public methods are the clearest and most portable choice.
- Interception behavior for `protected`/package-private methods depends on Spring version and proxy type.
- Private methods are not overridden/intercepted like public methods.
- Final classes/final methods have limitations with class-based proxies (CGLIB).
- Methods on objects created outside Spring-managed beans do not get transaction advice.

In Kotlin, classes and methods are `final` by default, requiring an appropriate compiler plugin (`kotlin-spring`/all-open) or proxy architecture.

Do not conclude "simply putting the annotation on any method will work."

### 9.5. AspectJ Weaving Differs from Proxy Mode

Spring can use AspectJ mode to handle interception differently from proxy-based mode and can overcome some self-invocation limitations. However, it is a deployment choice requiring weaving setup and testing; do not assume a Spring Boot app uses it by default.

## 10. Transaction Propagation: Which Transaction Does a Call Join?

Spring `@Transactional` provides the `propagation` attribute:

```java
@Transactional(propagation = Propagation.REQUIRED)
public void doWork() {
    ...
}
```

`REQUIRED` is the default on Spring's annotation: join an existing transaction if present, otherwise create a new one.

### 10.1. Common Propagations

| Propagation | General Meaning | Typical Use Case |
|---|---|---|
| `REQUIRED` | Join existing transaction, or create new | Most application service operations |
| `REQUIRES_NEW` | Suspend outer transaction, create independent transaction | Certain truly independent audit/retry units |
| `MANDATORY` | Run only if caller already has a transaction | Components that must join a use-case transaction |
| `SUPPORTS` | Join if present, run non-transactionally if none | Read helpers with matching policy |
| `NOT_SUPPORTED` | Suspend existing transaction, run outside transaction | Reads/operations that should not hold a DB transaction |
| `NEVER` | Throw error if inside a transaction | Components forbidden from running inside a transaction |
| `NESTED` | Nested savepoint within physical transaction when manager supports | Specific JDBC savepoint workflows |

Propagation **does not make a business workflow correct automatically**. In particular, `REQUIRES_NEW` can break atomicity if used for steps that ought to roll back together.

## 11. REQUIRED: Default for Application Services

Example:

```java
@Service
public class ApproveInvoiceService {

    private final InvoiceRepository invoices;
    private final LedgerService ledger;

    @Transactional
    public void approve(Long invoiceId) {
        Invoice invoice = invoices
            .findById(invoiceId)
            .orElseThrow();

        invoice.approve();

        ledger.recordApproval(invoice);
    }
}
```

Assuming `LedgerService.recordApproval` uses default `@Transactional` (`REQUIRED`) and the same transaction manager: it **joins the existing transaction**. Database writes for both invoice and ledger can roll back together.

### 11.1. Logical Transaction Scope Without "Independent Nested Transactions"

A `REQUIRED` method inside another `REQUIRED` method does not normally create a second physical transaction. Two annotations may represent two *logical transaction scopes* sharing one physical transaction.

When the inner scope marks rollback-only, the outer scope cannot independently decide to commit physically.

### 11.2. A repository.save() Inside a Service Transaction

`save` does not create a separate commit when participating in an outer `REQUIRED` transaction. Thus, having transaction metadata on both the service and the repository does not cause "multiple commits."

## 12. REQUIRES_NEW: Independent Commit/Rollback

Example:

```java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void recordAuditAttempt(AuditAttempt attempt) {
    em.persist(attempt);
}
```

If the caller already has a transaction:

```text
Outer transaction A
    |
    +-- suspended
    |
    +-- Inner transaction B (REQUIRES_NEW)
    |      INSERT audit_attempt
    |      COMMIT B
    |
    +-- resume A
    |
    +-- ROLLBACK A
```

Committed B may **not roll back** when A rolls back. This is right if the audit attempt must be saved regardless of the business transaction, but a bug if the audit may only exist when the business change commits.

### 12.1. REQUIRES_NEW Is Not a "Fix" for a Failed Transaction

If the outer transaction fails and becomes rollback-only, opening an inner `REQUIRES_NEW` to run more SQL does not rescue the outer's atomicity. Independence between business units must be intentional.

### 12.2. Connection Pool

`REQUIRES_NEW` may need an additional connection while the outer transaction still holds resources. Under high load, heavy nesting of `REQUIRES_NEW` can cause connection exhaustion/deadlocks or long waits.

Do not put this annotation on every repository method.

### 12.3. Self-Invocation Remains an Issue

`@Transactional(propagation = Propagation.REQUIRES_NEW)` on a method called via `this.method()` in the same class normally **does not create a new transaction** in proxy mode. Route the call through a proxied bean or use `TransactionTemplate`.

## 13. NESTED Is Not the Same as REQUIRES_NEW

`Propagation.NESTED` is based on using database savepoints within **the same physical transaction**:

```text
BEGIN outer transaction
   |
   +-- SAVEPOINT s1
   |     operation B
   |     rollback to s1 if needed
   |
   +-- operation C
   |
COMMIT outer
```

If the outer transaction ultimately rolls back, all changes (including released savepoint work) still roll back.

### 13.1. Do Not Assume JPA Always Supports NESTED

Savepoint behavior depends on `PlatformTransactionManager` and the JDBC driver. `DataSourceTransactionManager` supports nested transactions via JDBC savepoints under suitable conditions; `JpaTransactionManager` does not automatically guarantee corresponding nested entity-manager state.

Even when a JDBC savepoint rolls back SQL, a Hibernate persistence context managing entities may **not automatically rewind Java object state** back to the pre-savepoint snapshot.

With JPA entity lifecycles, exercise caution and write thorough integration tests, or design independent chunk boundaries if partial rollback is required.

## 14. Rollback Rules: By Default Only Certain Exceptions Trigger Rollback

Spring `@Transactional` traditional defaults:

- Roll back when an unchecked `RuntimeException` or `Error` escapes.
- Do not automatically roll back for a regular **checked exception**, unless another rollback rule is configured.

Example:

```java
@Transactional
public void importDocument(ImportCommand command)
        throws IOException {

    em.persist(new Document(command.title()));

    if (command.fileIsUnreadable()) {
        throw new IOException("Failed to read source file");
    }
}
```

Since `IOException` is a checked exception and no extra rollback rule is present, Spring may **commit database changes even though the method throws IOException**.

### 14.1. rollbackFor

```java
@Transactional(rollbackFor = IOException.class)
public void importDocument(ImportCommand command)
        throws IOException {
    ...
}
```

When `IOException` exits the intercepted method, the transaction can be rolled back per the rule.

In newer Spring versions/configurations, mechanisms may exist to set a different default rollback policy (e.g., rollback for all exceptions). Thus, in a real codebase, check the **effective transaction configuration**, rather than only memorizing one version's default.

### 14.2. noRollbackFor

```java
@Transactional(
    noRollbackFor = BusinessWarningException.class
)
public void runProcess() {
    ...
}
```

This can be used if the exception represents an acceptable state to commit. However, verify the data remains valid—do not simply use `noRollbackFor` to hide errors.

### 14.3. More Specific Rules Can Win

Spring uses a rule-matching algorithm based on exception type/specificity. When combining `rollbackFor` and `noRollbackFor`, test actual exception paths to ensure desired behavior.

## 15. Catching Exceptions Inside a Transaction Can Cause Unintended Commits

Example:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    em.persist(new PurchaseOrder(command.customerId()));

    try {
        auditWriter.recordAudit();
    } catch (RuntimeException ex) {
        log.warn("Audit failed", ex);
    }

    // Method returns normally.
}
```

If the exception is caught and the transaction has not been marked rollback-only by a resource/inner scope, the interceptor may commit the order even though the audit failed.

If the audit **is a mandatory part of the same business invariant**, do not swallow the exception. Let the transaction roll back or explicitly mark rollback-only when policy requires it.

### 15.1. Catching After a DB Failure Is Not Safe

A constraint violation during flush can render the transaction rollback-only and the `EntityManager` unfit to continue, even if Java code catches the exception. Do not treat "caught it" as proof that commit can succeed.

### 15.2. Intentionally Marking Rollback-Only

Spring offers APIs like `TransactionAspectSupport.currentTransactionStatus().setRollbackOnly()` within an active scope. However, calling this API couples code to infrastructure; usually domain/application layers should use meaningful exceptions and let the boundary decide rollback.

Use programmatic rollback-only only when special outcome control is needed and commit behavior is understood.

## 16. UnexpectedRollbackException: Why Outer Catch Cannot Save the Transaction

A scenario:

```java
@Service
public class OuterService {

    private final InnerService inner;

    @Transactional
    public void run() {
        saveA();

        try {
            inner.doRequiredWork();
        } catch (RuntimeException ex) {
            log.warn("Continuing", ex);
        }

        saveC();
    }
}
```

`InnerService.doRequiredWork` is a proxied method with `@Transactional(REQUIRED)` that throws a `RuntimeException`.

When the exception passes through the inner transaction interceptor, it can mark the **shared physical transaction rollback-only**. Outer catches the exception and continues, but when the outer proxy tries to commit, Spring may throw:

```text
org.springframework.transaction.UnexpectedRollbackException
```

### 16.1. This Is a Safety Mechanism

Spring does not want the caller to think "the outer method succeeded" when the transaction was actually marked for rollback. The error reports that **it cannot commit because it is rollback-only**.

### 16.2. Proper Handling

- If the inner failure breaks the whole use case: let the exception propagate and roll back once.
- If the inner work is truly optional and must be independent: consider a separate transaction with `REQUIRES_NEW`, understanding consistency/cost.
- If partial rollback in the same DB transaction is needed: look at savepoint/`NESTED` capability with the appropriate transaction manager.
- If only saving a warning that does not affect business state: separate into non-transactional logging/telemetry or handle per clear policy.

Do not try to catch `UnexpectedRollbackException` and return success for an operation that rolled back.

## 17. Isolation Level: Which Data Does Each Transaction See?

Example:

```java
@Transactional(isolation = Isolation.READ_COMMITTED)
public void updateInventory(...) {
    ...
}
```

Spring provides `Isolation.DEFAULT`, `READ_UNCOMMITTED`, `READ_COMMITTED`, `REPEATABLE_READ`, and `SERIALIZABLE`.

General meaning:

| Isolation | Characteristics |
|---|---|
| DEFAULT | Uses the underlying database's default |
| READ_UNCOMMITTED | May allow dirty reads depending on DB |
| READ_COMMITTED | Prevents dirty reads; repeated reads may see different values |
| REPEATABLE_READ | Stronger read repeatability; details and anomalies depend on DB |
| SERIALIZABLE | Highest serializability-equivalent semantics, may introduce aborts/retries |

Databases implement these via different MVCC/locking strategies; for instance, the same `REPEATABLE_READ` name does not guarantee identical anomaly prevention across PostgreSQL and MySQL.

### 17.1. Isolation Differs from Optimistic Locking

`@Version` helps detect certain concurrent update conflicts on entities. Isolation levels govern visibility and various concurrent transaction interactions. The two mechanisms complement each other.

### 17.2. Isolation Attribute Usually Applies Only When Creating a New Transaction

If a `REQUIRED` method joins an existing transaction, it normally inherits the existing physical transaction and isolation; declaring a different isolation on the inner method does not change the isolation of an already open connection.

Transaction managers can be configured to validate mismatches, so actual behavior must be understood. Do not expect `@Transactional(isolation = SERIALIZABLE)` on a helper method to create a new isolation level inside an outer transaction.

### 17.3. SERIALIZABLE Does Not Eliminate Retries

Higher isolation levels can cause transactions to abort due to serialization conflicts/deadlocks. The application must handle retrying the entire unit of work when appropriate, rather than keeping a failed context and re-running a few statements.

## 18. @Version and Optimistic Locking in Application Services

Example:

```java
@Entity
public class Account {

    @Id
    private Long id;

    @Version
    private long version;

    private BigDecimal balance;

    public void debit(BigDecimal amount) {
        if (balance.compareTo(amount) < 0) {
            throw new InsufficientFundsException();
        }
        balance = balance.subtract(amount);
    }
}
```

Two transactions load `Account` at version 3. If both update, Hibernate normally includes a version condition:

```sql
UPDATE accounts
SET balance = ?, version = 4
WHERE id = ? AND version = 3;
```

One transaction succeeds; the other may receive an optimistic locking exception at flush/commit.

### 18.1. Why Does a Service Transaction Still Need a Concurrency Policy?

`@Transactional` does not automatically ensure "two concurrent users cannot over-deduct inventory" if isolation/concurrency is unsuitable and no version/lock/atomic SQL is used.

Options:

- Optimistic locking `@Version`.
- `LockModeType.PESSIMISTIC_WRITE`.
- Atomic conditional `UPDATE` such as `where available >= :qty`.
- Unique/check/FK constraints.
- Appropriate transaction isolation.

Choose based on domain and contention levels.

### 18.2. Retry at a Boundary Outside the Transaction

When `OptimisticLockException` occurs, do not mutate the managed object inside the failed transaction and flush again. Roll back the current transaction and retry in a **new unit of work** with freshly loaded state.

If using Spring Retry, pay attention to AOP interceptor ordering between retry and transaction so each attempt gets a new transaction; a retry loop inside the same `@Transactional` is generally wrong.

## 19. Pessimistic Locking and Lock Hold Duration

Example:

```java
@Transactional
public void reserve(Long productId, int quantity) {
    InventoryItem stock = em.find(
        InventoryItem.class,
        productId,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (stock == null) {
        throw new ProductNotFoundException(productId);
    }

    stock.reserve(quantity);
}
```

The database may hold the row lock from lock acquisition until transaction end. If the service proceeds to call a remote API while the transaction remains open, locks are held longer, increasing contention/timeouts.

Thus, **placing transactions in the right spot** is not only about atomicity, but also about **keeping transactions short enough**.

### 19.1. Pragmatic Rule

Inside a transaction:

- Read required state.
- Check invariants against appropriate DB state.
- Apply synchronous changes.
- Write events/outbox if needed.
- Finish quickly.

Outside a transaction:

- Parsing large files.
- Slow HTTP API calls without coordination mechanisms.
- Waiting for user input.
- Sleep/retry backoff.
- Rendering large PDFs/images.
- Sending emails or publishing remote messages not protected by the database transaction.

Not every type of external work is strictly forbidden inside a transaction, but there must be a clear justification and understanding of lock/resource costs.

## 20. readOnly = true: Optimization Hint, Not Permission Enforcement

Example:

```java
@Transactional(readOnly = true)
public CustomerProfile getProfile(Long customerId) {
    Customer customer = em.find(
        Customer.class,
        customerId
    );

    return mapper.toProfile(customer);
}
```

`readOnly=true` expresses read-only intent. With Spring + Hibernate, the integration may adjust flush mode and read-only state to reduce dirty-checking/flush overhead. Exact behavior depends on Spring/Hibernate versions and configuration.

### 20.1. readOnly Does Not Mean "Cannot Write"

In many setups, `@Transactional(readOnly = true)` is a hint, not a security rule strictly enforced by the DB. Some databases/transaction managers may apply read-only connections or block DML, but do not assume that always happens.

Do not use `readOnly=true` instead of authorization or database grants.

### 20.2. Warning About Modifying Entities in a Read-Only Transaction

```java
@Transactional(readOnly = true)
public void accidentallyChange(Long id) {
    Customer customer = em.find(Customer.class, id);
    customer.rename("Oops");
}
```

Depending on integration/flush mode, the change may not be flushed as expected. The method returning normally does not guarantee an `UPDATE` ran.

Write methods should use normal write transactions, rather than relying on provider luck.

### 20.3. Class-Level readOnly Default

A pattern:

```java
@Service
@Transactional(readOnly = true)
public class CustomerService {

    public CustomerDto find(Long id) {
        ...
    }

    @Transactional
    public void rename(Long id, String name) {
        ...
    }
}
```

`rename` overrides the class-level transaction metadata when properly intercepted by Spring. However, class-level annotations can also make unintended methods transaction-scoped; consider explicit method boundaries in complex codebases.

## 21. Timeout: Preventing Transactions from Hanging Indefinitely

```java
@Transactional(timeout = 10)
public void reserveInventory(...) {
    ...
}
```

The timeout in seconds on Spring's annotation specifies the maximum duration for a new transaction as supported by the transaction manager.

Limitations:

- It is not a Java timer that forcibly interrupts every line of code.
- Database statement/network behavior varies.
- Timeouts may be enforced at the statement or transaction manager level depending on resource.
- If the method joins an existing transaction, a new timeout does not necessarily replace the outer timeout.
- Connection pool, lock timeout, and statement timeout are distinct configuration layers.

A hanging external API call is not guaranteed to be aborted promptly by `@Transactional(timeout = 10)`. Design separate client timeouts/circuit breakers.

## 22. Lazy Loading and Transaction Boundaries

Example:

```java
@Entity
public class Customer {

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<PurchaseOrder> orders;
}
```

A service loads only `Customer`:

```java
@Transactional(readOnly = true)
public Customer loadCustomer(Long id) {
    return em.find(Customer.class, id);
}
```

Caller outside the transaction invokes:

```java
Customer customer = service.loadCustomer(id);
customer.getOrders().size();
```

If the persistence context is closed and the collection is uninitialized, Hibernate may throw:

```text
org.hibernate.LazyInitializationException:
    failed to lazily initialize a collection
```

### 22.1. Do Not Fix by Mechanically Pulling Transactions Up to Controllers

Better, the service knows which data needs to be returned:

```java
@Transactional(readOnly = true)
public CustomerDetail getCustomerDetail(Long id) {
    Customer customer = em.createQuery("""
        select c
        from Customer c
        left join fetch c.primaryAddress
        where c.id = :id
        """, Customer.class)
        .setParameter("id", id)
        .getSingleResult();

    return mapper.toDetail(customer);
}
```

Assumes `primaryAddress` is a mapped to-one association and `CustomerDetail` is an application DTO.

### 22.2. DTOs Inside the Boundary

Map entities to DTOs **inside the read transaction**, using intentional `JOIN FETCH`, `EntityGraph`, batch fetching, or DTO projections.

Do not return entities with undefined lazy graphs to a JSON serializer expecting OSIV to always handle performance and security properly.

### 22.3. Collection Fetch Join and Pagination

A query fetch-joining a collection can multiply SQL rows. Combining it with pagination requires care; Hibernate may paginate in memory or warn/fail depending on configuration.

For a page of orders with line items, it is usually better to:

1. Query page IDs/root DTOs with a stable `ORDER BY`.
2. Run a second query fetching associations for the needed IDs.
3. Map to DTOs inside the service transaction.

## 23. Does the Read Layer Need Transactions?

A single `SELECT` query may execute without an explicit service `@Transactional` in some configurations. However, a read use case involving multiple queries or lazy associations benefits from a transaction:

- A consistent persistence context for the operation's duration.
- Clear boundaries for entity lifecycle/fetch plan.
- Ability to apply isolation/`readOnly` policies.
- Reduced reliance on OSIV.

Example:

```java
@Transactional(readOnly = true)
public ReportDto buildCustomerReport(Long id) {
    Customer c = em.find(Customer.class, id);
    long total = countOrders(id);
    BigDecimal paid = sumPaidOrders(id);

    return new ReportDto(
        c.getId(), total, paid
    );
}
```

However, `readOnly=true` does not automatically guarantee all queries see the same snapshot; that depends on database isolation and executed SQL.

### 23.1. Read-Only Transactions Still Consume Database Resources

Do not keep a read transaction open while waiting on remote APIs or generating slow reports that do not need the DB. Fetch needed DTOs/snapshots in a short transaction and do pure Java computations afterward.

## 24. @Transactional on Interfaces, Methods, and Classes

Spring can detect transaction metadata from different locations:

```java
@Transactional(readOnly = true)
public interface CustomerQueryService {
    CustomerDto find(Long id);
}
```

or:

```java
@Service
public class CustomerQueryServiceImpl {

    @Transactional(readOnly = true)
    public CustomerDto find(Long id) {
        ...
    }
}
```

Support for annotations on interfaces/classes/methods and override behavior can depend on Spring version, proxy mode, and configuration. For clarity and to avoid surprises when switching between JDK proxies/CGLIB/AspectJ, usually place boundaries **on public implementation service methods or classes** following a consistent convention.

### 24.1. Inherited and Overridden Methods

When modifying inheritance or moving annotations from an interface to an implementation, test actual transactions. Do not rely on assuming "annotations on interfaces are surely seen by every weaving mechanism."

### 24.2. Multiple Transaction Managers

An application with two databases or JPA + Kafka may have multiple transaction managers:

```java
@Transactional(transactionManager = "ordersTransactionManager")
public void createOrder(...) {
    ...
}
```

The selected manager must match the resource. An annotation using a single local `JpaTransactionManager` does not automatically produce atomic commits across two databases or with a broker.

## 25. External APIs, Message Brokers, and Email Are Outside Local DB Transactions

Suppose:

```java
@Transactional
public void placeAndCharge(OrderCommand command) {
    em.persist(new PurchaseOrder(...));
    paymentGateway.charge(command.payment());
}
```

Possible failures:

- Gateway charge succeeds.
- Database commit fails.
- Money was charged, yet the order does not exist.

Or:

- Database wrote the order.
- Gateway timed out, though the request may have processed.
- Application retry lacking idempotency causes a double charge.

**A local database transaction cannot roll back an already-succeeded HTTP request.**

### 25.1. Do Not Solve by Wrapping Everything in @Transactional

The annotation does not turn emails, HTTP, or broker publishes into part of the same ACID transaction with Hibernate.

Instead, design coordination:

- **Transactional outbox** when events must be emitted reliably after commit.
- **Saga/process manager** for multi-service workflows with compensating actions.
- **Idempotency keys** for payment calls or job retries.
- **Reservation/confirmation state machines** for multi-step workflows.
- Distributed transactions/XA only when the system truly supports and accepts their complexity.

### 25.2. Transactional Outbox

Inside the service transaction:

```java
@Transactional
public Long place(OrderCommand command) {
    PurchaseOrder order = new PurchaseOrder(...);
    em.persist(order);

    em.persist(new OutboxEvent(
        "ORDER_PLACED",
        order.getId(),
        serializeEvent(order)
    ));

    return order.getId();
}
```

After commit, a separate outbox publisher reads the event and sends it to the broker, with retry/at-least-once delivery + consumer idempotency per design.

`serializeEvent` should not produce external non-DB side effects inside the transaction. Event payloads should carry IDs and necessary data rather than serializing entire Hibernate managed graphs/lazy collections.

### 25.3. @TransactionalEventListener AFTER_COMMIT

Spring provides `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` for event listeners running after commit when an appropriate transaction exists.

It is useful for callbacks not requiring durable delivery guarantees, though if the process crashes after commit before sending the message, the callback may never run. **An AFTER_COMMIT listener does not replace a persistent outbox.**

If a post-commit callback needs to perform new DB writes, note that transaction/resources may still be attached to the thread during cleanup; usually open a new intentional transaction rather than assuming writes will commit inside an already-ended transaction.

## 26. Distinguishing DB Transactions from Long Business Transactions

A checkout workflow might consist of:

```text
Create order -> Reserve inventory -> Charge card
-> Confirm payment -> Arrange shipment
```

It can span seconds/minutes and multiple services. Do not hold one SQL transaction open across that entire workflow.

Replace with explicit states:

```text
NEW
 -> INVENTORY_RESERVED
 -> PAYMENT_PENDING
 -> PAID
 -> FULFILLMENT_PENDING
 -> COMPLETED
```

Each transition is typically **one local transaction in an application service**, with outbox/idempotency and compensation on failure.

### 26.1. Right-Sizing Transactions

- **Too small:** updates belonging to one invariant commit separately.
- **Too large:** holds locks/connections too long, hard to retry, deadlock-prone.
- **Just right:** covers database changes that must be atomic in a synchronous use case.

This is why "placing at the application service" is a valuable starting point: the service sees the whole invariant and its dependencies.

## 27. @Async, CompletableFuture, and ThreadLocal Transaction Limits

In standard Spring proxy transaction management, transaction context is bound to the **executing thread** via transaction synchronization/resources.

Example:

```java
@Transactional
public void createAndNotify() {
    em.persist(new NotificationRecord(...));

    asyncSender.sendAsync(...);
}
```

If `sendAsync` runs on a different thread, **it does not automatically join the caller thread's transaction**. It may see an uncommitted database or invoke external APIs before the caller rolls back.

### 27.1. Do Not Expect Propagation Across Thread Boundaries

`@Async`, `CompletableFuture.supplyAsync`, executors, scheduled tasks, or reactive pipelines have different context models. Do not pass a stateful `EntityManager` to a worker thread to share, as `EntityManager`/`Session` is not thread-safe.

### 27.2. Appropriate Strategies

- Have async tasks receive **IDs/immutable command data** and open their own transaction if DB work is needed.
- Enqueue work only after commit via an appropriate mechanism.
- Use an outbox when durable event/delivery guarantees are required.
- Use the reactive stack's native transaction/context propagation if using R2DBC/reactive APIs, rather than copying thread-bound JPA examples directly.

### 27.3. Returning a Future Does Not Mean Async Work Ran Inside the Transaction

A `@Transactional` method returning `CompletableFuture` may have Spring-version-specific behavior if the Future is already failed upon return. However, the transaction does not automatically extend to work still running on another thread after the intercepted method finishes.

Check your version and design explicit async units of work.

## 28. Bulk DML Inside a Service Transaction

Example:

```java
@Transactional
public int deactivateExpired(Instant cutoff) {
    return em.createQuery("""
        update Customer c
        set c.active = false
        where c.expiredAt < :cutoff
        """)
        .setParameter("cutoff", cutoff)
        .executeUpdate();
}
```

Bulk HQL/JPQL DML runs inside the transaction, yet **does not synchronize individual managed entities in the persistence context** like dirty checking does.

Consequences:

- Entities loaded before the bulk statement may be stale.
- `@Version` is not automatically incremented like managed updates by default.
- `@PreUpdate` callbacks are not fired per entity.
- L2/query caches have separate invalidation rules.
- The transaction still rolls back bulk SQL with other changes if on the same resource/boundary.

### 28.1. When flush → bulk → clear Is Needed

```java
@Transactional
public int bulkUpdate(...) {
    em.flush();

    int affected = em.createQuery(...).executeUpdate();

    em.clear();
    return affected;
}
```

This pattern fits when pending managed state exists prior to DML and you do not wish to keep using stale objects afterward.

However, `clear()` detaches **all** managed entities, not just those affected by the bulk update. Any unflushed pending changes may be lost.

Do not add `clear()` to a large service manipulating multiple aggregates without understanding its impact.

### 28.2. Spring Data @Modifying

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query("""
    update Customer c
    set c.active = false
    where c.expiredAt < :cutoff
    """)
int deactivateExpired(@Param("cutoff") Instant cutoff);
```

These flags flush the `EntityManager` before and clear it after the query method, but do not provide per-entity lifecycle semantics. Service-level transaction boundaries remain the right place to orchestrate the use case.

## 29. Batch Imports: One Transaction for the Whole Job or Per Chunk?

Importing 200,000 rows does not necessarily fit a single transaction.

### 29.1. One Transaction for the Entire Job

```java
@Transactional
public void importAll(Stream<Row> rows) {
    int count = 0;
    for (Row row : (Iterable<Row>) rows::iterator) {
        em.persist(map(row));

        if (++count % 100 == 0) {
            em.flush();
            em.clear();
        }
    }
}
```

`flush/clear` bounds memory and persistence context size, yet **does not commit every 100 rows**. If an error at the end triggers rollback, the entire job can roll back.

### 29.2. Separate Transaction Per Chunk

```java
@Service
public class ChunkWriter {

    @Transactional
    public void writeChunk(List<Row> chunk) {
        for (Row row : chunk) {
            em.persist(map(row));
        }
    }
}
```

Coordinator:

```java
@Service
public class ImportCoordinator {

    private final ChunkWriter writer;

    public void importAll(Iterable<List<Row>> chunks) {
        for (List<Row> chunk : chunks) {
            writer.writeChunk(chunk);
        }
    }
}
```

Because the coordinator calls **another proxied bean**, each `writeChunk` can run in its own transaction when no outer transaction exists and default `REQUIRED` propagation is used.

### 29.3. Trade-Offs

- Single transaction: job-wide atomicity, but long-lived with large rollbacks.
- Multiple transactions: bounded locks/retries, yet partial progress requiring checkpoints/idempotency.
- A chunk does not always align with an aggregate; preserve parent-child dependencies and invariants properly.
- `REQUIRES_NEW` inside an outer transaction is generally a poor default for batches due to connection overhead and complex partial commits.

## 30. TransactionTemplate for Dynamic or Multi-Step Boundaries

When programmatic transaction control is needed:

```java
@Service
public class ChunkImportCoordinator {

    private final TransactionTemplate txTemplate;
    private final EntityManager em;

    public ChunkImportCoordinator(
            PlatformTransactionManager txManager,
            EntityManager em) {
        this.txTemplate = new TransactionTemplate(txManager);
        this.em = em;
    }

    public void importChunks(List<List<Row>> chunks) {
        for (List<Row> chunk : chunks) {
            txTemplate.executeWithoutResult(status -> {
                for (Row row : chunk) {
                    em.persist(map(row));
                }
            });
        }
    }
}
```

The example assumes `Row` and `map` are application logic. Spring's `TransactionTemplate` lets you explicitly delineate transaction start/end per chunk when proxy self-invocation is unsuitable.

### 30.1. Matching Manager Required

For JPA, configure the template with the right `JpaTransactionManager` or integrated `EntityManager` transaction manager. In multi-manager applications, do not pick an arbitrary manager and assume JPA repositories will join.

### 30.2. Do Not Put All Business Logic Inside TransactionTemplate

Programmatic boundaries are helpful for loops, retry orchestration, and complex cases. For standard use cases, `@Transactional` on a public application service method is cleaner and has less boilerplate.

## 31. Transaction Rollback and Retries: Transient Failures Need a New Unit

Errors that may warrant retries:

- Optimistic locking conflict.
- Deadlock victim.
- Serialization failure.
- Certain transient database availability errors.

However, not every error should be retried:

- Unique constraint violation from legitimately duplicate input.
- Validation failure.
- FK violation from bad data.
- Authorization denial.
- SQL syntax/mapping bugs.

### 31.1. Retry Must Wrap the Entire Transaction

Conceptually wrong:

```java
@Transactional
public void doWork() {
    for (int i = 0; i < 3; i++) {
        try {
            executeStatements();
            return;
        } catch (OptimisticLockException ex) {
            // Continue inside the same failed transaction?
        }
    }
}
```

Do not try to keep using entities/context from a failed transaction.

Architecturally sound:

```text
Retry orchestrator (outside transaction)
     |
     +-- Attempt 1 -> new transaction -> conflict -> rollback
     |
     +-- Attempt 2 -> new transaction -> reload state -> commit
```

If using Spring Retry or a retry template, ensure each attempt enters a fresh transaction proxy/`TransactionTemplate` and the operation is idempotent if side effects might have happened.

## 32. Transactions with Multiple Data Sources

Example:

```java
@Transactional("ordersTransactionManager")
public void createOrderAndInvoice() {
    ordersDb.saveOrder();
    billingDb.saveInvoice();
}
```

If `ordersDb` and `billingDb` use **two different resources/transaction managers**, placing an annotation on one manager does not guarantee atomic commit/rollback across both.

Options:

- Distributed/JTA/XA transactions when genuinely required and supported by infrastructure.
- Saga/outbox/eventual consistency across services/databases.
- Consolidating changes that require atomicity into the same database/transaction if the domain permits.
- Making consistency boundaries and compensations transparent.

Do not use two `@Transactional` annotations as a shortcut for distributed ACID.

## 33. Tenant Context and Authorization Must Still Be Enforced Inside the Transaction

In multi-tenant applications, tenant context must be verified and bound to the right persistence session/connection **before** querying.

Example:

```java
@Transactional
public void renameDocument(
        AuthenticatedUser user,
        UUID organizationId,
        Long documentId,
        String newTitle) {

    membership.requireActive(user, organizationId);

    Document document = documents
        .findByIdAndOrganizationId(documentId, organizationId)
        .orElseThrow(DocumentNotFoundException::new);

    policy.requireCanEdit(user, document);

    document.rename(newTitle);
}
```

Here `@Transactional` groups DB operations into one unit, yet **does not automatically add a tenant WHERE clause or check permissions**. Repository scoping and policy checks must still be accurate.

### 33.1. Avoid Switching Tenants Mid-Transaction

If a Hibernate `Session` is bound to tenant A, changing a tenant context variable to B mid-method does not switch the `Session` to B. This can introduce cross-tenant data access bugs if the application uses resolvers/connection routing improperly.

Each unit of work should have one clear effective tenant; cross-tenant admin operations need dedicated execution modes and strict auditing.

### 33.2. Async Loses Tenant Context

ThreadLocal-based tenant context is not automatically carried across `@Async`/thread pools. An async service with its own transaction must receive a verified tenant identifier and never reuse stale values from a prior request.

## 34. Transactional Tests: When Tests Are Green Yet Production Fails

Spring Test can run test methods inside a transaction and roll back afterward:

```java
@SpringBootTest
@Transactional
class OrderServiceTest {

    @Test
    void placeOrder() {
        service.place(...);
        // Test and service may join the same test transaction.
    }
}
```

While convenient for cleanup, this can mask issues:

- The service method lacks its own transaction, yet the test supplied one.
- Commit-time exceptions did not occur because the test rolled back instead of committing.
- Lazy loading worked because the test context stayed open.
- Database constraints deferred until commit were not exercised.
- `REQUIRES_NEW` behaved differently than expected.

### 34.1. Testing Real Boundaries

For certain integration tests:

- Call public service methods through the Spring bean/proxy just like in production.
- Do not wrap the test method in an outer transaction, or use `TestTransaction`/suitable mechanisms to end the real transaction.
- Verify commit and rollback using a fresh `EntityManager`/context.
- Check SQL/constraints at flush/commit.
- Check exception propagation/self-invocation.
- Test concurrency with separate transactions/threads.
- Test permissions/tenants across different users.

### 34.2. Testing Use-Case Rollback

Example:

```text
Given:
    inventory = 5
When:
    service.placeOrder fails during outbox insert
Then:
    no order committed
    inventory remains 5
    no outbox row committed
```

To test realistically, inject failure within the same DB transaction and re-read data from a fresh context after rollback. Do not merely assert that an exception was thrown.

### 34.3. Testing Checked Exceptions

If a use case throws a checked exception after persisting, verify `rollbackFor` against actual annotation/config. Asserting "the method threw `IOException`" does not prove SQL rolled back.

## 35. Common Mistakes When Placing @Transactional

| Mistake | Possible Consequence | Resolution |
|---|---|---|
| Transactions only at individual repository calls | Partial use case commits before a later step fails | Place outer boundary at application service |
| Placing `@Transactional` on private methods | Proxy does not intercept as expected | Public proxied service method / `TransactionTemplate` |
| Calling `this.innerTransactionalMethod()` | Self-invocation bypasses proxy | Extract bean or move boundary to entry point |
| Instantiating service with `new` instead of Spring DI | No transactional proxy | Use Spring-managed beans |
| Using `final` methods with class-based proxies | Advice may not apply | Design proxy-compatible classes/methods |
| Catching `RuntimeException` and returning success | Wrongful commit or unexpected rollback-only | Do not swallow invariant failures |
| Checked exception without `rollbackFor` | May commit despite throwing error | Clear rollback policy and testing |
| Catching inner `REQUIRED` exception then outer commits | `UnexpectedRollbackException` | Understand rollback-only and refactor boundaries |
| Using `REQUIRES_NEW` on every repository | Partial commits, extra connections | Use only when truly independent |
| Thinking `NESTED` always rolls back JPA entity state | Savepoint/Session mismatch | Check transaction manager |
| Calling `flush` assuming committed | Data can still roll back | Distinguish flush from commit |
| Returning managed entity and lazy-loading in controller | `LazyInitializationException`/N+1 | DTO/fetch plan inside service |
| Enabling OSIV to cure all lazy errors | Queries outside business boundaries | Design explicit transaction/read models |
| Mutating entity in `readOnly=true` | May not flush | Choose a write transaction |
| Using `@Transactional` to wrap HTTP payment + DB | Local rollback cannot undo remote charge | Outbox/saga/idempotency |
| Calling `@Async` assuming it joins transaction | Work runs on another thread | Dedicated async transaction/context |
| Retrying inside a failed transaction | `EntityManager`/tx is rollback-only | Retry an entire fresh unit |
| Multi-DB under one local transaction manager | Not atomic across two databases | XA/saga/outbox |
| Always putting `@Transactional` on tests | Hides missing boundaries and commit-time errors | Test through proxy with real commits |
| Bulk update then reading stale managed entity | Stale persistence context | Intentional flush/clear/refresh |

## 36. Exercise 1: Identifying the Money Transfer Boundary

Code snippet:

```java
public void transfer(Long fromId, Long toId, BigDecimal amount) {
    accounts.debit(fromId, amount);
    accounts.credit(toId, amount);
}
```

`debit` and `credit` each have their own transaction.

**Question:** What if `debit` succeeds and `credit` fails?

**Explanation:** `debit` may have committed independently. Put a single `@Transactional` on the public application service method `transfer` and ensure both repository updates join the same transaction. Also use versioning/locking/constraints to handle concurrent transfers.

## 37. Exercise 2: Self-Invocation

```java
@Service
public class BatchService {

    public void run() {
        processChunk();
    }

    @Transactional
    public void processChunk() {
        em.persist(...);
    }
}
```

**Question:** Why might `processChunk` not run inside a transaction?

**Explanation:** `run` calls an internal method on the same object, bypassing the transactional proxy in Spring proxy mode. Call through another bean or put `@Transactional` on `run` if the boundary fits.

## 38. Exercise 3: Checked Exceptions

```java
@Transactional
public void importRow() throws IOException {
    em.persist(new Item(...));
    throw new IOException("Bad file");
}
```

**Question:** Does Spring roll back by default?

**Explanation:** Under traditional default rules, checked `IOException` does not automatically trigger rollback. Declare `rollbackFor = IOException.class` if the transaction must roll back, or configure global rollback defaults for the matching version.

## 39. Exercise 4: Rollback-Only

```java
@Transactional
public void outer() {
    try {
        innerService.saveRequired(); // @Transactional(REQUIRED)
    } catch (RuntimeException ex) {
        log.info("Ignoring");
    }
}
```

**Question:** Why might `UnexpectedRollbackException` be thrown when `outer` finishes?

**Explanation:** The inner transactional interceptor marked the shared physical transaction rollback-only. Catching the exception in `outer` does not clear that mark; commit cannot succeed.

## 40. Exercise 5: readOnly and Lazy Loading

```java
@Transactional(readOnly = true)
public Customer getCustomer(Long id) {
    return em.find(Customer.class, id);
}
```

The controller calls `customer.getOrders().size()` after the service returns.

**Question:** Why might a `LazyInitializationException` occur?

**Explanation:** The association was not loaded and the persistence context may already be closed. The right approach is returning a DTO constructed inside the transaction with an appropriate fetch plan, rather than reflexively pulling boundaries up to the controller.

## 41. Exercise 6: Sending Email Inside a Transaction

```java
@Transactional
public void register(...) {
    em.persist(newUser);
    mailer.sendWelcomeEmail(newUser);
}
```

**Question:** If the email sends successfully and then the DB commit fails, will the email roll back?

**Explanation:** No. Email sits outside the local DB transaction. If durable synchronization is required, record an outbox email event in the DB transaction and process sending after commit with retries/idempotency.

## 42. Exercise 7: Commit Per Chunk

```java
@Transactional
public void importAll(List<Row> rows) {
    for (...) {
        em.persist(...);
        if (chunkDone) {
            em.flush();
            em.clear();
        }
    }
}
```

**Question:** Have the chunks committed independently?

**Explanation:** No. Flush/clear do not commit. To commit each chunk separately, you need a true transaction boundary, such as `ChunkWriter.writeChunk` through a proxied bean or an outer `TransactionTemplate`.

## 43. Checklist for Designing Transactions in an Application Service

When reviewing a Hibernate/Spring use case, check:

1. **Atomic unit:** Which changes must commit or roll back together?
2. **Service entry point:** Which method truly represents the use case?
3. **Proxy interception:** Is the method called through a Spring-managed bean/proxy?
4. **Self-invocation:** Are internal calls causing annotations to be skipped?
5. **Transaction manager:** Do all JPA repositories use the right manager/resource?
6. **Propagation:** Is any inner `REQUIRES_NEW` inadvertently splitting commits?
7. **Rollback rules:** Do checked/unchecked exceptions and catch blocks match policy?
8. **Rollback-only:** Are swallowed inner failures causing unexpected outer rollback errors?
9. **Persistence context:** Are entities managed when setters run?
10. **Flush/commit:** Is it clear when errors occur at flush/commit?
11. **Concurrency:** Are versioning, locks, atomic predicates, and constraints sufficient?
12. **Isolation:** Does the current level address relevant read/write anomalies?
13. **readOnly:** Is the method genuinely read-only? Does it have proper flush semantics?
14. **Fetch plan:** Are lazy loads outside boundaries, N+1, and Cartesian products avoided?
15. **OSIV:** Is code relying on an open `Session` in controllers/serializers?
16. **Duration:** Are external HTTP calls, sleeps, file parsing, or slow renders inside the transaction?
17. **External effects:** Do emails/payments/brokers need outbox/saga/idempotency?
18. **Async:** Do worker threads have their own valid transaction/context/tenant?
19. **Bulk DML:** Is the context stale after updates and needing clear/refresh?
20. **Batch:** Job-wide transaction or per chunk? Are checkpoints/partial progress handled?
21. **Multiple DBs:** Does a local transaction cover all touched resources?
22. **Authorization/tenant:** Are scoping and policies accurate, independent of the annotation?
23. **Testing:** Tested via proxy, with real commits/rollbacks, concurrency, and failure injection?
24. **Observability:** Do logs/metrics reveal transaction timeouts, retries, and slow queries?
25. **Reusability:** Does the use case preserve the same boundary when invoked from HTTP, queues, or CLI?

A solid service transaction must be right in **business semantics, lifetime, concurrency, and side effects**, not just pass a unit test.

## 44. Key Principles to Remember

- **Placing `@Transactional` at the application service** is usually the clearest way to enclose an atomic database use case.
- Repository-level transactions are valuable for single operations, yet **do not replace an outer transaction** when a use case calls multiple repositories.
- Spring transactions operate through appropriate infrastructure/proxies or weaving; **self-invocation, private/final methods, or unmanaged objects** can prevent advice from running.
- Default `Propagation.REQUIRED` normally joins an existing transaction; `REQUIRES_NEW` starts an independent transaction that can commit even if the outer one rolls back.
- `NESTED` uses savepoint semantics depending on the transaction manager; it is **not** equivalent to `REQUIRES_NEW` and does not automatically reset Hibernate managed state.
- Traditional Spring rollback defaults prioritize unchecked exceptions; checked exceptions require `rollbackFor` or an equivalent policy.
- **Catching an exception does not automatically prevent rollback**; an inner `REQUIRED` scope can mark rollback-only, causing `UnexpectedRollbackException` in the outer scope.
- `flush()` sends pending SQL but **does not commit**. Optimistic lock/constraint errors can arise during flush or when the interceptor commits.
- Managed entities are dirty-checked by Hibernate inside the persistence context; calling `save` again on a managed entity after every setter is unnecessary.
- `readOnly=true` is a hint/optimization, **not an authorization mechanism or absolute write-blocking guarantee**.
- `@Version`, locks, and database constraints solve concurrency; `@Transactional` alone cannot protect every invariant.
- Read and map DTOs inside service transactions with appropriate fetch plans; do not depend on OSIV to lazy-load in controllers.
- Database transactions should be **short**, avoiding holding locks while making external API calls or doing slow work.
- **Local DB transactions do not roll back HTTP/email/brokers**; use outbox, sagas, idempotency, and coordinated boundaries when needed.
- `@Async` and thread pools do not inherit the caller's transaction automatically; `EntityManager`/`Session` is not thread-safe.
- Chunked `flush`/`clear` helps memory, yet **does not create per-chunk commits** if still inside a single outer transaction.
- Tests must cover **proxy entry points, real commit/rollback, failure injection, and concurrency**, not just test methods wrapped in a test transaction.

**Conclusion:** `@Transactional` is a convenient declarative transaction boundary tool in Spring, but it only works properly when placed where **the entire business operation requiring atomicity** is understood and invoked through the right transaction infrastructure. In most Spring + Hibernate applications, that place is the **public application service method representing a use case**. Let repositories handle persistence access, domain objects enforce invariants, application services coordinate commit/rollback, and infrastructure handle external side effects through dedicated mechanisms. A well-designed transaction does not merely save data—it makes explicit when data is considered committed, when it must roll back, and how off-database events must be coordinated.
