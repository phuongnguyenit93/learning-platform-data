# Distinguishing Application-Managed and Container-Managed Mechanisms in JPA

When using **Jakarta Persistence (JPA)**, Java code needs to know more than just how to save an object with `persist()` or read one with `find()`. The application must also determine **who creates and manages `EntityManager`, who decides the lifetime of the persistence context, and who opens and ends transactions**. These architectural decisions directly shape data access layer design, error handling, and resource management.

The two commonly discussed approaches are:

- **Application-managed**: application code explicitly creates `EntityManager` from `EntityManagerFactory`, holds the reference, and closes it when the work is finished.
- **Container-managed**: a runtime environment supporting Jakarta Persistence, typically a **Jakarta EE container**, supplies `EntityManager` to application components and manages the persistence context according to defined rules.

This distinction primarily concerns **lifecycle ownership of `EntityManager` and the persistence context**. It relates to transactions, yet **it is not synonymous** with the two transaction types `RESOURCE_LOCAL` and JTA. To avoid confusion, each aspect must be examined separately.

## 1. Reviewing the components in JPA architecture

| Component | Meaning | Key characteristics |
| --- | --- | --- |
| `Entity` | Domain object mapped to relational data. | For example `Customer`, `Invoice`, `Order`. |
| `EntityManagerFactory` | Factory creating `EntityManager` instances for a persistence unit. | Typically relatively expensive to initialize, reused; safe for concurrent use per the API contract. |
| `EntityManager` | API for working with entities: `persist`, `find`, `merge`, `remove`, `createQuery`, etc. | Not safe to share arbitrarily across multiple threads. |
| **Persistence context** | Set of managed entities with identity and change-tracking mechanisms. | An entity of the same type and identifier usually corresponds to one managed object in the same context. |
| **Transaction** | Scope of work committed or rolled back at the database. | Can be managed by `EntityTransaction`, JTA, or a framework transaction layer. |
| **Persistence unit** | Configuration of entity set, provider, data source, and transaction strategy. | Identified by name, such as `shopPU`. |

High-level relationship among components:

```text
Java application
    |
    | uses EntityManager
    v
EntityManager  ----->  Persistence context
    |                       |
    |                       +-- Customer#10 (managed)
    |                       +-- Order#25    (managed)
    |
    +-- ORM provider (e.g., Hibernate)
              |
              v
         JDBC / DataSource
              |
              v
       Relational database

EntityManagerFactory creates EntityManager.
Transaction governs when changes are committed/rolled back.
```

A *persistence context* is not a JDBC connection. It manages object state and may use database resources at appropriate times. **`flush()` synchronizes pending changes to the database, while `commit()` ends the transaction successfully**; the two operations do not share the same meaning.

## 2. Application-managed mechanism

### 2.1. Who controls the lifecycle?

With this approach, application code directly calls `EntityManagerFactory.createEntityManager()` and receives a concrete `EntityManager`. The application is responsible for:

1. Creating or obtaining `EntityManagerFactory` during startup of the appropriate component.
2. Creating an `EntityManager` when starting a unit of work.
3. Using `EntityManager` to read, create, modify, or delete entities.
4. Ensuring transactions are handled properly according to the persistence unit type.
5. Calling `close()` on `EntityManager` whether the work succeeds or fails.
6. Closing `EntityManagerFactory` when the application or owning component shuts down.

In a simple Java SE application, this is the common usage pattern:

```text
Application startup
    |
    +-- Persistence.createEntityManagerFactory("shopLocalPU")
              |
              +-- createEntityManager()  [start work A]
              |       |
              |       +-- begin()
              |       +-- persist/find/update...
              |       +-- commit() or rollback()
              |       +-- close()
              |
              +-- createEntityManager()  [start work B]
              |       +-- ...
              |       +-- close()
              |
              +-- close()               [on application shutdown]
```

Usually, each request or unit of work needs its own `EntityManager`. You should not create a single `EntityManager` shared across many requests or threads: JPA does not guarantee `EntityManager` is safe for concurrent access.

### 2.2. Complete example with `RESOURCE_LOCAL` transactions

Suppose an application manages customers and has the entity:

```java
package com.example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    protected Customer() {
        // JPA requires a no-argument constructor with appropriate visibility.
    }

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

If using PostgreSQL, the database might have the table:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);
```

An illustrative `persistence.xml` for a **`RESOURCE_LOCAL` persistence unit** (placed at `META-INF/persistence.xml`) looks like this:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="shopLocalPU"
                      transaction-type="RESOURCE_LOCAL">
        <class>com.example.domain.Customer</class>
        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.postgresql.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:postgresql://localhost:5432/shop"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="shop_app"/>
        </properties>
    </persistence-unit>
</persistence>
```

This is an illustrative configuration: a compatible JDBC driver, JPA provider, and credentials for the deployment environment are required. Passwords should be supplied via secure configuration outside source code. Declaring a provider or additional properties may be necessary depending on the runtime environment.

For the unit of work creating a customer, the application directly manages `EntityManager` and `EntityTransaction`:

```java
package com.example.persistence;

import com.example.domain.Customer;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public final class CustomerWriter {
    private final EntityManagerFactory entityManagerFactory;

    public CustomerWriter(EntityManagerFactory entityManagerFactory) {
        this.entityManagerFactory = entityManagerFactory;
    }

    public void createCustomer(String name) {
        EntityManager entityManager =
                entityManagerFactory.createEntityManager();

        try {
            EntityTransaction transaction = entityManager.getTransaction();

            try {
                transaction.begin();
                entityManager.persist(new Customer(name));
                transaction.commit();
            } catch (RuntimeException exception) {
                if (transaction.isActive()) {
                    transaction.rollback();
                }
                throw exception;
            }
        } finally {
            entityManager.close();
        }
    }
}
```

At application startup/shutdown, the code owning the factory can be written as:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

EntityManagerFactory factory =
        Persistence.createEntityManagerFactory("shopLocalPU");

try {
    new CustomerWriter(factory).createCustomer("Lan");
} finally {
    factory.close();
}
```

The example above uses `jakarta.persistence.*` from modern Jakarta Persistence. Real applications may integrate transaction handling, DataSource configuration, logging, and lifecycle management in a separate framework or infrastructure layer.

**Why must `EntityManager` be closed?** Closing ends the application-owned persistence context and releases associated resources. Omitting it can retain resources unnecessarily and make entity lifecycles hard to control. `EntityManagerFactory` is typically kept alive longer and reused across many units of work.

### 2.3. How long does the context live?

With an application-managed `EntityManager`, the persistence context ordinarily lives alongside the `EntityManager` until it is closed. Calling `commit()` on a transaction **does not automatically close** an application-created `EntityManager`.

```text
EntityManager:       |------------- open -------------------| close
Transaction A:        | begin -> commit |
Transaction B:                           | begin -> commit |
Persistence context: may continue holding managed entities across EntityManager lifetime
```

Therefore, in long-running tasks or workloads processing many records, the application must consider context lifetime, memory used by managed entities, and when to call `clear()`/`detach()` if needed. A context spanning multiple transactions differs from creating a new `EntityManager` per transaction.

## 3. Container-managed mechanism

### 3.1. What is the container responsible for?

In a **Jakarta EE** environment with Jakarta Persistence support, an application component can declare that it needs an `EntityManager` via `@PersistenceContext`. The container supplies an appropriate reference and manages the underlying persistence contexts.

When using a **transaction-scoped** persistence context (the default), the container typically associates a persistence context with the active JTA transaction. Across calls within the same transaction, persistence operations can share the same context. When the transaction ends, that transaction's context ends and the corresponding entities are no longer managed by that context.

```text
Jakarta EE container
    |
    +-- Manages transactions (JTA)
    +-- Supplies EntityManager via @PersistenceContext
    +-- Binds persistence context to transaction when appropriate
    +-- Completes/releases context per defined lifecycle
    |
    v
@Stateless CustomerService
    |
    +-- entityManager.persist(customer)
    |
    v
ORM provider -> DataSource -> Database
```

Application components **must not call `close()`** on a container-managed `EntityManager`. The resources and context are managed by the container; attempting to close a container-supplied object misuses the lifecycle API.

### 3.2. Example with Jakarta EE and `@PersistenceContext`

Suppose a persistence unit is declared to use JTA and an environment-supplied data source:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="shopJtaPU" transaction-type="JTA">
        <jta-data-source>java:comp/env/jdbc/ShopDS</jta-data-source>
        <class>com.example.domain.Customer</class>
    </persistence-unit>
</persistence>
```

The name `java:comp/env/jdbc/ShopDS` merely illustrates a preconfigured DataSource; declaration and JNDI names depend on the Jakarta EE server. In business code, a session bean can use:

```java
package com.example.service;

import com.example.domain.Customer;
import jakarta.ejb.Stateless;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

@Stateless
public class CustomerService {

    @PersistenceContext(unitName = "shopJtaPU")
    private EntityManager entityManager;

    public void createCustomer(String name) {
        entityManager.persist(new Customer(name));
    }
}
```

With an EJB `@Stateless` bean, business methods use **container-managed transactions** by default, with a default transaction attribute equivalent to `REQUIRED` unless configured otherwise. When `createCustomer()` is invoked through the EJB container:

1. The container joins an existing transaction or starts a new one according to the transaction attribute.
2. The `EntityManager` supplied via `@PersistenceContext` operates within the appropriate transactional context.
3. `persist()` moves the new object into the managed state; actual insert SQL executes according to flush behavior and key generation strategy.
4. When the method finishes normally, the container-initiated transaction commits; if an error requires rollback, the container handles it per EJB transaction rules.

There is no `entityManager.getTransaction().begin()`, `commit()`, or `entityManager.close()` in the method. **That is the result of delegating those responsibilities to the environment**, not a guarantee that every persistence operation is automatically safe if transactions are misdesigned. If a method is invoked outside a transaction with no suitable transaction present, write operations may be rejected or fail to synchronize as expected.

### 3.3. Transaction-scoped and extended persistence contexts

Container-managed does not mean only one persistence context lifetime. Jakarta Persistence distinguishes two main forms:

| Type | Declaration | Lifecycle | Typical use case |
| --- | --- | --- | --- |
| **Transaction-scoped** | `@PersistenceContext(type = PersistenceContextType.TRANSACTION)`; this is the default | Context is bound to the JTA transaction and ends with the transaction. | Independent business requests, stateless services. |
| **Extended** | `@PersistenceContext(type = PersistenceContextType.EXTENDED)` | Context persists alongside a component permitted to own an extended context, typically a stateful session bean; may span multiple transactions. | Multi-step conversational workflows needing to keep entities managed. |

For example, a stateful session bean can declare:

```java
import jakarta.ejb.Stateful;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@Stateful
public class DraftOrderWorkflow {
    @PersistenceContext(
        unitName = "shopJtaPU",
        type = PersistenceContextType.EXTENDED
    )
    private EntityManager entityManager;

    // Workflow methods using the extended context.
}
```

An extended persistence context must be used deliberately because it retains managed entities across multiple steps, risking high memory consumption, stale state, or update conflicts. It **does not make a single transaction span multiple requests**: transactions still have their own start and end points. Changes are synchronized only when the context joins an appropriate transaction per JPA rules.

## 4. Comparison table of the two mechanisms

| Criterion | Application-managed | Container-managed (Jakarta EE) |
| --- | --- | --- |
| Obtaining `EntityManager` | Code calls `entityManagerFactory.createEntityManager()`. | Container provides it via `@PersistenceContext`. |
| Who owns the lifecycle? | Application. | Container. |
| Closing `EntityManager` | Application calls `close()` at the right time. | Application does not close the container-supplied object. |
| Persistence context | Usually lives with the application-created `EntityManager`. | Usually transaction-scoped; extended type also exists. |
| Common configuration | Java SE; `RESOURCE_LOCAL` or intentional JTA cases. | Jakarta EE using JTA and environment-managed DataSource. |
| Transaction control | With `RESOURCE_LOCAL`, uses `EntityTransaction`; with JTA, uses the appropriate JTA mechanism. | Typically integrates container-managed JTA transactions, definable via EJB transaction attributes. |
| Business code | More boilerplate around resource allocation/release. | More focused on business operations. |
| Risks if misused | Forgetting to close `EntityManager`, sharing across threads, forgetting rollback. | Misunderstanding context lifecycle, calling inappropriate transaction/close APIs, misjudging transaction boundaries. |
| Common choice | Standalone Java SE programs, CLI tasks, or apps needing explicit control. | Services running inside a Jakarta EE container. |

Note that the rows in this table describe **entity management modes** and common combinations, not a strict rule forcing every application-managed `EntityManager` to use `RESOURCE_LOCAL`.

## 5. Separating three decisions often conflated into one

In JPA architecture, there are at least three independent questions:

**Question 1 — Who creates and closes `EntityManager`?**

- Application code calls `createEntityManager()` -> **application-managed EntityManager**.
- Environment provides it via `@PersistenceContext` -> **container-managed EntityManager**.

**Question 2 — Who coordinates transactions?**

- `RESOURCE_LOCAL` -> code uses `EntityManager.getTransaction()` and `EntityTransaction` to `begin`, `commit`, `rollback`.
- JTA -> transactions are coordinated through a JTA transaction manager; the container or infrastructure layer can open/end transactions per its rules.

**Question 3 — How long does the persistence context live?**

- Application-managed contexts typically follow the lifetime of the application-created `EntityManager`.
- Container-managed **transaction-scoped** contexts follow the transaction.
- Container-managed **extended** contexts can survive across multiple transactions inside a component with a supporting lifecycle, such as a stateful EJB.

By separating these three questions, you can understand a less common yet valid scenario: **an application manually creating an `EntityManager` from an injected `EntityManagerFactory` in Jakarta EE using a JTA persistence unit**. Here, `EntityManager` remains application-managed in lifecycle while transactions are JTA.

API example:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.PersistenceUnit;

public class ManualEntityManagerExample {
    @PersistenceUnit(unitName = "shopJtaPU")
    private EntityManagerFactory entityManagerFactory;

    public void executeInsideManagedTransaction() {
        EntityManager entityManager =
                entityManagerFactory.createEntityManager();
        try {
            // Use entityManager inside the active JTA transaction.
            // When needed, joinTransaction() can be used per JPA rules.
        } finally {
            entityManager.close();
        }
    }
}
```

The example assumes the code executes inside a component where the environment supports `@PersistenceUnit` injection. For concrete transactional behavior, the component still must be invoked within an appropriate JTA transaction. With JTA, **do not use `entityManager.getTransaction()` to control transactions directly** as in the `RESOURCE_LOCAL` example.

Another distinction: **container-managed persistence context** and **container-managed transaction** are not two names for the same object. The first manages entity state; the second manages commit/rollback boundaries for database work.

## 6. Where do Spring and Spring Data JPA fit?

In Spring or Spring Boot applications, management is typically performed by the **Spring framework** on behalf of business code. A service can look similar to the Jakarta EE example:

```java
package com.example.service;

import com.example.domain.Customer;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void createCustomer(String name) {
        entityManager.persist(new Customer(name));
    }
}
```

In a typical Spring configuration, `@PersistenceContext` injects a Spring-managed reference/proxy to access the `EntityManager` matching the transactional context. Spring's `@Transactional` defines transaction boundaries when the method is called via transaction interception; the transaction may be handled by `JpaTransactionManager` or another transaction manager depending on configuration.

This gives business code an **environment-managed resource** experience. However, Spring is not automatically a Jakarta EE container, and **Spring's `@Transactional` does not mean the system is using JTA**. Most single-database Spring Boot applications use local transactions managed by Spring via JPA. When using `JpaRepository`, repository methods continue working on top of the configured `EntityManager` and transaction mechanism.

In this Spring example, you should neither manually close the injected `entityManager` nor call `getTransaction().begin()` inside a method managed by `@Transactional`.

A practical note: `@Transactional` commonly uses Spring's proxy mechanism; an internal call within the same object (*self-invocation*) usually bypasses the proxy and may not activate a transaction as expected. Transaction boundaries should be designed at appropriate service calls.

## 7. Entity states under both mechanisms

Regardless of the management mechanism, JPA entities pass through familiar states:

```text
new / transient
    |
    | persist()
    v
managed  -------------------------> removed
    |                                  ^
    | close context / detach()         | remove()
    v                                  |
detached ---- merge() ----> managed ---+
```

The diagram depicts only common transitions, not every lifecycle rule. Under both mechanisms, changes to a **managed entity** are tracked by the ORM, whereas **detached** objects do not auto-sync changes to the database.

The difference lies in **when the context ends**:

- With an application-created `EntityManager`, `close()` ends the corresponding context; previously managed entities then become detached.
- With a container-managed transaction-scoped context, once the transaction completes, entities associated with that context generally become detached, unless managed in another context per provider rules.
- With an extended context, entities can remain in the managed state after a transaction ends until the context ends or an entity is detached from it.

For example, if the web layer receives a `Customer` after a transaction-scoped context has ended and calls `customer.setName(...)`, mutating the Java object **is not enough** to update the `customers` table. A proper transaction and update workflow are needed, such as reloading the managed entity before modifying it or using `merge()` with clear awareness of the state and data to synchronize.

## 8. Real-world mistakes from choosing the wrong responsibilities

### Forgetting `close()` with an application-managed `EntityManager`

```java
// Problem: creates EntityManager without a finally block to close it.
EntityManager entityManager = factory.createEntityManager();
Customer customer = entityManager.find(Customer.class, id);
return customer;
```

If this work repeats frequently, contexts and associated resources can accumulate. For application-created EntityManagers, place resource closing in `finally` and clarify whether the returned result still needs managed state.

### Closing an `EntityManager` provided by the container or Spring

```java
@PersistenceContext
private EntityManager entityManager;

public void wrong() {
    entityManager.close(); // Wrong resource ownership.
}
```

When the environment supplies and manages `EntityManager`, application code must not interfere by closing it. Resources will be managed according to the environment's transaction and lifecycle rules.

### Calling `getTransaction()` on a JTA `EntityManager`

```java
@PersistenceContext(unitName = "shopJtaPU")
private EntityManager entityManager;

public void wrongAgain() {
    entityManager.getTransaction().begin();
    // Not how JTA transactions are controlled.
}
```

In a transaction-managed component, transaction boundaries must live in the corresponding transaction mechanism, such as EJB transaction attributes, Jakarta Transactions, or Spring's `@Transactional`, depending on the environment.

### Holding a shared `EntityManager` across multiple threads

```java
// Do not keep an application-managed EntityManager as a shared singleton.
static EntityManager sharedEntityManager;
```

`EntityManager` holds persistence context state and is not designed to be shared across concurrent threads. For application-managed setups, create an appropriate context per unit of work. For container/framework-managed setups, use the provided reference per environment mechanisms so each transaction is coordinated properly.

### Confusing context scope with transaction scope

An application-created `EntityManager` can live across multiple transactions; an extended persistence context can also span multiple transactions. That **does not mean** object changes commit immediately when setters are called or that a transaction extends indefinitely. To persist durably, a valid transaction is still required along with understanding flush/commit timing.

## 9. Choosing the right mechanism in real projects

| Context | Approach | Responsibilities to remember |
| --- | --- | --- |
| Standalone Java SE CLI tool | Application-managed `EntityManager` + usually `RESOURCE_LOCAL` | Initialize/reuse factory, `begin`/`commit`/`rollback`, `close`. |
| Jakarta EE application with EJB services | Container-managed `EntityManager` via `@PersistenceContext`, JTA transactions | Declare appropriate transaction attributes, let the container manage the context. |
| Multi-step Jakarta EE workflow needing managed entities retained | Extended context on a supporting component, e.g. `@Stateful` | Manage stateful component lifecycle and individual transactions. |
| Spring Boot application using JPA or Spring Data JPA | Let Spring manage `EntityManager` and transactions via `@Transactional` | Place transactions at service boundaries, do not manually close injected managers. |
| Specialized environment needing manual context control while using JTA | Application-managed `EntityManager` with JTA | Application manages context, JTA manages commit/rollback; understand transaction enlistment. |

When designing, answer in order: **Who creates `EntityManager`? Who closes it? How long does the context live? Who commits or rolls back?** If these four questions have clear answers, the JPA implementation is usually easy to understand and less prone to lifecycle bugs.

## 10. Key takeaways

**Application-managed** places responsibility for creating, owning, and closing `EntityManager` on application code. This grants direct lifecycle control, though developers must be careful with transactions, errors, and resources.

**Container-managed** delegates supplying `EntityManager` and managing the persistence context to the Jakarta EE environment; business code typically uses `@PersistenceContext` and participates in container-coordinated JTA transactions. Spring offers a similar management model at the framework layer, though transaction organization depends on Spring configuration.

The point to remember is that **`EntityManager` management, persistence context management, and transaction management are separate dimensions in JPA architecture**. Properly understanding this separation helps select the right model, avoid out-of-scope API calls, prevent resource leaks, and accurately determine when data is actually saved to the database.
