# Distinguishing Embedded Objects from Independent Entities in JPA

When designing a JPA model, not every Java class holding data should become an entity. A **shipping address**, a **monetary amount**, or a **time range** typically derives its meaning from the values it contains and the object using it. By contrast, a **customer**, an **order**, a **catalog product**, or a **separately registered and tracked address** may need its own identity, lifecycle, and independent relationships.

JPA provides two major mapping approaches:

- **Embedded object** (*embeddable/embedded object*): declared with `@Embeddable` and used via `@Embedded`. This object is part of the owning entity's state, typically stored directly in columns belonging to that entity's table.
- **Independent entity** (*entity with its own identity*): declared with `@Entity` and `@Id` or `@EmbeddedId`. The object has an identity managed by JPA, can have its own table, and is referenced through relationships such as `@ManyToOne` or `@OneToOne`.

The distinction does not lie in the number of fields or whether two classes reuse similar data. The deciding question is: **does the object need to exist, be accessed, and be modified as a separate entity, or does it merely carry values belonging to another entity?**

> An address embedded in an order is typically *a snapshot of delivery information at checkout time*. An address-book entry with an identifier, referenced by multiple records and updatable independently, is a candidate for a separate entity. Both contain fields like street, city, and postal code, yet their domain behaviors are completely different.

This document uses the **Jakarta Persistence (JPA)** API, illustrating with Spring and Hibernate where needed. Structural and lifecycle rules are the focus; table names, SQL syntax, flush optimizations, and implementation details may vary by provider and database.

## 1. From the Domain Model Perspective: Value vs. Identity

Consider two pairs of objects:

| Object | Natural Way of Identifying | Domain Question |
|---|---|---|
| `Money(100000, "VND")` | Same amount and currency means the same value | "How much money is it?" |
| `Customer(id = 42)` | Same customer when same identity, even if name/email changes | "Which customer is that?" |
| `PostalAddress("12 Lê Lợi", "TP.HCM")` in an order | Address content of the order | "Where to deliver when the order was placed?" |
| `AddressBookEntry(id = 71)` | Managed address record that can be edited or deactivated | "Which address entry in the address book is that?" |

In *Domain-Driven Design* thinking:

1. A **value object** is defined by its *values* and invariants. Two objects with the same components usually have the same meaning; changing a value is usually modeled by creating a new object.
2. An **entity** has a *stable identity* across state transitions. Two entities with the same name, amount, or address are not necessarily the same entity.
3. **Lifecycle** helps decide storage: a value object lives alongside its owner; an entity can be created, loaded, linked, modified, or deleted according to its own rules.

**Note:** DDD value object is a domain design concept; JPA `@Embeddable` is a mapping mechanism. They often fit together well, though they are not strictly identical. An `@Embeddable` can be written as mutable for technical reasons, whereas a domain value object usually aims for immutability and value-based comparison.

## 2. Quick Comparison: `@Embeddable` vs. `@Entity`

| Criterion | Embedded Object `@Embeddable` | Entity `@Entity` with ID |
|---|---|---|
| Separate JPA identity | No; no separate `@Id` like an entity | Has `@Id` or `@EmbeddedId` |
| Data storage location | By default, columns in the owning entity's table | Usually the entity's own table |
| How it is used | `@Embedded`, `@ElementCollection`, or as an embedded ID | `EntityManager.find`, `persist`, `@ManyToOne`/`@OneToOne` relationships... |
| Directly findable via `EntityManager.find`? | Not as an independent entity | Yes, by type and ID |
| Managed by JPA as a standalone entity? | No; changes sync through the owning entity/collection | Yes; has managed, detached, removed states |
| Can multiple entities reference the exact same record? | Not in the sense of a shared identity record | Yes, if the relationship model allows |
| Deleting the owner | Embedded columns live in the owner's row; no embedded entity to delete separately | Referenced entity follows cascade, orphan removal, or separate operations |
| Dirty checking | Changes are part of the owner's state | JPA tracks changes on that entity itself |
| Optimistic locking | Typically uses the owner's `@Version` | Can have its own `@Version` |
| Querying | Path access, e.g., `o.shippingAddress.city` | Query by entity, ID, or relationship join |
| Best suited for | Monetary amounts, snapshot addresses, small configs, date ranges | Customers, products, separately managed addresses, orders |

The table reflects common cases. An embeddable can hold an association to an entity, be placed in a collection table, or serve as a composite primary key via `@EmbeddedId`; none of these turns the embeddable itself into an entity with an independent lifecycle.

## 3. A Practical Scenario: Shipping Address

Suppose an e-commerce system needs to store a shipping address on an order. There are two different requirements:

- **Requirement A:** The order must retain the exact address the customer chose at checkout. If the customer later edits that address in their address book, old orders must keep the confirmed shipping address unchanged.
- **Requirement B:** A customer has multiple separately managed addresses, each with an ID to edit, mark as default, or re-select on future purchases.

Requirement A typically fits an **embedded value object** on `PurchaseOrder`. Requirement B typically fits a **separate address entity** such as `AddressBookEntry`. A real system can use **both**: addresses in the address book are entities, while placing an order copies the content into an embedded snapshot on the order.

```mermaid
flowchart LR
    A[Customer] --> B[AddressBookEntry ID 71]
    A --> C[AddressBookEntry ID 72]
    B --> D[Place order]
    D --> E[PurchaseOrder ID 9001]
    E --> F[Embedded PostalAddress: snapshot]
    B -. edited later .-> G[Address book updated]
    G -. does not auto-change .-> F
```

This avoids a common confusion: **reusing values** and **sharing the same identity** are two different needs.

## 4. How to Declare an Embedded Object

### 4.1. Declaring `@Embeddable`

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.util.Objects;

@Embeddable
public class PostalAddress {

    @Column(name = "street", length = 180)
    private String street;

    @Column(name = "city", length = 100)
    private String city;

    @Column(name = "postal_code", length = 20)
    private String postalCode;

    @Column(name = "country_code", length = 2)
    private String countryCode;

    protected PostalAddress() {
        // Constructor for JPA.
    }

    public PostalAddress(
            String street, String city, String postalCode, String countryCode) {
        this.street = Objects.requireNonNull(street);
        this.city = Objects.requireNonNull(city);
        this.postalCode = postalCode;
        this.countryCode = Objects.requireNonNull(countryCode);
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }
    public String getPostalCode() { return postalCode; }
    public String getCountryCode() { return countryCode; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof PostalAddress that)) return false;
        return Objects.equals(street, that.street)
            && Objects.equals(city, that.city)
            && Objects.equals(postalCode, that.postalCode)
            && Objects.equals(countryCode, that.countryCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(street, city, postalCode, countryCode);
    }
}
```

Here:

- `@Embeddable` marks a type that can be embedded into another entity's mapping.
- The `@Column` annotations describe how the value fields are stored, without designating a standalone table for `PostalAddress`.
- The class has no `@Id` and is not passed to `entityManager.persist(address)` like an entity.
- `equals`/`hashCode` illustrates **comparison across all value components**, not by a generated ID.
- The no-arg constructor lets JPA instantiate the object. Exposing getters without public setters supports a near-immutable style while letting JPA restore fields via its access mechanism.

This example uses modern Java pattern-matching `instanceof`. On older Java versions, use `instanceof` followed by a regular cast. If choosing `BigDecimal` as a value component, clearly define how `1.0` and `1.00` compare, because `BigDecimal.equals` considers scale.

### 4.2. Embedding into the Owning Entity with `@Embedded`

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(name = "street",
            column = @Column(name = "ship_street", nullable = false, length = 180)),
        @AttributeOverride(name = "city",
            column = @Column(name = "ship_city", nullable = false, length = 100)),
        @AttributeOverride(name = "postalCode",
            column = @Column(name = "ship_postal_code", length = 20)),
        @AttributeOverride(name = "countryCode",
            column = @Column(name = "ship_country_code", nullable = false, length = 2))
    })
    private PostalAddress shippingAddress;

    @Version
    private Long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(PostalAddress shippingAddress) {
        this.shippingAddress = shippingAddress;
    }

    public void changeShippingAddress(PostalAddress newAddress) {
        if (newAddress == null) {
            throw new IllegalArgumentException("Shipping address is required");
        }
        this.shippingAddress = newAddress;
    }

    public PostalAddress getShippingAddress() {
        return shippingAddress;
    }
}
```

At this point `shippingAddress` is not a child entity. The `street`, `city`, `postalCode`, and `countryCode` components become columns of **the `purchase_orders` row**:

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    ship_street VARCHAR(180) NOT NULL,
    ship_city VARCHAR(100) NOT NULL,
    ship_postal_code VARCHAR(20),
    ship_country_code VARCHAR(2) NOT NULL,
    version BIGINT NOT NULL
);
```

This DDL illustrates PostgreSQL-style syntax; actual JPA-generated SQL depends on dialect, configuration, and provider. `@AttributeOverride` names each column and states limits at the embedding site. `NOT NULL` constraints only protect data if they exist in the actual database schema being used.

### 4.3. Modifying an Embedded Object and the Resulting SQL

```java
@Transactional
public void changeDeliveryAddress(Long orderId, PostalAddress address) {
    PurchaseOrder order = entityManager.find(PurchaseOrder.class, orderId);
    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }
    order.changeShippingAddress(address);
    // PurchaseOrder is a managed entity; do not persist PostalAddress separately.
}
```

When the transaction flushes, the provider inspects `PurchaseOrder`'s state and can generate equivalent SQL:

```sql
UPDATE purchase_orders
SET ship_street = ?, ship_city = ?, ship_postal_code = ?,
    ship_country_code = ?, version = ?
WHERE id = ? AND version = ?;
```

The actual statement may contain more or fewer columns depending on the provider's update strategy and mapping. **The unit being updated is the order row**; there is no `UPDATE postal_addresses` in this example because no independent `postal_addresses` table was created.

### 4.4. `@Embedded` Can Be Used Multiple Times with the Same Type

An order having both a billing address and a shipping address:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(name = "street",
        column = @Column(name = "billing_street", length = 180)),
    @AttributeOverride(name = "city",
        column = @Column(name = "billing_city", length = 100)),
    @AttributeOverride(name = "postalCode",
        column = @Column(name = "billing_postal_code", length = 20)),
    @AttributeOverride(name = "countryCode",
        column = @Column(name = "billing_country_code", length = 2))
})
private PostalAddress billingAddress;
```

It is still the same reusable `PostalAddress` class, yet each embedding site creates a separate set of columns in the owner's table. Do not confuse **reusing a Java class** with **sharing the same record by ID in the database**.

If embedding two objects of the same type without distinct column names, default column names can collide. `@AttributeOverride` or a provider-supported naming strategy resolves that issue. When overriding, pay attention to other `@Column` attributes such as `nullable`, `length`, and `precision`; the override declaration should reflect all intended rules.

## 5. How to Declare an Entity with Independent Identity

Suppose each address in a customer's address book needs an ID, can be selected by multiple records, and can be updated independently.

```java
import jakarta.persistence.*;

@Entity
@Table(name = "address_book_entries")
public class AddressBookEntry {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "street", nullable = false, length = 180)
    private String street;

    @Column(name = "city", nullable = false, length = 100)
    private String city;

    @Column(name = "postal_code", length = 20)
    private String postalCode;

    @Column(name = "country_code", nullable = false, length = 2)
    private String countryCode;

    @Version
    private Long version;

    protected AddressBookEntry() {}

    public AddressBookEntry(
            String street, String city, String postalCode, String countryCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
        this.countryCode = countryCode;
    }

    public Long getId() { return id; }

    public void relocate(String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }
}
```

When an order needs to **reference** an address record with its own ID, it uses a JPA relationship:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "address_book_entry_id")
private AddressBookEntry selectedAddress;
```

This snippet is placed inside an `@Entity PurchaseOrder` when the design calls for a reference. It is **a different design choice** from storing an address snapshot via `@Embedded`; both attributes can coexist if the business needs to preserve history while also tracking which address entry was originally selected.

The database typically has two tables:

```sql
CREATE TABLE address_book_entries (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    street VARCHAR(180) NOT NULL,
    city VARCHAR(100) NOT NULL,
    postal_code VARCHAR(20),
    country_code VARCHAR(2) NOT NULL,
    version BIGINT NOT NULL
);

-- If PurchaseOrder maps the selectedAddress attribute:
ALTER TABLE purchase_orders
ADD COLUMN address_book_entry_id BIGINT
    REFERENCES address_book_entries(id);
```

The `AddressBookEntry` entity has a JPA identifier `id`. We can find it, update it, and reference it via a foreign key. Unlike an embedded object, it can **be shared** across multiple entities if constraints and business rules permit.

### Reading, Creating, and Editing an Independent Entity

```java
@Transactional
public Long createAddressBookEntry() {
    AddressBookEntry address = new AddressBookEntry(
        "12 Le Loi", "Ho Chi Minh City", "700000", "VN");
    entityManager.persist(address);
    return address.getId();
}

@Transactional
public void relocateAddress(Long addressId) {
    AddressBookEntry address =
        entityManager.find(AddressBookEntry.class, addressId);
    if (address == null) {
        throw new IllegalArgumentException("Address not found");
    }
    address.relocate("25 Nguyen Hue", "Ho Chi Minh City", "700000");
}
```

With `GenerationType.IDENTITY`, the provider may execute `INSERT` before commit to obtain the ID. `createAddressBookEntry` assumes the transaction and database support the corresponding ID-generation mechanism; returning an ID **does not by itself prove** the outer transaction has committed. `relocateAddress` mutates a managed entity; the corresponding update SQL targets `address_book_entries` and may use `version` to detect conflicts.

If multiple orders reference `AddressBookEntry(id = 71)`, when that address is updated, queries traversing the relationship will observe the new content. This is the exact behavior desired for an **active address catalog**, yet usually **undesirable** for historical shipping addresses on placed orders.

## 6. Identity: When Are Two Objects Considered "The Same"?

### For Embedded Value Objects

Two addresses with identical value components can be considered equal via `equals`:

```java
PostalAddress first = new PostalAddress(
    "12 Le Loi", "Ho Chi Minh City", "700000", "VN");
PostalAddress second = new PostalAddress(
    "12 Le Loi", "Ho Chi Minh City", "700000", "VN");

System.out.println(first == second);      // false: two Java objects
System.out.println(first.equals(second)); // true: same value
```

JPA does not maintain a separate identity map for each `PostalAddress` because it is not an independent entity. Two different owners can hold two objects with identical values without any notion of "the same `PostalAddress` record in the database."

### For Entities

Two `AddressBookEntry` entities with the same street, city, and postal code can still be **two distinct records**:

```text
AddressBookEntry(id=71, street="12 Le Loi", city="Ho Chi Minh City")
AddressBookEntry(id=96, street="12 Le Loi", city="Ho Chi Minh City")
```

Within **the same persistence context**, when loading the same entity type and ID, JPA maintains one managed instance representing that identity:

```java
AddressBookEntry a = entityManager.find(AddressBookEntry.class, 71L);
AddressBookEntry b = entityManager.find(AddressBookEntry.class, 71L);

System.out.println(a == b); // true within the same persistence context
```

When two entities are loaded in two different transactions or persistence contexts, `a == b` is no longer a reliable domain identity check. If implementing `equals`/`hashCode` for an entity, you must account for IDs assigned after `persist`, proxies/lazy loading, and keeping hashes stable while the entity resides in a `HashSet` or `HashMap`.

**Do not apply a single `equals`/`hashCode` rule to all entities just because value objects usually compare by value.** Choosing natural keys, generated keys, and comparison strategies must match the entity model and ID lifecycle.

## 7. Lifecycle: Value Objects Follow the Owner, Entities Have Their Own States

A JPA entity has lifecycle states:

```mermaid
stateDiagram-v2
    [*] --> New: new Entity(...)
    New --> Managed: persist(...)
    Managed --> Detached: detach / clear / close
    Detached --> Managed: merge() returns managed instance
    Managed --> Removed: remove(...)
    Managed --> [*]: context ends
    Removed --> [*]: flush + commit deletes data
```

An embedded object has no independent JPA state machine like this. When it is an attribute of a managed entity:

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, orderId);
PostalAddress address = order.getShippingAddress();
```

JPA tracks the state of `order`; the mapped fields of `address` are part of `order`'s state to synchronize. There is no `entityManager.find(PostalAddress.class, someId)` because `PostalAddress` has no ID.

| Operation | Embedded Value Object | Independent Entity |
|---|---|---|
| Create Java object | `new PostalAddress(...)` | `new AddressBookEntry(...)` |
| Initial write | Assign to owning entity; persist owner when needed | `persist(addressEntity)` or appropriate cascade |
| Read from database | Load owner or query via attribute path | `find(AddressBookEntry.class, id)`, query, or association |
| Modify | Replace value on owner; owner is dirty-checked | Mutate the managed entity itself |
| Delete | Assign `null` or replace field on owner; subject to nullability | `remove`, cascade, orphan removal, or separate business rules |
| Detach from context | If owner is detached, embedded changes do not auto-flush | Entity can be detached independently |

With an embedded object, replacing `shippingAddress` with a new instance clearly expresses **replacing a value**. With an entity, changing the referenced object can mean two different things: editing **the target entity** or re-pointing **the relationship** to a different target entity. The two operations produce different SQL.

## 8. Differences in SQL and Foreign Keys

Consider two designs for order #9001.

### Case A: Embedded Address

```text
purchase_orders
┌──────┬────────────────┬──────────────────┬──────────────────┐
│ id   │ ship_street    │ ship_city        │ ship_country_code│
├──────┼────────────────┼──────────────────┼──────────────────┤
│ 9001 │ 12 Le Loi      │ Ho Chi Minh City │ VN               │
└──────┴────────────────┴──────────────────┴──────────────────┘
```

Changing the shipping address on the order can lead to:

```sql
UPDATE purchase_orders
SET ship_street = ?, ship_city = ?, ship_country_code = ?
WHERE id = ?;
```

There is no foreign key to an independent address entity because the address data is stored directly inside the order row.

### Case B: Order References an Address Entity

```text
purchase_orders                  address_book_entries
┌──────┬──────────────────────┐   ┌────┬──────────────────┐
│ id   │ address_book_entry_id│   │ id │ street           │
├──────┼──────────────────────┤   ├────┼──────────────────┤
│ 9001 │ 71                   │──▶│ 71 │ 12 Le Loi        │
│ 9002 │ 71                   │──▶│    │ Ho Chi Minh City │
└──────┴──────────────────────┘   └────┴──────────────────┘
```

If only **changing the selected address** from ID 71 to ID 96, the equivalent SQL is:

```sql
UPDATE purchase_orders
SET address_book_entry_id = 96
WHERE id = 9001;
```

If modifying **the contents of address ID 71**:

```sql
UPDATE address_book_entries
SET street = ?, city = ?
WHERE id = 71;
```

Then all orders still referencing ID 71 continue pointing to **the same record** with the updated content. That is a consequence of identity and foreign keys, not a special Hibernate feature.

### The Two Designs Differ in Column and Table Counts

| Impact | Embedded in Owner Table | Separate Entity with Foreign Key |
|---|---|---|
| Minimum tables | One owner table | Owner table and target entity table |
| Columns on owner table | Columns of the value object | Typically an FK column |
| Fetching full attributes | Usually available directly from the owner row | May require a JOIN or extra SELECT |
| Referencing identical data | Stores values separately per owner | Multiple FKs can point to one record |
| Updating a shared record | No shared record to update | One `UPDATE` can change data seen by multiple owners |

These differences affect both domain correctness and performance. Do not choose a separate entity merely to "avoid duplicate columns" if sharing identity causes historical business records to change erroneously.

## 9. Dirty Checking and Transactions for Both Types

JPA normally detects changes on **managed entities** and synchronizes them to the database at flush time; transaction commit is a separate step.

```mermaid
flowchart TD
    A[Java code modifies data] --> B{Object kind?}
    B -->|Embedded| C[Changes owning entity state]
    B -->|Entity with ID| D[Changes target managed entity state]
    C --> E[Dirty checking on owner]
    D --> F[Dirty checking on target entity]
    E --> G[Flush generates owner UPDATE/INSERT]
    F --> H[Flush generates target entity UPDATE/INSERT]
    G --> I[Transaction commit or rollback]
    H --> I
```

Example replacing a value object:

```java
@Transactional
public void replaceShippingAddress(Long orderId, PostalAddress newValue) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);
    order.changeShippingAddress(newValue);
    // Do not call persist(newValue): newValue is not an entity.
}
```

Example modifying a referenced entity:

```java
@Transactional
public void updateRegisteredAddress(Long addressId) {
    AddressBookEntry address =
        entityManager.find(AddressBookEntry.class, addressId);
    address.relocate("25 Nguyen Hue", "Ho Chi Minh City", "700000");
    // Managed AddressBookEntry participates in dirty checking itself.
}
```

The exact SQL generated in each case is determined by mappings and actual state. Once SQL has been flushed, the transaction can still roll back. If the owning entity is detached, merely assigning a new `PostalAddress` to the detached owner **does not automatically update the database**. Likewise, modifying a detached `AddressBookEntry` is not automatically persisted; handle its lifecycle properly, such as fetching the managed entity again or merging appropriately.

## 10. Immutability and `equals` of Value Objects

With value objects, a clean style is **not mutating the old value in place**, but creating a new value instead:

```java
PostalAddress oldValue = order.getShippingAddress();
PostalAddress newValue = new PostalAddress(
    oldValue.getStreet(),
    "Da Nang",
    oldValue.getPostalCode(),
    "VN"
);
order.changeShippingAddress(newValue);
```

This keeps the business operation clear: "the order's shipping address becomes this new value." It also prevents a mutable Java object from being attached to multiple owners and mutated through one reference to cause unintended in-memory side effects.

However, distinguish two levels of immutability:

1. **Domain API immutability:** expose no public setters and avoid mutating the object after creation. JPA may still require a no-arg constructor and field access to hydrate from the database.
2. **Strict runtime immutability:** `final class`, `final` fields, Java `record`, and stricter mechanisms. Support varies across JPA/provider versions; do not assume a `record` is supported as an embeddable in every environment.

Therefore, the sample code uses a class with a `protected` constructor and non-`final` fields, while exposing no public setters. This maintains broad JPA compatibility while still protecting value object semantics.

### Be Careful Using Mutable Objects in a `Set` or as Map Keys

```java
Set<PostalAddress> addresses = new HashSet<>();
PostalAddress address = new PostalAddress("A", "B", "C", "VN");
addresses.add(address);
```

If a value object uses fields in `hashCode` and those fields are mutated after insertion into a `HashSet`, lookup and removal operations can produce wrong results. Especially with `@ElementCollection Set<...>`, the relationship between equality and collection tracking must be carefully considered. Prefer objects with stable values, or adopt an appropriate collection management policy.

## 11. Collections of Value Objects: `@ElementCollection`

Embedded objects are not limited to single-valued fields. JPA also allows collections of embedded values:

```java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "customer_saved_addresses",
        joinColumns = @JoinColumn(name = "customer_id")
    )
    @OrderColumn(name = "address_position")
    private List<PostalAddress> savedAddresses = new ArrayList<>();

    protected Customer() {}

    public void addAddress(PostalAddress address) {
        savedAddresses.add(address);
    }
}
```

This example has a **separate table** `customer_saved_addresses`, yet rows of that table **still do not represent independent entities**:

```sql
CREATE TABLE customer_saved_addresses (
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    address_position INTEGER NOT NULL,
    street VARCHAR(180),
    city VARCHAR(100),
    postal_code VARCHAR(20),
    country_code VARCHAR(2),
    PRIMARY KEY (customer_id, address_position)
);
```

With `@ElementCollection`, the secondary table stores values belonging to `Customer`. `customer_id` is the owner's foreign key; `address_position` illustrates the `List` index. This DDL is illustrative; exact primary keys or constraints generated by a provider depend on configuration.

**Common pitfall:** "Having a separate table" is **not enough** to conclude an object is an entity. The `customer_saved_addresses` table holds **collection elements with no entity identity**, whereas `address_book_entries` holds entities with their own `id`.

### When Is a Value Collection No Longer Appropriate?

Suppose each saved address in the book needs:

- A stable identifier so an API can update it via `PATCH /addresses/{id}`.
- Its own `createdAt`, `updatedAt`, `status`, and `@Version`.
- Ownership rules, edit history, and the ability to be linked from orders or delivery tasks.
- Updating/deleting a specific address independently of its position in a list.

In that case, a `@OneToMany` model to an `AddressBookEntry` entity usually expresses the requirement better:

```java
@OneToMany(
    mappedBy = "customer",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<AddressBookEntry> addresses = new ArrayList<>();
```

The `mappedBy = "customer"` mapping assumes `AddressBookEntry` has a `@ManyToOne private Customer customer;` field as the owning side. `cascade = ALL` and `orphanRemoval = true` are only appropriate if entries are exclusively owned by `Customer` and not shared by other entities. Do not copy this deletion configuration to shared reference associations.

### SQL Costs Can Differ

With `@ElementCollection`, the provider may delete and re-insert one or more rows in the collection table when the list changes, depending on collection type, keys, and change tracking. With entities that have stable IDs, the provider can usually pinpoint the exact row to `UPDATE` or `DELETE`.

Do not generalize that "value collections are always slow" or "entities are always optimal" without checking the mapping, data volume, and actual SQL. However, independent identity makes ID-based operations and per-element updates far more natural.

## 12. Embedded Objects Can Contain Other Embedded Objects

A value object can be composed of smaller values:

```java
@Embeddable
public class GeoPoint {
    @Column(name = "latitude", precision = 10, scale = 7)
    private java.math.BigDecimal latitude;

    @Column(name = "longitude", precision = 10, scale = 7)
    private java.math.BigDecimal longitude;

    protected GeoPoint() {}
}

@Embeddable
public class DeliveryLocation {
    @Embedded
    private GeoPoint coordinates;

    @Column(name = "delivery_note", length = 500)
    private String note;

    protected DeliveryLocation() {}
}
```

The owning entity can embed `DeliveryLocation` and use `@AttributeOverride` for nested attribute paths:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "coordinates.latitude",
        column = @Column(name = "dropoff_lat", precision = 10, scale = 7)
    ),
    @AttributeOverride(
        name = "coordinates.longitude",
        column = @Column(name = "dropoff_lon", precision = 10, scale = 7)
    ),
    @AttributeOverride(
        name = "note",
        column = @Column(name = "dropoff_note", length = 500)
    )
})
private DeliveryLocation dropoff;
```

Nested fields still belong to the owner's state; multiple levels of `@Embeddable` do not produce multiple entities. With complex nested attributes, watch actual column names to prevent collisions or schema mismatches.

## 13. Can an Embeddable Contain an Association to an Entity?

Yes. `@Embeddable` does not have to contain only scalar fields like `String` and `BigDecimal`. It can declare associations to entities depending on relationship type and JPA mapping rules.

For example, a contact detail containing descriptive text and a centrally managed country entity:

```java
@Embeddable
public class LocalizedContact {
    @Column(name = "contact_name", length = 150)
    private String contactName;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "country_id")
    private Country country;

    protected LocalizedContact() {}
}
```

`LocalizedContact` remains an embeddable; `Country` is an entity with an ID. If an owner holds multiple `LocalizedContact` fields, the foreign key column name may need to be overridden via `@AssociationOverride`:

```java
@Embedded
@AssociationOverride(
    name = "country",
    joinColumns = @JoinColumn(name = "billing_country_id")
)
private LocalizedContact billingContact;
```

Do not infer that having an association inside `LocalizedContact` causes `Country` to be persisted or deleted automatically. Cascading depends on the association mapping and its configuration. Also, using a separate `Country` entity makes sense for a shared country table, whereas a `countryCode` `String` suffices when the business wants a stable snapshot.

## 14. `@EmbeddedId`: An Embeddable Can Represent a Composite Primary Key

A special case: an `@Embeddable` class can serve as the **primary key value** of an entity.

For example, an `order_lines` table using a composite key of `order_id` and `line_number`:

```java
import jakarta.persistence.*;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {
    @Column(name = "order_id")
    private Long orderId;

    @Column(name = "line_number")
    private Integer lineNumber;

    protected OrderLineId() {}

    public OrderLineId(Long orderId, Integer lineNumber) {
        this.orderId = orderId;
        this.lineNumber = lineNumber;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderLineId that)) return false;
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(lineNumber, that.lineNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNumber);
    }
}
```

Entity using the embedded key:

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    @Column(name = "product_code", nullable = false)
    private String productCode;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}
}
```

`OrderLineId` is a **value type representing the identity of `OrderLine`**. The entity with identity is `OrderLine`, while `OrderLineId` does not become a standalone entity just because it holds the primary key columns.

```java
OrderLine line = entityManager.find(
    OrderLine.class, new OrderLineId(9001L, 2));
```

This call retrieves the **`OrderLine` entity** using an ID object. It is not equivalent to `entityManager.find(OrderLineId.class, ...)`. Composite IDs carry JPA requirements regarding `Serializable`, constructors, and equality. Do not treat mutating the primary key of an existing entity as an ordinary attribute update; persistent identity is expected to remain stable.

## 15. Cascading and Deleting Data: A Key Difference

### With `@Embedded`

```java
order.changeShippingAddress(new PostalAddress(...));
```

This replaces a value belonging to the order. No `CascadeType.PERSIST` is needed to "save the embedded address," because it has no separate entity lifecycle. When the `purchase_orders` row is deleted, the address columns in that row are deleted along with it.

### With a Shared Referenced Entity

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "address_book_entry_id")
private AddressBookEntry selectedAddress;
```

If `PurchaseOrder` is deleted, we usually **do not** want to delete `AddressBookEntry` as well, because a customer or other orders may still use that address. Therefore, do not carelessly add `cascade = CascadeType.REMOVE` or `CascadeType.ALL` to a shared `@ManyToOne` association.

### With an Exclusively Owned Child Entity

If an `OrderLine` only makes sense as part of `PurchaseOrder`, you can consider:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

Here `OrderLine` **is still an entity with its own ID**, even though its lifecycle depends on the owner and is managed via cascade/orphan removal. Thus, **lifecycle dependency alone is not enough to turn an entity into an embeddable**. Sometimes a child entity needs an ID for referencing, per-line updates, or history, while still belonging to an aggregate.

Choose cascades based on **data ownership** and **deletion permissions**, never out of habit.

## 16. Nullability and the "Absent Value" State

### An Embedded Object Can Be `null` in Java

```java
@Embedded
private PostalAddress returnAddress;
```

`returnAddress == null` can signify "no return address yet." If all columns permit `NULL`, the database can store all embedded columns as `NULL`. However, how a provider reconstructs an embedded object when **all columns are `NULL`** can vary: some cases return `null`, while others yield an instance with all fields `null`. Do not rely on this distinction if your domain truly needs to tell "no address" apart from "an empty address."

If the address is required:

- Ensure application logic disallows assigning `null` on the owner.
- Declare `nullable = false` for required columns in appropriate mappings/schemas.
- Apply validation on the owner or inside the embedded value if early error reporting is needed.
- Ensure the actual database schema enforces the corresponding constraints.

Simply adding `@Embedded` does not force every component of the object to be non-null.

### Entity References Can Also Be `null`

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

This field requires a customer reference. `optional=false` is JPA relationship metadata, while `nullable=false` on `@JoinColumn` describes the foreign key column. Actual database `NOT NULL` and foreign key constraints enforce the reference requirement when SQL runs. Both embedded nullability and association nullability can express "required," but they apply to different columns.

## 17. JPQL Queries: Accessing Components vs. Joining Associations

Suppose `PurchaseOrder` has an `@Embedded` `shippingAddress` and a `@ManyToOne` `selectedAddress`.

### Querying on an Embedded Attribute

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.shippingAddress.city = :city",
    PurchaseOrder.class
)
.setParameter("city", "Ho Chi Minh City")
.getResultList();
```

JPQL navigates the path `o.shippingAddress.city`. The provider translates it to a condition on the `ship_city` column of `purchase_orders`.

### Querying Across an Entity Association

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "join o.selectedAddress a " +
    "where a.city = :city",
    PurchaseOrder.class
)
.setParameter("city", "Ho Chi Minh City")
.getResultList();
```

This joins across an association to another entity. Standard SQL will typically require a JOIN between `purchase_orders` and `address_book_entries`, depending on query shape.

### Fetch Strategy

With an `@Embedded` containing basic attributes, data is normally loaded together with the owner row; there is no independent target entity to lazy-load via an association. With `@ManyToOne(fetch = FetchType.LAZY)`, accessing the target entity may trigger an additional SELECT or follow the provider's fetch plan/optimizations.

Iterating over a list of orders and accessing an address entity on each order can trigger **N+1 queries**. Consider `join fetch`, entity graphs, or appropriate projection queries. Choosing `@Embeddable` solely for "fewer tables" to optimize SQL can distort the domain model; evaluate both data-sharing and historical-snapshot needs.

## 18. Optimistic Locking and Concurrent Updates

With embedded objects, `@Version` on the **owning entity** protects updates touching the owner row under standard optimistic locking:

```java
@Entity
class PurchaseOrder {
    @Id
    private Long id;

    @Embedded
    private PostalAddress shippingAddress;

    @Version
    private Long version;
}
```

Two transactions read `PurchaseOrder(id=9001, version=5)`, and both modify the embedded address; on flush, one succeeds and increments `version`, while the other encounters an optimistic locking conflict instead of silently overwriting the value.

With `AddressBookEntry` as a separate entity, it can have its own `@Version`:

```java
@Entity
class AddressBookEntry {
    @Id
    private Long id;

    @Version
    private Long version;
}
```

When updating a standalone address record, JPA checks `AddressBookEntry`'s own `version`. Changing a `@ManyToOne` from one ID to another modifies **the entity owning the association**, so it involves the owner's `version`.

Do not assume optimistic locking solves all concurrency problems. It catches many lost-update scenarios, yet database constraints, isolation levels, suitable retries, and consistent domain rules remain necessary.

## 19. Scenarios Prone to Wrong Design Decisions

### Case 1: Using an Entity for Monetary Values

An e-commerce app has millions of products, each storing `Money(amount, currency)`. Creating `MoneyEntity(id, amount, currency)` for every price just because the class has two fields forces the system to manage IDs, a separate money table, and foreign keys without any need to identify a monetary amount as an independent record.

Normally:

```java
@Embeddable
public class Money {
    @Column(name = "amount", precision = 19, scale = 2)
    private BigDecimal amount;

    @Column(name = "currency_code", length = 3)
    private String currencyCode;

    protected Money() {}
}
```

and:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(name = "amount",
        column = @Column(name = "price_amount", precision = 19, scale = 2)),
    @AttributeOverride(name = "currencyCode",
        column = @Column(name = "price_currency_code", length = 3))
})
private Money price;
```

expresses the model much better. By contrast, if an **exchange rate table** has its own code and usage history, each exchange rate record may well be an entity, because exchange rates have a different domain lifecycle from a `Money` value.

### Case 2: Embedding State That Has an Independent Lifecycle

An order has a list of `Shipment`s; each shipment has a tracking number, carrier, status, scan history, and is looked up by operations via its ID. Embedding the entire shipment into a single column or embedded collection just to "reduce tables" loses the explicit identity model of each shipment.

Here `Shipment` is a strong candidate for a separate entity, even if it is governed within the order's domain workflow.

### Case 3: Sharing an Address Entity for Delivery History

Last year's order must preserve the exact address shown on the invoice at that time. If it only points to `CustomerAddress(id=71)` and the customer edits ID 71, reading the old order shows the new address. The standard solution is:

```text
CustomerAddress(id=71) -- selected at checkout --> PostalAddress snapshot
                                                   inside PurchaseOrder
```

The address book entity still manages current addresses, while the embedded snapshot belongs to order history.

### Case 4: Seeing an `@ElementCollection` Auxiliary Table and Assuming It Is an Entity

`@ElementCollection List<PostalAddress>` can create a separate table. Yet its elements have no entity lifecycle/ID, so they cannot be looked up via `find(PostalAddress.class, id)`. If an API must edit an element by stable ID, reconsider a separate entity.

### Case 5: Applying `CascadeType.ALL` to a Shared Reference Association

If an order references an address record used by many other entities, `CascadeType.REMOVE` may attempt to delete shared data when the order is deleted. The deletion semantics of `@Embedded` must not be copied into a delete cascade on `@ManyToOne`.

### Case 6: Thinking an Entity with an ID Always Has a Completely Independent Lifecycle

An `OrderLine` has its own ID for per-line updates yet exists only within an order; `orphanRemoval` can delete it when removed from the order's collection. It remains an entity because it requires an independent persistent identity, even though it depends on the owner in business terms.

## 20. Choosing Based on Change, Sharing, and Query Needs

Ask the following questions before creating the class:

| Question | If Answer Is "Yes" | Direction to Consider |
|---|---|---|
| Are two objects with identical field values interchangeable in meaning? | Yes | Value object / `@Embeddable` |
| Does the value only have meaning within the owner's context? | Yes | `@Embedded` |
| Need a snapshot so external updates do not mutate the owner? | Yes | `@Embedded` or another value snapshot |
| Need to access/update the record by stable ID? | Yes | Entity |
| Must multiple owners reference the exact same record? | Yes | Entity with association |
| Need separate version, status, created/deleted timestamps? | Yes | Usually an entity |
| Only need multiple equivalent values in the owner's collection? | Yes | `@ElementCollection` if per-element ID is not needed |
| Need collection elements with IDs, own relationships, or update history? | Yes | Child entity and `@OneToMany` |
| Is the class used as a composite primary key? | Yes | `@Embeddable` + `@EmbeddedId` for the ID object; owner remains an entity |

There is no rule saying "all child classes are embeddables" or "all classes with many fields are entities." For instance, `OrderLine` can be a child entity while `Money` is a value object; field count does not determine mapping type.

### Design Decision Tree

```mermaid
flowchart TD
    A[Object to persist in JPA] --> B{Needs separate stable identity?}
    B -->|Yes| E[Entity with @Id or @EmbeddedId]
    B -->|No| C{Single value or multiple values?}
    C -->|Single| D[@Embeddable + @Embedded]
    C -->|Multiple| F{Need ID per element?}
    F -->|No| G[@ElementCollection of embeddable]
    F -->|Yes| E
    E --> H[Define associations and cascade by ownership]
    D --> I[Sync via owner; verify column names]
    G --> I
```

This tree is an initial guide; you must also consider data history, security, collection size, query performance, and transaction boundaries.

## 21. Migrating from an Embedded Object to a Separate Entity

Suppose `PurchaseOrder` initially stores an address in `ship_street`, `ship_city`, and `ship_postal_code`. Later the product needs to manage each address by its own ID to link with shipping workflows. This is not merely changing `@Embeddable` to `@Entity`:

1. Design the new entity table with a primary key and managed fields.
2. Define a foreign key or join table from the owner.
3. Decide whether **each order gets its own address entity** or **multiple orders share a record**. This is a major change in data semantics.
4. Migrate historical data from the embedded columns into the new table, generating IDs and linking properly.
5. Update repository/service code, JPA mappings, JPQL queries, and cascade policies.
6. Handle deployment phases when old and new code may share the database simultaneously, if system architecture requires it.

If you drop the snapshot and keep only a foreign key to a mutable address, accept or mitigate the risk of historical orders changing. Many systems retain **both the linked entity and snapshot columns**, rather than replacing all legacy data with a single FK.

In the reverse direction, when converting an entity into an embedded value object, resolve every association referencing that entity, deletion policies, and shared records. Folding independently identified rows into an owner's column group removes standalone lookup capabilities the application may rely on.

## 22. Modeling Classification Exercises

Consider five requirements:

**Scenario A – Selling price:** Each product has an amount and a currency code; there is no need to look up a "money record" by ID. Suggestion: `Money` is an `@Embeddable` inside `Product`. If time-series price history needs querying, **price history entries** themselves can be entities with IDs, while the monetary amount in each entry remains a value object.

**Scenario B – Address book:** Each address has edit/delete buttons, an API ID, and a default flag. Suggestion: `AddressBookEntry` is an entity linked to `Customer`.

**Scenario C – Address on an issued invoice:** The invoice must preserve the information at issuance time. Suggestion: embedded snapshot `BillingAddress` in `Invoice`, which can copy data from a managed address.

**Scenario D – List of text labels on a product:** Labels are short strings with no ID or workflow of their own. Suggestion: `@ElementCollection Set<String>` or another appropriate mapping; if labels become a centrally managed taxonomy with IDs, switch to a `Tag` entity.

**Scenario E – Each delivery shipment:** Has a tracking ID, delivery status, and separate history. Suggestion: `Shipment` is an entity; coordinates, contact phone numbers, or estimated delivery windows inside the shipment can remain value objects.

These scenarios show that boundaries come from **how the domain identifies and mutates data**, not merely from Java representation.

## 23. Frequently Asked Questions

### Does an `@Embeddable` need an `@Id`?

It has no independent entity identity, so it does not need its own `@Id`. When an embeddable type is used via `@EmbeddedId`, its fields represent **the ID of the owning entity**, rather than turning the embeddable into an entity.

### Can `EntityManager.persist` be called on an embeddable?

Not in the way used for regular entities. `persist` accepts entities; for embedded values, attach them to the owner and persist/update **the owning entity**. For `@ElementCollection`, manage the collection via the owner.

### Must every `@Embeddable` be strictly immutable?

Not an absolute JPA requirement. Domain value objects should usually be immutable at the API level because it is clearer and prevents accidental shared state; actual implementation must align with constructors, field access, and provider version. Mutable embeddables still exist in many codebases.

### Can an embedded object be stored in a separate table?

For a standard `@Embedded`, fields reside in the owner's table; multi-table/secondary-table configurations are possible. For `@ElementCollection`, values normally reside in a separate collection table. Even with a secondary table, embedded elements are still not treated as independent entities.

### If `Address` is reused across 20 entities, must it be an entity?

No. You can reuse **the `@Embeddable` class** across many owners; each owner holds its own value. Choose an entity only when you need to **reuse the same record with one identity**.

### Should cascade be enabled for all related entities to avoid calling `persist`?

No. Cascading expresses lifecycle and ownership policies. Especially with shared references like `@ManyToOne`, delete cascades can wipe out data referenced elsewhere. Embedded value objects do not need entity cascades.

### Does choosing a separate entity always perform worse?

There is no blanket conclusion. Embedded objects often avoid joins for small fields always read with the owner; separate entities support shared references, ID lookups, and single-record updates. Value collections can incur delete/re-insert behavior on updates. Model the domain accurately first, then measure SQL and tune fetch plans or indexes as needed.

### Are embedded values updated if the owner is detached?

Not automatically. JPA synchronizes tracked changes within a persistence context. If the owner is detached, changing an embedded field only modifies that in-memory object; work with a managed entity or handle merging appropriately to persist state.

## 24. Remembering Three Decision Layers

When distinguishing `@Embeddable` and `@Entity`, answer three questions:

1. **Identity:** "Do we need to refer to *this exact record* even if its contents change?" If yes, lean toward an entity with an ID. If only the value components matter, lean toward an embeddable.
2. **Lifecycle:** "Is the object created/edited/deleted with its owner, or does it have its own management workflow?" Objects holding only owner data usually fit embedded; objects needing independent workflows or ID queries are entity candidates.
3. **Sharing and history:** "Should editing one record affect multiple referencing owners?" If yes, an association to a shared entity may be right. If no, store separate value snapshots on each owner.

Models are clearest when combining both: **entities represent objects with identity; embeddables represent the values composing an entity's state**. Understanding this boundary avoids unnecessary tables and foreign keys while protecting identity, data history, and update rules in ORM/JPA applications.
