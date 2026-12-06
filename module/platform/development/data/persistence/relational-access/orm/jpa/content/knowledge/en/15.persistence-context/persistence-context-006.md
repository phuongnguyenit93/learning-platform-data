# Checking Managed Entities with `EntityManager.contains()`

## 1. Why Must You Know Whether an Entity Is Managed?

In Jakarta Persistence (JPA), a Java object can represent a database row yet **not necessarily be tracked by JPA**. For example, a `Customer` just created with `new`, a `Customer` loaded via `EntityManager.find()`, and a `Customer` kept from a previous request can all hold the same business attributes, yet their ability to synchronize changes differs.

The method **`EntityManager.contains(Object entity)`** answers a specific question:

> **Is this entity instance currently in the managed state within the current persistence context?**

It does not answer "does this row exist in the database?", "has this entity been committed yet?", or "does this object have the same ID as another managed entity?".

Simple example:

```java
Customer customer = new Customer("An Nguyen");

System.out.println(em.contains(customer)); // false: new object.

em.persist(customer);

System.out.println(em.contains(customer)); // true: currently managed.
```

Both calls are executed against **the same open `EntityManager em`**, within an appropriate transaction. The difference lies in `persist()` transitioning the entity into the managed state. There is no need to assume the transaction has committed or that a SQL `INSERT` has been sent before `contains()` returns `true`.

This lesson focuses on scenarios using `contains()` to accurately identify **the managed status of an instance**, especially after `persist`, `find`, `merge`, `detach`, `clear`, and `remove`, while clearly distinguishing Java state from actual database data.

## 2. What Is a Persistence Context?

### 2.1. JPA's Management Space

A **persistence context** is the set of entity instances currently managed by JPA along with the state metadata needed to detect changes, synchronize data, and maintain identity within a given scope.

`EntityManager` provides operations for working with the persistence context:

```text
                   EntityManager em
                          |
                          v
                 Persistence Context
            +-----------------------------+
            |  Customer#10 -> instance A  |
            |  Customer#20 -> instance B  |
            |  Order#101   -> instance C  |
            |                             |
            |  snapshot / dirty checking  |
            +-----------------------------+
                          |
                flush / transaction
                          v
                     Database
```

When loading an entity:

```java
Customer first = em.find(Customer.class, 10L);
Customer second = em.find(Customer.class, 10L);
```

Within the same persistence context, JPA maintains one managed instance per persistent identity; therefore, two lookups of the same entity normally return **the exact same Java reference**:

```java
System.out.println(first == second);  // true, if found.
System.out.println(em.contains(first)); // true.
```

To understand `contains()`, distinguish:

- **Persistent identity:** entity type and primary key used to identify a record within the persistence unit's scope.
- **Java object identity:** `a == b` checks whether two variables point to the same object.
- **Managed state:** whether the instance is currently managed by the current persistence context.
- **Database existence:** whether the row exists in the database, considering transactions and data visibility.

`contains()` checks only the third element: **the managed state of the passed-in instance**.

### 2.2. EntityManager and Context Scope

Two different `EntityManager`s typically have **separate persistence contexts**. The same database row can be represented by different instances in each context:

```java
Customer inEm1 = em1.find(Customer.class, 10L);
Customer inEm2 = em2.find(Customer.class, 10L);

System.out.println(em1.contains(inEm1)); // true.
System.out.println(em2.contains(inEm2)); // true.

System.out.println(em1.contains(inEm2)); // false.
System.out.println(em2.contains(inEm1)); // false.
```

The example assumes `em1` and `em2` are two open application-managed `EntityManager`s that do not share a persistence context. Having the same ID value does not automatically transfer an instance to another context.

**Rule:** an entity is not "application-wide managed"; it is managed **by a specific persistence context**.

### 2.3. Basic Lifecycle

```text
              new Customer(...)
                     |
                     v
                   NEW
              contains = false
                     |
                 em.persist
                     |
                     v
                  MANAGED <------- em.find / em.getReference
              contains = true
                   /     \
                  /       \ em.remove
 em.detach / em.clear       v
     / em.close           REMOVED
           |           contains = false
           v
        DETACHED
    contains = false
           |
    em.merge(detached)
           |
           +------> MANAGED COPY / INSTANCE
                    contains = true
                  (original object remains detached)
```

The diagram focuses on states used with `contains`. Remember that `remove`/`merge` also have specific rules depending on entity state, cascades, transactions, and data errors.

## 3. Calling `EntityManager.contains()`

### 3.1. API Signature

Standard JPA method:

```java
boolean contains(Object entity);
```

Example:

```java
boolean managed = entityManager.contains(customer);
```

Results:

- **`true`**: the entity instance is currently managed in the current persistence context.
- **`false`**: the entity instance is not in the managed state in this context; it may be new, detached, removed, or managed by another context.
- **`IllegalArgumentException`**: the argument is not a valid entity for the API, for example an ordinary `Object` not mapped as an entity.

Must be called on an active `EntityManager`. If the `EntityManager` is closed, operations on it may throw `IllegalStateException`; do not call `contains()` on a closed manager to ask about prior state.

### 3.2. Example Distinguishing Entities from Ordinary Objects

```java
Customer customer = new Customer("Mai");

boolean managed = em.contains(customer); // false because not yet persisted.

Object arbitrary = new Object();

// Not a check returning "false for any arbitrary object":
// em.contains(arbitrary);  // May throw IllegalArgumentException.
```

`contains()` **is not a general-purpose Java method** for checking whether an object is in a collection. It requires an object participating in the JPA entity model.

If the application receives a value that may be `null` or a DTO, validate/type-check before calling. Do not rely on `contains()` to detect whether an object "has an `@Entity` annotation".

### 3.3. `contains()` Does Not Execute an Existence Query

For example:

```java
Customer customer = new Customer("New customer");

boolean exists = em.contains(customer); // false.
```

`false` here **does not prove the database lacks a customer with the same email**. Likewise, for a managed entity, `true` does not confirm the current transaction has committed, or that the row still exists if another transaction just deleted it.

Checking managed state can typically be performed by the provider using persistence context metadata **without a database SELECT**. It differs from queries like `find`, `exists`, or `SELECT COUNT`. However, those queries are also subject to transaction isolation and caching; enforcing business invariants still requires proper constraints and transactions.

## 4. Creating a New Entity: `new` and `persist`

### 4.1. Before `persist`

Sample Java entity:

```java
package com.example.shop.domain;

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

    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    protected Customer() {
    }

    public Customer(String fullName) {
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.fullName = fullName;
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.fullName = newName;
    }
}
```

Creating a new instance:

```java
Customer customer = new Customer("Mai Nguyen");

System.out.println(customer.getId()); // null with Long generated ID.
System.out.println(em.contains(customer)); // false.
```

Because `customer` has not yet been placed into the persistence context, it is in the **new/transient** state. This does not depend on whether the same name exists in the database.

### 4.2. After `persist`

```java
em.getTransaction().begin();

Customer customer = new Customer("Mai Nguyen");

System.out.println(em.contains(customer)); // false.

em.persist(customer);

System.out.println(em.contains(customer)); // true.

em.getTransaction().commit();
```

`persist` asks JPA to manage the new instance, so `contains(customer)` returns `true` after a valid operation. With `GenerationType.IDENTITY`, the provider often must coordinate an INSERT with the database to obtain the ID; when SQL executes can differ by provider and transaction conditions.

**Do not equate `contains=true` with "INSERT succeeded and committed".** `persist` can establish managed state before the database receives data, and the transaction can still roll back due to constraint errors or other rules.

### 4.3. After `flush`

```java
em.persist(customer);
em.flush();

System.out.println(em.contains(customer)); // true.
```

`flush` requests synchronizing pending changes with the database within the transaction; it **does not move the entity to detached**. Managed state continues in the persistence context.

`flush` is also **not commit**. If the transaction rolls back, uncommitted SQL effects are undone, while values inside Java objects do not necessarily revert to their pre-operation values.

## 5. Loading Entities: `find`, JPQL, and `getReference`

### 5.1. `EntityManager.find()`

```java
Customer customer = em.find(Customer.class, 10L);

if (customer != null) {
    System.out.println(em.contains(customer)); // true.
}
```

`find` returns an entity managed in the current persistence context, barring error cases or special environment conditions. If the ID is not found, the method can return `null`; check before accessing the entity.

Two `find` calls with the same ID in one context:

```java
Customer one = em.find(Customer.class, 10L);
Customer two = em.find(Customer.class, 10L);

if (one != null) {
    System.out.println(one == two);     // true.
    System.out.println(em.contains(one)); // true.
}
```

JPA keeps identity consistent within the persistence context, so it does not create two distinct managed instances representing the same persistent identity in the same context.

### 5.2. JPQL Query Results Returning Entities

```java
List<Customer> customers = em.createQuery(
        "select c from Customer c where c.fullName like :prefix",
        Customer.class
    )
    .setParameter("prefix", "Mai%")
    .getResultList();

for (Customer customer : customers) {
    System.out.println(em.contains(customer)); // true in context.
}
```

**Entity** results loaded by JPA in the normal manner are managed by the current context. However, **DTO projections** differ from entities:

```java
List<String> names = em.createQuery(
        "select c.fullName from Customer c",
        String.class
    )
    .getResultList();
```

`names` contains `String`s; do not call `em.contains(name)`. These are not JPA-managed entities, even though the string values were queried from an entity table.

Similarly, results of `new CustomerDto(...)` in a JPQL constructor expression are just DTOs, not automatically managed entities. Checking `contains` on a DTO answers nothing useful about the persistence context.

### 5.3. `getReference` and Lazy Proxies

```java
Customer reference = em.getReference(Customer.class, 10L);

System.out.println(em.contains(reference)); // managed reference.
```

`getReference` may return a proxy/lazy reference that has not yet loaded full data from the database. It is still a managed reference under the JPA model. Calling `contains` **is not a way to verify that row ID 10 definitely exists**.

If the row does not exist, the provider may throw `EntityNotFoundException` when an attribute of the reference is accessed; some providers may detect the issue earlier. Therefore:

- **`contains(reference) == true`**: the reference is in the context.
- **Do not infer**: the database has the row, all fields have been loaded, or the proxy is initialized.
- If the use case requires confirming existence immediately, use an appropriate query and error handling.

Do not call `getReference` merely to create an object with `contains=true` and treat that as input data validation.

## 6. `detach`: Still an Entity, No Longer Managed

### 6.1. Detaching One Entity

```java
Customer customer = em.find(Customer.class, 10L);

if (customer == null) {
    throw new IllegalArgumentException("Customer not found");
}

System.out.println(em.contains(customer)); // true.

em.detach(customer);

System.out.println(em.contains(customer)); // false.
```

After `detach`, `customer` remains a Java object holding its ID and loaded values, yet JPA **no longer tracks changes to that instance** in the current context.

```java
customer.rename("New name after detach");

// Do not expect changes on a detached object to be flushed by default.
```

If updating is desired, use an explicit approach to bring the changed state into a managed instance, such as `merge` or loading the existing entity and updating valid fields.

### 6.2. `detach` Does Not Delete the Record

`em.detach(customer)` does not mean "delete Customer". If the entity still exists in the database, another `find` can reload it.

```java
em.detach(customer);
System.out.println(em.contains(customer)); // false.

Customer managedAgain = em.find(
    Customer.class,
    customer.getId()
);

System.out.println(em.contains(managedAgain)); // true.
System.out.println(em.contains(customer));     // false.
```

`managedAgain` is the instance managed by the context; the old `customer` remains detached. They can share the same ID yet are not automatically the same Java object.

### 6.3. DETACH Cascade

An association can declare `cascade = CascadeType.DETACH` or `ALL`. When detaching the source entity, JPA can propagate detachment to related entities per cascade. Yet you should not assume **every entity related via a foreign key** is also detached.

Similarly, detaching one entity does not necessarily detach the entire persistence context; other entities can remain managed. To detach everything, use `clear` while mindful of its impact on unflushed changes.

## 7. `clear()`: Every Entity in the Context Is Detached

### 7.1. Difference Between `detach` and `clear`

- `em.detach(customer)`: detaches only a specified entity, with DETACH cascade if configured.
- `em.clear()`: removes all managed entities from the current persistence context per API semantics.

For example:

```java
Customer first = em.find(Customer.class, 10L);
Customer second = em.find(Customer.class, 20L);

System.out.println(em.contains(first));  // true.
System.out.println(em.contains(second)); // true.

em.clear();

System.out.println(em.contains(first));  // false.
System.out.println(em.contains(second)); // false.
```

After `clear`, both Java objects still exist in memory, yet are no longer automatically tracked by JPA.

### 7.2. `clear` Can Discard Unflushed Changes

```java
Customer customer = em.find(Customer.class, 10L);
customer.rename("Just edited name");

em.clear(); // Detaches customer and discards unsynchronized changes.
```

If the rename operation has not been flushed, `clear` leaves JPA without the snapshot needed to write that change. Do not use `clear` as a harmless "refresh".

In a batch workflow processing thousands of entities, you can use:

```java
for (int i = 0; i < items.size(); i++) {
    Customer customer = items.get(i);

    // Process customer in the current context/transaction.

    if ((i + 1) % 100 == 0) {
        em.flush();
        em.clear();
    }
}
```

This merely illustrates memory management: incoming `items` must be handled according to appropriate state, and after each `clear` the old references are no longer managed. Do not continue mutating detached objects expecting JPA to save them. `flush` before `clear` synchronizes pending changes, while commit/rollback is still decided by the transaction.

## 8. `merge`: Checking the Returned Instance Correctly

### 8.1. `merge` Does Not Make the Argument Managed

A very common situation is receiving a detached entity from a previous request or another `EntityManager`:

```java
Customer detached = ...; // Has ID, no longer managed by current context.

System.out.println(em.contains(detached)); // false.

Customer managed = em.merge(detached);

System.out.println(em.contains(detached)); // false.
System.out.println(em.contains(managed));  // true.
```

Key takeaway: **`merge()` returns the managed instance**. The `detached` argument **does not automatically become managed**.

When `merge` is called with an already managed entity, the provider may return that same instance; when the argument is detached, JPA finds/creates a corresponding managed instance and copies state. Therefore, in detached flows, **use the return value**.

### 8.2. Data Flow During Merge

```text
Old context:
  Customer#10 ── managed
         |
      em.close()
         |
         v
     detachedCustomer  (instance A)
         |
         | em2.merge(detachedCustomer)
         v
New context:
     managedCustomer   (instance B)
     same persistent ID but is a managed copy
     
em2.contains(instance A) = false
em2.contains(instance B) = true
```

Do not confuse `equals` by ID with the result of `contains`. Even if the entity overrides `equals` making the two objects equal in Java, `contains` evaluates **the membership of that specific instance** in the persistence context.

### 8.3. Complete Example with Two EntityManagers

```java
EntityManager em1 = emf.createEntityManager();
Customer detached;

try {
    detached = em1.find(Customer.class, 10L);
    if (detached == null) {
        throw new IllegalArgumentException("Customer does not exist");
    }
} finally {
    em1.close(); // Loaded entity no longer belongs to em1's context.
}

detached.rename("Name edited outside context");

EntityManager em2 = emf.createEntityManager();
try {
    em2.getTransaction().begin();

    System.out.println(em2.contains(detached)); // false.

    Customer managedCopy = em2.merge(detached);

    System.out.println(em2.contains(detached));    // false.
    System.out.println(em2.contains(managedCopy)); // true.

    em2.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em2.getTransaction().isActive()) {
        em2.getTransaction().rollback();
    }
    throw ex;
} finally {
    em2.close();
}
```

The example assumes `emf` is an initialized `EntityManagerFactory` and the application uses `RESOURCE_LOCAL`. In systems using container-managed transactions, obtaining `EntityManager` and managing transactions differ.

**Practical note:** `merge` can copy many fields and associations of a detached graph per mapping, not just a single modified attribute. With data from an API, it is usually safer and clearer to load the managed entity and apply targeted changes, avoiding unintentional field overwrites.

### 8.4. `merge` with a New Object

`merge` can also accept a new/transient entity and create a corresponding managed instance under merge semantics. However:

```java
Customer original = new Customer("A new customer");

Customer result = em.merge(original);

System.out.println(em.contains(original)); // false.
System.out.println(em.contains(result));   // true.
```

Do not use `merge` as an arbitrary substitute for `persist` in every use case. `persist` clearly expresses the intent to create a new entity, whereas `merge` carries state-copying semantics and new/detached detection rules per JPA/provider.

## 9. `remove`: An Entity in the Removed State Is No Longer Managed in the `contains` Sense

### 9.1. Removing a Managed Entity

```java
Customer customer = em.find(Customer.class, 10L);

if (customer != null) {
    System.out.println(em.contains(customer)); // true.

    em.remove(customer);

    System.out.println(em.contains(customer)); // false: removed state.
}
```

After `remove`, the object does not disappear from Java memory; it carries the removed state in the persistence lifecycle. SQL `DELETE` is typically executed at flush, and deletion is confirmed when the transaction commits successfully.

**Do not infer that `contains=false` means "the entity has already been deleted from the database".** In the removed case, deletion may be awaiting flush or the transaction can still roll back.

### 9.2. Do Not Call `remove` on a Detached Object as If Managed

```java
Customer detached = ...;

// Wrong when detached has not been brought into the current context:
// em.remove(detached);
```

`remove` requires the proper entity state per JPA. With a detached entity, the provider can throw `IllegalArgumentException`. A clear approach is finding the managed instance by ID:

```java
Customer managed = em.find(Customer.class, detached.getId());

if (managed != null) {
    em.remove(managed);
}
```

Choosing to delete by ID must include authorization checks, business constraints, versioning, and transaction context. Do not use a detached argument from a client as the sole basis for deletion authorization.

### 9.3. `contains` and `remove` Serve Two Different Purposes

`contains(entity)` is a **managed-state query**. `remove(entity)` is a **lifecycle-transition command**. Do not write logic like "if `contains=false`, `remove` won't delete properly so do something else"—because false can mean transient, detached, or removed.

For example:

```java
if (!em.contains(customer)) {
    // Cannot yet conclude whether to persist, merge, or find to remove.
    // Must know the use case's intent and the origin of customer.
}
```

## 10. State Table for Interpreting Results

Assume `em` is an open `EntityManager` and all operations are valid within the same persistence context.

| Event | State of Inspected Instance | `em.contains(instance)` | What Must Not Be Inferred |
|---|---|---|---|
| `new Customer(...)` | New/transient | `false` | Does not tell if a row with the same business data already exists |
| `em.persist(newCustomer)` | Managed | `true` | Does not ensure SQL INSERT has committed |
| `em.find(Customer.class, id)` finds row | Managed | `true` | Does not guarantee data was not modified by another transaction |
| JPQL returns `Customer` entity | Managed | `true` | Does not mean DTOs/scalars are also entities |
| Valid `em.getReference(...)` | Managed reference/proxy | `true` | Does not guarantee fields are loaded or row exists |
| `em.flush()` on managed entity | Still managed | `true` | Flush is not commit |
| `em.refresh(managed)` | Still managed | `true` | Not an operation to attach a detached object |
| `em.detach(managed)` | Detached | `false` | DB record may still exist |
| `em.clear()` | All previous instances detached | `false` | Does not automatically delete DB data |
| `em.merge(detached)` — checking argument | Still detached | `false` | Argument does not become managed |
| `em.merge(detached)` — checking return value | Managed | `true` | Does not guarantee transaction committed |
| `em.remove(managed)` | Removed | `false` | DELETE may not have flushed/committed yet |
| Instance managed by another `EntityManager` | Not managed in this `em` | `false` | Both instances may point to the same DB row |
| `em.close()` | Context closed | Should not call `contains` anymore | Old objects are no longer managed by this manager |

This table is about **instances and contexts**, not a database existence check result table.

## 11. `contains` Is Not `equals`, `==`, or a Primary Key Check

### 11.1. Same ID, Different Java Instance

```java
Customer managed = em.find(Customer.class, 10L);
Customer another = new Customer("Constructed from request");

// Suppose ID 10 is populated into another via mapping or
// a detached object was loaded from a different context.
```

In practice, if `another` also has ID 10 yet is not managed by `em` itself, `em.contains(another)` is still `false`. This does not depend on whether the two objects share the same key.

An example without manually assigning an ID:

```java
Customer managed = em.find(Customer.class, 10L);

EntityManager otherEm = emf.createEntityManager();
try {
    Customer fromOtherContext =
        otherEm.find(Customer.class, 10L);

    System.out.println(managed == fromOtherContext); // false.
    System.out.println(em.contains(managed));        // true.
    System.out.println(em.contains(fromOtherContext)); // false.
} finally {
    otherEm.close();
}
```

### 11.2. Overriding `equals/hashCode` Does Not Determine Managed State

An entity may override `equals` by non-null ID. Even if `managed.equals(detached)` evaluates to true per Java policy, only the instance belonging to the persistence context yields `contains=true`.

Conversely, an entity using default reference equality can still be managed normally. `EntityManager.contains()` does not require entities to override `equals`/`hashCode` to work.

**Do not use `contains` as a duplicate-ID check in collections or an entity value-equality check.** It is designed for a narrower question.

### 11.3. Do Not Check `contains` Using a Raw ID

```java
Long customerId = 10L;

// Wrong: Long is not a managed entity.
// em.contains(customerId);
```

To look up an entity, use `find(Customer.class, customerId)`. To check database existence per business requirements, use appropriate queries/constraints/transactions. `contains` accepts only **an entity instance**.

## 12. In Spring and Container-Managed Environments: Watch Transaction Boundaries

### 12.1. `@PersistenceContext` Does Not Mean the Context Lives Forever

Spring or Jakarta EE applications often use injection:

```java
@PersistenceContext
private EntityManager entityManager;
```

The injected object can be a proxy or facade of a transaction-managed context. When a service processes a transaction, entities loaded or persisted within that scope will be in the managed state.

Spring example:

```java
@Service
public class CustomerService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void renameCustomer(Long id, String newName) {
        Customer customer = em.find(Customer.class, id);

        if (customer == null) {
            throw new IllegalArgumentException("Customer not found");
        }

        if (!em.contains(customer)) {
            throw new IllegalStateException("Customer is not managed");
        }

        customer.rename(newName);
        // Dirty checking can update when the transaction flushes.
    }
}
```

This illustrates using Spring `@Service` and `@Transactional` with proper JPA configuration. Checking `contains` in this flow is usually **functionally unnecessary**: `find` already provides a managed entity. It is useful for learning or diagnosing when code deals with objects from multiple origins.

### 12.2. Outside the Transaction, Results Can Differ

With a container-managed **transaction-scoped persistence context**, entities loaded inside a transaction can become detached when the context ends. A method in the next request may use a different context; do not assume objects kept in variables or application caches remain managed.

However, you must also not assert **"commit always makes entities detached"**. For instance, an application-managed `EntityManager` using `RESOURCE_LOCAL` can continue keeping a persistence context across multiple transactions as long as the `EntityManager` stays open. An `EXTENDED` persistence context also has a longer lifetime than a single normal transaction.

**Managed state depends on the context being checked, not solely on commit timing.**

### 12.3. Do Not Share an EntityManager Arbitrarily Across Threads

`EntityManager` and persistence contexts hold tracking state and are not designed for applications to share one application-managed instance across multiple threads concurrently. An entity managed in request A's transaction is not automatically managed in request B.

Passing entities through queues, caches, HTTP sessions, or serialization typically gives the object the role of **detached data** on the receiving side. Using DTOs across request/service boundaries is a much easier model to control when full managed-entity semantics are unnecessary.

## 13. What `contains` Does **Not** Confirm

### 13.1. Does Not Prove the Row Still Exists in the Database

Suppose an entity was loaded and another transaction deletes the corresponding row. Before the current context refreshes/flushes or a query detects the conflict, `em.contains(entity)` can still return true because the instance is still managed within its context.

If business rules must confirm the row exists and has not been concurrently modified, rely on transaction isolation, versioning/optimistic locking, queries, or constraints—not solely `contains`.

### 13.2. Does Not Prove SQL Has Been Sent

```java
em.persist(customer);
boolean tracked = em.contains(customer); // true.
```

`tracked` does not say how many SQL `INSERT` statements have run. With `IDENTITY`, the provider may need an early INSERT to obtain the key; with `SEQUENCE`, the ID can be allocated before INSERT. Only observing actual SQL and transaction boundaries tells you that.

### 13.3. Does Not Prove the Transaction Will Succeed

`em.contains(customer) == true` before commit does not guarantee commit will succeed. A `UNIQUE` constraint, `FOREIGN KEY`, connection error, or optimistic lock conflict can cause the transaction to roll back.

### 13.4. Does Not Tell Whether the Entity Is Dirty

```java
Customer customer = em.find(Customer.class, 10L);
customer.rename("Another name");

System.out.println(em.contains(customer)); // true.
```

A true result does not reveal whether the provider has marked it dirty or whether a SQL UPDATE is needed. A managed entity may be unchanged, changed, or have dirty state handled according to provider/type mapping.

If inspecting dirty state at the Hibernate level is needed, provider-specific APIs exist; do not mistake `EntityManager.contains` for a standard dirty-flag API.

### 13.5. Does Not Confirm Lazy Associations Are Initialized

A proxy/collection can remain unloaded while the owning entity is managed. `contains` is not a check for lazy proxy initialization status.

In Jakarta Persistence, `PersistenceUnitUtil.isLoaded(...)` can help check load status. Providers like Hibernate also offer proprietary utilities. Even so, checking lazy loading and checking managed state are two different questions.

### 13.6. Does Not Mean the Entity May Be Modified Arbitrarily

A managed entity may sit inside a read-only transaction, be restricted by business rules, or modifying an association might violate constraints. `contains=true` only states that the context tracks the instance; it does not grant permission to modify data.

Access control and update policies must be checked separately per user, tenant, transaction, and domain rules.

### 13.7. Does Not Protect Concurrency

Two contexts simultaneously managing two different instances of the same row can both return `true` when checked against their respective contexts. That does not prevent two transactions from overwriting each other.

Use `@Version`, locking, constraints, or appropriate concurrency rules when business logic needs conflict detection.

## 14. When Should `contains` Be Called?

`contains` is useful when **the origin of an object is uncertain**, or when debugging state management:

| Situation | Is `contains` Useful? | Explanation |
|---|---|---|
| Right after `find` in the same method | Usually unnecessary | `find` already returns a managed entity if found |
| Before updating an instance from an old cache/request | Possibly useful | Tells whether that instance belongs to the current context |
| After `merge`, comparing input and return value | Very useful when learning/debugging | Shows managed copy differs from detached input |
| After `detach`/`clear` | Useful for diagnostics | Confirms old references left the context |
| Checking whether `getReference` loaded data | Wrong purpose | Need a lazy-initialization inspection API |
| Checking whether an ID exists in the database | Wrong purpose | Need `find`/query or constraints |
| Checking whether an entity has committed | Wrong purpose | Depends on transaction/flush/commit |
| Deciding whether a user has permission to edit a record | Wrong purpose | Need authorization |
| Investigating a "setter called yet DB unchanged" bug | Useful in diagnostics | Object may be detached or in a different context |
| Checking whether an entity belongs to another request/session | Useful if checking the right context | Must not be called on a closed manager |

**Do not add `em.contains(...)` to every CRUD method.** Often code flow already establishes the entity is managed because it was just loaded via `find` in the transaction, so checking only adds noise. The greatest value of `contains` is helping **explain and diagnose** when entity state becomes hard to follow.

## 15. Debugging Scenarios: Object Modified Yet Database Unchanged

### 15.1. Common Mistake: Mutating a Detached Instance

```java
Customer detached = loadCustomerInPreviousRequest();

// Current request:
detached.rename("New Name");

// No managed entity is updated in the current context.
```

A setter by itself only mutates Java memory. If `detached` is not managed, the current context's dirty checking does not track it.

You can verify:

```java
System.out.println(em.contains(detached)); // false.
```

ID-focused solution:

```java
@Transactional
public void changeName(Long customerId, String newName) {
    Customer managed = em.find(Customer.class, customerId);
    if (managed == null) {
        throw new IllegalArgumentException("Customer not found");
    }
    managed.rename(newName);
}
```

This avoids broadly merging fields of a detached object that may no longer reflect the latest data.

### 15.2. Common Mistake: Ignoring the Return Value of `merge`

```java
Customer detached = ...;

em.merge(detached);

detached.rename("Name edited after merge");
// Argument remains detached; further changes on it are not auto-tracked.
```

Correct approach when there is a reason to use merge:

```java
Customer managed = em.merge(detached);

managed.rename("Name edited after merge");
System.out.println(em.contains(managed));  // true.
System.out.println(em.contains(detached)); // false.
```

An appropriate transaction is still needed for data to synchronize and commit.

### 15.3. Common Mistake: Calling `clear` Too Early

```java
Customer managed = em.find(Customer.class, 10L);
managed.rename("Name A");
em.clear(); // Discards unflushed change.

managed.rename("Name B");
// At this point the object is detached.
```

`em.contains(managed)` after `clear` is false. If clearing is intentional to bound memory in a batch, flush before clearing when changes must be kept, and after clearing reload entities or handle remaining work in the fresh context.

### 15.4. Common Mistake: Checking on the Wrong EntityManager

```java
Customer fromEm1 = em1.find(Customer.class, 10L);

System.out.println(em1.contains(fromEm1)); // true.
System.out.println(em2.contains(fromEm1)); // false.
```

Do not interpret `em2`'s false result as "the entity was deleted". It is simply not managed by `em2`.

### 15.5. Common Mistake: Seeing True Yet Write Still Fails

```java
Customer managed = em.find(Customer.class, 10L);
System.out.println(em.contains(managed)); // true.

managed.rename("Name disallowed by some rule");
```

If the transaction rolls back due to constraints, concurrency errors, or business validation, the database does not receive the final change. `contains=true` does not guarantee commit.

Debugging workflows should separate **managed state**, **transactions**, **SQL/flush**, **constraints**, and **data re-read after commit** instead of blaming everything on `contains`.

## 16. Entity Graphs and Cascades

### 16.1. `cascade=PERSIST` Creates Managed Children

Example of an order with multiple lines:

```java
@Entity
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();

    public void addLine(OrderLine line) {
        lines.add(line);
        line.setOrder(this);
    }
}
```

```java
@Entity
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    private PurchaseOrder order;

    public void setOrder(PurchaseOrder order) {
        this.order = order;
    }
}
```

In this lifecycle-focused example, entity classes still need no-arg constructors and appropriate imports. Before saving:

```java
PurchaseOrder order = new PurchaseOrder();
OrderLine line = new OrderLine();
order.addLine(line);

System.out.println(em.contains(order)); // false.
System.out.println(em.contains(line));  // false.
```

After:

```java
em.persist(order);

System.out.println(em.contains(order)); // true.
System.out.println(em.contains(line));  // true when PERSIST cascade applies.
```

This is a case of **lifecycle operation cascading**: persisting the parent causes the child to become managed. Yet saving the `order_id` foreign key still depends on the owning side `OrderLine.order`; merely adding the line to the inverse collection without calling `line.setOrder(order)` can leave the FK unset.

### 16.2. Without Cascade, the Result Differs

If `cascade=PERSIST` is omitted, adding a `new OrderLine` to the collection does not make the line managed automatically. With a required FK relationship, JPA may report an error on flush due to an unsaved transient reference.

Then you can explicitly do:

```java
em.persist(order);
em.persist(line);
```

along with setting the relationship on the owning side, or choose a cascade matching domain ownership rules.

### 16.3. `contains` Does Not Indicate the Relationship Was Written Correctly

Both `em.contains(order) == true` and `em.contains(line) == true` do not prove `line.order_id` was written properly or that the bidirectional association is in sync. Managed state is information about **instances**, whereas relationships are written according to the owning side, flush, and schema.

## 17. Batch Update/Delete and Stale State

### 17.1. JPQL Bulk UPDATE Does Not Auto-Sync Managed Entities

Suppose already loaded:

```java
Customer customer = em.find(Customer.class, 10L);
System.out.println(em.contains(customer)); // true.
```

Then bulk JPQL runs:

```java
em.createQuery(
        "update Customer c set c.fullName = :name where c.id = :id"
    )
    .setParameter("name", "Directly updated name")
    .setParameter("id", 10L)
    .executeUpdate();
```

Bulk updates operate directly via query and **do not automatically update the state of all managed instances** in the persistence context. Hence `em.contains(customer)` can remain true while `customer.getFullName()` keeps the old value.

This is a key example showing that **managed does not mean always up-to-date with the database**.

When mixing bulk updates/deletes with managed entities, have a policy to `flush` before running bulk operations if related pending changes exist, and `clear`/`refresh`/separate transactions afterward as appropriate. `clear` detaches old references; `refresh` requires a managed entity and can error if the row was deleted.

### 17.2. JPQL Bulk DELETE and `contains`

After bulk delete:

```java
em.createQuery(
        "delete from Customer c where c.id = :id"
    )
    .setParameter("id", 10L)
    .executeUpdate();
```

a managed `Customer#10` in the context may **still be managed by the context** (contains true) even though the database row was deleted by the bulk query. Because bulk operations bypass per-instance `remove` lifecycle handling, context state must be handled explicitly.

Do not use `contains=false/true` to decide whether a bulk DELETE succeeded. The `executeUpdate()` return value gives the affected row count per query semantics; database constraints and transactions must still be handled.

## 18. Verifying with a Runnable Example Using `RESOURCE_LOCAL`

To observe states along a clear flow, you can write code in a Java SE application configured with a persistence unit `demoPU`, a JDBC datasource, and the `Customer` entity.

### 18.1. Sample Entity

The `Customer` entity in Section 4 uses:

- `@Entity`, `@Table(name = "customers")`.
- `@Id` + `@GeneratedValue(strategy = IDENTITY)`.
- `Long id` and `String fullName`.
- No-arg JPA constructor and `rename` method.

Equivalent PostgreSQL schema:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);
```

For H2 or another RDBMS, use the corresponding identity syntax and driver.

### 18.2. Illustrative Sequence of Operations

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

public class ContainsWalkthrough {

    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("demoPU");

        EntityManager em = emf.createEntityManager();

        try {
            em.getTransaction().begin();

            Customer original = new Customer("Mai Nguyen");

            System.out.println(em.contains(original)); // 1. false

            em.persist(original);
            System.out.println(em.contains(original)); // 2. true

            em.flush();
            Long id = original.getId();
            System.out.println(em.contains(original)); // 3. true

            em.detach(original);
            System.out.println(em.contains(original)); // 4. false

            Customer reloaded = em.find(Customer.class, id);
            System.out.println(em.contains(reloaded)); // 5. true
            System.out.println(em.contains(original)); // 6. false

            original.rename("Mai Detached");

            Customer merged = em.merge(original);
            System.out.println(em.contains(original)); // 7. false
            System.out.println(em.contains(merged));   // 8. true

            em.clear();
            System.out.println(em.contains(reloaded)); // 9. false
            System.out.println(em.contains(merged));   // 10. false

            Customer forRemoval = em.find(Customer.class, id);
            System.out.println(em.contains(forRemoval)); // 11. true

            em.remove(forRemoval);
            System.out.println(em.contains(forRemoval)); // 12. false

            em.getTransaction().commit();
        } catch (RuntimeException ex) {
            if (em.getTransaction().isActive()) {
                em.getTransaction().rollback();
            }
            throw ex;
        } finally {
            em.close();
            emf.close();
        }
    }
}
```

The illustrative code assumes the database starts without constraint errors or ID conflicts, the transaction commits normally, and the provider adheres to JPA semantics. `em.flush()` before `detach` ensures the new entity has been synchronized within the transaction before detachment.

### 18.3. Interpreting the Results

| Print # | Inspected Instance | Why? | Expected Result |
|---|---|---|---|
| 1 | New `original` | Not yet persisted | `false` |
| 2 | `original` after persist | Tracked by context | `true` |
| 3 | `original` after flush | Flush does not detach | `true` |
| 4 | `original` after detach | Instance detached | `false` |
| 5 | `reloaded` after find | Managed instance reloaded | `true` |
| 6 | `original` after finding another instance | Original remains detached | `false` |
| 7 | `original` after merge | Input remains detached | `false` |
| 8 | `merged` returned by merge | Managed instance | `true` |
| 9 | `reloaded` after clear | Context cleared | `false` |
| 10 | `merged` after clear | Context cleared | `false` |
| 11 | `forRemoval` after find | New managed instance in context | `true` |
| 12 | `forRemoval` after remove | Removed state | `false` |

An important detail can occur at step 8: because `reloaded` already had the same ID and was managed in the context before `merge`, `merged` may be the exact same object as `reloaded`. What does not change is that **`original` remains detached**, and **the return value `merged` is managed**.

`original.rename("Mai Detached")` before `merge` is a modification on a detached instance; it is copied onto the managed entity only when merge is called. After `clear`, the earlier managed references all become detached.

This sample intentionally executes `remove` at the end. If you want to continue testing `find`/`refresh` on the same ID after remove, prepare fresh test data or another transaction; do not mix removed state with normal lookup operations.

## 19. Common Misconceptions

| Claim | Accurate Understanding |
|---|---|
| "`contains(entity)` checks if the entity is in the database." | It checks whether the instance is currently managed in the current context. |
| "Having an ID means definitely managed." | An object with an ID can be detached or from another context. |
| "`contains=false` means the object is new." | It can be new, detached, removed, or managed in another context. |
| "`contains=true` means already committed." | An entity can be managed before flush/commit. |
| "After `persist` you must call `flush` for `contains` to be true." | A valid `persist` puts the entity into managed state; flush is not a prerequisite for querying status. |
| "`detach` deletes rows from the database." | Detach only removes tracking from the persistence context. |
| "`clear` only clears cache without affecting writes." | Clear detaches entities and can discard unflushed changes. |
| "`merge(detached)` makes the input object managed." | The managed object is the **return value** of merge; the argument stays detached. |
| "Two instances with the same ID have the same `contains` result." | The result depends on the exact instance and exact context. |
| "`getReference` followed by `contains=true` proves the row exists." | A proxy can be managed without verifying the actual row yet. |
| "A managed entity always has the latest database values." | Bulk queries or other transactions can make the object stale. |
| "`contains=true` means the entity is dirty." | Managed state and dirty state are two distinct concepts. |
| "After `remove`, the Java object disappears." | The object stays in memory and transitions to the removed state. |
| "Commit always makes entities detached." | Depends on the type and lifecycle of the persistence context. |
| "`contains` can check a DTO or Long ID." | DTOs/scalar IDs are not entities; calling contains with a non-entity argument is misuse. |

## 20. Practice Exercises

### Exercise 1 — New, Persist, and Flush

Create a `Customer` with `@GeneratedValue(IDENTITY)`, open a transaction, and print `em.contains(customer)` before persist, after persist, and after flush. Observe SQL INSERT and the actual ID.

Question: why can an entity have `contains=true` even though the transaction has not committed?

### Exercise 2 — Detach and Reload

After saving a Customer, call `em.detach(customer)`, then edit `fullName` on the old object. Reload the same ID with `find` and compare `contains` on both instances.

Question: why do they share the same ID yet only one instance is managed? Why does the setter on the detached object not automatically generate an UPDATE?

### Exercise 3 — Merge Must Use the Return Value

Create two persistence contexts: load Customer in the first context and close it; update the name on the detached object; call `merge` in the second context.

Check:

```java
Customer managed = em2.merge(detached);

System.out.println(em2.contains(detached));
System.out.println(em2.contains(managed));
```

Question: why is continuing to use the `detached` variable for further edits after merge a risk?

### Exercise 4 — Clear and Unflushed Changes

Load a managed entity, call `rename("A")`, then call `em.clear()` without flushing. Observe `contains`, then read the database again.

Repeat by calling `em.flush()` before `em.clear()` in the same transaction. Compare which changes are synchronized before the context is cleared.

### Exercise 5 — Remove and Transactions

Load a managed entity, call `em.remove(entity)`, print `contains` before and after remove. Observe SQL DELETE at flush/commit and inspect data after successful commit.

Question: why does `contains=false` right after remove not mean DELETE has committed?

### Exercise 6 — Two EntityManagers

Create separate `em1` and `em2`, each loading the same ID. Compare results:

```java
em1.contains(a);
em1.contains(b);
em2.contains(a);
em2.contains(b);
```

Question: why can two objects with the same persistent identity be managed in two separate persistence contexts yet not be cross-managed?

### Exercise 7 — Bulk Update Creating a Stale Managed Entity

Within one transaction, load a Customer via `find`, then run a bulk JPQL UPDATE changing that Customer's `fullName`. Print `contains(customer)` and read `customer.getFullName()`.

Try `refresh(customer)` or clearing the context and re-querying to receive up-to-date data. Question: why does managed state not guarantee fields sync immediately with bulk SQL?

### Exercise 8 — Proxies Do Not Prove Database Existence

Obtain a reference with `getReference` for an ID, call `contains(reference)`, then attempt to access a non-ID attribute and handle the missing-record case.

Question: how do you distinguish a reference being managed, a proxy being initialized, and the actual row existing?

### Exercise 9 — Persist Cascade

Create a new `PurchaseOrder` and two new `OrderLine`s with `cascade=PERSIST`. Check `contains` on all three before and after `em.persist(order)`, then try removing the cascade to observe the difference.

Question: why can cascade make children managed yet not automatically guarantee the owning side of the relationship was set correctly?

## 21. Core Takeaways

**`EntityManager.contains(entity)` answers solely the question "is this instance currently managed by the current persistence context?"** It is a check of managed state, not a query verifying data existence, commit status, dirty checking, lazy loading, or update permissions.

In normal workflows, `persist` and `find` bring entities into managed state; `detach`/`clear` remove entities from the context; `merge` returns a managed instance yet **does not reattach the passed-in detached object itself**; `remove` transitions a managed entity into removed state. After `close`, do not continue calling `contains` on the old `EntityManager`.

When encountering "object edited yet database unchanged", identify **the right instance, the right `EntityManager`, the right persistence context, the right transaction, and the right flush/commit operations**. `contains` is a helpful diagnostic tool for the *right instance and context* part, yet it does not replace the remaining steps.
