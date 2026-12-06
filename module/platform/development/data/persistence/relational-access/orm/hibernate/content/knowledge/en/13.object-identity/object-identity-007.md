# Comparing Objects Across Different Sessions

In Hibernate ORM, two Java variables can point to **two different objects** yet represent **the same row in the database**. This situation occurs regularly when each request, transaction, or background task uses its own `Session`. Using `==` or implementing `equals()/hashCode()` inconsistently can cause subtle bugs in the application: duplicate elements in a `Set`, failing to find an object already added to a collection, updating the wrong detached entity, or misinterpreting a concurrent write conflict.

To compare entities properly, separate **three kinds of identity**:

1. **Java reference identity:** whether two variables point to the exact same object in memory — checked with `==`.
2. **Hibernate persistence-context identity:** within **one** `Session`, Hibernate guarantees consistent management of a single entity instance per identifier key.
3. **Persistent/database identity:** whether two entities represent the same logical record — typically considering **entity type and `@Id` value**, while also needing to know the database/tenant scope if the application has multiple data sources.

`equals()` is a **developer-defined** contract in Java. Hibernate does not automatically replace this method with primary-key comparison on every entity.

This lesson explains the differences using Java/Hibernate examples, presents equality design options, notes proxy/lazy loading caveats, object lifecycle, caching, and transactions, and provides ways to test scenarios involving multiple Sessions.

## 1. One Database Row, Multiple Java Objects

Suppose the `customers` table contains:

| id | customer_code | name | version |
|---:|---|---|---:|
| 42 | `CUS-0042` | Nguyễn An | 3 |

Two independent requests both read the customer with `id = 42`:

```java
Customer fromFirstSession;

try (Session session1 = sessionFactory.openSession()) {
    fromFirstSession = session1.find(Customer.class, 42L);
}

Customer fromSecondSession;

try (Session session2 = sessionFactory.openSession()) {
    fromSecondSession = session2.find(Customer.class, 42L);
}
```

Assuming the row exists and no special mechanism alters the example, we typically get:

```java
fromFirstSession == fromSecondSession
// false: two different Java objects.
```

Yet both still represent the same row `customers.id = 42`, in the same database and the same tenant.

```text
Database
  customers: ID 42
         /          \
        /            \
Session 1           Session 2
Customer object A   Customer object B
   @id=42              @id=42
   Java ref A           Java ref B

A != B via ==
Same persistent identity if same entity type, DB/tenant, and ID
```

**This is not a Hibernate bug.** It accurately reflects that the persistence contexts of the two Sessions are independent.

## 2. Role of the Session and the First-Level Cache

Each Hibernate `Session` is normally attached to its own **persistence context**. The persistence context manages entities in the `managed` state. Hibernate maintains an identity map so that different query paths to the same entity identifier within **the same persistence context** resolve to a single managed instance.

Example:

```java
try (Session session = sessionFactory.openSession()) {
    Customer a = session.find(Customer.class, 42L);
    Customer b = session.find(Customer.class, 42L);

    System.out.println(a == b); // true, if the row exists
}
```

Not every `find` call creates a new object. Once an entity is managed, Hibernate can return the same instance from the first-level cache.

An HQL query can also return that same managed instance:

```java
try (Session session = sessionFactory.openSession()) {
    Customer byId = session.find(Customer.class, 42L);

    Customer byCode = session.createSelectionQuery("""
            select c
            from Customer c
            where c.customerCode = :code
            """, Customer.class)
        .setParameter("code", "CUS-0042")
        .getSingleResult();

    System.out.println(byId == byCode); // true if the same row
}
```

Hibernate may execute SQL for the HQL query, yet entity results are resolved through the persistence context. When an instance with the same entity key is already managed, Hibernate does not need to create a second managed object for the same entity identity.

### Boundary of This Guarantee

The guarantee of "one entity identity corresponds to one managed instance" applies **within one persistence context**, not across all Sessions.

```mermaid
flowchart TB
    DB["Database row\ncustomers.id = 42"]
    S1["Session A\nPersistence Context A"]
    S2["Session B\nPersistence Context B"]
    X["Customer object X"]
    Y["Customer object Y"]
    DB --> S1
    DB --> S2
    S1 --> X
    S2 --> Y
```

There is no "global first-level cache" forcing Session A and Session B to return the same Java reference. `SessionFactory` is shared infrastructure, **not a shared persistence context across transactions**.

### Session and Transaction Are Not Synonymous

A `Session` is an entity management context; a transaction is the commit/rollback boundary of data operations. Many applications tie one Session to one transaction, yet the two concepts are not identical. With Spring `@Transactional`, the persistence context is typically managed by the framework per transaction scope and configuration. Therefore, saying "the same request receives the same object" is reliable only when you know **whether it truly shares the same persistence context**.

## 3. Three Comparisons to Distinguish

Consider two objects:

```java
Customer a = ...; // read from Session 1
Customer b = ...; // read from Session 2
```

Three checks answer three different questions:

| Check | Question | What does it guarantee? |
|---|---|---|
| `a == b` | Is it the same Java object? | Reference identity |
| `a.equals(b)` | Are the two objects "equal" per the class's contract? | Depends on `equals` implementation |
| `a.getId().equals(b.getId())` | Do they have the same primary key value? | Compares only ID; does not check type/database/tenant |

If the entity does not override `equals()`, the class inherits `Object.equals()`, which defaults to reference identity. Then:

```java
a == b        // false
a.equals(b)   // false if equals() is not overridden
```

Even though both have `id = 42`, Java does not automatically know they represent the same database row.

Conversely, if the entity has a valid ID-comparing `equals`, then:

```java
a == b        // false
a.equals(b)   // may be true
```

**There is no single `equals` result common to all Hibernate entities.** The answer depends on the class's design, entity state, and how proxies/inheritance are handled.

## 4. A Sample Entity With a Technical Identifier and a Business Key

Let us use the following entity as a baseline:

```java
package com.example.crm;

import jakarta.persistence.*;

@Entity
@Table(
    name = "customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customer_code",
        columnNames = "customer_code"
    )
)
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "customer_code", nullable = false,
            updatable = false, length = 32)
    private String customerCode;

    @Column(name = "name", nullable = false, length = 150)
    private String name;

    @Version
    private long version;

    protected Customer() {}

    public Customer(String customerCode, String name) {
        this.customerCode =
            java.util.Objects.requireNonNull(customerCode);
        this.name = java.util.Objects.requireNonNull(name);
    }

    public Long getId() { return id; }
    public String getCustomerCode() { return customerCode; }
    public String getName() { return name; }

    public void rename(String newName) {
        this.name = java.util.Objects.requireNonNull(newName);
    }
}
```

The corresponding table can be visualized as:

```sql
create table customers (
    id bigint generated by default as identity primary key,
    customer_code varchar(32) not null,
    name varchar(150) not null,
    version bigint not null,
    constraint uk_customer_code unique (customer_code)
);
```

The DDL is illustrative; identity syntax and naming depend on the DBMS/dialect. In this example:

- `id` is the database-generated primary key.
- `customerCode` is a business code declared unique in the schema.
- `name` is a mutable attribute.
- `version` supports optimistic locking when two transactions update the same row.

We will weigh defining equality based on `id` vs. a business key; each approach has its own trade-offs.

## 5. Entity State Affects Comparison

Hibernate typically distinguishes these states:

| State | Meaning | Identity Characteristics |
|---|---|---|
| **Transient/new** | Newly instantiated with `new`, not yet managed/persisted | DB-generated ID may still be `null` |
| **Managed/persistent** | Belongs to the persistence context of an open Session | Has an identity map guaranteeing one managed instance per entity key |
| **Detached** | Previously managed, now left the persistence context | Carries data and usually an ID, but is no longer automatically dirty-checked/flushed |
| **Removed** | Marked for deletion in the persistence context | Still requires understanding lifecycle/flush before using it |

Example:

```java
Customer customer = new Customer("CUS-0042", "Nguyễn An");
// Transient: not attached to any Session yet.

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    session.persist(customer);
    // Managed in this Session.
    tx.commit();
}
// After close(): customer becomes detached.
```

The **transient → managed → detached** transitions do not change the Java variable's reference:

```java
Customer sameReference = customer;
System.out.println(customer == sameReference); // true
```

However, whether Hibernate still tracks and automatically synchronizes changes **has changed**.

### Having an ID Does Not Mean Managed

```java
Customer detached = ...; // Has id 42, but Session is closed.
```

`detached.getId() != null` does not mean `detached` is managed. To check within the current Session:

```java
boolean managed = session.contains(detached);
```

`session.contains(detached)` checks whether **that exact object instance** belongs to the persistence context, not merely whether the database has a row with the same ID.

A detached object and a managed object can share the same ID yet:

```java
session.contains(detached) // false
session.contains(managed)  // true
```

This is a core distinction when comparing entities across multiple Sessions.

## 6. Example: Two Sessions Reading the Same Row

Suppose the database already has Customer ID 42.

```java
Customer first;
Customer second;

try (Session s1 = sessionFactory.openSession()) {
    first = s1.find(Customer.class, 42L);
}

try (Session s2 = sessionFactory.openSession()) {
    second = s2.find(Customer.class, 42L);
}

if (first == null || second == null) {
    throw new IllegalStateException("Missing test data");
}

System.out.println(first == second);            // false
System.out.println(first.getId());              // 42
System.out.println(second.getId());             // 42
System.out.println(
    first.getId().equals(second.getId())
);                                             // true
```

Nothing forces two Sessions to share Java objects. They share only **persisted data**.

The result of `first.equals(second)` cannot be stated without knowing the `equals` code. If not overridden, it will be `false` because the two references differ.

### When Two Sessions Exist Simultaneously

```java
try (
    Session s1 = sessionFactory.openSession();
    Session s2 = sessionFactory.openSession()
) {
    Customer first = s1.find(Customer.class, 42L);
    Customer second = s2.find(Customer.class, 42L);

    // Two independent persistence contexts despite the same SessionFactory.
}
```

Whether they are open simultaneously or sequentially does not change the per-Session identity map rule. However, if each Session also performs an UPDATE, **staleness, transaction isolation, and concurrency** issues arise, as analyzed later.

## 7. Do Not Use `==` to Compare Entities Across Sessions

`==` is appropriate when you truly want to check **the same Java object**.

Example:

```java
Customer a = session.find(Customer.class, 42L);
Customer b = session.find(Customer.class, 42L);

assert a == b; // Within the same Session and same entity key.
```

However, if variables are passed across requests or returned from different repositories, reference comparison can return `false` even when the persistent identity is the same.

A common mistake:

```java
boolean isOwner(Customer candidate, Customer owner) {
    return candidate == owner; // Wrong if the intent is same row.
}
```

If `candidate` and `owner` were loaded from two Sessions, the result can be wrong even when IDs match. Yet replacing it with `candidate.equals(owner)` is also right only when the class already has an appropriate equality contract.

For authorization logic, do not just compare IDs—also verify the appropriate tenant/authorization context. Entity identity comparison **does not replace access control**.

## 8. Can You Compare by Primary Key?

When you want to know whether two objects represent the same persisted entity, comparing IDs is usually the starting point:

```java
boolean sameId =
    java.util.Objects.equals(a.getId(), b.getId());
```

Yet this code has two problems:

1. **Two transient entities without IDs yet** usually both return `null`, making `Objects.equals(null, null)` return `true` even though they are two completely different objects.
2. **IDs can overlap across two entity types or two databases/tenants**. For example, `Customer#42` and `Invoice#42` are not the same entity; `Customer#42` in tenant A and tenant B can be two different customers.

Therefore, a persisted identity check typically requires:

```text
Same persistence namespace (appropriate database/tenant)
+ Same entity type within the mapping hierarchy
+ Non-null ID
+ Equal ID values
```

In many domains, the namespace/type conditions are already guaranteed because both method parameters are `Customer` within the same persistence unit and same tenant. In that case, comparing non-null IDs is simple and clear.

Example utility scoped strictly to `Customer`:

```java
public static boolean sameStoredCustomer(Customer a, Customer b) {
    if (a == b) {
        return true;
    }
    if (a == null || b == null) {
        return false;
    }

    Long aId = a.getId();
    Long bId = b.getId();

    return aId != null && aId.equals(bId);
}
```

This utility assumes **both objects belong to the same database/tenant and a known entity type**. If the data source is unknown, namespace must be added to the contract; you cannot rely entirely on two numeric IDs.

### Why Check `a == b` First?

If two variables point to the same transient object, they are still **the same Java object**, even though an ID has not been generated yet. Some domains want to treat that case as equal. If two different transient objects both have null IDs, the utility does not treat them as the same persisted identity.

This is an acceptable design, provided the method's intent is clear: **same Java instance**, **same persisted entity**, or **same business key**. Avoid vague method names like `isSame`.

## 9. `equals()` and `hashCode()` Are a Java Contract

In Java, `equals()` must satisfy these properties:

- **Reflexive:** `x.equals(x)` is true.
- **Symmetric:** if `x.equals(y)` then `y.equals(x)`.
- **Transitive:** if x equals y and y equals z then x equals z.
- **Consistent:** while the compared values do not change, repeated calls return the same result.
- `x.equals(null)` is false.

If you override `equals()`, you must override `hashCode()` consistently:

```java
a.equals(b) == true
    => a.hashCode() == b.hashCode()
```

The reverse is not required: two unequal objects can share the same hash code.

**Hibernate does not automatically override `equals()/hashCode()` on the entities you write.** Choosing which fields participate in equality is a domain-model decision affecting entities both before saving and while detached.

## 10. First Approach: Equality Based on an Immutable Business Key

If an entity has a unique **natural key** assigned at creation that never changes, that key can be used for `equals()/hashCode()`.

Example of a product catalog by immutable SKU:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.NaturalId;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NaturalId
    @Column(name = "sku", nullable = false,
            updatable = false, length = 64)
    private String sku;

    @Column(nullable = false)
    private String name;

    protected Product() {}

    public Product(String sku, String name) {
        this.sku = Objects.requireNonNull(sku);
        this.name = Objects.requireNonNull(name);
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Product that)) {
            return false;
        }
        return Objects.equals(this.getSku(), that.getSku());
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(getSku());
    }
}
```

This is an illustrative pattern for an **entity without subtype hierarchies having different equality semantics**. The class contract must guarantee `sku` is **non-null** on every object entering collections/equality and **never changes** after object creation.

Benefits:

- Two `Product`s from two Sessions with the same SKU can be equal.
- An ungenerated database ID does not affect equality.
- Hash code stays stable across persist/flush/commit.
- Works well with `HashSet` or `HashMap` as long as SKU does not change.

### Mandatory Conditions

**Unique within domain scope.** If SKU is unique only per store, using `sku` alone will treat two products from different stores as equal. In that case the business key must include both `storeCode` and `sku`.

**Truly immutable.** `@Column(updatable = false)` alone does not guarantee the Java field cannot be modified via reflection/other methods. Appropriate domain APIs and schema/migrations are needed.

**Consistent normalization.** If the business treats `abc` and `ABC` as the same SKU, normalize before object construction and enforce matching uniqueness in the DB. `String.equals` is case-sensitive; Hibernate does not normalize automatically.

**Do not use lazy properties or collections as keys.** Reading lazy fields inside `equals` can trigger SQL or `LazyInitializationException` if the entity is detached. Mutable associations can lead to recursion or unstable hash codes.

### What If the Business Key Can Change?

Email, username, and phone number can often change. If one of these mutable fields is used in `hashCode` and the object is placed in a `HashSet`, a subsequent change can cause lookups to miss the original object.

Therefore, **a business key is a good candidate for equality only when it is truly immutable over the lifecycle in which collections and the domain use it**.

## 11. Second Approach: Equality Based on a Generated `@Id`

A common option is comparing **non-null primary keys**, since DB identity is immutable once the entity is persisted.

Example `Customer` class without an inheritance hierarchy:

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {}

    public Long getId() { return id; }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Customer that)) {
            return false;
        }

        // Two different transient entities are not equal
        // merely because neither has an ID yet.
        return this.getId() != null
            && this.getId().equals(that.getId());
    }

    @Override
    public int hashCode() {
        // Do not use id.hashCode(): ID will change from null -> value.
        return Customer.class.hashCode();
    }
}
```

Why does `hashCode()` return a class-bound constant?

Suppose you used `id.hashCode()`:

```java
Customer customer = new Customer(...);
Set<Customer> customers = new HashSet<>();

customers.add(customer); // ID is currently null.

session.persist(customer); // ID may be generated later.

// Hash code may have changed!
customers.contains(customer); // May be false.
```

`HashSet` relies on the bucket chosen from the hash code **at insertion time**. If the hash code changes while the object sits in the set, the collection can fail.

With a class-based constant hash code:

- Two different transient objects can share the same hash code while `equals` remains false: valid.
- After persist, `equals` can recognize two copies with the same ID.
- The object's hash code does not change simply because the ID transitions from null to a value.

The trade-off is that many objects of the same class share the same hash code, which can reduce performance in large hash collections. For many business workloads, correctness and stability are paramount; if you need to store huge counts in hash collections, benchmark and consider a different design.

### Do Not Treat This as an "Absolute Formula"

The snippet uses `instanceof Customer`, which fits when `Customer` is an entity type without subclasses having separate identity semantics. In an entity hierarchy, `instanceof` can treat two different subtypes as equal solely because of overlapping IDs when their identities differ. Conversely, using `getClass()` directly can cause issues with **Hibernate proxies**, which may be runtime-generated subclasses.

Therefore, for entity inheritance or complex proxy mappings, you need a consistent strategy for determining **effective entity type**. Limit equality examples to classes/hierarchies with an intentionally designed contract rather than copying mechanically to every entity.

## 12. How Do Proxies Affect Comparisons?

Hibernate can use proxies to represent lazy associations or references to entities not yet fully initialized.

Example:

```java
Customer ref = session.getReference(Customer.class, 42L);
Customer loaded = session.find(Customer.class, 42L);
```

`getReference` can provide an ID-based reference without immediately SELECTing the full row on invocation. The runtime proxy can be a subclass or implemented via bytecode enhancement depending on version/configuration.

### The Problem With `getClass()`

An implementation:

```java
@Override
public boolean equals(Object other) {
    if (other == null || getClass() != other.getClass()) {
        return false;
    }
    // Compare IDs...
}
```

can evaluate a real entity class and a proxy subclass of that exact entity as **two different classes** even though they represent the same row.

### The Problem With `instanceof`

`instanceof` is usually more compatible with subclass-based proxies:

```java
other instanceof Customer
```

but if you have a hierarchy `PremiumCustomer extends Customer` and the identities of the two subtypes must be distinguished, `instanceof Customer` does not solve the "same type" problem cleanly on its own.

### Approach for Hierarchies Requiring Strict Type Equality

Hibernate provides APIs to inspect proxy/entity types; for instance, the `org.hibernate.proxy.HibernateProxy` interface exposes the lazy initializer.

```java
import org.hibernate.proxy.HibernateProxy;

static Class<?> effectivePersistentClass(Object entity) {
    if (entity instanceof HibernateProxy proxy) {
        return proxy.getHibernateLazyInitializer()
            .getPersistentClass();
    }
    return entity.getClass();
}
```

This is an **implementation suggestion for Hibernate's subclass proxy mechanism**, not a portable Jakarta Persistence API, and does not automatically cover every enhancement/inheritance mapping. Verify that the retrieved entity class metadata matches the expected concrete subtype in your project's hierarchy.

Moreover, certain calls to `Hibernate.getClass(entity)` can trigger proxy initialization or have database-access side effects depending on version/API. Therefore, **do not blindly invoke it inside `equals/hashCode` on every entity** without verifying actual behavior.

### Comparisons Should Avoid Accessing Lazy Fields

It may be possible to obtain the ID from a proxy without initializing the whole object, depending on access strategy and provider:

```java
Long id = customer.getId();
```

Yet an `equals` reading `name`, `address`, or lazy collections can emit SELECTs or even throw `LazyInitializationException` if the object is already detached.

Rule: **equality must rely on stable identifying information, without requiring loading the whole graph**.

## 13. Proxies Differ From Java Object Copies

Two situations to separate:

**Situation A: same Session, same entity key.** Hibernate has an identity map and proxy resolution mechanism to maintain managed entity identity. Different ways of loading typically resolve to the same managed instance or representative proxy per the version's behavior.

**Situation B: two different Sessions.** Session A holds a proxy of Customer#42; Session B holds a fully initialized Customer#42. Java references differ, yet persisted identity can still match.

```text
Session A                       Session B
Customer proxy #42             Customer entity #42
      |                                |
      +----------- Database row -------+
                  customers.id=42
```

If `equals` depends on concrete runtime class or reads lazy state, comparing the two objects may diverge from expectations.

### An Intentional Illustrative Example

```java
Customer fromA;
Customer fromB;

try (Session a = sessionFactory.openSession()) {
    fromA = a.getReference(Customer.class, 42L);
}

try (Session b = sessionFactory.openSession()) {
    fromB = b.find(Customer.class, 42L);
}

// Do not assume fromA == fromB.
// equals/hashCode must be designed to handle proxies,
// or compare persistent identity via a clear-contract utility.
```

In this example, after Session A closes, the `fromA` proxy may still be uninitialized. Accessing a lazy attribute on it can fail. Concrete tests should be designed intentionally and executed on the Hibernate version in use.

## 14. Detached Entities and `merge()`: Why Does "Merging" Not Keep the Same Reference?

A very common misconception is thinking that:

```java
session.merge(detached);
```

turns the `detached` object itself into a managed one. In fact, in Hibernate/JPA, `merge` **copies state from the detached object into the corresponding managed instance** (or creates an appropriate managed instance if needed) and **returns that managed instance**. The passed-in object **remains detached**.

Example:

```java
Customer detached;

try (Session first = sessionFactory.openSession()) {
    detached = first.find(Customer.class, 42L);
}

detached.rename("Nguyễn An mới");

try (Session second = sessionFactory.openSession()) {
    Transaction tx = second.beginTransaction();

    try {
        Customer managed = second.merge(detached);

        System.out.println(managed == detached);
        // Usually false: two different Java instances.

        System.out.println(second.contains(managed));
        // true

        System.out.println(second.contains(detached));
        // false

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

Key points:

- `merge` is not "magically reattaching the detached reference."
- Use the **return value** from `merge` if you need to continue working on the managed entity.
- If the second Session already manages `Customer#42`, Hibernate can copy the detached object's state into **that existing managed instance**.
- Cascade merge can affect associations per mapping; avoid unintentionally overwriting state from stale graphs.
- When the session closes, the returned managed instance also becomes detached.
- With `@Version`, updating stale state can raise an optimistic locking conflict.

### Comparing Before and After Merge

```java
Customer managed = session.merge(detached);

boolean sameRef = managed == detached; // Usually false.
boolean sameId = java.util.Objects.equals(
    managed.getId(), detached.getId()
); // Usually true if same persisted entity.
```

`sameRef == false` does not mean merge failed. It simply reflects the managed object belonging to the second Session's persistence context.

## 15. `merge` Differs From `persist`, `update`, and `lock`

Lifecycle operations serve different purposes:

| Operation | Purpose | Effect on Passed-In Object |
|---|---|---|
| `persist(newEntity)` | Puts a new entity into the persistence context for INSERT | That entity becomes managed |
| `merge(detached)` | Copies state into a managed instance with the same identity | Detached input stays detached; returns managed result |
| `remove(managed)` | Marks a managed entity for DELETE | Entity transitions to removed state |
| `session.contains(entity)` | Checks if the object instance is managed in the Session | Inspection only; does not alter state |
| `detach(entity)` / `evict(entity)` | Removes an entity from the persistence context | Object loses managed state |
| `clear()` | Detaches all managed entities in the Session | Identity map is cleared |

Native Hibernate has other reattachment APIs in some versions, such as `Session.update`, though availability and behavior vary across versions. Do not assume `update` works like `merge`; if the Session already manages an instance with the same ID, an update-style reattachment can trigger an instance conflict such as `NonUniqueObjectException`. In JPA-centric code, `merge` provides a clearer contract for copying detached state.

### When the Session Already Holds an Instance With the Same ID

```java
Customer managed = session.find(Customer.class, 42L);
Customer detached = obtainDetachedCustomer42();

Customer result = session.merge(detached);

// result may be the exact existing managed instance.
// detached still does not become the same reference as managed.
```

If `detached` holds an old `name`, merge can **overwrite** newer changes on the managed instance depending on state/version/timing. So do not treat merge as a "smart conflict-resolving merge." It performs state copying per mapping and lifecycle; business conflict resolution must be designed separately.

## 16. When Should You Avoid Passing Detached Entities Across Many Layers?

Many systems use this pattern:

```text
Request A:
  Session A → load Entity → close Session → serialize Entity

Request B:
  deserialize Entity → Session B.merge(entity) → commit
```

This easily creates:

- Detached graphs with incomplete associations.
- Lazy-loading failures during serialization.
- Over-posting: clients sending fields they are not allowed to edit.
- Stale state overwriting changes just committed by another transaction.
- Confusion between entity identity and object equality.
- Unintended cascade merges into unmanaged children.

A safer approach for many use cases is a DTO containing **the ID and only the fields allowed to be edited**:

```java
public record RenameCustomerRequest(
    Long customerId,
    String newName
) {}
```

Inside a transactional service:

```java
@Transactional
public void renameCustomer(RenameCustomerRequest request) {
    Customer customer = entityManager.find(
        Customer.class,
        request.customerId()
    );

    if (customer == null) {
        throw new IllegalArgumentException("Customer not found");
    }

    customer.rename(request.newName());
    // Dirty checking flushes when transaction completes.
}
```

This example assumes Spring/JPA transaction integration and an injected `EntityManager`. The managed entity is loaded in a new transaction, mutated in a controlled way, and avoids merging an intact detached object straight from the client.

This does not mean `merge` is always wrong. It is useful in workflows that genuinely need to merge detached graphs, provided you clearly understand the semantics and scope of copied state.

## 17. Two Sessions Share an ID, Yet State Can Differ

`same persisted identity` **does not mean** `same current values`.

Suppose:

```text
At t0:
Customer#42 name="An", version=3
```

Session A loads the entity:

```java
Customer a = sessionA.find(Customer.class, 42L);
// a.name = "An", a.version = 3
```

Session B loads the same entity, updates it, and commits:

```java
Customer b = sessionB.find(Customer.class, 42L);
b.rename("An Nguyen");
sessionB.getTransaction().commit();
```

Session A may still hold:

```text
a.name = "An"
b.name = "An Nguyen"
```

Both objects still share ID 42, yet `name` differs because one Session holds an older snapshot.

### Identity and Freshness of Data Are Two Independent Concerns

- ID-based `equals` may return `true`.
- `a.getName().equals(b.getName())` may be `false`.
- `a == b` remains `false`.
- Unless refreshed or cleared/closed and re-queried, Session A generally does not replace its managed instance just because Session B committed.
- Transaction isolation and cache settings affect visibility of new data from the database.

This is why mutable business fields like `name` or `status` should not be placed into entity equality if equality means **same database row**.

## 18. Concurrency and `@Version`: Same ID, Conflicting Updates

Two independent Sessions can update the same row. Without concurrency control, one transaction can overwrite the other's changes.

Example entity with:

```java
@Version
private long version;
```

Conceptual flow:

```text
DB: Customer#42, version=3

Session A reads version=3
Session B reads version=3

Session A edits name, UPDATE ... WHERE id=42 AND version=3
  → succeeds, version=4

Session B edits name, UPDATE ... WHERE id=42 AND version=3
  → 0 matching rows because version is already 4
  → optimistic locking conflict
```

Conceptual SQL:

```sql
update customers
set name = ?, version = 4
where id = 42 and version = 3;
```

Hibernate/JPA may throw `OptimisticLockException`, `StaleObjectStateException`, or a transaction/framework-wrapped exception depending on runtime.

**Comparing IDs does not detect stale state.** Two entities sharing an identity only say they represent one row; `@Version` detects whether state changed between reading and UPDATE.

### Should You Merge and Ignore Version?

Do not disable concurrency checks just to make stale merges succeed. If the domain permits "last write wins," design that intentionally; if lost updates must be prevented, keep version checking and return a conflict response to the user.

### A Warning About Timestamps

Do not use `updatedAt` as an equality key or locking surrogate if it is mutable. Timestamps are useful for display/auditing and occasionally concurrency strategies, yet semantics can depend on precision/timezone/DBMS. With Hibernate, `@Version` is generally preferred for optimistic locking.

## 19. Do First-Level and Second-Level Caches Share the Same Reference?

Hibernate has multiple cache layers:

| Mechanism | Scope | Shares the same Java entity instance across Sessions? |
|---|---|---|
| Persistence context / first-level cache | One Session | Identity instance is kept within that Session |
| Second-level entity cache | Typically per SessionFactory/cache provider | Does not turn multiple Sessions into one persistence context |
| Query cache | Caches query result metadata per configuration | Does not replace the Session identity map |
| Natural-ID cache | Helps resolve natural IDs to PKs | Does not mean sharing a common Java reference |

If the second-level cache is enabled, Session B may avoid SQL to fetch an entity whose state is already cached. However, Hibernate still manages **separate instances per persistence context**. Caches normally share data/state, not a single managed Java object across all Sessions.

```text
       Second-level cache (if enabled)
                   |
            Entity state #42
              /          \
             /            \
      Session A          Session B
      Customer A         Customer B
```

Therefore, enabling L2 cache **does not make `a == b` true** across two independent Sessions.

### Cache and Stale Equality

If equality is based on ID, two objects with differing stale cached states can still compare equal by identity. If equality relies on mutable fields, results can differ between Sessions solely due to an unrefreshed cache entry or snapshot. This is a strong reason not to tie object equality to all data attributes.

## 20. `HashSet` and Subtle Bugs

Some developers care about `equals` only because of code like:

```java
Set<Customer> customers = new HashSet<>();
customers.add(a);
customers.add(b);
```

If `a` and `b` come from two Sessions for the same row, the element count depends on the equality contract:

- Default `Object.equals`: likely **2** because references differ.
- Non-null ID equality: likely **1**.
- Immutable business-key equality: likely **1** if keys match.
- Mutable `name` equality: unreliable and potentially wrong for the business.

### Mistake 1: `equals` by ID, `hashCode` by Name

```java
@Override
public boolean equals(Object other) {
    // Compares ID.
}

@Override
public int hashCode() {
    return name.hashCode(); // Violates contract if same ID, different name.
}
```

Two objects with the same ID yet different states can be equal per `equals` while having different hashes, breaking the `HashSet`/`HashMap` contract.

### Mistake 2: Null IDs Treated as Equal

```java
@Override
public boolean equals(Object other) {
    if (!(other instanceof Customer that)) {
        return false;
    }
    return Objects.equals(id, that.id);
}
```

Two new customers both with `id=null` will be treated as equal. Adding both to a `HashSet` before `persist` may drop one object even though they are two distinct customers.

### Mistake 3: `hashCode` Changes After `persist`

```java
@Override
public int hashCode() {
    return Objects.hashCode(id);
}
```

A database-generated ID can change from null to 42, changing the hash code while the object sits in a `HashSet`. Even if `equals` checks non-null IDs properly, the collection can still break.

### Mistake 4: Using Mutable Associations

```java
@Override
public int hashCode() {
    return Objects.hash(customer, items);
}
```

If `items` is a lazy collection, hashing can load huge amounts of data, recurse circularly across bidirectional relationships, or change the hash when items are added/removed. This is a very dangerous choice for entities.

**Rule:** if you plan to use an entity as a `Map` key or `Set` element, verify `equals/hashCode` invariants across transient, managed, detached, merged, and proxied states.

## 21. Lombok `@Data` on Entities Can Cause Side Effects

In some projects, Lombok is used to reduce boilerplate:

```java
@Data
@Entity
public class Order {
    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;
}
```

`@Data` typically generates `equals`, `hashCode`, and `toString` from fields (unless configured otherwise). On entities containing lazy associations or bidirectional graphs, auto-generated code can:

- Access lazy collections outside a Session, throwing `LazyInitializationException`.
- Cause infinite loops in `toString`/equality.
- Compare unstable mutable state.
- Make `HashSet` or `HashMap` misbehave after persist/update.
- Accidentally trigger extra SQL just to log an entity.

If using Lombok, explicitly specify which components go into `equals/hashCode` or write the equality contract intentionally. Do not let all entity fields participate automatically without checking the ORM lifecycle.

## 22. Composite Primary Keys: Identity Across Multiple Attributes

Not every entity has a single `Long id`. Some entities use composite keys, e.g., each product is unique per `tenantId` and `productCode`.

An identifier class:

```java
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class ProductKey implements Serializable {

    private String tenantId;
    private String productCode;

    protected ProductKey() {}

    public ProductKey(String tenantId, String productCode) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.productCode = Objects.requireNonNull(productCode);
    }

    public String getTenantId() { return tenantId; }
    public String getProductCode() { return productCode; }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof ProductKey that)) {
            return false;
        }
        return tenantId.equals(that.tenantId)
            && productCode.equals(that.productCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, productCode);
    }
}
```

Entity:

```java
@Entity
@Table(name = "products")
public class Product {

    @EmbeddedId
    private ProductKey id;

    @Column(nullable = false)
    private String name;

    protected Product() {}

    public Product(ProductKey id, String name) {
        this.id = java.util.Objects.requireNonNull(id);
        this.name = name;
    }

    public ProductKey getId() {
        return id;
    }
}
```

`ProductKey` must have consistent `equals/hashCode` because a composite identifier must behave as a value object. **Key components should not change during the persisted entity's lifecycle**.

When comparing two `Product`s from different Sessions, you can compare `ProductKey` if they share the same persistence namespace and entity type:

```java
boolean sameId = a.getId().equals(b.getId());
```

Note: comparing `EmbeddedId` compares a **value object**; whether entity `equals` itself uses `EmbeddedId` remains an independent design decision for the class.

## 23. Multi-Tenancy and Multiple Databases: Equal IDs Are Not Enough

Suppose two tenants both have a row `customers.id = 42`:

```text
Tenant HCM:
  customers.id=42, customer_code="CUS-HCM-42"

Tenant HN:
  customers.id=42, customer_code="CUS-HN-42"
```

If the application uses schema-per-tenant or database-per-tenant, `id = 42` is unique only **within a tenant**. These two objects are not the same customer.

Define the identity namespace:

```text
Entity identity within each persistence scope
= (Entity type, Tenant/Database scope, Primary key)
```

In a tenant-bound Hibernate Session, the context holds tenant information per multi-tenancy configuration. However, a utility `sameCustomerById(a, b)` accepting only two entity objects may **not automatically know which tenant each object came from**.

A DTO carrying a global identifier can be designed as:

```java
public record CustomerRef(
    String tenantId,
    Long customerId
) {}
```

`record` inherently provides value equality over both components. When passing identifiers across services, messages, or APIs, a namespace-explicit reference avoids mistaking rows with the same numeric ID.

If the business has a global UUID unique across all tenants, it can be used as a cross-tenant business reference, though domain contracts and access controls must still be enforced.

## 24. Entity Type and Hierarchy: Same ID, Different Type

Suppose there is an `Invoice` with ID 42 and a `Customer` with ID 42. They are two different entities:

```text
(Customer, 42) != (Invoice, 42)
```

With an inheritance hierarchy, an ID may need to be scoped to the root entity mapping or concrete subtype depending on the inheritance strategy. Thus, the equality implementation must align with hierarchy mapping, proxy behavior, and how the ORM defines entity keys.

A safe rule: **never write a "universal" entity comparison method using only `getId()`**.

An example helper not to write:

```java
boolean sameEntity(Object a, Object b) {
    return getId(a).equals(getId(b));
}
```

Lacking null, type, tenant, and proper identifier extraction checks, this helper can conflate unrelated entities.

### Where Should Equality Live?

There are three places to put comparisons:

1. **In entity `equals/hashCode`:** when the domain has a stable contract and entities frequently pass through Sets/Maps.
2. **In a reference/ID value object:** such as `CustomerRef(tenantId, customerId)`; often fits passing between services or requests.
3. **In a service method with explicit conditions:** such as `sameCustomerInCurrentTenant(a, b)`.

Not every entity has to override `equals()`. If an application does not use entities across collections requiring value equality and operates only within one Session, default reference equality can be simpler. What matters is understanding the consequences when passing objects across Sessions.

## 25. Querying and Comparing Entities Does Not Replace Access Control

Suppose a request sends `customerId = 42`. The code:

```java
Customer requested = session.find(Customer.class, 42L);

if (requested.equals(currentCustomer)) {
    // ...
}
```

is meaningful only after verifying:

- Where was `currentCustomer` loaded from?
- Do both entities belong to the same tenant/database?
- Is the request authorized to view or edit Customer#42?
- Does the equality contract actually verify identity?
- Could either object be transient/detached/proxy?

Lookups by ID are easily misused if the application omits tenant restrictions or authorization. Two objects having the same persistent identity does not mean every user is allowed to act on it. Equality serves the **identity model**, not **security policy**.

## 26. Comparing Entities With DTOs or Records

A DTO record typically has value semantics distinct from entities:

```java
public record CustomerView(
    Long id,
    String name
) {}
```

Two records are considered equal if their components are equal:

```java
CustomerView a = new CustomerView(42L, "Nguyễn An");
CustomerView b = new CustomerView(42L, "Nguyễn An");

System.out.println(a.equals(b)); // true
```

If the name differs:

```java
CustomerView c = new CustomerView(42L, "Nguyễn An mới");

System.out.println(a.equals(c)); // false
```

Even though both views share ID 42, record equality also checks `name`. That is **DTO snapshot value equality**, not entity persistent identity.

If you want a DTO representing only identity, use a reference record:

```java
public record CustomerId(Long value) {}
```

or `CustomerRef` with a tenant ID as shown earlier. This lets you use clear value equality without customizing `equals()` on every entity.

### Why Convert to a DTO Before Closing the Session?

DTOs avoid serializing entities containing lazy proxies, unloaded collections, and managed state. They also clearly define the data contract sent between requests/services. When receiving a DTO in a new transaction, the service loads the managed entity by ID and applies permitted changes.

## 27. Useful APIs When Working Across Multiple Sessions

| API | Role | Notes |
|---|---|---|
| `session.find(Entity.class, id)` | Loads a managed entity by ID | Returns null if not found; may use first-level cache |
| `session.getReference(Entity.class, id)` | Obtains a reference/proxy by ID | May skip SELECT initially; missing-entity error can surface on use |
| `session.contains(entity)` | Checks if this exact object is managed in the Session | Not synonymous with "DB has a row with this ID" |
| `session.persist(entity)` | Places a new entity into managed state | Do not use like merge on detached graphs |
| `session.merge(detached)` | Copies state into a managed instance | Use the returned object |
| `session.detach(entity)` / `session.evict(entity)` | Stops managing an entity | Does not delete the DB row |
| `session.clear()` | Detaches all entities in the Session | External Java references still remain |
| `session.refresh(entity)` | Requests refreshing managed state from DB per contract | Requires a managed entity and appropriate transaction/context |
| `sessionFactory.getCache()` | Accesses SessionFactory-level cache mechanisms | Does not turn multiple Sessions into one persistence context |

Specific APIs may vary slightly by Hibernate/Jakarta Persistence version. The table expresses general semantics in common usage.

## 28. Testing Single-Session and Multi-Session Cases

To understand identity thoroughly, use integration tests with a real database and your configured Hibernate `SessionFactory`.

### 28.1. Same-Session Test

```java
@Test
void sameSessionReturnsSameManagedInstance() {
    try (Session session = sessionFactory.openSession()) {
        Customer a = session.find(Customer.class, 42L);
        Customer b = session.find(Customer.class, 42L);

        assertNotNull(a);
        assertSame(a, b);
    }
}
```

`assertSame` checks Java reference identity without calling `equals`. This test shows the first-level cache and identity map working as expected.

### 28.2. Two Independent Sessions Test

```java
@Test
void differentSessionsCanHoldDifferentInstancesOfSameRow() {
    Customer a;
    Customer b;

    try (Session first = sessionFactory.openSession()) {
        a = first.find(Customer.class, 42L);
    }

    try (Session second = sessionFactory.openSession()) {
        b = second.find(Customer.class, 42L);
    }

    assertNotNull(a);
    assertNotNull(b);
    assertNotSame(a, b);
    assertEquals(a.getId(), b.getId());
}
```

This test **intentionally does not assert `a.equals(b)`**, because that outcome must match the entity's actual equality contract.

### 28.3. Two Transient Entities Test

```java
@Test
void differentNewCustomersDoNotEqualByNullId() {
    Customer a = new Customer("CUS-A", "A");
    Customer b = new Customer("CUS-B", "B");

    assertNull(a.getId());
    assertNull(b.getId());

    // When using non-null ID equality:
    assertNotEquals(a, b);
}
```

If the entity does not override `equals`, the assertion also passes because references differ. If the entity compares by an immutable business key, it passes because the two codes differ. The key check is **not treating null IDs on two new objects as equal**.

### 28.4. `HashSet` Stability Before/After `persist` Test

```java
@Test
void entityShouldRemainFindableInHashSetAfterPersist() {
    Customer customer = new Customer("CUS-NEW", "New");
    Set<Customer> set = new HashSet<>();

    set.add(customer);
    assertTrue(set.contains(customer));

    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        session.persist(customer);
        tx.commit();
    }

    assertTrue(set.contains(customer));
}
```

If `hashCode` depends on a generated ID, the test can expose the bucket bug. That is why you should test the transient → managed → detached lifecycle inside Java collections.

### 28.5. `merge` Returns a Different Managed Instance Test

```java
@Test
void mergeReturnsManagedCopy() {
    Customer detached;

    try (Session first = sessionFactory.openSession()) {
        detached = first.find(Customer.class, 42L);
    }

    try (Session second = sessionFactory.openSession()) {
        Transaction tx = second.beginTransaction();

        Customer managed = second.merge(detached);

        assertTrue(second.contains(managed));
        assertFalse(second.contains(detached));
        assertNotSame(detached, managed);
        assertEquals(detached.getId(), managed.getId());

        tx.commit();
    }
}
```

These snippets assume JUnit 5 assertions/imports, `Customer#42` test data set up, and an isolated test database. These examples are curriculum illustrations showing how to verify behavior.

### 28.6. Proxy Test

For an entity supporting lazy proxies:

```java
Customer proxy;
Customer loaded;

try (Session s1 = sessionFactory.openSession()) {
    proxy = s1.getReference(Customer.class, 42L);
}

try (Session s2 = sessionFactory.openSession()) {
    loaded = s2.find(Customer.class, 42L);
}

// Ensure the chosen equality does not force
// reading lazy fields on an already-detached proxy.
```

If `equals` relies on the ID getter, verify it does not trigger unintended DB access on the Hibernate version in use. If the implementation uses runtime class, proxy testing is all the more critical.

## 29. Testing Optimistic Locking With Two Sessions

A concurrency test can be structured as:

1. Open Session A, start transaction A, read Customer#42.
2. Open Session B, start transaction B, read Customer#42.
3. B modifies `name` and commits, incrementing `version`.
4. A modifies `name` on its stale state and flushes/commits.
5. Verify transaction A receives an optimistic locking failure when versioned updates are properly applied.
6. Roll back A, open a fresh Session, and confirm the final data reflects B's change.

Conceptual example:

```java
Session a = sessionFactory.openSession();
Session b = sessionFactory.openSession();

Transaction txA = a.beginTransaction();
Transaction txB = b.beginTransaction();

try {
    Customer ca = a.find(Customer.class, 42L);
    Customer cb = b.find(Customer.class, 42L);

    cb.rename("Tên từ B");
    txB.commit();

    ca.rename("Tên từ A");
    // With @Version, flushing/committing A may report a conflict.
    txA.commit();
} finally {
    if (txA.isActive()) txA.rollback();
    if (txB.isActive()) txB.rollback();
    a.close();
    b.close();
}
```

Database isolation/locking levels and test infrastructure may require ordering these steps carefully to avoid lock waits or deadlocks. In real integration tests, use proper transaction choreography/threads, explicit exception assertions, and controlled timeouts.

The lesson emphasizes: **sharing persistent identity does not mean two transactions hold valid concurrent state to write**. `@Version` protects versioned changes and has nothing to do with `==` results.

## 30. When Are `refresh()` and `clear()` Useful?

Suppose Session A loaded Customer, and later Session B committed an update. Session A still holds the stale snapshot:

```java
Customer a = sessionA.find(Customer.class, 42L);

// Session B updates the same row and commits...

sessionA.refresh(a);
```

`refresh` asks Hibernate to refresh the managed object's state from the database per contract and current isolation. If transaction isolation retains an older snapshot, understand your DBMS visibility rules; refreshing inside a running transaction is not guaranteed to bypass isolation semantics in every case.

If you want Hibernate not to reuse the old managed instance on the next query:

```java
sessionA.clear();

Customer reloaded = sessionA.find(Customer.class, 42L);
```

`clear()` detaches all managed entities, so a subsequent `find` can create a new managed instance. The old `a` still exists as a detached object; it does not vanish from the Java heap just because the Session was cleared.

`refresh` and `clear` are state-management operations; **they do not fix a broken `equals/hashCode` contract**. If equality depends on mutable fields, `refresh` can still change values participating in equality and break hash collections.

## 31. Handling Relationship Collections Across Multiple Sessions

Suppose an `Order` has multiple `OrderLine`s and code writes:

```java
Set<OrderLine> lines = new HashSet<>();
lines.add(lineFromSessionA);
lines.add(lineFromSessionB);
```

If two lines from different Sessions represent the same database row, the collection can hold duplicates under default reference equality. This can manifest as:

- Duplicate items displayed.
- Attempting to add a duplicate child to a relationship.
- Failing to remove an item from a Set when using a reloaded detached object.
- Hibernate detecting a persistence-identity conflict during cascade/flush.
- Database unique constraint violations.

For `Set` associations, the Java equality contract directly affects how the collection identifies elements. Yet changing entity `equals` is not a fix for every relationship mapping mistake: you still need proper owning side, cascades, orphan removal, unique constraints, and operation ordering.

### A Safer Pattern When Processing IDs Across Requests

Instead of keeping detached entities in a Set:

```java
Set<Long> selectedLineIds = new HashSet<>();
selectedLineIds.add(lineIdA);
selectedLineIds.add(lineIdB);
```

Then inside a new transaction, load the needed children by ID and verify they all belong to the right Order/tenant. For data spanning multiple entity types or multi-tenancy, use a reference type containing type/tenant/id.

This reduces reliance on entity equality when passing data across transaction boundaries.

## 32. Avoid Comparing Every Field of an Entity

An entity typically contains:

- Mutable data (`name`, `status`, `updatedAt`).
- Lazy associations (`orders`, `address`).
- Version for optimistic locking (`version`).
- Database-generated ID.
- Audit or caching fields.

If `equals` compares all of them:

```java
return Objects.equals(id, other.id)
    && Objects.equals(name, other.name)
    && Objects.equals(version, other.version)
    && Objects.equals(orders, other.orders);
```

then the same DB row can become "unequal" simply because two Sessions hold different states; moreover, equality can trigger collection loading and infinite recursion in bidirectional graphs.

**Entity identity** is not **deep object graph equality**. If business logic needs to compare changed contents, create a dedicated snapshot/value object or specialized comparator with an explicit field list.

Example:

```java
public record CustomerSnapshot(
    Long id, String name, long version
) {}
```

Two `CustomerSnapshot`s can be compared by full values, helping determine content differences. This is different from asking "do two entities have the same ID?"

## 33. Distinguishing Comparison Goals in Code Reviews

When reviewing code like:

```java
if (a.equals(b)) {
    // ...
}
```

determine the exact **intent**:

| Intent | Usually Appropriate Method |
|---|---|
| Checking if two variables are the same Java object | `a == b` |
| Checking if it is the same managed instance in one Session | `a == b` combined with persistence context control |
| Checking if it is the same persisted row in the same namespace | Entity type + non-null ID |
| Checking if it has the same immutable business code | Compare immutable natural/business key per contract |
| Checking if DTO contents match | Record/value-object equality |
| Checking if an entity currently belongs to a Session | `session.contains(entity)` |
| Checking if data is still fresh on UPDATE | `@Version`/optimistic lock, not `equals` |
| Checking access permission | Authorization/tenant policy, not identity alone |
| Checking where an object graph changed | Dedicated snapshot/comparator/diff |

A method named `sameCustomer` should document its contract clearly: same reference, same ID within tenant, or same business code? Clear naming and parameter types reduce bugs when multiple developers use it.

## 34. Common Mistakes and How to Fix Them

### Mistake 1: "Two Sessions load the same ID, yet `equals` returns false"

The usual cause is the entity keeping default `Object.equals`. If the business needs value-based persistent identity, establish an appropriate equality contract or compare ID/type in the service. Do not treat different references as a first-level cache bug.

### Mistake 2: "Two new unpersisted entities are treated as equal"

The cause may be `Objects.equals(id, other.id)` with both IDs null. Fix by requiring non-null IDs when comparing persisted identity, or using a unique immutable business key already known before persisting.

### Mistake 3: "Entity cannot be found in `HashSet` after persisting"

The usual cause is the hash code changing when the ID is generated. Avoid using a generated ID directly in `hashCode` when the object can enter a hash-based collection before persisting.

### Mistake 4: "Proxy and real entity share the same ID, yet `equals` fails"

The cause may be `getClass()` comparing the runtime proxy subclass against the entity class, or `equals` reading lazy fields. Choose a proxy-aware strategy and test on your actual Hibernate version.

### Mistake 5: "`merge` ran, yet the passed-in object is still detached"

This is expected behavior. Use the entity returned by `merge` to operate on managed state. Do not assume the input object changes reference or joins the persistence context.

### Mistake 6: "Reloaded the entity after Session B committed, yet Session A still has the old name"

Persistence context A retains its old managed snapshot. Review transaction isolation, caching, and appropriate refresh/clear/reopen Session workflows. ID equality does not solve data freshness.

### Mistake 7: "`merge` of a stale entity overwrote fresh data"

Manage optimistic locking and control which fields are updated. Prefer a DTO + loading the managed entity in a fresh transaction when only specific permitted attributes are edited.

### Mistake 8: "Two IDs 42 across two tenants are treated as one"

Comparing IDs without namespace. Include tenant/database scope in the reference or service contract.

### Mistake 9: "Lombok entity throws `LazyInitializationException` when logging"

Auto-generated `toString`/`equals/hashCode` may read lazy associations. Explicitly configure participating fields or write safe methods manually.

### Mistake 10: "Session reports an object with the same ID already exists"

Within one Session, Hibernate does not manage two different instances of the same entity key. An improper reattachment operation, such as calling `update` on a detached object when the Session already loaded an instance with the same ID, can cause a conflict. Use `merge` when you want to copy state, or operate on the existing managed instance.

## 35. Process for Choosing Equality on a New Entity

A simple yet effective workflow:

**Step 1 — Will the entity be used as a `Set` element or `Map` key?** If not, weigh whether overriding equality is truly necessary.

**Step 2 — Is there an immutable, unique business key assigned at creation?** If so, consider natural-key equality. Ensure uniqueness/normalization across the entire domain.

**Step 3 — If using a generated primary key, is the ID null while transient?** If so, `equals` must avoid treating two null IDs as the same persisted identity, and `hashCode` must remain stable across persist.

**Step 4 — Does the entity have inheritance/proxies?** If so, design type equality compatible with proxies/hierarchy rather than blindly copying `getClass()==other.getClass()`.

**Step 5 — Is there multi-tenancy or multiple DBs?** If so, define the identity namespace in services/references; do not compare bare numeric IDs across scopes.

**Step 6 — Are detached entities/`merge` used in APIs?** If so, test detached-versus-managed equality, handle stale state, and remember `merge` returns a different managed instance.

**Step 7 — Does the entity have lazy associations/mutable collections?** Keep them out of `equals/hashCode`.

**Step 8 — Test the lifecycle.** Transient, managed in one Session, detached across multiple Sessions, merge, proxies, `HashSet`, inheritance, and concurrency.

```mermaid
flowchart TD
    A["Need to compare entities?"] --> B{"Is the goal the same reference?"}
    B -->|Yes| R["Use =="]
    B -->|No| C{"Comparing persisted identity?"}
    C -->|Yes| D["Check type + non-null ID + namespace"]
    C -->|No| E{"Is there an immutable business key?"}
    E -->|Yes| F["Consider business-key equality"]
    E -->|No| G["Use a value object/DTO comparator per use case"]
    D --> H["Test transient, proxies,\ndifferent Sessions, and HashSet"]
    F --> H
```

## 36. Summary: "Same Entity" Has Multiple Meanings

Consider two objects:

```java
Customer a = loadFromSessionA(42L);
Customer b = loadFromSessionB(42L);
```

They can satisfy:

```text
a == b                           → false
a.getId().equals(b.getId())      → true
a.equals(b)                      → depends on equals() contract
a.getName().equals(b.getName())  → depends on state/updates in each Session
```

Meanwhile, a managed instance within the same Session can satisfy:

```java
Customer x = session.find(Customer.class, 42L);
Customer y = session.find(Customer.class, 42L);

x == y // true, if the row exists.
```

Principles to remember:

1. **The first-level cache is tied to each Session**, so the same Java reference guarantee applies only within the corresponding persistence context.
2. **Two different Sessions can hold two Java objects representing the same database row.**
3. **`==` checks reference identity**, not persisted identity across Sessions.
4. **`equals/hashCode` is designed by the domain**, not ID comparison by default; it must be consistent and stable, especially with `HashSet`.
5. **Generated IDs change from null to a value**, so transient state must be handled properly.
6. **Proxies and inheritance complicate determining "same entity type"**; avoid equality that reads lazy fields.
7. **`merge` returns a managed instance; the detached object passed in remains detached.**
8. **Same ID does not mean same latest state**; use transaction isolation, `refresh`, and `@Version` when handling concurrency.
9. **IDs have scope**: entity type, database, and tenant; do not blindly compare two numeric IDs.
10. **DTOs/reference value objects are usually better for transferring identifiers across request/service boundaries**, while managed entities should be operated on within clear transactions.

In Hibernate, understanding the boundaries between **Java identity, in-Session identity, and persistence identity** is the foundation for comparing entities accurately. A sound design explicitly states what "equal" means in each use case, rather than letting `==`, `equals`, and `@Id` accidentally be treated as three ways of writing the same check.
