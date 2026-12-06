# Role of `Persistence`, `EntityManagerFactory`, and `EntityManager` in JPA Architecture

## 1. Where do these three components sit in JPA?

**Jakarta Persistence (JPA)** is the specification for mapping Java objects to relational data and managing the lifecycle of mapped objects (entities). When programming with JPA, you do not directly write JDBC code for every insert, read, update, and delete operation: the application operates on entities, while the **JPA provider** (such as Hibernate ORM or EclipseLink) performs most of the mapping and database interaction work.

The three commonly encountered APIs have distinct responsibilities:

- **`Persistence`**: the manual bootstrap entry point for JPA, primarily in Java SE applications. It locates an appropriate provider and creates an `EntityManagerFactory` from the configuration of a *persistence unit*.
- **`EntityManagerFactory`**: the factory that creates `EntityManager` instances, bound to the configuration of a persistence unit. It is a relatively heavyweight component, typically created once and reused for the lifetime of the application.
- **`EntityManager`**: the interface that business code uses to work with entities: `persist`, `find`, `merge`, `remove`, querying, and `flush`. Each `EntityManager` is associated with a **persistence context** — the region that manages entities in the *managed* state.

Typical flow when an application bootstraps JPA itself:

```text
Java SE Application
    |
    | Persistence.createEntityManagerFactory("catalogPU")
    v
EntityManagerFactory  (one shared factory for the persistence unit)
    |
    | createEntityManager()
    v
EntityManager         (one working session / unit of work)
    |
    +-- Persistence Context (manages entities and changes)
    |
    v
JPA Provider  -->  JDBC / DataSource  -->  Relational Database
```

**Distinction:** JPA is the specification of APIs and behavior; `Persistence`, `EntityManagerFactory`, and `EntityManager` belong to the `jakarta.persistence` API; Hibernate/EclipseLink are *providers* that implement that specification. Older JPA documentation may use the `javax.persistence` package name, whereas modern Jakarta Persistence versions use `jakarta.persistence`.

## 2. `Persistence`: bootstrap entry point from configuration

`jakarta.persistence.Persistence` is a utility class that provides a static method:

```java
EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("catalogPU");
```

The `"catalogPU"` argument is the **persistence unit name** declared in `META-INF/persistence.xml`. A persistence unit describes a set of entities along with the settings used to manage them, such as the provider, transaction management approach, connection source, and JDBC properties.

Simple configuration example for a Java SE application using an H2 database for practice:

```xml
<!-- src/main/resources/META-INF/persistence.xml -->
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.0">
    <persistence-unit name="catalogPU" transaction-type="RESOURCE_LOCAL">
        <class>com.example.Product</class>
        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:catalog;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

In this example:

1. `catalogPU` is the name the application passes to `createEntityManagerFactory`.
2. `RESOURCE_LOCAL` allows the application to control transactions itself via `EntityTransaction`.
3. `com.example.Product` is an entity class belonging to the persistence unit.
4. The JDBC properties point to an in-memory H2 database. To run the example, the project needs the Jakarta Persistence API library, **a JPA provider**, and a compatible **H2 JDBC driver**.
5. The value `drop-and-create` recreates the schema and drops existing data if any; it is suitable only for examples or test environments, not for arbitrary use on real databases.

`Persistence` **does not save entities, create transactions, or execute queries**. It participates only in the bootstrap phase to obtain an `EntityManagerFactory`. In Jakarta EE or Spring applications, the framework/container typically configures and provides the factory or entity manager; business code does not need to call `Persistence.createEntityManagerFactory()` itself.

## 3. `EntityManagerFactory`: shared factory

An `EntityManagerFactory` (EMF) represents the initialized JPA configuration of a persistence unit. The provider may have to parse mapping metadata, prepare data access infrastructure, and initialize related resources when creating the factory. Therefore, creating a factory repeatedly for every query or every request is expensive.

```java
EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("catalogPU");

EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

// em1 and em2 have separate persistence contexts.
em1.close();
em2.close();
emf.close(); // When the application no longer needs the factory.
```

Key characteristics:

| Aspect | `EntityManagerFactory` |
|---|---|
| Primary responsibility | Creates `EntityManager` instances; provides metadata and services at the persistence unit level. |
| Creation cost | Relatively high; should be initialized rarely and reused. |
| Usage scope | Typically one factory per persistence unit for the lifetime of the application. |
| Thread safety | Designed to be safely shared across multiple threads. |
| Termination | `close()` when shutting down the application or when the factory is no longer used. |

**One factory does not mean one single working session.** The factory is shared, while the `EntityManager` instances produced from it can serve different transactions, requests, or tasks. Closing an `EntityManager` does not close the factory. Conversely, after an `EntityManagerFactory` is closed, the application can no longer use it to create new entity managers.

In container-managed applications, the factory lifecycle is usually managed by the container/framework; developers do not manually close resources that are already managed by the container.

## 4. `EntityManager`: data operations and persistence context

`EntityManager` (EM) is the object that works directly with entities. Some typical operations:

| API | Meaning |
|---|---|
| `persist(entity)` | Moves a new entity into the managed state so it is inserted into the database upon appropriate synchronization. |
| `find(EntityClass.class, id)` | Finds an entity by primary key; returns `null` if not found. |
| `createQuery(...)` | Creates a JPQL query or another query type supported by the API. |
| `merge(detached)` | Copies the state of a detached entity onto a managed entity and returns that managed object. |
| `remove(managed)` | Marks a managed entity for deletion upon synchronization. |
| `flush()` | Synchronizes pending changes in the persistence context to the database within the current transaction. |
| `clear()` / `detach(entity)` | Stops managing all / a single entity in the persistence context. |
| `close()` | Ends an application-created entity manager and releases associated resources. |

### 4.1. Persistence context preserves identity and tracks changes

A **persistence context** is the set of entities currently managed by an `EntityManager`. Within the same context, for the same entity type and primary key, JPA maintains a single managed Java instance. Thus, finding the same record twice typically returns the exact **same object**:

```java
Product first = em.find(Product.class, 10L);
Product second = em.find(Product.class, 10L);
System.out.println(first == second); // true if the entity exists and is in the same context
```

This is the entity identity mechanism and *first-level cache* tied to the persistence context, **not** a cache shared across all `EntityManager` instances. When a managed entity changes, the provider tracks that change (*dirty checking*) and can generate an `UPDATE` statement at flush/commit without needing to call a separate `update()` method:

```java
Product product = em.find(Product.class, 10L);
product.changeName("Blue gel pen"); // If product is managed.
// With an appropriate transaction, the change will be synchronized on flush/commit.
```

### 4.2. Entity states to know

```text
new/transient -- persist() --> managed -- remove() --> removed
      ^                        |
      |                        | detach(), clear(), or closing the context
      |                        v
      +                    detached
                             |
                             | merge() returns a managed instance
                             v
                          managed
```

- **New/transient**: an object just created with `new`, not yet managed by a persistence context.
- **Managed**: an entity belonging to an active persistence context; valid changes can be synchronized to the database.
- **Detached**: previously managed, but no longer attached to that context; modifying a detached object by itself does **not** automatically update the database.
- **Removed**: a managed entity marked for deletion; the deletion is synchronized according to transaction rules.

Note on `merge`: the returned value is the managed entity. The detached input object **does not become managed simply by calling `merge`**:

```java
Product managedCopy = em.merge(detachedProduct);
// Continue modifying managedCopy if you want JPA to track subsequent edits.
```

### 4.3. `flush()` and `commit()` are different

`flush()` asks the provider to synchronize pending operations of the persistence context into SQL within the current transaction. `commit()` confirms the transaction; under the appropriate flush mode, commit also causes pending changes to be flushed. **Flushing does not mean the data is committed**: the transaction can still roll back. When the provider sends SQL is also affected by the ID generation strategy, flush mode, and query requirements, so you should not assume all SQL statements appear strictly at commit time.

## 5. Complete example in Java SE

Suppose there is a `Product` entity mapped to the `products` table:

```java
package com.example;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Product() { } // JPA requires a no-argument constructor.

    public Product(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void changeName(String name) {
        this.name = name;
    }
}
```

With the `persistence.xml` file from section 2 and the corresponding dependencies, the application can create the factory, open an entity manager, run a transaction, and then close resources:

```java
package com.example;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class JpaDemo {
    public static void main(String[] args) {
        // 1. Initialize once from persistence unit "catalogPU".
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("catalogPU");

        try {
            // 2. Each unit of work uses its own EntityManager.
            EntityManager em = emf.createEntityManager();
            try {
                EntityTransaction tx = em.getTransaction();
                try {
                    tx.begin();

                    // 3. The entity is initially in the new state.
                    Product product = new Product("Ballpoint pen");
                    em.persist(product); // Transitions to managed.

                    // 4. Synchronize to ensure the generated key is available for use.
                    em.flush();
                    Long id = product.getId();

                    // Same persistence context: same managed object.
                    Product sameProduct = em.find(Product.class, id);
                    System.out.println(product == sameProduct); // true

                    // Dirty checking: no manual UPDATE statement needed.
                    sameProduct.changeName("Gel pen");

                    // 5. Commit the transaction (and flush pending changes).
                    tx.commit();
                } catch (RuntimeException ex) {
                    if (tx.isActive()) {
                        tx.rollback();
                    }
                    throw ex;
                }
            } finally {
                // 6. Release the unit of work's context.
                em.close();
            }
        } finally {
            // 7. Close the factory when the application ends.
            emf.close();
        }
    }
}
```

Reading the example through the three roles: `Persistence` initializes `emf`; `emf` creates `em`; `em` manages `Product` and operates inside a transaction. After `em.close()`, objects that were managed in this context are no longer managed by that context. When another request needs to be handled, the application can create a new `EntityManager` from the **same `EntityManagerFactory`**.

The example uses `RESOURCE_LOCAL`, so the code explicitly calls `tx.begin()`, `tx.commit()`, and `tx.rollback()`. In a container-managed transaction (`JTA`) environment, this style is no longer appropriate; transactions are usually coordinated by the container/framework.

## 6. In Jakarta EE or Spring, who creates and closes the components?

In plain Java SE applications, you usually call `Persistence.createEntityManagerFactory()`, `emf.createEntityManager()`, and `close()` directly as shown above. In applications using dependency injection, creating and managing these objects is typically handled by the container/framework.

Example of a service in Jakarta EE using a container-provided entity manager:

```java
import jakarta.ejb.Stateless;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

@Stateless
public class ProductService {
    @PersistenceContext(unitName = "catalogPU")
    private EntityManager em;

    public Product findById(Long id) {
        return em.find(Product.class, id);
    }

    public void rename(Long id, String newName) {
        Product product = em.find(Product.class, id);
        if (product != null) {
            product.changeName(newName);
        }
    }
}
```

In this example, a default EJB session bean transaction can wrap the business method call; the entity manager is container-managed, so the application does not call `em.close()` or `em.getTransaction()` inside those methods. The corresponding persistence unit must be configured appropriately for JTA/container management rather than reusing the `RESOURCE_LOCAL` configuration above verbatim. With Spring, it is common to inject `EntityManager` with `@PersistenceContext` along with managing transactions via Spring's `@Transactional`.

The point that holds regardless of framework: the factory is a broad-scoped, shared resource; the entity manager and persistence context serve narrow-scoped work, tied to a transaction or a scope defined by the container.

## 7. Lifecycle, threading, and transactions: common pitfalls

| Situation | Issue and proper understanding |
|---|---|
| Creating an `EntityManagerFactory` per request | High initialization cost and can exhaust resources; reuse the factory at application scope. |
| Storing a shared `EntityManager` across multiple threads | `EntityManager` is not guaranteed thread-safe; each task needs its own management scope or a properly framework-provided entity manager. |
| Calling `persist()` without committing a write transaction | In `RESOURCE_LOCAL` mode, changes cannot be considered durably persisted if the transaction has not committed successfully. |
| Calling `flush()` and assuming the transaction is complete | Flush synchronizes SQL within the transaction but does not replace commit; rollback can still undo the changes. |
| Modifying fields on a detached entity and expecting the database to update automatically | Dirty checking tracks only managed entities; handle within an appropriate context, possibly using `merge()` and working with the object it returns. |
| Calling `remove()` directly on a detached object | `remove()` requires a managed entity; retrieve the entity again or bring its state into an appropriate context before removing. |
| Closing `EntityManager` too early when lazy data is still needed | Unloaded relationships or attributes may become inaccessible after the context closes; design transaction boundaries and fetching strategies according to demand. |
| Manually closing a container-injected `EntityManager` | That entity manager's lifecycle belongs to the container; closing and transaction management must follow the container's mechanisms. |
| Mismatching the persistence unit name at bootstrap | `createEntityManagerFactory("...")` must match the `name` in the configuration; also, the classpath must include the provider and required dependencies. |

## 8. Comparing the components side by side

| Question | `Persistence` | `EntityManagerFactory` | `EntityManager` |
|---|---|---|---|
| What is it used for? | Bootstrapping JPA from a persistence unit name. | Creating entity managers. | Operating on entities and the persistence context. |
| When is it needed? | Primarily during Java SE bootstrap. | When the application needs to create entity managers. | Within each unit of work/data access. |
| Lifetime? | Utility method call at startup. | Usually lasts until application shutdown. | Relatively short; managed by the application or container. |
| Shared across threads? | Static method call during bootstrap. | Shareable. | Do not arbitrarily share one instance across threads. |
| Who is responsible for closing? | No instance resource to close. | Application if self-created; container if managed. | Application if self-created; container if managed. |

**Core relationship:** `Persistence` helps initialize an `EntityManagerFactory`; the factory provides `EntityManager` instances; each entity manager manages a persistence context to work with entities. Thanks to this separation, JPA both reuses data access infrastructure at the application level and keeps changes for each unit of work within its own management scope.
