# Handling Relationships and References After Clearing the Context in Hibernate ORM Batch Writes

When writing tens of thousands or millions of entities with Hibernate ORM, an important technique is **chunked processing**, periodically calling `flush()` to push changes down to the database and `clear()` to release managed entities tracked by the persistence context. This avoids bloating the first-level cache, reduces dirty-checking overhead, and keeps a long-running import from holding the entire object graph in memory.

However, calling `clear()` does not just "clean memory". It **detaches all entities and persistent collections from the current persistence context**. If a subsequent chunk needs to create children of an already-saved parent, link entities into a many-to-many relationship, update an association, or delete a child, continuing to use Java objects retained from before `clear()` can cause errors or silently fail to write to the database.

Example:

```java
Order order = new Order();
em.persist(order);

em.flush();
em.clear();

OrderLine line = new OrderLine();
line.setOrder(order); // order is a detached object from the previous chunk.
em.persist(line);
```

This situation must be analyzed according to cascade mapping, IDs, owning side of the relationship, and reference state. With some mappings, Hibernate may read the foreign key from the detached parent's ID; with others, cascade persist may trigger `PersistentObjectException` or an equivalent "detached entity passed to persist" error. Even without an exception, modifying `order.getLines()` after `clear()` will not make Hibernate track that change automatically.

**Core principle:** *After clearing, prefer keeping identifiers/immutable command data, then obtain a managed entity or managed reference in the current persistence context before mutating relationships. Never assume an old object is still managed just because it was persisted earlier.*

This lesson deeply explains `flush/clear` behavior, identity and reference mechanics, the relationship owning side, cascades, collections, `merge`, `orphanRemoval`, shared primary key relationships, JDBC batching performance, transactions/concurrency, and how to organize multi-chunk imports safely.

---

## 1. Why do batch write workflows usually need clear?

Suppose importing 300,000 products from a CSV file:

```java
@Transactional
public void importProducts(List<ProductRow> rows) {
    for (ProductRow row : rows) {
        Product product = new Product(
            row.code(),
            row.name()
        );
        em.persist(product);
    }
}
```

In a stateful persistence context, Hibernate may have to hold data for a massive number of entities:

- Entity instances in the identity map.
- Loaded state or data for dirty checking.
- Action queue awaiting SQL INSERT/UPDATE/DELETE.
- Collection snapshots and links to other entities.
- Version, cascade, and lifecycle metadata.

Consequently, the number of managed objects grows with the imported row count; memory and flush time can spike sharply.

A common approach is splitting into chunks:

```java
@Transactional
public void importProducts(List<ProductRow> rows) {
    int chunkSize = 50;
    int processed = 0;

    for (ProductRow row : rows) {
        em.persist(new Product(
            row.code(),
            row.name()
        ));

        processed++;

        if (processed % chunkSize == 0) {
            em.flush();
            em.clear();
        }
    }

    em.flush();
    em.clear();
}
```

After each chunk, the context no longer manages Products from the previous chunk. This benefits memory, while also establishing an **object lifecycle boundary** that all relationship handling must respect.

### 1.1. Flush and clear are different

| Operation | Main effect | What it does NOT mean |
|---|---|---|
| `em.flush()` | Synchronizes pending changes with the database in the transaction | Does not commit; does not detach entities |
| `em.clear()` | Detaches all managed entities in the persistence context | Does not commit; does not auto-flush; does not mutate Java object fields |
| `em.detach(entity)` | Detaches a specific entity per JPA semantics | Does not detach all entities; does not delete rows |
| `em.refresh(entity)` | Reloads state of a managed entity from the database | Not for detached entities as a simple reattach |
| `em.close()` | Closes EntityManager and ends the persistence context | Does not mean committing transaction in all models |

**The order `flush()` then `clear()` is critical** when there are changes to save. Calling `clear()` before flushing can discard pending inserts/updates/deletes of detached entities.

### 1.2. One transaction can contain multiple flush/clear cycles

```text
BEGIN TRANSACTION
    |
    +-- persist 50 entities
    +-- flush()  -> SQL sent
    +-- clear()  -> entities become detached
    |
    +-- persist 50 entities
    +-- flush()
    +-- clear()
    |
    +-- persist 50 entities
    +-- flush()
    +-- clear()
    |
COMMIT
```

Three flushes **are not three commits**. If the transaction ultimately rolls back, earlier SQL statements can still roll back, provided they reside in the same appropriate database transaction.

If each chunk must commit individually, an independent transaction boundary is required per chunk; `clear()` does not create that boundary.

## 2. Managed, detached, transient, and removed within a batch

JPA defines common entity states:

| State | Meaning | How does Hibernate handle field mutations? |
|---|---|---|
| **Transient** | New object, not yet associated with a persistence context | Not saved automatically |
| **Managed** | Object currently managed by EntityManager | Dirty checking and lifecycle apply on flush |
| **Detached** | Object previously managed but no longer attached to current context | Setters do not automatically generate SQL |
| **Removed** | Managed entity marked for deletion | DELETE scheduled per lifecycle on flush |

Example:

```java
Product product = new Product("P-1", "Pen");
// transient

em.persist(product);
// managed

em.flush();
// managed, SQL INSERT synchronized

em.clear();
// detached

product.rename("Blue Pen");
// modifies detached Java object only; does not auto-UPDATE
```

### 2.1. Clear does not delete the Java object

The `product` variable still holds:

- The assigned ID value.
- Existing scalar fields.
- References to other entities/collections.
- Business data loaded in memory.

However, Hibernate **no longer tracks** this variable through the cleared context. Distinguish "object alive on the heap" from "managed object".

### 2.2. Identity within one context vs. identity across chunks

Within the same context:

```java
Product a = em.find(Product.class, id);
Product b = em.find(Product.class, id);

// Typically a == b.
```

After `clear()`:

```java
Product old = em.find(Product.class, id);

em.clear();

Product fresh = em.find(Product.class, id);

// old and fresh can be two different Java objects
// representing the same database identity.
```

`old == fresh` is not a reliable database identity comparison across persistence contexts. When designing maps/sets/equals/hashCode, do not use object reference equality as a business identity key across chunks.

## 3. Classic issue: parent created in an earlier chunk

Suppose importing Order and OrderLine tables:

```text
orders
+---------+-------------+
| id      | order_code  |
+---------+-------------+
| 100     | O-001       |
+---------+-------------+

order_lines
+---------+----------+---------+
| id      | order_id | qty     |
+---------+----------+---------+
| 200     | 100      | 2       |
+---------+----------+---------+
```

Relationship:

```java
@Entity
@Table(name = "orders")
public class Order {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false, unique = true)
    private String orderCode;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    protected Order() {}

    public Order(String orderCode) {
        this.orderCode = orderCode;
    }

    public Long getId() {
        return id;
    }

    public List<OrderLine> getLines() {
        return lines;
    }

    public void addLine(OrderLine line) {
        lines.add(line);
        line.setOrder(this);
    }
}
```

Child:

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private Order order;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(int quantity) {
        this.quantity = quantity;
    }

    public void setOrder(Order order) {
        this.order = order;
    }
}
```

In this mapping, **`OrderLine.order` is the owning side** because it carries `@JoinColumn(name="order_id")`. The `Order.lines` collection is the inverse side via `mappedBy`.

### 3.1. When parent and child are in the same chunk

```java
Order order = new Order("O-001");
OrderLine line = new OrderLine(2);

order.addLine(line);

em.persist(order);
em.persist(line);

em.flush();
em.clear();
```

Entities stay managed during mapping and persist; Hibernate can order INSERTs to satisfy FK constraints. `OrderLine.order` points to a managed Order that was persisted.

If cascade persist is configured from Order to lines:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines = new ArrayList<>();
```

then you can just call `em.persist(order)` for a new aggregate with properly attached children instead of persisting children separately. Cascade takes effect per mapping **when the source is undergoing the matching lifecycle operation**, not whenever an object reference exists.

### 3.2. When the parent has been detached before creating the child

```java
Order order = new Order("O-001");
em.persist(order);

em.flush();
em.clear(); // order is now detached.

OrderLine line = new OrderLine(2);
line.setOrder(order);

em.persist(line);
```

This pattern should be avoided as a general practice because:

- `order` is no longer managed.
- If child-to-parent has `cascade=PERSIST` or `ALL`, Hibernate may try to persist a detached parent and fail.
- Without cascade, some mappings/versions may write the FK from the detached parent's ID, yet this is not considered a portable and maintainable way to manipulate relationships after clear.
- If code continues calling `order.addLine(line)`, modifications to the detached collection are not automatically detected by Hibernate.

**A clearer approach: keep `orderId` and obtain a reference in the current context.**

## 4. Keep the ID, obtain a managed reference in the new chunk

Example:

```java
Order order = new Order("O-001");
em.persist(order);

em.flush();

Long orderId = order.getId();

em.clear();

// Subsequent chunk.
Order managedOrderRef = em.getReference(
    Order.class,
    orderId
);

OrderLine line = new OrderLine(2);
line.setOrder(managedOrderRef);

em.persist(line);

em.flush();
em.clear();
```

Meaning:

1. `orderId` is a plain Java identifier value, independent of managed state.
2. `getReference(Order.class, orderId)` returns a reference bound to the **current EntityManager**, often a lazy proxy.
3. `line.order` points to a reference belonging to the active context.
4. When persisting line, Hibernate can use order's identifier to write `order_id`.
5. No need to load the entire Order and lines just to assign the FK.

### 4.1. Lifecycle diagram

```text
Chunk A
    Order Java object A (managed)
               |
               +-- persist
               +-- flush -> orders.id = 100
               |
            clear()
               |
               v
    Order object A (detached)       keep Long orderId = 100
                                            |
                                            v
Chunk B
                                    getReference(Order, 100)
                                            |
                                            v
                                    Order reference B (managed)
                                            |
                                            v
                                    line.setOrder(reference B)
                                            |
                                            v
                                    persist(line)
                                            |
                                            v
                                    SQL INSERT order_id = 100
```

**What should be passed between chunks is IDs/DTOs/command data**, not old proxies as if they stay managed forever.

### 4.2. getReference does not necessarily run a SELECT

`EntityManager.getReference()` aims to fetch an entity reference by identifier; in many situations Hibernate creates a proxy or returns an already-managed entity without querying immediately.

```java
Order ref = em.getReference(Order.class, orderId);

OrderLine line = new OrderLine(2);
line.setOrder(ref);
em.persist(line);
```

When only the FK is needed, Hibernate usually does not need to read Order's fields. This is especially useful when importing millions of children.

However, **never promise that every provider/version/mapping is always zero-SELECT**. If Hibernate needs to initialize the reference (e.g., code accesses a non-ID property or proxy requirements cannot be met), a SELECT may execute.

### 4.3. getReference is not an existence check

`getReference(Order.class, 999999L)` can return a proxy without verifying the database has that row. Errors may arrive later:

- When accessing a property that initializes the proxy.
- When inserting the child and the FK constraint rejects it.
- At flush/commit, depending on mapping/driver.
- Or earlier if the provider chooses to verify existence.

Therefore:

- Use `getReference` when **the ID is trustworthy and only a reference is needed**.
- Use `find` or a conditional query when **business logic must verify the entity exists, belongs to the right tenant, and is in a valid state**.

Do not use `getReference` as an authorization API.

## 5. getReference, find, merge, persist: pick the right tool

| API | Effect | Best used when | Caveat |
|---|---|---|---|
| `em.getReference(T.class, id)` | Gets reference managed by current context; can be lazy | Assigning an FK to an entity with a known ID | Does not guarantee existence/tenant check by default |
| `em.find(T.class, id)` | Finds and returns managed entity or null | Need to read/verify parent state | May SELECT and load extra data |
| `em.persist(newEntity)` | Puts new entity into managed lifecycle | Creating a new row | Cascade PERSIST to detached association can fail |
| `em.merge(detached)` | Copies state from detached into new/existing managed instance | Intentionally merging detached state | Does not reattach the input object itself; overwrite risk |
| `em.refresh(managed)` | Reloads state of a managed instance | Need to refresh stale state in context | Not a solution for directly refreshing detached objects |
| `em.clear()` | Detaches all managed entities | Shrinking context per chunk | Does not flush, does not commit |

### 5.1. Practical rules

- **Only need a foreign key link**: `getReference`.
- **Need to verify or read the parent**: `find` or conditional projection query.
- **Need to modify an existing entity**: load the managed entity and modify it; do not mutate an old detached object.
- **Truly need to merge detached state**: `merge` and use the **returned result object** going forward.
- **Creating a new child**: persist the child; do not call persist again on an old parent just to "reattach" it.

## 6. Why does mutating a detached object after clear not produce an UPDATE?

Example:

```java
Order order = em.find(Order.class, orderId);

em.flush();
em.clear();

order.changeStatus("CLOSED");

// No automatic SQL UPDATE for detached order.
```

`clear()` ended tracking of the `order` object. A subsequent `em.flush()` does not "scan the Java heap" looking for changes on it.

Correct way if an update is needed:

```java
em.clear();

Order managed = em.find(Order.class, orderId);

if (managed == null) {
    throw new OrderNotFoundException(orderId);
}

managed.changeStatus("CLOSED");

em.flush();
```

`Order.changeStatus` and `OrderNotFoundException` are illustrative application APIs.

### 6.1. Especially dangerous when mutating detached collections

```java
Order order = em.find(Order.class, orderId);

em.flush();
em.clear();

order.getLines().add(new OrderLine(2));

// No reason for Hibernate to automatically detect this change.
```

If the collection was uninitialized, calling `getLines()`/`add()` may even hit `LazyInitializationException`. If the collection was initialized, the Java list changes, yet it does not become a managed collection of a new context.

Do not take "successfully added to List" as proof the association was persisted.

## 7. The owning side determines the foreign key

With bidirectional one-to-many/many-to-one:

```java
@Entity
public class Order {

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();
}

@Entity
public class OrderLine {

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    private Order order;
}
```

**The owning side is `OrderLine.order`**; FK updates are based on this side.

### 7.1. Adding only to the inverse collection is not enough

```java
Order managedOrder = em.find(Order.class, orderId);
OrderLine newLine = new OrderLine(2);

managedOrder.getLines().add(newLine);

em.persist(newLine);
```

Without calling `newLine.setOrder(managedOrder)`, the `order_id` FK may be null or wrong, because the owning side of the association was never set.

### 7.2. Bidirectional sync helpers

```java
public void addLine(OrderLine line) {
    lines.add(line);
    line.setOrder(this);
}

public void removeLine(OrderLine line) {
    lines.remove(line);
    line.setOrder(null);
}
```

Helpers are useful **when the participating entities and collections are managed**, especially within an aggregate operation.

However, when merely inserting millions of children after clear, you do not have to load the inverse collection and call the helper on every row. You can create the child and assign a managed parent reference on the owning side, because the main goal is writing the FK:

```java
Order parentRef = em.getReference(Order.class, orderId);

OrderLine child = new OrderLine(2);
child.setOrder(parentRef);

em.persist(child);
```

In the current context, the inverse collection `Order.lines` may not be loaded or may not reflect the new element until properly synchronized/refreshed/reloaded. So do not immediately rely on `parentRef.getLines().size()` as a guaranteed result if you did not actively maintain both sides in memory.

### 7.3. Choose the model according to purpose

- **Domain aggregate update in a transaction**: bidirectional helpers keep the object graph consistent.
- **High-volume data import**: assign owning-side references by ID, avoiding loading/holding giant inverse collections.
- **Read layer**: separate queries/DTOs to read relationships after writes; do not expect detached collections to refresh automatically.

## 8. Cascade PERSIST and the "detached entity passed to persist" error

A common bug arises when code adds cascades indiscriminately:

```java
@ManyToOne(
    fetch = FetchType.LAZY,
    cascade = CascadeType.PERSIST
)
private Order order;
```

Then:

```java
Order oldOrder = previouslySavedAndClearedOrder;

OrderLine line = new OrderLine(2);
line.setOrder(oldOrder);

em.persist(line);
```

Because `persist(line)` can cascade PERSIST up to `oldOrder`, Hibernate encounters an entity carrying an existing identity that is detached. It may throw:

```text
org.hibernate.PersistentObjectException:
    detached entity passed to persist: ...Order
```

or a related `PersistenceException` depending on API and version.

### 8.1. Do not put CascadeType.ALL reflexively on @ManyToOne

`CascadeType.ALL` includes `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, `DETACH`. If the child is OrderLine and the parent is Order:

- Persisting a child should not necessarily persist the Order again.
- Removing a child almost certainly **should not delete the Order** that has many other lines.
- Merging a child should not necessarily copy the entire detached parent state.

For child-to-parent or reference-data relationships, many applications **configure no cascade** or configure it very selectively.

### 8.2. Cascade does not mean FK

Assigning:

```java
line.setOrder(parentRef);
```

already establishes the child-to-parent association per mapping. Cascade only controls **propagation of lifecycle operations**, not a prerequisite for Hibernate to know the FK.

### 8.3. Distinguish new parent from existing parent

- If both parent and child are new, persist parent then child; or configure cascade from the aggregate root appropriately.
- If the parent already exists, a later chunk should reference it via managed `getReference`/`find`, not cascade persist from child to a detached parent.

## 9. Merge is not "reattaching an old object"

`merge` is often misunderstood when used to handle a detached parent:

```java
Order detached = savedInPreviousChunk;

Order managed = em.merge(detached);
```

In JPA, `merge` **copies state** from the detached object into a managed instance; **the passed-in object remains detached**.

```java
Order merged = em.merge(detached);

System.out.println(detached == merged);
// Must not assume true.
```

### 9.1. Why is merge just to get an FK usually a poor choice?

If you only need `order_id` for a new child, `merge(detachedOrder)` can:

- Require a SELECT or state check.
- Copy old fields, potentially overwriting newer changes.
- Propagate cascade MERGE across a large graph.
- Consume memory and emit unintended SQL.
- Blur the distinction between stale input data and valid updates.

`getReference(Order.class, orderId)` expresses the "reference only" intent much better.

### 9.2. When might merge make sense?

When the use case **genuinely needs to merge detached state** saved by a client/batch, with clearly defined:

- Which fields are allowed to change.
- Optimistic locking and version checks.
- Which associations cascade MERGE.
- Handling of old or stale object graphs.
- Rules preventing overwriting newer state.

For normal application updates, the **load managed aggregate → apply command** pattern is usually clearer than merging a large graph.

### 9.3. If you do merge, keep using the return value

```java
Order managed = em.merge(detachedOrder);

managed.changeStatus("CONFIRMED");

OrderLine child = new OrderLine(2);
child.setOrder(managed);
em.persist(child);
```

Do not continue mutating `detachedOrder` expecting dirty checking to synchronize those modifications.

## 10. Creating child → parent relationships via ID across multiple chunks

A large import often has two datasets:

```text
orders.csv
    external_order_key, order_code

order_lines.csv
    external_order_key, product_code, quantity
```

Parents and children may arrive in different chunks. Keep a mapping structure from external business key to persisted ID:

```java
Map<String, Long> orderIdByExternalKey =
    new HashMap<>();
```

When importing parents:

```java
Order order = new Order(row.orderCode());

em.persist(order);

// ID available once generator allocates; consider strategy.
em.flush();

orderIdByExternalKey.put(
    row.externalOrderKey(),
    order.getId()
);

em.clear();
```

When importing children:

```java
Long orderId =
    orderIdByExternalKey.get(row.externalOrderKey());

if (orderId == null) {
    throw new IllegalStateException(
        "Unknown external order key"
    );
}

Order parentRef =
    em.getReference(Order.class, orderId);

OrderLine line = new OrderLine(row.quantity());
line.setOrder(parentRef);
em.persist(line);
```

### 10.1. Holding an ID map can also grow too large

With millions of parents, an in-heap map can still become too large even if the context is cleared. You can:

- Store external key → generated ID mappings in a staging table.
- Use a natural/business key with a unique constraint and query per chunk.
- Sort inputs so parents and children are grouped together.
- Use the external ID as the identifier if domain and schema allow.
- Persist mappings in durable intermediate storage to support job resumption.

**Clear only frees the persistence context; it does not automatically free collections/maps held by the application.**

### 10.2. Do not store entities in the map instead of IDs

Bad state management:

```java
Map<String, Order> parentByKey = new HashMap<>();

parentByKey.put(externalKey, persistedOrder);

em.clear();

// Orders in the map are now detached.
```

That map retains old object graphs in memory and creates the risk of using detached references in subsequent chunks.

Replace with:

```java
Map<String, Long> parentIdByKey = new HashMap<>();
```

or a durable staging structure.

## 11. Complete example: import parents first, children second

An illustrative service using JPA and Spring transactions. Assume import records are already validated; `Order` uses sequence-allocated IDs and `OrderLine` has the constructor/setter from earlier.

```java
@Service
public class OrderImportService {

    private static final int CHUNK_SIZE = 100;

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void importData(
            List<OrderInput> orders,
            List<OrderLineInput> lines) {

        Map<String, Long> orderIds = new HashMap<>();

        int count = 0;

        // Phase 1: create parents.
        for (OrderInput input : orders) {
            Order order = new Order(input.orderCode());
            em.persist(order);

            // With an appropriate generator, ID is usually ready here.
            // Otherwise, must flush before reading ID.
            Long id = order.getId();

            if (id == null) {
                em.flush();
                id = order.getId();
            }

            orderIds.put(input.externalKey(), id);

            count++;

            if (count % CHUNK_SIZE == 0) {
                em.flush();
                em.clear();
            }
        }

        em.flush();
        em.clear();

        // Phase 2: create children using ID, never reusing old Order.
        count = 0;

        for (OrderLineInput input : lines) {
            Long parentId =
                orderIds.get(input.externalOrderKey());

            if (parentId == null) {
                throw new IllegalArgumentException(
                    "Missing parent: "
                        + input.externalOrderKey()
                );
            }

            Order parentRef =
                em.getReference(Order.class, parentId);

            OrderLine line = new OrderLine(input.quantity());
            line.setOrder(parentRef);

            em.persist(line);

            count++;

            if (count % CHUNK_SIZE == 0) {
                em.flush();
                em.clear();
            }
        }

        em.flush();
        em.clear();
    }
}
```

Application records:

```java
public record OrderInput(
    String externalKey,
    String orderCode
) {}

public record OrderLineInput(
    String externalOrderKey,
    int quantity
) {}
```

### 11.1. This example illustrates the principle, not a complete import engine

In production, also add:

- Validation for duplicate external keys and order codes.
- Retry/idempotency policy.
- Staging for very large datasets.
- Memory bounds and input streaming.
- Per-chunk or full-job transaction policy.
- Tenant/authorization checks.
- Per-row error reporting.
- FK/unique constraints and cleanup on error.
- Appropriate entity identifier strategy.

If importing everything in one transaction, lock counts and undo/WAL volume can still be huge even with context memory bounded.

### 11.2. Why must the parent phase flush before clear?

To ensure pending parent INSERTs are sent to the DB before starting a new context for children, while retaining allocated IDs. `flush()` does not commit, yet parents and children can reference each other within the same database transaction with valid FKs.

### 11.3. Why not call parent.getLines().add(line)?

If the import's goal is writing the FK on `order_lines.order_id`, setting the owning side suffices. Calling `parentRef.getLines()` can initialize a huge collection, defeating batch efficiency.

If business rules require checking an aggregate invariant over all lines, do not bypass it with an FK shortcut; use a proper aggregation design (e.g., staging/aggregate validation before persist).

## 12. Setting relationships on the owning side in a new chunk

After `clear()`, if updating an association of an **existing entity**, you cannot just mutate the detached object.

Wrong:

```java
OrderLine detachedLine = savedEarlier;

em.clear();

Order other = em.getReference(Order.class, otherOrderId);
detachedLine.setOrder(other);

// No managed dirty checking for detachedLine.
```

Right:

```java
OrderLine managedLine = em.find(
    OrderLine.class,
    lineId
);

Order newParentRef = em.getReference(
    Order.class,
    otherOrderId
);

managedLine.setOrder(newParentRef);

em.flush();
```

In the current context, `managedLine` is tracked. At flush, the FK change can become an UPDATE with matching conditions and version semantics.

### 12.1. Be careful with bidirectional object graphs

If both `oldOrder` and `newOrder` are managed in the current context, changing `line.order` without updating the corresponding collections can leave the Java object graph temporarily inconsistent.

For aggregate manipulation, use bidirectional sync business methods. For bulk updates needing only an FK update, you can organize dedicated queries and avoid relying on loaded inverse collections.

### 12.2. Do not mutate primary keys to change relationships

An entity's primary key must not be used as an arbitrarily mutable field after persist. If an association is mapped via `@MapsId` or a composite key, changing the parent alters the child's identity; usually you must redesign the operation as deleting/recreating the entity per domain and constraint rules rather than changing a managed entity's primary key.

## 13. Persistent collections after clear: initialized or not?

Hibernate normally uses persistent collection wrappers for `@OneToMany`, `@ManyToMany`, and `@ElementCollection`.

Example:

```java
Order order = em.find(Order.class, orderId);

List<OrderLine> lines = order.getLines();

em.clear();
```

There are two cases:

### 13.1. Collection was uninitialized

If code after clear executes:

```java
lines.size();
```

Hibernate may need a query to load the collection, yet the wrapper no longer has an active Session. The result can be:

```text
org.hibernate.LazyInitializationException:
    failed to lazily initialize a collection
    - no Session
```

`clear()` does not automatically fetch lazy associations.

### 13.2. Collection was initialized

If before clear:

```java
order.getLines().size(); // Assume this initializes it.

em.clear();

order.getLines().add(new OrderLine(5));
```

The Java list changes, yet because the wrapper and owner are detached, changes **are not automatically written to the database**.

### 13.3. Do not carry collection wrappers across chunks

Avoid:

```java
List<OrderLine> cachedLines = order.getLines();

em.flush();
em.clear();

// Another chunk:
cachedLines.add(newChild);
```

instead of operating on a managed aggregate in the new context.

Whatever data must survive across chunks, keep DTOs, IDs, or simple values. Do not retain a persistent collection wrapper like an auto-saving list.

## 14. orphanRemoval after clear: risk of missing deletions

Suppose Order:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

In a managed context, removing a child from the mapped collection makes Hibernate schedule a DELETE on flush:

```java
Order managedOrder = em.find(Order.class, orderId);

OrderLine line = findLineInOrder(managedOrder, lineId);
managedOrder.removeLine(line);

em.flush();
```

After clear:

```java
Order detachedOrder = loadedEarlier;

em.clear();

detachedOrder.getLines().removeIf(
    line -> Objects.equals(line.getId(), lineId)
);

// No reason for Hibernate to automatically detect orphanRemoval.
```

### 14.1. Reload managed owner if orphan removal lifecycle is needed

```java
Order managedOrder = em.find(Order.class, orderId);

OrderLine target = managedOrder.getLines().stream()
    .filter(line -> Objects.equals(line.getId(), lineId))
    .findFirst()
    .orElseThrow();

managedOrder.removeLine(target);

em.flush();
```

This may load the entire collection to find one child, unsuitable for gigantic collections.

### 14.2. Does deleting a child directly differ from orphanRemoval?

You can load the child by ID and call:

```java
OrderLine managedLine = em.find(OrderLine.class, lineId);
em.remove(managedLine);
```

This goes through the child's entity removal lifecycle, though if the owner collection is already loaded in context, memory graph consistency must be maintained. Also, deletion rules must be permitted by the domain.

Bulk HQL/Criteria DELETE by ID can be cheaper, yet **bypasses entity lifecycle callbacks/cascades**; that is a separate decision to understand before applying.

## 15. Many-to-many: updating owning-side collections after clear

Suppose Product and Tag:

```java
@Entity
public class Product {

    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "product_tags",
        joinColumns = @JoinColumn(name = "product_id"),
        inverseJoinColumns = @JoinColumn(name = "tag_id")
    )
    private Set<Tag> tags = new HashSet<>();

    public Set<Tag> getTags() {
        return tags;
    }
}
```

`Product.tags` is the owning side of the join table.

Wrong after clear:

```java
Product product = em.find(Product.class, productId);

em.clear();

product.getTags().add(tag);

// product is detached; does not auto-INSERT product_tags.
```

Entity lifecycle way:

```java
Product managedProduct = em.find(Product.class, productId);
Tag tagRef = em.getReference(Tag.class, tagId);

managedProduct.getTags().add(tagRef);

em.flush();
```

Here both the owner and tag reference belong to the current context. Hibernate can write the join-table row on flush, though it may need to initialize the collection to manage snapshots/duplicates depending on mapping.

### 15.1. Writing massive links into a join table

If each Product has tens of thousands of tags and millions of relationships must be imported, loading a large `Set<Tag>` for every product is costly.

An alternative is **modeling the join table as a link entity**:

```java
@Entity
@Table(
    name = "product_tags",
    uniqueConstraints = @UniqueConstraint(
        columnNames = {"product_id", "tag_id"}
    )
)
public class ProductTag {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id")
    private Product product;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "tag_id")
    private Tag tag;

    protected ProductTag() {}

    public ProductTag(Product product, Tag tag) {
        this.product = product;
        this.tag = tag;
    }
}
```

Then each join row is inserted as an entity:

```java
Product productRef =
    em.getReference(Product.class, productId);

Tag tagRef =
    em.getReference(Tag.class, tagId);

ProductTag link = new ProductTag(productRef, tagRef);

em.persist(link);
```

No need to load `product.getTags()` just to add a link row.

### 15.2. Database unique constraint for links

With a link entity, put a unique constraint on `(product_id, tag_id)` to prevent duplicates under concurrent imports.

If the join table actually has its own attributes like `createdAt` or `source`, a link entity also models that data much more cleanly.

### 15.3. Many-to-many should not cascade REMOVE to reference data

If Product and Tag are two independent aggregates/entities, deleting one Product should not delete a Tag used by other Products. Do not attach `cascade=REMOVE` or `ALL` to ManyToMany unless domain semantics require it.

## 16. `@OneToOne` relationships and shared primary keys

Another pattern is Order and OrderDetail in a one-to-one relationship. With `@MapsId`, the child can use the parent's ID as its own ID:

```java
@Entity
public class OrderDetail {

    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId
    @JoinColumn(name = "id")
    private Order order;

    @Column(nullable = false)
    private String deliveryNote;
}
```

After persisting Order and clearing:

```java
Order orderRef = em.getReference(
    Order.class,
    orderId
);

OrderDetail detail = new OrderDetail();
detail.setOrder(orderRef);
detail.setDeliveryNote("Deliver during business hours");

em.persist(detail);

em.flush();
em.clear();
```

`@MapsId` tells Hibernate the child's identifier is derived from the parent association per mapping. However, check that:

- The parent row already exists or was flushed in the transaction.
- No child already exists with the same ID.
- The code does not attempt to change parent/ID after persist.
- Constructors/setters and mappings are accurate in the real entity.

No need to merge the entire detached Order just to create OrderDetail.

## 17. Composite keys and `@EmbeddedId`: keep key values, not object graphs

An association using a composite key might require a key value containing tenant ID and order number:

```java
@Embeddable
public class OrderKey implements Serializable {

    private UUID tenantId;
    private String orderNumber;

    protected OrderKey() {}

    // Constructor, equals, hashCode.
}
```

With entity:

```java
@Entity
public class Order {

    @EmbeddedId
    private OrderKey id;
}
```

After clear, keep an **immutable/copy-safe identifier value** and obtain a reference:

```java
OrderKey key = savedOrder.getId();

em.flush();
em.clear();

Order parentRef = em.getReference(
    Order.class,
    key
);
```

### 17.1. Avoid mutating mutable keys after persist

A mutable `@EmbeddedId`, especially when used as a `HashMap` key, can break lookups if fields change after `hashCode` was computed.

Design keys consistently with proper `equals`/`hashCode`, and never change the identifier of an existing entity.

### 17.2. Composite FKs need all components

If a child references a parent across multiple columns, the schema/`@JoinColumns` must reflect the complete key. Do not keep only a display code column as if it were a global identity when the domain also includes tenant/shard.

## 18. Is `@ManyToOne` from child to parent nullable or not?

When the child must have a parent:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private Order order;
```

The mapping expresses the intent:

- The association cannot be null per JPA.
- The FK column cannot be null per desired schema.
- Inserting a child without a parent can fail validation/SQL constraints.

However, `optional=false` **does not prove the ID passed to `getReference` has an existing row**. To enforce referential integrity, database FKs are needed, and if a business error message is needed before insert, validate explicitly.

### 18.1. If the parent is genuinely optional

You can map:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "referrer_id", nullable = true)
private Customer referrer;
```

If there is no referrer, set `null`. Do not create a proxy with a fake ID like 0 or -1 to represent "none", unless the schema/domain intentionally uses a meaningful sentinel row.

## 19. Identifier generation and when the ID becomes available

In batch imports, there is a practical question: when does `parent.getId()` have a value?

### 19.1. SEQUENCE

With `GenerationType.SEQUENCE`, Hibernate can usually fetch the ID from the sequence before executing INSERT; depending on generator/optimizer, the ID is often present right after `persist()`.

```java
em.persist(order);
Long id = order.getId(); // Usually available with an appropriate SEQUENCE.
```

Pooled optimizers can reduce sequence calls and improve batching efficiency. An allocated ID does not mean the row has committed.

### 19.2. IDENTITY

With `GenerationType.IDENTITY`, the database usually generates the ID when the INSERT runs. Hibernate may need to execute the INSERT early to retrieve the generated key, especially in normal transactions and persist usage.

This can reduce or restrict JDBC INSERT batching compared to sequences. Do not assume every IDENTITY entity waits until the end of a chunk to acquire its ID.

### 19.3. UUID/assigned ID

With application-generated UUIDs or assigned IDs, the value is known before INSERT:

```java
UUID id = UUID.randomUUID();
Order order = new Order(id, code);
em.persist(order);
```

However, proper flush/commit and FK constraints are still needed before a child in another transaction can reliably reference the parent.

### 19.4. Do not pass a null ID into getReference

Wrong:

```java
em.persist(order);

Long id = order.getId(); // Can be null depending on strategy/timing.

em.clear();

em.getReference(Order.class, id);
```

If the ID must pass to another chunk, verify it has been assigned, flush when needed, and store it in an appropriate data structure.

Do not arbitrarily assign IDs on an entity that uses a generator without understanding the mapping, as it can cause duplicates or lifecycle errors.

## 20. INSERT order and foreign key constraints

With non-deferrable FKs:

```text
INSERT orders(id = 100)
          |
          v
INSERT order_lines(order_id = 100)
```

The parent must exist according to transaction/database constraints when the child is inserted. If code saves child before parent without appropriate cascades/ordering, it may hit:

```text
ConstraintViolationException
foreign key constraint fails
```

Within a single Session, Hibernate has an action queue and can order INSERTs based on mapping or `hibernate.order_inserts`. Yet you should not entrust complex dependencies to accidental action queue ordering.

### 20.1. Flush parent first, then clear

In a two-phase model:

```java
em.persist(parent);
em.flush(); // Parent INSERT sent.
Long id = parent.getId();
em.clear();

Child child = new Child();
child.setParent(em.getReference(Parent.class, id));
em.persist(child);
```

This keeps parent state clear within the current transaction.

### 20.2. If parent and child are in different transactions

You must commit the transaction containing the parent before another transaction depends on it, or have coordination aligned with isolation.

An allocated ID from a rolled-back parent transaction **does not guarantee the row exists**. A child insert in another transaction can suffer an FK violation.

## 21. Flush can be expensive; clear can break aggregate logic

A batch loop every 50 rows:

```java
if (++count % 50 == 0) {
    em.flush();
    em.clear();
}
```

helps bound managed state, yet if a chunk ends **in the middle of building an aggregate**, clearing can detach the parent or children still needing further processing.

### 21.1. Do not clear in the middle while still expecting cascades

Example:

```java
Order order = new Order("O-001");
em.persist(order);

em.flush();
em.clear();

order.addLine(new OrderLine(2));

// Cannot expect cascade PERSIST from detached order
// to run automatically for this new line.
```

For small aggregates, process the entire aggregate within the same chunk before flushing/clearing.

### 21.2. Chunk by business boundary rather than strict row count

If an Order has 7 lines, consider treating the **Order as a unit**; complete its relationships in one context, then clear.

If a single Order has 200,000 lines, you cannot hold the whole aggregate in context just to use bidirectional helpers. Switch to a staged import model using IDs/managed references and DB/staging-level invariant checks or chunked aggregation.

**Chunk size and aggregate boundary are two different decisions.**

## 22. When parent state must be read: find or projection instead of getReference

`getReference` works if only the FK is needed. However, many problems require verifying:

- Parent belongs to the current tenant.
- Parent is not locked or soft-deleted.
- Parent is in a status permitting child additions.
- Total child count has not exceeded a limit.
- The user has permission to add the relationship.

In that case:

```java
Order order = em.createQuery("""
    select o
    from Order o
    where o.id = :id
      and o.tenantId = :tenantId
      and o.status = 'OPEN'
    """, Order.class)
    .setParameter("id", orderId)
    .setParameter("tenantId", tenantId)
    .getResultStream()
    .findFirst()
    .orElseThrow(() -> new OrderUnavailableException(orderId));
```

This illustrative query assumes entity `Order` has `tenantId` and `status`.

After verifying and receiving the managed Order, you can assign it to the child. However, if an invariant must guard against concurrent modifications, simply checking state and writing the FK in the same transaction **may not be enough**; appropriate versioning/locking/constraints are needed.

### 22.1. getReference is not a tenant validation tool

If code receives `orderId` from a client and calls:

```java
em.getReference(Order.class, orderId);
```

it has not verified that the Order belongs to the user's tenant. If the schema allows cross-tenant FKs, there is a risk of linking data out of scope.

Address this with:

- Scoped SELECT/authorization prior to linking.
- Composite tenant-aware FK/unique constraints.
- Database row-level security if properly implemented.
- Tested service boundaries and tenant isolation.

### 22.2. Do not trust IDs supplied by an import file without checking

External CSV files can contain non-existent parent IDs or IDs belonging to another dataset. For untrusted data, staging/lookup/validation by business key is safer than blindly accepting internal primary keys.

## 23. Persistence Context and `@Version` when updating relationships after clear

A managed Order with `@Version` can detect optimistic locking conflicts when updating the Order's own state via lifecycle.

After clear:

```java
Order detached = previouslyLoadedOrder;

em.clear();

// Another transaction may have modified Order.

detached.changeStatus("CONFIRMED");
```

Mutating a detached object does not automatically trigger a version check. If you later `merge(detached)`, Hibernate may hit a stale version or apply old state depending on mapping/concurrency. That path is complex and risky.

Better:

```java
Order managed = em.find(Order.class, orderId);

managed.changeStatus("CONFIRMED");

em.flush();
```

Loading a fresh managed entity reads the current version and uses optimistic locking via Hibernate's entity update path.

### 23.1. Does adding a child increment the parent's version?

There is no simple rule like "every child INSERT increments the parent version". It depends on:

- The owning side of the relationship.
- Collection mapping.
- Operations on the managed collection.
- Hibernate version and collection versioning policy.
- Whether an UPDATE to the parent is emitted.

If business logic needs aggregate-level locking to prevent two transactions from concurrently adding children past a limit, explicitly design versioning/locking on the parent. You can use `LockModeType.OPTIMISTIC_FORCE_INCREMENT` or `PESSIMISTIC_WRITE` in an appropriate context rather than expecting child INSERTs to bump the parent version automatically.

### 23.2. Detached references and stale data

If `Order` was closed before adding a line, holding an old Order reference can miss the fact that another transaction changed the parent to CANCELLED. Obtaining a managed reference keeps association mapping clean, yet **does not guarantee re-reading status**. To check status, query/lock per business rules.

## 24. equals/hashCode and identity across chunks

If entities are placed in a `Set`/`Map` or collection associations, an improper `equals`/`hashCode` implementation can cause duplicates, missing items, or exceptions when Hibernate uses proxies.

### 24.1. Avoid equals/hashCode based solely on object identity

`==` compares Java object identity, not database identity. After clear and find again, two instances can share the same ID yet be different references.

### 24.2. Avoid hashCode changing after persist

If `equals`/`hashCode` relies on a generated ID, the ID can transition from null to non-null after persist. If an object was added to a HashSet before the ID was populated, the changed hash code can make the element unfindable.

A suitable strategy depending on domain is using an immutable natural/business key with a unique constraint, or an identity equality implementation that carefully handles transient entities/proxies. No single formula fits every mapping and generator.

### 24.3. Do not include lazy associations in equals/hashCode

For example, using Lombok `@Data` on an entity with `@OneToMany` can generate `equals`/`hashCode` and `toString` that traverse the collection. After clear, this can trigger `LazyInitializationException`, infinite recursion, or extra SELECTs.

For batch imports, mapping by ID or DTO external key is usually safer and uses less memory than storing full entities in a HashSet.

## 25. Session.getReference and EntityManager.getReference

In Hibernate's native API, `Session` offers:

```java
Session session = em.unwrap(Session.class);

Order ref = session.getReference(
    Order.class,
    orderId
);
```

This is the native Hibernate equivalent for the same purpose.

If the application targets Jakarta Persistence, `EntityManager.getReference` is more portable. Regardless of API, **the reference belongs to the current Session/EntityManager**, not a proxy that can be "reused across any context".

After the next `clear()`, that newly obtained reference can also become detached; re-obtain it whenever a new step requires a managed reference.

## 26. Do not attach a persistent collection wrapper from an old context to a new entity

A particularly hard-to-debug bug:

```java
Order old = em.find(Order.class, oldId);

List<OrderLine> oldLines = old.getLines();

em.clear();

Order managedNew = em.find(Order.class, newId);

managedNew.setLines(oldLines); // Extremely dangerous.
```

Aside from potentially violating domain logic, `oldLines` may be a collection wrapper bound to the owner/session/snapshot from the old context. Reassigning that wrapper can cause collection ownership errors, shared reference bugs, or wrong mutations.

For entity relationships, do not "move" a Hibernate collection wrapper around like an arbitrary `ArrayList`. Operate on managed associations through proper helpers, set the child's owning side, or run a domain-specific migration process.

### 26.1. Do not use a closed EntityManager as a factory for new references

If the context has been `close()`d, `em.getReference` on that EntityManager is invalid. Obtain a fresh EntityManager/Session managed by the transaction manager. If only `clear()` was called while the EntityManager remains open, you can call `getReference` on the same EntityManager to get a fresh reference for the now-empty context.

## 27. Flush/clear does not replace transaction error handling

If `flush()` throws a constraint error:

```java
try {
    em.flush();
} catch (PersistenceException ex) {
    em.clear();
    // Continue importing???
}
```

Unconditionally continuing like this is unsafe. A persistence exception can mark the transaction rollback-only or leave the Session/action queue in an unreliable state.

Typically:

1. Record the chunk failure with safe context.
2. Roll back the transaction.
3. Close/discard the failed persistence context.
4. Open a fresh transaction/context for a designed retry.
5. Do not reuse managed entities/proxies/collections from a failed transaction.

**Clear does not "reset" a failed transaction so you can keep committing as if nothing happened.**

### 27.1. FK errors can surface late

`em.persist(child)` does not necessarily execute INSERT immediately. FK violations can show up at `flush()` or commit. Thus, "persist did not throw" is not proof that the parent ID is valid.

### 27.2. Unique link errors occur at flush

When importing join entities, two children sharing the same product/tag can violate a unique constraint at flush. If idempotency is needed, design appropriate lookup/upsert/native SQL rather than catching the exception and reusing the broken context.

## 28. Batch scale, JDBC batching, and SQL order

Three independent factors:

1. **Chunk size**: number of rows the application processes before `flush/clear`.
2. **JDBC batch size**: number of statements that can be grouped into a single JDBC batch dispatch.
3. **Transaction size**: number of rows belonging to one commit/rollback.

Example Hibernate configuration (verify against your version and environment):

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

With 500 rows and chunk size 100, each chunk can contain smaller JDBC batch groups per statement type/entity mapping. However:

- Hibernate only groups SQL when statements are sufficiently compatible and the driver/dialect permits.
- IDENTITY identifier generation usually restricts insert batching for that entity.
- Interleaving multiple entity types can split batches.
- Relationships and FKs can dictate specific INSERT/UPDATE ordering.
- `flush()` concludes a pending action group; `clear()` does not itself optimize JDBC.

### 28.1. Do not mechanically equate chunkSize with JDBC batch size

Chunk size 1,000 with JDBC batch size 50 can sometimes outperform 50/50, depending on memory, association count, dirty-checking cost, database latency, and transaction size.

There is no universally optimal number. Measure:

- Rows/s.
- Heap usage.
- SQL statement count.
- JDBC batch executions.
- Flush duration.
- Transaction duration.
- Lock waits.
- Retry rate.

### 28.2. Parent-child dependencies affect batch grouping

If input alternates Order, OrderLine, Order, OrderLine, Hibernate may struggle to group one INSERT type into large batches. A **two-phase** import (parents first, children second) can aid batching while making FKs/order clear.

However, two-phase only fits when inputs and domain permit; for aggregates needing atomic per-Order handling, chunk by aggregate.

## 29. Organizing transactions: whole job or per chunk?

### 29.1. One transaction for the entire job

```text
BEGIN
  chunk A: flush/clear
  chunk B: flush/clear
  chunk C: flush/clear
COMMIT
```

Pros:

- Full-job atomicity.
- Parent-child share the transaction, allowing references to flushed rows.
- Entire job rolls back on error.

Cons:

- Long transaction, large locks/undo/WAL.
- One error late in the job can roll back huge amounts of work.
- Connection and DB resources held for a long time.

### 29.2. One transaction per chunk

```text
BEGIN chunk A -> COMMIT
BEGIN chunk B -> COMMIT
BEGIN chunk C -> COMMIT
```

Pros:

- Shorter transactions.
- Targeted per-chunk retries when appropriate.
- Smaller rollback scope.

Cons:

- Partial progress when a later chunk fails.
- Parents must commit before children in a separate transaction.
- Needs checkpoints/idempotency/reconciliation.
- The whole import cannot be treated as a single atomic unit.

### 29.3. Spring proxies and per-chunk transactions

Putting `@Transactional` on a private method and calling it internally within the same class usually does not create a new transaction under Spring proxy-based transaction management.

If per-chunk transactions are needed, use a separate Spring-managed service or `TransactionTemplate`/appropriate mechanism so calls genuinely cross a transaction boundary. `REQUIRES_NEW` has specific semantics and its impact on resources/persistence contexts must be examined.

Do not call `em.clear()` and claim "the chunk committed".

## 30. Referencing an entity in an uncommitted chunk

If Job A creates an Order in transaction A without committing yet, and Job B in transaction B calls:

```java
em.getReference(Order.class, orderId);
em.persist(new OrderLine(..., parentRef));
```

the ID may already be allocated, yet the row is invisible to transaction B depending on isolation. The child may block, fail with an FK violation, or behave differently by DB.

### 30.1. Handling dependencies via commit boundaries

If a child depends on a parent from another transaction:

- Commit the parent first.
- Persist checkpoint/external key → parent ID mapping durably.
- Start child chunks only after the parent batch commits successfully.
- Support retries/idempotency if interrupted.
- Verify parent status/tenant if dependencies can mutate.

### 30.2. An allocated ID does not guarantee the entity exists permanently

Sequences/identities can leave gaps on rollback or deletion. Never use contiguous ID intervals to determine row counts or commit status.

## 31. Designing staging tables for complex relationships

If an import has many levels:

```text
Customer
   |
   +-- Order
           |
           +-- OrderLine
                   |
                   +-- Product
```

and the input source is not ordered by dependency, a staged import is usually safer than holding the entire object graph:

1. Load raw rows into a staging table tagged with job ID.
2. Validate external keys, tenant, and duplicates.
3. Create/lookup Customers, recording external → internal ID mappings.
4. Create Orders with resolved Customer IDs.
5. Create OrderLines with resolved Order/Product IDs.
6. Verify totals, orphan references, and constraints.
7. Mark the job complete and clean up staging per retention policy.

### 31.1. Benefits

- Does not hold millions of detached entities on the heap.
- Resumable from checkpoints.
- Easy to spot missing parents or duplicate keys.
- Separates ingestion from normalization and persistence.
- Clear audit and reconciliation trail.

### 31.2. Limitations

- Requires staging schemas/tables and cleanup jobs.
- Requires transaction/visibility design across steps.
- Must consider concurrent imports using the same external keys.
- Can be slower than minimal direct paths on small datasets.

Not every import needs staging, yet it is worth considering when object graphs span multiple chunks.

## 32. When the parent is shared reference data

For example, Category, Currency, Country, TaxRate, ProductCatalog: many children point to one parent/reference entity.

Many developers try to load all references into an entity map before the batch:

```java
Map<String, Category> categories = loadAllCategories();

for (Row row : rows) {
    Product p = new Product();
    p.setCategory(categories.get(row.categoryCode()));
    em.persist(p);
    // periodic flush/clear
}
```

After the first clear, the Categories in the map are detached. They also consume memory and can make cascades/association behavior unpredictable.

Better:

```java
Map<String, Long> categoryIds = loadCategoryIds();

for (Row row : rows) {
    Long categoryId = categoryIds.get(row.categoryCode());

    Category categoryRef = em.getReference(
        Category.class,
        categoryId
    );

    Product product = new Product();
    product.setCategory(categoryRef);

    em.persist(product);
}
```

`loadCategoryIds` is an application projection/lookup query, without needing to load full Category entities. For domains needing category validity checks, validate when building the ID mapping and enforce FK/tenant constraints.

## 33. Multi-level relationships and layered cascades

Example: Customer → Order → OrderLine, all three entities new.

Two strategies:

### 33.1. Same aggregate, persist via cascade

When the entire aggregate is small and self-contained:

```java
Customer customer = new Customer(...);
Order order = new Order(...);
OrderLine line = new OrderLine(...);

customer.addOrder(order);
order.addLine(line);

em.persist(customer); // If cascade PERSIST is configured properly.
em.flush();
em.clear();
```

Do not assume every class has cascades configured; that is a specific mapping design choice. Cascading downward from aggregate root to owned children is usually better than cascading upward from child to shared parent.

### 33.2. Multiple phases, retaining IDs and fetching references

For large datasets:

```text
Phase A:
    persist Customers
    flush/clear
    retain customerId by external key

Phase B:
    getReference(Customer, id)
    persist Orders
    flush/clear
    retain orderId by external key

Phase C:
    getReference(Order, id)
    getReference(Product, id)
    persist OrderLines
    flush/clear
```

Across phase transitions, there is no need to merge old Customer/Order graphs. Each phase creates new entities with owning-side associations in the current context.

### 33.3. Where do business invariants live?

If an invariant requires "an Order must have at least one line" or "sum of line amounts must equal order total", two-phase insertion can temporarily create an incomplete state.

Domain-dependent solutions:

- Staging + validation before commit.
- One transaction enclosing the entire creation, with SQL constraints for final state.
- An `IMPORTING`/`PENDING` status that publishes the Order only upon completion.
- Aggregate summaries/checksums and reconciliation.
- Chunking by aggregate if sizes permit.

Never sacrifice invariants solely to achieve JDBC batching.

## 34. Can relationships be updated after clear via bulk HQL/Criteria UPDATE?

If the goal is purely assigning an FK on many existing OrderLines, you can consider a bulk UPDATE on the mapped entity:

```java
int affected = em.createQuery("""
    update OrderLine l
    set l.order = :newOrder
    where l.id in :lineIds
    """)
    .setParameter(
        "newOrder",
        em.getReference(Order.class, newOrderId)
    )
    .setParameter("lineIds", lineIds)
    .executeUpdate();
```

Whether association assignment is valid and what SQL is generated depend on mapping/provider/version. A portable alternative is loading managed lines per chunk and calling the setter, or using native SQL when DB-specific bulk FK updates are required.

**Key difference:** bulk HQL/Criteria UPDATE mutates the DB directly; it does not invoke setters, per-entity callbacks, or synchronize managed entities already sitting in the context.

### 34.1. Do not confuse batched entity writes with bulk DML

- **Batched entity writes**: multiple `persist`/dirty-check updates grouped into JDBC batches, still passing through the entity lifecycle.
- **Bulk HQL/Criteria DML**: a single logical UPDATE/DELETE query across many rows, bypassing per-entity dirty checking/callbacks.

If the problem requires per-entity cascades/`orphanRemoval`/version checks, do not switch to bulk DML without redesigning the semantics.

## 35. Verifying correctness after clear: what data should you keep?

A decision table:

| Data to reuse in next chunk | Keep? | Why? |
|---|---|---|
| `Long orderId` / `UUID orderId` | Yes | Identifier value, context-independent |
| Immutable DTO from input | Yes | Carries no Hibernate state |
| External key → internal ID | Yes, if fits memory | Handy for FK lookup; use staging if huge |
| Managed entity from earlier chunk | Avoid | Becomes detached after clear |
| Old Hibernate lazy proxy | Avoid | No active Session to initialize |
| Old persistent collection wrapper | Avoid | Stale snapshot/owner/session |
| `EntityManager` of closed transaction | No | Cannot continue managing entities |
| Per-row error list | Yes, bounded memory | For reporting/checkpoints |
| Cache of Category entities | Avoid across clear | Switch to ID map or scoped lookup |
| Half-built business aggregate | Revisit chunk boundary | Clearing mid-way loses lifecycle/cascades |

A useful rule: **Keep values to reconstruct references; do not keep managed object graphs to reuse as before clear.**

## 36. Testing links across chunks

Integration tests must explicitly reproduce `flush/clear` boundaries, rather than persisting everything in one context.

### 36.1. Parent in earlier chunk, child in later chunk

1. Persist Order.
2. Flush and capture ID.
3. Clear.
4. `getReference(Order, id)`.
5. Persist OrderLine with parent ref.
6. Flush/commit.
7. Open a new context and assert `order_lines.order_id` is right.

### 36.2. Detached reference with cascade PERSIST

Create a test mapping with `cascade=PERSIST` from child to parent, create parent, clear, then persist child referencing detached parent. Verify exception/behavior per Hibernate version; then use a managed reference and verify the supported path.

The test goal is **catching false assumptions about state**, not encouraging unnecessary child-to-parent cascades.

### 36.3. Mutating detached owner does not save automatically

1. Load OrderLine.
2. Flush/clear.
3. Assign a different parent on the detached line.
4. Flush without merge/reload.
5. Assert FK did not change automatically.
6. Reload managed line, assign managed parent ref, flush.
7. Assert FK updated.

### 36.4. Inverse collection

1. Persist Order and OrderLine.
2. Clear.
3. Take detached Order from old variable and add a line to its collection.
4. Verify the DB has no new row without matching persist/managed lifecycle.
5. Repeat with owning side assigned in a new context.

### 36.5. Many-to-many join entity

1. Create Product/Tag in separate chunks, keeping IDs.
2. Clear.
3. Obtain references in the current context.
4. Persist ProductTag.
5. Verify join-table FKs, unique constraints, and retry behavior.

### 36.6. `@MapsId`

1. Create parent, flush, clear.
2. Obtain reference by ID.
3. Persist shared-key child.
4. Assert child PK/FK equals parent ID.
5. Attempt duplicate child and check constraint.

### 36.7. LazyInitializationException

1. Load parent with uninitialized lazy collection.
2. Clear.
3. Access old collection, observe exception.
4. Reload parent in a new context and query needed data.

### 36.8. Per-chunk transactions

Verify:
- Parent chunk commits successfully.
- Child chunk fails and rolls back.
- Job can resume without duplicating parents.
- Parent ID mapping is durably stored and never points to a rolled-back transaction.
- Concurrency/tenant scopes are protected.

## 37. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `clear()` before `flush()` | Pending changes may be lost | Flush changes to save before clearing |
| Keeping `Map<Key, Entity>` across chunks | Entities detach, memory still grows | Keep `Map<Key, ID>` or staging |
| Persisting child with detached parent and cascade PERSIST | May throw "detached entity passed to persist" | Managed `getReference`/`find`, right cascades |
| Calling `persist(parent)` again after clear | Confuses detached with transient | Do not re-persist; use reference/find/merge properly |
| Using `merge` just to set FK | Extra SELECT/stale state overwrite/wide cascade | `getReference` |
| Mutating detached child then flushing | No dirty checking | Reload managed child then mutate |
| Adding child to detached collection | Does not auto-persist | Set owning side and persist child in new context |
| Updating only inverse `@OneToMany(mappedBy)` | FK may stay unset | Set owning `@ManyToOne` side |
| Accessing lazy collection after clear | `LazyInitializationException` | Fetch in appropriate context |
| Assigning old Hibernate collection wrapper to new owner | Owner/snapshot errors, broken graph | Use managed associations, never copy wrappers |
| Thinking `getReference` proves row existence | Late FK/`EntityNotFoundException` | Validate if needed and use FK constraints |
| Thinking `getReference` verifies tenant | Possible cross-tenant link | Scoped queries/authorization/schema |
| Calling `em.clear()` to reset failed tx | Transaction may be rollback-only | Roll back, open new context/transaction |
| Calling `clear()` after every row | Many SQLs, high overhead | Chunk for memory/performance balance |
| Using IDENTITY expecting optimal INSERT batching | INSERT may run early for ID | Understand generators, consider SEQUENCE/UUID when suitable |
| Clearing mid-incomplete aggregate | Loses cascades/dirty tracking | Chunk by aggregate or staged phases |
| Moving relation updates to bulk HQL carelessly | Bypasses callbacks/versioning | Explicitly choose lifecycle or bulk policy |
| Holding transaction too long | Heavy locks/WAL/rollbacks | Choose transaction boundaries per job |
| Using mutable-ID entity equality in HashSet | HashCode shifts, lookup breaks | Design proper equality/identity |
| Missing unique constraint on link table | Duplicate links under concurrency | Constraint + idempotency |

## 38. Practice exercises

### Exercise 1: Detached parent

```java
Order order = new Order("O-1");
em.persist(order);
em.flush();
em.clear();

OrderLine line = new OrderLine(3);
line.setOrder(order);
em.persist(line);
```

**Question:** Should this snippet be treated as the standard way to handle associations across chunks?

**Explanation:** No. `order` is detached. Some mappings might write the FK from its ID, yet cascade PERSIST from child to parent can fail; the old object graph is no longer managed. Keeping `orderId` and fetching `em.getReference(Order.class, orderId)` in the current context is safer and expresses intent more clearly.

### Exercise 2: Mutating the inverse collection

```java
Order order = em.find(Order.class, id);
em.clear();
order.getLines().add(new OrderLine(5));
em.flush();
```

**Question:** Is the child guaranteed to be inserted?

**Explanation:** No. `order` and its collection are detached. If the collection was lazy and uninitialized, it may even throw an exception. You must persist the child in the new context and set the owning `line.order` properly.

### Exercise 3: Merge

```java
Order managed = em.merge(oldOrder);
oldOrder.changeStatus("SHIPPED");
em.flush();
```

**Question:** Is the status UPDATE guaranteed?

**Explanation:** No. `oldOrder` stays detached; `merge` returns a potentially different managed instance. To update after merge, mutate `managed`, though in batch workflows it is usually better to load a managed entity and apply commands instead of merging detached graphs.

### Exercise 4: getReference without a row

```java
Order ref = em.getReference(Order.class, 999L);
OrderLine line = new OrderLine(2);
line.setOrder(ref);
em.persist(line);
```

**Question:** Does this prove Order#999 exists?

**Explanation:** No. `getReference` can return a proxy without a SELECT; errors may surface upon initialization or when the database enforces the FK. Validate existence/tenant if business logic demands it.

### Exercise 5: Large many-to-many

Need to import two million ProductTag links. Each Product has thousands of tags.

**Question:** Should you load `Product.tags` and add each Tag to the managed Set?

**Hint:** That approach can load massive collections. If the domain allows, model the join table as a `ProductTag` link entity, persist each link with managed Product/Tag references and a unique constraint, and process in chunks.

### Exercise 6: Transaction

In one long transaction, a batch runs 10 `flush/clear` cycles; the 10th fails and the transaction rolls back.

**Question:** Were the first 9 chunks committed?

**Explanation:** No. Flush sends SQL but does not commit. If all are in the same transaction and it rolls back, earlier changes also roll back. To commit independently, create real transaction boundaries.

### Exercise 7: Aggregate invariant

An Order requires total quantity of at most 1,000. Importing 20,000 OrderLines across multiple chunks.

**Question:** Is relying solely on `order.getLines().size()` in a detached object safe enough?

**Explanation:** No. The collection may be uninitialized, stale, and unaware of lines written by other chunks/transactions. Use validation/aggregation via staging, queries, and appropriate locking/constraints.

## 39. Workflow for designing imports with relationships

Before implementing, answer these questions:

1. **Which objects are parents, children, and shared references?**
2. Where is the **owning side** of each association?
3. Are parents and children created in the same chunk or different chunks?
4. When is the parent ID allocated under the current generator?
5. Can IDs/DTOs be retained instead of entities in memory?
6. Is `getReference` sufficient, or must we `find` and verify parent state?
7. Are there tenant/authorization constraints when assigning FKs?
8. Do PERSIST/MERGE/REMOVE cascades match ownership?
9. Are there persistent collections or half-built aggregates at clear time?
10. Are `@MapsId`/composite keys used where associations determine identity?
11. Is there `orphanRemoval` needing lifecycle processing?
12. Are there massive many-to-many relations better served by a link entity?
13. Is a parent version lock/invariant needed when adding children concurrently?
14. Is external key → internal ID staged for resumption?
15. After how many entities and at which boundaries do flush/clear run?
16. Does the transaction commit the whole job or per chunk?
17. Did the parent chunk commit before another child transaction starts?
18. On flush failure, how does the workflow roll back and retry?
19. Have JDBC batch size/ID generator/insert ordering been measured?
20. Do tests actually clear the context between linking phases?

There is no single universal formula for every graph. For each association, know **who owns the FK, which context manages the object, and where transaction boundaries lie**.

## 40. Key takeaways

- **`flush()` and `clear()` serve two distinct purposes**: flush sends pending SQL, clear detaches all managed entities.
- **Clear does not commit** and does not alter allocated IDs, but stops old entities and persistent collections from being managed.
- **Do not keep old entities/proxies/collections as state across chunks**. Keep IDs/immutable DTOs/external-key mappings; use staging if datasets are massive.
- After clear, when assigning an FK to an existing parent, usually use **`EntityManager.getReference(Parent.class, parentId)`** in the current context.
- `getReference` may skip an immediate SELECT, yet **does not automatically verify row existence or correct tenant**. If business checks are needed, use scoped queries/`find`, locks, and DB constraints.
- **The owning side governs the FK**: in bidirectional one-to-many, it is usually `child.parent` on `@ManyToOne`.
- Adding to a detached inverse collection does not auto-persist children; mutating detached fields triggers no dirty checking.
- Do not put `CascadeType.ALL` blindly on child-to-parent; cascade PERSIST can throw **"detached entity passed to persist"** on old parents.
- **Merge copies state into the returned managed instance**; it does not reattach the input object. Never merge an entire graph just to set an FK.
- Persistent collections can throw `LazyInitializationException` after clear if uninitialized; initialized yet detached collections still do not sync mutations automatically.
- **`orphanRemoval`** and lifecycle entity deletion need a managed graph; bulk delete has different semantics.
- High-volume many-to-many often fits a **link entity + getReference** better than loading full collections.
- With `@MapsId` and composite keys, keep identifier/association mappings consistent; never arbitrarily mutate primary keys.
- `SEQUENCE`, `IDENTITY`, and assigned/UUID IDs differ in allocation timing and JDBC batching efficiency.
- Chunk size, JDBC batch size, and transaction size are **three separate parameters**; flush/clear does not create new transactions.
- If parent and child reside in **separate transactions**, the parent must commit successfully (or be coordinated properly) before the child relies on that row.
- Do not use `clear()` to proceed after a failed transaction; roll back and start a new unit of work.
- Evaluate performance holistically across memory, SQL count, batch count, locks, duration, and retries — not just rows per chunk.
- **Designing around ownership, identifiers, context lifecycles, and transaction boundaries** is the foundation for writing relational entities in bulk correctly.

**Conclusion:** In Hibernate batch writes, `clear()` controls memory by detaching entities from the persistence context, yet that exact behavior makes Java references from earlier chunks no longer managed. The sustainable practice is to **flush at the right time, retain identifiers, re-acquire managed references in the current context, and update the owning side of relationships**. Use merge only when genuinely merging detached state; do not rely on cascades or detached collections to emit SQL automatically. When relationships are complex, fan out to many children, or span transactions, organize around aggregate boundaries or staged/ID-based phases with explicit constraints, versioning, retries, and tests.
