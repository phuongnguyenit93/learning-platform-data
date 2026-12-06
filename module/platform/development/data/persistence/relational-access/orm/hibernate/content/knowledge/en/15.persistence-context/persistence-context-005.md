# `contains`, `detach`, `clear`, and Scope of Impact in the Hibernate Persistence Context

In Hibernate ORM, a `Session` is not merely an object for sending SQL. It also contains a **persistence context**: a context that tracks managed entities, identifies them by primary key, detects changes needing synchronization, and coordinates write operations within a unit of work.

Three seemingly simple APIs have very different meanings:

- **`contains(entity)`:** asks whether a **specific Java object** belongs to the current persistence context.
- **`detach(entity)`:** removes **one entity** from the persistence context, along with associations configured with cascade DETACH per JPA/Hibernate rules.
- **`clear()`:** empties **the entire persistence context**; all managed entities become detached and unflushed operations may be discarded.

All three are operations **on the object-management context**, not direct ways to delete data, commit a transaction, or undo SQL. To use them safely, you must understand the boundaries between **Java memory**, **Hibernate's write action queue**, **JDBC transactions**, and **database state**.

This lesson explains each API, how they interact with dirty checking, lazy loading, proxies, cascades, caches, and transactions, while illustrating real-world mistakes when processing batches or passing entities across Sessions.

## 1. What Is a Persistence Context?

A persistence context is the set of entity instances managed by the ORM within a defined scope. With the native Hibernate API, it is typically tied to `org.hibernate.Session`. With the Jakarta Persistence API, it is accessed via `jakarta.persistence.EntityManager`.

When an entity is in the **managed** state, Hibernate can:

1. Identify the entity by entity type and identifier.
2. Guarantee Java identity consistency for the same entity key **within one persistence context**.
3. Track changes to persistent attributes.
4. Synchronize changes to the database at `flush`.
5. Manage associations, proxies, and lazy collections per mapping.
6. Schedule `INSERT`, `UPDATE`, `DELETE` and handle configured cascades.

Example:

```java
try (Session session = sessionFactory.openSession()) {
    Customer a = session.find(Customer.class, 42L);
    Customer b = session.find(Customer.class, 42L);

    System.out.println(a == b); // true if customer 42 exists
}
```

Two lookups by the same primary key within one persistence context usually return the same managed instance thanks to the identity map, without creating a new object per query.

Diagram:

```mermaid
flowchart LR
    App["Java Application"] --> S["Hibernate Session"]
    S --> PC["Persistence Context\nEntity identity map + managed state"]
    PC --> SQL["Flush / SQL execution"]
    SQL --> DB[("Database")]
```

**The persistence context is not the database.** It is a Java/ORM context holding information about entities loaded or created in the working session. Therefore:

- `detach` affects the relationship between an object and the persistence context.
- `clear` affects all managed state in the context.
- `flush` affects SQL statements needing execution to synchronize changes.
- `commit`/`rollback` are decided by the transaction.

Confusing these four actions is the root of many lost-update or stale-read bugs.

## 2. What States Can an Entity Be In?

To understand `contains`, `detach`, and `clear`, you must distinguish common lifecycle states:

| State | Meaning | Tracked by Hibernate for Dirty Checking in Current Session? |
|---|---|---|
| **Transient / new** | Object newly created with `new`, not yet persisted | No |
| **Managed / persistent** | Object belongs to the persistence context | Yes, per mapping and flush mode |
| **Detached** | Object was previously managed but no longer belongs to the context | No |
| **Removed** | Entity marked for deletion in the persistence context | Has dedicated remove/flush semantics; not treated as a normally updating entity |

Example:

```java
Customer customer = new Customer("CUS-001", "An");
// 1. Transient.

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    session.persist(customer);
    // 2. Managed in this Session.

    session.detach(customer);
    // 3. Detached; Java object still exists.

    tx.commit();
}
```

Important note: if `persist(customer)` is called and then `detach(customer)` **before Hibernate actually writes the INSERT**, the write operation may not happen as expected. With some identifier generation mechanisms, INSERT may have run early; with others, it may still sit in the action queue. **Do not use `detach` to guarantee "canceling an INSERT".** To control transaction outcomes, use transactions and rollback/commit properly.

`detach` and `clear` turn objects into detached **without deleting them from the Java heap**. Java variables still reference those objects; only the management relationship with the persistence context is lost.

## 3. Sample Entity Used Throughout This Lesson

Suppose an application manages customers:

```java
package com.example.crm;

import jakarta.persistence.*;
import java.util.Objects;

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
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "customer_code", nullable = false, length = 32)
    private String customerCode;

    @Column(name = "name", nullable = false, length = 150)
    private String name;

    @Version
    private long version;

    protected Customer() {}

    public Customer(String customerCode, String name) {
        this.customerCode = Objects.requireNonNull(customerCode);
        this.name = Objects.requireNonNull(name);
    }

    public Long getId() { return id; }
    public String getCustomerCode() { return customerCode; }
    public String getName() { return name; }

    public void rename(String newName) {
        this.name = Objects.requireNonNull(newName);
    }
}
```

Hibernate can map this class to the table:

```sql
create table customers (
    id bigint primary key,
    customer_code varchar(32) not null,
    name varchar(150) not null,
    version bigint not null,
    constraint uk_customer_code unique (customer_code)
);
```

This is illustrative DDL only; `@GeneratedValue(SEQUENCE)` requires a sequence or generator configured appropriately for Hibernate/dialect. Sequence name and creation SQL are not fixed across all DBMSs.

In the following examples, assume the database already has a Customer with ID 42. When running real code, set up data beforehand.

## 4. What Question Does `contains(entity)` Answer?

`EntityManager.contains(Object entity)` and `Session.contains(Object entity)` check whether an entity object is currently managed **by the persistence context of the target instance**.

```java
try (Session session = sessionFactory.openSession()) {
    Customer managed = session.find(Customer.class, 42L);

    System.out.println(session.contains(managed)); // true
}
```

The easiest mistake: `contains` **does not check whether the database has a row with that ID**. It checks whether **the exact Java instance passed in** belongs to the current context.

Suppose:

```java
Customer detached;

try (Session first = sessionFactory.openSession()) {
    detached = first.find(Customer.class, 42L);
}

try (Session second = sessionFactory.openSession()) {
    Customer managed = second.find(Customer.class, 42L);

    System.out.println(second.contains(managed));  // true
    System.out.println(second.contains(detached)); // false

    System.out.println(
        managed.getId().equals(detached.getId())
    ); // true
}
```

Both have ID 42, yet only `managed` belongs to `second`'s context. `contains(detached)` returns false because the argument is a **different instance** created/loaded in the earlier Session.

### Typical Scenarios

| Object Passed In | `session.contains(object)` | Reason |
|---|---|---|
| Entity just loaded by `find` in same Session | Typically `true` | Entity is managed |
| Entity newly created with `new`, not persisted | `false` | Transient |
| Entity just `persist`ed in Session | `true` once managed | INSERT may not have run yet |
| Entity just `detach`ed | `false` | Out of context |
| Entity loaded from another Session | `false` | Different context |
| Entity returned from `merge` | `true` | Merge result is a managed instance |
| Detached input to `merge` | `false` | Input does not itself become managed |
| Entity after `clear()` | `false` | Context was emptied |
| Entity `remove`d then checked with `contains` | Not treated as normally managed; JPA semantics return `false` for removed entities | In removed state |

The object passed in must be a valid mapped entity. For non-entity objects, implementations may throw `IllegalArgumentException` per API contract; do not use `contains` as a general-purpose check for "is this a POJO?".

### `contains` Does Not Check Whether the Entity Still Exists in the Database

```java
Customer ref = session.getReference(Customer.class, 999999L);
boolean managed = session.contains(ref);
```

`getReference` can return a proxy/reference without immediately querying the database. In that case `contains` may truthfully report that the reference belongs to the context, yet **does not prove row 999999 exists**. A not-found error can surface when Hibernate needs to initialize the proxy.

To check whether a row exists, use an existence/find/query strategy matching your contract and transaction, not `contains`.

## 5. `contains` Is a "Membership Check", Not a Dirty Check

An entity can be managed with no changes:

```java
Customer customer = session.find(Customer.class, 42L);

boolean managed = session.contains(customer); // true
// No attributes modified yet.
```

Another entity can be managed and already modified:

```java
customer.rename("Nguyen An Updated");

boolean managed = session.contains(customer); // still true
```

`contains` does not tell you whether the entity is "dirty". It does not replace:

- Hibernate dirty checking at flush.
- `@Version` for optimistic locking.
- Queries verifying persisted data.
- APIs checking transaction state.

Likewise, `contains(customer) == true` **does not guarantee an UPDATE has run**. Managed state and flushed SQL happen at two different times.

```text
Managed object, no changes    → contains == true
Managed object, dirty changes → contains == true
Detached object, has ID       → contains == false
Transient object, no ID       → contains == false
```

If business logic only needs to know "does this entity already have a primary key?", inspect `getId()` per the identifier generator's contract; however, `getId() != null` still does not prove the object is managed or the row is committed.

## 6. What Does `detach(entity)` Affect?

`detach(entity)` removes the specified entity from the persistence context. In Hibernate, `Session.evict(entity)` is the native API with a closely corresponding goal of evicting one instance.

```java
Customer customer = session.find(Customer.class, 42L);

System.out.println(session.contains(customer)); // true

session.detach(customer);

System.out.println(session.contains(customer)); // false
```

After detaching:

- Java variable `customer` still points to the object.
- Already-initialized scalar fields can still be read normally.
- The entity is no longer tracked by Hibernate for dirty changes in this Session.
- Modifying the detached object **is not auto-flushed** like modifying a managed entity.
- Uninitialized lazy associations may become inaccessible without an appropriate active Session.
- The object can be used as a detached snapshot, DTO-like carrier, or controlled input to `merge`.

**Detach is not DELETE.** The record remains in the database unless another write operation deleted it or a transaction executes a delete.

### Example: Changes After Detach Are Not Automatically Saved

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    Customer customer = session.find(Customer.class, 42L);
    session.detach(customer);

    customer.rename("Name only changed in Java");

    tx.commit(); // Does not auto-UPDATE name because customer is detached.
}
```

Without another operation causing an UPDATE, the `rename` change on the detached instance is not processed by the Session's dirty checking. Opening another Session and reloading will show previously committed data, not the new name existing only in the detached object.

### Detach Does Not Create a Copy

```java
Customer a = session.find(Customer.class, 42L);
Customer b = a;

session.detach(a);

System.out.println(a == b); // true
```

`detach` does not copy the object. `a` and `b` remain the exact same Java reference; only Hibernate's management changes.

## 7. Flush Before Detach and Operation Ordering

In practice, the sequence **modify → flush → detach** is completely different from **modify → detach → flush**.

### Case A: Modify, Flush, Then Detach

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        Customer customer = session.find(Customer.class, 42L);
        customer.rename("Flushed name");

        session.flush();
        session.detach(customer);

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
```

`flush()` causes Hibernate to synchronize managed state changes to the database within the current transaction. By the time detach happens, intended changes have already been processed through flush (assuming flush succeeded). `commit()` ultimately decides whether the transaction is confirmed.

**Flush does not mean commit.** If an exception or rollback happens after flush, the SQL just executed can still be rolled back by the database.

### Case B: Modify, Detach, Then Flush

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    Customer customer = session.find(Customer.class, 42L);
    customer.rename("Unflushed name");

    session.detach(customer);
    session.flush();
    tx.commit();
}
```

The dirty `name` change on the already-detached entity **is no longer under the context's entity state synchronization mechanism**. Therefore, do not expect a SQL UPDATE for `name`. In some scenarios with already-queued actions or SQL executed earlier, results depend on lifecycle and flush timing; do not use detach as a rollback.

### How to Remember

```mermaid
flowchart TD
    A["Managed entity"] --> B["Modify attributes"]
    B --> C{"Next action?"}
    C -->|flush succeeds| D["SQL UPDATE executed in transaction"]
    D --> E["detach"]
    E --> F["commit or rollback determines final data"]
    C -->|detach before flush| G["Hibernate stops tracking entity"]
    G --> H["Unsynchronized edits may be discarded"]
```

If changes must be saved, the safe approach is to **complete the unit of work and commit** per transaction boundaries; do not use detach as a "save entity" tool. If you want to undo a transaction that already executed SQL, use `rollback`, not `detach`.

## 8. Does Detach Affect Related Entities?

This is one of the most important points about `detach`. An entity graph can have many associations:

```text
Customer (managed)
  |
  +-- Profile (managed?)
  |
  +-- Orders (collection)
        |
        +-- OrderLine (managed?)
```

Detaching the root entity **does not by default mean every object in the graph becomes detached**. Jakarta Persistence supports `DETACH` cascading; native Hibernate also has corresponding cascade behavior per mapping.

Example:

```java
@Entity
class Customer {

    @Id
    private Long id;

    @OneToOne(
        mappedBy = "customer",
        cascade = CascadeType.DETACH
    )
    private CustomerProfile profile;
}
```

When calling:

```java
session.detach(customer);
```

detach can cascade to `profile` per configuration. `CascadeType.ALL` also includes `DETACH`. If an association lacks `DETACH` or `ALL`, **do not assume** a related managed entity automatically becomes detached as well.

### Example of Two Entities with Different Context Membership

Suppose both parent and child were loaded and managed:

```java
Customer customer = session.find(Customer.class, 42L);
CustomerProfile profile = session.find(CustomerProfile.class, 100L);

session.detach(customer);

// If mapping does not cascade DETACH to profile:
session.contains(customer); // false
session.contains(profile);  // may still be true
```

The key is that **a detach command targets the object and specific cascade mappings**, not "every object ever accessed via the parent" in a Java graph sense.

### Cascade DETACH and Lazy Associations

Cascade DETACH can interact with initialized or uninitialized proxies/collections. Do not treat it as the sole or absolute way to "freeze all related objects". If the requirement is a stable snapshot, actively load/project needed fields into a DTO and then end the Session.

### Do Not Use `CascadeType.ALL` Reflexively

`CascadeType.ALL` includes not only DETACH, but also `PERSIST`, `MERGE`, `REMOVE`, and `REFRESH`. If you only want to propagate detach without deleting children when deleting the parent, design selective cascades according to business lifecycles.

## 9. `clear()` Affects the Entire Persistence Context

`clear()` removes **all managed entities** from the corresponding Session/EntityManager's persistence context.

```java
try (Session session = sessionFactory.openSession()) {
    Customer first = session.find(Customer.class, 42L);
    Customer second = session.find(Customer.class, 43L);

    System.out.println(session.contains(first));  // true
    System.out.println(session.contains(second)); // true

    session.clear();

    System.out.println(session.contains(first));  // false
    System.out.println(session.contains(second)); // false
}
```

Contrast with single detach:

```text
Before:
Persistence Context:
  Customer#42 → managed A
  Customer#43 → managed B
  Order#100   → managed C

detach(Customer#42):
Persistence Context:
  Customer#43 → managed B
  Order#100   → managed C

clear():
Persistence Context:
  (empty)
```

After `clear()`, the Session **remains open** and can continue being used to load other entities. `clear()` is not equivalent to `close()`.

### What Does `clear()` Not Do?

It does not:

- Delete all database rows.
- Commit the transaction.
- Roll back the transaction.
- Close the JDBC connection per contract.
- Automatically create a new Session.
- Immediately delete Java objects from memory if application variables still hold references.
- Clear the entire second-level cache or query cache belonging to `SessionFactory`.
- Directly affect the persistence context of another Session.

In short, `clear()` is scoped to **one specific persistence context**, with no system-wide effect.

## 10. `clear()` and Unflushed Changes

The most critical warning when using `clear()`: **unflushed changes may be lost from the ORM synchronization plan**.

Example:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    Customer customer = session.find(Customer.class, 42L);
    customer.rename("Name discarded before flush");

    session.clear();
    tx.commit();
}
```

In this example, the rename occurred only on the managed entity before `clear`. Once the context is emptied, Hibernate no longer tracks that entity to generate an UPDATE at commit. The intended `rename` result may **not be saved**.

Therefore, the standard rule in batch processing is:

```java
session.flush();
session.clear();
```

This order **must not be reversed** if managed state changes are awaiting synchronization.

### `flush(); clear();` Is Still Not Commit

```text
UPDATE sent by JDBC within transaction
       ↓
session.clear()
       ↓
Transaction still uncommitted
       ↓
commit → data succeeds
rollback → UPDATE undone by DB
```

If the transaction rolls back afterward, flushing before clearing **does not save the data**. When the goal is "persisted", verify successful commit.

### Write Operations Already Executed Earlier

Certain actions can make Hibernate send SQL earlier than transaction end: auto-flush before a query, explicit `flush()`, or INSERTs needed for IDs under certain generators. `clear()` **does not recall SQL already executed** in the transaction nor reverse committed data. It only empties the context/manages unexecuted actions per Hibernate semantics.

Hence: do not use `clear()` as an "undo" for write operations. Use transaction rollback and design appropriate idempotency/compensation if data has already committed.

## 11. `detach` vs. `clear`: Direct Comparison

| Question | `detach(entity)` | `clear()` |
|---|---|---|
| Scope | One entity and appropriate cascade DETACH associations | Entire context |
| Requires passing an object? | Yes | No |
| After command, does object stay in Java? | Yes | Yes |
| Is SQL DELETE sent by the command? | No | No |
| Is entity still auto dirty-checked? | No | No |
| Other managed entities? | May remain managed | No longer managed |
| Session still open? | Yes | Yes |
| Transaction still active? | May still be active | May still be active |
| Unflushed changes on detached target | Cannot be relied upon to be written | Cannot be relied upon to be written |
| Clears global L2 cache? | No | No |
| Used in batching to shrink context? | Yes, selectively | Often convenient between batches |

A common choice: need to stop tracking **one large entity** while keeping other entities in context, use `detach`. Need to release managed entities en masse between processing batches, use `flush(); clear()`.

## 12. `clear()` Differs from `close()`

`clear()` and `close()` both affect managed entities, yet they serve different purposes:

| Operation | Persistence Context | Ability to Keep Using Session |
|---|---|---|
| `session.clear()` | Emptied | Session remains open, reusable |
| `session.close()` | Session ends; no longer manages entities as before | Do not use closed Session for queries/writes |
| `session.detach(entity)` | Only detached entity (and applicable cascades) | Session continues managing other entities |

Example:

```java
try (Session session = sessionFactory.openSession()) {
    Customer a = session.find(Customer.class, 42L);

    session.clear();

    Customer b = session.find(Customer.class, 42L);

    System.out.println(a == b); // typically false
    System.out.println(session.contains(a)); // false
    System.out.println(session.contains(b)); // true
}
```

After `clear`, `a` still exists but is detached. The next `find` may create a **different managed instance** for the same database row.

Do not call `close` and expect `session.find(...)` to keep working. When using try-with-resources, `close` is invoked automatically at the end of the block.

### Closing the Session Does Not Replace Transaction Management

If you manually open a transaction, you must explicitly commit or roll back before closing the Session. Do not rely on closing the Session as an implicit commit. With Spring/Jakarta EE, the framework typically manages transaction and resource boundaries; follow the framework's contract.

## 13. `detach` Differs from `remove`

API names can confuse beginners:

```java
session.detach(customer);
```

means **Hibernate stops managing the customer object**.

Whereas:

```java
session.remove(customer);
```

means **marking the entity for deletion from the database**, and SQL DELETE can be executed at flush per lifecycle/constraints/cascades.

Comparison:

| Operation | Effect on DB Row |
|---|---|
| `detach(customer)` | Does not request deleting the row |
| `clear()` | Does not request deleting rows |
| `remove(customer)` | Requests deleting the entity per persistence lifecycle |
| `delete from Customer` via HQL | Bulk database mutation, different semantics from entity remove |
| SQL `DELETE` via JDBC | Deletes directly in the DB |

In particular, marking an entity removed and then calling detach/clear before flush can affect whether DELETE gets sent. Do not rely on context management commands to cancel deletion or roll back. Establish transaction semantics and verify commit outcomes.

## 14. `detach` Differs from `refresh`

`refresh(managedEntity)` asks Hibernate to refresh a managed entity's state from the database, subject to transaction isolation and mapping.

```java
Customer customer = session.find(Customer.class, 42L);

// Another process might update the row with the same ID...
session.refresh(customer);
```

`detach(customer)` does the opposite: **does not refresh data**, instead stops managing.

| API | Goal |
|---|---|
| `refresh` | Sync managed entity's state from database |
| `detach` | Stop tracking one entity |
| `clear` | Stop tracking all managed entities |
| `flush` | Push changes from context to SQL within transaction |

Under transaction isolation holding a stable snapshot, `refresh` will not necessarily see commits from other transactions immediately; inspect DBMS/isolation. Nor is it a substitute for optimistic locking handling.

## 15. `detach` and `merge`: The Passed Object Does Not Become Managed Itself

After detaching, the application can mutate the object:

```java
Customer detached = session.find(Customer.class, 42L);
session.detach(detached);

detached.rename("Name edited outside context");
```

To apply state into a new persistence context, JPA/Hibernate provides `merge`:

```java
try (Session another = sessionFactory.openSession()) {
    Transaction tx = another.beginTransaction();

    try {
        Customer managedCopy = another.merge(detached);

        System.out.println(another.contains(detached));   // false
        System.out.println(another.contains(managedCopy)); // true

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
```

**`merge` copies state into a managed instance and returns that managed instance.** The detached object passed in **is not itself reattached**.

You can observe:

```java
managedCopy == detached // typically false
```

Even when both objects have the same `id`.

### Risk When Merging a Stale Snapshot

Suppose Session A loads customer; then Session B edits data and commits. If the detached snapshot from A is passed into `merge` without control, stale fields may be copied over the managed entity. `@Version` can detect optimistic locking conflicts where applicable, yet `merge` **is not a mechanism for automatically resolving business conflicts**.

For simple update operations, it is usually better to pass a DTO containing the ID and fields allowed to change, then in the new transaction `find` the managed entity and update just those fields.

## 16. First-Level Cache: State Before and After `clear`

Within the same Session, before clear:

```java
Customer first = session.find(Customer.class, 42L);
Customer again = session.find(Customer.class, 42L);

System.out.println(first == again); // true
```

After clear:

```java
session.clear();

Customer reloaded = session.find(Customer.class, 42L);

System.out.println(first == reloaded); // typically false
System.out.println(
    first.getId().equals(reloaded.getId())
); // true if same persistent row
```

`clear` clears the earlier identity map in the Session. Entity `first` is not destroyed in Java, so two objects can have the same ID while only `reloaded` is managed.

This is especially important if code retains entities in:

- `HashSet` / `HashMap`.
- DTO or view model collections.
- Service fields outside Session scope.
- Thread-locals or custom application caches.
- Object graphs passed across transactions.

`clear` does not update Java references stored in those places. If the application holds too many references, clear **does not guarantee heap memory drops immediately**; GC only reclaims unreachable objects.

## 17. Clear Does Not Clear the Second-Level Cache

Hibernate can use a `SessionFactory`-level second-level cache (L2) alongside Session-level persistence contexts.

```mermaid
flowchart TD
    SF["SessionFactory"] --> L2["Second-level cache (if enabled)"]
    SF --> A["Session A / L1"]
    SF --> B["Session B / L1"]
    A --> DB[("Database")]
    B --> DB
    L2 --> A
    L2 --> B
```

`session.clear()` only empties **that Session's L1 / persistence context**. It does not implicitly evict entity state in the L2 cache or query cache.

Example:

```java
Customer first = session.find(Customer.class, 42L);
session.clear();
Customer second = session.find(Customer.class, 42L);
```

The second find may require no SQL if the L2 cache holds valid data. However, `first` and `second` can still be **two different Java objects**; the L2 cache does not turn two objects into the same reference.

If you need to invalidate the L2 cache, Hibernate has dedicated cache management APIs, e.g., via `SessionFactory.getCache()` or `EntityManagerFactory.getCache()` with a specified eviction scope. **Do not use `clear()` to fix system-wide stale cache issues.**

## 18. Lazy Loading After `detach` or `clear`

An entity can hold a lazy association:

```java
@Entity
class Customer {
    @Id
    private Long id;

    @OneToMany(
        mappedBy = "customer",
        fetch = FetchType.LAZY
    )
    private List<PurchaseOrder> orders;
}
```

Suppose `orders` is not initialized yet:

```java
Customer customer = session.find(Customer.class, 42L);

session.detach(customer);

int size = customer.getOrders().size();
```

After detach, Hibernate may no longer have a Session attached to the lazy collection to fetch data, so the call can throw `LazyInitializationException`.

Similarly:

```java
session.clear();
customer.getOrders().size(); // May fail if collection is uninitialized.
```

### What If Lazy Data Was Already Loaded Before Detach?

```java
Customer customer = session.find(Customer.class, 42L);
customer.getOrders().size(); // Initializes collection inside Session.

session.detach(customer);
int size = customer.getOrders().size();
```

A **fully initialized** collection can usually still be traversed as existing Java data, yet uninitialized associations inside individual elements can still fail. And changes to a detached collection are not automatically flushed by Hibernate.

### Proper Service-Layer Pattern

If data needs to leave the transaction, a DTO is usually better:

```java
public record CustomerSummary(
    Long customerId,
    String name,
    long orderCount
) {}
```

Query/project all required data **within the transaction**, then return a Session-independent DTO. Do not enable `hibernate.enable_lazy_load_no_trans` as a default workaround for missing fetch plans; loading outside transactions carries performance and consistency risks.

### Do Not Load the Entire Graph Just to Detach

If the goal is reducing memory or closing the context, intentionally pick suitable DTOs/projections and fetch plans. Initializing every association before detaching can trigger N+1 queries and load excessive unnecessary data.

## 19. Hibernate Proxies and `contains`

`getReference` can create a lazy reference:

```java
Customer reference =
    session.getReference(Customer.class, 42L);
```

In proxy-using mappings, the reference can be managed by the Session even while some attributes remain unloaded.

```java
boolean managed = session.contains(reference);
```

This means something different from `Hibernate.isInitialized(reference)` (Hibernate API to check initialization state).

```text
contains(reference)        → belongs to current context?
isInitialized(reference)   → has proxy/association loaded data yet?
```

After `detach(reference)`, the reference is no longer managed. If uninitialized and code accesses a field needing the database, it can receive `LazyInitializationException`.

`getReference` also does not prove the row exists immediately; if the ID does not exist, an error may arise when the reference is initialized.

**Do not treat `contains`, `getReference`, and initialization checks as three equivalent data-existence checks.**

## 20. Scope of `clear`: One Session, Not Every Session

Two different Sessions have independent persistence contexts:

```java
try (
    Session s1 = sessionFactory.openSession();
    Session s2 = sessionFactory.openSession()
) {
    Customer a = s1.find(Customer.class, 42L);
    Customer b = s2.find(Customer.class, 42L);

    s1.clear();

    System.out.println(s1.contains(a)); // false
    System.out.println(s2.contains(b)); // true
}
```

`s1`'s `clear` does not detach `s2`'s managed entity. Nor does it abort `s2`'s transaction or wipe the shared L2 cache.

### The Same Applies in Spring

With Spring `@Transactional` and an injected `EntityManager`, the persistence context can actually be bound to the active framework-managed transaction. Calling `entityManager.clear()` inside one service **affects all managed entities in that persistence context**, not just entities loaded by that service method itself.

Example within the same transaction:

```java
@Transactional
public void process() {
    Customer customer = entityManager.find(Customer.class, 42L);

    // Another repository/service is also using the same
    // transaction-bound EntityManager.

    entityManager.clear();

    // customer is now detached.
}
```

Do not call `clear` inside a shared repository helper without documenting its contract. A caller may have modified another unflushed entity; the helper would unintentionally discard those changes from the context.

### Extended Persistence Context

Jakarta Persistence also has an **extended persistence context** in some application models. A persistence context can live across multiple transactions. In that case, `clear` still means **detach every managed entity in that context**, yet its impact can reach far beyond one short transaction. That is all the more reason to avoid unintended clears.

## 21. Using `flush(); clear();` When Processing Large Batches

A Session holding tens of thousands of managed entities can consume memory for:

- Entity instances.
- Loaded-state snapshots.
- Identity map.
- Lazy collections/proxies.
- Pending actions and change-tracking structures.

A common pattern for batch inserts:

```java
int batchSize = 50;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        for (int i = 1; i <= 10_000; i++) {
            ActivityLog log = new ActivityLog(
                "EVENT-" + i
            );

            session.persist(log);

            if (i % batchSize == 0) {
                session.flush();
                session.clear();
            }
        }

        // Sync remainder if count is not evenly divisible.
        session.flush();

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

Assume `ActivityLog` is a valid entity with a constructor accepting an event code and an appropriate identifier generator. The example uses the intended pattern: every 50 entities, execute pending SQL and release managed state from the persistence context.

### Why Must the Order Be Flush Then Clear?

```text
persist(entity #1 ... #50)
    ↓
flush() → SQL sent to DB in transaction
    ↓
clear() → release managed tracking
    ↓
persist(entity #51 ... #100)
```

If reversed to:

```java
session.clear();
session.flush();
```

unsynchronized inserts/updates/deletes can be dropped, leading to missing data.

### Flush/Clear Does Not Automatically Enable JDBC Batching

To have Hibernate group multiple INSERT/UPDATEs into JDBC batches, configure batching appropriately, for example:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

However, some identifier strategies like `GenerationType.IDENTITY` can limit Hibernate's batch insert ability because generated keys are needed on insert. Flush/clear remains useful for managing the persistence context, yet **does not guarantee JDBC batching is active**.

### One Very Large Transaction Still Carries Costs

With 10,000 inserts in one transaction, flushing repeatedly still keeps the database transaction open until the final commit. Locks, logs/undo, and transaction duration can grow large. When business rules allow independent commit batches, split into multiple transactions; that changes atomicity and requires retries/idempotency. That is a separate transaction decision, not solved by `clear` alone.

## 22. Batch Updates and Detached References Across Batches

Suppose updating 1,000 customers:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        for (int i = 0; i < customerIds.size(); i++) {
            Long id = customerIds.get(i);
            Customer customer = session.find(Customer.class, id);

            if (customer != null) {
                customer.rename("Processed");
            }

            if ((i + 1) % 50 == 0) {
                session.flush();
                session.clear();
            }
        }

        session.flush();
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
```

After each clear:

- Entities loaded in prior iterations become detached.
- Old Java variables keep their references but are no longer managed.
- If the same ID is needed later, another `find` can create a new managed instance.
- Edits after clear on old objects are not automatically persisted.

**Important condition:** loops must not keep a graph with an old managed parent and continue attaching new children via a detached association without handling identity/cascades properly. You may need to look up a managed reference again or design batching by ID/DTO.

### Example Bug After Clear

```java
Customer customer = session.find(Customer.class, 42L);
session.flush();
session.clear();

customer.rename("Change after clear");

// session.commit() does not auto-UPDATE detached customer.
```

If further edits are needed, reload a managed Customer by ID or use `merge` with understanding of state copying:

```java
Customer managedAgain =
    session.find(Customer.class, customer.getId());

managedAgain.rename("Tracked change");
```

Do not assume the `customer` variable becomes managed again just because you called `session.find` with the same ID; the newly returned object must be used to continue operating.

## 23. Scope of `detach` in Batches When You Do Not Want to Clear Everything

Sometimes an application wants to keep certain entities continuously managed while releasing only finished items.

For example, keeping `BatchJob` managed to record progress status, while `ActivityLog` items just need saving and releasing:

```java
BatchJob job = session.find(BatchJob.class, jobId);

for (ActivityLog item : items) {
    session.persist(item);
    session.flush();
    session.detach(item);
}

job.markCompleted();
session.flush();
```

This example is illustrative; `BatchJob`, `ActivityLog`, and the transaction must be defined in the application. `detach(item)` targets just `item` and does not detach `job` unless cascade mappings cause otherwise. However, calling `flush` per item can cause many round trips, so production code usually groups operations into batches; measure performance instead of copying this pattern verbatim.

If you need to keep managing a fixed graph while trimming entity instances, selective detach can fit better than clear. You must understand cascade DETACH, remaining managed associations, and lifecycle constraints.

### When to Use `clear` Instead of `detach`?

When all data in a batch is finished and no managed entities need to be retained between batches, `clear` is usually simpler. When wanting to keep certain entities in the context, targeted `detach` offers finer scope control.

## 24. Bulk HQL/JPQL and the Need for `clear`

Another source of stale state is **bulk updates**:

```java
Customer customer = session.find(Customer.class, 42L);

int updated = session.createMutationQuery("""
    update Customer c
    set c.name = :newName
    where c.id = :id
    """)
    .setParameter("newName", "New name from bulk")
    .setParameter("id", 42L)
    .executeUpdate();
```

Bulk HQL DML typically executes as a database mutation, **not updating individual managed objects in the persistence context via dirty checking**. Hence after a bulk update, `customer.getName()` may still hold the old name.

An intentional way to handle this:

```java
session.flush(); // Sync other managed changes before bulk.
int updated = session.createMutationQuery("""
    update Customer c
    set c.name = :newName
    where c.id = :id
    """)
    .setParameter("newName", "New name from bulk")
    .setParameter("id", 42L)
    .executeUpdate();

session.clear();

Customer reloaded = session.find(Customer.class, 42L);
```

**Ordering must be designed properly**: flush before bulk if there are managed changes not to lose; clear after bulk so stale managed entities are not retained. `clear` affects the entire context and detaches other objects too; do not use it inside a repository method unbeknownst to the caller.

Another option is `refresh` on a specific entity, though with many bulk-updated entities, clearing or separating units of work can be simpler.

### Bulk DML and Optimistic Locking

Bulk mutations may not apply version checking the same way as per-managed-entity updates. If business logic requires concurrency protection via `@Version`, inspect the actual SQL executed and how version is updated; do not rely solely on `clear` to solve consistency.

## 25. Native SQL and JDBC Outside Hibernate

Suppose the Session is managing Customer#42:

```java
Customer customer = session.find(Customer.class, 42L);
```

A direct SQL statement, either in the same transaction or another, updates that row:

```sql
update customers
set name = 'Name from JDBC'
where id = 42;
```

The `customer` object in the persistence context does not automatically update all fields just because the database changed. Hibernate does not "listen" to every SQL statement on every connection and mutate every managed object in real time.

If after direct SQL you want to load the new state in the Session:

```java
session.clear();

Customer refreshed = session.find(Customer.class, 42L);
```

or refresh an appropriate managed entity:

```java
session.refresh(customer);
```

However, observed results still depend on transaction isolation and whether the modifying SQL committed. If the SQL ran on another connection whose transaction has not committed, the current Session may not see it per isolation level.

### Do Not Use Clear to Fix System-Wide Caches

If data was modified outside Hibernate, the second-level cache can be stale. `session.clear()` only drops the first-level context; subsequent queries may pull data from the L2 cache depending on configuration. When needed, design appropriate L2 invalidation/eviction and coordinate transactions.

## 26. Session Dirty Checking and the Impact of `clear`

Hibernate detects changes on managed entities via snapshot comparison, bytecode enhancement, or mechanisms compatible with the mapping. When `clear` is called:

- Managed instances are no longer checked in this context.
- Associated loaded-state snapshots/identity map are released from the context.
- Java-only updates not yet flushed are no longer scheduled for Hibernate to perform automatically.
- SQL already sent to the database is not rolled back just by clearing.

This explains why `clear` is both an essential memory-control tool and a dangerous API when misplaced.

### Example of "Changes Not Saved" Despite Transaction Commit

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    Customer c = session.find(Customer.class, 42L);
    c.rename("A");

    session.clear();

    // Transaction can commit, yet c.rename("A")
    // before clear is not guaranteed to sync to the DB.
    tx.commit();
}
```

Do not use "the transaction committed successfully" as proof that all prior Java changes were persisted if code called detach/clear in between.

## 27. Flush Mode and Differences When Queries Auto-Trigger Flush

Hibernate has flush modes such as `AUTO`, `COMMIT`, `MANUAL`, and others depending on API/version. They govern when Hibernate auto-flushes before queries/commits and related operations.

For example, `AUTO` can flush before a query if needed to ensure the query sees synchronized state. Thus:

```java
customer.rename("Name A");
runSomeQuery(session);
session.detach(customer);
```

does not necessarily mean "rename was never written" — because the query may have caused Hibernate to flush before detach, depending on flush mode and query spaces.

**Lesson:** Do not deduce the effect of `detach` or `clear` solely from where they appear in code while ignoring earlier flushes. Observe actual SQL, understand flush mode, and track transaction boundaries.

If you need to guarantee a change was sent as SQL before detach/clear, call `flush` explicitly inside an appropriate transaction. If you need to undo SQL, roll back the transaction; do not rely on context management.

## 28. `contains` in Spring Data JPA and the Service Layer

In Spring Data JPA, repository methods typically interact with an `EntityManager` managed by the framework. You can fetch an entity via a repository and check:

```java
@Service
public class CustomerService {

    @PersistenceContext
    private EntityManager entityManager;

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public boolean isCurrentlyManaged(Long id) {
        Customer customer = repository.findById(id)
            .orElseThrow();

        return entityManager.contains(customer);
    }
}
```

The illustrative code assumes repository and dependency injection are configured. Within the same transaction/persistence context, the newly loaded entity can be managed. However:

- Omitting a transaction can cause repository methods to open/close separate contexts depending on configuration.
- Spring Open Session in View can extend the context across web rendering; do not rely on that to fix transaction logic.
- `readOnly = true` affects optimization/flush semantics per integration; do not use it in place of authorization or data validation.
- If the result is a projection/DTO instead of a JPA entity, `contains` does not apply as expected.

### Calling `entityManager.clear()` in a Service Can Affect the Caller

If methods A and B participate in the same transaction:

```java
@Transactional
public void checkout() {
    Order order = entityManager.find(Order.class, orderId);
    order.markPaid();

    inventoryRepository.doSomethingThatCallsClear();

    // order may now be detached; markPaid may be lost
    // if not flushed before clear.
}
```

This is why helpers/repositories must not call `clear` "silently". An API that alters a transaction's persistence context must have an explicit contract, especially when code is reused.

## 29. When Should You Avoid `detach`/`clear` Altogether?

In a small transaction handling only a few entities, Hibernate manages the persistence context quite efficiently on its own. Adding extra detach/clear calls can make code harder to understand:

- Having to reload just-detached entities.
- Having to juggle managed vs. detached references.
- Potentially losing dirty changes.
- Potentially issuing new SQL from losing first-level cache hits.
- Potentially hitting lazy loading errors in unexpected places.
- Cascade/association graphs becoming complicated.
- Bulk code becoming hard to reason about when some objects stay managed and others are detached.

Therefore, **do not `clear` after every `find`** or `detach` after every read just to "keep Hibernate clean". Use them when there is a specific reason like batch processing, avoiding stale state after bulk DML, or intentionally bounding entity tracking.

If you only need a few columns for an API response, a DTO projection is usually better than loading an entity and detaching it right away.

## 30. `StatelessSession` Has No Persistence Context in the Standard Sense

Hibernate has a `StatelessSession` API for specialized direct/high-throughput use cases. It does not operate like a stateful `Session` with a first-level identity map, automatic dirty checking, and standard lifecycle/cascade semantics.

This means `contains`, `detach`, and `clear` — understood in the context of a stateful persistence context — **should not be carried over unchanged to `StatelessSession`**. With stateless operations, the application must be explicitly aware of reads/writes and lifecycle/cache/cascade limits per Hibernate version.

If the goal is very large import/export, consider `StatelessSession`, JDBC batching, bulk SQL, or streaming/projections. Those are distinct architectural choices, not "`clear` automatically turns a Session stateless".

## 31. Test Suite Illustrating `contains`, `detach`, and `clear`

The following snippets are JUnit 5 integration test ideas; assume `SessionFactory`, Customer#42 data, and test isolation are already set up.

### 31.1. `contains` Checks Instance Membership, Not ID

```java
@Test
void containsChecksInstanceMembership() {
    Customer detached;

    try (Session first = sessionFactory.openSession()) {
        detached = first.find(Customer.class, 42L);
    }

    try (Session second = sessionFactory.openSession()) {
        Customer managed = second.find(Customer.class, 42L);

        assertTrue(second.contains(managed));
        assertFalse(second.contains(detached));
        assertEquals(managed.getId(), detached.getId());
    }
}
```

Assertion point: the same identifier does not make a detached object from another Session managed.

### 31.2. `detach` Stops Dirty Checking

```java
@Test
void detachedChangesAreNotAutomaticallyFlushed() {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        Customer customer = session.find(Customer.class, 42L);
        String oldName = customer.getName();

        session.detach(customer);
        assertFalse(session.contains(customer));

        customer.rename("Name only in memory");
        session.flush();
        tx.commit();

        try (Session verify = sessionFactory.openSession()) {
            Customer reloaded = verify.find(Customer.class, 42L);
            assertEquals(oldName, reloaded.getName());
        }
    }
}
```

Note for real tests: ensure no concurrent transaction alters the row between steps and clean up test data. This test illustrates changes **after detach**, not claiming every pending persistence operation behaves identically.

### 31.3. `clear` Detaches Everything

```java
@Test
void clearDetachesEveryManagedEntity() {
    try (Session session = sessionFactory.openSession()) {
        Customer a = session.find(Customer.class, 42L);
        Customer b = session.find(Customer.class, 43L);

        assertTrue(session.contains(a));
        assertTrue(session.contains(b));

        session.clear();

        assertFalse(session.contains(a));
        assertFalse(session.contains(b));
    }
}
```

### 31.4. `flush` Before `clear` Preserves the Write Path

```java
@Test
void flushThenClearAllowsUpdateToCommit() {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        Customer customer = session.find(Customer.class, 42L);
        customer.rename("Updated");

        session.flush();
        session.clear();

        assertFalse(session.contains(customer));

        tx.commit();
    }

    try (Session verify = sessionFactory.openSession()) {
        Customer dbValue = verify.find(Customer.class, 42L);
        assertEquals("Updated", dbValue.getName());
    }
}
```

The test requires appropriate isolation/rollback cleanup. It proves flush+commit puts changes into the database; **clear does not directly save data**.

### 31.5. `clear` After Bulk Update Drops Stale Managed State

```java
@Test
void clearAfterBulkUpdateAllowsReload() {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        Customer before = session.find(Customer.class, 42L);

        session.createMutationQuery("""
            update Customer c
            set c.name = :name
            where c.id = :id
        """)
        .setParameter("name", "Bulk name")
        .setParameter("id", 42L)
        .executeUpdate();

        session.clear();

        Customer after = session.find(Customer.class, 42L);

        assertNotSame(before, after);
        assertEquals("Bulk name", after.getName());

        tx.commit();
    }
}
```

For entities with `@Version`, bulk mutations need evaluation for versioning and concurrency; this test focuses on stale persistence context state after bulk updates.

**Per STEP 4 scope of this learning document, these are knowledge-illustration examples; they do not replace an actual executed test suite in your project.**

## 32. Symptom and Cause Table

| Symptom | Common Cause | How to Handle |
|---|---|---|
| `contains` returns false even though ID exists | Object is detached/transient or belongs to another Session | Check context, use managed instance |
| `contains` returns true yet row not visible as committed | Entity is managed; SQL/transaction not yet committed | Distinguish persist, flush, commit |
| Field edited after `detach` yet DB unchanged | Dirty checking no longer tracks it | Edit managed entity or merge state in controlled way |
| Updates lost after `clear` | Called clear before flush | Flush before clear if wanting to save |
| `clear` then `find` returns different object | L1 identity map was cleared | Use the new managed object |
| Still don't see new data after `clear` | L2 cache or transaction isolation, DB commit timing | Check cache/refresh/isolation |
| `LazyInitializationException` after detach | Lazy association not initialized | Fetch needed data in transaction or use DTO |
| Detached parent yet child still changes DB | Association lacks cascade DETACH; child still managed | Check mapping and per-entity membership |
| Batch processing keeps growing heap | Session holds too much managed state | Flush/clear per batch, limit retained Java references |
| `clear` does not drop heap as expected | Application retains references, huge result list | Use streaming/projection and drop references |
| Input still detached after `merge` | Merge returns a managed copy | Use the returned entity |
| Getter still stale after HQL bulk update | Bulk DML bypasses managed state in L1 | Clear/refresh in proper scope |
| Data rolled back despite flush | Flush does not commit | Check transaction outcome |
| Cannot query after closing Session | `close` ended Session lifecycle | Open new Session, design transaction scope |
| Repository calling clear loses caller's changes | Same transaction/persistence context | Do not clear silently; design contracts/flush |

## 33. Misconceptions to Avoid

### "`contains(entity)` checks if that row is in the database."

No. It only checks whether **the object belongs to the current persistence context**. To check existence, use an identifier query and appropriate semantics.

### "An entity with `id != null` is definitely managed."

No. Detached entities still have IDs. Even new entities with application-assigned IDs may not be persisted yet.

### "`detach` is a way to delete an entity from the database."

No. `detach` only removes management, whereas `remove` requests deleting the entity per lifecycle.

### "`clear()` is equivalent to rollback."

No. Clear does not reverse executed SQL or commit. To roll back, invoke transaction rollback per contract.

### "`flush(); clear();` means the data is committed."

No. `flush` sends SQL, `clear` empties the context; `commit` confirms the transaction.

### "`clear` clears the entire Hibernate cache."

No. It only empties that Session's first-level persistence context, not the global L2/query cache.

### "Detaching the parent detaches the entire graph."

Not by default. Cascade DETACH/ALL governs propagation scope, and related entities may stay managed.

### "`clear()` closes the Session."

No. You can keep using the Session and load new entities after clear.

### "After merge, the input object becomes managed."

No. Merge returns a managed copy/instance; the detached input remains detached.

### "After clear, Hibernate can no longer read flushed data."

False. If SQL already flushed within the transaction, new queries can read database state per isolation and cache semantics; clear only removes prior managed entities.

### "Clearing after every query improves performance."

Not necessarily. It breaks first-level cache benefits, can trigger reloads, and forces code to manage detached objects. Only use with a clear purpose.

## 34. Practical Decision Process

When you have an entity and want to operate on the persistence context, ask:

**Step 1: What am I trying to check?**

- Need to know **if the object is managed**? Use `contains`.
- Need to know **if the database has the row**? Use an appropriate query/find/existence check.
- Need to know **if the entity changed**? Look at dirty checking/change tracking, not `contains`.

**Step 2: How many objects do I want to stop tracking?**

- Just one entity (and cascade DETACH per mapping): use `detach`.
- All managed instances: use `clear`.

**Step 3: Are there unflushed changes needing to be saved?**

- Yes: plan `flush` before detach/clear or complete the transaction.
- No: detach/clear can be applied without losing intended changes.

**Step 4: Are lazy associations still needed?**

- Yes: fetch needed data in the transaction or use a DTO projection.
- No: you can detach the entity and work with already-loaded snapshots, without expecting lazy loading after detach.

**Step 5: Are caching or transaction isolation involved?**

- Clearing L1 does not clean L2.
- Flush does not auto-commit.
- Refresh/reads can be affected by isolation.

**Step 6: Are other callers sharing the same transaction-bound context?**

- If so, clear affects managed state of those callers too.
- Avoid undocumented side effects in repositories/helpers.

```mermaid
flowchart TD
    A["Working with Hibernate Session"] --> B{"Goal?"}
    B -->|Check if object is managed| C["contains(entity)"]
    B -->|Stop tracking one entity| D{"Unsaved changes to keep?"}
    B -->|Release entire context| E{"Unsaved changes to keep?"}
    D -->|Yes| F["Successful flush before detach"]
    D -->|No| G["detach(entity)"]
    F --> G
    E -->|Yes| H["Successful flush before clear"]
    E -->|No| I["clear()"]
    H --> I
    G --> J["Object detached; lazy data may fail to load"]
    I --> K["All managed entities detached; Session stays open"]
```

The diagram only illustrates common paths. With pending persistence operations or already-executed SQL, check the real transaction/flush mode; not every situation lets you "change your mind" with a single detach or clear call.

## 35. Summary of the Three APIs and Their Scope of Impact

| API | Direct Scope | Impact on Managed State | Direct Impact on Transaction/DB |
|---|---|---|---|
| `contains(entity)` | One inspected object | Unchanged; returns membership boolean | Does not commit, roll back, or INSERT/UPDATE/DELETE by itself |
| `detach(entity)` | Specified entity and applicable cascade DETACH | Stops managing that object | Not a delete or rollback command |
| `clear()` | Entire persistence context | Detaches all managed entities, drops unsynced pending changes | Does not auto-commit/roll back or delete DB rows |
| `flush()` (for comparison) | Pending changes needing sync in context | Sends corresponding SQL in transaction | May execute SQL, yet does not commit |
| `commit()` (for comparison) | Current transaction | Ends unit of work per transaction manager | Confirms transaction when successful |
| `close()` (for comparison) | Session lifecycle | Ends context usage | Does not replace explicit commit/rollback |

Remember three questions:

1. **"Is this object currently managed by Hibernate?"** → `contains(entity)`.
2. **"Do I want Hibernate to stop tracking one specific object?"** → `detach(entity)`.
3. **"Do I want to clean the entire persistence context in this Session?"** → `clear()`.

And one critical operational principle: **If data needs to be saved, control flush and transaction before detaching entities; if data needs to be discarded, use proper rollback rather than detach or clear.**

Understanding the exact scope of these three APIs helps you process batches under control, avoid silent lost updates, reduce stale state after bulk SQL, and keep clear boundaries between Java objects, persistence contexts, transactions, and the database.
