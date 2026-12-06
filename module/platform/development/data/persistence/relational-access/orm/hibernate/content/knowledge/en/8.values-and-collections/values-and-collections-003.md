# Multi-Level Embedded Values and `null` Handling in Hibernate

In Hibernate/JPA, `@Embeddable` and `@Embedded` let you group related attributes into a **structured value** (*value object*) while still storing them in the owning entity's table. An embedded value can also contain **another embedded value**, creating a multi-level structure.

For example, a customer has a shipping address; the address includes street line, city, and geographic coordinates; the coordinates include latitude and longitude:

```text
Customer (entity)
└── shippingAddress: Address (@Embedded)
    ├── line1: String
    ├── city: String
    └── geo: GeoPoint (@Embedded)
        ├── latitude: BigDecimal
        └── longitude: BigDecimal
```

On the Java side, the model has multiple classes; in traditional `@Embedded` mapping, **all of these basic fields can still reside in the same row of the `customer` table**. What deserves special attention is that the database sees only individual columns and `NULL` values, whereas Java code distinguishes a `null` embedded object from an instantiated object whose components are `null`. That distinction cannot always be preserved when reading a row back from the database.

This lesson walks through mapping nested levels, naming columns, and `null` handling rules across Java, Hibernate, validation, and SQL schemas.

## 1. How do embedded values differ from entities?

An **entity** has its own identifier and is tracked by Hibernate in the persistence context. For example, `Customer` has primary key `id`.

An **embeddable** describes a group of attributes belonging to an entity:

- Does not have its own entity identifier simply because it is annotated with `@Embeddable`.
- Does not require a separate table in standard `@Embedded` mapping.
- Is saved, updated, and deleted according to the lifecycle of its containing entity.
- Can appear multiple times within an entity or be nested inside another embeddable.
- Can implement value rules like `equals()`/`hashCode()`, but identifying the data row still rests with the owning entity.

```mermaid
flowchart TD
    A["Customer @Entity<br/>id = 42"] --> B["Address @Embeddable<br/>shippingAddress"]
    B --> C["line1"]
    B --> D["city"]
    B --> E["GeoPoint @Embeddable<br/>geo"]
    E --> F["latitude"]
    E --> G["longitude"]
    A --> H["Table customer<br/>id, shipping_line1, shipping_city,<br/>shipping_latitude, shipping_longitude"]
```

Do not call `entityManager.persist(address)` for a simple embedded `Address`. The application persists or updates `Customer`, and Hibernate synchronizes the columns of `Address`/`GeoPoint` according to the mapping.

Distinguish this from `@ElementCollection`: if an entity holds a **list** of embedded values, JPA typically uses a separate collection table. The main focus of this lesson is a single `@Embedded` attribute with nested value levels inside it.

## 2. Complete example: `Customer → Address → GeoPoint`

The three classes below illustrate an entity owning two levels of embeddables. They use Jakarta Persistence and `BigDecimal` suitable for representing coordinates with fixed precision.

### 2.1. Innermost level: `GeoPoint`

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.math.BigDecimal;
import java.util.Objects;

@Embeddable
public class GeoPoint {

    @Column(name = "latitude", precision = 10, scale = 7)
    private BigDecimal latitude;

    @Column(name = "longitude", precision = 10, scale = 7)
    private BigDecimal longitude;

    protected GeoPoint() {
        // For Hibernate/JPA to instantiate the object when reading data.
    }

    public GeoPoint(BigDecimal latitude, BigDecimal longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }

    public BigDecimal getLatitude() {
        return latitude;
    }

    public BigDecimal getLongitude() {
        return longitude;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof GeoPoint)) return false;
        GeoPoint other = (GeoPoint) obj;
        return Objects.equals(latitude, other.latitude)
            && Objects.equals(longitude, other.longitude);
    }

    @Override
    public int hashCode() {
        return Objects.hash(latitude, longitude);
    }
}
```

`GeoPoint` has no `@Entity`, `@Id`, or dedicated repository. It simply represents two values.

`equals/hashCode` can be useful when comparing two value objects by content. When using `BigDecimal`, keep in mind that `BigDecimal.equals` considers `scale` as well (e.g., `1.0` differs from `1.00` under `equals`); if the domain needs to treat them as equal, normalize values or choose consistent equality rules. That is a domain decision, not an automatic mechanism of `@Embeddable`.

### 2.2. Middle level: `Address` containing `GeoPoint`

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import jakarta.persistence.Embedded;
import java.util.Objects;

@Embeddable
public class Address {

    @Column(name = "line1", length = 200)
    private String line1;

    @Column(name = "city", length = 100)
    private String city;

    @Embedded
    private GeoPoint geo;

    protected Address() {
    }

    public Address(String line1, String city, GeoPoint geo) {
        this.line1 = line1;
        this.city = city;
        this.geo = geo;
    }

    public String getLine1() {
        return line1;
    }

    public String getCity() {
        return city;
    }

    public GeoPoint getGeo() {
        return geo;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof Address)) return false;
        Address other = (Address) obj;
        return Objects.equals(line1, other.line1)
            && Objects.equals(city, other.city)
            && Objects.equals(geo, other.geo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(line1, city, geo);
    }
}
```

`Address` has a `geo` field that is also an embeddable. Thus, from the entity you can navigate the Java path `customer.getShippingAddress().getGeo().getLatitude()`, provided intermediate values are non-null.

### 2.3. Outer level: `Customer` containing `Address`

```java
import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "line1",
            column = @Column(name = "shipping_line1", length = 200)),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "shipping_city", length = 100)),
        @AttributeOverride(
            name = "geo.latitude",
            column = @Column(
                name = "shipping_latitude", precision = 10, scale = 7)),
        @AttributeOverride(
            name = "geo.longitude",
            column = @Column(
                name = "shipping_longitude", precision = 10, scale = 7))
    })
    private Address shippingAddress;

    protected Customer() {
    }

    public Customer(Long id, Address shippingAddress) {
        this.id = id;
        this.shippingAddress = shippingAddress;
    }

    public Long getId() {
        return id;
    }

    public Address getShippingAddress() {
        return shippingAddress;
    }

    public void changeShippingAddress(Address shippingAddress) {
        this.shippingAddress = shippingAddress;
    }
}
```

`@Embedded` states that `Address` is an embedded value in `Customer`. `@AttributeOverrides` names the columns in **the final containing table**. The strings `"geo.latitude"` and `"geo.longitude"` are **nested property paths**, not column names with dots.

Java example:

```java
GeoPoint coordinates = new GeoPoint(
    new BigDecimal("10.7769000"),
    new BigDecimal("106.7009000")
);

Address address = new Address(
    "12 Nguyen Hue",
    "Ho Chi Minh City",
    coordinates
);

Customer customer = new Customer(42L, address);
entityManager.persist(customer);
```

The target table can be created equivalently as:

```sql
CREATE TABLE customer (
    id                  BIGINT PRIMARY KEY,
    shipping_line1      VARCHAR(200),
    shipping_city       VARCHAR(100),
    shipping_latitude   NUMERIC(10, 7),
    shipping_longitude  NUMERIC(10, 7)
);
```

A single row of data:

| `id` | `shipping_line1` | `shipping_city` | `shipping_latitude` | `shipping_longitude` |
|---:|---|---|---:|---:|
| 42 | 12 Nguyen Hue | Ho Chi Minh City | 10.7769000 | 106.7009000 |

**There are three Java classes, yet still only one row in the `customer` table.** Nested levels do not automatically create foreign keys, primary keys, or a `geo_point` table.

## 3. How does multi-level mapping work?

When bootstrapping the persistence unit, Hibernate reads metadata from `@Entity`, `@Embedded`, and `@Embeddable` to determine the set of attributes that can be persisted to the database.

In the example above:

```text
Customer.id                              -> customer.id
Customer.shippingAddress.line1           -> customer.shipping_line1
Customer.shippingAddress.city            -> customer.shipping_city
Customer.shippingAddress.geo.latitude    -> customer.shipping_latitude
Customer.shippingAddress.geo.longitude   -> customer.shipping_longitude
```

Note the two namespaces:

1. **Java path** used in the domain and JPQL: `shippingAddress.geo.latitude`.
2. **SQL column name** used in the database: `shipping_latitude`.

Final column naming may also be affected by physical naming strategies, identifier quoting, and the Hibernate Dialect. Using explicit `@Column`/`@AttributeOverride` clarifies mapping intent, though you should check the project's actual naming conventions.

Hibernate tracks the entity's attributes and synchronizes them via `flush`/transaction. Replacing an embedded value can lead to updating the corresponding columns in the owning entity's table; there is no separate `INSERT` for a single embeddable.

## 4. `@AttributeOverride` with multi-level structures

When an embeddable is used in multiple places, default column names can collide. For example, `Customer` has both a shipping address and a billing address:

```java
@Embedded
private Address shippingAddress;

@Embedded
private Address billingAddress;
```

Both `Address` fields share `line1`, `city`, `geo.latitude`, and `geo.longitude`. If Hibernate infers the same column names for both sites, a duplicate column mapping error or unintended mapping can occur.

### 4.1. Overriding each embedded site independently

A clear approach is to name each site explicitly:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "line1",
        column = @Column(name = "shipping_line1")),
    @AttributeOverride(
        name = "city",
        column = @Column(name = "shipping_city")),
    @AttributeOverride(
        name = "geo.latitude",
        column = @Column(name = "shipping_latitude")),
    @AttributeOverride(
        name = "geo.longitude",
        column = @Column(name = "shipping_longitude"))
})
private Address shippingAddress;

@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "line1",
        column = @Column(name = "billing_line1")),
    @AttributeOverride(
        name = "city",
        column = @Column(name = "billing_city")),
    @AttributeOverride(
        name = "geo.latitude",
        column = @Column(name = "billing_latitude")),
    @AttributeOverride(
        name = "geo.longitude",
        column = @Column(name = "billing_longitude"))
})
private Address billingAddress;
```

The `customer` table then has two independent groups of columns, even though they use the same `Address` Java class. The code snippet shows the mapping inside the entity; include imports such as `Embedded`, `AttributeOverrides`, `AttributeOverride`, and `Column` as in earlier examples.

### 4.2. Paths in `@AttributeOverride`

For two levels of embeddables:

```text
Address
└── geo: GeoPoint
    └── latitude
```

When placing the override on the `Address` field embedded in `Customer`:

```java
@AttributeOverride(
    name = "geo.latitude",
    column = @Column(name = "shipping_latitude")
)
```

The `name` value starts **inside the embeddable being overridden**. Do not write `name = "shippingAddress.geo.latitude"` directly on the `shippingAddress` field itself, because that is not the correct relative path at that position.

If you want to override right on the `geo` field inside `Address`, the path can just be `"latitude"`:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "latitude",
        column = @Column(name = "address_latitude")),
    @AttributeOverride(
        name = "longitude",
        column = @Column(name = "address_longitude"))
})
private GeoPoint geo;
```

This suits cases where every place using `Address` shares the same column names for `geo`. If an entity embeds multiple `Address` fields into the same table, name collisions still need to be resolved at those corresponding sites.

### 4.3. Column names and naming strategies

Hibernate can use an implicit naming strategy and a physical naming strategy to derive column names from property paths. However, whether "parent attribute names are included in the column name" depends on the chosen strategy. If the database has an existing schema or column names must stay stable across application versions, explicit overrides are usually easier to follow than relying on inferred names.

A common mistake is renaming `geo` to `coordinates` in Java without noticing that `@AttributeOverride(name = "geo.latitude")` annotations must be updated to the new path.

## 5. `null` at each level carries a different meaning

This is the core issue with multi-level embedded values. Consider three Java states:

**State A — No address:**

```java
Customer c = new Customer(42L, null);
```

**State B — Has `Address` without coordinates:**

```java
Customer c = new Customer(
    42L,
    new Address("12 Nguyen Hue", "Ho Chi Minh City", null)
);
```

**State C — Has `GeoPoint` with both inner fields `null`:**

```java
Customer c = new Customer(
    42L,
    new Address(
        "12 Nguyen Hue",
        "Ho Chi Minh City",
        new GeoPoint(null, null)
    )
);
```

These states are distinct in Java, yet when written to a table under a flat-column model, some columns can produce identical representations.

| Java state | `shipping_line1` | `shipping_city` | `shipping_latitude` | `shipping_longitude` |
|---|---|---|---|---|
| A: `shippingAddress == null` | `NULL` | `NULL` | `NULL` | `NULL` |
| B: `shippingAddress != null`, `geo == null` | Has value | Has value | `NULL` | `NULL` |
| C: `geo = new GeoPoint(null, null)` | Has value | Has value | `NULL` | `NULL` |

**B and C can become the exact same SQL row.** When reading back, Hibernate has no separate column indicating whether `geo` was previously `null` or an object with two `null` fields.

This leads to an important design rule: **do not rely on the difference between "no embeddable" and "completely empty embeddable" if the storage model lacks the information to distinguish them**.

### 5.1. When all columns of an embeddable are `NULL`

In traditional Hibernate configurations, a group of embedded columns that are all `NULL` may be materialized as a `null` embeddable attribute when loaded from the database. Specific behavior can depend on Hibernate version, embeddable type, instantiator, and mapping details.

Example:

```java
Customer loaded = entityManager.find(Customer.class, 42L);

// Do not assume getShippingAddress() is always non-null.
Address address = loaded.getShippingAddress();
```

JPA does not provide a default column marking whether an embedded object is present or not. Therefore, do not design domain logic that depends on Hibernate strictly preserving an empty instance with all-`null` fields across a database round-trip.

With multi-level embedded fields, this issue occurs **at each level**: `Address` may have data while `GeoPoint` has all-`NULL` columns, which can result in `address.getGeo() == null` after loading.

### 5.2. When only some columns are `NULL`

Suppose the address columns have `shipping_line1 = '12 Nguyen Hue'` but `shipping_city = NULL`. The database now represents an **incomplete** address. If the domain requires a city, this is an invalid state that should be prevented with validation and constraints.

Similarly, `shipping_latitude = 10.7769` with `shipping_longitude = NULL` can represent a coordinate missing its counterpart. Hibernate does not automatically understand the rule "both values must exist together or be absent together"; enforcing such rules must be expressed in the domain and schema.

### 5.3. Why `@Embedded` is not the same as `Optional<Address>`

Do not arbitrarily declare an entity field as `Optional<Address>` to solve nullability. `Optional` is primarily a Java API type for representing possibly absent results; it is not a guarantee that Hibernate/JPA will provide stable direct mapping for every `@Embedded Optional<T>` field.

A simpler approach is to keep the `Address shippingAddress` field nullable and provide an appropriate accessor method:

```java
public java.util.Optional<Address> shippingAddress() {
    return java.util.Optional.ofNullable(shippingAddress);
}
```

Here, the Hibernate-mapped field remains `Address`, while the method returning `Optional` is a convenience API for business code.

## 6. Safe access when levels can be `null`

The following code can throw a `NullPointerException`:

```java
BigDecimal latitude = customer
    .getShippingAddress()
    .getGeo()
    .getLatitude();
```

If there is no address or no coordinates yet, an intermediate getter returns `null`.

### 6.1. Checking level by level

```java
Address address = customer.getShippingAddress();

if (address != null) {
    GeoPoint geo = address.getGeo();

    if (geo != null && geo.getLatitude() != null) {
        BigDecimal latitude = geo.getLatitude();
        System.out.println(latitude);
    }
}
```

### 6.2. Returning a potentially absent value

```java
public static java.util.Optional<BigDecimal> latitudeOf(Customer customer) {
    return java.util.Optional.ofNullable(customer)
        .map(Customer::getShippingAddress)
        .map(Address::getGeo)
        .map(GeoPoint::getLatitude);
}
```

When used:

```java
BigDecimal latitude = latitudeOf(customer).orElse(null);
```

This snippet only handles absence at the **Java layer**; it does not change how Hibernate stores `NULL` in the database.

### 6.3. "Null Object" is not always appropriate

You could create an `Address.empty()` or `GeoPoint.unknown()` to avoid null checks. However, you must determine whether that empty object:

- Has distinct domain semantics.
- Can be persisted and read back without losing the "initialized" distinction.
- Is compatible with constraints and how Hibernate reconstructs embeddables.

If all properties of an empty object are written as SQL `NULL`, the distinction can be lost. Returning a synthetic object like `GeoPoint(0, 0)` is also unsuitable if `(0, 0)` is a valid geographic coordinate rather than an "unknown" sentinel.

## 7. Designing null rules: fully optional or strictly complete?

There is no single null rule suited to every embeddable. Start from the domain meaning and reflect it into Java and SQL.

### 7.1. When the address is optional

A new customer may not have a shipping address yet:

```text
shippingAddress = null
  -> address columns are allowed to be NULL
```

When an address is present, the domain may require `line1` and `city` to be non-null, while `geo` can still be absent.

For this case, Bean Validation can be used:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;

// Inside Customer:
@Valid
@Embedded
private Address shippingAddress;

// Inside Address:
@NotBlank
private String line1;

@NotBlank
private String city;

@Valid
@Embedded
private GeoPoint geo;
```

`@Valid` instructs validation to cascade into the nested object when validation is triggered. If `shippingAddress == null`, cascade validation does not treat it as an error; to make the address mandatory, add `@NotNull` on the corresponding field.

Validation annotations like `@NotBlank` require a Jakarta Bean Validation implementation and an appropriate validation trigger mechanism. **Do not treat validation annotations as a complete replacement for database constraints.**

### 7.2. When the address is mandatory

If every customer must have an address, the model can declare:

```java
@NotNull
@Valid
@Embedded
private Address shippingAddress;
```

And inside `Address`:

```java
@NotBlank
private String line1;

@NotBlank
private String city;
```

In the database, add corresponding constraints on the required columns:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    shipping_line1 VARCHAR(200) NOT NULL,
    shipping_city VARCHAR(100) NOT NULL,
    shipping_latitude NUMERIC(10, 7),
    shipping_longitude NUMERIC(10, 7)
);
```

Placing `@Column(nullable = false)` on necessary fields documents schema requirements; actual `NOT NULL` constraints in the database protect data across all write paths, including direct SQL outside Hibernate.

### 7.3. The "all-or-nothing" case

Another requirement: if an address exists, both the street line and city must be present; if there is no address yet, both columns are allowed to be `NULL`.

In PostgreSQL and DBMSs supporting similar `CHECK` constraints, you can use:

```sql
ALTER TABLE customer
ADD CONSTRAINT ck_shipping_address_complete
CHECK (
    (shipping_line1 IS NULL AND shipping_city IS NULL)
    OR
    (shipping_line1 IS NOT NULL AND shipping_city IS NOT NULL)
);
```

This prevents the "address present but missing one of the two parts" state at the SQL level. If strings must also not be empty or whitespace-only, add appropriate checks. `NOT NULL` only checks for `NULL`; it does not forbid empty strings.

For optional coordinates, the latitude/longitude pair can be constrained similarly:

```sql
ALTER TABLE customer
ADD CONSTRAINT ck_shipping_geo_pair
CHECK (
    (shipping_latitude IS NULL AND shipping_longitude IS NULL)
    OR
    (shipping_latitude IS NOT NULL AND shipping_longitude IS NOT NULL)
);
```

To validate coordinate ranges, you can add:

```sql
ALTER TABLE customer
ADD CONSTRAINT ck_shipping_latitude_range
CHECK (
    shipping_latitude IS NULL
    OR shipping_latitude BETWEEN -90 AND 90
);

ALTER TABLE customer
ADD CONSTRAINT ck_shipping_longitude_range
CHECK (
    shipping_longitude IS NULL
    OR shipping_longitude BETWEEN -180 AND 180
);
```

The DDLs above are illustrative. Adapt them to your DBMS, dialect, migration tool, and project data rules.

## 8. Differences between Java null and SQL NULL

Suppose you execute:

```java
Customer customer = entityManager.find(Customer.class, 42L);
customer.changeShippingAddress(null);
```

Inside a valid transaction, when Hibernate flushes changes, the embedded value's columns can be updated to `NULL`:

```sql
UPDATE customer
SET shipping_line1 = NULL,
    shipping_city = NULL,
    shipping_latitude = NULL,
    shipping_longitude = NULL
WHERE id = 42;
```

The exact SQL generated by Hibernate may differ, for instance updating additional columns depending on dirty checking/dynamic update configuration. The point to understand is that **there is no separate "Address record" to delete** when using `@Embedded` in the same table.

Conversely, when reading back all-`NULL` address columns, there is no default flag indicating whether the previous Java write used `shippingAddress = null` or `new Address(null, null, null)`.

| Concept | In Java | In flat-table SQL |
|---|---|---|
| No address object | `shippingAddress == null` | Address columns are typically `NULL` |
| Address object, all fields null | `new Address(null, null, null)` | Can also be all `NULL` columns |
| Address present, no coordinates | `address.getGeo() == null` | Both coordinate columns are typically `NULL` |
| GeoPoint with two null fields | `new GeoPoint(null, null)` | Both coordinate columns are also `NULL` |
| Coordinate pair present | `new GeoPoint(lat, lon)` | Both columns hold concrete values |

To preserve distinctions between Java states with identical representations, add **stored state information** or change the model.

### 8.1. Using a presence state column when differentiation is truly needed

If the business requires distinguishing "address not yet declared" from "address declared but data currently empty", one solution is storing explicit state information.

Conceptual example:

```sql
ALTER TABLE customer
ADD COLUMN shipping_address_state VARCHAR(20) NOT NULL
DEFAULT 'ABSENT';
```

Domain values might be `ABSENT`, `DRAFT`, `COMPLETE`. The Java object should have a corresponding status field and check it alongside the address fields.

Note: merely adding a flag **on the entity** does not make Hibernate keep an empty `Address` instance after loading. The flag helps the application **know the domain meaning** and reconstruct DTOs/value objects when needed; how an embeddable is instantiated from all-`NULL` columns still depends on mapping/provider behavior.

If the existence and independent lifecycle of a "draft address" carry strong domain meaning, an `AddressRecord` entity with its own key and a `@OneToOne`/`@ManyToOne` relationship may fit better than forcing all state into a flat embeddable.

## 9. JPQL/HQL queries across multiple embedded levels

JPQL uses entity names and Java property paths, not SQL column names.

With `Customer.shippingAddress.geo.latitude`:

```java
List<Customer> customers = entityManager.createQuery(
    "select c from Customer c " +
    "where c.shippingAddress.city = :city",
    Customer.class
)
.setParameter("city", "Ho Chi Minh City")
.getResultList();
```

Hibernate can generate semantically equivalent SQL for the condition:

```sql
SELECT ...
FROM customer c
WHERE c.shipping_city = ?;
```

Filtering on nested values:

```java
List<Customer> inNorth = entityManager.createQuery(
    "select c from Customer c " +
    "where c.shippingAddress.geo.latitude > :minimum",
    Customer.class
)
.setParameter("minimum", new BigDecimal("10.0"))
.getResultList();
```

### 9.1. Checking null in JPQL

To find customers without a shipping city:

```java
List<Customer> noCity = entityManager.createQuery(
    "select c from Customer c " +
    "where c.shippingAddress.city is null",
    Customer.class
).getResultList();
```

The predicate here checks the **basic attribute** `city`, corresponding to one SQL column. The condition matches both rows with completely empty addresses and rows missing the city.

If you want to find customers with **no address columns set**, you can filter on the basic attributes:

```java
List<Customer> noAddressColumns = entityManager.createQuery(
    "select c from Customer c " +
    "where c.shippingAddress.line1 is null " +
    "and c.shippingAddress.city is null " +
    "and c.shippingAddress.geo.latitude is null " +
    "and c.shippingAddress.geo.longitude is null",
    Customer.class
).getResultList();
```

This is a definition based on **column values**; it does not prove Java previously set `shippingAddress = null`. Furthermore, with data allowing all-null fields as a "draft address" state, this condition will not distinguish "draft" from "absent".

Do not rely on writing `c.shippingAddress is null` as a portable check for the entire embeddable without verifying support and semantics on your specific provider and Hibernate version. Whole-embeddable comparisons may have limitations or different rules from basic attribute comparisons.

### 9.2. Criteria API

You can traverse each level in the Criteria API:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Customer> query = cb.createQuery(Customer.class);
Root<Customer> root = query.from(Customer.class);

query.select(root).where(
    cb.equal(
        root.get("shippingAddress").get("city"),
        "Ho Chi Minh City"
    )
);

List<Customer> result =
        entityManager.createQuery(query).getResultList();
```

To use this snippet, the application needs to import `CriteriaBuilder`, `CriteriaQuery`, and `Root` from `jakarta.persistence.criteria`. With a generated metamodel, metamodel attributes can reduce typos from String property names.

## 10. Updating multi-level embedded values

### 10.1. Replacing the whole value object

An easy-to-follow design is creating a new `Address` when changes occur:

```java
Customer customer = entityManager.find(Customer.class, 42L);

GeoPoint newLocation = new GeoPoint(
    new BigDecimal("10.7800000"),
    new BigDecimal("106.6900000")
);

Address newAddress = new Address(
    "45 Le Loi",
    "Ho Chi Minh City",
    newLocation
);

customer.changeShippingAddress(newAddress);
```

If the entity is managed inside a transaction, Hibernate can detect the change and synchronize the appropriate columns at flush time.

Replacing the entire value object helps avoid mutable `Address`/`GeoPoint` objects being accidentally shared across multiple entities. It also lets constructors/factories enforce invariants such as "latitude and longitude must both be present or both absent."

### 10.2. Replacing only the inner level

If you want to change coordinates while keeping the street/city details, you can rebuild `Address` with the same basic data:

```java
Address oldAddress = customer.getShippingAddress();

if (oldAddress != null) {
    Address updated = new Address(
        oldAddress.getLine1(),
        oldAddress.getCity(),
        new GeoPoint(
            new BigDecimal("10.7800000"),
            new BigDecimal("106.6900000")
        )
    );

    customer.changeShippingAddress(updated);
}
```

This pattern fits when you intentionally design semantically immutable value objects. If you use setters to mutate `customer.getShippingAddress().getGeo().setLatitude(...)` directly, you must check for null at every level and ensure Hibernate detects changes on the relevant data types; for standard basic types Hibernate has dirty checking, but shared mutable objects should not be overused.

### 10.3. Setting `Address` to `null` is a data change

```java
customer.changeShippingAddress(null);
```

On the next sync, Hibernate must reflect the absence of the embedded value into the corresponding columns, within existing constraint limits. If the database marks `shipping_line1 NOT NULL`, the operation will be rejected when required columns are set to `NULL`. This is a **mismatch between Java nullability policy and schema** that must be resolved before deployment.

### 10.4. Do not use `merge` as a way to "patch nulls"

`EntityManager.merge` handles detached entity state according to JPA rules. It is not a tool to guarantee "do not write null fields". If a detached object has `shippingAddress = null`, depending on mapping and data, `merge` may sync that absence onto the managed entity.

When performing partial updates from HTTP PATCH or input forms, clearly distinguish:

- Field **omitted from the payload**: keep the old value.
- Field **explicitly sent as `null`**: clear the value if allowed.
- Field **sent with a concrete object**: update according to domain rules.

You cannot distinguish these three states using a regular DTO with nullable fields alone if the transport layer does not track whether a field was present in the request.

## 11. Multi-level validation and order of data checks

Suppose the business rules are:

- `shippingAddress` may be absent.
- If `shippingAddress` is present, `line1` and `city` must have content.
- `geo` may be absent.
- If `geo` is present, both coordinate values must exist together and lie within valid ranges.

Validation cascade can be used:

```java
// Inside Customer:
@Valid
@Embedded
private Address shippingAddress;

// Inside Address:
@NotBlank
private String line1;

@NotBlank
private String city;

@Valid
@Embedded
private GeoPoint geo;

// Inside GeoPoint:
@NotNull
@DecimalMin("-90.0")
@DecimalMax("90.0")
private BigDecimal latitude;

@NotNull
@DecimalMin("-180.0")
@DecimalMax("180.0")
private BigDecimal longitude;
```

`@NotBlank`, `@NotNull`, `@DecimalMin`, and `@DecimalMax` belong to `jakarta.validation.constraints`. `@Valid` belongs to `jakarta.validation`.

If a `GeoPoint` is present, validation descends into `latitude`/`longitude`. If `geo == null` and there is no `@NotNull` on `geo`, the validator can skip the absent object, matching the "optional coordinates" requirement.

Layers of data protection play complementary roles:

| Layer | Example | Guarantee |
|---|---|---|
| Value object constructor/factory | Rejects coordinates missing one component | Protects data created via domain APIs |
| Bean Validation | `@Valid`, `@NotBlank`, `@NotNull` | Catches invalid data before or during the persist cycle when enabled |
| JPA Mapping | `@Column(nullable = false)` | Declares schema intent, may affect DDL/checks depending on provider |
| SQL Constraints | `NOT NULL`, `CHECK` | Protects data even when written directly outside the application |
| Migration | Synchronizes columns and constraints across environments | Keeps deployed schema aligned with the chosen model |

Do not let all rules rely solely on Java validators if the database is also written to by jobs, APIs, or admin tools.

## 12. Risks of overly deep embedded structures

Two or three embedded levels are often appropriate when each level is a clearly meaningful value group. Too many levels can cause issues:

1. **Long paths:** `customer.getProfile().getContact().getAddress().getGeo().getLatitude()` requires null checks at many points.
2. **Column name collisions:** reusing the same embeddable multiple times can require many `@AttributeOverride` entries.
3. **Hard-to-manage nullability rules:** unclear which level may be absent and which level requires all fields.
4. **Risky migrations:** changing the Java structure can affect many column names or mapping paths.
5. **Limits of flat tables:** columns keep growing with many groups of `NULL` columns; relationships or collections may be more suitable.
6. **Over-reuse:** two value objects sharing a class but differing in nullability rules or lifecycle may need to be split into separate types/domains.

For instance, if `GeoPoint` appears in `ShippingAddress`, `BillingAddress`, and `WarehouseAddress`, check whether all three share the same semantics and constraints before sharing one class and mapping set.

Signs to reconsider the design are when an "embedded value group" needs:

- Its own primary key or version.
- To be referenced from multiple other entities via foreign keys.
- An independent lifecycle from the parent entity.
- A list of many elements or its own change history.

In such cases, an `@Entity` + relationship model, or `@ElementCollection` if suitable, can represent the data structure better.

## 13. Hibernate version issues and empty embeddable creation

Hibernate has had different embeddable instantiation mechanisms across versions. Certain implementation properties and features were previously used to influence how the provider constructs an embedded object when all columns are `NULL`. Do not assume an old property still works or that a specific behavior is a Jakarta Persistence standard across all versions.

Some modern Hibernate versions allow customizing how embeddables are instantiated (*embeddable instantiator*) when needed, but this is a Hibernate-specific extension and must be checked against the exact running version. If the application needs to distinguish an absent object from an empty object **at the business level**, adding state data in the schema/domain is usually clearer and more durable than relying on provider object-creation mechanics.

Similarly, support for Java `record` types or special constructors on `@Embeddable` varies by Hibernate version and JPA portability. The examples in this lesson use regular Java classes with no-arg constructors to express mappings broadly applicable across setups.

## 14. Distinguishing nested embeddables from JSON, relationships, and collections

| Storage approach | Java example | Typical SQL representation | When appropriate |
|---|---|---|---|
| Single `@Embedded` | `Customer.address` | Columns of `customer` | Structured value whose lifecycle is tied to the entity |
| Nested `@Embedded` | `Customer.address.geo` | Flat columns of `customer` | Multi-level grouping with infrequent structural changes |
| `@ElementCollection` of embeddable | `Customer.previousAddresses` | A collection table | Multiple elements without independent entity identity |
| `@OneToOne` to entity | `Customer.addressRecord` | Related table with FK | Object with independent lifecycle/identity |
| JSON column | `Customer.extraSettings` | A JSON/JSONB column depending on DBMS | Flexible document/structured data when dialect supports it |

Do not infer that **multiple Java levels** means **multiple SQL tables**. With standard embedded values, the class structure and database structure are two different models: classes can be deeply nested while columns are flattened into the entity's table.

When using `@ElementCollection` with embeddables, column naming and null issues still require design, but the collection has its own table and lifecycle, so querying, updating, and constraints differ from a direct `@Embedded`.

## 15. Diagnosing common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `NullPointerException` when accessing `address.geo.latitude` | `address` or `geo` can be `null` after loading | Check at each level; design an explicit absence API |
| Embedded object was empty before saving but became `null` after reading back | Related columns are all SQL `NULL`, with no separate presence marker | Decide if distinguishing is needed; add stored state if necessary |
| Hibernate reports duplicate column names when embedding two `Address` fields | Two embeddables map to the same columns | Use `@AttributeOverrides` at each site or change naming strategy |
| Override path not recognized | Mistyped `"geo.latitude"` or renamed Java field | Fix relative path to match the embeddable structure |
| `NOT NULL` violation when clearing address | Database forbids `NULL` while Java allows `shippingAddress = null` | Align domain and constraints; migrate schema if requirements change |
| Coordinates have latitude but null longitude | Missing validation across the pair | Domain validation and SQL `CHECK` constraint |
| JPQL query fails to find property | Using SQL column name instead of Java path | Write `c.shippingAddress.geo.latitude` |
| Updating from DTO wipes old address | Missing DTO field interpreted as `null` and overwritten | Distinguish absent fields from explicit nulls in partial updates |
| Renaming Java property breaks queries or overrides | Mapping still points to old path | Synchronize annotations, repositories, and JPQL |
| Schema validator reports column mismatch | Inferred column name/type differs from existing DDL | Check naming strategy, overrides, migrations, and dialect |

A practical diagnostic sequence:

1. Check the Java object's state at each level before persisting or flushing.
2. Inspect `@Embedded` mappings and `@AttributeOverride` annotations to locate target columns.
3. Query actual column values via SQL.
4. Distinguish missing data from embeddable initialization behavior on read.
5. Verify that constraints, validation, and "all-or-absent" rules are aligned.
6. If the issue appeared only after a Hibernate upgrade, check behavioral differences in that specific version.

Avoid concluding that `@Embedded` "loses data" merely because a getter returns `null`. Inspect the **column values** and how the application interprets their meaning.

## 16. Practice exercise: multi-level contact information

Problem: each `Employee` has optional contact information. Contact contains an email and an address; the address contains geographic coordinates. Desired database layout:

```text
employee
  id
  contact_email
  contact_street
  contact_city
  contact_latitude
  contact_longitude
```

A Java model:

```java
@Embeddable
public class ContactDetails {
    private String email;

    @Embedded
    private Address address;
}

@Entity
public class Employee {
    @Id
    private Long id;

    @Embedded
    private ContactDetails contact;
}
```

`Address` here is the class containing `line1`, `city`, and `GeoPoint geo` introduced earlier; add constructors, accessors, and appropriate mappings in real application code.

### Requirements

1. Configure column names `contact_email`, `contact_street`, `contact_city`, `contact_latitude`, `contact_longitude` using overrides.
2. Allow `Employee.contact = null`, but when `contact` exists, email must not be blank.
3. If the address has coordinates, latitude and longitude must exist together.
4. Write a JPQL query to find employees with `contact.address.city = "Da Nang"`.
5. Explain why `contact = null` and `new ContactDetails(null, null)` can read back identically if all related SQL columns are `NULL`.

### Solution hints

Place overrides on the `contact` field in `Employee`:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "email",
        column = @Column(name = "contact_email")),
    @AttributeOverride(
        name = "address.line1",
        column = @Column(name = "contact_street")),
    @AttributeOverride(
        name = "address.city",
        column = @Column(name = "contact_city")),
    @AttributeOverride(
        name = "address.geo.latitude",
        column = @Column(name = "contact_latitude")),
    @AttributeOverride(
        name = "address.geo.longitude",
        column = @Column(name = "contact_longitude"))
})
private ContactDetails contact;
```

For email, use `@Valid` on `Employee.contact` and `@NotBlank` on `ContactDetails.email`. To cascade validation into `ContactDetails.address` and `Address.geo`, add `@Valid` on the corresponding fields. To constrain the coordinate pair, use `@NotNull` on each value inside `GeoPoint` (when the `geo` object is present) and an SQL constraint enforcing all-present or all-absent.

JPQL:

```java
List<Employee> employees = entityManager.createQuery(
    "select e from Employee e " +
    "where e.contact.address.city = :city",
    Employee.class
).setParameter("city", "Da Nang")
 .getResultList();
```

For requirement 5, if all `contact_*` columns are `NULL`, SQL has no default column distinguishing whether the `ContactDetails` object was instantiated in Java or not. If that distinction must persist long-term, store additional state in the schema/domain and decide how to reconstruct the object on read.

## 17. Key principles to remember

- **`@Embeddable` can contain another `@Embedded`**, creating a multi-level embedded value model without necessarily creating extra tables.
- **Java paths and SQL column names are two different things.** Use `@AttributeOverride` with nested paths like `"geo.latitude"` when renaming columns.
- **Sharing the same embeddable in multiple places** requires handling potential column name collisions.
- **`null` can occur at multiple levels:** the whole `Address`, an inner `GeoPoint`, or individual fields of `GeoPoint`.
- **Different Java objects can produce the same SQL representation.** In particular, a completely empty embeddable has no default presence flag.
- **Do not assume Hibernate will reconstruct an empty embedded object in its exact original Java form** when all of its columns are `NULL`.
- **Define nullability policies from the domain**, then reflect them consistently in constructors/factories, Bean Validation, mappings, and database constraints.
- **Accessing nested values must handle nullability at intermediate levels** to avoid `NullPointerException`.
- **Changing an embedded value changes columns of the owning entity**; perform changes within an appropriate transaction and persistence context lifecycle.
- **When independent identity or lifecycle is needed**, consider an entity/relationship instead of nesting embeddables too deeply.

A sustainable approach is to model clearly: **which level is a meaningful value, which level is allowed to be absent, and what information must survive writing to and reading from the database**. Only then choose annotations, override paths, and constraints. When these decisions are consistent, Hibernate can map multi-level value objects cleanly without making the meaning of `null` ambiguous.
