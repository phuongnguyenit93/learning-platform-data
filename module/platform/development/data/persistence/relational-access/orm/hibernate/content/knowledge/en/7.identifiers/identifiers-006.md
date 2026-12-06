# Composite Keys Using `@EmbeddedId` or `@IdClass` in Hibernate

In relational databases, a **composite primary key** is a primary key formed from **two or more columns**. Hibernate/JPA lets you map this kind of key onto a Java entity using two standard approaches: `@EmbeddedId` and `@IdClass`.

For example, the `order_line` table stores products belonging to orders. An order can contain multiple products and a product can appear in multiple orders, yet each `(order_id, product_id)` pair should have only one row:

```sql
CREATE TABLE order_line (
    order_id   BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity   INTEGER NOT NULL,
    CONSTRAINT pk_order_line PRIMARY KEY (order_id, product_id)
);
```

Here, `order_id` alone does not uniquely identify a row; `product_id` alone is also insufficient. Only the **pair of values** identifies a record:

| `order_id` | `product_id` | `quantity` |
|---:|---:|---:|
| 1001 | 51 | 2 |
| 1001 | 52 | 1 |
| 1002 | 51 | 5 |

The table above allows `(1001, 51)` and `(1002, 51)` to coexist, while forbidding a duplicate `(1001, 51)`. Hibernate needs a consistent way to represent this key pair in order to find, track, update, and delete entities.

## 1. Why Does Hibernate Need an Accurate Composite Identifier?

Every entity managed in a Hibernate `Session` or JPA `EntityManager` has an **identifier** so the framework can distinguish records.

With a single key:

```java
@Entity
public class Product {
    @Id
    private Long id;
}
```

A `Product` object has a primary key such as `51L`. With a composite key, the identifier of `OrderLine` must hold both `orderId` and `productId`.

```mermaid
flowchart TD
    A["order_line table"] --> B["Primary key consists of order_id + product_id"]
    B --> C{"Choose JPA representation"}
    C --> D["@EmbeddedId"]
    C --> E["@IdClass"]
    D --> F["One id attribute containing two components"]
    E --> G["Two @Id attributes on the entity"]
    F --> H["EntityManager.find with key object"]
    G --> H
```

Both approaches can map to the **exact same SQL structure**. The primary difference lies in the Java object model, mapping declarations, and how key components are accessed in JPQL/HQL.

A composite key is a reasonable choice when the set of columns already carries stable identifying meaning—for example, a join table with extra attributes, data identified by `(country_code, local_number)`, or a multi-part business key enforced at the database level. However, composite keys also make foreign key relationships, URLs/APIs, and identifier changes more complex. When designing a new schema, also weigh the alternative of a **surrogate key** paired with a unique constraint on the business columns.

## 2. Both JPA Mapping Approaches Side by Side

| Aspect | `@EmbeddedId` | `@IdClass` |
|---|---|---|
| Identifier property in entity | One property holding the key object | Key components are direct `@Id` properties |
| Key class | Usually annotated with `@Embeddable` | Declared via `@IdClass(KeyClass.class)` |
| Access in Java | `line.getId().getOrderId()` | `line.getOrderId()` |
| Path in JPQL/HQL | `line.id.orderId` | `line.orderId` |
| Lookup via `EntityManager.find` | Pass an instance of the key class | Pass an instance of the key class |
| Database constraint | `PRIMARY KEY(order_id, product_id)` | Same |
| Suitable when | You want to group the identifier into a value object | You want ID components directly on the entity |
| Consistency requirement | Mapping inside `@Embeddable` | Property names and types in `IdClass` must match entity |

**Do not use `@EmbeddedId` and `@IdClass` simultaneously to define the same primary key in two competing ways.** Choose one model and apply it consistently within the persistence unit.

The examples below use `jakarta.persistence.*`, fitting modern Hibernate/JPA projects. Legacy JPA projects may use `javax.persistence.*`; never mix both namespaces in the same mapping set.

## 3. Approach 1: `@EmbeddedId` Groups Key Components into One Object

### 3.1. Declaring the Key Class with `@Embeddable`

Create `OrderLineId` to represent `(orderId, productId)`:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {

    private static final long serialVersionUID = 1L;

    @Column(name = "order_id", nullable = false)
    private Long orderId;

    @Column(name = "product_id", nullable = false)
    private Long productId;

    protected OrderLineId() {
        // JPA requires a no-arg constructor.
    }

    public OrderLineId(Long orderId, Long productId) {
        this.orderId = orderId;
        this.productId = productId;
    }

    public Long getOrderId() {
        return orderId;
    }

    public Long getProductId() {
        return productId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof OrderLineId)) {
            return false;
        }
        OrderLineId that = (OrderLineId) other;
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(productId, that.productId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, productId);
    }
}
```

Key points to understand:

- `@Embeddable` describes a value type that can be embedded into an entity mapping.
- `Serializable` is a standard requirement for traditional primary key classes in JPA.
- The no-arg constructor lets the provider instantiate the object when reading data. The all-components constructor lets the application construct the identifier.
- `equals()` and `hashCode()` must be based on the **identifying components**, with semantics matching how the database compares keys.
- `@Column` controls the column names used when key components are embedded in the entity's table.

The key class can offer getters and useful constructors, but **should not expose setters to arbitrarily mutate the identifier after the entity has been saved**. Identifiers should be treated as business-immutable.

### 3.2. Declaring the Entity Using `@EmbeddedId`

```java
import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_line")
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {
    }

    public OrderLine(OrderLineId id, int quantity) {
        this.id = id;
        this.quantity = quantity;
    }

    public OrderLineId getId() {
        return id;
    }

    public int getQuantity() {
        return quantity;
    }

    public void changeQuantity(int quantity) {
        this.quantity = quantity;
    }
}
```

In this entity, `@EmbeddedId` marks **a single key property** of type `OrderLineId`. Inside it are the two columns `order_id` and `product_id`. You do not add `@Id` to the individual fields inside `OrderLineId`.

Usage:

```java
OrderLineId id = new OrderLineId(1001L, 51L);
OrderLine line = new OrderLine(id, 2);

entityManager.persist(line);
```

Hibernate will use both ID components when executing the corresponding SQL:

```sql
INSERT INTO order_line (order_id, product_id, quantity)
VALUES (1001, 51, 2);
```

Exact SQL syntax, parameter binding, and column order depend on Hibernate/Dialect; the snippet above illustrates mapping intent.

### 3.3. Finding an Entity by Composite Key

```java
OrderLineId key = new OrderLineId(1001L, 51L);

OrderLine found = entityManager.find(OrderLine.class, key);

if (found != null) {
    System.out.println(found.getQuantity());
}
```

The second argument to `find` is **an `OrderLineId` object**, not a two-number array or a string like `"1001:51"`.

With Spring Data JPA:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderLineRepository
        extends JpaRepository<OrderLine, OrderLineId> {
}
```

The second generic parameter of `JpaRepository` is the ID type `OrderLineId`. Therefore:

```java
OrderLineId key = new OrderLineId(1001L, 51L);

Optional<OrderLine> line = orderLineRepository.findById(key);
boolean exists = orderLineRepository.existsById(key);
```

These repository examples assume Spring Data JPA is configured and entities are appropriately managed.

## 4. Approach 2: `@IdClass` Places ID Components Directly on the Entity

With `@IdClass`, the entity declares multiple `@Id` attributes. The external key class serves as the JPA identifier representation.

### 4.1. Declaring the `OrderLinePk` Class

```java
import java.io.Serializable;
import java.util.Objects;

public class OrderLinePk implements Serializable {

    private static final long serialVersionUID = 1L;

    private Long orderId;
    private Long productId;

    public OrderLinePk() {
    }

    public OrderLinePk(Long orderId, Long productId) {
        this.orderId = orderId;
        this.productId = productId;
    }

    public Long getOrderId() {
        return orderId;
    }

    public Long getProductId() {
        return productId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof OrderLinePk)) {
            return false;
        }
        OrderLinePk that = (OrderLinePk) other;
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(productId, that.productId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, productId);
    }
}
```

Unlike the key class in `@EmbeddedId`, `OrderLinePk` **does not need `@Embeddable`** for use with `@IdClass`.

### 4.2. Declaring the Entity with Multiple `@Id` Fields

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.IdClass;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_line")
@IdClass(OrderLinePk.class)
public class OrderLineIdClassEntity {

    @Id
    @Column(name = "order_id")
    private Long orderId;

    @Id
    @Column(name = "product_id")
    private Long productId;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLineIdClassEntity() {
    }

    public OrderLineIdClassEntity(
            Long orderId,
            Long productId,
            int quantity) {
        this.orderId = orderId;
        this.productId = productId;
        this.quantity = quantity;
    }

    public Long getOrderId() {
        return orderId;
    }

    public Long getProductId() {
        return productId;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

`OrderLine` using `@EmbeddedId` and `OrderLineIdClassEntity` using `@IdClass` are **two independent learning alternatives**; you would not normally map both onto the same table in one application.

### 4.3. Name and Type Matching Rules When Using `@IdClass`

A particularly important rule:

**Every key attribute in `IdClass` must match an `@Id` attribute in the entity by name and type.**

For this example:

| `OrderLinePk` | `OrderLineIdClassEntity` |
|---|---|
| `Long orderId` | `@Id Long orderId` |
| `Long productId` | `@Id Long productId` |

Common mistakes:

- `OrderLinePk` uses `orderID` while the entity uses `orderId`.
- One side uses `Long`, the other uses `String`.
- Forgetting to mark one of the key components with `@Id`.
- Missing a no-arg constructor or missing `equals/hashCode`.
- Declaring an extra ID component in `IdClass` that does not exist on the entity.

**When an entity places `@Id` on a `@ManyToOne` or `@OneToOne` association, a special rule applies:** the corresponding attribute type in `IdClass` is typically the **primary key type of the referenced entity**, rather than the entity type itself. Do not mechanically apply the "exact same type" rule of simple attributes to association cases; consult derived-identity mapping rules.

### 4.4. Finding an Entity with `@IdClass`

```java
OrderLinePk key = new OrderLinePk(1001L, 51L);

OrderLineIdClassEntity found =
        entityManager.find(OrderLineIdClassEntity.class, key);
```

Even though the entity has two direct `@Id` attributes, `find` still takes **a single `OrderLinePk` object**.

Spring Data JPA likewise declares the ID type:

```java
public interface OrderLineIdClassRepository
        extends JpaRepository<OrderLineIdClassEntity, OrderLinePk> {
}
```

## 5. Differences When Writing JPQL/HQL and Repositories

Both options share the same SQL key, yet their Java property paths differ.

**`@EmbeddedId`:**

```java
List<OrderLine> lines = entityManager.createQuery(
    "select l from OrderLine l " +
    "where l.id.orderId = :orderId",
    OrderLine.class
)
.setParameter("orderId", 1001L)
.getResultList();
```

**`@IdClass`:**

```java
List<OrderLineIdClassEntity> lines = entityManager.createQuery(
    "select l from OrderLineIdClassEntity l " +
    "where l.orderId = :orderId",
    OrderLineIdClassEntity.class
)
.setParameter("orderId", 1001L)
.getResultList();
```

Dots in JPQL reflect **Java object structure**, not SQL table structure.

With Spring Data JPA, derived queries can be declared following the property paths:

```java
// Repository for @EmbeddedId
List<OrderLine> findByIdOrderId(Long orderId);

// Repository for @IdClass
List<OrderLineIdClassEntity> findByOrderId(Long orderId);
```

These methods belong in their respective entity repositories, not in the same interface. When property names could become ambiguous, use `@Query` with explicit JPQL instead of relying on method-name parsing.

## 6. Parent Table Constraints: `@MapsId` for Keys That Are Both FK and PK

In real systems, `order_id` and `product_id` are often also **foreign keys** referencing `purchase_order` and `product`. The composite key of `order_line` is therefore an example of *derived identity*: the line item's identity depends on the identities of two parent entities.

The schema might look like:

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY
);

CREATE TABLE product (
    id BIGINT PRIMARY KEY
);

CREATE TABLE order_line (
    order_id   BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity   INTEGER NOT NULL,

    CONSTRAINT pk_order_line
        PRIMARY KEY (order_id, product_id),

    CONSTRAINT fk_order_line_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_order(id),

    CONSTRAINT fk_order_line_product
        FOREIGN KEY (product_id)
        REFERENCES product(id)
);
```

If `OrderLine` only holds `orderId` and `productId`, the application has to load parent objects manually when needed. Hibernate lets you declare `@ManyToOne` associations and synchronize them with the key components via `@MapsId`.

### 6.1. Two Parent Entities

Simplified example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    protected PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }
}

@Entity
@Table(name = "product")
public class Product {

    @Id
    private Long id;

    protected Product() {
    }

    public Long getId() {
        return id;
    }
}
```

In this example, the parent entities already have `Long` keys assigned before creating `OrderLine`. How parent keys are created or generated depends on application design; this illustration focuses on the child entity's associations and composite key.

### 6.2. Child Entity Using `@EmbeddedId` and Two `@MapsId`

Reusing `OrderLineId` from Section 3:

```java
import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.MapsId;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_line")
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    @MapsId("orderId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @MapsId("productId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {
    }

    public OrderLine(
            PurchaseOrder order,
            Product product,
            int quantity) {
        this.order = order;
        this.product = product;
        this.id = new OrderLineId(order.getId(), product.getId());
        this.quantity = quantity;
    }

    public OrderLineId getId() {
        return id;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    public Product getProduct() {
        return product;
    }
}
```

This is an **extended variant of the entity in Section 3**, replacing the `@EmbeddedId`-only version when parent association mappings are needed.

Annotation breakdown:

- `@EmbeddedId` holds the composite key consisting of `orderId` and `productId`.
- `@MapsId("orderId")` maps `PurchaseOrder`'s key onto the `orderId` component of `OrderLineId`.
- `@MapsId("productId")` maps `Product`'s key onto the `productId` component of `OrderLineId`.
- `@JoinColumn(name = ...)` specifies the foreign key column that also participates in the primary key.
- `FetchType.LAZY` expresses the intent to load parent entities only when needed; actual load timing depends on bytecode enhancement, proxies, and access context.

`@MapsId` helps Hibernate understand the relationship between key columns and parent entities. You do not need to map each key column as two independent writable attributes and manually add `insertable = false, updatable = false` everywhere, unless a special mapping requires it.

### 6.3. Creating a Line Item

Assuming `order` and `product` are already saved parent entities with valid IDs existing in the database:

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class, 1001L);

Product product = entityManager.find(
    Product.class, 51L);

OrderLine line = new OrderLine(order, product, 2);
entityManager.persist(line);
```

Because the constructor builds `OrderLineId` from both parent IDs, the composite key is consistently initialized as soon as the entity is instantiated.

If parent IDs are database-generated and not yet populated when constructing the child entity, the application must follow a valid persistence lifecycle so IDs exist or derived identity synchronization works properly per the provider. Never read `null` and treat it as a valid key component.

If you replace `order` or `product` after the child entity is persisted, the meaning of the primary key changes as well. Usually you should **delete the old row and create a new row** under proper transaction/constraint handling instead of altering the primary key of a managed entity.

### 6.4. Using `@IdClass` with Parent Associations

Another option is placing `@Id` on `@ManyToOne` associations alongside a matching `@IdClass`. In that case, the primary key class must declare the **primary key type of the parent entity** for the corresponding association property.

Conceptual example:

```java
@Entity
@IdClass(OrderLineRelationPk.class)
@Table(name = "order_line")
public class OrderLineRelation {

    @Id
    @ManyToOne
    @JoinColumn(name = "order_id")
    private PurchaseOrder order;

    @Id
    @ManyToOne
    @JoinColumn(name = "product_id")
    private Product product;

    // Other attributes...
}
```

The corresponding `OrderLineRelationPk` class needs **properties named `order` and `product`**, with the **key types** of the two parent entities (here `Long`), rather than `PurchaseOrder` and `Product`:

```java
public class OrderLineRelationPk implements java.io.Serializable {
    private Long order;
    private Long product;

    public OrderLineRelationPk() {
    }

    // Must implement equals/hashCode and useful methods.
}
```

This illustrates the `IdClass` rule for associations; the abbreviated key class is not fully implemented. If you want to model the identifier explicitly as a value object, `@EmbeddedId` with `@MapsId` is generally easier to follow when two foreign keys form the primary key.

## 7. Key Requirements for the Key Class

A properly functioning composite key depends heavily on the quality of its key class. Common JPA requirements include:

### 7.1. Instantiable and Serializable

The key class must fit JPA instantiation rules: an appropriate class type, a no-arg constructor with visibility required by the provider, and `Serializable` in traditional key class models. The examples above use a standard Java class, a no-arg constructor, and `implements Serializable` for broad compatibility.

Do not declare the key class as an anonymous class, inject service dependencies into its constructor, or leave it unable to be instantiated when Hibernate reads data.

### 7.2. Proper `equals()` and `hashCode()`

Consider two key objects:

```java
OrderLineId first = new OrderLineId(1001L, 51L);
OrderLineId second = new OrderLineId(1001L, 51L);
```

They are two distinct Java objects, yet represent **the same primary key**.

```java
System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
```

Without overriding `equals/hashCode`, the key class compares by object identity rather than column values. That breaks caches, collections, identity comparisons, repositories, and expected JPA behavior.

Rules:

- Compare **all** key components.
- Use the exact same set of fields in `equals` and `hashCode`.
- Ensure data types have comparison semantics matching the database.
- For numeric types with special forms (such as `BigDecimal`), watch out for differences between Java `equals` and database equality.
- Never include non-key fields like `quantity`, `updatedAt`, or association collections in the key class's `equals/hashCode`.

### 7.3. Do Not Mutate Keys While the Entity Is Managed

Once an entity is persisted, Hibernate uses the identifier to track the object's identity in the persistence context. The following behavior is dangerous:

```java
OrderLine line = entityManager.find(
    OrderLine.class, new OrderLineId(1001L, 51L));

// Avoid designs that allow modifying an already-persisted ID:
// line.getId().setProductId(52L);
```

Mutating the primary key of a managed entity is not a valid or stable way to "move" a row to a new identifier. It can corrupt identity map assumptions, queries, or collections. If the business truly must change `(order_id, product_id)`, treat it as an identity change: check constraints, remove the old record, and insert the new record as appropriate.

With `Set` or `Map`, if an object is used as a key and its `hashCode` changes while inside the collection, lookups and removals break. Thus, treat the key class as an **immutable value object in usage**, even though JPA requires it to be instantiable.

### 7.4. Never Contain Null Components When Persisting

SQL primary keys do not allow null components. Therefore:

```java
new OrderLineId(null, 51L) // Not a valid primary key for saving.
```

Ensure key data is valid before calling `persist`, and rely on database constraints to reject invalid entries reaching JDBC. In `@MapsId` models, verify the parent entity already has its key and required associations are set.

## 8. Column Names and `@AttributeOverride` for `@EmbeddedId`

An `@Embeddable` class may be reused or need different column names at a particular embedding site. JPA provides `@AttributeOverride` to override column mappings of embeddable components.

Suppose `OrderLineId` declares `orderId` and `productId`. On a legacy entity whose schema uses different column names:

```java
import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "legacy_order_line")
public class LegacyOrderLine {

    @EmbeddedId
    @AttributeOverrides({
        @AttributeOverride(
            name = "orderId",
            column = @Column(name = "ord_no")),
        @AttributeOverride(
            name = "productId",
            column = @Column(name = "prd_no"))
    })
    private OrderLineId id;

    protected LegacyOrderLine() {
    }
}
```

Then `OrderLineId.orderId` maps to `ord_no` and `OrderLineId.productId` maps to `prd_no` in `legacy_order_line`.

The name in `@AttributeOverride(name = "orderId")` is the **Java attribute name in the embeddable**, while `@Column(name = "ord_no")` is the **SQL column name**. If a *PhysicalNamingStrategy* is active, the final name still depends on that strategy and identifier quoting.

For associations declared inside an embeddable, JPA also provides `@AssociationOverride` to override join columns. Combining annotations must match the actual mapping structure; do not confuse overriding column names with changing business identity.

## 9. CRUD Operations and Lifecycle of Composite-Key Entities

### 9.1. Inserting a Record

```java
OrderLine line = new OrderLine(
    new OrderLineId(1001L, 51L),
    2
);

entityManager.persist(line);
```

In this minimal example, the application supplies the identifier itself. Hibernate does not need to generate a single `Long` ID for `OrderLine`. The corresponding SQL structure uses `PRIMARY KEY(order_id, product_id)` and both column values.

### 9.2. Reading a Record

```java
OrderLine found = entityManager.find(
    OrderLine.class,
    new OrderLineId(1001L, 51L)
);
```

If the entity is already managed in the persistence context under the same key, Hibernate can return the managed instance without necessarily re-querying. The composite key acts as **one logical identifier**, even though it spans multiple physical columns.

### 9.3. Updating Non-Key Attributes

```java
OrderLine line = entityManager.find(
    OrderLine.class,
    new OrderLineId(1001L, 51L)
);

if (line != null) {
    line.changeQuantity(4);
}
```

Inside an active transaction, Hibernate can synchronize the `quantity` change on flush/commit. The `order_id` and `product_id` columns stay unchanged.

### 9.4. Deleting a Record

```java
OrderLine line = entityManager.find(
    OrderLine.class,
    new OrderLineId(1001L, 51L)
);

if (line != null) {
    entityManager.remove(line);
}
```

Deletion SQL typically checks both identifying columns:

```sql
DELETE FROM order_line
WHERE order_id = ? AND product_id = ?;
```

Write/delete operations must run inside an appropriate transaction; in Spring Data JPA, starting and ending transactions is usually handled by the framework via `@Transactional` or repository configuration.

## 10. Choosing Between Composite Keys and Surrogate Keys

Composite keys reflect natural data and constraints, yet are not always optimal for every table.

### 10.1. Composite Key as Primary Key

```sql
CREATE TABLE order_line (
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INT NOT NULL,
    PRIMARY KEY (order_id, product_id)
);
```

Advantages:

- The database directly enforces uniqueness of the key pair.
- No extra surrogate ID column is needed solely to identify rows.
- Fits well when the key pair is stable and represents the data's true identity.

Trade-offs:

- Other tables referencing `order_line` must carry all columns of the composite foreign key.
- Entity and repository paths are somewhat more complex.
- If a key component changes under business rules, updating the identifier is difficult and risky.
- Indexes/foreign keys can be larger than single keys, depending on data types and DBMS.

### 10.2. Surrogate Key Plus Unique Constraint

```sql
CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INT NOT NULL,
    CONSTRAINT uq_order_line_order_product
        UNIQUE (order_id, product_id)
);
```

In Java you can use `@Id Long id`, while `(orderId, productId)` is protected by `UNIQUE`.

Advantages:

- A single key can be simpler for foreign references, APIs, and repositories.
- Changing business components does not necessarily alter the primary key.
- Metadata and history can be organized independently of the business key pair.

Trade-offs:

- Requires managing an extra identifier column and a separate unique constraint.
- Never omit `UNIQUE(order_id, product_id)` if business rules require each pair to be unique.
- Application code must distinguish the surrogate ID from the business value pair.

**Hibernate's `@NaturalId` is not equivalent to `@Id` or an SQL primary key.** If using a natural ID to look up by business fields, you still need a proper primary key and corresponding data constraints.

## 11. Common Configuration Errors

| Symptom | Likely Cause | Approach |
|---|---|---|
| Hibernate/JPA reports wrong identifier class | Passing `Long` instead of `OrderLineId`/`OrderLinePk` | `find` and repositories must use the exact composite key type |
| `IdClass` mapping error | Field names/types do not match entity, missing `@Id` | Cross-check each ID attribute across both classes |
| Two keys have identical values yet `equals()` returns `false` | Key class lacks value-based equality | Override `equals/hashCode` using all key components |
| DB reports duplicate key | `(order_id, product_id)` pair already exists | Check data/business rules; apply constraints and duplicate handling |
| DB reports cannot insert null into PK column | A key component or parent ID is null | Set full ID and associations before saving |
| Repeated column mapping error | Same FK/PK column mapped as multiple independent writable attributes | Review `@MapsId` or adjust mapping writability |
| JPQL query reports property not found | Writing `l.orderId` with `@EmbeddedId` or `l.id.orderId` with `@IdClass` | Use the Java path matching the model |
| Lazy proxy and `equals/hashCode` trigger extra queries | Entity equality relies on associations/collections | Decouple key class equality from the object graph |
| Modifying an ID component fails on flush | Mutated identifier of a managed entity | Keep IDs stable; model changes via delete/create |
| SQL key is valid yet API reads wrong data | API layer concatenates/parses two key parts inconsistently | Use DTOs and explicit key serialization/deserialization rules |

When diagnosing, distinguish two error categories:

1. **Metadata/mapping errors**: Hibernate fails to initialize the persistence unit because the key class or annotations are invalid.
2. **Data/constraint errors**: the mapping boots, yet SQL operations are rejected by the database due to duplicates, nulls, foreign keys, or schema rules.

Never "fix" a mapping error by dropping the primary key in the database, as that destroys the guarantee of record identity.

## 12. Less Obvious Details to Keep in Mind

### 12.1. `@GeneratedValue` and Composite Keys

`@GeneratedValue` is normally used with single keys, such as `@Id @GeneratedValue Long id`. With application-supplied composite keys, key components usually come from business data or parent entity keys.

Partial generation of composite identifiers may be supported by Hibernate in specialized configurations, yet **do not assume it is portable JPA mapping across providers**. For keys formed from foreign keys, `@MapsId`/derived identity expresses the relationship more clearly.

### 12.2. `@EmbeddedId` Is Not a Separate Entity

`OrderLineId` is an embedded value object; it has no separate table and no independent entity lifecycle. Do not call `entityManager.persist(new OrderLineId(...))` to save a key: you must persist the owning entity, such as `OrderLine`.

### 12.3. Composite Key Column Order Still Matters in SQL

Regarding **uniqueness**, `(order_id, product_id)` comprises the same two components regardless of order. However, with multi-column B-tree indexes, **column order in the index can affect query optimization**.

For example, a query frequently filtering by `order_id`:

```sql
SELECT *
FROM order_line
WHERE order_id = 1001;
```

An index on `(order_id, product_id)` is generally better suited to support predicates on its leading column than an index with the reverse column order across many DBMSs. Still, check execution plans and how your DBMS uses indexes. Hibernate maps the identifier; index tuning is an additional schema design responsibility.

### 12.4. Composite Identifiers in APIs

An endpoint such as:

```text
GET /orders/1001/lines/51
```

can communicate both key components more clearly than a concatenated string:

```text
GET /order-lines/1001-51
```

If using a concatenated string anyway, define escaping, splitting, validation, and handling for components containing the delimiter. API-layer DTOs can expose the key as two fields `orderId` and `productId`, while the persistence layer uses `OrderLineId`.

Do not expose the raw serialization of an `@Embeddable` object directly as an API contract without defining stable formatting rules.

## 13. Practice Exercise: Designing a Composite Key for Attendance Data

Suppose the `attendance` table has three columns:

```sql
CREATE TABLE attendance (
    student_id BIGINT NOT NULL,
    lesson_id BIGINT NOT NULL,
    attended BOOLEAN NOT NULL,
    PRIMARY KEY (student_id, lesson_id)
);
```

Requirements:

- Each student has at most one attendance record per lesson.
- A student can attend many lessons.
- A lesson can have many students.
- The `attended` column can be updated without changing the key.

### 13.1. Solution with `@EmbeddedId`

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class AttendanceId implements Serializable {
    private Long studentId;
    private Long lessonId;

    protected AttendanceId() {
    }

    public AttendanceId(Long studentId, Long lessonId) {
        this.studentId = studentId;
        this.lessonId = lessonId;
    }

    public Long getStudentId() {
        return studentId;
    }

    public Long getLessonId() {
        return lessonId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof AttendanceId)) return false;
        AttendanceId that = (AttendanceId) other;
        return Objects.equals(studentId, that.studentId)
            && Objects.equals(lessonId, that.lessonId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(studentId, lessonId);
    }
}

@Entity
@Table(name = "attendance")
public class Attendance {

    @EmbeddedId
    private AttendanceId id;

    @Column(name = "attended", nullable = false)
    private boolean attended;

    protected Attendance() {
    }

    public Attendance(AttendanceId id, boolean attended) {
        this.id = id;
        this.attended = attended;
    }

    public void markAttended() {
        this.attended = true;
    }
}
```

Under default field-access settings without a naming strategy, `studentId` and `lessonId` might resolve to column names that do not match `student_id` and `lesson_id` in the DDL. **Map column names explicitly** with `@Column(name = "student_id")` and `@Column(name = "lesson_id")` inside `AttendanceId`, or configure a physical naming strategy translating camelCase to snake_case. This exercise assumes such a naming strategy is active.

### 13.2. Solution with `@IdClass`

```java
@Entity
@Table(name = "attendance")
@IdClass(AttendancePk.class)
public class AttendanceIdClassEntity {

    @Id
    @Column(name = "student_id")
    private Long studentId;

    @Id
    @Column(name = "lesson_id")
    private Long lessonId;

    @Column(name = "attended", nullable = false)
    private boolean attended;

    protected AttendanceIdClassEntity() {
    }
}
```

With this approach, `AttendancePk` must implement `Serializable`, have a no-arg constructor, `equals/hashCode`, and two fields `Long studentId` and `Long lessonId` matching by name and type. The entity class above is an alternative to `Attendance` and does not need to exist alongside it.

### 13.3. Review Questions

1. Why would using `student_id` alone as the primary key violate the problem requirements?
2. With `@EmbeddedId`, should JPQL filtering by student write `a.studentId` or `a.id.studentId`?
3. With `@IdClass`, should `AttendancePk` or `Long` be passed to `EntityManager.find`?
4. If moving an existing record's `lesson_id` from 15 to 16, should you edit the ID component directly on the managed entity?
5. When should you replace the composite key with a new `id` column plus `UNIQUE(student_id, lesson_id)`?

**Suggested Answers:**

1. One student attends multiple lessons, so a single `student_id` can appear many times and is not unique.
2. `a.id.studentId`, because `studentId` belongs to the embeddable key inside `id`.
3. An `AttendancePk` object containing both key values.
4. No. Changing the identifier alters identity; handle it via delete/create rules or design a surrogate key if "moving lessons" occurs frequently.
5. When other tables need a stable single identifier to reference, or when business columns may change while still keeping a unique constraint to prevent duplicates.

## 14. Design Decision Summary

**Choose `@EmbeddedId`** when you want to treat the composite key as a dedicated value object, convenient to pass across services/repositories and consistent with grouping key components under one `id` attribute. When the key includes foreign keys to parent entities, consider `@MapsId` to keep associations synchronized with identifier components.

**Choose `@IdClass`** when you want each ID component as a direct property on the entity and flat Java/JPQL paths. In return, strictly maintain name and type alignment between `IdClass` and the entity's `@Id` attributes.

With either approach, **the database must still declare the primary key across all identifying columns**, the key class needs proper equality, key components must be populated and kept stable, and identity-changing edits must be handled at the business level rather than mutating a managed entity's ID directly.

Think of a composite key as **one logical identifier with multiple physical components**: Hibernate can represent it via `@EmbeddedId` or `@IdClass`, while uniqueness, stability, and referential constraints must be designed consistently from Java all the way to the database.
