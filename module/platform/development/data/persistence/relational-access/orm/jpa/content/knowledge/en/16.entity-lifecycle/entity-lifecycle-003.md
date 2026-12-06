# Tracking Changes on Managed Entities in JPA

In Jakarta Persistence (JPA), developers generally do not need to write a SQL `UPDATE` statement for each modification to an entity. If an entity is in the **managed** state inside a **persistence context**, you can modify its persistent properties just like a normal Java object; at the appropriate time, the JPA provider will synchronize the necessary changes to the database.

Example:

~~~java
Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("249000.00"));

// There is no em.update(product) in the JPA API.
// Changes are tracked while product is managed.
~~~

This change-detection mechanism is commonly called **dirty checking** or **automatic change detection**. It is a core capability of the *unit of work* model: the application describes the desired business state on objects, while the provider manages synchronizing that state to SQL rows.

However, several distinctions must be kept in mind:

- **An in-memory change** does not mean the `UPDATE` statement has already executed.
- **Managed** does not mean the entity will be saved without an appropriate write transaction.
- **Dirty checking** does not automatically apply to every Java object, especially *detached* objects or `@Transient` fields.
- Entity relationships and collections have their own **owning side**, cascade, and tracking rules; modifying a Java list alone does not guarantee the foreign key is updated.
- **Bulk JPQL/native SQL** statements can change the database without synchronizing back into already-loaded managed entities.

This lesson focuses on how JPA tracks changes on **managed entities**: mechanisms, timing, conditions, edge cases, and safe application in business code.

## 1. What Is Dirty Checking and What Problem Does It Solve?

Suppose the database currently holds a product:

~~~text
products
------------------------------------------------------------
id     sku             price          status        version
------------------------------------------------------------
101    JPA-BOOK        199000.00      ACTIVE        3
~~~

The application wants to change the price to 249,000. With plain JDBC, the developer typically builds and executes SQL:

~~~sql
UPDATE products
SET price = 249000.00
WHERE id = 101;
~~~

With a managed entity in JPA:

~~~java
Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("249000.00"));
~~~

You only change Java state. Upon flush/commit in an appropriate transaction, the provider can emit SQL along the lines of:

~~~sql
UPDATE products
SET price = ?, version = ?
WHERE id = ? AND version = ?;
~~~

The developer does not have to manually translate every setter into a SQL statement. **Dirty checking** is the provider detecting that *the current persistent state differs from the tracked state* and scheduling or executing the required synchronization operation.

One way to view it:

~~~text
             Entity read or persisted
                        |
                        v
               Persistence Context
        +-----------------------------+
        | Product#101 is MANAGED      |
        | Tracked state               |
        |   price = 199000.00         |
        +-----------------------------+
                        |
                changePrice(249000)
                        |
                        v
        +-----------------------------+
        | Product#101 in RAM          |
        |   price = 249000.00         |
        +-----------------------------+
                        |
              appropriate flush / commit
                        |
                        v
                Provider detects
                changes to write
                        |
                        v
                UPDATE in database
~~~

**Key takeaway:** dirty checking is a feature of the *persistence context and provider*, not "smart setters that automatically connect to the database". Setters normally just modify Java fields.

## 2. Conditions for a Change to Be Automatically Tracked

In a standard example, the following conditions are required:

1. The object is a **persistent entity** declared with `@Entity` and has a valid identifier.
2. The object is in the **managed** state within the current persistence context.
3. The modified attribute is **persistent state** that the mapping allows writing.
4. There is an **appropriate transaction and flush/commit** to issue write SQL.
5. The operation is not blocked by mapping write permissions, read-only state/provider hints, validation, or database constraints.

Examples of differences:

| Object | Modification Code | Automatically tracked by JPA for writing? |
| --- | --- | --- |
| New entity not yet persisted | `new Product(...); p.changePrice(...)` | Not yet; object is still transient |
| Entity already `persist()`ed in context | `p.changePrice(...)` | Can be synchronized at insert/flush according to managed state |
| Entity retrieved via `find()` | `p.changePrice(...)` | Yes, for writable persistent fields |
| Entity already `detach()`ed | `p.changePrice(...)` | Not automatically written through the detached context |
| Entity after `clear()` | `p.changePrice(...)` | Not automatically written for the old object |
| Plain DTO/record object | `dto.setPrice(...)` | No; not a managed entity |
| Managed entity, `@Transient` field | Modify transient field | Not written to a SQL column |
| Managed entity, `updatable = false` field | Modify field in Java | Mapping excludes the column from standard UPDATE |

JPA can manage entities in different kinds of persistence contexts (transaction-scoped or extended). However, **effective persistence** must still obey transaction boundaries and the synchronization rules of that configuration.

## 3. A Concrete Entity for Practice

We use a `Product` entity with basic fields, a version field, and a UI-only field.

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import jakarta.persistence.Version;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 60)
    private String sku;

    @Column(
        name = "price",
        nullable = false,
        precision = 14,
        scale = 2)
    private BigDecimal price;

    @Column(name = "status", nullable = false, length = 20)
    private String status;

    @Version
    private Long version;

    @Transient
    private boolean highlightedInUi;

    protected Product() {
        // Constructor for JPA.
    }

    public Product(String sku, BigDecimal price) {
        this.sku = Objects.requireNonNull(sku);
        this.price = Objects.requireNonNull(price);
        this.status = "ACTIVE";
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public String getStatus() {
        return status;
    }

    public Long getVersion() {
        return version;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        this.price = newPrice;
    }

    public void deactivate() {
        this.status = "INACTIVE";
    }

    public void setHighlightedInUi(boolean value) {
        this.highlightedInUi = value;
    }
}
~~~

A corresponding SQL schema using PostgreSQL syntax:

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(60) NOT NULL UNIQUE,
    price NUMERIC(14, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

`highlightedInUi` has no SQL column because it is marked `@Transient`. `@Version` lets the provider enforce optimistic locking; the version value should be managed by the provider.

In this entity, `@Id` is on a **field**, so JPA applies **field access**. The provider tracks persistent fields according to the mapping; whether public getters/setters are called does not change the rule that the entity must be managed.

## 4. Complete Example: Modifying a Managed Entity in a Transaction

With Java SE JPA using a `RESOURCE_LOCAL` transaction:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product = em.find(Product.class, 101L);
    if (product == null) {
        throw new IllegalArgumentException("Product does not exist");
    }

    product.changePrice(new BigDecimal("249000.00"));
    product.deactivate();

    // No need for em.persist(product) or em.merge(product)
    // because product is already managed.
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

Upon commit, the provider must synchronize pending changes according to flush/transaction rules. The SQL may be an UPDATE for multiple columns, or differ depending on the provider and configuration. The core idea is that **the entity is managed, so persistent state changes are observed without calling a separate update command**.

In Spring or Jakarta EE, transactions are typically declared on the service or managed by the container:

~~~java
@Transactional
public void updateProduct(
        long id,
        BigDecimal newPrice) {

    Product product = em.find(Product.class, id);
    if (product == null) {
        throw new IllegalArgumentException("Product not found");
    }

    product.changePrice(newPrice);
    // Successful transaction completion will synchronize changes.
}
~~~

The example assumes `@Transactional` and `em` are provided by an appropriate framework/container; annotations and transaction configuration differ between Jakarta Transactions and Spring. Do not both call `em.getTransaction()` and rely on a JTA transaction on the same entity manager in an unsupported manner.

## 5. Snapshot-Based vs. Enhancement-Based Dirty Checking

The JPA specification describes **the behavior of synchronizing managed entity state**, without forcing every provider to implement dirty checking with the exact same algorithm. There are two common groups of techniques:

### 5.1. Snapshot-Based Tracking

The provider may keep a representation of the persistent state when the entity is loaded or after a synchronization point. On flush, the provider compares the current state against the tracked state to determine which fields changed.

~~~text
When loaded:
  snapshot = {price: 199000, status: ACTIVE}
  entity   = {price: 199000, status: ACTIVE}

After business method:
  snapshot = {price: 199000, status: ACTIVE}
  entity   = {price: 249000, status: INACTIVE}

At flush:
  provider detects price and status changed
  -> synchronizes UPDATE
~~~

Snapshots are internal provider data, not objects the application should have permission to edit. There is no standard JPA API to directly access and modify a snapshot and tell the provider to follow it.

### 5.2. Bytecode Enhancement or Change-Marking Mechanisms

Some providers support *bytecode enhancement*, instrumentation, or proprietary mechanisms that allow an entity to notify which attributes were modified. Instead of always comparing the full state the same way, the provider can mark a field dirty when assigned.

Potential benefits include optimizing dirty-state detection overhead or supporting advanced lazy loading. However:

- Availability depends on the provider, version, and build/runtime configuration.
- You should not assume every entity in every project is enhanced.
- How a provider marks changes can differ from snapshot value comparison.
- Changing a value and then reassigning the old value can be handled differently by providers depending on tracking strategy.

**Application design should rely on the JPA contract for managed state and flush, not a specific dirty checking algorithm unless the project intentionally depends on that provider.**

## 6. "Modified a Field" and "Issued SQL UPDATE" Are Two Different Points in Time

Example:

~~~java
tx.begin();
Product product = em.find(Product.class, 101L);

product.changePrice(new BigDecimal("249000.00"));
System.out.println(product.getPrice());  // 249000.00

em.flush();   // Requests synchronizing pending SQL.
tx.commit();  // Confirms the transaction.
~~~

Timeline:

| Milestone | State in Java | SQL State | Committed? |
| --- | --- | --- | --- |
| After `find()` | Loaded price, e.g., 199000 | DB has initial row | Yes, from previous transaction |
| After `changePrice()` | **249000** | May still be 199000 | New change not yet committed |
| After `flush()` | **249000** | UPDATE may have executed in transaction | **No** |
| After successful `commit()` | Object holds price 249000 | Transaction changes confirmed | **Yes** |

**Dirty checking does not mean every setter emits an UPDATE immediately.** Providers typically batch changes to process at flush time.

### Can UPDATE Run Before an Explicit `flush()` Call?

Yes. The provider can flush before commit or before queries depending on the flush mode. For new entities using `IDENTITY`, INSERT may even be sent early to obtain generated keys. Thus, do not determine SQL timing solely by whether the code has an `em.flush()` line.

### Can an Object Be Modified Without Any UPDATE?

Yes, for example:

- The assigned field has the same effective value and the provider detects no change needing a write.
- The field is `@Transient` or unmapped.
- The field is configured with `updatable = false`.
- The entity became detached before flush.
- The transaction rolled back before changes were committed.
- The provider placed the entity into its own read-only mode.
- Flush was prevented by validation or database constraint errors.

Different causes require different handling; **not seeing an UPDATE** is not enough to conclude JPA dirty checking is broken.

## 7. Flush Mode Determines How Queries Interact with Pending Changes

JPA provides `FlushModeType.AUTO` and `FlushModeType.COMMIT`.

### 7.1. AUTO

With `AUTO`, the provider must ensure that pending changes that could affect query results are reflected in the results according to JPA rules. Providers typically flush before relevant queries or use another mechanism with equivalent effect.

Example:

~~~java
Product p = em.find(Product.class, 101L);
p.changePrice(new BigDecimal("249000.00"));

List<Product> expensive = em.createQuery(
        "SELECT p FROM Product p WHERE p.price >= :min",
        Product.class)
    .setParameter("min", new BigDecimal("240000.00"))
    .getResultList();
~~~

Because the price change may qualify `Product#101` for the filter, the provider must handle the query consistently with pending state under the applicable `AUTO` mechanism.

### 7.2. COMMIT

With `COMMIT`, synchronization can be deferred until commit; the effect of pending changes on earlier queries is not guaranteed the same way as `AUTO`.

~~~java
em.setFlushMode(FlushModeType.COMMIT);
~~~

This snippet requires importing `jakarta.persistence.FlushModeType`. Switching to `COMMIT` to reduce flushes can affect queries that depend on recently modified state, so there must be a concrete design reason.

### Flush Mode Does Not Replace Transactions

Regardless of mode, a write operation still requires an appropriate transaction. `flush()` synchronizes SQL within a transaction; it is **not** a standalone auto-commit mechanism.

## 8. A Managed Entity Can Be Modified Multiple Times Before a Single Flush

Example:

~~~java
Product product = em.find(Product.class, 101L);

product.changePrice(new BigDecimal("209000.00"));
product.changePrice(new BigDecimal("219000.00"));
product.changePrice(new BigDecimal("249000.00"));
~~~

Without an intervening flush, upon synchronization the provider may only need to write **the final value 249000**. There is no requirement to issue an UPDATE for every `changePrice()` call.

~~~text
Loaded price  199000
  |
  +--> 209000
  +--> 219000
  +--> 249000
           |
           v
       flush/commit
           |
           v
       SQL writes final state per unit of work
~~~

This is both a performance benefit and something to understand when business requirements demand a **history of every price change**. Dirty checking of the current entity state does not automatically create an audit record for every setter invocation. To store history, you need a separate log/event model or an appropriate auditing mechanism.

### Modifying and Then Reverting to the Old Price

~~~java
product.changePrice(new BigDecimal("209000.00"));
product.changePrice(new BigDecimal("199000.00"));
~~~

If the final state does not differ from the tracked state, some snapshot mechanisms may generate no UPDATE. However, enhanced tracking mechanisms may detect that a setter ran. **Do not treat "definitely no UPDATE" as a business rule**; if avoiding unnecessary writes matters, measure behavior on the specific provider.

## 9. Persistent Fields, Transient Fields, and Non-Updatable Columns

The provider only synchronizes what the mapping describes as writable persistent state.

### 9.1. `@Transient`

~~~java
@Transient
private boolean highlightedInUi;
~~~

Changing:

~~~java
product.setHighlightedInUi(true);
~~~

has no corresponding column to UPDATE. This is a valid Java object change, but **not dirty persistent state** of the entity.

### 9.2. `@Column(updatable = false)`

~~~java
@Column(
    name = "external_reference",
    nullable = false,
    updatable = false)
private String externalReference;
~~~

The provider normally excludes this column from SQL UPDATEs generated by the mapping. That does not make the Java field strictly immutable: code can still assign a different value in RAM if a setter exists. If the domain requires immutability, design the object API and constraints accordingly to avoid two conflicting views of the value.

### 9.3. `insertable = false`

A column mapping with `insertable = false` is not used to write that column in JPA-generated SQL INSERTs. This **does not automatically mean the DB will generate a new value**; if defaults, triggers, or generated columns are needed, the schema must actually define them.

### 9.4. Derived/Calculated Fields

Example:

~~~java
public BigDecimal getPriceWithTax() {
    return price.multiply(new BigDecimal("1.10"));
}
~~~

If the entity uses field access and does not map this method, `getPriceWithTax()` is purely a Java calculation. Changing the formula does not make JPA generate a `price_with_tax` column unless a mapping is explicitly declared.

## 10. Field Access vs. Property Access Affects Where JPA Reads State

JPA has two primary access strategies:

- **Field access:** identifier annotation placed on a field; the provider accesses persistent fields.
- **Property access:** identifier annotation placed on a getter; the provider accesses persistent properties.

Example of property access:

~~~java
@Entity
@Access(AccessType.PROPERTY)
public class Customer {

    private Long id;
    private String displayName;

    protected Customer() {
    }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }

    @Column(name = "display_name")
    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
~~~

The snippet uses `jakarta.persistence.Access` and `AccessType`. With property access, the provider relies on attributes mapped via accessors per JPA rules. With field access, the provider does not require a public setter for every column.

**Do not equate dirty checking with "JPA only detects changes if a setter is called".** With snapshot checking, the provider can detect a persistent field change even if the field was modified through another business method. However, when using enhancement or property access, behavior in cases that bypass the chosen access strategy can depend on the provider.

### Mixing Field/Getter Annotations Improperly

If `@Id` is on a field while another `@Column` is placed on a getter without intentionally using `@Access`, the mapping may be ignored or behave unexpectedly. For stable dirty checking, establish a clear **persistent attributes model** first.

## 11. Which Value Types Should Be Treated as Immutable?

Dirty checking can detect changes when **replacing a reference/value** and, depending on type, may require special handling if an object is mutated internally without being reassigned.

### 11.1. Immutable Types

Types like `String`, `BigDecimal`, `LocalDate`, and `Instant` are typically used immutably:

~~~java
product.changePrice(new BigDecimal("249000.00"));
~~~

The `price` field receives a new value. This style of update is straightforward and unambiguous.

### 11.2. Mutable Basic Types

For mutable types such as `java.util.Date`, `Calendar`, byte arrays, or custom mutable objects, you should not automatically assume the provider detects every internal mutation across all mappings.

Example:

~~~java
Date current = event.getStartTime();
current.setTime(current.getTime() + 3_600_000L);
~~~

This change mutates the referenced `Date` object. The provider might detect it via snapshot/deep copy or tracking mechanisms, but that depends on the basic type, converter, and provider. To express intent clearly, a more understandable approach is to use immutable time types and reassign:

~~~java
event.changeStartTime(
        event.getStartTime().plusHours(1));
~~~

The second snippet assumes `getStartTime()` returns `LocalDateTime` and the entity has a `changeStartTime()` business method.

### 11.3. Custom `AttributeConverter`

If a custom value type is mapped via `@Convert`, dirty checking is also affected by how the provider evaluates equality/mutability of that type. A Java↔JDBC converter **does not automatically guarantee** that the provider understands every internal mutation of a custom object.

For custom value objects, it is generally best to:

- Design them to be semantically immutable whenever possible.
- Provide stable value comparison.
- Avoid exposing mutable internals externally.
- Consider provider-specific mutability support if the stack requires it.

## 12. Embeddables: Modifying Components of an Embedded Value

Suppose a `Customer` entity contains an address:

~~~java
@Embeddable
public class Address {

    @Column(name = "city", nullable = false)
    private String city;

    @Column(name = "postal_code")
    private String postalCode;

    protected Address() {
    }

    public Address(String city, String postalCode) {
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getCity() {
        return city;
    }
}
~~~

In `Customer`:

~~~java
@Embedded
private Address shippingAddress;

public void changeShippingAddress(
        String city, String postalCode) {
    this.shippingAddress = new Address(city, postalCode);
}
~~~

When `Customer` is managed, the provider manages the embeddable's persistent attributes as **part of Customer's state**. Calling:

~~~java
customer.changeShippingAddress("Da Nang", "550000");
~~~

can cause the provider to synchronize the `city` and `postal_code` columns of the `customers` table on flush.

### Why Replacing an Embeddable Wholesale Is Usually Clearer

An `@Embeddable` has no separate JPA identity. Creating a new `Address` instance to replace the entire value expresses intent more clearly than letting multiple places mutate internal fields directly. If an embeddable has setters and the application mutates nested fields, the provider may still detect changes depending on mapping/dirty-tracking implementation, but you need to understand the mutability and field access of that type.

### An Embeddable Is Not a Child Entity

Do not call:

~~~java
em.persist(address);
~~~

on a plain `@Embeddable` `Address` as if it were an independent entity. It is saved as part of the owning entity's state. If an address needs an ID, history, version, or multiple objects referencing the same row, consider modeling it as a separate entity.

## 13. Managed Collections: Adding/Removing Elements Is Also a Change

For persistent collections, dirty checking is not just changing a scalar field. Providers typically manage collections through wrappers or membership tracking mechanisms.

Example of `Order` having `OrderItem` lines:

~~~java
@Entity
@Table(name = "orders")
public class Order {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true)
    private List<OrderItem> items = new ArrayList<>();

    protected Order() {
    }

    public void addItem(OrderItem item) {
        items.add(item);
        item.assignTo(this);
    }

    public void removeItem(OrderItem item) {
        if (items.remove(item)) {
            item.assignTo(null);
        }
    }
}
~~~

Entity `OrderItem`:

~~~java
@Entity
@Table(name = "order_items")
public class OrderItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private Order order;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderItem() {
    }

    public OrderItem(int quantity) {
        this.quantity = quantity;
    }

    void assignTo(Order order) {
        this.order = order;
    }

    public void changeQuantity(int quantity) {
        if (quantity < 1) {
            throw new IllegalArgumentException(
                    "Quantity must be greater than 0");
        }
        this.quantity = quantity;
    }
}
~~~

These snippets assume proper imports of `jakarta.persistence` annotations and `java.util.List` / `java.util.ArrayList`. `OrderItem.order` is the owning side of the `order_id` FK; `Order.items` is the inverse side.

When `Order` is managed:

~~~java
Order order = em.find(Order.class, orderId);
order.addItem(new OrderItem(3));
~~~

with cascade `PERSIST` via `ALL` and the owning side set, the provider can persist the new item and write the FK at flush.

### What to Distinguish from Basic Field Dirty Checking

- `order.getItems().add(item)` changes the membership of the Java collection.
- `item.assignTo(order)` synchronizes the owning side of the FK relationship.
- Cascade determines which persistence operations propagate.
- `orphanRemoval = true` describes the child's lifecycle when removed from the relationship.
- Actual SQL INSERT/DELETE/UPDATE statements are emitted according to flush and transaction.

**Changing a `mappedBy` collection without changing the owning side is not a reliable way to update the FK.** Both sides of the object graph should be synchronized in business methods.

### Do Not Arbitrarily Replace the Collection Wrapper

For a managed entity, the statement:

~~~java
this.items = new ArrayList<>();
~~~

can cause issues with tracking wrappers, orphan removal, and collection diffs depending on the provider. Normally, retain the existing collection and provide controlled `addItem`, `removeItem`, `replaceItems` methods. In models with orphan removal, improperly replacing the collection reference can trigger unintended deletions or exceptions.

## 14. `@ElementCollection`: Modifying a Map or List Modifies Owner State

Not every collection holds independent entities. With:

~~~java
@ElementCollection
@CollectionTable(
    name = "product_labels",
    joinColumns = @JoinColumn(name = "product_id"))
@MapKeyColumn(name = "locale_code")
@Column(name = "display_label")
private Map<String, String> labels = new HashMap<>();
~~~

the provider manages the collection of basic values as **part of Product's state**.

~~~java
Product product = em.find(Product.class, productId);
product.putLabel("vi-VN", "JPA Guide");
~~~

The call assumes the entity has the method:

~~~java
public void putLabel(String locale, String text) {
    labels.put(locale, text);
}
~~~

When `Product` is managed in an appropriate transaction, modifying the `Map` can be synchronized into SQL on the `product_labels` table. Depending on the provider, this may involve INSERT, UPDATE, DELETE, or recreating multiple rows; **there is no guarantee each `Map.put()` always corresponds to exactly one UPDATE statement**.

### With Embeddables in an Element Collection

If a `Map`/`List` contains mutable embeddables, the provider must track attribute changes of entries, membership, and keys. To avoid surprises:

- Use immutable keys with stable `equals/hashCode`.
- When changing a `Map` key, consider removing the old key and putting the new key.
- When changing an embeddable value, consider replacing the value object wholesale.
- Create appropriate PK/UNIQUE constraints on owner and key columns in the database.
- Do not treat an element collection as a set of entities with their own IDs and versions.

These points belong to owner state tracking, not a `merge()` mechanism for individual embeddables.

## 15. Bidirectional Relationships and How JPA Decides FK Writes by Owning Side

Suppose a department has many employees:

~~~java
// Employee: owning side
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;
~~~

~~~java
// Department: inverse side
@OneToMany(mappedBy = "department")
private List<Employee> employees = new ArrayList<>();
~~~

With this relationship:

~~~java
department.getEmployees().add(employee);
~~~

only modifies the Java collection on the inverse side. Without assigning:

~~~java
employee.setDepartment(department);
~~~

the owning side has not changed, so you should not expect the provider to update `employees.department_id` as hoped.

**Dirty checking does not guess relationship intent when a bidirectional object graph is inconsistent.** Under JPA mapping, the owning side holds the information that determines link writes; the inverse side primarily supports navigation in Java.

### Many-to-Many

With `@ManyToMany`, the owning side is the side declaring `@JoinTable`; the `mappedBy` side is inverse. Adding an element to the owning side's collection can insert a join-table row, whereas modifying only the inverse collection does not guarantee updating the link.

### One-to-One

With `@OneToOne` where the FK is on the profile table, `Profile.account` annotated with `@JoinColumn` is the owning side, while `Account.profile` with `mappedBy` is inverse. Modifying a few fields on a managed profile changes the profile's state; changing the *account–profile link* requires updating the owning side and paying attention to the UNIQUE constraint on the FK.

## 16. `@PreUpdate` and `@PostUpdate`: Callbacks Related to Dirty Checking

JPA provides lifecycle callbacks to run logic at certain persistence milestones.

~~~java
@PreUpdate
public void beforeUpdate() {
    this.updatedAt = Instant.now();
}
~~~

On an appropriate entity, when the provider prepares to execute an UPDATE, the `@PreUpdate` callback may be invoked. However, understand that:

- `@PreUpdate` is **not a callback for every setter invocation**.
- If no UPDATE is needed, do not expect the callback to always run.
- Callbacks have specific rules and limitations and should not be used as a full transaction auditing system.
- When the callback runs relates to flush/update according to the provider and lifecycle model.
- Bulk JPQL UPDATEs do not go through individual managed entity callbacks in the normal way.

Example entity with two fields:

~~~java
@Column(name = "updated_at")
private Instant updatedAt;

@PreUpdate
void markUpdated() {
    updatedAt = Instant.now();
}
~~~

To compile standalone, import `java.time.Instant` and `jakarta.persistence.PreUpdate`. If the system requires exact timestamps from the database clock, triggers or generated timestamps may be more suitable, though you must handle that Java state may differ from DB values.

### Do Not Use Callbacks to Force Updates Every Time

Callbacks do not replace business and transaction design. If you need to record **every time a user requests a change** even if the final value remains identical, use a separate audit/event model. Providers do not promise to generate an UPDATE merely to trigger callbacks.

## 17. `@Version`: Dirty Checking and Optimistic Locking

When multiple transactions modify the same row concurrently, dirty checking only addresses *when detected changes are written*, not *who is allowed to overwrite whom*.

With `@Version`:

~~~java
@Version
private Long version;
~~~

The provider can emit SQL such as:

~~~sql
UPDATE products
SET price = 249000.00,
    version = 4
WHERE id = 101
  AND version = 3;
~~~

If another transaction already updated the record and incremented version from 3 to 4, the UPDATE conditioned on version 3 no longer matches, and the provider can detect an optimistic locking conflict.

Timeline:

~~~text
T1                                     T2
----------------------------------     ----------------------------------
find Product#101 (version=3)           find Product#101 (version=3)
changePrice(249000)                    changePrice(219000)
flush/commit -> version=4
                                       flush/commit with version=3
                                       -> optimistic lock conflict
~~~

The application must roll back the failed transaction and decide how to notify or retry in a new transaction. Do not automatically overwrite without knowing whether the user accepts losing the other party's change.

### Two Things to Distinguish

1. **Dirty checking:** the managed entity has persistent state changes to write.
2. **Optimistic locking:** when writing, is the state still based on a valid version?

Without `@Version`, the provider can still perform dirty checking, but **lost update** detection must be handled by other means.

### Not Every Operation Increments Version the Same Way

Do not assume modifying an inverse collection or executing bulk SQL will always increment the parent entity's version. Versioning details for collections, entity relationships, and bulk updates depend on mapping/specification/provider. If business rules require synchronizing multiple aggregate changes via the root's version, design and verify that policy explicitly; an appropriate lock mode such as `OPTIMISTIC_FORCE_INCREMENT` may be needed.

## 18. Detached Entities: Setters Are Not Tracked

An entity becomes detached when:

- The `EntityManager`/persistence context has been closed or cleared.
- The application calls `em.detach(entity)`.
- The entity has crossed out of a context boundary where it is no longer managed.

Example:

~~~java
Product product;

try (/* pseudocode: EntityManager created and closed externally */) {
    // product = em.find(Product.class, 101L);
}

// product is detached after the context closes.
product.changePrice(new BigDecimal("249000.00"));
~~~

The snippet above is a **lifecycle illustration**, not runnable Java code as-is. A complete and clearer Java SE example:

~~~java
EntityManager em = emf.createEntityManager();
Product product;
try {
    product = em.find(Product.class, 101L);
} finally {
    em.close();
}

product.changePrice(new BigDecimal("249000.00"));
// No context continues tracking this object.
~~~

The field value changes in RAM, but **there is no automatic dirty checking on a closed persistence context**.

### Proper Way for an Update Command

If an API receives `id` and a new price, a controllable approach is usually:

~~~java
@Transactional
public void changePrice(long id, BigDecimal newPrice) {
    Product managed = em.find(Product.class, id);
    if (managed == null) {
        throw new IllegalArgumentException("Product not found");
    }
    managed.changePrice(newPrice);
}
~~~

The advantage is using the latest managed entity in the transaction and modifying only permitted fields, rather than pushing a whole stale object graph into the persistence context.

## 19. `merge()` Does Not Turn a Detached Object into Managed

JPA provides `EntityManager.merge()` to **merge state from a detached entity** into a managed instance:

~~~java
Product detached = ...;
detached.changePrice(new BigDecimal("249000.00"));

Product managed = em.merge(detached);
~~~

Key points:

- The `detached` object remains detached after merging.
- The `managed` instance returned by `merge()` is the object you should continue using in the current context.
- Merge is not an immediate SQL UPDATE command; synchronization remains tied to flush/commit.
- If the context already contains a managed entity with the same identity, state from detached can be copied into that instance according to merge semantics.
- Cascade merge can propagate to relationships configured with `CascadeType.MERGE`.

**Do not write logic like the following if you want the object to continue being tracked:**

~~~java
em.merge(detached);
detached.changePrice(new BigDecimal("299000.00"));
// This change on detached is not automatically tracked.
~~~

Instead:

~~~java
Product managed = em.merge(detached);
managed.changePrice(new BigDecimal("299000.00"));
~~~

### Risks of Merging an Entire Object Graph from a Request

A DTO containing only `price` that gets converted into a detached entity with `status = null` can overwrite the status field during an uncontrolled merge. If the API only allows changing the price, prefer loading the managed entity by ID and updating the price.

`merge()` is not an automatic conflict-resolution mechanism. If an old detached entity has `@Version`, the provider can detect an invalid version; the application still needs to handle the error and transaction.

## 20. `detach()`, `clear()`, and Unflushed Changes

These operations directly affect whether the provider continues tracking dirty state.

~~~java
Product p = em.find(Product.class, 101L);
p.changePrice(new BigDecimal("249000.00"));

em.detach(p);
~~~

If not yet flushed, the pending change on `p` may not be synchronized because `p` has left the context.

Similarly:

~~~java
em.clear();
~~~

detaches all managed entities in the current context. This differs from:

~~~java
em.flush();
em.clear();
~~~

In the second snippet, pending changes have been requested to synchronize to the DB **within the transaction**, and then entities are detached. `clear()` does not roll back SQL that already executed.

| Operation | Managed State | Pending Changes |
| --- | --- | --- |
| `em.detach(p)` | Only `p` becomes detached | May no longer be synchronized if unflushed |
| `em.clear()` | All entities in context become detached | Unflushed changes may be lost |
| `em.flush()` | Entities remain managed | Synchronizes pending SQL within transaction |
| `tx.rollback()` | DB transaction is canceled | Does not automatically revert all Java fields |
| `em.refresh(p)` | `p` remains managed | May overwrite unflushed dirty state with DB state |

### When to Use `flush(); clear();` in Batch Processing?

If persisting or updating thousands of entities, a context holding too many managed instances can increase memory and dirty-checking overhead. A common technique is batching:

~~~java
for (int i = 0; i < products.size(); i++) {
    Product p = em.find(Product.class, products.get(i).getId());
    p.changePrice(products.get(i).getNewPrice());

    if ((i + 1) % 100 == 0) {
        em.flush();
        em.clear();
    }
}
~~~

This snippet assumes execution inside an appropriate transaction and `products` is a list of commands containing IDs/new prices; remember to flush remaining items after the loop if needed. Clearing detaches old entity references; do not continue editing them expecting them to be tracked.

## 21. Bulk JPQL UPDATE/DELETE Does Not Use Per-Entity Dirty Checking

Bulk JPQL is the most important case where managed state and the database can diverge:

~~~java
Product product = em.find(Product.class, 101L);

int affected = em.createQuery(
        "UPDATE Product p "
      + "SET p.price = :newPrice "
      + "WHERE p.id = :id")
    .setParameter("newPrice", new BigDecimal("249000.00"))
    .setParameter("id", 101L)
    .executeUpdate();
~~~

Bulk UPDATE directly affects database rows; it **does not synchronize fields on each managed `Product` instance** like a setter followed by dirty check.

Therefore:

~~~java
System.out.println(product.getPrice());
// May still be the price before the bulk UPDATE.
~~~

Even when `affected == 1`, the `product` object in memory can be stale.

### Cautious Operation Pattern

~~~java
em.flush(); // Synchronize pending managed changes.

int updated = em.createQuery(
        "UPDATE Product p "
      + "SET p.status = :status "
      + "WHERE p.price = :price")
    .setParameter("status", "INACTIVE")
    .setParameter("price", new BigDecimal("0.00"))
    .executeUpdate();

em.clear(); // Discard managed entities that may have become stale.
~~~

Here, `clear()` intentionally **detaches the entire context**, so it is only appropriate when code does not need to keep using existing managed references. If an entity is still needed, consider `refresh(entity)` in an appropriate transaction instead of clearing everything.

### Bulk Queries and Versioning

Bulk JPQL UPDATE/DELETE normally bypasses per-entity optimistic version checking/incrementing as handled by entity dirty checking. Do not assume `@Version` automatically protects every bulk query. To enforce versioning according to project rules, include version predicates/increments in bulk SQL or use per-entity updates within a transaction.

### Native SQL Has Similar Consequences

~~~java
em.createNativeQuery(
        "UPDATE products SET price = 249000 WHERE id = 101")
    .executeUpdate();
~~~

A native UPDATE does not automatically update the `product.price` field of an already-loaded managed entity. Additionally, triggers or stored procedures can modify rows without the provider immediately knowing. Clear context and transaction synchronization rules are required.

## 22. `refresh()`: Reloading Instead of Keeping Dirty State

`em.refresh(p)` reloads the persistent state of a **managed entity** from the database:

~~~java
Product p = em.find(Product.class, 101L);
p.changePrice(new BigDecimal("249000.00"));

em.refresh(p);
~~~

After refresh, the price field may revert to the database state visible to the current transaction, rather than keeping the 249000 just assigned in RAM.

**Note: `refresh()` can lose unflushed dirty changes.** If you want to save the new price, do not call refresh mechanically as a "data confirmation" step.

Refresh is also subject to isolation rules:

- The current transaction can read changes it has itself flushed.
- If the database holds an older snapshot per isolation level, refresh does not necessarily read the latest commit from another transaction.
- If the row was deleted or modified outside the context, an exception or lock wait may occur depending on the provider/DBMS.

### Does an EntityGraph or a New Query Replace `refresh()`?

Not by default. A JPQL query returning an entity whose identity is already managed in the context may reuse that instance. A new query does not necessarily reload all fields to fresh database values. To force-synchronize the state of a managed entity, use `refresh()` semantics or a new context intentionally.

## 23. Database Triggers, Defaults, and Generated Values

Dirty checking mainly works from **Java state → SQL**, not as an automatic update channel from **SQL → all Java objects**.

For example, a database trigger automatically increments an `audit_counter` column or sets `updated_at` on UPDATE:

~~~text
Managed entity before flush:
  price = 249000
  updatedAt = 2027-01-01T10:00Z

DB trigger after UPDATE:
  price = 249000
  updated_at = 2027-01-02T09:30Z

Managed entity right after flush:
  updatedAt may still hold the old value
  if mapping/provider does not read back generated values.
~~~

If the application needs database-generated values, you may need provider-specific generated property mappings, SQL `RETURNING` support, or `refresh()` after flushing.

### Database Defaults Can Be Overwritten

If JPA sends a column in INSERT with a `NULL` value, the SQL default is not necessarily applied as it would be if the column were omitted from the INSERT statement. Design `insertable = false`, defaults, and Java values together explicitly; do not merely see a `DEFAULT` in the schema and assume every object after `persist()` will have that value.

### Validation and Constraints

Dirty checking identifies changes to write, yet the database can still reject them:

- Missing `NOT NULL` value.
- `UNIQUE` violation.
- FK referencing a non-existent record.
- `CHECK` or DBMS constraint violation.
- Optimistic lock conflict.

Errors can arise at flush or commit. **A setter running without errors is not proof that the transaction saved successfully.**

## 24. Dirty Checking and Transaction Boundaries

A single Java method can modify multiple managed entities:

~~~java
Product p1 = em.find(Product.class, 101L);
Product p2 = em.find(Product.class, 102L);

p1.changePrice(new BigDecimal("199000.00"));
p2.changePrice(new BigDecimal("299000.00"));
~~~

If both operations are within one transaction and commit succeeds, they can be synchronized as a single unit of work. If one UPDATE fails due to a constraint, the transaction usually needs to roll back the entire operation.

### Transaction Rollback Does Not Automatically "Undo" Java Fields

~~~java
tx.begin();
Product p = em.find(Product.class, 101L);
p.changePrice(new BigDecimal("249000.00"));
em.flush();
tx.rollback();

System.out.println(p.getPrice());
// Java object may still hold 249000.00.
~~~

Rollback cancels the SQL effects of the transaction in the DBMS, but does not reverse every field assignment in the JVM. After rollback, do not continue using that entity/context as a trusted source of state without re-establishing an appropriate persistence boundary.

### Extended Persistence Context

An extended persistence context can maintain managed entities across multiple calls or transactions according to JPA/container mechanisms. Modifying an object in RAM does not mean an UPDATE will be written immediately when no appropriate transaction and synchronization exist. This is a clear illustration of why **managed** and **executing a write transaction** are related but distinct concepts.

## 25. Managed Entities in the Same Context Have Stable Identity

A persistence context guarantees that the same entity identity has one corresponding managed instance:

~~~java
Product a = em.find(Product.class, 101L);
Product b = em.find(Product.class, 101L);

System.out.println(a == b); // true

a.changePrice(new BigDecimal("249000.00"));
System.out.println(b.getPrice()); // 249000.00
~~~

Because `a` and `b` are the same instance, a field change through `a` is immediately visible when reading through `b`.

However:

~~~java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();
~~~

Two contexts can have two separate Java instances both representing `Product#101`:

~~~text
em1: Product#101 (price=249000, dirty)
em2: Product#101 (price=199000, managed but stale)
DB:  price=199000 committed, waiting for em1 commit
~~~

When `em1` commits successfully, the object in `em2` does not automatically update. **Dirty checking in `em1` does not broadcast the new price to other persistence contexts.**

To handle concurrent updates, you need transaction isolation, optimistic/pessimistic locking, and appropriate refresh/cache policies.

## 26. Tracking Changes Does Not Mean Tracking Every Business Action

Dirty checking operates on **persistent state**, not on the full domain meaning of every action.

Example:

~~~java
product.changePrice(new BigDecimal("219000.00"));
product.changePrice(new BigDecimal("249000.00"));
~~~

The provider only needs to save the appropriate final state; it does not automatically store two "price change events". If the domain requires an audit trail:

~~~text
2027-01-01: user A changed 199000 -> 219000
2027-01-02: user B changed 219000 -> 249000
~~~

you must add an **audit entity**, **domain event**, **outbox**, or an appropriate auditing system, rather than relying on dirty checking as a complete history source.

### Do Not Confuse Setters with Business Invariants

Example:

~~~java
public void changePrice(BigDecimal newPrice) {
    if (newPrice.signum() < 0) {
        throw new IllegalArgumentException("Non-negative price");
    }
    this.price = newPrice;
}
~~~

Validating inside business methods prevents invalid Java state before flush. However, it does not replace `CHECK` constraints or validation on other write paths. A system using both JPA and SQL imports must keep data rules consistent across multiple layers.

## 27. Dirty Checking and Performance: When Does It Become Expensive?

The benefit of dirty checking is reducing manual SQL code, yet the provider must maintain managed state and check for changes at synchronization points.

Some costs:

- Memory to store identity maps, snapshots, or tracking metadata.
- CPU to compare/track during flush.
- SQL UPDATE/INSERT/DELETE statements depending on modified fields/collections.
- Optimistic version checks, index maintenance, locks, and triggers.
- Cost of loading the full entity when the application only needs a few fields.

### Do Not Let the Persistence Context Grow Too Large

A batch updating hundreds of thousands of entities using a single `EntityManager` can consume excessive memory. Common strategies:

- Split transactions into chunks according to consistency requirements.
- Periodic `flush()`/`clear()` with careful reference management.
- Use bulk DML when per-entity lifecycle/dirty checking is not needed.
- Use projections/DTOs for read-only queries.
- Control fetch plans to avoid loading unnecessary relationship graphs.

### UPDATE All Columns or Only Changed Columns?

A provider may generate an UPDATE including many persistent columns, even some that did not actually change, or have a mechanism to write only dirty columns. Exact SQL **is not standardized by JPA across all providers**.

In Hibernate, `@DynamicUpdate` is a **provider-specific** option that can generate UPDATEs containing only the columns detected as changed. Do not assume this annotation works in EclipseLink or every other provider.

Hibernate-specific example:

~~~java
@org.hibernate.annotations.DynamicUpdate
@Entity
public class Product {
    // Persistent fields...
}
~~~

Only use this option when supported by measurements or concrete reasons, because generating many distinct SQL shapes can also affect query plan caching, batching, and performance.

### Read-Only Entities/Sessions

In some providers, read-only modes can disable or alter dirty checking for certain entities. For instance, Hibernate's `@Immutable` annotation or read-only hints are not portable JPA APIs.

In particular, `@Transactional(readOnly = true)` in Spring is **a hint to infrastructure and transaction/ORM configuration**, not a standard JPA guarantee that the database will definitely reject all UPDATEs. Do not infer "read-only" from the annotation name while ignoring actual configuration.

## 28. Verifying Dirty Checking in a Development Environment

When verifying whether a service method actually updates the DB, observe **two separate layers**:

1. The value in the managed object before/after the business method.
2. The value in the database after the transaction commits, read using an appropriate new context.

### Integration Verification Pattern

~~~java
// Prepare Product#101 with price 199000 in the database.

EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();

    Product p = em.find(Product.class, 101L);
    p.changePrice(new BigDecimal("249000.00"));

    // Checks Java object only:
    assert p.getPrice().compareTo(
            new BigDecimal("249000.00")) == 0;

    em.getTransaction().commit();
} finally {
    em.close();
}

// New context after commit: verify persistent state.
EntityManager verificationEm = emf.createEntityManager();
try {
    Product reloaded = verificationEm.find(Product.class, 101L);
    assert reloaded.getPrice().compareTo(
            new BigDecimal("249000.00")) == 0;
} finally {
    verificationEm.close();
}
~~~

This is an illustrative snippet for Java SE/`RESOURCE_LOCAL`, assuming test data is set up and no other transaction interferes. In JUnit tests, use framework assertions rather than relying on the Java `assert` keyword, which is disabled unless JVM assertions are enabled.

### Checking SQL Emission Timing

When enabling provider SQL logging, you might observe a flow like:

~~~text
SELECT ... FROM products WHERE id=101
application: changePrice(249000)
application: no explicit UPDATE call
UPDATE products ... WHERE id=101 AND version=...
COMMIT
~~~

Do not misunderstand:

- An UPDATE log **does not prove commit succeeded**.
- No UPDATE right after a setter **does not prove the change is untracked**.
- A successful flush **does not guarantee no commit errors**, especially with deferred constraints.
- A query running in the same transaction can read uncommitted data from that same transaction.

If you need to confirm data was saved, check after commit in a separate context/transaction and handle isolation/caching appropriately.

## 29. Investigation Method When JPA "Does Not Save Changes"

When code calls a setter yet the database does not change, ask in sequence:

1. **Is the entity managed?** Check `em.contains(entity)` in the corresponding context if needed.
2. **Is the context still open and used properly?** Was the object returned out of the service and detached?
3. **Is there a write transaction?** Was there a rollback error, or did the service run outside a transaction?
4. **Is the field mapped?** Is it `@Transient`, wrong access type, `updatable=false`, or missing a mapping?
5. **Does the change actually differ from persistent state?** Was the old value reassigned or normalized to the same value?
6. **Did flush/commit succeed?** Was an exception swallowed, or was the transaction marked rollback-only?
7. **Is there a read-only hint/provider behavior?** Did a session/readOnly transaction alter dirty checking?
8. **Was there a bulk/native/trigger update?** Is managed state stale or overwritten due to flush after bulk?
9. **Was the relationship's owning side modified?** Adding only to a `mappedBy` collection may not write the FK.
10. **Is the collection still a persistent wrapper?** Did code replace the collection reference or use unstable equality?
11. **Was there an optimistic lock conflict?** Did the DB version change from another transaction?
12. **Are you checking the DB with the same context or a new context?** First-level cache can mask actual committed state.

### Comparison of Common Causes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Setter runs but no UPDATE | Entity is detached | Load managed entity in transaction and edit; consider controlled merge |
| No SQL despite field change | Field is `@Transient` or `updatable=false` | Check mapping and business requirements |
| UPDATE appears then disappears after request | Transaction rollback | Handle exceptions/transaction boundaries |
| UPDATE ran but reader returns old price | Managed instance in another context is stale | Use refresh/new context per isolation |
| Bulk UPDATE fixed DB but entity holds stale data | Bulk bypasses per-entity dirty checking | Flush before; clear/refresh after if needed |
| Added child to collection but FK unchanged | Modified inverse side only | Sync owning side and proper cascade |
| UNIQUE error when adding Map element | Same key across concurrent transactions | DB constraint + conflict handling |
| Edited old object after `merge()` and changes lost | Continued editing detached instead of returned instance | Use the value returned by `merge()` |
| `@PreUpdate` callback did not run | No actual UPDATE needed to be written | Do not use callbacks as signals for every setter |
| Changed one field but UPDATE touches many columns | Provider SQL generation strategy | Understand mapping; consider tuning based on measurement |
| Trigger-updated value missing in object | Provider did not reload DB-generated field | Generated mapping or refresh |
| Concurrent price changes hit conflict | `@Version` detected stale version | Rollback, report conflict, or controlled retry |

## 30. Practice Exercises

### Exercise 1 — Setter Without SQL

A service calls:

~~~java
Product p = em.find(Product.class, 101L);
p.changePrice(new BigDecimal("249000.00"));
~~~

There is no manual UPDATE command. Can we conclude the change will not be saved?

**Hint:** No. If `p` is managed and transaction flush/commit succeeds, dirty checking can automatically generate an UPDATE.

### Exercise 2 — DTO vs. Managed Entity

An API receives:

~~~java
UpdateProductRequest request;
request.setPrice(new BigDecimal("249000.00"));
~~~

Why hasn't the database changed?

**Hint:** The request DTO is not a managed entity. You must find the managed entity and apply the change to persistent fields within a transaction.

### Exercise 3 — Modifying a `@Transient` Field

`p.setHighlightedInUi(true)` modifies the object in the JVM. Should we expect JPA to UPDATE the products table?

**Hint:** No. `@Transient` fields are not persisted to columns.

### Exercise 4 — Detached After Closing EntityManager

A method returns an entity after closing the context; in the controller, the application calls a setter on that entity. Is the change saved automatically?

**Hint:** No. The entity is detached, so a service transaction must load a managed entity or perform a controlled merge.

### Exercise 5 — Merge Returns a New Object

Code:

~~~java
em.merge(detached);
detached.changePrice(new BigDecimal("299000.00"));
~~~

What is the danger?

**Hint:** The post-merge change is still applied to the detached object, not the returned managed instance; use `Product managed = em.merge(detached)`.

### Exercise 6 — Collection Dirty Checking

`Order.items` has `mappedBy="order"`. When adding a new `OrderItem` to the collection, why must `item.order` be set?

**Hint:** The item side owns the FK. Collection dirty checking cannot automatically fix an un-updated owning side.

### Exercise 7 — UPDATE at Flush or Setter?

A service calls `changePrice()` three times with three different prices and then commits. Are there definitely three UPDATE statements?

**Hint:** No. The provider can synchronize the final state on flush; SQL depends on provider strategy and flush timing.

### Exercise 8 — Rollback and RAM Objects

After `em.flush()`, the transaction rolls back yet `p.getPrice()` still returns the new price. Is this a contradiction?

**Hint:** No. Rollback reverts database changes, not Java fields automatically.

### Exercise 9 — Bulk UPDATE

`executeUpdate()` updates the DB, but the managed `Product` still holds the old price. What should be done?

**Hint:** Understand that bulk bypasses per-entity state synchronization; consider flushing pending changes beforehand and clearing/refreshing afterward.

### Exercise 10 — Version Conflict

Two requests both load `Product#101` version 3; request A commits first, request B commits later with the old version. How does `@Version` help?

**Hint:** It can detect lost updates via version checking and require handling the conflict in a new transaction.

### Exercise 11 — Large Collection

What is the risk of a batch updating 200,000 entities in a single context?

**Hint:** Snapshots/managed entities consume memory and dirty-checking overhead; consider batching with controlled flush/clear or appropriate bulk queries.

### Exercise 12 — Callback Audit

Price changes from 199000 to 209000, then back to 199000 before flush. Can you rely on `@PreUpdate` definitely running to log two price-change events?

**Hint:** No. Callbacks are tied to UPDATE operations, not individual setters. For action history, design explicit auditing.

## 31. Reasoning Pattern for Code Reviews

When you see:

~~~java
managedEntity.changeSomething();
~~~

do not immediately ask "where is the UPDATE statement?". Break it into four questions:

1. **Managed entity:** is this instance actually tracked by a persistence context?
2. **Persistent attribute:** does the change affect a field/collection belonging to a writable mapping?
3. **Unit of work:** do the transaction and flush/commit complete successfully?
4. **Database correctness:** do SQL and constraints/locking allow the new state?

Only when all four layers are verified can you conclude whether the change will be persisted properly.

### Separating Responsibilities

| Layer | Primary Responsibility |
| --- | --- |
| Domain method | Enforce business rules, intentionally mutate object state |
| Persistence context | Manage identity and track persistent changes |
| JPA provider | Translate pending state into SQL and coordinate mapping/lifecycle |
| Transaction | Guarantee atomicity and commit/rollback operations |
| Database | Execute SQL, FK, UNIQUE, CHECK, isolation, locking, and committed state |

JPA's strength is allowing applications to **work with objects** within a unit of work without scattering SQL UPDATE statements throughout domain code. That is only safe when developers understand the boundaries between layers.

## Conclusion

**Tracking changes on managed entities (dirty checking)** is the mechanism a JPA provider uses to detect modified persistent state within a persistence context and synchronize that state to the database at the appropriate time. For managed entities, modifying fields via business methods is usually sufficient for the provider to perform an UPDATE at flush/commit within a valid transaction; no `EntityManager.update()` call is needed.

However, dirty checking **is not a mechanism that observes every Java object** and does not automatically solve transaction, concurrency, caching, or relationship ownership issues. Detached entities are no longer tracked; `merge()` returns a managed instance; bulk JPQL/native SQL can bypass existing managed entities' state; collections, embeddables, and bidirectional relationships require consistent mappings. `@Version` helps detect some write conflicts, while database FK/UNIQUE/CHECK constraints remain the true safeguard for data integrity.

When designing and debugging JPA code, always ask: **is the object managed, which fields are persistent, when is dirty state flushed, has the transaction committed, and what constraints does the database enforce?** Answering these questions accurately is the foundation for using dirty checking effectively, preventing data loss, and maintaining consistent entity lifecycles.
