# Local Transactions and JTA Transactions in JPA Architecture

## 1. Why does JPA need transactions?

When an application interacts with a relational database through **Jakarta Persistence (JPA)**, a business task often consists of multiple operations: creating records, updating related entities, checking conditions, and finally confirming the outcome. A **transaction** defines the boundary within which data operations must complete together or be discarded together.

For example, a system writes an order and its order line items. If saving the line items fails, the application does not want to leave behind an incomplete order. Two `persist()` calls can sit inside **the same transaction**, and all changes are confirmed only when the transaction `commit` succeeds.

The properties commonly used to explain transactions are **ACID**:

- **Atomicity:** all work in the transaction is committed or rolled back.
- **Consistency:** the transaction moves data from one valid state to another, according to enforced constraints and rules.
- **Isolation:** concurrent transactions see one another's changes according to the isolation level applied by the database.
- **Durability:** once committed successfully, changes are durably recorded according to the DBMS's guarantees.

JPA does not replace database transactions. The JPA provider (e.g., Hibernate ORM, EclipseLink) manages entities and turns changes into SQL; the transaction determines when that SQL is confirmed or discarded.

There are two main transaction management approaches when using JPA:

1. **Resource-local transactions:** the application controls transactions via `EntityTransaction` obtained from `EntityManager`.
2. **JTA / Jakarta Transactions:** a **transaction manager** coordinates the transaction; the JPA `EntityManager` participates in that transaction.

This is a choice about **who manages transaction boundaries**, not two different querying styles. JPA operations such as `persist()`, `find()`, `remove()`, and JPQL remain familiar in both models.

## 2. Where transactions sit in JPA architecture

```text
                       Business code / Service
                                |
                  +-------------+-------------+
                  |                           |
           RESOURCE_LOCAL                    JTA
                  |                           |
      EntityTransaction.begin()    Container / JTA Transaction Manager
      EntityTransaction.commit()     @Transactional / EJB / UserTransaction
                  |                           |
                  +-------------+-------------+
                                |
                           EntityManager
                                |
                        Persistence Context
                                |
                          JPA Provider
                                |
                       JDBC / DataSource
                                |
                          RDBMS / SQL
```

To read the diagram accurately, distinguish three concepts:

- **`EntityManager`** is the entity manipulation API; it is associated with a **persistence context** that manages entities in the `managed` state.
- **Persistence context** tracks entity state and determines what needs to be synchronized to the database. It **is not synonymous with a transaction**. A persistence context can exist outside SQL execution or, depending on the management model, have a lifetime different from transaction boundaries.
- **Transaction** wraps a unit of work that can be committed or rolled back. In resource-local mode, the application uses `EntityTransaction`; in JTA, the runtime environment's transaction manager coordinates it.

**Flush is not commit.** When JPA executes `flush()`, the provider pushes pending changes as SQL statements within the appropriate transaction; the transaction can still roll back. Conversely, commit typically triggers synchronization of unflushed changes before the transaction completes. The provider may emit SQL earlier than commit due to key generation strategies, flush mode, or query needs.

## 3. Local transactions: `RESOURCE_LOCAL`

### 3.1. Concept and scope

A **resource-local transaction** is a transaction tied to the database resource used by `EntityManager`. The application directly starts, commits, or rolls back the transaction via `jakarta.persistence.EntityTransaction`:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

tx.begin();
// em.persist(...); em.find(...); em.remove(...);
tx.commit();
```

Operations execute within that resource-local transaction; transaction coordination belongs to application code. This model is common in:

- **Java SE** applications using JPA directly without a Jakarta EE container managing JTA.
- Small batch programs, CLI tools, or exercises working against a single database.
- Systems intentionally managing transactions at the infrastructure or repository layer rather than through a JTA transaction manager.

Even though called *local*, the transaction still carries full database commit/rollback semantics. Its main limitation is that **JPA resource-local does not automatically coordinate an atomic transaction across multiple independent resources** such as two databases or a database paired with a message broker.

### 3.2. Persistence unit configuration

In `src/main/resources/META-INF/persistence.xml`, specify `transaction-type="RESOURCE_LOCAL"`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="ordersLocalPU"
                      transaction-type="RESOURCE_LOCAL">
        <class>com.example.Invoice</class>
        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:orders;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

The example uses in-memory H2 for illustration. The project must include **Jakarta Persistence API**, a compatible **JPA provider**, and the **H2 JDBC driver**. The `drop-and-create` property drops/recreates the schema and is therefore suited only for exercises or test environments; real systems should use proper schema migration workflows.

`EntityManagerFactory` is initialized from the persistence unit and can be shared across the application:

```java
EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("ordersLocalPU");
```

`Persistence.createEntityManagerFactory()` **bootstraps** JPA; it does not start a transaction. A transaction begins when `EntityTransaction.begin()` is called on an `EntityManager` created from the factory.

### 3.3. Example: two records in the same transaction

Entity used in the examples:

```java
package com.example;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "invoices")
public class Invoice {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String customer;

    @Column(nullable = false)
    private BigDecimal amount;

    protected Invoice() {
        // JPA requires a no-argument constructor.
    }

    public Invoice(String customer, BigDecimal amount) {
        this.customer = customer;
        this.amount = amount;
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getAmount() {
        return amount;
    }
}
```

A Java SE application safely working with `EntityManager` and `EntityTransaction`:

```java
package com.example;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;
import java.math.BigDecimal;

public class LocalTransactionDemo {
    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("ordersLocalPU");

        try {
            EntityManager em = emf.createEntityManager();

            try {
                EntityTransaction tx = em.getTransaction();

                try {
                    tx.begin();

                    em.persist(new Invoice(
                            "Customer A", new BigDecimal("120000")));
                    em.persist(new Invoice(
                            "Customer B", new BigDecimal("85000")));

                    // Both records belong to the same transaction.
                    tx.commit();
                } catch (RuntimeException ex) {
                    if (tx.isActive()) {
                        tx.rollback();
                    }
                    throw ex;
                }
            } finally {
                em.close();
            }
        } finally {
            emf.close();
        }
    }
}
```

Execution flow:

1. `Persistence` creates an `EntityManagerFactory` from `ordersLocalPU`.
2. The factory creates an `EntityManager` with its own persistence context.
3. `em.getTransaction().begin()` starts the local transaction.
4. Two `persist()` calls place the entities into the persistence context; the provider may emit SQL at `persist`, `flush`, or `commit` depending on the key generation strategy and specific situation.
5. If `commit()` succeeds, both records are confirmed. If an error prevents the transaction from completing, the application rolls back the active transaction.
6. `em.close()` ends the entity manager; `emf.close()` closes the factory on application shutdown.

**Do not create an `EntityManagerFactory` per operation**: the factory is typically expensive to initialize and is reused. Conversely, an `EntityManager` must not be used arbitrarily concurrently from multiple threads and usually serves a single unit of work.

### 3.4. On failure: rollback and entity state

Suppose the two `persist()` calls above ran, but the transaction later failed. SQL statements may already have been sent to the database, yet **rollback discards uncommitted changes** according to database transaction guarantees. Do not infer that because an ID was generated or `flush()` ran, the transaction is complete.

After a rollback, the state of objects in the persistence context may no longer accurately reflect the database, especially when multiple entities were modified. The simple, safe practice with resource-local is to **close the entity manager of the failed unit of work** and use a fresh entity manager for the next attempt.

### 3.5. Transactions and read operations

Not every `find()` call or read query forces Java SE code to open a transaction the same way write operations do. However, reading outside a transaction can produce results affected by autocommit, isolation level, and provider/database behavior; a sequence of multiple reads requiring a consistent data snapshot should still use an explicit transaction.

In practical examples, an easy rule to follow is that **every write operation runs inside a transaction**, while multi-step read scenarios should be evaluated for data consistency requirements.

## 4. JTA transactions: `JTA`

### 4.1. What does JTA manage?

**JTA (Jakarta Transactions)** provides APIs and transaction management mechanisms at the application/container level. Instead of each repository opening and closing transactions itself, a **transaction manager** defines boundaries and allows multiple components to participate in the same transaction.

With JPA, a persistence unit configured as `JTA` provides entity managers that operate inside transactions managed outside `EntityTransaction`. The JPA provider enlists in the transaction to synchronize changes when that transaction completes.

```text
HTTP request / EJB invocation / service method
                |
                v
  Container starts or joins JTA transaction
                |
       +--------+--------+
       |                 |
  Service A          Service B
       |                 |
  EntityManager      EntityManager
       |                 |
       +--------+--------+
                |
          JTA transaction
                |
      Transaction Manager
                |
      DataSource(s) / DB(s)
                |
           commit / rollback
```

JTA typically appears in **Jakarta EE application servers**. Spring can also manage transactions for services, yet Spring's `@Transactional` annotation does not automatically mean JTA: Spring can use a local transaction manager (`JpaTransactionManager`) or a JTA transaction manager, depending on configuration.

**JTA does not automatically require multiple databases.** It can coordinate a transaction involving only a single resource. When multiple eligible resources (such as XA resources) participate together, the transaction manager can coordinate a distributed commit using an appropriate protocol, commonly **two-phase commit (2PC)**. This depends on resource capabilities, drivers, data sources, and container configuration; merely setting `transaction-type="JTA"` does not guarantee arbitrary resources all roll back together.

### 4.2. Configuring a JTA persistence unit

A persistence unit managed by a Jakarta EE container can declare:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="ordersJtaPU"
                      transaction-type="JTA">
        <jta-data-source>java:comp/env/jdbc/OrdersDS</jta-data-source>
        <class>com.example.Invoice</class>
    </persistence-unit>
</persistence>
```

Here:

- `transaction-type="JTA"` specifies that transactions are managed via JTA.
- `<jta-data-source>` references a **DataSource** configured by the container that can participate in JTA transactions. The name `java:comp/env/jdbc/OrdersDS` is an illustrative JNDI name; the real environment must map and supply the corresponding data source.
- Connection pool settings, database credentials, and XA capabilities are usually managed by the server/container rather than embedding JDBC properties directly in the persistence unit.

JTA is not available out of the box in every plain Java SE application. If you want JTA in Java SE, the application must add and integrate an appropriate transaction manager.

### 4.3. Example: Jakarta EE controlling a service's transaction

In Jakarta EE with Enterprise Beans support, a `@Stateless` session bean uses container-managed transactions by default. `REQUIRED` can be declared explicitly:

```java
package com.example;

import jakarta.ejb.Stateless;
import jakarta.ejb.TransactionAttribute;
import jakarta.ejb.TransactionAttributeType;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.math.BigDecimal;

@Stateless
public class InvoiceService {
    @PersistenceContext(unitName = "ordersJtaPU")
    private EntityManager em;

    @TransactionAttribute(TransactionAttributeType.REQUIRED)
    public void createPair() {
        em.persist(new Invoice(
                "Customer A", new BigDecimal("120000")));

        em.persist(new Invoice(
                "Customer B", new BigDecimal("85000")));
    }
}
```

When a client calls `createPair()` **through the container's management mechanism**:

1. If no transaction is active, the container starts a new JTA transaction before calling the method because of the `REQUIRED` attribute.
2. The entity manager supplied via `@PersistenceContext` joins the call's transaction.
3. Changes are synchronized and the transaction commits when the method completes normally.
4. If an error causes rollback (for instance, an unchecked system exception per default EJB rules), the container marks or performs rollback for the transaction.

Inside this service method, **do not call `em.getTransaction().begin()`, `commit()`, or `em.close()`**. The entity manager is container-managed and transaction boundaries are not controlled via `EntityTransaction`.

Another option in Jakarta EE is using CDI with `jakarta.transaction.Transactional` so a transaction interceptor manages boundaries:

```java
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;

@ApplicationScoped
public class InvoiceApplicationService {
    @PersistenceContext(unitName = "ordersJtaPU")
    private EntityManager em;

    @Transactional(Transactional.TxType.REQUIRED)
    public void save(Invoice invoice) {
        em.persist(invoice);
    }
}
```

This `@Transactional` mechanism requires runtime support for the Jakarta Transactions interceptor, and the method must be invoked through a container-managed object. Do not instantiate the service with `new` and expect the interceptor to run automatically.

### 4.4. Transaction propagation across business layers

In JTA, a transaction can **propagate** across multiple service/repository calls managed in the same context. For example, `checkout()` calls a service saving an order and a service updating inventory:

```text
CheckoutService.checkout()  [JTA transaction REQUIRED]
    |
    +-- OrderService.createOrder()
    |       +-- em.persist(order)
    |
    +-- InventoryService.decreaseStock()
            +-- em.find(stock)
            +-- stock.decrease(quantity)
    |
    +-- Success: commits both order and inventory changes
    +-- Failure: rolls back operations that participated in the transaction
```

Crucial condition: those operations **must actually participate in the same transaction**; merely placing multiple `@Transactional` annotations or multiple `EntityManager` instances in an application does not guarantee this if transaction modes, proxies/interceptors, or resource configurations are misaligned.

In Jakarta Transactions, common transaction types include:

| `TxType` with `jakarta.transaction.Transactional` | Meaning |
|---|---|
| `REQUIRED` | Joins an existing transaction; if none exists, starts a new one. |
| `REQUIRES_NEW` | Suspends the current transaction (if any), creates a new transaction for the method, then resumes the prior transaction. |
| `MANDATORY` | Requires an existing transaction; throws an error if none exists. |
| `SUPPORTS` | Joins a transaction if present; runs without a transaction if none exists. |
| `NOT_SUPPORTED` | Runs without a transaction; suspends the current transaction if one exists. |
| `NEVER` | Runs only when no transaction is present; throws an error if a current transaction exists. |

Similar names also appear in EJB transaction attributes and Spring transaction propagation, yet the annotations, defaults, and rollback rules **are not identical**. When using a specific framework, read the semantics of that framework itself.

### 4.5. Rollback rules in JTA

The transaction manager does not guess which business errors require rollback on its own. Depending on the API:

- With **`jakarta.transaction.Transactional`**, by default `RuntimeException` and subclasses mark rollback; checked exceptions do not trigger rollback automatically unless configured with `rollbackOn` or explicitly marked for rollback via an appropriate API.
- With **EJB container-managed transactions**, system exceptions normally trigger rollback; application exceptions follow `@ApplicationException` rules and its `rollback` attribute.
- To abort a transaction for a business condition not represented by an appropriate exception, the application can use a container-provided API to **mark the transaction rollback-only**, such as `EJBContext.setRollbackOnly()` in EJB or `TransactionSynchronizationRegistry.setRollbackOnly()` in corresponding environments.

Do not blend rollback rules across EJB, Jakarta Transactions interceptors, and Spring into a single assumed default.

## 5. Comparing `RESOURCE_LOCAL` and `JTA`

| Criterion | Resource-local | JTA |
|---|---|---|
| Who decides start/end? | Application code calls `EntityTransaction.begin()/commit()/rollback()`. | Transaction manager; boundaries usually declared via interceptor/EJB or JTA API. |
| JPA configuration | `transaction-type="RESOURCE_LOCAL"`. | `transaction-type="JTA"`. |
| Transaction API at JPA layer | `em.getTransaction()`. | Not managed via `em.getTransaction()`. |
| Common environments | Java SE, small batch jobs, standalone tools, apps preferring manual transaction control. | Jakarta EE, systems integrating a JTA transaction manager. |
| EntityManager | Usually created by app via `emf.createEntityManager()` and closed manually. | Usually provided by container via `@PersistenceContext` with container-managed lifecycle. |
| Resource scope | Typically one data resource tied to the entity manager. | Capable of coordinating multiple compatible resources if properly configured. |
| Structuring business boundaries | Place `try/catch` and `begin/commit/rollback` at the unit of work. | Place transaction boundaries at service/container; supports transaction propagation. |
| Operational complexity | Less infrastructure, though code must manage transactions and resources. | Requires transaction manager infrastructure and accurate data source/enlistment setup. |
| Suitable choice | Simple tasks against a single database with explicit lifecycle control. | Multiple services/components participating in one transaction or needing container-coordinated transactions. |

**There is no rule that "using Spring means JTA".** Spring Data JPA/Spring Framework can open transactions using `JpaTransactionManager` for a single persistence unit/database. Only when a corresponding JTA transaction manager is configured is that transaction coordinated by JTA. Conversely, a Jakarta EE application server can provide JTA even when business code never calls any JTA API directly.

## 6. How does the persistence context relate to transactions?

Because these two concepts are easily conflated, it helps to examine how persistence contexts and transactions differ under both mechanisms.

### 6.1. Resource-local and application-managed entity manager

With an application-created `EntityManager` from `EntityManagerFactory`:

```text
em = emf.createEntityManager()
|
+-- em's persistence context begins existing
|
+-- tx.begin()
|     +-- persist/find/modify entities
|     +-- flush (may happen at appropriate points)
+-- tx.commit()
|
+-- Can start another transaction while em remains open
|
+-- em.close() -> ends persistence context
```

One `EntityManager` can survive across multiple transactions. Even so, to keep resource and error handling simple, many applications use **one entity manager per unit of work**. Each separate entity manager typically has a separate persistence context.

### 6.2. JTA and transaction-scoped persistence context

In Jakarta EE, `@PersistenceContext` defaults to providing a **transaction-scoped persistence context**. The context attaches to the active JTA transaction, container-managed components can collaborate within the same transaction, and the context ends according to the transaction lifecycle.

```text
Container starts JTA transaction T1
    |
    +-- Service A uses EntityManager / persistence context participating in T1
    |
    +-- Service B joins T1, working with persistence context per JPA rules
    |
Container commits or rolls back T1
    |
Transaction-scoped persistence context ends
```

JPA also supports **extended persistence contexts** in suitable container-managed models, such as stateful session beans. An extended context can live across multiple transactions; this is a persistence context lifecycle choice, **not a single transaction spanning multiple requests**. Careful design is needed to avoid holding too many managed entities and stale data for too long.

There is also an **unsynchronized persistence context** (in supporting environments/APIs) that does not automatically join an active transaction merely because one is running. To synchronize changes into a JTA transaction, the application may need to call `em.joinTransaction()`. With standard synchronized transaction-scoped persistence contexts, the container/provider normally handles enlistment automatically without manual calls.

### 6.3. When does SQL actually execute?

Consider the snippet:

```java
em.persist(new Invoice("Customer C", new BigDecimal("95000")));
em.flush();
// A business error occurs in the next step.
// The transaction is rolled back.
```

After `flush()`, the `INSERT` statement may already have executed and the database may already have allocated an ID, yet rollback cancels the effect of the uncommitted transaction. `flush` does not replace `commit` and does not guarantee the transaction will succeed in committing; constraint or other errors can still arise.

Even without calling `flush()`, the provider can auto-flush before a query or at commit depending on the flush mode. Transaction analysis must rely on **commit/rollback boundaries**, not on the number of `persist()` calls or when SQL logs appear.

## 7. Common misconceptions and implementation mistakes

### 7.1. Calling `getTransaction()` on a JTA EntityManager

```java
// Invalid for a JTA entity manager:
EntityTransaction tx = em.getTransaction();
tx.begin();
```

`getTransaction()` is only for resource-local entity managers. Calling it on a JTA entity manager causes an `IllegalStateException` per the API contract. Let the container/JTA manager coordinate transactions or use the JTA API appropriate for the environment.

### 7.2. Forgetting rollback when using resource-local

```java
tx.begin();
em.persist(entity);
tx.commit();
```

The snippet lacks exception handling. If the write operation or `commit()` fails, the transaction may remain active or in a state requiring cleanup. Wrap with `try/catch`, check `tx.isActive()` then roll back, and close `EntityManager` in `finally` as shown in section 3.

### 7.3. Closing a container-managed EntityManager

In Jakarta EE, `@PersistenceContext` typically injects a container-managed entity manager. Do not call `em.close()` on that object yourself; its lifecycle and transaction participation are handled by the container. Conversely, for an entity manager created by Java SE code itself, the application is responsible for closing it.

### 7.4. Sharing one EntityManager across multiple threads

`EntityManagerFactory` can be shared within an application. **`EntityManager` is not guaranteed thread-safe**, so do not use a single instance as a shared singleton across concurrent requests. Containers typically supply references/proxies so calls use the properly scoped context.

### 7.5. Mistaking a JTA transaction for all external systems

JTA can coordinate multiple properly enlisted resources, but **it does not automatically make REST/HTTP calls to external services rollbackable**. If a database transaction commits and an external service fails, patterns such as outbox, idempotency, or saga must be designed according to business requirements.

With two databases, you must verify XA capabilities, transaction manager, datasource configuration, and enlistment. Two independent JDBC connections created arbitrarily do not naturally fall under a single distributed transaction just because the application uses JPA.

### 7.6. Confusing JPA entity lifecycle with transaction lifecycle

After a rollback, a Java object may still hold new values even though database changes were discarded. Similarly, an entity becoming `detached` when the persistence context closes does not mean the database rolled back. The two lifecycles are related, not identical.

### 7.7. Assuming transactions alone solve data contention

Both `RESOURCE_LOCAL` and JTA depend on database isolation levels and locking capabilities. For example, two transactions concurrently reading a balance or inventory count can cause a **lost update** without concurrency control. JPA measures can include `@Version` for **optimistic locking** or `LockModeType.PESSIMISTIC_WRITE` when appropriate; they solve concurrency problems and do not substitute for choosing a transaction manager.

### 7.8. Using overly long transactions

A long transaction holds locks, connections, and resources longer than necessary, increasing the risk of lock contention or timeouts. Place transaction boundaries around the **business unit needing atomicity**, avoiding keeping transactions open during user input or unnecessary network calls.

## 8. Choosing a mechanism and structuring application layers

A practical guide:

- **Java SE application working with one database:** `RESOURCE_LOCAL` is usually sufficient and easy to understand. Centralize transaction begin/commit/rollback in services or a unit-of-work coordinator so individual repositories do not commit independently.
- **Jakarta EE application with multiple beans/services sharing a transaction:** `JTA` and container-managed transactions are usually more natural. Use `@TransactionAttribute` or `jakarta.transaction.Transactional` according to component type.
- **Spring application using JPA:** identify the actual transaction manager (`JpaTransactionManager` vs `JtaTransactionManager`) rather than guessing from `@Transactional`. With a single database, a local transaction manager may be sensible; multiple resources require evaluating infrastructure and consistency guarantees.
- **Multiple databases/resources requiring atomic commit:** evaluate JTA, XA, and support across all involved resources, weighing overhead, timeouts, and distributed failure modes.

For example, with two repositories, if each uses resource-local and commits before returning:

```text
CheckoutService
  +-- orderRepository.saveAndCommit()  -> commit succeeds
  +-- stockRepository.saveAndCommit()  -> fails
```

There is no way to roll back the already-committed operation in the first repository as part of a single transaction. To achieve atomicity within **the same database**, a shared transaction must wrap both operations (either resource-local coordinated by the service or framework-managed). When using JTA across multiple resources, those resources must also enlist in the same transaction and be configured properly.

## 9. Self-check questions

**1. Does `RESOURCE_LOCAL` mean JPA does not use database transactions?**  
No. It still uses the database resource's transaction; the difference is that the application directly calls `EntityTransaction` to start and end it.

**2. Can `em.getTransaction().commit()` be called on an entity manager injected via `@PersistenceContext` in JTA?**  
No. For a JTA entity manager, transaction boundaries are managed by the container/JTA manager; `getTransaction()` is not meant for this case.

**3. Are two service methods both annotated `@Transactional` guaranteed to share the same transaction?**  
You cannot conclude that from the annotation alone. You must check whether it is Jakarta Transactions or Spring's annotation, propagation type, proxy/interceptor invocation, manager configuration, and resource enlistment.

**4. If `flush()` has already run, does rollback still take effect?**  
Yes. Flush synchronizes SQL but has not committed the transaction; the database can still roll back unconfirmed changes.

**5. Does using JTA always require XA configuration?**  
Not every JTA transaction requires XA or 2PC, especially with a single resource. However, when atomic commit across multiple resources is needed, distributed transaction participation and proper configuration must be verified.

**6. Can an entity continue to be modified after a transaction ends?**  
It depends on whether the entity remains `managed` in a persistence context or has become `detached`. With a container transaction-scoped persistence context, the context usually ends with the transaction; subsequent object edits are not automatically tracked by JPA. With an open application-managed entity manager, the context may survive across multiple transactions, though state and resource consistency must be managed carefully.

## 10. Remembering the relationships in JPA architecture

- **The JPA provider and `EntityManager`** manage entities, the persistence context, SQL generation, and change synchronization.
- **RESOURCE_LOCAL** puts transaction control in application code via `EntityTransaction`.
- **JTA** puts transaction control in a transaction manager and can support multiple components participating in one transaction.
- **`commit` and `rollback`** decide the fate of the transaction; **`flush`** only synchronizes changes and never replaces commit.
- **One transaction per atomic unit of work**, together with proper entity manager lifecycles, service boundaries, and resource configuration, forms the basis for reliable persistence in JPA applications.
