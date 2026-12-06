# Unique Entity Identity Within the Same Persistence Context

An important difference between **JPA (Jakarta Persistence)** and plain JDBC operations is that JPA does not merely convert a database row into a Java object and return it. JPA also manages the **identity** and **state** of entities within a **persistence context**.

Suppose an application executes twice:

```java
Customer first = entityManager.find(Customer.class, 42L);
Customer second = entityManager.find(Customer.class, 42L);
```

If the same `EntityManager` with an active persistence context is used and the corresponding row exists, JPA maintains a core rule: **the same entity identity within the same persistence context corresponds to a single managed entity instance**. Therefore, when both calls return that entity, you can expect:

```java
first == second // true
```

This does not mean the entire application has a single `Customer` for ID 42. When using a different persistence context, you may receive a different Java object, even though both objects represent **the same database row**.

This lesson analyzes the exact scope of this uniqueness, how it relates to `find()`, JPQL, entity references/proxies, `persist()`, `merge()`, `detach()`, `clear()`, and transaction management models. Understanding this principle helps prevent lost updates, misidentifying instances, and using detached entities as if they were still managed.

## 1. Three Kinds of "Identity" to Distinguish

When saying two entities are "the same", you need to specify which aspect is being compared.

### 1.1. Java Reference Identity

```java
a == b
```

This expression checks whether `a` and `b` refer to **the same object in the JVM**.

For example:

```java
Customer a = new Customer("Nguyễn An");
Customer b = a;

System.out.println(a == b); // true
```

If a new object is created:

```java
Customer c = new Customer("Nguyễn An");
System.out.println(a == c); // false
```

Even though the displayed data is identical, they are still two Java objects.

### 1.2. Persistent Entity Identity

A JPA entity has a primary key mapped using `@Id`, `@EmbeddedId`, or `@IdClass`. For example:

```java
@Entity
public class Customer {
    @Id
    private Long id;

    // ...
}
```

Two `Customer` objects with the same primary key can represent **the same entity identity at the persistence layer**, even when they are two different Java objects loaded from two persistence contexts.

Conceptually, persistent identity depends on **the entity type and primary key value** within the scope of the persistence unit and the data it manages; you must not assume that the number `42` alone is enough to distinguish every entity. `Customer #42` and `Order #42` are two different entity identities.

### 1.3. Equality According to `equals()`

```java
a.equals(b)
```

The result depends on how the class defines `equals()`.

- If `equals()` is not overridden, the behavior inherited from `Object` is usually equivalent to reference identity.
- If overridden based on the primary key, two instances with different references may be considered equal.
- If overridden based on a business key, equality may also depend on business rules, even before a database ID exists.

**JPA manages the uniqueness of managed instances by entity identity; JPA does not prescribe that every entity class must use a single way of writing `equals()/hashCode()`.**

| Check | Question Answered | Scope |
| --- | --- | --- |
| `a == b` | Are they the same Java object? | Within the JVM |
| Do two persistent identities match? | Do they have the same entity type and the same primary key? | According to mapping/persistence unit |
| `a.equals(b)` | Does the class consider the two objects equal? | Determined by the `equals()` implementation |
| Do two rows have the same data? | Do the columns currently have identical values? | Relational data at the time of inspection |

Mixing up these four things is the source of many bugs when working with JPA entities.

## 2. What Does a Persistence Context Actually Manage?

A **persistence context** is the set of entity instances managed by a JPA provider together with their corresponding identities and state. You can picture it as an in-memory identity lookup table, often called an **identity map** or **first-level cache**.

Conceptual diagram:

```text
                 EntityManager
                      │
                      ▼
               Persistence Context
        ┌──────────────────────────────────┐
        │  (Customer, ID=42) → object A     │
        │  (Customer, ID=73) → object B     │
        │  (Order,    ID=42) → object C     │
        └──────────────────────────────────┘
                   │         ▲
                   │ SQL     │ row data
                   ▼         │
                 Database
```

Within the same context:

- Looking up `Customer #42` returns **managed instance A** if it is currently managed.
- Looking up `Customer #42` again does not create a **second managed Customer instance** representing the same identity.
- `Customer #73` is a different identity, so it is represented by instance B.
- `Order #42` is also a different identity from `Customer #42`, so it is represented by instance C.

This is a **mental model**, not a requirement that providers implement a specific `HashMap` or a single specific data structure. Providers may use multiple internal structures to manage state, proxies, snapshots, and dirty checking.

### Why Is Uniqueness Important?

If a single context contained two different managed objects both representing `Customer #42`:

```text
Customer A: id=42, name="Nguyễn An"
Customer B: id=42, name="Trần Bình"
```

then upon flush, the provider would have to resolve two conflicting state versions of the same identity. The rule of **one managed instance per identity** avoids forcing the provider to guess which object is the right representative within the context.

This characteristic supports:

1. **In-memory reference consistency:** different navigation paths accessing the same entity identity encounter the same managed instance.
2. **Dirty checking:** the provider tracks a single managed representative of an entity and detects state changes.
3. **Relationships between entities:** multiple associations can reference the same managed object.
4. **Avoiding unnecessary object creation:** if an entity is already managed, a query can reuse the existing instance.

It does **not** by itself replace transaction isolation, optimistic locking, or synchronization mechanisms across processes.

## 3. A Running Illustrative Entity

Example `Customer`:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    @Version
    private long version;

    protected Customer() {
        // JPA instantiates the entity when needed.
    }

    public Customer(String fullName) {
        rename(fullName);
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public long getVersion() {
        return version;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("fullName");
        }
        this.fullName = newName.trim();
    }
}
```

Here:

- `id` identifies the persistent identity in the database.
- `version` supports optimistic locking for appropriately versioned changes.
- `fullName` is the mapped business state.
- The `protected` no-args constructor allows the JPA provider to instantiate the entity under the standard contract.
- The business constructor validates data when the application creates a new Customer.

`@Version` is introduced to illustrate that **identity within a persistence context and concurrent update detection are two separate mechanisms**. You can understand the identity example even when an entity does not use versioning.

## 4. Calling `find()` Twice in the Same Context: Same Instance

A simple resource-local example:

```java
EntityManager em = entityManagerFactory.createEntityManager();

try {
    Customer first = em.find(Customer.class, 42L);
    Customer second = em.find(Customer.class, 42L);

    if (first != null) {
        System.out.println(first == second); // true
        System.out.println(em.contains(first)); // true
    }
} finally {
    em.close();
}
```

Assuming the row `customers.id = 42` exists and both calls use the same persistence context:

- On the first call, the provider may query the DB or use a cache to retrieve the state, then manage the instance.
- On the second call, the entity with the same identity is already managed, so the provider returns that instance.
- Both Java variables point to the same object.

Key takeaway:

**The important guarantee is the uniqueness of the managed instance, not a fixed number of SQL statements.**

The first `find()` might require SQL, might leverage a second-level cache, or might find state already loaded by another operation. Additionally, provider internals may have to deal with proxies or lifecycle metadata. Therefore, you cannot reliably count queries from two Java statements alone without considering context.

### What If the ID Does Not Exist?

```java
Customer missing = em.find(Customer.class, 999999L);
// Normally returns null if the entity is not found.
```

When `find()` returns `null`, there is no managed Customer instance to compare identity against. Do not interpret `null == null` as proof of an identity map.

### What If an Instance Is Already Managed?

```java
Customer customer = em.find(Customer.class, 42L);

Customer again = em.find(Customer.class, 42L);
// again is the same managed instance as customer.
```

This remains true even if the entity was previously loaded via JPQL, an association, or another JPA operation in the same context, provided the result represents the same persistent identity.

## 5. Do `find()` and JPQL Share the Same Identity Map?

Yes. A persistence context is not a separate cache per query type. A `Customer #42` entity returned from different queries within the same context is still **the same managed instance**.

For example:

```java
Customer first = em.find(Customer.class, 42L);

Customer second = em.createQuery(
    "SELECT c FROM Customer c WHERE c.id = :id",
    Customer.class
).setParameter("id", 42L)
 .getSingleResult();

System.out.println(first == second); // true
```

Assuming the entity exists, the `EntityManager` is the same, and the context has not been cleared/detached, both retrieval paths correspond to one identity.

The same thing can happen when the same entity is encountered again through associations:

```java
Order order1 = em.find(Order.class, 101L);
Order order2 = em.find(Order.class, 102L);

Customer customer1 = order1.getCustomer();
Customer customer2 = order2.getCustomer();
```

If both Orders reference `Customer #42` in the same context, the persistence context manages one corresponding Customer identity. The provider may use a reference/proxy depending on lazy loading strategy, but you should not imagine each navigation path creating an independent managed entity for the same row.

### JPQL Results Can Contain Duplicate References

Suppose one Customer has three Orders. JPQL:

```java
List<Customer> results = em.createQuery(
    "SELECT c FROM Customer c JOIN c.orders o " +
    "WHERE c.id = :id",
    Customer.class
).setParameter("id", 42L)
 .getResultList();
```

Depending on query semantics and provider version, the result may reflect multiple joined rows for the same root Customer if appropriate deduplication is not used. **Managed instance uniqueness does not mean a result `List` always contains each entity exactly once.**

You need to distinguish:

- **Unique managed instance:** same identity → one managed Java object in the context.
- **Unique list element:** query results can contain repeated references to that object when a JOIN produces multiple rows.

When deduplicating results by entity is needed, you can use JPQL `DISTINCT`:

```java
List<Customer> customers = em.createQuery(
    "SELECT DISTINCT c FROM Customer c JOIN c.orders o",
    Customer.class
).getResultList();
```

How the provider generates SQL or processes DISTINCT may vary, but the intent at the JPQL level is to eliminate corresponding duplicate results.

## 6. How Does Uniqueness Help Dirty Checking?

Suppose:

```java
em.getTransaction().begin();

Customer first = em.find(Customer.class, 42L);
Customer second = em.find(Customer.class, 42L);

first.rename("Nguyễn An Mới");

System.out.println(second.getFullName());
// Nguyễn An Mới, because first and second are the same managed object.

em.getTransaction().commit();
```

Both variables point to the same object. When `rename()` modifies `fullName`, reading through `second` sees the change in memory without needing a synchronization step between two objects.

At flush/commit time, the provider can detect that persistent state has changed and generate the corresponding `UPDATE`:

```sql
UPDATE customers
SET full_name = ?, version = ?
WHERE id = ? AND version = ?;
```

The SQL illustrates optimistic locking; the actual statement depends on the provider, dialect, mapping, and which columns are updated.

### An Identity Map Is Not a Cross-Transaction Overwrite Protection Mechanism

If two different contexts concurrently manage `Customer #42`, each context has its own copy of the state. One context changes the name to A, the other changes the name to B. Having each context hold only one instance does not resolve inter-context conflicts.

That is why applications need:

- Appropriate transactions.
- Isolation levels and DB constraints aligned with business rules.
- `@Version` if optimistic locking is needed.
- Or pessimistic locking when operations must be serialized.

**An identity map solves identity consistency within a single context; concurrency control solves interaction across contexts/transactions.**

## 7. Two `EntityManager`s: Same DB Row, Potentially Different Java Objects

For example:

```java
EntityManager em1 = entityManagerFactory.createEntityManager();
EntityManager em2 = entityManagerFactory.createEntityManager();

try {
    Customer c1 = em1.find(Customer.class, 42L);
    Customer c2 = em2.find(Customer.class, 42L);

    // Two independent contexts can create two different Java objects.
    System.out.println(c1 == c2); // typically false if both exist

    System.out.println(em1.contains(c1)); // true
    System.out.println(em2.contains(c2)); // true
    System.out.println(em1.contains(c2)); // false
} finally {
    em1.close();
    em2.close();
}
```

`c1` and `c2` have the same persistent identity `Customer #42` but belong to two different persistence contexts. They are not required to be the same Java reference.

Diagram:

```text
EntityManager em1                   EntityManager em2
     │                                   │
     ▼                                   ▼
Persistence Context 1              Persistence Context 2
(Customer,42) → object A           (Customer,42) → object B
     │                                   │
     └──────────┬────────────────────────┘
                ▼
       customers.id = 42 (DB)
```

**The single-instance guarantee is not an application-wide singleton.** It applies within each individual persistence context.

### Do Not Arbitrarily Share an EntityManager Across Threads

`EntityManager` and persistence contexts are generally not designed for concurrent access as a thread-safe resource shared by the application itself. You should not store an application-created `EntityManager` in a static field and use it across all HTTP requests.

Systems usually manage `EntityManager` per request, per transaction, or via an appropriate container/framework mechanism. In Spring and Jakarta EE, the injected reference may be a proxy/handle and specific context rules are provided by the environment; distinguish that from manually sharing an actual `EntityManager` instance.

## 8. How Does a Persistence Context Differ from a Transaction?

A common misconception is treating **every transaction as always equivalent to one persistence context**. The two concepts are related but not completely identical.

- **Persistence context**: the scope managing entity identity and state.
- **Transaction**: the scope processing operations that require atomicity and consistency according to JPA/database rules.

In Jakarta EE applications, you often encounter a **transaction-scoped persistence context**. A context is bound to a transaction; within that transaction, JPA operations are coordinated to manage entities together.

There is also the **extended persistence context**, especially in stateful components and long-running business workflows. This context can span multiple transactions, but must still obey synchronization/lifecycle rules and must not be understood as an arbitrary system-wide cache.

With an application-managed `EntityManager`, the context lifecycle depends on how the `EntityManager` is created/closed and the corresponding synchronization/transaction type. Therefore, a safe rule when analyzing identity is:

> Ask **"Do both operations use the same persistence context managing the entity?"**, rather than only asking **"Do they share the same transaction name or the same Java method?"**.

### In Spring Data JPA Applications

A Spring method annotated with `@Transactional` typically operates with an `EntityManager`/persistence context bound to the transaction according to framework configuration. Two repository calls in the same transaction can receive the same managed instance for a given ID.

Conversely, two repository calls not wrapped in a shared transaction **should not be assumed to share the same persistence context** just because they are in the same service method or the same HTTP request. You must examine transaction boundaries, how `EntityManager` is managed, and configurations like Open EntityManager in View if applicable.

Lifecycle details belong to the framework/container; the JPA specification sets the rules for the context and entity identity within that scope.

## 9. Does `getReference()` Break Uniqueness?

JPA provides:

```java
Customer reference = em.getReference(Customer.class, 42L);
```

The typical purpose is to obtain a **reference to an entity identity** without necessarily loading all persistent state immediately. The provider may use a proxy or another technique; when SQL occurs and how nonexistent IDs behave depend on the contract and implementation.

For example:

```java
Customer ref = em.getReference(Customer.class, 42L);
Customer loaded = em.find(Customer.class, 42L);
```

Within the same context, JPA still maintains the principle of one managed entity instance for the same identity; however, **you should not infer implementation details such as "getReference always creates a new proxy" or "find always issues SQL"**.

Things to note:

- `getReference()` may not immediately verify that the row actually exists in the DB.
- Accessing the state of the reference may trigger loading.
- If the ID does not exist, the provider may throw `EntityNotFoundException` upon access.
- A proxy may be a subtype or provider-specific wrapper mechanism; `getClass()`, reflection, and `equals()` implementations relying on the runtime class must be designed carefully.
- The uniqueness of **managed entity identity** is not a promise that all libraries/proxies use the exact same runtime class.

### Why Is `getReference()` Useful?

Suppose you need to link a new `Order` to an existing `Customer`:

```java
Customer customerRef =
    em.getReference(Customer.class, existingCustomerId);

Order order = new Order(customerRef);
em.persist(order);
```

If you do not need to read the customer's name or email, you may not need to load the entire Customer just to set the foreign key. However, if the ID is wrong, the transaction can fail due to a foreign key violation or upon dereferencing. `getReference()` **is not a substitute for an ID-existence check** when business logic requires a clear error message.

## 10. A New/Transient Entity Does Not Automatically Become Managed

For example:

```java
Customer a = new Customer("Nguyễn An");
Customer b = new Customer("Nguyễn An");

System.out.println(a == b); // false
```

Both are **new/transient** Java objects without a JPA-managed persistent identity. You cannot apply the "single managed instance" rule to conclude they represent the same customer just because their names match.

When:

```java
em.getTransaction().begin();

Customer a = new Customer("Nguyễn An");
em.persist(a);

System.out.println(em.contains(a)); // true

em.getTransaction().commit();
```

`a` becomes managed in the appropriate context, and JPA coordinates saving the entity and generating the key according to the declared strategy.

### Two New Objects with Duplicate Natural Keys Are Not Automatically Merged

Suppose two `Customer` instances have duplicate emails. Even if email is considered a unique business key, JPA does not automatically merge two new objects just because their field contents match. Validation and a DB unique constraint are required to determine whether two rows with the same email are permitted.

A **business key** such as email, phone number, or account code is not automatically the **primary key** used in the persistence context. If the domain uses a business key as `@Id`, identity rules are based on that mapping; otherwise, it is an ordinary field with its own constraints.

## 11. Entity Identity and Primary Keys Must Be Stable

For an entity with `@Id`:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

`id` is the core component of persistent identity. Once an entity is persistent, you must not manually change the primary key of a managed entity.

Example of a risky API design:

```java
public void setId(Long newId) {
    this.id = newId;
}
```

If `Customer #42` is already managed in the identity map, code manually changing `id` to `73` causes the object's state to no longer match the identity the context is tracking. JPA does not define this as a standard way to "move" an entity to another row; it can cause errors on flush or unsupported results.

**Design guideline:** do not expose arbitrary setters for a generated primary key; IDs should be handled by the provider/DB according to the chosen strategy. If the business genuinely needs a mutable code, put that code in a separate attribute rather than turning it into an unstable primary key.

### Composite Keys Are Also Identity

An entity with a composite key:

```java
@EmbeddedId
private EnrollmentId id;
```

or `@IdClass` still follows the principle of one managed instance per persistent identity. In this case, identity consists of the **set of key components** as mapped, not a single `Long`.

A value type used as a composite key must implement `equals()/hashCode()` consistently with key values and have the structure required by JPA. You must not mutate the contents of an embedded ID currently representing the identity of a managed entity.

## 12. `detach()`: An Identity Is No Longer Managed by the Context

Suppose:

```java
Customer first = em.find(Customer.class, 42L);

System.out.println(em.contains(first)); // true

em.detach(first);

System.out.println(em.contains(first)); // false
```

After `detach(first)`, the `first` object still exists in memory, still has `id` and the loaded fields. But it is **no longer managed** by that context.

If the context subsequently needs to load `Customer #42`:

```java
Customer second = em.find(Customer.class, 42L);
```

the provider can create another managed instance for that identity, because `first` was detached.

Diagram:

```text
Before detach:
Persistence Context
  (Customer,42) ───► first (managed)

After detach:
Persistence Context
  no longer manages first
first (detached) still exists in the JVM

After find:
Persistence Context
  (Customer,42) ───► second (managed)

first and second can share the same ID but have different Java references.
```

This does not violate the identity rule: at any one time, the context holds only **one managed instance** for that identity; the old object has been detached.

### Are Changes to a Detached Object Automatically Written?

No. For example:

```java
em.detach(first);
first.rename("New Name");

// No more dirty checking for first in this context.
```

Modifying fields on a detached object is not automatically flushed to the DB by the old context. An explicit business operation is required, such as loading a managed entity and applying the changes, or using `merge` appropriately.

With associations and cascades, `detach` also has propagation rules when mappings use `CascadeType.DETACH` or `CascadeType.ALL`. This needs to be understood when operating on object graphs, though it does not change the core definition of managed identity.

## 13. `clear()`: Emptying the Persistence Context

`EntityManager.clear()` detaches **all** managed entities from the context:

```java
Customer a = em.find(Customer.class, 42L);
Customer b = em.find(Customer.class, 73L);

em.clear();

System.out.println(em.contains(a)); // false
System.out.println(em.contains(b)); // false
```

If `find(Customer.class, 42L)` is called afterward:

```java
Customer newlyManaged = em.find(Customer.class, 42L);
```

then the provider can create a new managed instance representing `Customer #42`. `a` remains a detached object in the JVM, but is no longer the managed representative.

### `clear()` Does Not Delete Rows from the Database

`clear()` is **not** `DELETE` and is also **not** `ROLLBACK`. It disassociates objects from the context.

Important risk: unflushed changes on managed entities may not be synchronized when `clear()` detaches them.

For example:

```java
em.getTransaction().begin();

Customer customer = em.find(Customer.class, 42L);
customer.rename("Name that will be ignored");

em.clear();

// Because clear was called before flush, do not expect the change
// just made to still be synchronized by the context on commit.

em.getTransaction().commit();
```

If you want to ensure pending changes are sent to the DB before clearing, call `flush()` appropriately while the transaction is active and valid:

```java
em.flush();
em.clear();
```

However, `flush()` does not mean the transaction has committed. If the transaction subsequently rolls back, flushed changes can still be undone according to DB semantics.

### When Is `clear()` Needed?

In batch processing with many entities, the context can hold a large number of objects and snapshots. A common technique is processing in batches:

```java
for (int i = 0; i < items.size(); i++) {
    em.persist(items.get(i));

    if ((i + 1) % 100 == 0) {
        em.flush();
        em.clear();
    }
}
```

After each clear, the previous objects become detached. This is an intentional memory management measure, but you must avoid reusing them as managed entities in subsequent steps.

## 14. `merge()`: Managed Copy, Not Mechanically Reattaching the Old Object

`merge()` is a major source of confusion regarding identity.

Suppose:

```java
Customer detached = ...; // Entity with ID 42, no longer managed.

em.getTransaction().begin();

Customer managed = em.merge(detached);

System.out.println(em.contains(managed));  // true
System.out.println(em.contains(detached)); // typically false

em.getTransaction().commit();
```

For a detached entity, `merge` copies the necessary state from the passed-in object to a **corresponding managed instance** and returns that managed instance. The `detached` object **does not automatically become managed** simply because it was the argument to `merge`.

Therefore:

```java
Customer managed = em.merge(detached);

managed.rename("Name A");  // modifies the managed instance

detached.rename("Name B"); // detached remains detached
```

Do not expect subsequent changes on `detached` to be flushed, unless the application calls another merge or performs an explicit synchronization operation.

### If the Context Already Has Customer #42

```java
Customer existing = em.find(Customer.class, 42L);
Customer merged = em.merge(detachedCustomerWithId42);

System.out.println(existing == merged); // true
```

When this identity is already managed in the context, `merge` uses the corresponding managed representative to receive the state. This example illustrates why the identity map still holds only one managed instance, even though another detached object was passed in.

### Why Not Edit a Managed Entity by Creating a Manual Copy?

Suppose the application has:

```java
Customer managed = em.find(Customer.class, 42L);
Customer anotherObject = ...; // same ID, but a different object
```

There is no standard mechanism to make both objects **two managed representatives** of the same identity within one context. If state needs to be updated, you should:

- Modify `managed` directly via domain methods, or
- Use `merge()` with an understanding of the returned managed copy, cascades, and optimistic locking.

Putting a detached object into an association and expecting it to become managed immediately can lead to other state errors; you must control the boundary between managed and detached.

## 15. Why Calling `persist()` on a Detached Entity Is Misuse

`persist()` is used to transition a **new** entity into the persistent state. If an object already has a DB row and is detached, it does not become "new" just because it is not in the current context.

Example of misguided intent:

```java
Customer detached = loadInAnotherContext();
em.persist(detached);
```

Depending on the provider and specific state, this code can cause `EntityExistsException`, `PersistenceException`, or an error at flush/commit. You should not use `persist()` as a generic "ensure entity is managed" command for any object with an ID.

The sensible approach is to identify your intent:

| Intent | Typically Appropriate Operation |
| --- | --- |
| Create a new, not-yet-persistent Customer | `persist(newCustomer)` |
| Load an existing Customer by ID | `find(Customer.class, id)` |
| Need a reference to an entity with a known ID | `getReference()`, keeping existence checks in mind |
| Update the state of an already managed entity | Call domain methods directly |
| Synchronize the state of a detached entity | `merge(detached)`, using the managed result |
| Stop managing a single entity | `detach(entity)` |
| Detach all managed entities | `clear()` |

**Entity state matters just as much as ID.** Having an ID on an object is not enough to conclude that it is managed.

## 16. `contains()` Helps Determine Whether an Entity Is Managed

`EntityManager.contains(entity)` is used to check whether an entity instance belongs to the `EntityManager`'s persistence context.

For example:

```java
Customer managed = em.find(Customer.class, 42L);

System.out.println(em.contains(managed)); // true

em.detach(managed);
System.out.println(em.contains(managed)); // false
```

An object from another context:

```java
Customer a = em1.find(Customer.class, 42L);

System.out.println(em1.contains(a)); // true
System.out.println(em2.contains(a)); // false
```

`contains()` checks **whether the instance is managed by the context**, not the question "does the database have a row with this ID?". To check row existence, use an appropriate query.

Do not write:

```java
if (!em.contains(entity)) {
    em.persist(entity);
}
```

as a general rule. `!contains` could mean new, detached, or an instance from another context; handling differs for each case.

## 17. Entity Uniqueness and Collection Associations

Suppose two orders belong to the same customer:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

in the `PurchaseOrder` class.

Two orders:

```text
orders:
  id=101, customer_id=42
  id=102, customer_id=42
```

When loading both Orders in the same persistence context:

```java
PurchaseOrder firstOrder =
    em.find(PurchaseOrder.class, 101L);

PurchaseOrder secondOrder =
    em.find(PurchaseOrder.class, 102L);

Customer customer1 = firstOrder.getCustomer();
Customer customer2 = secondOrder.getCustomer();
```

JPA manages `Customer #42` as one entity identity within the context, rather than creating two separate managed Customer objects corresponding to each Order. With proxies/lazy loading, initialization and access details depend on the provider; conceptually, both associations point to one persistent entity identity.

This matters when mutating the object:

```java
customer1.rename("Nguyễn An");

System.out.println(customer2.getFullName());
// Same state of the Customer managed in the context.
```

### A Collection Can Repeat Result Elements Without Repeating Managed Instances

A query joining multiple child records can produce multiple SQL rows corresponding to the same parent. The provider may return multiple references to the parent in the result list depending on query semantics, yet they can still point to the same managed instance.

**Do not use `results.size()` of a JPQL JOIN not designed for deduplication to infer the number of distinct entity identities.** Use `DISTINCT`, `COUNT(DISTINCT ...)`, or an appropriate projection.

## 18. Entity Identity Is Not Synonymous with Business Key

Suppose there are two Customers:

```text
customers:
id  email
42  an@example.com
73  an+new@example.com
```

Even if the business considers email a *natural key*, it does not automatically become the JPA primary key if the mapping uses `id`.

```java
@Id
private Long id;

@Column(unique = true)
private String email;
```

The JPA identity map manages by `id`, not by the `email` value. Each `Customer` with its own ID will be a separate entity identity even if their emails are identical in Java before the database enforces uniqueness.

A business key can change (email, phone number), so it is often unsuitable as a stable identity criterion in every situation. Distinguish:

- **Primary key/JPA identity:** how the persistence context identifies an entity.
- **Business key:** a business value used to look up or enforce uniqueness.
- **Object reference:** the object address in the JVM.
- **`equals()/hashCode()`:** the equality rules implemented by the class.

If email is used as `@Id`, that is a different mapping design choice; you must ensure the primary key is sufficiently stable and mutation rules are appropriate.

## 19. `equals()/hashCode()` and Two Entities with the Same ID Across Two Contexts

This is a common design problem when entities are placed in a `Set` or used as keys in a `Map`.

Suppose:

```java
Customer a = em1.find(Customer.class, 42L);
Customer b = em2.find(Customer.class, 42L);

System.out.println(a == b); // different references in two contexts
```

If the class does not override `equals()`, `a.equals(b)` may be `false`. Yet in terms of persistent identity, both represent `Customer #42`.

Some teams choose to implement `equals()` based on the primary key when the ID is non-null. However, **transient** entities without an ID yet and proxies must be handled carefully.

### Mistake: Treating All Entities with Null ID as Equal

The following code is unsuitable:

```java
@Override
public boolean equals(Object other) {
    if (!(other instanceof Customer c)) return false;
    return Objects.equals(id, c.id);
}
```

Two new Customers both having `id == null` will be considered equal because `Objects.equals(null, null)` returns true. In a `HashSet`, one of the two objects could be lost from the collection even though they are distinct.

### Mistake: Hash Code Changing After `persist()`

For example:

```java
@Override
public int hashCode() {
    return Objects.hashCode(id);
}
```

If the ID changes from `null` to `42` after persist, the hash code changes. An object already placed in a `HashSet` may no longer be found/removed properly through standard hashing lookup.

### A Design Direction Worth Considering

For entities using generated IDs without a suitable immutable business key, a commonly discussed pattern is:

```java
@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (!(other instanceof Customer c)) return false;
    return id != null && id.equals(c.getId());
}

@Override
public int hashCode() {
    return Customer.class.hashCode();
}
```

This pattern illustrates these ideas:

- Same reference is equal.
- Two different transient instances are not automatically equal when both have null IDs.
- Two persistent entities with the same ID can be considered equal.
- Hash code does not change when the ID is generated.

However, **it is not a universal formula**. If the system uses entity inheritance, proxy subclasses, multiple persistence units, or different runtime class rules, type determination needs to be adjusted, potentially depending on the provider. `Customer.class.hashCode()` is a simple example for a class without a complex hierarchy; do not copy it mechanically when inheritance gives classes different identity semantics.

The most important takeaway for this lesson: **you do not need to override `equals()` to ensure JPA manages only one instance per identity within the same persistence context**. That is the provider's responsibility, independent of application-written `equals()`.

## 20. First-Level Cache Differs from Second-Level Cache

A persistence context is often described as a **first-level cache**. Some providers also support a **second-level cache** or shared cache across multiple contexts.

### First-Level Cache / Identity Map

- Bound to a specific persistence context.
- Maintains the identity of managed entities in that context.
- Tracks state changes for dirty checking.
- Affected by `detach()`, `clear()`, `close()`, and context lifecycle.

### Second-Level Cache / Shared Cache

- Can be shared across multiple persistence contexts depending on provider/configuration.
- Can hold entity state or other data to reduce database accesses.
- Does not turn two persistence contexts into the same context.
- **Does not mean two `EntityManager`s must return the same Java object reference**.

Diagram:

```text
Context A                       Context B
Customer 42 → Object A          Customer 42 → Object B
       │                               │
       └───────────┬───────────────────┘
                   ▼
          Optional Shared Cache
                   │
                   ▼
                Database
```

Even when a cache shares state, each context must still manage the identity of **its own managed entity instance**.

### When the Shared Cache Is Stale

If another program updates the database directly, the second-level cache and first-level context may still hold stale data. Appropriate eviction, refresh, invalidation, or transaction/cache consistency strategies compatible with the provider are needed.

**Identity consistency does not mean the latest data from the database is always automatically reloaded.**

## 21. Identity Map Does Not Guarantee Data Freshness

Suppose:

1. `em1` loads `Customer #42`, whose name at the time is "An".
2. A transaction on `em2` updates the DB to "An Mới" and commits.
3. `em1` calls `find(Customer.class, 42L)` again.

Because Customer #42 is already managed in `em1`, the `find()` call can return **the same existing instance** with the previously loaded state, instead of automatically querying the new name from the DB.

This preserves identity uniqueness within the context, but the application may see **stale state**.

### When State Must Be Refetched from the DB

```java
Customer customer = em.find(Customer.class, 42L);

// At an appropriate point:
em.refresh(customer);
```

`refresh()` is intended to synchronize a managed entity's state from the database according to JPA rules and appropriate locks/cascades. It must be used in a valid transaction/context while understanding the impact on unflushed local changes.

Alternatively, you can use a new transaction/context, cache bypass options, or a locking strategy if specific consistency is required.

### Do Not Replace Optimistic Locking with the Identity Map

If two contexts update the same row, `@Version` helps detect write conflicts under optimistic locking semantics. Each context maintaining its own identity is not enough to prevent lost updates.

When encountering stale data issues, distinguish:

- State currently managed in the context.
- Second-level cache.
- Database transaction isolation/snapshots.
- Bulk SQL operations or updates outside ORM.
- Optimistic/pessimistic locking mechanisms.

You should not simply call `find()` repeatedly expecting it to always load the latest record.

## 22. Bulk JPQL Updates and Native SQL Can Desynchronize the Context

Suppose the context has loaded:

```java
Customer customer = em.find(Customer.class, 42L);
```

Then a bulk update is executed:

```java
em.getTransaction().begin();

em.createQuery(
    "UPDATE Customer c SET c.fullName = :name " +
    "WHERE c.id = :id"
).setParameter("name", "New Name")
 .setParameter("id", 42L)
 .executeUpdate();

em.getTransaction().commit();
```

Bulk updates have their own semantics and **do not automatically update the state of every managed entity instance in the persistence context**. `customer.getFullName()` may still hold the old name in memory.

The same can happen when executing native SQL directly or when another application modifies the DB. The existence of an identity map does not mean the provider automatically observes every change occurring outside the dirty-checking process of managed entities.

Depending on the need, one way to handle this is:

```java
em.refresh(customer);
```

or:

```java
em.clear();
Customer reloaded = em.find(Customer.class, 42L);
```

Note that `clear()` detaches all other managed entities as well and can discard unflushed pending changes; it should not be used as a "safe refresh for all cases" command when important local changes are present.

## 23. Long-Lived Contexts Can Retain Too Many Managed Entities

Because a context retains the identity and state of many loaded objects, a transaction or an `EntityManager` kept open too long can cause:

- Increased memory consumption from the number of managed instances and snapshots.
- Data going unrefreshed for a long time, easily becoming stale.
- Expensive dirty checking or flush operations.
- Difficulty controlling transactions/locking.
- Confusion between managed and detached entities when passed across application layers.

Example of a batch reading many customers:

```java
List<Customer> customers = em.createQuery(
    "SELECT c FROM Customer c",
    Customer.class
).getResultList();
```

If a table has millions of records, you should not load the entire table into one persistence context just to process each record. Design appropriate pagination, batching/streaming, transaction boundaries, and flush/clear points.

A useful rule: **a persistence context should have a lifetime just long enough for a unit of work requiring object graph consistency**, not extended for the entire server lifetime just because an identity map avoids repeated queries.

## 24. Comparing an Entity's Lifecycle Across Operations

The following table summarizes how a Java object and a persistence context interact:

| Operation | Object/Identity in Context | Uniqueness Consequence |
| --- | --- | --- |
| `new Customer(...)` | New/transient, not yet managed | No managed representative yet |
| `em.persist(customer)` | New entity is placed into the appropriate context | Context manages identity once established |
| `em.find(Customer.class, id)` | Returns managed entity if it exists | Same identity in context → same managed instance |
| JPQL returning an entity | Entity is managed in context | Same persistent identity → same managed instance |
| `em.getReference(Customer.class, id)` | Reference/proxy by identity | Does not break the unique managed identity principle |
| `em.detach(customer)` | Object is no longer managed | Another managed instance may exist on next load |
| `em.clear()` | All managed entities become detached | Context's identity map is emptied |
| `em.merge(detached)` | Copies state to a managed instance, returns that instance | Detached object does not automatically become managed |
| `em.refresh(managed)` | Reloads state of the managed entity | Does not create a second managed identity |
| `em.close()` | Ends the lifecycle of an application-managed EntityManager | Instances are no longer managed by the closed context |

The table describes typical JPA scenarios. With extended persistence contexts, cascades, context synchronization, and provider-specific features, exact state transition timing depends on configuration; the managed entity identity principle remains foundational.

## 25. Practical Application Scenario: One Order, Two Paths to Customer

Consider a payment processing service:

```java
Customer customer = em.find(Customer.class, customerId);
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
```

Suppose `order.getCustomer()` points to the same `customerId`:

```java
Customer ownerOfOrder = order.getCustomer();
```

In a persistence context managing both entities, `customer` and `ownerOfOrder` represent **the same persistent Customer identity**.

When the application calls:

```java
customer.rename("Nguyễn An Mới");
```

any code reading the same managed Customer in the context sees that object's state. You do not need to write synchronization logic between two customer copies simply because they were accessed via two different repositories/associations.

### What About Passing the Entity to Another Transaction?

If a DTO or a detached entity is sent to a subsequent transaction for processing, the new persistence context may load a different managed Customer instance. You should not compare `==` between objects from two contexts to decide whether they represent the same DB row.

Across application boundaries or message queues, it is usually better to pass **IDs or DTOs** instead of passing managed entities directly, then load the appropriate entity in the new transaction.

## 26. Common Mistakes

### Mistake 1: "Same ID always means same Java object"

False if the two entities come from different persistence contexts. The single managed instance rule applies only **within the same context**.

### Mistake 2: "Every call to `find()` always executes a SQL statement"

Not necessarily. If the entity is already managed, the context can return the existing instance. The provider may also use a shared cache. Query count must be checked according to configuration and actual SQL.

### Mistake 3: "Without overriding `equals()`, JPA won't know two entities have the same ID"

JPA manages entity identity based on mapping metadata/primary keys, not based on how the application overrides `equals()`.

### Mistake 4: "JPQL results never contain duplicate elements"

A JOIN can produce multiple results for the same root entity. The List may contain repeated references, even though the context still holds one managed instance. Use `DISTINCT`/projections appropriately.

### Mistake 5: "`merge()` turns the passed-in object into a managed one"

For a detached entity, merge **returns a managed instance**, while the passed-in object remains detached. You must use the returned instance when continuing to mutate managed state.

### Mistake 6: "`!em.contains(entity)` means the entity has never been saved"

False. The object may be detached or belong to another context. Distinguish new/detached/managed before choosing `persist` or `merge`.

### Mistake 7: "`clear()` only refreshes data and has no consequences"

`clear()` detaches all managed entities; unflushed changes may not be synchronized. It is not a safe default refresh command.

### Mistake 8: "Identity map prevents lost updates between two requests"

No. Two contexts can update the same row independently. Use transaction isolation, `@Version`, and appropriate locking mechanisms.

### Mistake 9: "Shared cache makes contexts share the same Java object"

No. A shared cache can reuse data/state; each context still manages its own managed entity identity.

### Mistake 10: "Changing a managed entity's primary key is how you change identity"

No. Persistent identity must remain stable once an entity is persistent. If you need a mutable business code, keep it separate from `@Id`.

### Mistake 11: "Re-querying will automatically update data modified outside JPA"

Not guaranteed. An existing managed instance may still hold old state. Bulk SQL/native SQL and updates from other contexts require appropriate refresh/cache invalidation strategies.

### Mistake 12: "Having the same email means having the same entity identity"

Only if email is actually part of the persistent identity mapped as the primary key. If `@Id` is `id`, email is a business key distinct from JPA identity.

## 27. Reasoning Exercises

### Exercise A: Two Lookups of the Same ID

```java
Customer a = em.find(Customer.class, 42L);
Customer b = em.find(Customer.class, 42L);
```

**Question:** Assuming the row exists and both calls use the same context, what does `a == b` mean?

**Answer:** Both variables point to the same managed Customer instance for identity `Customer #42` in the context.

### Exercise B: Two EntityManagers

```java
Customer a = em1.find(Customer.class, 42L);
Customer b = em2.find(Customer.class, 42L);
```

**Question:** Must `a == b` be true?

**Answer:** No. Each context can have its own managed instance despite sharing the same persistent identity.

### Exercise C: Clear Then Find Again

```java
Customer a = em.find(Customer.class, 42L);
em.clear();
Customer b = em.find(Customer.class, 42L);
```

**Question:** Why is `a == b` not guaranteed?

**Answer:** `clear()` detaches `a`. The context may create a new managed representative `b` for the same identity.

### Exercise D: Merging Detached

```java
Customer detached = ...;
Customer managed = em.merge(detached);
```

**Question:** Which object should you continue modifying so that changes are dirty-checked in the context?

**Answer:** Modify `managed`, the instance returned by `merge`. `detached` does not automatically become managed.

### Exercise E: JOIN Produces Multiple Rows

A Customer has 5 Orders. A JPQL JOIN query returns Customer per Order.

**Question:** If the result list has 5 elements for that Customer, are there 5 managed Customer instances?

**Answer:** No. The list may contain repeated references to the same managed entity instance. Separate managed object uniqueness from deduplication in query results.

### Exercise F: Bulk SQL

`em` has loaded `Customer #42`, then a bulk query updates the name directly in the DB.

**Question:** Why is the next `em.find(Customer.class, 42L)` not guaranteed to return the new name?

**Answer:** The persistence context already has the managed Customer instance; a bulk update does not automatically update that instance's state. You need refresh/clear or appropriate context boundary design.

### Exercise G: Newly Generated ID After Persist

A new `Customer` has `id == null` before persist, then the DB generates the ID. A `HashSet` uses `hashCode()` derived from the ID and stores the entity before persist.

**Question:** What is the risk?

**Answer:** The hash code changes when the ID appears, causing lookups/contains/removals in the Set to fail. You need a stable equality/hashCode strategy for the entity lifecycle.

### Exercise H: Concurrent Updates Across Multiple Transactions

Two persistence contexts both load `Customer #42` at version 5, then change the name differently.

**Question:** Does the identity map automatically prevent overwriting each other's updates?

**Answer:** No. You need concurrency control such as `@Version` and transaction policies. One context does not directly know about the managed instances of another context.

## 28. Thinking Process When Analyzing Identity in JPA

When encountering two Java variables that seem to represent the same entity, ask:

1. **Are these two entities of the same mapped type?** `Customer #42` is not `Order #42`.
2. **What is the corresponding primary key?** Single `@Id` or composite `@EmbeddedId`/`@IdClass`?
3. **Are the two objects in the same persistence context?** This is the most important condition for a unique managed instance.
4. **Are they managed, new, or detached?** Was `detach()`, `clear()`, `close()`, or a context end executed?
5. **Was `merge()` involved?** If so, are you using the passed-in object or the managed result?
6. **Is the result a JOIN list or a single object instance?** The number of elements in a list does not equal the number of distinct managed entities.
7. **Is a proxy/`getReference()` involved?** Avoid assumptions about runtime class or loading timing.
8. **Was there a bulk update/direct SQL or cache?** An entity can be the same instance yet hold stale state.
9. **Is another transaction concurrently modifying the same row?** An identity map does not replace locking.
10. **Could `equals()/hashCode()` be misleading?** Separate Java equality from JPA identity.
11. **Is the context living too long?** Consider stale data, memory, and transaction boundaries.
12. **Are entities being passed across APIs/messages or layers?** Consider passing IDs/DTOs and reloading in the appropriate context.

Answering this sequence of questions helps pinpoint whether an issue belongs to identity, entity lifecycle, querying, transactions, or caching without fixing the wrong layer.

## Conclusion

In JPA, **one persistent entity identity corresponds to a single managed entity instance within the same persistence context**. This rule is commonly understood via the *identity map* or *first-level cache*: when the same entity is retrieved via `find()`, JPQL, or an association, the provider does not maintain two different managed objects for the same identity within one context.

The scope of this guarantee must be understood accurately. Two `EntityManager`s with different contexts can create two Java objects for the same DB row. After `detach()` or `clear()`, the old object is no longer managed; `merge()` returns a managed representative rather than automatically turning the detached argument into a managed object. Identity uniqueness also does not guarantee that query results have no duplicate elements, does not mean data is always fresh, and does not by itself prevent conflicts across transactions.

When working with entities, distinguish **Java references, database identity, class equality, and persistence context scope**. The core question to always keep in mind is: **"Are these two operations referring to the same entity identity within the same active managing context?"**. From there, you can predict the behavior of `find`, `persist`, `merge`, dirty checking, and state changes much more accurately.
