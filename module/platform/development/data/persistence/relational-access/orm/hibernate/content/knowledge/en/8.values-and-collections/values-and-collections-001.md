# `@Embeddable` and `@Embedded` for Value Objects in Hibernate

In object-oriented design, many domain concepts have **their own value** without needing an independent identifier or lifecycle. A shipping address consists of a street, city, and postal code; a monetary amount consists of an amount and a currency; a date range consists of a start time and an end time. These are commonly modeled as **value objects**: pieces of data identified by their content and owned by another object.

Hibernate and Jakarta Persistence provide `@Embeddable` and `@Embedded` to bring such value objects into the ORM model without requiring a separate table or entity for them. This lesson explains how to declare them, lay out columns, reuse an embedded type multiple times, map nested objects and collections, as well as important limitations around identity, null, dirty checking, and schema design.

The examples use `jakarta.persistence.*` and Hibernate ORM 6.x mapping style. Specific APIs such as JSON aggregates or the ability to use a Java `record` as an embeddable depend on the Hibernate version and provider; **standard mapping** is presented first so it can be applied broadly.

## 1. Entities and value objects solve two different problems

Consider an order that has a shipping address. Two orders may both store the address "12 Lê Lợi, Quận 1", but that does not mean they are referencing **the same address record with its own identity**.

| Characteristic | Entity (`@Entity`) | Embedded value object (`@Embeddable`) |
| --- | --- | --- |
| Identity | Has an identifier to distinguish business instances, usually via `@Id` | Has no separate entity identifier in the embedded model |
| Lifecycle | Can exist and be accessed independently by design | Usually exists as part of the owning entity |
| Examples | `Customer`, `PurchaseOrder`, `Product` | `Address`, `Money`, `Dimensions` |
| Typical mapping | Entity mapping, table/tables depending on inheritance and configuration | Attributes are flattened into columns of the containing entity's table |
| Relationship between two objects | Can be referenced via a foreign key | Does not need a foreign key for the embedded value itself |
| Reusing an instance | Multiple relationships can reference the same entity | Each usage should be treated as an independent value |
| Querying | Query entity by identifier, relationships, and attributes | Query through the property path of the owning entity |

**Core point:** `@Embeddable` is a **mapping type**, not a Java language rule that forces a class to be immutable. However, if modeled in the true spirit of a value object, immutability or restricting mutation and comparing by value are usually good choices.

A class annotated with `@Embeddable` does not become an independently managed entity. You cannot call `entityManager.find(Address.class, id)` to load an embedded address as a standalone entity. If you want an address with an independent lifecycle, identity, ownership, and sharing (such as a customer address book), consider `@Entity`.

## 2. Minimal example: embedding `Address` into `Customer`

### 2.1. Declaring the value class

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class Address {

    @Column(name = "street", length = 200)
    private String street;

    @Column(name = "city", length = 100)
    private String city;

    @Column(name = "postal_code", length = 20)
    private String postalCode;

    protected Address() {
        // JPA/Hibernate may require a no-arg constructor.
    }

    public Address(String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }
    public String getPostalCode() { return postalCode; }
}
```

The `@Embeddable` annotation tells Hibernate that the persistent attributes of `Address` can be treated as **components of an embedded value**. The class itself does not declare `@Id`. The no-arg constructor is kept for compatibility with the common JPA model; since the example uses field access, Hibernate reads and writes the persistent fields.

### 2.2. Adding the value to an entity

```java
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

    private String name;

    @Embedded
    private Address address;

    protected Customer() {}

    public Customer(String name, Address address) {
        this.name = name;
        this.address = address;
    }

    public Long getId() { return id; }
    public Address getAddress() { return address; }
    public void changeAddress(Address newAddress) {
        this.address = newAddress;
    }
}
```

When configured with naming as in the example and generating the corresponding schema, the table can have the columns:

```sql
create table customers (
    id bigint generated by default as identity primary key,
    name varchar(255),
    street varchar(200),
    city varchar(100),
    postal_code varchar(20)
);
```

This is an **illustrative DDL**; the identity syntax, SQL type names, and default lengths depend on the `Dialect`/DBMS. More importantly, the three fields of `Address` are flattened into the **same table** `customers`, without automatically generating an `addresses` table just because `@Embeddable` is present.

```text
Customer (entity)
├── id: Long                  -> customers.id
├── name: String              -> customers.name
└── address: Address
    ├── street: String        -> customers.street
    ├── city: String          -> customers.city
    └── postalCode: String    -> customers.postal_code
```

A save operation can be written as:

```java
Customer customer = new Customer(
    "Mai",
    new Address("12 Le Loi", "Ho Chi Minh City", "700000")
);

entityManager.getTransaction().begin();
entityManager.persist(customer);
entityManager.getTransaction().commit();
```

The example assumes the application uses a resource-local `EntityManager` with directly managed transactions; in Spring/JTA, transactions are typically controlled by the framework. Hibernate handles inserts/updates for the `Customer` entity; it does not issue a separate insert for `Address`.

### 2.3. Is `@Embedded` always required?

For an attribute whose type is already recognized as embeddable, JPA/Hibernate can infer embedded mapping even without writing `@Embedded` in some contexts. However, declaring it explicitly usually makes the model easier to read, especially when adding `@AttributeOverride` or distinguishing it from a converter or specialized basic mapping.

The two annotations have different roles:

- `@Embeddable` is placed on the **class defining the value type**.
- `@Embedded` is placed at the **usage site** of the value type inside an entity or another embeddable.

A single `Address` class can be reused across multiple owners without duplicating the definitions of the address components.

## 3. Lifecycle: the embedded value belongs to its owner

When `Customer` is placed into the persistence context, Hibernate tracks the state of the persistent fields inside `Address` as **part of the Customer's state**. An embedded object does not have a persistence context entry with its own entity ID.

```mermaid
flowchart LR
    A[Customer entity managed] --> B[Embedded Address]
    A --> C[(customers)]
    B -. fields become columns .-> C
    D[Transaction commit / flush] --> A
```

This leads to practical rules:

1. **Persist the owner:** save the entity containing the value; do not call `persist(address)` separately.
2. **Update the owner:** assign a new `Address` or modify managed fields properly; Hibernate detects changes on the owner during flush according to the mapping.
3. **Delete the owner:** if the entity row is deleted, the columns holding the embedded value are deleted along with the row; there is no independent `Address` entity to cascade remove.
4. **Detach the owner:** if the entity detaches from the persistence context, the embedded data follows the detached state of the entity; do not expect an independently managed `Address`.
5. **Do not share a mutable instance as a shared value:** two entities pointing to the same Java `Address` can both see in-memory mutations, even though there is no DB relationship between them.

An example design that reduces the chance of accidental sharing:

```java
public void changeAddress(String street, String city, String postalCode) {
    this.address = new Address(street, city, postalCode);
}
```

Replacing the entire value object with a new instance usually helps code readers understand that the address is **a new value**. However, when Hibernate issues an `UPDATE` and which columns are updated also depend on dirty checking, bytecode enhancement, dynamic update, and the actual configuration.

## 4. Reusing the same embedded type multiple times with `@AttributeOverride`

An order often has both a **billing address** and a **shipping address** with the same structure. If two `Address` attributes are used, the inferred column names may conflict. The standard JPA approach is to **override column mappings at each embedded site**.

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
        @AttributeOverride(name = "street",
            column = @Column(name = "billing_street", length = 200)),
        @AttributeOverride(name = "city",
            column = @Column(name = "billing_city", length = 100)),
        @AttributeOverride(name = "postalCode",
            column = @Column(name = "billing_postal_code", length = 20))
    })
    private Address billingAddress;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(name = "street",
            column = @Column(name = "shipping_street", length = 200)),
        @AttributeOverride(name = "city",
            column = @Column(name = "shipping_city", length = 100)),
        @AttributeOverride(name = "postalCode",
            column = @Column(name = "shipping_postal_code", length = 20))
    })
    private Address shippingAddress;

    protected PurchaseOrder() {}
}
```

Corresponding logical schema:

| Java Attribute | Column in `purchase_orders` |
| --- | --- |
| `billingAddress.street` | `billing_street` |
| `billingAddress.city` | `billing_city` |
| `billingAddress.postalCode` | `billing_postal_code` |
| `shippingAddress.street` | `shipping_street` |
| `shippingAddress.city` | `shipping_city` |
| `shippingAddress.postalCode` | `shipping_postal_code` |

**`@AttributeOverride.name` is the Java attribute name inside the embeddable**, not the SQL column name declared earlier in `@Column`. Therefore `name = "postalCode"` is valid, while `name = "postal_code"` usually does not point to the right attribute.

Hibernate also provides `ImplicitNamingStrategy` and `PhysicalNamingStrategy` to infer/transform column names. Some component naming strategies can reduce the required annotations, but **you should not rely on default naming** when two embedded values could generate colliding names. `@AttributeOverride` expresses the schema contract clearly and is useful for projects with managed migrations.

### 4.1. Overriding more than just column names

`@Column` inside `@AttributeOverride` can also describe `nullable`, `length`, `precision`, `scale`, `insertable`, or `updatable` depending on mapping needs:

```java
@Embedded
@AttributeOverride(
    name = "postalCode",
    column = @Column(name = "billing_zip", length = 12, nullable = false)
)
private Address billingAddress;
```

This snippet assumes other columns in `Address` do not conflict at the embedded site. Depending on the case, the overriding annotation should declare all column attributes that need to be preserved because it serves as a **replacement column description** for that position; you should not assume all previous parameters are merged automatically.

`nullable = false` refers to column mapping/constraints; it is **not** a complete input validation check at the Java layer. Business constraints can use constructors, domain logic, Jakarta Bean Validation, and database constraints.

## 5. Nested embedded values

A value object can be composed of smaller value objects. For example, `Address` or `Location` containing `GeoPoint` coordinates.

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import jakarta.persistence.Embedded;

@Embeddable
public class GeoPoint {

    @Column(name = "latitude")
    private Double latitude;

    @Column(name = "longitude")
    private Double longitude;

    protected GeoPoint() {}

    public GeoPoint(Double latitude, Double longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }
}

@Embeddable
public class Location {

    private String city;

    @Embedded
    private GeoPoint point;

    protected Location() {}

    public Location(String city, GeoPoint point) {
        this.city = city;
        this.point = point;
    }
}
```

Inside the entity:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(name = "city",
        column = @Column(name = "pickup_city")),
    @AttributeOverride(name = "point.latitude",
        column = @Column(name = "pickup_latitude")),
    @AttributeOverride(name = "point.longitude",
        column = @Column(name = "pickup_longitude"))
})
private Location pickupLocation;
```

The path names `point.latitude` and `point.longitude` simply **traverse the property names** of the nested component. Hibernate maps them to columns in the owner's table; no separate tables are created for `GeoPoint` or `Location` under standard mapping.

Overly deep nesting produces many columns and hard-to-follow override configurations. If a component has its own lifecycle or query relationships, evaluate whether it should be an entity or a secondary table rather than adding more `@Embedded` levels.

## 6. `@AssociationOverride`: when an embeddable contains a relationship

An embeddable **can contain an association to an entity** according to applicable mapping rules. For instance, an address consisting of street/city and a reference to a shared `Country` entity:

```java
import jakarta.persistence.Embeddable;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;

@Embeddable
public class MailingAddress {

    private String street;
    private String city;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "country_id")
    private Country country;

    protected MailingAddress() {}
}

@Entity
@Table(name = "countries")
public class Country {

    @Id
    private Long id;

    private String name;

    protected Country() {}
}
```

If an entity has two `MailingAddress` fields, you must distinguish **both the basic column names and the join column names**:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(name = "street",
        column = @Column(name = "billing_street")),
    @AttributeOverride(name = "city",
        column = @Column(name = "billing_city"))
})
@AssociationOverride(
    name = "country",
    joinColumns = @JoinColumn(name = "billing_country_id")
)
private MailingAddress billingAddress;

@Embedded
@AttributeOverrides({
    @AttributeOverride(name = "street",
        column = @Column(name = "shipping_street")),
    @AttributeOverride(name = "city",
        column = @Column(name = "shipping_city"))
})
@AssociationOverride(
    name = "country",
    joinColumns = @JoinColumn(name = "shipping_country_id")
)
private MailingAddress shippingAddress;
```

Distinction:

- `@AttributeOverride` overrides the **basic column** mapping of an attribute belonging to the embeddable.
- `@AssociationOverride` overrides the **join column / join table** of an association declared by the embeddable.

`MailingAddress` still has no independent identity. `Country` is an **independent entity**, pointed to via a foreign key in the owner's table. Do not assume that because `Country` is inside an embedded value, Hibernate will automatically `cascade = ALL` to every `Country`.

With associations, you must also consider fetch strategy, foreign key validity, and lifecycle. Do not set cascade remove from an address to shared data like a country; deleting an owner should not delete a `Country` that other owners also use.

## 7. Field/property access rules and constructors

Hibernate needs to know whether to read attributes from **fields** or **getters/setters**. In JPA, the access strategy is normally determined by the placement of the ID annotation on the entity (or an explicitly declared `@Access`). This affects how embedded components are recognized.

Example of consistent field access:

```java
@Entity
@Access(AccessType.FIELD)
public class Account {
    @Id
    private Long id;

    @Embedded
    private ProfileName name;

    protected Account() {}
}

@Embeddable
@Access(AccessType.FIELD)
public class ProfileName {
    @Column(name = "first_name")
    private String firstName;

    @Column(name = "last_name")
    private String lastName;

    protected ProfileName() {}
}
```

For property access, place annotations on getters according to the appropriate convention. Avoid placing `@Column` on a field while placing `@Id` on a getter in the same hierarchy without specifying `@Access`; Hibernate might not interpret the properties as expected.

Regarding object creation:

- The traditional JPA-compatible approach is a **concrete class with a no-arg constructor** that is at least `protected`, so the provider can instantiate it when hydrating data.
- Fields do not need to be `public`; with field access, Hibernate can access fields directly according to the mapping model.
- An embeddable can have business methods, validation in constructors/factories, `equals`, and `hashCode`; it does not have to look like a DTO with only getters/setters.
- **Support for instantiating immutable classes, Java records, or constructor binding** depends on the Hibernate version. Some Hibernate 6 versions support record embeddables or custom instantiators, but you should not assume a record example works across all JPA providers if portability is required.
- Do not assign persistence meaning to `static`, `transient`, or `@Transient` fields; Hibernate does not store them as regular persistent attributes.

For immutable domain objects, a simpler and more compatible approach is to omit public setters, create a new object when values change, while still keeping a no-arg constructor for the ORM and recognizing that the provider may populate fields via reflection or bytecode.

## 8. Values, equality, `hashCode`, and immutability

A value object is considered equal when **its significant domain components** are equal. This differs from an entity with long-lived identity. For example:

```java
import jakarta.persistence.Embeddable;
import java.util.Objects;

@Embeddable
public class Money {
    private java.math.BigDecimal amount;
    private String currency;

    protected Money() {}

    public Money(java.math.BigDecimal amount, String currency) {
        if (amount == null || currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Invalid money value");
        }
        this.amount = amount;
        this.currency = currency;
    }

    public java.math.BigDecimal getAmount() { return amount; }
    public String getCurrency() { return currency; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Money money)) return false;
        return Objects.equals(amount, money.amount)
                && Objects.equals(currency, money.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(amount, currency);
    }
}
```

The example intentionally compares `BigDecimal` using `equals()`; in Java, `new BigDecimal("1.0")` and `new BigDecimal("1.00")` are not equal under `equals()` even though `compareTo()` returns 0. When designing `Money`, **choose an intentional normalization/comparison rule for amounts**, and ensure `hashCode()` matches. Additionally, define the currency precisely and enforce precision/scale limits in the schema.

If a value object appears in a `HashSet` or serves as a `HashMap` key, mutating fields that affect `equals/hashCode` after inserting it into the collection can break hash structure behavior. Therefore, **favoring immutability** is especially important for embeddables used as elements of a `Set`, keys of a `Map`, or composite identifiers.

Hibernate has its own mapping-based dirty checking mechanism; implementing `equals` on a class does not mean every change to nested mutable state will always be detected in all configurations. With an embeddable containing an improperly mapped mutable list, do not expect the ORM to automatically deep-snapshot arbitrary child objects.

## 9. Embedded values and `@ElementCollection`: single value vs. collection of values

An entity has **one shipping address**:

```java
@Embedded
private Address shippingAddress;
```

Whereas a customer has **multiple phone numbers, where each number is a value object**. When each element needs to be stored as a row in an auxiliary table, use `@ElementCollection`:

```java
import jakarta.persistence.Column;
import jakarta.persistence.CollectionTable;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Embeddable;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import java.util.HashSet;
import java.util.Set;

@Embeddable
public class PhoneNumber {

    @Column(name = "country_code", length = 8)
    private String countryCode;

    @Column(name = "local_number", length = 30)
    private String localNumber;

    protected PhoneNumber() {}

    public PhoneNumber(String countryCode, String localNumber) {
        this.countryCode = countryCode;
        this.localNumber = localNumber;
    }

    // For Set<PhoneNumber>, provide value-based equals/hashCode.
}

@Entity
public class CustomerContact {

    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "customer_phone_numbers",
        joinColumns = @JoinColumn(name = "customer_id")
    )
    private Set<PhoneNumber> phoneNumbers = new HashSet<>();

    protected CustomerContact() {}
}
```

Logical schema:

```text
customer_contact
  id (PK)

customer_phone_numbers
  customer_id (FK -> customer_contact.id)
  country_code
  local_number
```

Here `PhoneNumber` is an embeddable; the **collection table** holds multiple values for an owner without creating a `PhoneNumber` entity with its own `@Id`. If each phone number needs a verification status, history, and independent referencing and manipulation by other systems, a separate entity may be more appropriate.

| Case | Suggested mapping |
| --- | --- |
| Each order has one `Address` | `@Embedded Address` inside the order entity |
| Each customer has multiple `PhoneNumber`s, each element is just a value | `@ElementCollection Set<PhoneNumber>` |
| Each address has identity, permissions, and is shared across multiple objects | `@Entity AddressEntity` and an association |
| A small set of values to store in a JSON/ARRAY column | Hibernate basic JSON/ARRAY mapping when supported by version and `Dialect` |

### 9.1. Overriding columns in collection elements

You can override column names of an embeddable inside an `@ElementCollection`:

```java
@ElementCollection
@CollectionTable(
    name = "customer_phone_numbers",
    joinColumns = @JoinColumn(name = "customer_id")
)
@AttributeOverride(
    name = "localNumber",
    column = @Column(name = "phone_number", length = 30)
)
private Set<PhoneNumber> phoneNumbers = new HashSet<>();
```

`name` in `@AttributeOverride` continues to refer to the attribute inside `PhoneNumber`. Some cases with `Map` collections have separate path syntaxes applying to keys/values; rely on the mapping rules of your JPA/Hibernate version rather than guessing by renaming arbitrarily.

### 9.2. Value collections differ from entity relationships

`@ElementCollection` is intended for basic/embeddable values managed by the owner. Do not use it in place of `@OneToMany` when the element is an entity with its own identity. Likewise, a standalone `@Embedded` does not by itself represent a many-to-one relationship between two entities.

When using `Set<PhoneNumber>`, the element's `equals/hashCode` rules must be stable. If elements are frequently edited in ways that can change their hash key, consider replacing the object with a new value or using an appropriate storage/collection semantics.

## 10. Querying embeddable attributes with JPQL and Criteria

Because embedded fields belong to the owner's model, they can be queried via **Java property paths**.

Example with `PurchaseOrder.shippingAddress.city`:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.shippingAddress.city = :city
    order by o.id
    """,
    PurchaseOrder.class
)
.setParameter("city", "Da Nang")
.getResultList();
```

Although the query writes `o.shippingAddress.city`, the SQL generated by Hibernate references the corresponding **column** in the `purchase_orders` table, such as `shipping_city`. Do not write SQL column names directly into JPQL paths.

Criteria example when dynamic queries are needed:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq = cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

cq.select(order)
  .where(cb.equal(
      order.get("shippingAddress").get("city"),
      "Da Nang"
  ));

List<PurchaseOrder> result = entityManager.createQuery(cq).getResultList();
```

Relevant imports include `jakarta.persistence.criteria.CriteriaBuilder`, `CriteriaQuery`, and `Root`. Using the static metamodel can reduce errors from mistyping property names. For large databases, conditions on embedded columns still need appropriate indexes if queried frequently; `@Embedded` does not automatically create an index for every field.

### 10.1. Partial updates and column counts

Replacing an embedded component marks the entity as dirty to Hibernate. The actual `UPDATE` statement may include **more columns than just the changed field** depending on the entity's update strategy; in some configurations, `@DynamicUpdate` can help limit the columns in the update statement. Do not infer from the object graph that SQL will always update only `shipping_city`.

This choice relates to SQL batching, statement plan caching, and dirty tracking behavior; understand the configuration and database impact before optimizing.

## 11. `null` and empty embedded values: a boundary that needs definition

Consider an entity with:

```java
@Embedded
private Address address;
```

Two cases are distinct in Java:

```java
customer.changeAddress(null);

customer.changeAddress(new Address(null, null, null));
```

However, when flattened into a table, both can result in **all address columns holding SQL `NULL`**. When Hibernate reads a row where all columns of the component are `NULL`, the provider and configuration may choose to represent the embeddable in Java as `null` rather than an instance with all-`null` fields. Do not design business logic that depends on Hibernate distinguishing the two cases solely from all-empty columns.

If the domain needs to distinguish "no address yet" from "address created without filled information", use a **separate status field**, at least one meaningful value, or another storage model that explicitly expresses the difference.

Also distinguish:

- `@Column(nullable = false)`: mapping/column constraint requirement in the database if schema is generated accordingly.
- Jakarta Bean Validation `@NotNull`: a constraint that can be applied by a validator at runtime, depending on integration and validation groups.
- Checks in constructors/factories: domain invariant rules enforced by the application itself.

Example where nested validation can be applied:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;

@NotNull
@Valid
@Embedded
private Address shippingAddress;
```

For validation to descend into fields inside `Address`, corresponding constraints must be added on the embeddable and a Bean Validation provider must be configured. `@Valid` does not replace `NOT NULL` on individual columns in the database. These annotations also depend on how the framework integrates validation into the JPA lifecycle.

## 12. `@EmbeddedId`: the special case of using a value object as a composite key

In addition to `@Embedded` for regular business data, JPA uses `@EmbeddedId` to declare a **primary key composed of multiple components**.

Example: an order line item identified by `orderId` and `lineNo`.

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {

    @Column(name = "order_id")
    private Long orderId;

    @Column(name = "line_no")
    private Integer lineNo;

    protected OrderLineId() {}

    public OrderLineId(Long orderId, Integer lineNo) {
        this.orderId = orderId;
        this.lineNo = lineNo;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderLineId id)) return false;
        return Objects.equals(orderId, id.orderId)
                && Objects.equals(lineNo, id.lineNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNo);
    }
}
```

Entity using that key:

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}
}
```

`OrderLineId` is a value type, yet it takes on the role of an **entity identifier**. It needs equality/hashCode rules compatible with the DB key, serializability per JPA requirements for composite keys, and key values that remain stable after the entity has been persisted. If the entity has a relationship to `PurchaseOrder` and shares `order_id`, `@MapsId` can coordinate the association with a component of the embedded ID; that is a specialized identity-mapping problem, not a requirement for every `@Embedded`.

Do not place `@Id` on individual fields inside `OrderLineId` just because it is an embeddable. With this pattern, `@EmbeddedId` on the owner identifies the entire composite ID.

## 13. Differences between `@Embeddable`, `@Convert`, and JSON aggregates

Sometimes the same domain type can be stored in multiple ways. For example, `Money` consisting of `amount` and `currency`:

| Mapping approach | Storage form | Suitable when | Trade-offs |
| --- | --- | --- | --- |
| `@Embedded Money` | Two columns `amount` and `currency` in the owner's table | Need to filter/sort by amount, use SQL constraints/indexes, keep value model clear | Column count grows with components and embedded sites |
| `@Convert` to `String` | One text column encoded by converter | Already have a stable text format, little need to query components | Must define serialization yourself; querying/constraints are harder |
| Hibernate JSON aggregate | One JSON column containing a structured object | Nested data, need to read/write whole document, supported by DB | Depends on Hibernate version, `Dialect`, and mapper format; JSON querying/indexing is DB-specific |
| `@Entity MoneyRecord` and association | Separate table and ID | Value truly needs identity/lifecycle/sharing | Higher relationship and management overhead |

Common approach:

```java
@Embeddable
public class Money {
    @Column(name = "amount", precision = 19, scale = 2)
    private BigDecimal amount;

    @Column(name = "currency_code", length = 3)
    private String currency;
}

@Entity
public class Invoice {
    @Id
    private Long id;

    @Embedded
    private Money total;
}
```

For problems that only require calculating and reporting monetary amounts by currency, two relational columns are usually the easiest approach to use and control. A custom `AttributeConverter<Money, String>` loses the ability to query the amount directly unless you write query logic dependent on the storage representation.

Hibernate 6 supports forms of **aggregate embeddable mapping** to JSON/XML/SQL structured types under certain versions and conditions. When using that approach, an `@Embedded` can be held inside **a single aggregate column** instead of being flattened into regular columns. This is a Hibernate-specific capability: verify the exact API, support for nested data types, `Dialect`, and schema migrations; do not treat it as default behavior of JPA `@Embeddable`.

## 14. Setting model boundaries for a value object

Grouping any three fields together is not a reason to add `@Embeddable`. A good value object expresses a **domain concept with consistent rules**.

Example `DateRange`:

```java
import jakarta.persistence.Embeddable;
import java.time.LocalDate;
import java.util.Objects;

@Embeddable
public class DateRange {
    private LocalDate startDate;
    private LocalDate endDate;

    protected DateRange() {}

    public DateRange(LocalDate startDate, LocalDate endDate) {
        Objects.requireNonNull(startDate);
        Objects.requireNonNull(endDate);
        if (endDate.isBefore(startDate)) {
            throw new IllegalArgumentException("End date is before start date");
        }
        this.startDate = startDate;
        this.endDate = endDate;
    }

    public boolean contains(LocalDate date) {
        return date != null
                && !date.isBefore(startDate)
                && !date.isAfter(endDate);
    }
}
```

We encapsulate the rule "end date is not before start date" inside the type rather than repeating it across controllers/repositories. However, because the ORM can create instances via the no-arg constructor and populate fields when reading, **putting validation only in the constructor does not guarantee that existing database data is always valid**. There must be corresponding validation, migrations, or constraints if this is a mandatory system-wide invariant.

An effective design is to have the entity expose a value-oriented API:

```java
public void schedule(LocalDate start, LocalDate end) {
    this.activePeriod = new DateRange(start, end);
}
```

This helps prevent callers from changing `startDate` while forgetting to adjust `endDate`, and clarifies the boundary of value changes.

## 15. Common implementation issues and how to recognize them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `Repeated column in mapping` or duplicate column error | Two `@Embedded` fields of the same type use the same default column names | Override each column with `@AttributeOverride(s)` or an appropriate naming strategy |
| `Unknown path/property` during query | Using SQL column name instead of Java property name, or wrong nested path | JPQL/Criteria traverses `owner.embedded.property` |
| Reading address back as `null` | All component columns are `NULL` or Hibernate reconstructs all-null embeddables as null | Define null semantics and schema; avoid relying on distinguishing "null" from "empty object" |
| Renaming a field causes schema mismatch | Implicit naming or override annotation changed column name without running migration | Use versioned migrations and compare metadata against real schema |
| Thinking `persist(address)` is needed | Confusing value object with entity | `persist` the owner; do not manage an embedded value as an entity |
| Modifying a value in `HashSet` breaks lookup/removal | `equals/hashCode` depends on a mutable field that changed | Use immutable value objects or replace elements via remove/add properly |
| Updates do not appear immediately in DB | Hibernate flushes according to transaction/flush mode | Check transaction boundaries, dirty checking, and flush timing |
| Two embedded sites change together via one Java object | Accidentally sharing one mutable instance | Create separate values, avoid setters, copy when needed |
| `LazyInitializationException` with association in embeddable | Association links to an entity and requires persistence context to load | Design fetch plan/DTO inside transaction; do not assume every embedded field is scalar |
| `@Column(nullable = false)` still allows invalid data | Annotation does not replace all business validation | DB constraints, Bean Validation, and valid domain creation methods |
| Switching from `@Embedded` to `@Entity` requires extensive code changes | The two storage models have completely different identity/lifecycle | Plan migrations, foreign keys, queries, and domain APIs—not just annotation changes |

### 15.1. A reminder on entity vs. value object equality

Overriding `equals/hashCode` on `Address` or `Money` to compare by content is usually appropriate; applying the exact same approach to an entity with `@GeneratedValue` is a different matter because an entity's identity can change across its lifecycle. Do not treat the two strategies as a one-size-fits-all formula.

### 15.2. A reminder on performance

Many embedded columns generally do not increase the number of joined tables, since the columns reside right inside the owner's table. Yet an entity with hundreds of columns from many embeddable layers also impacts row width, index size, query structure, and migrations. Do not embed everything just to avoid joins; decisions should be based on access patterns and domain responsibilities.

With associations inside an embeddable, related fetches can still trigger additional SQL or joins depending on mapping and queries. Do not deduce that "embedded = never executes extra queries" in all scenarios.

## 16. Moving from a legacy schema to `@Embeddable`

Suppose the `customers` table already has columns `street`, `city`, `postal_code` and the entity declares three separate string fields. Refactoring to `Address` **may not require database data changes** if column mappings remain unchanged:

Before:

```java
@Column(name = "street")
private String street;

@Column(name = "city")
private String city;

@Column(name = "postal_code")
private String postalCode;
```

After:

```java
@Embedded
private Address address;
```

Provided the columns in `Address` are declared with the exact names, lengths, and constraints, this is a **Java model refactor** that preserves the schema in principle. However, access code must be updated from `customer.getCity()` to `customer.getAddress().getCity()`, along with JPQL paths, DTO mappings, and null-handling code; do not look only at SQL column names.

Conversely, if there was previously an `addresses` table referenced by the entity via a foreign key, switching to `@Embedded` means **migrating data from the auxiliary table into the owner's columns**, handling shared relationships and duplicate data. That is a real storage-model change requiring migrations and a rollback strategy.

A sensible migration path:

1. Confirm whether the address has **domain identity and independent sharing**; if so, keep it as an entity.
2. Confirm which table holds the SQL columns, their names, and their constraints.
3. Write the value type with clear validation rules and equality.
4. Map one embedded site, then apply `@AttributeOverride` if there are multiple sites.
5. Synchronize migrations/schema and query paths with the new field names.
6. Evaluate null handling, dirty checking, value immutability, and DTOs at transaction boundaries.

## 17. Practice scenarios

### Exercise A — Two addresses on one order

Given a `PurchaseOrder` entity with `Address billingAddress` and `Address shippingAddress`. Design the mapping so the database has:

```text
billing_street, billing_city, billing_postal_code
shipping_street, shipping_city, shipping_postal_code
```

The direct solution is two `@Embedded` fields of the same type and two sets of `@AttributeOverrides`. No `address` table is needed if both addresses are merely snapshots belonging to the order.

### Exercise B — A collection of phone numbers

An account has multiple phone numbers, each consisting of a country code and a local number; there is no separate ID. Use `@Embeddable PhoneNumber` and `@ElementCollection` to store them in a separate table. Consider whether to use a `List` (ordered and allowing duplicates) or a `Set` (unique per `equals/hashCode`), and how to place DB constraints to prevent duplicate data during concurrent updates.

### Exercise C — Monetary amounts and composite keys

An order has a total amount (`Money`) and multiple line items identified by `(order_id, line_no)`. For the total amount, use `@Embedded Money`. For the line item key, use `@EmbeddedId OrderLineId` if a composite key is the chosen design. Both types are embeddables, yet they play **completely different roles in the mapping**.

## 18. Summary of mapping responsibilities

`@Embeddable` expresses **the structure and semantics of a value**; `@Embedded` declares **where that value belongs to another entity**. Hibernate tracks the embedded value through its owner and, in standard relational mapping, flattens the attributes into columns in the owner's table. When a type is used multiple times, `@AttributeOverride` and `@AssociationOverride` clarify column and foreign key locations. When there are multiple values, `@ElementCollection` describes a collection table; when a value serves as a composite key, `@EmbeddedId` describes a specialized identifier.

Choose `@Embeddable` when **independent identity has no meaning and the fields form a cohesive value concept**. Keep equality, null handling, immutability, column naming, and data lifecycle consistent from the domain down to the schema. When data genuinely requires independent referencing, ownership, or lifecycle, a separate entity usually reflects the domain more accurately.
