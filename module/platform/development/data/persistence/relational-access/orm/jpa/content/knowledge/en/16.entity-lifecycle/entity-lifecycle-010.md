# Effects of Commit, Rollback, and Context Closing on the Entity Lifecycle

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Entity Lifecycle

In JPA, a Java object can be created with `new`, become **managed** when placed in a persistence context, be marked **removed** when requested for deletion, or become **detached** when no longer managed by a persistence context. How an entity transitions across those states is closely tied to transactions and the `EntityManager` lifecycle, yet **a transaction and a persistence context are not the same thing**.

The three most easily confused operations are:

- **Commit**: confirms a transaction; **does not always close the persistence context**.
- **Rollback**: cancels uncommitted changes in the database; **does not automatically undo every setter that ran on Java objects**.
- **Closing the context**: ends entity management, leaving remaining objects no longer automatically tracked; **does not replace commit or rollback**.

Therefore, after `commit()`, `rollback()`, or `EntityManager.close()`, ask two separate questions: **what is the database currently storing?** and **is the Java object still managed?** The exact answer also depends on the persistence context type: **transaction-scoped**, **application-managed**, or **extended**.

This lesson walks through each entity state, presents state transition tables, transaction timelines, Java examples with Jakarta Persistence, and real-world failure scenarios.

---

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Identify the four common states: **new/transient**, **managed**, **removed**, and **detached**.
2. Correctly explain the difference between Java entity state and database row existence.
3. Predict the effects of `persist()`, `remove()`, `detach()`, `clear()`, and `close()` on the lifecycle.
4. Understand why `commit()` can make entities detached in a **transaction-scoped context**, yet keep them managed with an open **application-managed EntityManager**.
5. Explain why rollback does not necessarily restore Java objects to their pre-transaction values.
6. Safely handle entities that were assigned a generated ID when an INSERT transaction rolls back.
7. Distinguish `flush()` from `commit()` when predicting SQL execution timing.
8. Explain what happens when deleting an entity and committing, deleting and rolling back, or closing a context with unflushed changes.
9. Know when to use a new `EntityManager`, `find()`, `merge()`, or `refresh()` instead of reusing unmanaged entities.
10. Design units of work and write tests to verify lifecycle behavior on a specific provider/database.

## 2. Two Axes to Track Simultaneously

An entity exists along at least **two perspectives**:

**Java/JPA perspective:** is the object managed by a persistence context? Does the provider track its fields and perform dirty checking?

**Database perspective:** has the corresponding row been INSERTed, COMMITted, DELETEd in a transaction, and can the transaction ROLLBACK?

Those two perspectives do not always coincide.

```text
JAVA OBJECT                               DATABASE

new Customer("An")                        no row yet
      |
      | em.persist()
      v
managed Customer                          INSERT may be pending
      |
      | flush()                           INSERT/UPDATE/DELETE
      |                                   within transaction
      |
      | tx.commit()                       changes confirmed
      |   or tx.rollback()                or canceled
      |
      | em.close() / clear()              not a COMMIT operation
      v
detached Customer                         row may or may not exist
                                          depending on prior transaction
```

The clearest example: after a `rollback()` of an INSERT using a database-generated ID, the Java object may still hold an assigned ID, yet the row **does not exist in a committed state**. Conversely, after `close()` on an `EntityManager` that committed successfully, the entity becomes detached even though the row remains in the database.

### 2.1. Three Concepts Not to Equate

| Concept | Role | What It Does Not Guarantee |
|---|---|---|
| **Persistence context** | Identity map and manager of managed entities | Does not automatically confirm a transaction |
| **EntityManager** | API for working with the context and querying the database | Not the database transaction itself |
| **Transaction** | Boundary confirming/canceling write operations | Does not dictate that every EntityManager must close on commit |

One `EntityManager` can span multiple transactions; another context can be bound to a single transaction. Hence you cannot generalize from `commit()` that "all objects become detached" without first identifying the context type.

---

## 3. Four Key Lifecycle States

### 3.1. New / Transient

An object created by the application, not yet brought into a persistence context:

```java
Customer customer = new Customer("An");
```

Characteristics:

- Not yet managed by any context.
- Does not implicitly have a corresponding database row.
- With database-generated IDs, the ID is usually `null` before persist.
- Changing fields only modifies the Java object.
- Not synchronized by dirty checking from any `EntityManager`.

### 3.2. Managed

An entity managed by a persistence context:

```java
Customer managed = em.find(Customer.class, 10L);
```

or:

```java
Customer created = new Customer("Bình");
em.persist(created);
```

When managed:

- The provider knows its identity and tracks state appropriately.
- Within the same context, the same entity identity corresponds to one managed instance.
- Changes to persistent fields can be written via dirty checking inside a transaction.
- Lazy associations can be loaded by the provider when needed, if the context and access conditions are valid.
- Managed **does not mean** the transaction has committed, nor does it guarantee the database row still exists after another transaction intervenes.

### 3.3. Removed

A **managed entity** marked for deletion:

```java
Customer managed = em.find(Customer.class, 10L);
em.remove(managed);
```

Characteristics:

- The provider has received the request to delete the entity.
- The SQL `DELETE` statement may wait until flush or execute per provider strategy.
- Before commit, deletion still belongs to the transaction and can roll back.
- After a delete commits successfully, the Java object still exists in memory if code retains a reference, yet it **no longer represents an existing row in the database**.
- Do not assume a post-deletion object can be reused like a normal managed entity.

### 3.4. Detached

An entity that was once managed yet is no longer in the context:

```java
Customer managed = em.find(Customer.class, 10L);
em.detach(managed);
```

Or when its context ends:

```java
Customer managed = em.find(Customer.class, 10L);
em.close(); // For an application-managed EntityManager.
```

A detached object:

- Retains already-loaded Java fields, including its ID.
- Is no longer tracked for changes by the old `EntityManager`.
- Calling setters after detach does not automatically trigger a database `UPDATE`.
- Uninitialized lazy associations may be inaccessible once the context closes, depending on provider and configuration.
- Can serve as input data for an update flow, yet requires reloading the entity or using `merge` appropriately in a new context.

### 3.5. State Summary Table

| State | Can Have an ID? | Tracked by Context? | Are Field Edits Auto Dirty-Checked? |
|---|---|---|---|
| New | Possibly, especially application-assigned IDs | No | No |
| Managed | May have or be awaiting ID depending on generator/scenario | Yes | Yes, per flush/transaction rules |
| Removed | May hold the ID of the row being deleted | Under context's removed lifecycle | Should not be edited as a normal managed entity |
| Detached | May retain assigned ID | No | No |

**Note:** `id != null` is not a reliable check for whether an entity is managed. To know whether an object is managed by a **specific EntityManager**, use `em.contains(entity)` while the `EntityManager` is open and the object is valid.

---

## 4. Lifecycle Operations Before Considering Commit/Rollback

The following table summarizes typical behavior of JPA methods:

| Operation | Input | Main Effect |
|---|---|---|
| `new Entity(...)` | No prior entity | Creates a new object |
| `em.persist(e)` | New entity | Registers `e` as managed; INSERT may wait for flush or execute early |
| `em.find(Type.class, id)` | Entity identity | Returns managed instance or null if not found per retrieval semantics |
| `em.merge(detached)` | Detached/new entity | Copies state into **returned managed instance**; does not necessarily manage input object |
| `em.remove(managed)` | Managed entity | Transitions to removed state |
| `em.detach(managed)` | Managed entity | Stops managing that specific entity |
| `em.clear()` | Context | Detaches all managed entities from the context |
| `em.flush()` | Context with appropriate transaction | Synchronizes pending changes to SQL; does not commit |
| `tx.commit()` | Active transaction | Confirms transaction success; context scope determines whether entities stay managed |
| `tx.rollback()` | Active transaction | Cancels uncommitted changes; object/context state after rollback needs cautious handling |
| `em.close()` | Application-managed EM | Ends context per EM lifecycle; does not auto-commit pending changes |

Each operation has a distinct meaning. For example:

```java
em.clear();
```

does not mean "roll back transaction". If the provider already `flush()`ed data to the database in a transaction and then you call `clear()`, the transaction can still commit the SQL that already ran. Conversely, if unflushed pending changes exist and `clear()` detaches entities, unsynchronized changes can be dropped.

---

## 5. What Does Commit Do to an Entity?

**Commit primarily acts on the transaction.** When commit succeeds, INSERT/UPDATE/DELETE operations in the transaction are confirmed according to database and transaction manager guarantees.

Regarding the entity lifecycle, the key question is: **does the persistence context end along with this transaction?**

### 5.1. With a Transaction-Scoped Persistence Context

A **transaction-scoped** context, typical in container-managed JTA or commonly bound proxy `EntityManager` setups, has a lifecycle tied to the transaction.

```text
TX #1:    BEGIN -------------------------------- COMMIT
PC #1:    [    managed Customer, Order, ...    ]
         ↑                                     ↑
      Context used                       Context ends
      in transaction                     entities become detached
```

Once the transaction-scoped context ends, the entities it managed are no longer managed in that context. Code may still hold Java references, yet those objects become detached.

**Consequence:** after a service transaction ends, a controller holding returned entities must not rely on unloaded lazy associations or dirty checking to auto-save new setter calls.

### 5.2. With an Open Application-Managed EntityManager

In Java SE using `EntityManagerFactory.createEntityManager()`, an application-created `EntityManager` typically owns a context that lives until the EM is closed or detached/cleared.

```text
EntityManager:       OPEN -------------------------------- CLOSE
Persistence Context: [----------------------------------]
Transaction #1:       [ BEGIN ------- COMMIT ]
Transaction #2:                              [ BEGIN --- COMMIT ]

Customer#10:        managed ----------------------------- detached
```

Example:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Customer customer = em.find(Customer.class, 10L);
    customer.rename("After transaction 1");

    tx.commit();

    // With application-managed EM still open:
    System.out.println(em.contains(customer)); // true

    tx.begin();
    customer.rename("After transaction 2");
    tx.commit();
} finally {
    em.close();
}
```

Assume `customer` exists and both transactions succeed. **Committing transaction #1 does not close the EM**. The object stays managed because the context still exists. This clearly illustrates that **transaction boundaries differ from persistence-context boundaries**.

### 5.3. With an Extended Persistence Context

A container-managed **extended persistence context** (typically attached to a stateful component) can keep managed entities across multiple transactions:

```java
@Stateful
public class CustomerEditor {

    @PersistenceContext(type = PersistenceContextType.EXTENDED)
    private EntityManager em;

    // Methods belonging to the same editor/session are managed.
}
```

Distinguish:

- **One extended context**: the managed entity region is kept longer.
- **Multiple transactions**: each transaction has its own begin/commit/rollback.
- The `EXTENDED` annotation does **not** automatically turn a multi-request workflow into **one long database transaction**.

After a successful commit, if the extended context stays alive and no other detach/clear occurs, objects can stay managed. However, long-lived extended contexts also carry risks of stale data, object accumulation, and concurrency issues that must be managed.

### 5.4. Commit Does Not Mean Closing Every EntityManager

| Context Type | After Successful Commit |
|---|---|
| Transaction-scoped context ending with TX | Entities usually detach when the context ends |
| Application-managed EM still open | Entities usually remain managed |
| Extended context still open | Entities can remain managed |
| Application-managed EM closed right after commit | Entities become detached because context closed |
| Object already detached before commit | Does not auto-return to managed just because of commit |
| Entity deleted successfully | Row is gone; do not treat old object as a managed entity with an existing row |

Never write a blanket rule like "after commit, entities are always detached" or "after commit, entities are always managed" without stating the context scope.

---

## 6. Commit After INSERT: What Milestones Does a New Entity Cross?

Suppose an entity is created in the application and saved successfully:

```java
tx.begin();

Customer customer = new Customer("An"); // new
em.persist(customer);                   // managed

tx.commit();                            // DB INSERT confirmed
```

Conceptual timeline:

```text
T0: new Customer
    - New Java object
    - No committed record yet

T1: em.persist(customer)
    - Object becomes managed
    - INSERT may be deferred or run early depending on generator/provider

T2: Automatic or explicit flush
    - Pending INSERTs are synchronized to the DB in transaction

T3: Commit succeeds
    - Row confirmed
    - Remains managed or detached depending on context scope

T4: em.close() if application-managed
    - Entity becomes detached
    - Committed DB row still exists
```

### 6.1. Generating an ID Before Commit Is Not Proof of Saving

With `GenerationType.IDENTITY`, the database usually needs to run INSERT to generate the key. Thus the object can receive an ID right after `persist()` inside an active transaction:

```java
tx.begin();

Customer customer = new Customer("An");
em.persist(customer);

Long generatedId = customer.getId(); // May already exist.

tx.rollback();
```

After rollback, the object may still hold `generatedId`, yet **the database row was not committed**. Never use `generatedId != null` to confirm a business save succeeded.

### 6.2. Incrementing IDs Do Not Equal Committed Record Counts

Database sequences/identities can allocate numbers inside a transaction and still not reuse them upon rollback. Thus a table having IDs `1, 3, 5` does not prove records were deleted.

Do not use generated primary keys to deduce:

- Strict commit ordering.
- Count of successful transactions.
- Gapless business invoice numbers.
- Committed business outcomes.

Use transaction results or a separate auditing/business-numbering mechanism when truly required.

---

## 7. Commit After UPDATE: Managed State and Database State

Suppose a customer already exists:

```java
tx.begin();

Customer customer = em.find(Customer.class, customerId);
customer.rename("New Name");

tx.commit();
```

When a managed entity changes, the provider uses dirty checking to synchronize state according to flush policies. If commit succeeds, the new persistent fields are saved to the database.

Before commit:

```text
Managed Java object:
  displayName = "New Name"

Database:
  May not have received UPDATE yet (if not flushed)
  or received UPDATE yet transaction is unconfirmed.
```

After successful commit:

```text
Database:
  display_name stores confirmed value.

Java object:
  May remain managed (context still alive)
  or detached (context ended).
```

If the client holds the object after commit and continues calling setters, whether automatic writes occur depends on whether the object is still managed in a valid context with a corresponding transaction. Do not infer solely from the class name or the object having an ID.

### 7.1. No Need to Call persist Again to Save Edits

An already-managed entity does not need `em.persist(customer)` again after changing fields:

```java
Customer managed = em.find(Customer.class, customerId);
managed.rename("New Name");
// JPA tracks changes under dirty checking rules.
```

In an appropriate transaction, flush/commit will handle it. `persist` brings new entities under management; it is not a generic "save any object" command.

### 7.2. A Failed Commit Is Not a Successful Commit

`tx.commit()` can throw exceptions due to:

- Constraint violations.
- Optimistic locking conflicts.
- Connection or transaction manager failures.
- Deadlocks or other database errors.
- Transaction already marked rollback-only.

When commit fails, **do not consider data saved just because code invoked the commit method**. Handle the right error type, transaction status, and outcome-determination possibilities for the environment. On connection errors at commit time, transaction outcome can sometimes be ambiguous to the application; do not always assert with certainty that rollback occurred without evidence.

---

## 8. Commit After REMOVE: How Does It Differ from Detach?

Example:

```java
tx.begin();

Customer managed = em.find(Customer.class, customerId);
em.remove(managed);

tx.commit();
```

When deletion succeeds:

- The entity transitioned to the removed state in JPA prior to commit.
- The corresponding database row is deleted via SQL and confirmed on commit.
- The Java object may still hold `id`, `displayName`, or loaded fields if code keeps a reference.
- You should not use that object as a valid managed entity with an existing DB row.

This is not like `em.detach(managed)`.

| Operation | DB Row After Successful Commit | Java Object After Operation |
|---|---|---|
| `em.remove(managed)` in TX | Deleted | Java reference may remain, yet row is gone |
| `em.detach(managed)` | Not deleted by the detach operation itself | Object is no longer tracked |
| `em.clear()` | Does not delete rows by clearing | All managed instances become detached |
| `em.close()` | Does not delete rows by closing | Context ends; entities become detached |

**Rule:** *Remove* requests deleting the entity from persistence; *detach* requests stopping management of the entity. The two actions have completely different meanings.

### 8.1. FK Dependencies and Cascades

If `Customer` is referenced by other tables, DELETE can be rejected by foreign key constraints. `CascadeType.REMOVE`, `orphanRemoval`, or DB `ON DELETE CASCADE` can affect related rows, each with its own rules.

Do not assume `em.remove(parent)` always succeeds in deleting just because the entity is managed. The transaction can roll back if database constraints are violated.

---

## 9. What Does Rollback Do to a Transaction?

`rollback()` cancels uncommitted changes belonging to the transaction, per transaction manager and database rules. If SQL was emitted during flush, it still belonged to the uncommitted transaction and can be undone.

```text
BEGIN
  INSERT ...
  UPDATE ...
  DELETE ...
ROLLBACK

Write operations in the transaction are not committed.
```

However, rollback **is not a time-travel rewind for Java memory**. Executed setters, provider-assigned `id` values, and mutated collections may retain their values in objects the application still references.

### 9.1. Major Issue: Java State and DB State Can Diverge

```text
Before TX:
  DB Customer#10 = "An"
  Java Customer#10 = "An"

During TX:
  customer.rename("Bình")
  Java Customer#10 = "Bình"
  SQL UPDATE may have run.

After ROLLBACK:
  DB Customer#10 = "An"
  Old Java object may still = "Bình"
```

This is **not a bug in rollback**. Transaction rollback is a mechanism to cancel uncommitted database changes, not a feature that restores every Java object to its initial business snapshot.

### 9.2. Should You Keep Using the Same Persistence Context After Rollback?

Do not assume old entities remain in a valid managed state or match the database after rollback. Cleanup rules and post-rollback state depend on context type and JPA provider; transaction-scoped contexts end with the transaction, while longer-lived contexts must be handled carefully.

A safe approach for a failed unit of work:

1. Roll back the transaction if still active and rollbackable.
2. End or clear the persistence context appropriately.
3. Do not reuse objects holding unconfirmed state as proof data was saved.
4. In a new unit of work, reload the entity from the database with a new `EntityManager`.
5. If retrying the operation, reapply business inputs onto the fresh managed entity and check conflicts/constraints.

This is a practical approach to avoid stale state; it is not a claim that every provider mandates closing the EM after every rollback.

---

## 10. Rollback with a Persisted NEW Entity

Consider creating a new customer:

```java
tx.begin();

Customer customer = new Customer("Test Customer");
em.persist(customer);

Long assignedId = customer.getId();

tx.rollback();
```

After rollback:

- The database does not keep the uncommitted INSERT row.
- `customer` is still a Java object.
- `assignedId` may be `null` or an allocated ID, depending on strategy/provider/SQL timing.
- If the object still holds an allocated ID, never treat it as a successfully saved entity.
- Post-rollback management state of the object should not rely on pre-rollback assumptions.

### 10.1. Why Not Immediately Re-Persist the Old Object?

Consider the code:

```java
// First transaction rolled back, yet customer may retain an ID.
EntityManager newEm = emf.createEntityManager();

newEm.getTransaction().begin();
newEm.persist(customer); // Can error due to assigned state/id.
newEm.getTransaction().commit();
```

If an ID was provider-generated in the first transaction, an old object carrying an ID may be recognized as detached or unsuitable to persist as a new entity. Behavior depends on generator and provider; do not use this pattern as a portable retry approach.

A more practical approach is **constructing a new entity from business inputs** in a new transaction:

```java
String customerNameFromRequest = "Test Customer";

EntityManager em2 = emf.createEntityManager();
EntityTransaction tx2 = em2.getTransaction();

try {
    tx2.begin();

    Customer retry = new Customer(customerNameFromRequest);
    em2.persist(retry);

    tx2.commit();
} catch (RuntimeException error) {
    if (tx2.isActive()) {
        tx2.rollback();
    }
    throw error;
} finally {
    em2.close();
}
```

For sensitive business workflows such as payments/orders, add **idempotency** and error-specific retry rules. Do not assume "retry with a new object" is always safe if the outcome of the prior commit was ambiguous.

---

## 11. Rollback with an Updated MANAGED Entity

Example:

```java
tx.begin();

Customer customer = em.find(Customer.class, customerId);

customer.rename("Name A");
em.flush();

customer.rename("Name B");

tx.rollback();
```

Distinguish:

- The first SQL `UPDATE` may have been sent at `flush()`.
- The second change may still reside only in memory.
- Rollback cancels uncommitted changes in the database.
- The Java object may still hold `"Name B"`, even though the database retains the pre-transaction value.
- The old context should not automatically be treated as a clean snapshot after rollback.

To read committed state:

```java
EntityManager freshEm = emf.createEntityManager();

try {
    Customer fresh = freshEm.find(Customer.class, customerId);
    System.out.println(fresh.getDisplayName());
} finally {
    freshEm.close();
}
```

Re-reading in a **new context** is the clearest way to inspect the database. Calling `em.find` on an old context that still holds a managed instance can return the cached object without reading freshly as desired.

---

## 12. Rollback with a REMOVED Entity

Suppose deleting a customer:

```java
tx.begin();

Customer customer = em.find(Customer.class, customerId);
em.remove(customer);

tx.rollback();
```

Database outcome: uncommitted DELETE is undone, so the previous row can still exist (assuming no other transaction modified it and rollback succeeded).

However, **do not conclude** the old `customer` object has automatically returned to a normal managed state ready for further edits. After rollback, reload the entity in a new context if further processing is needed:

```java
EntityManager freshEm = emf.createEntityManager();

try {
    Customer existing = freshEm.find(Customer.class, customerId);
    // existing represents state readable in the new context.
} finally {
    freshEm.close();
}
```

### 12.1. Do Not Try to "Undo Remove" by Re-Persisting the Same Object

```java
em.remove(customer);
// After rollback:
em.persist(customer); // Not a portable way to restore.
```

This is not a guaranteed lifecycle reversal. To recover data or continue business processing, use a new transaction and re-read the record; if recreating a genuinely deleted entity, that is a **new use case** with explicit ID, FK, and audit policies.

---

## 13. Rollback with Collections and Entity Relationships

Not just scalar fields—the object graph may also have changed in memory.

Example:

```java
tx.begin();

PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
order.addLine("PEN-01", 5);

tx.rollback();
```

If `addLine` adds an object to a Java collection and sets up the association, the object graph may still contain the new `OrderLine` after rollback in any reference held by the application, even though the child row was never committed.

Similarly with:

- `order.removeLine(line)` and `orphanRemoval=true`.
- `employee.setDepartment(otherDepartment)`.
- `customer.getAddresses().clear()`.
- `product.getTags().add("new")`.

After rollback:

- The database must reflect previously committed data per transaction semantics.
- The Java object graph may still reflect the mutations just executed.
- Do not reuse that object graph directly in a new transaction assuming it was cleanly restored.
- If continuing, load a fresh aggregate and reapply validated business intent.

**Rule:** rollback is not an "undo stack" for mutated Java objects and collections.

---

## 14. What Does Closing the EntityManager Do?

With an **application-managed EntityManager**, calling:

```java
em.close();
```

ends usage of that `EntityManager`. Its associated persistence context ends according to valid lifecycle rules and any remaining managed entities become detached.

### 14.1. Close Does Not Delete Records

```java
EntityManager em = emf.createEntityManager();

Customer customer;
try {
    customer = em.find(Customer.class, customerId);
} finally {
    em.close();
}

// customer is still a Java object, yet the context is closed.
System.out.println(customer.getId());
```

If data was committed earlier, the `Customer` row still exists in the database. `em.close()` does not mean `DELETE FROM customers`.

### 14.2. Close Is Not Commit

Incorrect understanding:

```java
tx.begin();

Customer customer = em.find(Customer.class, customerId);
customer.rename("New Name");

em.close(); // Not a way to confirm a transaction.
```

Do not use close in place of `tx.commit()`. If a transaction is still active, cleanup behavior and errors on closing EM depend on transaction type/provider; JPA has specific rules for an `EntityManager` participating in an active transaction. A clean design must **finish the transaction with explicit commit or rollback** before closing an application-managed EM.

Standard pattern:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    try {
        Customer customer = em.find(Customer.class, customerId);
        customer.rename("New Name");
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
```

### 14.3. Closing EntityManagerFactory vs. Closing EntityManager

`EntityManagerFactory` is a factory typically created once per persistence unit and used to create many `EntityManager`s. Closing the EMF is an application-level lifecycle operation, not a way to commit child transactions:

```java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("demoPU");

try {
    EntityManager em = emf.createEntityManager();
    try {
        // Operations...
    } finally {
        em.close();
    }
} finally {
    emf.close();
}
```

Do not create/close an EMF per data row the way you create/close an `EntityManager`. In application containers/Spring, the framework normally manages these lifecycles.

### 14.4. Closing an Injected EntityManager?

In container-managed JPA, the application **does not call `close()` on a container-owned injected EntityManager**. The container/framework manages its lifecycle and may reject direct close operations.

Distinguish:

- Application-managed `emf.createEntityManager()`: application is responsible for closing.
- Container-managed injected `@PersistenceContext`: container manages it; application does not close it.
- Spring proxy `EntityManager`: framework manages context/binding; do not manually close the proxy like a self-created EM.

---

## 15. Closing the Context Affects Lazy Loading

Suppose `Customer` has a lazy collection:

```java
@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
private List<PurchaseOrder> orders = new ArrayList<>();
```

After:

```java
Customer customer = em.find(Customer.class, customerId);
em.close();

customer.getOrders().size();
```

if the `orders` collection was not loaded, Hibernate normally throws `LazyInitializationException` because no valid session/persistence context remains to load the collection. That exception name is Hibernate-specific, not a uniform standard exception across all JPA providers.

### 15.1. Loaded Fields Can Still Be Read After Close

Closing the context **does not destroy the Java object**:

```java
System.out.println(customer.getId());
System.out.println(customer.getDisplayName());
```

Already-loaded fields can still be accessed normally. Unloaded fields/associations, however, can fail if the provider uses lazy loading.

### 15.2. How to Avoid Context Dependence Past the Response Boundary

One way is returning a DTO built while the context is still active:

```java
public record CustomerView(Long id, String name) {}

Customer customer = em.find(Customer.class, customerId);

CustomerView view = new CustomerView(
    customer.getId(),
    customer.getDisplayName()
);
```

If the API also needs orders:

- Query with an appropriate fetch plan.
- Or query a dedicated DTO/projection.
- Map needed data into DTOs before closing the context.
- Do not default to `EAGER` on every association just so a serializer can traverse the entire object graph.

### 15.3. Open EntityManager in View Does Not Extend the Transaction by Default

In some Spring web applications, Open EntityManager in View (OSIV) can keep the `EntityManager` open until view rendering/response serialization. That sometimes allows lazy loading after the `@Transactional` service has finished.

However, **an open context does not mean the service transaction is still active**. Queries issued during view rendering may run outside the original transaction, causing N+1 queries or inconsistent point-in-time reads. Do not rely on OSIV as a substitute for explicit fetch plans and transaction boundaries.

---

## 16. How Do `clear()`, `detach()`, and `close()` Differ?

All three methods can cause entities to stop being tracked, yet their scopes differ.

| Method | Effect on Entities | Can EntityManager Still Be Used? | Does It Commit/Roll Back? |
|---|---|---|---|
| `em.detach(entity)` | Detaches that specific entity (and relations per cascade DETACH) | Yes | No |
| `em.clear()` | Detaches all managed entities in context | Yes | No |
| `em.close()` | Ends application-managed EntityManager/context | Cannot use that EM anymore | Not a commit/rollback command |

### 16.1. Example Detaching One Entity

```java
Customer customer = em.find(Customer.class, customerId);

System.out.println(em.contains(customer)); // true

em.detach(customer);

System.out.println(em.contains(customer)); // false
```

Other entities can remain managed in the same context. If the entity has cascade `DETACH` on associations, detach propagation must also be accounted for.

### 16.2. Example Clearing the Whole Context

```java
Customer a = em.find(Customer.class, customerAId);
Customer b = em.find(Customer.class, customerBId);

em.clear();

System.out.println(em.contains(a)); // false
System.out.println(em.contains(b)); // false
```

`em` remains open; the application can call `em.find` again and receive new managed instances.

### 16.3. Caution with Unflushed Changes

```java
tx.begin();

Customer customer = em.find(Customer.class, customerId);
customer.rename("Name edited only in memory");

em.clear();

tx.commit();
```

Because the entity was detached before pending changes were flushed, the change may **not be written**. Do not treat `clear()` as "save and clean memory".

If flush ran beforehand:

```java
tx.begin();

Customer customer = em.find(Customer.class, customerId);
customer.rename("Flushed name");
em.flush();

em.clear();

tx.commit();
```

The SQL UPDATE was already synchronized into the **transaction**, so `clear()` does not automatically roll back that SQL. If commit succeeds, the flushed change can still be confirmed.

This is a common point of confusion: `clear` cleans the **persistence context**, without directly reversing data already sent to the database within the transaction.

---

## 17. Merging After an Entity Becomes Detached

When an `EntityManager` closes, objects become detached. To save changes from the old object, distinguish **the input object** from **the managed instance returned by merge**.

```java
Customer detached = obtainCustomerFromPreviousContext();
detached.rename("Name edited on detached DTO/entity");

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Customer managedCopy = em.merge(detached);

    System.out.println(managedCopy == detached);
    // Usually false because detached is an object outside the context.

    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw failure;
} finally {
    em.close();
}
```

Meaning:

- `merge(detached)` transfers appropriate state into a managed instance.
- The `detached` input **is not turned into managed** just by calling merge.
- To keep editing in the transaction, use **the return value**.
- Merge can affect associations via cascade MERGE and easily copy unintended fields if input is uncontrolled.

For APIs receiving client input, a clearer approach is reloading the managed entity and applying permitted fields:

```java
Customer managed = em.find(Customer.class, command.customerId());

if (managed == null) {
    throw new IllegalArgumentException("Customer not found");
}

managed.rename(command.displayName());
```

This helps control permissions, validation, invariants, and optimistic locking. In the example, `command` is an application business DTO, not a standard JPA API.

### 17.1. Do Not Use Merge as "Undo Rollback"

After rollback, an old object's state may hold uncommitted changes. Merging that same object into a new transaction can accidentally **write the very changes that were supposed to be canceled**.

When retrying, distinguish:

- **Valid business inputs** intended to be reapplied.
- **Object state mutated before rollback** which may hold unwanted values.

Normally reload a fresh entity by ID and reapply only confirmed user changes, instead of merging a rolled-back graph unchecked.

---

## 18. Safe Java SE Code Pattern: Commit or Rollback, Then Close

Below is a standalone entity and illustrative program for practice.

### 18.1. Customer Entity

```java
package demo.jpa;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.util.Objects;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    @Version
    @Column(name = "version")
    private Long version;

    protected Customer() {
        // JPA
    }

    public Customer(String displayName) {
        rename(displayName);
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public Long getVersion() {
        return version;
    }

    public void rename(String newName) {
        Objects.requireNonNull(newName, "displayName");

        String normalized = newName.trim();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Name is blank");
        }
        this.displayName = normalized;
    }
}
```

`@Version` illustrates optimistic locking when multiple transactions update the same row. It does not decide whether an entity is managed or detached; that belongs to the persistence context.

### 18.2. persistence.xml

Example `src/main/resources/META-INF/persistence.xml` for Java SE with Hibernate ORM and H2:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
               https://jakarta.ee/xml/ns/persistence
               https://jakarta.ee/xml/ns/persistence/persistence_3_0.xsd"
             version="3.0">

    <persistence-unit name="entityLifecyclePU"
                      transaction-type="RESOURCE_LOCAL">

        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.jpa.Customer</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:lifecycle_demo;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>

            <!-- For learning environment / temporary database only. -->
            <property name="hibernate.hbm2ddl.auto"
                      value="create-drop"/>
            <property name="hibernate.show_sql"
                      value="true"/>
            <property name="hibernate.format_sql"
                      value="true"/>
        </properties>
    </persistence-unit>
</persistence>
```

Appropriate dependencies are required: Jakarta Persistence API, Hibernate ORM provider, and H2 JDBC driver. Properties prefixed `hibernate.*` belong to Hibernate; other providers have their own configurations.

**Never use `hibernate.hbm2ddl.auto=create-drop` on databases containing real data** as it can create/drop schemas. In production, use managed migrations and safe connection configuration.

### 18.3. Program Committing and Checking State

```java
package demo.jpa;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class LifecycleDemo {

    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("entityLifecyclePU");

        try {
            Long id = createCustomer(emf);
            demonstrateCommitScope(emf, id);
            demonstrateDetachOnClose(emf, id);
        } finally {
            emf.close();
        }
    }

    private static Long createCustomer(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();
            tx.begin();

            try {
                Customer customer = new Customer("Customer A");
                em.persist(customer);
                tx.commit();

                return customer.getId();
            } catch (RuntimeException failure) {
                rollbackIfActive(tx, failure);
                throw failure;
            }
        } finally {
            em.close();
        }
    }

    private static void demonstrateCommitScope(
            EntityManagerFactory emf, Long id) {

        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();
            tx.begin();

            try {
                Customer customer = em.find(Customer.class, id);
                customer.rename("After commit");

                tx.commit();

                System.out.println(
                    "EM still open = " + em.isOpen());

                System.out.println(
                    "Still managed after commit = "
                        + em.contains(customer));
            } catch (RuntimeException failure) {
                rollbackIfActive(tx, failure);
                throw failure;
            }
        } finally {
            em.close();
        }
    }

    private static void demonstrateDetachOnClose(
            EntityManagerFactory emf, Long id) {

        EntityManager em = emf.createEntityManager();
        Customer customer;

        try {
            customer = em.find(Customer.class, id);

            System.out.println(
                "Managed before close = " + em.contains(customer));
        } finally {
            em.close();
        }

        // Java object still exists, even though context closed.
        customer.rename("Changed on detached object");

        EntityManager freshEm = emf.createEntityManager();

        try {
            Customer fresh = freshEm.find(Customer.class, id);
            System.out.println(
                "Database name = " + fresh.getDisplayName());
        } finally {
            freshEm.close();
        }
    }

    private static void rollbackIfActive(
            EntityTransaction tx, RuntimeException original) {

        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackFailure) {
                original.addSuppressed(rollbackFailure);
            }
        }
    }
}
```

Behaviors observed under the application-managed `RESOURCE_LOCAL` model:

- After commit, the `EntityManager` remains open until code calls `close()`.
- With that EM, the entity can remain managed after commit.
- When the EM closes, the object becomes detached.
- Renaming the detached object **does not automatically write to the database**.
- A fresh EM reads the committed data, without picking up setter calls made on the detached object.

This code uses `Customer` in the same package and handles transaction rollbacks explicitly. The goal is observing the lifecycle; it omits business requirements like authorization, logging, and retries.

---

## 19. Lab Exercise: Verifying Each State

To observe accurately on your stack, enable SQL logging and open a new `EntityManager` when verifying committed data.

### Part A — NEW → MANAGED → COMMIT

1. Create `new Customer("An")`.
2. Check ID before `persist()`.
3. Begin transaction.
4. Call `em.persist(customer)`.
5. Use `em.contains(customer)` while EM is open.
6. Commit.
7. Check `em.isOpen()` and `em.contains(customer)` on the application-managed EM.
8. Close EM, then read the customer again from a new EM.

Question: **Did commit close the EntityManager?** Why does data remain after the EM closes?

### Part B — UPDATE → FLUSH → ROLLBACK

1. Read a committed `Customer`.
2. Inside a transaction, change `displayName`.
3. Call `em.flush()`.
4. Observe the `UPDATE` log.
5. Call `tx.rollback()`.
6. Print `customer.getDisplayName()` on the old Java object.
7. Close EM and use a new EM to read the database.
8. Explain the difference between the two values.

Question: **Does SQL having appeared mean durable changes?**

### Part C — INSERT → ROLLBACK with IDENTITY

1. Begin transaction.
2. Persist a new `Customer` using `GenerationType.IDENTITY`.
3. Record ID before and after persist.
4. Roll back.
5. Close EM and open a new EM.
6. Look up the entity by ID if ID is non-null.
7. Explain why the ID can exist in Java while the row does not exist in the DB.
8. Try retrying by constructing a new object from inputs; do not assume re-persisting the old object is portable.

### Part D — REMOVE → COMMIT

1. Create customer, commit.
2. In a new EM, load customer.
3. Begin transaction and call `em.remove(customer)`.
4. Record state via appropriate API while context is open.
5. Commit.
6. Use a new EM to call `find(Customer.class, id)`.
7. Explain why the old Java object still has fields while the row is gone.

### Part E — REMOVE → ROLLBACK

1. Create customer and commit.
2. Begin a new transaction, load entity.
3. Call `remove`, optionally `flush` to observe DELETE.
4. Roll back.
5. Do not reuse the old object as a managed entity.
6. Use a new EM to read the same ID and verify initial committed data.
7. Explain why not to "undo remove" by `persist`ing the old object.

### Part F — CLEAR Before and After FLUSH

Create two cases:

**Case 1:**

```java
tx.begin();
customer.rename("Change A");
em.clear();
tx.commit();
```

**Case 2:**

```java
tx.begin();
customer.rename("Change B");
em.flush();
em.clear();
tx.commit();
```

In each case, reload an appropriate managed `Customer` at the start of the transaction; do not use a detached object from the previous case thinking it is still managed. Observe data after commit using a new EM.

Question: **Does `clear` drop pending changes or roll back flushed SQL?** How do the two situations differ?

### Part G — Two Transactions on One Application-Managed EM

1. Create one EM.
2. TX #1 loads `Customer` and commits.
3. After commit, call `em.contains(customer)`.
4. TX #2 edits the same object and commits.
5. Close EM.
6. Explain why the persistence context can outlive both transactions.

### Part H — Transaction-Scoped Context Through a Service

If Jakarta EE or Spring is available:

1. Create a transaction-scoped service.
2. Inside one transaction, load `Customer` and call `find` twice.
3. Check Java identity within the same context.
4. Finish the transaction.
5. Call the service a second time with a new transaction.
6. Do not rely on the reference from the first call being managed in the second call.
7. Compare with the application-managed EM in Part G.

### Result Recording Table

| Scenario | Java Object State After Operation | DB Row State After Commit/Rollback | Key Note |
|---|---|---|---|
| Persist then commit | Managed or detached depending on scope | Row committed | Is context still open? |
| Update then commit | Managed or detached depending on scope | New fields committed | Dirty checking/flush |
| Update then rollback | Do not trust old object state | DB keeps pre-TX state | Java setters are not undone |
| Insert then rollback | Object may retain ID | No row committed by TX | ID does not prove success |
| Remove then commit | No longer represents existing row | Row deleted | Java object does not vanish |
| Remove then rollback | Do not assume old object is normally managed | DELETE undone | Reload in new context |
| Close after commit | Detached | DB keeps committed data | Close does not delete row |
| Clear before flush | Detached | Pending state may not save | Clear is not save |
| Clear after flush, then commit | Detached | Flushed SQL may be committed | Clear does not roll back |
| Two TXs, one application-managed EM | Can remain managed across TXs | Each TX commits independently | Context scope differs from TX scope |

---

## 20. Failure Scenarios to Analyze

### 20.1. Calling persist and Returning HTTP 200 Before Transaction Commit

```java
em.persist(order);
return ResponseEntity.ok(order.getId());
```

If transaction commit happens after return and fails, the returned ID does not guarantee the order was saved. In frameworks, transaction interceptors typically commit around the method call before the response is finalized in the standard flow, yet you must understand the exact request/service boundaries.

When designing APIs, treat creation as succeeded only when **the transaction has completed successfully**, or use an asynchronous processing model with explicit job status. An ID does not substitute for transaction outcome.

### 20.2. Trying to Edit an Entity After EntityManager Closes

```java
Customer customer = loadCustomer();
customer.rename("New name");
```

If `loadCustomer()` returned a detached entity because the context closed, the setter only edits the Java object. No automatic dirty checking occurs. A new transaction with a managed entity and controlled updates is needed.

### 20.3. Calling merge and Continuing to Edit the Detached Input

```java
Customer managed = em.merge(detached);

detached.rename("Last minute change");
// Editing detached is not editing managed.
```

To continue editing inside the transaction, use `managed.rename(...)`. Ignoring the return value from merge easily causes missing writes.

### 20.4. Reusing the Old Entity in Another Service After Rollback

An old object may contain:

- An ID for an uncommitted row.
- Modified fields that no longer match the database.
- Collections with added/removed elements.
- Changed association references.
- A stale version or invalid state.

Passing that object to another service and mechanically merging it can save the very data that was rolled back. Pass **IDs and business inputs** so the new service reloads state and decides cleanly.

### 20.5. Holding an EntityManager in a Singleton Across Multiple Requests

`EntityManager` and persistence contexts must not be used concurrently across threads arbitrarily. Creating an application-wide EM and sharing it easily causes stale state, race conditions, or tangled transactions.

Use `EntityManagerFactory` at application lifecycle scope; let the container/framework provide an EM per unit of work, or let the application create/close an EM within an appropriate scope.

### 20.6. Calling close While a Transaction Is Still Active

Do not rely on `close()` to decide committing/rolling back an active transaction. Rules vary by `RESOURCE_LOCAL`/JTA/provider and transaction state. The cleanest pattern is **commit or roll back first**, then close the application-managed EM in `finally`.

### 20.7. Confusing Rollback with Deleting an Entity

Rollback only cancels changes **within the rolled-back transaction**. It does not delete records committed in a previous transaction:

```text
TX #1:
  INSERT Customer#10
  COMMIT

TX #2:
  UPDATE Customer#10
  ROLLBACK

Customer#10 still exists with the data committed in TX #1.
```

### 20.8. Confusing "Same ID" with "Same Java Instance"

Two different contexts can load the same database identity into two different objects:

```java
Customer a = emA.find(Customer.class, 10L);
Customer b = emB.find(Customer.class, 10L);

System.out.println(a == b); // Usually false.
```

First-level cache only guarantees identity within a single persistence context. For detached entities, `equals/hashCode` must be designed carefully if the application uses entities in Sets/Maps or compares across requests.

---

## 21. Optimistic Locking, Versions, and Rollback

For entities with:

```java
@Version
private Long version;
```

the provider can detect when a transaction attempts to update an entity based on an outdated version.

Example:

```text
TX A reads Customer#10 version=2.
TX B reads Customer#10 version=2.

TX B:
  renames, commits -> version=3.

TX A:
  renames, flush/commit -> version conflict.
  May receive OptimisticLockException.
```

When encountering an optimistic locking conflict:

- The transaction may be marked rollback-only.
- Do not keep trying to commit the same unit of work.
- Roll back properly.
- Do not reuse the old managed graph as if it were synchronized.
- Load fresh state from the database and resolve the conflict per business rules.

`@Version` does not define persistence context scope. A long-lived context can still hold an old version and hit conflicts when writing.

### 21.1. Retries Are Not Endless Automatic Commit Loops

A safe retry needs:

- Confirmation that the previous transaction failed or outcome determination.
- Creating an appropriate new unit of work/context.
- Reloading state and verifying invariants.
- Reapplying a meaningful business request.
- Limiting retry attempts.
- Idempotency when creating data or executing external effects.

Especially for payments, emails, or external API calls, a database transaction does not automatically roll back actions in external systems. When coordination is needed, consider outbox/event-driven workflows rather than tying external actions directly to the belief that "rollback will undo everything".

---

## 22. Transaction-Scoped, Application-Managed, and Extended: Summary Table

| Scenario | Who Manages Context? | Does Commit End Context? | Post-Rollback Precautions | How Is It Closed? |
|---|---|---|---|---|
| Container-managed transaction-scoped | Container/JTA | Typically yes, with transaction | TX context ends; do not treat old objects as managed | Managed by container |
| Spring transaction-bound context (standard setup) | Spring transaction manager | Typically tied to TX; check OSIV/config | Do not hold old entities as proof of DB state | Managed by framework |
| Application-managed RESOURCE_LOCAL | Application creates EM | **No**, if EM stays open | Clean up context/state after rollback and reload carefully | `em.close()` after TX |
| Container-managed extended | Container, per stateful component | **No**, context can span TXs | Long context can hold unsuitable state after rollback | Container ends lifecycle |
| Context after `clear()` | Manager object remains | Not applicable; context stays open yet entities detach | Pending state can be lost from PC | Can keep using EM |
| Context after `close()` | Application-managed EM | Not a transaction operation | Cannot keep using old EM | Already closed |

**Note:** Spring OSIV can keep an EM open until the end of the request, outliving the service transaction. Container-managed and JTA setups have their own synchronization/propagation rules. Therefore, always identify the **actual context type**, not just the `@Transactional` annotation.

---

## 23. Summary Diagrams for the Three Operations

### 23.1. Commit

```text
new Customer()
      |
      | em.persist()
      v
  MANAGED
      |
      | flush/commit succeeds
      v
DB saves data
      |
      +-- TRANSACTION-SCOPED context ends
      |      -> Java entity becomes DETACHED
      |
      +-- APPLICATION-MANAGED EM still open
      |      -> Java entity can stay MANAGED
      |
      +-- EXTENDED context still alive
             -> Java entity can stay MANAGED
```

### 23.2. Rollback

```text
MANAGED entity in TX
      |
      | mutate fields, persist, remove, collection changes
      v
Java object graph modified
      |
      | flush may have emitted SQL
      |
      | tx.rollback()
      v
Database cancels uncommitted operations
      |
      +-- Java objects do not necessarily revert to pre-TX values
      +-- Generated ID may remain on object
      +-- Context/object state after rollback should not be assumed safe

How to proceed:
  end/clear context appropriately
        -> create new unit of work
        -> reload managed entity
        -> apply valid business input
```

### 23.3. Closing Context

```text
Application-managed EntityManager OPEN
      |
      +-- managed Customer#10
      +-- managed Order#20
      |
      | em.close()
      v
EntityManager CLOSED
      |
      +-- Customer#10 detached
      +-- Order#20 detached
      |
      +-- Does not auto-commit pending changes
      +-- Does not auto-DELETE committed rows
      +-- Cannot keep using closed EntityManager
```

---

## 24. Review Questions

1. What is the difference between managed state and database row existence?
2. Why is `id != null` not enough to prove an entity is managed?
3. Which state does `em.persist` move a new entity into?
4. When updating a managed entity without flushing yet, has the database necessarily received SQL?
5. How does `flush()` differ from `commit()`?
6. Why can a transaction whose `INSERT` already ran still roll back?
7. When commit succeeds, do entities always become detached?
8. With a transaction-scoped context, what happens when the transaction ends?
9. Why can an application-managed `EntityManager` keep entities managed after commit?
10. Does an extended persistence context stretch one database transaction across multiple requests?
11. When rolling back an UPDATE, why might the Java object still hold the new value?
12. When rolling back an INSERT using IDENTITY, why might a Java ID remain even though the database row does not exist?
13. After rolling back a REMOVE, should you use `persist` to "undo" on the same old object?
14. Does `em.close()` automatically commit or roll back an active transaction?
15. Why must you explicitly commit/roll back before closing?
16. How do `em.detach`, `em.clear`, and `em.close` differ in scope of impact?
17. If you `clear` before flushing, what can happen to managed entity field changes?
18. If you `flush` then `clear` inside a transaction, why can the executed SQL still be committed?
19. When a detached entity changes, does the provider automatically dirty-check it?
20. Does `merge(detached)` turn the `detached` object itself into managed?
21. When a context closes, why are already-loaded fields still readable while lazy collections may fail to load?
22. After rollback, what is the safest way to continue processing the same entity?
23. How does an optimistic lock exception usually require handling the transaction/context?
24. Why shouldn't a singleton `EntityManager` be shared across multiple HTTP requests?
25. If a database write rolled back yet an email was sent, why can't the transaction "undo" the email?

---

## 25. Principles to Apply in Real Projects

When designing a JPA service method, explicitly define:

1. **Management scope:** who creates the `EntityManager`/context and when does it end?
2. **Transaction boundary:** where does success commit and where do errors roll back?
3. **Inputs:** managed entity, ID, or DTO? Do not trust a client-provided detached graph as state to write wholesale.
4. **Lifecycle operations:** creating new needs `persist`, editing managed uses dirty checking, deleting managed uses `remove`, updating detached needs proper reload/merge workflows.
5. **After commit:** do entities need to stay managed? Are you holding objects outside the context or returning DTOs to clients?
6. **After rollback:** are old state discarded and contexts closed properly? Is retry designed explicitly?
7. **After close:** does code still access lazy associations or attempt calls on a closed `EntityManager`?
8. **Concurrency:** are `@Version`, unique/FK constraints, and conflict/idempotency policies in place?
9. **Observation:** inspect DB rows with a new context, SQL logs, and transaction outcomes; do not infer from one ID value or one log line.
10. **Recoverability:** are external side effects like emails/messages/payments managed separately from DB rollback?

### One-Sentence Summary

**Commit confirms the transaction; rollback cancels uncommitted database changes; closing the persistence context ends entity management.** These three operations affect the entity lifecycle in distinct ways and cannot substitute for one another. To understand an object accurately after an operation, always check both **its Java state in the persistence context** and **its committed state in the database**, along with the type of context in use.
