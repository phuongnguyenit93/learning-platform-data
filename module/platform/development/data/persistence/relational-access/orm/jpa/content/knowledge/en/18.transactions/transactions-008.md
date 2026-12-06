# Transaction Ownership in Applications and Managed JPA Environments

When a Java application uses JPA to write relational data, the key question is not just **which entity gets saved**, but also **who is responsible for starting, ending, and aborting the transaction**. A method calling `entityManager.persist(order)` might run inside a transaction started by the application itself, inside a JTA transaction managed by a Jakarta EE container, or inside a transaction opened and ended by a Spring transaction manager.

All these models use JPA, yet **transaction demarcation ownership** differs greatly. Without identifying the true transaction owner, developers easily run into errors:

- Calling `EntityManager.getTransaction()` on an EntityManager using JTA.
- Manually calling `commit()` inside a container-managed service.
- Assuming `persist()` or `flush()` means the transaction has committed.
- Calling a `@Transactional` service method without actually going through a transaction proxy.
- Returning success data to a client when an outer transaction can still roll back.
- Forgetting to roll back and close EntityManager in self-managed applications.
- Clearing or closing persistence context resources that a framework is still using.

This lesson aims to clearly distinguish **application-managed transactions**, **environment-managed transactions**, and **the transaction-participation role of EntityManager/persistence context**, followed by practice with JPA resource-local, Jakarta Transactions (JTA), Jakarta Enterprise Beans, and Spring Data JPA.

## 1. What Does "Transaction Ownership" Actually Mean?

A database transaction typically has these steps:

~~~text
BEGIN TRANSACTION
        |
        v
  Read/write data
        |
        +-- persist(entity)
        +-- modify managed entities
        +-- remove(entity)
        +-- run JPQL/Criteria/SQL
        |
        v
    Synchronize (flush)
        |
        v
   Completion decision
       /          \
      /            \
   COMMIT        ROLLBACK
      |              |
      v              v
 Data confirmed   Changes undone
                  per DB rules
~~~

The **transaction boundary owner** is the component deciding when the transaction starts and when it is confirmed or rolled back. That component can be:

1. **Application code** directly using JPA resource-local `EntityTransaction`.
2. **Application code** using `UserTransaction` in an environment allowing bean-managed JTA transactions.
3. **Jakarta EE container** managing transactions around EJB calls or methods with container-provided transaction support.
4. **Spring transaction manager** executing transactions around `@Transactional` methods via AOP/proxy infrastructure or configured mechanisms.

Key point: **The object calling `persist()` is not necessarily the transaction owner.** A repository may execute write operations while the transaction is opened in a business service outside the repository.

### 1.1. Three Distinct Layers of Responsibility

| Layer | Responsibility | Examples |
|---|---|---|
| Transaction boundary | Begin, commit, rollback; mark rollback-only | `EntityTransaction`, JTA transaction manager, Spring `PlatformTransactionManager` |
| Persistence context | Entity management, dirty checking, identity map, flush | `EntityManager` |
| Connection & DB resources | Transport SQL and execute commit/rollback per transaction | JDBC connection, database, JTA enlisted resource |

JPA connects these three layers, yet they **are not a single object**.

For example, `EntityManager.persist()` requests adding an entity to the context; the transaction manager decides whether SQL is confirmed at the end of the unit of work or rolled back.

### 1.2. "Application-Managed EntityManager" Is Not Synonymous with "Resource-Local Transaction"

Two classifications are frequently mixed up:

- **Who creates/manages the EntityManager's lifecycle?** Does the application call `EntityManagerFactory.createEntityManager()` or does a container/framework provide a managed EntityManager?
- **Who coordinates transactions and what is the transaction mechanism?** JPA `RESOURCE_LOCAL` using `EntityTransaction`, or `JTA` using the environment's transaction coordinator?

An application-created EntityManager **can** be configured with JTA in a supporting environment. Conversely, a Spring application can use resource-local JPA transactions **managed by Spring at the service layer**. Therefore, do not treat "application-managed vs container-managed EntityManager" and "RESOURCE_LOCAL vs JTA" as the exact same pair of concepts.

## 2. Map of Transaction Management Models

| Context | Who Opens/Ends Transaction? | Primary API | Who Creates/Closes EntityManager? |
|---|---|---|---|
| Java SE, JPA `RESOURCE_LOCAL` | Application code | `em.getTransaction().begin()/commit()/rollback()` | Usually app via EMF and `em.close()` |
| Jakarta EE, bean-managed JTA | Bean code within container limits | `UserTransaction.begin()/commit()/rollback()` | Depends on app-created vs container-injected EM |
| Jakarta EE, container-managed EJB | Container per transaction attribute | `@TransactionAttribute`; no manual commit | Container manages injected EntityManager |
| Jakarta Transactions `@Transactional` | JTA environment interceptor | `jakarta.transaction.Transactional` | Depends on container/framework model |
| Spring `@Transactional` + JPA | Spring transaction manager | `org.springframework.transaction.annotation.Transactional` | Usually Spring supplies proxy/tx-bound EntityManager |
| Spring Data repository without outer service tx | Repository/framework can provide per-method tx | Spring Data JPA / Spring TX | Framework manages |
| Spring Data repository inside outer tx | Outer service transaction | Spring `@Transactional` | Repository joins existing transaction |

In every model, the JPA provider remains responsible for mapping entities to persistence operations. The difference is **who has authority to terminate the transaction** and where boundaries sit.

## 3. Running Business Example Used Throughout the Lesson

Suppose an ordering system has the entity:

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    NEW,
    CONFIRMED,
    CANCELLED
}
~~~

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private long version;

    @Column(name = "customer_code", nullable = false, length = 40)
    private String customerCode;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status = OrderStatus.NEW;

    @Column(name = "total", nullable = false, precision = 14, scale = 2)
    private BigDecimal total;

    protected PurchaseOrder() {
        // Constructor for JPA.
    }

    public PurchaseOrder(String customerCode, BigDecimal total) {
        if (customerCode == null || customerCode.isBlank()) {
            throw new IllegalArgumentException("Customer code is required");
        }
        if (total == null || total.signum() < 0) {
            throw new IllegalArgumentException("Invalid total");
        }
        this.customerCode = customerCode;
        this.total = total;
    }

    public Long getId() {
        return id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void confirm() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException(
                "Only NEW orders can be confirmed"
            );
        }
        status = OrderStatus.CONFIRMED;
    }
}
~~~

Minimal SQL schema:

~~~sql
CREATE TABLE purchase_order (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT NOT NULL,
    customer_code VARCHAR(40) NOT NULL,
    status VARCHAR(20) NOT NULL,
    total DECIMAL(14, 2) NOT NULL
);
~~~

Illustrative SQL uses PostgreSQL syntax. On other databases, identity columns and DDL may differ. The transaction examples below focus on **who calls begin/commit/rollback**, not designing an entire order workflow such as payment or inventory.

## 4. Application-Managed Transactions with `RESOURCE_LOCAL`

This is the easiest model to see because application code directly invokes JPA's transaction API.

### 4.1. Persistence Unit Configuration

For a Java SE JPA application using local transactions, configure `persistence.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">
    <persistence-unit
        name="shopLocalPU"
        transaction-type="RESOURCE_LOCAL">

        <class>com.example.shop.domain.PurchaseOrder</class>

        <!-- JDBC connection properties/provider configuration
             configured per application environment. -->
    </persistence-unit>
</persistence>
~~~

Normally code initializes the factory once for the application:

~~~java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("shopLocalPU");
~~~

In real applications, `EntityManagerFactory` is relatively expensive to create; do not create a new one per request. When the application shuts down, close the factory per application lifecycle.

### 4.2. Code Manually Calling begin, commit, and rollback

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

import java.math.BigDecimal;

public final class LocalOrderService {

    private final EntityManagerFactory emf;

    public LocalOrderService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public Long createOrder(
            String customerCode, BigDecimal total) {

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            PurchaseOrder order =
                new PurchaseOrder(customerCode, total);

            em.persist(order);

            // Reading id here does not mean committed.
            // SQL may have already run to obtain the IDENTITY key.
            Long generatedId = order.getId();

            tx.commit(); // App owns the COMMIT decision.
            return generatedId;

        } catch (RuntimeException original) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackError) {
                    original.addSuppressed(rollbackError);
                }
            }
            throw original;
        } finally {
            em.close(); // App owns this EntityManager.
        }
    }
}
~~~

Here **application code owns both the transaction boundary and the EntityManager lifecycle**:

1. Create `EntityManager` from `EntityManagerFactory`.
2. Obtain `EntityTransaction` via `getTransaction()`.
3. Call `begin()`.
4. Perform persistence work.
5. Call `commit()` on success.
6. On error while the transaction is still active, call `rollback()`.
7. Close `EntityManager` in `finally`.

If code omits `rollback()` or `close()`, resources can stay held long-term and transactions may fail to terminate properly.

### 4.3. A Transaction Spanning Multiple Repositories

A design mistake in self-managed applications:

~~~java
orderRepository.insertOrder(order);    // Each calls begin/commit.
inventoryRepository.reserveStock(...); // Each calls begin/commit.
~~~

If placing an order must synchronize with updating inventory in **one transaction**, two repositories committing independently can produce inconsistent data.

Better design:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    orderRepository.insertOrder(em, order);
    inventoryRepository.reserveStock(em, productId, quantity);

    tx.commit(); // One boundary for the entire business operation.

} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

Both repositories here accept the same `EntityManager` and **do not call begin/commit themselves**. The business service owns the transaction; repositories only perform persistence work.

> **A transaction boundary should cover a consistent unit of business work, not necessarily match a single CRUD method.**

### 4.4. Strengths and Limitations of Resource-Local

**Strengths:** easy to understand, convenient for standalone Java SE applications, low dependency on transaction containers, explicit begin/commit/rollback control.

**Limitations:** code must maintain transaction and EntityManager lifecycles itself; hard to coordinate multiple different resources in one distributed transaction; prone to fragmented commits if ownership is not standardized; hard to compose nested services if each layer instantiates its own EntityManager.

Resource-local **does not inherently mean "unsafe."** It is a valid choice when transaction boundaries are carefully designed and data sits within supported resource bounds.

## 5. `EntityTransaction` Belongs to the Resource-Local Environment

JPA API:

~~~java
EntityTransaction tx = entityManager.getTransaction();

tx.begin();
tx.commit();
tx.rollback();

boolean active = tx.isActive();
tx.setRollbackOnly();
boolean rollbackOnly = tx.getRollbackOnly();
~~~

For resource-local, `EntityTransaction` is the interface for the application to manage transactions itself. Not every method is needed in every use case; code usually needs begin/commit/rollback and active checks during error handling.

### 5.1. Why Not Use `getTransaction()` on a JTA EntityManager?

For an EntityManager using JTA transactions, `EntityManager.getTransaction()` **is not how transactions are managed**. Per the JPA contract, calling `getTransaction()` on a JTA EntityManager is invalid and can throw `IllegalStateException`.

Code to avoid in Jakarta EE JTA:

~~~java
@PersistenceContext
private EntityManager em;

public void createOrder(...) {
    EntityTransaction tx = em.getTransaction(); // Wrong for JTA model.
    tx.begin();
    // ...
}
~~~

Instead, use container transactions or the JTA API appropriate for your bean type and management context.

### 5.2. Do Not Call begin Twice

If self-managed resource-local code already has an active transaction, calling `begin()` again on the same `EntityTransaction` is not a nested transaction mechanism. Resource-local JPA does not automatically turn a nested `begin()` into a savepoint.

If work must be split while staying in one transaction, let child methods share the current EntityManager/transaction and leave commit/rollback decisions solely to the outer owner.

### 5.3. Rollback-Only Differs from Immediate Rollback

`tx.setRollbackOnly()` marks the transaction as needing rollback rather than rolling back immediately. Once commit is requested, the transaction cannot finish as a successful commit.

This feature is useful when a lower layer detects a condition preventing continuation yet does not own the outer boundary. However, rollback-only APIs must match the active transaction model: `EntityTransaction` for resource-local; transaction coordinator/container APIs for JTA.

## 6. Jakarta EE Managing Transactions with JTA

In Jakarta EE, enterprise components can run inside container-managed transactions. Instead of services creating EntityManagers and calling `begin()/commit()`, the environment manages boundaries via annotations and transaction rules.

### 6.1. JTA Persistence Unit

Example `persistence.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">
    <persistence-unit
        name="shopJtaPU"
        transaction-type="JTA">

        <jta-data-source>java:comp/env/jdbc/ShopDS</jta-data-source>

        <class>com.example.shop.domain.PurchaseOrder</class>
    </persistence-unit>
</persistence>
~~~

Datasource names, JNDI bindings, and resource deployment are provided by the Jakarta EE environment. This is directional configuration; real projects need setups matching their application server, database, and provider.

In JTA, **the transaction manager coordinates resource enlistment**. `EntityManager` participates in the transaction so JPA synchronizes persistence work, without owning commit itself.

### 6.2. Container-Managed Transactions in Jakarta Enterprise Beans

A stateless session bean:

~~~java
package com.example.shop.service;

import jakarta.ejb.Stateless;
import jakarta.ejb.TransactionAttribute;
import jakarta.ejb.TransactionAttributeType;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import java.math.BigDecimal;

@Stateless
public class OrderService {

    @PersistenceContext(unitName = "shopJtaPU")
    private EntityManager em;

    @TransactionAttribute(TransactionAttributeType.REQUIRED)
    public Long createOrder(
            String customerCode, BigDecimal total) {

        PurchaseOrder order =
            new PurchaseOrder(customerCode, total);

        em.persist(order);

        // Do not call em.getTransaction().commit().
        // Container handles transaction boundaries.
        return order.getId();
    }
}
~~~

With `TransactionAttributeType.REQUIRED`:

- If the call has no transaction yet, the container creates one for the business call.
- If a transaction already exists, the method usually **joins the existing transaction**.
- When the container owns the newly opened transaction and the method completes normally, the container handles commit.
- If the method joined an outer transaction, commit belongs to whoever opened the outer transaction.

**Inside the method body, `return order.getId()` is not commit yet.** If the method opened its own container-managed transaction, the caller receives the result after infrastructure finishes transaction processing. If the method merely joined an existing transaction, a caller inside the outer transaction can receive the ID before the overall transaction commits.

### 6.3. Container-Managed EntityManager

`@PersistenceContext` usually injects a **container-managed EntityManager** bound to a persistence context per environment rules.

In this setting:

~~~java
@PersistenceContext(unitName = "shopJtaPU")
private EntityManager em;
~~~

does not mean the bean owns the underlying resource and may close it at will.

Things **not to do** with a container-managed EntityManager:

~~~java
em.close();             // Container manages lifecycle; do not close manually.
em.getTransaction();    // Do not manage JTA in resource-local style.
~~~

Bean methods focus on business/persistence operations. The container handles initializing/closing resources per configured lifecycle and synchronizing contexts with transactions.

### 6.4. Container Management Does Not Mean Every Call Has a Transaction

Check the effective transaction attribute. Methods with `NOT_SUPPORTED` run outside any JTA transaction; `SUPPORTS` may or may not have a transaction depending on the caller; `MANDATORY` requires an existing transaction.

If code tries to `flush()` or perform transactional writes without a valid transaction, `TransactionRequiredException` or a suitable exception may arise.

Never infer "having an injected EntityManager means writes are allowed anytime."

## 7. EJB Transaction Attributes

In Jakarta Enterprise Beans container-managed transactions, `@TransactionAttribute` specifies how a method interacts with the caller's transaction.

| Value | Caller Already Has Transaction | Caller Has No Transaction |
|---|---|---|
| `REQUIRED` | Joins existing transaction | Container creates new transaction |
| `REQUIRES_NEW` | Suspends caller transaction and creates new one | Container creates new transaction |
| `MANDATORY` | Joins existing transaction | Rejected per container rules |
| `SUPPORTS` | Joins existing transaction | Runs without transaction |
| `NOT_SUPPORTED` | Suspends caller transaction, runs without transaction | Runs without transaction |
| `NEVER` | Rejected | Runs without transaction |

In EJB CMT, the default is normally `REQUIRED` unless configured otherwise per EJB rules.

Example:

~~~java
@TransactionAttribute(TransactionAttributeType.MANDATORY)
public void updateStock(Long productId, int quantity) {
    // Requires caller to already have a transaction.
}
~~~

This method explicitly requires being invoked inside an existing transaction, fitting when stock updates must share the same transaction as order placement.

Another example:

~~~java
@TransactionAttribute(TransactionAttributeType.REQUIRES_NEW)
public void recordIndependentAudit(String message) {
    // Independent transaction from caller's suspended transaction.
}
~~~

Use `REQUIRES_NEW` carefully: if the audit commits successfully and the main transaction later rolls back, the audit can still persist. That may be right for "recording an attempt" yet wrong for "recording a committed order."

### 7.1. Ownership Boundaries in Nested Calls

~~~text
Controller / REST endpoint
          |
          v
OrderFacade.createCheckout()     Transaction T1 opened
          |
          +--> OrderRepository.persist()       Joins T1
          |
          +--> InventoryService.reserve()      Joins T1
          |
          +--> AuditService.recordAttempt()    Possibly REQUIRES_NEW -> T2
          |
          v
OrderFacade finishes
          |
          v
Container commits T1 or rolls back T1
~~~

What matters is not which method calls `persist`, but which method opens the transaction and which propagation/attribute is in effect.

### 7.2. A New Transaction Does Not Mean Safer

`REQUIRES_NEW` creates an independent boundary, can require an extra connection, and introduces partial commits when the outer transaction fails. It must not be applied just to "guarantee a commit" when business rules demand atomicity across all steps.

If order placement and stock reservation must succeed or fail together in one database transaction, let them participate in the same transaction.

## 8. Marking Rollback in Container-Managed Transactions

In CMT, code does not call `EntityTransaction.rollback()` itself. When detecting a business error, it can:

- Throw an exception so infrastructure applies its rollback policy.
- Use dedicated container APIs to mark the transaction rollback-only.
- With Jakarta Transactions `@Transactional`, configure which exception types trigger rollback as needed.

EJB example:

~~~java
import jakarta.annotation.Resource;
import jakarta.ejb.SessionContext;
import jakarta.ejb.Stateless;
import jakarta.ejb.TransactionAttribute;
import jakarta.ejb.TransactionAttributeType;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

@Stateless
public class ReservationService {

    @Resource
    private SessionContext sessionContext;

    @PersistenceContext
    private EntityManager em;

    @TransactionAttribute(TransactionAttributeType.REQUIRED)
    public void reserveStock(Long productId, int quantity) {
        if (quantity <= 0) {
            sessionContext.setRollbackOnly();
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        // DB write operations in current transaction.
    }
}
~~~

`SessionContext.setRollbackOnly()` is used in an appropriate container-managed transaction context. It marks the transaction uncommittable rather than **executing rollback on that exact line**.

### 8.1. Checked Exceptions Do Not Always Trigger Rollback

Exception-based rollback rules differ across EJB CMT, Jakarta Transactions interceptors, and Spring.

For example, EJB has `@ApplicationException` with a `rollback` attribute to adjust policies for application exceptions. In Spring, `@Transactional` defaults to rolling back on unchecked exceptions and `Error`, while checked exceptions require configuration to roll back.

**Do not infer from "the method threw an exception" that every framework definitely rolls back.** Check exception type, annotations, catch/rethrow behavior, and rollback-only state.

### 8.2. Catching Errors Without Marking Rollback

Logic like:

~~~java
try {
    inventoryService.reserveStock(...);
} catch (OutOfStockException ex) {
    // Only log, do not throw, do not setRollbackOnly.
}
~~~

can let the transaction continue and commit earlier changes if the framework did not auto-mark rollback-only. If out-of-stock means **the entire checkout must fail**, the service owner must express this via an appropriate rollback policy.

Conversely, if out-of-stock is a handled business branch with no invalid changes needing rollback, the transaction can proceed; the choice must follow business invariants.

## 9. Code-Controlled JTA: Bean-Managed Transactions

There is a third model sitting between "code-managed resource-local" and "container-managed CMT": **Bean-managed transactions (BMT)**.

In Jakarta Enterprise Beans, a bean can control JTA transactions directly via `UserTransaction` when properly configured.

### 9.1. BMT Example with `UserTransaction`

~~~java
package com.example.shop.service;

import jakarta.annotation.Resource;
import jakarta.ejb.Stateless;
import jakarta.ejb.TransactionManagement;
import jakarta.ejb.TransactionManagementType;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.UserTransaction;

import java.math.BigDecimal;

@Stateless
@TransactionManagement(TransactionManagementType.BEAN)
public class BeanManagedOrderService {

    @Resource
    private UserTransaction userTransaction;

    @PersistenceContext(unitName = "shopJtaPU")
    private EntityManager em;

    public Long createOrder(
            String customerCode, BigDecimal total) throws Exception {

        boolean began = false;

        try {
            userTransaction.begin();
            began = true;

            // With a JTA persistence context, join the transaction
            // properly; joinTransaction may be needed if the
            // context does not auto-join.
            em.joinTransaction();

            PurchaseOrder order =
                new PurchaseOrder(customerCode, total);

            em.persist(order);
            em.flush();

            Long id = order.getId();

            userTransaction.commit();
            began = false;

            return id;

        } catch (Exception original) {
            if (began) {
                try {
                    userTransaction.rollback();
                } catch (Exception rollbackError) {
                    original.addSuppressed(rollbackError);
                }
            }
            throw original;
        }
    }
}
~~~

This illustrates the BMT model. Real-world transaction policies may also need handling additional JTA statuses when commit throws an exception, such as whether the transaction already finished or is indeterminate. When connection drops right at commit, do not claim rollback definitely succeeded just because the method threw an exception.

Key points:

- The bean controls `begin` and `commit` via JTA `UserTransaction`.
- Participating resource is JTA; **do not use `em.getTransaction()`**.
- An injected EntityManager can still have its lifecycle managed by the container.
- BMT differs from CMT: the container does not auto-finish transactions via CMT transaction attributes on this method.
- BMT stateless beans must obey environment transaction lifecycle limits, never leaving a transaction "hanging" across calls.

### 9.2. Do Not Confuse BMT with Calling `getTransaction()`

RESOURCE_LOCAL:

~~~java
EntityTransaction tx = em.getTransaction();
tx.begin();
// ...
tx.commit();
~~~

JTA bean-managed:

~~~java
@Resource
UserTransaction utx;

utx.begin();
// JTA EntityManager joins transaction.
utx.commit();
~~~

JTA container-managed:

~~~java
@TransactionAttribute(TransactionAttributeType.REQUIRED)
public void work() {
    // Do not call begin/commit.
}
~~~

All three snippets can produce a database transaction, yet **the APIs and the party responsible for terminating the transaction differ**.

### 9.3. When to Consider BMT?

BMT can fit when logic needs multiple custom JTA boundaries inside a single call or the standard container-managed model cannot express a requirement, and the environment permits it.

However, it increases responsibility for managing transaction state, errors, and resource termination. For most ordinary CRUD/business services in Jakarta EE, CMT is easier to maintain.

## 10. Jakarta `@Transactional` and Spring `@Transactional` Are Not the Same Annotation

Both Jakarta Transactions and Spring have an annotation named `Transactional`:

~~~java
// Jakarta Transactions:
import jakarta.transaction.Transactional;
~~~

~~~java
// Spring Framework:
import org.springframework.transaction.annotation.Transactional;
~~~

They have different origins and configuration options.

### 10.1. Jakarta Transactions `@Transactional`

Example in an appropriate Jakarta EE environment:

~~~java
import jakarta.transaction.Transactional;

@Transactional(Transactional.TxType.REQUIRED)
public void createOrder(...) {
    // Method runs inside an interceptor-managed JTA transaction.
}
~~~

`jakarta.transaction.Transactional` has `TxType` values like `REQUIRED`, `REQUIRES_NEW`, `MANDATORY`, `SUPPORTS`, `NOT_SUPPORTED`, and `NEVER`; it also configures exception rollback via `rollbackOn` and `dontRollbackOn`.

### 10.2. Spring `@Transactional`

Example:

~~~java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void createOrder(...) {
    // Spring transaction manager handles boundaries.
}
~~~

Spring's annotation supports settings such as propagation, isolation, readOnly, timeout, rollbackFor, and noRollbackFor. Available options depend on the transaction manager and resource mechanism.

### 10.3. Why Distinguish Them?

Never look solely at `@Transactional` and assume:

- A JTA container is managing it.
- Spring is managing it.
- An XA/distributed transaction is active.
- Every exception triggers rollback.
- Transaction propagation and proxy/interceptor behavior are identical.

Check **imports**, runtime environment, transaction manager configuration, and how methods are invoked.

## 11. Spring Managing Transaction Boundaries in JPA Applications

In Spring Boot/Spring Data JPA applications, a common pattern is placing `@Transactional` on business services.

~~~java
package com.example.shop.service;

import com.example.shop.domain.PurchaseOrder;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;

@Service
public class OrderApplicationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long createOrder(
            String customerCode, BigDecimal total) {

        PurchaseOrder order =
            new PurchaseOrder(customerCode, total);

        em.persist(order);

        // Do not manually call em.getTransaction().begin()/commit().
        // Spring handles transaction via configured manager.
        return order.getId();
    }
}
~~~

Spring may use `JpaTransactionManager` for single-EntityManagerFactory transactions with resource-local JPA, or `JtaTransactionManager` when integrating JTA. Thus, this is an important example showing:

> **Framework-managed transactions are not necessarily JTA.** Spring can provide declarative boundaries even when the persistence unit uses `RESOURCE_LOCAL`.

### 11.1. Who Is the Owner in the Spring Example?

When a request calls the method via a Spring transaction proxy and no prior transaction exists:

~~~text
Controller
    |
    v
Spring transaction interceptor
    |
    +-- Starts transaction
    |
    v
OrderApplicationService.createOrder()
    |
    +-- EntityManager.persist()
    |
    +-- Returns ID from method body
    |
    v
Spring transaction interceptor
    |
    +-- Flushes/commits per transaction manager
    |
    v
Controller receives success result
~~~

The method body does not call commit. The transaction manager commits **on the return path** if it owns the newly opened transaction.

If commit fails, the call can throw an exception back to the controller instead of returning the ID successfully, even though the method body already executed `return`.

### 11.2. Spring Service Joining an Outer Transaction

~~~java
@Service
public class CheckoutService {

    private final OrderApplicationService orderService;
    private final InventoryService inventoryService;

    public CheckoutService(
            OrderApplicationService orderService,
            InventoryService inventoryService) {

        this.orderService = orderService;
        this.inventoryService = inventoryService;
    }

    @Transactional
    public void checkout(
            String customerCode, BigDecimal total) {

        Long orderId =
            orderService.createOrder(customerCode, total);

        inventoryService.reserveForOrder(orderId);

        // Transaction may commit only when checkout() finishes.
    }
}
~~~

With default `REQUIRED` propagation, `createOrder()` normally joins `checkout()`'s transaction. The ID returned by `createOrder()` **does not prove** the overall transaction committed; if `reserveForOrder()` throws an exception causing rollback, the earlier order save rolls back with the same transaction.

### 11.3. Choosing Boundaries at Business Services

Normally:

- Place transaction boundaries at use cases or application services.
- Let repositories handle persistence operations and join the existing transaction.
- Avoid having each repository open a new transaction when business rules require atomicity across tables.
- Specify propagation intentionally when calling sub-services.
- Do not let controllers or serializers arbitrarily drive lazy loading/transactions without clear design.

There is no rule that "every public method must be `@Transactional`." Simple queries, multi-system orchestrations, or long-running tasks may need different boundaries. Still, the transaction owner must be clearly defined.

## 12. Spring Propagation and Who Actually Commits

Some Spring propagation values:

| Propagation | When Caller Already Has Transaction | When Caller Has No Transaction |
|---|---|---|
| `REQUIRED` | Joins existing transaction | Opens new transaction |
| `REQUIRES_NEW` | Suspends outer transaction and opens independent transaction | Opens new transaction |
| `MANDATORY` | Joins | Throws error if transaction missing |
| `SUPPORTS` | Joins | Runs without transaction |
| `NOT_SUPPORTED` | Suspends existing transaction | Runs without transaction |
| `NEVER` | Throws error if caller has transaction | Runs without transaction |
| `NESTED` | Uses savepoint when manager/resource supports it | Usually behaves like REQUIRED when no transaction |

`NESTED` is not equivalent to `REQUIRES_NEW` and is not uniformly supported by all JPA transaction managers. `NESTED` usually relies on JDBC savepoints; DB savepoints do not automatically resolve all state retained inside a JPA persistence context.

### 12.1. `REQUIRES_NEW` Example

~~~java
@Service
public class AuditService {

    @Transactional(
        propagation = Propagation.REQUIRES_NEW
    )
    public void recordAttempt(String operationId) {
        // Record an independent business attempt.
    }
}
~~~

If CheckoutService is inside transaction T1 and calls AuditService via a Spring proxy, Spring can suspend T1 and open T2 for the audit. Once T2 commits, the independent audit data can persist even if T1 later rolls back.

This means something very different from auditing "order succeeded." If business logic only wants to record committed orders, `REQUIRES_NEW` before commit can produce inaccurate audit states.

### 12.2. Rollback-Only and `UnexpectedRollbackException`

A common situation:

~~~text
OuterService @Transactional REQUIRED       --> T1
     |
     +-- InnerService @Transactional REQUIRED
     |      |
     |      +-- Throws exception, transaction marked rollback-only
     |
     +-- OuterService catches exception and continues
     |
     +-- OuterService finishes normally
            |
            +-- Spring tries to commit T1
                   |
                   +-- Sees rollback-only
                   +-- Rolls back and may throw
                       UnexpectedRollbackException
~~~

This happens because **the inner service does not own an independent committable transaction**; it participates in T1. Even when the outer service catches the exception, a transaction already marked rollback-only cannot commit as a successful transaction.

The right reaction is redesigning error policies and boundaries, not trying to "force" commit by manually calling `EntityManager.getTransaction()` inside a Spring-managed service.

### 12.3. Self-Invocation in Spring

With common Spring proxy mechanisms:

~~~java
@Service
public class OrderService {

    public void outer() {
        inner(); // Call directly on this.
    }

    @Transactional
    public void inner() {
        // ...
    }
}
~~~

An `outer() -> inner()` call on the same instance may **bypass the transaction proxy**, so the annotation on `inner` does not start a transaction as expected.

When needing an independent transaction boundary, invoke through an appropriate bean/proxy or reorganize services. Never assume an annotation takes effect simply because it appears in source code.

### 12.4. Checked and Unchecked Exceptions

Under standard Spring `@Transactional` defaults, the transaction rolls back when a method throws a `RuntimeException` or `Error`; checked exceptions typically do not trigger rollback unless configured like:

~~~java
@Transactional(rollbackFor = IOException.class)
public void importOrders() throws IOException {
    // ...
}
~~~

If a service catches an error and does not rethrow, the Spring interceptor may never see the exception. In that case, decide whether to mark rollback-only instead of expecting the framework to guess the business operation failed.

## 13. EntityManager Ownership Differs from Transaction Ownership

This is one of the easiest points to confuse.

### 13.1. Application-Managed EntityManager

~~~java
EntityManager em = emf.createEntityManager();

try {
    // Work within appropriate transaction.
} finally {
    em.close();
}
~~~

The application creates and closes the EntityManager. If the persistence unit is resource-local, the application usually controls `EntityTransaction` too. If the persistence unit is JTA, transactions can be managed by the JTA coordinator even though the application created the EntityManager.

### 13.2. Container-Managed EntityManager

~~~java
@PersistenceContext
private EntityManager em;
~~~

The container manages the lifecycle of the injected EntityManager. The bean does not close it. In JTA, joining/enlisting the persistence context into a transaction per environment rules dictates synchronization timing.

### 13.3. Spring-Managed EntityManager

In Spring, `@PersistenceContext` injection or repository abstractions usually provide an EntityManager proxy/reference tied to the transaction's proper persistence context. Infrastructure creates/closes the actual EntityManager per configuration.

Manually calling `em.close()` on an infrastructure-managed object is not how you end a transaction. That call may be rejected or break lifecycle expectations depending on proxy/provider.

### 13.4. One EntityManager Must Not Be Arbitrarily Shared Across Threads

`EntityManager` is not designed as a thread-safe object for concurrent requests to manipulate simultaneously. In application-managed code, never put a long-lived EntityManager in a singleton and share it across all requests.

Instead:

- `EntityManagerFactory` can be shared over the application lifecycle.
- Each unit of work/transaction gets an appropriately scoped EntityManager or persistence context.
- Container/Spring manages EntityManager per transaction/request as configured.
- Never pass an active EntityManager arbitrarily to a background thread.

If an entity detaches or is passed to another thread, its managed/lazy-loading behavior no longer matches using it in the original persistence context.

## 14. Transaction-Scoped and Extended Persistence Contexts

Besides transaction ownership, you must understand **persistence context lifetime scope**.

### 14.1. Transaction-Scoped Persistence Context

In Jakarta EE environments, typical injection:

~~~java
@PersistenceContext(
    unitName = "shopJtaPU",
    type = PersistenceContextType.TRANSACTION
)
private EntityManager em;
~~~

The persistence context is bound to the transaction under container-managed rules. Once the transaction ends, entities are no longer managed in that transaction-scoped context under the same old lifecycle.

Suitable for short requests/services:

~~~text
Request
   |
   v
Transaction T1
   |
   +-- Persistence context P1
   +-- Persist/Find/Flush
   |
   v
Commit/Rollback
   |
   v
Transaction-scoped context ends
~~~

### 14.2. Extended Persistence Context

Some Jakarta EE models, notably stateful session beans, allow an **extended persistence context**:

~~~java
@Stateful
public class EditWizardBean {

    @PersistenceContext(
        unitName = "shopJtaPU",
        type = PersistenceContextType.EXTENDED
    )
    private EntityManager em;

    // Can retain managed objects across multiple calls
    // per stateful bean lifecycle.
}
~~~

An extended context can live across multiple transactions, yet **does not mean a single transaction stretches across multiple requests**. Changes in the context must still join an appropriate transaction to be synchronized/committed.

Conceptual example:

~~~text
Stateful conversation:
    Request 1: load form and edit objects in extended context
    Request 2: continue editing
    Request 3: start transaction, confirm save
        |
        v
      Commit
~~~

This is an advanced model requiring management of concurrency, state size, lifetime, and stale data. Do not use an extended context just to dodge `LazyInitializationException` in REST APIs.

### 14.3. Extended Context Does Not Replace Transactions

If entities sit long-term in a context with no participating transaction, calling flush may be invalid. Only when committing an appropriate transaction does the provider synchronize managed changes per persistence context rules.

Therefore, always distinguish:

- **How long does the persistence context live?**
- **When does the transaction start/end?**
- **Has the context joined the transaction yet?**

## 15. Joining a JTA Transaction: `joinTransaction()`

With JTA, an EntityManager may need to join a transaction before flushing or synchronizing changes.

API:

~~~java
entityManager.joinTransaction();
~~~

In a container-managed, transaction-scoped persistence context with synchronized configuration, transaction participation is usually handled automatically by infrastructure.

In certain advanced cases, such as an application-managed JTA EntityManager or an unsynchronized persistence context, check join mechanics carefully. Do not call `joinTransaction()` as a way to "create a transaction", because it **does not start a new transaction**.

### 15.1. Unsynchronized Persistence Context

JPA supports:

~~~java
@PersistenceContext(
    unitName = "shopJtaPU",
    synchronization = SynchronizationType.UNSYNCHRONIZED
)
private EntityManager em;
~~~

An unsynchronized persistence context may not automatically join a JTA transaction. When synchronization is needed:

~~~java
em.joinTransaction();
// Once joined to an active transaction,
// JPA can flush per appropriate rules.
~~~

You cannot assume every `persist` call on an unsynchronized context writes immediately into the current transaction. This model is intentionally used for special conversation/context-scope scenarios, not as the default for all applications.

### 15.2. Join Differs from Commit

~~~text
joinTransaction() -> Enlists persistence context in JTA transaction
flush()           -> Synchronizes SQL into transaction
commit()          -> Transaction coordinator confirms transaction
~~~

In CMT, the bean does not call commit itself even after calling join. Transaction ownership still belongs to the container/framework or appropriate JTA owner.

## 16. Transactions and Flush Do Not Share Ownership

A repository can call:

~~~java
em.persist(order);
em.flush();
~~~

Yet it is not necessarily the transaction owner. `flush()` only requests synchronizing changes within the current transaction.

Example:

~~~text
OuterService @Transactional  --> Transaction T1
       |
       +-- Repository.persistOrder()
       |       |
       |       +-- persist()
       |       +-- flush()
       |
       +-- InventoryService.reserve()
               |
               +-- Throws RuntimeException
       |
       v
Rollback T1
~~~

Even though the repository flushed successfully, the order's SQL can still roll back with T1.

### 16.1. Key Allocation Does Not Prove Commit

`@GeneratedValue(strategy = GenerationType.IDENTITY)` can make the provider run INSERT early to get the ID. `SEQUENCE` can allocate an ID before INSERT. In both cases, an existing ID **does not prove the transaction finished successfully**.

For application-managed code, return saved success only after `tx.commit()` succeeds. For managed transactions, callers must understand results are only confirmed when the transaction owner completes; a child method may return an ID while the outer transaction is still open.

### 16.2. Flush in CMT Does Not Give the Bean Commit Authority

~~~java
@TransactionAttribute(TransactionAttributeType.REQUIRED)
public void createOrder(...) {
    em.persist(order);
    em.flush();
    // Container still owns COMMIT/ROLLBACK.
}
~~~

Flush is useful for catching some SQL errors early, yet grants no transaction control to the bean.

### 16.3. Not All Errors Surface at Flush

Some constraints may be checked late at commit, and serialization, deadlock, or connection errors can occur. Therefore, a successful flush is no guarantee the transaction will commit.

## 17. Commit Outcome Can Be Indeterminate on Connection Loss

A special scenario:

~~~text
Application                    Database
   |                              |
   |---- COMMIT request --------->|
   |                              | may have committed
   X<--- response lost -----------|
   |
   v
Application sees exception / timeout
~~~

In this scenario, receiving an error at the application is not enough to conclude the DB definitely rolled back. This applies to both resource-local and managed transactions.

If an order-creation API supports retries, it should have:

- A unique business key or idempotency key.
- An appropriate `UNIQUE` constraint to prevent duplicates.
- Logic to query transaction status when the outcome is unknown.
- A retry policy based on **business status**, not solely on exception class.
- Logging/correlation IDs for reconciliation.

This issue is not solved merely by switching from resource-local to CMT or Spring `@Transactional`.

## 18. Isolation and Consistency Do Not Automatically Appear from `@Transactional`

`@Transactional` declares transaction boundaries, yet does not automatically solve all concurrent data errors.

Two-request example:

~~~text
Request A                                Request B
-----------------------------------      --------------------------------
Read stock = 1                           Read stock = 1
Decrement stock to 0                     Decrement stock to 0
Commit                                   Commit
~~~

Without proper concurrency control, the system can oversell even though each request has a transaction.

Consider:

- Optimistic locking with `@Version`.
- Pessimistic locking when appropriate.
- Conditional updates in the DB.
- Unique/check constraints.
- Required isolation level.
- Retry rules on conflict.

**Transaction ownership defines the atomicity boundary; it does not imply all concurrency invariants are automatically protected.**

### 18.1. Isolation Is Managed by the Database and Transaction Manager

Standard JPA does not offer a single portable API on `EntityManager` to set all DB isolation levels.

Spring `@Transactional(isolation = ...)` can configure isolation on supported transaction managers/resources. In Jakarta EE JTA, adjusting isolation may depend on datasource/server settings or vendor-specific setup.

Do not use `FlushModeType.AUTO/COMMIT` as a way to alter isolation; flush modes control query synchronization timing, not replacing READ COMMITTED/REPEATABLE READ/SERIALIZABLE.

## 19. Single-Database Transactions vs Multi-Resource Transactions

### 19.1. Resource-Local Usually Binds to One Persistence Resource

A JPA resource-local transaction typically works with the JDBC resource associated with EntityManager. It does not automatically coordinate an atomic transaction across multiple independent databases and a message broker.

If code does:

~~~text
Begin local DB transaction
  |
  +-- INSERT order
  |
  +-- HTTP call to payment service
  |
  +-- Commit DB
~~~

the HTTP request does not become part of the JPA transaction merely because it ran between begin and commit. If payment succeeded yet DB commit fails, compensation or a different business design is needed.

### 19.2. JTA Can Coordinate Multiple Resources When Supported

JTA can coordinate transactions across resources enlisted and supporting the right transaction model (including XA when properly configured). However, merely enabling JTA **does not automatically turn any REST API, email, or queue into an XA participant**.

Verify:

- Does the resource support enlistment/XA?
- How is the transaction manager configured?
- Are the resource drivers/datasources compatible?
- What is recovery behavior when the transaction coordinator or resource fails?
- How are non-transactional tasks handled?

Distributed transactions increase operational complexity and are not the default choice for every microservices system.

### 19.3. Transactional Outbox for Post-Commit Events

A common pattern when publishing events after creating an order:

~~~text
In the same DB transaction:
    INSERT purchase_order
    INSERT outbox_event
    COMMIT

After commit:
    Outbox worker reads unsent events
    Sends to message broker
    Marks/records result, retries if needed
~~~

Because the order and outbox row are written in the same DB transaction, rollback discards both; an independent worker sends the event after commit.

Outbox still requires retries, idempotency, and duplicate handling. Yet it avoids publishing "order succeeded" messages **before the DB transaction is confirmed**.

## 20. Risks of Keeping Transactions Open Too Long

Transaction ownership also includes keeping transactions **properly bounded in time**.

Avoid keeping a DB transaction open while:

- Waiting for user input across multiple screens.
- Calling external APIs with uncontrolled latency.
- Performing very large file uploads.
- Sleeping, doing network retries, or awaiting asynchronous results.
- Running long CPU calculations that need no DB locks.

Long transactions can hold locks, connections, and database resources, increasing contention or timeouts.

### 20.1. Ordering Work Before and After the Transaction

A flow can be structured as:

~~~text
1. Validate request (no long DB transaction needed)
2. Prepare business data
3. Begin transaction
4. Save order, update stock, write outbox
5. Commit or roll back quickly
6. Send events via worker after commit
~~~

Depending on requirements, some validation steps need DB reads and concurrency control inside the transaction; do not push every check outside mechanically. The goal is a compact boundary that still protects invariants.

### 20.2. Transactions Do Not Arbitrarily "Propagate" to Other Threads

Spring/JTA transaction contexts in common models are bound to the executing thread and environment mechanisms. A task launched via `CompletableFuture` or a thread pool does not automatically join the caller's transaction.

Dangerous example:

~~~java
@Transactional
public void createOrder() {
    entityManager.persist(order);

    CompletableFuture.runAsync(() -> {
        // Must not assume this thread shares
        // the caller thread's transaction and EntityManager.
    });
}
~~~

If asynchronous processing is needed, design a separate transaction boundary and pass **IDs/DTOs**, never sharing a non-thread-safe managed EntityManager across threads. If special context propagation mechanisms exist, understand the environment's contract.

## 21. Handling Exceptions at the Right Transaction Owner

### 21.1. Resource-Local: Owner Must Roll Back and Close

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    performBusinessWork(em);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

In production code, since rollback itself can throw an exception, consider preserving the root cause and attaching the rollback exception as suppressed, as shown in section 4.

After a severe persistence failure, do not assume you can keep using the EntityManager and transaction as if nothing happened.

### 21.2. Container-Managed: Infrastructure Owner Handles It

~~~java
@TransactionAttribute(TransactionAttributeType.REQUIRED)
public void performBusinessWork() {
    // Focus on business logic and JPA calls.
    // Throw exceptions / mark rollback-only when needed.
}
~~~

The bean does not call `tx.rollback()` via `EntityTransaction` itself. The container applies transaction and exception rules.

### 21.3. Spring: Let the Interceptor See the Error Signal

~~~java
@Transactional
public void performBusinessWork() {
    if (invalidBusinessState) {
        throw new IllegalStateException(
            "Invalid business state"
        );
    }

    // ...
}
~~~

An unchecked exception passing through the Spring transaction interceptor normally rolls back the transaction by default. Yet if code catches and swallows the exception, Spring may not know the business operation failed.

When rollback is needed for checked exceptions or special error handling, explicitly configure `rollbackFor` or mark rollback-only using the appropriate Spring API.

### 21.4. Do Not Force Commit When Transaction Is Already Rollback-Only

Once the transaction manager marks rollback-only, you cannot turn it into a valid commit simply by calling `flush()` or changing `FlushModeType`. End the transaction with rollback and start a new unit of work if business rules require retrying.

## 22. Managing Transactions Across Architectural Layers

A common layering:

~~~text
HTTP Controller
       |
       v
Application Service / Use Case
       |
       +-- Domain logic
       |
       +-- Repository A
       |
       +-- Repository B
       |
       v
Persistence / Database
~~~

Typically:

- Controller receives input, authenticates, and returns responses.
- Application service defines **the unit of business work needing atomicity**.
- Transaction manager executes begin/commit/rollback around the service.
- Repositories join the transaction and perform persistence operations.
- Domain entities enforce internal object invariants; DB constraints protect data across all write paths.

### 22.1. One Transaction for the Whole Use Case

For example, placing an order must save the order and decrement inventory in the same DB:

~~~text
checkout()
    |
    +-- validate
    +-- create PurchaseOrder
    +-- decrease Inventory
    +-- insert OutboxEvent
    |
    +-- commit all or roll back all
~~~

If each repository commits separately, the order could be saved without decrementing inventory. Placing the transaction at the use case makes ownership clearer.

### 22.2. Transactions for Independent Operations

A batch job processing 100,000 records may not want to hold one giant transaction. In that case, split into multiple bounded units of work/chunks.

This is a trade-off between whole-batch atomicity and resources/retryability. If business rules demand all 100,000 records succeed atomically as one transaction, do not split into independently committed chunks without changing the business contract.

### 22.3. Do Not Let Repositories Decide Global Business Policy

A repository can have default transactions for standalone operations, yet when called inside an outer transaction with appropriate propagation it must join that transaction. Never force every repository to `REQUIRES_NEW` just to "save easily", as doing so can break use-case atomicity.

## 23. Testing Transaction Ownership

JPA tests can easily create the illusion of "saved" while the transaction rolls back at the end of the test.

### 23.1. Spring Test with `@Transactional`

~~~java
@SpringBootTest
@Transactional
class OrderRepositoryTest {

    @Autowired
    private EntityManager em;

    @Test
    void canPersistOrder() {
        PurchaseOrder order =
            new PurchaseOrder(
                "CUST-01",
                new BigDecimal("100000.00")
            );

        em.persist(order);
        em.flush();

        assertNotNull(order.getId());
    }
}
~~~

Many Spring tests annotated with `@Transactional` roll back by default after the test. Asserting on the ID only proves key allocation; `flush()` only synchronizes SQL inside the test transaction, not proving the record remains in the DB after the test.

### 23.2. Testing Actual Commits

To verify a service genuinely commits, organize transactions to match the test environment:

1. Invoke the service through the Spring proxy or container as in production.
2. Ensure that call opens and finishes the transaction as intended, rather than being wrapped and rolled back by an outer test transaction.
3. Open a fresh persistence context/transaction.
4. Query by identity or business key to verify the record committed.
5. Clean up test data according to your isolation strategy.

Do not use `em.find` inside the same persistence context that just called `persist` to prove commit, because JPA can return the entity from the first-level cache.

### 23.3. Testing Rollback on Failure

An integration test should prove:

- Saving an order and updating inventory share a transaction.
- Simulate an error after saving the order yet before completing the business flow.
- Verify neither the order nor the inventory update committed.
- If an outbox record is written in the same transaction, verify it did not commit either.
- If an audit intentionally uses `REQUIRES_NEW`, verify it can exist independently.

### 23.4. Testing Propagation Requires Calling Across Real Boundaries

With Spring, directly calling internal methods via `this.inner()` may not test proxy behavior properly. With EJB, calling internal methods on the same instance may also bypass container interception compared to crossing component boundaries.

Therefore, when testing transaction attributes/propagation, call through the container/framework-managed bean or use an integration test reflecting actual runtime architecture.

## 24. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Whichever EntityManager calls persist owns commit." | EntityManager does persistence work; transaction owner can be a service/container/framework. |
| "Application-managed EntityManager is always RESOURCE_LOCAL." | App-created EntityManager can be configured with JTA; lifecycle and transaction type are separate axes. |
| "Spring `@Transactional` is always JTA." | Spring can manage resource-local via `JpaTransactionManager` or JTA via `JtaTransactionManager`. |
| "Inject `@PersistenceContext` and manually call `em.close()`." | Container/framework usually owns the injected EntityManager's lifecycle. |
| "JTA EntityManager uses `em.getTransaction()`." | Wrong; use CMT or JTA `UserTransaction` in appropriate environments. |
| "A method marked `@Transactional` definitely has an active transaction." | Depends on proxy/interception, propagation, transaction manager config, and caller. |
| "Nested begin creates a nested transaction." | Resource-local JPA does not turn a second begin into a nested transaction. |
| "Child service returning an ID means it committed." | It may be participating in an uncommitted outer transaction. |
| "Flush is commit." | Flush synchronizes SQL; rollback can still discard data. |
| "CMT transactions roll back on every exception." | Depends on exception type and container/Jakarta Transactions rules. |
| "Catching an exception in an outer service guarantees commit." | Inner service may have already marked the transaction rollback-only. |
| "REQUIRES_NEW makes the whole operation more atomic." | It creates an independent transaction, risking partial commits if the outer one rolls back. |
| "JTA automatically makes emails and REST calls transactional." | Only enlisted resources supporting compatible transactions participate; external effects need dedicated strategies. |
| "Extended persistence context equals extended transaction." | A context can outlive multiple transactions; it is not one long-running transaction. |
| "Having an ID means data was saved." | IDs can be allocated before commit, or even before INSERT. |
| "Parent thread's transaction automatically works inside CompletableFuture." | Transaction contexts/EntityManagers usually do not auto-propagate across threads. |
| "Changing FlushModeType to COMMIT confirms transactions." | Flush mode is not a commit operation. |
| "Having transactions eliminates the need for UNIQUE/FK/locking." | Transaction boundaries do not replace data integrity or concurrency control. |

## 25. Process for Identifying Transaction Ownership in Real Projects

When reading JPA code and unsure who owns the transaction, follow these steps.

### Step 1: Identify the Runtime Environment

Java SE app creating EntityManagerFactory directly? Jakarta EE container? Spring Boot with Spring Data JPA? Multiple frameworks combined?

### Step 2: Check Persistence Unit and Transaction Manager

Look for `transaction-type="RESOURCE_LOCAL"` vs `"JTA"`, datasources, and the active transaction manager. In Spring, check whether `JpaTransactionManager`, `JtaTransactionManager`, or another manager is active.

### Step 3: Check How EntityManager Is Created

Does the application call `emf.createEntityManager()` and close it itself, or use `@PersistenceContext`/repository injection? Do not infer transaction mode from this alone.

### Step 4: Locate Where begin or Boundary Annotations Open

Look for:

~~~java
tx.begin();
~~~

or:

~~~java
userTransaction.begin();
~~~

or annotations:

~~~java
@TransactionAttribute(TransactionAttributeType.REQUIRED)
@Transactional
~~~

Then check which transaction attribute/propagation applies at the actual call site.

### Step 5: Trace the Outer Caller

A `REQUIRED` method may **not own a new transaction** if its caller already opened one. To find who commits, trace up to the outermost boundary or to an independently started `REQUIRES_NEW` boundary.

### Step 6: Inspect Rollback Policy

Check checked/unchecked exceptions, `rollbackFor`, `rollbackOn`, `setRollbackOnly`, catch/rethrow blocks, and swallowed exceptions.

### Step 7: Inspect Context and Threads

Is EntityManager inside the right transaction/persistence context? Is the method invoked via proxy/container? Are async threads used? Is the context synchronized or unsynchronized?

### Step 8: Correlate SQL Logs with Transaction Milestones

Do not look solely at `INSERT`/`UPDATE`. Understand which transaction they ran in, and whether it committed or rolled back. With JDBC/DB logs or tracing, match IDs/correlation IDs to avoid mixing parallel requests.

### Step 9: Verify with Integration Tests

Test real transactions against your actual DB/provider/configuration: one happy path and at least one rollback path after SQL ran. Verify state in a fresh persistence context/transaction.

### Step 10: Define Clear Ownership in Design

If nobody is responsible for ending the transaction, that is a design gap. If multiple layers each commit independently, that can be an ownership conflict. Designate one clear boundary per unit of work and have inner layers participate consistently.

## 26. Hands-on Exercises

### Exercise 1. Identifying Resource-Local Transactions

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

tx.begin();
em.persist(new PurchaseOrder("C01", new BigDecimal("10.00")));
tx.commit();
em.close();
~~~

**Question:** Who owns the transaction, who owns the EntityManager, and who decides rollback on error?

**Answer:** The application directly owns the `EntityTransaction` boundary and creates/closes EntityManager; application code must perform appropriate rollback on error. This snippet lacks try/catch/finally so it is not a safe production pattern yet.

### Exercise 2. JTA EntityManager and `getTransaction()`

~~~java
@PersistenceContext
private EntityManager em;

public void execute() {
    em.getTransaction().begin();
}
~~~

Assume a JTA persistence unit inside a container-managed EJB.

**Question:** What is wrong?

**Answer:** `getTransaction()` must not be used to manage a JTA EntityManager. In CMT, the container manages transactions via transaction attributes; in appropriate BMT, code uses `UserTransaction`, not resource-local `EntityTransaction`.

### Exercise 3. Should Repositories Commit?

~~~java
@Transactional
public void checkout() {
    orderRepository.saveOrder();
    stockRepository.reserve();
}
~~~

**Question:** If both repositories join the transaction and must succeed together, should they commit inside each method?

**Answer:** No. The use-case transaction owner should hold a shared boundary; repositories join and do not commit independently. If `reserve` fails, all DB operations in the transaction must roll back per error policy.

### Exercise 4. Inner REQUIRED Returning an ID

~~~java
@Transactional
public void outer() {
    Long id = orderService.createOrder();
    shippingService.reserve(id); // Throws RuntimeException.
}
~~~

Assume `createOrder()` has default `@Transactional` REQUIRED and the same transaction manager.

**Question:** Does the ID returned from the child service prove the order committed?

**Answer:** No. The child service joined the outer transaction. When outer rolls back, the order also rolls back if operations share the transaction.

### Exercise 5. REQUIRES_NEW and Audits

~~~java
@Transactional
public void checkout() {
    auditService.recordAttemptRequiresNew();
    createOrderAndReserve();
}
~~~

AuditService uses `REQUIRES_NEW` and commits, then `checkout` rolls back.

**Question:** Can the audit remain, and is that wrong?

**Answer:** It can remain. This is right if the audit records **an attempt was made**; it is wrong if the audit claims **checkout succeeded**. Transaction design must match the meaning of the audit record.

### Exercise 6. Checked Exceptions in Spring

~~~java
@Transactional
public void importOrders() throws IOException {
    em.persist(order);
    throw new IOException("File parse failure");
}
~~~

**Question:** Is the transaction guaranteed to roll back by default?

**Answer:** No. With Spring `@Transactional` defaults, checked exceptions like `IOException` typically do not trigger rollback unless configured. If this error must cancel the entire import, add `rollbackFor = IOException.class` or design an appropriate exception policy.

### Exercise 7. Self-Invocation

~~~java
public void first() {
    second();
}

@Transactional
public void second() {
    em.persist(order);
}
~~~

**Question:** Why might no transaction open?

**Answer:** Under normal Spring proxy AOP, `first()` calls `second()` via `this`, bypassing `second`'s transaction proxy. Invoke through a suitable bean/proxy boundary or place the transaction on the externally called method.

### Exercise 8. Extended Context

A stateful bean keeps managed entities across three input screens.

**Question:** Does that mean one DB transaction stays open the entire time the user navigates across three screens?

**Answer:** No. An extended persistence context can live across multiple transactions; synchronizing to the DB still requires an appropriate transaction. Never hold a long DB transaction just to serve a UI conversation.

### Exercise 9. Flush Before Rollback

~~~java
tx.begin();
em.persist(order);
em.flush();
tx.rollback();
~~~

**Question:** Why does `INSERT` appear in logs yet no record exists after the transaction finishes?

**Answer:** Flush sent SQL within the transaction; rollback undid its effects. Flush does not commit data.

### Exercise 10. Spring Transaction Manager

A Spring Boot application uses a resource-local persistence unit with `JpaTransactionManager`, and services use `@Transactional`.

**Question:** Is this application-managed or managed transactions?

**Answer:** At the service layer, these are **declaratively Spring-managed transactions**. The underlying JPA resource is resource-local, illustrating that "JTA vs RESOURCE_LOCAL" differs from "app code manually calling begin/commit vs framework-managed boundaries."

### Exercise 11. Async Tasks and EntityManager

A service inside transaction T1 calls `CompletableFuture.runAsync(...)` and passes EntityManager to the worker thread to update an entity.

**Question:** Should you expect the task to automatically join T1?

**Answer:** No. Transaction contexts/EntityManagers usually do not propagate to other threads, and EntityManager is not thread-safe. Design an independent async operation using IDs/DTOs and its own transaction boundary.

### Exercise 12. Choosing Where to Place the Transaction

A business flow creates an order, decrements stock, and writes an outbox row in the same DB; afterwards it must send a message via a broker.

**Question:** Should the transaction sit at repositories or the service use case? Where should message sending happen?

**Answer:** Place the transaction around the entire DB portion in the service use case so order, stock, and outbox commit/rollback together. Send messages via an outbox worker after commit, with retries/idempotency. Never send messages before commit merely because an entity has an ID.

## 27. Summary

~~~text
                      JPA APPLICATION
                             |
                Who owns the boundary?
                             |
          +------------------+------------------+
          |                  |                  |
     APPLICATION         JAKARTA EE          SPRING
     SELF-MANAGED        CONTAINER          FRAMEWORK
          |                  |                  |
   RESOURCE_LOCAL        CMT EJB /          @Transactional
   EntityTransaction     JTA interceptor    + TransactionManager
          |                  |                  |
   begin / commit        Interceptor/       Interceptor/
   rollback in code      container decides  manager decides
          |              commit             commit
          |                  |                  |
          +------------------+------------------+
                             |
                             v
                     EntityManager
                 persist/find/remove/flush
                             |
                             v
                  Transaction / Database
                             |
                        COMMIT or
                         ROLLBACK

Additionally: BMT uses UserTransaction for code-controlled JTA;
never use EntityTransaction for a JTA EntityManager.
~~~

Principles to remember:

1. **Transaction ownership is the authority to begin, commit, and roll back**, not the act of calling `persist()` or `flush()`.
2. **RESOURCE_LOCAL uses `EntityTransaction`** when the application controls JPA transactions itself; the owner must handle errors, roll back, and close application-managed EntityManagers.
3. **JTA EntityManagers are not managed via `getTransaction()`**; use container transactions or `UserTransaction` in appropriate bean-managed contexts.
4. **Container-managed transactions** use transaction attributes/interceptors to join or open transactions and handle commit outside the method body.
5. **Spring `@Transactional` manages boundaries at the framework layer**, even though underlying JPA may use RESOURCE_LOCAL or JTA; check specific propagation and transaction manager configuration.
6. **Application-managed EntityManager and application-managed transaction are not strictly synonymous.** EntityManager lifecycle and transaction demarcation are two separate axes.
7. **A child service method returning does not mean the outer transaction committed.** `REQUIRED` joins the existing transaction; `REQUIRES_NEW` creates an independent boundary to be used cautiously.
8. **Flush differs from commit; an ID differs from confirmed persistence.** Already executed SQL can still roll back.
9. **Rollback policies depend on the framework and exception type.** Understand rollback-only, checked/unchecked exceptions, proxy interception, and transaction propagation.
10. **Persistence context scope is not transaction scope in every case.** An extended context does not mean a long-running transaction.
11. **A transaction does not automatically cover side effects outside the DB**; use outbox/idempotency/saga or genuinely participating resource transactions when appropriate.
12. **Proper boundaries follow the business unit of work**, staying short enough to avoid holding locks/connections long while broad enough to protect changes that must be atomic together.
13. **Always identify the real owner through configuration and call paths**, then verify with integration tests against real transactions and databases.

When you accurately understand who owns transactions in applications and managed environments, JPA code becomes far easier to control: entities and repositories focus on persistence, services focus on business logic, and the transaction owner takes responsibility for consistently confirming or aborting the entire unit of work.
