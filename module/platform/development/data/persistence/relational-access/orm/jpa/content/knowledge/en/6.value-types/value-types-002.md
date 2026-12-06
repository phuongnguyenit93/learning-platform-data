# Embedding Value Objects with `@Embeddable` and `@Embedded`

In object-oriented design, not every class represents an entity with its own identity. An address, a date range, a monetary amount, or geographic coordinates are typically identified by **the values of their attributes**, rather than by an independent primary key. Such objects are called **value objects**.

JPA provides `@Embeddable` and `@Embedded` to represent value objects as **part of the state of their owning entity**. This is an important technique in relational mapping: we keep a structured, domain-meaningful Java model while the values are still stored in columns of the corresponding table.

For example, instead of giving the `Customer` entity three loose fields `shippingStreet`, `shippingCity`, and `shippingCountryCode`, we create an `Address` class with fields `street`, `city`, and `countryCode`. `Customer` owns an `Address`, and JPA maps the address attributes into columns of the customer's own table.

Key points:

- **`@Embeddable`** marks a value type that can be embedded.
- **`@Embedded`** marks an attribute using that value type inside an entity or another embeddable.
- **An embeddable is not an entity**: it has no independent persistence identity and is not managed standalone via `EntityManager.persist` or `find`.
- When embedding a single value inside an entity, the embeddable's columns typically reside in the **same table as the owning entity**. When used in an `@ElementCollection`, the values can be stored in a **collection table**.
- When an entity changes its embedded value, the provider synchronizes the change as part of the entity's state according to transaction and dirty-checking rules.

## 1. From a Flat Model to Value Objects

Consider a model storing orders with a shipping address.

### Flat Design

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    private String shippingStreet;
    private String shippingCity;
    private String shippingCountryCode;

    // ...
}
```

This approach works, but mixes address responsibilities into the entity. If multiple entities such as `Customer`, `Warehouse`, and `PurchaseOrder` all need an address, it becomes easy to duplicate both the field group and validation logic.

### Value Object Design

```java
@Embeddable
public class Address {
    private String street;
    private String city;
    private String countryCode;

    // Constructor, getters, and validation rules...
}

@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @Embedded
    private Address shippingAddress;

    // ...
}
```

This is a **composition** relationship: `PurchaseOrder` has an `Address` as part of its own data. `Address` does not have a standalone record just to carry an identifier and does not need a separate repository.

```mermaid
flowchart TB
    A["PurchaseOrder (Entity)"]
    B["id: Long (@Id)"]
    C["shippingAddress: Address (@Embedded)"]
    D["street: String"]
    E["city: String"]
    F["countryCode: String"]
    G[("purchase_orders<br/>id, shipping_street,<br/>shipping_city, shipping_country_code")]

    A --> B
    A --> C
    C --> D
    C --> E
    C --> F
    A -->|"JPA maps"| G
```

A common misconception is that every Java class must correspond to a table. **JPA does not require that**: an entity can contain multiple embeddables, all contributing columns to a single table.

## 2. Roles of `@Embeddable` and `@Embedded`

### 2.1. `@Embeddable` Describes an Embeddable Type

The `jakarta.persistence.Embeddable` annotation is placed on the class containing attributes that JPA can map:

```java
package example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.util.Objects;

@Embeddable
public class Address {
    @Column(name = "street", length = 200, nullable = false)
    private String street;

    @Column(name = "city", length = 100, nullable = false)
    private String city;

    @Column(name = "country_code", length = 2, nullable = false)
    private String countryCode;

    protected Address() {
        // Required for JPA provider.
    }

    public Address(String street, String city, String countryCode) {
        if (street == null || street.isBlank()) {
            throw new IllegalArgumentException("Street is required");
        }
        if (city == null || city.isBlank()) {
            throw new IllegalArgumentException("City is required");
        }
        if (countryCode == null || countryCode.length() != 2) {
            throw new IllegalArgumentException("Country code must have 2 letters");
        }
        this.street = street;
        this.city = city;
        this.countryCode = countryCode;
    }

    public String getStreet() {
        return street;
    }

    public String getCity() {
        return city;
    }

    public String getCountryCode() {
        return countryCode;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Address that)) return false;
        return Objects.equals(street, that.street)
            && Objects.equals(city, that.city)
            && Objects.equals(countryCode, that.countryCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(street, city, countryCode);
    }
}
```

This class illustrates a value object with a restricted-mutation interface:

1. Does not contain `@Entity`, `@Id`, or `@GeneratedValue`.
2. Has a `protected` no-arg constructor and non-`final` persistent fields for broad compatibility with typical embeddable class rules across JPA versions.
3. Provides a constructor that enforces business validation rules.
4. Exposes no public setters; the application replaces the entire object when changing the address.
5. Defines `equals` and `hashCode` by **attribute values**.

Having no setters does not make the class strictly immutable at the Java language level: the provider can still populate the fields. The object could also hold mutable references if a developer introduces them. For value objects, avoid unintended sharing or internal mutation of mutable references.

### 2.2. `@Embedded` Marks the Attribute Using the Value Object

```java
package example.domain;

import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String fullName;

    @Embedded
    private Address address;

    protected Customer() {
    }

    public Customer(String fullName, Address address) {
        this.fullName = fullName;
        this.address = address;
    }

    public Long getId() {
        return id;
    }

    public Address getAddress() {
        return address;
    }

    public void changeAddress(Address newAddress) {
        if (newAddress == null) {
            throw new IllegalArgumentException("Address is required");
        }
        this.address = newAddress;
    }
}
```

In Java, `Customer` has a field of type `Address`. In the database, JPA can store the three attributes of `Address` as columns `street`, `city`, and `country_code` on the `customers` table.

An illustrative SQL schema:

```sql
CREATE TABLE customers (
    id           BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name    VARCHAR(255),
    street       VARCHAR(200) NOT NULL,
    city         VARCHAR(100) NOT NULL,
    country_code VARCHAR(2)   NOT NULL
);
```

Identity column syntax varies by database management system; this is a conceptual example. A JPA provider does not necessarily generate tables automatically: tables may be created through migrations such as Flyway or Liquibase.

**Key point:** `Address` has no separate `addresses` table. It has no primary key or foreign key to an address table in this simple mapping. Values are stored directly in the customer's data row.

### 2.3. Must `@Embedded` Always Be Written?

For an attribute whose type is already annotated `@Embeddable`, JPA can infer the embedded mapping from metadata. Writing `@Embedded` explicitly is still useful because it makes intent clear in code and provides a convenient place for `@AttributeOverride` or `@AssociationOverride`.

Do not misunderstand `@Embedded` as a command to "automatically create a secondary table." It describes folding the value structure into the owner's mapping.

## 3. Nature of Ownership and Lifecycle

An embeddable has a lifecycle dependent on where it is embedded. It is not managed by the persistence context as **an independent entity**.

| Operation | Entity `Customer` | Embeddable `Address` |
|---|---|---|
| Has its own identity (`@Id`) | Yes | No |
| `EntityManager.persist` | Called on a new entity | Not called directly |
| `EntityManager.find` | Found by entity class and ID | Cannot be looked up by independent ID |
| `EntityManager.remove` | Can remove the entity | No independent remove operation |
| Stored state | Is the entity's state | Is part of the owner's persistent fields |
| Changing a value | Can mutate state of a managed entity | Typically replaced with a new value instance |

Example using a resource-local transaction in Java SE:

```java
EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();

    Address address = new Address(
        "12 Nguyen Hue", "Ho Chi Minh City", "VN"
    );
    Customer customer = new Customer("Minh Anh", address);

    em.persist(customer);  // Persists the entity and the address columns.
    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

The application only calls `em.persist(customer)`. The provider reads values from `customer.address` and synchronizes the corresponding columns in the `customers` row.

**Do not use:**

```java
Address address = new Address("A", "B", "VN");
em.persist(address);            // Invalid: Address is not an entity.
em.find(Address.class, 10L);    // Invalid: no entity identity.
```

There is no cascading mechanism between an owner and an embedded value like `CascadeType.PERSIST` as in entity-to-entity relationships; the embedded value is already part of the state persisted with the owner. Conversely, if an embeddable contains an association to another entity, that association still has its own cascade rules; this will be examined in an extension section.

## 4. What Happens When Modifying an Embedded Object?

Suppose a transaction loads a customer:

```java
Customer customer = em.find(Customer.class, customerId);
customer.changeAddress(
    new Address("28 Le Loi", "Da Nang", "VN")
);
```

If `customer` is **managed**, the provider detects that the entity's state changed and can generate an `UPDATE` on flush or commit:

```sql
UPDATE customers
SET street = ?, city = ?, country_code = ?
WHERE id = ?;
```

The illustrative SQL does not guarantee the exact set of columns or timing: the provider may update additional columns, perform optimistic locking, or use different SQL generation depending on configuration.

### 4.1. Replacing the Whole Object vs. Mutating Fields

With value objects, it is usually preferable to write:

```java
customer.changeAddress(
    new Address("5 Tran Phu", "Ha Noi", "VN")
);
```

instead of:

```java
customer.getAddress().setStreet("5 Tran Phu");
customer.getAddress().setCity("Ha Noi");
```

The reason is that address state may have invariants spanning multiple attributes. Creating a new value object validates the entire set of data inside the constructor.

JPA can also track changes on fields inside a mutable embeddable. However, exact detection capabilities and synchronization timing depend on the provider. Designing the value object to be immutable at the API level makes **whole-value replacement** easier to understand and control.

### 4.2. A Detached Owner Does Not Automatically Write Changes

```java
Customer customer = em.find(Customer.class, customerId);
em.detach(customer);

customer.changeAddress(new Address("9 Pasteur", "Da Lat", "VN"));
// customer is detached; this assignment does not automatically update the database.
```

To update, either reload the entity in a new transaction and call the business method, or use `merge` with the appropriate detached state:

```java
Customer managed = em.merge(customer);
// managed is the returned instance managed by the persistence context.
```

`merge` does not turn the original detached object itself into a managed one. Be mindful of the risk of overwriting newer data when synchronizing detached state, especially under concurrent updates.

### 4.3. Flush and Commit

`em.flush()` requests synchronizing the current state to the database within the transaction. `commit()` finalizes the transaction outcome. SQL for embedded values may be sent before commit, yet still be rolled back if the transaction aborts. Do not treat replacing `Address` as an independent transaction separate from the owning entity.

## 5. Embedding Multiple Objects of the Same Type in One Entity

A `PurchaseOrder` entity may have both a billing address and a shipping address:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Embedded
    private Address billingAddress;

    @Embedded
    private Address shippingAddress;

    protected PurchaseOrder() {}
}
```

If both embedded values share the same default column mappings `street`, `city`, and `country_code`, JPA will hit a **column name collision**. We need to specify the corresponding columns for each embedding site.

### 5.1. `@AttributeOverride`

The `@AttributeOverride` annotation overrides the `@Column` mapping of a basic attribute inside an embeddable, at the **usage site** of the value object.

```java
import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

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
            name = "countryCode",
            column = @Column(name = "billing_country_code", length = 2)
        )
    })
    private Address billingAddress;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "shipping_street", length = 200)
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "shipping_city", length = 100)
        ),
        @AttributeOverride(
            name = "countryCode",
            column = @Column(name = "shipping_country_code", length = 2)
        )
    })
    private Address shippingAddress;

    protected PurchaseOrder() {}

    public PurchaseOrder(
        Address billingAddress,
        Address shippingAddress
    ) {
        this.billingAddress = billingAddress;
        this.shippingAddress = shippingAddress;
    }

    public void changeShippingAddress(Address address) {
        this.shippingAddress = address;
    }
}
```

Explanation:

- `name = "street"` points to the **Java attribute** inside `Address`, not the original SQL column name.
- `column = @Column(name = "billing_street")` determines the column name at **this embedding site**.
- Changing the mapping of `billingAddress` does not affect the mapping of `shippingAddress` or other sites using `Address`.
- `@AttributeOverrides` groups multiple `@AttributeOverride` annotations together. With modern repeatable annotations, you may also see multiple `@AttributeOverride` annotations declared directly.

The `purchase_orders` table can contain:

| Column | Java Attribute |
|---|---|
| `id` | `PurchaseOrder.id` |
| `billing_street` | `billingAddress.street` |
| `billing_city` | `billingAddress.city` |
| `billing_country_code` | `billingAddress.countryCode` |
| `shipping_street` | `shippingAddress.street` |
| `shipping_city` | `shippingAddress.city` |
| `shipping_country_code` | `shippingAddress.countryCode` |

At the database level, all data still resides in a single row of the `purchase_orders` table. No two independent address tables are created from these two `@Embedded` fields.

### 5.2. Meaning of `@Column` Parameters in Overrides

Beyond `name`, `@Column` has attributes such as `nullable`, `length`, `precision`, `scale`, `insertable`, and `updatable`. If an invariant must be preserved (for instance, shipping address is required), express that intent explicitly in both mapping and domain code.

For example:

```java
@AttributeOverride(
    name = "street",
    column = @Column(
        name = "shipping_street",
        nullable = false,
        length = 200
    )
)
```

An `@AttributeOverride` **replaces the column declaration of that attribute** at the embedding site, so when column constraints matter, explicitly declare the attributes you need to keep rather than assuming every setting in `@Embeddable` is automatically preserved across overrides.

JPA metadata can assist schema generation, yet whether the actual database has the right constraints depends on DDL and migrations. Java validation and database constraints should complement each other.

## 6. Nested Embeddables

One value object can contain another value object. For example, an address having geographic coordinates:

```java
import jakarta.persistence.Embeddable;
import jakarta.persistence.Column;

@Embeddable
public class GeoPoint {
    @Column(name = "latitude")
    private Double latitude;

    @Column(name = "longitude")
    private Double longitude;

    protected GeoPoint() {}

    public GeoPoint(Double latitude, Double longitude) {
        if (latitude == null || longitude == null) {
            throw new IllegalArgumentException("Coordinates required");
        }
        if (latitude < -90 || latitude > 90
                || longitude < -180 || longitude > 180) {
            throw new IllegalArgumentException("Coordinates out of range");
        }
        this.latitude = latitude;
        this.longitude = longitude;
    }
}
```

Address class with an added `coordinates` field:

```java
@Embeddable
public class LocationAddress {
    private String street;
    private String city;

    @Embedded
    private GeoPoint coordinates;

    protected LocationAddress() {}

    public LocationAddress(
        String street,
        String city,
        GeoPoint coordinates
    ) {
        this.street = street;
        this.city = city;
        this.coordinates = coordinates;
    }
}
```

When embedding `LocationAddress` into an entity:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "street",
        column = @Column(name = "delivery_street")
    ),
    @AttributeOverride(
        name = "city",
        column = @Column(name = "delivery_city")
    ),
    @AttributeOverride(
        name = "coordinates.latitude",
        column = @Column(name = "delivery_latitude")
    ),
    @AttributeOverride(
        name = "coordinates.longitude",
        column = @Column(name = "delivery_longitude")
    )
})
private LocationAddress deliveryLocation;
```

Here, `"coordinates.latitude"` is a **dot-separated property path** to a basic attribute inside the nested embeddable. JPA uses this path to target the exact element to override.

```text
Entity.deliveryLocation
  ├─ street                    -> delivery_street
  ├─ city                      -> delivery_city
  └─ coordinates (GeoPoint)
       ├─ latitude             -> delivery_latitude
       └─ longitude            -> delivery_longitude
```

For single-valued embedding, the columns are flattened into the entity's table according to the mapping. Multiple Java object layers **do not require** multiple tables or multiple JOINs.

## 7. Embeddables Can Contain Associations to Other Entities

Embeddables primarily represent values, yet JPA also allows declaring appropriate associations inside an embeddable, such as an address holding a reference to a `Country` entity.

```java
@Entity
public class Country {
    @Id
    private String code;

    private String name;

    protected Country() {}
}
```

```java
@Embeddable
public class PostalAddress {
    private String street;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "country_code")
    private Country country;

    protected PostalAddress() {}
}
```

Unlike a pure value `String countryCode`, the `country` field above is an **association to an entity with its own identity**. It may require joins, lazy loading, or extra queries. The embeddable still does not become an entity; only `Country` is a referenced entity.

When the same embeddable type is used in multiple places, join columns also need differentiation. `@AttributeOverride` is for **basic attributes**, while `@AssociationOverride` overrides **relationship mappings**:

```java
@Embedded
@AssociationOverride(
    name = "country",
    joinColumns = @JoinColumn(name = "billing_country_code")
)
private PostalAddress billingAddress;

@Embedded
@AssociationOverride(
    name = "country",
    joinColumns = @JoinColumn(name = "shipping_country_code")
)
private PostalAddress shippingAddress;
```

An association inside an embeddable is subject to the same cascade, fetch, and owning-side rules as other associations. Do not assume every embedded object contains only basic fields or that embedding always avoids JOINs.

## 8. Differences from `@OneToOne` and `@ManyToOne`

Consider two designs:

**Design A – address as a value object:**

```java
@Embedded
private Address shippingAddress;
```

**Design B – address as an independent entity:**

```java
@OneToOne
@JoinColumn(name = "address_id")
private AddressEntity shippingAddress;
```

Which approach to choose depends on **data semantics**, not merely the size of the Java class.

| Design Question | `@Embedded` value object | Association to `@Entity` |
|---|---|---|
| Does the address have its own ID and lifecycle? | No | Possibly |
| Do two owners share one address record? | Not in the sense of one entity sharing an ID | Possibly |
| Want to query addresses with a dedicated repository? | Not directly via `EntityManager.find(Address.class, ...)` | Yes |
| Need to edit an address once so multiple owners see it? | Not the semantics of embedded values | Yes, if pointing to the same entity |
| Need a separate table or foreign key to address? | Usually not for a single embedded attribute | Usually yes, depending on mapping strategy |
| Is the address treated as an inseparable part of its owner? | Very suitable | Can be over-modeling |

For example, a **shipping address captured at order placement** typically fits a value object: changing the customer's address later should not retroactively modify placed orders. Meanwhile, a `Warehouse` with its own ID, relationships, and lifecycle fits an entity.

Do not create a separate entity just because a group of fields has three or four attributes. Conversely, do not use `@Embeddable` when the object genuinely needs identity and is referenced independently by multiple other aggregates.

## 9. Single Embedded Value vs. Collection of Values

`@Embedded` typically represents **a single-valued attribute**:

```java
@Embedded
private Address primaryAddress;
```

If an entity needs **multiple contact addresses** as a collection of values, JPA provides `@ElementCollection`:

```java
import jakarta.persistence.CollectionTable;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OrderColumn;

@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
    name = "customer_contact_addresses",
    joinColumns = @JoinColumn(name = "customer_id")
)
@OrderColumn(name = "position")
private List<Address> contactAddresses = new ArrayList<>();
```

In this case:

- `Customer` remains an entity with identity.
- Each `Address` element remains purely a value object, without its own `@Id`.
- JPA uses a **collection table** `customer_contact_addresses` to hold the addresses, linked to the owner via `customer_id`.
- `@OrderColumn` stores the list position in the `position` column; it does not create entity identity for each item.
- The `street`, `city`, and `country_code` columns are mapped on the collection table, no longer residing in the `customers` row as with a single `@Embedded`.

Example schema:

```sql
CREATE TABLE customer_contact_addresses (
    customer_id  BIGINT NOT NULL,
    position     INTEGER NOT NULL,
    street       VARCHAR(200),
    city         VARCHAR(100),
    country_code VARCHAR(2),
    PRIMARY KEY (customer_id, position),
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

This DDL illustrates how the relationship is organized; exact primary keys and constraints depend on requirements as well as provider and migration strategies.

### 9.1. Operations on the Collection

```java
Customer customer = em.find(Customer.class, customerId);
customer.getContactAddresses().add(
    new Address("14 Ly Tu Trong", "Hue", "VN")
);
```

This code assumes the entity initializes its collection and exposes appropriate management APIs. If the entity is managed and the collection is tracked, JPA can synchronize collection elements upon flush. Because it is a collection of values, element changes are typically modeled as **adding, removing, or replacing a value**, rather than operating on child entities with independent identities.

With `Set<Address>`, defining value-based `equals` and `hashCode` is even more critical because it determines duplicate elements in a Java `Set`. If fields participating in `hashCode` can be mutated after insertion into the `Set`, hash-based structures may malfunction; a value object with no public setters is the right choice.

## 10. `@Embedded` and `@EmbeddedId` Do Not Share the Same Purpose

Both annotations make use of embeddables, yet fulfill different roles.

### `@Embedded`: Regular Part of State

```java
@Embedded
private Address shippingAddress;
```

This address can be replaced per business logic; it does not define the entity's identity.

### `@EmbeddedId`: Composite Primary Key

```java
@Embeddable
public class OrderLineId implements Serializable {
    private Long orderId;
    private Integer lineNumber;

    protected OrderLineId() {}

    public OrderLineId(Long orderId, Integer lineNumber) {
        this.orderId = orderId;
        this.lineNumber = lineNumber;
    }

    // Getters, equals, and hashCode using both orderId and lineNumber.
}
```

```java
@Entity
public class OrderLine {
    @EmbeddedId
    private OrderLineId id;

    private String sku;

    protected OrderLine() {}
}
```

Here, `OrderLineId` is a value object carrying **the composite identity of the `OrderLine` entity**. Once the entity is persisted, `orderId` or `lineNumber` should not be modified as if they were ordinary values; mutating the primary key of a managed entity has no portable semantics guaranteed by JPA.

For class-based composite keys, JPA requires appropriate components and `equals`/`hashCode`, and the key class must satisfy the rules of the corresponding specification version. The example above includes `implements Serializable` for compatibility with traditional JPA generations.

| Annotation | Role | Contributes to Entity Identity? |
|---|---|---|
| `@Embeddable` | Defines an embeddable type | The type itself does not decide this |
| `@Embedded` | Embeds a value object into the owner's state | Normally no |
| `@EmbeddedId` | Uses an embeddable as a composite primary key | Yes |

## 11. Comparison with `AttributeConverter` and Basic Mapping

Not every value object needs multiple columns. If a value can be represented cleanly in **a single column**, `AttributeConverter` may be suitable.

For example, `EmailAddress` holds just a normalized string:

```java
public record EmailAddress(String value) {
    public EmailAddress {
        if (value == null || !value.contains("@")) {
            throw new IllegalArgumentException("Invalid email");
        }
    }
}
```

Converter:

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter
public class EmailAddressConverter
        implements AttributeConverter<EmailAddress, String> {

    @Override
    public String convertToDatabaseColumn(EmailAddress value) {
        return value == null ? null : value.value();
    }

    @Override
    public EmailAddress convertToEntityAttribute(String dbValue) {
        return dbValue == null ? null : new EmailAddress(dbValue);
    }
}
```

In the entity:

```java
@Convert(converter = EmailAddressConverter.class)
@Column(name = "contact_email", length = 255)
private EmailAddress emailAddress;
```

Here, JPA stores `EmailAddress` in **a single column** `contact_email`, rather than flattening it into an embeddable column group.

| Need | Typically Suitable Mapping |
|---|---|
| One Java value corresponding to one SQL column | Basic mapping, `@Convert` when conversion is needed |
| Value object with multiple parts needing separate filtering/indexing | `@Embeddable` + `@Embedded` |
| Multiple value object elements owned by owner | `@ElementCollection` + `@Embeddable` |
| Object with independent identity/lifecycle | `@Entity` + association |
| Value combination serving as primary key | `@Embeddable` + `@EmbeddedId` |

Avoid using a converter to cram an entire address into one JSON string or text column if the business frequently filters by city or indexes country code. Conversely, do not create three columns just to represent a simple value type like `EmailAddress` when one column suffices semantically.

## 12. Near-Immutable Value Object Design and Java Record Support by Version

In domain design, value objects should generally have **value equality**, avoid public setters, and not change state after creation. However, how immutability can be expressed in JPA mappings depends on the version.

### 12.1. Traditional Embeddable Class

The `Address` example from the beginning works across many JPA versions: a regular class with a no-arg constructor for the provider, non-final persistent fields, and no public setters.

The application can replace the whole `Address` to limit field-level mutation. That is *immutability at the usage interface*, not absolute immutability enforced by Java syntax.

### 12.2. Record Embeddables Since Jakarta Persistence 3.2

Jakarta Persistence 3.2 standardized using Java `record` types as embeddables:

```java
import jakarta.persistence.Embeddable;

@Embeddable
public record Coordinates(
    Double latitude,
    Double longitude
) {
    public Coordinates {
        if (latitude == null || longitude == null) {
            throw new IllegalArgumentException("Coordinates required");
        }
    }
}
```

An entity can embed it:

```java
@Embedded
private Coordinates location;

public void relocate(Coordinates newLocation) {
    this.location = newLocation;
}
```

A record automatically generates component accessors (e.g., `latitude()`), a canonical constructor, and value-based `equals`/`hashCode`. Record fields are final, so code cannot mutate individual components after constructing the object.

**Important boundaries:**

- In Jakarta Persistence 3.2, a `record` can be an **embeddable**, not an entity. Do not annotate a Java record with `@Entity`.
- Code using record embeddables is portable only when both the JPA API version and the actual provider support the corresponding specification.
- On Jakarta Persistence 3.1 or older, some providers supported records through proprietary mechanisms; that is not a portable guarantee of older specs.
- Records used as DTOs or constructor projections solve a different problem than records mapped directly with `@Embeddable`.

Even with a record, replacing `location` with a new record is still **mutating the state of the owning entity**. The entity must be managed in an appropriate transaction for JPA to synchronize changes to the database.

### 12.3. Not Every Value Object Should Be a Record

Records fit well when:

- All state can be described via clear components.
- No independent identity is required.
- Invariants can be established in the constructor.
- Class inheritance is not needed to express the domain.

A regular embeddable class may be necessary when the application runs on an older provider, has different initialization logic, requires specialized mappings, or must conform to constraints of an existing codebase.

## 13. Null, Data Completeness, and Validity Rules

A value object typically represents a coherent group of data. Distinguish between:

1. **Absent embedded value**: `customer.address == null`.
2. **Present embedded value with a null attribute**: `new Address("...", null, "...")` if the constructor allows it.
3. **Embedded value with empty strings**: `""` is not the same as `null`.
4. **Database storing all embedded columns as NULL**: how the provider reconstructs the object may depend on provider, mapping, and configuration.

In the required-address example, clarity can be improved with validation:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

@Embeddable
public class Address {
    @NotBlank
    private String street;

    @NotBlank
    private String city;

    @NotBlank
    private String countryCode;

    protected Address() {}

    // ...
}
```

On the owner:

```java
@NotNull
@Valid
@Embedded
private Address address;
```

Bean Validation integrates with JPA in environments with appropriate provider/validation integration. `@Valid` cascades validation into the `Address` object; `@NotNull` expresses that the reference itself must be non-null. If the application does not run Bean Validation, these annotations do not replace constructor checks or database constraints.

For durable constraints, synchronize all three layers:

- **Domain:** constructors or business methods prevent invalid states.
- **Validation:** validates input data before and during persistence per the infrastructure used.
- **Database:** `NOT NULL`, column lengths, `CHECK`, and other appropriate constraints.

### 13.1. When Every Column Is NULL

Suppose the table allows `street`, `city`, and `country_code` to all be null. When reading a row where all three columns are null, do not assume every provider instantiates `new Address(null, null, null)` or returns `address == null`. Behavior can vary across providers and configurations.

If you need to distinguish **no address** from **an address with three empty fields**, design explicit storage semantics, such as a presence column or a dedicated domain status. Do not rely on incidental provider behavior.

### 13.2. Historical Data and Embeddable Structure Changes

When adding a new attribute to `Address`, such as `postalCode`, every table hosting an embedded mapping of that type may need the corresponding column added. If `Address` is embedded in `Customer`, `PurchaseOrder`, and `Warehouse`, migrations must account for **each embedding site** and its `@AttributeOverride` declarations.

Adding a field to a value object does not safely upgrade schemas on its own. Use controlled migrations and plan default values for existing rows.

## 14. JPQL and Criteria Queries on Embedded Attributes

An embeddable has no standalone entity name to query independently, yet **its attributes can appear in query paths**.

Example finding customers by city:

```java
List<Customer> customers = em.createQuery(
        "select c from Customer c " +
        "where c.address.city = :city " +
        "order by c.id",
        Customer.class
    )
    .setParameter("city", "Da Nang")
    .getResultList();
```

`c.address.city` is a **Java property path**; the provider translates it to the corresponding column (e.g., `city`) based on mapping metadata, not necessarily using the Java field name as the SQL column name.

With `PurchaseOrder` having two addresses:

```java
List<PurchaseOrder> orders = em.createQuery(
        "select o from PurchaseOrder o " +
        "where o.shippingAddress.countryCode = :country",
        PurchaseOrder.class
    )
    .setParameter("country", "VN")
    .getResultList();
```

The provider maps the path `o.shippingAddress.countryCode` to the overridden `shipping_country_code` column.

### Criteria API

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Customer> cq = cb.createQuery(Customer.class);
Root<Customer> customer = cq.from(Customer.class);

cq.select(customer)
  .where(cb.equal(customer.get("address").get("city"), "Ha Noi"));

List<Customer> results = em.createQuery(cq).getResultList();
```

The strings `"address"` and `"city"` are Java attribute names. In large systems, the static metamodel can be used for compile-time type safety.

A single embedded value spread across multiple columns usually **requires no JOIN just to read basic fields** from the owner's table. However, if the embeddable contains an association or resides inside an `@ElementCollection`, the provider may need JOINs or additional queries depending on the query.

## 15. Performance and Schema Management

Embedding a single value object is typically simple and efficient because:

- No extra table is needed solely to store the value.
- No JOIN to another entity is needed when only basic fields on the same row are used.
- JPQL queries can be expressed over the object structure while the provider maps down to individual columns.
- Indexes can be created on the embedded value's columns just like ordinary columns.

Example creating an index to look up shipping addresses by country:

```sql
CREATE INDEX idx_orders_shipping_country
    ON purchase_orders (shipping_country_code);
```

However, embedded designs have several limitations:

- **Tables can become very wide** if many multi-column structures are embedded.
- **No independent persistence identity**, making it unsuitable when the value object must be managed standalone.
- **Data duplication** if multiple owners hold the same set of values; this may be the right choice for immutable snapshots, but unsuitable for normalized data requiring centralized updates.
- **Structural changes** to an embeddable can impact multiple tables that use it.
- **Embedded collections** create collection tables and require attention to query count, `LAZY` loading, element cardinality, and update costs.

For instance, an address on an order is typically a **historical snapshot**, whereas countries and administrative regions may be reusable **reference entities**. Both modeling styles can coexist in one system.

## 16. Common Pitfalls

### 16.1. Annotating a Pure Value Class with `@Entity`

```java
@Entity
public class AddressEntity {
    @Id
    private Long id;
    private String street;
    // ...
}
```

If an address has no independent identity or lifecycle, making it an entity introduces unnecessary tables, relationships, and repository logic. Using `@Embeddable` expresses more accurately that the address is part of its owner.

### 16.2. Adding `@Embedded` Without `@Embeddable`

```java
public class Address {
    private String street;
    private String city;
}

@Embedded
private Address address;
```

The embedded type must be identified as embeddable via annotation or equivalent XML metadata. Placing `@Embedded` on the owner's field alone does not turn an arbitrary Java class into a type understood by the provider in every configuration.

### 16.3. Two Embedded Fields Colliding on Column Names

```java
@Embedded
private Address billingAddress;

@Embedded
private Address shippingAddress;
```

If implicit or explicit mapping causes both field groups to map to columns `street`, `city`, and `country_code`, the provider may report a duplicate column error. Use `@AttributeOverride` to assign distinct column names for each site.

### 16.4. Using `@AttributeOverride` to Change an Association's Foreign Key

`@AttributeOverride` is for basic attributes. If an embedded value contains `@ManyToOne` or `@OneToOne` and you need to change its join column, use `@AssociationOverride`.

### 16.5. Assuming an Embeddable Can Be Persisted or Found Standalone

`em.persist(address)` and `em.find(Address.class, id)` are invalid when `Address` is only an embeddable. Persist the owning entity, then query via embedded paths or design an independent entity if the domain truly requires identity.

### 16.6. Mutating an Embedded Value on a Detached Entity and Expecting SQL to Run

Dirty checking is tied to the managed state. A detached entity is not automatically synchronized simply because code assigns a new `Address`. An active transaction and proper entity management are required.

### 16.7. Using `record` Without Checking the JPA/Provider Version

`record` as an embeddable is standardized in Jakarta Persistence 3.2. On APIs/providers that do not support it yet, mapping may fail during initialization or loading. When portability with older versions is needed, use a regular embeddable class.

### 16.8. Assuming Everything Inside an Embeddable Lives in the Same Table

This holds for many **basic attributes** inside a single `@Embedded`. However, associations inside an embeddable can use foreign keys/target tables, and `@ElementCollection` uses a collection table. You must read the entire mapping to determine the actual tables involved.

### 16.9. Confusing `@Embedded` with Cascade

`@Embedded` expresses that a value object is part of an entity's state; it is not a cascade annotation for an entity association. `cascade = PERSIST` is not required to save an embedded value object as basic state.

## 17. Design Scenario: Order with Billing and Shipping Addresses

Suppose a store needs to save two addresses on each order. The addresses confirmed at order creation must remain unchanged historically, even if the customer later updates their profile address.

**Java model:**

```text
Customer (Entity)
  ├─ id
  ├─ name
  └─ defaultAddress: Address (@Embedded)

PurchaseOrder (Entity)
  ├─ id
  ├─ billingAddress: Address (@Embedded)
  └─ shippingAddress: Address (@Embedded)

Address (@Embeddable)
  ├─ street
  ├─ city
  └─ countryCode
```

**Flow:**

1. When a customer places an order, the service reads the default address or receives a new address from the request.
2. The service constructs **`Address` values** for billing and shipping, not `AddressEntity` instances.
3. `PurchaseOrder` holds the two values; `@AttributeOverride` separates `billing_*` and `shipping_*` columns.
4. The service persists `PurchaseOrder` inside a transaction; the provider writes the address columns into the order row.
5. When the customer updates `Customer.defaultAddress`, past orders **do not update automatically** because they own their own address values.
6. If the business allows editing the shipping address before dispatch, the service loads the managed `PurchaseOrder` and replaces `shippingAddress` with a new value.

This model preserves clear domain language while satisfying historical retention. If you later want a user-managed list of saved addresses, you can add a `SavedAddress` entity or an `@ElementCollection` of values, depending on whether each address has its own identity and lifecycle.

## 18. Self-Check Questions

**1. How does `@Embeddable` differ from `@Entity`?**

`@Embeddable` describes a value type with no independent identity; it is stored through the owning entity's mapping. `@Entity` has persistence identity and can be managed directly by `EntityManager`.

**2. When embedding an `Address` with `@Embedded`, does JPA always create an `address` table?**

No. Basic attributes of a single embedded value are normally stored in the owner's own table. Collections of embeddables and associations inside an embeddable may involve other tables.

**3. Why is `@AttributeOverride` needed when there are two `Address` fields?**

Two embedding sites of the same type may map to the same default column names. Overrides specify distinct column names for each site.

**4. What does `name = "countryCode"` in `@AttributeOverride` refer to?**

It refers to the **Java attribute** name of the embeddable, not the SQL column name. For nested embeddables, use a dot path such as `"coordinates.latitude"`.

**5. When do you use `@AssociationOverride`?**

When you need to override a relationship mapping declared inside an embeddable, such as the join column name of a `country` attribute annotated with `@ManyToOne`.

**6. Can you call `em.persist(new Address(...))`?**

No, if `Address` is only declared as `@Embeddable`. You must attach the value to an owning entity and persist the owner.

**7. Is updating an embedded value on a managed entity synchronized automatically?**

Typically yes, via JPA dirty checking and flushing within an appropriate transaction. Exact SQL and timing depend on the provider; on a detached entity, assigning a value does not automatically persist it.

**8. How does `@ElementCollection` differ from `@Embedded`?**

`@Embedded` represents a single value; `@ElementCollection` represents multiple values, typically stored in a collection table and tied to the owner's lifecycle.

**9. Can Java records be used with `@Embeddable`?**

Jakarta Persistence 3.2 standardizes this; a compatible provider is required. A record is still not a portable `@Entity` type.

**10. When is `AttributeConverter` a better fit than an embeddable?**

When the value object translates naturally to a single column value and does not need multiple separate columns for querying or indexing.

## 19. Knowledge Summary

`@Embeddable` and `@Embedded` let JPA map **value objects into an entity's state** without forcing every Java class to correspond to its own table and persistence identity. The main benefit goes beyond reducing table count: they keep source code aligned with domain language, group related attributes into an invariant-enforcing unit, and encourage value-based comparison and replacement.

When implementing them, remember these boundaries:

- **Single embedded value:** basic attributes normally live in the owner's table.
- **Multiple embedded values of the same type:** use `@AttributeOverride` to prevent column name collisions.
- **Nested embeddables:** use dot-separated attribute paths when overriding.
- **Associations inside embeddables:** carry their own relationship semantics; use `@AssociationOverride` when overriding relationship mappings.
- **Collections of values:** use `@ElementCollection` and a collection table when multiple values are needed.
- **Composite IDs:** `@EmbeddedId` uses an embeddable for entity identity, distinct from regular state.
- **Immutable objects:** prefer whole-value replacement APIs; Java record embeddables require Jakarta Persistence 3.2 and a compatible provider.
- **Lifecycle:** persist and update embedded values through a managed owning entity inside an appropriate transaction.

Mastering these rules enables designing richer data models, avoiding unnecessary entity relationships, and controlling how Java objects are represented in relational databases.
