# Persistence Context and Unit of Work in JPA

## 1. Why understand these two concepts?

When working with plain JDBC, developers usually decide themselves when to execute `INSERT`, `UPDATE`, and `DELETE` statements, fetch data from a `ResultSet`, and assign it to Java objects. With **Jakarta Persistence (JPA)**, we work primarily with **entities** and `EntityManager`: reading objects, modifying properties, creating or deleting objects. JPA coordinates those operations with the database through two central ideas:

- **Persistence context** is the scope within which JPA manages the identity and state of entities.
- **Unit of Work** is the set of changes that need to be handled as one logical task: reading data, creating new records, updating, deleting, and synchronizing changes with the database.

For example, a money transfer operation needs to debit account A and credit account B. Instead of writing two separate `UPDATE` statements, we can load both entities into the same persistence context, update their balances, and execute a transaction. JPA detects the changes; the database transaction determines whether they are confirmed together or rolled back together.

> Distinguish right from the start: **the persistence context manages objects**, **the Unit of Work describes the work to be synchronized**, and **the database transaction** defines the atomicity boundary and `COMMIT`/`ROLLBACK` capability of data operations. The three concepts are closely related, not synonymous.

## 2. What is a persistence context?

A persistence context is the set of **managed** entities governed by an `EntityManager` according to their persistent identity. Within that scope, JPA knows which database row corresponds to which object, tracks changes on managed objects, and coordinates write operations to the database.

You can picture the workflow as follows:

```text
Business code
    |
    | find(), persist(), modify fields, remove(), ...
    v
EntityManager
    |
    v
Persistence context
    |-- Entity #1: currently managed
    |-- Entity #2: currently managed, modified
    |-- Entity #3: marked for removal
    |
    | flush() / flush on commit
    v
SQL sent to the database
    |
    | Transaction COMMIT or ROLLBACK
    v
Database
```

### 2.1. Identity guarantee within the same context

For the same entity type and the same primary key, JPA maintains **one managed Java object** within a single persistence context at a given time. For example:

```java
BankAccount first = em.find(BankAccount.class, 10L);
BankAccount second = em.find(BankAccount.class, 10L);

System.out.println(first == second); // true if the entity is found
```

Two calls looking up key `10L` in the same context return the exact same instance. Consequently, when one piece of code modifies `first`, another piece of code using `second` sees the change immediately in memory. If **two different persistence contexts** are opened, each context can hold its own instance for the same database row; therefore, you cannot assume `==` across two contexts.

This identity capability is commonly called the **identity map**. It also explains why the persistence context acts as JPA's *first-level cache*: when an entity is already managed, `find()` by the same key generally does not need to reload that row. However, this is not a cache shared across requests, not a query cache, and does not guarantee data is always fresh against external changes.

### 2.2. Change tracking (dirty checking)

When an entity is **managed**, JPA can detect that its persistent attributes have changed relative to the tracked state. At synchronization time, the provider generates the necessary SQL statements according to its mappings and strategies.

```java
BankAccount account = em.find(BankAccount.class, 10L); // managed
account.setOwnerName("Nguyen An");

// No need to call em.update(account) — JPA has no such method.
// On flush/commit, the change can be translated into an UPDATE.
```

The technical details of change tracking (for example, snapshot comparison or bytecode enhancement) depend on the JPA provider. What developers must remember is that **dirty checking applies only to managed entity state** and to attributes mapped for persistence.

## 3. Entity lifecycle in the persistence context

An entity is typically described by four states:

| State | Meaning | Relation to the persistence context |
|---|---|---|
| **New / Transient** | Object newly created with `new`, not yet passed to `persist()` or associated with a context | Not managed; modifying properties does not automatically emit SQL |
| **Managed / Persistent** | Object belongs to an active persistence context | JPA manages identity, changes, and related operations |
| **Detached** | Object was previously managed but no longer belongs to the context in question | Modifying the object does not auto-sync; can be passed to `merge()` |
| **Removed** | Entity is managed and marked for deletion | Delete statement runs upon synchronization; does not imply the transaction has committed |

```mermaid
flowchart LR
    A[New / transient] -->|persist| B[Managed]
    B -->|detach / clear / close| C[Detached]
    C -->|merge: returns managed copy| B
    B -->|remove| D[Removed]
    D -->|flush and commit| E[Row deleted in DB]
    A -.->|merge: returns managed copy| B
```

The diagram illustrates common flows, not all valid transitions in the specification. For example, calling `persist()` on a `Removed` entity can return it to the managed state before deletion is synchronized. Moreover, in-memory state and database row state **do not necessarily change at the same time**: after `persist()`, the entity may already be managed while `INSERT` has not been sent yet; after `remove()`, the entity may be removed while `DELETE` has not yet committed.

### 3.1. How do `persist()` and `merge()` differ?

This is an important distinction in data access layer design:

```java
BankAccount created = new BankAccount("Linh", new BigDecimal("500.00"));
em.persist(created);
// created becomes managed in this context.

BankAccount detached = obtainDetachedAccount();
BankAccount managedCopy = em.merge(detached);
// managedCopy is the managed object.
// detached does not automatically become managed just by calling merge().
```

`persist()` is typically used for new entities. `merge()` **copies state** from a detached entity (or, in suitable cases, a new entity) onto a managed entity and **returns that managed entity**. Do not keep modifying `detached` expecting those edits to be tracked. Nor should `merge()` be treated as an "upsert" command whose behavior is independent of mapping, primary keys, versions, and actual data state.

## 4. `EntityManager`: gateway for working with the context

`EntityManager` provides the API to look up and control the entity lifecycle. The following methods relate directly to the Unit of Work:

| Method | Primary effect | Key note |
|---|---|---|
| `find(Entity.class, id)` | Looks up an entity by primary key; returned entity is managed | May return `null` if not found |
| `getReference(Entity.class, id)` | Obtains a reference to an entity by key, potentially deferring DB access | Provider may use a proxy; missing-data errors may surface on access |
| `persist(entity)` | Requests making a new entity managed | `INSERT` does not necessarily happen at call time |
| `merge(entity)` | Copies state onto a managed object and returns that object | The passed-in argument does not necessarily become managed |
| `remove(entity)` | Marks a managed entity for deletion | Passing a detached entity directly usually throws `IllegalArgumentException` |
| `flush()` | Synchronizes pending changes to the DB | Not `commit`; may trigger constraint/lock errors |
| `refresh(entity)` | Reloads a managed entity's state from the DB | May overwrite unflushed changes on that entity |
| `detach(entity)` | Removes a single entity from the context | Subsequent changes are not auto-synchronized |
| `clear()` | Detaches all entities from the context | Unflushed changes may be lost from the Unit of Work |
| `contains(entity)` | Checks whether an entity is currently managed in this context | Useful when passing entities across application layers |

The `close()` method ends an application-managed `EntityManager`; in the container-managed model, the container handles the lifecycle. `EntityManagerFactory` is used to create `EntityManager` instances in the application-managed model and is designed to be shared, whereas an `EntityManager` **must not be used concurrently from multiple threads**.

## 5. Unit of Work: from object operations to SQL

**Unit of Work** is an ORM design pattern: tracking new, modified, or deleted objects during a business task, then coordinating writing those changes to the database. JPA implements much of this pattern's behavior via the persistence context and `EntityManager`.

A typical Unit of Work follows this sequence:

1. Start a transaction according to how the application manages transactions.
2. Load or create entities; tracked entities reside in the persistence context.
3. Execute business rules by modifying properties or relationships.
4. Synchronize at `flush()` or transaction commit; the provider determines a valid SQL order based on mappings and constraints.
5. Commit to confirm, or roll back to discard the transaction's changes in the database.

There is no standard `UnitOfWork` object in the JPA API that an application must instantiate itself. A business Unit of Work is usually tied to a transaction, yet the concepts remain distinct: one context can span multiple transactions depending on configuration, while one transaction can include multiple DB operations and other resources.

### 5.1. Illustrative entity: bank account

The example below uses **Jakarta Persistence** (`jakarta.persistence.*`). Database connection and persistence unit configuration are assumed to be in place. This is a learning example of how JPA manages state; real financial systems need additional validation, business rules, transaction isolation, and concurrency control.

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "bank_accounts")
public class BankAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "owner_name", nullable = false)
    private String ownerName;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal balance;

    @Version
    private long version;

    protected BankAccount() { } // Constructor for JPA

    public BankAccount(String ownerName, BigDecimal balance) {
        this.ownerName = ownerName;
        this.balance = balance;
    }

    public Long getId() {
        return id;
    }

    public String getOwnerName() {
        return ownerName;
    }

    public void setOwnerName(String ownerName) {
        this.ownerName = ownerName;
    }

    public BigDecimal getBalance() {
        return balance;
    }

    public void debit(BigDecimal amount) {
        balance = balance.subtract(amount);
    }

    public void credit(BigDecimal amount) {
        balance = balance.add(amount);
    }
}
```

`@Entity` marks a JPA-mapped class; `@Id` specifies the identifier; `@Version` supports **optimistic locking** to detect certain concurrent update conflicts. `GenerationType.IDENTITY` typically requires the DB to generate the key on insert, so in this configuration an `INSERT` may occur earlier than an explicit `flush()`. Do not infer that **every** `persist()` executes SQL only at commit.

### 5.2. Combining two changes in one transaction

The example below uses a **resource-local** transaction (`EntityTransaction`), appropriate when creating and managing `EntityManager` manually. In a JTA/container environment, transaction boundaries are usually controlled by `@Transactional` and the container; do not call `em.getTransaction()` in the same way.

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

public void transfer(EntityManagerFactory emf,
                     long fromId,
                     long toId,
                     BigDecimal amount) {
    if (amount == null || amount.signum() <= 0 || fromId == toId) {
        throw new IllegalArgumentException("Invalid transfer request");
    }

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        BankAccount from = em.find(BankAccount.class, fromId);
        BankAccount to = em.find(BankAccount.class, toId);

        if (from == null || to == null) {
            throw new IllegalArgumentException("Account not found");
        }
        if (from.getBalance().compareTo(amount) < 0) {
            throw new IllegalStateException("Insufficient balance");
        }

        from.debit(amount);
        to.credit(amount);

        // No manual UPDATE call: both from and to are managed.
        tx.commit(); // JPA synchronizes when needed; DB commits transaction.

    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

In this code:

- The two `find()` calls place the entities into `em`'s persistence context.
- `debit()` and `credit()` modify the managed Java objects. Changes are tracked by JPA without calling `merge()`.
- Upon synchronization, the provider executes the required update statements. If the transaction succeeds, the DB confirms both; if the transaction rolls back, changes already sent within the transaction are also discarded in the DB.
- If a version conflict, constraint violation, or SQL error occurs during synchronization, the transaction may fail. After a rollback, you should not reuse entity state in the old context as if it had been fully restored; end the unit of work and create a new context for a retry.

One business operation ("transfer") is **one Unit of Work** in the design sense. The database transaction makes DB changes commit atomically, while the persistence context tracks both entities in memory.

## 6. How does `flush()` differ from `commit()`?

This is a very easy point to confuse when starting to learn ORM.

| Event | Persistence context / JPA | Database |
|---|---|---|
| Modifying a field of a managed entity | Records modified state | May not have received SQL yet |
| `em.flush()` | Synchronizes necessary changes | SQL has been sent/executed in the current transaction, not yet permanently committed |
| `tx.commit()` | JPA synchronizes remaining changes as needed | Transaction is committed if successful |
| `tx.rollback()` | Transaction work is not committed | Transaction changes are rolled back at the DB |

For example:

```java
tx.begin();

BankAccount account = em.find(BankAccount.class, 10L);
account.credit(new BigDecimal("100.00"));

em.flush(); // May send UPDATE and detect SQL errors here.

tx.rollback(); // The just-flushed UPDATE is still rolled back in the DB.
```

**Flush is not commit.** Important uses of `flush()` include detecting data constraint errors early, sending SQL so subsequent operations in the same transaction can rely on synchronized data, or explicitly controlling synchronization timing. However, JPA has the right to emit SQL **before** an explicit `flush()` in certain situations, such as obtaining a DB-generated primary key.

### 6.1. Flush mode

JPA defines `FlushModeType` with two commonly used modes:

- **`AUTO`** (typically the default): JPA ensures changes that could affect query results within the transaction are accounted for per specification semantics; the provider may flush before running a query.
- **`COMMIT`**: changes are primarily synchronized at commit; the visibility of unflushed changes to query results prior to commit is not specified in the same way as `AUTO`.

```java
em.setFlushMode(FlushModeType.AUTO);

// A query can be a point where JPA needs to synchronize before executing.
List<BankAccount> accounts = em.createQuery(
    "select a from BankAccount a where a.balance > :minimum",
    BankAccount.class
).setParameter("minimum", new BigDecimal("0.00"))
 .getResultList();
```

Do not write code that depends on an assumed exact SQL count, exact SQL timing, or SQL ordering. These details can change based on provider, key allocation strategy, batching, relationship mappings, and query type.

## 7. Persistence context lifecycle

Context boundaries determine **how long entities remain managed**, affecting stale data, memory, and how entities are passed across layers.

### 7.1. Transaction-scoped persistence context

In Jakarta EE/JTA environments, a **transaction-scoped** persistence context is typically bound to the current transaction. This is the default type when injecting with `@PersistenceContext`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@PersistenceContext(type = PersistenceContextType.TRANSACTION)
private EntityManager em;
```

During a transaction, operations use the context associated with that transaction. When the transaction ends, entities are no longer managed in the just-completed transaction-scoped context. The **injected `EntityManager` reference** may still exist as a container-managed proxy; do not equate the lifecycle of the injected field with the lifecycle of the actual context.

### 7.2. Extended persistence context

An **extended persistence context** can survive across multiple transactions; it typically appears in stateful interaction flows, such as stateful session beans:

```java
@PersistenceContext(type = PersistenceContextType.EXTENDED)
private EntityManager em;
```

Entities can remain managed after one transaction and join a subsequent transaction according to container rules. This is useful for multi-step workflows, though it carries risks of accumulating many entities in memory, retaining stale data, and causing concurrency conflicts. Do not choose an extended context merely to avoid calling `merge()`; consider the component lifecycle and the application's transaction model.

### 7.3. Application-managed persistence context

In an application that manages JPA itself, each `EntityManagerFactory.createEntityManager()` creates an `EntityManager` with its own context. The context's lifecycle is tied to that `EntityManager` until it is closed; the application is responsible for closing the resource promptly.

```java
EntityManager em = emf.createEntityManager();
try {
    // Perform operations within this context's scope.
} finally {
    em.close();
}
```

An application-managed context can span multiple transactions while the `EntityManager` remains open. For resource management and consistency reasons, typical web service applications prefer short, well-defined work scopes.

### 7.4. Unsynchronized persistence context

JPA also supports a context that **does not automatically join transactions** (`SynchronizationType.UNSYNCHRONIZED`) in permitted situations. The context can hold changes and synchronize with a transaction only after properly joining, such as via `joinTransaction()`. This is an advanced capability; do not view it as a substitute for transactions on write operations.

## 8. Common scenarios

### 8.1. Only modifying a managed entity, no `merge()` needed

```java
tx.begin();
BankAccount account = em.find(BankAccount.class, 10L);
account.setOwnerName("Tran Binh");
tx.commit();
```

Calling `em.merge(account)` here is redundant because `account` is already managed. If a repository method returns a managed entity and the entire business operation runs within the same transaction/context, dirty checking is usually sufficient.

### 8.2. Modifying a detached entity requires capturing the return value of `merge()`

Suppose an entity was loaded with an old `EntityManager` and then the context closed:

```java
// oldEm is closed: detachedAccount is no longer managed.
BankAccount detachedAccount = loadFromPreviousContext();
detachedAccount.setOwnerName("Mai Ha");

tx.begin();
BankAccount managedAccount = em.merge(detachedAccount);
managedAccount.setOwnerName("Mai Ha (verified)");
tx.commit();
```

`merge()` returns `managedAccount`, the object tracked by the current context. If the detached entity is stale, merging also risks overwriting other changes; optimistic locking with `@Version`, DTOs containing only updatable fields, and targeted update commands help control this risk.

### 8.3. `clear()` discards tracking of unflushed modifications

```java
tx.begin();
BankAccount account = em.find(BankAccount.class, 10L);
account.setOwnerName("New name");

em.clear(); // account is now detached; unflushed changes are no longer managed.
tx.commit();
```

Do not expect the change on `account` to be written at commit in this case. If there is a reason to `clear()` mid-transaction, explicitly consider calling `flush()` beforehand and understand that flush still does not commit.

### 8.4. JPQL bulk update/delete bypasses managed entities

JPQL bulk update/delete statements operate directly on the data, **without synchronizing each loaded entity** or performing dirty checking per object in the context.

```java
tx.begin();
BankAccount account = em.find(BankAccount.class, 10L);

em.createQuery(
    "update BankAccount a set a.ownerName = :name where a.id = :id"
).setParameter("name", "Name from bulk update")
 .setParameter("id", 10L)
 .executeUpdate();

// account may still hold the old ownerName in memory.
em.clear(); // When needed, discard old state and reload via find().
tx.commit();
```

When combining bulk DML with managed entities, explicitly handle pending changes (often flushing before bulk if needed) and refresh or `clear()` the context at the appropriate point. Bulk JPQL also does not automatically apply all cascades, callbacks, and version checks as single-entity modifications do; design explicitly if business rules depend on them.

### 8.5. Lazy loading depends on an active context

A lazily mapped relationship may not yet have loaded related data when the root entity is retrieved. Once the context closes or the entity becomes detached, accessing the unloaded part may fail depending on the provider and mapping. Rather than keeping `EntityManager` open indefinitely, clearly define the data required for the use case, using `join fetch`, entity graphs, or DTO projections where appropriate.

## 9. Cascades and the entity graph in a Unit of Work

For relationships between entities, JPA can propagate operations via **cascade** according to mapping configuration:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.PERSIST)
private List<OrderLine> lines = new ArrayList<>();
```

If a new `PurchaseOrder` references new `OrderLine` instances and the relationship is properly set on the owning side, `persist(order)` can propagate `persist` to the order lines. Common cascade options:

| Option | Effect when operating on the parent entity |
|---|---|
| `PERSIST` | Propagates persist operation |
| `MERGE` | Propagates merge operation |
| `REMOVE` | Propagates remove operation |
| `REFRESH` | Propagates refresh operation |
| `DETACH` | Propagates detach operation |
| `ALL` | Includes all cascade types defined above |

`orphanRemoval = true` is a separate mechanism used when a child object is removed from the owning relationship per its mapping and should be deleted. Do not enable `CascadeType.REMOVE` indiscriminately on shared relationships such as `@ManyToMany`: deleting one entity does not mean entities referenced by other objects should also be deleted.

Cascading helps a Unit of Work operate consistently across an **object graph**, but it does not replace identifying the owning side (`mappedBy`, foreign key column), maintaining both sides of the relationship in memory, and enforcing business rules.

## 10. Concurrency, stale data, and consistency

The persistence context is a stateful view of data for an `EntityManager`. If another transaction modifies the same row, a managed instance **does not automatically update immediately**. A repeated `find()` in the context may return the held instance instead of reloading from the DB. When you genuinely need to re-fetch DB state, you can consider `refresh()`, while understanding it can overwrite in-memory edits and remains subject to DB transaction isolation rules.

### 10.1. Lost updates and optimistic locking

Scenario:

1. Transactions T1 and T2 both read an account with an initial balance of `100`.
2. T1 increases the balance to `120`; T2 concurrently decreases it to `90`, based on its initial state.
3. Without proper concurrency control, the later update can overwrite the result of the earlier one.

Mapping `@Version` allows the provider to match the version during standard entity updates/deletes. When a version mismatch is detected, JPA may throw `OptimisticLockException` during flush or commit; business logic must decide whether to report an error or retry the entire transaction using a new context. `@Version` does not automatically solve all transactional issues (such as multi-row aggregate checks or bulk DML consistency); those cases also depend on isolation levels and data design.

### 10.2. Why context is not synonymous with transaction

| Concept | Manages | When does it end? |
|---|---|---|
| **Persistence context** | Identity, state, and changes of managed entities | Depends on transaction-scoped, extended, or `EntityManager` lifetime |
| **Unit of Work** | A logical set of business operations to coordinate | When the work completes/fails per application design |
| **Database transaction** | `COMMIT`/`ROLLBACK` atomicity, along with other DB guarantees | At commit or rollback |

One persistence context can exist across multiple transactions; conversely, one transaction can contain both JPA calls and direct SQL. Therefore, the context does not itself guarantee isolation, does not ensure data from JDBC/bulk SQL is immediately reflected in managed entities, and cannot replace a transaction.

## 11. Common design mistakes and how to avoid them

| Symptom | Common cause | Mitigation |
|---|---|---|
| Entity modified but DB unchanged | Entity is detached, transaction did not commit, or changes were discarded by `clear()` before flush | Identify context and transaction; operate on managed entity or use `merge()` properly |
| Called `merge()` but kept modifying the old object | Not using the returned managed entity | Modify the object `managed = em.merge(detached)` |
| `remove()` throws an error | Passing a detached entity directly | Load the managed entity by ID, validate, then remove |
| Re-read data is still stale | Context holds managed instance or bulk SQL bypassed context | Consider `refresh()`, `clear()`, or a fresh context at the right time |
| Error appears only at commit | SQL was deferred until flush/commit | Understand transaction failure point; flush early if constraint checking is needed |
| Data lost after concurrent runs | Lost update or isolation does not meet requirements | Consider `@Version`, pessimistic locks, DB constraints, and appropriate transactions |
| High memory usage after batch processing | Context retains too many managed entities | Process in bounded batches; `flush()`/`clear()` per batch with suitable transactions |
| Lazy relationship access fails | Entity is detached or context closed | Query all needed data within transaction; consider fetch plan/DTO |

Useful practical rules:

1. **Set transaction boundaries around use cases**, such as creating an order or transferring funds, rather than opening a transaction per setter.
2. **Keep the persistence context short enough** to avoid stale data, resource leaks, and overly large object graphs.
3. **Clearly separate managed and detached entities** across APIs, message queues, UI, or separate requests; consider DTOs to prevent unintended updates.
4. **Use dirty checking for managed entities**, `persist()` for new entities, and use the return value of `merge()` when merging detached state is needed.
5. **Never assume flush is commit**; always handle rollbacks, constraint errors, and concurrency conflicts.
6. **Be cautious with bulk SQL/JPQL**, as these statements can put the context out of sync with the DB.
7. **Do not share an `EntityManager` across multiple threads** and always manage its lifecycle appropriately for the runtime environment.

## 12. Check your understanding

**Scenario A.** Within the same `EntityManager`, how many managed objects are returned by two `find()` calls for the same primary key?

> Typically a single managed instance for that entity type and key pair; if no data exists, `find()` returns `null`.

**Scenario B.** Call `persist(newEntity)` and then immediately `rollback()`: is the new data guaranteed to exist in the DB?

> No. The provider may have sent `INSERT`, but transaction rollback will not confirm that change in the DB. ID assignment or Java object state after rollback does not mean the data was committed.

**Scenario C.** After `merge(detached)`, continuing to modify `detached` itself and then committing: are the new edits synchronized automatically?

> No. You must operate on the managed object returned by `merge()`, or re-merge the state in another Unit of Work.

**Scenario D.** Two `UPDATE`s were flushed via `flush()`, then a business condition fails and rolls back: are those two `UPDATE`s kept?

> No, provided they belong to the same transaction and rollback succeeds. Flush only synchronizes SQL; commit confirms the transaction.

**Scenario E.** A JPQL bulk update just modified row `10`; why does `em.find(BankAccount.class, 10L)` still show the old value?

> The context may be holding a managed instance of that row; bulk updates bypass updating individual entity state in the context. You need to coordinate flush and refresh/clear at appropriate boundaries.

## 13. Connecting the concepts

When reading a JPA flow, identify in order: **which state the entity is in**, **which context manages it**, **which changes belong to the Unit of Work**, **where flush points can occur**, and **which transaction will commit or roll back**. Answering those five questions explains most puzzling ORM behaviors: why updates do not require calling `update()`, why `merge()` returns a different object, why SQL can appear before commit, and why in-memory data sometimes differs from data just updated directly in the DB.
