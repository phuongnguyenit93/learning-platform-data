# Designing equals and hashCode for Key Classes

In JPA, an entity can use a **composite primary key** spanning multiple columns, such as the pair `(tenant_id, order_no)`: order number `PO-001` may repeat across different tenants, but **the pair of tenant and order number** must be unique. When mapping a composite key with `@EmbeddedId` or `@IdClass`, the key class does more than hold fields. It must define **`equals(Object)` and `hashCode()` matching the semantics of identity**.

These two methods tell Java and consumers of the key when two key values refer to **the same identity**. Incorrect design can cause `HashMap` to fail lookups, `HashSet` to hold logical duplicates, or entity management behavior to become unpredictable.

This lesson in the **Composite Keys** section of *Data Persistence Relational Access ORM JPA* covers the Java contract, the two standard JPA composite-key styles, runnable examples, choosing equality components, key immutability, and common pitfalls.

## 1. What Is a Composite Key, and Why Must It Be Comparable?

Suppose a SaaS sales application has this table:

```sql
CREATE TABLE purchase_order (
    tenant_id   VARCHAR(40) NOT NULL,
    order_no    VARCHAR(50) NOT NULL,
    description VARCHAR(255) NOT NULL,
    PRIMARY KEY (tenant_id, order_no)
);
```

Sample data:

| tenant_id | order_no | description |
|---|---|---|
| `tenant-a` | `PO-001` | Order 1 of A |
| `tenant-b` | `PO-001` | Order 1 of B |
| `tenant-a` | `PO-002` | Order 2 of A |

Here `order_no` alone cannot uniquely identify a row; **both columns** are required. In Java, we represent this identifier as:

```java
OrderId first = new OrderId("tenant-a", "PO-001");
OrderId second = new OrderId("tenant-a", "PO-001");
OrderId third = new OrderId("tenant-b", "PO-001");
```

Three `new` expressions create three distinct **object instances**, yet `first` and `second` represent **the same logical key**. Desired results:

```text
first.equals(second) == true
first.hashCode() == second.hashCode()

first.equals(third) == false
```

If you rely solely on inherited `Object.equals()`, separately instantiated objects are not equal because default equality checks memory identity. That is wrong for a **value-based key class** (*value object*).

### Entity Identity vs. Key Value

Distinguish two concepts:

- **JPA key:** the tuple of column values identifying a record, such as `("tenant-a", "PO-001")`.
- **Java object:** a reference to an instance, such as a managed or detached `PurchaseOrder` entity.

Inside a persistence context, JPA manages an entity by its identifying key. The composite key class must express that identity value accurately so the provider and application code use it consistently. This does not mean every entity must automatically share the exact same `equals/hashCode` implementation as its key class; **entity** equality also involves proxies, lifecycles, and generated keys.

## 2. The equals() and hashCode() Contract in Java

Both methods are declared on `java.lang.Object`. When overriding them for a key class, adhere to these rules.

### 2.1. The equals() Contract

For non-`null` comparable references:

1. **Reflexive:** `x.equals(x)` is `true`.
2. **Symmetric:** `x.equals(y)` must return the same result as `y.equals(x)`.
3. **Transitive:** if `x.equals(y)` and `y.equals(z)`, then `x.equals(z)`.
4. **Consistent:** as long as compared components do not change, repeated calls return the same result.
5. **Non-null:** `x.equals(null)` returns `false`.

For `OrderId`, natural equality is:

```text
tenantId is equal AND orderNo is equal
```

Do not compare only `orderNo`, because `PO-001` can exist in multiple tenants.

### 2.2. The hashCode() Contract

The most essential rule:

> If `a.equals(b)` is `true`, then `a.hashCode() == b.hashCode()`.

The converse is **not required**: two unequal keys may still produce the same hash code (*hash collision*). `hashCode()` is not a unique ID and cannot replace a database primary key.

While the components participating in equality do not change, `hashCode()` must return a consistent value within a Java execution. There is no requirement for hash codes to match across program runs, JDKs, or different databases.

Important consequence for collections:

```java
Map<OrderId, String> cache = new HashMap<>();

cache.put(new OrderId("tenant-a", "PO-001"), "accepted");

String value = cache.get(new OrderId("tenant-a", "PO-001"));
// Expects "accepted" even though this is a new object instance.
```

If `equals` returns `true` while `hashCode` differs, `HashMap` may search a different bucket and fail to retrieve the value. If a key is mutated after insertion into `HashMap`, lookups can likewise fail even when both methods were written properly.

## 3. JPA Requirements for Composite Primary Key Classes

Jakarta Persistence supports two common approaches:

- **`@EmbeddedId`:** define an `@Embeddable` key class, then declare one `@EmbeddedId` field in the entity.
- **`@IdClass`:** define a separate key class, annotate the entity with `@IdClass(KeyType.class)`, and mark each key attribute with `@Id`.

For traditional JPA composite primary key classes, ensure:

| Requirement | Purpose |
|---|---|
| Public key class and public/protected no-arg constructor | Allows the provider to instantiate and hydrate key values |
| Serializable, typically declared `implements Serializable` | Meets contract requirements and supports passing keys across boundaries/caches |
| Defines `equals` and `hashCode` | Compares by key components rather than object identity |
| Key component types match entity mappings | Enables accurate provider reads, writes, and ID lookups |
| Key components cover the full DB primary key | Keeps Java and database identity consistent |
| Key values do not change after entity persist | Prevents mutating entity identity and key hashes |

The examples use **Jakarta Persistence 3.1**, package `jakarta.persistence.*`, Java 17, and simple string keys. Older documentation or projects on JPA 2.x may use the legacy `javax.persistence.*` package.

### Can a Java Record Completely Replace Key Classes?

Do not assume so unconditionally. A `record` is a very convenient value type for value equality, but in JPA 3.1 and across providers, portable primary key classes still require class structures and constructors compatible with JPA rules. Newer JPA/provider versions may support additional mapping forms, which must be verified against your actual runtime versions. To illustrate the broadly compatible standard, this lesson uses a **regular class**.

## 4. `@EmbeddedId` Example: Building the OrderId Key Class

Here is the core example: **a key class containing `tenantId` and `orderNo`**, matching the two primary key columns of `purchase_order`.

File `src/main/java/demo/OrderId.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderId implements Serializable {

    private static final long serialVersionUID = 1L;

    @Column(name = "tenant_id", nullable = false, length = 40)
    private String tenantId;

    @Column(name = "order_no", nullable = false, length = 50)
    private String orderNo;

    protected OrderId() {
        // No-arg constructor for JPA.
    }

    public OrderId(String tenantId, String orderNo) {
        this.tenantId = requireValue(tenantId, "tenantId");
        this.orderNo = requireValue(orderNo, "orderNo");
    }

    private static String requireValue(String value, String name) {
        Objects.requireNonNull(value, name);
        if (value.isBlank()) {
            throw new IllegalArgumentException(name + " must not be blank");
        }
        return value;
    }

    public String getTenantId() {
        return tenantId;
    }

    public String getOrderNo() {
        return orderNo;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof OrderId that)) {
            return false;
        }
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(orderNo, that.orderNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderNo);
    }

    @Override
    public String toString() {
        return tenantId + "/" + orderNo;
    }
}
```

### Why Implement It This Way?

**`@Embeddable`:** indicates the class is an embedded value type on an entity; when used with `@EmbeddedId`, its fields serve as the composite key.

**`Serializable`:** satisfies the standard requirement for JPA composite keys and is helpful whenever keys pass through serialization mechanisms. A fixed `serialVersionUID` serves Java serialization only and **never participates in equals/hashCode**.

**No-arg constructor:** the provider needs to re-instantiate the object when loading data. This public/protected constructor does not assign IDs; it is meant for hydration, while the full constructor is used by business code.

**Full constructor:** requires both components to be supplied upon creating a key in the application. Because this is a key, no public setters are exposed, preventing mutation after the key is in use.

**`equals`:** compares **both components**, using only fields that belong to the primary key. The entity's `description` field does not live in the key class and must never enter key comparison.

**`hashCode`:** uses the exact same fields as `equals`. `Objects.hash` is convenient for examples; under extreme workloads, manual multiplication by 31 can reduce minor allocation overhead, though correctness of the contract matters far more than micro-optimization.

**`toString`:** for logging/debugging only; it does not determine identity and should not be used as an official API key serialization format unless a format is explicitly specified.

### Alternative Structure for hashCode

The following implementation is equally valid:

```java
@Override
public int hashCode() {
    int result = Objects.hashCode(tenantId);
    result = 31 * result + Objects.hashCode(orderNo);
    return result;
}
```

The two approaches do not have to return the exact same integer; they simply must uphold that equal keys produce equal hashes.

## 5. Using OrderId in the PurchaseOrder Entity

File `src/main/java/demo/PurchaseOrder.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

import java.util.Objects;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @EmbeddedId
    private OrderId id;

    @Column(name = "description", nullable = false, length = 255)
    private String description;

    protected PurchaseOrder() {
        // No-arg constructor for JPA.
    }

    public PurchaseOrder(OrderId id, String description) {
        this.id = Objects.requireNonNull(id, "id");
        this.description = Objects.requireNonNull(
                description, "description");
    }

    public OrderId getId() {
        return id;
    }

    public String getDescription() {
        return description;
    }

    public void rename(String newDescription) {
        this.description = Objects.requireNonNull(
                newDescription, "newDescription");
    }
}
```

In the entity, we only have **a single `id` field of type `OrderId`**. JPA maps `id.tenantId` and `id.orderNo` to the columns `tenant_id` and `order_no`.

```mermaid
flowchart LR
    A["PurchaseOrder"] --> B["OrderId id"]
    B --> C["tenantId → tenant_id"]
    B --> D["orderNo → order_no"]
    A --> E["description → description"]
    C --> F["PRIMARY KEY (tenant_id, order_no)"]
    D --> F
```

Creating and finding the entity:

```java
OrderId id = new OrderId("tenant-a", "PO-001");
PurchaseOrder order = new PurchaseOrder(id, "First order");

em.getTransaction().begin();
em.persist(order);
em.getTransaction().commit();

PurchaseOrder loaded = em.find(
        PurchaseOrder.class,
        new OrderId("tenant-a", "PO-001")
);
```

A new `OrderId` instance with **the same two values** still expresses the exact identity needed to find the entity.

JPQL navigates into the embeddable:

```java
List<PurchaseOrder> orders = em.createQuery(
        """
        SELECT o
        FROM PurchaseOrder o
        WHERE o.id.tenantId = :tenantId
        ORDER BY o.id.orderNo
        """,
        PurchaseOrder.class
    )
    .setParameter("tenantId", "tenant-a")
    .getResultList();
```

Thanks to `@EmbeddedId`, the key is a clearly structured element of the domain model: `o.id.tenantId` and `o.id.orderNo`.

## 6. Testing the equals/hashCode Contract with a Simple Example

Before involving a database, we can demonstrate that both methods behave consistently using Java collections:

```java
package demo;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public class EqualityDemo {
    public static void main(String[] args) {
        OrderId a = new OrderId("tenant-a", "PO-001");
        OrderId b = new OrderId("tenant-a", "PO-001");
        OrderId c = new OrderId("tenant-b", "PO-001");

        System.out.println(a == b);                // false
        System.out.println(a.equals(b));            // true
        System.out.println(a.hashCode()
                == b.hashCode());                   // true
        System.out.println(a.equals(c));            // false

        Set<OrderId> ids = new HashSet<>();
        ids.add(a);
        ids.add(b);
        ids.add(c);
        System.out.println(ids.size());             // 2

        Map<OrderId, String> descriptions = new HashMap<>();
        descriptions.put(a, "First order");
        System.out.println(descriptions.get(b));    // First order
    }
}
```

Observations:

- `a == b` returns `false` because the two objects have distinct references.
- `a.equals(b)` returns `true` because both key components are equal.
- `HashSet` holds only two logical key values, not three.
- `HashMap` retrieves the value using a new yet equivalent key instance.

This example verifies the **Java contract of the key**, not that every DB operation works properly. In a real application, JPA mappings, schema PKs, transactions, and data must also remain consistent.

## 7. Minimal JPA Configuration to Persist and Read Using a Composite Key

To visualize the full flow, we can use Java SE, Hibernate ORM 6.x, H2, and Jakarta Persistence 3.1. Place `persistence.xml` at `src/main/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
                 https://jakarta.ee/xml/ns/persistence
                 https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
             version="3.1">

    <persistence-unit name="orderPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.PurchaseOrder</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:ordersdb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

Required dependencies include `jakarta.persistence:jakarta.persistence-api:3.1.0`, a compatible Hibernate ORM 6.x version, and `com.h2database:h2`. Depending on provider packaging, the API jar may be pulled transitively, though listing it explicitly distinguishes **specification**, **provider**, and **DB driver**.

`drop-and-create` is intended solely for learning examples because **it can wipe data**. In real environments, use explicit migrations and primary key constraints in the DB.

File `src/main/java/demo/Main.java`:

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class Main {
    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("orderPU");

        try {
            EntityManager em = emf.createEntityManager();

            try {
                EntityTransaction tx = em.getTransaction();
                try {
                    tx.begin();

                    OrderId id = new OrderId("tenant-a", "PO-001");
                    em.persist(new PurchaseOrder(id, "First order"));

                    tx.commit();
                } catch (RuntimeException ex) {
                    if (tx.isActive()) {
                        tx.rollback();
                    }
                    throw ex;
                }

                em.clear();

                PurchaseOrder found = em.find(
                        PurchaseOrder.class,
                        new OrderId("tenant-a", "PO-001")
                );

                System.out.println(
                        found == null ? "Not found"
                                      : found.getDescription());
            } finally {
                em.close();
            }
        } finally {
            emf.close();
        }
    }
}
```

The code creates the key before persisting, commits, and then uses **another equal key instance** to look up the record. `em.clear()` evicts managed entities from the current persistence context so the subsequent read runs after clearing the context. Providers may use other caching tiers, so `clear()` alone does not guarantee every lookup hits the physical database.

Note: correctly written `equals/hashCode` is necessary for the key class, yet the database still needs **PRIMARY KEY (tenant_id, order_no)** to prevent duplicate rows. JPA does not replace database-level uniqueness enforcement.

## 8. Second Approach: Designing Keys for @IdClass

With `@IdClass`, key components sit directly on the entity; the key class mirrors those same fields.

### 8.1. The ShipmentKey Class

File `ShipmentKey.java`:

```java
package demo;

import java.io.Serializable;
import java.util.Objects;

public class ShipmentKey implements Serializable {

    private static final long serialVersionUID = 1L;

    private String warehouseCode;
    private String shipmentNo;

    public ShipmentKey() {
        // Public no-arg constructor.
    }

    public ShipmentKey(String warehouseCode, String shipmentNo) {
        this.warehouseCode = Objects.requireNonNull(warehouseCode);
        this.shipmentNo = Objects.requireNonNull(shipmentNo);
    }

    public String getWarehouseCode() {
        return warehouseCode;
    }

    public String getShipmentNo() {
        return shipmentNo;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ShipmentKey that)) return false;
        return Objects.equals(warehouseCode, that.warehouseCode)
            && Objects.equals(shipmentNo, that.shipmentNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(warehouseCode, shipmentNo);
    }
}
```

Unlike `OrderId`, `ShipmentKey` **does not need `@Embeddable`**. JPA associates this class through the `@IdClass` annotation on the entity.

### 8.2. The Shipment Entity

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.IdClass;
import jakarta.persistence.Table;

@Entity
@Table(name = "shipment")
@IdClass(ShipmentKey.class)
public class Shipment {

    @Id
    @Column(name = "warehouse_code", length = 40)
    private String warehouseCode;

    @Id
    @Column(name = "shipment_no", length = 50)
    private String shipmentNo;

    @Column(name = "destination")
    private String destination;

    protected Shipment() {}

    public Shipment(
            String warehouseCode,
            String shipmentNo,
            String destination) {
        this.warehouseCode = warehouseCode;
        this.shipmentNo = shipmentNo;
        this.destination = destination;
    }
}
```

Mapping condition for `@IdClass`: **the names and types of key components in `ShipmentKey` must match the `@Id` attributes on `Shipment`**. In the example above, both classes have `warehouseCode : String` and `shipmentNo : String`. SQL column names (`warehouse_code`, `shipment_no`) can differ from Java field names as long as the mapping is declared properly.

Reading via key object:

```java
Shipment shipment = em.find(
        Shipment.class,
        new ShipmentKey("WH-HCM", "SHIP-001")
);
```

JPQL with `@IdClass` typically accesses attributes directly:

```java
List<Shipment> shipments = em.createQuery(
        """
        SELECT s
        FROM Shipment s
        WHERE s.warehouseCode = :warehouse
        """,
        Shipment.class
    )
    .setParameter("warehouse", "WH-HCM")
    .getResultList();
```

### 8.3. Comparing the Two Mapping Approaches

| Criterion | `@EmbeddedId` | `@IdClass` |
|---|---|---|
| Fields on entity | One `id` field of the key type | Multiple `@Id` fields directly |
| Key class metadata | `@Embeddable` | Plain key class linked via `@IdClass` |
| JPQL component access | `o.id.tenantId` | `s.warehouseCode` |
| Key passed to `find` | Instance of embedded key | Instance of ID class |
| `equals/hashCode` in key | Required | Required |
| Encapsulating identity as a value object | Natural | Key class exists, though entity fields remain separate |

Both approaches require **value equality across key components**, so writing `equals/hashCode` is fundamentally identical in both.

## 9. Why Must Keys Be Treated as Immutable?

Faulty example: a key exposes a setter that modifies `orderNo` after insertion into a `HashSet`.

```java
Set<OrderId> keys = new HashSet<>();

OrderId id = new OrderId("tenant-a", "PO-001");
keys.add(id);

// If a setter existed and ran:
// id.setOrderNo("PO-999");
//
// The hash of id can change while HashSet
// still keeps the object in the bucket for the old hash.
```

The issue extends beyond Java collections. Once JPA manages an entity by its primary key, mutating an ID component can desynchronize the persistence context from the DB key. **Changing a primary key after persist is not a standard entity update operation supported by JPA.**

Design measures:

1. Pass all key values via constructor or factory when creating the entity.
2. Keep key fields `private` and do not expose business setters.
3. Do not add setters to an embedded key merely to support key updates.
4. If a user-facing "order code" needs to change, consider a stable technical primary key and move the business code to a column with a unique constraint.
5. Never use mutable data such as `List`, `Map`, associated entities, or stateful objects as equality components of a key.

In the examples, fields are not declared `final` to fit JPA's no-arg constructor and field-access model. **Immutability here is a usage and API design discipline**, not a promise that Java reflection or the provider never writes fields when hydrating data.

## 10. Compare Only Components That Truly Belong to the Primary Key

A common mistake is adding non-key attributes to `equals/hashCode`:

```java
// Wrong if the primary key model only contains tenantId + orderNo:
@Override
public boolean equals(Object other) {
    if (!(other instanceof OrderId that)) return false;
    return Objects.equals(tenantId, that.tenantId)
        && Objects.equals(orderNo, that.orderNo)
        && Objects.equals(displayLabel, that.displayLabel);
}
```

Suppose `displayLabel` is merely a mutable display label. Two keys representing the same DB PK but with different labels become **unequal in Java**. This creates a mismatch between application identity and database identity.

Field selection rules:

- Include **all** identifying components mapped to the primary key.
- Never omit `tenantId` simply because `orderNo` happened to be unique in test data.
- Never include description, status, updated timestamp, version, or entity relationships in key comparisons.
- `equals` and `hashCode` must use **the exact same set of components** consistently.

`@Version` belongs on the entity for optimistic locking; it is **not** a key component and must not participate in `OrderId.equals/hashCode`.

## 11. Aligning Comparisons with Data Types and Database Semantics

The Java contract is necessary, but for JPA you must also ensure comparisons **match the primary key columns in the DB**.

### 11.1. String: Casing and Collation

Java compares strings with `String.equals`, which is case-sensitive:

```java
"ABC".equals("abc") // false
```

A database or collation, however, may consider those two strings equivalent when enforcing a unique constraint. If Java treats two keys as distinct while the DB treats them as the same primary key, data and retrieval behavior can conflict.

Define a **stable canonicalization rule** if the business permits, such as keeping tenant codes lowercase and order numbers uppercase:

```java
private static String normalizeTenant(String value) {
    Objects.requireNonNull(value, "tenant");
    String normalized = value.strip().toLowerCase(Locale.ROOT);
    if (normalized.isEmpty()) {
        throw new IllegalArgumentException("tenant is required");
    }
    return normalized;
}
```

If using such normalization, apply it consistently when **creating data, querying by key, and reading legacy data**, paired with matching DB constraints, collation, or check constraints. Do not arbitrarily fold case for a code whose business specification treats `ABC` and `abc` as distinct.

### 11.2. BigDecimal: equals Differs from compareTo

```java
new BigDecimal("10.0").equals(new BigDecimal("10.00"))
// false: different scale.

new BigDecimal("10.0").compareTo(new BigDecimal("10.00"))
// 0: same numeric value.
```

A `DECIMAL` database column may treat them as the same numeric value. If a decimal must appear in a key, enforce a **canonicalization rule** (such as fixed scale) matching the column type and data design. Do not override `equals` using `compareTo() == 0` while leaving `hashCode` delegating to `BigDecimal.hashCode()`, as two equal objects could then produce different hashes.

Whenever possible, pick key components of type `String`, integer, or `UUID` with clear equality rules instead of decimal numbers having multiple representations.

### 11.3. Dates, Times, and Precision

If a key component is a timestamp, mind timezones, microsecond/nanosecond precision, and how the DB stores and reads values. Java `Instant` may retain finer precision than a SQL column. An ID compared before saving could differ from the ID read back if the DB truncates or rounds.

It is best to avoid volatile timestamps or display-format-dependent data in primary keys. If unavoidable, define consistent SQL precision/types and canonicalization.

### 11.4. Arrays or byte[] in Keys

`Objects.equals(byte[], byte[])` compares **array references** rather than contents. If a key contains an array, use `Arrays.equals` and `Arrays.hashCode` respectively, and perform defensive copying so the array cannot be mutated after serving as a key.

Java example for the method pair:

```java
return Arrays.equals(this.digest, that.digest);

// And:
return Arrays.hashCode(digest);
```

Even then, not every arbitrary field type is a portable primary key component in JPA. Evaluate mapping compatibility before selecting complex types.

## 12. When to Use instanceof vs. getClass()?

In the `OrderId.equals` example, we used:

```java
if (!(other instanceof OrderId that)) return false;
```

For **value-object key classes without business inheritance hierarchies**, this is readable and appropriate. If a key class is subclassed and subclasses add equality components, careless use of `instanceof` can violate symmetry or transitivity.

An alternative is checking exact class equality:

```java
if (other == null || getClass() != other.getClass()) {
    return false;
}
OrderId that = (OrderId) other;
```

For **PK classes**, avoid complex inheritance hierarchies altogether; a PK class is a fixed set of identifying values. Whether using `instanceof` or `getClass()`, apply it consistently and preserve the symmetry contract.

Note: the debate around `getClass()` and Hibernate proxies applies to **entities**, which is a separate issue. Do not blindly copy an entity `equals/hashCode` template into a key class, or vice versa, without considering the actual object model.

## 13. Common Implementation Mistakes

### Mistake 1: Overriding equals but Forgetting hashCode

```java
@Override
public boolean equals(Object other) {
    if (!(other instanceof OrderId that)) return false;
    return Objects.equals(tenantId, that.tenantId)
        && Objects.equals(orderNo, that.orderNo);
}
// Missing hashCode()!
```

Two distinct instances can have `equals == true` while still using identity-based `Object.hashCode()`, breaking the hash contract. **Always implement both**.

### Mistake 2: Hashing Only Part of the Key

```java
@Override
public int hashCode() {
    return Objects.hash(orderNo); // Omits tenantId.
}
```

Using only one component does not technically **violate** the contract if equal keys still share the same hash, but it increases collisions when multiple tenants reuse the same order number and degrades collection efficiency. Good design hashes **all** key components.

### Mistake 3: Comparing Only Part of the Key in equals

```java
@Override
public boolean equals(Object other) {
    if (!(other instanceof OrderId that)) return false;
    return Objects.equals(orderNo, that.orderNo);
}
```

This is an **identity** bug: `("tenant-a", "PO-001")` is treated as equal to `("tenant-b", "PO-001")` even though they are two distinct DB rows.

### Mistake 4: Using == to Compare Strings

```java
return tenantId == that.tenantId
    && orderNo == that.orderNo;
```

`==` compares **object references**, not string contents. Use `Objects.equals` or `String.equals` after proper null handling.

### Mistake 5: Depending on a Mutable Field

```java
// Inappropriate example:
private String tenantId;
private String orderNo;
private String displayName; // Field changes based on UI.
```

If `displayName` participates in `equals/hashCode`, changing the display name erroneously alters identity or hash. Use primary key components only.

### Mistake 6: Using Lombok @Data Thoughtlessly

`@Data` generates `equals/hashCode` based on fields matching Lombok's defaults, and also typically generates setters and other methods. In a PK class, this can accidentally include **non-key fields** in equality or expose key mutation setters.

You can use Lombok selectively, such as `@EqualsAndHashCode(onlyExplicitlyIncluded = true)` with `@EqualsAndHashCode.Include` only on key fields and no public setters. Even so, understand the generated code and never let Lombok dictate identity over schema design.

### Mistake 7: Using an Associated Entity in PK equals/hashCode

A key like `(order, lineNo)` may be backed by a foreign key to an order, yet you should avoid putting a full **entity with lazy relationships and its own lifecycle** inside a key value object's equality. In standard practice, use the parent's scalar ID and line number, combined with `@MapsId`/derived identity on the entity when needed.

Putting an entity inside equality can trigger unintended queries, relationship cycles, proxy bugs, or unstable comparisons.

### Mistake 8: Neglecting No-Arg Constructor and Serializable

A PK class that does not match the shape expected by the provider/JPA can fail at bootstrap or entity loading. Using a public class, a public/protected no-arg constructor, `implements Serializable`, and proper `equals/hashCode` is the portable approach in this lesson.

## 14. Composite Keys and Entity Relationships

Composite keys commonly appear in multi-tenant tables, order line items, association entities, and lookup tables. For example, `order_line` has key `(tenant_id, order_no, line_no)` and foreign key `(tenant_id, order_no)` pointing to `purchase_order`.

A key class for a line can hold three scalar values:

```java
@Embeddable
public class OrderLineId implements Serializable {
    private String tenantId;
    private String orderNo;
    private Integer lineNo;

    protected OrderLineId() {}

    public OrderLineId(String tenantId, String orderNo, Integer lineNo) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.orderNo = Objects.requireNonNull(orderNo);
        this.lineNo = Objects.requireNonNull(lineNo);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderLineId that)) return false;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(orderNo, that.orderNo)
            && Objects.equals(lineNo, that.lineNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderNo, lineNo);
    }
}
```

This is an illustrative snippet; add the corresponding imports (`Serializable`, `Objects`, annotations) and an `@EmbeddedId` entity class to run it. When mapping the line's relationship to the order, you can use `@ManyToOne`, `@JoinColumns`, and appropriate derived-identity techniques; you do not need to place a `PurchaseOrder` reference directly inside `OrderLineId`.

If using `@MapsId`, understand how parent-linked columns are reflected into the child's ID. **The equality contract remains comparing the key values**, not comparing the entire object graph.

## 15. Verifying the Contract with Focused Tests

You should have unit tests for composite key classes, especially when used in `Map`s, caches, repositories, and `em.find`.

Example with JUnit Jupiter 5 (in a project with the JUnit dependency):

```java
package demo;

import org.junit.jupiter.api.Test;

import java.util.HashMap;
import java.util.HashSet;

import static org.junit.jupiter.api.Assertions.*;

class OrderIdTest {

    @Test
    void sameColumnsProduceEqualKeysAndHashCodes() {
        OrderId a = new OrderId("tenant-a", "PO-001");
        OrderId b = new OrderId("tenant-a", "PO-001");

        assertNotSame(a, b);
        assertEquals(a, b);
        assertEquals(b, a);
        assertEquals(a.hashCode(), b.hashCode());
    }

    @Test
    void eachComponentAffectsEquality() {
        OrderId original = new OrderId("tenant-a", "PO-001");

        assertNotEquals(
                original, new OrderId("tenant-b", "PO-001"));
        assertNotEquals(
                original, new OrderId("tenant-a", "PO-002"));
        assertNotEquals(original, null);
    }

    @Test
    void equalInstanceCanBeLookedUpInHashCollections() {
        OrderId a = new OrderId("tenant-a", "PO-001");
        OrderId b = new OrderId("tenant-a", "PO-001");

        HashSet<OrderId> set = new HashSet<>();
        set.add(a);
        set.add(b);
        assertEquals(1, set.size());

        HashMap<OrderId, String> map = new HashMap<>();
        map.put(a, "saved");
        assertEquals("saved", map.get(b));
    }

    @Test
    void equalityIsTransitive() {
        OrderId a = new OrderId("tenant-a", "PO-001");
        OrderId b = new OrderId("tenant-a", "PO-001");
        OrderId c = new OrderId("tenant-a", "PO-001");

        assertTrue(a.equals(b));
        assertTrue(b.equals(c));
        assertTrue(a.equals(c));
    }
}
```

These tests verify equality mechanics at the **Java level**. To confirm the JPA mapping, add an integration test against a real database with the composite primary key table: persist an entity, commit, instantiate a new `OrderId` with the same values, call `em.find`, and confirm the row loads. Those two forms of verification complement each other.

## 16. Design Decision Table

| Question | Recommended Action |
|---|---|
| How many columns form the PK? | Include **all of them** in the key class and `equals/hashCode` |
| Choose `@EmbeddedId` or `@IdClass`? | Pick based on domain API and mapping; the key's equality contract is mandatory for both |
| Should the key have setters? | Restrict setters; assign all values before persist and do not mutate afterward |
| Include description or version fields? | Never include them in key equality |
| Strings can differ in case while DB treats them as equal? | Normalize explicitly and consistently with the DB |
| Use BigDecimal or timestamp as PK component? | Consider canonical representation/precision; prefer stable types when possible |
| Use HashMap/HashSet with the key? | Equal keys must produce equal hashes; hashes must remain stable |
| Keep an association reference inside the ID? | Prefer scalar keys with separate derived identity/association mappings |
| Can this be simplified with a technical ID? | Consider it if the business key risks changing or has too many components |

## 17. Applied Exercises

### Exercise 1 — Detecting a Missing-Tenant Comparison Bug

Given key `InvoiceId(tenantId, invoiceNo)` whose `equals` method compares only `invoiceNo`. Construct two objects:

```java
InvoiceId a = new InvoiceId("north", "INV-001");
InvoiceId b = new InvoiceId("south", "INV-001");
```

Task: explain why `a.equals(b)` must return `false`, fix `equals/hashCode` to use both components, and observe `HashSet` behavior.

### Exercise 2 — Handling Casing

A database has a case-insensitive unique constraint on `tenant_code`. Design a canonicalization rule and add tests for inputs `"TENANT-A"`, `"tenant-a"`, `" Tenant-A "`. Explain why the same rule is needed across Java, stored data, and the DB.

### Exercise 3 — Comparing with `@IdClass` Keys

Create entity `WarehouseBin` with PK `(warehouseCode, binCode)`. Write `WarehouseBinKey` with a no-arg constructor, `Serializable`, and `equals/hashCode`; declare `@IdClass` and call `em.find` with a new key object.

### Exercise 4 — Analyzing Mutable Key Risk

A flawed design permits `orderId.setOrderNo(...)`. Insert the key into a `HashMap` before mutating it, then try looking it up again. Explain why you must create a new entity/key or run a migration if a DB primary key truly has to change.

### Exercise 5 — Mapping an Order Line Composite Key

Create `OrderLineId(tenantId, orderNo, lineNo)`, an `OrderLine` class with `@EmbeddedId`, and an association to `PurchaseOrder`. Ensure the schema has a three-column PK and a two-column composite FK to the parent table. Verify that two lines with the same line number belonging to different orders are not equal.

## 18. Self-Check Questions

1. **Why does JPA require equals/hashCode for composite keys?** So the key class expresses value-based identity over its components consistently across Java instances.
2. **Must two keys with the same hash code be equal?** No. Hash collisions are permitted; `equals` still decides equality.
3. **Can two equal keys have different hash codes?** No. That breaks the Java contract and hash-based collections.
4. **Should `@Version` be included in a key's equals/hashCode?** No. Version is not part of the primary key.
5. **Can a key class mutate its ID fields after persist?** No; entity identity must remain stable.
6. **Do `@EmbeddedId` and `@IdClass` share the exact same JPQL query syntax?** Not entirely: `@EmbeddedId` typically traverses `entity.id.field`, whereas `@IdClass` accesses ID fields directly on the entity.
7. **Why must Java comparisons match the DB?** Because if the DB treats two composite keys as equal while Java treats them as distinct, unique constraints, lookups, and identity can diverge.
8. **Should entity equals/hashCode be reused directly for the key class?** Not automatically; a key class is a value object representing the PK, whereas an entity also involves provider lifecycles and proxies.

**Remember:** For a JPA composite primary key, `equals` must compare **all and only the key components**, and `hashCode` must use matching information so **every pair of equal keys has the same hash**. Design the key as a stable value object, provide a no-arg constructor for JPA, implement `Serializable` for traditional portable mappings, and ensure Java comparison matches the database's primary key constraint.
