# Distinguishing save, saveAndFlush, persist, and merge in Spring Data JPA and Hibernate

## 1. Four Method Names, Yet Not Four Identical Ways to Persist Data

In Spring Boot applications using Spring Data JPA and Hibernate ORM, these four calls appear frequently:

~~~java
entityManager.persist(order);
entityManager.merge(order);
orderRepository.save(order);
orderRepository.saveAndFlush(order);
~~~

All four can participate in persisting entity changes to the database, yet they **differ in the passed-in object, the returned object, entity state in the persistence context, SQL synchronization timing, and transaction responsibility**.

Common practical questions:

- When creating a new order, should you call `persist` or `save`?
- After fetching an entity with `repository.findById()` and modifying a field, do you need to call `save` again?
- Why does `save` sometimes return a different object reference from the one passed in?
- Why don't `INSERT`/`UPDATE` statements appear in the SQL log right after `save`?
- Does `saveAndFlush` commit the transaction and make data immediately visible to other applications?
- Why does an entity with an assigned ID trigger `merge` or issue a `SELECT` before `INSERT`?
- Why can merging a DTO converted into an entity accidentally wipe out fields or collections?
- When is flushing useful to catch database errors early?

This lesson belongs to the **Spring Integration** chapter of the Hibernate ORM module. Examples use Java 17+, Jakarta Persistence, Hibernate ORM 6.x, Spring Data JPA, and PostgreSQL. Exact SQL and ID assignment timing depend on the generator, flush mode, provider, and transaction; do not treat illustrative queries as guarantees about statement counts.

### Objectives

After this lesson, you will be able to:

1. Explain transient/new, managed, detached, and removed lifecycles.
2. Describe `persist`, `merge`, `save`, and `saveAndFlush` accurately.
3. Distinguish **adding an entity to the persistence context**, **flushing SQL**, and **committing a transaction**.
4. Understand Spring Data JPA's new-entity detection rules: ID, `@Version`, and `Persistable.isNew()`.
5. Write `@Transactional` services with proper business boundaries.
6. Avoid data loss from merging detached graphs or incomplete inputs.
7. Distinguish dirty checking from repeatedly calling `save`.
8. Understand cascades, optimistic locking, generated IDs, batch writes, and constraint errors.
9. Test identity/state and actual SQL with Hibernate/PostgreSQL.
10. Pick the right API per scenario instead of calling `saveAndFlush` out of habit.

## 2. Quick Comparison Table

| Method | Owning API | Primary Role | Return Value | Always Flushes Immediately? | Commits? |
|---|---|---|---|---|---|
| `persist(entity)` | Jakarta Persistence `EntityManager` | Transitions a **new entity** into managed state | `void` | Not guaranteed; `INSERT` may occur early depending on ID generator | No |
| `merge(entity)` | Jakarta Persistence `EntityManager` | Copies state from a new/detached entity into a managed instance | Managed instance | Not guaranteed | No |
| `save(entity)` | Spring Data JPA repository | Chooses `persist` or `merge` based on new-entity detection | `T` returned from persist or merge path | Does not proactively flush | Does not commit an outer transaction; repository has its own transaction |
| `saveAndFlush(entity)` | Spring Data JPA repository | Runs `save` then flushes the persistence context | `T` returned from `save` | Explicitly calls `flush` | Does not turn into an outer transaction commit |

**Key rule:** `save` is a repository-level API, `persist` and `merge` are entity-state management APIs, and `flush` synchronizes the persistence context with the database inside a transaction. Commit is a separate boundary.

### 2.1. Four Lines Are Not Equivalent

~~~java
entityManager.persist(order);       // order becomes managed if valid.

PurchaseOrder managed =
    entityManager.merge(order);     // managed is the instance to use going forward.

PurchaseOrder saved =
    orderRepository.save(order);    // May persist or merge.

PurchaseOrder flushed =
    orderRepository.saveAndFlush(order);
// saves first, then flushes the entire persistence context.
~~~

Do not infer from the word `save` that an SQL `UPDATE` has run. Nor infer from `Flush` that the transaction committed.

## 3. Entity Lifecycle: The Foundation for Understanding the Differences

JPA/Hibernate tracks entities by state:

| State | Meaning | Automatically Dirty-Checked? |
|---|---|---|
| New / transient | Java object not yet managed by any persistence context | No |
| Managed / persistent | Object with identity bound to the current `EntityManager`/`Session` | Yes, per mapping and flush mode |
| Detached | Previously managed, no longer belongs to the current context | No |
| Removed | Marked for deletion in the current persistence context | Delete is synced on flush |

Simplified diagram:

~~~mermaid
flowchart LR
    A[New / transient] -->|persist| B[Managed]
    A -->|merge; returns different or managed instance| B
    B -->|clear / detach / close| C[Detached]
    C -->|merge; copies state| B
    B -->|remove| D[Removed]
    B -->|commit/flush| E[(Database SQL)]
    D -->|flush| E
~~~

`merge` **does not turn the original detached object into a managed one**; it finds or creates a managed instance and copies state into it. The arrow from detached through `merge` in the diagram represents data copied into a managed instance, not an in-place state transition of the same object identity.

### 3.1. Persistence Context as an Identity Map

Within one `EntityManager`:

~~~java
PurchaseOrder first = em.find(PurchaseOrder.class, 101L);
PurchaseOrder second = em.find(PurchaseOrder.class, 101L);

assert first == second;
assert em.contains(first);
~~~

For the same entity type and primary key, Hibernate normally returns the same managed instance within the context. If `first` is modified, dirty checking detects changes on flush.

### 3.2. Detached Objects Are Not Automatically Tracked

~~~java
PurchaseOrder order;
try (EntityManager em = emf.createEntityManager()) {
    order = em.find(PurchaseOrder.class, 101L);
}

// EntityManager is closed; order is detached.
order.changeNote("Checked");
~~~

Modifying a detached object alone does not make Hibernate update the database. To persist changes, operate through a transaction and a managed instance—either by reloading and mutating, or merging with full understanding of copied state.

## 4. End-to-End Sample Entity

Suppose we have an order:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE,
                    generator = "order_id_gen")
    @SequenceGenerator(
        name = "order_id_gen",
        sequenceName = "purchase_order_id_seq",
        allocationSize = 50
    )
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false, length = 40)
    private String status;

    @Column(name = "total_amount", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderItem> items = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(
            String status,
            BigDecimal totalAmount,
            Instant createdAt) {
        this.status = status;
        this.totalAmount = totalAmount;
        this.createdAt = createdAt;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public List<OrderItem> getItems() { return items; }

    public void markPaid() {
        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException(
                "Only DRAFT orders can transition to PAID");
        }
        status = "PAID";
    }
}
~~~

~~~java
@Entity
@Table(name = "order_items")
public class OrderItem {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    protected OrderItem() {}
}
~~~

Each public class should sit in its own Java file. The code illustrates lifecycle semantics rather than a full e-commerce model. The parent uses `SEQUENCE` to separate ID acquisition time from `INSERT` time; the child uses `IDENTITY` to illustrate that SQL execution timing depends on the generator.

Repository:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
    extends JpaRepository<PurchaseOrder, Long> {
}
~~~

## 5. persist(): Adding a New Object to the Persistence Context

JPA API:

~~~java
void persist(Object entity);
~~~

For a **new/transient** entity, `EntityManager.persist()` transitions it to managed state. Hibernate tracks it to generate an appropriate `INSERT` during SQL synchronization.

~~~java
@Transactional
public Long createOrder(EntityManager em) {
    PurchaseOrder order = new PurchaseOrder(
        "DRAFT", new BigDecimal("150.00"), Instant.now()
    );

    em.persist(order);

    assert em.contains(order);
    return order.getId();
}
~~~

When the generator is `SEQUENCE` like the sample entity, Hibernate can obtain/assign the ID before the `INSERT`, even if the actual `INSERT` is deferred until flush. Therefore, **a non-null ID does not prove the row has committed**.

### 5.1. persist Operates on the Exact Instance Passed In

~~~java
PurchaseOrder original = new PurchaseOrder(
    "DRAFT", new BigDecimal("10.00"), Instant.now());

em.persist(original);
assert em.contains(original);
~~~

Unlike `merge`, `persist` does not return a substitute instance; `original` itself becomes managed in the persistence context upon success.

### 5.2. persist Does Not Mean INSERT Runs at That Exact Line

With `SEQUENCE`, you may observe:

~~~text
persist(order)
  -> Hibernate fetches ID from sequence if needed
  -> Order enters managed state
  -> INSERT is queued in action queue
  -> flush or commit: INSERT
~~~

With `GenerationType.IDENTITY`, many Hibernate versions/configurations need to execute `INSERT` early to retrieve the DB-generated key. Exact timing depends on transaction and flush mode. **Never write business logic assuming every `persist` completely defers SQL until commit.**

### 5.3. Calling persist on a Detached Entity Can Fail

~~~java
PurchaseOrder detached = /* entity loaded from an old context */;
em.persist(detached);
~~~

This is not how to "save detached updates." JPA may throw `EntityExistsException` or `PersistenceException` at persist/flush/commit; Hibernate may report *detached entity passed to persist*. To modify existing data, normally reload the managed entity and modify it, or use `merge` when you understand the full state.

### 5.4. persist on an Object with an ID Does Not Always Guarantee Successful Insert

With assigned IDs or special mappings, an instance with a non-null ID may still be new. Conversely, an ID colliding with an existing row causes a PK conflict or provider error. Never treat `persist` as an idempotent insert or upsert.

## 6. merge(): Copying State into a Managed Instance

JPA API:

~~~java
<T> T merge(T entity);
~~~

`merge` takes the state of a new or detached entity and coordinates with the persistence context to place that state into a managed instance. The new return value is the instance to keep using.

~~~java
PurchaseOrder detached = /* object from an old context */;

PurchaseOrder managed = em.merge(detached);

System.out.println(em.contains(detached)); // Usually false
System.out.println(em.contains(managed));  // true
~~~

If `detached` was not yet managed in the current context, `managed` is usually a **different object reference**. If `merge` receives an already-managed entity, it may return the same instance; do not use that to claim `merge` always copies or always returns a new reference.

### 6.1. Copying State, Not Transferring Ownership

~~~mermaid
flowchart TD
    A[Detached Order id=101, status=PAID] -->|merge| B[Persistence context]
    B --> C{Managed Order id=101 exists?}
    C -->|Yes| D[Copy state onto existing managed instance]
    C -->|No| E[Load or create matching managed instance]
    E --> D
    D --> F[Return managed reference]
    F --> G[Dirty checking / flush -> SQL]
    A --> H[Detached input stays detached]
~~~

Hibernate may issue a `SELECT` to fetch existing state, yet **not every merge is guaranteed to issue a SELECT**. That depends on whether the persistence context already holds the entity, ID type, version, caches, mappings, and provider.

### 6.2. Always Use the Return Value After merge

Wrong:

~~~java
em.merge(detached);
detached.markPaid(); // Mutates an unmanaged object.
~~~

Correct:

~~~java
PurchaseOrder managed = em.merge(detached);
managed.markPaid();
~~~

Similarly, with Spring Data `save` which may take the `merge` branch:

~~~java
PurchaseOrder saved = repository.save(detached);
saved.markPaid();
~~~

Always retain the returned object, especially when the input might be detached.

### 6.3. Merge Does Not Mean "Immediate UPDATE"

`merge` can:

- Copy state onto an already-present managed instance.
- Trigger a lookup `SELECT` or not, depending on context.
- Create a managed copy of a new entity and eventually `INSERT`.
- Not emit SQL `UPDATE` right away, since dirty checking and flushing determine timing.
- Issue no `UPDATE` at all if no differences require syncing.

Thus `merge` does not equate directly to JDBC `UPDATE`, nor is it an SQL `UPSERT`.

### 6.4. Warning When Merging Incomplete Detached Entities

Suppose a JSON request only contains:

~~~json
{
  "id": 101,
  "status": "PAID"
}
~~~

Code maps the request into `PurchaseOrder`:

~~~java
PurchaseOrder order = new PurchaseOrder();
// Suppose mapper sets id=101, status=PAID,
// while totalAmount, createdAt, items are absent or default.

repository.save(order);
~~~

If `save` chooses `merge`, fields omitted by the client may be treated as the object's **new state** and copied onto the managed entity. Null/default values can overwrite existing data or trigger constraint violations. Replaced/empty collections can also delete orphans when cascade and `orphanRemoval` are configured.

**Never merge an "entity stub" from a PATCH request** expecting Hibernate to update only the properties present in JSON. JPA `merge` copies entity state, not JSON Patch semantics.

### 6.5. Safer Pattern for Field-Level Updates

~~~java
@Transactional
public void markPaid(
        Long orderId,
        PurchaseOrderRepository repository) {

    PurchaseOrder order = repository.findById(orderId)
        .orElseThrow(() -> new IllegalArgumentException(
            "Order not found"));

    order.markPaid();
    // No need for repository.save(order) while managed.
}
~~~

With this pattern:

1. Load the managed entity inside the current transaction.
2. Check state, permissions, and business rules.
3. Mutate only the intended fields.
4. Hibernate dirty-checks on flush/commit.

Implementation may also require tenant/authorization checks and optimistic locking handling; never blindly trust client-supplied IDs.

## 7. save(): Spring Data JPA Decides Between persist and merge

Spring Data JPA's `repository.save(entity)` is typically implemented by `SimpleJpaRepository`. Conceptual logic:

~~~java
@Transactional
public <S extends T> S save(S entity) {
    if (entityInformation.isNew(entity)) {
        entityManager.persist(entity);
        return entity;
    } else {
        return entityManager.merge(entity);
    }
}
~~~

This is **pseudocode matching the common implementation semantics** of Spring Data JPA, not a literal source guarantee across every version. The key is **`isNew(entity)`**, not the word `save`.

### 7.1. The New Branch

~~~java
PurchaseOrder order = new PurchaseOrder(
    "DRAFT", new BigDecimal("125.00"), Instant.now());

PurchaseOrder saved = repository.save(order);
~~~

With a generated ID that is still null, Spring Data normally detects a new entity and calls `persist`. `saved` is the exact persisted instance.

### 7.2. The Existing/Detached Branch

~~~java
PurchaseOrder detached = /* entity from another persistence context */;
PurchaseOrder managed = repository.save(detached);
~~~

For an entity detected as existing, `save` calls `merge` and returns the managed instance in the current transaction. Do not keep mutating `detached` after calling `save` while ignoring the return value.

### 7.3. save Does Not Know INSERT vs UPDATE Intent on Its Own

There is no hidden parameter like:

~~~text
save(..., mode = INSERT_ONLY)
save(..., mode = UPDATE_ONLY)
~~~

Spring Data inspects metadata and `isNew` to choose the JPA API. An entity with a non-null ID could be a new record using an assigned ID; a detached entity with an ID pointing to a deleted row also behaves depending on `@Version`/provider. **Never use `save` to check row existence or perform an atomic upsert.**

### 7.4. save Returns T, Not Guaranteed to Be the Same Reference

~~~java
PurchaseOrder returned = repository.save(input);

boolean sameObject = returned == input;
~~~

On the `persist` path, it is normally the same object. On the `merge` path with detached input, it is usually different. When code may receive either new or detached entities, always use `returned` to avoid branch-dependent bugs.

## 8. How Does Spring Data Determine Whether an Entity Is New?

Spring Data JPA typically inspects signals provided by `EntityInformation`. Basic rules:

1. If there is a **non-primitive** `@Version` property, Spring Data JPA normally treats `version == null` as new.
2. If there is no suitable non-primitive version, it normally checks `id == null` vs. non-null.
3. If the entity implements `Persistable`, Spring Data can call `isNew()` directly.
4. With custom `EntityInformation`/repository factories, applications can define custom behavior.

These rules belong to Spring Data JPA, **not** general rules across all `EntityManager.persist`/`merge` providers.

### 8.1. Null Generated ID

~~~java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
~~~

A newly constructed entity has `id=null`, so `save` normally detects it as new.

### 8.2. Assigned ID Already Populated Before Persist

~~~java
@Entity
public class Country {
    @Id
    private String isoCode;

    private String displayName;
}
~~~

Application creates:

~~~java
Country country = new Country("VN", "Vietnam");
repository.save(country);
~~~

The ID `"VN"` is non-null even though the row does not yet exist. Without another `isNew` mechanism, Spring Data may classify the entity as existing and call `merge`. Hibernate may have to check existing DB state or perform unnecessary SQL compared to the `persist` path. You cannot assume an assigned ID automatically means the entity is detached.

### 8.3. Nullable @Version Helps Identify New Entities

~~~java
@Entity
public class ReferenceCode {
    @Id
    private String code;

    @Version
    private Long version;
}
~~~

With `code` populated yet `version=null`, Spring Data JPA typically recognizes the entity as new. After persist/flush, the provider manages the version value per mapping.

**Do not use primitive `long version` to distinguish null vs. existing**, because primitive `long` defaults to `0` and has no null signal. Spring Data typically falls back to ID inspection when version is primitive.

### 8.4. Implementing Persistable When Explicit isNew Control Is Needed

An entity with an assigned ID can do:

~~~java
import jakarta.persistence.*;
import org.springframework.data.domain.Persistable;

@Entity
public class ReferenceCode implements Persistable<String> {
    @Id
    private String code;

    private String label;

    @Transient
    private boolean isNew = true;

    protected ReferenceCode() {}

    public ReferenceCode(String code, String label) {
        this.code = code;
        this.label = label;
    }

    @Override
    public String getId() {
        return code;
    }

    @Override
    public boolean isNew() {
        return isNew;
    }

    @PostPersist
    @PostLoad
    void markNotNew() {
        isNew = false;
    }
}
~~~

Here `@Transient` is `jakarta.persistence.Transient`, not Java's `transient` keyword. The flag starts `true` for newly created Java objects; `@PostPersist` and `@PostLoad` flip it to `false` once persisted or loaded.

Notes:

- `isNew` only serves **branch selection inside `repository.save`**. It does not enforce uniqueness or check atomic existence.
- If the entity is serialized/deserialized across layers, the flag may lose its accurate state.
- If the application constructs a detached copy with an assigned ID leaving `isNew=true`, `save` may mistakenly call `persist`.
- Never treat `Persistable.isNew()` as a guarantee that the row does not already exist in the database.

### 8.5. Do Not Rely on equals/hashCode to Determine Newness

Lombok `@Data` or `equals`/`hashCode` based on mutable IDs can break `Set`/collection behavior before and after ID assignment. Those methods are not Spring Data's official replacement for `entityInformation.isNew`. Design stable entity identity aligned with domain rules and Hibernate proxy semantics.

## 9. saveAndFlush(): Save Then Flush, Not Commit

Common Spring Data JPA implementation equivalent:

~~~java
@Transactional
public <S extends T> S saveAndFlush(S entity) {
    S result = save(entity);
    flush();
    return result;
}
~~~

Therefore:

- `saveAndFlush` still picks `persist` or `merge` based on `isNew`.
- It returns the appropriate instance just like `save`.
- After saving, it calls `EntityManager.flush()`.
- It **does not define an independent transaction commit** if the caller already opened a transaction.

### 9.1. Flush Synchronizes the Action Queue

Inside a persistence context, Hibernate can buffer `INSERT`/`UPDATE`/`DELETE` operations to send to the DB when needed. `flush` asks to synchronize pending changes, ordered by the provider's action queue and constraints.

~~~java
@Transactional
public void example(PurchaseOrderRepository repository) {
    PurchaseOrder order = new PurchaseOrder(
        "DRAFT", new BigDecimal("250.00"), Instant.now());

    repository.save(order);
    // No guarantee all INSERTs ran right on this line.

    repository.flush();
    // Pending changes are synchronized to the DB inside the transaction.
}
~~~

### 9.2. Flushing **the Entire Persistence Context**

An important trap:

~~~java
@Transactional
public void example(
        CustomerRepository customers,
        PurchaseOrderRepository orders) {

    Customer customer = customers.findById(10L).orElseThrow();
    customer.changeName("New name"); // managed, currently dirty.

    PurchaseOrder order = new PurchaseOrder(
        "DRAFT", new BigDecimal("20.00"), Instant.now());

    orders.saveAndFlush(order);
}
~~~

`saveAndFlush(order)` does not mean "flush only this order." `EntityManager.flush()` synchronizes **all pending managed changes** in the associated persistence context, including the dirty `Customer`.

If `Customer` violates a constraint, the exception can surface on `saveAndFlush(order)`, misleading developers into blaming `Order`. Inspect the SQL and actual failing constraint.

### 9.3. Flush Does Not Make Data Immediately Visible to Other Transactions

Timeline:

~~~mermaid
sequenceDiagram
    participant S as Spring Service
    participant EM as EntityManager
    participant DB as Database
    participant O as Other Transaction
    S->>EM: saveAndFlush(order)
    EM->>DB: INSERT/UPDATE in transaction T1
    DB-->>EM: SQL completes
    O->>DB: SELECT same row
    DB-->>O: Per isolation; normally does not see T1's uncommitted changes
    S->>DB: COMMIT T1
    DB-->>S: Commit succeeds
    O->>DB: New SELECT
    DB-->>O: Can observe committed data
~~~

In PostgreSQL `READ COMMITTED`, another transaction does not read T1's uncommitted changes. Even after commit, another transaction's snapshot may differ depending on isolation. **flush ≠ commit ≠ system-wide visibility**.

### 9.4. Rollback After Flush Still Undoes the SQL

~~~java
@Transactional
public void createAndAbort(
        PurchaseOrderRepository repository) {
    PurchaseOrder order = new PurchaseOrder(
        "DRAFT", new BigDecimal("10.00"), Instant.now());

    repository.saveAndFlush(order);

    throw new IllegalStateException("Abort transaction");
}
~~~

Under standard Spring `@Transactional` defaults, the unchecked exception rolls back the transaction. Even though `INSERT` was sent to the DB on flush, the row will not exist after rollback. Side effects **outside the DB transaction** such as emails or HTTP calls do not roll back automatically, so never trigger external side effects based merely on flush.

### 9.5. Errors Can Still Appear at Commit

`saveAndFlush` often surfaces certain SQL/constraint errors early, yet does not guarantee all DB errors have appeared:

- Deferred constraints may be checked at commit.
- Transaction serialization/deadlocks can fail late.
- Triggers, stored procedures, or transaction coordination have their own timing.
- Code running after flush can introduce new changes before commit.

Never treat `saveAndFlush` as a guarantee that "the transaction will definitely succeed."

## 10. Flush Mode: Hibernate Can Auto-Flush When Needed

JPA defines `FlushModeType.AUTO` and `COMMIT`; Hibernate also provides provider-specific flush modes such as `ALWAYS` or `MANUAL` depending on API/version.

### 10.1. AUTO Does Not Mean Flushing Only at Commit

With `AUTO` flush mode, Hibernate can flush before certain queries to guarantee query results reflect pending state per contract. Example:

~~~java
@Transactional
public long countPaid(
        EntityManager em,
        PurchaseOrderRepository repository) {

    PurchaseOrder order = new PurchaseOrder(
        "PAID", new BigDecimal("99.00"), Instant.now());
    repository.save(order);

    return em.createQuery("""
        select count(o)
        from PurchaseOrder o
        where o.status = 'PAID'
        """, Long.class).getSingleResult();
}
~~~

Hibernate may decide to flush before the query because the query targets a table with pending changes. Do not rely on `saveAndFlush` solely to make a same-transaction `SELECT` see new data unless specific requirements and flush modes demand it.

### 10.2. FlushModeType.COMMIT Does Not Mean "Never Flush"

`COMMIT` primarily adjusts synchronization before queries; transaction commit still normally flushes pending changes. JPA specifies cases where pre-commit query visibility of pending changes is not guaranteed as in `AUTO`. When exact behavior matters, test against your actual Hibernate version and DB.

### 10.3. Read-Only and MANUAL

Spring `@Transactional(readOnly=true)` can apply Hibernate optimizations such as flush mode/read-only handling depending on version and configuration. It is **not permission to modify an entity expecting flushing to happen like a write transaction**.

If a service performs updates, use a proper `@Transactional` rather than relying on a read-only context to save/flush. Nor is `readOnly` an absolute database security constraint across all environments.

## 11. Spring's Transaction Boundary Decides Commit

Spring Data `JpaRepository` typically applies transaction semantics to CRUD methods: read methods are usually read-only and write methods like `save`/`saveAndFlush` define transactions on the repository implementation.

However, if a service already has `@Transactional`, repository methods **join the outer transaction** under default propagation.

### 11.1. Calling Repository Directly Without an Outer Transaction

~~~java
PurchaseOrder saved = repository.save(order);
~~~

In standard Spring Data JPA configuration, `save` runs inside the repository transaction. When the repository method completes, if it created that transaction and succeeded without error, Spring commits it; flush occurs at commit.

Thus after `save` returns at a layer lacking an outer transaction, the database is normally committed—yet **that is due to the repository's transaction interceptor**, not because `save` itself means "commit immediately."

### 11.2. With an Outer Transaction: Both Saves Commit or Roll Back Together

~~~java
@Service
public class OrderApplicationService {
    private final PurchaseOrderRepository orders;
    private final AuditRepository audits;

    public OrderApplicationService(
            PurchaseOrderRepository orders,
            AuditRepository audits) {
        this.orders = orders;
        this.audits = audits;
    }

    @Transactional
    public Long placeOrder(PurchaseOrder order) {
        PurchaseOrder saved = orders.save(order);
        audits.save(AuditEntry.forNewOrder(saved.getId()));
        return saved.getId();
    }
}
~~~

Both repositories normally join the same transaction. If the `Audit` insert or a late validation fails, both writes roll back. Do not call `saveAndFlush` trying to commit `Order` ahead of `Audit`; doing so breaks atomicity unless transactions are truly split.

### 11.3. Self-Invocation and @Transactional

~~~java
@Service
class PaymentService {
    public void execute() {
        persistPayment(); // Self-invocation.
    }

    @Transactional
    public void persistPayment() {
        // ...
    }
}
~~~

In standard proxy-based Spring configuration, calling a method on `this` inside the same bean bypasses the transaction proxy, so the annotation may not apply as desired. Put transaction boundaries on public service methods invoked through Spring beans/proxies or use another explicit transaction design.

### 11.4. REQUIRES_NEW Changes the Picture

If a write is wrapped in `@Transactional(propagation = REQUIRES_NEW)`, it gets an independent transaction/commit from the caller per Spring semantics. That is a **transaction propagation decision**, not a difference between `save` and `saveAndFlush`. Never use `REQUIRES_NEW` merely to "make sure it saves to the DB" when business rules require an atomic transaction.

## 12. Dirty Checking: Managed Entities Do Not Always Need Another save

A common update pattern:

~~~java
@Transactional
public void pay(Long id) {
    PurchaseOrder order = repository.findById(id)
        .orElseThrow();

    order.markPaid();
}
~~~

While `order` is managed in the persistence context, Hibernate detects changes and emits an `UPDATE` at flush/commit if mappings and transaction state permit.

### 12.1. Adding save at the End Is Optional

~~~java
@Transactional
public void pay(Long id) {
    PurchaseOrder order = repository.findById(id)
        .orElseThrow();

    order.markPaid();
    repository.save(order); // Usually unnecessary for dirty checking to work.
}
~~~

Calling `save` on an already-managed entity may not trigger an extra `UPDATE` if dirty checking sees identical state, yet it is not a prerequisite for synchronization. Do not turn `save` into a manual "mark dirty" ritual.

### 12.2. When Is save Still Needed?

If `order` is **new/transient** and not yet persisted, calling `save` is standard at the repository layer. If you intentionally work with a detached entity and want to merge it, `save` fits—provided you use the returned managed instance and account for complete state and concurrency.

### 12.3. L1 Context Has Boundaries

~~~java
PurchaseOrder order = repository.findById(id).orElseThrow();
order.markPaid();
~~~

If code runs outside a service transaction and the repository's read transaction already ended, `order` may be detached. Changes after `findById()` **are not guaranteed to auto-flush**. That is why service `@Transactional` matters far more than habitually calling `save`.

### 12.4. Do Not Let Open Session in View Hide Design Flaws

Spring Boot may enable Open Session/EntityManager in View in web apps depending on configuration. That keeps the persistence context attached to the request, yet does not turn post-service actions into proper write transactions. Map DTOs and handle mutations inside `@Transactional` services rather than relying on serializers still accessing lazy associations.

## 13. Timeline Comparison: save, flush, and commit

An example:

~~~java
@Transactional
public void create(PurchaseOrderRepository repository) {
    PurchaseOrder a = new PurchaseOrder(
        "DRAFT", new BigDecimal("10.00"), Instant.now());
    repository.save(a);             // A is persisted/merged per isNew.

    PurchaseOrder b = new PurchaseOrder(
        "DRAFT", new BigDecimal("20.00"), Instant.now());
    repository.saveAndFlush(b);     // Syncs both A and B if in the same context.

    // Code keeps running; transaction has not ended yet.
}
// Proxy transaction manager flushes/commits when the method returns.
~~~

An illustrative timeline with `SEQUENCE`:

~~~text
T0  Begin transaction
T1  save(A)
    - Obtain/assign ID from sequence if needed
    - A becomes managed
    - INSERT may remain pending

T2  saveAndFlush(B)
    - B becomes managed
    - Hibernate.flush()
    - INSERT A and INSERT B may be sent

T3  Still inside transaction; can still roll back

T4  Commit
    - Flush any remaining pending actions
    - Database commits; changes become committed
~~~

If `B` used `IDENTITY`, `B`'s insert could occur earlier than T2 to retrieve the key; this is why SQL timing cannot be captured by one rigid diagram for all generators.

### 13.1. Why Might SQL Logs Show INSERT Before saveAndFlush?

With `IDENTITY`, the generated key is needed. With `AUTO` flush, a query can trigger an earlier flush. With custom SQL or cascades, the provider may proactively execute statements sooner. **Read SQL logs alongside generator, transaction, and flush mode**, not just repository method names.

### 13.2. Why Might No UPDATE Appear Despite Calling saveAndFlush?

If managed state did not change (not dirty) or no update is needed, flush emits no `UPDATE` for that entity. `saveAndFlush` requests syncing pending changes; it does not force emitting an SQL statement for the passed-in object.

## 14. IDENTITY, SEQUENCE, Assigned IDs, and Key Assignment Timing

### 14.1. IDENTITY

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

The database generates the ID during `INSERT`. Hibernate normally must send `INSERT` to the DB to learn the ID value, which can affect JDBC batch inserts. Exact timing varies with transaction/flush.

### 14.2. SEQUENCE

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "order_gen")
@SequenceGenerator(
    name = "order_gen",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 50
)
private Long id;
~~~

Hibernate can fetch IDs from the sequence/optimizer prior to `INSERT`; having an ID normally does not prove SQL `INSERT` has run or committed.

### 14.3. Assigned ID

~~~java
@Id
private UUID id;
~~~

The application assigns the ID itself. That is no proof the entity already exists. Spring Data's ID-only `isNew` may choose `merge`; consider nullable `@Version` or `Persistable` if your model requires it.

### 14.4. Do Not Check Existence by Inspecting the ID

Wrong:

~~~java
if (order.getId() != null) {
    // Row definitely exists?
}
~~~

Incorrect: the ID may have been assigned while the transaction is uncommitted, or a UUID was generated before `persist`. To verify business existence, rely on unique constraints, transaction checks, or explicit queries.

## 15. Optimistic Locking and @Version

With entity:

~~~java
@Version
private Long version;
~~~

Hibernate uses `version` in `UPDATE`/`DELETE` to detect conflicts across transactions.

### 15.1. Scenario: Two Users Editing the Same Order

~~~text
T1 reads Order #101 version=3
T2 reads Order #101 version=3
T1 changes status and commits -> version=4
T2 changes totalAmount and flushes/commits
  -> UPDATE with version=3 matches 0 rows
  -> optimistic-lock conflict
~~~

JPA/Hibernate throws `OptimisticLockException` or a Hibernate-specific stale-object exception; Spring may translate it into an optimistic locking `DataAccessException`. Detection usually occurs at flush/commit.

### 15.2. saveAndFlush Can Surface Conflicts Earlier

~~~java
@Transactional
public void update(PurchaseOrder detached) {
    repository.saveAndFlush(detached);
    // If version-checked update runs during flush,
    // the exception can surface here.
}
~~~

However, there is no guarantee all conflicts surface at `saveAndFlush`, as constraints, transaction behavior, and subsequent modifications still apply. Flushing early only makes sense when SQL must execute before a dependent step.

### 15.3. merge Does Not Resolve Conflicts Automatically

If a client sends a stale detached entity, `merge` will attempt to copy the old state. `@Version` helps catch certain stale updates, yet cannot decide business conflict resolution. Never retry `merge` by stripping the version, as that risks overwriting someone else's changes.

### 15.4. Without @Version

Depending on mappings and SQL, two concurrent transactions updating an entity can cause lost updates, especially when merging stale state. Evaluate optimistic locking, explicit locking, or conditional updates per business needs; picking `save` vs. `merge` is not a concurrency synchronization mechanism.

## 16. Cascade: persist and merge Can Propagate to Associations

Mapping:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE},
    orphanRemoval = true
)
private List<OrderItem> items = new ArrayList<>();
~~~

`CascadeType.PERSIST` lets persisting `Order` propagate to new `OrderItem`s along the configured relation. `CascadeType.MERGE` lets merging the parent propagate to related children.

### 16.1. Creating a New Aggregate

~~~java
PurchaseOrder order = new PurchaseOrder(
    "DRAFT", new BigDecimal("200.00"), Instant.now());
OrderItem item = new OrderItem(/* ... */);

order.addItem(item); // Sets both sides of the association.
entityManager.persist(order);
~~~

When cascade `PERSIST` is valid and the owning side `item.order` is set, Hibernate inserts `Order` and `Item` per FK dependencies. Without cascade, persisting the parent does not automatically persist new children. Add cascades strictly matching lifecycle ownership rather than putting `CascadeType.ALL` everywhere out of convenience.

### 16.2. Merging a Detached Graph Carries Higher Risk Than Merging a Scalar

If a detached `Order` holds an incomplete list of items:

~~~text
DB:       [Item A, Item B, Item C]
Detached: [Item A]
~~~

With `MERGE` cascade and `orphanRemoval`, merging can trigger collection synchronization that deletes children omitted from the input state (depending on collection initialization/mapping). If a request only intends to change status, **never build a detached aggregate missing items** and merge it.

### 16.3. Write Helpers Keeping Associations Consistent

~~~java
public void addItem(OrderItem item) {
    items.add(item);
    item.setOrder(this);
}
~~~

This is an example helper inside `PurchaseOrder`; `OrderItem` needs an appropriate setter/constructor. With bidirectional `OneToMany`/`ManyToOne`, `Item` is the owning side holding the FK. Adding only to the inverse collection while forgetting `item.order` causes wrong/null FK inserts.

### 16.4. Persist and Merge with Cascades Are Not Simple Deep Copies

Hibernate handles entity identities, states, proxies, cascading rules, and the action queue. Merging complex detached graphs can run into multiple detached representations of the same ID, transient references, or state conflicts. Avoid treating `merge` as a simple `deepClone` function.

## 17. Handling Updates from REST DTOs Instead of Merging Client-Built Entities

A controller receives a request:

~~~java
public record UpdateOrderRequest(String status) {}
~~~

Service:

~~~java
@Service
public class OrderService {
    private final PurchaseOrderRepository repository;

    public OrderService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void payOrder(
            Long orderId,
            Long authenticatedTenantId) {

        PurchaseOrder order = repository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        if (!orderBelongsToTenant(order, authenticatedTenantId)) {
            throw new AccessDeniedException("Access denied");
        }

        order.markPaid();
        // Managed -> dirty checking on transaction flush.
    }
}
~~~

Helpers `orderBelongsToTenant`, `OrderNotFoundException`, and `AccessDeniedException` should be defined/imported per your project; this snippet illustrates the application service boundary.

### 17.1. Benefits of the Load-Modify Pattern

- Preserves fields omitted from the request.
- Avoids accidentally altering collections.
- Allows checking business invariants against current state.
- Enables explicit tenant/authorization checks.
- Pairs cleanly with `@Version`/optimistic locking.
- Eliminates confusion between detached and managed entities.

### 17.2. Do Not Let Clients Pick IDs/Versions Arbitrarily

For REST updates, IDs normally come from the route and versions from an explicit `ETag`/version contract; never bind raw JSON directly into an entity letting clients alter `tenantId`, `ownerId`, `version`, or internal flags. Those are not ordinary updatable fields.

### 17.3. Partial Updates with Null Require Explicit Semantics

In a `PATCH` request, an omitted field and a field explicitly sent as `null` can mean different things. JPA `merge` has no "copy only provided fields" semantics. Use DTO/patch commands distinguishing absent/null/present and apply them to the managed entity per business rules.

## 18. saveAll and saveAllAndFlush

Spring Data JPA provides collection operations like `saveAll` and `saveAllAndFlush` (depending on repository interface/version).

~~~java
List<PurchaseOrder> saved =
    repository.saveAll(orders);
~~~

In standard `JpaRepository` implementations, `saveAll` calls `save` for each entity in the collection:

~~~java
for (PurchaseOrder order : orders) {
    result.add(save(order));
}
~~~

It **does not automatically equate to a multi-row SQL INSERT or JDBC batching**. Hibernate batching depends on ID generator, transaction, dialect, JDBC batch size, ordering, and flush behavior.

### 18.1. saveAllAndFlush Still Flushes the Context

~~~java
List<PurchaseOrder> saved =
    repository.saveAllAndFlush(orders);
~~~

This saves the entities and then flushes. It does not mean "commit row by row" and does not guarantee lower overhead than `saveAll`.

### 18.2. Large Batch Inserts

For 100,000 rows, keeping all entities managed in one transaction/context grows memory and dirty-checking overhead.

An approach using `EntityManager`:

~~~java
@Transactional
public void insertBatch(
        List<ImportRow> rows,
        EntityManager em) {

    int batchSize = 100;
    for (int i = 0; i < rows.size(); i++) {
        em.persist(toEntity(rows.get(i)));

        if ((i + 1) % batchSize == 0) {
            em.flush();
            em.clear();
        }
    }
    em.flush();
    em.clear();
}
~~~

This is a general illustration. Flush/clear only manages persistence context size; it does not split the transaction into multiple commits. If one transaction wraps all 100,000 rows, a rollback still undoes all inserts. For large imports, consider one transaction per batch via a Spring-proxied service boundary.

### 18.3. Be Careful with clear

`em.clear()` detaches **all** managed entities in the `EntityManager`, not just the newly persisted ones. If the service holds other objects needing modification before commit, `clear` breaks dirty checking for them. Isolate batch imports in their own transaction/context when possible.

### 18.4. Batching and IDENTITY

`IDENTITY` typically forces Hibernate to `INSERT` each entity individually to obtain its ID, hindering JDBC insert batching. If a workload demands high insert throughput, review ID strategy (`SEQUENCE`/pooling), batching properties, and database behavior. Never promise `saveAllAndFlush` fixes performance on its own.

## 19. saveAndFlush for Early Constraint Checks: When Is It Worth Using?

Suppose `email` has a unique constraint in the database and the service needs to detect conflicts before executing the next step:

~~~java
@Transactional
public void register(Customer customer) {
    customerRepository.saveAndFlush(customer);
    // Unique violation (if checked immediately by DB) can surface here.
}
~~~

Flushing pushes pending `INSERT`/`UPDATE` statements to the DB inside the transaction; if `UNIQUE` is checked immediately, the exception surfaces before subsequent code runs.

### 19.1. A Real Database Constraint Is Still Mandatory

Code:

~~~java
if (!repository.existsByEmail(email)) {
    repository.save(customer);
}
~~~

does not prevent races: two transactions can both see the email absent and both insert. A database `UNIQUE` constraint enforces uniqueness. You can translate conflicts into appropriate business errors, while handling transaction state properly after exceptions.

### 19.2. Catching Exceptions Once a Transaction Has Failed

If a JDBC/constraint exception occurs during flush, the transaction may be marked rollback-only or a PostgreSQL transaction enters an aborted state. Never catch the exception and continue calling repositories in the same transaction as if nothing failed.

Depending on use case:

- Let the exception propagate, roll back, and map to HTTP 409/validation in an outer layer.
- Put failable operations in a separate transaction if independent retry is needed.
- Use native upsert/`insert-on-conflict` when business rules genuinely require idempotency/UPSERT.

Do not treat `saveAndFlush` as a race-condition fix: it only shifts when SQL is sent.

### 19.3. Side Effects After Flush Are Not Guaranteed Committed

Architecturally flawed:

~~~java
@Transactional
public void createAndNotify(PurchaseOrder order) {
    repository.saveAndFlush(order);
    mailGateway.sendConfirmation(order.getId());
    // Afterward, the transaction may still roll back.
}
~~~

Sent emails do not roll back automatically when the DB transaction fails. When events must emit only after commit, use transaction synchronization/after-commit hooks or a transactional outbox matching reliability needs.

### 19.4. When Is Flush Genuinely Needed?

It can be justified when:

- The DB must validate immediate constraints before a subsequent step.
- SQL must run before a special native/JDBC operation not automatically synchronized by the provider.
- Pending batches must be cleared periodically during large imports.
- A workflow depends on DB-generated values supported by the provider after flush/refresh.

Do not call `saveAndFlush` in every CRUD endpoint just to "make sure it saved"; excessive flushes hurt batching and add round-trips.

## 20. Merge and Missing Rows: Not a Reliable Upsert

A misconception:

~~~java
repository.save(entityWithId);
// If row exists, UPDATE; if missing, INSERT—atomic for sure?
~~~

Incorrect. `save` picks `persist`/`merge` via `isNew`; `merge` may read or process detached/new state depending on mapping/version. In newer Hibernate versions, a detached entity with a generated ID or non-primitive `@Version` indicating it was previously persisted—yet the DB row is gone—can cause `merge` to throw an optimistic-lock exception instead of inserting.

More importantly, **there is no atomic UPSERT guarantee** like SQL `INSERT ... ON CONFLICT DO UPDATE`.

### 20.1. Race When Checking Existence Then Saving

~~~text
T1: findByBusinessKey("X") -> missing
T2: findByBusinessKey("X") -> missing
T1: save(new entity) -> INSERT
T2: save(new entity) -> INSERT
~~~

Without a unique constraint, two duplicate business-key rows can be created. With a constraint, one transaction must handle the conflict.

### 20.2. When a Real UPSERT Is Needed

With PostgreSQL, you can use:

~~~sql
INSERT INTO reference_codes(code, label)
VALUES (:code, :label)
ON CONFLICT (code)
DO UPDATE SET label = EXCLUDED.label;
~~~

This is PostgreSQL native SQL, not `merge` semantics. When using native DML, account for existing entities in the persistence context, `@Version`/lifecycle callbacks, and cache synchronization. Choose upserts based on business contracts and tests, rather than as a trick to replace `save` everywhere.

## 21. Mixing Repository save with EntityManager.persist/merge

Within the same transaction configured with the same `EntityManagerFactory`, repositories and an injected `EntityManager` normally share one persistence context.

~~~java
@Service
public class OrderPersistenceService {
    @PersistenceContext
    private EntityManager em;

    private final PurchaseOrderRepository repository;

    public OrderPersistenceService(
            PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Long createOne() {
        PurchaseOrder order = new PurchaseOrder(
            "DRAFT", new BigDecimal("50.00"), Instant.now());
        em.persist(order);
        // No need to call repository.save(order) again.
        return order.getId();
    }
}
~~~

Never call both `persist` and `save` on the same entity hoping to increase reliability. Both aim to put the entity into the persistence context; for managed entities, dirty checking handles modifications. If flushing is needed, `em.flush` or `repository.flush` exists, remembering both flush the whole context.

### 21.1. Repositories Are Data Use-Case Abstractions

Benefits of Spring Data repositories:

- Simple CRUD, expressive query method names.
- Easy integration with paging/sorting/specifications.
- Spring transaction defaults and exception translation.
- Less boilerplate in the persistence layer.

Benefits of direct `EntityManager`:

- Intentional control over `persist` vs. `merge`.
- Building `CriteriaQuery`/named queries/custom operations.
- Explicit `flush`/`clear`/`detach`/`refresh` and lifecycle operations.
- Implementing complex batches/workflows.

There is no rule that "`EntityManager` is always faster than repositories" or vice versa. The primary difference lies in API abstraction and how you manage context/transactions.

### 21.2. Multiple EntityManagerFactories

If a project has two `DataSource`/`EntityManagerFactory` beans, a repository may belong to persistence unit A while the injected `EntityManager` belongs to B. Operations/transactions/caches are not automatically shared. Verify `@EnableJpaRepositories`, `transactionManager`, `@PersistenceContext(unitName=...)`, and datasource wiring; never assume every `EntityManager` points to the same DB.

## 22. Bulk Updates and Native SQL Bypass Dirty Checking

A statement:

~~~java
@Modifying
@Query("""
    update PurchaseOrder o
    set o.status = :status
    where o.id = :id
    """)
int updateStatus(@Param("id") Long id,
                 @Param("status") String status);
~~~

is bulk HQL DML, differing from:

~~~java
PurchaseOrder order = repository.findById(id).orElseThrow();
order.markPaid();
~~~

Bulk DML hits the database directly, bypassing lifecycle callbacks, per-entity dirty checking, and standard `@Version` handling unless the DML explicitly increments/checks version.

### 22.1. Managed Entities Can Become Stale

~~~java
@Transactional
public void bulkUpdateThenRead() {
    PurchaseOrder order = repository.findById(id).orElseThrow();

    repository.updateStatus(id, "PAID");

    // order may still hold the old status in the persistence context.
    System.out.println(order.getStatus());
}
~~~

Because the persistence context is an identity map, subsequent queries may return the stale managed object. Decide on `flush`/`clear`/`refresh` within an appropriate scope or avoid mixing bulk DML with loaded entities.

### 22.2. @Modifying Options

Spring Data JPA offers:

~~~java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query("update PurchaseOrder o set o.status = :status where o.id = :id")
int updateStatusAndClear(...);
~~~

`flushAutomatically` flushes before the bulk DML; `clearAutomatically` detaches the context after the query. Both affect **the entire context**, potentially impacting other entities being edited. Do not enable them automatically on every repository method without evaluating boundaries.

### 22.3. saveAndFlush Does Not Fix Stale Context After Native DML

If a native query just updated the DB while an old managed object sits in L1, calling `saveAndFlush(object)` does not mean "reload object from DB." To refresh stale data, use `refresh`/`clear` or a new transaction per business logic, avoiding writing stale state back over DB changes.

## 23. Differences When Working with @Transactional(readOnly = true)

Example:

~~~java
@Transactional(readOnly = true)
public void readOnlyExample() {
    PurchaseOrder order =
        repository.findById(101L).orElseThrow();
    order.markPaid();
}
~~~

This code is intentionally wrong: it mutates inside a transaction declared read-only. Depending on Spring/Hibernate configuration, changes may not flush as expected or other SQL may still run, yet you cannot rely on `readOnly` to guarantee valid writes.

Correct:

~~~java
@Transactional
public void pay(Long id) {
    PurchaseOrder order =
        repository.findById(id).orElseThrow();
    order.markPaid();
}
~~~

### 23.1. @Transactional Is Not Just a Decorative Annotation

If a service method does not actually pass through the Spring transaction interceptor (e.g., self-invocation, non-Spring-managed bean, method incompatible with proxy rules), code may run without the expected transaction. Observe `TransactionSynchronizationManager` and test transactional behavior under your configuration.

### 23.2. Open Session in View Does Not Replace Service Transactions

When OSIV keeps the persistence context open for a web request, controllers can read lazy associations after the service finishes. However, mutations past the transaction boundary should not rely on OSIV to persist automatically. Put write use cases inside `@Transactional` services and return DTOs.

## 24. Special Traps with merge and version

### 24.1. Detached Entity Loaded Before Data Changed

~~~text
Session A reads Order #101, version 1 -> detached snapshot A
Session B modifies Order #101, commits -> version 2
Session C merges snapshot A (version 1)
~~~

If `@Version` and mappings are right, the provider should handle stale state per optimistic-lock semantics. Never strip version or overwrite the detached input with the current version to bypass conflicts.

### 24.2. Two Detached Objects with the Same ID

~~~java
PurchaseOrder left = /* detached #101 with status=PAID */;
PurchaseOrder right = /* detached #101 with status=CANCELLED */;
~~~

If both merge via cascade into the same persistence context, two representations of the same entity can cause conflicts, warnings, or Hibernate-config-dependent behavior. Never design workflows copying graphs with duplicate primary keys expecting `merge` to pick the right data. Manage one clear managed aggregate.

### 24.3. Merging a Detached Object Is Not a Replacement for Diffing

If business rules say "change only quantity on item #20," load the managed `Order`/`Item` and update that exact quantity. Passing a client-built detached graph missing other items easily breaks `orphanRemoval`. For complex graph updates, implement a diff algorithm (add/update/remove) in the service based on identity and permissions.

### 24.4. Version Is a Technical Field with Semantics

When using optimistic locking, versions must be read accurately from the DB, not chosen by clients. For API concurrency, put version in `ETag`, require `If-Match`, and validate in the service. Never treat `@Version` merely as a helper for Spring Data `isNew`; its primary role is detecting concurrent updates.

## 25. SQL Logging to See What Actually Happens

In development/test environments:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        format_sql: true
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

Bind parameter logging can record order details, emails, amounts, or sensitive information. Never enable `TRACE` by default in production.

### 25.1. SQL Timelines You May Encounter

| Action | Possible SQL Observed | What to Understand |
|---|---|---|
| `persist` new `SEQUENCE` | `SELECT nextval`, `INSERT` at flush | ID can exist before `INSERT` |
| `persist` new `IDENTITY` | Early `INSERT` to get key | Does not rigidly wait for flush |
| `save` new | Similar to `persist` path | Depends on `isNew` |
| `save` detached | `SELECT`/load and `UPDATE` at flush | Depends on merge state/context |
| `saveAndFlush` non-dirty managed | Possibly no `UPDATE` for that entity | Flush does not guarantee a dedicated SQL statement |
| `saveAndFlush` with multiple dirty entities in context | Multiple `INSERT`/`UPDATE`/`DELETE`s | Flushes entire context |
| `repository.findById` then modify in `@Transactional` | `UPDATE` at flush/commit | Dirty checking |
| Bulk `@Modifying` `UPDATE` | Direct SQL `UPDATE` | Persistence context may be stale |

### 25.2. Hibernate Statistics

~~~java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();

long before = stats.getPrepareStatementCount();

// Execute an isolated use case.

long statements =
    stats.getPrepareStatementCount() - before;
~~~

`Statistics` belongs to `SessionFactory`, so multiple threads can affect counters. Use isolated tests and SQL capture when exact statement counts are needed for a use case. Statement counts alone do not prove commit occurred or that the whole transaction succeeded.

### 25.3. Observing version in SQL

With `@Version`, illustrative SQL:

~~~sql
UPDATE purchase_orders
SET status = ?, version = ?
WHERE id = ? AND version = ?;
~~~

If `UPDATE` affects 0 rows due to a version mismatch, Hibernate throws an optimistic-lock exception. Exact SQL shape depends on dialect, dirty fields, and optimistic lock strategy.

## 26. Testing the Differences with Integration Tests

The goal is verifying **state, identity, SQL, and transactions**, not just asserting row counts.

### 26.1. Test That persist Makes the Passed-In Instance Managed

~~~java
@Test
void persistMakesNewEntityManaged() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    PurchaseOrder order = new PurchaseOrder(
        "DRAFT", new BigDecimal("10.00"), Instant.now());
    em.persist(order);

    assertTrue(em.contains(order));

    tx.rollback();
    em.close();
}
~~~

This example uses JUnit assertions and an initialized `EntityManagerFactory`. When Spring uses a container-managed `EntityManager`, test via `@Transactional` services or `TestEntityManager` rather than starting transactions manually on an injected shared proxy.

### 26.2. Test That merge Detached Returns a Managed Copy

~~~java
@Test
void mergeReturnsManagedInstance() {
    Long id = createAndCommitOrder();

    EntityManager first = emf.createEntityManager();
    PurchaseOrder detached = first.find(PurchaseOrder.class, id);
    first.close();

    EntityManager second = emf.createEntityManager();
    EntityTransaction tx = second.getTransaction();
    tx.begin();

    PurchaseOrder merged = second.merge(detached);

    assertFalse(second.contains(detached));
    assertTrue(second.contains(merged));
    assertNotSame(detached, merged);

    tx.rollback();
    second.close();
}
~~~

This test assumes `detached` came from a different `EntityManager` and no matching managed instance yet exists in `second`. Fixture `createAndCommitOrder` must perform a real commit. Never test reference identity using `equals`, as `equals`/`hashCode` may be overridden.

### 26.3. Test save Deciding New vs. Existing

For an entity with a generated ID:

1. Create entity with `id=null`.
2. Call `repository.save` in a service transaction.
3. Verify the entity is managed and row exists after commit.
4. Open another `EntityManager`, read, and detach.
5. Call `repository.save(detached)` and use the returned value.
6. Verify fields updated properly and optimistic-lock behavior works.

Never write tests tied to fixed `SELECT` counts, as JDBC batching, caching, and ID generators can alter SQL timing.

### 26.4. Test Assigned IDs and isNew

Create `ReferenceCode` with ID `"VN"` straight from the constructor and:

- Run `save` with default detection.
- Observe whether the `merge` path runs.
- Add `Persistable.isNew()` or nullable `@Version` per design.
- Inspect marker state after `@PostLoad`/`@PostPersist`.
- Prove `isNew=true` does not guarantee the ID is absent from the database.

### 26.5. Test saveAndFlush Followed by Rollback

~~~java
@Test
void flushDoesNotCommit() {
    Long id;
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    PurchaseOrder order = new PurchaseOrder(
        "DRAFT", new BigDecimal("15.00"), Instant.now());
    em.persist(order);
    em.flush();
    id = order.getId();

    tx.rollback();
    em.close();

    EntityManager verify = emf.createEntityManager();
    assertNull(verify.find(PurchaseOrder.class, id));
    verify.close();
}
~~~

The test uses `em.flush` to prove the underlying semantics; Spring's `saveAndFlush` calls `save` then `flush` inside a transaction, following the same non-commit rule. Use real transaction tests (without wrapping the whole test in an outer rollback transaction) to avoid L1/test transactions masking behavior.

### 26.6. Test @Version Conflicts

1. Commit `Order` at version 0.
2. Open two independent `EntityManager`s/transactions.
3. Both read the same ID.
4. Transaction A updates and commits.
5. Transaction B updates and flushes/commits.
6. Assert an optimistic-lock conflict occurs and B rolls back.
7. Verify the database retains A's state.

A test running everything in one `@Transactional` test method cannot simulate two independent transactions.

### 26.7. Test Cascades and Partial Updates

- Persist parent with children via cascade `PERSIST`.
- Merge detached aggregate with all children and verify behavior.
- Avoid accidentally treating partial DTOs as detached entities.
- Test updating a single field via load-modify to preserve items.
- Test `orphanRemoval` with intentional removals.

## 27. Common Errors and Fixes

| Symptom | Cause | Fix |
|---|---|---|
| `save` shows no immediate `INSERT` in SQL log | Persist/merge not flushed yet or specific generator | Check transaction/flush mode; don't equate `save` with SQL |
| Data still rolls back after `saveAndFlush` | Flush does not commit | Define clear transaction boundaries |
| `save` on detached returns a different object | `merge` creates/returns managed instance | Use the return value |
| Modifying input after `merge` doesn't update DB | Input stays detached | Modify the managed return value |
| `persist` throws *detached entity passed to persist* | Passed object with existing identity/lifecycle | Load managed or merge when appropriate |
| `save` on assigned-ID entity triggers `SELECT`/merge | `isNew` checks non-null ID | Nullable `@Version`/`Persistable` or explicit `persist` |
| `save(new)` doesn't always `INSERT` | `isNew` doesn't reflect newness or merge behavior | Check metadata/version/ID |
| `PATCH` update wipes existing fields | Merged object missing fields | Load managed entity and apply matching fields |
| `merge` removes items from collection | Detached graph/cascade/`orphanRemoval` | Diff aggregate on managed graph |
| Calling `save` on managed entity emits no SQL | Dirty checking sees no changes | Don't expect forced `UPDATE` just from `save` |
| Entity changes after `findById` outside TX aren't saved | Entity may be detached | Use `@Transactional` service |
| SQL fails during `saveAndFlush(order)` due to `Customer` | Entire persistence context flushes | Check all pending changes/constraints |
| `UNIQUE` violation after `save` | Error can surface at flush/commit | DB constraints and transaction rollback handling |
| Email sent then DB rolls back | Side effect outside DB transaction | After-commit/outbox |
| Transaction self-invocation doesn't run | Bypasses Spring proxy | Design valid service boundaries |
| Two `find` calls show no SQL, assumed L2 | L1 cache returned managed entity | Use separate contexts to test |
| `merge` updates wrongly under concurrent writes | Stale state/lost update | `@Version` and conflict handling |
| `saveAll` is very slow | No JDBC batching, `IDENTITY`, huge context | Batch config, `SEQUENCE`, flush/clear/tx splitting |
| Bulk update leaves entity stale | Bypasses L1/dirty checking | Refresh/clear or new transaction |
| Calling `saveAndFlush` everywhere slows queries | Excessive flushes, breaks batching | Flush only when genuinely needed |

## 28. Practice Exercises by Level

### Exercise A — Observing persist

1. Create `PurchaseOrder` with a `SEQUENCE` ID.
2. Start a transaction and call `em.persist()`.
3. Print `em.contains(order)` and `order.getId()`.
4. Check SQL before and after `em.flush()`.
5. Roll back and verify the row does not exist.
6. Switch to `IDENTITY` and compare `INSERT` timing.

### Exercise B — Practicing merge

1. Commit a `PurchaseOrder`.
2. Load it in `EntityManager` A, then close A.
3. Mutate the detached object.
4. Merge in `EntityManager` B.
5. Compare `detached == managed` and `em.contains()`.
6. Mutate `detached` again and verify that change does not sync automatically.
7. Mutate `managed`, commit, and verify final data.

### Exercise C — save and isNew

1. Create `JpaRepository<PurchaseOrder, Long>`.
2. Save an entity with null ID and observe the `persist` path.
3. Save a detached entity and observe the `merge` path.
4. Create an entity with a non-null assigned ID.
5. Implement `Persistable.isNew()` or add nullable `@Version`.
6. Test an entity with an ID whose DB row was deleted.
7. Explain why `save` is not an atomic upsert.

### Exercise D — saveAndFlush and Transactions

1. Write a `@Transactional` service calling `saveAndFlush`.
2. Intentionally throw an unchecked exception afterward.
3. Verify the transaction rolls back even though `INSERT` flushed.
4. In the same context, modify a `Customer` before `saveAndFlush(Order)`.
5. Observe both entities flushing.
6. Trigger an immediate DB `UNIQUE` constraint failure to observe the exception at flush.

### Exercise E — Dirty Checking

1. Call `repository.findById` inside a `@Transactional` service.
2. Change `status` and exit the method **without calling save**.
3. Verify the `UPDATE` at commit.
4. Repeat outside any transaction and explain detached state.
5. Test a `readOnly` transaction and observe actual behavior.

### Exercise F — DTO Updates and Cascades

1. Build a `PATCH` request containing only `status`.
2. Avoid binding directly onto the `PurchaseOrder` entity.
3. Load the managed entity, apply `status`, and validate state.
4. Create an `Order` with multiple `Items` and configure `orphanRemoval`.
5. Compare updating a single field against merging a detached graph missing items.
6. Design `add`/`remove` helpers preserving the owning side.

### Exercise G — Optimistic Locking

1. Add `@Version Long` to `PurchaseOrder`.
2. Open two transactions reading the same entity.
3. Commit transaction A first.
4. Flush transaction B and verify the conflict.
5. Translate the exception into a business response (e.g., HTTP 409).
6. Never auto-retry by dropping version or overwriting old state.

### Exercise H — Batching

1. Import several thousand `Orders` via `saveAll`.
2. Enable Hibernate statistics and SQL logs in tests.
3. Compare `SEQUENCE` and `IDENTITY`.
4. Configure an appropriate JDBC batch size.
5. Measure heap and SQL counts with/without batched flush+clear.
6. Try one transaction per batch and describe rollback semantics.

## 29. Implementation Decision Table

| Scenario | Usually Appropriate Choice | Why |
|---|---|---|
| Creating a new entity via Spring Data repository | `save(newEntity)` | Spring Data picks `persist` if recognized as new |
| Creating a new entity wanting explicit JPA API | `entityManager.persist(newEntity)` | The instance itself becomes managed |
| Already loaded managed entity in `@Transactional` service | Mutate entity, rely on dirty checking | No need to call `save` at the end |
| Full detached entity received, intentionally merging state | `merge` or `repository.save`, use return value | Copies state into managed instance |
| `PATCH` DTO with only a few fields | `findById` then mutate managed entity | Prevents overwriting omitted fields/collections |
| Need immediate SQL before a DB-dependent step | Intentional `flush` or `saveAndFlush` | Syncs SQL without committing |
| Need atomic transaction across multiple repositories | Service `@Transactional` | Commits/rolls back at use-case boundary |
| Need atomic UPSERT on unique key | Dedicated DB upsert/constraint mechanism | `save`/`merge` are not atomic upserts |
| Bulk importing large volumes | Batching, controlled context/transactions | `saveAll` does not auto-batch optimally |
| Need uniqueness enforcement | DB `UNIQUE` + conflict handling | `exists` + `save` has races |
| Need lost-update protection | `@Version` and conflict handling | Not achieved by choosing `saveAndFlush` |
| Bulk updating many rows | `@Modifying`/native DML with L1 management | Not always saving individual managed entities |

## 30. Checklist Before Using Any of the Four APIs

1. Is the entity **new, managed, or detached**?
2. Does it have a generated `@Id`, assigned ID, or `@Version`?
3. Will Spring Data `isNew()` choose `persist` or `merge`?
4. Do you need to keep the **return value** of `save`/`merge`?
5. Is the mutation inside a **genuine service `@Transactional`**?
6. Is immediate flushing needed, or is commit sufficient?
7. If calling `saveAndFlush`, are other entities dirty in the same context?
8. Is it clear that flush is not commit and data can still roll back?
9. Does the entity have `cascade` and `orphanRemoval`?
10. Is the input a **partial DTO** or incomplete detached graph?
11. Must business invariants or access permissions be checked before mutation?
12. Are `@Version`/optimistic locking present to catch concurrent writes?
13. Are unique/DB constraints enforced instead of race-prone application checks?
14. If using `IDENTITY`/`SEQUENCE`, are SQL and ID assignment timing clear?
15. If calling `saveAll`, have batching, memory, and transaction size been measured?
16. Are bulk DML/native SQL mixed with managed state?
17. Have rollback, generated IDs, merge identity, and patch updates been tested on a real DB?
18. Are off-transaction side effects avoided when relying only on flush?

## 31. Summary in Four Sentences

~~~mermaid
flowchart LR
    A[Passed-in entity] --> B{Spring Data isNew?}
    B -->|Yes| C[save -> persist]
    B -->|No| D[save -> merge]
    C --> E[Managed entity]
    D --> E
    E --> F{saveAndFlush?}
    F -->|Yes| G[Flush pending SQL]
    F -->|No| H[Wait for transaction/query flush]
    G --> I[Transaction still not guaranteed committed]
    H --> I
    I --> J[Commit or Rollback]
~~~

**persist**: registers a **new entity** with the persistence context; the passed-in object itself becomes managed when valid. `INSERT` may run early or late depending on generator/flush.

**merge**: copies state from a new/detached entity into **a returned managed instance**; the original detached object does not automatically become managed. It does not mean immediate `UPDATE` or atomic upsert.

**save**: Spring Data JPA API that picks **persist or merge** via new-entity detection. You cannot understand `save` without understanding `isNew()`, `@Id`, `@Version`, and `Persistable`.

**saveAndFlush**: executes **save then flushes** the persistence context; it does not mean **commit**, does not make uncommitted data visible to other transactions, and does not flush solely the passed-in entity.

In business services, the simplest and safest strategy is usually: **for new entities, call `save`/`persist`; for updates to already-managed entities, mutate the fields inside `@Transactional`; merge detached objects only when truly necessary and with full state awareness; flush proactively only when specific SQL timing dependencies exist.** Hibernate manages SQL through persistence contexts and transactions, not because calling methods named "save" more frequently makes persistence safer.
