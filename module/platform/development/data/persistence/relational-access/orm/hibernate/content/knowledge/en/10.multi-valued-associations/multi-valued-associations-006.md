# Adding, Removing, and Replacing Elements in a Managed Collection

## 1. Problem statement: what does mutating a Java collection mean to Hibernate?

In plain Java, `list.add(element)`, `list.remove(element)`, and `list.set(index, newElement)` only modify an in-memory data structure. When a collection is a property of a **managed entity** in Hibernate, those same calls can be tracked by Hibernate to write changes to relational tables on the next `flush`.

For example, an order has three lines:

```text
Order(id=100)
   │
   └── lines (managed collection)
       ├── OrderLine(id=201, sku="JAVA", quantity=1)
       ├── OrderLine(id=202, sku="ORM", quantity=2)
       └── OrderLine(id=203, sku="SQL", quantity=1)

Inside a transaction:
   add(new OrderLine("JPA", 1))
   remove(OrderLine #202)
   changeQuantity(OrderLine #203, 4)

At flush/commit:
   INSERT the new line
   DELETE the removed line if orphanRemoval fits
   UPDATE quantity of line #203
```

The diagram above depicts the **expected outcome of a specific mapping**, not a rule that “every Java operation always maps to one SQL statement”. Actual SQL depends on relationship type, which side owns the foreign key, collection type, cascade, orphan removal, collection snapshot, Hibernate version, and element state.

**Lesson focus:** operating on a managed collection must be consistent across all three layers:

1. **Java objects:** adding, removing, replacing, and updating elements in `List`/`Set`/`Map`.
2. **Entity graph:** relationship owning side, bidirectional references, managed/transient/detached/removed states, and cascade.
3. **Database:** collection table, foreign keys, join table, order column, SQL emitted on flush, and transaction atomicity.

Focusing only on the Java layer can produce code that “looks right” in the debugger yet fails to save relationships to the database, or accidentally deletes an entity still needed by other workflows.

## 2. What is a “managed” collection?

An entity loaded through an open `Session` or `EntityManager` is typically in the **managed** state. A mapped collection on that entity may be represented by Hibernate using an internal wrapper, such as forms of `PersistentBag`, `PersistentList`, or `PersistentSet`. The wrapper handles lazy initialization, collection state, and changes to synchronize.

Example:

```java
Order order = entityManager.find(Order.class, orderId);
List<OrderLine> lines = order.getLines();

// lines may be a Hibernate wrapper, not a plain ArrayList.
lines.add(newLine);
```

Do not write logic depending on the concrete wrapper class name. The mapping declares `List<OrderLine>`, `Set<String>`, or `Map<String, Value>`, and Hibernate chooses the runtime implementation.

### Three states to distinguish

| Situation | Example | Consequence |
|---|---|---|
| Collection on a **managed** entity | `Order order = em.find(...); order.addLine(...)` in a transaction | Hibernate can detect changes and synchronize per mapping |
| Collection on a **transient** entity | `Order order = new Order(...); order.addLine(...)` not yet persisted | Java object changes; no SQL until persist/flush |
| Collection on a **detached** entity | Mutating `order.getLines()` after session closes | Not auto-synced to DB; lazy unloaded data can throw `LazyInitializationException` |

An uninitialized lazy collection can still be a managed collection inside the session. However, not every operation produces only one tiny SQL statement: for instance `clear()` or `remove()` may force Hibernate to load the collection to determine its state, depending on mapping.

### When Hibernate writes data

```text
begin transaction
     │
     ├── load Order → managed
     ├── add/remove/set/clear on collection
     ├── modify fields on managed OrderLine
     │
     ▼
flush
     ├── entity dirty checking
     ├── synchronize collection state / relationships
     └── execute required SQL INSERT / UPDATE / DELETE
     │
     ▼
commit → confirmed in database
     │
     ▼
close Session → referenced entities become detached
```

`flush()` **is not synonymous with** `commit()`. SQL may have already executed inside the transaction and still be rolled back. When a transaction rolls back, Java objects in memory do not automatically revert to their pre-edit state, so you should normally discard the failed session and reload data in a new session.

## 3. Distinguishing the three most important collection kinds

| Mapping | What are the elements? | Add | Remove | Replace |
|---|---|---|---|---|
| `@ElementCollection` | Basic/embeddable values, no independent entity ID | Adds a value belonging to owner | Drops value from collection table | Replaces value; SQL depends on Set/List/bag/index |
| `@OneToMany` | Child entity with `@Id` | Must set FK owning side and cascade/persist | May only unlink, or delete child entity if `orphanRemoval=true` | May swap association, delete orphan, and create new child |
| `@ManyToMany` | Entities with IDs living independently | Inserts link in join table | Deletes **link**, not target entity | Removes old link and inserts new link |

Simply knowing “a row was removed from the collection” is **not enough** to conclude Hibernate will `DELETE` a child entity row. For instance, removing a `Role` from `User.roles` usually deletes only the row in `user_roles`, while the role remains. By contrast, removing an `OrderLine` from `Order.lines` with `orphanRemoval=true` requests deleting the child entity in the database.

The sections below clarify the right operations for each kind.

## 4. Bidirectional `@OneToMany` model: Order and OrderLine

Suppose each order line belongs exclusively to one Order. This is a good model for learning how to add, remove, and replace elements:

```sql
CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_name VARCHAR(120) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(id),
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE INDEX idx_order_lines_order_id
    ON order_lines(order_id);
```

Java parent entity:

```java
package com.example.shop.domain;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@Entity
@Table(name = "orders")
public class Order {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "customer_name", nullable = false)
    private String customerName;

    @Version
    private Long version;

    @OneToMany(
            mappedBy = "order",
            cascade = CascadeType.ALL,
            orphanRemoval = true)
    private List<OrderLine> lines = new ArrayList<>();

    protected Order() {}

    public Order(String customerName) {
        if (customerName == null || customerName.isBlank()) {
            throw new IllegalArgumentException(
                    "Customer name cannot be blank");
        }
        this.customerName = customerName;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(OrderLine line) {
        if (line == null) {
            throw new IllegalArgumentException("Order line is required");
        }
        if (line.getOrder() != null && line.getOrder() != this) {
            throw new IllegalArgumentException(
                    "Order line already belongs to another order");
        }
        if (!lines.contains(line)) {
            lines.add(line);
        }
        line.attachTo(this);
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.detachFromOrder();
        }
    }
}
```

Child entity:

```java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private Order order;

    @Column(nullable = false, length = 64)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() { return id; }
    public Order getOrder() { return order; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }

    void attachTo(Order newOrder) {
        this.order = newOrder;
    }

    void detachFromOrder() {
        this.order = null;
    }

    public void changeQuantity(int newQuantity) {
        if (newQuantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be greater than 0");
        }
        quantity = newQuantity;
    }
}
```

In this mapping:

- `Order.lines` is the **inverse side** because it has `mappedBy = "order"`.
- `OrderLine.order` is the **FK owning side**, corresponding to column `order_lines.order_id`.
- `cascade = ALL` lets certain Order lifecycle operations propagate to associated OrderLines, including persist/merge/remove per JPA semantics.
- `orphanRemoval = true` requests deleting an OrderLine from the database when removed from the owning relationship according to ORM lifecycle and appropriate conditions.
- `getLines()` returns an unmodifiable view so external code must use `addLine()`/`removeLine()`, thereby synchronizing both sides.

`attachTo()`/`detachFromOrder()` are package-private to prevent external layers from mutating only one side arbitrarily. During `removeLine()`, the child temporarily has `order=null` even though the DB FK declares `NOT NULL`; with `orphanRemoval=true`, Hibernate schedules the orphan for deletion rather than keeping a child row with a null FK. Do not treat this helper pattern as a template for “unlinking while keeping the row” on a `NOT NULL` FK mapping.

**Note:** `List` in this example does not declare `@OrderColumn`. Element ordering in Java is not guaranteed to be persisted durably in the database. If the business requires meaningful positions, design an ordering mapping or an order column on OrderLine.

## 5. Adding elements to a managed `@OneToMany`

Suppose Order already exists and is loaded inside a transaction:

```java
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final EntityManager em;

    public OrderService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public void addBookLine(Long orderId, String sku, int quantity) {
        Order order = em.find(Order.class, orderId);
        if (order == null) {
            throw new IllegalArgumentException("Order not found");
        }

        OrderLine newLine = new OrderLine(sku, quantity);
        order.addLine(newLine);
        // The transaction manager will flush and commit when the method exits.
    }
}
```

State flow:

```text
Order: managed
new OrderLine(...): transient
        │
        ▼
order.addLine(newLine)
        ├── lines.add(newLine)
        └── newLine.order = order (FK owning side)
        │
        ▼
Appropriate CascadeType.PERSIST / ALL
        │
        ▼
flush → INSERT order_lines(..., order_id, ...)
        │
        ▼
commit → new record is confirmed
```

With `cascade = PERSIST` or `ALL` from a managed parent, the new element can be cascade-persisted by Hibernate at flush or the appropriate cascade operation. Without cascade persist in the mapping, you must call `em.persist(newLine)` explicitly in the transaction. Do not assume any transient element added to a collection will automatically receive an ID and get inserted without suitable cascade.

### 5.1. Adding only to the inverse side is not enough

A classic mistake:

```java
// Wrong when this is a bidirectional mappedBy="order" relationship:
order.getInternalLines().add(newLine);
// newLine.order remains null.
```

Assume `getInternalLines()` directly exposes the internal collection (absent from the encapsulated design above). If you mutate only `Order.lines` without assigning `OrderLine.order`, the FK owning side lacks the right relationship. At flush you may encounter constraint violations, missing-FK inserts, or unexpected relationship state.

Conversely, calling only:

```java
newLine.attachTo(order);
```

may write the FK if `newLine` is persisted, yet the in-memory `order.lines` collection does not contain the new element. Within the same transaction, code can observe an inconsistent object graph. A helper method updating **both sides** is the reliable organization.

### 5.2. Adding an existing element

If `OrderLine` is a managed entity already belonging to another Order, do not use `order.addLine(existingLine)` to “move” it when `orphanRemoval=true`. Orphan removal implies the child belongs to its parent's lifecycle; removing it from the old parent can mark the entity for deletion, and attaching it to a new parent in the same flush easily conflicts with orphan semantics.

If the domain genuinely allows moving elements between parents, consider a relationship without orphan removal, provide a dedicated ownership-transfer operation, and update both sides within a single transaction. If an order line should be immutable per Order, create a new line instead of “moving a line”.

## 6. Removing elements: unlinking or deleting the entity?

In the Order → OrderLine mapping with `orphanRemoval=true`:

```java
@Transactional
public void removeLine(Long orderId, Long lineId) {
    Order order = em.find(Order.class, orderId);
    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    OrderLine target = order.getLines().stream()
            .filter(line -> lineId.equals(line.getId()))
            .findFirst()
            .orElseThrow(() ->
                    new IllegalArgumentException("Order line not found"));

    order.removeLine(target);
}
```

Here `order.getLines()` may have to initialize the collection before finding the element. This pattern suits orders with few lines; for large collections, query `OrderLine` directly by `id` and `order.id` and apply the deletion rule cleanly.

Upon deletion:

```text
order.lines.remove(line)
        │
        ├── Java collection no longer holds line
        ├── line.order = null in memory
        └── orphanRemoval = true
                      │
                      ▼
             flush → DELETE order_lines WHERE id = ...
                      │
                      ▼
                    commit
```

If you remove `orphanRemoval=true` while keeping `@ManyToOne(optional=false)` and a `NOT NULL` FK, “unlinking” is no longer valid in the database unless replaced by another relationship or explicitly deleting the child. Hibernate may try to update the FK to null, causing a constraint error, or emit no FK change if only the inverse side was modified. Do not apply the same helper across every lifecycle policy without verifying the mapping.

### 6.1. Three easily confused concepts

| Mechanism | Meaning | Example |
|---|---|---|
| `collection.remove(child)` | Java operation on association/collection | Removes element from `Order.lines` |
| `orphanRemoval=true` | When a child is removed from the owning relationship per mapping, ORM handles orphan deletion | `DELETE FROM order_lines ...` |
| `CascadeType.REMOVE` | When calling remove on the **parent**, remove can propagate to children | `em.remove(order)` leads to deleting lines |

`orphanRemoval` and `CascadeType.REMOVE` are not equivalent. You usually do not need to call `em.remove(child)` after removing the child from a collection with proper orphan removal; doing both can produce hard-to-follow state and tighter coupling.

### 6.2. Be careful when using remove(Object)

`List.remove(Object)` and `Set.remove(Object)` rely on the element's `equals()`, not automatically matching by Hibernate primary key. If an entity does not override `equals()`, a detached object with the same ID but a different reference usually **fails** to remove the managed element:

```java
// lineFromRequest is detached and has the same ID as a managed line.
order.removeLine(lineFromRequest); // May remove nothing.
```

If you only receive `lineId` from a request, locate the managed element by ID inside the collection and pass that instance to the helper, or query the managed entity by ID and verify ownership. Do not rely on constructing a “stub entity with only ID set” and calling `remove()` arbitrarily.

With `Set<Entity>`, `equals()/hashCode()` must have a stable contract across the lifecycle and remain proxy-compatible. A hash code depending directly on a generated ID can change after persist, causing `Set.contains()` or `remove()` to fail even though the element is inside the Set.

## 7. What operation does “replacing” an element mean?

“Replacing” can carry at least four distinct meanings:

1. **Editing properties of the same entity:** line #201 remains line #201, only quantity changes.
2. **Deleting the old entity and creating a new entity:** line #201 is removed, and a new line receives a new ID.
3. **Switching a link to a different entity:** e.g., a user drops role A and adds role B, while both roles remain intact.
4. **Replacing a value object:** an old address value is replaced by a new address value, with no separate entity ID.

Pick the exact meaning before calling `list.set()`, `remove()` + `add()`, or `clear()` + `addAll()`.

### 7.1. If it is still the same entity, edit its properties

To change line #201's quantity:

```java
@Transactional
public void changeLineQuantity(Long orderId, Long lineId, int quantity) {
    OrderLine line = em.createQuery(
            "select l from OrderLine l " +
            "where l.id = :lineId and l.order.id = :orderId",
            OrderLine.class)
            .setParameter("lineId", lineId)
            .setParameter("orderId", orderId)
            .getResultStream()
            .findFirst()
            .orElseThrow(() ->
                    new IllegalArgumentException("Line does not belong to order"));

    line.changeQuantity(quantity);
    // line retains the same ID; dirty checking UPDATEs on flush.
}
```

Because the element is an already-managed entity, there is usually no need to `remove(oldLine)` and `add(newLine)`. Doing so can cause a `DELETE` and `INSERT`, change the ID, break FKs referencing the old line, and trigger unwanted audit/lifecycle effects. When identity does not change, **mutating fields** is the right choice.

### 7.2. If a genuinely new entity is needed

In a small collection with orphan removal:

```java
@Transactional
public void replaceLineEntity(
        Long orderId, Long oldLineId, String newSku, int newQuantity) {
    Order order = em.find(Order.class, orderId);
    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    OrderLine oldLine = order.getLines().stream()
            .filter(line -> oldLineId.equals(line.getId()))
            .findFirst()
            .orElseThrow(() ->
                    new IllegalArgumentException("Old line not found"));

    order.removeLine(oldLine);                  // orphan
    order.addLine(new OrderLine(newSku, newQuantity)); // new transient
}
```

At flush, Hibernate can delete `oldLine`'s row and insert the new row. Do not assume those two SQL statements always run in exact code order or at the moment `remove()` is called. If there is a unique constraint (e.g., `UNIQUE(order_id, sku)`), replacing an entity with the same business key can collide due to **SQL execution order**. It is usually better to update the existing entity rather than delete-then-insert when preserving business identity; if changing IDs is truly mandatory, design flush/constraints/transactions accordingly.

### 7.3. List.set(index, newElement) is not the same as editing fields

In Java, `List.set(2, replacement)` replaces the object at index 2 and returns the old object. In a managed collection, depending on mapping, Hibernate may interpret this as **removing the old entity from the association and attaching the new entity**. With orphan removal, the old entity can be deleted. With `@OrderColumn`, position updates for other elements may also occur.

Example helper meaning “replace entity” for a small collection:

```java
public void replaceLineAt(int index, OrderLine replacement) {
    if (replacement.getOrder() != null
            && replacement.getOrder() != this) {
        throw new IllegalArgumentException(
                "New line belongs to another order");
    }
    OrderLine old = lines.get(index);
    if (old == replacement) {
        return;
    }
    lines.set(index, replacement);
    old.detachFromOrder();
    replacement.attachTo(this);
}
```

This is a method **added to Order** to illustrate semantics and assumes elements do not have duplicate references at other indices. For lists allowing duplicate references, a dedicated policy is needed. Because the Order mapping above has no `@OrderColumn`, `index` only has meaning in the current in-memory list and is not guaranteed to persist across reloads from the database. Design explicit ordering if APIs truly operate by index.

**When editing quantity, do not call `set(index, new OrderLine(...))`.** That replaces the entity, potentially deleting the old row and inserting a new one.

## 8. Why should you not replace the entire collection object arbitrarily?

Hibernate can replace a collection field with a wrapper to track state. The following pattern carries risk on managed entities:

```java
// DANGEROUS PATTERN for managed persistent collections:
public void setLines(List<OrderLine> incoming) {
    this.lines = new ArrayList<>(incoming);
}
```

Replacing the reference drops Hibernate's old wrapper from the entity field. On mappings with `orphanRemoval=true`, flush can fail with an error like “collection with cascade=all-delete-orphan was no longer referenced by the owning entity instance”, or Hibernate may interpret the change differently than intended. Other mappings may issue broad DELETE/INSERT operations.

A safer way when modifying a **managed** collection's state is keeping the old collection reference and operating on that collection itself via helpers:

```java
// Example replacing an entire set of values (not child entities with identity):
public void replaceLabels(Set<String> newLabels) {
    Set<String> copy = new HashSet<>(newLabels);
    labels.clear();
    labels.addAll(copy);
}
```

However, for `@OneToMany` child entities, plain `clear()` + `addAll()` is insufficient because you must also update **the owning side**, cascade/orphan lifecycles, child IDs, and children that may already be marked removed. For entity collections, use the ID-based element synchronization workflow in Section 13.

Different scenarios apply differently:

| Scenario | Approach |
|---|---|
| **Transient** entity, not yet managed by Hibernate | Can initialize the collection field with `new ArrayList<>()` before persist |
| **Managed** entity, adding/removing only a few elements | Keep wrapper; call methods mutating collection/association |
| **Managed** entity, replacing a small value collection completely | `clear()`/`addAll()` on the current collection, with defensive copy |
| **Managed** entity, syncing child entities | Diff by ID, update existing elements, remove missing elements, add new elements |
| **Detached** collection | Do not expect auto-flush; load managed entity and apply command/DTO in a transaction |

**Easy-to-miss point:** in Hibernate, do not assign `new ArrayList<>(...)` to a collection field just because you want to “swap the list”. If implementing a full-replacement algorithm, choose appropriate operations on the managed collection rather than breaking the wrapper's lifecycle.

## 9. `@ElementCollection`: adding, removing, replacing a value

Unlike `OrderLine` with an `@Id`, a set of tags or phone numbers is usually a value collection. Example:

```java
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "articles")
public class Article {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
            name = "article_tags",
            joinColumns = @JoinColumn(name = "article_id"))
    @Column(name = "tag", nullable = false, length = 50)
    private Set<String> tags = new HashSet<>();

    protected Article() {}

    public void addTag(String tag) {
        if (tag == null || tag.isBlank()) {
            throw new IllegalArgumentException("Tag cannot be blank");
        }
        tags.add(tag.trim());
    }

    public void removeTag(String tag) {
        tags.remove(tag);
    }

    public void replaceTags(Set<String> incoming) {
        Set<String> copy = new HashSet<>(incoming);
        tags.clear();
        for (String tag : copy) {
            addTag(tag);
        }
    }
}
```

Example DDL:

```sql
CREATE TABLE articles (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY
);

CREATE TABLE article_tags (
    article_id BIGINT NOT NULL REFERENCES articles(id),
    tag VARCHAR(50) NOT NULL,
    PRIMARY KEY (article_id, tag)
);
```

When Article is managed, `addTag()` and `removeTag()` mutate the collection tracked by Hibernate. At flush, Hibernate can emit INSERT/DELETE on `article_tags`. There is no `@Entity` or `em.persist("java")` for each `String`. Hibernate manages the value collection's lifecycle through Article.

### Replacing one value with another

With `Set<String>`, you can write:

```java
public void renameTag(String oldTag, String newTag) {
    if (newTag == null || newTag.isBlank()) {
        throw new IllegalArgumentException("Invalid new tag");
    }
    if (tags.remove(oldTag)) {
        tags.add(newTag.trim());
    }
}
```

The meaning is removing the old value and adding the new value. This is not an SQL `UPDATE` on an entity with an ID; Hibernate can emit DELETE/INSERT against the collection table. If the new value matches an existing element, `Set` deduplicates per `equals()`; a database unique constraint guards against concurrent transactions.

### No individual cascade persist/remove per element

`@ElementCollection` does not use `cascade = ...` like entity relationships because elements are not entities with independent lifecycles. When the owner entity is deleted via ORM, collection rows are handled per mapping and constraints; when removing a tag from the collection, you drop **a value**, not call `EntityManager.remove()` on a Tag object.

When the number of tags grows huge or tags need their own ID/audit/status, consider converting to an association entity instead of pushing every operation through Article's value collection.

## 10. List, bag, Set, and ordering in the database

The Java API offers several collection types, while SQL mappings strongly affect how Hibernate synchronizes adds/removes/replacements:

| Structure | Characteristics | What to watch when mutating |
|---|---|---|
| `Set<T>` | No duplicates per Java equality; no index | `equals()/hashCode()` must be stable; elements must be distinguishable |
| `List<T>` without `@OrderColumn` | Treated as a bag in many mappings (no persisted position) | `list.set(i, ...)`/reordering in Java does not guarantee durable order |
| `List<T>` with `@OrderColumn` | Has an integer order column stored in database | Inserting/removing in the middle can UPDATE many positions |
| `List<T>` with `@OrderBy` | Loaded results are sorted by column/property | Sorts at query time; does not persist positions from Java `Collections.swap()` |
| `Map<K,V>` | Elements accessed by key | Must understand key/value mapping; mutable keys cause trouble |

In bag mappings, Hibernate sometimes lacks a clear row key to delete one specific value when duplicates exist. Depending on mapping and Hibernate version, mutating a bag can cause SQL to **delete many rows and re-insert** the remaining rows. Do not assert that `remove()` always produces a single `DELETE` by PK.

### 10.1. `@OrderColumn` example

```java
@ElementCollection
@CollectionTable(
        name = "playlist_items",
        joinColumns = @JoinColumn(name = "playlist_id"))
@Column(name = "track_name", nullable = false)
@OrderColumn(name = "position_index")
private List<String> trackNames = new ArrayList<>();
```

Corresponding DDL example:

```sql
CREATE TABLE playlist_items (
    playlist_id BIGINT NOT NULL REFERENCES playlists(id),
    position_index INTEGER NOT NULL,
    track_name VARCHAR(255) NOT NULL,
    PRIMARY KEY (playlist_id, position_index)
);
```

Suppose the list is:

```text
index 0 = "A"
index 1 = "B"
index 2 = "C"
```

After `trackNames.remove(0)`, Hibernate must ensure the data has the new order `B, C`. In a mapping with an order column, removing from the head of the list can require shifting `position_index` values for subsequent elements. With tens of thousands of elements, mid-list mutations can become very expensive.

If elements need their own IDs and frequent reordering, consider a `PlaylistEntry` entity holding `id`, `playlistId`, `sortKey`, and a reorder domain operation. That tailors ordering to real needs, though you must manage collisions and concurrency yourself.

### 10.2. `@OrderBy` is not `@OrderColumn`

`@OrderBy("createdAt ASC")` asks Hibernate to sort results by a property when loading the collection, whereas `@OrderColumn(name="position_index")` stores **position** according to the List structure. If only `@OrderBy` is declared, reordering objects in a Java List without changing `createdAt` will not cause the database to save a new order.

To let users drag and drop and retain arbitrary order, store explicit position/sort-key data. Relying solely on `ArrayList` order at commit is not enough.

## 11. `@ManyToMany`: deleting the link, not the target entity

A user can have many roles; a role is also used by many users:

```text
users            user_roles            roles
id=1  ────────── (1, 10) ──────────── id=10 ("EDITOR")
  │
  └───────────── (1, 20) ──────────── id=20 ("READER")
```

Mapping on the owning side:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import java.util.HashSet;
import java.util.Set;

@Entity
public class AppUser {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToMany(fetch = FetchType.LAZY)
    @JoinTable(
            name = "user_roles",
            joinColumns = @JoinColumn(name = "user_id"),
            inverseJoinColumns = @JoinColumn(name = "role_id"))
    private Set<Role> roles = new HashSet<>();

    protected AppUser() {}

    public void grantRole(Role role) {
        roles.add(role);
    }

    public void revokeRole(Role role) {
        roles.remove(role);
    }
}
```

Role is an independent entity:

```java
@Entity
public class Role {
    @Id
    private Long id;

    private String name;

    protected Role() {}
}
```

When AppUser is managed:

```java
AppUser user = em.find(AppUser.class, userId);
Role role = em.find(Role.class, roleId);

user.grantRole(role);  // Adds link to user_roles
user.revokeRole(role); // Removes link from user_roles
```

`role` still remains in the `roles` table after `revokeRole()` because roles can be shared by many users. **Do not place `CascadeType.REMOVE` or `CascadeType.ALL` mechanically on a shared many-to-many relationship.** Cascade remove may try to delete a Role referenced by other users, causing FK violations or loss of shared data.

### 11.1. The owning side controls the join table

If you map a bidirectional `Role.users` with `@ManyToMany(mappedBy="roles")`, that inverse collection is not what controls changes to `user_roles`. When adding/removing an association, updating `AppUser.roles` is required; you can also synchronize `Role.users` in memory to keep the graph consistent.

If you only mutate `role.getUsers().remove(user)` on the inverse side, Hibernate has no guarantee of deleting the right join table row. Designing helper methods on the owning side and restricting direct setters helps avoid this mistake.

### 11.2. If the link has its own metadata

A role assignment might carry `grantedBy`, `grantedAt`, `expiresAt`, and approval status. In that case the link is a domain entity such as `UserRoleAssignment` with its own ID/FKs, typically mapped via two `@ManyToOne`s.

Then “removing a role” may mean revoking an assignment or soft-deleting the assignment, distinct from deleting Role. An association entity model supports ID-based operations and detailed auditing.

## 12. Handling data received from an API: do not merge graphs blindly

Suppose a client sends a request:

```json
{
  "orderId": 100,
  "lines": [
    {"id": 201, "sku": "JAVA", "quantity": 3},
    {"id": null, "sku": "JPA", "quantity": 2}
  ]
}
```

The client may intend **the final state** to be two lines: update #201, create the JPA line, and delete any old lines omitted from the payload. However, if the client API only sends a partial page, interpreting “omitted ID means delete” will cause data loss. Before synchronizing, define explicitly:

- Is the request a **patch** (changing only specified elements), or a **replace** (full list)?
- Does `id=null` mean create new or an error?
- Can `sku` on an existing line be updated, or is SKU immutable?
- Is the client allowed to delete lines missing from the list?
- Is a version/ETag required to prevent overwriting changes from another request?

Do not map the JSON request into a detached graph with `Order.lines` and call `em.merge(detachedOrder)` unconditionally. With cascade merge and orphan removal, a graph missing elements can be interpreted as a deletion request or fail to match ownership/lifecycle rules. Overposting is also easy: clients might alter disallowed fields.

**Safer approach:** load the managed Order inside a transaction, verify permissions and state, then apply the command/DTO onto the managed entities. The full synchronization workflow is illustrated next.

## 13. Synchronizing a list of child entities by ID

For **small or medium, bounded** collections, a full-replacement API can use this algorithm:

1. Load the managed Order and current collection inside a transaction.
2. Build a map of existing elements by ID.
3. For each DTO: if it has an ID, find the matching child belonging to Order and update allowed fields; if it has no ID, add a new entity.
4. Any remaining old children not mentioned in the request are removed **only when the endpoint has full-replace semantics**.
5. Flush/commit; roll back on database/validation error.

Input DTOs:

```java
public record LineInput(Long id, String sku, int quantity) {}

public record ReplaceOrderLinesRequest(
        Long expectedOrderVersion,
        List<LineInput> lines) {}
```

Suppose Order adds a `findLineById()` helper and allows updating a child's quantity. An implementation focused on preserving managed instances:

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void replaceOrderLines(
        Long orderId, ReplaceOrderLinesRequest request) {
    if (request == null || request.lines() == null) {
        throw new IllegalArgumentException("Lines list is required");
    }

    Order order = em.find(Order.class, orderId);
    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    // Check status, permissions, and invariants here.
    if (!Objects.equals(order.getVersion(),
                        request.expectedOrderVersion())) {
        throw new IllegalStateException(
                "Data has changed; reload the order");
    }

    Map<Long, OrderLine> currentById = new HashMap<>();
    for (OrderLine line : order.getLines()) {
        if (line.getId() != null) {
            currentById.put(line.getId(), line);
        }
    }

    Set<Long> submittedIds = new HashSet<>();

    for (LineInput input : request.lines()) {
        if (input == null || input.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid order line");
        }

        if (input.id() == null) {
            order.addLine(
                    new OrderLine(input.sku(), input.quantity()));
            continue;
        }

        if (!submittedIds.add(input.id())) {
            throw new IllegalArgumentException(
                    "Duplicate line ID in request");
        }

        OrderLine existing = currentById.remove(input.id());
        if (existing == null) {
            throw new IllegalArgumentException(
                    "Line does not belong to order");
        }

        // SKU is treated as immutable in this example.
        if (!existing.getSku().equals(input.sku())) {
            throw new IllegalArgumentException(
                    "Cannot change SKU of an existing line");
        }
        existing.changeQuantity(input.quantity());
    }

    // Only in a full REPLACE endpoint.
    for (OrderLine omitted : currentById.values()) {
        order.removeLine(omitted);
    }
}
```

The code uses a map to distinguish existing lines, new lines, and omitted lines. It **preserves managed instances/IDs** for existing lines and only constructs new entities when no ID is supplied. `order.removeLine(...)` ensures orphan removal through the bidirectional relationship helper.

### 13.1. What are the limits of the version check here?

`Order.version` is checked before replacing the list. However, with `@OneToMany(mappedBy="order")`, modifying child data does not always increment the parent's version. If the system uses Order's version to protect **the entire collection**, design a protocol ensuring every child write path also participates in checking/incrementing Order's version, such as locking the parent or incrementing version per business rules.

Do not assume every Hibernate mapping automatically increments `Order.version` whenever a child is added/removed/modified. If list replacement must be atomic against concurrent requests, consider:

- Locking `Order` with `PESSIMISTIC_WRITE` when reading/replacing the collection.
- Using `OPTIMISTIC_FORCE_INCREMENT` on the appropriate write path.
- Declaring `@Version` on the child for per-line concurrent update conflicts.
- Standardizing that every command touching the aggregate checks a unified version.

The right choice depends on access patterns and transaction isolation. Checking a Long version from the client alone is insufficient if another write path does not bump that version.

### 13.2. When the collection is very large

The algorithm above reads **the entire collection**, suited for small, bounded sets. If an Order has hundreds of thousands of OrderLines, do not send all of them in a single request and force Hibernate to load everything to diff them.

Instead, design per-operation endpoints:

- `POST /orders/{id}/lines` to add a line.
- `PATCH /orders/{id}/lines/{lineId}` to update a line.
- `DELETE /orders/{id}/lines/{lineId}` to delete a line.
- Bounded bulk APIs by chunk with explicit limits and idempotency keys if needed by the business.

The repository queries OrderLine directly by `id` and `order.id`, leveraging the FK index and appropriate transaction control. **Splitting operations by child does not remove parent invariants**: the same authorization/status/locking protocol must still be enforced.

## 14. How do managed, detached, and merge states affect things?

### Managed collection

```java
Order managed = em.find(Order.class, orderId);
managed.addLine(new OrderLine("ORM", 2));
// Flush in transaction: relationship is synchronized per cascade/mapping.
```

### Detached collection

```java
Order detached = loadOrderAndCloseSession(orderId);
// After session closes:
detached.addLine(new OrderLine("ORM", 2));
// Java object changes, but no transaction tracks it to emit SQL.
```

`loadOrderAndCloseSession()` is a conceptual example. If the collection was not initialized before closing the session, calling `addLine()` or `getLines()` on a lazy persistent collection may throw `LazyInitializationException`, depending on the operation and how Hibernate manages proxies. Do not treat a detached collection like an independent ArrayList.

### Merge does not mean “turn this exact object back into managed”

```java
Order managedCopy = em.merge(detached);
// managedCopy is managed; detached remains detached.
```

With cascade merge, Hibernate can copy state from the detached graph onto the managed graph. Yet when a client sends a partial graph or orphan removal is enabled, the result can cause unexpected deletes or inserts. Avoid using `merge()` as a wholesale collection replacement mechanism from API payloads without understanding its exact semantics.

When controlled updates are required, receive a DTO, load the managed entity, and invoke add/remove/replace helpers by exact ID as shown in the previous section.

## 15. Common mistakes when operating on managed collections

| Code pattern or symptom | Cause | Resolution |
|---|---|---|
| `parent.getChildren().add(child)` writes wrong FK | Only mutated inverse side of bidirectional relationship | Helper syncs collection and `child.parent` |
| Added new entity but no INSERT happens | Missing cascade persist or forgot explicit child persist | Configure suitable cascade or persist child |
| `remove()` returns false despite matching ID | Different object reference; unsuitable entity equality | Find managed child by ID then remove |
| `Set.remove()` fails to find element after persist | Hash code changed when generated ID appeared | Use lifecycle-stable hash/equality |
| Removing child causes null FK constraint error | Wanted to unlink, but FK is `NOT NULL` and no orphan removal/delete | Clarify “unlink” vs “delete”, fix mapping/command |
| Deleting a role affects other users | Placed cascade REMOVE/ALL on shared many-to-many | Remove join row, do not delete target entity |
| `this.children = new ArrayList<>(...)` breaks at flush | Dropped persistent wrapper, especially with orphan removal | Keep managed collection, mutate elements on the wrapper itself |
| `list.set(i, newEntity)` loses old ID | Replaced entity instead of editing existing entity's fields | Update managed child when identity stays the same |
| `clear()` triggers mass DELETEs | Uncontrolled full collection replacement | Diff by ID, or use per-element commands |
| Order lost after reload | List lacks order mapping | `@OrderColumn` or explicit sort key column |
| Reordering causes many UPDATEs | `@OrderColumn` must maintain List indices | Consider dedicated sort key/entity for heavy reordering |
| `LazyInitializationException` | Mutated/read unloaded collection after session closed | Perform work inside transaction, query needed data |
| Merging payload missing elements loses data | Confused PATCH with REPLACE plus orphan cascade | Use command DTOs and explicit API semantics |
| Collection still holds elements after bulk delete | Bulk DML bypasses managed state in persistence context | `clear()/refresh()` or separate session; avoid mixing write paths |
| Concurrent requests overwrite each other's collection edits | Missing aggregate version/locking protocol | Optimistic/pessimistic locking or conditional SQL |
| OOM when calling `clear()` on millions of children | Lazy collection gets materialized | Query per child, paginate, and bound operations |

## 16. Bulk DML, direct SQL, and the persistence context

When a collection is very large, batch deletion in the database is sometimes needed:

```java
int deleted = em.createQuery(
        "delete from OrderLine l " +
        "where l.order.id = :orderId")
        .setParameter("orderId", orderId)
        .executeUpdate();
```

This is a **JPQL bulk delete** by predicate, not calling `order.removeLine(child)` one by one on each managed child. Bulk DML differs in important ways:

- Does not run entity lifecycle callbacks or cascade/orphan removal along the normal entity-operation path.
- Does not automatically synchronize entities and collections already loaded in the persistence context.
- May bypass optimistic locking or domain methods in the usual way; design conditions/versions if required by business rules.
- Foreign keys from other tables are still checked by the database; “delete all” can fail if dependencies exist.

If `order.lines` was already loaded earlier in the same session, a bulk delete can leave the Java collection holding children that no longer have rows in the database. After bulk DML, decide explicitly whether to `clear()` the persistence context, `refresh()` needed data, or isolate in an appropriate transaction/session. Do not blindly continue flushing a stale graph.

### Bulk updating a field

```java
int updated = em.createQuery(
        "update OrderLine l " +
        "set l.quantity = :newQuantity " +
        "where l.order.id = :orderId " +
        "and l.sku = :sku")
        .setParameter("newQuantity", 5)
        .setParameter("orderId", orderId)
        .setParameter("sku", "JAVA")
        .executeUpdate();
```

The statement above does not call `OrderLine.changeQuantity()`, so Java-method validation is bypassed. If quantity must be positive, a database `CHECK(quantity > 0)` is an essential extra safeguard. For bulk updates, determine whether audit, versioning, and cache synchronization are required.

## 17. Deleting the parent entity and element lifecycles

With `@OneToMany(cascade=ALL, orphanRemoval=true)` on Order, deleting Order can trigger deleting its OrderLines before the database allows deleting the parent:

```java
Order order = em.find(Order.class, orderId);
em.remove(order);
```

When child count is huge, cascading remove across the entire object graph can be heavy: Hibernate has to process entity states, callbacks, SQL, and constraints per mapping. If a parent has 500,000 children, consider chunked deletion, archiving/soft-delete, or database `ON DELETE CASCADE` when appropriate.

Database example:

```sql
ALTER TABLE order_lines
    DROP CONSTRAINT order_lines_order_id_fkey;

ALTER TABLE order_lines
    ADD CONSTRAINT fk_order_lines_orders
    FOREIGN KEY (order_id)
    REFERENCES orders(id)
    ON DELETE CASCADE;
```

This DDL snippet **only illustrates PostgreSQL syntax**. Actual constraint names vary by migration. Do not run DROP constraint blindly in environments with live data. Database cascade differs from ORM cascade: database-executed child deletion may not run Hibernate entity callbacks; persistence contexts and caches need a consistent policy.

If OrderLine has history/auditing or is referenced by other entities, physical deletion may not be allowed; switching status to `CANCELLED` or writing archive records is more suitable. That rule comes from the domain and cannot be deduced from `orphanRemoval` alone.

## 18. Concurrency and collection integrity

Two transactions can modify the same collection concurrently:

```text
Transaction A                        Transaction B
─────────────                        ─────────────
load Order #100                      load Order #100
load lines: [201, 202]               load lines: [201, 202]
add line 203                         remove line 202
             ...                 ...
commit                               commit
```

The final outcome depends on SQL, isolation, versions, and constraints. Do not assume Hibernate automatically catches all conflicts just because Order has `@Version`. With `mappedBy`, child operations may not increment the parent's version; a separate version on the child also does not stop two transactions from both inserting elements with duplicate business keys.

Safeguards include:

- **Unique constraints:** e.g., `UNIQUE(order_id, sku)` if each SKU may appear only once in an Order. Blocks duplicates even when two requests both checked “not present yet”.
- **Optimistic locking:** `@Version` on entities requiring protection, combined with an explicit policy for child add/remove operations.
- **Pessimistic lock on parent:** every command updating the line set locks the same Order when changes must be serialized.
- **Conditional DML:** update/delete only if expected status/version still matches.
- **Idempotency:** when APIs retry after timeouts, ensure duplicate lines are not created for the same request.

Example locking Order when performing business logic requiring exclusive access over the line set:

```java
import jakarta.persistence.LockModeType;

@Transactional
public void addLineWithOrderLock(Long orderId,
                                 String sku,
                                 int quantity) {
    Order order = em.find(
            Order.class, orderId, LockModeType.PESSIMISTIC_WRITE);
    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    // Verify business state and uniqueness.
    order.addLine(new OrderLine(sku, quantity));
}
```

If all transactions modifying the line set lock Order under the same protocol, contention is better controlled, though wait times and deadlock risk can increase. Keep transactions short, avoid network calls while holding locks, and handle lock timeouts.

## 19. Practical examples using List, Set, and Map

### A. Role-assigned member list

A `Project.members` is a `Set<User>` via many-to-many. “Add member” inserts a join row. “Remove member” deletes the join row; User remains intact. If per-project `joinedAt`, `inviteStatus`, or `roleInProject` is needed, a `ProjectMembership` entity is clearer than a pure many-to-many Set.

### B. Shopping cart line list

Each line has quantity, unit price, coupon, item code. If lines are managed by ID and need auditing, use child entities. Updating quantity on a managed line keeps its identity; removing a line with orphan removal deletes its row. Syncing an entire cart from the client requires versioning and explicit replace semantics.

### C. Article tags

A few string tags without metadata: `@ElementCollection Set<String>`. Renaming a tag uses remove + add. Once tags carry approval state or tagging authors, consider an `ArticleTagAssignment` entity with an ID or composite key rather than treating the whole association as a String.

### D. Track order in a playlist

If only a short playlist of track names is needed, `List<String>` with `@OrderColumn` may suffice. Once each entry has an ID, added timestamp, notes, play counts, and frequent reordering, a `PlaylistEntry` entity with its own sort key is easier to manage. `List.set(index, track)` must be clearly defined as swapping the song at a slot or creating a new entry.

### E. Set of shipping addresses

If an address is a value object replaced as a whole, an embeddable collection may fit. If each address has an ID, verification, owner, expiration, or is referenced by multiple orders, a separate entity makes more sense. Do not use entity `equals()` to express value-based address equality.

## 20. A practical checklist for every collection operation

Before writing `add()`, `remove()`, or `set()` on an entity, determine in order:

**1. Is the parent entity managed inside a transaction?** If detached, Java changes will not auto-write SQL. If a lazy collection is unloaded, avoid accessing it after the session closes.

**2. Which mapping does the collection use?** `@ElementCollection`, `@OneToMany`, or `@ManyToMany` determines whether elements are values/entities and which rows deletion affects.

**3. Who is the owning side?** With `@OneToMany(mappedBy="parent")`, the FK belongs to child `@ManyToOne`. When modifying a bidirectional association, update both sides in memory.

**4. Do elements have their own identity?** If editing the same entity, update its fields. If replacing an entity, verify orphan removal and FK. If changing only a value, pick the right value-collection operation.

**5. Which cascades are granted?** Does adding a transient child require an explicit `persist()`? Does deleting parent cascade-remove children? Shared many-to-many associations must never accidentally cascade-delete target entities.

**6. Does the collection persist order?** `@OrderColumn`, `@OrderBy`, or neither? Do not assume Java List indices equal SQL storage positions.

**7. How large is it?** For large collections, avoid loading everything to delete one element. Query children by ID and FK, paginate, or bulk-operate with an appropriate strategy.

**8. Is there concurrency?** Define version/lock/unique constraints and semantics when two requests add, remove, or replace elements simultaneously.

**9. Must the Hibernate wrapper be preserved?** For managed collections, prefer mutating the existing collection through domain helpers; do not assign a new list arbitrarily.

**10. How are flush, commit, and errors handled?** SQL errors may surface late at flush/commit. Roll back the transaction, close/discard the failed session, and preserve the root cause for diagnosis.

## 21. Summary diagram

```text
                        MANAGED ENTITY
                              │
                    Collection modified?
                              │
                ┌─────────────┴──────────────┐
                │                            │
        @ElementCollection          Entity association
                │                            │
     Add/remove/replace value       ┌────────┴─────────┐
                │                   │                  │
        Collection table       @OneToMany         @ManyToMany
        INSERT/DELETE/...           │                  │
                                    │                  │
                          Who owns the FK?    Who owns join table?
                          Cascade enabled?    Unlink only, keep shared
                          orphanRemoval?      Role/Tag/User intact
                                    │                  │
                                    ├── add child      └── INSERT/DELETE
                                    ├── edit child         join row
                                    ├── unlink
                                    └── delete orphan
                                    │
                            Flush appropriate SQL
                                    │
                                    ▼
                             COMMIT / ROLLBACK
```

Adding, removing, and replacing elements on a Hibernate managed collection must be understood as **modifying a relationship model and entity lifecycle**, not just mutating a `List`/`Set` in Java. For value collections, Hibernate synchronizes values belonging to the owner; for one-to-many, the owning side, cascade, and orphan removal determine child existence; for many-to-many, operations usually only insert/delete links between two independent entities. Keeping the managed collection wrapper intact, using bidirectional sync helpers, and placing operations inside transactions with clear concurrency policies ensure Java mutations accurately express business rules and synchronize cleanly to the database according to the chosen mapping.
