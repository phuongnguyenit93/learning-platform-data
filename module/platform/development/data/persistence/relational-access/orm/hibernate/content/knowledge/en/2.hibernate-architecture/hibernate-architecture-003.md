# Persistence Context, First-Level Cache, and Object Identity Mechanism

In Hibernate's architecture, the **Persistence Context** is where Hibernate tracks entities currently managed within a session. It bridges the Java object model and relational data, ensuring that the same record is represented consistently within a session scope, while also supporting the *first-level cache*, *dirty checking*, and SQL synchronization on *flush*.

After this lesson, you will be able to explain why two lookups by the same primary key usually return the exact same Java object, distinguish the Persistence Context from the second-level cache, recognize when Hibernate queries or updates the database, and choose properly among `find`, `persist`, `merge`, `detach`, `clear`, and `refresh` in real-world scenarios.

## 1. Where Does the Persistence Context Live in Hibernate?

A Java application works with entities using `EntityManager` (Jakarta Persistence/JPA API) or `Session` (Hibernate API). Each stateful `EntityManager`/`Session` is typically associated with its own **Persistence Context**. Hibernate uses it to track entities in the *managed* state.

```mermaid
flowchart TD
    APP["Application Code / Service"] --> API["EntityManager (JPA) / Session (Hibernate)"]
    API --> PC["Persistence Context"]
    PC --> ID["Entity identity map"]
    PC --> STATE["Entity state and loaded data"]
    PC --> ACTION["Changes pending synchronization"]
    API --> FLUSH["Flush: generate and execute SQL when needed"]
    FLUSH --> DB[("Relational Database")]
    API --> QUERY["SELECT / JPQL / Criteria"]
    QUERY --> DB
    QUERY --> PC
```

A useful architectural view:

- **Entity** is the business object mapped to tables, columns, and relationships.
- **Persistence Context** manages entities and current in-memory state for the working session.
- **Hibernate Session** coordinates loading entities, tracking changes, and sending SQL.
- **Transaction** determines whether data changes are committed or rolled back; it is not strictly synonymous with the Persistence Context lifecycle.

In the common case, Spring manages an `EntityManager` bound to the transaction of a `@Transactional` method. When the method finishes, the transaction ends and its associated Persistence Context is closed. However, JPA also has an *extended persistence context*, and an application-managed `EntityManager` can live longer than a single transaction. Therefore, you should distinguish **Persistence Context boundaries** from **transaction boundaries**.

### What Does the Persistence Context Store?

Conceptually, Hibernate needs at least three groups of information:

1. **Entity identity:** the key to look up a managed object, typically based on entity type and primary key (along with mapping/tenant context if any).
2. **Managed state:** the Java object, lifecycle state, loaded values, and metadata needed for dirty checking, versioning, and lazy loading.
3. **Operations to synchronize:** insert, update, and delete operations coordinated for execution at the appropriate time.

In traditional stateful Hibernate implementations, internal concepts such as `EntityKey`, `EntityEntry`, and `ActionQueue` participate in this work. These are helpful implementation details for reading logs or source code, but applications should interact through JPA/Hibernate APIs rather than depending on those internal classes.

**The Persistence Context is broader than a cache:** it not only remembers read data, but is also responsible for guaranteeing object identity and tracking changes to be written to the database.

## 2. Object Identity Mechanism (*Identity Map*)

Suppose the `books` table has a row:

| id | title | version |
| --- | --- | --- |
| 42 | Hibernate Essentials | 0 |

Within the same Persistence Context, Hibernate must avoid creating two independent *managed* instances representing the same entity identifier. If two objects both represented `Book#42` and each was modified differently, the state to write to the database would be ambiguous.

Hibernate solves this with an **identity map**: once an entity is managed, subsequent accesses to the same identifier reuse that object.

```text
Persistence Context A
    (Book, id=42) -> Book object @A
    (Book, id=57) -> Book object @B

find(Book.class, 42) -> @A
find(Book.class, 42) -> @A

Persistence Context B
    (Book, id=42) -> Book object @C

@A == @A -> true
@A == @C -> false, even for the same Book#42 record
```

### Three Commonly Confused Concepts

| Concept | Explanation | Example |
| --- | --- | --- |
| **Database identity** | Row identifier in a table | `books.id = 42` |
| **Object identity** | The exact same Java object | `a == b` |
| **Logical equality** | Two objects considered equal according to `equals()` | `a.equals(b)` |

Important rule: **the same entity identity within the same Persistence Context has only one managed entity instance representing it**. This explains why `a == b` is true when `a` and `b` are both results of loading `Book#42` in the same Persistence Context through normal entity access paths.

That rule **does not** guarantee `==` across two different Persistence Contexts. Nor does it dictate how `equals()` and `hashCode()` are implemented. With lazy proxies, entity inheritance, or bytecode enhancement, you also need to pay attention to Java types and how proxies are initialized; use the identity management rule as the baseline rather than assuming every operation on a proxy behaves identically by reference to a plain object.

### Example: Loading Twice Returns the Same Object

Define a minimal entity using Jakarta Persistence:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @Version
    private Long version;

    protected Book() {
        // JPA requires a no-arg constructor.
    }

    public Book(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }
}
```

Inside a transaction, assuming `Book#42` already exists:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void demonstrateIdentity() {
        Book first = em.find(Book.class, 42L);
        Book second = em.find(Book.class, 42L);

        if (first == null) {
            throw new IllegalStateException("Book#42 does not exist");
        }

        System.out.println(first == second);     // true
        System.out.println(em.contains(first));   // true

        Book fromQuery = em.createQuery(
                "select b from Book b where b.id = :id", Book.class)
            .setParameter("id", 42L)
            .getSingleResult();

        System.out.println(first == fromQuery);   // true
    }
}
```

Here:

- The first `find` typically requires a `SELECT`, if the entity is not yet in the Persistence Context and not satisfied by an eligible cache source.
- The second `find` immediately retrieves the managed object; normally no additional `SELECT` is needed.
- The JPQL query may still run `SELECT` to determine results. When mapping the returned row into an entity, Hibernate uses the **already managed object** for `Book#42`, so `fromQuery == first`.

A JPQL query running SQL **does not mean** Hibernate constructs a brand-new object from scratch. Conversely, an entity sitting in the first-level cache **does not mean** every JPQL/Criteria query skips SQL.

## 3. What Is the First-Level Cache?

The **First-level cache (L1)** is the ability to keep managed entities inside the Persistence Context. It is built into a regular Hibernate `Session` (*stateful session*) and does not require enabling a separate cache configuration.

The process of finding an entity by primary key can be understood as follows:

```mermaid
flowchart TD
    A["find(Book.class, 42)"] --> B{"Entity already managed\nin Persistence Context?"}
    B -- "Yes" --> C["Return existing managed instance"]
    B -- "No" --> D["Check eligible data source\n(may include L2 cache)"]
    D --> E["If needed, SELECT from database"]
    E --> F["Hydrate and register entity as managed"]
    F --> G["Return managed instance"]
```

Several important properties:

- **Scope:** L1 belongs to a single Persistence Context, not shared application-wide.
- **Key:** based on entity identity, not simply an SQL string.
- **Object consistency:** repeating `find` on the same identifier returns the managed entity along with any unflushed in-memory changes.
- **Not an LRU/TTL cache:** L1 does not automatically assign lifetimes or evict entities on expiration like Redis or general-purpose caches.
- **Does not replace the database:** if an entity is not yet managed, Hibernate may need to query the database; when the Persistence Context closes, its managed entities are no longer managed there.

**The L1 cache is not a general SQL query result cache.** It does not know whether every `select ... where ...` statement can be answered solely from a few entities in memory. Hibernate can still execute queries to determine matching records.

### An Illustrative Trace

Assume second-level cache is disabled and `Book#42` is not in the Context at the start:

| Step | Statement | Expected SQL | Returned object |
| --- | --- | --- | --- |
| 1 | `a = em.find(Book.class, 42L)` | Issues `SELECT` | `@A` |
| 2 | `b = em.find(Book.class, 42L)` | No new `SELECT` | `@A` |
| 3 | `c = em.find(Book.class, 57L)` | May issue `SELECT` | `@B` |
| 4 | `em.clear()` | Not necessarily any SQL | Detaches all entities from Context |
| 5 | `d = em.find(Book.class, 42L)` | Usually issues new `SELECT` | `@D` |

After step 4, `a` is still a Java object existing in application memory, but it is **detached**; `d` is a new managed instance. Therefore `a == d` is `false` in this typical example.

## 4. Entity Lifecycle and Managed State

The Persistence Context manages entities by state. You should distinguish clearly:

| State | Meaning | Transition examples |
| --- | --- | --- |
| **Transient / new** | Java object not attached to a Persistence Context, not yet a managed entity | `new Book("JPA")` |
| **Managed / persistent** | Entity currently managed by a Persistence Context; changes can be detected by dirty checking | `em.persist(book)` or `em.find(...)` |
| **Detached** | Entity that was previously managed but no longer belongs to the current Context | `em.detach(book)`, `em.clear()`, closing `EntityManager` |
| **Removed** | Entity marked for deletion when synchronized with the database | `em.remove(managedBook)` |

```mermaid
stateDiagram-v2
    [*] --> Transient: new
    Transient --> Managed: persist
    Managed --> Detached: detach / clear / close
    Detached --> Managed: merge returns managed copy
    Managed --> Removed: remove
    Removed --> [*]: flush and commit delete operation
```

The diagram is a conceptual model. A critical detail about `merge`: **merge does not turn the detached object itself into a managed one**; it copies state onto a managed instance and **returns** that instance.

Example:

```java
Book detached = em.find(Book.class, 42L);
em.detach(detached);                  // detached is no longer managed
detached.setTitle("Offline Title");

Book managed = em.merge(detached);    // obtain managed instance
System.out.println(em.contains(detached)); // false
System.out.println(em.contains(managed));  // true
System.out.println(detached == managed);   // false in this case
```

If the Persistence Context already has another managed `Book#42`, Hibernate copies `detached`'s state onto that managed object. After `merge`, you should use the **returned value** for subsequent operations.

### `persist` Does Not Mean Immediate INSERT

`em.persist(newBook)` puts the new entity into the managed state and schedules a write according to the provider's rules. The `INSERT` statement is normally synchronized at flush time, **but** key generation strategies such as `GenerationType.IDENTITY` can force Hibernate to execute `INSERT` early to retrieve the primary key. Therefore, do not rely on a rigid claim that “persist always stays only in RAM until commit.”

## 5. Dirty Checking and the *Write-Behind* Mechanism

A central benefit of the Persistence Context is that developers can modify a managed entity like an ordinary Java object, and Hibernate later detects what needs synchronization.

```java
@Transactional
public void renameBook(Long bookId, String newTitle) {
    Book book = em.find(Book.class, bookId);
    if (book == null) {
        throw new IllegalArgumentException("Book not found: " + bookId);
    }

    book.setTitle(newTitle);
    // No need to call update(book) or merge(book) because book is managed.
}
```

Conceptual progression:

1. Hibernate loads `Book` and records data needed to track state, such as a *loaded state snapshot* or information from bytecode-enhanced dirty tracking.
2. Calling `setTitle` mutates the managed object.
3. At **flush** time, Hibernate identifies changes that need to be written to the database and sends the appropriate `UPDATE`.
4. **Commit** makes the written changes official according to the transaction mechanism; **rollback** can undo SQL effects executed within the transaction.

Illustrative SQL (column names, statement count, and `WHERE` conditions depend on mappings):

```sql
select id, title, version
from books
where id = 42;

update books
set title = 'Hibernate Advanced', version = 1
where id = 42 and version = 0;
```

Because the example entity has `@Version`, Hibernate can use the version to check for concurrent updates. `@Version` belongs to *optimistic locking*, which solves a different problem from object uniqueness in the Persistence Context.

### Distinguishing Flush, Commit, and Clear

| Action | Direct meaning | Ends transaction? | Detaches managed entities? |
| --- | --- | --- | --- |
| `em.flush()` | Synchronizes current changes down to the database using SQL | No | No |
| Commit | Completes the transaction successfully, confirming changes | Yes | Depends on `EntityManager` lifecycle |
| Rollback | Cancels the database effects of the transaction | Yes | Do not continue reusing a failed Context as if nothing happened |
| `em.clear()` | Detaches all managed entities from the Context | No | Yes |
| `em.detach(entity)` | Detaches one specific entity from the Context | No | Yes, for the specified entity |

Hibernate may auto-flush before certain queries or at commit time depending on the flush mode and specific situation. `flush()` **does not** guarantee data has been committed. Conversely, calling `clear()` **is not** a substitute for flushing: unsynchronized changes may no longer be tracked for writing to the database.

```java
Book book = em.find(Book.class, 42L);
book.setTitle("New Title");

em.flush();    // synchronizes UPDATE down to DB in the current transaction
em.clear();    // book becomes detached
// The transaction can still roll back after these two statements.
```

### Why Does the Context Keep Modified Values?

```java
Book a = em.find(Book.class, 42L);
a.setTitle("Draft");

Book b = em.find(Book.class, 42L);
System.out.println(a == b);           // true
System.out.println(b.getTitle());     // "Draft"
```

The second `find` sees the same managed object, even if the `UPDATE` statement has not run yet. This is consistency of the **object model inside the Context**, not proof that the transaction has committed or that other users already see the new data.

## 6. Operations That Directly Affect the Persistence Context

### `find` and `getReference`

- `em.find(Book.class, id)` requests an entity by primary key, returning `null` if no row exists. If the entity is already managed, Hibernate reuses that object.
- `em.getReference(Book.class, id)` can return a lazy reference/proxy to defer database access until state is actually needed. Accessing properties may trigger a `SELECT`; for a nonexistent key, an error may appear when the reference is initialized.
- With proxies or bytecode enhancement, distinguish “having a managed reference” from “all entity fields having been loaded.”

Useful example when only a link is needed:

```java
Book bookRef = em.getReference(Book.class, 42L);
// May not have executed SELECT for all of Book#42 yet.
// bookRef can be used as a reference to Book in a mapped relationship.
```

### `detach`, `clear`, and `refresh`

```java
Book book = em.find(Book.class, 42L);
em.detach(book);

System.out.println(em.contains(book)); // false

Book fresh = em.find(Book.class, 42L);
// fresh is managed; book remains a detached object.
```

- `detach(book)` detaches one entity from the Context. For relationships configured with appropriate cascades, the detach effect can propagate per JPA rules.
- `clear()` detaches all managed entities. This is a strong operation; handle any unflushed changes before calling it.
- `refresh(book)` reloads the state of a **managed entity** from the database and overwrites its current in-memory values. It is useful after the database changes outside normal management; it can also discard unflushed changes on the refreshed entity.

```java
Book book = em.find(Book.class, 42L);
book.setTitle("Unsaved change");

em.refresh(book); // Reloads from database, overwriting the unflushed title.
```

### `remove` and Its Relation to the Context

```java
Book book = em.find(Book.class, 42L);
if (book != null) {
    em.remove(book); // marked for deletion, SQL DELETE synchronized when appropriate
}
```

`remove` usually takes a managed entity. If you are holding a detached object, consider loading the managed entity or merging appropriately before deleting; do not assume `remove(detached)` works the same as with a managed entity.

## 7. Which Context Holds Identity? Transaction and Session Boundaries

A misleading assumption is that “with the same id, `==` is always true.” In reality, object identity is only maintained by Hibernate **within the same Persistence Context**.

```java
Book first;
try (EntityManager em1 = emf.createEntityManager()) {
    first = em1.find(Book.class, 42L);
}

Book second;
try (EntityManager em2 = emf.createEntityManager()) {
    second = em2.find(Book.class, 42L);
}

System.out.println(first == second); // false, under normal loading
System.out.println(first.getId().equals(second.getId())); // true
```

`first` and `second` represent the same primary key but belong to two different Contexts. When `em1` closes, `first` becomes detached. Each `EntityManager` is entitled to have its own managed instance for that identifier.

### Three Common Scope Patterns

| Scenario | Typical boundary | Consequence |
| --- | --- | --- |
| Transaction-scoped `EntityManager` | Application transaction, e.g. `@Transactional` in Spring | Operations in the same Context share managed entities |
| Application-managed `EntityManager` | From `createEntityManager()` to `close()` | Context can span multiple operations; application is responsible for closing |
| Extended Persistence Context | Across multiple transactions via appropriate JPA mechanism | Entities can remain managed across conversational business steps |

In addition, **Open Session/EntityManager in View** configurations can keep the Context open during web request processing, causing lazy accesses after the service layer has ended. This mechanism affects Context lifetime, query counts, and where SQL executes. Do not treat it as the default requirement for every application.

**Do not share a stateful `Session`/`EntityManager` across threads**: these objects hold per-session mutable state and are not designed for concurrent use. To allow two parallel tasks to update the same record safely, consider transaction isolation, optimistic/pessimistic locking, and conflict handling; the identity map does not resolve contention between transactions.

## 8. Comparing First-Level Cache, Second-Level Cache, and Query Cache

| Criterion | L1 / Persistence Context | L2 / Second-level cache | Query cache |
| --- | --- | --- | --- |
| Scope | One Persistence Context | Can be shared across multiple `Session` instances in the same `SessionFactory` / cache region | Per configuration of the query result cache |
| Default state | Built into stateful `Session` | Requires configuring provider, region, and appropriate strategy | Requires explicit configuration and opt-in per query |
| Primary data | Managed entities and related state | Entity/collection state reusable across sessions | Query result information, typically keyed by identifiers and parameters |
| Preserves `==` for managed entities | Yes, within one Context | Not directly across Contexts | No |
| Dirty checking | Yes, for managed entities | Not responsible instead of Persistence Context | No |
| Effect of `clear()` | Detaches entities from L1 | Does not clear L2 by default | Does not clear query cache by default |

For example: `Book#42` can be populated from L2 instead of the database in a new session, yet Hibernate still creates/registers a **managed Java instance for the new Persistence Context**. Thus, objects in session A and session B do not become the same Java reference merely because L2 cache holds their values.

The query cache also does not “replace” the identity map. A query cache hit may supply a list of result identifiers, but Hibernate still has to resolve the corresponding entities through the Context, L2, and/or database depending on actual state.

Hibernate also provides `StatelessSession` for certain specialized tasks. It does not carry a stateful Persistence Context or dirty-checking/write-behind services the way a normal `Session` operates. It is a different API, not an on/off switch for `EntityManager`'s first-level cache.

## 9. Error-Prone Situations

### 9.1. JPQL Bulk Update/Delete Bypasses Managed Entity State

Suppose we already loaded:

```java
Book book = em.find(Book.class, 42L);
String oldTitle = book.getTitle();

em.createQuery(
        "update Book b set b.title = :title where b.id = :id")
    .setParameter("title", "Updated directly")
    .setParameter("id", 42L)
    .executeUpdate();

System.out.println(book.getTitle()); // May still be oldTitle.
```

JPQL bulk `update`/`delete` operates directly against the database and **does not go through dirty checking of individual managed entities**. Entities already in the Context can become out of sync with the database. After a bulk operation, you can `refresh` specific entities, or `clear` and reload when appropriate.

If entity changes are pending flush, consider **flushing before the bulk operation**, as well as the fact that `clear()` will detach entities. With bulk update/delete, optimistic locking/version columns also do not automatically carry the full semantics of updating individual managed entities; handle conditions/versions explicitly when required by the problem.

### 9.2. External Database Changes Do Not Automatically Refresh Entities

Another transaction or process changed `books.title`. If the current Context already manages `Book#42`, a subsequent `find` still returns the existing object; Hibernate does not re-query every time to detect external events.

```java
Book book = em.find(Book.class, 42L);
// Another task updated the corresponding row in the DB.

Book again = em.find(Book.class, 42L);
System.out.println(book == again); // true
// Values in the object may not reflect the latest DB state.
```

`refresh`, opening a new Context, or versioning/locking mechanisms may be relevant depending on requirements. Whether changes from another transaction can be read also depends on **isolation level**, transaction snapshots, and commit timing; there is no guarantee that `refresh` always sees every latest write under every isolation level.

### 9.3. Keeping a Context Open Too Long Increases Memory Usage

If tens of thousands of entities are loaded in one Persistence Context, the identity map and dirty-checking data can consume significant RAM. In batch jobs, a common technique is flushing and clearing in groups:

```java
@Transactional
public void importBooks(List<String> titles) {
    final int batchSize = 50;

    for (int i = 0; i < titles.size(); i++) {
        em.persist(new Book(titles.get(i)));

        if ((i + 1) % batchSize == 0) {
            em.flush();
            em.clear();
        }
    }

    em.flush();
    em.clear();
}
```

These operations must be weighed against cascade relationships and whether managed entities are still needed after `clear`. The `IDENTITY` strategy in the entity example can cause `INSERT` to occur early and limit JDBC batching; if bulk insert optimization is the goal, choose an appropriate ID strategy and batching setup.

### 9.4. Mistaking L1 Cache for a Solution to N+1 Queries

If 100 books are loaded and each book references a different author through a lazy relationship, accessing the authors can generate many `SELECT` statements. L1 only avoids reloading **the same already-managed entity**; it does not automatically know to load all needed relationships in a single query.

Consider `join fetch`, entity graphs, batch fetching, or tailoring queries to the use case. If many books reference the same author, L1 can help reduce repeated queries for that author, but it does not solve the N+1 phenomenon in general.

### 9.5. Accessing Lazy Relationships Outside the Context

```java
Book book = bookService.loadBook(42L);
// If the Persistence Context has closed:
book.getAuthor().getName(); // May throw LazyInitializationException.
```

This example assumes `Book` has a lazily mapped `author` relationship that has not been initialized. A detached entity can still read already-loaded fields, but accessing uninitialized data can fail because there is no longer a managing session to load more data.

The common solution is fetching the needed data **within the service/transaction scope**, using projections/DTOs or an appropriate fetch plan, rather than expecting a Context to remain open indefinitely.

### 9.6. Writing `equals()`/`hashCode()` Without Care

The identity map uses an internal identity mechanism to manage entities; do not assume default `equals()` already represents the primary key. Default `Object.equals()` is reference-based; equality by id, business key, or rules for newly created entities is a separate design decision.

With `@GeneratedValue`, a new entity may have `id == null` before a key is assigned. If `hashCode()` is computed from `id` and the object is placed into a `HashSet` before saving, a changing hash later can break set behavior. Lazy proxies and inheritance hierarchies can also affect how entity classes are compared. Choose an equality strategy consistent with the entity lifecycle and domain model.

## 10. Reading Logs to Understand What Hibernate Is Doing

When observing SQL in development, you can trace four kinds of events:

1. **Loading an entity:** looking up an unmanaged ID usually emits `SELECT` or is served by an eligible cache.
2. **Re-accessing by ID:** looking up an already-managed ID does not require a new `SELECT` for that operation alone.
3. **Modifying a managed entity:** setter calls do not necessarily send SQL immediately.
4. **Flush:** Hibernate executes `INSERT`/`UPDATE`/`DELETE` matching changes and pending operations.

Example logging configuration in Spring Boot with a compatible logging backend:

```properties
# Log SQL emitted by Hibernate
logging.level.org.hibernate.SQL=DEBUG

# Hibernate 6.x: log JDBC bind values, use only when debugging
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Loggers and output formats depend on the Hibernate version and application configuration. Bind values can contain sensitive information, so enable `TRACE` level only within controlled environments.

When reading logs, note: “same Java reference” does not necessarily mean “no SQL at all.” A JPQL query can still run SQL and return an already-managed entity; lazy loading can also send SQL to load additional relationships.

## 11. A Combined Walkthrough Scenario

Suppose we are inside a Persistence Context and `Book#42` exists:

```java
Book a = em.find(Book.class, 42L); // (1)
Book b = em.find(Book.class, 42L); // (2)

a.setTitle("Draft");               // (3)
System.out.println(b.getTitle());  // (4) Draft

em.flush();                        // (5)
em.detach(a);                      // (6)

Book c = em.find(Book.class, 42L); // (7)
System.out.println(a == c);        // (8) false

a.setTitle("Edited detached");     // (9)
Book d = em.merge(a);              // (10)
System.out.println(c == d);        // (11) true
```

Explanation:

- **(1)–(2):** `a` and `b` are the same managed instance thanks to the identity map.
- **(3)–(4):** changing a field on `a` also changes `b`; no need to wait for SQL.
- **(5):** synchronizes changes down to the database within the transaction, not yet committed.
- **(6):** `a` (and therefore `b`) leaves the Context; the Java variables still point to the old object.
- **(7)–(8):** `c` is a newly loaded/re-registered managed entity; not object `a`.
- **(9)–(11):** `merge(a)` copies the detached state onto the existing managed `Book#42` entity `c` and returns `c` itself.

After `merge`, `d` is the object you should continue modifying if you want Hibernate to track changes. If the detached object holds stale data, merging also risks overwriting newer changes; for concurrently updated data, combine with `@Version` and conflict-handling rules.

## 12. Practical Guidelines

- Identify the **Persistence Context boundaries** before predicting how many times an entity is loaded, its managed/detached state, or the result of `==`.
- When an entity is managed, modify fields directly and let Hibernate dirty-check; do not call `merge` for every change.
- Distinguish **object reuse** (L1 identity map), **cross-session state reuse** (L2), and **query result caching**.
- Proactively manage stale data after bulk SQL/JPQL or out-of-Context updates; do not assume `find` refreshes a currently managed object.
- Use `flush` to synchronize SQL at needed points, `clear`/`detach` to stop tracking when appropriate, and commit to confirm transactions.
- Control Context size in batches, fetch plans when reading relationships, and concurrency issues via locking/versioning at the transaction level.

**Remember:** The Persistence Context is the object-level *unit of work* in Hibernate. The first-level cache is one capability of the Context; the identity map keeps references consistent within a session; dirty checking and flush translate changes on managed objects into controlled SQL operations.
