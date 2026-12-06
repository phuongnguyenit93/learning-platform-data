# Mapping Nested Embedded Structures

> **Topic:** Data Persistence – Relational Access, ORM, JPA  
> **Knowledge Area:** Value Types

In Java applications, a business object often contains structured **value types**. An order has a shipping address; an address consists of street, city, and coordinates; coordinates consist of latitude and longitude. Splitting structures into multiple classes makes the model easier to understand, yet not every class needs its own table, ID, and independent persistence lifecycle.

**Jakarta Persistence (JPA)** supports **@Embeddable** and **@Embedded** to map such structures. One embeddable can contain another embeddable; all basic attributes inside are mapped into columns of the owning entity's table (unless the mapping explicitly specifies another JPA-supported layout).

For example:

~~~text
Java object graph                                 purchase_orders table

PurchaseOrder                                     id
 ├── id                                           reference_code
 ├── referenceCode                                shipping_street
 └── shippingAddress: Address                     shipping_city
       ├── street                                 shipping_postal_code
       ├── city                                   shipping_latitude
       ├── postalCode                             shipping_longitude
       └── coordinates: GeoPoint                  billing_street
             ├── latitude                         billing_city
             └── longitude                        billing_postal_code
                                                  billing_latitude
                                                  billing_longitude
~~~

This lesson aims to teach how to use **nested embedded structures**, handle cases where a value type is embedded multiple times, override column names via attribute paths, understand nulls and the persistence lifecycle, and design suitable validation, queries, migrations, and tests.

## 1. An Embeddable Is a Value Type Stored as Part of an Entity

Three annotations to distinguish:

| Annotation | Where Placed? | Meaning |
|---|---|---|
| **@Embeddable** | On the class | Declares that the class can be embedded into an entity or another embeddable |
| **@Embedded** | On the mapped field/getter | Uses an embeddable as an attribute of the owning object |
| **@AttributeOverride / @AttributeOverrides** | On the embeddable usage site or appropriate entity mapping | Overrides column mapping of a basic attribute, including attributes deep inside an embeddable |

Example of a simple value type:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.math.BigDecimal;

@Embeddable
public class GeoPoint {
    @Column(name = "latitude", precision = 10, scale = 7)
    private BigDecimal latitude;

    @Column(name = "longitude", precision = 10, scale = 7)
    private BigDecimal longitude;

    protected GeoPoint() { } // No-arg constructor for JPA.

    public GeoPoint(BigDecimal latitude, BigDecimal longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }

    public BigDecimal getLatitude() { return latitude; }
    public BigDecimal getLongitude() { return longitude; }
}
~~~

An entity can use it:

~~~java
@Entity
public class Warehouse {
    @Id
    private Long id;

    @Embedded
    private GeoPoint location;
}
~~~

Without renaming columns, **GeoPoint.latitude** and **GeoPoint.longitude** are stored as two corresponding columns of the `warehouse` table. There is no `geo_point` table or required foreign key solely for coordinates.

This is the fundamental difference between **@Embeddable** and **@Entity**:

| Characteristic | Embeddable / Value Type | Entity |
|---|---|---|
| Independent persistence identity | Typically none | Yes, via **@Id** or **@EmbeddedId** |
| Separate table solely for being a class | No | Typically mapped to a table or appropriate entity table structure |
| Separate persist/remove lifecycle | Follows owner | Has entity persistence lifecycle |
| Direct access via **EntityManager.find** | Cannot look up independently by ID | Can be found by class and ID |
| Relationship to owner | Composition of values | Can be an association between entities |
| Modifying attributes | Modifies the owner's state | Modifies the state of an independently identified entity |

An **Address** is usually suitable as an embeddable when it only describes an address on an order. If the address has its own ID, is referenced by multiple accounts, and has an independent lifecycle, a separate entity may be needed. Deep nesting alone does not require turning classes into table relationships.

## 2. An Embeddable Can Embed Another Embeddable

Three-level design:

~~~text
PurchaseOrder (@Entity)
  └── shippingAddress (@Embedded Address)
        └── coordinates (@Embedded GeoPoint)
              ├── latitude
              └── longitude
~~~

**Address.java**:

~~~java
package com.example.orders.model;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import jakarta.persistence.Embedded;
import java.util.Objects;

@Embeddable
public class Address {
    @Column(name = "street", nullable = false, length = 200)
    private String street;

    @Column(name = "city", nullable = false, length = 100)
    private String city;

    @Column(name = "postal_code", nullable = false, length = 20)
    private String postalCode;

    @Embedded
    private GeoPoint coordinates;

    protected Address() { }

    public Address(
            String street, String city, String postalCode, GeoPoint coordinates
    ) {
        this.street = Objects.requireNonNull(street);
        this.city = Objects.requireNonNull(city);
        this.postalCode = Objects.requireNonNull(postalCode);
        this.coordinates = Objects.requireNonNull(coordinates);
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }
    public String getPostalCode() { return postalCode; }
    public GeoPoint getCoordinates() { return coordinates; }
}
~~~

**GeoPoint.java** in the same package:

~~~java
package com.example.orders.model;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.math.BigDecimal;
import java.util.Objects;

@Embeddable
public class GeoPoint {
    @Column(name = "latitude", nullable = false, precision = 10, scale = 7)
    private BigDecimal latitude;

    @Column(name = "longitude", nullable = false, precision = 10, scale = 7)
    private BigDecimal longitude;

    protected GeoPoint() { }

    public GeoPoint(BigDecimal latitude, BigDecimal longitude) {
        this.latitude = Objects.requireNonNull(latitude);
        this.longitude = Objects.requireNonNull(longitude);

        if (latitude.compareTo(new BigDecimal("-90")) < 0
                || latitude.compareTo(new BigDecimal("90")) > 0) {
            throw new IllegalArgumentException("Latitude must be within [-90, 90]");
        }
        if (longitude.compareTo(new BigDecimal("-180")) < 0
                || longitude.compareTo(new BigDecimal("180")) > 0) {
            throw new IllegalArgumentException("Longitude must be within [-180, 180]");
        }
    }

    public BigDecimal getLatitude() { return latitude; }
    public BigDecimal getLongitude() { return longitude; }
}
~~~

These are two regular classes using **field access**, since mapping annotations sit on fields. The `protected` no-arg constructor satisfies JPA's need to instantiate embeddables in standard implementations; the domain constructor validates inputs. When the ORM loads data, it can set fields through its persistence mechanism, so critical data constraints must still be enforced in the schema.

### 2.1. Single Embedding: Simple Configuration

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Embedded
    private Address shippingAddress;

    protected PurchaseOrder() { }
}
~~~

With such a simple mapping, the provider can use the column names already declared in **Address** and **GeoPoint**:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    street VARCHAR(200),
    city VARCHAR(100),
    postal_code VARCHAR(20),
    latitude NUMERIC(10, 7),
    longitude NUMERIC(10, 7)
);
~~~

This DDL illustrates how structures **flatten** into a single table; constraints will be designed in full in the next example. Actual column names may differ if the project uses a naming strategy or overrides. Even though Java objects span three levels, this model has only one data row in **purchase_orders**.

### 2.2. JPA Maps by Attribute Path

A Java attribute path:

~~~text
order.shippingAddress.coordinates.latitude
~~~

consists of:

1. **order:** `PurchaseOrder` entity.
2. **shippingAddress:** `Address` attribute embedded in the entity.
3. **coordinates:** `GeoPoint` attribute embedded in `Address`.
4. **latitude:** basic `BigDecimal` attribute stored in a database column.

This exact path is the basis for overriding deeply nested columns and writing JPQL queries. There is no JOIN between tables just because two classes **Address** and **GeoPoint** are embedded.

## 3. Embedding the Same Value Type Multiple Times: Column Name Collisions

An order may need both **shippingAddress** and **billingAddress**:

~~~java
@Embedded
private Address shippingAddress;

@Embedded
private Address billingAddress;
~~~

If both use the default column mappings **street**, **city**, **postal_code**, **latitude**, and **longitude**, the provider may detect **multiple attributes mapping to the same physical column** and fail at startup. There is also no way to tell which address a column named **street** belongs to.

A clear representation adds prefixes:

~~~text
shippingAddress.street                  -> shipping_street
shippingAddress.city                    -> shipping_city
shippingAddress.postalCode              -> shipping_postal_code
shippingAddress.coordinates.latitude    -> shipping_latitude
shippingAddress.coordinates.longitude   -> shipping_longitude

billingAddress.street                   -> billing_street
billingAddress.city                     -> billing_city
billingAddress.postalCode               -> billing_postal_code
billingAddress.coordinates.latitude     -> billing_latitude
billingAddress.coordinates.longitude    -> billing_longitude
~~~

JPA provides **@AttributeOverride** to change column metadata per **usage site** of an embeddable, without duplicating `Address`, `ShippingAddress`, and `BillingAddress` classes with identical fields.

## 4. Using @AttributeOverrides with Deeply Nested Paths

On the **PurchaseOrder** entity, complete declaration:

~~~java
package com.example.orders.model;

import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "reference_code", nullable = false, unique = true, length = 64)
    private String referenceCode;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "shipping_street", nullable = false, length = 200)
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "shipping_city", nullable = false, length = 100)
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "shipping_postal_code", nullable = false, length = 20)
        ),
        @AttributeOverride(
            name = "coordinates.latitude",
            column = @Column(
                name = "shipping_latitude", nullable = false,
                precision = 10, scale = 7
            )
        ),
        @AttributeOverride(
            name = "coordinates.longitude",
            column = @Column(
                name = "shipping_longitude", nullable = false,
                precision = 10, scale = 7
            )
        )
    })
    private Address shippingAddress;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "billing_street", length = 200)
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "billing_city", length = 100)
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "billing_postal_code", length = 20)
        ),
        @AttributeOverride(
            name = "coordinates.latitude",
            column = @Column(name = "billing_latitude", precision = 10, scale = 7)
        ),
        @AttributeOverride(
            name = "coordinates.longitude",
            column = @Column(name = "billing_longitude", precision = 10, scale = 7)
        )
    })
    private Address billingAddress;

    protected PurchaseOrder() { }

    public PurchaseOrder(
            String referenceCode, Address shippingAddress, Address billingAddress
    ) {
        this.referenceCode = Objects.requireNonNull(referenceCode);
        this.shippingAddress = Objects.requireNonNull(shippingAddress);
        this.billingAddress = billingAddress; // May be omitted.
    }

    public Long getId() { return id; }
    public String getReferenceCode() { return referenceCode; }
    public Address getShippingAddress() { return shippingAddress; }
    public Address getBillingAddress() { return billingAddress; }

    public void changeShippingAddress(Address newAddress) {
        this.shippingAddress = Objects.requireNonNull(newAddress);
    }

    public void changeBillingAddress(Address newAddress) {
        this.billingAddress = newAddress;
    }
}
~~~

### 4.1. Reading the name Attribute in @AttributeOverride

When the annotation sits on **shippingAddress**, the **name** attribute is expressed **relative to `Address`**:

| name | Target Java Attribute | Column |
|---|---|---|
| **"street"** | `Address.street` | `shipping_street` |
| **"city"** | `Address.city` | `shipping_city` |
| **"postalCode"** | `Address.postalCode` | `shipping_postal_code` |
| **"coordinates.latitude"** | `Address.coordinates.latitude` | `shipping_latitude` |
| **"coordinates.longitude"** | `Address.coordinates.longitude` | `shipping_longitude` |

The most important detail is the **dot** in **"coordinates.latitude"**. Since **coordinates** is an embeddable inside `Address`, JPA allows overriding deep basic attributes by path:

~~~java
@AttributeOverride(
    name = "coordinates.latitude",
    column = @Column(name = "shipping_latitude")
)
~~~

**name** uses the mapped Java attribute name, not the original column name. In this example **postalCode** is right; **postal_code** is the SQL column name and not a property path. When renaming Java fields, these string-based overrides must also be updated.

### 4.2. Overriding All Relevant @Column Metadata

An override supplies a new **@Column** for the corresponding attribute. Do not assume that changing only **name** always inherits every **nullable**, **length**, **precision**, and **scale** setting of the original **@Column**. Therefore, the example above explicitly declares important parameters on each overridden column.

Specifically:

- **shippingAddress** is required in the domain; shipping columns set **nullable=false**.
- **billingAddress** can be null; billing columns are allowed to be null in the schema.
- **GeoPoint** requires 7 decimal places for position, so the override preserves **precision=10, scale=7**.
- **insertable/updatable** can be set in an override's **@Column** if a column is DB-generated or read-only, though write responsibilities of each mapping must be understood.

To change an FK column name belonging to a **@ManyToOne** inside an embeddable, use **@AssociationOverride**, not **@AttributeOverride**. That topic is introduced in a later section.

### 4.3. Overriding Directly Inside the Inner Embeddable

If there is only one `Address` and you want to rename `GeoPoint`'s columns everywhere `Address` is used, you can place overrides on **Address.coordinates**:

~~~java
@Embeddable
public class Address {
    @Column(name = "street")
    private String street;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "latitude",
            column = @Column(name = "coordinate_latitude", precision = 10, scale = 7)
        ),
        @AttributeOverride(
            name = "longitude",
            column = @Column(name = "coordinate_longitude", precision = 10, scale = 7)
        )
    })
    private GeoPoint coordinates;
}
~~~

At this location **name="latitude"** suffices, because the annotation sits directly on **coordinates**. When placing overrides on the owner **PurchaseOrder.shippingAddress**, the path must read **"coordinates.latitude"**. Choose override placement by reuse scope: shared rules go near the embeddable, while rules specific to one embedded field go where that field is declared.

This is an alternative example illustrating override scope, not a directive to stack verbatim onto all code in section 4.

## 5. Actual Schema: Every Level Becomes Columns of One Table

For `PurchaseOrder` in section 4, a matching PostgreSQL structure could be:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    reference_code VARCHAR(64) NOT NULL UNIQUE,

    shipping_street VARCHAR(200) NOT NULL,
    shipping_city VARCHAR(100) NOT NULL,
    shipping_postal_code VARCHAR(20) NOT NULL,
    shipping_latitude NUMERIC(10, 7) NOT NULL,
    shipping_longitude NUMERIC(10, 7) NOT NULL,

    billing_street VARCHAR(200),
    billing_city VARCHAR(100),
    billing_postal_code VARCHAR(20),
    billing_latitude NUMERIC(10, 7),
    billing_longitude NUMERIC(10, 7),

    CONSTRAINT chk_shipping_coordinates CHECK (
        shipping_latitude BETWEEN -90 AND 90
        AND shipping_longitude BETWEEN -180 AND 180
    ),

    CONSTRAINT chk_billing_coordinates CHECK (
        (billing_latitude IS NULL
         AND billing_longitude IS NULL)
        OR
        (billing_latitude BETWEEN -90 AND 90
         AND billing_longitude BETWEEN -180 AND 180)
    ),

    CONSTRAINT chk_billing_all_or_none CHECK (
        (
            billing_street IS NULL
            AND billing_city IS NULL
            AND billing_postal_code IS NULL
            AND billing_latitude IS NULL
            AND billing_longitude IS NULL
        )
        OR
        (
            billing_street IS NOT NULL
            AND billing_city IS NOT NULL
            AND billing_postal_code IS NOT NULL
            AND billing_latitude IS NOT NULL
            AND billing_longitude IS NOT NULL
        )
    )
);
~~~

These constraints illustrate one business policy:

- Shipping is strictly required, with coordinates inside valid bounds.
- Billing may be omitted; if present, all components must be provided.
- The database guards against bad data from any client, independent of JPA.

**@Column(nullable=false)** is mapping metadata that providers may use during DDL generation, yet it **does not automatically alter existing tables**. In real projects, create and update schemas via migrations; when changing nesting depth or column names, update migrations at the same time.

### 5.1. SQL INSERT When Persisting the Object Graph

~~~java
Address shipping = new Address(
    "12 Đường Số 3",
    "TP. Hồ Chí Minh",
    "700000",
    new GeoPoint(
        new BigDecimal("10.7769000"),
        new BigDecimal("106.7009000")
    )
);

PurchaseOrder order = new PurchaseOrder("ORD-001", shipping, null);
em.persist(order);
~~~

Assuming `EntityManager` participates in a valid transaction, an INSERT statement may look like:

~~~sql
INSERT INTO purchase_orders (
    reference_code,
    shipping_street,
    shipping_city,
    shipping_postal_code,
    shipping_latitude,
    shipping_longitude
) VALUES (
    'ORD-001',
    '12 Đường Số 3',
    'TP. Hồ Chí Minh',
    '700000',
    10.7769000,
    106.7009000
);
~~~

In SQL emitted by the provider, billing columns may be sent as **NULL** or omitted from the statement depending on the INSERT generation strategy; final data must satisfy the schema. The ID column is database-assigned via **IDENTITY** in this example. Crucially: **no additional INSERTs occur into an `Address` or `GeoPoint` table**, because those two classes are embeddables rather than independent entities.

### 5.2. SQL UPDATE When Replacing an Embedded Branch

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
order.changeShippingAddress(new Address(
    "34 Nguyễn Huệ",
    "TP. Hồ Chí Minh",
    "700000",
    new GeoPoint(
        new BigDecimal("10.7753000"),
        new BigDecimal("106.7021000")
    )
));
// When the transaction flushes, the corresponding columns of purchase_orders are updated.
~~~

Illustrative SQL form:

~~~sql
UPDATE purchase_orders
SET shipping_street = ?,
    shipping_city = ?,
    shipping_postal_code = ?,
    shipping_latitude = ?,
    shipping_longitude = ?
WHERE id = ?;
~~~

The provider may update additional columns of the entity (depending on dynamic-update strategy, version, and mapping). The core point is that embeddable data lives **on the owner's row**, rather than being managed in a separate transaction or table.

## 6. Lifecycle, Dirty Checking, and Nested Values

### 6.1. Embeddables Have No Separate EntityManager Operations

Operations:

~~~java
em.persist(order);
em.remove(order);
em.find(PurchaseOrder.class, id);
~~~

apply to **PurchaseOrder**, which is an entity. Do not call:

~~~java
em.persist(new GeoPoint(...));           // Wrong: GeoPoint is not an entity.
em.find(Address.class, addressId);      // Wrong: Address has no independent @Id.
~~~

Embeddables are processed through their containing entity. JPA does not need **CascadeType.PERSIST** just to save basic data inside an embedded `Address`. If an embeddable holds an **association to another entity**, cascading for that association is a separate matter.

### 6.2. Dirty Checking Can Observe Deep Changes

Inside a persistence context:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
Address address = order.getShippingAddress();
// If Address allowed mutation:
address.changeCity("Đà Nẵng");
// The provider could emit UPDATE for purchase_orders on flush.
~~~

This snippet assumes `Address` had a **changeCity** method; the `Address` class in the main example above does not define one. With value objects designed to be domain-immutable, replacing the entire `Address` via **order.changeShippingAddress(newAddress)** usually makes state control and validation easier.

The JPA provider detects changes to mapped state inside embeddables while the owning entity is managed. Do not rely on operations against a **detached** entity to auto-persist data: once the persistence context closes, object graph mutations will not emit SQL in the old transaction.

### 6.3. Do Not Equate Value Object Identity with Entity Identity

Suppose two orders have the same address:

~~~java
Address address = new Address(...);

PurchaseOrder first = new PurchaseOrder("ORD-A", address, null);
PurchaseOrder second = new PurchaseOrder("ORD-B", address, null);
~~~

Both entities can share **the same Java reference** to `Address` at construction time, yet the database stores **two separate column sets in two rows**. No FK ties them to a single `Address` record. If `Address` is mutable, mutating via one reference can change both object graphs and cause unpredictable behavior.

For value objects, **do not share mutable state**: construct objects from validated values, expose getters, replace the whole object when needed, or copy mutable values upon insertion. Do not assume Hibernate/JPA treats a mutable Java embeddable as immutable in memory.

### 6.4. equals(), hashCode(), and Value Semantics

Value types are usually compared by content:

~~~java
GeoPoint p1 = new GeoPoint(
    new BigDecimal("10.0000000"), new BigDecimal("106.0000000"));
GeoPoint p2 = new GeoPoint(
    new BigDecimal("10.0000000"), new BigDecimal("106.0000000"));
// By value object semantics, we expect p1 to be equivalent to p2.
~~~

If the domain needs to compare value objects, implement **equals/hashCode** consistently across their attributes. With **BigDecimal**, **equals** considers scale, while **compareTo** compares numeric values; decide on normalizing scale or defining equality appropriately. Avoid letting a mutable value object change its `hashCode` after being placed in a `HashSet` or used as a `HashMap` key.

JPA does not mandate identical `equals/hashCode` on every embeddable for all cases, yet clear equality semantics make domain logic and tests much easier to reason about. With **@EmbeddedId**, `equals/hashCode` is especially critical because the embeddable serves as the composite identifier.

## 7. NULL Handling Across Nested Levels

A nested embeddable is a Java object tree, whereas the database typically has flat individual columns. This is a source of several cases needing careful handling.

### 7.1. An Entire Branch Is Null

~~~java
PurchaseOrder order = new PurchaseOrder(
    "ORD-002", shippingAddress, null /* billingAddress */);
~~~

In Java, **billingAddress = null**. In the database, **billing_street**, **billing_city**, **billing_postal_code**, **billing_latitude**, and **billing_longitude** may all be stored as **NULL**.

When reading back, how a provider reconstructs an embeddable whose columns are all NULL can vary by provider and configuration: some return **null**, while others may instantiate an embeddable object containing null fields. Therefore, applications should not rely on unverified behavior when domain logic depends on "no billing address."

If you must distinguish **address not provided** from **address with empty fields**, design explicit rules, synchronize Java and schema, and test the behavior of your specific provider.

### 7.2. Null in the Middle of the Object Tree

For example:

~~~java
Address address = new Address("12 A", "Hà Nội", "100000", null);
~~~

If the constructor permits **coordinates=null**, the coordinate columns can be written as null. Under the shipping schema in section 5, however, that violates `NOT NULL`. The sample `Address` constructor uses **Objects.requireNonNull(coordinates)** to reject this at the application layer; the database still enforces **NOT NULL** to guard non-JPA write paths.

Intentional validation:

~~~java
@Embeddable
public class Address {
    @NotBlank
    private String street;

    @NotBlank
    private String city;

    @NotBlank
    private String postalCode;

    @NotNull
    @Valid
    @Embedded
    private GeoPoint coordinates;
}
~~~

In the entity:

~~~java
@NotNull
@Valid
@Embedded
private Address shippingAddress;

@Valid
@Embedded
private Address billingAddress; // May be null; if non-null, validate inside.
~~~

**@NotBlank** and **@NotNull** belong to **jakarta.validation.constraints**, and **@Valid** belongs to **jakarta.validation**. They enable Bean Validation when validation is active and integrated into the lifecycle; they do not automatically generate full `CHECK`/`NOT NULL`/whole-branch logic in the DB. This snippet illustrates validation, not a requirement to add a duplicate `Address` class in the same source file.

### 7.3. Partial NULL and Data Integrity

A database row could end up in the state:

~~~text
billing_street = "25 Lê Lợi"
billing_city = NULL
billing_postal_code = "700000"
billing_latitude = NULL
billing_longitude = NULL
~~~

If the schema simply makes every billing column nullable without a `CHECK`, this row is valid at the DB level yet fails to form a valid `Address` by business rules. An **all-or-none** constraint like in section 5 protects the structure as a unit.

Subtlety: **@Embedded** alone does not create an "entire branch must be present or absent" constraint. This is an additional requirement in Java validation/DB schema. When an address naturally has many optional fields, adjust the all-or-none rule to match reality.

## 8. @AttributeOverride with Structures Nested Deeper Than Three Levels

Suppose we have the model:

~~~text
Account
 └── profile: Profile
      └── contact: ContactDetails
           └── phone: PhoneNumber
                ├── countryCode
                └── localNumber
~~~

Class declarations could be:

~~~java
@Embeddable
public class PhoneNumber {
    private String countryCode;
    private String localNumber;
}

@Embeddable
public class ContactDetails {
    @Embedded
    private PhoneNumber phone;
}

@Embeddable
public class Profile {
    @Embedded
    private ContactDetails contact;
}
~~~

On the **Account** entity:

~~~java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "contact.phone.countryCode",
        column = @Column(name = "profile_phone_country_code", length = 8)
    ),
    @AttributeOverride(
        name = "contact.phone.localNumber",
        column = @Column(name = "profile_phone_number", length = 32)
    )
})
private Profile profile;
~~~

The rule remains unchanged: use **dot-joined Java attribute paths**, relative to the object embedded at the annotation site. Nesting depth does not require creating extra tables. However, if nesting gets so deep that migrations, queries, and validation become hard to follow, it may be time to revisit value object boundaries or aggregate design.

## 9. Combining @AssociationOverride When an Embeddable Contains an Association

An embeddable does not have to hold only `String` or `BigDecimal`. Where appropriately mapped, it can hold an association to an entity, such as the actor or department for an action.

~~~java
@Entity
public class Department {
    @Id
    private Long id;
}

@Embeddable
public class ActorDetails {
    private String displayName;

    @ManyToOne(fetch = FetchType.LAZY)
    private Department department;
}

@Embeddable
public class AuditDetails {
    @Embedded
    private ActorDetails actor;
}
~~~

When an entity holds multiple `AuditDetails`, distinct FK columns must be defined:

~~~java
@Entity
public class ApprovalRequest {
    @Id
    private Long id;

    @Embedded
    @AssociationOverride(
        name = "actor.department",
        joinColumns = @JoinColumn(name = "created_department_id")
    )
    @AttributeOverride(
        name = "actor.displayName",
        column = @Column(name = "created_actor_name")
    )
    private AuditDetails createdBy;

    @Embedded
    @AssociationOverride(
        name = "actor.department",
        joinColumns = @JoinColumn(name = "approved_department_id")
    )
    @AttributeOverride(
        name = "actor.displayName",
        column = @Column(name = "approved_actor_name")
    )
    private AuditDetails approvedBy;
}
~~~

Both annotation groups serve distinct roles:

| Attribute Type in Embeddable | Override Annotation | Maps To |
|---|---|---|
| Basic attribute like **displayName** | **@AttributeOverride** | **@Column** |
| Entity association like **department** | **@AssociationOverride** | **@JoinColumn** or appropriate join table |

In this example, **ApprovalRequest** stores **created_department_id** and **approved_department_id** as FKs to **Department**. If an embeddable holds an association, SQL may need a JOIN when loading the related entity; "flattening" applies only to value attributes, not turning the referenced entity into full columns of the owner.

Do not declare direct associations to entities residing in a separate persistence unit or database from the owner assuming JPA will automatically resolve cross-source relationships. Define persistence and transaction boundaries explicitly during design.

## 10. Nested Embeddables Inside @ElementCollection

Sometimes an entity owns **multiple value objects**, rather than a single fixed branch. For example, a customer has a list of pickup points, each a value object containing coordinates.

~~~java
@Embeddable
public class PickupPoint {
    private String label;

    @Embedded
    private GeoPoint coordinates;
}
~~~

In `Customer`:

~~~java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "customer_pickup_points",
        joinColumns = @JoinColumn(name = "customer_id")
    )
    @AttributeOverrides({
        @AttributeOverride(
            name = "label",
            column = @Column(name = "point_label", length = 100)
        ),
        @AttributeOverride(
            name = "coordinates.latitude",
            column = @Column(name = "point_latitude", precision = 10, scale = 7)
        ),
        @AttributeOverride(
            name = "coordinates.longitude",
            column = @Column(name = "point_longitude", precision = 10, scale = 7)
        )
    })
    private List<PickupPoint> pickupPoints = new ArrayList<>();
}
~~~

Here is how it differs from **a single `@Embedded Address`**:

~~~text
Customer (@Entity)
  ├── @Embedded Address
  │     └── columns reside on the customers row
  │
  └── @ElementCollection List<PickupPoint>
        └── multiple rows in customer_pickup_points
             ├── customer_id (FK)
             ├── point_label
             ├── point_latitude
             └── point_longitude
~~~

`PickupPoint` elements remain value objects with no independent entity identity. The collection table stores multiple values. If elements have an independent lifecycle, identity, or domain relationships, consider **@OneToMany** with an entity having a primary key.

When using `List` in an element collection, retrieval order is only guaranteed if the mapping persists order appropriately, such as via **@OrderColumn**, or if queries apply ordering rules. Collection operations can produce multi-row SQL DELETE/INSERT statements depending on provider and mapping; monitor this when collections grow large.

## 11. Nested Embeddables and Composite Identifiers @EmbeddedId

**@Embedded** describes a value inside an entity. **@EmbeddedId** also uses an embeddable, yet serves a different role: **the entire value object represents the entity's composite primary key**.

For example, an **inventory_balance** table with a key of warehouse code and SKU:

~~~java
@Embeddable
public class InventoryKey implements java.io.Serializable {
    @Column(name = "warehouse_code", length = 30)
    private String warehouseCode;

    @Column(name = "sku", length = 64)
    private String sku;

    protected InventoryKey() {}
    // Constructor, getters, equals, and hashCode.
}

@Entity
@Table(name = "inventory_balance")
public class InventoryBalance {
    @EmbeddedId
    private InventoryKey id;

    @Column(nullable = false)
    private Integer quantity;
}
~~~

An embeddable for an ID must follow JPA primary key rules, where proper **equals/hashCode** implementation and identifier stability are crucial. Do not treat **@EmbeddedId** as a casual `@Embedded` whose ID can be swapped after the entity is persistent.

For complex key models, **@MapsId** links an association to part of a key; prefer specification-supported composite key designs instead of patching duplicate column names with unfounded `insertable=false, updatable=false` flags.

## 12. Fetch, Query, and Performance

### 12.1. No JOIN Solely Because of Multiple Embedded Layers

With **PurchaseOrder → Address → GeoPoint** stored in the same table, JPA can read the value columns via a SELECT on **purchase_orders**:

~~~sql
SELECT
    id,
    reference_code,
    shipping_street,
    shipping_city,
    shipping_postal_code,
    shipping_latitude,
    shipping_longitude
FROM purchase_orders
WHERE id = ?;
~~~

There is no JOIN to **addresses** or **geo_points** because those two tables do not exist in this mapping. Conversely, a **@ManyToOne Department** association inside an embeddable can trigger additional SQL when accessed according to its fetch strategy.

### 12.2. Using Attribute Paths in JPQL

JPQL uses **Java attribute names**, not SQL column names.

~~~java
List<PurchaseOrder> orders = em.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.shippingAddress.city = :city
      and o.shippingAddress.coordinates.latitude >= :minLat
    order by o.id desc
    """,
    PurchaseOrder.class
)
.setParameter("city", "TP. Hồ Chí Minh")
.setParameter("minLat", new BigDecimal("10.7000000"))
.getResultList();
~~~

The corresponding SQL normally filters by **shipping_city** and **shipping_latitude** in **purchase_orders**. Do not write JPQL like **o.shipping_city**, as that is a physical column name created by **@AttributeOverride**.

### 12.3. Criteria API Also Traverses Level by Level

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> query = cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> root = query.from(PurchaseOrder.class);

Path<String> city = root.get("shippingAddress").get("city");
query.select(root).where(cb.equal(city, "Đà Nẵng"));

List<PurchaseOrder> result = em.createQuery(query).getResultList();
~~~

Imports belong to **jakarta.persistence.criteria** and the corresponding Java/JPA classes. With the static metamodel, paths can be better type-checked; the example uses simple strings to illustrate the property tree.

### 12.4. Indexes Must Target Actual Columns

If the application frequently looks up orders by shipping city:

~~~sql
CREATE INDEX idx_orders_shipping_city
    ON purchase_orders(shipping_city);
~~~

Do not try to index **Address** or **GeoPoint** as if they were tables. Choose indexes based on actual SQL queries, data distribution, and execution plans. For geographic coordinates and complex radius/range queries, two plain `NUMERIC` columns may not be optimal; database spatial types/indexes like PostGIS may be needed depending on requirements. That is a storage and querying decision independent of organizing `GeoPoint` as an embeddable in Java.

## 13. Access Type, Constructor, and Immutability Rules

### 13.1. Field Access vs. Property Access

In the example:

~~~java
@Id
private Long id;
~~~

JPA normally uses **field access** for the entity. Mapping annotations on embeddables are placed on fields, matching the owner's style. If a project uses property access, annotations go on getters and appropriate getters/setters are needed.

Do not arbitrarily mix annotation placement between parent and embedded classes. If you need to switch access type, use **@Access(AccessType.FIELD)** or **@Access(AccessType.PROPERTY)** in the appropriate place, and verify the resulting property names used in **@AttributeOverride**.

For example:

~~~java
@Embeddable
@Access(AccessType.FIELD)
public class GeoPoint {
    private BigDecimal latitude;
    private BigDecimal longitude;
    protected GeoPoint() {}
}
~~~

Override path names must match the resolved JPA attribute names. Do not rely on unmapped field names if the class uses property access and the getter has a different logical property name.

### 13.2. Value Objects Should Be Easy to Use as Values

In domain data design, value objects are typically expected to:

- Have no separate identity beyond their value components.
- Enforce clear validation rules in constructors or factories.
- Support value comparison when required by the domain.
- Limit in-place mutation; when changing, construct a new value and assign it to the owner.

Traditional JPA requires instantiating and accessing state per provider rules. If you want to use a **Java record** as an embeddable or strictly immutable final fields, verify support in your specific **Jakarta Persistence version and provider**; do not assume every Hibernate/JPA version supports records identically. Using a normal class with a no-arg constructor and a mutation-restricted public API is more broadly compatible.

Do not confuse **a value object without public setters** with **an immutable database guarantee**: SQL outside the application can still update entity columns if granted permission, unless the DB enforces corresponding policies.

### 13.3. Do Not Create Infinite Embedding Cycles

Models such as:

~~~text
@Embeddable A -> @Embedded B -> @Embedded A -> ...
~~~

cannot be flattened into a finite number of columns in the standard way. If a structure is truly recursive (category trees, parent-child nodes), model it with entity relationships or specialized data storage, rather than cyclic **@Embedded** chains.

## 14. @Convert and Data Types Inside Nested Structures

An embeddable can contain a Java type that requires conversion before storage, such as a region code modeled as its own value object.

~~~java
public record CountryCode(String value) { }

@Converter
public class CountryCodeConverter
        implements AttributeConverter<CountryCode, String> {
    @Override
    public String convertToDatabaseColumn(CountryCode attribute) {
        return attribute == null ? null : attribute.value();
    }

    @Override
    public CountryCode convertToEntityAttribute(String dbValue) {
        return dbValue == null ? null : new CountryCode(dbValue);
    }
}
~~~

In `Address`:

~~~java
@Convert(converter = CountryCodeConverter.class)
@Column(name = "country_code", length = 2)
private CountryCode countryCode;
~~~

**AttributeConverter** transforms **one basic attribute** into one column value, unlike **@Embeddable**, where an object can be flattened across multiple columns. Both mechanisms combine cleanly: `Address` stays an embeddable, while **countryCode** uses a converter to persist into a `VARCHAR`. The `CountryCode` class uses a record merely as a **converter-handled attribute type**, not as a JPA embeddable.

If `Address` is embedded twice, the column name of **countryCode** must be overridden at each usage site of `Address` just like other fields. The converter still applies per attribute mapping, subject to JPA's rules for `AttributeConverter` and special types.

### 14.1. Nested Embeddables vs. JSON Storage

Modern databases can store JSON in a single column. Java can still represent `Address` using nested objects, yet mapping and querying differ completely:

| Storage Approach | Physical Example | Advantages | Limitations |
|---|---|---|---|
| **Nested @Embedded** | Multiple columns `shipping_street`, `shipping_city`, `shipping_latitude` | Clear per-column constraints, indexes, and SQL | Schema changes when fields are added/removed |
| **JSON column** | One `shipping_address` JSON/JSONB column | Flexible structure per payload | Querying/indexing/constraints depend on DB and provider; does not share `@AttributeOverride` semantics |
| **Entity relationship** | FK `shipping_address_id` to `addresses` table | Shared address entity, separate identity/lifecycle | More complex JOINs, cascades, transactions, and ownership |

Do not automatically replace **@Embedded** with JSON merely because Java objects are nested. Choose storage based on query patterns, constraints, schema stability, sharing needs, and data lifecycle.

## 15. Schema Evolution When Embedded Structures Evolve

Suppose the initial version stores:

~~~java
@Embedded
private Address shippingAddress;
~~~

and `Address` has only **street, city, postalCode**. Later, the application adds:

~~~java
@Embedded
private GeoPoint coordinates;
~~~

In the flattened mapping, the schema of **purchase_orders** must add coordinate columns:

~~~sql
ALTER TABLE purchase_orders
    ADD COLUMN shipping_latitude NUMERIC(10, 7),
    ADD COLUMN shipping_longitude NUMERIC(10, 7);
~~~

If historical rows lack coordinates, adding **NOT NULL immediately** may fail or prevent the application from reading existing rows cleanly. A safe rollout path:

1. Add the new columns as nullable via migration.
2. Deploy code capable of reading rows without coordinates.
3. Backfill valid values if the business has the information.
4. Confirm all new write paths populate coordinates and historical rows are handled.
5. Only then consider adding `NOT NULL`/`CHECK` or removing legacy compatibility paths.

**Class names are not table names**, so renaming `Address` to `DeliveryAddress` in Java does not necessarily change the schema if column mappings stay unchanged. However, renaming a property such as **coordinates** to **geoLocation** breaks the override string **"coordinates.latitude"**; mappings must be updated together.

### 15.1. Migrating an Embeddable to a Separate Entity

If `Address` later needs identity and multiple orders must reference it, you may need to migrate from:

~~~java
@Embedded
private Address shippingAddress;
~~~

to:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "shipping_address_id")
private AddressEntity shippingAddress;
~~~

This is **not just swapping one annotation**. The schema must add a table/ID/FK, migrate data from old columns, determine ownership and uniqueness, and handle relationships; updates/queries may also shift to JOINs. Before doing so, consider: historical addresses on orders usually need an immutable snapshot unaffected by a user's current address changes, so "sharing a mutable `AddressEntity`" can corrupt order history.

## 16. Common Errors in Nested Mapping

| Symptom | Common Cause | How to Check or Fix |
|---|---|---|
| **Repeated column in mapping** | Embedding `Address` twice while both still use the same default columns | Add **@AttributeOverrides** with distinct column names per branch |
| **Unable to locate attribute** at bootstrap | Wrong override path, SQL column name used instead of Java property, or renamed field | Check **name="coordinates.latitude"** against the property tree |
| Longitude value appears in wrong column | Wrong field/column override or unexpected naming strategy | Inspect mappings, generated SQL, and schema metadata |
| INSERT **NOT NULL** error | Null embedded branch while DB columns are required | Synchronize optionality and constraints; validate objects before persisting |
| `Address` reloads as null or empty object | All columns of the branch are null and provider behaves differently from expected | Define null rules and test on the exact provider/version |
| Modified nested object but no UPDATE runs | Owner detached, no flush/transaction, or unmapped property | Check entity state, transaction, and access type |
| UPDATE touches too many columns | Embeddable lives on the owner's row; provider may update multiple columns per SQL strategy | Inspect SQL, consider dynamic updates/provider behavior and performance needs |
| JPQL query fails to recognize **shipping_city** | JPQL uses property paths rather than column names | Use **o.shippingAddress.city** |
| Query unexpectedly joins multiple tables | An entity association lives inside the embeddable rather than only basic values | Check **@ManyToOne**, fetch type, and SQL |
| Runtime schema lacks newly added nested columns | Class was updated without a matching migration | Verify migrations, actual schema, and deploy order |
| Overwritten length/precision settings | New override **@Column** omitted required metadata | Explicitly set `nullable`, `length`, `precision`, and `scale` in overrides |
| Validation error misses nested fields | Missing **@Valid** cascade on Bean Validation or provider not enabled | Check annotations and validation configuration |
| Sharing a mutable `Address` across two orders causes surprise updates | Two Java object graphs share the same value object reference | Use API-immutable value objects or copy them |
| JSON serializer recurses into associations inside embeddable | Embeddable has lazy `@ManyToOne` or cyclic structures | Use DTOs/projections; control serialization and fetching |

## 17. Testing Nested Mappings and Data

With multiple levels of nesting, testing constructors alone is insufficient: verify the actual mapping from the object graph down to expected physical columns and back. Integration example (in an environment with **EntityManager**, schema, and transactions):

~~~java
@Test
void persistsNestedAddressFields() {
    Address shipping = new Address(
        "10 Trần Hưng Đạo",
        "Hà Nội",
        "100000",
        new GeoPoint(
            new BigDecimal("21.0285000"),
            new BigDecimal("105.8542000")
        )
    );

    PurchaseOrder order = new PurchaseOrder("TEST-001", shipping, null);

    em.persist(order);
    em.flush();
    Long id = order.getId();
    em.clear();

    PurchaseOrder reloaded = em.find(PurchaseOrder.class, id);
    assertEquals("Hà Nội", reloaded.getShippingAddress().getCity());
    assertEquals(
        0,
        new BigDecimal("21.0285000").compareTo(
            reloaded.getShippingAddress().getCoordinates().getLatitude()
        )
    );
}
~~~

This snippet only illustrates JUnit logic and requires appropriate imports and properly configured test transactions/database. **flush + clear** forces re-querying stored data instead of merely inspecting the managed instance in the persistence context, verifying both write and read mappings.

### 17.1. Scenarios Worth Testing

| Test Case | Expectation |
|---|---|
| Save distinct `shippingAddress` and `billingAddress` | Shipping and billing columns hold their respective values without overwriting |
| Save `billingAddress=null` | Schema allows it and application handles absent billing correctly |
| Read negative or boundary coordinates | `BigDecimal`/precision/scale and range rules behave properly |
| Replace `shippingAddress` while entity is managed | Owner columns update after flush/commit |
| Use deep property paths in JPQL | Returns exact orders matching city/latitude |
| Column renamed in migration | `@AttributeOverride` mapping reflects the new column name |
| Add all-or-none constraint | Database rejects a partially filled billing address |
| Use `@AssociationOverride` inside nested embeddable | FK maps to the right column and association points to the right entity |

In cases where null behavior, access type, or generated SQL matters, testing against **the same JPA provider version and database** planned for production provides far more value than purely mocked tests.

## 18. Practice Exercises

### Exercise 1: Identifying Storage Locations

Given the model:

~~~java
@Entity
class Employee {
    @Id Long id;
    @Embedded PersonalInfo personalInfo;
}

@Embeddable
class PersonalInfo {
    String displayName;
    @Embedded ContactInfo contact;
}

@Embeddable
class ContactInfo {
    String email;
    String phone;
}
~~~

Answer:

1. How many entities have independent identity?
2. How many tables are needed with only these mappings and no added collections/associations?
3. To rename the column for **personalInfo.contact.email** to **personal_email**, where do you place the override and what is `name`?

**Hint:** only `Employee` is an entity; basic fields can all sit in the `employee` table. On **Employee.personalInfo**, use **@AttributeOverride(name="contact.email", column=@Column(name="personal_email"))**.

### Exercise 2: Two Embedded Branches of the Same Type

~~~java
@Embeddable
class Money {
    BigDecimal amount;
    String currency;
}

@Entity
class Subscription {
    @Id Long id;
    @Embedded Money monthlyFee;
    @Embedded Money setupFee;
}
~~~

Write **@AttributeOverrides** so the schema has **monthly_amount**, **monthly_currency**, **setup_amount**, and **setup_currency**. Explain why both branches cannot share **amount** and **currency** columns if they represent two independent values.

Guidance:

~~~java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "amount",
        column = @Column(name = "monthly_amount", precision = 19, scale = 2)
    ),
    @AttributeOverride(
        name = "currency",
        column = @Column(name = "monthly_currency", length = 3)
    )
})
private Money monthlyFee;

@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "amount",
        column = @Column(name = "setup_amount", precision = 19, scale = 2)
    ),
    @AttributeOverride(
        name = "currency",
        column = @Column(name = "setup_currency", length = 3)
    )
})
private Money setupFee;
~~~

### Exercise 3: Override at Which Level?

Suppose:

~~~text
Order
 └── shippingAddress: Address
       └── coordinates: GeoPoint
             └── latitude
~~~

You want to use column **shipping_lat**. Distinguish between:

- Placing **@AttributeOverride** on **Order.shippingAddress**: **name="coordinates.latitude"**.
- Placing **@AttributeOverride** on **Address.coordinates**: **name="latitude"**.

Why can both names be valid at two different sites? Explain the relative scope of property paths.

### Exercise 4: Distinguishing Nested Embeddables and Associations

Model A:

~~~text
Order @Embedded Address @Embedded GeoPoint
~~~

Model B:

~~~text
Order @ManyToOne AddressEntity
AddressEntity @Embedded GeoPoint
~~~

Compare the number of tables normally needed, existence of foreign keys, `Address` lifecycle, ability for multiple `Order`s to share an `Address`, and risk of historical address changes if `AddressEntity` is shared.

**Hint:** Model A stores an address snapshot on the `Order` row; Model B points to an address entity with independent identity. B allows sharing, yet requires policies against unintended history mutations.

### Exercise 5: Null and Validation

An order has an optional **billingAddress**, yet when `billingAddress` is provided, city and coordinates must not be missing. Please:

1. Propose constructor/Bean Validation checks to prevent invalid objects in Java.
2. Propose a schema permitting all billing columns null or all populated while rejecting street-only rows.
3. Explain why **@Embedded** alone does not create an all-or-none constraint.

Guidance: use **@Valid** to cascade into `Address` and `GeoPoint`; use an all-or-none `CHECK` with appropriate database constraints; verify how the provider loads an all-null branch.

### Exercise 6: Writing Queries over Nested Structures

Requirement: find orders with **billingAddress.coordinates.longitude > 105** and shipping city equal to **"Hà Nội"**. Write JPQL using property paths, and name the two physical columns from section 4's example.

Reference answer:

~~~java
select o
from PurchaseOrder o
where o.billingAddress.coordinates.longitude > :lon
  and o.shippingAddress.city = :city
~~~

The two columns are **billing_longitude** and **shipping_city**; the query does not JOIN a `GeoPoint` table because coordinates are embeddable.

### Exercise 7: Catching Errors After Refactoring

A developer renames field **Address.coordinates** to **Address.position** while keeping:

~~~java
@AttributeOverride(
    name = "coordinates.latitude",
    column = @Column(name = "shipping_latitude")
)
~~~

Explain why the override no longer points to the right attribute. Fix it to:

~~~java
@AttributeOverride(
    name = "position.latitude",
    column = @Column(name = "shipping_latitude")
)
~~~

The SQL column name does not need to change unless required by the business; only the Java path inside the annotation must match the current mapping.

## 19. Choosing Embedded Structures in Real Projects

When mapping a multi-level value structure, follow this sequence:

1. **Identify identity:** which parts are entities with separate identity/lifecycle, and which are purely values belonging to the owner?
2. **Draw the object tree:** write down exact field names and embedding levels; verify there are no recursive embedding cycles.
3. **Design the schema:** identify the owner table and physical column names of every basic leaf; watch repeated branches like shipping/billing.
4. **Declare @Embeddable and @Embedded:** choose field access or property access consistently.
5. **Override at usage sites:** use relative attribute names and dots for nested branches; explicitly declare important column metadata.
6. **Design nullability and validation:** which branches are required, which are optional, and is partial null allowed; combine Bean Validation with database constraints.
7. **Manage state:** replace value objects via the owner, understand dirty checking, avoid sharing mutable objects, and define equality.
8. **Write queries via Java paths:** use JPQL/Criteria based on attributes; index physical columns after flattening.
9. **Put schemas into migrations:** do not expect class edits to transform the database automatically; plan rollouts for legacy data.
10. **Run round-trip tests:** persist, flush, clear, reload, update nested fields, test nulls, and verify actual SQL.

A handy rule of thumb:

~~~text
@Embeddable                  → defines a value structure.
@Embedded                    → brings that structure into an owner.
Nested @Embedded             → creates multi-level nesting in Java.
@AttributeOverride           → overrides a basic property's column at the usage site.
name = "a.b.c"               → traverses embedded attributes a, b to leaf c.
@AssociationOverride         → overrides join info of an association inside an embeddable.
@ElementCollection           → stores multiple value objects in a collection table.
@EmbeddedId                  → uses an embeddable as a composite primary key, a distinct purpose.
~~~

**Conclusion:** mapping nested embedded structures preserves domain meaning in the Java model without forcing every value object into an entity and table. The aspects you must control are **attribute paths in overrides**, **column names when embedding repeatedly**, **null handling and database integrity**, and **update lifecycles through the owning entity**. Once these boundaries are clear, Java code stays organized into small, reusable value objects while the relational schema remains explicit, queryable, and operationally stable.
