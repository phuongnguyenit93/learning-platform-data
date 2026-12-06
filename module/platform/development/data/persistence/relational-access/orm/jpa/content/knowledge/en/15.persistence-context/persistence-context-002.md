# Relationship Between EntityManager and Managed Entities in JPA

A `SELECT` statement from the database does not automatically create a Java object tracked for the lifetime of the application. In the Java Persistence API (JPA), whether an entity is managed depends on the **persistence context**, while **`EntityManager`** is the primary interface for the application to interact with that context.

This is the core distinction when learning JPA:

> **`EntityManager` is the API for operating on a persistence context; a persistence context is the set of managed entity instances together with their associated state.**

Thanks to the persistence context, JPA can maintain **consistent entity identity**, automatically detect changes (*dirty checking*), coordinate insert/update/delete operations, and send SQL statements when appropriate. However, this also introduces constraints: entities can become *detached*, in-memory data can differ from the database, too many managed entities can consume memory, and `EntityManager` is not an object safe to share arbitrarily across multiple threads.

This lesson explains how these components relate to one another, the entity lifecycle from *new* to *managed* to *detached/removed*, the effects of `persist`, `find`, `merge`, `remove`, `flush`, `clear`, and transactions, along with common scenarios in Java applications.

## 1. The Big Picture: From Java Object to Database

A simple workflow:

```text
                Java Application
                     |
                     | EntityManager API
                     v
              +--------------+
              | EntityManager|
              +--------------+
                     |
                     | Works with
                     v
        +-----------------------------+
        |      Persistence Context    |
        |-----------------------------|
        | Customer#1  -> object A     |
        | Customer#2  -> object B     |
        | Order#10    -> object C     |
        |-----------------------------|
        | Managed state               |
        | Snapshot / dirty tracking   |
        | Pending changes to sync     |
        +-----------------------------+
                     |
                     | flush / SQL via provider + JDBC
                     v
              +---------------+
              |   Database    |
              |---------------|
              | customer      |
              | purchase_order|
              +---------------+
```

In the diagram:

- **`EntityManager`** allows finding, creating, merging, removing, locking, refreshing, and querying entities.
- **Persistence context** identifies entities that are *managed* and provides Java instance consistency for each persistent identity.
- **JPA provider** (e.g., Hibernate, EclipseLink) implements mapping, dirty checking, SQL generation, and specific caching.
- **Database** stores relational rows under transactions. It does not directly hold Java objects.
- **JDBC** is the communication layer with the database; a JPA context does not mean a single fixed JDBC connection.

An `EntityManager` operates in relation to a persistence context, yet in a container-managed environment, **multiple injected `EntityManager` references may participate in the same transaction-bound persistence context**. Therefore, you should not assume every Java variable of type `EntityManager` always creates an entirely separate persistence context.

## 2. What Is EntityManager?

`EntityManager` is an interface in Jakarta Persistence:

```java
import jakarta.persistence.EntityManager;
```

Typical methods:

| Method | Primary Meaning |
|---|---|
| `persist(entity)` | Transitions a new entity into the managed state and schedules saving per the persistence lifecycle |
| `find(EntityClass.class, id)` | Finds an entity by identity; returns the managed instance in the context |
| `getReference(EntityClass.class, id)` | Obtains a reference to an identity, potentially deferring the actual query |
| `merge(entity)` | Copies the state of an entity into a managed instance and returns that instance |
| `remove(entity)` | Marks a managed entity for deletion |
| `contains(entity)` | Asks whether a specific instance is currently managed by the context |
| `detach(entity)` | Stops managing a specific instance |
| `clear()` | Detaches all entities from the persistence context |
| `flush()` | Synchronizes pending changes of the context with the database within a transaction |
| `refresh(entity)` | Re-reads the state of a managed entity from the database under appropriate conditions |
| `createQuery(...)` | Creates and executes a JPQL/Criteria query |
| `lock(entity, ...)` | Applies a JPA-supported locking mechanism |

`EntityManager` is not:

- A public Java `Map` allowing direct reading of all managed objects.
- A single JDBC connection held continuously from creation until close.
- A thread-safe singleton shared across every request.
- A transaction. Transactions and persistence contexts have **related lifecycles, but are not the same concept**.
- A mechanism that automatically manages every POJO on the heap. Only entity instances actually belonging to the persistence context are managed.

### 2.1. Where Does EntityManagerFactory Fit In?

In a self-managed (resource-local) JPA application, `EntityManagerFactory` is created from a persistence unit:

```java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("learningPU");

EntityManager em = emf.createEntityManager();

try {
    // JPA operations with em.
} finally {
    em.close();
    emf.close(); // Close only when the application no longer uses the factory.
}
```

The example above is condensed to clarify the API. On an actual server, **`EntityManagerFactory` is typically created once for the application** and closed when the application shuts down, while an `EntityManager` is allocated per unit of work / appropriate duration.

Distinction:

| Component | Scope of Responsibility |
|---|---|
| `EntityManagerFactory` | Manages persistence unit configuration, creates EntityManagers; designed to be shared across threads |
| `EntityManager` | API for operating on a persistence context for a unit of work/context; **not thread-safe** |
| Persistence context | Holds the set of managed entities and state for synchronization |
| Database transaction | Commit/rollback boundary for data changes in the database |

In Jakarta EE/Spring environments, the lifecycles of `EntityManager` and transactions are usually managed by the container/framework. Application code does not always manually call `createEntityManager()` or `close()`.

## 3. What Is a Persistence Context?

A persistence context is the set of **entity instances** managed by a provider according to persistent identity. In addition to the objects, the provider stores the information necessary to track changes and synchronize with the database.

You can picture it as:

```text
Persistence context, at time T:

    (Customer.class, 5)   -> Customer instance A
    (Customer.class, 9)   -> Customer instance B
    (PurchaseOrder.class, 27) -> PurchaseOrder instance C

    A.name changed?      -> Can be marked/inferred dirty
    B.name changed?      -> No
    C pending removal?   -> No
```

The diagram above is a **mental model**, not a mandatory internal data structure for every provider. Hibernate may use snapshots, bytecode enhancement, identity maps, and various other structures; EclipseLink has its own strategies. What JPA guarantees conceptually is managedness and entity identity consistency within the persistence context.

### 3.1. Identity Map: One Identity, One Managed Instance

Suppose `Customer` has `@Id Long id`.

```java
Customer first = em.find(Customer.class, 5L);
Customer second = em.find(Customer.class, 5L);

System.out.println(first == second); // true within the same persistence context.
```

If both lookups return an entity with the same persistent identity in **the same persistence context**, JPA manages **one Java instance** representing that entity. That is the idea behind the *identity map*.

Key points to understand:

- The database may contain many rows.
- Within one context, a specific identity must not be represented by two independent managed instances.
- If the entity is already managed, JPA can reuse the existing object instead of hydrating another one.
- JPQL queries returning entities with the same identity also coordinate with this identity map.
- When switching to a different persistence context, the same database row may be represented by a **different Java instance**.

Example of two independent contexts:

```java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

try {
    Customer c1 = em1.find(Customer.class, 5L);
    Customer c2 = em2.find(Customer.class, 5L);

    // Same persistent identity, but not required
    // to be the same Java object.
    System.out.println(c1 == c2); // Usually false.
} finally {
    em1.close();
    em2.close();
}
```

`em1` and `em2` in the example are independent application-managed EntityManagers. Even if both read the same row, the object managed in each context is separate. Whether `c1.equals(c2)` returns `true` or `false` depends on how the entity implements `equals`, without changing the identity map contract.

### 3.2. A Persistence Context Is Not an Unlimited Data Cache

A persistence context is often called the **first-level cache** because it can retain managed entities already read. However, three things should be separated:

1. **Identity map**: consistency of entity identity within the context.
2. **Managed state**: the provider tracks changes and the entity lifecycle.
3. **Query strategy**: whether each `find`/JPQL call executes SQL depends on the query, locks, caching, and fetch plan.

Do not conclude that:

> "Once an entity is in the persistence context, every JPQL query involving it will never touch the database."

The provider may still need to run SQL to determine query results, joins, sorting, counts, or refreshes, and then reuse the managed instance when hydrating the corresponding entity.

### 3.3. Persistence Context Differs from Second-Level Cache

| Characteristic | Persistence Context / First-Level Cache | Second-Level Cache (if supported and enabled by provider) |
|---|---|---|
| Scope | One persistence context | Can be shared across multiple contexts |
| Objects | Managed entity instances and associated state | Cached data according to provider strategy |
| Dirty checking | Yes, for managed state | Does not replace tracking entity modifications |
| Identity in Java | One managed instance per identity within the context | Does not guarantee two contexts share the same Java instance |
| Standard JPA behavior? | Core part of the persistence context | Depends on configuration/shared cache/provider |
| Management operations | `detach`, `clear`, `refresh`, context termination | Separate cache/provider APIs and shared-cache configuration |

A second-level cache hit does not cause two independent `EntityManager`s to share the same managed Java object. Each context still manages its own instance.

## 4. Four Important Entity States

An entity instance is typically considered in these states:

| State | Has DB Identity? | Managed by Context? | Meaning |
|---|---|---|---|
| **New / transient** | May not have an ID yet; not persistent per JPA | No | Newly created object using `new`, not yet `persist`ed |
| **Managed / persistent** | Associated with a persistent identity or in the process of creation | Yes | Provider tracks state and synchronizes per transaction |
| **Detached** | Usually already has a persistent identity | No | Object was once managed but has left the context |
| **Removed** | Already has a persistent identity | Marked for deletion per lifecycle | JPA schedules deletion of the corresponding row at flush/commit |

State transition diagram:

```text
                new Student(...)
                       |
                       | em.persist(entity)
                       v
                   MANAGED
                    |  |  \
          em.detach |  |   \ em.remove
          em.clear  |  |    \
          em.close* |  |     v
                    |  |   REMOVED
                    v  |
                 DETACHED
                    |
                    | em.merge(detached)
                    | returns a managed instance
                    +--------------------> MANAGED (different instance)

* Closing an application-managed EntityManager bound to that context.
```

Important:

- `merge` **does not "turn" the original detached object into a managed one**; it returns a managed instance, which may be a different Java object.
- `remove` applies to a managed entity and transitions it into the removed lifecycle; it does not mean a SQL `DELETE` must run immediately.
- Calling `persist` on a new entity transitions it to managed per the JPA lifecycle, though the `INSERT` statement may wait until flush/commit or run early when the provider needs an ID.
- Closing the context or calling `clear` causes previously managed instances to lose their managed state, without deleting database rows.

### 4.1. An Entity with `id != null` Is Not Necessarily Managed

```java
Customer customer = new Customer();
customer.setId(5L);
```

Having an ID on an object **does not automatically place it into the context**. A POJO with `id = 5` can be new/transient, detached, or managed depending on its history and actual context.

Likewise:

```java
Customer detached = ...;

boolean managed = em.contains(detached);
```

`contains` asks **whether the specific instance is currently managed by the current context**. It does not merely ask "does this ID exist in the database?".

### 4.2. A Managed Object Has Not Necessarily Been Committed

```java
Customer c = new Customer("An");

em.persist(c);
System.out.println(em.contains(c)); // true when persist is valid.
```

Entity `c` is managed, yet the database may not have received an `INSERT` or the transaction may not have committed. Managed state is a concept within the context, not synonymous with data being durable after commit.

## 5. Running Example: Customer and PurchaseOrder

To observe the operations, use two entities.

### 5.1. Customer

```java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 100)
    private String name;

    @Column(nullable = false, unique = true, length = 254)
    private String email;

    @Version
    private long version;

    protected Customer() {
    }

    public Customer(String name, String email) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Invalid email");
        }
        this.name = name;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void rename(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public long getVersion() {
        return version;
    }
}
```

### 5.2. PurchaseOrder

```java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal totalAmount;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(Customer customer, BigDecimal totalAmount) {
        if (customer == null) {
            throw new IllegalArgumentException("Missing customer");
        }
        if (totalAmount == null || totalAmount.signum() < 0) {
            throw new IllegalArgumentException("Invalid total amount");
        }
        this.customer = customer;
        this.totalAmount = totalAmount;
    }

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

The `Customer` entity has a version to illustrate optimistic locking, while `PurchaseOrder.customer` is a many-to-one association showing two entities tracked together by the persistence context.

Conceptual schema:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(254) NOT NULL UNIQUE,
    version BIGINT NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12,2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);
```

This is merely DDL describing columns and relationships; IDENTITY/sequence mechanisms and exact data types depend on the database, dialect, and migrations.

## 6. `persist`: Bringing a New Object into the Managed Set

### 6.1. Before and After Persist

```java
Customer customer = new Customer("An", "an@example.com");

// Right after calling new: object does not belong to the persistence context.
System.out.println(em.contains(customer)); // false.

em.persist(customer);

// After valid persist, the object becomes managed.
System.out.println(em.contains(customer)); // true.
```

Flow:

```text
new Customer(...)                 em.persist(customer)
       |                                  |
       v                                  v
Transient Java object  ---------->  Managed entity
                                           |
                                           | flush/commit
                                           v
                                      INSERT customer
```

Once the entity is managed, the application modifies its persistent properties within a transaction and the provider can detect the changes.

Do not automatically equate `persist` with an `INSERT` running immediately. Some ID generation strategies like IDENTITY may require an early INSERT to obtain the key; other strategies can defer until flush. Exact execution timing depends on the provider, database, and transaction.

### 6.2. Do Not Call `persist` Once per Edit

Once managed:

```java
Customer customer =
    em.find(Customer.class, customerId);

customer.rename("An Nguyễn");

// No need to call em.persist(customer) again
// just to save the name attribute within the transaction.
```

If code repeatedly calls `persist` on a managed entity, the call usually does not produce an "update" meaning; it is not a generic `save()` method that substitutes for every lifecycle transition. For a detached entity, `persist` is also not a portable way to reattach; an entity-exists/detached error can occur.

### 6.3. Cascades and the Managed Set

If an entity contains an association with persist cascade:

```java
@OneToMany(
    mappedBy = "customer",
    cascade = CascadeType.PERSIST
)
private List<PurchaseOrder> orders;
```

then persisting Customer can cascade persist to associated PurchaseOrders as configured, causing **multiple instances** to become managed. However, that does not automatically turn every object in a Java graph into a managed entity without proper mapping/cascades.

In particular, lifecycle cascading differs from foreign key ownership: with `@ManyToOne` on PurchaseOrder, `order.customer` must be assigned properly so the FK is updated.

## 7. `find`: Finding Entities and Reusing Managed Instances

### 7.1. Calling Multiple Times in the Same Context

```java
Customer customer1 = em.find(Customer.class, 5L);
Customer customer2 = em.find(Customer.class, 5L);

boolean sameReference = (customer1 == customer2);
// true if it is the same entity within one persistence context.
```

If the database has row `customer.id = 5`, the context maps this row to a single managed Java instance. The subsequent lookup receives the already managed entity.

This is a stronger guarantee than two objects being `equals`: they are **the exact same Java reference** within the context.

### 7.2. JPQL Entity Queries Also Participate in the Context

```java
Customer byId = em.find(Customer.class, 5L);

Customer byEmail = em.createQuery(
    "select c from Customer c where c.email = :email",
    Customer.class
)
.setParameter("email", "an@example.com")
.getSingleResult();

System.out.println(byId == byEmail); // true if same persistent identity.
```

JPQL may emit SQL to locate the row by email, yet when hydrating an entity with the same ID, the provider must maintain consistent identity within the context.

If JPQL returns a **DTO** instead of an entity:

```java
public record CustomerSummary(Long id, String name) { }

List<CustomerSummary> summaries = em.createQuery(
    """
    select new com.example.persistence.CustomerSummary(c.id, c.name)
    from Customer c
    """,
    CustomerSummary.class
).getResultList();
```

`CustomerSummary` is **not a managed entity** and is not dirty-checked by JPA. Mutating `summary.name` or creating a new record does not modify the `customer` row. Query projections can be suitable when only a few columns need to be read.

### 7.3. Do Not Treat the Context as a Global Source of Truth

Suppose Customer was loaded, and meanwhile another transaction updates the database. A subsequent `find` in the same context can return **the current in-memory managed state**, which does not necessarily reflect external updates.

A persistence context maintains identity and state consistency within its own lifecycle; **it does not promise to always self-update whenever the database changes**. If state needs to be re-fetched, see `refresh` and concurrency mechanisms later on.

## 8. Dirty Checking: Why Can Mutating a Field Generate a SQL UPDATE?

### 8.1. A Transaction Updating a Managed Entity

Suppose `Customer#5` already exists in the database. We execute:

```java
Customer customer = em.find(Customer.class, 5L);

customer.rename("An Nguyễn");

// There is no em.update(customer) in standard JPA.
```

If the entity remains managed and the transaction flushes/commits validly, the provider tracks changes and can generate SQL similar to:

```sql
UPDATE customer
SET name = ?, version = ?
WHERE id = ? AND version = ?;
```

Because `Customer` has `@Version`, the provider can use the old version to detect update conflicts and increment the version according to optimistic locking rules. Exact SQL varies by provider and dialect; some providers update more columns than just the modified field.

Key point: **the Java developer mutates the managed object**, and the provider **synchronizes entity state** to the database.

### 8.2. What Information Does the Persistence Context Keep to Track Changes?

You can picture it as:

```text
After find:
    snapshot.name = "An"
    entity.name   = "An"

After rename:
    snapshot.name = "An"
    entity.name   = "An Nguyễn"

At flush:
    comparison or tracking mechanism detects difference
    -> prepares UPDATE
```

Some providers use snapshots and diffing; some use bytecode enhancement/dirty tracking for optimization. JPA **does not force every provider to use the exact same algorithm**. From the application perspective, however, managed entities can be synchronized when their persistent state is modified.

### 8.3. Changing Fields of a Detached Entity Is Not Tracked

```java
Customer customer = em.find(Customer.class, 5L);
em.detach(customer);

customer.rename("Name changed outside context");
```

At this point `customer` is no longer managed in `em`. Modifying it does not automatically generate an `UPDATE` from that context. To save detached state, an appropriate operation such as `merge` within a transaction and version control is needed.

### 8.4. Modifying Data in Java Does Not Mean Immediate Writing

Dirty checking does not mean:

- A SQL `UPDATE` runs on every setter call.
- Changes are committed and visible to other transactions.
- The provider is guaranteed to update if the entity is detached/cleared before flush.
- Changes to transient/non-persistent fields will be written.

Both the context and the transaction must remain valid for changes to be synchronized.

## 9. `flush`, `commit`, and Transaction: Three Concepts to Distinguish

### 9.1. `flush` Is Synchronization, Not Transaction Confirmation

```java
Customer customer = em.find(Customer.class, 5L);
customer.rename("New Name");

em.flush(); // Sends appropriate pending changes to the database.
```

After `flush`, SQL statements may have been executed by the database **within the current transaction**, yet the transaction can still roll back. Therefore, `flush()` **does not equal `commit()`**.

Flow:

```text
Java managed entity
       |
       | customer.rename(...)
       v
Persistence context has pending changes
       |
       | em.flush()
       v
SQL UPDATE sent to DB inside transaction
       |
       +------> rollback: DB does not confirm changes
       |
       +------> commit: changes are confirmed
```

Depending on the environment, calling `flush` without an appropriate transaction can lead to `TransactionRequiredException` or disallow synchronization. Do not call `flush` as a substitute for a transaction.

### 9.2. Commit Typically Triggers Flush

In a valid JPA transaction, upon commit, the provider must normally synchronize pending changes to complete the transaction. Therefore:

```java
customer.rename("New Name");
// Transaction commits when service completes.
```

is usually sufficient; there is no need to call `em.flush()` manually after every setter. Manual `flush` is useful when you want to:

- Detect constraint errors earlier before commit.
- Ensure SQL is sent before running an operation that depends on that data in the same transaction.
- Control synchronization points in batch processing.
- Observe SQL in learning examples.

However, early flushing also has a cost and can alter when exceptions occur. Do not overuse `flush` inside every loop unnecessarily.

### 9.3. Flush Modes AUTO and COMMIT

JPA provides:

```java
em.setFlushMode(FlushModeType.AUTO);
em.setFlushMode(FlushModeType.COMMIT);
```

Overview:

| Flush Mode | Meaning |
|---|---|
| `AUTO` | The provider must ensure changes that need to be visible to relevant queries are reflected per this mode's contract; it may flush before queries or use another mechanism |
| `COMMIT` | Emphasizes synchronizing at commit; the impact of unflushed changes on query results before commit is not fully portably specified |

Do not build business logic assuming "`COMMIT` will definitely ignore all changes until transaction end" or "`AUTO` always flushes on every query call". Specific optimization behavior and SQL are decided by the provider within the JPA contract.

### 9.4. Transaction Does Not Mean Persistence Context

Two definitions:

- **Transaction:** atomic commit/rollback unit of data changes.
- **Persistence context:** set of managed entity instances and state awaiting synchronization.

Situations exist where a persistence context outlives a single transaction, such as an **extended persistence context** or an application-managed EntityManager that remains open. Conversely, with a transaction-scoped context, the context's lifetime is normally tied to the transaction.

Simply having an "open" transaction does not automatically make every POJO created on the thread managed. They still must go through appropriate persistence operations or association cascades.

## 10. Resource-Local EntityManager: Complete Example

Here is a JPA SE example managing transactions manually:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public final class CustomerService {

    private final EntityManagerFactory emf;

    public CustomerService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public Long createCustomer(String name, String email) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Customer customer = new Customer(name, email);

                // New -> Managed.
                em.persist(customer);

                // Early sync to illustrate the flush point
                // and reading the identifier after flush.
                em.flush();

                Long id = customer.getId();

                tx.commit();
                return id;
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    public void renameCustomer(Long id, String newName) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Customer customer = em.find(Customer.class, id);
                if (customer == null) {
                    throw new IllegalArgumentException(
                        "Customer not found"
                    );
                }

                // Managed entity -> dirty checking.
                customer.rename(newName);

                tx.commit(); // Provider synchronizes changes.
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }
}
```

Key takeaways:

1. The factory is provided externally and usually lives long in the application.
2. Each method creates an `EntityManager` appropriate for the unit of work.
3. `EntityTransaction` is used for **resource-local transactions**, not JTA container-managed handling.
4. Entities in the method are managed by that `em`'s context.
5. After `em.close()`, do not continue calling APIs on `em`; any entities returned outside (if any) are no longer managed by the closed context.
6. If a persistence operation fails causing a rollback, do not assume managed state still safely reflects the database; end the unit of work and use a new context when needed.

The example aims to explain lifecycle, not to cover the full exception hierarchy or transaction retry logic in production systems.

## 11. Container-Managed EntityManager: Practical Differences

In a Jakarta EE environment, an application can inject:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;

public class CustomerApplicationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void renameCustomer(Long id, String newName) {
        Customer customer = em.find(Customer.class, id);
        customer.rename(newName);
    }
}
```

In a suitable JTA/container environment, transactions are managed by the container. When the method succeeds and the transaction commits, JPA synchronizes the state of managed entities.

Here:

- Application code does not manually create a new `EntityManager` per call.
- You do not call `em.getTransaction().begin()` on a container-managed JTA EntityManager.
- You do not call `em.close()` on a container-managed EntityManager owned by the container.
- `@PersistenceContext` provides a reference to interact with the context bound by the container according to scope and transaction.

In Spring, the common mechanism is injecting `@PersistenceContext` or repositories and using Spring's `@Transactional`; detailed lifecycle is coordinated by the Spring transaction infrastructure. **The conceptual model is the same**, though you should not arbitrarily mix Jakarta EE, Spring, and JPA resource-local transaction orchestration APIs.

### 11.1. Multiple Services in the Same Transaction Can Share the Context

Suppose Service A loads Customer#5 and Service B also loads Customer#5 within **the same transaction-scoped persistence context**:

```text
Transaction T
   |
   +--> Service A uses EntityManager proxy
   |       -> find(Customer, 5)
   |       -> managed Customer instance A
   |
   +--> Service B uses EntityManager proxy
           -> find(Customer, 5)
           -> same managed instance A
```

In a JTA container-managed transaction-scoped context, the persistence context can propagate among `EntityManager`s participating in the same persistence unit/transaction per container rules. Thus a single transaction maintains a unified view of identity.

Do not rely solely on **the variable name em** to conclude there are different contexts. What matters is the scope and transaction to which the provider/container attached the operations.

### 11.2. Context Scope Is Not Identical to HTTP Request Scope

In a web application:

```text
HTTP request
  -> Controller
  -> Service @Transactional
       -> EntityManager / Persistence Context
       -> Database transaction
  -> DTO response
```

A transaction typically wraps a service method, not necessarily the entire request. If a response serializer accesses a lazy association after the transaction/context closes, a lazy initialization error can occur or unintended queries can fire if the context remains open.

You should determine data needs inside the service/query and use DTOs and appropriate fetch plans rather than assuming every entity returned to the API remains managed.

## 12. Transaction-Scoped and Extended Persistence Context

A persistence context can be managed under different scope types. This distinction explains why an entity may remain managed or become detached after a transaction.

### 12.1. Transaction-Scoped Persistence Context

Commonly encountered in JTA/container-managed applications:

```java
@PersistenceContext(
    type = PersistenceContextType.TRANSACTION
)
private EntityManager em;
```

This is the default for many suitable injection cases.

General meaning:

- The context is bound to the transaction.
- Managed entities reside in the context bound to that transaction.
- When the transaction ends, entities are no longer managed by the transaction-scoped context as before.
- In another transaction, the application may have to reload or merge entities.

Not every `EntityManager` in the same JVM shares this context; the condition is participating in the same persistence unit/transaction per environment rules.

### 12.2. Extended Persistence Context

An **extended persistence context** can survive across **multiple transactions**, commonly used in *long-running conversation* models with suitable container components such as stateful session beans.

An example declaration in a supported Jakarta EE environment:

```java
import jakarta.ejb.Stateful;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@Stateful
public class CustomerEditConversation {

    @PersistenceContext(
        type = PersistenceContextType.EXTENDED
    )
    private EntityManager em;

    private Customer editing;

    public void beginEdit(Long customerId) {
        editing = em.find(Customer.class, customerId);
    }

    public void changeName(String name) {
        editing.rename(name);
    }

    // Another business method with an appropriate transaction
    // will decide when to save/commit changes.
}
```

This is a **scope illustration pattern**, not a complete production workflow. You should not apply an extended context to a singleton/shared service and treat it as thread-safe; extended contexts have specific lifecycle, concurrency, and transaction-association requirements.

Advantages can include preserving identity and state across multiple input steps. In return:

- Holds more managed entities longer, consuming memory.
- State can become stale relative to other users' transactions.
- Can cause optimistic locking conflicts to surface at commit.
- Requires explicit management of conversation end, edit cancellation, and rollback.
- Must not be used concurrently by multiple threads like an application-wide singleton.

### 12.3. Application-Managed Contexts Can Outlive Transactions

With `EntityManager em = emf.createEntityManager()`, the context bound to `em` exists for the lifetime of `em`, potentially spanning several transactions under application-managed configuration. This **does not turn changes outside a transaction into accepted database writes**; proper transactions and synchronization are still required to flush/commit.

Therefore:

> **The lifetime of an EntityManager, the lifetime of a persistence context, and the lifetime of a transaction are three timelines that can differ.**

## 13. `merge`: Restoring Detached State Without Managing the Original Object

A common scenario:

1. Request A loads Customer.
2. Transaction ends; the entity becomes detached.
3. Code modifies the detached Customer.
4. Request B wants to save that state.

A mistaken belief is thinking `merge` transitions the detached object itself back into managed state.

### 13.1. Illustrative Example

```java
Customer detached = ...; // Instance no longer managed.

detached.rename("Name from new request");

Customer managed = em.merge(detached);

System.out.println(detached == managed);
// Should not expect true if detached was not previously managed.

System.out.println(em.contains(detached)); // false.
System.out.println(em.contains(managed));  // true.
```

`merge` copies state onto an instance **managed by the current context**, then returns that instance. The `detached` object remains detached.

Picture:

```text
Detached Customer (object D)
    id = 5
    name = "New Name"
          |
          | em.merge(detached)
          | copy state
          v
Managed Customer (object M) in context
    id = 5
    name = "New Name"
          |
          | flush/commit
          v
    UPDATE customer ...
```

In certain cases where the entity passed to `merge` is already managed, the provider may handle it differently. The safe rule is to **use the return value from `merge` as the managed instance for further operations**.

### 13.2. A Common Mistake After Merge

```java
Customer managed = em.merge(detached);

// WRONG intent:
detached.rename("Further edit after merge");
// Edits the original detached object, not the managed instance.
```

Correct fix:

```java
Customer managed = em.merge(detached);
managed.rename("Further edit on managed");
```

### 13.3. Merge Does Not Replace Business Validation

From an API request, do not accept an entire JSON entity and call `merge` without control:

```java
// Risky if the request contains fields not allowed to change:
em.merge(customerFromRequest);
```

This can accidentally overwrite data outside the user's update permissions or alter collections/associations unintentionally. A clearer update style is:

```java
Customer managed = em.find(Customer.class, customerId);
authorization.checkCanEdit(managed, currentUser);
managed.rename(request.newName());
```

The service edits only allowed attributes. When a detached graph genuinely needs merging, consider cascade merge, `@Version`, and data conflict handling carefully.

### 13.4. What If a New Entity Is Passed to Merge?

JPA can accept a new entity in `merge`, creating a new managed copy to persist per the lifecycle. Yet when you **want to create** a new entity with an auto-generated identity, `persist` usually expresses intent more clearly and avoids confusion with updating a detached entity. Do not call `merge` as an automatic "upsert" controlling all existence/non-existence cases in the database.

## 14. `remove`: Marking a Managed Entity for Deletion

### 14.1. Removing Within the Context

```java
Customer customer = em.find(Customer.class, 5L);

if (customer != null) {
    em.remove(customer);
}
```

After `remove`, the entity enters the removed lifecycle and the provider prepares to delete the row during transaction synchronization.

```text
Managed Customer#5
       |
       | em.remove(customer)
       v
Removed entity in context lifecycle
       |
       | flush / commit
       v
DELETE FROM customer WHERE id = ...
```

Do not infer that SQL executes immediately at the `remove` statement. Moreover, if the Customer row is still referenced by `PurchaseOrder`, FK/cascade/orphan rules may block deletion or require cleaning up links first.

### 14.2. Do Not Pass a Detached Object Directly to Remove

```java
Customer detached = ...;

em.remove(detached); // Not a portable way to delete when detached.
```

`remove` requires a managed entity per the JPA contract. Typically:

```java
Customer managed =
    em.find(Customer.class, detached.getId());

if (managed != null) {
    em.remove(managed);
}
```

Especially when deleting by ID from an API, there is no need to merge an entire detached graph and then remove; finding the managed entity, checking authorization, and removing is easier to control.

### 14.3. Removed State Is Not the Same as Detached State

- **Detached**: the entity is no longer tracked by the context; edits are not auto-written.
- **Removed**: the entity has been requested for deletion per lifecycle and may still participate in context processing until flush/transaction time.

Do not treat `em.contains(entity)` as sufficient to distinguish all lifecycle states. If you need to reason about operations already performed, manage service logic explicitly rather than relying on status flags not comprehensively exposed by the API.

## 15. `detach`, `clear`, and `close`: Three Ways to End Management

### 15.1. `detach(entity)` Detaches One Instance

```java
Customer c1 = em.find(Customer.class, 5L);
Customer c2 = em.find(Customer.class, 9L);

em.detach(c1);

System.out.println(em.contains(c1)); // false.
System.out.println(em.contains(c2)); // true.
```

After detaching, `c1` is no longer tracked by this context. If an association has cascade type `DETACH`, detaching can propagate to linked entities per mapping, so do not assume only a single object is affected in every graph.

`detach` is useful when you:

- Want to intentionally stop tracking a large entity.
- Want to prevent subsequent changes on that object from being flushed.
- Need batch processing with controlled memory.
- Want to demonstrate lifecycle to understand `merge`.

However, detach **does not mean deleting from the DB**, nor does it automatically refresh external data.

### 15.2. `clear()` Detaches All Entities

```java
Customer customer = em.find(Customer.class, 5L);
customer.rename("Unflushed name");

em.clear();

System.out.println(em.contains(customer)); // false.
```

`clear()` causes managed entities in the context to become detached. Pending changes **not yet synchronized may be lost**, because the context no longer manages the instance to flush those changes.

Therefore, if you want to keep changes before clearing, you usually need:

```java
em.flush(); // Synchronize pending SQL within transaction.
em.clear(); // Detach managed instances.
```

However, `flush()` followed by `clear()` is still not `commit()`. If the transaction rolls back afterward, DB changes can still be undone.

### 15.3. `close()` Closes an Application-Managed EntityManager

```java
EntityManager em = emf.createEntityManager();

try {
    Customer c = em.find(Customer.class, 5L);
} finally {
    em.close();
}
```

When an application-managed `EntityManager` is closed properly per its lifecycle:

- Do not call further normal persistence operations on the closed `em`.
- The associated persistence context is no longer used to manage entities as before.
- Instances held outside the context will no longer be automatically dirty-checked by the closed context.
- Uninitialized lazy associations may no longer be loadable without an appropriate context.

Note: a container-managed `EntityManager` is a resource owned by the container; application code must not arbitrarily close it like an application-managed instance.

### 15.4. Comparing the Three Operations

| Command | Detachment Scope | EntityManager Still Usable? | Pending Changes |
|---|---|---|---|
| `detach(entity)` | One entity and applicable DETACH cascades | Yes | Unflushed changes on detached entity are no longer synced by this context |
| `clear()` | Entire persistence context | Yes | Unflushed changes may be lost |
| `close()` | Ends application-managed EM/context lifecycle | No | Must not be used instead of commit/flush; transaction must end properly |

All three differ from `remove`. `remove` aims to **delete rows**, whereas detach/clear/close primarily change **the management relationship between Java objects and the context**.

## 16. `refresh`: When Context State Differs from the Database

Suppose transaction A loads Customer#5. Then transaction B updates Customer#5's name and commits. Context A still holds the instance with the old name.

```java
Customer customer = em.find(Customer.class, 5L);

// Another transaction may have updated the corresponding row.

em.refresh(customer);
```

`refresh` requests reloading the managed entity's state from the database, according to the context/transaction and appropriate lock/fetch mechanisms.

Caution:

- `refresh` can **overwrite local unflushed changes** on the managed entity.
- If the row has disappeared or encounters a conflict/constraint, the provider may throw an appropriate exception.
- Refresh is not a mechanism that solves every concurrency problem.
- If avoiding stale data in a workflow is needed, examine transaction isolation, `@Version`, and unit-of-work design.
- For associations with `REFRESH` cascade, reloading can propagate to linked entities per mapping.

### 16.1. Example Conflict with Dirty Changes

```java
Customer customer = em.find(Customer.class, 5L);
customer.rename("Name A");

// Refreshing may discard the unflushed "Name A" edit:
em.refresh(customer);
```

If the goal is to save "Name A", do not call refresh expecting the provider to reconcile it automatically. If the goal is to discard local edits, refresh can be an intentional option.

### 16.2. Refresh Differs from Clear Then Find

Two approaches:

```java
em.refresh(customer);
```

and:

```java
em.clear();
Customer reloaded = em.find(Customer.class, 5L);
```

differ:

- `refresh` applies to a **specific managed instance**, preserving its Java reference in the context.
- `clear` detaches **all** managed entities, and `find` may then return a **new instance**.
- `clear` can discard pending changes of many other entities.
- Both must still account for transactions, cache/fetch plans, and isolation.

Do not call `clear` just to "refresh one entity" if the context holds important changes on many other entities.

## 17. getReference and Lazy Associations Still Depend on the Context

`getReference` can return a reference to an entity by ID without loading the full row yet:

```java
Customer customerRef =
    em.getReference(Customer.class, 5L);

PurchaseOrder order = new PurchaseOrder(
    customerRef,
    new BigDecimal("150000.00")
);

em.persist(order);
```

In some providers, using a reference lets you declare a foreign key without first running a `SELECT` to fetch the full Customer. However:

- The provider may choose to query at reference acquisition time or when attributes are accessed.
- If the ID does not exist, `EntityNotFoundException` or an FK error can appear at the appropriate time; do not treat `getReference` as confirming entity existence.
- Lazy proxies/references depend on an active persistence context still able to fetch data.
- Access permission and business existence checks still need to be performed by the service.

### 17.1. Accessing Associations After the Context Closes

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
em.close();

// If order.customer has not been loaded,
// accessing customer.name here can fail.
String name = order.getCustomer().getName();
```

This is a common cause of provider lazy initialization errors: the main entity was read, yet the association still requires a query that the context can no longer serve.

The solution is not blindly calling `persist`/`merge`. Organize queries with an appropriate fetch plan or convert to DTOs within active transaction/context boundaries.

### 17.2. Loaded Differs from Managed

An entity can have all its fields populated in Java while detached. Conversely, a proxy/entity reference can be managed by the context while associations or some state are not fully loaded yet.

Therefore, distinguish:

- **Managed?** Does the context track the instance?
- **Loaded?** Have the needed data attributes been loaded?
- **Database up-to-date?** Does the state still reflect the current row?
- **Committed?** Has the transaction confirmed the changes?

These are four distinct questions.

## 18. Queries, Projections, and Managed Entities

### 18.1. Entity Queries Return Managed Instances

```java
List<Customer> customers = em.createQuery(
    "select c from Customer c where c.name like :prefix",
    Customer.class
)
.setParameter("prefix", "An%")
.getResultList();
```

The result contains entity instances managed by the persistence context (when running the query under appropriate conditions).

```java
for (Customer customer : customers) {
    customer.rename(customer.getName().toUpperCase());
}
```

If the transaction permits writes, these changes can be flushed. This is both an advantage of JPA and a risk if a service intended only to read accidentally mutates entities.

### 18.2. Scalar and DTO Queries Do Not Create Managed Result Entities

```java
List<String> names = em.createQuery(
    "select c.name from Customer c",
    String.class
).getResultList();
```

`names` contains strings, not managed entities.

With a DTO:

```java
List<CustomerSummary> summaries = em.createQuery(
    """
    select new com.example.persistence.CustomerSummary(c.id, c.name)
    from Customer c
    """,
    CustomerSummary.class
).getResultList();
```

`summaries` are not dirty-checked. Even though the query runs on the same EntityManager, constructing a record/DTO does not register it in the persistence context.

### 18.3. EntityManager Does Not Expose All Loaded Rows via a Public Structure

A persistence context typically retains loaded/managed entities, causing memory to grow with entity count. However, JPA has no standard API like:

```java
List<Object> allManagedEntities = em.getAllManagedEntities();
```

That API **does not exist** in standard JPA. If internal statistics are needed, providers may offer proprietary APIs, though business logic should not depend on internal structures.

### 18.4. Bulk Update/Delete Bypass Managed State

For example:

```java
int changed = em.createQuery(
    """
    update Customer c
    set c.name = :name
    where c.email like :domain
    """
)
.setParameter("name", "Unknown")
.setParameter("domain", "%@example.com")
.executeUpdate();
```

Bulk JPQL updates operate directly on the database according to query rules and **do not automatically synchronize the state of already-loaded managed Customers** like a loop calling setters. This can leave stale data in the persistence context.

With bulk operations, the application must manage context boundaries, refresh/clear, or appropriate re-reading workflows. If the entity has `@Version`, bulk updates also do not automatically apply full optimistic locking semantics like entity-level updates; handle versions manually or differently per business needs if required.

## 19. Entity Relationships: The Context Manages Instances, Not Just a Single Table

A persistence context can hold entities of multiple types:

```text
Persistence Context:
    Customer#5  ------------+
        |                   |
        +-- orders          v
                      PurchaseOrder#27
                              |
                              +-- customer -> Customer#5
```

If the association is loaded and points to Customer#5, JPA uses the same managed Customer identity in the context.

For example:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
Customer customer = em.find(Customer.class, customerId);

// If order.customer references the same Customer identity,
// the provider manages the relationship with that managed identity.
```

There are two separate issues:

1. **Object identity/management:** the context identifies Customer#5 consistently.
2. **Mapping ownership:** the `PurchaseOrder.customer` attribute holds the FK `customer_id` and determines the link when writing.

JPA does not automatically keep both Java references of a bidirectional relationship synchronized if code mutates only one side. For bidirectional relationships, applications should provide helper methods updating both owning and inverse sides. The persistence context handles entity identity and state management; **it does not enforce every business invariant of the object graph**.

### 19.1. Cascades Can Expand the Set of Managed Entities

If you `persist` an aggregate root with `PERSIST` cascade to related entities, the context can take over managing multiple instances. With `merge`, `MERGE` cascade can copy the state of a deep graph.

Do not enable `CascadeType.ALL` on every association just wanting "everything managed". Especially with `@ManyToMany` between independent entities, `REMOVE` cascade can accidentally delete target entities still referenced elsewhere.

### 19.2. The Provider Holds References, So Memory Can Grow

A context loading 50,000 Customers and associated PurchaseOrders can retain many instances, snapshots, and collection wrappers. The garbage collector cannot normally reclaim objects still referenced by the context.

Therefore, when processing large volumes, consider streaming/paging, batched flush/clear, projections, or specialized processing approaches.

## 20. Batch Processing and Managing Persistence Context Size

### 20.1. Risk When Persisting Tens of Thousands of Entities

Simple example:

```java
for (int i = 0; i < 100_000; i++) {
    em.persist(new Customer(
        "Customer " + i,
        "customer" + i + "@example.com"
    ));
}
```

Even when JDBC batching is configured, the persistence context can retain a huge number of managed instances. Beyond the entities, the provider must also manage identities, snapshots, and pending operations.

Memory and flush duration can grow steadily, especially when each entity has multiple associations.

### 20.2. Flush and Clear in Batches

One approach with an application-managed EntityManager inside a transaction:

```java
int batchSize = 100;

for (int i = 1; i <= 10_000; i++) {
    Customer customer = new Customer(
        "Customer " + i,
        "bulk" + i + "@example.com"
    );
    em.persist(customer);

    if (i % batchSize == 0) {
        em.flush();
        em.clear();
    }
}

em.flush();
em.clear();
```

Meaning:

- `flush` sends pending changes to the database.
- `clear` releases management of instances, helping limit context size.
- After the loop, still flush for the remaining batch if the total is not evenly divisible.
- The snippet assumes **an open transaction**; commit or rollback must be handled by an appropriate external transaction mechanism.

However, there are limitations:

- `clear` detaches every entity, including other entities the service still needs to keep using.
- Do not retain references to detached entities, modify them, and expect automatic saving.
- If cascades/associations span across batches, manage identities and write ordering carefully.
- IDENTITY generation can restrict INSERT batching capabilities in some providers/databases.
- An overly large transaction can still pressure transaction logs/locks; flush/clear **does not shorten the transaction**.
- If data permits, you can split into multiple explicit transactions per batch to reduce load, accepting partial-commit semantics.

### 20.3. Paging and Projections for Read Tasks

Instead of:

```java
List<Customer> all = em.createQuery(
    "select c from Customer c",
    Customer.class
).getResultList();
```

you can paginate and select only needed columns, or use DTO projections if dirty checking is not needed.

For example:

```java
List<CustomerSummary> page = em.createQuery(
    """
    select new com.example.persistence.CustomerSummary(c.id, c.name)
    from Customer c
    order by c.id
    """,
    CustomerSummary.class
)
.setFirstResult(0)
.setMaxResults(100)
.getResultList();
```

DTO queries do not add each record to the persistence context as a managed entity. When processing millions of rows, keyset pagination or streaming strategies may fit better than large offsets, depending on the database and provider.

## 21. EntityManager Is Not Thread-Safe and Should Not Be a Singleton

A serious mistake:

```java
public class UnsafeSharedService {
    private static EntityManager em; // Should not be shared like this.
}
```

`EntityManager` and persistence contexts typically hold mutable state. Sharing an application-managed EntityManager across requests/threads can cause:

- `persist`, `remove`, and `clear` operations overwriting one another's state.
- Managed entities across requests mixing state.
- Errors due to incorrect thread transaction association.
- Stale or inconsistent data.
- Connection/resource contention and unpredictable exceptions.

**`EntityManagerFactory` is the component designed to be shared** across threads. EntityManagers/contexts should be used within units of work and concurrency scopes supported by the container/framework.

### 21.1. Is Injecting EntityManager into a Singleton Service Always Wrong?

Not necessarily. In Spring/Jakarta EE, what gets injected may be a **framework-managed proxy/reference**, routing operations to the EntityManager/context matching the current transaction/thread. That is completely different from manually creating:

```java
private final EntityManager em = emf.createEntityManager();
```

and reusing that single instance for every request inside a singleton.

Therefore, distinguish an **application-managed EntityManager instance** from a **container/framework-managed injected proxy**, rather than jumping to conclusions from the Java field type alone.

### 21.2. Avoid Using Managed Entities as a Global Cache

A managed entity should not be kept as a singleton or stored in a global `Map<Long, Customer>` for multiple requests to mutate directly. Once the old context closes, it becomes detached; keeping the context open long causes leaks and concurrency problems.

If customer information needs caching, use immutable DTOs or an application cache with explicit invalidation policies; do not default to exploiting JPA managed entities as a global mutable cache.

## 22. Optimistic Locking and the Difference Between Context and Database

### 22.1. Two Independent EntityManagers Updating the Same Row

Suppose:

```text
Customer id = 5
name    = "An"
version = 3
```

Two transactions:

```text
Transaction A / PC-A             Transaction B / PC-B
----------------------------     ----------------------------
Load Customer#5, version 3       Load Customer#5, version 3
Rename "An A"                    Rename "An B"
Flush/commit                     Flush/commit
DB version increments to 4       Version 3 no longer matches
                                 -> optimistic conflict
```

Each context manages **a separate Java instance** for Customer#5. The identity map guarantees consistency only **within each context**, without locking out other transactions.

With `@Version`:

```java
@Version
private long version;
```

the JPA provider can detect stale updates and throw `OptimisticLockException` at the appropriate flush or commit. The application needs to handle conflicts by reporting errors, reloading, controlled retries, or data reconciliation rules.

### 22.2. Without `@Version`

Without versioning, depending on transaction isolation and the provider, two updates can cause a **lost update** or one transaction overwriting another's results. A persistence context does not automatically make concurrent updates safe.

Choose an appropriate concurrency mechanism:

- Optimistic locking (`@Version`).
- Pessimistic locking in use cases that require it.
- Database unique/FK constraints.
- Suitable transaction isolation.
- API semantics and conflict resolution.

### 22.3. `refresh` Does Not Replace Concurrency Handling

If a user is editing a long form, calling `refresh` before saving can discard the state being edited. To check for newer data, use versions/ETags or an appropriate mechanism and let the user decide.

**Identity within one context** and **synchronization across users** are two different problems.

## 23. Unsynchronized Persistence Context: Extended Knowledge

JPA provides `SynchronizationType` for managing synchronization between a context and a JTA transaction in supported scenarios.

Example in a container environment:

```java
@PersistenceContext(
    synchronization = SynchronizationType.UNSYNCHRONIZED
)
private EntityManager em;
```

An unsynchronized persistence context can hold managed entities yet **not automatically join transaction synchronization** until explicitly requested to join per JPA rules:

```java
em.joinTransaction();
```

Key points:

- **Managed does not mean permitted to flush immediately** while the context has not joined the necessary transaction.
- `joinTransaction()` joins the current JTA transaction; it does not replace beginning/committing a transaction.
- Transaction scope semantics and availability of unsynchronized contexts depend on the JTA/container environment.
- This is an advanced feature, not a default way to disable dirty checking or avoid flushing in ordinary CRUD applications.

This adds another level of distinction:

```text
Entity managed?          -> Does the persistence context manage the instance?
Context synchronized?    -> Has it joined the JTA transaction to flush?
Transaction committed?   -> Has the DB confirmed the changes?
```

The three answers can differ. This demonstrates why EntityManager, context, and transaction cannot be equated.

## 24. Common Misconceptions

### 24.1. "EntityManager is the database connection"

**False.** EntityManager is a JPA API tied to a persistence context. The provider can borrow/release JDBC connections according to transaction timing and connection management, without necessarily holding a single connection throughout every EntityManager's lifetime.

### 24.2. "Having an ID means the entity is managed"

**False.** Managed state depends on the persistence context. A DTO, detached entity, or POJO with an ID is not automatically managed.

### 24.3. "Calling find twice across two EntityManagers always returns the same Java object"

**False.** The identity map is scoped only to a persistence context. Two independent contexts can return two Java instances with the same ID.

### 24.4. "`find` always queries the database"

**False.** If the entity is already managed in the context, `find` can reuse the instance. However, a new JPQL query may still require SQL to determine the result set.

### 24.5. "`persist` executes INSERT immediately"

**Not always true.** SQL may wait until flush/commit or run early due to ID generation/constraints/provider. Do not rely on a fixed SQL timing.

### 24.6. "After calling a setter, you must call `save/update`"

**No for normal managed entities.** Dirty checking allows the provider to synchronize state within a transaction. If the object is detached, it is a different story.

### 24.7. "`merge` turns the passed-in object into a managed one"

**False.** `merge` returns a managed instance. The original detached object remains detached.

### 24.8. "`remove` can accept any object with an ID"

**Not portable.** You must use a managed entity or an appropriate operation to transition/find the managed instance.

### 24.9. "`flush` is equivalent to `commit`"

**False.** Flush sends changes to the database within the transaction; commit confirms the transaction. After flushing, rollback is still possible.

### 24.10. "`clear` only clears cache and does not affect pending updates"

**False.** Clear detaches entities, and unflushed changes can be lost. Consider flushing before clearing if pending changes must be kept.

### 24.11. "`close` deletes the corresponding rows"

**False.** Close ends the EntityManager's lifecycle, not an entity deletion operation. `remove` expresses deletion intent.

### 24.12. "A managed entity always reflects the latest data in the DB"

**False.** It can become stale after another transaction updates the DB. Understand isolation, refresh, and concurrency control.

### 24.13. "Every linked object automatically becomes managed"

**False.** Cascades and operation semantics determine which entities become managed; a Java object graph does not automatically turn every POJO into a persistent entity.

### 24.14. "DTOs returned from JPQL are also dirty-checked"

**False.** DTO/scalar results are not managed entities. They do not participate in the persistence context in the entity-lifecycle sense.

### 24.15. "EntityManager is thread-safe because it is injected into a singleton service"

**Faulty reasoning.** An application-managed EM is not thread-safe. An injected framework proxy works safely by routing contexts per transaction/thread, not because an EM instance itself is thread-safe.

### 24.16. "Lazy proxies can always load after the context closes"

**False.** Accessing unloaded data can fail when no suitable context/session remains.

### 24.17. "Bulk JPQL update updates existing managed objects too"

**False.** Bulk DML does not automatically synchronize already-managed state like normal setters; refresh/clear or context boundary coordination is required.

### 24.18. "Extended context is a way to use EntityManager globally without transactions"

**False.** Extended scope retains the context across transactions yet still obeys JTA, concurrency, synchronization, and lifecycle rules. It is not a global thread-safe session.

### 24.19. "With a persistence context, `@Version` is unnecessary"

**False.** The identity map resolves identity within one context; version helps detect conflicts across independent transactions/contexts.

## 25. Decision Table by Operation

| Scenario | Appropriate Approach | Reason |
|---|---|---|
| Create new Customer | `new` then `em.persist` in transaction | Enters new instance into managed lifecycle |
| Edit Customer found via `find` in transaction | Call business method on managed instance | Dirty checking synchronizes state |
| Have detached entity to merge | `Customer managed = em.merge(detached)` | Receive managed copy to continue working |
| Delete entity by ID | `find` managed, check permissions, `remove` | Delete per proper lifecycle |
| Want to stop tracking one instance | `detach` | Stop dirty-checking that instance |
| Want to stop tracking all | `flush` when needed, then `clear` | Avoid unintentionally losing pending changes |
| End an application-managed EM | `close` after proper transaction handling | Release lifecycle resources |
| State is stale compared to DB | Intentional `refresh` | Reload managed state, may overwrite local changes |
| Need display-only data | DTO/scalar projection | Avoid hydrating full managed entities |
| Read large number of entities | Paging/projection or batched flush-clear | Control memory and queries |
| Multiple concurrent requests | Appropriate unit of work/context per request | Avoid sharing mutable EM |
| Two users edit same row | Appropriate `@Version`/locking | Separate contexts do not prevent lost updates |
| Need lazy association | Fetch plan or DTO inside transaction | Avoid access outside context |
| Bidirectional relationship | Helper updating owning + inverse side | Keep object graph and FK consistent |

## 26. Practice Exercises with Suggested Answers

### Exercise 1: Two Variables and One Identity

```java
Customer a = em.find(Customer.class, 8L);
Customer b = em.find(Customer.class, 8L);
```

**Question:** Within one persistence context, is `a == b` true? What if called from two independent EntityManagers?

**Hint:** Within the same context, one persistent identity corresponds to one managed instance, so `a == b` is true if the entity exists. Across two independent contexts, Java references are not required to match; they are usually two different objects.

### Exercise 2: Managed But Not Yet Committed

```java
Customer customer = new Customer("Bình", "binh@example.com");
em.persist(customer);
boolean managed = em.contains(customer);
```

**Question:** Can you conclude the row has been committed to the database solely from `managed == true`?

**Hint:** No. Being managed is a context state; SQL may not have flushed and the transaction has not committed.

### Exercise 3: Editing an Entity Returned by find

```java
Customer c = em.find(Customer.class, 5L);
c.rename("New Name");
```

**Question:** Why is there no `em.update(c)` yet the name can still be saved?

**Hint:** JPA dirty checking on managed entities. When the transaction synchronizes/commits, the provider can emit an `UPDATE`.

### Exercise 4: Merging Detached

```java
Customer d = detachedCustomer;
Customer m = em.merge(d);

d.rename("Final Name");
```

**Question:** Is the final rename guaranteed to be saved?

**Hint:** No. `d` remains detached; you should continue modifying `m`, the managed instance returned by `merge`.

### Exercise 5: Clear Before Flush

```java
Customer c = em.find(Customer.class, 5L);
c.rename("Needs Saving");
em.clear();
```

**Question:** What can happen?

**Hint:** If the change has not been flushed, clear detaches the entity and the pending change may be lost. If it needs to be kept, flush within an appropriate transaction before clearing.

### Exercise 6: Flush Is Not Commit

```java
c.rename("A");
em.flush();
tx.rollback();
```

**Question:** Must the database retain the name "A"?

**Hint:** No. Flush sends SQL inside the transaction; rollback cancels database changes made in that transaction.

### Exercise 7: Entity Query vs. Projection

```java
List<Customer> entities = em.createQuery(
    "select c from Customer c", Customer.class
).getResultList();

List<String> names = em.createQuery(
    "select c.name from Customer c", String.class
).getResultList();
```

**Question:** Which result contains managed entities?

**Hint:** `entities`. `names` contains only scalar strings, not dirty-checked.

### Exercise 8: Loading After Context Closes

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 10L);
em.close();

String name = order.getCustomer().getName();
```

**Question:** Why can an error occur?

**Hint:** `order.customer` may be an unloaded LAZY association. There is no longer an appropriate persistence context to fetch data. Use a query/fetch plan/DTO while the context is open.

### Exercise 9: Two Transactions Editing Concurrently

Transaction A and B both read Customer#5 version 1. A commits first. B proceeds to commit an old value.

**Question:** Does the identity map prevent this conflict?

**Hint:** No. The two contexts have separate instances. `@Version`/optimistic locking can detect the conflict; retry/reconciliation handling is required.

### Exercise 10: Batch of 10,000 Records

A service creates 10,000 Customers in one transaction without clearing the context.

**Question:** What is the resource risk and an appropriate mitigation?

**Hint:** The context can retain many managed instances/snapshots, increasing heap usage and flush cost. You can flush + clear in batches or use an appropriate bulk approach, while also considering transaction splitting and IDENTITY generation.

### Exercise 11: Persistence Context and Entity Graph

Service A loads Customer#5. Service B in the same transaction-scoped context queries Customer#5 and links a PurchaseOrder.

**Question:** Are there two managed Customer objects with the same ID?

**Hint:** Within the same context, no. The query may run new SQL, yet entities with the same identity must be unified onto one managed Java instance.

### Exercise 12: Bulk Update Making the Context Stale

```java
Customer c = em.find(Customer.class, 5L);

em.createQuery(
    "update Customer c set c.name = 'Unknown' where c.id = 5"
).executeUpdate();

String name = c.getName();
```

**Question:** Is `name` guaranteed to be `Unknown`?

**Hint:** No. Bulk JPQL does not update existing managed instances like normal setters. You may need to refresh/clear or organize a new transaction to observe synchronized state.

### Exercise 13: Is EntityManager a Singleton?

A web service manually creates `EntityManager em = emf.createEntityManager()` inside a singleton constructor and reuses it across requests.

**Question:** Is this safe?

**Hint:** No. Application-managed EntityManagers are not thread-safe; manage scope per unit of work or use an appropriate proxy/container-managed setup.

### Exercise 14: Detached Has an ID Yet `contains` Is False

```java
Customer d = ...; // id = 5, detached.
boolean result = em.contains(d); // false.
Customer m = em.find(Customer.class, 5L);
```

**Question:** Why do `d` and `m` have the same ID yet `contains(d)` is false?

**Hint:** `contains` checks whether **Java instance `d`** belongs to the current context. `m` is the context's managed instance; `d` remains detached.

### Exercise 15: Refresh When Local Changes Exist

```java
Customer c = em.find(Customer.class, 5L);
c.rename("Typing...");
em.refresh(c);
```

**Question:** Which change might the user lose?

**Hint:** `refresh` reloads DB state and can overwrite the unflushed "Typing...". Handle deliberately instead of refreshing unconditionally.

## 27. Summary: Four Questions Before Every JPA Operation

When debugging an entity, ask yourself:

1. **Is this instance managed in the current persistence context?** Check lifecycle, use `em.contains` when appropriate, and verify whether it came from `find`, `persist`, or `merge`.
2. **Is the persistence context still active and bound to an appropriate transaction?** A detached reference or a context not joined to a transaction will not behave like a managed entity participating in normal writes.
3. **Have changes been flushed and committed?** Java state, sent SQL, and confirmed data are three distinct stages.
4. **Did someone else modify the same data in another context/transaction?** An identity map does not guarantee latest updates across contexts; use `@Version`, locking, or refresh as needed.

Final cheat sheet:

| Concept | Question It Answers |
|---|---|
| `EntityManager` | Which API does the application use to perform JPA operations? |
| Persistence context | Which entity instances are managed, tracked, and identity-unified? |
| Managed entity | Can editing this object be dirty-checked and flushed? |
| Detached entity | Is the object still tracked by the current context? |
| `persist` | How is a new object brought under management? |
| `find` | How are entities located and managed identities reused? |
| `merge` | Which managed instance receives the copied state? |
| `remove` | Which managed entity is marked for deletion? |
| `flush` | When is context state synchronized to SQL? |
| `commit` / `rollback` | Does the database confirm or cancel the transaction? |
| `detach` / `clear` / `close` | When do entities leave the management scope? |
| `refresh` | How is state reloaded from the database? |
| `@Version` | How are update conflicts detected across contexts? |
| `EntityManagerFactory` | Which component creates and configures EntityManagers? |

**Conclusion:** The relationship between `EntityManager` and the set of managed entities is the foundation of JPA. `EntityManager` exposes persistence operations, while **the persistence context maintains the identity and lifecycle of managed entities**, tracks changes, and coordinates synchronization within transactions. By clearly distinguishing *managed* from *detached*, *flush* from *commit*, and *context* from *transaction*, you can explain why modifying a field sometimes saves automatically and sometimes does not, why `merge` returns a different object, and why an entity is guaranteed to be the same Java instance only **within the scope of one persistence context**, not across the entire application.
