# Transitioning from Detached State with merge in JPA

In JPA, an entity may have been read from the database and modified in Java, yet is **no longer part of an active persistence context**. That is the **detached** state. When you want to apply the changes of a detached object into a new transaction, JPA provides `EntityManager.merge()`.

The most essential point is:

> **`merge(detached)` does not turn the original detached object itself into managed. It copies the appropriate state into a managed instance and returns that managed instance.**

Example:

```java
Product detached = ...; // Product is already in detached state
detached.rename("New Name");

Product managed = entityManager.merge(detached);

// Subsequent operations should be performed on managed,
// do not keep treating detached as a tracked entity.
managed.changePrice(new BigDecimal("199000.00"));
```

If you ignore the return value and continue editing `detached`, subsequent changes are **not automatically dirty-checked by JPA**. This is the source of many bugs like "called merge yet subsequent edits did not save", as well as stale-data overwrites when merging an incomplete object graph.

This lesson belongs to the **Entity Lifecycle** chapter in the **Data Persistence Relational Access ORM JPA** module, fully explaining: what detached is, the merge mechanism, differences from persist/find/update, cascade MERGE, optimistic locking, associations, collections, SQL emission timing, and safe update patterns in real applications.

## 1. Four Key States of a JPA Entity

An entity is a Java object mapped to a database table. In JPA, whether it exists in the database does not mean JPA is currently tracking that object.

| State | Meaning | Does JPA automatically track field changes? |
|---|---|---|
| **New / transient** | Object just created with `new`, not yet put into a persistence context | No |
| **Managed / persistent** | Object belongs to the current persistence context, has managed identity | Yes, according to mapping and transaction |
| **Detached** | Object was once managed or represents an existing entity, but is no longer attached to the current context | No |
| **Removed** | Managed entity marked for deletion via `remove`, awaiting synchronization to the database | Not in the normal update sense; it will be deleted |

An overview diagram:

```mermaid
flowchart TD
    A[New / transient] -->|persist| B[Managed]
    A -->|merge: creates managed copy| B
    B -->|detach / clear / close| C[Detached]
    B -->|remove| D[Removed]
    C -->|merge: copies state| B
    B -->|flush / commit| E[Database synchronized]
    D -->|flush / commit| F[DELETE when appropriate]
    C -.->|field changes not auto-saved| C
```

The diagram depicts typical paths. There are special cases such as `merge` with a removed entity, rollback, cascades, and a context already managing an object with the same ID. Do not interpret every arrow as returning the same Java instance.

### Managed Does Not Mean "Committed"

```java
entityManager.persist(product);
```

After `persist`, `product` is usually managed. Yet the database row may not be `INSERT`ed until flush; even after SQL runs, the transaction can still roll back.

Similarly, `merge` returning a managed object **does not mean the database has already been updated**. The provider normally performs dirty checking and sends SQL at flush or according to the persistence strategy.

## 2. How Does Detached Happen?

Detached typically occurs when:

- The `EntityManager` or persistence context that previously managed the entity has **closed**.
- The application calls `entityManager.detach(entity)`.
- The application calls `entityManager.clear()`, causing managed entities in the context to become detached.
- The entity is passed across a boundary where the old persistence context no longer exists: e.g., returned from a service after the context actually ended, kept in another session, sent to another process, or deserialized.
- After certain transaction rollback scenarios, the context is no longer suitable to keep using as before; management details also depend on the framework.

Example of calling `detach` explicitly:

```java
Product product = entityManager.find(Product.class, 10L);

System.out.println(entityManager.contains(product)); // true

entityManager.detach(product);

System.out.println(entityManager.contains(product)); // false

product.rename("Changed after detach");
// Does not automatically generate an UPDATE just because a detached product's field changed.
```

`contains()` answers whether the **passed instance** is currently managed by the current `EntityManager`. It does not check whether the row still exists in the database and does not assert that the object holds the latest attributes.

### A Java Object with an ID Is Not Automatically Managed

```java
Product product = new Product();
product.setId(10L); // Illustrative example; do not expose ID setters arbitrarily.
```

Even with an ID value, this object does not automatically become managed in a persistence context. Manually assigning an ID, constructing a DTO from JSON, or copying an object is not a JPA `find` or `merge` operation. How the provider treats a new/detached object with an ID depends on the ID strategy and mapping rules; therefore, distinguish **data identity** from **lifecycle state**.

## 3. Running Example Entity: Product

This lesson uses an entity with an ID, price, name, and version column:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    @Column(name = "name", nullable = false, length = 150)
    private String name;

    @Column(name = "price", nullable = false, precision = 19, scale = 2)
    private BigDecimal price;

    protected Product() {}

    public Product(String name, BigDecimal price) {
        rename(name);
        changePrice(price);
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }

    public void rename(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Product name required");
        }
        this.name = value;
    }

    public void changePrice(BigDecimal value) {
        Objects.requireNonNull(value);
        if (value.signum() < 0) {
            throw new IllegalArgumentException("Price must be nonnegative");
        }
        this.price = value;
    }
}
```

Illustrative DDL for PostgreSQL:

```sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT NOT NULL,
    name VARCHAR(150) NOT NULL,
    price NUMERIC(19, 2) NOT NULL
);
```

`@Version` will be used to detect certain concurrent update conflicts, important when detached objects can hold stale data.

## 4. Basic Scenario: Read in Context A, Edit Detached, Merge in Context B

Suppose `Product#10` exists. Read `Product` using the first `EntityManager`, close the context, edit in Java, then use a second `EntityManager` to merge:

```java
// Context A
EntityManager em1 = emf.createEntityManager();

Product detached;
try {
    detached = em1.find(Product.class, 10L);
    if (detached == null) {
        throw new IllegalArgumentException("Product not found");
    }
} finally {
    em1.close();
}

// em1 is closed; this product is no longer managed in em1.
detached.rename("Mechanical Keyboard");

// Context B
EntityManager em2 = emf.createEntityManager();
EntityTransaction tx = em2.getTransaction();

try {
    tx.begin();

    Product managed = em2.merge(detached);

    managed.changePrice(new BigDecimal("990000.00"));

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
} finally {
    em2.close();
}
```

The example uses an **application-managed EntityManager** to expose context boundaries clearly. In typical Spring applications, services use a container/framework-managed `EntityManager` and transaction rather than calling `emf.createEntityManager()` and `em.getTransaction()` directly like this.

Points to remember:

1. `detached` is a Java object read in the old context.
2. After context A closes, calling `detached.rename(...)` only mutates the in-memory object.
3. `em2.merge(detached)` copies state into a **managed Product** belonging to context B.
4. The return value `managed` is the instance that should be used from that point on.
5. Modifying `managed.price` will be dirty-checked under transaction B.
6. Commit can produce a SQL UPDATE. If an optimistic-locking conflict or constraint error occurs, commit can fail.

### Two References Are Not Necessarily the Same Object

```java
Product managed = em2.merge(detached);

System.out.println(detached == managed); // Usually false in this example.
System.out.println(em2.contains(detached)); // false
System.out.println(em2.contains(managed));  // true
```

In the scenario with `detached` from context A and a new context B, the difference is the main point. Conversely, when calling merge on an already-managed instance in the current context, the provider can return that same instance; **do not infer that merge must always create a new object**.

## 5. The Merge Mechanism Viewed from the Persistence Context

You can visualize merging a detached object as follows:

```text
Object outside context B
  detached Product(id=10, name="Mechanical Keyboard", price=500000, version=3)
           |
           | entityManager.merge(detached)
           v
Persistence Context B
  managed Product(id=10, name="Mechanical Keyboard", price=500000, version=3)
           |
           | flush/commit per transaction and version rules
           v
Database products
```

JPA may:

- Look up a managed instance with the same entity identity in the current context.
- If none exists, create/obtain a corresponding managed representation, potentially reading the database.
- Copy appropriate persistent state from source to target.
- Process cascade MERGE for correspondingly configured associations.
- Synchronize the managed instance's state to the database at flush/commit if there are changes to write.

Sequence diagram:

```mermaid
sequenceDiagram
    participant App as Application
    participant Det as Detached Product
    participant PC as Persistence Context B
    participant DB as Database
    App->>Det: rename("Mechanical Keyboard")
    App->>PC: merge(detached)
    PC->>DB: May SELECT Product#10 if needed
    DB-->>PC: Current state and version
    Note over PC: Copy persistent state from detached to managed
    PC-->>App: managed Product
    App->>PC: managed.changePrice(...)
    App->>PC: flush / commit
    PC->>DB: UPDATE when needed, with version check
    DB-->>PC: Success or error
```

Do not treat the diagram as a guarantee that `merge()` always emits exactly one `SELECT` or definitely one `UPDATE`. SQL count is affected by the identity map, cache, version, mappings, callbacks, and provider.

### Merge Does Not "Reattach" the Source Object

A misconception:

```java
em.merge(detached);

detached.rename("Name changed after merge");
// Flawed reasoning: thinking detached is now managed.
```

Whereas the right approach is:

```java
Product managed = em.merge(detached);

managed.rename("Name changed after merge");
```

A clearer example:

```java
Product managed = em.merge(detached);

// These two Java calls target different objects.
detached.rename("Name only on detached");
managed.rename("Name tracked by current context");
```

If the transaction only flushes changes from the managed entity, there is no reason for it to automatically take the latest edit from `detached` and overwrite `managed`, unless the application calls merge again or explicitly copies state.

## 6. How Does `merge()` Differ from `persist()`?

| Question | `persist(entity)` | `merge(entity)` |
|---|---|---|
| Primary purpose | Make a new entity managed for insert | Copy state from a new/detached entity into a managed representation |
| Passed-in object | Becomes managed in valid persist cases | Not guaranteed to become managed; use returned instance |
| Return value | `void` | Managed entity instance |
| Typical usage | Creating a new entity | Applying detached state or an appropriate new case |
| If already managed | Usually no further change needed; cascade persist may apply | Not needed to save field changes; merge may cascade |
| If entity is detached | `persist` can error or be rejected | `merge` is the API for copying detached state |
| SQL | Typically INSERT for a new entity | May SELECT then UPDATE or INSERT, depending on source state |
| Cascade | `CascadeType.PERSIST` | `CascadeType.MERGE` |

**You cannot say `merge` is only for UPDATE.** When passing a new entity to merge, JPA can create a new managed copy and perform an INSERT in the database at flush. Yet that does not make `merge` the optimal default for every entity creation.

### Passing a New Entity into `merge()`

```java
Product newProduct = new Product(
    "Wireless Mouse",
    new BigDecimal("250000.00")
);

Product managed = em.merge(newProduct);

// newProduct does not necessarily become managed.
System.out.println(em.contains(managed)); // true
```

The result can be that the new entity is inserted at flush, and the managed copy receives the generated ID. For simple creation use cases, `em.persist(newProduct)` is usually easier to understand.

### Passing a Detached Entity into `persist()`

```java
Product detached = ...; // Previously saved, has ID
em.persist(detached);   // Not a standard reattach operation.
```

JPA/the provider can reject this with errors such as `EntityExistsException` or provider-specific exceptions; detection may occur at persist, flush, or commit. Do not use `persist` to "update an object that already has an ID".

## 7. `merge()` Is Not Like Hibernate `Session.update()`

In older Hibernate code, you may encounter:

```java
session.update(detached);
```

Native Hibernate APIs have historical reattachment semantics distinct from JPA's `EntityManager.merge()`. Do not treat the two commands as aliases:

- JPA `merge` **copies state and returns a managed instance**.
- Hibernate `update` (where versions still support it) is a native API with its own semantics and preconditions, which may attempt to reassociate the source object.
- Modern Hibernate versions have changed/deprecated several older reattachment APIs; read the documentation for your specific version before choosing.

In portable JPA applications, writing code around `EntityManager.merge()` semantics and using the return value is the more durable habit.

## 8. SQL Emission Timing: Merge Does Not Mean Immediate UPDATE

Consider:

```java
Product managed = em.merge(detached);
```

Possible scenarios:

1. An entity with the same ID is already managed in the context; the provider uses it as the copy target.
2. The entity is not yet managed; the provider may read existing data to get a managed instance and compare versions.
3. Second-level cache may reduce the need for a SELECT in some cases.
4. Source state equals current state; the provider may not need an UPDATE, depending on dirty tracking and configuration.
5. The provider may detect an optimistic-lock conflict at merge, flush, or commit.
6. For a new entity, an INSERT may occur instead of an UPDATE.

Illustrative SQL for an existing `Product`:

```sql
SELECT id, name, price, version
FROM products
WHERE id = 10;

UPDATE products
SET name = ?, price = ?, version = ?
WHERE id = ? AND version = ?;
```

This is **illustrative SQL**, not a guarantee of statement count or order across all providers. A provider may update a different set of columns, defer SQL, or optimize when nothing changed.

### `flush()` vs. `commit()`

```java
Product managed = em.merge(detached);

em.flush(); // Synchronizes pending changes to the database.
```

`flush()` does not automatically commit the transaction. The database can still roll back if the transaction does not succeed. `merge` also does not automatically open a new transaction; normal applications require a transaction wrapping write operations.

## 9. Merge When an Entity with the Same ID Is Already Managed in Context

Suppose within the same transaction:

```java
Product managed = em.find(Product.class, 10L);

// Another detached object representing the same Product#10.
Product detached = ...;

Product result = em.merge(detached);
```

In this situation, the persistence context already has managed `Product#10`. JPA can copy the detached state **into the existing managed instance**. Therefore:

- Do not expect the provider to create two managed instances with the same entity identity.
- Operation order matters: merging stale state can **overwrite unflushed changes** already present on the managed entity.
- The merge result is the managed instance; continue working on `result`/`managed` under an explicit policy.

Example:

```java
Product managed = em.find(Product.class, 10L);
managed.rename("Name edited in transaction");

Product staleDetached = ...; // Has old name from an earlier screen.
em.merge(staleDetached);

// The old name may be copied over managed.name.
// Do not merge a stale snapshot just because a DTO/entity object exists.
```

This is why you should not unconditionally merge an entire entity from a request in every update flow.

## 10. "Updating Managed" Usually Does Not Need Merge

If an entity is already tracked:

```java
@Transactional
public void updatePrice(Long productId, BigDecimal newPrice) {
    Product product = em.find(Product.class, productId);

    if (product == null) {
        throw new IllegalArgumentException("Product not found");
    }

    product.changePrice(newPrice);
    // em.merge(product) is not required.
}
```

Provider dirty checking detects changes on the managed entity at flush. Calling `merge(product)` merely to "force an update" is usually redundant and can mislead beginners about the JPA lifecycle.

### Dirty Checking Mechanism

```mermaid
flowchart LR
    A[find Product] --> B[Managed in context]
    B --> C[product.changePrice]
    C --> D[Flush / commit]
    D --> E[Provider compares state and emits UPDATE if needed]
```

A managed entity is already the data source tracked by the persistence context. `merge` is needed when the update source is an object **not managed in the current context**, or when an API/framework intentionally uses merge semantics.

## 11. Web Scenario: Entity Detached Between Two HTTP Requests

A common flow:

```text
GET /products/10
    |
    v
Transaction A: load Product#10
    |
    v
Context ends, client holds information
    |
    v
User changes price in UI
    |
    v
PUT /products/10
    |
    v
Transaction B: update Product#10
```

If the client sends back an entity-like JSON:

```json
{
  "id": 10,
  "name": "Mechanical Keyboard",
  "price": 990000,
  "version": 3
}
```

and the server deserializes it straight into `Product` and calls `merge`, it can apply a stale snapshot to the database. Fields omitted from the request may carry `null` or Java default values, thereby **overwriting current data**.

Usually, use a DTO/command with an explicit update API:

```java
public record ChangePriceRequest(
    BigDecimal price,
    Long expectedVersion
) {}
```

In the service:

```java
@Transactional
public void changePrice(
        Long productId, ChangePriceRequest request) {

    Product product = em.find(Product.class, productId);

    if (product == null) {
        throw new IllegalArgumentException("Product not found");
    }

    if (!Objects.equals(product.getVersion(), request.expectedVersion())) {
        throw new IllegalStateException("Product was changed");
    }

    product.changePrice(request.price());
}
```

This example performs an application-level version check to illustrate a precondition; it **does not replace** the provider's optimistic lock check at flush/commit. With concurrent transactions, `@Version` and provider version update conditions are still required.

Benefits of "load managed then apply command":

- Only modifies business fields actually permitted to change.
- Does not accidentally overwrite name, status, or relationships outside the request scope.
- Easy to check permissions and business invariants.
- No need to accept and merge a large detached object graph.
- Operations already occur inside a managed context so dirty checking works naturally.

`merge` remains useful in some architectures handling detached graphs, but it is not the safest default for every HTTP update.

## 12. "Missing Field" in a DTO vs. "Unfetched Lazy Field" in a Detached Entity

This is a critical distinction when merging.

**Case A: the provider loaded an entity, yet a LAZY attribute has not been fetched.**

Under JPA semantics, the provider must not merge fields marked LAZY that have not been fetched. This prevents an "unloaded" state from being treated as null data to write to the database.

**Case B: the application manually constructs an object carrying an ID and only sets a few fields.**

```java
Product incomplete = new Product();
incomplete.setId(10L);
incomplete.setName("Updated Name");
// price is null because app did not set it, not because JPA knows it is unfetched.
em.merge(incomplete);
```

This is pseudocode assuming appropriate setters exist; constructing partial entities like this is not recommended.

A `price = null` field from deserialization or manual construction **is not the same concept** as a LAZY attribute that the provider knows is unfetched. Merging a partial object can copy null state and lead to wrong updates or constraint violations.

Therefore, do not assume "omitting a field causes merge to keep the old field". For PATCH, load the managed entity and apply only fields present in the command, or use an explicit patch mechanism.

## 13. Merge Can Emit SELECT Queries

Why does merge sometimes need to read the current row?

```java
Product managed = em.merge(detached);
```

The provider may need a managed target for the same ID, a snapshot, or version information. If the context does not already manage the entity, it may look it up in the database:

```sql
SELECT id, name, price, version
FROM products
WHERE id = ?;
```

Do not conclude every merge executes a SELECT, however. If the target is already managed or satisfied by a cache, SQL may differ. Some providers also have optimizations or specific behavior for version/new IDs.

Conversely, do not assume `merge` is "faster than `find() + update`" just because it looks like one line of code. Actual cost depends on data loaded, cascade graph, dirty checking, statement count, and transaction.

When performance matters, measure SQL on the specific use case instead of using Java line count as a metric.

## 14. Cascade MERGE: Copying State to Related Entities

Suppose an order has multiple lines. In JPA:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE}
)
private List<OrderLine> lines = new ArrayList<>();
```

With `CascadeType.MERGE`, when merging `PurchaseOrder`, the merge operation can propagate to child entities participating in the relationship according to the mapping and JPA rules.

Distinguish:

- `CascadeType.PERSIST` applies during persist; **does not automatically substitute for `MERGE`**.
- `CascadeType.MERGE` applies during merge; **does not by default mean deleting children**.
- `CascadeType.ALL` includes PERSIST, MERGE, REMOVE, REFRESH, DETACH; using ALL requires understanding remove and detach effects too.
- Cascade is a choice about **entity lifecycle**, not synonymous with the foreign key owning side.
- Even though cascade MERGE is declared on the `@OneToMany(mappedBy = "order")` collection, the FK is still typically governed by `OrderLine.order` on the `@ManyToOne` side.

### Example Bidirectional Structure

```java
// PurchaseOrder.java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = {CascadeType.PERSIST, CascadeType.MERGE}
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public void addLine(OrderLine line) {
        lines.add(line);
        line.assignOrder(this);
    }
}
```

```java
// OrderLine.java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    void assignOrder(PurchaseOrder order) {
        this.order = order;
    }

    public void changeQuantity(int quantity) {
        if (quantity <= 0) throw new IllegalArgumentException();
        this.quantity = quantity;
    }
}
```

These code blocks focus on the mapping, omitting imports, constructors/getters, and unrelated fields. In real usage, provide complete valid classes and keep bidirectional collections synchronized when removing/moving lines as well.

If a detached `PurchaseOrder` has a graph with multiple detached `OrderLine` instances and the mapping has cascade MERGE, the provider can copy state from related lines to managed instances. This is convenient, yet increases update scope and the risk of bringing stale data into a new transaction.

## 15. Do Not Unconditionally Enable Cascade MERGE from Child to Shared Parent

In the order line example:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "product_id")
private Product product;
```

An `OrderLine` references a shared `Product`. If you declare:

```java
@ManyToOne(cascade = CascadeType.ALL)
private Product product;
```

when merging an order line, cascade can pull in a detached `Product` in the graph. If `Product` holds stale state like name/price, the application can accidentally overwrite product information just by updating line quantity.

Similarly, `CascadeType.REMOVE` on many-to-one can attempt to delete a shared `Product`/`Department`/`Customer` when deleting a child: usually a business error.

**Only cascade merge when the parent truly owns the lifecycle or copying the target's state is an intended part of the operation.** For shared entities, usually assign references/managed targets by ID and update each entity through its own service.

## 16. Detached Graphs and Collections: Risk of Replacing the Entire List

Suppose a request only wants to modify the quantity of one line, yet deserializes into:

```java
PurchaseOrder detached = new PurchaseOrder();
detached.setId(orderId);
detached.setLines(List.of(oneChangedLine));
em.merge(detached);
```

This is pseudocode illustrating an anti-pattern, not an API to copy verbatim.

Risks:

1. The detached object graph only holds **one line**, not necessarily representing the full collection.
2. If the mapping/provider treats this collection as the complete new state, other lines may be disassociated or treated as orphans.
3. If `orphanRemoval = true`, missing lines in the collection can trigger unintended DELETEs.
4. Child entities carry IDs yet are separate instances from managed ones; deep merge can overwrite fields.
5. If bidirectional collections fail to update `child.order`, null FKs or inconsistent state may result.

A usually safer way to edit a single line:

```java
@Transactional
public void changeLineQuantity(
        Long orderId, Long lineId, int quantity) {

    PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    OrderLine line = order.getLines().stream()
        .filter(item -> lineId.equals(item.getId()))
        .findFirst()
        .orElseThrow(() ->
            new IllegalArgumentException("Line not found in order")
        );

    line.changeQuantity(quantity);
}
```

The example assumes `PurchaseOrder.getLines()` and `OrderLine.getId()` exist, and the service has verified access permissions. In practice, if the collection is very large, query the line directly by both `orderId` and `lineId` instead of loading the entire collection.

**There is no need to merge an entire aggregate just to update one property of one child entity.**

## 17. `orphanRemoval = true` and Merge Require Extra Caution

Mapping:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

Represents a strong lifecycle policy: an `OrderLine` removed from the owning relationship can be deleted from the database. If a detached graph lacks the collection or the application replaces contents as if doing a full replacement unintentionally, merge can cause data deletion.

Distinguish:

- **Collection genuinely unfetched by the provider (LAZY-unfetched)**: JPA has a rule against merging unfetched state.
- **Collection loaded and elements intentionally removed**: represents a change that can be synchronized.
- **Collection newly constructed by the application containing only a few request elements**: not necessarily a full snapshot; however, the ORM does not know the PATCH semantics the application intended.
- **Collection whose wrapper reference was replaced** on a managed entity: can cause Hibernate-specific errors regarding orphan collections.

If you want to replace all lines, define a clear PUT/replace API:

1. Which line IDs are kept?
2. Which line IDs are removed?
3. Which lines are new?
4. Can lines move between orders?
5. Are version, edit permissions, or ordering required?
6. Does orphan removal match the intended deletion semantics?

With orphan removal, a usually predictable approach is **loading the managed aggregate and reconciling by ID** via add/remove/update helpers, rather than merging a detached graph constructed from JSON.

## 18. Unloaded LAZY Associations: How Does Merge Handle Them?

Suppose a `Product` has a LAZY relation:

```java
@OneToMany(mappedBy = "product", fetch = FetchType.LAZY)
private List<ProductImage> images = new ArrayList<>();
```

When the entity is loaded and the context closes before `images` is fetched, the provider can keep it in an **unfetched** state. Under JPA rules, fields marked LAZY that are **not yet fetched** must not be merged by the provider as if they were new values.

However, note two caveats:

- If code accessed or initialized the collection before detaching, during merge the provider may see that collection as **fetched state** and consider copying it.
- If the application itself constructs `new Product(...)` with `images = new ArrayList<>()`, that is a **Java-created** empty collection, not necessarily an ORM-marked LAZY-unfetched collection. Merging may treat that empty collection as meaning unlink associations, depending on mapping.

Do not write logic assuming that "every null field or empty collection in a detached graph is ignored". The special rule for **unfetched lazy state** is not a general-purpose patch mechanism.

## 19. Optimistic Locking with `@Version` When Merging Stale Data

Detached entities can live a long time: rendered on a form, edited over several minutes, then submitted back. Meanwhile, another user may update the same `Product`.

Example:

```text
Time T0: Product#10, price=100, version=5

User A reads → detached A (version=5)
User B reads → detached B (version=5)

User B changes price=120, commits → version=6
User A merges detached A (price=110, version=5)
```

If `Product` has `@Version`, the provider checks the version and can throw `OptimisticLockException` upon detecting stale detached state, at merge, flush, or commit depending on the mechanism.

Illustrative update SQL:

```sql
UPDATE products
SET price = 110, version = 6
WHERE id = 10 AND version = 5;
```

If the existing row is already at version 6, the `version = 5` condition does not match and the provider can detect a conflict.

### Key Points About Version

- `@Version` is the standard optimistic locking mechanism for versioned entities.
- Do not manually edit the version to "get past" a conflict.
- Do not treat a successful merge call before flush as proof there is no conflict.
- With some providers, version checks can occur late; handle exceptions at the transaction boundary.
- Without a version, merging stale state can cause lost updates depending on isolation and update logic.
- Do not treat a detached object after rollback as if it were synchronized with the database.

### One Way to Handle Conflicts

At the API layer, you can return HTTP 409 Conflict or an appropriate precondition response, asking the client to fetch fresh data and decide how to resolve. Do not automatically retry an old snapshot endlessly, because retrying may keep overwriting someone else's data.

## 20. Merge Does Not Guarantee the Entity ID Still Exists

A detached `Product` has ID 10, yet the row may have been deleted after the old context closed.

```java
Product managed = em.merge(detached);
```

Do not assume `merge` will always update `Product#10` cleanly. Depending on ID generation, version, provider, and mapping, the missing row may raise an error, or the provider may treat the object as a new/insert case. With `@Version` and generated IDs, providers usually have additional cues to recognize a deleted detached instance; error reporting and timing still depend on implementation.

This matters because **merge is not an "UPDATE WHERE id = X, else 404" SQL contract**. If an API requires the row to exist before editing, design existence/version checks and appropriate transactions, or use an explicit conditional update operation.

Do not use merge as a universal `upsert` when business rules must forbid "resurrecting" a deleted record.

## 21. Merging an Entity Already in the Removed State

An entity marked removed in the same context:

```java
Product product = em.find(Product.class, 10L);
em.remove(product);
```

It is in the removed state, awaiting DELETE at flush.

Under JPA rules, calling `merge` on a removed entity is not a way to "undelete"; it can result in `IllegalArgumentException`. Do not use:

```java
em.remove(product);
em.merge(product); // Not a valid restore operation.
```

to recover the object.

If business logic needs to undo a deletion decision, define state management within the transaction before flush, or use an explicit **soft delete / restore** mechanism if data needs to persist long-term. Do not mix removed-state logic with detached-state logic.

## 22. Cascade MERGE When Source and Target Are Different Objects

Suppose a detached aggregate:

```text
Detached PurchaseOrder(id=100)
  ├── detached OrderLine(id=201)
  └── detached OrderLine(id=202)
```

In the new persistence context there may be:

```text
Managed PurchaseOrder(id=100)
  ├── managed OrderLine(id=201)
  └── managed OrderLine(id=202)
```

When `em.merge(detachedOrder)` runs with appropriate cascade MERGE, the provider can copy each detached child's state onto the managed child with the same ID.

**Do not treat the source child object and the target managed child as the same Java reference.**

That explains why:

```java
PurchaseOrder managedOrder = em.merge(detachedOrder);

detachedOrder.getLines().get(0).changeQuantity(5);
// This change is on the detached object, not automatically synchronized.
```

To continue making changes in the current transaction, use `managedOrder` or query the appropriate managed child. Do not rely on index positions matching between the two collections in real examples: ordering can vary by mapping.

### Cascade and Identity Map

If a child with the same ID appears in multiple branches of a detached object graph, the provider must resolve identity and merge the graph per its semantics. Certain cases where an object graph contains **multiple distinct detached copies of the same entity ID** can even cause exceptions or order-dependent overwrite policies in providers, notably Hibernate entity-copy handling.

Avoid constructing graphs where multiple conflicting source objects represent the same row. Better to use DTOs/commands with unique IDs and load each managed entity once inside the transaction.

## 23. Cascade MERGE with `@ManyToOne` Relationships

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "category_id")
private Category category;
```

Without cascade MERGE declared on this relationship, merging a detached `Product` does not require "merging all Category state" just because `Product` references `Category`. The provider must still maintain the association mapping so `Product` points to the right identity, yet **does not need to overwrite `Category.name`** from a detached `Category` object sitting in the graph.

If the business action only wants to change a Product's category by ID:

```java
@Transactional
public void changeCategory(Long productId, Long categoryId) {
    Product product = em.find(Product.class, productId);
    Category category = em.getReference(Category.class, categoryId);

    product.changeCategory(category);
}
```

The snippet assumes `Product` has a `changeCategory` method and corresponding association mapping. `getReference` expresses the intent to link by ID without necessarily reading the entire `Category`; however, it does not validate that `Category` exists. Database FKs must protect data and the service must check permissions/business rules if needed.

This method is usually cleaner than merging a detached `Product` carrying a manually constructed or stale `Category` object.

## 24. What Happens to a Detached Association Without Cascade MERGE?

For a detached `Product` referencing an existing `Category`, when merging `Product`, the provider can establish the managed association/reference for the target entity by identifier; **it does not necessarily merge `Category`'s state** if cascade MERGE is absent.

The difference:

- **Copying the link**: the managed `Product` needs the right association to `Category` by identity.
- **Merging Category state**: writing `Category.name`, `description`, `status`, etc., is a separate action that should only happen when truly allowed.

Do not interpret `cascade = MERGE` as a requirement for every FK. On a many-to-one to a shared entity, omitting cascade usually prevents out-of-scope updates.

If the target is a transient/new entity not yet persisted, merely having a reference without a database row is not enough to satisfy the FK. Persist the target according to lifecycle rules or configure an appropriate cascade if the domain genuinely owns creating the target.

## 25. `EntityManager.detach()` and `clear()` Have Different Effects

Two APIs:

```java
em.detach(product);
```

and:

```java
em.clear();
```

both cause entities to leave the persistence context, yet their scopes differ:

- `detach(product)`: detaches only that entity; propagates cascade DETACH to associations if configured.
- `clear()`: detaches all managed entities from the current persistence context.

Example:

```java
Product a = em.find(Product.class, 10L);
Product b = em.find(Product.class, 11L);

em.detach(a);

System.out.println(em.contains(a)); // false
System.out.println(em.contains(b)); // true

em.clear();

System.out.println(em.contains(b)); // false
```

A common mistake is calling `clear()` before flush without realizing pending changes can be discarded unsynchronized. If there are changes that must be written before clearing in batch processing, explicitly manage `flush`/transactions by design. `clear()` is not a substitute for commit.

After detach/clear, to save changes, use a new managed instance and an appropriate merge/apply-command approach.

## 26. `refresh()` Is Not the Reverse of Merge

There are two different data directions.

**`merge(detached)`**: copies persistent state **from the source object** into a managed instance; can then flush to the database.

**`refresh(managed)`**: requests reloading database state **into the managed entity**, potentially overwriting unflushed changes on that entity.

Example:

```java
Product managed = em.find(Product.class, 10L);
managed.rename("Name being edited");

em.refresh(managed);
// Name on managed is refreshed from the appropriate database state.
```

Do not use `refresh(detached)` as a normal detached reattach operation. `refresh` requires an entity in an appropriate state for the context, not an API to import changes from a detached source.

### Data Direction Comparison

```text
merge:
  Detached state  ──────────> Managed state ──flush──> Database

refresh:
  Database state  ──────────> Managed state
```

## 27. Verifying State: `contains()` and the Returned Copy

For a detached object:

```java
Product detached = ...;
Product managed = em.merge(detached);
```

We can observe:

```java
boolean a = em.contains(detached);
boolean b = em.contains(managed);
```

When `detached` genuinely comes from another context, the typical result is:

```text
a = false
b = true
```

`contains` only answers **whether this entity instance is managed in the current context**. It does not guarantee the latest row exists in the database and does not confirm the transaction committed.

If `merge` throws an exception, there is no managed return value to rely on. If the context closes afterward, `managed` can also become detached relative to the old context. State is a relationship between an object and a persistence context **at a point in time**, not a permanent label stamped on the object.

## 28. Spring Data JPA `save()` and Merge

In Spring Data JPA, many repositories provide:

```java
public interface ProductRepository
        extends JpaRepository<Product, Long> {}
```

When calling:

```java
Product result = productRepository.save(product);
```

Spring Data JPA can decide whether to use `EntityManager.persist` or `EntityManager.merge` based on its new-entity detection mechanism (such as version, ID, `Persistable`, or entity information depending on configuration).

Therefore:

- **Do not assume `save()` is always an INSERT.**
- **Do not assume `save()` is always an UPDATE.**
- When `save()` uses merge, the returned object is the managed representation per merge semantics inside the transaction.
- When needing further edits, use **the return value of `save()`** if the application intends to work with the merge result.

Example:

```java
@Transactional
public Product updateDetached(Product detached) {
    Product managed = repository.save(detached);

    managed.rename("Additional Name");
    return managed;
}
```

However, returning an entity out of a transaction does not mean the outer caller continues to have a managed instance. Once the transaction/persistence context ends, the managed object can become detached to the caller.

In standard CRUD services, loading managed and calling domain methods is usually easy to reason about:

```java
@Transactional
public void changeName(Long id, String name) {
    Product product = repository.findById(id)
        .orElseThrow(() -> new IllegalArgumentException("Not found"));
    product.rename(name);
}
```

A managed entity in a transaction has dirty checking; depending on repository design, there is no need to call `save` a second time just to record field changes.

## 29. Client Data: Avoid Mass Assignment When Merging

A DTO from an HTTP request differs from a fully controlled JPA entity.

Example request:

```json
{
  "id": 10,
  "name": "Mechanical Keyboard",
  "price": 990000,
  "isAdminApproved": true,
  "ownerId": 999
}
```

If the application maps every field onto an entity and calls `merge`, the client can modify unauthorized attributes: owner, approval status, internal price, or sensitive relationships.

Therefore, do not let client payloads directly determine the entire persistent state. Instead:

1. Define a command/DTO containing only fields permitted to edit.
2. Authenticate the user/permissions against the target entity.
3. Load the managed instance by ID inside a transaction.
4. Apply permitted fields via business methods.
5. Verify constraints and version.
6. Let the database enforce NOT NULL, FK, UNIQUE, and other constraints.

Merging detached graphs can make sense internally within a controlled system, yet at API boundaries it should not substitute for authorization and input validation.

## 30. Partial Updates: PATCH Should Not Be Modeled by "Merging a Partial Entity"

Suppose `Product` currently has:

```text
id = 10
name = "Keyboard A"
price = 500000
category = "Peripheral"
version = 3
```

The client only wants:

```json
{ "price": 550000 }
```

If deserialized into a new `Product` and merged, fields `name`/`category` omitted from JSON may be null (or unassigned objects), causing overwrites.

An appropriate command:

```java
public record ChangeProductPriceCommand(BigDecimal price) {}

@Transactional
public void applyPricePatch(Long productId, ChangeProductPriceCommand cmd) {
    Product managed = em.find(Product.class, productId);
    if (managed == null) {
        throw new IllegalArgumentException("Product not found");
    }

    managed.changePrice(cmd.price());
}
```

If the API needs to distinguish "field omitted" from "null sent to clear field", use a DTO/patch format that represents both cases explicitly, such as JSON Merge Patch/JSON Patch or a value wrapper indicating field presence. Do not use an entity object with ambiguous null fields as a PATCH contract.

## 31. Merge and Concurrent Update Conflicts on Child Collections

Suppose two users edit the same order:

- T1 deletes `OrderLine#5`.
- T2 holds an old detached `PurchaseOrder` graph that still contains `OrderLine#5`.
- T2 calls merge on that graph after T1 has committed.

You cannot assume the provider will "smartly merge" every change into a business-correct outcome. Version conflicts, missing entity errors, insert/update attempts, or other behaviors can occur depending on mapping and provider.

Therefore:

- For aggregates with multiple elements, consider versioning and clear update boundaries.
- For editing a single line, identify the line and update that specific line.
- For replacing a collection, define semantics explicitly, validate thoroughly, and control versions.
- Do not treat an old detached list as the absolute source of truth when others edit concurrently.
- Carefully review cascade MERGE, `orphanRemoval`, FKs, unique constraints, and delete rules.

A helper can update a managed collection by ID:

```java
public void updateQuantity(Long lineId, int newQuantity) {
    OrderLine target = lines.stream()
        .filter(line -> lineId.equals(line.getId()))
        .findFirst()
        .orElseThrow(() ->
            new IllegalArgumentException("Order line not found")
        );

    target.changeQuantity(newQuantity);
}
```

The snippet assumes `lines` is a collection belonging to a managed order and required getters exist.

## 32. When Is Merging a Detached Aggregate a Reasonable Choice?

Some applications have "long conversation" workflows or data synchronization between internal modules:

1. Load an aggregate.
2. Detach it from the context because processing should not hold a transaction/database connection open for long.
3. Perform business edits on the fully loaded graph.
4. Open a new context and merge the entire aggregate to save.

This pattern can make sense when:

- The graph is managed by trusted internal code.
- Associations needing merge have intentional cascade configurations.
- Needed lazy attributes were fetched before detaching.
- An appropriate optimistic locking strategy is in place.
- Collections have clear replacement semantics.
- No conflicting source objects share the same identity.
- The return value of merge is used properly.
- SELECT/UPDATE/cascade costs are understood.

Example:

```java
@Transactional
public void importDetachedAggregate(PurchaseOrder detachedOrder) {
    PurchaseOrder managed = em.merge(detachedOrder);

    // If further changes are needed, use managed.
    managed.recalculateTotals();
}
```

The snippet above is pseudocode; `recalculateTotals()` is a business method that must be defined and protect invariants. Do not apply this pattern mechanically to every HTTP API.

## 33. When Should Merge Be Avoided?

Merge is usually **not the first choice** if:

- The entity is already managed in the current transaction.
- The request only updates one or two fields.
- The client sends an incomplete object or attributes it is not allowed to modify.
- The graph has multiple shared entities and cascade MERGE risks overwriting them.
- A collection has orphan removal and request data is not a full snapshot.
- A very specific conditional update is needed (e.g., atomic counter increment).
- You want batch updates without per-entity lifecycle callbacks.
- You need a clear 404 distinction when a row does not exist, rather than letting the provider decide how to handle a detached object with an ID.
- You need to avoid loading a large graph or N+1 risks via cascades.

For example, when incrementing inventory quantity, reading, editing, and merging a detached `Product` can cause lost updates. Depending on business rules, a conditional update or lock may be used:

```java
int affected = em.createQuery(
    "update Inventory i set i.quantity = i.quantity + :delta " +
    "where i.id = :id"
)
.setParameter("delta", delta)
.setParameter("id", inventoryId)
.executeUpdate();
```

This is a bulk JPQL update: it **bypasses normal per-instance dirty checking and entity lifecycle**, and may not automatically update versions/managed state the way normal entity updates do. Therefore, it is not an unconditional substitute for merge; understand its persistence context, version, and cache implications.

## 34. Common Errors When Using `merge()`

| Symptom | Common Cause | Resolution |
|---|---|---|
| Called merge but further edits on old object do not save | Ignored return value, kept editing detached object | Use the managed instance returned by merge. |
| Merge changes unintended fields | Detached source is a stale snapshot or partially constructed object | Load managed entity and apply permitted fields via command. |
| Merge reports optimistic lock conflict | Detached version is older than current row | Report conflict, fetch fresh data, handle per business rules. |
| Merged yet no SQL UPDATE occurs | Equivalent state, flush not yet occurred, or transaction rolled back | Distinguish merge/flush/commit; observe actual SQL appropriately. |
| Merge triggers updates on related entities | Overly broad cascade MERGE | Restrict cascades to true lifecycle ownership. |
| Calling persist on detached errors | `persist` is not the API to import detached state | Use merge properly or load managed entity. |
| Merging parent deletes children | Incomplete source collection with orphan removal | Sync managed collection by identity; clarify full replace vs. PATCH. |
| Merged source with bidirectional relation but FK unchanged | Modified inverse collection only, forgot owning side | Update both sides, especially the `@ManyToOne` field. |
| Multiple source objects with same ID cause provider error | Graph contains conflicting detached copies | Normalize graph; do not duplicate identities arbitrarily. |
| Accessing lazy relation on detached throws error | Context closed, relation unfetched | Fetch before detaching or process inside an active context. |
| Merging deleted old row produces unexpected result | Entity ID no longer exists; provider handles differently than expected | Check existence/version and do not treat merge as default upsert. |
| Calling merge on removed entity errors | Removed is not detached | Do not use merge to restore a removed entity. |
| Using JSON DTO as JPA entity | Incomplete data, mass assignment | Separate DTO, validation/authorization, managed update. |
| SQL ran yet database does not keep changes | Transaction rolled back or uncommitted | Check transaction boundaries and exceptions. |
| Assuming `repository.save` always calls update | Spring Data picks persist/merge via newness detection | Understand save semantics and use return instance. |
| Managed entity still holds old value after bulk update | Bulk JPQL bypasses persistence context | Clear/refresh or design context scope appropriately. |

## 35. Checklist to Inspect a Real Merge Case

When encountering a "data not saving" or "merge lost data" bug, check in order:

1. **What state is the source object in?** Managed, detached, or new?
2. **Which persistence context is active?** Does source belong to the current context?
3. **Are you using the object returned by merge?** Or still editing the detached source?
4. **Does a transaction exist and commit successfully?** Were there exceptions/rollbacks?
5. **Is a target with the same ID already managed in the context?** Merge can overwrite in-progress edits.
6. **Is there a version?** Is the detached version stale?
7. **Is cascade MERGE configured?** What is the scope of the merged graph?
8. **Is orphan removal enabled?** Is the source collection a full snapshot or just a PATCH?
9. **Are lazy attributes fetched?** Is there LAZY-unfetched state?
10. **Are any target entities shared?** Did cascade accidentally write to a parent/lookup entity?
11. **Was the mapping's owning side updated?** Especially bidirectional relations.
12. **Which SQL statements actually ran?** Check SELECT/UPDATE/INSERT/DELETE and constraints.
13. **Is there newer data from another transaction?** Check optimistic locking and isolation.
14. **Did the API send disallowed fields?** Check validation/authorization and DTO mapping.

These questions isolate the technical issue. The exact fix must follow business rules rather than just adding another `merge` call elsewhere.

## 36. Observing Merge Behavior with SQL Logs

In Hibernate 6/Spring Boot applications, you can enable SQL logging in development:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

Logging bind parameters may expose sensitive data, so only enable it in appropriate environments.

An observation scenario:

```java
@Transactional
public void observeMerge(Product detached) {
    Product managed = em.merge(detached);

    boolean sourceManaged = em.contains(detached);
    boolean targetManaged = em.contains(managed);

    System.out.println("source managed = " + sourceManaged);
    System.out.println("target managed = " + targetManaged);

    em.flush(); // Force pending changes to synchronize to observe SQL.
}
```

On a genuinely detached source, the typical expectation is source not managed, target managed. When reading logs, distinguish:

- SELECT to obtain the managed target or data supporting merge.
- UPDATE because state changed.
- No UPDATE when state is equivalent or no change needs writing.
- INSERT if the source is treated as new per provider/JPA semantics.
- DELETE related to orphan removal/cascade, if applicable.
- Exceptions due to version/constraints.

**Do not verify merge solely by printing the object after the call.** An object holding the right data in Java does not prove the transaction committed successfully.

## 37. Rules for Choosing an API by Goal

| Goal | Appropriate API/Approach |
|---|---|
| Create a new entity | `new` + `persist`, or `repository.save` with proper newness detection |
| Read entity by ID | `find` or `repository.findById` |
| Edit managed entity in transaction | Modify fields via domain methods, relying on dirty checking |
| Copy detached entity state into a new context | `merge`, **keep the return value** |
| Only need FK link to an entity by ID | `getReference`, with appropriate constraints/business checks |
| Reload state from database into managed entity | `refresh` |
| Stop tracking a managed entity | `detach` or `clear` per scope |
| Delete a managed entity | `remove`, check cascade and constraints |
| Partial PATCH from HTTP | Load managed entity, apply fields from DTO |
| Synchronize an internal versioned detached aggregate | Can merge with explicit cascade/version/collection semantics |
| Bulk updates | Can use bulk JPQL/SQL, while managing persistence context/version |
| Detect stale data | `@Version` and handling `OptimisticLockException` |

## 38. Scenario Exercises

### Scenario A: Edit Name Then Merge

```java
Product detached = ...;
detached.rename("Keyboard B");

Product managed = em.merge(detached);
managed.changePrice(new BigDecimal("850000.00"));
```

**Explanation:** Name from `detached` is copied to `managed`, price is edited on `managed`. At flush, the provider can synchronize the changed state.

### Scenario B: Edit Detached After Merge

```java
Product managed = em.merge(detached);
detached.rename("Keyboard C");
```

**Explanation:** The second edit is on the detached source. It is not automatically tracked. To save it, edit `managed` or merge again while mindful of overwrite risks.

### Scenario C: Request Only Sends Price

```json
{ "price": 850000 }
```

**Explanation:** Do not construct `Product(id, name=null, price=850000)` and merge it as a PATCH. Load the managed `Product` and call `changePrice`.

### Scenario D: Two Users Edit the Same Product

Detached A carries version 4, database currently has version 5.

**Explanation:** With `@Version`, merge/flush/commit can detect an optimistic-lock conflict. Do not silently overwrite without a resolution strategy.

### Scenario E: Order Has a New Line Collection Containing Only One Item

**Explanation:** If you only want to edit one line, do not merge an `Order` graph containing a single item as if it were the entire collection. Use a command to edit the right managed line; be especially careful when `orphanRemoval = true`.

### Scenario F: New Entity Passed to Merge

```java
Product transientProduct =
    new Product("Mouse C", new BigDecimal("150000.00"));

Product managed = em.merge(transientProduct);
```

**Explanation:** Merge can create a managed copy of a new entity and INSERT it afterward. However, `persist` usually expresses the "create new" intent more clearly.

### Scenario G: Only Have Category ID

```java
Category category = em.getReference(Category.class, categoryId);
managedProduct.changeCategory(category);
```

**Explanation:** If only assigning the relationship, using a reference by ID can be more appropriate than merging a detached `Category` graph. Database FKs/validation continue protecting validity.

## 39. Summary: Understanding Merge as Copying into a Managed Instance

The simplest way to remember:

```text
Detached object  -- merge() -->  Managed object in new context
       |                                |
       |                                +-- Dirty checking
       |                                +-- Flush/commit
       |
       +-- Remains a detached object
           Not automatically tracked after merge
```

In JPA, **merge is not "reattach the original object"** and is not "immediate UPDATE". It is an operation that **copies persistent state from a new/detached entity into a managed representation**, processes appropriate cascades, and returns the managed instance. Database writes happen per transaction/flush, subject to constraints like version and foreign keys.

When using merge, always:

- **Use the return value** if you need to edit the entity further in the transaction.
- **Do not merge partial request objects as a PATCH**.
- **Evaluate cascade MERGE and collections**, especially `orphanRemoval`.
- **Use `@Version` or an appropriate concurrency mechanism** when detached state can be stale.
- **Rely on dirty checking** when you already have a managed entity; avoid unnecessary merge calls.
- **Distinguish merge, persist, find, refresh, remove, and getReference** by goal.

Understanding the detached transition with merge properly helps prevent data loss from stale overwrites or nulls, avoid mixing up Java instances, limit unintended object-graph updates, and design clearer ORM/JPA transactions.
