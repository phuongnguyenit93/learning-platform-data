# Finding Entities with find and Behavior When an Entity Is Already Managed

In JPA, `EntityManager.find()` is the most direct way to retrieve an entity by its **primary key value**. When a record is found, the result is not merely a Java object holding data: it is also tied to the **persistence context**, where JPA manages the entity's identity, state, and changes.

A very important characteristic is: **if an entity with that key is already managed in the current persistence context, `find()` returns the existing managed instance**, rather than creating another independent Java object for the same entity. This explains why two calls to `find()` often yield `a == b` as `true`, why the second lookup may not trigger a `SELECT`, and why data returned by `find()` is not necessarily the latest update in the database.

This lesson covers `find()` syntax, the identity map / first-level cache, the managed entity lifecycle, dirty checking, the effects of transactions and caching, the differences between `find()` and `getReference()`, and common mistakes when using multiple EntityManagers or Spring Data JPA.

## 1. The Problem: Loading the Same Product Twice

Suppose the `products` table contains:

| id | sku | name | price |
|---:|---|---|---:|
| 42 | JAVA-042 | Java Fundamentals | 250000 |
| 43 | DB-043 | Database Design | 190000 |

JPA entity:

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 40)
    private String sku;

    @Column(nullable = false, length = 200)
    private String name;

    @Column(nullable = false, precision = 15, scale = 2)
    private BigDecimal price;

    @Version
    private Long version;

    protected Product() {}

    public Product(String sku, String name, BigDecimal price) {
        this.sku = sku;
        this.name = name;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public Long getVersion() {
        return version;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        this.name = newName;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        this.price = newPrice;
    }
}
~~~

Usage example:

~~~java
EntityManager em = entityManagerFactory.createEntityManager();
try {
    Product first = em.find(Product.class, 42L);
    Product second = em.find(Product.class, 42L);

    if (first != null) {
        System.out.println(first == second); // true
    }
} finally {
    em.close();
}
~~~

Both calls use **the same EntityManager**, meaning the same persistence context in this example. If Product ID 42 exists and is managed, both variables reference **the same Java object**.

Worth remembering: JPA maintains **one managed instance per entity identity within a single persistence context**. This is not a rule applying to all Java objects across the entire JVM or across all database sessions.

## 2. Syntax and Meaning of EntityManager.find()

Basic signature:

~~~java
<T> T find(Class<T> entityClass, Object primaryKey);
~~~

Where:

- `entityClass`: the JPA entity class to look up, e.g., `Product.class`.
- `primaryKey`: the primary key value of the entity, e.g., `42L` if `@Id` has type `Long`.
- The return type is the corresponding entity if found, or `null` if no entity with that key exists.
- The method searches **by primary key**, not by name, SKU, email, or other business fields.

For example:

~~~java
Product product = em.find(Product.class, 42L);

if (product == null) {
    throw new IllegalArgumentException("Product does not exist");
}

System.out.println(product.getName());
~~~

To search by SKU, use JPQL, Criteria API, or a repository query; do not use `find(Product.class, "JAVA-042")` unless SKU is actually the `@Id` field.

### 2.1. Other Overloads of find()

JPA also provides overloads to select a lock mode or pass properties/hints:

~~~java
Product p1 = em.find(Product.class, 42L);

Product p2 = em.find(
    Product.class,
    42L,
    LockModeType.OPTIMISTIC
);

Product p3 = em.find(
    Product.class,
    42L,
    java.util.Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
~~~

These overloads do not change the basic purpose: finding an entity by primary key in the EntityManager's management context. However, locks/hints have different meanings and require understanding the transaction/provider. In particular, cache hints do not automatically turn an existing managed entity into fresh database data; this will be analyzed in the freshness section.

### 2.2. What If Not Found?

~~~java
Product missing = em.find(Product.class, 999999L);

System.out.println(missing == null); // true if no such entity exists
~~~

`find()` **does not throw `EntityNotFoundException` by default just because the ID does not exist**. It normally returns `null`. However, other errors can still occur, for example:

- Passing a non-entity class or invalid primary key type: may throw `IllegalArgumentException`.
- Unable to access database: may throw `PersistenceException` or a provider exception.
- Lock cannot be acquired or version conflict: may throw locking/optimistic locking exceptions.
- Transaction failed or lock mode conditions not met: may throw transaction exceptions.

Do not write code assuming every `find()` call has only two outcomes: success or `null`. Design handling appropriate to the service layer and actual error cases.

### 2.3. Why Use Long Instead of Arbitrary int or String?

If an entity declares:

~~~java
@Id
private Long id;
~~~

then the key passed must be of a compatible type, e.g., `42L`. Do not assume a string value `"42"` will be safely auto-converted to `Long` by the provider. The JPA API has the right to reject a mismatched key type.

If the ID is mapped as a string:

~~~java
@Id
private String sku;
~~~

then you can call `em.find(Product.class, "JAVA-042")` **only if** that class actually maps `sku` as `@Id`. Do not confuse a business key having `@Column(unique=true)` with the primary key.

## 3. What Is a Persistence Context?

A **persistence context** is the scope JPA uses to track managed entities. Each application-managed EntityManager is typically bound to one persistence context; in a container/Spring environment, an injected EntityManager may be a proxy routing to the actual context per transaction.

For an entity identity, the persistence context maintains one managed instance representing that identity:

~~~text
                 EntityManager / Persistence Context

                       Identity map
            +----------------------------------+
            | (Product.class, 42L)             |
            |            |                     |
            |            v                     |
            |     Product instance A           |
            |     id=42, name="Java..."        |
            |                                  |
            | (Product.class, 43L)             |
            |            |                     |
            |            v                     |
            |     Product instance B           |
            +----------------------------------+
                       |
                       v
                 Database products
                id=42 / id=43 / ...
~~~

Identity is defined by entity type and primary-key value. Two entities of different classes that happen to share the numeric ID 42 are not the same entity.

**A persistence context is not the database, not an application-wide singleton, and not a shared cache for all transactions.** It is the environment managing state, identity, and synchronization operations for a JPA unit of work.

### 3.1. Reference Identity Within the Same Context

~~~java
Product a = em.find(Product.class, 42L);
Product b = em.find(Product.class, 42L);

System.out.println(a == b); // true if a exists
~~~

If Product 42 is already managed, JPA does not create another Product object for the same identity in that context. This feature is commonly called the **identity map** or *first-level cache*.

Both Java variables can point to the same object, so changes through one variable are visible through the other:

~~~java
Product a = em.find(Product.class, 42L);
Product b = em.find(Product.class, 42L);

if (a != null) {
    a.rename("Java Fundamentals - 2nd Edition");
    System.out.println(b.getName());
    // "Java Fundamentals - 2nd Edition"
}
~~~

This change is a change to **the state of the same Java object**; when it is written to the database still depends on transactions and flushing.

### 3.2. Same Primary Key, Different Persistence Contexts

~~~java
EntityManager em1 = entityManagerFactory.createEntityManager();
EntityManager em2 = entityManagerFactory.createEntityManager();

try {
    Product fromEm1 = em1.find(Product.class, 42L);
    Product fromEm2 = em2.find(Product.class, 42L);

    if (fromEm1 != null && fromEm2 != null) {
        System.out.println(fromEm1 == fromEm2);
        // false across two independent EntityManagers/contexts

        System.out.println(
            fromEm1.getId().equals(fromEm2.getId())
        ); // true
    }
} finally {
    em1.close();
    em2.close();
}
~~~

Across two independent contexts, each context can have its own instance for the same record; this is the expected result. **JPA entity identity is not identical to Java reference identity at all times.**

Especially when working across controllers/services over multiple HTTP requests, do not use the `==` operator to check whether two entities loaded in different transactions represent the same record.

### 3.3. Is a Managed Entity Retained Forever?

No. An entity is managed only while it belongs to an active persistence context managing it. Operations such as `detach()`, `clear()`, `close()`, or termination of a container-managed context scope can cause the object to become detached.

EntityManager is also not automatically safe to share across multiple threads. In Java SE, each unit of work typically creates and closes its own EntityManager. `EntityManagerFactory` is designed to be shared and to create EntityManagers; do not share an `EntityManager` arbitrarily across multiple requests/threads.

## 4. Does find() Always Execute a SQL SELECT?

**No.** A `find()` call may need to access the database, yet if the entity is already managed in the persistence context, the provider can immediately return the existing instance without sending a new `SELECT`.

A common scenario:

~~~text
Step 1: em.find(Product.class, 42L)
        -> Context does not have Product 42 yet
        -> May send SELECT or retrieve data from an allowed cache
        -> Creates/obtains managed instance

Step 2: em.find(Product.class, 42L)
        -> Context already has Product 42
        -> Returns same instance
        -> Typically sends no new SELECT

Step 3: em.find(Product.class, 43L)
        -> Does not have Product 43 yet
        -> May need to load the corresponding data
~~~

**Not seeing SQL** when calling `find()` does not mean the code did not execute or the database is unnecessary. It may be using an entity already present in the context.

### 4.1. First-Level Cache Differs from Second-Level Cache

| Mechanism | Scope | Role | Default Level |
|---|---|---|---|
| Persistence context / first-level cache | Per JPA context | Holds managed instances, identity map, and dirty checking | Essential part of persistence context behavior |
| Second-level cache / shared cache | Can be shared across contexts per provider/config | Stores data reusable across contexts | Depends on provider, entity, and configuration |
| Query cache | Caches query results per provider | Can reduce cost of certain queries | Usually a provider-specific feature |
| Database cache | Inside DBMS | Speeds up page/index/query access | Managed by DBMS |

Important difference: the first-level cache **holds the managed objects of the current context**. Second-level cache does not mean two different EntityManagers necessarily return **the same Java object**. They still must manage instances within their own contexts.

### 4.2. Same Context: Finding Again Does Not Mean Refreshing

Suppose:

1. Transaction A loads Product 42 with name = "Java Book".
2. Transaction B updates Product 42's name to "Java Book Revised" and commits.
3. In context A, code calls `find(Product.class, 42L)` again.

If Product 42 is still managed, `find()` can return **the old instance** with the name from before B updated it. It does not reload the latest data by default.

This is an intentional consequence of the identity map and unit-of-work pattern, not a bug in `find()`. If refreshing is needed, choose a mechanism suited to the application's transaction, isolation, and concurrency requirements.

## 5. Behavior When the Entity Is Already Managed Before Calling find()

An entity can become managed before a `find()` call through several paths:

- Loaded by a prior `find()`.
- Loaded via a JPQL/Criteria query.
- Loaded through a relationship on another entity or navigation operation.
- Returned as the result of `merge()`.
- Added to the context by `persist()`, in the case of a new entity.
- Obtained via a reference and subsequently managed/initialized by the provider.

For an entity already managed with the same identity, `find()` returns the managed instance instead of creating a second new instance.

### 5.1. Query First, Find Later

~~~java
Product viaQuery = em.createQuery(
        "SELECT p FROM Product p WHERE p.id = :id",
        Product.class
    )
    .setParameter("id", 42L)
    .getSingleResult();

Product viaFind = em.find(Product.class, 42L);

System.out.println(viaQuery == viaFind); // true
~~~

The example assumes the entity exists and the query returns exactly one result. Even though two different retrieval paths were used, within the same context JPA maintains **one managed instance for the Product 42 identity**.

Remember: the JPQL statement may still execute SQL even when the context already manages the entity; JPA can reuse the managed instance in the result instead of creating a second object. **Identity reuse does not mean every JPQL query skips SQL.**

### 5.2. persist() First, find() Later

~~~java
EntityTransaction tx = em.getTransaction();

tx.begin();

Product created = new Product(
    "JAVA-NEW",
    "New Java Book",
    new BigDecimal("120000.00")
);

em.persist(created);
// ID may be assigned at different times depending on strategy.

em.flush(); // Synchronize INSERT, not yet committed.

Long id = created.getId();
Product found = em.find(Product.class, id);

System.out.println(created == found); // true

tx.commit();
~~~

The example uses an auto-generated ID and explicitly calls `flush()` before reading the key, to illustrate that the entity is already managed by the context and has an ID when retrieved. When the provider assigns an ID before flush differs among `IDENTITY`, `SEQUENCE`, UUID, or specific strategies; do not rely on an assumption that the ID is always available right after `new`.

For an entity just persisted and currently managed, calling `find()` with the existing ID has no reason to create a second instance for the same entity identity.

### 5.3. find() After Modifying a Managed Entity

~~~java
tx.begin();

Product p = em.find(Product.class, 42L);
if (p != null) {
    p.rename("Java Book Updated");

    Product foundAgain = em.find(Product.class, 42L);

    System.out.println(p == foundAgain); // true
    System.out.println(foundAgain.getName());
    // "Java Book Updated"
}

tx.commit();
~~~

The second `find()` sees the change **without needing a commit yet** because it is the same managed object. However, this **does not mean other users already see that value in the database**.

## 6. Managed Entities, Dirty Checking, and Transactions

JPA/Hibernate uses *dirty checking* to synchronize changes of managed entities. When an entity is loaded in a transaction and modified through business methods, the provider can detect changes and generate an `UPDATE` at flush/commit.

Java SE example with `RESOURCE_LOCAL`:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product = em.find(Product.class, 42L);

    if (product == null) {
        throw new IllegalArgumentException("Product 42 does not exist");
    }

    product.rename("Effective Java Persistence");

    tx.commit(); // Flush and commit per JPA mechanism.
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

There is no need to call `em.persist(product)` for an already managed entity. Nor is there a need to call `em.merge(product)` just to save the new name: dirty checking within the transaction handles synchronization.

### 6.1. Flush Differs from Commit

- **Flush**: synchronizes pending changes in the persistence context to the database via SQL INSERT/UPDATE/DELETE; does not by itself end the transaction.
- **Commit**: confirms transaction completion so data is committed per database rules.
- **Rollback**: cancels uncommitted transactional changes in the database, though referenced Java objects do not automatically revert to old values like an in-memory "undo".

For example:

~~~java
tx.begin();
Product p = em.find(Product.class, 42L);

p.rename("Draft name");

em.flush(); // SQL UPDATE may be executed here.
// If rolled back afterward, the database does not retain this UPDATE.

tx.rollback();
~~~

After a rollback, depending on the container/provider, the persistence context and in-memory entities may no longer be suitable for continuing work. In Java SE, you usually close the EntityManager and start a new unit of work instead of continuing to rely on the rolled-back object graph.

### 6.2. Can You Call find() Without Starting a Transaction?

In many cases, read operations such as `find()` can execute without explicitly beginning a transaction on an application-managed EntityManager. However:

- Some lock modes require an active transaction.
- Modifying an entity and expecting it to be written to the database without a transaction is wrong under the transaction model.
- In container environments, a transaction-scoped persistence context and how long objects stay managed depend on actual transaction/request scope.
- Consistent reads must be designed according to the use case's isolation and transactions, not merely the API's ability to read one row.

For business services with update operations, wrap all reading, validation, state mutation, and commit steps in an appropriate transaction.

## 7. Entity Lifecycle and the Result of find()

JPA entities are typically examined across four states:

| State | Meaning | Role of `find()` |
|---|---|---|
| **New/transient** | New Java object, not yet managed by context | Cannot look up by object reference as PK; only lookup by ID makes sense |
| **Managed** | Tracked by persistence context | For the same entity identity, `find()` returns that managed instance |
| **Detached** | Previously managed but no longer belongs to context | Another context can call `find()` to load a new managed instance, not "reattach" the old detached object |
| **Removed** | Entity marked for deletion in context | Do not use `find()` as a way to verify deletion committed; check transactions and corresponding state |

Diagram:

~~~text
    new Product(...)
          |
          | em.persist(...)
          v
       MANAGED  <------------- em.find(id)
          |                     |
          | em.detach(),        | entity is loaded into context
          | em.clear(),         |
          | em.close()          |
          v                     |
       DETACHED -- em.merge --> MANAGED COPY
          ^
          |
    Context closes or entity is detached

       MANAGED -- em.remove --> REMOVED
~~~

The diagram shows common paths; it does not mean every object must pass through every state in exact order.

### 7.1. detach(): Same ID, Old Object No Longer Managed

~~~java
Product detached = em.find(Product.class, 42L);

em.detach(detached);

Product managedAgain = em.find(Product.class, 42L);

if (managedAgain != null) {
    System.out.println(detached == managedAgain);
    // false in the scenario where it was detached and reloaded.
}
~~~

Once detached, the old Java object may still hold its ID and data. However, it is no longer tracked by `em`. A subsequent `find()` can create another managed instance for the same identity.

Do not rely on `detached == managedAgain` to determine whether they represent the same record. They are two Java instances, yet both represent Product ID 42.

### 7.2. clear(): Unmanaging Every Entity in the Context

~~~java
Product before = em.find(Product.class, 42L);

em.clear(); // Detach all managed entities.

Product after = em.find(Product.class, 42L);

if (before != null && after != null) {
    System.out.println(before == after); // false in the example.
}
~~~

`clear()` **does not delete database tables** and does not make old Java objects vanish. It simply removes the entities currently managed by the persistence context from its tracking scope.

An important point: if there are unflushed pending changes, `clear()` can cause them **not to be synchronized**. Do not call `clear()` arbitrarily after modifying entities without understanding flush/transaction state.

### 7.3. close(): Ending EntityManager Scope

~~~java
EntityManager em = emf.createEntityManager();
Product loaded;
try {
    loaded = em.find(Product.class, 42L);
} finally {
    em.close();
}

// loaded remains a Java object if referenced,
// but is no longer managed by the closed EntityManager.
~~~

With an application-managed EntityManager, closing the context ends tracking for those entities. In a later call with a new EntityManager, `find()` can create a different Java instance for the same PK.

### 7.4. merge() Returns a Managed Instance

~~~java
EntityManager nextEm = emf.createEntityManager();
EntityTransaction tx = nextEm.getTransaction();

try {
    tx.begin();

    Product managed = nextEm.merge(detached);

    // detached still does not automatically become managed.
    // The returned object is the one managed in nextEm.
    managed.rename("Name after merge");

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
} finally {
    nextEm.close();
}
~~~

`merge()` copies the detached entity's state into a corresponding managed instance, creating or finding that instance in the target context. The passed-in object **remains detached**. When a managed instance with the same identity already exists, the provider merges the state into that instance; this connects directly to the rule of one managed instance per identity/context.

**Do not automatically call `merge()` after every `find()`.** When an entity is already managed, doing so unnecessarily is redundant and can make code harder to understand.

## 8. find() and getReference(): Similarities and Differences

`EntityManager.getReference()` also takes an entity class and primary key:

~~~java
Product reference = em.getReference(Product.class, 42L);
~~~

However, its purpose differs from `find()`.

| Aspect | `find()` | `getReference()` |
|---|---|---|
| Common goal | Load entity by PK and use its data | Obtain a reference to an entity by PK without needing to read all attributes yet |
| When ID does not exist | Usually returns `null` | May throw `EntityNotFoundException` when accessing state, or immediately on call depending on provider |
| Can defer SQL? | Yes via context/shared cache | Can provide a reference/lazy proxy whose state is not yet loaded |
| Reading non-ID fields | Entity state is usually available to use | May force provider to load data and can fail if entity does not exist |
| Use with foreign key associations | Works, though may read more data than needed | Useful for assigning an association when a valid ID is known |

Example when creating an OrderLine that only needs to link an existing Product:

~~~java
Product productRef = em.getReference(Product.class, productId);
OrderLine line = new OrderLine(productRef, quantity);

em.persist(line);
~~~

The example assumes `OrderLine` has a `@ManyToOne Product` mapping and suitable constructor. In this situation, `getReference()` can avoid querying Product immediately if the provider only needs the PK to write the foreign key. **However, a nonexistent ID can still cause the transaction to fail due to a foreign key violation**; getReference does not replace business validation.

### 8.1. Proxies and Java Classes

Hibernate may use proxies for lazy references, so:

~~~java
reference.getClass() == Product.class
~~~

is not a check you can apply blindly in every configuration. A proxy may be a subclass or use another enhancement mechanism.

Similarly, `find()` can encounter an entity already managed as a proxy/reference. What matters is that the context preserves entity identity consistency; not every proxy implementation class detail works as guessed.

### 8.2. When Real Data Is Needed, Use find()

If business rules need to inspect `product.getPrice()` or `product.getName()`, `find()` usually expresses intent more clearly and allows handling `null` when the product does not exist. When only assigning a known foreign key, `getReference()` can reduce overhead.

Both approaches must be evaluated against transactions, foreign keys, lazy loading, and the domain's actual data validation rules.

## 9. Data Freshness: find(), refresh(), and Caching

Suppose an entity is already managed, yet another transaction updates the database. Calling `find()` again **does not mean** the context automatically receives the new value.

### 9.1. refresh() When Reloading a Managed Entity Is Needed

~~~java
Product product = em.find(Product.class, 42L);

if (product != null) {
    em.refresh(product);
    System.out.println(product.getName());
}
~~~

`refresh()` asks the provider to resynchronize the state of a **managed entity** from the persistence store according to JPA rules. It can overwrite local unsaved changes on the entity; therefore, do not call it arbitrarily in the middle of an editing workflow.

Notes:

- `refresh()` operates on a managed entity; calling it on a detached entity can throw an exception.
- Whether changes committed by another transaction are observed still depends on isolation, locks, and visibility of the current transaction.
- Refresh does not by itself turn a multi-step process atomic; it does not replace concurrency control.

### 9.2. CacheRetrieveMode.BYPASS Does Not Replace clear()/refresh()

In JPA, shared cache hints such as:

~~~java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);

Product product = em.find(Product.class, 42L, hints);
~~~

can adjust **shared/second-level cache** retrieval behavior depending on the provider and configuration. However, if Product 42 is already in the **current persistence context**, `find()` can still return the managed instance. Do not expect merely passing `CacheRetrieveMode.BYPASS` to force the database to be re-queried and all fields updated.

When fresher data needs to be handled, consider the context, refresh/clear, transaction isolation, locks, and actual caching rules.

### 9.3. Transaction Isolation Can Keep Data "Stale"

If a transaction uses a snapshot-based isolation level, re-reading may continue seeing an old snapshot even after another transaction committed. Calling `refresh()` or creating a new context does not automatically override all database isolation guarantees.

This is especially important in use cases checking balances, inventory, enrollment limits, or concurrently modified data. "Called SELECT again" and "saw the latest version" are two different claims.

## 10. Locking with find() and Concurrent Updates

`find()` has overloads accepting `LockModeType`. For example:

~~~java
Product product = em.find(
    Product.class,
    42L,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

The purpose is to request an appropriate pessimistic lock when loading the entity. Lock types differ in behavior and requirements depending on the JPA provider/DBMS. For locks requiring a transaction, calling outside a transaction can throw `TransactionRequiredException`.

### 10.1. Optimistic Locking via @Version

The Product entity in the example has:

~~~java
@Version
private Long version;
~~~

When two transactions edit Product concurrently, the provider can check the version value at UPDATE time to detect conflicts:

~~~text
Transaction A reads Product 42, version = 5
Transaction B reads Product 42, version = 5

B updates and commits -> version = 6
A attempts to update based on version = 5
-> May receive OptimisticLockException on flush/commit
~~~

Key point: **having the same entity identity does not grant the right to overwrite another transaction's update**. The identity map manages objects within one context; optimistic locking addresses one aspect of conflicts between transactions.

### 10.2. OPTIMISTIC and PESSIMISTIC_WRITE

- `LockModeType.OPTIMISTIC` uses optimistic locking for entities supporting appropriate versioning.
- `LockModeType.PESSIMISTIC_READ` or `PESSIMISTIC_WRITE` asks the database/provider to coordinate pessimistic locking, usually requiring a transaction.
- For timeouts, deadlocks, or failed lock acquisition, the application needs appropriate retry/rollback policies.
- Do not put pessimistic locks on every `find` call just to be "safe": it can increase contention and reduce throughput.

If business logic only needs to read a Product for display, a write lock is usually unnecessary. If deducting inventory under competing transactions, use atomic updates/versioning or locking designed for that use case.

### 10.3. Being Managed Does Not Mean Refresh/Lock Happens Automatically

When `find()` sees an entity is already managed and you pass a lock mode, the provider may need to execute locking behavior as requested. Do not deduce absolutely that **every** repeated `find()` emits zero SQL, especially when using locks, hints, or other provider features. The important rule is consistent instance identity; exact SQL behavior depends on the path taken.

## 11. Composite Primary Keys and find()

`find()` is not restricted to `Long` keys. For entities with composite primary keys via `@EmbeddedId` or `@IdClass`, the primary key argument is the appropriate key object.

Example composite key class:

~~~java
package com.example.school;

import jakarta.persistence.*;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class EnrollmentId implements Serializable {

    @Column(name = "student_id")
    private Long studentId;

    @Column(name = "course_id")
    private Long courseId;

    protected EnrollmentId() {}

    public EnrollmentId(Long studentId, Long courseId) {
        this.studentId = studentId;
        this.courseId = courseId;
    }

    public Long getStudentId() {
        return studentId;
    }

    public Long getCourseId() {
        return courseId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof EnrollmentId id)) return false;
        return Objects.equals(studentId, id.studentId)
            && Objects.equals(courseId, id.courseId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(studentId, courseId);
    }
}
~~~

Entity:

~~~java
@Entity
@Table(name = "enrollments")
public class Enrollment {

    @EmbeddedId
    private EnrollmentId id;

    @Column(nullable = false)
    private String status;

    protected Enrollment() {}

    public Enrollment(EnrollmentId id, String status) {
        this.id = id;
        this.status = status;
    }

    public EnrollmentId getId() {
        return id;
    }
}
~~~

Lookup:

~~~java
EnrollmentId key = new EnrollmentId(10L, 100L);
Enrollment enrollment = em.find(Enrollment.class, key);
~~~

Here, the identity is `(Enrollment, EnrollmentId(10,100))`. Two composite key objects with different references yet equal values can represent the same primary key if the key's `equals/hashCode` are implemented properly.

Do not call `em.find(Enrollment.class, 10L)` because a single `studentId` component is insufficient to identify a composite key. Do not change primary key attributes once an entity is managed; changing an ID inside a persistence context is not designed to be used like a normal attribute update.

## 12. Spring Boot and Spring Data JPA: Do the Semantics Change?

In Spring Boot, you often call:

~~~java
Product product = productRepository.findById(42L)
    .orElseThrow(() ->
        new IllegalArgumentException("Product 42 not found")
    );
~~~

Spring Data JPA's `findById` method returns `Optional<Product>`, differing in API from `EntityManager.find()`, which returns `Product` or `null`. Yet reading an entity by primary key still relies on the corresponding JPA mechanism.

### 12.1. @Transactional Keeps the Same Context Within a Unit of Work

Service example:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public void renameTwice(Long id) {
        Product first = products.findById(id).orElseThrow();
        Product second = products.findById(id).orElseThrow();

        System.out.println(first == second); // true within the same context

        first.rename("New title");
        System.out.println(second.getName()); // New title

        // Dirty checking when the transaction flushes/commits.
    }
}
~~~

In a typical Spring Data JPA configuration, a service transaction creates/binds a transaction-scoped persistence context for repository operations sharing the same datasource/EntityManagerFactory. Therefore, two `findById` calls in the same transaction use the same managed instance.

If a method invokes via a separate `REQUIRES_NEW` transaction, a different EntityManagerFactory, or a special context configuration, you can no longer assume they share the same context.

### 12.2. @PersistenceContext May Inject a Proxy

~~~java
@PersistenceContext
private EntityManager em;
~~~

In Spring, the injected `em` may be a shared EntityManager proxy. It delegates calls to the actual EntityManager bound to the current transaction. Therefore:

~~~java
EntityManager a = em;
EntityManager b = em;
System.out.println(a == b);
~~~

does not prove that two calls in **two different transactions** share the same persistence context. You are merely comparing two variables referencing the proxy. To determine managed entity identity, examine **the actual transaction/context scope**, not the identity of the EntityManager proxy.

### 12.3. When Does an Entity Become Detached?

A `@Transactional` service returns an entity to a controller. After the transaction/context closes, the entity can become detached. If the controller mutates a field:

~~~java
product.rename("Name from controller");
~~~

then you should not expect that change to be automatically saved to the database. To update, call a transactional service method, reload the managed entity by ID, and apply controlled changes.

For example:

~~~java
@Transactional
public void changeProductName(Long id, String newName) {
    Product managed = products.findById(id).orElseThrow();
    managed.rename(newName);
}
~~~

This design makes transaction boundaries, validation, and dirty checking clearer than mutating detached entities in the presentation layer.

### 12.4. Open Session in View Is Not an Identity/Concurrency Solution

Some Spring Boot/Hibernate configurations use Open Session in View to keep the session/persistence context alive through web request handling, enabling access to lazy associations in the view/controller layer. This can alter when entities become detached and cause SQL to execute outside the expected service boundary.

However, OSIV does not solve N+1 queries, transaction consistency, or race conditions. For applications needing explicit query control, design DTOs/projections/fetch plans inside the service rather than relying on the context surviving until JSON serialization.

## 13. find() and LAZY/EAGER Relationships

`find(Product.class, 42L)` loads the entity by primary key, yet "loading Product" does not mean all relationships from Product are loaded immediately.

For example:

~~~java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private Set<OrderLine> lines = new HashSet<>();
}
~~~

When calling:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
~~~

the provider may not have loaded `order.lines`, because it is a lazy collection. If code reads the collection after the context closes, Hibernate can throw `LazyInitializationException`.

### 13.1. Identity Still Applies When Loading via Associations

Suppose in the same context:

~~~java
Product direct = em.find(Product.class, 42L);
Product viaLine = orderLine.getProduct();
~~~

If `orderLine.getProduct()` points to Product ID 42, the persistence context must maintain consistent identity semantics for this entity; the provider must not manage two independent instances for the same identity in the same context. How proxies/lazy references are implemented is a provider detail.

Do not use `getClass() == Product.class` or make assumptions about SQL solely based on how the entity was obtained. Prefer checking business identity by ID with proper equality rules when working across contexts.

### 13.2. Fetch Graphs and Entity Graphs

JPA supports entity graphs to specify fetch needs:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

Map<String, Object> hints = Map.of(
    "jakarta.persistence.fetchgraph", graph
);

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    hints
);
~~~

The example requests fetching Customer per the graph when finding an order; exact SQL depends on the provider, mapping, and context state. If Order was already managed in the context beforehand, the find call might not "reload" fields as expected merely because a new fetch graph was passed. When a specific fetch plan is needed, check whether the entity is already managed and use an appropriate query/refresh.

### 13.3. N+1 Is Related to but Distinct from the Identity Map

If loading 100 orders and sequentially accessing `order.getCustomer().getName()`, the provider may execute many additional queries depending on the fetch plan and data already in the context. The identity map can help avoid repeatedly loading the same Customer, yet **it does not guarantee zero N+1 queries**.

To reduce N+1, use JOIN FETCH, entity graphs, or projections tailored to the use case and inspect generated SQL. Do not assume "find has a cache" is optimal for every data volume.

## 14. find(), Queries, and Persistence Context Consistency

### 14.1. find by PK, Query by Condition

~~~java
Product byId = em.find(Product.class, 42L);

List<Product> bySku = em.createQuery(
        "SELECT p FROM Product p WHERE p.sku = :sku",
        Product.class
    )
    .setParameter("sku", "JAVA-042")
    .getResultList();
~~~

`find()` uses PK; JPQL can search by other fields, return multiple rows, use JOIN/ORDER BY, projections, and pagination. Regardless of the retrieval path, entity results in the same context have consistent identity.

### 14.2. Queries May Flush Before Running

With `FlushModeType.AUTO` and an active transaction, the provider may flush pending changes before executing a query to ensure results comply with persistence context semantics. With `FlushModeType.COMMIT`, flush timing may differ and the effect of unflushed changes on query results has specific limitations.

Do not rely on a query being "definitely read-only with no UPDATEs" if multiple entities in the context have been modified. When analyzing query performance and side effects, inspect flush mode and transactions.

### 14.3. getResultList() Does Not Replace the Identity Map

A query returning the same Product ID 42 multiple times due to a join can produce duplicate entries in the result list depending on the query and provider. However, entity elements representing the same identity within one context use the corresponding managed instance. The list can repeat **references** without having two distinct managed instances for the same identity.

When a many-to-many query causes duplicate root rows, `SELECT DISTINCT` can be used appropriately. The number of elements in a result list and managed entity identity are two separate concepts.

## 15. Common Mistakes When Using find()

### 15.1. Thinking find() Always Fetches the Latest State

~~~java
Product p1 = em.find(Product.class, 42L);
// Another transaction edits data and commits.
Product p2 = em.find(Product.class, 42L);
~~~

Within the same context, `p2` can be the exact same `p1` with stale state. Consider refresh/clear, caching, isolation, and locking if latest data is a core requirement.

### 15.2. Using == to Compare Entities Across Contexts

~~~java
Product a = em1.find(Product.class, 42L);
Product b = em2.find(Product.class, 42L);
~~~

`a == b` is not a check for the same record. Two independent contexts can hold two Java objects. When comparing across boundaries, use entity type and ID with a clear equals/hashCode policy, handling cases where an ID has not yet been assigned.

### 15.3. Using find() to Look Up by a Unique Field That Is Not @Id

~~~java
Product p = em.find(Product.class, "JAVA-042");
~~~

If `@Id` is `Long id`, the call above is incorrect. `@Column(unique = true)` on SKU does not make it the primary key. Use a query by SKU or a corresponding repository method.

### 15.4. Always Calling save()/merge()/persist() After find()

If an entity is already managed in a transaction, modify its state and let dirty checking synchronize. In Spring Data JPA, `save()` has persist/merge logic meant for new/detached entities, yet calling it mechanically can obscure semantics. Do not construct a "find → edit → merge" cycle just to update a normal managed entity.

### 15.5. Keeping a Shared EntityManager Across All Requests

EntityManager is not designed to be shared arbitrarily across multiple threads. Using a global EntityManager can cause stale data, loss of isolation, and mixed units of work. Create EntityManagers with an appropriate scope or let a transaction manager/container manage the context.

### 15.6. Accessing Lazy Collections Outside the Context

Finding an entity does not mean lazy associations have been loaded. If association data is needed in an API, plan fetches or projections inside the service transaction.

### 15.7. Failing to Check for Null

`find()` can return `null` when the PK is not found. Have an appropriate response policy, such as 404 in an HTTP API or a business exception.

### 15.8. Removing an Entity with remove and Thinking find Will "Undo" It

`em.remove(managed)` marks the entity for deletion. Do not use `find()` as a test to automatically restore the object or prove the record is permanently deleted. Inspect context state, flush/commit, and transactions. To inspect data after commit, open a new unit of work and run a query as needed.

### 15.9. Calling clear() to Save Memory While Forgetting flush

In batch processing, `em.clear()` releases entities from the context, yet if unflushed, pending changes can be lost. For large transactions, consider controlled batched flush/clear rather than clearing indiscriminately.

### 15.10. Assuming refresh() and Locking Are Equivalent

`refresh()` aims to reload state; locking aims to coordinate concurrency under a specific mode. They do not substitute for one another. A fresher entity can still be modified immediately afterward without appropriate concurrency control.

## 16. Workflow for Using find() in a Business Service

A simple workflow for updating a Product:

1. Open or join an appropriate transaction.
2. Use `find(Product.class, id)` to locate the entity by primary key.
3. Check for `null` and authorization.
4. Apply business rules to the managed entity via purposeful methods.
5. Let the provider flush/commit changes, or explicitly flush when constraint errors genuinely must surface early.
6. Handle rollback/optimistic conflicts, and close the EntityManager if application-managed.
7. Return a DTO/result rather than letting the API layer mutate detached entities.

Java SE service example:

~~~java
public final class ProductPriceService {
    private final EntityManagerFactory emf;

    public ProductPriceService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public void updatePrice(Long id, BigDecimal newPrice) {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            Product product = em.find(Product.class, id);
            if (product == null) {
                throw new IllegalArgumentException(
                    "Product not found: " + id
                );
            }

            product.changePrice(newPrice);
            tx.commit();

        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
~~~

Three noteworthy points in the code:

- `find()` returns a managed Product for updating.
- Neither `persist(product)` nor `merge(product)` is called after editing.
- `@Version` on the entity helps the provider detect some update conflicts via optimistic locking.

In a Spring application, the transaction manager typically replaces manual `getTransaction()`, yet the essence of managed entities and dirty checking does not change.

## 17. Distinguishing Questions and Exercises

### Exercise 1 — Two Calls to find in One Context

~~~java
Product a = em.find(Product.class, 42L);
Product b = em.find(Product.class, 42L);
~~~

If Product 42 exists and is managed, what does `a == b` return? Must two SELECTs necessarily execute?

**Hint:** same managed instance, so `a == b` is true; the second call typically needs no new SQL.

### Exercise 2 — Two EntityManagers

~~~java
Product x = em1.find(Product.class, 42L);
Product y = em2.find(Product.class, 42L);
~~~

If `em1` and `em2` are two independent contexts, must `x == y` be true? If `x.getId().equals(y.getId())`, what can be concluded?

**Hint:** the two Java instances can differ; they can represent the same Product identity by PK if both exist and come from the same data source.

### Exercise 3 — Seeing the New Value in Memory

~~~java
tx.begin();

Product a = em.find(Product.class, 42L);
a.rename("Changed locally");

Product b = em.find(Product.class, 42L);

System.out.println(b.getName());

tx.rollback();
~~~

Explain why `b` can see the new name immediately even though the transaction eventually rolls back, and why the in-memory object is not a copy of the database after rollback.

### Exercise 4 — Refresh

Transaction A loads Product 42. Transaction B edits Product 42 and commits. Transaction A calls `find(Product.class, 42L)` again. Is it guaranteed to see the new name? To reload, which API is used and what must be considered?

**Hint:** not guaranteed; `refresh()` can reload the managed entity, though transaction isolation and the risk of overwriting local changes must be considered.

### Exercise 5 — Detached and Merge

~~~java
Product detached = em1.find(Product.class, 42L);
em1.close();

Product managed = em2.merge(detached);
~~~

After merge, which object is managed by `em2`? Must `detached == managed` be true? Why should code use the return value from merge?

### Exercise 6 — Finding with a Composite PK

Suppose `Enrollment` uses `EnrollmentId(studentId, courseId)` as `@EmbeddedId`. Write the `find()` call to load Student 10's enrollment in Course 100. Explain why passing only `10L` does not work.

### Exercise 7 — Locking and Version

Two transactions both load Product 42 version 5 and both change the price. Transaction B commits first, advancing version to 6. Why can Transaction A encounter `OptimisticLockException` on commit? Does managed instance consistency in context A prevent that error?

**Hint:** the identity map only manages instances in context A; optimistic locking handles conflicts when data is written by another transaction.

### Exercise 8 — find vs getReference

In a transaction creating an OrderLine referencing Product ID 42, you do not need to read the Product's name/price yet. When is `getReference(Product.class, 42L)` beneficial? Why are foreign keys and business checks still needed if the ID is client-supplied?

## 18. Key Takeaways

- **`EntityManager.find(EntityClass.class, primaryKey)` searches by primary key** and returns the entity or `null` if it does not exist.
- **One entity identity within one persistence context has one managed instance.** Calling `find()` again for the same entity usually returns that same object.
- **`find()` is not required to execute a SELECT every time**; it can use the managed instance and caching mechanisms.
- The same record in two different persistence contexts **does not require the same Java reference**.
- When an entity is managed, modifying fields inside a transaction is normally saved via **dirty checking** at flush/commit; no extra `persist()` or `merge()` calls are needed.
- **Flush is not commit**; Java changes in the same object are visible immediately in memory yet can still roll back in the database.
- `detach()`, `clear()`, and `close()` change the managed state of entities; `merge()` returns a managed instance distinct from the detached input object.
- **`find()` does not automatically guarantee the latest data** when an entity is already managed; consider `refresh()`, isolation, cache hints, and locking as needed.
- `getReference()` helps work by ID when full state is not yet needed, though it does not prove the ID exists and does not replace validation/foreign keys.
- `@Version` and lock modes serve concurrency; the identity map does not replace conflict prevention across transactions.
- With Spring, inspect the **persistence context bound to the actual transaction**, not just the EntityManager proxy reference.
- For composite PKs, pass the appropriate `@EmbeddedId`/`@IdClass` key object, not just one component of the key.

**Conclusion:** `find()` is the tool for looking up an entity by primary key, yet its core power lies in the persistence context: JPA does not merely return data from the database, it provides a **managed instance with consistent identity**, allowing the program to track and synchronize changes within the same unit of work. Understanding context and transaction scope is the key to using `find()` accurately, avoiding redundant queries, avoiding stale data, and avoiding confusing Java objects with saved database entities.
