# Mapping Map Keys from Attributes of Associated Objects in JPA

In Java, `Map<K, V>` is a data structure that lets you look up a value `V` by a key `K`. When designing JPA entities, a collection of associated entities can also be represented as a `Map` instead of a `List` or `Set`. This is especially useful when business logic frequently looks up elements by a meaningful attribute, such as a product code, language code, employee code, or line code.

For example, a warehouse has many stock items. Each `StockItem` has an SKU code; within a single warehouse, the SKU is unique. In Java, we want to access:

~~~java
StockItem item = warehouse.getItemsBySku().get("SKU-001");
~~~

In the database, only two tables may be needed:

~~~text
warehouse                      stock_item
------------------------       ----------------------------
id (PK)                   <--- warehouse_id (FK)
name                            id (PK)
                                sku (VARCHAR)
                                quantity
~~~

JPA supports this model via **`@MapKey(name = "sku")`**: the `Map` key is **derived from the persistent `sku` attribute of the value entity `StockItem`**. There is no need to create an extra column just to store the map key if `sku` already exists in `stock_item`.

Core takeaway of the lesson:

> **`@MapKey(name = "...")` selects an attribute of the associated entity as the `Map` key; it neither creates a new identifier nor guarantees by itself that the attribute is unique or immutable.**

This lesson focuses on translating business requirements into mappings, distinguishing `@MapKey` from `@MapKeyColumn`, identifying the owning side of the relationship, handling add/remove/re-key operations, JPQL queries, database constraints, and limitations to keep in mind when using `Map` in an ORM.

## 1. Why Use `Map` in Entity Associations?

Suppose a `Warehouse` has many `StockItem`s. There are three common ways to declare it in Java:

~~~java
private List<StockItem> items;
private Set<StockItem> items;
private Map<String, StockItem> itemsBySku;
~~~

All describe a one-to-many relationship, yet each structure conveys a different meaning.

| Java Type | Typical Access Pattern | Watch Out For |
|---|---|---|
| `List<StockItem>` | Iterate over lines, possibly caring about order | Lookup by SKU usually requires iteration or a separate query |
| `Set<StockItem>` | Set of unique elements under `equals/hashCode` | No direct lookup by SKU |
| `Map<String, StockItem>` | `get("SKU-001")` | Each key is unique in the `Map`; keys must stay synchronized with entity data |

`Map` is especially suitable if:

1. The business uses a stable, meaningful lookup key.
2. Within the parent entity's scope, each key corresponds to at most one child entity.
3. Code frequently accesses items by key rather than iterating the entire collection.
4. The model wants to explicitly express the rule "each warehouse has at most one row per SKU".

However, a Java `Map` **does not automatically create a `UNIQUE` constraint in the database**. Furthermore, `Map.get(...)` only accesses data in the collection loaded into the persistence context; it does not by default issue an optimized SQL query with `WHERE sku = ?`.

### 1.1. The `Map` Key Need Not Be the Entity's Primary Key

Example:

~~~text
StockItem.id    = 5001       -- technical primary key
StockItem.sku   = "SKU-001"  -- business code within Warehouse scope
Map key         = "SKU-001"
~~~

`StockItem.id` identifies the DB record; `StockItem.sku` serves as the lookup key in the warehouse's collection. The two values are independent. Using `Map` does not cause JPA to replace `StockItem`'s primary key with `sku`.

### 1.2. The Key Issue Is Uniqueness Within the Parent Scope

Two different warehouses can hold the same SKU:

~~~text
warehouse_id | stock_item_id | sku       | quantity
-------------+---------------+-----------+---------
10           | 501           | SKU-001   | 15
10           | 502           | SKU-002   |  7
20           | 503           | SKU-001   | 30
~~~

Within each warehouse, an SKU can appear only once. However, the SKU need not be unique **system-wide**. Therefore, the right constraint is usually **`UNIQUE(warehouse_id, sku)`**, not just `UNIQUE(sku)`.

## 2. Mechanism of `@MapKey(name = "...")`

`@MapKey` is a standard Jakarta Persistence annotation in the `jakarta.persistence` package. The `name` attribute specifies **the name of the persistent attribute on the entity used as the `Map` value**.

Example:

~~~java
@OneToMany(mappedBy = "warehouse")
@MapKey(name = "sku")
private Map<String, StockItem> itemsBySku = new HashMap<>();
~~~

The annotations read as follows:

- `@OneToMany`: `Warehouse` links to multiple `StockItem`s.
- `mappedBy = "warehouse"`: the side owning the foreign key is `StockItem.warehouse`.
- `@MapKey(name = "sku")`: when `StockItem`s are represented as a `Map`, the key value comes from `StockItem.sku`.
- `Map<String, StockItem>`: Java key is `String`, value is `StockItem`.

For a child entity:

~~~java
StockItem item = ...;
String key = item.getSku();
~~~

semantically, the map entry is:

~~~java
itemsBySku.put(item.getSku(), item);
~~~

**Note:** This illustrates the data model, not that the provider literally calls this exact `Map.put` when loading the entity. JPA manages persistent collections with its own mechanisms and may substitute provider-supplied wrappers/proxies.

### 2.1. The Value in `name` Is the Java Attribute Name

Correct configuration:

~~~java
@MapKey(name = "sku")
private Map<String, StockItem> itemsBySku;
~~~

If `StockItem` declares:

~~~java
@Column(name = "stock_keeping_unit")
private String sku;
~~~

then `@MapKey(name = "sku")` still uses **`sku`**, not `stock_keeping_unit`. The latter is the SQL column name.

Distinguish three naming layers:

| Configuration | Name | Role |
|---|---|---|
| `@MapKey(name = "sku")` | `sku` | Java attribute on the value entity |
| `@Column(name = "stock_keeping_unit")` | `stock_keeping_unit` | SQL column storing that attribute |
| `@JoinColumn(name = "warehouse_id")` | `warehouse_id` | FK column pointing to parent entity |
| `mappedBy = "warehouse"` | `warehouse` | Java attribute on the owning side |
| `@Id private Long id` | `id` | Technical identifier of the child record |

Writing `@MapKey(name = "stock_keeping_unit")` when the entity only has field `sku` typically causes metadata or mapping errors, because JPA looks for a non-existent persistent attribute.

### 2.2. The Key Attribute Must Match Type `K`

For example, if `StockItem.sku` is `String`:

~~~java
private String sku;
~~~

then the appropriate declaration is:

~~~java
Map<String, StockItem>
~~~

If the key comes from a `Long` attribute:

~~~java
@MapKey(name = "externalId")
private Map<Long, StockItem> itemsByExternalId;
~~~

If the key comes from an enum attribute:

~~~java
@MapKey(name = "state")
private Map<StockState, StockItem> itemsByState;
~~~

verify whether each state truly corresponds to at most one `StockItem` per `Warehouse`. If multiple rows share `state = AVAILABLE`, `Map<StockState, StockItem>` cannot represent that dataset completely.

**Do not pick a key merely because an attribute exists; pick an attribute whose business uniqueness matches `Map` semantics.**

## 3. Complete Example: Warehouse Mapping StockItems by SKU

### 3.1. Database Design

PostgreSQL example:

~~~sql
CREATE TABLE warehouse (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(150) NOT NULL
);

CREATE TABLE stock_item (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    warehouse_id BIGINT NOT NULL,
    sku VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL,

    CONSTRAINT fk_stock_item_warehouse
        FOREIGN KEY (warehouse_id)
        REFERENCES warehouse(id),

    CONSTRAINT uk_stock_item_warehouse_sku
        UNIQUE (warehouse_id, sku),

    CONSTRAINT ck_stock_item_quantity
        CHECK (quantity >= 0)
);
~~~

Meaning:

- `stock_item.id` is `StockItem`'s own primary key.
- `warehouse_id` is an FK to `Warehouse.id`.
- `sku` is the business code used as the `Map` key.
- `UNIQUE(warehouse_id, sku)` guarantees two rows with the same SKU cannot exist in one warehouse.
- `quantity >= 0` is a storage rule; the application should also validate before writing.

Diagram:

~~~text
Warehouse(id = 10)
  |
  +-- itemsBySku["SKU-001"] --> StockItem(id=501, sku="SKU-001")
  |
  +-- itemsBySku["SKU-002"] --> StockItem(id=502, sku="SKU-002")
  |
  +-- itemsBySku["SKU-003"] --> StockItem(id=503, sku="SKU-003")

The stock_item table has only one sku column, with no extra map_key column.
~~~

### 3.2. The `Warehouse` Entity

~~~java
package com.example.inventory.domain;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.MapKey;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

@Entity
@Table(name = "warehouse")
public class Warehouse {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 150)
    private String name;

    @OneToMany(
        mappedBy = "warehouse",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    @MapKey(name = "sku")
    private Map<String, StockItem> itemsBySku = new HashMap<>();

    protected Warehouse() {
        // Constructor for JPA.
    }

    public Warehouse(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Warehouse name is required");
        }
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Map<String, StockItem> getItemsBySku() {
        return Collections.unmodifiableMap(itemsBySku);
    }

    public StockItem getItem(String sku) {
        return itemsBySku.get(sku);
    }

    public void addItem(String sku, int quantity) {
        if (itemsBySku.containsKey(sku)) {
            throw new IllegalArgumentException(
                "SKU already exists in this warehouse: " + sku
            );
        }

        StockItem item = new StockItem(this, sku, quantity);
        itemsBySku.put(item.getSku(), item);
    }

    public void removeItem(String sku) {
        StockItem removed = itemsBySku.remove(sku);
        if (removed != null) {
            removed.detachFromWarehouse();
        }
    }
}
~~~

Key points:

1. `@OneToMany(mappedBy = "warehouse")` identifies the inverse side of the association; `StockItem` manages the FK.
2. `@MapKey(name = "sku")` uses `StockItem.sku` as the `Map` key.
3. `cascade = ALL` and `orphanRemoval = true` are **lifecycle** choices fitting an example where stock lines belong to `Warehouse`. If history must be kept or row deletion disallowed, the policy differs.
4. `addItem` constructs a `StockItem` linked to `Warehouse` and inserts it under `item.getSku()`.
5. `getItemsBySku()` returns an unmodifiable view so callers cannot break invariants arbitrarily. On a managed entity, never replace the provider-managed collection with another `Map`.
6. `removeItem` removes the entry from the `Map` and updates the in-memory association; `orphanRemoval` lets JPA delete the dependent entity at the appropriate lifecycle point.

In the example, SKU is validated against a business format inside `StockItem`. In real systems, normalize inputs at the boundary/service before calling `getItem` or `removeItem` to avoid case and whitespace mismatches.

### 3.3. The `StockItem` Entity

~~~java
package com.example.inventory.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

import java.util.Locale;

@Entity
@Table(
    name = "stock_item",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_stock_item_warehouse_sku",
        columnNames = {"warehouse_id", "sku"}
    )
)
public class StockItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "warehouse_id", nullable = false)
    private Warehouse warehouse;

    @Column(name = "sku", nullable = false, length = 40)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected StockItem() {
        // Constructor for JPA.
    }

    StockItem(Warehouse warehouse, String sku, int quantity) {
        if (warehouse == null) {
            throw new IllegalArgumentException("Warehouse is required");
        }
        if (sku == null) {
            throw new IllegalArgumentException("SKU is required");
        }

        String normalized = sku.trim().toUpperCase(Locale.ROOT);
        if (!normalized.matches("[A-Z0-9-]{1,40}")) {
            throw new IllegalArgumentException("Invalid SKU: " + sku);
        }
        if (quantity < 0) {
            throw new IllegalArgumentException(
                "Quantity must not be negative"
            );
        }

        this.warehouse = warehouse;
        this.sku = normalized;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public Warehouse getWarehouse() {
        return warehouse;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public void adjustQuantity(int delta) {
        int next = Math.addExact(quantity, delta);
        if (next < 0) {
            throw new IllegalArgumentException(
                "Insufficient stock"
            );
        }
        this.quantity = next;
    }

    void detachFromWarehouse() {
        this.warehouse = null;
    }
}
~~~

`StockItem` has its own PK yet also has a business attribute `sku`, and **`sku` itself serves as the `Map` key**. Do not confuse them:

~~~text
Warehouse.itemsBySku key       -> StockItem.sku
StockItem primary key          -> StockItem.id
StockItem foreign key          -> stock_item.warehouse_id
~~~

In the example, the constructor assigns `sku` once and exposes no setter to modify SKU. This is intentional: **a `Map` key should remain stable after the entity enters the collection**.

Note on `detachFromWarehouse`: this helper is only meant when detaching the entity from a collection with `orphanRemoval = true`. An orphaned entity is scheduled for deletion on flush, not meant to become a valid stock row with a null FK. If you do not use orphan removal or need to transfer a `StockItem` to another warehouse, design separate operations and constraints.

### 3.4. Saving a Warehouse Together with Its Stock Items

Using Spring:

~~~java
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class WarehouseService {

    private final EntityManager entityManager;

    public WarehouseService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional
    public Long createWarehouse() {
        Warehouse warehouse = new Warehouse("South Warehouse");

        warehouse.addItem("SKU-001", 15);
        warehouse.addItem("SKU-002", 7);

        entityManager.persist(warehouse);

        // Cascade PERSIST saves the new StockItems.
        // No need to call persist per element when cascade is mapped properly.
        return warehouse.getId();
    }
}
~~~

`@Transactional` is a Spring annotation, not pure JPA. If the method opens the outermost transaction and runs through a Spring proxy, the transaction manager commits when execution finishes normally; if it participates in an enclosing outer transaction, the returned ID **does not prove the outer transaction has committed**.

In pure `RESOURCE_LOCAL` JPA, manage transactions using `EntityTransaction`. `persist`/`flush` and ID assignment each have their own timing and must not be equated with commit.

### 3.5. Reading from the Database

~~~java
Warehouse warehouse =
    entityManager.find(Warehouse.class, warehouseId);

StockItem first = warehouse.getItemsBySku().get("SKU-001");
~~~

Once `Warehouse` is loaded and the `Map` is initialized, the JPA provider materializes the `Map` entries with keys taken from `StockItem.sku`.

However, `@OneToMany` defaults to `LAZY`, and `getItemsBySku().get(...)` **may cause the ORM to load the entire collection**, depending on the provider and persistent `Map` type. Do not assume this `Map.get` always translates into a SQL `WHERE sku = ?` query without loading other elements.

When only one `StockItem` by SKU is needed in a large warehouse, an explicit filtered query is more efficient and predictable.

## 4. The Map Key Is an Attribute of the *Value Entity*, Not a Second Column

Standard reading of the mapping:

~~~java
@OneToMany(mappedBy = "warehouse")
@MapKey(name = "sku")
private Map<String, StockItem> itemsBySku;
~~~

is like defining:

~~~text
Key       = stockItem.sku
Value     = stockItem
Parent    = stockItem.warehouse
~~~

Thus:

- The `Map` key is taken from the **already mapped** `sku` attribute of `StockItem`.
- The `stock_item.sku` column both stores business data and provides the `Map` key.
- No second `stock_item.map_key` column is needed just so JPA knows which key to use.
- No `@Id` is needed on `sku`; `StockItem`'s PK remains `id`.
- To guarantee unique keys **within each `Warehouse`**, add an appropriate schema constraint.

An invalid configuration:

~~~java
@OneToMany(mappedBy = "warehouse")
@MapKey(name = "sku")
@MapKeyColumn(name = "another_sku")
private Map<String, StockItem> itemsBySku;
~~~

`@MapKey` already asks to derive the key from a `StockItem` property, while `@MapKeyColumn` serves a different map-key storage model. Do not combine two annotations with conflicting key sources on the same collection. Clarify whether **the key is derived from the value entity or stored independently in the collection structure**.

## 5. Argumentless `@MapKey`: Key Derived from the Value Entity's Primary Key

`@MapKey` has a `name` attribute defaulting to an empty string. When using:

~~~java
@OneToMany(mappedBy = "warehouse")
@MapKey
private Map<Long, StockItem> itemsById;
~~~

where the value is entity `StockItem` with `@Id Long id`, JPA can use **`StockItem`'s primary key** as the `Map` key.

Compare:

~~~java
@MapKey(name = "sku")
private Map<String, StockItem> itemsBySku;
~~~

and:

~~~java
@MapKey
private Map<Long, StockItem> itemsById;
~~~

| Configuration | Map Key Source | Key Type | Characteristics |
|---|---|---|---|
| `@MapKey(name = "sku")` | `StockItem.sku` | `String` | Business code meaningful to users |
| `@MapKey` or `@MapKey(name = "")` | `StockItem.id` | `Long` | Based on the child entity's technical PK |

**Be careful with generated IDs:** before JPA assigns `id`, a `new StockItem(...)` may have `id == null`. If the application manually inserts items into an ID-keyed `Map` before `persist`, it may insert under a null or unstable key. When the ID is generated later, the Java `Map` does not automatically update its key to the new value.

Hence, using a business code assigned at creation and immutable like `sku` is usually more convenient when building a `Map` of new entities prior to `persist`. With auto-generated primary keys, plan when the collection is materialized or use `List`/`Set` and query by ID.

## 6. Distinguishing `@MapKey` and `@MapKeyColumn`

The two annotations serve different purposes.

### 6.1. `@MapKey(name = "...")`: The Key **Is Already an Attribute** of the Value Entity

~~~java
@OneToMany(mappedBy = "warehouse")
@MapKey(name = "sku")
private Map<String, StockItem> itemsBySku;
~~~

Key source:

~~~text
stock_item.sku
  |
  +-- property StockItem.sku
  |
  +-- key of Warehouse.itemsBySku
~~~

The `sku` column already exists because it is a persistent attribute on `StockItem`.

### 6.2. `@MapKeyColumn`: The Key Has Its Own Column in the Collection Storage Structure

For example, `Warehouse` notes by language code. Each entry is a string, **with no separate value entity**:

~~~java
@ElementCollection
@CollectionTable(
    name = "warehouse_note",
    joinColumns = @JoinColumn(name = "warehouse_id")
)
@MapKeyColumn(name = "locale_code", length = 10)
@Column(name = "note_text", length = 500)
private Map<String, String> notesByLocale = new HashMap<>();
~~~

Illustrative schema:

~~~sql
CREATE TABLE warehouse_note (
    warehouse_id BIGINT NOT NULL
        REFERENCES warehouse(id),
    locale_code VARCHAR(10) NOT NULL,
    note_text VARCHAR(500),
    PRIMARY KEY (warehouse_id, locale_code)
);
~~~

Here:

- The `Map` key is `locale_code`, stored in the `warehouse_note` collection table.
- The `Map` value is the `note_text` string, not an entity with its own `localeCode` field.
- `@MapKeyColumn` maps the `Map` key to a dedicated basic column.

### 6.3. Comparison Table

| Criterion | `@MapKey(name = "...")` | `@MapKeyColumn(name = "...")` |
|---|---|---|
| Key source | Persistent attribute on the value entity | Column used to store the `Map`'s key |
| Example | `StockItem.sku` | `warehouse_note.locale_code` |
| Commonly used with | Map holding value entities in an association | Map with basic keys in an element collection or suitable collection mapping |
| Dedicated map key column separate from value attribute? | No, reuses the value attribute's column | Has a column storing the map key |
| What does `name` refer to? | Java property name | Database column name |
| Typical mistake | Passing a SQL column name to `name` | Using it to pick a field on a value entity |

Do not use `@MapKeyColumn` just because you see the word "Map" if the real goal is "use `StockItem`'s `sku` as the key".

## 7. Distinguishing `@MapKey(name)` and `@MapKeyJoinColumn`

Some `Map`s have **an entity as the key**, such as `Map<Product, StockItem>`. If the `StockItem` value already has a `product` association attribute, you can derive the `Map` key directly from that association:

~~~java
// Inside StockItem:
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "product_id", nullable = false)
private Product product;

// Inside Warehouse:
@OneToMany(mappedBy = "warehouse")
@MapKey(name = "product")
private Map<Product, StockItem> itemsByProduct;
~~~

Here `@MapKey(name = "product")` selects **the `StockItem.product` attribute**. The `Map` key is the `Product` entity; type `K` in the `Map` must match.

This differs from `@MapKeyJoinColumn`, which configures **an entity-referenced `Map` key with its own join column** in mappings where the key is not derived from a property on the value entity in the manner above.

Design comparison examples:

| Requirement | How to think about it |
|---|---|
| Map key is `StockItem.sku` | `@MapKey(name = "sku")` |
| Map key is `StockItem.product` | `@MapKey(name = "product")` |
| Map has a separate entity-reference key needing a map join column | Consider `@MapKeyJoinColumn` in an appropriate association/collection structure |
| Map has a basic key independent of the value | Consider `@MapKeyColumn` |

**Do not confuse `@MapKeyJoinColumn` with `@JoinColumn`** on `@ManyToOne` in `StockItem`. `@JoinColumn(name = "warehouse_id")` on `StockItem.warehouse` defines the FK from `StockItem` to its parent; it does not state whether the `Map` is indexed by SKU or `Product`.

When using an entity as a `Map` key, pay close attention to `equals/hashCode` and key entity identity. An unstable key can cause `Map.get(...)` to behave unexpectedly.

## 8. Annotation Placement and Owning Side of the Relationship

With the mapping:

~~~java
// Warehouse
@OneToMany(mappedBy = "warehouse")
@MapKey(name = "sku")
private Map<String, StockItem> itemsBySku;

// StockItem
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "warehouse_id", nullable = false)
private Warehouse warehouse;
~~~

the owning side of the link to warehouse is `StockItem.warehouse`. `Warehouse.itemsBySku` is the `inverse side` because of `mappedBy`.

### 8.1. `mappedBy` and `@MapKey(name)` Point to Two Different Attributes

- `mappedBy = "warehouse"`: the **parent relationship** field on `StockItem`. It determines the FK.
- `@MapKey(name = "sku")`: the **`Map` key value** field on `StockItem`. It determines how the collection is organized in Java.

Both take Java property names, yet they serve different roles. Visually:

~~~text
Warehouse.itemsBySku
    |-- mappedBy="warehouse"
    |      |
    |      +---- StockItem.warehouse --> stock_item.warehouse_id (FK)
    |
    +-- @MapKey(name="sku")
           |
           +---- StockItem.sku -------> stock_item.sku (map key)
~~~

### 8.2. Updating the Owning Side Is Essential

If code only executes:

~~~java
warehouse.getItemsBySku().put("SKU-001", item);
~~~

while `item.warehouse` remains `null`, the FK owning side has not been set. Moreover, letting callers access a mutable `Map` directly can break invariants and cause unintended orphan removal.

Use helpers to:

1. Ensure the SKU is valid and well-formatted.
2. Reject duplicate keys.
3. Assign `item.warehouse`.
4. Insert `item` under the exact `item.getSku()`.
5. Update both sides when removing the association.
6. Execute inside an appropriate transaction when the entity is managed.

**`@MapKey` does not replace `mappedBy` or maintaining the owning side.**

### 8.3. Field Access vs. Property Access

JPA can use field access (e.g., `@Id` on fields) or property access (e.g., `@Id` on getters). Place `@MapKey` alongside the association mapping annotation matching your active access strategy:

~~~java
// Field access:
@OneToMany(mappedBy = "warehouse")
@MapKey(name = "sku")
private Map<String, StockItem> itemsBySku;
~~~

Or:

~~~java
// Property access:
@OneToMany(mappedBy = "warehouse")
@MapKey(name = "sku")
public Map<String, StockItem> getItemsBySku() {
    return itemsBySku;
}
~~~

Do not scatter annotations inconsistently across fields and getters. If you need to switch access strategy in a specific place, use `@Access` per JPA rules.

## 9. Why Should Map Keys Be Immutable or Rarely Changed?

This is one of the easiest traps with `@MapKey(name)`.

Suppose the `Map` already holds:

~~~java
StockItem item = warehouse.getItemsBySku().get("SKU-001");
// Map currently has: "SKU-001" -> item
~~~

If code then changes `item.sku` to `"SKU-999"`:

~~~java
item.setSku("SKU-999");
~~~

the existing in-memory Java `Map` **does not automatically update the key** to `"SKU-999"`. It may keep `"SKU-001" -> item` until the collection is reloaded or adjusted by the application.

Surprising result:

~~~text
StockItem.sku                     = "SKU-999"
itemsBySku.containsKey("SKU-001") = true  (may still hold in loaded Map)
itemsBySku.containsKey("SKU-999") = false
~~~

JPA treats entity attributes and `Map` state as parts of the persistence context, yet **does not guarantee automatically re-keying the `Map` the moment a property is mutated**. Under `@MapKey` semantics, after loading a collection, mutating the attribute used as the key is not automatically reflected immediately in the keys of the in-memory `Map`.

### 9.1. Simple Solution: Pick a Stable Attribute

In the warehouse example:

- Treat SKU as the business code identifying a `StockItem` inside a `Warehouse`.
- Do not expose a public `setSku` setter on persistent `StockItem`s.
- If an SKU typo must be corrected, design a dedicated controlled operation.
- When a change actually occurs, keep the transaction, DB constraints, and in-memory `Map` consistent.
- If SKUs can change frequently, consider using a more stable `Map` key or using `List`/`Set` and querying by SKU.

### 9.2. Should You Remove the Old Key and Put the New Key?

Some Java code writes:

~~~java
StockItem item = itemsBySku.remove(oldSku);
item.changeSku(newSku);
itemsBySku.put(newSku, item);
~~~

From a Java perspective this produces the right `Map`, yet **do not apply it mechanically on a persistent `Map` with `orphanRemoval = true`**. When an element is removed from the association, the provider may mark the entity as an orphan for deletion; re-adding the same object under a new key within the same flush cycle can produce unexpected behavior depending on timing and provider.

If business rules allow changing codes:

1. Prefer a clear domain API without exposing free-form setters.
2. Understand the limits of `orphanRemoval` and `StockItem` lifecycle.
3. Perform the operation inside a transaction, avoiding intermediate flushes of inconsistent state.
4. Check unique constraints against the new SKU.
5. If needed, design a deliberate replace/delete-recreate mechanism or choose a different model.
6. Observe actual provider behavior on persistent collections.

With keys that change often, a derived-key `Map` may not be the most convenient choice.

### 9.3. A Key Derived from an Association Attribute Can Also Change Indirectly

If using `@MapKey(name = "product")` with `Product` as an entity key, changing `StockItem.product` to another `Product` also changes the key source. An already-loaded `Map` may not automatically re-key.

Additionally, if the entity key uses `equals/hashCode` based on an unassigned ID, changing the key's hash after `persist` can break lookups in a hash-based `Map`. Design stable equality and do not change keys after placing them in a `Map`.

## 10. Database-Level Unique Constraints Are Necessary

A Java `Map` holds only one value per key, yet multiple threads, instances, and non-JPA write paths can still create duplicate SKU records.

A dangerous example:

~~~text
Warehouse 10:
stock_item(id=1, warehouse_id=10, sku="SKU-001")
stock_item(id=2, warehouse_id=10, sku="SKU-001")
~~~

Both records belong to the same `Warehouse` and share the same map key. When loaded into `Map<String, StockItem>`, the `Map` structure cannot represent both under a single unique key. Exact load/overwrite behavior depends on the provider, and data can appear missing at the Java layer.

Therefore, the schema should include:

~~~sql
CONSTRAINT uk_stock_item_warehouse_sku
    UNIQUE (warehouse_id, sku)
~~~

Alongside:

~~~sql
warehouse_id BIGINT NOT NULL,
sku VARCHAR(40) NOT NULL
~~~

to prevent null `Map` keys and parentless rows.

### 10.1. Global UNIQUE or Scoped to Parent?

Choose according to business rules:

- If SKUs are only unique within each warehouse: `UNIQUE(warehouse_id, sku)`.
- If SKU is a system-wide code independent of any warehouse: you may need `UNIQUE(sku)` on a `Product` catalog table, with `StockItem` referencing `Product` by FK.
- If versions or effective dates exist: you may need to widen the unique key, e.g., `(warehouse_id, sku, effective_date)`, in which case the `Map` key must also represent sufficient information.

No default `UNIQUE` constraint is guaranteed across every schema by `@MapKey(name="sku")` alone. JPA metadata and migrations must be designed together.

### 10.2. Collation Affects Uniqueness of String Keys

If the DB uses a case-insensitive collation, `"sku-001"` and `"SKU-001"` may collide under a `UNIQUE` constraint, whereas a standard `HashMap<String, StockItem>` uses `String.equals` and treats them as distinct.

Hence, establish a clear canonicalization convention, e.g.:

~~~java
String normalized =
    rawSku.trim().toUpperCase(Locale.ROOT);
~~~

In the entity example, this normalization runs in the constructor. The application must apply the same rule when adding, looking up, and removing; DB collation/indexes must also align with that policy. Do not assume Java and the database share the same text comparison rules.

## 11. Querying via Map in JPQL: `KEY`, `VALUE`, and Joins

JPA supports Map expressions in JPQL, notably `KEY(...)` and `VALUE(...)` on a map-valued association's join variable.

Suppose `Warehouse.itemsBySku` is mapped as before.

### 11.1. Looking Up a Stock Item by SKU in JPQL

~~~java
List<StockItem> items = entityManager.createQuery(
        "SELECT item " +
        "FROM Warehouse w JOIN w.itemsBySku item " +
        "WHERE w.id = :warehouseId AND KEY(item) = :sku",
        StockItem.class
    )
    .setParameter("warehouseId", warehouseId)
    .setParameter("sku", "SKU-001")
    .getResultList();
~~~

Explanation:

- `JOIN w.itemsBySku item` navigates from `Warehouse` to the value elements in the `Map`.
- `KEY(item)` accesses the `Map` key of the joined entry.
- With `@MapKey(name = "sku")`, that key is derived from `StockItem.sku`.
- `item` represents the value entity `StockItem` in JPQL.

An equivalent query in meaning:

~~~java
List<StockItem> items = entityManager.createQuery(
        "SELECT item FROM StockItem item " +
        "WHERE item.warehouse.id = :warehouseId " +
        "AND item.sku = :sku",
        StockItem.class
    )
    .setParameter("warehouseId", warehouseId)
    .setParameter("sku", "SKU-001")
    .getResultList();
~~~

The second form does not rely on navigating the map-valued association in the query; it is often simpler when you only need to look up one row by code.

### 11.2. Selecting Both the Key and the Value Entity

~~~java
List<Object[]> rows = entityManager.createQuery(
        "SELECT KEY(item), VALUE(item) " +
        "FROM Warehouse w JOIN w.itemsBySku item " +
        "WHERE w.id = :warehouseId",
        Object[].class
    )
    .setParameter("warehouseId", warehouseId)
    .getResultList();

for (Object[] row : rows) {
    String sku = (String) row[0];
    StockItem item = (StockItem) row[1];

    System.out.println(sku + " -> " + item.getQuantity());
}
~~~

`KEY(item)` is the map key and `VALUE(item)` is the map value. Here `VALUE(item)` is the `StockItem` entity.

Providers may optimize SQL differently, while JPQL semantics operate on JPA entity/attribute names rather than SQL table names.

### 11.3. Querying by Value Attribute Instead of KEY

Because the `Map` key comes from an attribute of `StockItem`, you can also write:

~~~jpql
SELECT item
FROM Warehouse w JOIN w.itemsBySku item
WHERE w.id = :warehouseId
  AND item.sku = :sku
~~~

This works when `sku` is a basic attribute mapped normally. Using `KEY(item)` emphasizes map-valued association semantics; using `item.sku` emphasizes the value entity's attribute. Both allow the provider to generate SQL conditions over the same underlying data.

### 11.4. When Only One Record Is Needed, Do Not Load a Huge Map

Suppose a `Warehouse` has 200,000 `StockItem`s. Calling:

~~~java
warehouse.getItemsBySku().get("SKU-001");
~~~

can force the ORM to load an unnecessary amount of data if the collection is uninitialized and the provider does not optimize single-entry access.

For looking up a single SKU, a direct repository query is much easier to control:

~~~java
public StockItem findByWarehouseAndSku(
        Long warehouseId, String sku) {

    return entityManager.createQuery(
            "SELECT s FROM StockItem s " +
            "WHERE s.warehouse.id = :warehouseId AND s.sku = :sku",
            StockItem.class
        )
        .setParameter("warehouseId", warehouseId)
        .setParameter("sku", sku)
        .getResultStream()
        .findFirst()
        .orElse(null);
}
~~~

This uses the JPA `getResultStream()` API; `getResultList()` can be used if your project follows another convention. `UNIQUE(warehouse_id, sku)` in the DB backs the expectation of at most one result.

## 12. Fetching and Persistent Maps

### 12.1. LAZY Default on One-to-Many

`@OneToMany` defaults to `LAZY` fetching, so collections normally load on access. However, the provider may implement the field with a proxy/wrapper other than `HashMap`, and certain operations can trigger SQL.

Example:

~~~java
Warehouse warehouse =
    entityManager.find(Warehouse.class, warehouseId);

Map<String, StockItem> items = warehouse.getItemsBySku();
int count = items.size();
~~~

`size()` may trigger initializing the collection or a dedicated count query depending on provider features. Do not infer exact SQL solely from `items` being a `Map`.

### 12.2. The N+1 Problem

Loading a list of 100 `Warehouse`s and then iterating over each warehouse's `itemsBySku` can trigger one query for the warehouse list plus many additional queries to load collections.

Consider:

- Loading only warehouse summaries with DTOs omitting the `Map` when the screen needs no details.
- Loading details for one warehouse when the user opens a warehouse page.
- Using JPQL fetch joins / `EntityGraph` per use case.
- When details for multiple warehouses are needed, using separate queries, batching, or provider-supported strategies.
- Inspecting actual SQL and data sizes.

### 12.3. Fetch-Joining a Map

Example:

~~~java
List<Warehouse> warehouses = entityManager.createQuery(
        "SELECT DISTINCT w " +
        "FROM Warehouse w LEFT JOIN FETCH w.itemsBySku " +
        "WHERE w.id = :id",
        Warehouse.class
    )
    .setParameter("id", warehouseId)
    .getResultList();
~~~

Fetch join loads the `Warehouse`'s `StockItem`s in the same query. However, joining a collection multiplies SQL rows and is unsuitable for direct pagination over a list of many `Warehouse`s. Design queries around actual needs.

### 12.4. Avoid Returning Entity Maps Directly as JSON

A bidirectional graph:

~~~text
Warehouse.itemsBySku
       |
       v
StockItem.warehouse
       |
       v
Warehouse.itemsBySku
       | ...
~~~

can cause serializers to recurse infinitely, load collections outside transactions, or produce huge payloads. Usually convert to DTOs:

~~~java
public record StockItemDto(
    String sku,
    int quantity
) {}

public record WarehouseDto(
    Long id,
    String name,
    List<StockItemDto> items
) {}
~~~

DTOs let you control exposed data, element counts, ordering, and pagination policies instead of exposing the whole persistent `Map`.

## 13. Relationship and Collection Lifecycles

For `Warehouse.itemsBySku`:

~~~java
@OneToMany(
    mappedBy = "warehouse",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
@MapKey(name = "sku")
private Map<String, StockItem> itemsBySku;
~~~

`CascadeType.ALL` includes `PERSIST`, `MERGE`, `REMOVE`, and other JPA operations. This expresses the decision that `StockItem` is managed under `Warehouse`'s lifecycle.

**However, `Map` does not inherently mean lifecycle ownership.** If the value is a shared entity—e.g., `Map<String, Product>` representing an existing `Product` catalog—`cascade = REMOVE` is usually inappropriate. Choose cascade based on domain rules, not merely because the data type is `Map`.

### 13.1. `orphanRemoval` When Removing an Entry

If a `StockItem` makes no sense once removed from a warehouse:

~~~java
warehouse.removeItem("SKU-001");
~~~

and the mapping has `orphanRemoval = true`, the provider can delete the `StockItem` record on flush per JPA rules.

Do not naively assume:

~~~java
itemsBySku.remove("SKU-001");
~~~

always equals:

~~~sql
DELETE FROM stock_item WHERE sku = 'SKU-001';
~~~

The provider must identify the removed entity within the context of the relationship, transaction, and mapping. Actual SQL may differ, including PK/FK conditions or extra internal operations.

### 13.2. Do Not Put `CascadeType.REMOVE` on Independent Value Entities

A `Map` representing "a department's assigned employees by employee code" may hold `Employee`s that exist independently. Deleting a department does not necessarily mean deleting all employee accounts. That case may call for nulling the FK, transferring employees to another unit, or retaining history; cascade `REMOVE` must be decided separately.

### 13.3. Replacing the Map Instance on a Managed Entity

Do not write:

~~~java
warehouse.itemsBySku = new HashMap<>();
~~~

to "delete all rows" on a managed entity with a persistent collection. This can make the ORM lose its collection-tracking wrapper or fail to apply `orphanRemoval` as intended.

Instead, use entry-level helpers or a lifecycle-aware `clearInventory` operation, verify deletion effects, and manage transactions clearly.

## 14. Other Map Key Types Derivable from Value Entities

Keys are not always `String`. JPA can use any suitable persistent attribute of the value entity.

### 14.1. Integer Code Keys

~~~java
// StockItem:
@Column(name = "position_no", nullable = false)
private Integer positionNo;

// Warehouse:
@OneToMany(mappedBy = "warehouse")
@MapKey(name = "positionNo")
private Map<Integer, StockItem> itemsByPosition;
~~~

The business must guarantee `positionNo` does not repeat within the same `Warehouse`. If position numbers change often, `Map` desynchronization risks must also be handled.

### 14.2. Status Enum Keys

~~~java
public enum SlotType {
    PRIMARY,
    RESERVE,
    RETURNED
}
~~~

If each `Warehouse` can have **at most one `StockItem` per `SlotType`**, you can write:

~~~java
// StockItem:
@Enumerated(EnumType.STRING)
@Column(name = "slot_type", length = 20, nullable = false)
private SlotType slotType;

// Warehouse:
@OneToMany(mappedBy = "warehouse")
@MapKey(name = "slotType")
private Map<SlotType, StockItem> itemsBySlotType;
~~~

`@Enumerated(EnumType.STRING)` on **`StockItem.slotType`** determines how the enum is stored in the column. `@MapKey(name="slotType")` uses that attribute as the key.

If a warehouse can have multiple `StockItem`s with `slotType = PRIMARY`, this `Map` **does not fit**; pick another unique key or build `Map<SlotType, List<StockItem>>` in the DTO/service layer (not directly mapped as a similar JPA collection).

### 14.3. Associated Entity Keys

~~~java
// Inside StockItem:
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "product_id", nullable = false)
private Product product;

// Inside Warehouse:
@OneToMany(mappedBy = "warehouse")
@MapKey(name = "product")
private Map<Product, StockItem> itemsByProduct;
~~~

This design states each `Product` has at most one `StockItem` row per `Warehouse`. The database should enforce `UNIQUE(warehouse_id, product_id)` if that is a true invariant.

When keys are entities, watch identity and `equals/hashCode`. If a new `Product` is unpersisted and its ID is generated, using it as a `HashMap` key can fail when its hash changes. In many systems, a simple/stable key like SKU or a controlled `Product` ID is easier to work with.

### 14.4. Primary Key as Map Key

~~~java
@OneToMany(mappedBy = "warehouse")
@MapKey
private Map<Long, StockItem> itemsById;
~~~

This fits when objects are already persisted and always have IDs. If new `StockItem`s must be added to the `Map` before IDs are generated, this design is less convenient than a business key known upfront.

## 15. What If One Key Has Multiple Values?

Suppose business requirements state: "A `Warehouse` has multiple `StockItem`s in the same category `ELECTRONICS`."

This **cannot** be completely mapped with:

~~~java
@MapKey(name = "category")
private Map<String, StockItem> itemsByCategory;
~~~

because multiple `StockItem`s can share a category. `Map<String, StockItem>` holds only one value per key.

Alternative design options:

1. Store the collection as `List<StockItem>` or `Set<StockItem>` and query/group by category.
2. Build `Map<String, List<StockItem>>` in the service/DTO layer by grouping queried data, rather than assuming it is a direct JPA association.
3. If "category" is an entity with its own identity, map `@ManyToOne` to `Category` and query by `Category`.
4. If each category has a summary parent record with items inside, model the summary entity and its collection.

**A `Map` key must map one-to-one to a value element within the collection's scope**, even though the parent–child entity relationship remains one-to-many.

### 15.1. When the True Key Is Composite

If the logical identity of a stock row depends on both `sku` and `batchNo`, using only SKU is incomplete:

~~~text
SKU-001, batch-A
SKU-001, batch-B
~~~

Two rows with the same SKU can coexist, so `Map<String, StockItem>` keyed by SKU does not fit. You can create a composite key value type at the domain layer, use suitable query structures, or map an embedded/natural key according to JPA features and practical needs. Never force two records onto the same key expecting the ORM to retain both.

## 16. Other Map-Related Annotations That Solve Different Problems

| Annotation | Effect | Primary choice when key comes from a value entity property? |
|---|---|---|
| `@MapKey(name = "sku")` | Uses the `sku` attribute of the value entity as `Map` key | **Yes** |
| `@MapKey` | Uses the primary key of the value entity as `Map` key | When the key should be the PK |
| `@MapKeyColumn` | Maps a dedicated column storing a basic key | No, if the key is already `StockItem.sku` |
| `@MapKeyJoinColumn` | Configures an entity-reference `Map` key via a join column | No, if just reading basic field `sku` |
| `@MapKeyEnumerated` | Configures storage for an enum used as a separate map key | Not needed just to read an already-mapped `StockItem.slotType` |
| `@MapKeyTemporal` | Configures legacy temporal map keys | Not needed just to read an already-mapped attribute |
| `@ElementCollection` | Collection of basic/embeddable values | Not used for `StockItem` entity collections |
| `@OneToMany` | One-to-many relationship to value entities | Yes in the main example |
| `@ManyToMany` | Many-to-many relationship to value entities | Can combine with `Map` depending on model |
| `@JoinColumn` | Specifies association FK | Needed on the corresponding owning side |
| `mappedBy` | Specifies inverse side of bidirectional relationship | Needed when using inverse associations |
| `@OrderBy` | Configures collection retrieval sort order by attribute | Does not determine `Map` key |
| `@OrderColumn` | Column storing `List` positional order | Not equivalent to `Map` key |

In particular, **`Map` does not imply ordered data**. `HashMap` and many persistent `Map`s do not guarantee iteration order. If the UI needs items sorted by SKU, query with `ORDER BY` or use an ordered structure in the DTO layer. Do not treat `Map` keys as a substitute for ordering requirements.

## 17. Common Errors and How to Fix Them

### 17.1. Using the Column Name Instead of the Property Name

~~~java
@MapKey(name = "stock_keeping_unit")
private Map<String, StockItem> itemsBySku;
~~~

Yet the entity has:

~~~java
@Column(name = "stock_keeping_unit")
private String sku;
~~~

**Issue:** `@MapKey.name` must point to the persistent Java attribute `sku`. Fix:

~~~java
@MapKey(name = "sku")
~~~

### 17.2. Mismatched Map Key Type Declaration

~~~java
@MapKey(name = "sku")
private Map<Long, StockItem> itemsBySku;
~~~

while `sku` is `String`. Mapping can fail at bootstrap or data load. Fix `K` to match the key source:

~~~java
private Map<String, StockItem> itemsBySku;
~~~

### 17.3. Adding to the Map Without Setting the Parent Association

~~~java
warehouse.getMutableMap().put(item.getSku(), item);
~~~

without setting `item.warehouse`. In `@OneToMany(mappedBy="warehouse")`, the child is the owning side. Use a helper setting both the owning side and the collection entry.

### 17.4. Two Child Entities with Duplicate Map Keys

If the database permits two `StockItem`s with the same warehouse and SKU, the `Map` collection cannot represent both. Design `UNIQUE(warehouse_id, sku)` per business rules and reject duplicates in helpers. DB constraints remain the safeguard under concurrency.

### 17.5. Changing SKU After the Map Is Loaded

~~~java
item.setSku("SKU-999");
~~~

The value entity's field changed, yet the Java `Map` may still hold the old key. Consider immutable keys, controlled re-keying, and `orphanRemoval` effects; if keys change frequently, change the mapping structure.

### 17.6. Misusing `@MapKeyColumn`

If `StockItem` already has a `sku` field, do not create an independent key column for the `Map`. Use `@MapKey(name="sku")` instead of configuring `@MapKeyColumn` as if the `Map` key were not stored anywhere yet.

### 17.7. Picking a Non-Unique Key Like Status

`Map<OrderStatus, OrderLine>` cannot hold multiple `OrderLine`s with status `NEW`. Choose a different key or keep a `List`/`Set`. Do not rely on "the `Map` will pick one record", as that silently loses data.

### 17.8. Putting Cascade REMOVE on Shared Entities

If the `Map` value is a system-wide shared `Product`, deleting a `Warehouse` should not delete the `Product`. Cascade and `orphanRemoval` must reflect lifecycles, not "cascade `ALL` on every collection".

### 17.9. Accessing the Map Outside the Persistence Context

If a `LAZY` one-to-many has not loaded, calling `getItemsBySku()` after closing the `EntityManager`/session can trigger lazy-loading errors on some providers. Use DTOs/projections or fetch what is needed within the transaction.

### 17.10. Using Map Keys as Display Order

`Map` keys do not guarantee a sorted `Map`. If ascending SKU order is needed, query with `ORDER BY` or sort at the presentation layer; do not infer sorting from `@MapKey`.

## 18. Process for Designing a Map Association for a Business Model

Apply this sequence to any one-to-many relationship.

### Step 1. Identify Key-Based Lookup Needs

Does the business frequently ask "get the element by code X"? If it only displays all elements in order, a `List` or dedicated query may be simpler.

### Step 2. Identify Where the Key Lives

- Key is an existing attribute of the value entity -> consider `@MapKey(name="...")`.
- Key is the primary key of the value entity -> consider argumentless `@MapKey`.
- Key is an independent attribute of the `Map` entry needing its own column -> consider `@MapKeyColumn`.
- Key is an independent entity reference needing its own join column -> consider `@MapKeyJoinColumn`.

### Step 3. Prove Uniqueness

Check whether two values can share a key within one parent. If so, `Map<K,V>` cannot represent the full data. If not, design a `UNIQUE` constraint scoped by key and parent.

### Step 4. Identify the Owning Side

If the FK resides in the child table, place `@ManyToOne` and `@JoinColumn` on the child, and `@OneToMany(mappedBy="...")` on the parent. Ensure `mappedBy` matches the exact Java field name.

### Step 5. Choose Key Stability

Keys should stay stable after entries enter the `Map`. If changes are possible, design an explicit re-key operation; do not expect JPA to update loaded `Map` keys automatically.

### Step 6. Choose Cascade and orphanRemoval by Lifecycle

Distinguish value entities wholly dependent on the parent from shared entities. Decide deletion, parent transfers, and history retention before enabling cascade.

### Step 7. Choose Querying and Fetching

`Map` fits navigating loaded data. For large collections or single-entry lookups, queries filtered by FK and key are often more efficient. Inspect actual SQL.

### Step 8. Design Transactions and Database Constraints

Validate inputs, normalize codes, reject key collisions in Java, and enforce `UNIQUE`/`FK`/`NOT NULL` in the DB. Never equate `persist` or ID generation with a successful commit.

## 19. Practice Exercises

### Exercise 1. Reading the Mapping

Given:

~~~java
@Entity
class Department {

    @Id
    Long id;

    @OneToMany(mappedBy = "department")
    @MapKey(name = "employeeCode")
    Map<String, Employee> employeesByCode;
}

@Entity
class Employee {

    @Id
    Long id;

    @ManyToOne
    @JoinColumn(name = "department_id")
    Department department;

    @Column(name = "employee_code")
    String employeeCode;
}
~~~

**Question:** Where does the `Map` key come from? Which table holds the FK? Is `mappedBy = "department"` a column name?

**Answer:** The `Map` key comes from `Employee.employeeCode`; the FK is `employee.department_id`; `mappedBy` is the Java field name `Employee.department`, not a column name. If `employeeCode` is unique within each `Department`, add an appropriate constraint `UNIQUE(department_id, employee_code)`.

### Exercise 2. Comparing `@MapKey` and `@MapKeyColumn`

A system has:

~~~java
@ElementCollection
@CollectionTable(name = "product_translation")
@MapKeyColumn(name = "language_code")
@Column(name = "translated_name")
Map<String, String> namesByLanguage;
~~~

**Question:** Should `@MapKeyColumn(name="language_code")` be replaced with `@MapKey(name="languageCode")`?

**Answer:** Not in this design. The `Map` value is a `String`, not a value entity with a persistent `languageCode` property. The key is stored separately in the collection table, so `@MapKeyColumn` fits.

### Exercise 3. Non-Unique Keys

A `Warehouse` has 20 stock lines with `status = AVAILABLE`. A developer proposes:

~~~java
@MapKey(name = "status")
Map<StockStatus, StockItem> itemsByStatus;
~~~

**Question:** What is wrong here?

**Answer:** A `Map` stores at most one `StockItem` for key `AVAILABLE`. If the business permits multiple lines with the same status, this `Map` cannot represent the relationship completely. Choose unique SKU or use `List`/`Set` and group in the query/DTO layer.

### Exercise 4. Changing a Key Attribute

A `Map` is loaded with entry `"SKU-001" -> item`. Code then changes `item.sku` to `"SKU-002"`.

**Question:** Is `map.get("SKU-002")` guaranteed to return `item` immediately?

**Answer:** No. A loaded `Map` does not necessarily re-key automatically when the value's attribute changes. Prefer stable keys or perform controlled updates; be especially careful if the collection uses `orphanRemoval`.

### Exercise 5. Designing UNIQUE

`StockItem` has columns `id`, `warehouse_id`, `sku`. SKU only needs to be unique within one warehouse.

**Question:** Use `UNIQUE(sku)` or `UNIQUE(warehouse_id, sku)`?

**Answer:** `UNIQUE(warehouse_id, sku)`. This guarantees each `Warehouse` has one `StockItem` per SKU while allowing the same SKU to exist in multiple warehouses.

### Exercise 6. Querying a Single Entry

A warehouse has 300,000 stock lines. An API receives `warehouseId` and `sku` and only needs to return the quantity.

**Question:** Should it always `find(Warehouse.class, id)` and then `itemsBySku.get(sku)`?

**Answer:** Not necessarily. If the collection is `LAZY`, accessing the `Map` can trigger loading many elements. Querying `StockItem` directly by `warehouse.id` and `sku`, or projecting just `quantity`, usually optimizes loaded data volume.

### Exercise 7. Entity as Map Key

`StockItem` has `@ManyToOne Product product`. In `Warehouse`:

~~~java
@MapKey(name = "product")
private Map<Product, StockItem> itemsByProduct;
~~~

**Question:** Is the `Map` key `product_id` as a `Long`?

**Answer:** No. Per this configuration, the `Map` key is **the `Product` entity** (Java attribute `StockItem.product`). If you want `Map<Long, StockItem>` keyed by `Product` ID, choose a different mapping/architecture; `@MapKey(name="product")` does not convert the key type to `Long`.

## 20. Summary of Core Principles

~~~text
Warehouse.itemsBySku : Map<String, StockItem>
          |
          | @OneToMany(mappedBy = "warehouse")
          v
      StockItem.warehouse  ----------> stock_item.warehouse_id (FK)
          |
          | @MapKey(name = "sku")
          v
      StockItem.sku        ----------> stock_item.sku (map key)
          |
          | @Id
          v
      StockItem.id         ----------> stock_item.id (PK)
~~~

Key principles:

1. **`@MapKey(name = "...")` derives the `Map` key from a persistent attribute of the value entity**; `name` is the Java property name, not the SQL column name.
2. **A `Map` key does not have to be the primary key.** For instance, `StockItem.sku` acts as the `Map` key while `StockItem.id` remains the technical PK.
3. **When the key already exists on the value entity, no separate map key column is needed.** This is the key distinction from `@MapKeyColumn`.
4. **The key must be unique within the `Map`'s scope.** Protect the invariant with constraints like `UNIQUE(warehouse_id, sku)`.
5. **`mappedBy` and `@MapKey.name` solve two different things:** one identifies the association's owning side, the other selects the attribute used as the `Map` key.
6. **JPA does not automatically fix keys in an already-loaded `Map` when the value's key attribute changes.** Prefer stable keys or design controlled re-key operations.
7. **Do not expect `Map.get` on a persistent collection to be an optimized key-filtered SQL query.** For large collections, use direct JPQL/repository queries.
8. **Cascade and `orphanRemoval` must follow business lifecycles**, rather than enabling `ALL` simply because a `Map` is used.
9. **`KEY(...)` and `VALUE(...)` allow querying map-valued associations in JPQL**, while actual SQL is generated by the provider from the mapping.
10. **If a key has multiple values, `Map<K,V>` cannot hold the full data**; consider `List`/`Set`, DTO grouping, or a different entity model.

Mapping `Map` keys from attributes of associated objects is a natural way to express business requirements that **look up child entities by their own stable codes**. Using `@MapKey(name)`, foreign keys, constraints, and lifecycles properly ensures the Java `Map` faithfully reflects relational data instead of becoming an index layer prone to falling out of sync with the database.
