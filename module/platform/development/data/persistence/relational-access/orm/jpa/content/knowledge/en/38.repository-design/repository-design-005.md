# Designing Update Methods Based on Managed Entities

In an application using **JPA (Jakarta Persistence)**, an important way to update data is to **load an entity into the persistence context, mutate the state of that object itself, and let JPA synchronize the changes to the database upon flush/commit**. This technique is commonly called *managed-entity update*; the change detection mechanism is commonly called *dirty checking*.

When designing a Repository, you should understand that the Repository is primarily responsible for **retrieving the aggregate/entity to be modified**. The update business logic takes place on the entity inside a **write transaction** managed by the service layer. If the entity is already managed, it is normally unnecessary to call `save()` after every change.

## 1. What Is a Managed Entity?

The **persistence context** is the scope in which JPA tracks loaded or newly persisted entities. Within the same persistence context, a record with a given primary key usually corresponds to a single managed entity instance. `EntityManager.find(...)`, JPQL queries returning entities, or `JpaRepository.findById(...)` can place an entity into this state.

| State | Meaning | Consequence of modifying attributes |
| --- | --- | --- |
| **New / transient** | Newly created object with `new`, not yet managed | JPA does not automatically persist it; requires `persist` or an equivalent save mechanism |
| **Managed / persistent** | Object belongs to the current persistence context | JPA can detect changes and issue SQL on flush |
| **Detached** | Object was previously managed but no longer belongs to the current persistence context | Direct changes are not automatically synchronized to the DB |
| **Removed** | Object has been marked for deletion in the persistence context | JPA handles deletion during synchronization according to lifecycle rules |

Example with plain JPA `EntityManager`:

```java
@Transactional
public void renameProduct(Long id, String newName) {
    Product product = entityManager.find(Product.class, id);
    if (product == null) {
        throw new ProductNotFoundException(id);
    }

    // product is managed in the current transaction.
    product.rename(newName);

    // No need for entityManager.merge(product) or persist(product).
    // JPA synchronizes changes at flush/commit.
}
```

From a SQL perspective, the process typically looks like this:

```text
BEGIN TRANSACTION
SELECT id, name, price, version, ... FROM products WHERE id = ?
-- The application calls product.rename(...), not necessarily executing SQL UPDATE immediately.
UPDATE products SET name = ?, ..., version = ? WHERE id = ? AND version = ?
COMMIT
```

This is illustrative SQL only. **Dirty checking determines whether there are changes to synchronize; the column list in the `UPDATE` statement depends on the JPA provider and configuration.** For example, Hibernate may update multiple columns even if only one attribute was modified; optimizing with `@DynamicUpdate` is a Hibernate-specific feature, not a mandatory JPA specification requirement.

```mermaid
sequenceDiagram
    participant Client as Controller
    participant Service
    participant Repo as Repository
    participant PC as Persistence context
    participant DB as Database
    Client->>Service: update(id, request)
    Note over Service: Start write transaction
    Service->>Repo: findById(id)
    Repo->>DB: SELECT
    DB-->>Repo: Row data
    Repo-->>PC: Managed entity
    Repo-->>Service: Product
    Service->>PC: product.rename(), changePrice()
    Note over PC: Track modified state
    PC->>DB: UPDATE on flush/commit
    DB-->>Service: Success or failure
    Note over Service: Commit or rollback
    Service-->>Client: Result
```

## 2. Separating Responsibilities Across Repository, Service, and Entity

A maintainable design has three layers of responsibility:

1. **Repository** defines how to find the entity to update: by `id`, by business criteria, or with associations that need to be preloaded.
2. **Service** opens the transaction, verifies existence and permissions, coordinates business rules, and handles errors at the application boundary.
3. **Entity** provides methods that express intentional changes, such as `rename`, `changePrice`, `deactivate`, instead of allowing every caller to mutate all fields directly.

The benefit of well-named entity methods is centralizing invariant rules, preventing invalid states, and revealing *business intent*. Using setters is not wrong from a JPA perspective, but operations governed by rules should be encapsulated in the entity or an appropriate domain service.

### 2.1. Defining an Entity with Update Rules

Example using Java 17+, Spring Data JPA, and `jakarta.persistence`:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false, length = 120)
    private String name;

    @Column(nullable = false, precision = 15, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active = true;

    protected Product() { // Constructor for JPA
    }

    public Product(String name, BigDecimal price) {
        rename(name);
        changePrice(price);
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Product name must not be blank");
        }
        String normalized = newName.strip();
        if (normalized.length() > 120) {
            throw new IllegalArgumentException("Product name exceeds 120 characters");
        }
        this.name = normalized;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() <= 0) {
            throw new IllegalArgumentException("Price must be greater than 0");
        }
        this.price = newPrice;
    }

    public void deactivate() {
        this.active = false;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public boolean isActive() { return active; }
}
```

`@Version` supports **optimistic locking** under concurrent updates (section 6). Mutation methods do not save directly to the DB: they only adjust object state. JPA performs synchronization because the object is *managed*.

### 2.2. Focusing the Repository on Queries

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository extends JpaRepository<Product, Long> {
    // Provides findById, findAll, save, ...
    // Queries by business criteria can be added as needed.
}
```

It is not strictly necessary to define `updateName(...)` or `updatePrice(...)` in the Repository for every situation. For operations changing an aggregate with multiple rules, the Repository only needs to return a managed entity so the service can invoke methods on the entity.

### 2.3. Wrapping Both Loading and Modifying in a Transaction

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;

public record UpdateProductRequest(
    @NotBlank @Size(max = 120) String name,
    @NotNull @Positive BigDecimal price
) {}

public record ProductView(Long id, String name, BigDecimal price, boolean active) {
    public static ProductView from(Product p) {
        return new ProductView(p.getId(), p.getName(), p.getPrice(), p.isActive());
    }
}
```

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {
    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public ProductView replace(Long productId, UpdateProductRequest request) {
        Product product = products.findById(productId)
            .orElseThrow(() -> new ProductNotFoundException(productId));

        product.rename(request.name());
        product.changePrice(request.price());

        // No need for products.save(product) when product is managed.
        return ProductView.from(product);
    }

    @Transactional
    public void deactivate(Long productId) {
        Product product = products.findById(productId)
            .orElseThrow(() -> new ProductNotFoundException(productId));
        product.deactivate();
    }
}
```

```java
public class ProductNotFoundException extends RuntimeException {
    public ProductNotFoundException(Long id) {
        super("Product not found: " + id);
    }
}
```

In an HTTP API, the controller can call `productService.replace(id, request)` from a `@PutMapping("/{id}")`, using `@Valid @RequestBody UpdateProductRequest` to validate input data. An exception handler can map `ProductNotFoundException` to **404**, validation errors to **400**, and version conflicts to **409**. This is an HTTP/application responsibility and does not need to be placed in the Repository itself.

**Key point:** `@Transactional` resides on the public service method invoked through the Spring proxy. If `@Transactional` is placed on a `private` method or invoked within the same object (*self-invocation*), the standard proxy mechanism does not create a new transaction as expected. The transaction must remain active while **loading and modifying** the entity.

## 3. Dirty Checking, Flush, and Commit Mechanisms

After `findById`, the JPA provider places the entity into the persistence context. When the entity changes, the provider detects differences compared to the loaded state (the implementation may use snapshots or bytecode enhancement). SQL is executed at an appropriate **flush** point; commit typically triggers a flush if changes are not yet synchronized.

Distinguishing the milestones:

| Operation | Role |
| --- | --- |
| `product.rename(...)` | Mutates in-memory state of the managed object; does not guarantee immediate SQL execution |
| `EntityManager.flush()` | Requests synchronization of pending changes to the DB; **does not commit** the transaction |
| `Transaction commit` | Completes the transaction successfully; changes are committed |
| `Transaction rollback` | Undoes DB changes within the transaction, including SQL already sent during flush |
| `EntityManager.clear()` / closing context | Managed entities become detached; subsequent changes are not tracked by the old context |

```java
@Transactional
public void changeAndValidate(Long id, BigDecimal price) {
    Product product = products.findById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));

    product.changePrice(price);
    entityManager.flush(); // Used when DB constraint errors need to be detected right here.

    // Transaction is still open. If a subsequent error occurs, it can still roll back.
}
```

Only call `flush()` when there is a clear need, such as detecting database constraint errors before the next step, coordinating queries that depend on new data, or needing an updated version value. Frequent flushing increases overhead. Unless there is a specific reason, letting the transaction flush/commit automatically is the normal choice.

An entity that is loaded and reassigned the exact same old value usually does not require a SQL `UPDATE` if the provider determines there is no change; however, you should not infer the number of SQL statements solely from the number of setters called. Inspect the actual SQL if optimizing performance.

## 4. Designing Full Updates and Partial Updates

**Full replacement** (usually associated with HTTP `PUT`) may require all updatable fields to be provided. In the `replace(...)` example, `name` and `price` are mandatory; `active`, `id`, and `version` cannot be directly modified by the client through this DTO.

**Partial update** (usually associated with HTTP `PATCH`) modifies only the specified attributes. You must distinguish three states for each field: omitted, value provided, and `null` provided to clear the value if the business rules allow it.

For **non-nullable** fields such as `name` and `price`, a simple DTO can establish the convention that `null` means *do not update*:

```java
public record PatchProductRequest(String name, BigDecimal price) {}

@Transactional
public ProductView patch(Long id, PatchProductRequest request) {
    Product product = products.findById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));

    if (request.name() != null) {
        product.rename(request.name());
    }
    if (request.price() != null) {
        product.changePrice(request.price());
    }
    return ProductView.from(product);
}
```

The example above **does not distinguish an omitted field from a field sent with JSON `null`**, so it is only appropriate when API conventions permit this. If an entity has a nullable `description` and the client needs to explicitly clear the description with `null`, use a data model that recognizes *field presence* (such as a tri-state wrapper or checking key presence via a JSON tree), and validate each branch. Avoid using `BeanUtils.copyProperties`, bulk-update mappers, or binding the entire DTO without controlling which fields are allowed to change.

Example payload:

```json
{
  "price": 149000.00
}
```

The request above changes only the price. `name` retains its value in the managed entity loaded from the DB; there is no need to construct another `Product` with all old attributes to pass to `save()`.

## 5. Why Not Update Using an Entity Constructed from the Request?

A common design mistake:

```java
// DO NOT use for partial update requests.
Product product = new Product(request.name(), request.price());
// Assign the old id to the new object (if there is a way to do so).
products.save(product);
```

The new object is not the loaded, managed entity. Calling `save()` on an entity with an existing ID typically results in a `merge` under Spring Data JPA's mechanism, depending on the new-entity detection strategy. `merge` **copies state** from the detached object into a managed instance and returns that instance; the input object does not become managed itself. If the object only contains partial data, missing fields, `null`s, collections, or associations may be overwritten unintentionally.

When you genuinely need to handle a detached entity:

```java
Product managedCopy = entityManager.merge(detachedProduct);
// managedCopy is the managed instance; detachedProduct remains detached.
```

`merge` has legitimate use cases, but it is not the default update API for standard CRUD requests. The **load → validate → mutate** pattern helps control modification permissions, execute business logic against current data, and reduce the risk of losing fields. For an already managed entity, `products.save(product)` is usually redundant, even though it may still work.

### 5.1. Identifying a Managed Object

```java
Product product = entityManager.find(Product.class, id);
boolean managed = entityManager.contains(product); // true if found and still in context

entityManager.detach(product);
boolean stillManaged = entityManager.contains(product); // false
```

`contains(null)` returns `false`; check for null before invoking methods on the entity. When the persistence context ends, the retrieved entity can be used for display, but subsequent changes will not be saved automatically. Avoid mutating entities in the controller while expecting a prior repository call to have kept a write transaction open.

## 6. Concurrent Updates and Optimistic Locking

Suppose two requests read the same product with `version = 7`:

1. Request A loads price 100 and wants to change it to 110.
2. Request B also loads version 7 and wants to change it to 120.
3. A flushes/commits successfully, incrementing version to 8.
4. B attempts to update based on version 7; the update condition no longer matches the version and JPA throws an optimistic locking error.

```java
@Version
private Long version;
```

With a version column, the update statement includes a condition on the version, conceptually:

```sql
UPDATE products
SET price = ?, version = 8
WHERE id = ? AND version = 7;
```

If the number of updated rows does not match, the provider raises an error; Spring may translate this into `ObjectOptimisticLockingFailureException` or a related exception. Conflict handling must match business requirements: return **HTTP 409 Conflict**, ask the client to reload fresh data, or apply a bounded retry strategy if the operation is safe and idempotent to rerun.

**Do not automatically retry an update based on stale user intent** if a fresh load might alter the business decision. For APIs that need to prevent stale updates from a client that read data long ago, you can use ETag/`If-Match` or a version field in the request, checking the client-supplied value against the current version *before modifying*; `@Version` at the DB alone does not fully replace this check if a new request reloads the entity and overwrites changes the client has not seen.

Additionally, optimistic locking protects entities with `@Version` participating in the update; it does not automatically resolve every conflict when updating child entities or multiple separate aggregates. If an operation modifies both parent and children, design consistency boundaries and versioning accordingly.

## 7. Updating Relationships Within an Aggregate

For entities with relationships, you must modify the **owning side** and maintain both sides of the relationship in memory if the mapping is bidirectional.

```java
@Entity
public class PurchaseOrder {
    @Id @GeneratedValue
    private Long id;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL, orphanRemoval = true)
    private List<OrderItem> items = new ArrayList<>();

    public void addItem(OrderItem item) {
        items.add(item);
        item.assignTo(this); // Set @ManyToOne owning side.
    }

    public void removeItem(OrderItem item) {
        if (items.remove(item)) {
            item.assignTo(null);
        }
    }
}

@Entity
public class OrderItem {
    @Id @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    private PurchaseOrder order;

    void assignTo(PurchaseOrder order) {
        this.order = order;
    }
}
```

*The abbreviated classes above require a JPA constructor, imports, and business attributes for real-world use.* When a `PurchaseOrder` is managed, calling `order.addItem(...)` or `order.removeItem(...)` inside a transaction allows JPA to detect relationship changes according to the mapping. With `orphanRemoval = true`, removing an item from the relationship can lead to **deleting the child record** upon flush. Only enable that option if it matches the business semantics.

Do not arbitrarily replace the entire collection with a new list mapped from the request: doing so can lose persistent collection metadata, causing JPA to process unintended relationship changes or insert/delete rows unexpectedly. Instead, compare existing IDs, locate elements to add/update/remove, and invoke aggregate methods. For large associations, evaluate the cost of loading the collection and consider a dedicated design as appropriate.

## 8. When to Use `@Modifying` Bulk Updates?

Managed-entity updates are suitable when you need to read current state, verify invariants, execute domain methods, callbacks, or concurrency control via `@Version`. Conversely, **bulk updates** are suitable for simple operations across many rows without needing per-entity business logic.

```java
public interface ProductRepository extends JpaRepository<Product, Long> {
    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("update Product p set p.active = false where p.id in :ids")
    int deactivateAllByIds(@Param("ids") Collection<Long> ids);
}
```

This method must be called within a write transaction, for example from a `@Transactional` service. It can reduce the number of round trips compared to loading each entity individually, but **JPQL bulk updates go directly to the DB, bypassing dirty checking of managed instances, not automatically triggering entity callbacks, and not automatically incrementing `@Version`**. Consequently, instances already loaded in the persistence context may become stale after a bulk update.

`flushAutomatically = true` requests flushing pending changes before executing the query; `clearAutomatically = true` clears the persistence context after the query to reduce the risk of reading stale data, while also turning currently held entities into detached ones. You must understand these consequences before combining bulk updates with other operations in the same transaction. If version protection is required in a bulk update, you must explicitly design the version condition and increment, or return to the managed-entity approach.

| Case | Preferred approach | Reason |
| --- | --- | --- |
| Updating a product with business validation | Load managed entity and call domain method | Easy to enforce invariants and permissions |
| Editing a subset of attributes, preserving others | Load managed entity and apply controlled patch | Prevents data loss from omitted fields |
| Updating an aggregate with child relationships | Modify entity and relationship helpers inside transaction | Maintains bidirectional sync and lifecycle |
| Flipping a simple flag on thousands of products | Consider bulk update | Avoids loading thousands of entities when per-row logic is unneeded |
| Synchronizing a detached object with full controlled state | Consider intentional `merge` | Must understand state copying and the returned instance |

## 9. Common Implementation Mistakes

**Missing write transaction.** Calling `findById` separately and modifying the object elsewhere can leave the entity detached. Put the entire find-and-modify workflow inside a `@Transactional` service method invoked via proxy. Do not rely on Open Session in View to sustain write behavior.

**Using `@Transactional(readOnly = true)` for updates.** This signals a read transaction intent; depending on the provider and Spring integration, flushing may be optimized away or disabled. Use a write transaction for operations that update data.

**Calling `save()` to "force update" a managed entity.** In the managed model, changes are flushed with the transaction. If no SQL is emitted, check the transaction, managed status, whether data actually changed, and flush configuration before adding `save()`.

**Mapping the entire request onto the entity, including ID, version, and relationships.** Input DTOs must whitelist editable attributes. ID and `@Version` should not be assigned directly from the request like regular fields; `@Version` is managed by JPA.

**Forgetting lazy association loading boundaries.** Relationship updates should occur inside a transaction; if multiple associations are needed, design an appropriate fetch query to avoid N+1, rather than fetching the entire graph by default.

**Not handling concurrent data.** When multiple users write to the same record, consider `@Version`, conflict policies, and HTTP preconditions. A transaction only guarantees atomicity for its own operation; it does not automatically prevent all lost-update scenarios.

**Confusing `flush()` with `commit()`.** `flush()` sends SQL, but the transaction can still roll back. Do not announce a task as durable simply because a flush succeeded.

**Mixing bulk updates with open managed entities.** The same record may hold stale state in memory; consider flush/clear or separating transactions along business boundaries.

## 10. How to Verify Update Behavior

In integration tests, you can create a product, invoke the service within an appropriate transaction, and then **flush, clear, and reload from the DB** to verify the data was actually persisted; if you only inspect the managed object itself, the result may reflect memory rather than the DB.

```java
// Illustrates verification inside a transactional integration test.
Product created = products.save(new Product("Pen", new BigDecimal("10000")));
Long id = created.getId();
entityManager.flush();
entityManager.clear();

service.replace(id, new UpdateProductRequest("Ballpoint pen", new BigDecimal("12000")));

entityManager.flush();
entityManager.clear();

Product reloaded = products.findById(id).orElseThrow();
assertEquals("Ballpoint pen", reloaded.getName());
assertEquals(0, new BigDecimal("12000").compareTo(reloaded.getPrice()));
```

If the service uses an independent transaction in a test without an outer transaction, it has typically committed once the service returns. If the test uses `@Transactional`, the service may participate in the test's own transaction; therefore, the pattern above explicitly flushes/clears and accounts for the test framework's default rollback. A separate concurrency test should use **two independent transactions/persistence contexts** to verify that updates on a stale version are rejected.

With managed-entity updates, the core design criteria are: **retrieve the right object in a write transaction, mutate through controlled business APIs, let the persistence context synchronize, and proactively handle concurrency and entity lifecycle**. Understanding these four points keeps update methods in services and Repositories concise, preserves invariants, and avoids most data-overwrite bugs caused by operating on detached entities.
