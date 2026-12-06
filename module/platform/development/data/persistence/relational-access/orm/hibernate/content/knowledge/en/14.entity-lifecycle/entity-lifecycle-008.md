# refresh for Re-reading Data from the Database

In Hibernate/JPA, a **managed entity** does not always immediately reflect every change in the database. The persistence context keeps one Java object per loaded identity; when querying the same identity again, Hibernate typically reuses that object rather than automatically reloading all values from the database. If another transaction, trigger, stored procedure, or native SQL has modified the row, the managed object's state can be stale.

**`EntityManager.refresh(entity)`** instructs the JPA provider to **re-read the entity's persistent state from the database and overwrite the current state on that exact managed object**. It is useful for synchronizing fresh values, yet can **discard unflushed modifications**. Refresh also does not bypass transaction isolation on its own, does not "reattach" detached entities, and is not a mandatory step to read data after every `save()` call.

This lesson explains the entity lifecycle surrounding `refresh()`, how to use it, how it differs from `find()`/`flush()`/`clear()`/`merge()`, transaction and cache considerations, cascade REFRESH, Hibernate/Spring Data JPA examples, and situations to avoid.

## 1. Why Can Java Objects and the Database Differ?

Suppose an inventory entity:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    @Version
    private long version;

    protected InventoryItem() {}

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public int getStockQuantity() {
        return stockQuantity;
    }

    public long getVersion() {
        return version;
    }

    public void rename(String newName) {
        this.name = newName;
    }
}
~~~

When calling:

~~~java
InventoryItem item = em.find(InventoryItem.class, 10L);
~~~

Hibernate loads the row from the database if no corresponding managed instance exists yet. Initially:

~~~text
Database: id=10, name="Pencil", stock_quantity=100, version=1
Java:     item.name="Pencil", item.stockQuantity=100
~~~

Another transaction updates stock down to 80 and commits. The state becomes:

~~~text
Database: id=10, name="Pencil", stock_quantity=80, version=2
Java:     item.name="Pencil", item.stockQuantity=100
~~~

In the same persistence context, calling again:

~~~java
InventoryItem again = em.find(InventoryItem.class, 10L);
System.out.println(again == item); // Typically true.
~~~

`find()` typically returns the existing managed instance, so it does not guarantee stock is re-read. When you want to update that object from the database:

~~~java
em.refresh(item);
System.out.println(item.getStockQuantity());
~~~

If transaction isolation permits observing the latest matching commit, the value can be 80. **The `item` object remains the same Java reference**, not a different object swapped in.

### 1.1. First-Level Cache of the Persistence Context

Each `EntityManager` or Hibernate `Session` has a persistence context holding managed entities. One consequence is that within a context, a given entity identity is typically represented by one managed instance.

This helps Hibernate:

- Guarantee consistent identity within a unit of work.
- Track changes via dirty checking.
- Avoid reloading the same row from the DB on every `find()`.
- Coordinate relationships among managed entities.

However, the first-level cache does not automatically know about changes occurring outside Hibernate's transaction. `refresh()` is a tool to synchronize a specific object on demand.

## 2. What Does refresh() Do?

JPA API:

~~~java
void EntityManager.refresh(Object entity);
~~~

Fundamental requirement: `entity` must be **an entity currently managed by that exact EntityManager**; the context and transaction must be valid per JPA rules.

Core behavior:

1. The provider identifies the persistent identity and mapping of the object.
2. The provider re-reads persistent state from the database.
3. Appropriately mapped fields are updated on the managed object.
4. The object remains managed in the persistence context.
5. Local changes made prior to refresh on reloaded attributes can be overwritten.
6. Associations with cascade REFRESH can be refreshed according to mapping rules.
7. The method returns `void`, not a new instance.

Diagram:

~~~mermaid
sequenceDiagram
    participant Service as Java service
    participant PC as Persistence context
    participant DB as Database
    Service->>PC: find(Item, 10)
    PC->>DB: SELECT item
    DB-->>PC: stock=100
    PC-->>Service: managed item
    Note over DB: Another transaction updates stock=80
    Service->>PC: refresh(item)
    PC->>DB: Re-SELECT data
    DB-->>PC: stock=80 (if isolation allows)
    PC->>PC: Overwrite managed state
    PC-->>Service: Still the exact same item object
~~~

This diagram illustrates the principle. SQL, DB round-trips, lazy attribute handling, and associations depend on Hibernate, mapping, driver, dialect, and transaction isolation.

### 2.1. refresh Does Not Auto-Save or Commit

`refresh()` is a state-reloading operation; it is not synonymous with `commit()`. If modifications were flushed inside an uncommitted transaction, refresh can read back that transaction's state, yet the data can still roll back.

Therefore:

- **Flush** pushes pending write SQL to the DB.
- **Refresh** reloads persistent state from the DB.
- **Commit** completes the transaction and confirms changes.

These three operations solve three distinct tasks.

### 2.2. refresh Does Not Create a New Object

~~~java
InventoryItem item = em.find(InventoryItem.class, id);
InventoryItem alias = item;

em.refresh(item);

System.out.println(alias == item); // true
~~~

All variables pointing to the same object observe the reloaded state. This differs sharply from `clear()` + `find()`, where the latter can create a different managed instance while the old reference becomes detached.

## 3. Basic Example: Native SQL Modifies a Managed Row

Suppose entity:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private int quantity;

    protected Product() {}

    public Product(String name, int quantity) {
        this.name = name;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public int getQuantity() {
        return quantity;
    }

    public void rename(String value) {
        this.name = value;
    }
}
~~~

Example assumes `EntityManager em` is participating in a valid transaction and the `products` row already exists:

~~~java
Product product = em.find(Product.class, productId);

// Suppose initial quantity is 10.
System.out.println(product.getQuantity()); // 10

em.createNativeQuery("""
    UPDATE products
    SET quantity = :newQuantity
    WHERE id = :id
    """)
    .setParameter("newQuantity", 25)
    .setParameter("id", productId)
    .executeUpdate();

// Object in context may still hold the old value.
System.out.println(product.getQuantity()); // May be 10.

em.refresh(product);

System.out.println(product.getQuantity()); // 25
~~~

Native SQL modified the database row directly without calling a `Product` setter or relying on dirty checking for `quantity`. Refresh tells Hibernate to re-read the value into the managed entity.

**Not every native SQL execution requires a refresh.** If you only need the affected row count of a bulk UPDATE and will finish the transaction without reusing the object, refresh may be an unnecessary round-trip. Use it only when fresh managed state is needed.

### 3.1. Does the Object Stay Managed After refresh?

~~~java
Product product = em.find(Product.class, id);

System.out.println(em.contains(product)); // true

em.refresh(product);

System.out.println(em.contains(product)); // true
~~~

Under normal circumstances, refresh preserves the managed state. Therefore, valid persistent modifications **after refresh** can still be tracked by Hibernate when the transaction flushes/commits.

## 4. Critical Warning: refresh Can Discard Unflushed Changes

Suppose the database stores:

~~~text
Product(id=5, name="Study Desk", quantity=7)
~~~

Current transaction:

~~~java
Product product = em.find(Product.class, 5L);

product.rename("Solid Wood Study Desk");
// New change is only in the managed object, not flushed yet.

em.refresh(product);

// Hibernate reloads name from the database.
System.out.println(product.getName()); // "Study Desk" in this example.
~~~

`refresh()` **is not a smart merge method** that preserves fields a user just edited and refreshes only other fields. It overwrites persistent state with the reloaded data.

### 4.1. What Should You Do If You Want to Keep Local Edits?

Depending on business needs:

- **Want to discard local edits and accept database state**: refresh is appropriate.
- **Want to save local edits first**: you may need `flush()` before refresh, knowing flush sends SQL and can surface constraint/lock/conflict errors.
- **Only want to read one field's value from the DB**: use a separate projection query instead of refreshing the whole entity, then apply domain rules.
- **Want to resolve concurrent edits**: use `@Version`, transactions, locks, or a conflict-resolution UI; do not use refresh to automatically pick a winner.

### 4.2. Flush Before Refresh

~~~java
Product product = em.find(Product.class, id);
product.rename("Name to save");

em.flush();          // Send pending persistent changes.
em.refresh(product); // Re-read state from DB.
~~~

This sequence can be helpful with triggers or generated columns after an UPDATE. However:

1. `flush()` **is not commit**.
2. Hibernate may flush **other managed entities** in the context, not just `Product`.
3. If there is a constraint or optimistic locking error, flush can throw an exception.
4. Do not flush arbitrarily if you do not want pending changes written.
5. Re-read data remains subject to transaction isolation.

Therefore, clarify why fresh data is needed immediately, rather than adding `flush()` and `refresh()` after every setter.

## 5. Distinguishing refresh, find, flush, clear, detach, and merge

| API | Purpose | Effect on Java Instance |
| --- | --- | --- |
| `find(Entity.class, id)` | Look up entity by identity | May return existing managed object without re-querying |
| `refresh(entity)` | Reload persistent state from DB | **Updates that exact managed object**, keeps reference |
| `flush()` | Synchronize pending persistent changes to DB | Does not auto-reload all fresh DB values |
| `clear()` | Detach all managed entities in context | Old objects stay in RAM but are no longer managed |
| `detach(entity)` | Detach one specific entity | Object stops being tracked by context |
| `merge(entity)` | Copy source state to managed counterpart | Detached source remains detached; use returned instance |
| `remove(entity)` | Mark entity for deletion | Runs remove lifecycle, not reload |
| `lock(entity, mode)` | Apply lock mode per JPA rules | Does not automatically reload entire entity like refresh |

### 5.1. Calling find Twice Does Not Guarantee Two SELECTs

~~~java
Product a = em.find(Product.class, id);
Product b = em.find(Product.class, id);

System.out.println(a == b); // Typically true.
~~~

Within a single persistence context, Hibernate normally maintains one unique managed instance for that identity. Calling `find` again is usually not enough to refresh fields.

### 5.2. clear Then find vs. refresh

~~~java
Product oldRef = em.find(Product.class, id);

em.clear();

Product freshRef = em.find(Product.class, id);
~~~

`oldRef` still exists in RAM but is detached. `freshRef` is the managed instance in the current context.

With:

~~~java
Product ref = em.find(Product.class, id);
em.refresh(ref);
~~~

`ref` remains the same managed object, with only its persistent state reloaded.

**Caution:** `clear()` detaches *all* entities and can prevent unflushed changes from being synchronized. Refresh usually has a narrower scope, unless cascade REFRESH is declared on associations.

### 5.3. merge and refresh Go in Opposite Directions

~~~text
merge(detached):
    Java detached source  →  Java managed target
                              (then flushed to DB)

refresh(managed):
    Database row          →  that exact Java managed entity
~~~

`merge()` brings state from a detached source object into the context; `refresh()` brings state from the database into an already-managed object. Never use refresh to reattach.

## 6. Condition: Must Be a Managed Entity in the Right EntityManager

~~~java
Product product = em.find(Product.class, id);

System.out.println(em.contains(product)); // true
em.refresh(product);
~~~

The passed object must be managed **by that specific EntityManager**, not merely have a matching ID.

### 6.1. A Detached Entity Cannot Be Refreshed as Managed

~~~java
Product product = em.find(Product.class, id);
em.detach(product);

// Do not use as a reattach operation:
em.refresh(product);
~~~

Under the JPA contract, refreshing an unmanaged entity can throw `IllegalArgumentException`. It does not automatically reattach a detached object.

To obtain the current version:

~~~java
Product managed = em.find(Product.class, id);

if (managed == null) {
    throw new IllegalArgumentException("Product not found");
}

em.refresh(managed);
~~~

In practice, if `find()` just loaded the object from the DB in a new context, an immediate refresh may be redundant; the example mainly illustrates using a managed reference.

### 6.2. An Object Constructed from Request JSON Is Not Automatically Managed

~~~java
Product fromRequest = ...; // Java object created by JSON mapper.
// em.refresh(fromRequest); // Not guaranteed valid.
~~~

Having an ID does not mean it is managed by JPA. For update APIs, usually accept a DTO, fetch the managed entity via repository/`find()`, and apply allowed fields.

### 6.3. Do Not Use refresh to Undo remove

~~~java
Product product = em.find(Product.class, id);
em.remove(product);
// em.refresh(product); // Not a remove-undo mechanism.
~~~

The entity has transitioned to the removed state. To cancel an uncommitted deletion, design an appropriate rollback/transaction; to restore a soft-deleted record, use a dedicated restore business operation.

### 6.4. Row No Longer Exists

If the row was deleted by another transaction and the refresh observes the deletion, the provider may throw `EntityNotFoundException` or a corresponding persistence exception. Refresh does not turn a deleted row back into a new entity.

## 7. Transaction Isolation: Will refresh Actually See New Data?

"Reading from the DB" does not guarantee seeing the latest update from every transaction. The SELECT executed by Hibernate remains governed by isolation, MVCC, locks, and transaction scope.

### 7.1. READ COMMITTED

In many databases under `READ COMMITTED`, a new SELECT can see data committed before the statement begins:

~~~text
Transaction A: reads stock=100
Transaction B: UPDATE stock=80; COMMIT
Transaction A: refresh(item)
Transaction A: can read stock=80
~~~

Note: if B has not committed yet, A generally will not see uncommitted values under READ COMMITTED. Outcomes also depend on the DB and whether Transaction A holds locks or performs other operations.

### 7.2. REPEATABLE READ and Snapshot Isolation

In many systems using snapshot or higher isolation:

~~~text
A: BEGIN, snapshot contains stock=100
A: SELECT stock=100
B: UPDATE stock=80; COMMIT
A: refresh(item)
A: may still see stock=100 inside the old snapshot
~~~

Therefore, calling refresh repeatedly **does not break snapshot isolation**. PostgreSQL and MySQL/InnoDB have different MVCC/locking details, so understand your operational database's isolation semantics.

### 7.3. When Is a New Transaction Needed?

If the goal is reading data committed by another transaction while the current transaction holds an old snapshot, you may need to finish transaction A and read in a new transaction, if business logic permits. Never prematurely commit a transaction performing multiple atomic edits just to "make refresh work".

### 7.4. Refresh Does Not Solve Race Conditions

Right after refresh reads `stock=80`, another transaction can still update `stock=70`. If using stock to decide fulfillment, money transfers, or inventory changes, concurrency control is required, not just refresh.

Options may include `@Version`, pessimistic locks where appropriate, conditional SQL UPDATEs, database constraints, transaction isolation, and business-level retries.

## 8. refresh and Optimistic Locking with @Version

A versioned entity:

~~~java
@Version
private long version;
~~~

Hibernate uses the version in update SQL to detect conflicts. When refresh reloads persistent state, the managed entity's version value can also be updated to match the DB.

Suppose:

1. Request A loads version 3.
2. Request B updates the row and commits version 4.
3. Request A has unflushed local edits.
4. A calls refresh and sees version 4, while A's local edits may be overwritten.

If A intends to detect conflicts on edits based on version 3, calling refresh to "dodge the error" is semantically wrong. Proper behavior is usually letting optimistic locking throw `OptimisticLockException` or a corresponding error on flush/commit, rolling back the transaction, and deciding how to handle the conflict.

### 8.1. Do Not Use refresh Instead of Business Retry/Merge

`@Version` detects certain lost updates, yet does not automatically reconcile data. Refresh also does not know which field is the source of truth. If a user edited a form based on stale state, resolve conflicts through the UI/service rather than refreshing and silently overwriting or discarding edits.

### 8.2. Refresh with a Lock Mode

JPA has an overload:

~~~java
em.refresh(product, LockModeType.PESSIMISTIC_WRITE);
~~~

It requests a refresh along with a specific lock mode, if supported by the transaction/database. Other overloads accept a hints map, such as JPA/Jakarta lock timeout:

~~~java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.lock.timeout", 1000
);

em.refresh(product, LockModeType.PESSIMISTIC_WRITE, hints);
~~~

Not every driver/database honors every hint or timeout. Pessimistic locking can increase lock waits, deadlocks, and reduce throughput; use it only when business requires it.

## 9. refresh and Entity Relationships: Cascade REFRESH

Suppose `Order` references `Customer` and has line items:

~~~java
@Entity
public class Order {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();
}
~~~

When calling:

~~~java
Order order = em.find(Order.class, orderId);
em.refresh(order);
~~~

we are refreshing the state of **Order**. Do not assume every Customer, OrderLine, Product, or related entity is recursively refreshed merely because Java references exist.

### 9.1. CascadeType.REFRESH

JPA supports:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REFRESH
)
private List<OrderLine> lines;
~~~

Or:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL
)
private List<OrderLine> lines;
~~~

`CascadeType.ALL` includes REFRESH. When refreshing `Order`, JPA/Hibernate can propagate refresh to target entities per cascade configuration and association state.

### 9.2. Cascade Can Discard Local Changes on Children

~~~java
Order managedOrder = em.find(Order.class, orderId);
OrderLine line = managedOrder.getLines().get(0);

line.setQuantity(3); // Not flushed yet.

em.refresh(managedOrder);
~~~

If the association configures cascade REFRESH and the child is eligible for refresh, editing `quantity = 3` can be overwritten with DB data. That is often unexpected.

Do not put `CascadeType.ALL` on every relationship out of convenience. On a `@ManyToOne` referencing an independent aggregate, cascade PERSIST/REMOVE can be even more dangerous, as deleting the current entity could propagate to shared entities.

### 9.3. No Guarantee of a Single SELECT

Refreshing a large graph can result in multiple SQL statements and initializing/loading related parts per mapping/provider. It is neither guaranteed to be a single SELECT nor "refresh all infinitely deep links". When only part of a graph needs updating, actively pick specific entities or queries.

## 10. When to Use: Triggers and Database-Generated Columns

One of the most useful cases for refresh is when the database generates or adjusts values via triggers, defaults, or generated columns.

Suppose:

~~~sql
CREATE TABLE invoices (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(19, 2) NOT NULL,
    tax_amount NUMERIC(19, 2),
    updated_at TIMESTAMP
);
~~~

The database has a trigger calculating `tax_amount` whenever `amount` changes. Entity:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "invoices")
public class Invoice {

    @Id
    private Long id;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal amount;

    @Column(
        name = "tax_amount",
        precision = 19,
        scale = 2,
        insertable = false,
        updatable = false
    )
    private BigDecimal taxAmount;

    protected Invoice() {}

    public void updateAmount(BigDecimal amount) {
        this.amount = amount;
    }

    public BigDecimal getTaxAmount() {
        return taxAmount;
    }
}
~~~

Inside a transaction:

~~~java
Invoice invoice = em.find(Invoice.class, invoiceId);

invoice.updateAmount(new BigDecimal("250000.00"));

em.flush();          // UPDATE sent to DB; trigger computes tax_amount.
em.refresh(invoice); // Reload tax_amount.

System.out.println(invoice.getTaxAmount());
~~~

`insertable = false, updatable = false` only tells Hibernate not to send `taxAmount` values in INSERT/UPDATE for that mapping; the field remains persistent and can be read from the DB.

### 10.1. @Generated May Fit Better

If a column is always generated by the DB, Hibernate has generated-value mapping mechanisms such as `@Generated` for appropriate events/versions. With proper mapping, the provider can automatically fetch the new value without writing refresh in every service.

Evaluate:

- Is the column generated on INSERT, UPDATE, or both?
- Is the value needed immediately before commit?
- Do your Hibernate version and dialect efficiently support reading generated values?
- If the value is not needed immediately, can it simply be read in another transaction after commit?

Refresh is a tool, not mandatory every time the database has a trigger.

## 11. Native SQL and JPQL Bulk DML Can Make the Context Stale

### 11.1. Native SQL

~~~java
Product product = em.find(Product.class, productId);

em.createNativeQuery("""
    UPDATE products
    SET quantity = quantity + 5
    WHERE id = :id
    """)
    .setParameter("id", productId)
    .executeUpdate();

em.refresh(product);
~~~

If native UPDATE alters the row without the managed object knowing, refresh reads the state back. However, if there are other unflushed local changes, refresh can overwrite them.

### 11.2. JPQL Bulk UPDATE

~~~java
Product product = em.find(Product.class, productId);

em.createQuery("""
    UPDATE Product p
    SET p.quantity = p.quantity + 5
    WHERE p.id = :id
    """)
    .setParameter("id", productId)
    .executeUpdate();

em.refresh(product);
~~~

JPQL bulk DML operates directly on rows and does not update corresponding managed objects the way editing Java fields does. For a single entity you need to keep using right away, refresh can make sense. For thousands of entities, refreshing each object individually can cost too much SQL; consider `flush()`/`clear()` and appropriate transaction structuring.

### 11.3. Bulk DELETE or Native DELETE

If SQL deleted the row that a managed entity represents, `refresh()` is not a valid way to make the object detached/removed. It may throw an error because the row no longer exists. Design appropriate context synchronization, transaction, and deletion handling strategies.

## 12. refresh and Cache Layers

Hibernate can have multiple layers holding state:

1. **Persistence context (first-level cache)**: each `Session`/`EntityManager` manages objects within its scope.
2. **Second-level cache**: optionally configured to share entity/collection caches across contexts.
3. **Query cache**: optionally configured to cache query results.
4. **Caches outside Hibernate**: Redis, response caches, CDNs, caches in other services.

`refresh()` is used to retrieve a managed entity's state from the database instead of accepting the snapshot already in the first-level cache. Yet it is **not an invalidation command for all cache layers**.

### 12.1. Changes by Systems Outside Hibernate

If a batch job modifies data via direct SQL, the application's second-level cache may still hold stale state without proper invalidation. Refreshing a specific entity can re-read that entity, yet does not fix consistency for all other cached results.

Ask:

- Which entities are modified concurrently by multiple systems?
- Should that entity be cached at all?
- Are appropriate events, eviction, or TTL mechanisms in place?
- Can the current transaction even see the new data?
- Are there query caches/API caches needing updates?

Do not scatter refresh calls indiscriminately to patch system-wide cache invalidation issues.

### 12.2. Clearing Cache vs. Refreshing

Evicting the second-level cache does not automatically remove managed objects existing in the first-level cache. Conversely, refreshing an object does not automatically clear query/HTTP caches. Pick the intervention matching the cache layer that is actually stale.

## 13. Using refresh in Spring Boot and Spring Data JPA

`JpaRepository` provides `findById()`, `save()`, `saveAndFlush()`, and `flush()`, but does not provide a standard `refresh(entity)` method by default across all repositories.

A common approach is injecting `EntityManager` into a service or custom repository.

### 13.1. Service with @Transactional

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public int reloadQuantity(Long productId) {
        Product product = em.find(Product.class, productId);

        if (product == null) {
            throw new IllegalArgumentException(
                "Product not found");
        }

        em.refresh(product);
        return product.getQuantity();
    }
}
~~~

`@PersistenceContext` lets Spring supply an EntityManager proxy bound to the appropriate context/transaction. `@Transactional` defines transaction boundaries per Spring configuration.

`EntityManager` itself is not thread-safe; never manually create one instance and share it concurrently across multiple requests.

### 13.2. saveAndFlush() Is Not refresh()

~~~java
Product saved = repository.saveAndFlush(product);
~~~

`saveAndFlush()` requests saving and flushing per Spring Data JPA semantics. It is **not synonymous** with reloading all persistent values from the database into the loaded object.

In particular, if `saveAndFlush()` takes the `merge()` branch because the source is detached, the returned value may be a managed counterpart distinct from the input object. When you want to refresh, ensure **the object passed to refresh is currently managed in this context**, rather than simply calling refresh on client input.

### 13.3. Custom Refresher

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Repository;

@Repository
public class ProductRefresher {

    @PersistenceContext
    private EntityManager em;

    public void refresh(Product product) {
        em.refresh(product);
    }
}
~~~

A service calling the refresher must guarantee `product` is managed **in the exact persistence context currently in use** with an appropriate transaction. An entity obtained in a prior request is usually already detached.

## 14. Need a Fresh SELECT or Need to Refresh the Same Instance?

When the UI only needs to read the latest stock quantity in a new request, you can use a projection:

~~~java
Integer quantity = em.createQuery("""
    SELECT p.quantity
    FROM Product p
    WHERE p.id = :id
    """, Integer.class)
    .setParameter("id", productId)
    .getSingleResult();
~~~

You do not always need to load a `Product` entity and refresh it. Projections can be more efficient when only a few columns are needed.

However, a projection **does not update fields** on an already-loaded managed `Product`. If inside the same context you want to continue computing on that `Product` object with fresh DB state, refresh is more appropriate after ensuring you do not discard edits you need to keep.

### 14.1. Refreshing After Every Lookup Is Wasteful

Example:

~~~java
List<Product> products = em.createQuery("""
    SELECT p FROM Product p
    """, Product.class).getResultList();

for (Product p : products) {
    em.refresh(p);
}
~~~

This can emit many extra SELECTs—a self-inflicted form of N+1 reads. With cascade REFRESH, the cost can be even higher.

If you simply need fresh data for a screen, select the right transaction/context and query from the start; do not habitually refresh every entity in a large list.

## 15. Exceptions to Handle

| Scenario | Possible Error or Behavior |
| --- | --- |
| Object is not a managed entity of the current EntityManager | `IllegalArgumentException` |
| Context requires a transaction yet no valid transaction exists | `TransactionRequiredException` |
| Database row has disappeared | `EntityNotFoundException` or corresponding persistence error |
| Unable to acquire lock when using lock mode | `PessimisticLockException` or `LockTimeoutException` |
| JDBC/driver/database error while re-reading | Corresponding persistence/provider exception |
| Version/locking mismatch | Possible optimistic locking exception in related conditions |

Do not catch every exception and continue using stale data if the business requires fresh state. If refresh fails, the transaction may need rollback and the service must return a clear error.

### 15.1. TransactionRequiredException

With a transaction-scoped persistence context, refresh typically requires an active transaction per the JPA contract. In Spring, the easiest way to control this is running the operation inside an appropriately annotated `@Transactional` service.

### 15.2. EntityNotFoundException

If the row was deleted and can no longer be read, refresh cannot recreate that entity. Report not-found/conflict or design appropriate handling; do not use refresh as a recreation tool.

### 15.3. Lock Timeout

Refresh overloads with pessimistic locks can wait on locks and hit timeouts. This is not identical to connection pool timeouts or query timeouts across all systems. Understand your specific database and transaction manager mechanics.

## 16. Common Misconceptions

| Statement | Accurate Understanding |
| --- | --- |
| "Calling `find` one more time definitely reads fresh DB data." | The persistence context may return the existing managed instance. |
| "Refresh keeps all local edits and only fills in new fields." | Refresh can overwrite unflushed persistent state. |
| "Refresh turns a detached entity into managed." | Refresh requires an already-managed entity. |
| "Refresh is commit." | Refresh reads state; commit confirms the transaction. |
| "Flush and refresh are the same." | Flush writes from context to DB; refresh reads from DB into context. |
| "Clear and refresh are alike." | Clear detaches the entire context; refresh updates state on the same managed object. |
| "Refresh always sees another transaction's recent commit." | Isolation/snapshots may still show old data. |
| "Refresh fixes optimistic locking conflicts." | It can discard local edit intent; conflicts must be handled per business rules. |
| "Refreshing parent refreshes all children." | Depends on cascade REFRESH, mappings, and provider. |
| "Refresh clears all kinds of caches." | It does not auto-invalidate query caches, API caches, or external caches. |
| "Repository `saveAndFlush()` is refresh." | Save/flush synchronizes writes; it does not auto-reload full state. |
| "Refresh is free because the entity is already in RAM." | Refresh usually queries the DB and can emit multiple SQL statements. |

## 17. Workflow for Choosing refresh in a Real Use Case

Before calling `refresh()`, clearly determine:

1. **Is the entity managed yet?** Check scope, transaction, or `em.contains()` when needed.
2. **Why could it be stale?** Changes from triggers, native SQL, bulk JPQL, another transaction, or another cache layer?
3. **Are there unflushed local edits?** If so, refresh can overwrite them; decide whether to keep or discard them.
4. **Is the whole state needed or only a few columns?** A projection or fresh query may be cheaper and clearer.
5. **Does transaction isolation allow reading the new version?** An old snapshot cannot be bypassed by calling refresh repeatedly.
6. **Is cascade REFRESH enabled?** Check the risk of overwriting children and query costs.
7. **Are there optimistic locking/concurrency requirements?** Refresh does not replace conflict handling.
8. **Is a generated mapping more suitable?** If the DB always computes a field, consider Hibernate generated-value support.
9. **Are there caches outside Hibernate?** Refreshing one object does not solve system-wide caching.
10. **After refresh, how is the object used?** Continue using the same managed instance inside the current context/transaction.

### Example: Re-reading Tax After a Trigger

~~~java
@Transactional
public BigDecimal updateAndReadTax(Long invoiceId) {
    Invoice invoice = em.find(Invoice.class, invoiceId);

    if (invoice == null) {
        throw new IllegalArgumentException("Invoice not found");
    }

    invoice.updateAmount(new BigDecimal("250000.00"));

    em.flush();
    em.refresh(invoice);

    return invoice.getTaxAmount();
}
~~~

This snippet assumes a DB trigger computes tax on UPDATE and the `Invoice` mapping is compatible. Refresh is used in one deliberate spot after flush because the service needs the newly computed tax value immediately, not out of habit after every statement.

## 18. Practice Exercises

### Exercise 1 — Are Local Edits Lost?

~~~java
Product p = em.find(Product.class, id);
p.rename("New name");

em.refresh(p);
em.flush();
~~~

Suppose the DB still holds the old name and no other changes occurred. What is the name value after refresh? Why might no SQL UPDATE appear for `"New name"`?

### Exercise 2 — refresh vs. clear + find

~~~java
Product old = em.find(Product.class, id);
em.clear();
Product fresh = em.find(Product.class, id);
~~~

Compare Java object identity, managed/detached state, and unflushed edits against calling `em.refresh(old)` while `old` is still managed.

### Exercise 3 — Changes from Another Transaction

A reads `stock=100`. B updates `stock=80` and commits. Then A calls refresh. Explain how results can differ under `READ COMMITTED` vs. snapshot isolation. If A needs to write based on stock, what else is needed to handle concurrency?

### Exercise 4 — Cascade REFRESH

`Order.lines` is configured with cascade REFRESH. An `OrderLine` had its quantity changed in RAM but not flushed yet. What effect can refreshing `Order` have on the child's quantity? Why should you avoid enabling cascade REFRESH on every association?

### Exercise 5 — Triggers and Generated Values

A trigger automatically sets `tax_amount` when `amount` changes. A service needs to return the newly calculated `taxAmount`. Why can `flush()` then `refresh()` be useful? When should you consider generated-value mapping?

### Exercise 6 — Spring Data JPA

~~~java
Product saved = repository.saveAndFlush(incoming);
entityManager.refresh(incoming);
~~~

Suppose `incoming` is detached, so the repository calls merge and returns a managed counterpart. Why can calling refresh on `incoming` fail? Which instance must be used, and how must the transaction/context be arranged?

### Exercise 7 — Refreshing in Bulk

A list page queried 500 `Product` entities, then looped calling refresh on all 500 entities. Identify the performance issue and propose an alternative if the API only needs ID and quantity.

### Answer Guidance

- **Exercise 1:** Refresh can restore the old name from the DB and discard the unflushed local edit; Hibernate no longer has that change to UPDATE.
- **Exercise 2:** `clear` detaches `old` and `find` returns a new managed instance; `refresh` keeps the same managed object and reloads persistent state.
- **Exercise 3:** `READ COMMITTED` can see `stock=80`; snapshot may still see 100; `@Version`, locks, conditional UPDATEs, or proper transaction design are required.
- **Exercise 4:** Cascade refresh can overwrite the unflushed quantity change; restrict cascades to the use case.
- **Exercise 5:** Flush lets SQL/trigger execute, then refresh fetches the result; generated-value mapping can let the provider read it automatically when supported.
- **Exercise 6:** `incoming` remains detached; you need the returned managed result within the same `EntityManager`/transaction to refresh.
- **Exercise 7:** Risk of 500 extra SELECTs or more; use an appropriate projection/query in a fresh context as needed.

---

**Key takeaway:** `EntityManager.refresh(entity)` **re-reads persistent data from the database into the current managed entity itself**. It is not `flush()`, `merge()`, `clear()`, or `commit()`. Use refresh when synchronizing state after database-side changes, while protecting unflushed edits and understanding transaction isolation, cascades, optimistic locking, caches, and SQL cost.
