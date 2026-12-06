# Creating and Closing Application-Managed EntityManager

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Persistence Unit

An `EntityManager` is an application's primary entry point into JPA's persistence mechanism: finding, adding, updating, deleting, and querying entities. When **the application creates an `EntityManager` itself from an `EntityManagerFactory`**, the application must also **determine its usage scope and close it at the right time**. This is called an *application-managed EntityManager*.

This lesson focuses on three tightly linked tasks: creating an `EntityManagerFactory` from a persistence unit, obtaining and using an `EntityManager` within a unit of work, and closing resources while handling transactions properly even when exceptions occur.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish `EntityManagerFactory`, `EntityManager`, persistence unit, persistence context, and transaction.
- Create an application-managed `EntityManager` using `EntityManagerFactory#createEntityManager()`.
- Choose appropriate open/close timing for an `EntityManager` within a task, request, or unit of work.
- Use `EntityTransaction` in a `RESOURCE_LOCAL` persistence unit, ensuring commit or rollback before closing `EntityManager`.
- Distinguish `em.close()` from `emf.close()`, as well as their effects on loaded entities.
- Avoid sharing an `EntityManager` across threads, holding an entity manager open too long, or manually closing a container-managed `EntityManager`.
- Recognize JTA/container-managed transaction cases so you do not mistakenly apply resource-local code.

## 2. Which Objects Must Be Distinguished?

```text
persistence.xml / persistence unit configuration
                    |
                    | Persistence.createEntityManagerFactory("demoPU")
                    v
         EntityManagerFactory (EMF)
         long-lived, shareable
                    |
                    | emf.createEntityManager()
                    v
              EntityManager (EM)
              short-lived, scoped to an execution flow
                    |
                    v
             Persistence Context
       manages entities currently in managed state
                    |
                    | flush when needed / on commit
                    v
           JPA Provider -> JDBC -> Database
```

| Concept | Role | Who Is Responsible for Lifecycle in Application-Managed Examples? |
|---|---|---|
| **Persistence unit** | JPA configuration unit: name, entity list, provider, transaction type, and connection properties | Application/deployment unit declares configuration |
| **EntityManagerFactory (EMF)** | Creates `EntityManager` instances per the persistence unit configuration | Application creates once or a few times, closes when application lifecycle ends |
| **EntityManager (EM)** | Interface for working with entities, queries, and the persistence context | Application creates when needed and **must close** when finished |
| **Persistence context (PC)** | Set of managed entities with identity tracking and change tracking | Bound to the application-managed EM; released when EM closes per lifecycle rules |
| **Transaction** | Boundary within which changes are committed or rolled back | With `RESOURCE_LOCAL`, controlled by application via `EntityTransaction`; with JTA, controlled by transaction manager |
| **Database connection** | Physical/logical connection for the provider to send SQL | Provider and connection pool coordinate; not one-to-one with EM |

**Two core principles:**

1. `EntityManagerFactory` is designed for concurrent use and is normally reused; initializing an EMF can involve costly provider, metadata, and connection source setup.
2. `EntityManager` is **not thread-safe**. Each task flow needs its own EM scope; never place a shared EM in a `static` field, singleton service, or servlet field.

Closing an EM means **ending use of that persistence context**—it does not shut down the database or close the entire EMF. The JPA provider may acquire and release pooled connections at different times.

## 3. How Does Application-Managed Differ from Container-Managed?

There are two common ways to obtain an `EntityManager`:

### 3.1. Application-Managed

```java
EntityManager em = emf.createEntityManager();
try {
    // Work with entities and queries.
} finally {
    em.close(); // Whoever creates the EM is responsible for closing it.
}
```

Commonly used in Java SE, CLI tools, standalone tasks, or cases where the application deliberately uses `EntityManagerFactory` even inside a Jakarta EE environment.

### 3.2. Container/Framework-Managed

```java
@PersistenceContext
private EntityManager em;
```

With this injection style, the container manages the lifecycle of the supplied entity manager. Business code **does not call `em.close()`**. In Spring applications, `@PersistenceContext` typically injects a framework-managed EntityManager proxy; actual transactions and resources are coordinated by Spring's mechanisms.

| Question | Application-Managed EM | Container-Managed EM |
|---|---|---|
| Where is EM created? | Calling `emf.createEntityManager()` | Container/framework provides via injection/proxy |
| Who closes EM? | **Application closes it** | Container/framework manages it |
| Who manages transactions? | Depends on `RESOURCE_LOCAL` or `JTA` configuration | Usually container/framework transaction manager |
| Can EM be shared across threads? | No | Do not assume the underlying EM is shared; proxy/container applies its own rules |
| When to use? | When you want explicit lifecycle control, Java SE tasks, standalone batches | Applications using framework transaction management/injection |

**Note:** "Application-managed EntityManager" describes **who creates and closes the EntityManager**, whereas "resource-local/JTA" describes **who manages transactions**. These two axes are related but **not synonymous pairs**. An application-managed EM can also participate in a JTA transaction.

## 4. Configuring a Persistence Unit for Creating EntityManagers Manually

To give the example concrete context, we will build a Java SE app saving a simple note. The code uses the `jakarta.persistence` API from modern Jakarta Persistence and a JPA provider like Hibernate ORM. You need the Jakarta Persistence API library, a compatible provider, and a JDBC driver on the classpath; simply copying the Java code without these dependencies will not run.

### 4.1. Declaring `META-INF/persistence.xml`

Place the file under `src/main/resources/META-INF/persistence.xml` if the project uses standard Maven/Gradle layout.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
               https://jakarta.ee/xml/ns/persistence
               https://jakarta.ee/xml/ns/persistence/persistence_3_0.xsd"
             version="3.0">
    <persistence-unit name="demoPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.Note</class>
        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:jpa_demo;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>

            <!-- Only for learning environments with a temporary database. -->
            <property name="hibernate.hbm2ddl.auto" value="create-drop"/>
            <property name="hibernate.show_sql" value="true"/>
            <property name="hibernate.format_sql" value="true"/>
        </properties>
    </persistence-unit>
</persistence>
```

Explanation:

- `name="demoPU"`: persistence unit identifier; must match the name passed to `Persistence.createEntityManagerFactory("demoPU")`.
- `transaction-type="RESOURCE_LOCAL"`: transactions are managed locally via `em.getTransaction()`.
- `provider`: specifies Hibernate as the JPA implementation; properties prefixed with `hibernate.` are provider features, not part of the standard API.
- `jakarta.persistence.jdbc.*`: JDBC configuration in the sample Java SE setup.
- `create-drop`: convenient only for a temporary H2 database while learning; **do not use in environments with data to keep**. Real systems should have explicit migrations and schema management strategies.

The example uses in-memory H2. For PostgreSQL, MySQL, or Oracle, change the driver, URL, credentials, and ensure schema compatibility. Real connection details should not have secrets hard-coded in shared source code.

### 4.2. Minimal Entity

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "notes")
public class Note {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String content;

    protected Note() {
        // No-arg constructor for the provider to instantiate the entity.
    }

    public Note(String content) {
        this.content = content;
    }

    public Long getId() {
        return id;
    }

    public String getContent() {
        return content;
    }

    public void changeContent(String newContent) {
        this.content = newContent;
    }
}
```

When writing `new Note("...")`, the object is only a new (transient) entity, not yet registered with a persistence context. Calling `em.persist(note)` inside an appropriate transaction causes the entity to become managed and scheduled to be saved to the database.

## 5. Creating EntityManagerFactory, Then Creating EntityManager

### 5.1. Initialization Snippet

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("demoPU");

try {
    EntityManager em = emf.createEntityManager();

    try {
        System.out.println("EM open = " + em.isOpen());
        // Operations using em go here.
    } finally {
        em.close();
    }
} finally {
    emf.close();
}
```

How to read the snippet:

1. `Persistence.createEntityManagerFactory("demoPU")` looks up the persistence unit by name, loads the provider, and creates the EMF. This is usually an application startup operation, not something repeated per query.
2. `emf.createEntityManager()` creates **a new EM** with a persistence context attached to it.
3. Perform JPA operations within the `try` scope.
4. The `finally` block ensures the application gets to close the EM even if operations throw an exception.
5. EMF is closed only when the application finishes using all EMs created from it.

Common lifecycle pattern:

```text
Application starts
  |
  +-- create EMF ----------------------+
  |                                    |
  |   Task A: create EM A              |
  |      find / write / query          |
  |      commit or rollback            |
  |      close EM A                    |
  |                                    |
  |   Task B: create EM B              |
  |      find / write / query          |
  |      commit or rollback            |
  |      close EM B                    |
  |                                    |
  +-- application stops: close EMF ----+
```

**Do not open a new EM for every entity or every `find` call within the same business unit needing a single transaction.** Instead, define the unit-of-work boundary and use one EM/transaction within that scope. Conversely, do not keep an EM alive for the entire application lifetime merely because the EMF lives that long.

### 5.2. EMF Is Usually Created Once

In a self-managed service, you can accept an EMF via constructor and open an EM per public operation:

```java
public final class NoteService {
    private final EntityManagerFactory emf;

    public NoteService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public Note findById(Long id) {
        EntityManager em = emf.createEntityManager();
        try {
            return em.find(Note.class, id);
        } finally {
            em.close();
        }
    }
}
```

This illustrates lifecycle management. The returned entity has left the persistence context when the method ends and is typically detached; it is unsuitable to rely on lazy loading outside the method. In real APIs/services, returning a DTO containing only needed data is usually clearer.

The service above **does not close the EMF itself** because the EMF is passed in and owned by the application initialization layer. Resource ownership rules should be clear: **the bootstrap creator manages `emf.close()`; the EM creator manages `em.close()`**.

## 6. Complete Example: Writing Data and Safely Closing Resources

With `RESOURCE_LOCAL`, the application uses `EntityTransaction` obtained from the EM itself. You must finish the transaction with commit or rollback **before closing the EM**.

Create class `demo.App`:

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class App {

    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("demoPU");

        try {
            Long noteId = createNote(emf, "Learn EntityManager");
            readNote(emf, noteId);
            updateNote(emf, noteId, "Understood lifecycle");
            readNote(emf, noteId);
        } finally {
            if (emf.isOpen()) {
                emf.close();
            }
        }
    }

    private static Long createNote(EntityManagerFactory emf,
                                   String content) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Note note = new Note(content);
                em.persist(note);

                tx.commit();
                return note.getId();
            } catch (RuntimeException failure) {
                rollbackIfActive(tx, failure);
                throw failure;
            }
        } finally {
            if (em.isOpen()) {
                em.close();
            }
        }
    }

    private static void updateNote(EntityManagerFactory emf,
                                   Long id,
                                   String content) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Note note = em.find(Note.class, id);
                if (note == null) {
                    throw new IllegalArgumentException(
                            "Note does not exist: " + id);
                }

                note.changeContent(content);
                // Managed entity: JPA tracks changes.
                tx.commit();
            } catch (RuntimeException failure) {
                rollbackIfActive(tx, failure);
                throw failure;
            }
        } finally {
            if (em.isOpen()) {
                em.close();
            }
        }
    }

    private static void readNote(EntityManagerFactory emf, Long id) {
        EntityManager em = emf.createEntityManager();

        try {
            Note note = em.find(Note.class, id);
            if (note != null) {
                System.out.println(
                        note.getId() + " -> " + note.getContent());
            }
        } finally {
            if (em.isOpen()) {
                em.close();
            }
        }
    }

    private static void rollbackIfActive(EntityTransaction tx,
                                         RuntimeException original) {
        try {
            if (tx.isActive()) {
                tx.rollback();
            }
        } catch (RuntimeException rollbackFailure) {
            original.addSuppressed(rollbackFailure);
        }
    }
}
```

Notable points in the example:

- **One EMF** serves the entire program; three methods use separate EMs for their units of work.
- `createNote` uses a transaction to save the new entity; `updateNote` uses a transaction so dirty checking applies.
- `readNote` uses `find` for a simple read outside an explicit transaction. JPA permits many read operations like this, though if you need a consistent snapshot across multiple queries, locking, or specific access policies, define an appropriate read transaction.
- If any operation inside a transaction fails, the program checks whether the transaction is still active before rolling back, then rethrows the original error. Any exception during rollback is added as a suppressed exception.
- Every `EntityManager` is closed in `finally`, even when errors occur in the processing block; EMF is closed at the end of `main`.
- In `updateNote`, the entity fetched via `em.find` is managed, so changing `content` is tracked by the provider; there is no need to call a separate `update()` API.
- The code uses `getTransaction()` because the persistence unit is `RESOURCE_LOCAL`; **do not copy this management pattern verbatim to an application-managed EM participating in JTA**.

Generated SQL, when `INSERT` executes, and key retrieval strategy depend on the provider, database, mapping, and flush behavior. With `GenerationType.IDENTITY`, the provider may need to insert the row early to obtain the ID before the application calls `commit()`. Even if SQL has already run, the transaction can still roll back.

## 7. What Does `close()` Actually Do?

When calling:

```java
em.close();
```

JPA ends permission to use that EM and releases associated resources according to the provider's mechanism. For a typical application-managed persistence context, already managed entities are no longer tracked by the old EM after the context ends.

### 7.1. Before and After `close()`

```java
EntityManager em = emf.createEntityManager();
Note detachedNote;

try {
    detachedNote = em.find(Note.class, existingId);

    System.out.println(em.contains(detachedNote)); // true if found
    System.out.println(em.isOpen());                 // true
} finally {
    em.close();
}

System.out.println(em.isOpen()); // false

// If detachedNote is non-null, the Java object still exists,
// but subsequent changes are not tracked by the old EM.
```

`existingId` in the example is the ID of an existing `Note`. `contains` requires a valid object; if `find` returns `null`, check before calling.

**After closing the EM:**

- `em.isOpen()` returns `false`.
- Do not continue using a closed EM to `find`, `persist`, query, or perform other persistence operations; invalid calls can throw `IllegalStateException`.
- Loaded Java objects can still be held and have **properties already loaded in memory** read.
- If an object has unloaded lazy associations, accessing them after the context closes can throw an exception because the provider cannot load further data.
- Changes on a detached object are not automatically flushed by the old EM. To update in a new unit of work, use a proper mechanism such as finding the entity again by ID and editing it, or calling `merge` and working with the returned value.

`em.close()` does **not** automatically mean `tx.commit()` or `tx.rollback()`. Processing code must terminate transactions explicitly before closing, rather than relying on indeterminate cleanup behavior while a transaction is still active.

### 7.2. `em.close()` and `emf.close()` Do Not Replace Each Other

| Call | Scope Ended | Typical Timing |
|---|---|---|
| `em.close()` | One application-managed EntityManager and its persistence context | After the unit of work finishes |
| `emf.close()` | EntityManagerFactory, metadata, and factory-owned resources per provider | When the application/module stops using the persistence unit |
| `tx.commit()` | Confirms the transaction | When all changes succeed |
| `tx.rollback()` | Discards uncommitted transaction | When the unit of work fails |
| `em.clear()` | Detaches managed entities from the persistence context while EM remains open | When intentionally releasing entity tracking, e.g., controlled batching |
| `em.detach(entity)` | Detaches a single entity from the persistence context | When you no longer want a specific object tracked |

`clear()` and `detach()` **do not close the EM**. `flush()` sends pending changes to the database, **does not commit the transaction**, and does not replace `close()`.

## 8. Choosing the Lifespan of EntityManager

An `EntityManager` should have **the shortest well-defined scope sufficient for one business unit of work**.

### 8.1. One EntityManager per Unit of Work

For example, the task "create an order and save order line items" involves multiple `persist` calls. If the calls must succeed or fail together, use **the same EM and transaction**:

```text
Start use case processing
  |
  +-- createEntityManager()
  |
  +-- tx.begin()
  |       +-- persist(Order)
  |       +-- persist(OrderLine 1)
  |       +-- persist(OrderLine 2)
  |       +-- validate data / flush if needed
  |
  +-- tx.commit() or tx.rollback()
  |
  +-- em.close()
  |
End use case
```

Opening separate EMs for each operation of the same use case makes maintaining a unified transaction boundary difficult and causes entities in different contexts to lose shared management state.

### 8.2. In Web Applications

If managing EMs manually, you can open one at the start of a business request and close it in `finally` after work completes. However, transactions should wrap only the part requiring consistency; do not keep transactions open while waiting on user input, slow network calls, or non-database work.

Do not place an EM in a singleton controller/service as a shared field across all HTTP requests. Each independent request/thread needs its own EM scope.

### 8.3. In Batch Jobs

When processing tens of thousands of records, a single EM can accumulate too many managed entities in the first-level cache. Depending on transaction requirements, you often need to process in small batches, `flush()` and `clear()` in a controlled way, or create a new EM per chunk. Note that `clear()` detaches current entities; if you still need to operate on them, understand their state before proceeding.

**There is no one-size-fits-all default scope size.** Transaction boundaries, entity counts, concurrency, and actual data volume dictate how work is divided.

## 9. Common Mistakes and Edge Cases

### 9.1. Forgetting to Close EM

```java
public Note find(Long id) {
    EntityManager em = emf.createEntityManager();
    return em.find(Note.class, id); // Missing em.close().
}
```

The code above creates a new EM on each call but forgets to close it. Over time, this can accumulate persistence contexts and provider resources, increasing memory usage or exhausting connections depending on connection management. Fix with `try/finally`:

```java
public Note find(Long id) {
    EntityManager em = emf.createEntityManager();
    try {
        return em.find(Note.class, id);
    } finally {
        em.close();
    }
}
```

### 9.2. Closing EM Before Transaction Ends

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

tx.begin();
em.persist(new Note("Not committed"));
em.close(); // Design flaw: neither committed nor rolled back.
```

`close` is not a transaction-completion tool. Handle commit/rollback explicitly, then close EM in `finally`. With JTA transactions, closing while a transaction is active follows specific context-termination rules, but should not be relied on to replace transaction management.

### 9.3. Reusing EM After Closing

```java
em.close();
// em.find(Note.class, 10L); // Do not use a closed EM.
```

To perform a new task, create a new EM from the still-open EMF:

```java
EntityManager another = emf.createEntityManager();
try {
    Note note = another.find(Note.class, 10L);
} finally {
    another.close();
}
```

### 9.4. Closing EMF on Every Repository Call

```java
EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("demoPU");

EntityManager em = emf.createEntityManager();
// ...
em.close();
emf.close(); // Reasonable only if the application truly ends here.
```

If this snippet sits inside a frequently called method, creating and closing EMF on every call causes unnecessary repeated initialization. Place EMF's lifecycle at bootstrap/shutdown or in appropriate dependency injection config; EM is what should frequently be created and closed per unit of work.

### 9.5. Using the Same EM Across Multiple Threads

```java
// Avoid: singleton holding a shared EntityManager.
class UnsafeNoteService {
    private final EntityManager em;

    UnsafeNoteService(EntityManagerFactory emf) {
        this.em = emf.createEntityManager();
    }
}
```

EM is tied to a mutable persistence context and is not safe for concurrent access. Sharing an EM across requests can cause stale data, transaction collisions, or hard-to-reproduce bugs. EMF is the shareable resource; each thread/task creates and closes its own EM.

### 9.6. Accessing Lazy Attributes After Closing EM

```java
EntityManager em = emf.createEntityManager();
Order order;
try {
    order = em.find(Order.class, orderId);
} finally {
    em.close();
}

// If order.customer is lazy and not loaded yet,
// order.getCustomer().getName() may fail.
```

`Order` and `orderId` here represent relational entities in a project with existing mappings. The usual solution is to load the needed association within the use case while the context is still open (fetch join, entity graph, projection/DTO) and return the required data; do not stretch EM lifetime merely to avoid lazy loading errors.

### 9.7. Mistaking `merge` for "Reopening" a Detached Entity

```java
EntityManager em = emf.createEntityManager();
try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    Note managed = em.merge(detachedNote);
    managed.changeContent("New content");

    tx.commit();
} finally {
    em.close();
}
```

The example assumes `detachedNote` is valid and already provided. `merge` copies state into **the returned managed instance**; it does not make the original `detachedNote` reference itself become managed. In production code, roll back on errors following the pattern in section 6. For normal update workflows, finding the entity by ID and modifying allowed fields makes edit permissions clearer.

## 10. Advanced Points to Place in Context

### 10.1. Application-Managed EM with JTA

If the persistence unit declares `transaction-type="JTA"` or EMF is configured for JTA, the application **must not manage transactions via `em.getTransaction()` as in the `RESOURCE_LOCAL` example**. Transactions are coordinated by the JTA transaction manager. An application-created EM still must be closed by the application; depending on creation mode, synchronization state, and when the transaction began, `em.joinTransaction()` may be needed for the EM to join the active transaction.

Thus:

```text
Who manages EntityManager?          Application / Container
Who manages transactions?           RESOURCE_LOCAL / JTA
```

These two decisions must be considered independently. Do not copy Java SE resource-local transaction code into a Jakarta EE/Spring JTA transaction without understanding the active transaction manager.

### 10.2. Application-Managed Does Not Automatically Imply Long Transactions

An application-managed EM's persistence context can span multiple transactions if the application keeps the EM open. That **does not mean you should keep one EM across multiple requests**, nor does it mean changes from a prior transaction are automatically committed. Keeping contexts open long increases the risk of stale entities and hard-to-manage resources. When starting a new unit of work, creating a new EM is usually simpler and more predictable.

### 10.3. `EntityManager` Does Not Necessarily Hold a JDBC Connection Continuously

Creating an EM does not necessarily grab a physical connection from the pool immediately; the provider may only acquire a connection when issuing SQL and return it per the provider's management strategy. Conversely, forgetting to close an EM is still a resource management bug even if no held connection is observed at that moment. Therefore, **do not use visible connection count as the sole metric** of whether EMs are closed properly.

### 10.4. Can `try-with-resources` Be Used?

Do not assume every `EntityManager` version in use implements `AutoCloseable` under the exact same API. The `try/finally` pattern is compatible and explicit about resource ownership. If an application writes its own wrapper implementing `AutoCloseable`, `try-with-resources` can be used on that wrapper, though the wrapper still must call `em.close()` and handle transactions properly.

### 10.5. Do Not Confuse Connection Pools with EMF

Applications can use a container-managed `DataSource`/connection pool or one integrated by the provider. `emf.close()` cleans up resources **owned by the EMF/provider**; you cannot assume it shuts down every external `DataSource` supplied to the provider. The lifecycles of EM, EMF, pool, and database are four separate concerns.

## 11. Practice Exercise: Observing the Lifecycle Step by Step

Use the configuration and `Note` from sections 4–6. In a learning environment, enable the provider's SQL logging and perform these steps:

1. Start `EntityManagerFactory` once; create EM A and inspect `emA.isOpen()`.
2. Open transaction A, `persist(new Note("Initial"))`, commit, and note the ID.
3. In EM A, call `find` twice with the same ID and observe whether the two object references are identical.
4. Close EM A; check `emA.isOpen()`; keep a reference to the fetched entity.
5. Change `content` on the object after EM A closes, **without calling `merge`**.
6. Create EM B, `find` by the same ID; observe whether the value in the database changed from step 5.
7. In EM B, open a transaction, change the managed entity's content, then roll back; open EM C to check the data.
8. Perform the update again in a new transaction and commit; open EM D to confirm the data.
9. Close each EM via `finally`; close EMF only after all operations complete.

Record an observation table:

| Moment | Is EM Open? | Is Entity Managed in That EM? | Is Transaction Committed? | Data Seen When Opening a New EM |
|---|---|---|---|---|
| Just called `persist` in transaction | Yes | Yes | Not yet | Cannot conclude from another transaction |
| After commit, before `close` | Yes | Usually still managed | Yes | Shows committed data per isolation |
| After `em.close()` | No | No longer managed in that EM | Unchanged by close | Reflects committed data |
| Modifying detached object | Old EM already closed | No | No new commit | Does not update automatically |
| Editing managed entity then rolling back | Yes during transaction | Yes when edited | No | Change is rolled back |
| Editing managed entity then committing | Yes during transaction | Yes when edited | Yes | New value is saved |

The goal of the experiment is to **distinguish a Java object still existing, an entity still being managed, and data being committed**. Those are three distinct states.

## 12. When Should You Choose Application-Managed EM?

**Suitable** when you need direct control over the persistence context lifecycle—for example, a small Java SE program, a data import tool, or a batch job deliberately dividing transactions and chunks. This makes create → transaction → commit/rollback → close clearly visible.

**Consider framework/container management** when the application already has a Spring/Jakarta EE transaction manager and dependency injection: the framework can coordinate persistence contexts across requests/transactions more consistently. Manually opening an EM inside a service already using `@Transactional` can create a context separate from the one the framework coordinates, causing confusing behavior without deliberate design.

To decide, answer three questions first:

- Who creates `EntityManagerFactory`, and who closes it when the application stops?
- Are current transactions controlled by `EntityTransaction`, JTA, or Spring's transaction manager?
- Which exact unit of work does each `EntityManager` serve, and which error path guarantees it gets closed?

When these three questions have clear answers, lifecycle design becomes much easier to control.

## 13. Quick Reference

| Task | Rule |
|---|---|
| Start JPA | Create `EntityManagerFactory` by persistence unit name |
| Start an application-managed unit of work | Create `EntityManager` via `emf.createEntityManager()` |
| Write data with `RESOURCE_LOCAL` | `tx.begin()` → operations → `tx.commit()`, or `tx.rollback()` on error |
| End unit of work | Close EM in `finally`, after transaction completes |
| Start a new unit of work | Create a new EM; never reuse a closed EM |
| Handle multiple requests/threads | Share EMF, **never share the same EM** |
| Stop application | Close EMF after related EMs and tasks have finished |
| Use `@PersistenceContext` | Let container/framework manage EM; do not call `close()` yourself |
| Use JTA | Manage transactions via JTA/container; do not use resource-local `getTransaction()` |

**Foundational rule:** *Create `EntityManagerFactory` for the application lifecycle; create `EntityManager` per unit of work; finish transactions first; then always close any `EntityManager` created by the application itself.*
