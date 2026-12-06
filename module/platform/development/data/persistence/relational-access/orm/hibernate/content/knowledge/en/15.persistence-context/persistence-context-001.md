# One Entity per Identifier Within the Same Persistence Context

One of the most important guarantees of Hibernate ORM is: **within the same persistence context, each managed entity identifier corresponds to a single managed entity object**. If you load the same book multiple times using the same `EntityManager`/`Session`, Hibernate does not create an additional independent managed copy for that book. Different parts of your code receive the same tracked entity state.

This property is commonly called the **identity guarantee** or **identity map** of the persistence context, and it is also the foundation of the **first-level cache**, dirty checking, and entity relationship management. Understanding its scope properly helps explain why repeated `find()` calls can return the same Java reference, why `merge()` returns a different object from the one passed in, and why two different transactions can still make conflicting updates to the same database row.

This lesson uses Jakarta Persistence (`jakarta.persistence.*`) and Hibernate ORM 6.x. The terms JPA `EntityManager` and Hibernate `Session` are mentioned side by side when referring to a standard persistence context; the two APIs have differences in methods, bootstrapping, and transaction integration.

## 1. What Is a Persistence Context?

A **persistence context** is the scope within which Hibernate tracks a set of **managed** entities. It does not merely hold cached objects; it also maintains information that helps the ORM manage work:

- **Entity identity and identity map:** knows which instance represents an entity identity.
- **Managed state:** snapshot, identifier information, version, loading state, and unsynchronized changes.
- **Relationships and collections:** associations between managed entities, collection state, and lazy loading capability.
- **Dirty checking and flush:** compares or tracks changes to decide which DML statements need to be sent to the database.
- **Unit of work:** coordinates loaded, newly created, and removed objects as well as related operations within the session scope.

The persistence context of an `EntityManager` corresponds to the first-level cache of a standard Hibernate `Session`. The term "cache" can be misleading: **it is an identity and state management structure**, not a system-wide shared query result cache.

~~~mermaid
flowchart TD
    DB[(books: id 101, 102)]
    EM1[EntityManager A / Session A]
    PC1[Persistence Context A]
    E1["Book#101 → Java object A1"]
    E2["Book#102 → Java object A2"]
    EM2[EntityManager B / Session B]
    PC2[Persistence Context B]
    E3["Book#101 → Java object B1"]
    EM1 --> PC1
    EM2 --> PC2
    PC1 --> E1
    PC1 --> E2
    PC2 --> E3
    PC1 <--> DB
    PC2 <--> DB
~~~

The same row `books.id = 101` can exist as **A1** in context A and **B1** in context B. A1 and B1 are two different Java objects, yet each context manages only one entity instance for that identity.

### 1.1. Understanding "One Identifier" Precisely

The key of the identity map is the **entity identifier according to the mapping metadata**, not just a standalone numeric ID value. Conceptually, you need to know:

1. **Entity type/mapping**: a `Book` with ID 101 and a `Customer` with ID 101 are two different entity identities.
2. **Primary key value**: simple like `Long 101` or a composite key like `OrderLineId`.
3. **Tenant scope and persistence model** if the application uses multitenancy: the same ID in another tenant may point to a different record; proper configuration and scoping are required.

Within an inheritance hierarchy, the root and subclasses share the identity of the actual entity. Hibernate uses metadata to ensure it does not manage two conflicting entity versions of the same entity identity within the same context.

The core point is **not** "there is only one object for ID 101 across the entire application", but rather **each persistence context has one managed representation for one entity identity**.

## 2. Example Entity to Observe the Identity Guarantee

Suppose we have a `books` table:

~~~sql
create table books (
    id bigint primary key,
    title varchar(200) not null,
    version bigint not null
);

insert into books (id, title, version)
values (101, 'Hibernate Basics', 0);
~~~

Corresponding entity:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "books")
public class Book {

    @Id
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    @Version
    private long version;

    protected Book() {
        // Constructor for JPA.
    }

    public Book(Long id, String title) {
        this.id = id;
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Title is required");
        }
        this.title = newTitle;
    }

    public long getVersion() {
        return version;
    }
}
~~~

The example uses an **application-assigned** ID for ease of observation. `@Version` is used later to distinguish in-memory identity from optimistic locking across transactions. Database configuration and `EntityManagerFactory` are assumed to be already set up.

## 3. Calling `find()` Twice in the Same Context

~~~java
EntityManager em = entityManagerFactory.createEntityManager();

try {
    em.getTransaction().begin();

    Book first = em.find(Book.class, 101L);
    Book second = em.find(Book.class, 101L);

    System.out.println(first == second); // true if the entity exists.
    System.out.println(em.contains(first)); // true

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

When both `find()` calls use **the same open `EntityManager`**, Hibernate manages a single `Book` instance with identity `(Book, 101)`. The result of `first == second` is `true` (assuming the row exists and has not been detached/cleared between the two calls).

One way to visualize this:

~~~text
Persistence Context A
  Entity identity (Book, 101)
               │
               └── Book instance X
                    ↑         ↑
                  first     second
~~~

The two variables `first` and `second` are **not two copies**. If you modify a property through the first variable, the second variable sees the state of the same object:

~~~java
first.rename("Hibernate in Practice");
System.out.println(second.getTitle());
// Hibernate in Practice
~~~

There is no need to call `merge(first)` because `first` is already a managed entity. Inside a writable transaction, Hibernate can flush the change on commit according to the flush mode and configuration, combined with `@Version` to protect concurrent updates.

### 3.1. Why Does This Guarantee Matter?

If the ORM created two different managed copies for the same row ID 101, application code could:

- Change `title` on the first copy.
- Change `title` to another value on the second copy.
- Not know which copy reflects the final state at flush time.

The identity map makes Hibernate track **one representation** for an entity identity within a unit of work; references to that entity all see the same in-memory changes. This makes dirty checking and relationships between entities semantically consistent.

The identity guarantee **does not mean** the entity is locked against all other transactions; it only describes state within one persistence context.

## 4. First-Level Cache Differs from Query Cache and Second-Level Cache

| Mechanism | Scope | What Does It Hold? | Meaning of "Same Instance" |
| --- | --- | --- | --- |
| **First-level cache/persistence context** | One `Session`/`EntityManager` | Managed entities and state serving the unit of work | Has an identity guarantee within the same context |
| **Second-level cache (L2)** | Typically tied to `SessionFactory` and a cache region/provider | Entity/collection data/cache entries as configured | Different sessions still construct **separate managed instances** |
| **Query cache** | Per Hibernate/cache provider configuration | Query result info/cache keys, working with the entity cache | No guarantee of sharing the same object instance across sessions |
| **Application cache** | Defined by the application | DTOs/objects depending on design | Does not inherently have persistence context semantics |

The **first-level cache exists by default** with a standard Hibernate `Session` and does not require enabling the L2 cache. Hibernate can fetch entity data from the L2 cache if appropriately configured, but session A and session B still have two separate contexts.

### 4.1. Repeated `find()` Differs from Repeated HQL Queries

~~~java
Book book = em.find(Book.class, 101L);

Book fromQuery = em.createQuery(
        "select b from Book b where b.id = :id",
        Book.class
    )
    .setParameter("id", 101L)
    .getSingleResult();

System.out.println(book == fromQuery); // true in the same context.
~~~

HQL may still execute SQL to determine **which records match the condition**; the first-level cache **is not a cache of the entire result set of every query**. However, when a result row represents an identity that is already managed, Hibernate returns the **corresponding managed object**, rather than creating a second copy.

Do not conclude: "since I called `find` once, every subsequent HQL query will definitely skip SELECT". To optimize queries, you must inspect the actual SQL and consider query cache/projections/query plans as needed.

### 4.2. Multiple SQL Rows Do Not Mean Multiple Entity Instances

A query joining a collection can produce multiple SQL rows representing the same root entity:

~~~sql
-- Conceptual SQL example:
select b.id, b.title, c.id
from books b
left join book_chapters c on c.book_id = b.id;
~~~

One book with three chapters can appear in three result set rows. Hibernate needs to assemble the related rows into an object graph. **The identity map does not allow three different managed Book instances with the same identity in one context.**

The number of duplicate elements in the **query result List** depends on HQL, `distinct`, join type, and Hibernate version; Hibernate 6 has a mechanism to deduplicate root results in fetch join scenarios. Do not equate **JDBC row count**, **result list element count**, and **managed entity instance count**.

## 5. `getReference()`, Lazy Proxies, and Identity

`EntityManager.getReference(Book.class, 101L)` returns a reference to the requested entity identity. Hibernate can often create a proxy or reference without immediately querying the DB, depending on mapping, proxy support, and bytecode enhancement.

~~~java
Book reference = em.getReference(Book.class, 101L);

// getReference should not be treated as proof that the row exists.
Book loaded = em.find(Book.class, 101L);

System.out.println(loaded.getId());
~~~

Within the same context, Hibernate maintains identity and knows which reference represents that entity. However, **you should not rely on every operation on a proxy always having the same Java form or the same concrete runtime type**. Proxy classes may not match the real class with `entity.getClass()`, and when the query is issued depends on how initialization occurs.

If `getReference()` is called for a nonexistent ID, this call **is not required to check existence immediately**; an error may surface when the proxy needs to be initialized. To verify that a record actually exists in business logic, use `find()`/an appropriate query and still maintain DB constraints when creating associations with FKs.

### 5.1. Why Should You Not Use `new Book(101, ...)` as a "Reference"?

~~~java
Book managed = em.find(Book.class, 101L);
Book another = new Book(101L, "Different title");
~~~

`another` does not automatically become managed just because it has the same ID. It is a **different Java object** outside the persistence context. A newly created object is not considered a "second managed representation" when Hibernate has never taken management of it.

If you want to assign a reference without loading the full object, use the appropriate `getReference()` API. If you want to update a managed entity, modify the object returned by `find()`/a query or handle detached state through an explicit mechanism.

## 6. `persist()` and Entity Conflicts with the Same Identifier

Suppose the context is already managing `Book` 101:

~~~java
Book managed = em.find(Book.class, 101L);

Book duplicate = new Book(101L, "Other copy");

// Do not do this to update the same ID:
em.persist(duplicate);
~~~

`persist()` is meant to transition a **new entity** into the managed state to save it, not to "replace an existing managed entity with the same ID". If the persistence context already contains another instance for the corresponding entity identity, Hibernate/JPA can throw an error such as `EntityExistsException`, `NonUniqueObjectException` (in certain APIs/situations), or a `PersistenceException` upon execution/flush.

The exception type and timing depend on the API, entity state, identifier strategy, and when SQL is executed. **Do not use `persist()` to update a copy that already has an ID.**

### 6.1. Two Types of Duplication to Distinguish

**Duplicate instances within one persistence context:** the application introduces two separate Java objects with the same identity into one context. This is an identity conflict at the ORM layer; Hibernate cannot manage both at the same time.

**Duplicate primary key in the database:** the application introduces an ID that already exists in the DB in another transaction, but the context has not loaded that row. The error may only appear on `INSERT` when the DB rejects the duplicate PK. Not every duplicate PK error originates from the identity map.

Similarly, a `unique constraint` on `email` can be violated by **two entities with different IDs**. The identity map keys by **entity primary key** and does not automatically guarantee uniqueness of every business field.

## 7. `merge()` and Two Objects with the Same ID: The Most Confusing Point

A previously read object can become **detached** when the `EntityManager` closes or the entity is detached. It still holds its ID and Java data, but it is no longer tracked by the old context.

Example:

~~~java
Book detached;

EntityManager firstEm = entityManagerFactory.createEntityManager();
try {
    detached = firstEm.find(Book.class, 101L);
} finally {
    firstEm.close();
}

// detached is a Java object that still exists,
// but is no longer managed in the closed EntityManager.
detached.rename("Edited outside session");
~~~

Suppose a new context is opened:

~~~java
EntityManager secondEm = entityManagerFactory.createEntityManager();
try {
    secondEm.getTransaction().begin();

    Book managed = secondEm.merge(detached);

    System.out.println(managed == detached); // false in this example.

    secondEm.getTransaction().commit();
} catch (RuntimeException ex) {
    if (secondEm.getTransaction().isActive()) {
        secondEm.getTransaction().rollback();
    }
    throw ex;
} finally {
    secondEm.close();
}
~~~

**`merge(detached)` returns a managed instance** that receives the copied state according to merge rules. The `detached` argument **remains detached**; the exact object is not moved into the new context. If the new context already has `Book` 101, merge can copy the state into the existing managed instance and return that same instance.

~~~text
Outside Persistence Context B:
  detachedBook (Book, ID 101)
        │
        │ merge (copy state)
        v
Persistence Context B:
  managedBook (Book, ID 101)  ← unique in B
~~~

The simultaneous existence of `detachedBook` and `managedBook` **does not break the identity guarantee**: only one of them is inside context B in the managed state.

### 7.1. Do Not Keep Modifying the Detached Object After `merge()` Expecting Auto-Flush

~~~java
Book managed = em.merge(detachedBook);

// Correct: continue working with managed inside the transaction.
managed.rename("Final title");

// Do not modify only detachedBook and expect Hibernate to track it:
detachedBook.rename("Untracked title");
~~~

Hibernate tracks `managed`, not `detachedBook`. If you want to synchronize subsequent changes on a detached object, you must perform an intentional operation and understand the possibility of overwriting state.

### 7.2. `merge()` Is Not an Unconditional Solution for API Payloads

Suppose a client sends a detached object constructed from JSON containing only `id` and `title`, while the entity has other fields that the client did not send. `merge()` may copy the state of the fields considered present in the object, unintentionally overwriting existing data.

A typically safer approach for business PATCH/updates:

~~~java
Book managed = em.find(Book.class, request.bookId());

if (managed == null) {
    throw new IllegalArgumentException("Book not found");
}

managed.rename(request.title());
// Only modify allowed fields in the current transaction.
~~~

`request` in this example is a validated DTO/command and not a managed entity. When business logic requires concurrency control, combine this with a version check and an appropriate policy. The identity map ensures a unique instance within the context; **it does not automatically solve clients sending stale state**.

### 7.3. Merging Multiple Detached Copies in One Graph

If an object graph passed to `merge()` contains **multiple different objects with the same entity identity**, Hibernate can detect **entity copies**. Depending on configuration, Hibernate may reject it or handle it specially (`hibernate.event.merge.entity_copy_observer`). You should not arbitrarily enable permissive modes to "fix" duplicate graph data: if two copies carry different states, choosing the final value can be unpredictable for business logic.

Deduplicate DTOs/graphs by ID before building entities, or apply changes on a single loaded managed instance.

## 8. Entity Lifecycle and Identity Boundaries

| State / Operation | Is the Object Managed by the Context? | Impact on the Identity Rule |
| --- | --- | --- |
| `new Book(...)` | **Transient/new**, not managed | Heap objects with the same ID are not yet a managed conflict |
| `persist(newEntity)` | Entity enters managed state per JPA rules | Context manages one representation per identity; may error on conflict |
| `find(Entity.class, id)` | Returns managed entity if it exists | If that identity already exists, uses the corresponding managed instance |
| `getReference(...)` | Returns a reference tied to the context, possibly a proxy | Reference initialization and runtime type depend on Hibernate semantics |
| `detach(entity)` / `Session.evict(entity)` | Object is no longer managed in that context | Another managed instance with the same ID can be loaded/attached afterward |
| `clear()` | Detaches **all** managed entities from the context | Identity map is emptied; old Java references still exist detached |
| `close()` | Ends the `EntityManager`/`Session` | No active persistence context remains; external objects become detached |
| `merge(detached)` | Returns a managed instance; argument does not become managed itself | Ensures only one managed representation in the target context |
| `remove(managed)` | Transitions entity state to removed in JPA lifecycle | Has its own management/deletion rules; do not use remove to "swap instances" |
| `refresh(managed)` | Managed entity continues to be tracked | Reloads state from DB; does not create a new copy replacing the managed object |

### 8.1. `clear()` Creates a New Identity Boundary Within One EntityManager

~~~java
Book beforeClear = em.find(Book.class, 101L);

em.clear(); // beforeClear becomes detached.

Book afterClear = em.find(Book.class, 101L);

System.out.println(beforeClear == afterClear); // false, typically.
System.out.println(em.contains(beforeClear));   // false
System.out.println(em.contains(afterClear));    // true
~~~

This does not contradict the rule of one managed instance per identity: **at the time `afterClear` is managed, `beforeClear` is already detached**.

Warning: `clear()` can discard pending unflushed changes. If you have modified an entity and want to save it, flush/commit within an appropriate transaction before clearing, or intentionally discard the changes. Calling `clear()` to "resolve an identity conflict" without understanding what data will be lost is risky.

### 8.2. Transaction Commit Does Not Necessarily Close the Session

An application-managed `EntityManager` can remain open after `commit()`; the persistence context does not necessarily disappear just because a transaction ends. An extended persistence context can even live across multiple transactions depending on its configuration/scope.

In the typical Spring `@Transactional` model using a transaction-scoped persistence context, the framework releases the context at the appropriate boundary. Therefore, it is more accurate to say **"within the same persistence context"**, rather than assuming "within the same transaction" or "within the same HTTP request" in every case.

## 9. Same ID Across Two Different Persistence Contexts

~~~java
EntityManager emA = entityManagerFactory.createEntityManager();
EntityManager emB = entityManagerFactory.createEntityManager();

try {
    Book bookA = emA.find(Book.class, 101L);
    Book bookB = emB.find(Book.class, 101L);

    System.out.println(bookA == bookB); // false in the standard model.
    System.out.println(bookA.getId().equals(bookB.getId())); // true
} finally {
    emA.close();
    emB.close();
}
~~~

Each `EntityManager` has its own persistence context, so the same DB row is represented by **two independent managed instances**. Comparing IDs tells you they refer to the same logical entity identity within the corresponding persistence unit and tenant, but it does not make them the same Java object.

Do not pass `bookA` to `emB.persist(bookA)` to "sync" two contexts. If you need to update in B, load and modify B's managed instance or use `merge()` with an understanding of state copying and versions.

### 9.1. Two Persistence Contexts, Two Potentially Different States

~~~text
T0: DB Book#101 title = "Original", version = 0

Context A: Book#101 title = "Original"
Context B: Book#101 title = "Original"

A changes title to "From A" and commits.

Context B may still hold "Original".
~~~

Context B does not automatically update when A commits. The first-level cache guarantees **identity within B**, not continuous freshness against the DB. To synchronize, use an appropriate transaction scope, `refresh()`, or an intentional reload.

If B also modifies the same entity and commits, `@Version` can help detect update conflicts instead of silently overwriting.

## 10. The Identity Map Is Not a Concurrency Locking Mechanism

~~~mermaid
sequenceDiagram
    participant A as Context A / Tx A
    participant DB as Database
    participant B as Context B / Tx B
    A->>DB: SELECT Book#101, version=0
    B->>DB: SELECT Book#101, version=0
    A->>A: rename("A")
    B->>B: rename("B")
    A->>DB: UPDATE ... version=1 WHERE version=0
    DB-->>A: Success
    B->>DB: UPDATE ... version=1 WHERE version=0
    DB-->>B: No matching row with version=0
    B-->>B: Optimistic-lock conflict
~~~

Each context **does** have exactly one managed instance of `Book#101`, yet two transactions can still conflict. These are two separate issues:

| Issue | Scope | Appropriate Solution |
| --- | --- | --- |
| Duplicate managed instances for one identity | **Internal to one persistence context** | Hibernate's identity map and lifecycle APIs |
| Concurrent updates/lost updates | **Across transactions** | `@Version`, locking, isolation, conflict policy |
| Stale managed entity | **Context stays alive while DB changes** | Short contexts, intentional `refresh`/clear/reload |
| Same ID in two tenants | **Tenant and schema scope** | Proper tenant key design, scoping, and constraints |
| Two Java objects with equal IDs | **Application memory** | Define `equals`/`hashCode` per business purpose |

Hibernate's identity rule does not permit using a `Session` concurrently across multiple threads. Standard `Session` and `EntityManager` instances are **not thread-safe**. One context needs one clearly bounded owner/unit of work, even though it always manages one instance per identity.

## 11. `equals()`, `hashCode()`, and the `==` Comparison

The identity guarantee often causes learners to confuse three concepts:

1. **Java reference identity (`a == b`):** two variables point to the same Java object.
2. **Business/entity equality (`a.equals(b)`):** defined by the `equals` method; may be based on ID or business key.
3. **Persistence identity:** same entity mapping and primary key within the corresponding persistence unit/tenant scope, uniquely managed by Hibernate within one context.

**Hibernate does not automatically write `equals`/`hashCode` for your entities.** If an entity does not override them, it typically inherits `Object.equals` and compares reference identity. Within **one context**, this is often sufficient when comparing the same managed entity; across two contexts, it is insufficient to express "same DB row".

### 11.1. Example Comparing Two Instances Across Contexts

~~~java
Book bookA = emA.find(Book.class, 101L);
Book bookB = emB.find(Book.class, 101L);

boolean sameObject = bookA == bookB; // false
boolean sameIdentifier =
        bookA.getId().equals(bookB.getId()); // true
~~~

Comparing IDs is only appropriate once the ID is assigned/known. It **does not mean** both objects are managed in the same context. In multitenant applications, you must also consider tenant and identity policies if tenants use separate ID spaces.

### 11.2. Risks When `equals()`/`hashCode()` Use a Generated ID

If `@GeneratedValue` is used and a new entity does not yet have an ID, two transient objects may both have `id == null`. If `equals` only compares IDs without handling null, they might be falsely considered equal. If `hashCode` changes from when the ID is null to when the DB generates an ID, an object sitting in a `HashSet`/`HashMap` can lose the ability to be found in the right bucket.

Therefore, an equals/hashCode strategy for entities needs to handle:

- New entities without an ID yet.
- ID assigned after `persist`/flush.
- Proxy runtime types and subclasses in inheritance.
- Comparisons between detached and managed instances.
- Hash code stability while the object is inside a hashed collection.

There is no single equals/hashCode implementation optimal for every entity. When a domain has an **immutable and unique business key**, you can consider using it with full rules; if using a generated ID, design transient and proxy handling carefully. Another approach is comparing **IDs explicitly at the service layer** when the goal is only to check row references.

### 11.3. `getClass()` and Hibernate Proxies

A lazy entity proxy can be a proxy class subclassing the entity class. Therefore, `a.getClass() == b.getClass()` is not always suitable for comparing entity identity across proxies. If writing a type-aware `equals`, choose a way to obtain the entity class compatible with your Hibernate version and consider the impact of proxy initialization. Do not mechanically use `instanceof` or `getClass()` when an inheritance hierarchy has multiple subclasses and complex business rules.

## 12. Relationships Between Entities and the Identity Map

Suppose there is an `Author` and multiple `Book` entities belonging to the same author:

~~~java
@Entity
class Author {
    @Id
    Long id;

    String name;
}

@Entity
class Book {
    @Id
    Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    Author author;
}
~~~

(This is an **independent mapping** used solely to illustrate associations; do not combine it verbatim with `Book` from section 2 without unifying the fields.)

When loading books with `author_id = 5` in the same context, Hibernate does not need to create a new managed `Author` for each book. They can reference the same managed target or reference/proxy corresponding to identity `(Author, 5)`. This makes the object graph more consistent: when changing a managed `Author` in the context, reference paths to the same entity reflect the same managed state.

Do not infer that accessing `book.getAuthor()` will definitely avoid SQL: it may still need to load the target for the first time or initialize the proxy. The identity guarantee speaks to **managed objects**, not a promise that all associations are already fetched.

### 12.1. Duplicate Join Rows and Object Graph Unification

With a `join fetch` query from `Author` to multiple `Book`s, the same author can appear across multiple SQL rows. Hibernate needs to assemble the collection into managed child objects and keep the root author identity unique within the context. Consistent relationships are built on the ORM's identity map and collection state, not because SQL results are inherently an object graph.

## 13. Composite Keys, Natural IDs, and Per-Tenant IDs

### 13.1. Composite Keys

Not every entity uses `Long id`. For example, an `OrderLine` entity has a composite key `(orderId, lineNumber)`:

~~~java
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {
    private Long orderId;
    private int lineNumber;

    protected OrderLineId() {}

    public OrderLineId(Long orderId, int lineNumber) {
        this.orderId = orderId;
        this.lineNumber = lineNumber;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderLineId that)) return false;
        return lineNumber == that.lineNumber
                && Objects.equals(orderId, that.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNumber);
    }
}

@Entity
public class OrderLine {
    @EmbeddedId
    private OrderLineId id;

    @Column(nullable = false)
    private String sku;
}
~~~

This snippet uses imports `jakarta.persistence.Embeddable`, `Entity`, `EmbeddedId`, `Column`. Here `OrderLine` has a persistence identity based on **two key values**. Two distinct `OrderLineId` instances with the same `orderId` and `lineNumber` must represent the same **key value** via equals/hashCode; Hibernate uses the ID mapping to locate the entity.

The "one entity per identifier" rule still applies, but **the identifier is a tuple**, not a single number.

### 13.2. Natural IDs

Suppose `Book` also has a unique ISBN code. Hibernate supports natural ID metadata like `@NaturalId`, but a natural ID **does not automatically replace the primary key** of the entity identity map. If ISBN can change, Hibernate has mechanisms to manage mutable natural IDs as configured; fundamental managed identity still relies on the entity identifier.

Two books with duplicate ISBNs due to bad data but different IDs do not automatically become the same object. Unique constraints and business rules are needed to prevent duplicate natural keys.

### 13.3. Multitenancy

If two tenants both have book ID 101 representing two different books, the system must define how data and sessions are isolated per tenant. Hibernate multitenancy provides mechanisms to select the tenant at the session/factory/mapping level depending on the model. One context is not a place to arbitrarily mix entities from multiple tenants; the identity guarantee does not eliminate the need to enforce **tenant isolation** with proper configuration and schema.

## 14. How Long Does a Persistence Context Live?

Context scope determines **how long the identity guarantee remains in effect** and the cost of holding managed state.

| Model | Characteristics | Impact |
| --- | --- | --- |
| Session/transaction per unit of work | Open context for a business operation, flush/commit, and end | Easy to reason about, reduces stale state and memory growth |
| Session per HTTP request / Open Session in View | Context may live until response completion | Lazy loading in the view layer can trigger unexpected SQL |
| Extended persistence context | Context lives across multiple transactions in stateful workflows | Identity persists longer, but stale state/concurrency are harder to control |
| Chunked batch processing | Context and transaction manage a bounded number of entities | Preserves identity within the chunk, reduces memory pressure |
| Single context for the entire application | Very long-lived session used across many requests/threads | **Unsuitable**: stale state, memory growth, thread safety, resource leaks |

In web services using Spring Data JPA, a `@Transactional` method typically serves as the boundary for an EntityManager/persistence context to participate in the current transaction. You should not store an actual `Session` in a singleton and reuse it for all requests.

### 14.1. Spring `@PersistenceContext` and Proxies

~~~java
@Service
public class BookService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void renameBook(long id, String title) {
        Book book = em.find(Book.class, id);
        if (book == null) {
            throw new IllegalArgumentException("Book not found: " + id);
        }

        book.rename(title);
    }
}
~~~

Corresponding imports: `jakarta.persistence.EntityManager`, `jakarta.persistence.PersistenceContext`, `org.springframework.stereotype.Service`, and `org.springframework.transaction.annotation.Transactional`.

In standard Spring JPA integration, the field injected via `@PersistenceContext` may be a **shared EntityManager proxy** forwarding calls to the EntityManager bound to the current transaction. This **does not** mean the same real persistence context is shared across all requests. The identity guarantee still applies to the actual EntityManager/context used to handle each unit of work.

If a `@Transactional` method is called internally within the same bean (self-invocation), the transaction proxy might not intercept it as expected. You must understand the framework's AOP/transaction boundaries rather than relying on the annotation name as an absolute guarantee.

## 15. First-Level Cache and Stale State

Suppose Context A loads `Book#101`, and then transaction B uses native SQL or another session to change the title. If Context A calls again:

~~~java
Book again = emA.find(Book.class, 101L);
~~~

it may receive the same managed object holding the old state, because the identity map already has that entity. **It does not automatically re-read the DB just because `find` is called again.**

### 15.1. Explicit `refresh()`

~~~java
Book book = em.find(Book.class, 101L);

// When you truly need to sync from the DB:
em.refresh(book);
~~~

`refresh` requests reloading the corresponding state according to JPA/Hibernate semantics, but you must consider transactions, locks, cascading refresh, and overwriting unflushed changes. Do not call refresh on every entity out of habit: it adds DB round trips and can discard local state that needs processing.

### 15.2. Bulk Updates and Native SQL Bypass the Identity Map

~~~java
em.createMutationQuery(
        "update Book b set b.title = :title where b.id = :id"
    )
    .setParameter("title", "Bulk title")
    .setParameter("id", 101L)
    .executeUpdate();
~~~

Bulk HQL DML goes directly to the database according to bulk query semantics. A `Book#101` entity already managed in the context may still retain the old title. Native SQL and write paths outside Hibernate can also cause stale state.

When you must use a bulk operation, decide transaction boundaries, flush before the operation, and then `clear()` or `refresh()` affected entities as appropriate. Do not automatically continue relying on old managed objects after bulk DML without understanding their state.

### 15.3. `flush()` Does Not Refresh Cached Data

`flush()` synchronizes changes from the persistence context **down to** the DB within the transaction; it does not reload the latest rows **from** the DB. `clear()` detaches all entities and clears managed state; `refresh()` reloads a specific entity. These three operations have distinct responsibilities.

## 16. Memory and Long Lifecycles

The identity map retains managed entities while the context exists. If you import 200,000 records in a standard session, Hibernate may have to hold many entries, snapshots, and action queues, causing memory usage to grow significantly.

A basic batching technique:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        int count = 0;
        for (ImportRow row : inputRows) {
            session.persist(toBook(row));

            if (++count % 50 == 0) {
                session.flush();
                session.clear();
            }
        }

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

`ImportRow`, `inputRows`, `toBook`, and the Hibernate imports are illustrative components. Periodic `flush/clear` helps limit the number of managed entities, but **does not split one transaction into multiple transactions**: everything can still roll back together. For long jobs, split into multiple chunks with separate transactions if business requirements allow; each chunk has its own identity map.

In Hibernate, `StatelessSession` provides an API without a persistence context/first-level cache in the sense of a standard `Session`; it suits certain batch workloads but differs in dirty checking, cascading, and collection management. Do not use `StatelessSession` when the application relies on the "one managed entity per identity in the persistence context" rule, as it does not manage a context that way.

## 17. Common Errors Related to Entity Identity

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| `find(Book.class, id)` returns the same old reference | Identity map holds the managed Book | Context scope, refresh/clear/reload |
| Repeated HQL query still executes SQL | First-level cache is not a query result cache | SQL query, projections, dedicated query cache |
| `NonUniqueObjectException` / `EntityExistsException` | Two different Java objects are being attached/persisted with the same identity | `persist`, Hibernate `update`/`saveOrUpdate` (if API/version supports), ID assignment |
| `merge()` does not change the argument object to managed | Merge copies state and returns a managed result | Use the return variable from `merge` |
| Updates on a detached object are not flushed | Entity was detached/cleared/closed or loaded by another context | `contains`, transaction boundaries, merge/load-and-patch |
| After `clear()`, reloading yields a different object | Previous managed instance was detached | Identity boundary changed validly |
| Two requests load the same ID without the same reference | Two independent contexts | Identity guarantee is only per context |
| Stale entity after native SQL/bulk update | Persistence context does not auto-sync with out-of-lifecycle DML | Flush/refresh/clear as needed |
| `equals/hashCode` loses elements in `HashSet` | Hash code changes when generated ID goes from null to a value | Design equality for transient/managed/detached |
| Lost update despite no duplicate instance in context | Two transactions concurrently modify the DB row | `@Version`, locking, isolation |
| Memory grows during long batch | Persistence context holds too many managed entities | Chunking, `flush/clear`, short scope |
| Proxy has a different class from entity class | Hibernate created a lazy proxy | `getClass` behavior, equals, lazy initialization |

**After a JDBC/ORM exception during flush/commit**, roll back the transaction and discard the failed `Session`/`EntityManager`. Do not try to fix a few objects and keep using a broken context as if its state and action queue were still safe.

## 18. Three Common Design Scenarios

### 18.1. Controller Reading the Same Entity Across Multiple Repositories

An application service within one transaction might call `BookRepository.findById(101)`, and later another method in the same persistence context loads `Book#101` again. Both operations can receive the same managed instance; if the first method modifies the title, the second method can see the modified title even before SQL is flushed.

This is appropriate behavior for a unit of work. However, if two repositories independently open two different `EntityManager`s, the identity guarantee **does not bridge across two contexts**. Design transaction boundaries at the service layer to maintain consistent semantics.

### 18.2. A REST Request Sending the Same Book ID in Two JSON Positions

Suppose a payload contains the same ID 101 in two nested objects with different titles. Deserializing JSON creates two Java objects, **which does not mean both will become managed**. If you merge the entire graph, the application may run into entity copy conflicts or overwritten values.

Better approach: deserialize into a command DTO, check whether duplicate IDs or conflicting data appear, then load **one managed Book#101** inside a transaction and apply the business-approved changes.

### 18.3. Two Workers Processing Book#101 in Parallel

Each worker should have its own session/transaction. They do not share the same managed instance, even with the same ID. DB concurrency is handled via versions, unique constraints, locking, and bounded retries. Do not pass a `Session` or a mutable managed entity across threads as a way to synchronize work.

## 19. Self-Check Exercises

**Exercise 1.** In an open `EntityManager`, call `find(Book.class, 101L)` twice without `clear/detach`. If the row exists, what is `a == b`? Why?

**Exercise 2.** Call `em.clear()`, then reload ID 101. Does the previous object still participate in dirty checking?

**Exercise 3.** Two `EntityManager`s both load ID 101. Why does `a != b` still not violate the identity map rule? If both transactions rename it, what additional mechanism is needed?

**Exercise 4.** `Book detached` is passed into `merge()`. Which object does Hibernate manage next: the argument or the return value?

**Exercise 5.** After a bulk update query on `Book#101`, the EntityManager still holds a managed Book with the old title. Why can `find` return the old title, and what operation is appropriate to reload it?

**Exercise 6.** An entity has a natural key ISBN and primary key `id`. If ISBN duplicates while `id` differs, does Hibernate's identity map treat them as one entity?

**Exercise 7.** Why can `equals()` based on a generated ID break a `HashSet` if the hash code changes after `persist`?

Hints: (1) same managed instance, `true`; (2) old object is detached, no longer undergoes dirty checking; (3) separate contexts, requires optimistic/pessimistic locking or concurrency policy; (4) the return value; (5) bulk DML does not sync managed state, use controlled `refresh/clear`; (6) no, identity fundamentally relies on the entity identifier; (7) hashed collections require a stable hash code while the object resides in the collection.

## 20. Takeaways and References

- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): sections on persistence context, entity states, flushing, working with detached entities, and caching.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): `EntityManager` contract, entity identity, `find`, `getReference`, `persist`, `merge`, `detach`, `clear`, `refresh`, and transaction-scoped/extended persistence contexts.
- [Hibernate ORM Documentation](https://hibernate.org/orm/documentation/): choose the user guide and migration guide for the exact Hibernate version you are running.

**Rule to remember:** Hibernate manages **one managed representation per entity identity in each persistence context**. It enables different parts of code within the same unit of work to operate on consistent entity state and serves as the foundation for dirty checking. When the context closes or an entity is detached, the Java object still exists but is no longer managed; another context can create a new representation. This rule **does not replace** optimistic locking across transactions, nor does it guarantee that every query skips SQL or that data in the context automatically updates alongside the DB.
