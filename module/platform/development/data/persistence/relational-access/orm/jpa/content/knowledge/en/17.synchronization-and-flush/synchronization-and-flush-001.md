# Change Detection and Entity Synchronization to the Database

In the Java Persistence API (JPA), one of the biggest differences compared to writing raw JDBC is that the application **does not need to issue an `UPDATE` statement for each modified attribute**. When an entity is managed by an `EntityManager`, the JPA provider can track its state. If we modify data fields within a transaction, the provider detects the changes and synchronizes them to the database at the appropriate time.

For example:

```java
Product product = em.find(Product.class, 10L);
product.changePrice(new BigDecimal("199.00"));
// No em.update(product).
// On flush/commit, the JPA provider can generate the corresponding UPDATE statement.
```

This mechanism is commonly called **dirty checking** (detecting modified state). The step of translating pending changes in the persistence context into SQL `INSERT`, `UPDATE`, and `DELETE` statements is called **flush**. These two concepts are closely related but not identical:

- **Dirty checking:** comparing or tracking entity state to determine what has been modified.
- **Flush:** executing the process of synchronizing pending persistence operations with the database.
- **Commit:** ending and confirming a successful transaction; commit is not synonymous with a simple `flush` call.

This lesson focuses on how JPA detects changes, when SQL is sent, the relationship between flush and transactions, the impact of associations/collections, `@Version`, JPQL bulk updates, and performance considerations. The examples use the `jakarta.persistence` namespace; for older JPA 2.x versions, the corresponding package is `javax.persistence`.

## 1. Mental model: the persistence context is where entities are tracked

A **persistence context** is an environment that manages a set of entity instances. `EntityManager` provides the API to interact with the persistence context; a managed entity is bound to a specific persistence identity and is tracked by the provider within the scope of that context.

A transactional example:

```java
em.getTransaction().begin();

Product product = em.find(Product.class, 10L);
product.changePrice(new BigDecimal("199.00"));

em.getTransaction().commit();
```

We only modify a Java object; the provider handles translating the change into database operations according to mapping and transaction rules.

Overview diagram:

```mermaid
flowchart TD
    A["em.find(Product.class, 10L)"]
    B["Managed entity in the persistence context"]
    C["product.changePrice(199.00)"]
    D["Dirty checking / state tracking"]
    E["Flush: decide which SQL statements need to execute"]
    F[("Database: UPDATE products ...")]
    G["Transaction commit"]

    A --> B --> C --> D --> E --> F --> G
```

The diagram illustrates a common flow; **it does not claim that every provider must compare snapshots immediately before every SQL statement**. A provider may optimize, check changes at a different point, or use bytecode enhancement to record modified fields. SQL may also be executed earlier than commit.

### Roles to distinguish

| Component | Role |
|---|---|
| `EntityManager` | API for `persist`, `find`, `merge`, `remove`, `flush`, `clear`, `refresh`, and queries |
| Persistence context | Manages identity, lifecycle, and state of managed entities |
| JPA provider | Implements mapping, dirty checking, pending operation management, and SQL generation |
| JDBC / connection | Transport the provider typically uses to send SQL to the database |
| Database | Executes statements, PK/FK/UNIQUE/CHECK constraints, locks, and transactions |
| Transaction manager | Manages starting, committing, rolling back, and scoping transactions |

You should not view `EntityManager` as "a Java object that fires an UPDATE immediately when a setter runs". Calling a setter usually only modifies **in-memory state**; the provider decides when and how to synchronize it to the database.

## 2. Conditions for JPA to detect and synchronize changes

Code that modifies an entity is only automatically synchronized by JPA when all relevant conditions are met:

1. The entity is in the **managed** state within a persistence context.
2. The change is on mapped **persistent state**, not a `@Transient` field or local variable.
3. There is an active transaction and appropriate synchronization conditions for write SQL to execute.
4. The entity is not detached/cleared before changes are synchronized, and is not in a state or provider mode that skips changes.
5. Database constraints and locking mechanisms allow the operation to commit.

### Example: managed entity

```java
em.getTransaction().begin();

Product product = em.find(Product.class, productId); // managed
product.changeName("New name");                     // state changes

em.getTransaction().commit();                       // flush before commit
```

If `product` is actually managed and the mapping allows updating the `name` attribute, the application **does not need** to call `em.merge(product)` in this case. Calling merge on a managed entity is not the mechanism required to "save" a change.

### Example: detached entity

```java
Product product = em.find(Product.class, productId);
em.detach(product);

product.changeName("Detached change");
// No automatic SQL UPDATE for this change.
```

`detach` removes the instance from the persistence context. Afterward, the provider no longer dirty-checks this instance as a managed entity. To save the state of a detached entity, you need a workflow such as reloading a managed entity and modifying it, or deliberately calling `merge` inside a transaction.

### Non-persistent fields

```java
@Entity
public class Product {
    @Id
    private Long id;

    private String name;

    @Transient
    private String displayLabelCache;
}
```

If only `displayLabelCache` is modified, JPA does not need to update the `products` table because `@Transient` excludes this field from persistent state. Similarly, changing an internal Java-only value without a mapping does not automatically generate SQL.

## 3. Entity lifecycle and dirty checking

An entity typically goes through the following main states:

| State | Meaning | Does dirty checking automatically save changes? |
|---|---|---|
| **New / transient** | Newly created object via `new`, not yet attached to a context | No; must `persist` or cascade appropriately |
| **Managed** | Object present in a persistence context | Yes, when flushed in an appropriate transaction |
| **Detached** | Object that was once persistent/managed but is no longer managed by the context | Not automatically |
| **Removed** | Managed object marked for deletion | Flush processes the delete operation per JPA rules |

Condensed lifecycle diagram:

```mermaid
flowchart LR
    N["New"]
    M["Managed"]
    D["Detached"]
    R["Removed"]
    DB[("Database")]
    N -->|"persist"| M
    M -->|"detach / clear / close"| D
    D -->|"merge: returns managed copy"| M
    M -->|"remove"| R
    M -->|"flush INSERT/UPDATE"| DB
    R -->|"flush DELETE"| DB
```

**Note on `merge`:** The arrow in the diagram represents state being merged; the original detached Java object **does not itself become managed**. `merge` returns a managed instance (which may be an instance already existing in the context); it is the returned instance that continues to be tracked.

### Responsibility table for each API

| API | Effect on persistence context | Typical SQL effect |
|---|---|---|
| `persist(newEntity)` | Moves a new entity into managed state | Schedules `INSERT`; may generate SQL early depending on ID strategy |
| `find(Entity.class, id)` | Returns a managed entity or `null` | May `SELECT` if not already in context/cache |
| Modify field of a managed entity | Changes Java state in context | `UPDATE` may be generated on flush |
| `remove(managedEntity)` | Marks as removed | `DELETE` on flush |
| `flush()` | Synchronizes pending state with the database | May issue `INSERT`, `UPDATE`, `DELETE` |
| `clear()` | Detaches all managed entities | Not a save command; pending changes must be handled first if you want to keep them |
| `detach(entity)` | Detaches one entity | Not a save command |
| `refresh(entity)` | Reloads state from DB for a managed entity | `SELECT`; may overwrite unsaved state |
| `merge(detached)` | Copies state into a managed instance | SQL is issued according to state/flush, not necessarily immediately on merge |

Do not rely on API naming to infer immediate SQL execution. `persist` may have to generate an ID early under certain strategies, while `flush` may have nothing to update if there are no changes.

## 4. Running example: `Product` and price changes

Let's build an entity for illustration:

```java
package example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "name", nullable = false, length = 150)
    private String name;

    @Column(
        name = "unit_price",
        nullable = false,
        precision = 15,
        scale = 2
    )
    private BigDecimal unitPrice;

    @Column(name = "active", nullable = false)
    private boolean active;

    @Version
    private long version;

    @Transient
    private String formattedPriceCache;

    protected Product() {
    }

    public Product(String name, BigDecimal unitPrice) {
        changeName(name);
        changePrice(unitPrice);
        this.active = true;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public long getVersion() {
        return version;
    }

    public void changeName(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name is required");
        }
        this.name = newName;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Price cannot be negative");
        }
        this.unitPrice = newPrice;
        this.formattedPriceCache = null;
    }

    public void deactivate() {
        this.active = false;
    }
}
```

Here:

- `id` is the persistence identity.
- `name`, `unitPrice`, `active`, and `version` are mapped state.
- `formattedPriceCache` is Java-only state; `@Transient` excludes it from dirty checking according to the mapping.
- `changePrice` performs validation in a domain method, but calling this method is not an SQL statement.
- `@Version` is used to support **optimistic locking**, not to mark a read-only value.

Transactional example:

```java
EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();

    Product product = em.find(Product.class, productId);
    if (product == null) {
        throw new IllegalArgumentException("Product not found");
    }

    product.changePrice(new BigDecimal("149.90"));
    product.changeName("Updated product");

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

There is no `em.update(product)` or `em.persist(product)` call after `find`. A managed entity is already in the context and is being tracked by the provider.

## 5. How does dirty checking work?

The JPA specification requires providers to maintain and synchronize managed entity state according to defined semantics. **The implementation approach for detecting changes** can vary across providers or across configurations of the same provider.

Two common mental models for understanding dirty checking are **snapshot comparison** and **bytecode-enhanced tracking**.

### 5.1. Snapshot comparison model

When the provider loads an entity into the persistence context, it can record its initial state:

```text
Recorded snapshot:
    name      = "Basic chair"
    unitPrice = 120.00
    active    = true

Current managed Product:
    name      = "Basic chair"
    unitPrice = 149.90
    active    = true

Comparison:
    name      -> unchanged
    unitPrice -> changed
    active    -> unchanged
```

When dirty checking/flush occurs, the provider determines that the entity has persistent state changes and prepares the corresponding SQL statement.

This model explains why an application can call a normal business method and JPA still knows the state changed. No specially annotated setter is needed for each attribute.

However, real implementation details are more complex:

- A snapshot of loaded values or internal provider data structures may be used.
- The provider may know state is dirty before flush, without necessarily comparing every field every time.
- Change checking for mutable basic types, embeddables, and collections has specific rules and optimizations.
- `@Version` data may change along with an update operation for concurrency control.

**A snapshot is a useful conceptual model, not a standard API for applications to access or modify directly.**

### 5.2. Bytecode enhancement or instrumentation

Some providers, notably certain Hibernate configurations, can enhance entity bytecode to record which property was modified when a value is assigned.

Conceptual example:

```text
product.unitPrice = 149.90
        |
        v
Generated/enhanced code records that property unitPrice was modified
        |
        v
At flush, the provider processes the changes needing synchronization
```

This can reduce part of the snapshot-comparison overhead in some scenarios, but **it does not alter core JPA rules**: only managed persistent state is automatically synchronized; transactions and flush still determine when database writes occur.

You should not write code that depends on whether a setter is instrumented if the goal is portable JPA. Enhancement capabilities, inline dirty-tracking, collection optimizations, and mutable type support depend on the provider and version.

### 5.3. Modifying a value and then restoring the original value

Example:

```java
Product product = em.find(Product.class, id);
BigDecimal original = product.getUnitPrice();
product.changePrice(new BigDecimal("300.00"));
product.changePrice(original);
```

At flush, the final persistent state may equal the initial state. Snapshot-based providers can usually recognize that there is no actual net change. Providers using other tracking or dirty-checking strategies may handle this differently; you should not claim that an `UPDATE` is **guaranteed to happen** or **guaranteed not to happen** across all providers. What the application should care about is **the correct persistent state after the transaction**, not exploiting modify-and-revert to control SQL.

### 5.4. Reassigning the exact same value: does it generate SQL?

```java
product.changeName(product.getName());
```

Calling a setter does not mean the database must execute an UPDATE. Dirty checking evaluates state changes according to provider semantics. If the business logic needs an explicit audit operation indicating "an update was requested even though the value did not change", model that event separately rather than relying on calling a setter.

## 6. Mapping determines which fields are tracked

JPA has **field access** and **property access**.

### 6.1. Field access

```java
@Entity
@Access(AccessType.FIELD)
public class Product {
    @Id
    private Long id;

    private String name;

    protected Product() {}

    public void rename(String value) {
        this.name = value;
    }
}
```

With field access, the provider maps fields directly. The application does not need public setters for every attribute. Modifying a persistent field through a domain method can still be dirty-checked while the entity is managed.

### 6.2. Property access

```java
@Entity
@Access(AccessType.PROPERTY)
public class Category {
    private Long id;
    private String name;

    protected Category() {}

    @Id
    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }

    @Column(nullable = false)
    public String getName() {
        return name;
    }

    protected void setName(String name) {
        this.name = name;
    }
}
```

With property access, the provider uses persistent properties and the appropriate accessor methods. A field may exist in the class without participating in mapping if it is not identified as a persistent property. Avoid mixing annotations inconsistently between fields and getters.

### 6.3. `@Column(updatable = false)` is not the same as Java immutability

```java
@Column(name = "created_by", updatable = false)
private String createdBy;
```

`updatable = false` tells JPA that this column must not be included in mapping-driven `UPDATE` statements. It **does not make the field `final`**, does not prevent Java code from assigning a different value in RAM, and does not protect data from SQL statements outside JPA.

Similarly:

```java
@Column(name = "external_code", insertable = false)
private String externalCode;
```

`insertable = false` affects provider-generated SQL `INSERT` statements, which does not mean a read-only object across all layers. If the database generates a value via default/trigger/generated column, configure an appropriate refresh/readback strategy instead of assuming the Java field is always updated automatically after every flush.

## 7. Flush: synchronizing changes from the context to the database

`EntityManager.flush()` requests the provider to synchronize pending changes in the persistence context with the database.

Example:

```java
em.getTransaction().begin();

Product product = em.find(Product.class, 10L);
product.changePrice(new BigDecimal("149.90"));

em.flush(); // Requests synchronization SQL to be executed in the current transaction.

em.getTransaction().commit();
```

What `flush()` **can do**:

- Generate or execute `INSERT` for newly persisted entities.
- Execute `UPDATE` for managed entities with modified persistent state.
- Execute `DELETE` for entities marked as removed.
- Synchronize join tables, collection tables, foreign keys, and ordered lists.
- Execute operations required for relationships/cascades per lifecycle rules.
- Expose constraint violations, optimistic locking conflicts, or SQL errors **before commit**.

What `flush()` **does not do on its own**:

- Does not commit the transaction.
- Does not clear the entire persistence context.
- Does not detach entities from the context.
- Does not synchronize changes on detached entities that have not been merged/made managed.
- Does not make all queries see data consistently with other processes regardless of isolation level.
- Does not guarantee a 1-to-1 mapping between each Java change and a single SQL statement.

### Is flush a single `UPDATE`?

No. A single flush can send **multiple kinds of SQL** or send no statements at all if there are no changes to execute. Flush is a **synchronization step for the entire persistence context**, not a method dedicated to one entity.

```java
em.flush();
```

There is no entity argument because the provider must inspect all managed changes and related dependencies, not just "save object X".

## 8. How do flush and commit differ?

A single transaction can have multiple flushes before commit.

```text
BEGIN TRANSACTION
    |
    |-- find Product
    |-- modify unitPrice
    |-- flush() -> SQL UPDATE in transaction
    |-- modify name
    |-- flush() -> potentially another SQL UPDATE
    |
COMMIT -> confirms transaction
```

If the transaction is rolled back after flush:

```java
em.getTransaction().begin();

Product product = em.find(Product.class, id);
product.changePrice(new BigDecimal("500.00"));
em.flush();

em.getTransaction().rollback();
```

SQL was sent to the database during flush, but it **still belongs to an uncommitted transaction**. Rollback undoes the effects of operations within the transaction according to the database's transactional mechanism. Flushed changes do not mean committed changes.

### Comparison table

| Criterion | Flush | Commit |
|---|---|---|
| Purpose | Synchronize pending state to the database | Confirm and end the transaction |
| Can run multiple times in one transaction? | Yes | One commit ends that transaction |
| Can SQL be sent? | Yes | Typically forces a flush before/as part of commit when needed |
| Makes data durable after transaction? | No, can be rolled back | Yes, if commit succeeds per DB guarantees |
| Can raise constraint/lock errors? | Possibly | Possibly; some constraints are checked late |
| Starts a new transaction? | No | No; commit ends the current transaction |

### Why call flush early?

There are valid reasons:

1. Need to verify a constraint enforced by the DB before proceeding to the next step.
2. Need to synchronize pending SQL before a query that depends on the new data.
3. Need to force the provider to detect optimistic locking conflicts early.
4. Processing batch imports and wanting `flush/clear` after each group.
5. Need to ensure an old deletion executes before inserting a replacement record when a unique constraint exists.

However, **flushing frequently does not mean faster**. Frequent flushes can split JDBC batches, generate extra update SQL on the same entity, and increase dirty-checking overhead.

## 9. When does JPA auto-flush?

JPA has a **flush mode** mechanism to govern how pending state is automatically synchronized before other operations.

Two portable values of `FlushModeType`:

```java
FlushModeType.AUTO
FlushModeType.COMMIT
```

Set on `EntityManager`:

```java
em.setFlushMode(FlushModeType.AUTO);
```

Or on a query:

```java
TypedQuery<Product> query = em.createQuery(
    "select p from Product p where p.active = true",
    Product.class
);
query.setFlushMode(FlushModeType.COMMIT);
```

### 9.1. `AUTO`: ensuring queries are consistent with context changes

`FlushModeType.AUTO` is the default JPA flush mode. When a transaction is active, the provider is responsible for ensuring that pending changes that could affect query results are reflected according to the appropriate semantics. The provider **may** flush before the query, or use another mechanism if it still satisfies the requirement.

Example:

```java
em.getTransaction().begin();

Product product = em.find(Product.class, productId);
product.changePrice(new BigDecimal("99.00"));

List<Product> results = em.createQuery(
        "select p from Product p where p.unitPrice < :maxPrice",
        Product.class
    )
    .setParameter("maxPrice", new BigDecimal("100.00"))
    .getResultList();

em.getTransaction().commit();
```

The price change can affect whether that `Product` belongs in the query result. With `AUTO` in a transaction, the provider must ensure query semantics remain consistent with pending changes per the JPA contract. **Do not assume `AUTO` forces a SQL statement before every `SELECT`.** Flush optimization depends on the provider and query type.

### 9.2. `COMMIT`: deferring observable flushes during queries

`FlushModeType.COMMIT` allows the provider to focus synchronization at commit time. According to the specification, **the effect of pending updates on query results when using `COMMIT` is unspecified**. This means:

- Queries before commit may not reflect some unflushed changes.
- Portable business logic must not rely on a query definitely seeing or definitely not seeing dirty state.
- Commit must still resolve necessary synchronization when the transaction succeeds.
- You can explicitly call `em.flush()` when the database must reflect pending state before the next step.

Example:

```java
em.setFlushMode(FlushModeType.COMMIT);

em.getTransaction().begin();
Product product = em.find(Product.class, id);
product.changePrice(new BigDecimal("99.00"));

// Do not rely on this SQL aggregate result if it needs to include
// pending changes that have not been flushed in COMMIT mode.
BigDecimal sum = em.createQuery(
        "select sum(p.unitPrice) from Product p",
        BigDecimal.class
    )
    .getSingleResult();

em.getTransaction().commit();
```

If the sum calculation must include the newly modified data, use an explicit flush when appropriate for the transaction, or reorganize the business flow. For queries returning entities already in the persistence context, identity semantics also apply, so you must distinguish **managed object state** from **whether the database has executed an UPDATE yet**.

### 9.3. Hibernate-specific flush modes

Hibernate has additional flush modes and proprietary APIs depending on the version, such as modes optimized for read-only cases or manual flushing. Not all of these options belong to `jakarta.persistence.FlushModeType`.

If code needs to be portable across providers, start with `AUTO`/`COMMIT` and understand JPA semantics. When using a provider-specific mode, clearly determine how it affects queries, transactions, native SQL, performance, and entity synchronization.

## 10. Order of SQL operations during flush

A single transaction might do:

```java
em.persist(newCustomer);
em.persist(newOrder);
oldOrder.cancel();
em.remove(expiredToken);
```

The provider needs to generate SQL compatible with:

- Primary keys of new entities.
- Foreign keys from child entities to parent entities.
- Join tables and collection tables.
- Cascade persist/remove and orphan removal.
- Unique constraints and optimistic locks.

**The actual SQL order does not necessarily match the order of Java statements.** The provider may group INSERT/UPDATE/DELETE operations, use an action queue, or reorder operations for FK dependencies and batching.

Conceptual diagram:

```mermaid
flowchart LR
    A["Entity state changes"]
    B["Provider tracks pending operations"]
    C["Flush: resolve dependencies and SQL"]
    D["INSERT"]
    E["UPDATE"]
    F["DELETE"]
    G[("Database transaction")]
    A --> B --> C
    C --> D --> G
    C --> E --> G
    C --> F --> G
```

Provider grouping of different operations helps batching, but can cause an operation like "delete a row and then create another row with the same business key" to hit a unique constraint if INSERT runs before DELETE. When ordering control is required, you can split steps with an explicit `flush()` in the same transaction, or update the existing row instead of deleting and recreating it.

### Do not assume every setter generates an UPDATE

```java
product.changeName("Name A");
product.changeName("Name B");
product.changeName("Name C");
```

If all three changes occur before a single flush, the provider can usually synchronize the **final state** `Name C` with a single UPDATE statement, rather than three statements for each setter. If a flush happens between modifications, the database may receive multiple updates.

Conversely, a provider may update more columns than were changed, depending on its SQL generation strategy. JPA does not require every provider to include only "dirty columns" in `SET`.

## 11. `INSERT` and when primary keys are assigned

For a new entity:

```java
Product product = new Product("Keyboard", new BigDecimal("50.00"));
em.persist(product);
```

After `persist`, the entity is in the managed state. The INSERT operation may be deferred until flush, but **not every ID strategy allows the same deferral**.

| Strategy | Characteristics affecting timing |
|---|---|
| `SEQUENCE` | The provider can obtain the ID from a sequence before executing INSERT |
| `TABLE` | The provider can allocate the ID via a generator table before inserting the entity |
| `IDENTITY` | The database typically assigns the ID on INSERT, so the provider may need an early INSERT to know the ID |
| `AUTO` | The provider chooses an appropriate ID generation method depending on DB and configuration |

Example:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

The provider typically needs to insert the row to retrieve the database-generated ID. Therefore, `persist` **does not always just keep everything in RAM**. Some SQL may already have executed before an explicit `flush()` call.

Something to always keep in mind: an SQL INSERT executed inside a transaction is not a transaction commit. Seeing a generated ID does not prove the transaction succeeded.

### Database defaults and generated values

If a column's value is generated by a database default or trigger, JPA does not automatically guarantee that the Java field always reflects the new value immediately after every flush unless the provider/mapping has an appropriate readback mechanism. Some cases require `refresh(entity)` or provider-specific annotations for generated columns. Do not treat `flush` as a promise to re-read the entire row and replace every Java value with the final database value.

## 12. Dirty checking with `@Embeddable` and value objects

An entity can embed a value object:

```java
@Embeddable
public class Address {
    private String street;
    private String city;

    protected Address() {}

    public Address(String street, String city) {
        this.street = street;
        this.city = city;
    }
}
```

```java
@Entity
public class Customer {
    @Id
    private Long id;

    @Embedded
    private Address shippingAddress;

    protected Customer() {}

    public void changeShippingAddress(Address newAddress) {
        this.shippingAddress = newAddress;
    }
}
```

When a managed `Customer` is assigned a new `Address`, its embedded attribute is part of persistent state. The provider can dirty-check this state and update the corresponding address columns on flush.

```java
Customer customer = em.find(Customer.class, customerId);
customer.changeShippingAddress(
    new Address("12 Nguyen Hue", "Ho Chi Minh City")
);
```

**Important point:** `Address` is not a separate entity if it only has `@Embeddable`. You do not need `em.persist(address)`; JPA synchronizes its values through the owning entity.

### Mutable embeddables can incur nested internal changes

If `Address` has setters:

```java
customer.getShippingAddress().setCity("Da Nang");
```

The provider must handle modified persistent state semantics as supported by the mapping, though specific detection capabilities with mutable custom types, bytecode enhancement, and nested objects may vary. When you want value objects to be easy to reason about, it is usually better to **create a new value and replace the reference on the entity** rather than letting external code mutate individual fields piecemeal.

Starting in Jakarta Persistence 3.2, `record` is supported as an embeddable by the specification. Immutable records can be convenient for replacing the whole value object; however, the owning entity itself must still be a managed entity and the record value must be mapped by a compatible provider.

### Mutable objects inside a basic field

For types like `Date` or a custom mutable object with an `AttributeConverter`, mutating **the internals of the same object** can be trickier than assigning a new object, depending on the data type and the provider's snapshot/dirty-tracking mechanism.

For example:

```java
// Do not assume every provider detects internal mutations
// of every custom mutable type properly.
someMutableValue.setPart("new");
```

To avoid issues, prefer immutable types like `String`, `BigDecimal`, `LocalDate`, or appropriate records/value objects and assign a new value to the mapped attribute. If a custom mutable type is unavoidable, check how the provider defines mutability plans, snapshots, and converters.

## 13. Dirty checking with relationships and collections

Relationships are not just Java fields: they represent foreign keys or join tables in the database. Therefore, **modifying a collection on the non-owning side** may not produce the expected SQL.

### 13.1. Many-to-one / one-to-many relationships

Suppose:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public void addLine(OrderLine line) {
        if (line == null) {
            throw new IllegalArgumentException("Line required");
        }
        lines.add(line);
        line.attachTo(this);
    }
}
```

```java
@Entity
public class OrderLine {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(optional = false, fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    protected OrderLine() {}

    void attachTo(PurchaseOrder newOrder) {
        if (order != null && order != newOrder) {
            throw new IllegalStateException("Line already assigned");
        }
        order = newOrder;
    }
}
```

In this mapping:

- `OrderLine.order` is the **owning side** and manages the foreign key `order_lines.order_id`.
- `PurchaseOrder.lines` is the inverse side because it has `mappedBy = "order"`.
- `PurchaseOrder.addLine` updates **both sides** in Java.
- On flush, the provider synchronizes entities/associations based on mapping ownership and cascades.

If you only do:

```java
order.getLines().add(line);
// line.order does not point to order yet.
```

then the object graph is inconsistent. `@OneToMany(mappedBy="order")` does not automatically turn a change in the inverse list into the right foreign key if the owning side has not been set.

### 13.2. Bidirectional one-to-one relationships

```java
// Account: inverse
@OneToOne(mappedBy = "account")
private AccountProfile profile;

// AccountProfile: owning
@OneToOne
@JoinColumn(name = "account_id", unique = true)
private Account account;
```

To change the association, code must keep `account.profile` and `profile.account` consistent. The provider relies on the owning side to generate SQL updating the `account_id` column. Changing only the inverse reference is not a reliable FK update operation.

### 13.3. `@ManyToMany` and join tables

```java
@ManyToMany
@JoinTable(
    name = "user_groups",
    joinColumns = @JoinColumn(name = "user_id"),
    inverseJoinColumns = @JoinColumn(name = "group_id")
)
private Set<Group> groups = new HashSet<>();
```

Adding or removing association elements can cause the provider to INSERT/DELETE rows in the **join table** on flush. This differs from updating a column in the `users` or `groups` table.

If the relationship is bidirectional, only the mapping side owning the join table should be the source controlling relationship changes; the inverse side uses `mappedBy` to reference it. Keep the object graph synchronized in Java using helper methods.

### 13.4. `@ElementCollection`

```java
@ElementCollection
@CollectionTable(
    name = "product_tags",
    joinColumns = @JoinColumn(name = "product_id")
)
@Column(name = "tag")
private Set<String> tags = new HashSet<>();
```

When adding/removing tags on a managed product, the provider can synchronize rows in the collection table. `String` elements are not separate entities, so they have no independent entity lifecycle.

For a list with `@OrderColumn`, changing positions may require updating multiple order-index columns. For a bag/list lacking a stable identifier per row, the provider may choose to delete and re-insert part or all of the collection table; exact SQL depends on mapping and provider.

## 14. Cascade and `orphanRemoval` are not dirty checking for arbitrary objects

`CascadeType.PERSIST`, `MERGE`, `REMOVE`, etc., describe **propagating `EntityManager` operations** along an association.

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

Two mechanisms:

1. **Cascade:** for example, `em.persist(order)` can lead to persisting newly linked lines when configured appropriately.
2. **Orphan removal:** a child entity removed from the relationship per mapping semantics can be marked for deletion on flush.

Dirty checking does not mean every object on the Java heap is automatically saved. Without cascade, if a child entity is still transient, merely assigning a reference from parent to child does not automatically make it managed.

### What does removing from a collection mean?

```java
order.getLines().remove(line);
```

If `orphanRemoval = true` and the relationship is properly synchronized on both sides, the provider can handle the orphaned child entity with a DELETE on flush. Without orphan removal, the application may only be changing the association; with a `NOT NULL` FK, "detaching the child while keeping the child alive" can violate the constraint.

Do not confuse **deleting a `@ManyToMany` join table row** with **deleting a shared `Group` entity**. The two operations have different semantics and cascades.

## 15. `@Version` and optimistic locking at flush time

When multiple transactions modify the same row concurrently, dirty checking in each persistence context is not enough to prevent lost updates. `@Version` allows the provider to detect optimistic locking conflicts.

```java
@Version
private long version;
```

An illustrative UPDATE statement:

```sql
UPDATE products
SET unit_price = ?, version = ?
WHERE id = ? AND version = ?;
```

Suppose transactions A and B both read `Product` version 7:

```text
T1: SELECT Product #10, version=7
T2: SELECT Product #10, version=7
T1: changes price, flush/commit -> UPDATE ... WHERE version=7
    succeeds; new version may be 8
T2: changes name, flush/commit -> UPDATE ... WHERE version=7
    no matching row -> optimistic lock conflict
```

The provider may throw `OptimisticLockException` at flush or commit, depending on when the conflict is detected. When a transaction fails, the application must roll back and decide whether to retry after loading the new state, or report a conflict error to the user.

### Optimistic locking does not mean "SQL UPDATE always runs"

A non-dirty entity may not need an UPDATE, and version increments depend on the operation/lock mode, provider, and JPA rules. If the application wants to force a version increment even without attribute changes, consider `LockModeType.OPTIMISTIC_FORCE_INCREMENT` in appropriate cases, rather than reassigning the old value and hoping dirty checking generates an UPDATE.

### Does bulk JPQL check versions automatically?

Not in the way single-entity managed updates do. JPQL bulk updates/deletes bypass the normal per-entity lifecycle and automatic version control mechanisms. If a bulk update participates in a workflow requiring concurrent overwrite protection, design explicit `WHERE`/version conditions and version management deliberately.

## 16. Entity callbacks and Bean Validation during synchronization

JPA has lifecycle callbacks:

```java
@PrePersist
void beforeInsert() {
    // Runs before INSERT.
}

@PreUpdate
void beforeUpdate() {
    // Runs before UPDATE.
}

@PreRemove
void beforeDelete() {
    // Runs before DELETE.
}
```

For a dirty managed entity with an UPDATE, `@PreUpdate` can be invoked per lifecycle rules. However, **do not treat calling a setter as a guarantee that the callback will run**. If no SQL UPDATE needs to be executed, `@PreUpdate` is not a general-purpose "a business method was called" event.

Audit timestamp example:

```java
@Column(name = "updated_at")
private Instant updatedAt;

@PrePersist
void onCreate() {
    updatedAt = Instant.now();
}

@PreUpdate
void onUpdate() {
    updatedAt = Instant.now();
}
```

This code illustrates the callback principle; appropriate imports for `jakarta.persistence.PrePersist`, `PreUpdate`, and `java.time.Instant` should be included. In multi-node systems, application node clocks can drift; if a consistent authoritative timestamp is required, use a database mechanism or synchronized clock infrastructure.

### Do not manipulate `EntityManager` inside callbacks

Per JPA rules, callbacks should avoid accessing `EntityManager`, executing queries, and modifying other relationships/entities. Callbacks should be limited to simple state on the current entity and logic permitted by the specification. If complex workflow/audit processing or external service calls are needed, use the service layer, transaction events, or an appropriate outbox pattern.

### Bean Validation

If Bean Validation is integrated:

```java
@NotBlank
@Column(name = "name", nullable = false)
private String name;
```

Constraints may be validated in the lifecycle before writing data according to the configured integration. However, **Java validation does not replace database constraints**. SQL outside the application or another process can still insert invalid data into the DB if the schema does not protect it.

Conversely, `flush()` can return DB errors from `NOT NULL`, `UNIQUE`, FK, `CHECK`, or data type limits even if Java validation has already run.

## 17. Bulk JPQL `UPDATE`/`DELETE`: the path bypassing dirty checking

JPA supports JPQL bulk updates:

```java
int updated = em.createQuery(
        "update Product p " +
        "set p.active = false " +
        "where p.active = true " +
        "and p.unitPrice = 0"
    )
    .executeUpdate();
```

Or bulk deletes:

```java
int deleted = em.createQuery(
        "delete from Product p " +
        "where p.active = false"
    )
    .executeUpdate();
```

These operations execute conditions at the database level and can affect many rows **without loading each managed entity into the persistence context**. They are suitable for large-scale data tasks, but differ significantly from dirty checking:

| Aspect | Managed entity + flush | JPQL bulk update/delete |
|---|---|---|
| Execution path | Java state → provider dirty checking → SQL | DML query → SQL |
| Needs to load each entity? | Yes if mutating state per managed instance | No |
| Per-instance entity callbacks | Follows normal lifecycle | Not automatically invoked per row |
| JPA cascade/orphanRemoval | Applies per mapping and operation | Not automatically applied across object graph |
| Automatic per-row `@Version` check | Yes per optimistic locking | Not automatically applied in the standard way |
| Synchronizes managed instances in context | Yes via state operations | No; can create **stale objects** |
| Suitable for processing many rows | Requires batching/bounded context | Usually efficient when conditional DML is all that is needed |

### 17.1. The stale state problem

```java
em.getTransaction().begin();

Product product = em.find(Product.class, 10L);
System.out.println(product.getName()); // "Old"

em.createQuery(
        "update Product p set p.name = 'New' where p.id = :id"
    )
    .setParameter("id", 10L)
    .executeUpdate();

System.out.println(product.getName()); // May still be "Old".
em.getTransaction().commit();
```

The bulk query modifies the database, but the `product` instance in the persistence context **is not automatically updated by JPA for each bulk-affected row**. If code subsequently modifies `product` and flushes, the provider may write data from the stale object back to the DB depending on the mapping/update strategy.

### 17.2. Coordinating bulk operations with the persistence context

An intentional workflow:

```java
em.getTransaction().begin();

em.flush(); // Synchronize pending changes before the bulk operation.

int count = em.createQuery(
        "update Product p set p.active = false " +
        "where p.id in :ids"
    )
    .setParameter("ids", productIds)
    .executeUpdate();

em.clear(); // All managed entities become detached.

// If the updated data is needed, query again from a fresh context.

em.getTransaction().commit();
```

`clear()` detaches **all** managed entities in the context, not just the IDs affected by the bulk update. Do not call `clear` in the middle of a long service if later parts still expect previously managed objects to synchronize automatically.

If you need to keep a specific managed entity and reload its state from the DB, `em.refresh(entity)` may be an option where permitted, though you must understand that it can overwrite unsaved changes on that entity.

### 17.3. Bulk delete and foreign keys

Bulk JPQL `DELETE` does not automatically traverse the cascade graph like `em.remove(entity)`. If child rows reference the target via foreign keys, the database may report a constraint violation. You need to:

- Delete dependent data in an appropriate order and transaction.
- Configure DB-level `ON DELETE CASCADE` when aligned with business policy.
- Or process entities/aggregates individually via JPA if callbacks, cascades, and invariants are required.

Do not choose bulk delete solely for fewer SQL statements while ignoring audit requirements or external cleanup logic.

## 18. `merge` is not another name for flush

A common mistake is calling `em.merge(entity)` after every setter under the impression that merge is required to "save".

### Managed entity: no need for merge

```java
Product product = em.find(Product.class, id);
product.changePrice(new BigDecimal("80.00"));

// product is managed; the provider will dirty-check it on flush.
// em.merge(product) is unnecessary for this purpose.
```

### Detached entity: merge copies state into a managed instance

```java
Product detached = loadProductFromPreviousRequest();
detached.changePrice(new BigDecimal("80.00"));

em.getTransaction().begin();

Product managed = em.merge(detached);
// managed is the object that continues to be tracked by the persistence context.

em.getTransaction().commit();
```

`loadProductFromPreviousRequest()` represents application logic that obtained a detached entity from a previous scope. In web applications, you should not pass raw entities through requests or let clients dictate every field of a detached graph unchecked; the risk of **overposting** and overwriting data is real.

If a detached object holds stale state, merge can overwrite newer changes from another transaction when optimistic locking is missing. For web applications, a safer pattern is usually to **load the managed entity by ID inside the transaction and apply allowed fields from a DTO**, rather than merging an entire object graph received from a client.

### `refresh()` and `clear()` are also different from flush

- `refresh(managedEntity)`: re-reads state from the database, potentially discarding unsaved changes on the instance.
- `clear()`: detaches all entities and can cause unflushed changes to be ignored.
- `flush()`: attempts to synchronize pending state to the database while keeping entities managed.
- `commit()`: confirms the transaction; a flush may occur as part of the commit process.

Do not use these APIs as synonyms.

## 19. Transaction boundaries: resource-local, JTA, and Spring

### 19.1. Resource-local transactions

In Java SE, when the persistence unit uses resource-local transactions:

```java
EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();

    Product product = em.find(Product.class, id);
    product.changePrice(new BigDecimal("120.00"));

    em.flush();
    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

Explicit `flush()` is unnecessary if you only want to save at commit; it is placed here for illustration.

### 19.2. Container-managed JTA

In Jakarta EE:

```java
@Stateless
public class ProductService {
    @PersistenceContext(unitName = "shopPU")
    private EntityManager em;

    public void changePrice(Long id, BigDecimal price) {
        Product product = em.find(Product.class, id);
        if (product == null) {
            throw new IllegalArgumentException("Product not found");
        }
        product.changePrice(price);
        // The container manages the transaction and synchronizes as needed.
    }
}
```

This example assumes a JTA persistence unit and default EJB transaction handling. Do not call `em.getTransaction().begin()` or `em.close()` on a container-managed `EntityManager`. If an early flush is needed for a business reason, `em.flush()` can be called inside an active transaction per container rules.

### 19.3. Spring `@Transactional`

With Spring ORM / Spring Data JPA:

```java
@Service
public class ProductApplicationService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void renameProduct(Long id, String newName) {
        Product product = em.find(Product.class, id);
        if (product == null) {
            throw new EntityNotFoundException("Product not found");
        }
        product.changeName(newName);
        // The managed entity will be flushed according to the transaction.
    }
}
```

In Spring, `@Transactional` coordinates transactions through the framework; JPA still performs dirty checking/flushing at the persistence layer. Be mindful of Spring transaction proxy rules: calling a `@Transactional` method from the same object (**self-invocation**) may bypass the proxy depending on AOP configuration. In addition, `@Transactional(readOnly = true)` is a Spring hint/configuration; depending on the provider, it may affect flush mode or dirty checking. Do not write update logic inside a read-only flow and expect it to always synchronize.

### 19.4. Flushing outside a transaction

JPA does not allow arbitrarily flushing database write changes without an appropriate transaction. With a transaction-scoped persistence context and no active transaction, calling `flush()` can result in `TransactionRequiredException`. Extended persistence context/JTA cases have specific rules for holding pending state and synchronizing upon joining a transaction.

Practical rule: **when writing data, place the logic inside an explicit transaction**. Do not rely on a setter call or a flush outside a transaction boundary to produce durable updates.

## 20. Synchronization within a transaction and transaction isolation

Modifying a managed entity in Java does not mean other connections/transactions see the new value.

Example:

```text
T1 BEGIN
T1 finds Product #10, price=100
T1 changes price=80 in memory
T1 flushes -> UPDATE in database transaction T1

T2 SELECT Product #10:
    typically does not see price 80 under READ COMMITTED
    because T1 has not committed yet

T1 COMMIT
T2 in a subsequent transaction/query may see price 80,
    depending on T2's isolation level and snapshot.
```

**Flushing does not bypass database isolation mechanisms.** Whether another transaction sees flushed rows depends on isolation, locking, and when that transaction takes its snapshot—not purely on the JPA provider.

Within the same persistence context, `em.find(Product.class, id)` can return **the same managed instance** stored in the identity map. Therefore, seeing `product.getUnitPrice()` return the new price only proves the Java object in the context has the new price, not that SQL has been flushed or that another transaction sees the change.

## 21. Performance of dirty checking and flush

Automatic dirty checking simplifies applications, but it has costs:

1. The provider stores and manages state for managed entities.
2. Under some mechanisms, snapshot/dirty checking must read/compare attributes.
3. When SQL is generated, JDBC incurs network/statement/locking costs.
4. A persistence context with many entities holds memory longer and can increase flush time.
5. Large relationships/collections can trigger many synchronization operations or extra queries.

### 21.1. Avoid keeping too many managed entities

Example of processing 100,000 products in a single transaction:

```java
for (Product product : allProducts) {
    product.deactivate();
}
```

If `allProducts` is a list of all loaded managed entities, the application may hold a large amount of state in RAM and flush a huge volume of SQL. If you only need to mark all products inactive by a simple condition, a JPQL bulk update may be more efficient.

If business rules require invoking a business method on each entity, use **paged/chunked reading** and bounded transaction/`EntityManager` scopes.

### 21.2. `flush()` + `clear()` during batch updates

A paged processing pattern within one transaction:

```java
int batchSize = 200;
int processed = 0;

for (Product product : productsFromCurrentBatch) {
    product.deactivate();
    processed++;

    if (processed % batchSize == 0) {
        em.flush();
        em.clear();
    }
}

em.flush();
```

This example assumes `productsFromCurrentBatch` is a source of managed entities loaded from the current context containing only an appropriately sized batch. After `clear()`, all previously managed entities become detached; if an iterator still holds unprocessed entities from the same context, organize the loop so subsequent elements are not detached. For large imports or updates, designing **a separate transaction/persistence context per batch** is often easier to control.

### 21.3. JDBC batching

The provider can group multiple `INSERT` or `UPDATE` statements into JDBC batches. This is an SQL- and driver-level optimization, distinct from "whether dirty checking detects changes".

With Hibernate, settings like `hibernate.jdbc.batch_size` and `hibernate.order_updates` are provider-specific. Key generation strategies like `GenerationType.IDENTITY` can restrict certain forms of insert batching because the database must return the ID upon INSERT.

Flushing too frequently can shorten batches and increase round trips. When optimizing, measure SQL counts and database metrics rather than blindly adding `flush` inside loops.

### 21.4. Updating only dirty columns vs. all updatable columns

JPA does not require every `UPDATE` statement to include only changed columns. One provider may update all updatable columns of an entity; another provider or a setting like `@DynamicUpdate` in Hibernate may generate SQL based only on actually dirty columns.

Example:

```sql
-- One possible UPDATE shape:
UPDATE products
SET name = ?, unit_price = ?, active = ?, version = ?
WHERE id = ? AND version = ?;

-- Another shape, if the provider generates SQL for dirty columns only:
UPDATE products
SET unit_price = ?, version = ?
WHERE id = ? AND version = ?;
```

You cannot infer the SQL shape solely from a Java setter. Choosing `@DynamicUpdate` or enhancement involves trade-offs in SQL/prepared statement caching and throughput; evaluate against your provider/version and actual workload.

## 22. When can flush raise exceptions?

Flush is a point where SQL/constraint errors can surface, but it is not the only point. Some errors only appear at commit, especially with deferred constraints or transaction-specific behavior.

| Potential error | Example | How to think about it |
|---|---|---|
| `ConstraintViolationException` from Bean Validation | `@NotBlank` fails | Validate input/domain before writing |
| DB unique constraint violation | Two products have the same unique SKU | Protect with DB unique constraint, handle concurrency |
| DB foreign key violation | Child entity references nonexistent parent | Persist/cascade and set owning side properly |
| DB `NOT NULL` / `CHECK` violation | Negative price or missing name | Domain validation and DB constraints |
| `OptimisticLockException` | Version changed by another transaction | Roll back, reload, and retry intentionally |
| `TransactionRequiredException` | Write flush outside an appropriate transaction | Manage transaction boundaries |
| Lock timeout / deadlock | Two transactions contend on corresponding rows | Reduce lock duration, retry per policy |
| JDBC / connection failure | Network/DB failure at flush or commit | Roll back, handle infrastructure error and idempotency |

**After a severe persistence error**, do not continue using the same transaction/context as if nothing happened. The transaction usually needs to be rolled back; some providers may mark the context/transaction unsafe for further use. Release resources and retry in a new transaction/context when valid.

### No exception at flush does not mean every constraint was checked

Some databases allow constraints to be deferred until commit. Hence, a successful `em.flush()` is not a certificate that `commit()` is guaranteed to succeed. Serialization errors, optimistic locking conflicts, deadlocks, or deferred constraint violations can still occur later.

## 23. Observing the SQL actually generated

To understand dirty checking and flush, do not just look at Java code and guess the SQL. You can observe:

- Provider SQL logging (e.g., Hibernate SQL logging configuration).
- JDBC parameter binding when diagnosing in a safe environment.
- Metrics for statement count, batch size, and timing.
- Database execution plans, lock waits, and transaction logs.
- Integration tests against the target database.

A scenario to observe:

```java
em.getTransaction().begin();

Product p = em.find(Product.class, 10L);
p.changeName("New name");

System.out.println("Before flush");
em.flush();
System.out.println("After flush");

em.getTransaction().rollback();
```

When inspecting logs:

1. Was there a `SELECT` at `find`, or was it served from the persistence context/cache?
2. Was there an `UPDATE` at flush?
3. Did `WHERE` include version if the entity has `@Version`?
4. Which columns did the SQL UPDATE put in `SET`?
5. Did rollback undo the changes in the database as expected?

Do not expose sensitive information from bind parameter values in production logs uncontrollably. Query logs can contain personal data or business secrets.

## 24. Practical scenario: update price, read sum, then roll back

Suppose a service enforces a price-change policy:

```java
public void updateAndValidate(
        EntityManager em,
        Long productId,
        BigDecimal newPrice,
        BigDecimal limit) {

    Product product = em.find(Product.class, productId);
    if (product == null) {
        throw new IllegalArgumentException("Product not found");
    }

    product.changePrice(newPrice);
    em.flush();

    BigDecimal total = em.createQuery(
            "select sum(p.unitPrice) from Product p where p.active = true",
            BigDecimal.class
        )
        .getSingleResult();

    if (total != null && total.compareTo(limit) > 0) {
        throw new IllegalStateException("Price total exceeds limit");
    }
}
```

This method assumes it is called **inside a caller-managed transaction**. The flush sends pending state to the database within the transaction before the aggregate query runs. If the limit is exceeded, the exception causes the caller to roll back; the flushed price change is undone by the rollback.

Notes:

- This is an example of **why you might flush before a query**, not the only way to design a total-price invariant check.
- If multiple transactions modify prices concurrently, checking the sum alone does not guarantee a system-wide invariant; consider transaction isolation, locking, or appropriate constraints/serialization.
- With `FlushModeType.AUTO`, if the provider handles query overlap per semantics, an explicit flush may not be required; here, flush expresses intent clearly.
- `@Version` detects concurrent updates **on the same product**, but does not automatically protect a multi-product sum invariant.

## 25. Distinguishing state updates from relationship changes

A single transaction may do both:

```java
OrderLine line = em.find(OrderLine.class, lineId);
line.changeQuantity(5);
line.attachTo(newOrder);
```

Changing `quantity` modifies basic state. Changing `order` modifies an association: the provider may need to update the foreign key `order_id` and update corresponding inverse collections.

If a child entity has a **derived primary key** from an association via `@MapsId`, changing the parent after it is persistent can mean changing its primary key, which JPA does not guarantee portably. Therefore, in composite-key models containing FKs, do not treat "reparenting a child" like an ordinary setter.

Dirty checking can detect various kinds of persistent state changes, but **entity identity and relationship ownership rules** determine whether an operation is valid.

### Bidirectional `@OneToOne`

```java
account.setProfile(profile);
```

If `Account.profile` is the inverse side and `AccountProfile.account` is the owning side, calling only the inverse setter may fail to persist the link in the database. Use a helper that updates both sides; the provider relies on mapping ownership during flush.

### `@OrderColumn` with a List

```java
steps.add(0, newStep);
```

If `steps` is a `List` with an order column, the provider may have to update multiple positions; a single Java change can produce **multiple SQL UPDATEs**. Do not infer "one `add` call equals one INSERT" for ordered collections.

## 26. Avoiding confusion between dirty checking and other mechanisms

| Concept | Effect | Do not confuse with |
|---|---|---|
| Dirty checking | Detects persistent state changes on managed entities | Validation, transaction commit |
| Flush | Synchronizes pending state to the database in a transaction | Commit, clear |
| Commit | Confirms the transaction | A simple flush |
| `merge` | Copies detached state into a managed instance | Immediately executing an UPDATE |
| `refresh` | Loads state from database into a managed entity | Saving new state from Java |
| `clear` | Detaches all managed entities | Flushing or resetting the database |
| `@Version` | Supports optimistic locking | An immutable Java field |
| `@Transient` | Excludes an attribute from persistence mapping | Lazy loading |
| `@Column(updatable=false)` | Excludes a column from JPA-managed SQL UPDATE | Blocking all changes in memory/DB |
| JPQL bulk DML | Modifies data directly by condition in the database | Per-entity managed update/remove lifecycle |
| Cascade | Propagates persistence operations across associations | Enabling dirty checking for arbitrary transient objects |
| `orphanRemoval` | Deletes dependent entity removed from an appropriate association | Deleting every element of any collection |

Understanding each layer's responsibility helps avoid mistakes like "I called `merge` so why isn't there an UPDATE yet", "I called `flush` but the transaction rolled back", or "I ran a bulk update but the managed entity still returns the old value".

## 27. Common mistakes

### 27.1. Modifying an entity after `EntityManager` is closed

```java
Product product = em.find(Product.class, id);
em.close();

product.changeName("New");
// No managing context, so no automatic UPDATE.
```

Solution: modify the managed entity within an active transaction/context, or use a command service that takes the ID and updated data and reloads the entity.

### 27.2. Calling `persist` again to "save" a managed entity

```java
Product product = em.find(Product.class, id);
product.changeName("New");
em.persist(product); // Unnecessary for dirty checking.
```

For a managed entity, changes are synchronized at flush. `persist` is for transitioning a new entity from transient to managed; calling it again is not an update API.

### 27.3. Calling `flush` outside a transaction

```java
Product product = em.find(Product.class, id);
product.changeName("New");
em.flush(); // May throw TransactionRequiredException.
```

Writing to the database requires an appropriate transaction; with container-managed contexts, let the container/framework coordinate boundaries.

### 27.4. Thinking `flush()` is synonymous with `commit()`

```java
em.flush();
em.getTransaction().rollback();
```

Rollback cancels uncommitted SQL. Calling flush before rollback does not make changes durable/confirmed.

### 27.5. Modifying only the inverse side of an association

```java
order.getLines().add(line);
// line.order has not been set.
```

When `mappedBy` points to a field on the child, update the owning side. Use a helper to keep the object graph consistent.

### 27.6. Running a bulk update and continuing to use stale managed entities

```java
Product product = em.find(Product.class, id);
em.createQuery(
    "update Product p set p.active = false where p.id = :id"
).setParameter("id", id).executeUpdate();

// product may still hold stale state.
```

Manage flush/clear/refresh or isolate bulk operations in a separate context.

### 27.7. Calling `clear()` before flush

```java
product.changeName("New");
em.clear();
// Unsynchronized change may be lost because product is now detached.
```

If the goal is to preserve pending changes, `flush()` before `clear()` inside an appropriate transaction; also be aware of detaching other objects.

### 27.8. Expecting SQL to update only one column

```java
product.changePrice(newPrice);
```

A provider may generate an UPDATE containing multiple updatable columns. Generating dynamic SQL only for dirty columns is a provider-specific optimization, not something to assert by counting columns and treating differences as a JPA bug.

### 27.9. Checking dirty flags via a non-portable method

```java
// Some provider APIs may expose an isDirty() check,
// but that is not part of the standard EntityManager API.
```

Do not assume every JPA provider exposes a list of dirty properties or snapshots. For debugging, use SQL logs/statistics and provider tools; business code should rely on managed state semantics rather than internal dirty-checking mechanics.

### 27.10. Assuming `@PreUpdate` runs when a setter is called

`@PreUpdate` is tied to the update lifecycle, not Java method invocation. If the final state does not lead to an UPDATE, the callback is not a mechanism for recording every time a user clicks "Save". To audit intent, record a separate business event.

## 28. Self-check questions

**1. Why does modifying a managed entity not require calling `em.update(entity)`?**

Because the JPA provider tracks persistent state in the persistence context; dirty checking detects changes and flush synchronizes the SQL.

**2. Are dirty checking and flush the same operation?**

No. Dirty checking determines which state changed; flush is the step that synchronizes pending operations with the database.

**3. Does flush commit a transaction?**

No. `commit` confirms it; after flush, rollback is still possible.

**4. Does `FlushModeType.AUTO` force SQL execution before every JPQL SELECT?**

No. The provider must ensure query semantics reflect pending changes that could affect results in a transaction, but it is free to optimize how that is achieved.

**5. With `FlushModeType.COMMIT`, are queries before commit guaranteed not to see dirty state?**

There is no such guarantee. According to JPA, the effect of pending changes on queries in `COMMIT` mode is unspecified; do not rely on a fixed outcome.

**6. Does modifying a detached entity automatically generate an SQL UPDATE?**

No. You must reload a managed entity or deliberately `merge` within a transaction.

**7. Does `merge(detached)` turn the original detached object into a managed object?**

No. It returns a managed instance containing the merged state.

**8. Why can `clear()` discard unsaved changes?**

Because it detaches all managed entities; unflushed state may no longer be tracked by the provider for synchronization.

**9. What SQL can updating a `@ManyToMany` collection produce?**

It can produce INSERT/DELETE statements on the join table, not just an UPDATE on the entity table.

**10. What does `@Version` support when two transactions modify the same row?**

Optimistic locking: the provider can detect that the version has changed and report a conflict instead of silently overwriting.

**11. Why can a bulk JPQL update leave managed entities stale?**

Because a bulk update modifies the database directly without synchronizing Java instances already managed in the persistence context.

**12. When should `flush()` be called explicitly?**

When pending SQL must be synchronized before the next step, when checking constraints/optimistic locks early, or when managing batch memory with a flush/clear workflow; do not call it after every setter.

**13. Can a single flush produce zero UPDATE statements?**

Yes. If there are no pending updates, or the provider determines no persistent state changes need writing, flush may generate no UPDATEs.

**14. Is a provider required to update only dirty columns?**

No. Choosing columns in SQL UPDATE is an implementation/mapping detail; some providers have options for dynamic SQL generation.

**15. If a database trigger modifies a column on UPDATE, does the Java field automatically update immediately after flush?**

Not as a general guarantee. Mapping/generated-value integration or explicit `refresh` is required where appropriate.

**16. Can an `@PreUpdate` entity callback replace a domain event?**

No. It is tied to the update lifecycle and is not an event for every user request, especially since it does not apply per entity to bulk JPQL operations.

## 29. Practice exercises

### Exercise 1 — Observing dirty checking on a managed entity

Create a `Product` entity with `id`, `name`, `unitPrice`, and `@Version`. Inside a transaction:

1. Load `Product` with `find`.
2. Call `changePrice` and `changeName`.
3. Enable the provider's SQL logging.
4. Call `flush` and inspect the SQL UPDATE and version condition.
5. Roll back, open a new transaction/context, and read the data back.

**Goal:** distinguish Java state, flush, and commit.

### Exercise 2 — Comparing `AUTO` and `COMMIT`

Inside a transaction:

1. Load Product A and change its price.
2. Run a JPQL aggregate/filter query depending on price.
3. Test `AUTO` and `COMMIT` flush modes.
4. Record the actual SQL on your provider.

**Goal:** understand that AUTO enforces query semantics, whereas the effect of pending changes under COMMIT is non-portable; observing one provider does not establish a universal rule for all providers.

### Exercise 3 — Detached and merge

1. Load `Product` and call `detach`.
2. Change `name` on the detached instance.
3. Verify that a flush does not automatically save the detached change.
4. Call `Product managed = em.merge(detached)` inside a transaction.
5. Continue modifying `managed`, commit, and read it back.

**Goal:** clearly understand that merge returns a managed copy and does not change the state of the original object.

### Exercise 4 — Bulk update and stale context

1. Load Product A as a managed entity.
2. Run a JPQL bulk update changing `active` on Product A in the same transaction.
3. Compare the state of the held object with the database value.
4. Try `refresh` or `clear` and reload.

**Goal:** distinguish the dirty-checking path from bulk DML and control stale state.

### Exercise 5 — One-to-many relationship and owning side

1. Create `PurchaseOrder` and `OrderLine` with `@OneToMany(mappedBy="order")` and `@ManyToOne`.
2. Add a line only to the order's collection without setting `line.order`, and observe the mapping/constraint behavior.
3. Write a helper updating both sides and run again.

**Goal:** recognize that association changes differ from basic field changes, and understand that the owning side governs the foreign key.

### Exercise 6 — Optimistic locking conflict

Open two separate transactions/persistence contexts and load the same Product with `version = N`:

1. T1 changes the price and commits.
2. T2 changes the name based on the old version and commits.
3. Observe the optimistic lock conflict and handle rollback.

**Goal:** see clearly that dirty checking alone does not replace concurrency control across multiple transactions.

## 30. Summary

JPA **does not write to the database every time a setter is called**. Instead, the persistence context tracks **managed entities**, and the provider can detect persistent state changes via snapshot comparison, bytecode enhancement, or another implementation mechanism. At **flush**, the provider translates pending operations into SQL conforming to mapping, identity, relationships, collections, and constraints. At **commit**, the transaction is confirmed; before that, flushed SQL can still be rolled back.

Key principles to remember:

1. **Only managed entities are automatically dirty-checked.** Detached entities require explicit merge/reload workflows.
2. **Dirty checking is not flush; flush is not commit.** Do not use these concepts interchangeably.
3. **`FlushModeType.AUTO` and `COMMIT` have different query semantics.** With AUTO, the provider ensures queries are consistent with affecting changes in the transaction; with COMMIT, the effect on queries before commit is unspecified.
4. **Mapping and owning side matter.** Changing basic fields, foreign keys, join tables, and collections can produce very different SQL.
5. **`@Version` supports optimistic locking**, but does not automatically protect multi-row invariants or bulk operations.
6. **Bulk JPQL UPDATE/DELETE bypasses per-entity dirty checking**, can skip callbacks/cascades/version checks, and can leave the persistence context stale.
7. **Optimize for the workload:** limit the number of managed entities, bound transactions, use flush/clear and batching intentionally; observe SQL rather than guessing from setter call counts.

Understanding how change detection and database synchronization work allows JPA developers to write natural business code while accurately predicting transaction boundaries, query behavior, concurrency handling, and scaling costs.
