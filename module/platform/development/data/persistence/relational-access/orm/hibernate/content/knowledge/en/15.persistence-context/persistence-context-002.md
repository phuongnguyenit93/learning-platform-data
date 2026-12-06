# First-Level Cache and Why Re-reading Does Not Necessarily Issue New SQL

In Hibernate ORM, a Java call to `EntityManager.find()` or `Session.get()` **does not necessarily generate a new `SELECT` statement**. The reason is that each `Session`/`EntityManager` manages a **persistence context** containing entities that have already been loaded or are currently being managed. Hibernate uses the persistence context as a **first-level cache** (L1 cache) and an **identity map**: within the same context, each persistent identity has only one representing managed object.

This brings three important benefits:

1. **Avoiding unnecessary queries:** looking up the same entity multiple times by primary key typically only needs to hit the database the first time.
2. **Preserving identity:** two `find()` calls with the same key in one context return the same Java object, not merely an object with equivalent data.
3. **Consistency within a unit of work:** unflushed changes to a managed entity are visible across references to that same entity.

However, the L1 cache is **not** "a cache for all SQL results", **does not guarantee the freshest data**, **is not shared between two independent `EntityManager`s**, and **does not mean every read avoids SQL**. This lesson explains precisely when Hibernate reuses an object, when it still queries the database, and how to verify this with code and logs.

## 1. What Is a Persistence Context?

According to Jakarta Persistence, a persistence context is a set of managed entity instances in which, for each **entity type + primary key**, there is at most one representing instance. In Hibernate, `org.hibernate.Session` is the central persistence context API; `jakarta.persistence.EntityManager` provides the standard JPA API for the same management model.

Example:

```text
Persistence Context of EntityManager A
┌───────────────────────────────────────────────────┐
│ Persistent identity                Managed object │
│ (Customer, 10) -----------------> Customer@0xA123 │
│ (Customer, 20) -----------------> Customer@0xB456 │
│ (Order,    30) -----------------> Order@0xC789    │
└───────────────────────────────────────────────────┘
                  │
                  │ If no corresponding object exists yet
                  ▼
              JDBC / SQL
                  │
                  ▼
               Database
```

When calling:

```java
Customer first = em.find(Customer.class, 10L);
Customer second = em.find(Customer.class, 10L);
```

with the same `em`, if the first call loaded successfully and no operation detached/removed/refreshed or altered the management state, then:

```java
first == second    // true
```

This is **reference identity** within the same persistence context. It does not depend on whether you overrode `Customer.equals()`.

### 1.1. Lookup Key in the L1 Cache

You can picture the internal key as:

```text
(Entity type, entity identifier) → Managed entity instance
```

Hibernate's internal implementation includes additional metadata related to entity mapping, tenant, state, and proxies; do not infer the exact internal `Map` structure from the diagram above.

A few key points:

- `Customer(id=10)` and `Order(id=10)` are **not the same identity**.
- Two entity instances with the same ID **in two different contexts** are not necessarily the same Java object.
- An entity with `@EmbeddedId` is still identified by its corresponding persistent identifier.
- The persistence context also manages **state**, snapshots needed for dirty checking, associations, and collections; it is not just a minimal map.
- `EntityManager`/`Session` are generally **not thread-safe**; do not arbitrarily share them across requests/threads to "leverage the cache".

## 2. "First-Level Cache" Is Not Toggled On/Off Like L2

The L1 cache is a foundational property of the stateful `Session`/`EntityManager` model. In typical usage, you **do not need to enable a cache property** to get the identity map.

Distinction:

| Mechanism | Scope | What It Stores | Enabled by Default? |
| --- | --- | --- | --- |
| **First-level cache / persistence context** | One `Session`/`EntityManager` | Managed entities and related state | Yes in a stateful ORM session |
| **Second-level cache (L2)** | Typically at the `SessionFactory`/persistence unit level, depending on config | Entity/collection data matching cache strategy | Does not cache every entity by default |
| **Query result cache** | Configured provider/cache region | Query result info, usually IDs and result values | Requires separate enabling/configuration |
| **Database buffer cache** | Database server | Database pages/blocks | Outside Hibernate |
| **HTTP/Redis/application cache** | Per application architecture | DTOs, responses, custom data | Outside the persistence context |

The L1 cache **does not need `@Cacheable` or `@Cache` annotations** to avoid a second `SELECT` for the same managed entity by primary key within the same context.

Conversely, `@Cacheable`/Hibernate L2 cache does not merge two contexts into one. They can help **reduce database queries across sessions**, yet each session still manages separate instances.

### 2.1. Why Is It Called First-Level?

Because Hibernate always checks the state inside the session's persistence context before looking for data outside the context. If the requested object is already present and reusable, JDBC is not needed for a standard primary key load.

You can picture it as:

```text
em.find(Customer.class, 10L)
        |
        v
  Persistence context
        |
   ┌────┴────┐
   │         │
 Cache hit  Cache miss
   │         │
   v         v
 Return     May try L2 cache (if configured)
 same       or read JDBC/DB
 object
```

Do not read this diagram as a guarantee that **every** L1 `find()` miss produces exactly one SELECT: L2, entity proxies, lazy state, eager associations, and data loading mechanisms can change the SQL count.

## 3. Sample Entity to Observe the L1 Cache

Minimal `Customer` example:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.Objects;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "email", nullable = false, unique = true, length = 200)
    private String email;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    protected Customer() {
        // No-arg constructor for JPA.
    }

    public Customer(String email, String displayName) {
        this.email = Objects.requireNonNull(email);
        this.displayName = Objects.requireNonNull(displayName);
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void rename(String newName) {
        this.displayName = Objects.requireNonNull(newName);
    }
}
```

Illustrative PostgreSQL DDL:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(200) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL
);
```

Assume the database already has:

```text
customers
+----+-------------------+--------------+
| id | email             | display_name |
+----+-------------------+--------------+
| 10 | alice@example.org | Alice        |
+----+-------------------+--------------+
```

The examples use an `EntityManagerFactory emf` configured with Hibernate and **resource-local** transactions, unless stated otherwise. `@GeneratedValue(IDENTITY)` in the entity illustrates the insert case; ID `10` in the read examples is assumed to be existing data, not directly assigned to the field from Java.

## 4. Two `find()` Calls with the Same ID in the Same `EntityManager`

```java
import jakarta.persistence.EntityManager;

try (EntityManager em = emf.createEntityManager()) {
    Customer first = em.find(Customer.class, 10L);
    Customer second = em.find(Customer.class, 10L);

    System.out.println(first == second); // true
    System.out.println(first.getDisplayName());  // Alice
    System.out.println(second.getDisplayName()); // Alice
}
```

Typical timeline, in an environment with no L2 cache hit and no extra SQL from associations:

```text
T0  em is created                 L1 cache is empty

T1  find(Customer, 10)            L1 miss
                                   → SELECT ... WHERE id = 10
                                   → Customer#10 becomes managed

T2  find(Customer, 10)            L1 hit
                                   → returns the same Java instance
                                   → no new SELECT needed

T3  em.close()                    persistence context ends
                                   → entity becomes detached
```

The value of the L1 cache is that **the second read does not need to reload the entity from the database**. Important conditions:

- Both calls use **the same persistence context**.
- The entity is still **managed**, not affected by `clear()`, `detach()`, or context closing.
- This is a standard primary key lookup, not requesting a pessimistic lock, refresh, or other operation that requires database access.
- No special provider/mapping factor forces fetching additional unloaded data.

Therefore, the statement "the second `find()` definitely never issues SQL" is **too absolute**. A more accurate conclusion: **for an already managed entity and a standard `find()` call, Hibernate can return it from L1 without re-SELECTing that entity's row**.

### 4.1. Identity Differs from `equals`

Even if `Customer` does not override `equals()`/`hashCode()`:

```java
first == second          // true
first.equals(second)     // true due to same reference
```

This **does not prove** that the entity's `equals()` method is written properly to compare two objects coming from different sessions. The L1 cache guarantees one instance per persistent identity **within one context**; it does not fix Java's equality contract.

## 5. Two Different `EntityManager`s: Two Different L1 Caches

```java
Customer first;
Customer second;

try (EntityManager em1 = emf.createEntityManager()) {
    first = em1.find(Customer.class, 10L);
}

try (EntityManager em2 = emf.createEntityManager()) {
    second = em2.find(Customer.class, 10L);
}

System.out.println(first == second); // Typically false.
```

`em1` and `em2` have two separate persistence contexts. Each context may have to load the entity for the first time.

```text
EntityManager A                       EntityManager B
+----------------------+              +----------------------+
| (Customer,10) → A@1  |              | (Customer,10) → B@2  |
+----------------------+              +----------------------+
           |                                     |
           +--------- same DB row #10 -----------+
```

If **L2 is not configured**, you will typically observe two SELECTs, once per context. If L2 is enabled and the entity is cacheable, the second session can retrieve data from L2 **without issuing a SELECT on the first read** in the new context. Even so, `first` and `second` are still not required to be the same Java object.

Therefore, to diagnose whether a SELECT occurs, you must inspect **both the session scope and L2 configuration**, not just count repository calls.

## 6. The Same Entity May Already Be Modified in Memory Before SQL Is Sent

This behavior is more important than saving a SELECT.

```java
EntityManager em = emf.createEntityManager();
var tx = em.getTransaction();

try {
    tx.begin();

    Customer customer = em.find(Customer.class, 10L);
    customer.rename("Alice Updated");

    Customer again = em.find(Customer.class, 10L);

    System.out.println(customer == again); // true
    System.out.println(again.getDisplayName()); // Alice Updated

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

Here, calling `rename()` changes the Java property of the **managed entity**. Before the transaction is flushed, the database may still hold `"Alice"`, yet:

```java
again.getDisplayName()
```

returns `"Alice Updated"` because `again` is **the same managed object**.

Timeline:

```text
SELECT Customer#10
    ↓
Managed object: displayName = "Alice"
    ↓ customer.rename("Alice Updated")
Managed object: displayName = "Alice Updated"
Database row:   display_name = "Alice"       (before flush)
    ↓ em.find(Customer,10) again
Returns managed object with "Alice Updated"
    ↓ flush/commit
Hibernate dirty checking → UPDATE database (if valid)
```

**Hibernate does not have to re-read SQL to "see" a change that Java itself just made.** The persistence context is both an identity map and a **unit-of-work tracker**.

### 6.1. Dirty Checking and Cache Are Related but Not Identical

The L1 cache holds managed entities; Hibernate also tracks changes that need synchronization.

- **Cache hit** indicates the entity is already present in the context.
- **Dirty checking** compares/tracks state to decide on `UPDATE`.
- **Flush** synchronizes pending changes into the database.
- **Commit** completes the transaction; typically flushes before committing if there are writable changes.

Therefore, a `find()` that produces no `SELECT` **does not mean there is no other SQL in the transaction**: commit can still issue `UPDATE`.

## 7. Operations That Can and Cannot Leverage the L1 Cache

| Operation | Can Avoid SQL via L1? | Explanation |
| --- | --- | --- |
| Second `em.find(Customer.class, 10L)` | Yes | If same identity is managed, returns existing object |
| Second `session.get(Customer.class, 10L)` | Yes | Hibernate Session uses the same persistence context |
| `em.getReference(Customer.class, 10L)` | May not SELECT | May return a reference/proxy; does not confirm row existence |
| `customer.getDisplayName()` on initialized entity | Yes | Reads existing Java state |
| `em.persist(customer)` for new entity | Not a "cache lookup" | Registers managed entity and may INSERT per generator/flush |
| `em.refresh(customer)` | Does not use L1 to replace DB read | Intentionally reloads from database, overwriting managed state |
| `em.clear()` | No | Clears managed associations from context; next `find` may reload |
| `em.detach(customer)` then `find()` | Does not keep that entry | May load a new instance |
| JPQL `select c from Customer c ...` | Not guaranteed to skip SQL | Query must determine result set, though entities in result may already be managed |
| JPQL `select count(c) ...` | L1 does not answer aggregates itself | Usually needs SQL/DB or query cache if present |
| Native SQL `SELECT ...` | L1 does not block SQL itself | Native query usually hits DB; resulting entities still undergo identity resolution |
| Uninitialized lazy collection | No | First access may need a separate query |
| Initialized lazy collection | Yes | Repeated access typically uses loaded collection |
| `em.flush()` | Does not use cache to "dodge" all SQL | May issue INSERT/UPDATE/DELETE to synchronize |
| `em.lock(..., PESSIMISTIC_WRITE)` | Cannot be treated as just an L1 read | May require locking SQL on the database |
| `em.remove(managed)` | Marks for deletion in context | DELETE usually occurs at flush/commit; not a re-read |

This is a **semantic** table, not a guaranteed SQL count. L2/query cache, fetch graphs, flush mode, cascading, and DB dialect can alter actual SQL statements.

## 8. `find()` Differs from JPQL Queries: The Most Confusing Point

Consider:

```java
Customer byId = em.find(Customer.class, 10L);

List<Customer> customers = em.createQuery(
        "select c from Customer c where c.email = :email",
        Customer.class
    )
    .setParameter("email", "alice@example.org")
    .getResultList();
```

`find()` is a **primary key lookup**; Hibernate can determine whether a corresponding instance is right in the L1 cache.

A JPQL query is a request to **find a result set matching a condition**. The L1 cache is not designed as a general-purpose index for every condition, such as `email LIKE`, `status`, `createdAt`, `COUNT`, `SUM`, `JOIN`, or pagination.

The usual flow is:

```text
JPQL query
    ↓
Hibernate generates and executes SQL SELECT per condition
    ↓
Database returns rows / entity identifiers
    ↓
Hibernate matches each persistent identity
    ↓
If entity is already managed: reuses managed object
If not present: hydrates and puts entity into persistence context
    ↓
Returns Java result
```

Thus, it is possible for **both** to happen at the same time:

```java
customers.get(0) == byId     // true
```

and **a SQL SELECT was still sent** to resolve the JPQL result.

### 8.1. The L1 Cache Is Not a Query Result Cache

The query cache is a separate mechanism requiring its own configuration and is not applied by default to every query. It can hold information to reuse results of certain queries, yet when returning entities it must still resolve data/identity through the persistence context and possibly L2 or the database.

**Just because an entity has been retrieved with `find()` by ID does not mean every JPQL query mentioning that entity skips SELECT.**

### 8.2. Same Query Result, Yet Java State May Have Changed

Suppose `Customer#10` is loaded with `displayName="Alice"`, and the application changes it to `"Alice Local"` in the context without flushing yet. A JPQL query fetching the entity with the same ID can return **the exact managed instance**, with `"Alice Local"`.

That is identity-map semantics; a query is **not** a command to "overwrite all managed fields with the freshly returned database values". If you need to re-read the actual DB state, use `refresh()` intentionally.

When using `FlushModeType.AUTO`, Hibernate/JPA may flush before a query to ensure changes that could affect the result are synchronized. With `FlushModeType.COMMIT`, the impact of unflushed changes on query results has different bounds. Do not treat a query as a tool to reset entity state.

## 9. `persist()` and New Entities Inside the Persistence Context

A newly persisted entity becomes managed, even though the SQL `INSERT` may not have been sent yet:

```java
EntityManager em = emf.createEntityManager();
var tx = em.getTransaction();

try {
    tx.begin();

    Customer customer = new Customer(
        "new@example.org", "New Customer"
    );
    em.persist(customer);

    // At this point customer is managed.
    System.out.println(em.contains(customer)); // true

    em.flush(); // Ensures INSERT synchronization at this moment.

    Long id = customer.getId();
    Customer again = em.find(Customer.class, id);

    System.out.println(customer == again); // true

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
} finally {
    em.close();
}
```

Here `em.flush()` is used to ensure an ID is available after a successful INSERT with the appropriate key generation strategy. With `IDENTITY`, Hibernate may have to execute INSERT early to obtain the ID; with `SEQUENCE`, it can fetch the ID first and defer the INSERT. **Do not assume a single ID generation timing for all generators.**

The key point: `persist()` places the entity into the persistence context, and once an ID is present, a corresponding `find()` in the same context can return that exact instance.

### 9.1. `persist()` Is Not a `save` That Immediately Returns an ID in Every Environment

JPA `EntityManager.persist()` has a `void` return type. Whether the ID is available immediately after the call or after flush depends on the mapping and generator. Do not attempt to call `em.find(Customer.class, null)` before an ID exists: the API requires a valid non-null primary key.

## 10. `getReference()` and Proxies: No SELECT Does Not Mean Data Exists

`EntityManager.getReference()` allows obtaining a reference to an entity by primary key where the provider **can defer loading state**:

```java
Customer reference = em.getReference(Customer.class, 10L);

// Depending on Hibernate/proxy/bytecode enhancement, may not SELECT yet:
Long id = reference.getId();

// When an unloaded attribute is needed, the provider may SELECT:
String name = reference.getDisplayName();
```

`getReference()` is especially useful when you only need to **assign a foreign key** without reading other attributes of the parent. However:

- If the entity already has a managed instance in the context, Hibernate may return that exact instance/reference.
- If not present yet, Hibernate may return a proxy or another lazy representation.
- `getReference()` **does not guarantee** that a row with that ID exists; errors like `EntityNotFoundException` may appear when state is accessed.
- A proxy may trigger SQL when a method needs to initialize state.
- If the session closes before initialization, accessing a lazy property may encounter `LazyInitializationException`.

**Do not use `getReference()` as an existence check.** When you need to verify an entity, use `find()` or an appropriate query/constraint.

### 10.1. Proxies Also Participate in the Identity Map

Within the same context, Hibernate must maintain the rule of one managed representation per persistent identity. If a reference/proxy already exists, subsequent `find()`/loads must interact with that representation instead of creating independent managed entities for the same identity. The concrete Java form depends on Hibernate's proxy and enhancement strategy.

Therefore, when measuring "`getReference()` with no SQL", inspect subsequent statements too: SQL can happen **at dereference time**, not when obtaining the reference.

## 11. Lazy Associations and Collections Have Their Own Loading Lifecycle

The L1 cache helps avoid re-reading **already managed entities**, but it does not mean **the entire object graph is already loaded**.

Example:

```java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();
}
```

This is a mapping excerpt; a full runnable class needs constructors/getters and an `OrderLine` entity with a corresponding `order` back-reference.

Scenario:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 20L);
// order is managed, but lines may still be uninitialized.

int count = order.getLines().size();
// May issue a SELECT for the collection on first access.

int again = order.getLines().size();
// Once the collection is initialized, usually does not re-SELECT.
```

Thus, a request might `SELECT` the entity only once yet execute an additional `SELECT` for the collection. SQL count cannot be deduced from the number of `find()` calls.

### 11.1. `find()` Does Not Guarantee Every LAZY Association Is Unfetched

A `@ManyToOne` or `@OneToOne` association can be EAGER by default or per a fetch plan; Hibernate may load additional related entities. `@EntityGraph`, `JOIN FETCH`, batch fetching, cache state, and bytecode enhancement also affect SQL.

If calling `em.find(Customer.class, id)` once produces multiple SELECT statements, examine the **association mappings**, rather than rushing to conclude the first-level cache is broken.

### 11.2. The L1 Cache Does Not Automatically Fix N+1

```java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o",
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder o : orders) {
    System.out.println(o.getLines().size());
}
```

If each order has an uninitialized collection, the code may issue 1 query to fetch orders and N queries to read lines. The L1 cache only prevents **reloading the exact same already-loaded entity/collection**; it does not automatically merge all unloaded collections into one SQL statement.

Use an appropriate fetch plan (`JOIN FETCH`, entity graph, batch fetching, DTO projection, etc.) depending on the goal. Do not turn on EAGER everywhere as a blanket fix.

## 12. `refresh()` Requests Re-reading State from the Database

The L1 cache allows a context to hold read state. But if data changed outside the application, the managed entity can become stale.

Example:

```text
T0  EntityManager A: SELECT Customer#10 → "Alice"
T1  EntityManager B: UPDATE Customer#10 → "Alice External", COMMIT
T2  EntityManager A: find(Customer#10) → still the same "Alice" instance
```

With session A still open, another `find()` call **is not by default a request to fetch the newest data from the DB**.

To refresh a managed entity:

```java
Customer customer = em.find(Customer.class, 10L);

// Within a transaction/appropriate conditions:
em.refresh(customer);

System.out.println(customer.getDisplayName());
```

`refresh()` intentionally reloads state from database data, while also **overwriting unflushed changes on that entity**. If you modified `customer.rename("Local")` without committing yet, calling `refresh()` can wipe out pending Java changes on that entity.

### 12.1. `refresh()` Differs from `find()` and `clear()`

| API | Primary Impact | Consequence |
| --- | --- | --- |
| `find(type, id)` | Looks up managed representation by ID | Can return from L1, no reload |
| `refresh(entity)` | Reloads state of managed entity from DB | Overwrites existing state, may issue SQL |
| `clear()` | Detaches all entities from context | Subsequent `find` may load a different instance |
| `detach(entity)` | Detaches one entity | Unflushed changes on the entity are no longer synchronized |
| `close()` | Ends an application-managed `EntityManager` | Destroys persistence context, releases resources |
| `merge(detached)` | Copies detached state into a managed instance | **Not** a refresh from DB; passed object remains detached |

`refresh()` is only valid for managed entities per JPA rules. It is not a general-purpose reload command for DTOs or arbitrary detached objects.

### 12.2. `refresh()` Does Not Mean Seeing Any External Update Immediately

Database transaction isolation determines which changes from other transactions a running transaction can observe. Under isolation like `REPEATABLE READ`, a new `SELECT` in the same transaction may not see a new commit from another transaction. `refresh()` still must obey database transaction visibility.

If a system requires strict freshness or tight concurrency conditions, you must design transactions, isolation, version/locks, and specific read requirements; do not simply call `refresh()` out of habit.

## 13. `clear()` Loses the L1 Advantage of Previous Entities

```java
Customer first = em.find(Customer.class, 10L);

em.clear(); // Detach all managed entities.

Customer second = em.find(Customer.class, 10L);

System.out.println(first == second); // false in typical scenarios.
```

After `clear()`, the persistence context no longer holds the managed instance `first`. Hibernate can create a new instance on `find()`; if L2 is enabled, SQL might not be needed, but that is **not an L1 reuse**.

### 13.1. `clear()` Can Discard Unflushed Changes

```java
var tx = em.getTransaction();
tx.begin();

Customer customer = em.find(Customer.class, 10L);
customer.rename("Pending Name");

em.clear(); // Detach before flush.
tx.commit();
```

The `"Pending Name"` change **is not synchronized by Hibernate via dirty checking after the entity is detached**, if no flush/SQL occurred beforehand.

To keep written changes when wanting to free the context, you can do:

```java
em.flush();
em.clear();
```

but remember `flush()` has not committed yet. The transaction can still roll back afterward. Do not use `clear()` as "data refresh" if there are pending changes without deciding whether to keep or discard them.

### 13.2. Removing from Context Does Not Mean Deleting from Database

`em.clear()` **does not execute `DELETE` to delete all loaded records**. It only detaches objects from the persistence context. This is the difference between **evicting from cache/context** and **removing an entity**.

## 14. `detach()` Removes One Entry from the Persistence Context

```java
Customer managed = em.find(Customer.class, 10L);
System.out.println(em.contains(managed)); // true

em.detach(managed);
System.out.println(em.contains(managed)); // false

Customer loadedAgain = em.find(Customer.class, 10L);
System.out.println(managed == loadedAgain); // Typically false.
```

`detach(entity)` removes only the specified entity, except for relationships configured with cascade detach. Other still-managed entities can remain in L1.

A detached entity is still a Java object holding previously loaded data, but:

- Field changes on a detached entity are not automatically dirty-checked by Hibernate in the old context.
- Uninitialized lazy fields/associations may not be usable outside the session.
- The same persistent ID can be loaded into another managed object in the context.
- When needing to sync detached state, use `merge()` intentionally; do not confuse it with `persist()` for new entities.

## 15. `merge()` Copies State, Does Not Put the Old Object Back into Context

```java
Customer detached;

try (EntityManager em1 = emf.createEntityManager()) {
    detached = em1.find(Customer.class, 10L);
}

detached.rename("Changed Outside Session");

EntityManager em2 = emf.createEntityManager();
var tx = em2.getTransaction();

try {
    tx.begin();

    Customer managed = em2.merge(detached);

    System.out.println(em2.contains(detached)); // false
    System.out.println(em2.contains(managed));  // true

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
} finally {
    em2.close();
}
```

`merge()` finds or creates a managed representation with the same persistent identity and **copies state** from the detached object to the managed instance. It may need to read the database or leverage an entity already in the context; timing and SQL count depend on state, version, cascading, and mapping.

If `em2` already had `Customer#10` in L1 before the merge, Hibernate must maintain one managed representation for that ID; it cannot simply insert the detached object as a **second managed instance**.

### 15.1. Merge Does Not Automatically Resolve Stale Data

A detached object can hold stale state. When merged, that state can overwrite newer managed state if there is no proper concurrency/validation mechanism. Use `@Version` and optimistic locking when needing to prevent lost updates; or in a patch API, load the current managed entity and apply **the fields allowed to change** rather than merging an entire old snapshot.

## 16. Flush Mode: Why Can SQL Appear Before a Query?

By default in JPA, the flush mode is usually `AUTO`. Per the specification, the provider must ensure that pending changes that could affect a query result are handled appropriately. Hibernate can flush changes before executing a JPQL/HQL query.

Example:

```java
var tx = em.getTransaction();
tx.begin();

Customer customer = em.find(Customer.class, 10L);
customer.rename("Alice Updated");

List<Customer> result = em.createQuery(
    "select c from Customer c where c.displayName = :name",
    Customer.class
)
.setParameter("name", "Alice Updated")
.getResultList();

tx.commit();
```

The timeline can be:

```text
SELECT Customer#10
Java changes displayName
AUTO flush before relevant query:
    UPDATE customers SET display_name = ...
JPQL query:
    SELECT ... WHERE display_name = 'Alice Updated'
```

**SQL UPDATE appearing before a new SELECT** does not mean the L1 cache is broken. `flush()` and query execution are two separate parts of unit-of-work management.

### 16.1. `FlushModeType.COMMIT`

```java
em.setFlushMode(jakarta.persistence.FlushModeType.COMMIT);
```

With this mode, synchronization of pending changes is usually deferred until commit or explicit flush. The specification does not guarantee that query results mid-transaction reflect unflushed changes in the same way as `AUTO`, while updates still need to be synchronized upon commit.

Do not use COMMIT flush mode merely to reduce SQL without understanding the consequences for query consistency within the same transaction.

### 16.2. `flush()` Does Not Clear the L1 Cache

```java
Customer a = em.find(Customer.class, 10L);
a.rename("Updated");
em.flush();

Customer b = em.find(Customer.class, 10L);
System.out.println(a == b); // true while still in the same context.
```

`flush()` sends changes to the DB but **does not detach** the entity. Therefore `find()` after flush can still return the same object without re-SELECTing.

## 17. Bulk Updates/Native SQL Can Make the L1 Cache Stale

Consider:

```java
Customer customer = em.find(Customer.class, 10L);

em.createQuery(
    "update Customer c set c.displayName = :name where c.id = :id"
)
.setParameter("name", "Updated by bulk query")
.setParameter("id", 10L)
.executeUpdate();

System.out.println(customer.getDisplayName());
```

A bulk JPQL update does not update each managed instance like calling a setter followed by dirty checking. Thus `customer` may still keep **the old value in L1** after the bulk query changed the database.

Similarly:

```java
em.createNativeQuery(
    "update customers set display_name = :name where id = :id"
)
.setParameter("name", "Updated by SQL")
.setParameter("id", 10L)
.executeUpdate();
```

does not turn into `customer.rename(...)` in the persistence context.

An intentional way to handle this:

```java
em.refresh(customer);
```

or if the entire context needs refreshing:

```java
em.clear();
Customer fresh = em.find(Customer.class, 10L);
```

However, you must handle **pending changes before `clear()`**, and consider transaction isolation. Do not call `clear()` indiscriminately after a bulk mutation if other entities have unflushed edits.

### 17.1. Bulk Delete Also Bypasses the Normal Entity Lifecycle

```java
em.createQuery(
    "delete from Customer c where c.id = :id"
)
.setParameter("id", 10L)
.executeUpdate();
```

This can delete the row from the DB while the context still holds a previously loaded Java entity with the same ID. `em.find(Customer.class, 10L)` in that context is not necessarily a confirmation that the row still exists; to know the true state you must manage L1 and transaction visibility properly.

For entities with associations, bulk delete may also bypass certain cascade/lifecycle mechanisms and hit FK constraints; this issue is not solved by the first-level cache.

## 18. The L1 Cache Does Not Replace Transaction Isolation

A persistence context holds objects, while the database still determines:

- When changes from other transactions become visible.
- Whether locks and versions need to be checked.
- Whether a `SELECT FOR UPDATE` acquires a lock or must wait.
- Whether PK/FK/UNIQUE constraints are valid upon commit.

So do not confuse three kinds of "consistency":

| Layer | What Is Guaranteed | What Is Not Guaranteed |
| --- | --- | --- |
| Identity map | One managed representation per persistent identity in one context | Data is always the latest version in DB |
| Transaction isolation | Data visibility rules across transactions | Java objects auto-refresh after external updates |
| Optimistic locking (`@Version`) | Detects certain update/delete conflicts | Every `find()` must SELECT, or no stale reads |

Example of two requests A/B reading a record, B committing a change, and A continuing to call `find()`:

```text
Session A                 Database                  Session B
  |                          |                         |
  | find #10                 |                         |
  |--- SELECT -------------->|                         |
  |<-- "Alice" --------------|                         |
  |                          |       update #10        |
  |                          |<------------------------|
  |                          |------ COMMIT ---------->|
  | find #10 again           |                         |
  | returns from L1: "Alice" |                         |
  | (no new SELECT)          |                         |
```

Displaying new data requires `refresh`/a new context and appropriate transaction visibility. If A writes back the old object, use optimistic locking or a corresponding concurrency strategy to avoid lost updates.

## 19. Persistence Context Scope in Java SE and Spring

### 19.1. Application-Managed EntityManager

```java
EntityManager em = emf.createEntityManager();
// ... use ...
em.close();
```

With an `EntityManager` created by the application itself, the persistence context is usually tied to the lifecycle of `em`. Committing a transaction **does not by default close `em`** if you keep it open; entities can remain managed until `close()`, `clear()`, or `detach()`.

```java
EntityManager em = emf.createEntityManager();

var tx1 = em.getTransaction();
tx1.begin();
Customer a = em.find(Customer.class, 10L);
tx1.commit();

// If em is still open and a is still managed:
Customer b = em.find(Customer.class, 10L);
System.out.println(a == b); // true

em.close();
```

Do not keep an application-managed `EntityManager` open too long just to increase hit rate, because it accumulates objects/snapshots and can carry stale data.

### 19.2. Transaction-Scoped Persistence Context

In Spring Data JPA with `JpaTransactionManager`/typical container JPA transaction scoping, the persistence context is bound to **the transaction or corresponding managed scope**. Two requests or two independent transactions typically have different contexts.

Example:

```java
@Service
public class CustomerService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public CustomerDto loadTwice(Long id) {
        Customer a = em.find(Customer.class, id);
        Customer b = em.find(Customer.class, id);

        return new CustomerDto(
            a.getId(),
            b.getDisplayName(),
            a == b
        );
    }
}
```

`@PersistenceContext`, `@Transactional`, and `@Service` require Spring/Jakarta imports; `CustomerDto` is an application DTO (e.g., `record CustomerDto(Long id, String name, boolean sameInstance) {}`). The purpose is to show that two `find()` calls **within one transaction/context** can reuse the object.

**Do not assume every service method has an independent context** if Open-EntityManager-in-View, extended persistence context, or transaction propagation is in play. Actual scope is determined by the framework and configuration.

### 19.3. Open Session In View

Some web frameworks can keep the Hibernate Session/EntityManager alive across response rendering. This allows late lazy loading, yet can also cause the context to hold objects longer and issue SQL outside the intended business transaction.

Do not use Open Session In View solely to "take advantage of the L1 cache between controller and view"; prefer determining the required data to fetch in the service and returning an appropriate DTO.

## 20. Relationship with Hibernate `Session` and `StatelessSession`

`EntityManager` is the standard Jakarta Persistence API. Hibernate `Session` provides additional APIs, yet both in the stateful model use a persistence context and L1 cache.

```java
org.hibernate.Session session =
    em.unwrap(org.hibernate.Session.class);

Customer first = session.get(Customer.class, 10L);
Customer second = session.get(Customer.class, 10L);
```

Typically two `get()` calls for the same ID in the same `Session` will reuse the managed representation.

Conversely, Hibernate also provides **`StatelessSession`** for special stateless processing flows. It **does not provide a persistence context/L1 cache and dirty checking like a stateful Session**. Hence, do not directly apply the assumptions of this lesson (`find` returning the same instance, managed entities, auto flush, etc.) to `StatelessSession`.

This is a difference in **API model**, not a configuration option to "turn off first-level cache" for a regular `EntityManager`.

## 21. Preventing the Persistence Context from Bloating

The L1 cache brings benefits but also consumes memory because Hibernate retains managed entities and state-management metadata. A long batch import can load/persist hundreds of thousands of objects into **one** context:

```java
for (int i = 0; i < 100_000; i++) {
    em.persist(new Customer(
        "user-" + i + "@example.org",
        "User " + i
    ));
}
```

If the context is kept until the end, memory and flush cost can rise significantly. A commonly used technique in controlled batches:

```java
int batchSize = 50;

for (int i = 0; i < customers.size(); i++) {
    em.persist(customers.get(i));

    if ((i + 1) % batchSize == 0) {
        em.flush();
        em.clear();
    }
}

em.flush();
em.clear();
```

The example assumes the entire loop runs inside an appropriate transaction, `customers` contains new entities, and an error-handling policy is in place. `flush()` synchronizes pending INSERTs; `clear()` releases managed references in the context, **without committing** the transaction.

If external code still holds detached references and keeps modifying them after clear, Hibernate will not automatically pick up those changes. Batch processing must manage **identity/state and error recovery** explicitly.

### 21.1. Clearing in Batches Is Not Harmless "Cache Tuning"

`clear()` can discard unflushed dirty changes, detach entities that downstream code still thinks are managed, and alter how cascades execute. Treat memory release as a lifecycle change, not merely "cleaning cache to lighten memory".

## 22. Verifying SQL Instead of Guessing

To understand the L1 cache, observe **two separate things**:

1. **Java reference identity:** `first == second`.
2. **Actual JDBC/SQL:** log statements or measure statistics.

### 22.1. Enabling SQL Logging for Learning/Testing

Example Hibernate configuration:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
hibernate.highlight_sql=false
```

`show_sql` is convenient during learning, but in real applications use a configured logger and ensure sensitive values are not logged.

In Hibernate 6/7, you can enable the logger:

```properties
# Illustrative logger name (syntax depends on logging system):
org.hibernate.SQL=DEBUG
```

If the project uses Spring Boot with Logback/Log4j, the corresponding logging property looks like:

```properties
logging.level.org.hibernate.SQL=DEBUG
```

Do not enable bind parameter logging in production without a security policy: it can contain emails, tokens, personal data, or monetary amounts.

### 22.2. Expected Log Pattern

With existing data and **no L2 cache hit**, eager relationships, or other SQL side effects:

```java
Customer a = em.find(Customer.class, 10L);
Customer b = em.find(Customer.class, 10L);
Customer c = em.find(Customer.class, 20L);
```

You may see:

```sql
select ... from customers where id = 10;
select ... from customers where id = 20;
```

**There is no second SELECT for id=10** because the second lookup reuses the managed instance. This is only an **expected pattern**, not an actual executed log.

### 22.3. Hibernate Statistics

In deeper testing, Hibernate provides the Statistics API and property:

```properties
hibernate.generate_statistics=true
```

Example access:

```java
org.hibernate.SessionFactory sessionFactory =
    emf.unwrap(org.hibernate.SessionFactory.class);

org.hibernate.stat.Statistics stats =
    sessionFactory.getStatistics();

stats.clear();

Customer first = em.find(Customer.class, 10L);
Customer second = em.find(Customer.class, 10L);

System.out.println(stats.getEntityLoadCount());
System.out.println(stats.getPrepareStatementCount());
```

Counters are **SessionFactory-wide** and can be affected by other tests/threads, eager associations, schema bootstrap, L2 cache, and other SQL statements. `stats.clear()` in a live environment can affect application-wide monitoring; use it only in controlled tests or profiling tools.

A reliable test should:

- Use a seeded test database.
- Isolate test operations; disable or control L2/query cache.
- Use a fresh `EntityManager` and clear scope.
- Count SELECTs via logging/SQL inspector if needing to distinguish SELECTs from other statements.
- Also check `a == b` to prove the identity map.

Do not look solely at `prepareStatementCount` and conclude every statement is a SELECT.

## 23. Integration Test: Reading the Same ID Twice in One Context

Here is a conceptual test scenario with JUnit 5. Assume `emf` is created in the test fixture and the database contains `Customer#10`:

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FirstLevelCacheTest {

    private final EntityManagerFactory emf;

    FirstLevelCacheTest(EntityManagerFactory emf) {
        // Test fixture/extension must provide emf.
        this.emf = emf;
    }

    @Test
    void samePersistenceContextReusesManagedInstance() {
        try (EntityManager em = emf.createEntityManager()) {
            Customer first = em.find(Customer.class, 10L);
            Customer second = em.find(Customer.class, 10L);

            assertNotNull(first);
            assertSame(first, second);
            assertTrue(em.contains(first));
        }
    }
}
```

**Note:** Standard JUnit 5 does not automatically inject `EntityManagerFactory` into a constructor like above. This is **a test body snippet to integrate into a fixture** (such as `@BeforeAll` bootstrap, a Spring test context, or a JUnit extension). Do not copy this class into a project expecting it to run on its own without providing `emf`.

If you want a simple resource-local JPA fixture:

```java
static EntityManagerFactory emf;

@BeforeAll
static void setup() {
    emf = Persistence.createEntityManagerFactory("hibernate-test");
}

@AfterAll
static void teardown() {
    if (emf != null) {
        emf.close();
    }
}
```

You will need `jakarta.persistence.Persistence` imports, JUnit annotations, `META-INF/persistence.xml`, and appropriate database/test data configuration. This only illustrates testing principles; actual DB setup depends on the project.

### 23.1. Test After `clear()`

```java
@Test
void clearingContextProducesDifferentManagedInstance() {
    try (EntityManager em = emf.createEntityManager()) {
        Customer first = em.find(Customer.class, 10L);
        assertNotNull(first);

        em.clear();

        Customer second = em.find(Customer.class, 10L);
        assertNotNull(second);

        assertNotSame(first, second);
        assertFalse(em.contains(first));
        assertTrue(em.contains(second));
    }
}
```

The two objects can have the same ID yet no longer share the same reference. This test demonstrates **the scope of the identity map**; it does not claim the second `find()` is forced to issue SQL if L2 cache is active.

### 23.2. Test with Two Contexts

```java
@Test
void twoEntityManagersHaveDifferentManagedInstances() {
    try (EntityManager firstEm = emf.createEntityManager();
         EntityManager secondEm = emf.createEntityManager()) {

        Customer first = firstEm.find(Customer.class, 10L);
        Customer second = secondEm.find(Customer.class, 10L);

        assertNotNull(first);
        assertNotNull(second);
        assertNotSame(first, second);
        assertEquals(first.getId(), second.getId());
    }
}
```

The result is two instances with different Java references and the same persistent identity. If the project overrides `equals()`, the result of `equals()` follows the entity's contract, not a shared persistence context.

## 24. Experimenting with `refresh` After an External Change

A test scenario with two `EntityManager`s and separate transactions:

```text
1. EM A loads Customer#10, displayName="Alice".
2. EM B starts a transaction; changes it to "Alice B"; commits.
3. EM A calls find(Customer#10) again.
   → returns the same instance; may still be "Alice".
4. EM A calls refresh(customer).
   → reloads DB data per transaction isolation.
5. Observe displayName after refresh.
```

Explaining the outcome requires examining:

- **Is A inside a long-running transaction?** Isolation may keep an old data snapshot.
- **Is the L2 cache enabled?** Refresh has provider-dependent cache interaction mechanisms.
- **Did B update via entity or bulk SQL?** Bulk SQL may not synchronize caches the same way.
- **Is there an entity version?** It affects optimistic locking, not whether `find()` reloads.
- **Are there pending changes in A?** `refresh()` overwrites pending entity state.

This is an **experiment to run on a specific DB**, not a fixed result across all DBMSs/isolation levels.

## 25. First-Level Cache and "Read-Your-Writes" Within One Context

An important property is that the application can read back Java state it just modified **without committing**:

```java
Customer customer = em.find(Customer.class, 10L);
customer.rename("Local Change");

Customer second = em.find(Customer.class, 10L);

assertSame(customer, second);
assertEquals("Local Change", second.getDisplayName());
```

That is **read-your-own-managed-state**, which does not mean the database already holds `"Local Change"`.

If you want to verify the actual DB, you can explicitly `flush()` and read within the transaction appropriately; however, `flush()` does not commit, so other transactions may not see the change yet. With `FlushMode.AUTO`, a JPQL query can also trigger a flush; this is why you should not infer that a query returning a fresh result always means the L1 cache was refreshed.

## 26. Why Is L1 Not a Mechanism for Keeping Data "Freshest"?

The persistence context holds **one version of managed state** based on load time and applied Java changes. There is no mechanism that automatically asks the DB every time you call a getter or `find()` with the same identity.

Diagram:

```text
Database: Customer#10 = "Alice"
                    |
                    | SELECT
                    v
L1 / Managed object: "Alice"
                    |
                    | Another actor commits "Bob"
                    v
Database: Customer#10 = "Bob"

L1 / Managed object still: "Alice"
                    |
                    | find(Customer, 10)
                    v
Returns "Alice" (does not force reload)
```

Define a **freshness policy** per use case:

- Detail screens accepting request-time data: typically open context per request/transaction, return DTO, close context.
- Tasks needing to verify the latest state right before acting: consider reload/refresh/lock/version inside an appropriate transaction.
- Infrequently changing reference data: can supplement with L2 cache with an explicit invalidation strategy.
- Aggregate reports: do not rely on L1; use an appropriate query/reporting model.
- Concurrent write tasks: use optimistic/pessimistic locking and business invariants, not just repeated `find()`.

The L1 cache optimizes **entity management lifecycle**, not consistency across an entire distributed system.

## 27. Common Questions and Misconceptions

### "Two `find()` calls with the same ID always send two SQL queries because of two API calls"

False. Within the same persistence context, the second call can return the same managed instance without a SELECT.

### "If no SQL appears, it must be the L2 cache"

False. Usually the first cause to check is the **L1 cache**; `@Cacheable` is unnecessary for lookups within the same session.

### "Opening a new EntityManager with L2 cache enabled still gives the same Java object"

No. Two independent contexts manage separate instances, even if data is retrieved from L2 without a SELECT.

### "Same ID across two entity types means the same L1 entry"

No. Persistent identity includes entity type and primary key, not just the numeric ID value.

### "A JPQL query returning a managed entity executes no SQL"

Not necessarily. A JPQL query still usually needs SQL to find the **result set**; during materialization, Hibernate reuses the managed instance by ID.

### "`find()` after code changes a field must read the DB to see the change"

False. The managed entity is the same Java object, so the newly modified state is already present in the context before flush.

### "`flush()` clears the first-level cache"

No. `flush()` synchronizes pending changes and does not detach the entity; a subsequent `find()` can still reuse the instance.

### "`clear()` deletes all loaded rows from the database"

No. It detaches all managed entities from the persistence context; DB data is not deleted by `clear()`.

### "`refresh()` does not lose pending changes"

False. It can overwrite modified but unflushed fields with database state. Only use it when you truly want to reload.

### "`getReference()` executes no SELECT, so the row definitely exists"

False. It may be a proxy that has not checked existence; errors appear upon initialization or when the DB checks the FK.

### "Changing data with native SQL automatically updates managed objects"

False. Native/bulk SQL can bypass state in the persistence context. Planned refresh/clear is needed.

### "First-level cache guarantees the freshest reads across all transactions"

No. It only guarantees identity/state within **one context**. Updates from other transactions do not automatically refresh already-loaded objects.

### "Keeping a Session open as long as possible gives the best performance"

No. Long sessions can accumulate many managed objects, snapshots, and stale data, while also creating lifecycle/concurrency risks. It is usually best to scope them to a unit of work/transaction.

## 28. Practice Exercises

### Exercise 1 — Two `find()` Calls

```java
Customer a = em.find(Customer.class, 10L);
Customer b = em.find(Customer.class, 10L);
```

In the same context, entity not detached. Are two SELECTs necessarily executed?

**Answer:** No. `b` can be the exact same object as `a` (`a == b`), and the second lookup is served from the L1 cache.

### Exercise 2 — JPQL After `find()`

```java
Customer a = em.find(Customer.class, 10L);
Customer b = em.createQuery(
    "select c from Customer c where c.id = :id",
    Customer.class
).setParameter("id", 10L).getSingleResult();
```

Can you see both `a == b` and a SQL SELECT for the JPQL query at the same time?

**Answer:** Yes. SQL is used to resolve the query, while the returned entity is identity-map resolved to the managed instance `a`.

### Exercise 3 — Unflushed State

After `customer.rename("New")`, calling `find()` with the same ID still returns `"New"` even without committing. Why?

**Answer:** Because it is the same managed object in the persistence context. `find()` does not automatically reload from the DB.

### Exercise 4 — Two Contexts

The same `Customer#10` is loaded by two independent `EntityManager`s. Does the L1 cache make the two objects share the same reference?

**Answer:** No. Each EntityManager has its own persistence context. If L2 is disabled, each context may load from the DB once; if L2 is enabled, the SQL count may differ, yet the Java references remain separate.

### Exercise 5 — `clear()`

```java
Customer a = em.find(Customer.class, 10L);
em.clear();
Customer b = em.find(Customer.class, 10L);
```

What is the relationship between `a` and `b`?

**Answer:** `a` is detached, `b` is a new managed representation in the context; typically `a != b` by reference despite having the same persistent ID.

### Exercise 6 — `refresh()`

`customer` is modified in Java without flushing. What will calling `em.refresh(customer)` do?

**Answer:** Re-reads the managed entity's state from the database according to transaction visibility, potentially **overwriting unflushed changes**.

### Exercise 7 — Bulk SQL

SQL updates row `Customer#10`, yet a previously loaded managed `customer` still keeps the old name. Is L1 broken?

**Answer:** No. Bulk/native SQL does not necessarily update managed objects. You must intentionally re-sync state via refresh/clear or bound context scope.

### Exercise 8 — `getReference`

`getReference(Customer.class, 999L)` returns an object without SQL. Does this prove `Customer#999` exists?

**Answer:** No. The provider can defer checking until the reference is initialized; at that time `EntityNotFoundException` may occur.

### Exercise 9 — N+1

A query loads 100 `PurchaseOrder`s. Iterating over 100 LAZY `lines` collections issues 100 SQL queries. Why didn't L1 prevent this?

**Answer:** Each uninitialized collection may require its own query. L1 does not automatically turn all lazy collection misses into a single query; batch fetching, an appropriate fetch plan, or DTOs are needed.

### Exercise 10 — Batch Import

`EntityManager` holds 100,000 entities after many persist calls. How do you reduce the memory footprint?

**Answer:** Process in batches, `flush()` then `clear()` at appropriate intervals, understanding that cleared entities become detached. Control transactions, generated IDs, and error recovery.

## 29. Official References

- [Jakarta Persistence 3.2 — `EntityManager`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/EntityManager.html): persistence context, identity, lifecycle, `find`, `getReference`, `refresh`, `clear`, `detach`, `merge`, `flush`.
- [Jakarta Persistence 3.2 — Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): identity management, managed/detached states, query semantics, and transaction-scoped contexts.
- [Hibernate ORM 7.2 — User Guide, Persistence Context](https://docs.hibernate.org/orm/7.2/userguide/html_single/#pc): entity states, dirty checking, flushing, and persistence context operations.
- [Hibernate ORM 7.2 — Caching](https://docs.hibernate.org/orm/7.2/userguide/html_single/#caching): first-level, second-level, and query caches in Hibernate.
- [Hibernate ORM 7.2 — Flushing](https://docs.hibernate.org/orm/7.2/userguide/html_single/#flushing): AUTO/COMMIT flush, synchronization before queries and commit.
- [Hibernate ORM 7.2 — Fetching](https://docs.hibernate.org/orm/7.2/userguide/html_single/#fetching): LAZY, JOIN FETCH, batch fetching, and N+1.
- [Hibernate ORM Javadoc — `Session`](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/Session.html): stateful session, persistent identity, `get`, `refresh`, `clear`, `detach`.
- [Hibernate ORM Javadoc — `StatelessSession`](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/StatelessSession.html): differences between stateless processing and stateful sessions.

When working on real projects, prioritize the user guide/Javadoc for **the exact Hibernate version** in use. The SQL examples and flush timings are models for explanation, not SQL counts measured in a specific configuration.

## Conclusion

**The persistence context is Hibernate's first-level cache and identity map.** When an entity is already managed in the context, subsequent lookups for the same persistent identity typically receive **the same Java instance**, rather than being forced to query the database again. Consequently, repeated `find()` calls can avoid new SQL, and state just modified in Java can be seen immediately even before `flush()`.

However, the L1 cache is only valid within **the scope of one persistence context**. JPQL, aggregate queries, lazy associations, flushes, locks, or refreshes can still issue SQL; two independent `EntityManager`s have separate L1s; bulk/native SQL and updates from other transactions can make managed state stale. Use `refresh()`, `detach()`, `clear()`, transaction scoping, and optimistic locking intentionally, while observing actual logs/Statistics to understand precisely **when Hibernate reuses an object, when it needs to read the DB, and when state needs synchronization**.
