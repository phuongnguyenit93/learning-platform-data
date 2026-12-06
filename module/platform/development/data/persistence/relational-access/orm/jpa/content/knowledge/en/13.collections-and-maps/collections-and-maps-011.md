# Preserving Collection Management When Entities Are Tracked in JPA

In JPA, a **managed** entity (currently tracked inside a *persistence context*) can contain `List`, `Set`, or `Map` fields mapped to the database. While the entity is managed, these collections are not merely "Java variables holding data": the JPA provider can use them to **track changes, store snapshots, perform lazy loading, and decide what SQL to emit on flush**.

Consequently, the following operation, though valid Java syntax, can cause errors or unpredictable ORM behavior:

```java
order.setLines(new ArrayList<>(incomingLines));
```

In many mappings—especially with Hibernate and `orphanRemoval = true`—**replacing the entire collection object** on a managed entity can drop the reference to the collection the provider is tracking. A much safer approach is **keeping the entity's existing collection object and modifying its contents through controlled methods**.

> **Core principle:** Once an entity is managed, let the ORM continue managing its mapped collection. Add, modify, or remove elements on the existing collection; avoid assigning a new collection instance to the field. For bidirectional relationships, update the owning side properly; with `orphanRemoval`, distinguish "unlinking" from "deleting the child entity".

This lesson focuses on that topic within the **Collections and Maps** chapter of ORM/JPA: managed collection mechanics, differences between entity collections and value collections, invariant-protecting APIs, merge/detached scenarios, `Map`s, SQL performance, and troubleshooting common errors. Examples use `jakarta.persistence` APIs along with certain Hibernate-specific behaviors; where behavior depends on the provider, the lesson notes it explicitly.

## 1. How Does JPA Manage an Entity Containing a Collection?

Suppose an order has multiple product lines:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}
}
```

On the Java side, `lines` has interface type `List<OrderLine>`. Yet after JPA loads `PurchaseOrder` from the database, Hibernate may substitute a custom collection type such as `PersistentBag`, `PersistentList`, or other wrappers depending on the mapping. For `Set` or `Map`, the provider uses corresponding wrappers.

Implications:

- A collection may **not be fully loaded yet** if the mapping is `LAZY`.
- The provider may keep a **snapshot** to track which elements were added, removed, or modified.
- Operations like `add`, `remove`, `put`, or `clear` can be recorded by the provider to synchronize at `flush`.
- The provider decides how to emit `INSERT`, `DELETE`, and `UPDATE` for the associated table based on mapping, entity state, and how changes occurred.
- Exact wrapper implementations are ORM internals; applications should code against `List`, `Set`, or `Map` interfaces rather than depending directly on Hibernate class names.

### Three States to Distinguish

| Owner State | In-Memory Collection | What Happens on Modification? |
|---|---|---|
| **New/transient** | Usually `ArrayList`, `HashSet`, `HashMap` initialized by code | Only modifies object state; owner must be persisted with appropriate mapping/cascade to save. |
| **Managed** | Provider may attach wrapper and snapshot to the persistence context | Mapping-compatible changes can be detected and written on flush. |
| **Detached** | Object is no longer tracked by the current context | Editing the collection does not emit SQL automatically; work with a managed instance or merge properly. |

When code writes:

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, 100L);
List<OrderLine> lines = order.getLines();
```

treat `lines` as **a persistent collection belonging to the managed order's state**. That is what "preserving collection management" means: business code uses the collection while the ORM retains ownership of tracking and synchronizing it.

## 2. Mutating Collection Contents vs. Replacing the Collection Object

The two snippets below behave very differently on a managed entity.

**Updating the existing collection's contents:**

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, orderId);

order.getLines().add(newLine);
order.getLines().remove(oldLine);
```

**Replacing the entire field reference:**

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, orderId);

order.setLines(new ArrayList<>(requestLines));
```

The first uses the collection attached to the entity, letting the provider track operations. The second points the `lines` field to a different Java object. This can:

1. Leave the old wrapper/snapshot unreferenced by the entity.
2. Force the provider to re-infer diffs across the entire collection.
3. Trigger Hibernate-specific errors if the old collection uses `orphanRemoval = true` or related orphan-deletion strategies.
4. Fail to update the owning side in bidirectional relationships if new elements do not have their parent assigned.
5. Emit more `DELETE`/`INSERT`s than expected, especially with element collections or certain lists/bags.
6. Lose managed child objects and tracked state if the incoming list holds detached or unpersisted objects.

**Beware of absolute claims:** JPA does not define a universal rule saying "every assignment of a new collection is illegal." Some providers or mappings can handle reference replacement in certain scenarios. However, for business code meant to behave predictably on managed entities, **mutating the existing collection through domain APIs** is far easier to control.

### Visualizing the Collection Lifecycle

```mermaid
flowchart TD
    A[Entity loaded into persistence context] --> B[Provider tracks collection and state]
    B --> C{How does the application mutate it?}
    C -->|add/remove/put on existing collection| D[Provider records changes per mapping]
    C -->|Assign brand-new collection object| E[Old collection may become dereferenced]
    D --> F[Flush: compute SQL to execute]
    E --> G[Harder delta tracking; possible orphan collection error]
    F --> H[Commit or rollback]
```

## 3. Complete Example: `PurchaseOrder` Managing `OrderLine`s

Suppose business rules require:

- An `OrderLine` belongs to only one `PurchaseOrder`.
- Removing a line from an order means **deleting that line from the database**.
- Each line has an ID and can update its quantity independently.
- External code cannot directly replace the owner's `List<OrderLine>` object.

This design can use `@OneToMany(mappedBy = "order", cascade = ALL, orphanRemoval = true)`.

### 3.1. Aggregate Owner Entity

```java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() {
        return id;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(OrderLine line) {
        Objects.requireNonNull(line, "line");
        if (line.getOrder() != null && line.getOrder() != this) {
            throw new IllegalStateException("Line belongs to another order");
        }
        if (!lines.contains(line)) {
            lines.add(line);
        }
        line.attachTo(this);
    }

    public void removeLine(OrderLine line) {
        Objects.requireNonNull(line, "line");
        if (lines.remove(line)) {
            line.attachTo(null);
        }
    }
}
```

Here:

- The collection field is **initialized once** when the entity is instantiated.
- There is no public `setLines(List<OrderLine>)` setter.
- The getter returns an unmodifiable view preventing external code from mutating the collection directly; edits go through `addLine`/`removeLine`.
- Methods operate **on the existing `lines` instance**, never writing `this.lines = new ArrayList<>(...)`.
- When adding/removing, helpers also update the owning `OrderLine.order` field.
- `orphanRemoval = true` means **deleting the child entity** when removed from the owning association, not just setting the FK to `NULL`.

A minimal child entity:

```java
import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku", nullable = false, length = 50)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(String sku, int quantity) {
        this.sku = Objects.requireNonNull(sku);
        changeQuantity(quantity);
    }

    public Long getId() { return id; }
    public PurchaseOrder getOrder() { return order; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }

    void attachTo(PurchaseOrder parent) {
        this.order = parent;
    }

    public void changeQuantity(int newQuantity) {
        if (newQuantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        this.quantity = newQuantity;
    }
}
```

Both classes assume each `OrderLine` has one owner at a time and is deleted when removed from the order. With `orphanRemoval = true`, **do not transfer a tracked `OrderLine` from an old order to a new order** by removing from the old collection and adding to the new collection if the business really intends to keep the same row; removing from the owner can schedule the entity for deletion. If business rules require moving children across parents, consider a model **without orphan removal** and an explicit ownership-transfer API.

### 3.2. Creating an Order with New Lines

```java
@Transactional
public void createOrder(EntityManager em) {
    PurchaseOrder order = new PurchaseOrder();

    order.addLine(new OrderLine("SKU-A", 2));
    order.addLine(new OrderLine("SKU-B", 1));

    em.persist(order);
}
```

Because `cascade = CascadeType.ALL` includes `PERSIST`, persisting `order` can persist the lines already added to the collection. The `order_id` column in `order_lines` is determined by the owning side `OrderLine.order`, already set by the helper.

Illustrative SQL:

```sql
INSERT INTO purchase_orders (version) VALUES (?);

INSERT INTO order_lines (order_id, sku, quantity)
VALUES (?, 'SKU-A', 2);

INSERT INTO order_lines (order_id, sku, quantity)
VALUES (?, 'SKU-B', 1);
```

This illustrative SQL does not reflect exact statement counts, column names, or ordering of every provider. With `IDENTITY`, SQL may need to execute early to generate IDs.

### 3.3. Adding a Line When the Order Is Already Managed

```java
@Transactional
public void addItem(EntityManager em, Long orderId) {
    PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    order.addLine(new OrderLine("SKU-C", 3));
    // Do not call order.setLines(...).
    // Cascade PERSIST and the transaction synchronize the child entity.
}
```

Once the collection and owning side are updated, JPA can insert the new line on flush.

### 3.4. Removing a Line When the Order Is Already Managed

```java
@Transactional
public void removeItem(EntityManager em, Long orderId, Long lineId) {
    PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    OrderLine found = order.getLines().stream()
        .filter(line -> lineId.equals(line.getId()))
        .findFirst()
        .orElseThrow(() ->
            new IllegalArgumentException("Line not in order")
        );

    order.removeLine(found);
    // orphanRemoval = true -> deletes OrderLine from database on flush.
}
```

When a line is removed from the collection with `orphanRemoval = true`, the provider can emit:

```sql
DELETE FROM order_lines WHERE id = ?;
```

No new list needs to replace the collection to express "that line is gone". Remove the exact **element** and let the managed collection remain tracked.

## 4. Why Are Helper Methods Important?

In bidirectional relationships:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;

@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

**The owning side** is `OrderLine.order`. If you add a child to the inverse collection without setting its parent:

```java
order.getLines().add(newLine);
// newLine.getOrder() is still null
```

the object graph is inconsistent and the foreign key may not be written properly.

Conversely, if you only call:

```java
newLine.attachTo(order);
```

the owning side is populated, yet `order.lines` in memory may not contain the new line yet, causing confusing behavior if subsequent code iterates over the collection.

A good helper achieves both:

1. **Preserves the managed collection** instance.
2. **Updates the owning side** of the relationship properly.

For unidirectional relationships, there are not two sides to synchronize. For bidirectional many-to-many relationships, likewise identify the owning side and design appropriate helpers rather than assuming calling `add` on either side generates SQL.

## 5. Hibernate Error: Collection Dereferenced with `orphanRemoval`

A common symptom when code replaces a collection reference on a managed owner is a message like:

```text
A collection with cascade="all-delete-orphan"
was no longer referenced by the owning entity instance
```

This message comes from **Hibernate**, not a standard exception name JPA mandates every provider to throw. It typically occurs when Hibernate was managing a collection with orphan-removal, and then the owner's field was reassigned to a new collection object, leaving the old wrapper no longer referenced by the owner as expected.

Example not to apply directly to managed entities:

```java
@Entity
public class PurchaseOrder {

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    public void setLines(List<OrderLine> incoming) {
        this.lines = incoming; // Risky with managed collections.
    }
}
```

The operation looks like "replacing contents", yet in Java it **replaces the object field**:

```text
Before: order.lines ---> Hibernate persistent collection wrapper
After:  order.lines ---> new ArrayList<...>
                         |
                         +-- old wrapper no longer in field
```

The provider may no longer be able to treat the change as a normal update to the collection it was tracking.

### Safer Alternative Pattern

Do not expose a setter for the whole collection:

```java
public void addLine(OrderLine line) { /* update on lines */ }

public void removeLine(OrderLine line) { /* update on lines */ }
```

If business logic genuinely requires **replacing all contents**, define what happens to each element:

- Which elements keep their ID and only update fields?
- Which elements are new?
- Which elements are deleted?
- Can any elements move to another owner?
- Does the collection use a `List` whose order is meaningful?
- Are cascade and orphan removal enabled?

Do not assume `clear(); addAll(incoming);` is always right. With entity collections and orphan removal, it can delete/destroy elements meant to be retained, or collide with entities already scheduled for deletion.

## 6. `clear()`, `addAll()`, and Diff-Based Synchronization

When told "do not replace the collection reference", many developers substitute:

```java
this.lines.clear();
this.lines.addAll(incoming);
```

Reference-wise, this keeps the existing collection object. However, **keeping the reference is a technical condition, not enough by itself to ensure business correctness**.

### With `@ElementCollection`

For example, a list of pure-value label codes:

```java
@ElementCollection
@CollectionTable(
    name = "product_labels",
    joinColumns = @JoinColumn(name = "product_id")
)
@Column(name = "label", nullable = false)
private Set<String> labels = new HashSet<>();
```

If the requirement is "replace the entire label set", you can write:

```java
public void replaceLabels(Collection<String> newLabels) {
    Objects.requireNonNull(newLabels);

    labels.clear();
    for (String label : newLabels) {
        labels.add(Objects.requireNonNull(label));
    }
}
```

This is a **value collection**, not independent entities with IDs. The provider may delete and reinsert one or more rows of the collection table, depending on mapping and tracking.

For large sets where only a few elements differ, you can apply a delta update to minimize changes:

```java
public void synchronizeLabels(Set<String> wanted) {
    Objects.requireNonNull(wanted);

    labels.removeIf(existing -> !wanted.contains(existing));
    for (String value : wanted) {
        labels.add(Objects.requireNonNull(value));
    }
}
```

This can still trigger collection loading and SQL depending on the provider. "Fewer Java operations" does not automatically mean "fewer SQL statements" across every mapping.

### With Entity Collections and Orphan Removal

Suppose a request carries IDs of existing `OrderLine`s alongside data for new lines. Calling `clear()` may mark managed `OrderLine`s for deletion via orphan removal before the application tries to add them back.

Instead, **synchronize by ID**:

1. Determine which existing IDs to keep.
2. For retained lines, update fields on **the managed entity**, rather than substituting another object with the same ID.
3. For lines truly removed, call `removeLine` so orphan removal handles them.
4. For new lines without IDs, call `addLine(new OrderLine(...))`.
5. Maintain the owning side and invariants like positive quantities.

An illustrative skeleton:

```java
public void applyChanges(
        Map<Long, Integer> quantitiesByExistingLineId,
        List<NewLineCommand> newLines) {

    Set<Long> wantedIds = quantitiesByExistingLineId.keySet();

    List<OrderLine> obsolete = lines.stream()
        .filter(line -> line.getId() != null)
        .filter(line -> !wantedIds.contains(line.getId()))
        .toList();

    for (OrderLine line : obsolete) {
        removeLine(line);
    }

    for (OrderLine line : lines) {
        Long id = line.getId();
        if (id != null && quantitiesByExistingLineId.containsKey(id)) {
            line.changeQuantity(quantitiesByExistingLineId.get(id));
        }
    }

    for (NewLineCommand input : newLines) {
        addLine(new OrderLine(input.sku(), input.quantity()));
    }
}
```

Assume `NewLineCommand` is a DTO with `sku()` and `quantity()`. This snippet expresses **the semantics "the submitted list of old IDs is the list to retain"**, not a universal API; validate that IDs belong to the order, reject duplicates, check versions/authorization, and handle ordering per business rules. In particular, a `PATCH` request editing a single line **must not** be interpreted as replacing the whole collection and deleting the remaining lines.

## 7. When Can a Collection Be Created or Reassigned?

There are three distinct situations.

### 7.1. New, Unmanaged Entity

```java
public PurchaseOrder() {
    this.lines = new ArrayList<>();
}
```

Initializing a collection for a new entity is normal. Inside constructors/factories you can populate initial contents provided relationships and invariants are preserved. Before JPA adopts the entity, the provider has not attached a tracking wrapper to it yet.

Even so, avoid public setters accepting arbitrary lists if the class will be used after entities are loaded. A public setter is easily called accidentally once the entity is managed.

### 7.2. Managed Entity

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
order.addLine(new OrderLine("X", 1));
```

Prefer keeping the existing collection. This is the core case of this lesson.

### 7.3. Detached Entity

```java
PurchaseOrder detached = loadAndCloseContext();
detached.addLine(new OrderLine("X", 1));
```

These operations only modify the detached object. When saving changes, do not assume modifying `detached` updates the database automatically. Open a new transaction, load the managed owner, and apply the business command; or use `merge` with proper semantics when appropriate.

In Hibernate, a collection wrapper tied to a closed session may not behave freely like a plain list in all situations, especially if uninitialized when the session closed. Editing detached objects with large object graphs requires an explicit plan.

## 8. `EntityManager.merge()` Does Not Turn the Detached Instance Managed

A common mistake:

```java
PurchaseOrder detached = ...; // detached from persistence context
entityManager.merge(detached);

detached.getLines().add(new OrderLine("SKU-Z", 2));
```

In JPA, `merge` **returns a managed instance** and copies state according to merge rules. It does not make the original `detached` reference managed. Edits to `detached` after `merge` are not automatically tracked.

More accurately:

```java
PurchaseOrder managed = entityManager.merge(detached);
managed.addLine(new OrderLine("SKU-Z", 2));
```

Even then, merging a detached object graph with incomplete collections or mixed entity states can trigger unintended updates/deletes, especially when mappings use cascade `MERGE` and orphan removal.

### A Clearer Pattern for Update APIs

Instead of deserializing a whole entity from a request and calling `merge`:

```java
@Transactional
public void updateQuantity(Long orderId, Long lineId, int quantity) {
    PurchaseOrder order = entityManager.find(
        PurchaseOrder.class, orderId);

    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    OrderLine line = order.getLines().stream()
        .filter(candidate -> lineId.equals(candidate.getId()))
        .findFirst()
        .orElseThrow(() ->
            new IllegalArgumentException("Line not found in order")
        );

    line.changeQuantity(quantity);
}
```

Load the **managed aggregate**, validate ownership, and mutate the existing entity/collection. The API does not need to submit a complete `List<OrderLine>` just to update one line's quantity.

## 9. `@ElementCollection`: Value Collections Are Also Tracked

Beyond entity associations, JPA supports collections of scalars or `@Embeddable`s via `@ElementCollection`.

Example of a customer's alternate emails:

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "customer_emails",
        joinColumns = @JoinColumn(name = "customer_id")
    )
    @Column(name = "email_address", nullable = false, length = 254)
    private Set<String> alternateEmails = new HashSet<>();

    protected Customer() {}

    public void addAlternateEmail(String email) {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Email required");
        }
        alternateEmails.add(email.trim());
    }

    public void removeAlternateEmail(String email) {
        alternateEmails.remove(email);
    }

    public Set<String> getAlternateEmails() {
        return Collections.unmodifiableSet(alternateEmails);
    }
}
```

Illustrative schema:

```sql
CREATE TABLE customer_emails (
    customer_id BIGINT NOT NULL,
    email_address VARCHAR(254) NOT NULL,
    PRIMARY KEY (customer_id, email_address),
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

Here each email is **a value owned by `Customer`**, not an entity with its own ID. Removing an email from the collection can delete a row from the collection table; deleting `Customer` removes collection values according to the owner's lifecycle.

An `@ElementCollection` may use an auxiliary table, yet **its elements still lack independent entity lifecycles**. Do not call `entityManager.remove(email)` to delete a string; modify the owner's collection instead.

### Why Still Preserve the Collection Wrapper?

Because the provider tracks changes on value elements too. Whether using `Set<String>` or `List<SomeEmbeddable>`, replacing the whole collection object in a managed field can force the ORM to reprocess mappings and snapshots. Mutating the existing instance through a clear API is much easier to maintain.

## 10. `List`, `Set`, and `Map`: How Java Structures Affect Mapping

| Type | Meaning in Java | JPA Considerations |
|---|---|---|
| `List<E>` | Access order, allows duplicates under `List` contract | To persist **durable order**, consider `@OrderColumn` or another approach; SQL behavior depends on mapping. |
| `Set<E>` | No duplicate elements per `equals`/`hashCode` | Stable equality is crucial, especially for entities with post-persist generated IDs. |
| `Map<K,V>` | Access elements by key, each key unique | Must specify where the key lives: entity attribute, separate key column, or entity key. |
| `Collection<E>` | Generalizes add/remove/iterate operations | Ordering, duplicates, and ORM tracking depend on the specific mapping. |

Switching `List` to `Set` is not just a "code optimization":

- `Set` demands an appropriate `equals/hashCode` strategy.
- `List` may need business-stable ordering, distinct from unguaranteed SQL order.
- `Map` demands stable key identification rules.
- Mappings and SQL for insert/remove/reorder can differ substantially.

Pick the collection type from business semantics first, then tune performance and provider settings.

## 11. Ordered `List`: `@OrderBy` vs. `@OrderColumn`

A `List<OrderLine>` does not guarantee the database returns the same order unless the mapping defines an ordering strategy. Two mechanisms are easily confused:

**Sorting on read by attribute:**

```java
@OneToMany(mappedBy = "order")
@OrderBy("lineNumber ASC")
private List<OrderLine> lines = new ArrayList<>();
```

`@OrderBy` sorts based on attribute values in the entity/embeddable and does not implicitly create a column for JPA to store `List` positions.

**Storing collection positions in a column:**

```java
@OneToMany
@JoinColumn(name = "order_id")
@OrderColumn(name = "display_position")
private List<OrderLine> lines = new ArrayList<>();
```

This is a **unidirectional mapping variant** illustrating `@OrderColumn`; it is not a drop-in snippet to copy onto the `mappedBy` mapping above. When `@OrderColumn` is used, JPA manages position values in the appropriate table, and reordering can emit multiple `UPDATE`s.

**Related lesson:** preserving the collection instance during a reorder does not make reordering free. Operations like `remove(index)` or `add(index, value)` may require updating other positions. If display positions have business meaning, check actual data and SQL.

## 12. `Set`, Entity Equality, and Auto-Generated IDs

Example:

```java
@OneToMany(mappedBy = "order")
private Set<OrderLine> lines = new HashSet<>();
```

`HashSet` checks duplicates using `equals` and `hashCode`. If an entity gets its ID after `persist`, writing:

```java
@Override
public int hashCode() {
    return Objects.hash(id); // id changes from null to a value after persist
}
```

can cause failures if the hash code changes **after the element is already in the `Set`**. Then `remove`/`contains` may not work as expected, leaving collection state difficult to synchronize.

There is no single `equals/hashCode` recipe suitable for every JPA entity, especially considering proxies, generated IDs, and business keys. Pick a consistent strategy, avoid computing hashes from fields that mutate after insertion into a `Set`, and understand ID state before/after `persist`.

With `@ElementCollection Set<String>`, strings are immutable so things are simpler. With a mutable `Set<Embeddable>`, mutating fields used in `hashCode` while the object sits in the `Set` also breaks lookups.

### Do Not Abuse `equals` for Arbitrary Business ID Matching

If an API wants to remove `OrderLine` ID 12, the safe approach is finding it by ID:

```java
OrderLine target = lines.stream()
    .filter(line -> Long.valueOf(12L).equals(line.getId()))
    .findFirst()
    .orElseThrow();

removeLine(target);
```

Do not instantiate `new OrderLine(...)`, pass it to `remove`, and expect the collection to treat the new object as the same entity unless equality was explicitly designed for that exact purpose.

## 13. `Map` in JPA: Two Ways to Understand Keys

In Java:

```java
Map<String, String> translations = new HashMap<>();
translations.put("vi", "Ban phim");
translations.put("en", "Keyboard");
```

When a map is persisted with JPA, distinguish:

1. **Key is independent data in a collection table**, e.g., column `locale` alongside column `label`. Fits `@ElementCollection Map<String,String>`.
2. **Key comes from an attribute of the value entity**, e.g., `ProductTranslation.locale`. Fits `@MapKey(name = "locale")` in an entity association.

Both have different update semantics. Replacing the `Map` instance on a managed entity carries the same general risks as `List`/`Set`; additionally, you must keep keys stable and synchronized with the objects they represent.

## 14. Example: `@ElementCollection Map<String, String>`

A product stores display names per language without needing a separate entity per translation:

```java
import jakarta.persistence.*;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "product_labels",
        joinColumns = @JoinColumn(name = "product_id")
    )
    @MapKeyColumn(name = "locale_code", length = 10)
    @Column(name = "label_text", nullable = false, length = 200)
    private Map<String, String> labels = new HashMap<>();

    protected Product() {}

    public void putLabel(String locale, String text) {
        if (locale == null || locale.isBlank()) {
            throw new IllegalArgumentException("Locale required");
        }
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Label required");
        }
        labels.put(locale, text); // Updates existing map.
    }

    public void removeLabel(String locale) {
        labels.remove(locale);
    }

    public Map<String, String> getLabels() {
        return Collections.unmodifiableMap(labels);
    }
}
```

Illustrative DDL:

```sql
CREATE TABLE product_labels (
    product_id BIGINT NOT NULL,
    locale_code VARCHAR(10) NOT NULL,
    label_text VARCHAR(200) NOT NULL,
    PRIMARY KEY (product_id, locale_code),
    FOREIGN KEY (product_id) REFERENCES products(id)
);
```

Key points:

- `@ElementCollection` indicates elements are **values belonging to `Product`**.
- `@CollectionTable` selects the collection's table.
- `@MapKeyColumn` describes the column holding the **map key**.
- `@Column` describes the column holding the **value** (here `String`).
- `labels.put("vi", "...")` modifies an entry inside **the existing map**; the provider synchronizes the collection table on flush.
- `labels = new HashMap<>(requestLabels)` replaces the managed map, so it is not the default way to update.

### Replacing the Entire Contents of a Value Map

When you want to replace the entire label set, you can choose value-replacement semantics:

```java
public void replaceLabels(Map<String, String> incoming) {
    Objects.requireNonNull(incoming);

    Map<String, String> clean = new HashMap<>();
    for (var entry : incoming.entrySet()) {
        String locale = Objects.requireNonNull(entry.getKey());
        String text = Objects.requireNonNull(entry.getValue());
        if (locale.isBlank() || text.isBlank()) {
            throw new IllegalArgumentException("Blank key/value");
        }
        clean.put(locale, text);
    }

    labels.clear();
    labels.putAll(clean);
}
```

This is a **value collection update** with "replace all" semantics. If entry counts are large or only a few keys changed, a diff-based synchronization method is wiser.

```java
public void synchronizeLabels(Map<String, String> wanted) {
    Objects.requireNonNull(wanted);

    labels.keySet().removeIf(key -> !wanted.containsKey(key));

    for (var entry : wanted.entrySet()) {
        putLabel(entry.getKey(), entry.getValue());
    }
}
```

This keeps the map instance intact and can reduce deletions/insertions. Still, actual SQL depends on the Hibernate/JPA provider, mapping, batching, and snapshot mechanism; you cannot assume exactly one `UPDATE` per `put`.

## 15. `@MapKey(name = "...")` When Values Are Entities

Suppose each translation needs an ID, moderation status, and history. Translations can then be entities:

```java
@Entity
@Table(name = "product_translations")
public class ProductTranslation {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private ProductCatalog product;

    @Column(name = "locale_code", nullable = false, length = 10)
    private String locale;

    @Column(name = "label_text", nullable = false, length = 200)
    private String label;

    protected ProductTranslation() {}

    public ProductTranslation(String locale, String label) {
        this.locale = Objects.requireNonNull(locale);
        this.label = Objects.requireNonNull(label);
    }

    public String getLocale() { return locale; }
    public ProductCatalog getProduct() { return product; }

    void attachTo(ProductCatalog product) {
        this.product = product;
    }

    public void rename(String newLabel) {
        this.label = Objects.requireNonNull(newLabel);
    }
}
```

The owning aggregate maps the `Map`:

```java
@Entity
@Table(name = "product_catalog")
public class ProductCatalog {

    @Id
    private Long id;

    @OneToMany(
        mappedBy = "product",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    @MapKey(name = "locale")
    private Map<String, ProductTranslation> translations = new HashMap<>();

    protected ProductCatalog() {}

    public void addTranslation(ProductTranslation translation) {
        Objects.requireNonNull(translation);
        String locale = translation.getLocale();

        if (translations.containsKey(locale)) {
            throw new IllegalArgumentException("Locale already exists");
        }
        if (translation.getProduct() != null
                && translation.getProduct() != this) {
            throw new IllegalStateException("Translation belongs elsewhere");
        }

        translations.put(locale, translation);
        translation.attachTo(this);
    }

    public void removeTranslation(String locale) {
        ProductTranslation removed = translations.remove(locale);
        if (removed != null) {
            removed.attachTo(null);
        }
    }

    public Map<String, ProductTranslation> getTranslations() {
        return Collections.unmodifiableMap(translations);
    }
}
```

The classes in this example use standard Jakarta Persistence imports, `Map`, `HashMap`, `Collections`, and `Objects`.

Note:

- `@MapKey(name = "locale")` uses **the Java attribute name on `ProductTranslation`** to determine the key.
- It is not the same as `@MapKeyColumn` on pure key/value element collections.
- `ProductTranslation.product` holds the `product_id` FK and is the owning side of the association.
- The `Map` on `ProductCatalog` is the inverse side; helpers must update both the map and the owning reference.
- `orphanRemoval = true` treats removed elements as orphans in the collection lifecycle.

### Map Keys Derived from Entity Attributes Must Be Stable

If a `ProductTranslation` sits in the map under key `"vi"` and code mutates `translation.locale` to `"vi-VN"`, the Java map **is not guaranteed to re-key automatically**. The provider may not synchronize the in-memory map structure merely because the key-providing attribute changed.

Therefore, with maps using `@MapKey(name = "locale")`:

- Treat `locale` as a **stable key** during the element's lifecycle, or
- Design a controlled re-key operation that removes the old entry, updates the attribute, and re-adds it properly while accounting for orphan removal and constraints.
- If keys truly change often, consider using separate IDs, decoupling entity lifecycle from key changes, or choosing a simpler mapping.

In this example, **no setter is intentionally provided for `locale`**; changing language should be a separate business decision, effectively replacing the old translation with a new one.

## 16. Does `Map.remove(key)` Mean `DELETE`?

Check the mapping.

| Mapping | What `map.remove(key)` usually means |
|---|---|
| `@ElementCollection Map<K,V>` | Removes a value from the owner's collection; provider may delete the matching collection-table row. |
| `@OneToMany(mappedBy = ..., orphanRemoval = true) Map<K,Entity>` | Entity removed from the owning collection may be deleted from the database. |
| `@OneToMany` without orphan removal | Removing from an inverse map **does not automatically update the FK** if the owning side is unchanged. |
| `@ManyToMany Map<K,Entity>` | Removes the link in the join table per owning mapping; does not delete the target entity by default. |

Do not write a `Map` helper with only:

```java
translations.remove(locale);
```

and assume foreign keys or entity rows are always handled properly. For bidirectional associations, helpers must update the owning side when the operation means removing the relationship.

Conversely, when removing from an `@ElementCollection`, elements lack separate entity IDs, so the owner's collection itself is the source of truth for existing values.

## 17. `Map` with Keys from Another Entity: Avoid Confusing `@MapKeyJoinColumn`

JPA supports more complex maps where keys are entities rather than `String` or `Long`. When a key is an entity persisted via a foreign key, `@MapKeyJoinColumn` maps the join column for the key in the appropriate mapping.

Do not mechanically use `@MapKeyColumn` for entity keys. Semantic differences:

- `@MapKeyColumn` normally describes a **basic map key** stored as a data column.
- `@MapKey(name = "...")` derives the key from **an attribute of the value entity**.
- `@MapKeyJoinColumn` maps **a foreign key referencing the entity used as the map key**.

For most use cases such as labels by locale or product lines by SKU, stable scalar map keys are simpler, clearer, and easier to control under dirty checking.

## 18. When a `Map` or `Set` Has Mutable Keys

Example:

```java
Map<String, ProductTranslation> byLocale = ...;
ProductTranslation translation = byLocale.get("vi");
```

If code mutates `translation.locale` to `"en"` without updating the map, you can end up with:

```text
byLocale.get("vi") -> translation(locale="en")
byLocale.get("en") -> null
```

That is **an inconsistency bug in the Java object graph** before SQL is even considered. In JPA managed collections, the provider must also reconcile snapshot and key columns. Prevent this via key immutability rules or controlled key-replacement methods.

With `Set<Entity>`, changing fields used by `equals`/`hashCode` after adding to the set causes the same problem: the entity remains in the backing collection, yet `contains`/`remove` may no longer locate it.

**Designing stable keys usually matters more than choosing `HashMap` vs. `TreeMap`.** If meaningful ordering is required in a `Map`, that is a separate mapping/read requirement; do not assume Java `Map` ordering is automatically persisted to the database.

## 19. Lazy Loading and Timing of Operations on Managed Collections

Normally `@OneToMany` and `@ElementCollection` default to `LAZY`. When fetching the owner:

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class, orderId);
```

the `order.lines` collection may not be loaded yet. When code calls:

```java
order.getLines().size();
```

the provider may issue a `SELECT` to load the collection or apply another strategy depending on version/optimizations. Even without iterating individual elements, operations like `clear`, `removeIf`, and `putAll` can still force the ORM to load or inspect existing state to compute deltas.

A common error:

```java
PurchaseOrder detached = service.loadOrder(); // transaction already closed
detached.getLines().size(); // may throw lazy error
```

In Hibernate, touching an uninitialized `LAZY` collection after the session closes can throw `LazyInitializationException`. The solution is never replacing the wrapper with `new ArrayList<>()` to silence the error, as that loses data or corrupts collection state.

Better solutions are:

1. Perform business operations inside a transaction on managed entities.
2. Preload needed collections via `JOIN FETCH` or entity graphs when the use case demands it.
3. Return DTOs to APIs instead of serializing large object graphs and relying on lazy loading outside transactions.
4. Use dedicated queries when only counting or updating a single element instead of loading the entire collection.

### Fetch Join Example

```java
PurchaseOrder order = entityManager.createQuery(
    "select distinct o from PurchaseOrder o " +
    "left join fetch o.lines where o.id = :id",
    PurchaseOrder.class
)
.setParameter("id", orderId)
.getSingleResult();
```

The right fetch strategy depends on collection size; fetch-joining huge collections or multiple collections at once can inflate SQL row counts and break pagination. Do not use fetch joins indiscriminately just to avoid defining transaction boundaries.

## 20. Collection State and Transactions: Modified Does Not Mean Saved

Consider a service:

```java
@Transactional
public void addLabel(Long productId, String locale, String label) {
    Product product = entityManager.find(Product.class, productId);
    product.putLabel(locale, label);
    // Method ends, transaction manager handles flush/commit.
}
```

Typical flow:

```mermaid
sequenceDiagram
    participant S as Service
    participant PC as Persistence Context
    participant DB as Database
    S->>PC: find managed Product
    PC-->>S: Product with managed Map
    S->>PC: labels.put(locale, label)
    Note over PC: Collection change recorded/tracked
    S->>PC: flush when needed
    PC->>DB: SQL on product_labels
    DB-->>PC: SQL succeeds or constraint error
    S->>DB: commit or rollback
```

**Putting an element into a Java map does not mean it is durably saved in the database yet.** The provider can defer SQL until flush. Sent SQL can still roll back.

If a transaction fails, Java state in entities still holding references is not guaranteed to revert to pre-operation values; after rollback, discard/close the failed persistence context and reload data if needed.

## 21. Lifecycle Differences Between Entity Collections and Value Collections

Two declarations look similar in Java:

```java
List<OrderLine> lines;
Set<String> labels;
```

yet they are completely different mappings.

| Characteristic | `@OneToMany List<OrderLine>` | `@ElementCollection Set<String>` |
|---|---|---|
| Element | Entity with its own ID | Basic value, no entity ID |
| Can `find` element by ID? | Yes, if mapped as an entity with an ID | No |
| Persistence lifecycle | Entity can be new, managed, detached, removed | Values follow the owner's collection |
| Removing an element | May only unlink or delete entity, depending on orphan removal / owning side | Mutates owner's value set; typically deletes matching collection row |
| Has an entity association owning side? | Yes; with `mappedBy`, usually the child's `@ManyToOne` field | Owner's collection manages values; no separate association entity |
| Full sync from request | Must match by ID, retain managed entities, handle orphans | Can often clear/addAll for replace semantics, watching SQL cost |
| Complex keys/equality? | May involve generated IDs, proxies, equality | Strings/numbers generally have simpler, stable equality |

Therefore, do not copy a `replaceChildren(List<Child>)` API from an element collection onto an entity collection without analyzing its semantics.

## 22. Avoid Lombok Setters or Builders Unintentionally Replacing Collections

Code-generation tools like Lombok cut boilerplate yet can generate overly broad APIs on entities:

```java
@Data
@Entity
public class PurchaseOrder {
    @OneToMany(mappedBy = "order", orphanRemoval = true)
    private List<OrderLine> lines = new ArrayList<>();
}
```

`@Data` can generate a setter for `lines` as well as `equals/hashCode/toString` over all fields. On JPA entities with bidirectional or `LAZY` associations, these methods can cause:

- Accidental replacement of wrappers with new lists.
- Comparisons or log printing triggering lazy loading and object-graph traversal.
- Recursive loops in `toString` between parent and child.
- Equality bugs with generated entity IDs and mutating collections.

That does not mean all Lombok annotations are unusable on entities, only that they should be chosen deliberately:

```java
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
@Entity
public class PurchaseOrder {
    @OneToMany(mappedBy = "order", orphanRemoval = true)
    private List<OrderLine> lines = new ArrayList<>();

    // Do not generate @Setter for lines.
    // Use controlled addLine/removeLine.
}
```

With `@Builder`, watch out that field default collection initializers may be dropped unless configured explicitly per library rules (e.g., `@Builder.Default` in Lombok). JPA constructors and builders must also remain compatible. This is a code-generation concern rather than a JPA requirement, yet new entities still must start with properly initialized collections.

## 23. Should Getters Return Mutable Collections Directly?

Two common strategies exist.

**Strategy A – Getter allows mutation:**

```java
public List<OrderLine> getLines() {
    return lines;
}
```

Pros: simple; callers can call `getLines().add(...)`. Cons: any caller can bypass helpers, leaving bidirectional relationships inconsistent or deleting elements against business rules.

**Strategy B – Read-only getter and domain API:**

```java
public List<OrderLine> getLines() {
    return Collections.unmodifiableList(lines);
}

public void addLine(OrderLine line) { /* ... */ }
public void removeLine(OrderLine line) { /* ... */ }
```

Pros: restricts mutation paths and protects owning sides/invariants. Cons: requires writing methods for each business operation and understanding JPA field access.

**Distinction:** `Collections.unmodifiableList(lines)` is a **view**, not an independent copy. When `lines` mutates through domain APIs, the view reflects the updated contents. It does not make the database read-only; it simply blocks callers from mutating the collection through the view.

Do not return `new ArrayList<>(lines)` and let callers assume editing that copy will be persisted by JPA. A detached copy is not the managed collection. If returning a copy for encapsulation, name or document the API clearly as a snapshot.

## 24. APIs Receiving Whole Collections from DTOs: Do Not Assign Directly to Entities

REST scenario:

```json
{
  "orderId": 100,
  "lines": [
    { "id": 301, "sku": "SKU-A", "quantity": 5 },
    { "id": null, "sku": "SKU-C", "quantity": 2 }
  ]
}
```

Avoid writing:

```java
@Transactional
public void updateOrder(UpdateOrderRequest request) {
    PurchaseOrder managed = entityManager.find(
        PurchaseOrder.class, request.orderId());

    managed.setLines(mapToEntities(request.lines())); // Risky.
}
```

Many questions must be answered:

- Does ID 301 actually belong to order 100?
- Are existing IDs **missing** from the request supposed to be deleted, or is the request a partial update?
- Does a null ID mean creating a new line?
- Could the request smuggle an ID belonging to another order to tamper with/access unauthorized data?
- If the entity has `@Version`, which version is the request modifying?
- Do new lines have valid SKUs and positive quantities?
- Is reordering allowed?

A clearer approach is a service applying commands onto the **managed aggregate**:

```java
@Transactional
public void updateOrder(UpdateOrderRequest request) {
    PurchaseOrder order = entityManager.find(
        PurchaseOrder.class, request.orderId());

    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    // Validate permissions, child IDs, version, and request semantics.
    // Call order.updateQuantity(...), order.addLine(...),
    // order.removeLine(...) on elements that actually changed.
}
```

For `PATCH` APIs, usually edit only the targeted elements. For `PUT` APIs replacing an entire collection, perform diff synchronization with explicit "omitted elements are removed" semantics clearly documented in the API contract.

## 25. SQL Can Vary Even When Java Only Calls `add`/`remove`

Suppose code calls:

```java
product.putLabel("vi", "Mechanical Keyboard");
```

or:

```java
order.removeLine(line);
```

You cannot deduce that each Java operation maps to exactly one SQL statement. SQL depends on:

- Whether the collection is `@OneToMany`, `@ManyToMany`, or `@ElementCollection`.
- Whether the collection is `List`, `Set`, or `Map`.
- Presence of separate IDs, collection keys, order columns, and unique constraints.
- Whether orphan removal / cascade is active.
- Whether child entities are managed or new/detached.
- How the provider handles batching and snapshot diffing.
- When the transaction flushes.

A provider may use `DELETE` and `INSERT` for element collection values; for entities with IDs, it may update or delete exact rows; for ordered lists, it may update multiple positions. **Preserving the wrapper helps the ORM track changes cleanly, yet does not guarantee minimal SQL for every collection type.**

To tune performance, inspect SQL in real scenarios instead of guessing from `add`/`remove` call counts.

## 26. Common Errors and Causes

| Symptom | Typical Cause | Fix |
|---|---|---|
| Hibernate reports collection with `all-delete-orphan` no longer referenced | Replaced managed collection field with a new instance | Do not assign a new list/map; mutate existing collection contents via helpers. |
| Added child to parent collection yet FK did not update | Parent collection is inverse, owning `child.parent` unset | Helpers update both sides; identify owning side. |
| `remove(child)` does not delete row | Mapping lacks `orphanRemoval` or child wasn't truly unlinked | Choose lifecycle policy; update owning side/collection. |
| Deleting one child deletes the parent too | Cascade `REMOVE` on `@ManyToOne` referencing shared parent | Remove inappropriate delete cascade. |
| `clear(); addAll()` loses children that should remain | Orphan removal deletes existing entities | Synchronize by ID, updating managed children instead of creating new objects. |
| `Set.remove(entity)` fails to find element | `hashCode` changed when ID/field mutated | Design stable equality/hash; find by ID when appropriate. |
| `Map.get(newKey)` returns null after editing key property | `Map` key does not auto-update with mutable property | Keep keys immutable or update map via domain methods. |
| `@MapKey(name)` fails to find property | Used SQL column name instead of Java attribute name | Use the exact property on the value entity. |
| `@MapKeyColumn` misused for an entity key | Confused basic keys with foreign-key keys | Identify key type and matching mapping. |
| Edited detached collection yet DB did not change | Owner is no longer managed in current context | Load managed entity and apply command, or merge properly. |
| Edits on `detached` after `merge(detached)` are not saved | `merge` returns a different managed object | Use the return value of `merge` or load the managed aggregate. |
| Accessing collection outside transaction throws lazy error | Collection uninitialized after context closed | Fetch data inside transaction / map to DTOs. |
| Replacing `List` triggers excessive `DELETE`/`INSERT`s | Mapping diff/snapshot and replace semantics | Apply delta updates; inspect real SQL. |
| JSON serializer touches every collection causing N+1 | Returning entity graph directly from API | Use DTOs/projections and controlled fetch plans. |
| Collection is `null` when entity created by builder | Builder ignored field initializer | Configure defaults or proper constructors/factories. |
| Infinite recursion in `toString` at runtime | Bidirectional entities printed automatically | Never blindly include associations in `toString`. |

## 27. Observing SQL When Modifying Collections

In a Hibernate 6 / Spring Boot application, enable SQL logging in development:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

Avoid enabling bind-parameter logging containing customer data or sensitive values unchecked in production.

A practical development verification sequence:

1. Load the managed owner and observe `SELECT`s (if any).
2. Add an element via a helper.
3. Flush within the transaction.
4. Observe `INSERT`/`UPDATE`/`DELETE` statements on collection/child tables.
5. Roll back or commit per test goal.
6. Reload in a fresh persistence context to inspect final persisted data.

This is a key technique for understanding an ORM while building applications. Never look only at SQL while ignoring data constraints and transaction state. Calling `flush` synchronizes to the database; it does not commit.

With Hibernate, internal class names like `PersistentBag` may appear in debuggers. Never cast to them:

```java
PersistentBag bag = (PersistentBag) order.getLines();
```

as the application becomes coupled to Hibernate and specific mapping wrappers. Stick strictly to `List`/`Set`/`Map` interfaces and standard JPA APIs unless there is a special reason.

## 28. Transactions, Concurrency, and Lost Updates

Keeping a collection managed **does not automatically resolve** all concurrency conflicts.

Suppose two transactions both load `Product` with its label map:

- T1 updates the Vietnamese label.
- T2 removes the English label.
- Each transaction mutates its own instance's existing collection in its own persistence context.

The database and provider determine conflict detection, SQL ordering, and final outcome based on isolation level, locking, and mapping. When the owner has `@Version`, whether collection changes increment the owner's version depends on association type, owning side, and provider; **do not assume every inverse collection edit increments the owner's version**.

If the problem requires preventing lost updates across collection edits, evaluate:

- Which entity carries `@Version`?
- Which owner owns the collection mapping and how is SQL updated?
- What do unique constraints/foreign keys protect?
- Is optimistic/pessimistic locking needed on the aggregate root?
- Do APIs pass versions/preconditions?
- What is the retry/idempotency policy on contention?

A collection wrapper tracks changes **within a single persistence context**; it is not a distributed merge mechanism across concurrent transactions.

## 29. Rules When Working with Collections on Entities

When reading a JPA class with a field:

```java
@OneToMany(mappedBy = "parent")
private List<Child> children = new ArrayList<>();
```

answer in sequence:

1. **What state is the collection in?** New, managed, or detached entity?
2. **Does it hold entities or values?** `@OneToMany` or `@ElementCollection`?
3. **Is orphan removal enabled?** Will removing an element delete the child entirely?
4. **Which side owns the link?** `mappedBy` usually denotes inverse; set the owning side on the child.
5. **Do keys or order matter?** `Set`, `List`, and `Map` have distinct semantics.
6. **Does the API intend full replacement or partial edit?** Never treat `PATCH` as full replacement.
7. **Are you mutating a managed child or a detached copy?** Preserve identity of loaded entities.
8. **Must it be fetched upfront?** `LAZY` collections can cause extra `SELECT`s or post-transaction errors.
9. **Is code assigning a new list/map?** Avoid dereferencing the provider-tracked collection.
10. **Are there business invariants and concurrency risks?** Transactions, validation, versions, and constraints must accompany mappings.

## 30. Summary via Two Update Patterns

### Pattern to Avoid by Default

```java
@Transactional
public void replaceAll(Long id, List<OrderLine> fromRequest) {
    PurchaseOrder order = entityManager.find(PurchaseOrder.class, id);
    order.setLines(new ArrayList<>(fromRequest));
}
```

Drawbacks: replaces the managed collection reference, obscures child retention/deletion semantics, easily skips the owning side and entity state, and risks Hibernate errors with orphan removal.

### Deliberate Pattern

```java
@Transactional
public void addLine(Long orderId, String sku, int quantity) {
    PurchaseOrder order = entityManager.find(
        PurchaseOrder.class, orderId);

    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    order.addLine(new OrderLine(sku, quantity));
}
```

Strengths: uses a managed owner, mutates the existing collection through domain APIs, synchronizes the owning side, and makes the business intent explicit. When full replacement is required, implement identity-based diff logic instead of swapping list references; for pure-value `@ElementCollection Map`s, `clear`/`putAll` on the managed map can be used alongside input validation rules.

## 31. Core Takeaways

In JPA, mapped `List`, `Set`, and `Map` fields do not merely represent Java data—they are also part of **persistence tracking**. Once an entity becomes managed, the provider may keep wrappers and snapshots to detect changes. Therefore:

- **Preserve the existing collection reference** and mutate elements through appropriate methods; avoid public setters replacing an entire collection on managed entities.
- **Distinguish changing values from deleting child entities**: `@ElementCollection` differs from `@OneToMany`; `orphanRemoval = true` has real lifecycle effects.
- **Synchronize the owning side in bidirectional relationships**: a parent collection with `mappedBy` is normally not the side controlling the FK.
- **For `Map`, protect keys and understand how keys are mapped**: `@MapKeyColumn`, `@MapKey(name)`, and entity keys are not synonymous.
- **Do not use `merge` or full replacement to mask differences between managed and detached states**; loading the managed aggregate and applying commands is usually far clearer.
- **Inspect actual SQL and transactions** when evaluating performance, orphan removal, ordering, or concurrency; collection wrappers do not replace domain invariants.

**"Preserving collection management when entities are tracked"** means letting the ORM keep managing the persistent collection and only changing its contents according to business semantics. That is the foundation for dirty checking, cascades, orphan removal, and collection/`Map` mappings working reliably in JPA applications.
