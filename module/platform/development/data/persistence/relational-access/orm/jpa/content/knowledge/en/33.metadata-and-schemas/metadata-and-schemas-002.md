# Distinguishing Entity, Mapped Superclass, and Embeddable in Metadata

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Metadata and Schemas

When designing a domain model with Jakarta Persistence (JPA), not every Java class with attributes that need to be stored in the database should be annotated with `@Entity`. Some classes represent **objects with their own identity and lifecycle**, some only provide **inherited mappings for multiple entities**, while others are **values composing a larger object**.

The three common types are:

- `@Entity`: an entity type with **persistent identity**. JPA can manage, find, update, and remove instances of this type through `EntityManager`.
- `@MappedSuperclass`: a parent class declaring attributes and mappings for child entities to inherit. The parent class itself **is not an entity** and cannot be a standalone JPQL query root.
- `@Embeddable`: a value component type embedded into an entity or another embeddable, or appearing as an element of `@ElementCollection`. It **has no independent entity identity or lifecycle**.

This distinction directly affects **JPA metamodel metadata**, **how the provider maps columns/tables**, **JPQL/Criteria API**, **managed/detached state**, **`@Id`/`@Version` rules**, **inheritance**, **schema generation**, and **aggregate design**.

One misconception to eliminate immediately: "Having a Java class" does not equate to "having a separate SQL table." An entity may share a table with other entities under an inheritance strategy; a mapped superclass does not get its own table merely by being annotated; an embeddable can be stored in the owner's table **or** in a collection table when used with `@ElementCollection`.

This lesson uses `jakarta.persistence.*` from modern JPA versions. For legacy projects using `javax.persistence.*`, adjust the package according to your stack. SQL/DDL examples are **illustrative of logical structure**: table/column names, key generation syntax, and type handling depend on mappings, naming strategies, and dialects.

---

## 1. Learning objectives

After this lesson, you will be able to:

1. Accurately explain the roles of `@Entity`, `@MappedSuperclass`, and `@Embeddable`.
2. Distinguish **entity identity** from **value equality**.
3. Understand why an entity needs identity and typically has `@Id` or `@EmbeddedId`.
4. Understand that a mapped superclass can contain `@Id`, `@Version`, basic attributes, associations, and callbacks for subclasses to inherit.
5. Understand that an embeddable has no independent EntityManager lifecycle and cannot be used as a JPQL entity root.
6. Read a Java hierarchy and predict which entities have persistent metadata/table mappings.
7. Distinguish `@MappedSuperclass` from an **abstract entity with `@Inheritance`**.
8. Know when to choose entity inheritance over mapping inheritance.
9. Design an `@Embeddable` `Address` for billing/shipping addresses without creating a separate Address table.
10. Use `@Embedded`, `@AttributeOverride`, and `@AttributeOverrides` to avoid duplicate column names.
11. Use `@AssociationOverride` to customize join columns of inherited or embedded associations.
12. Explain embeddables in `@ElementCollection` and the presence of a collection table.
13. Explain `@EmbeddedId`: an embeddable can hold a composite primary key yet still not be an entity.
14. Know when `@MapsId` is needed with a composite identifier.
15. Distinguish field access and property access based on `@Id`/`@Access` placement.
16. Inspect the JPA metamodel via `EntityManagerFactory.getMetamodel()`.
17. Distinguish `EntityType`, `MappedSuperclassType`, and `EmbeddableType` in the metadata API.
18. Understand mapping inheritance, AttributeOverrides, default column naming, and schema generation.
19. Query embedded attributes via JPQL path expressions or Criteria API.
20. Recognize common errors regarding duplicate columns, wrong query roots, missing IDs, and immutable value objects.
21. Verify persistence using `persist`/`flush`/`clear`/`find` and SQL logs.
22. Write tests that accurately reflect entity and embedded value lifecycles.
23. Distinguish **JPA managed type** from **SQL table** and **plain Java class**.
24. Choose mapping structures based on domain responsibility boundaries rather than the desired number of tables.

---

## 2. Diagram distinguishing the three types

```text
                     JAVA DOMAIN MODEL
                            |
          +-----------------+-----------------+
          |                 |                 |
          v                 v                 v
      @Entity      @MappedSuperclass     @Embeddable
          |                 |                 |
          |                 |                 |
  Has own identity    Provides mappings    Is a value component
  Has JPA lifecycle   for child entities   belonging to owner
  Valid query root    Not a query root     Not a query root
  EntityManager CRUD  No EM CRUD           No EM CRUD
          |                 |                 |
          |                 +--------+        |
          |                          |        |
          v                          v        v
  @Table / inheritance        Columns/associations
  strategy / @SecondaryTable  mapped into child entity/
                              table or collection table
```

An easy-to-visualize example:

```text
AuditedRecord                  <-- @MappedSuperclass
   id
   createdAt
   version
       |
       +-- Customer           <-- @Entity
              name
              billingAddress  <-- @Embedded Address
              shippingAddress <-- @Embedded Address
                       |
                       +-- street
                       +-- city
                       +-- postalCode
                       +-- countryCode

Table customers:
  id
  version
  created_at
  name
  billing_street
  billing_city
  billing_postal_code
  billing_country_code
  shipping_street
  shipping_city
  shipping_postal_code
  shipping_country_code
```

**There is no `audited_record` table and no mandatory `address` table simply because those two classes exist in Java.**

---

## 3. Quick comparison according to the JPA contract

| Criterion | `@Entity` | `@MappedSuperclass` | `@Embeddable` |
|---|---|---|---|
| Part of managed types in metamodel | Yes | Yes | Yes |
| Independent persistent identity | **Yes** | **No** | **No** |
| Has its own primary key of this type | Yes, within entity hierarchy | Can declare an ID **inherited by subclasses**, but has no entity identity itself | Not in the independent entity sense; can represent a composite ID when used with `@EmbeddedId` |
| Direct `EntityManager.persist(instance)` | Yes, when valid | No | No |
| `EntityManager.find(Type.class, id)` | Yes | No | No |
| JPQL `FROM Type t` | Yes, using entity name | No | No |
| Separate SQL table by default | Typically maps entity to table, though inheritance may share tables | Does not create its own table | Does not create its own table when `@Embedded`; may be stored in a collection table |
| Has `@Table` dedicated to this type itself | Yes | Not used as an entity table | Not used as an entity table |
| Can have basic fields | Yes | Yes | Yes |
| Can have association mappings | Yes | Yes, inherited | Yes in appropriate mapping contexts |
| Can use `@Version` | Yes | Yes, for child entities to inherit | Not used to create an independent entity version |
| Inherited by Java subclasses | Yes | Yes | Possible in Java, though mappings must be controlled |
| Can be an abstract class | Yes | Yes, common | Possible in Java, though instantiation/mapping depends on provider; avoid portable assumptions |
| Common roles | Customer, Invoice, Product | BaseEntity, AuditedRecord | Address, Money, Period, Coordinate |
| Data updated via | Entity lifecycle | Child entity lifecycle | Owning entity/collection lifecycle |

A rule of thumb:

- **Things that need to be looked up individually by ID, locked, managed, and referenced** are usually entities.
- **Java parts reusing mappings across multiple entities without independent business existence** are usually mapped superclasses.
- **Values meaningful only when belonging to an owner and suited to value semantics** are usually embeddables.

---

## 4. Entity: a type with identity and lifecycle

`@Entity` marks a Java class as a JPA entity.

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Product() {
        // For the JPA provider.
    }

    public Product(String sku, String displayName) {
        this.sku = sku;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

### 4.1. `@Id` is an important differentiator

An entity has JPA identity, typically declared via `@Id` or `@EmbeddedId`. The primary key may be declared in the entity itself or **inherited from a mapped superclass/parent entity**.

Every entity does not necessarily need to rewrite `@Id` in the same source file: what matters is that the entity hierarchy has a valid identity mapping.

### 4.2. Entities have managed state

```java
EntityManager em = emf.createEntityManager();

EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product p = new Product("JAVA-01", "Java Handbook");
    em.persist(p);

    em.flush();
    Long generatedId = p.getId();

    Product same = em.find(Product.class, generatedId);
    System.out.println(p == same); // same managed identity

    tx.commit();
} catch (RuntimeException error) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw error;
} finally {
    em.close();
}
```

EntityManager tracks Product when managed, handling identity, dirty checking, and persist/remove/merge/refresh/lock depending on state.

### 4.3. An entity does not always correspond to exactly one table

An entity may use:

- Primary `@Table`.
- `@SecondaryTable` for a subset of columns.
- `@Inheritance(SINGLE_TABLE)`: multiple entity types share one table.
- `@Inheritance(JOINED)`: tables in the hierarchy are JOINed.
- `@Inheritance(TABLE_PER_CLASS)`: each concrete entity has its own table according to the strategy.
- Join tables/collection tables for associations.

Thus the rule "entity = one table, always" is an oversimplification that easily leads to wrong conclusions about metadata.

---

## 5. Mapped superclass: reusing mappings without creating a separate entity

`@MappedSuperclass` marks a class that holds persistent mappings for **child entities to inherit**.

For example, many entities need:

```text
id
version
createdAt
```

Instead of repeating `@Id`, `@Version`, and `@Column` annotations, we declare them once:

```java
package demo.domain;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.Version;

import java.time.Instant;
import java.util.Objects;

@MappedSuperclass
@Access(AccessType.FIELD)
public abstract class AuditedRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    @Column(name = "created_at",
            nullable = false,
            updatable = false)
    private Instant createdAt;

    protected AuditedRecord() {
        // Entity subclasses inherit the default constructor.
    }

    protected void markCreated(Instant at) {
        if (createdAt != null) {
            throw new IllegalStateException(
                "Already initialized");
        }
        createdAt = Objects.requireNonNull(at);
    }

    public Long getId() {
        return id;
    }

    public long getVersion() {
        return version;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

### 5.1. Metadata is inherited

`Customer` extending `AuditedRecord` inherits the mappings for ID, version, and createdAt. The DDL of the Customer table will contain the corresponding columns. However, an `audited_record` table does **not** appear just because the superclass is marked as a mapped superclass.

### 5.2. Cannot query a mapped superclass as an entity

Invalid:

```jpql
SELECT a
FROM AuditedRecord a
```

Because `AuditedRecord` has no entity name/query root in JPA. To query Customer, you must use:

```jpql
SELECT c
FROM Customer c
```

or an appropriate **entity root** if the hierarchy truly uses entity inheritance.

### 5.3. Cannot `persist` the mapped superclass itself

Invalid by API semantics:

```java
AuditedRecord base = ...;
em.persist(base);
```

The actual object must be a valid concrete entity, such as `Customer`. A mapped superclass has no table/lifecycle of its own to persist as an independent row.

### 5.4. Must a mapped superclass be abstract?

Not required in Java; the annotation can be placed on a non-abstract class. However, declaring it `abstract` usually communicates intent better: there are no standalone domain instances of the base class.

### 5.5. Mappings are not limited to scalar columns

A mapped superclass can declare basic properties, ID, version, associations, and lifecycle callback methods following the respective mapping/inheritance rules. It is not merely a place to hold Java getters/setters.

---

## 6. Child entity inheriting from a mapped superclass

Using `Customer` to store customer information.

```java
package demo.domain;

import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "customers")
public class Customer extends AuditedRecord {

    @Column(name = "display_name",
            nullable = false,
            length = 150)
    private String displayName;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "billing_street",
                             length = 180)),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "billing_city",
                             length = 100)),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "billing_postal_code",
                             length = 30)),
        @AttributeOverride(
            name = "countryCode",
            column = @Column(name = "billing_country_code",
                             length = 2))
    })
    private Address billingAddress;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "shipping_street",
                             length = 180)),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "shipping_city",
                             length = 100)),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "shipping_postal_code",
                             length = 30)),
        @AttributeOverride(
            name = "countryCode",
            column = @Column(name = "shipping_country_code",
                             length = 2))
    })
    private Address shippingAddress;

    protected Customer() {}

    public Customer(
            String displayName,
            Address billingAddress,
            Address shippingAddress,
            Instant createdAt) {
        this.displayName = Objects.requireNonNull(displayName);
        this.billingAddress =
            Objects.requireNonNull(billingAddress);
        this.shippingAddress =
            Objects.requireNonNull(shippingAddress);
        markCreated(createdAt);
    }

    public String getDisplayName() {
        return displayName;
    }

    public Address getBillingAddress() {
        return billingAddress;
    }

    public Address getShippingAddress() {
        return shippingAddress;
    }

    public void changeShippingAddress(Address address) {
        shippingAddress = Objects.requireNonNull(address);
    }
}
```

In this code:

- `Customer` is a real entity.
- `AuditedRecord` is a mapped superclass.
- `Address` is an embeddable embedded twice.
- Columns `id`, `version`, and `created_at` come from the mapped superclass.
- Columns `billing_*`/`shipping_*` come from the two embedded fields, overridden so names do not collide.

### 6.1. How is the DDL formed?

Illustrative logical DDL:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    display_name VARCHAR(150) NOT NULL,
    billing_street VARCHAR(180),
    billing_city VARCHAR(100),
    billing_postal_code VARCHAR(30),
    billing_country_code VARCHAR(2),
    shipping_street VARCHAR(180),
    shipping_city VARCHAR(100),
    shipping_postal_code VARCHAR(30),
    shipping_country_code VARCHAR(2)
);
```

ID generation syntax and timestamp types vary by DBMS; the actual schema also depends on how the JPA provider maps `Instant`, defaults, and naming strategies. The main point is that **there is no separate table for AuditedRecord or the two Address objects**.

---

## 7. Embeddable: an embedded value type

An address in many domains is a **value object**:

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

import java.util.Objects;

@Embeddable
public class Address {

    @Column(name = "street", length = 180)
    private String street;

    @Column(name = "city", length = 100)
    private String city;

    @Column(name = "postal_code", length = 30)
    private String postalCode;

    @Column(name = "country_code", length = 2)
    private String countryCode;

    protected Address() {
        // JPA constructor.
    }

    public Address(
            String street,
            String city,
            String postalCode,
            String countryCode) {
        this.street = requireText(street);
        this.city = requireText(city);
        this.postalCode = requireText(postalCode);
        this.countryCode = requireText(countryCode);
    }

    private static String requireText(String value) {
        Objects.requireNonNull(value);
        String normalized = value.trim();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                "Address field must not be blank");
        }
        return normalized;
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }
    public String getPostalCode() { return postalCode; }
    public String getCountryCode() { return countryCode; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Address that)) return false;

        return street.equals(that.street)
            && city.equals(that.city)
            && postalCode.equals(that.postalCode)
            && countryCode.equals(that.countryCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(
            street, city, postalCode, countryCode);
    }
}
```

### 7.1. An embeddable has no separate `@Id`

Two Addresses with the same four field values are usually considered the same **value** under domain equality. They do not have a primary key or separate entity identity to call `em.find(Address.class, 42L)`.

### 7.2. Do not `persist` an embeddable directly

Invalid:

```java
Address address = new Address(
    "1 Main St", "Hanoi", "100000", "VN");

em.persist(address); // not a JPA entity
```

Valid: place Address inside an entity, then persist the owner.

```java
Customer customer = new Customer(
    "Lan",
    address,
    address,
    Instant.parse("2026-11-15T09:00:00Z")
);

em.persist(customer);
```

### 7.3. An embeddable is a value object in domain design

Java still allows an embeddable to have setters and mutable fields. However, when it represents a value like an address or money, restricting mutation helps avoid side effects across multiple owners.

For example, the two fields `billingAddress` and `shippingAddress` may reference the same Address object in Java at creation time. If Address is mutable, modifying the object through one reference can accidentally change both in memory. Using value objects immutable in their public API or copying per ownership policy makes things clearer.

### 7.4. Can a Java record be used for an embeddable?

Support for mapping records, constructor binding, and immutable embeddables depends on the **Jakarta Persistence version/JPA provider**. Some providers offer extensions supporting record-like value objects, but you should not assume every portable JPA stack can replace an `@Embeddable class` with a Java record without additional configuration.

For traditional JPA portability, a class with an appropriate no-arg constructor remains the safe choice.

---

## 8. Why does embedding two Addresses easily cause duplicate columns?

If you write:

```java
@Entity
public class Customer {

    @Id
    private Long id;

    @Embedded
    private Address billingAddress;

    @Embedded
    private Address shippingAddress;
}
```

and both Addresses have properties `street`, `city`, `postalCode`, `countryCode`, under default mapping the provider may try to map both occurrences to the **same column names** or apply different naming strategies.

Some providers support implicit component-path naming, but you should not rely on unconfirmed conventions when the schema needs to be portable.

### 8.1. Portable solution: @AttributeOverrides

Explicitly declare each column for every occurrence:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "street",
        column = @Column(name = "billing_street")),
    @AttributeOverride(
        name = "city",
        column = @Column(name = "billing_city")),
    @AttributeOverride(
        name = "postalCode",
        column = @Column(name = "billing_postal_code")),
    @AttributeOverride(
        name = "countryCode",
        column = @Column(name = "billing_country_code"))
})
private Address billingAddress;
```

and similarly `shipping_*`. The overrides clearly define the schema regardless of Address's default column names.

### 8.2. @AttributeOverride changes the column, not creating a new entity

`@AttributeOverride` does not turn Address into an entity, does not create an Address table, and does not create independent identity. It only overrides an attribute's mapping **at the owning site**.

### 8.3. Note on nullability/length

When overriding with a new `@Column`, declare the necessary column constraints in place instead of assuming every attribute of the original annotation is preserved cumulatively. If `billingAddress` is required, decide which columns are `nullable=false` based on domain and DB schema.

---

## 9. Mapped superclasses also allow overriding inherited columns

Suppose an entity needs a different column name for `createdAt`:

```java
@Entity
@Table(name = "archived_documents")
@AttributeOverride(
    name = "createdAt",
    column = @Column(
        name = "registered_at",
        nullable = false,
        updatable = false))
public class ArchivedDocument extends AuditedRecord {

    @Column(nullable = false)
    private String filename;

    protected ArchivedDocument() {}
}
```

Result: the mapped superclass still declares the persistent attribute `createdAt`, but the child entity uses column `registered_at` in its table.

### 9.1. Does not alter all other entities

If `Customer` uses `created_at` while `ArchivedDocument` uses `registered_at`, the two entities have separate mappings per their overrides. There is no "parent table" to ALTER just because one subclass renamed the column.

### 9.2. Attribute name is the mapped Java property name

`name = "createdAt"` is the **persistent attribute name**, not `"created_at"`. Confusing a Java property path with a SQL column name is a very common mapping error.

### 9.3. Inheritance does not necessarily mean table inheritance

A mapped superclass passes mapping declarations down to child entities, **without using a JPA entity inheritance strategy** to create parent–child tables.

---

## 10. @MappedSuperclass differs from a regular Java parent class

Three cases:

```java
public abstract class AbstractJavaBase {
    private String note;
}

@MappedSuperclass
public abstract class JpaMappedBase {
    @Column(name = "note")
    private String note;
}

@Entity
public class ConcreteEntity extends JpaMappedBase {
    @Id
    private Long id;
}
```

If `note` is in a mapped superclass, it belongs to ConcreteEntity's metadata per mapping rules.

Whereas a `note` field in a **Java superclass outside the managed hierarchy and not annotated as mapped superclass/entity** should not be assumed to be persisted by the provider merely because of Java inheritance. JPA mapping hierarchies have their own rules.

### 10.1. Java inheritance and persistence inheritance are not identical

Java only states that a subclass inherits members/methods. JPA also needs to know which managed group the superclass belongs to in order to derive persistent attributes, table mappings, and query semantics.

### 10.2. When is a mapped superclass not needed?

If you only need to reuse **pure Java logic** without inherited persistence mappings, a plain abstract class or composition may suffice. Do not put `@MappedSuperclass` on every base class out of habit.

---

## 11. Abstract entities and mapped superclasses differ

An entity can also be abstract:

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private BigDecimal amount;
}

@Entity
public class CardPayment extends Payment {
    private String cardNetwork;
}

@Entity
public class BankTransfer extends Payment {
    private String bankReference;
}
```

### 11.1. An abstract entity is still an entity type

`Payment` is an entity in the metamodel, even though Java does not allow `new Payment()` directly.

Entity polymorphism can be used:

```jpql
SELECT p
FROM Payment p
ORDER BY p.id
```

The query can return `CardPayment` and `BankTransfer` instances belonging to the hierarchy according to JPA semantics.

### 11.2. A mapped superclass is not a polymorphic query root

If `@Entity` on Payment is replaced with `@MappedSuperclass`:

```jpql
SELECT p FROM Payment p
```

is no longer a valid JPQL entity root according to the specification. Each child entity can still be queried individually, but there is no common polymorphic Payment entity type in the JPA metamodel.

### 11.3. Decision criteria

Use an **abstract entity** when you need:

- Polymorphic queries on the parent type.
- An association target pointing to the parent type as an entity.
- A clear entity inheritance hierarchy.
- Identity/lifecycle metadata on the parent type.

Use a **mapped superclass** when you only need:

- Reuse of ID/version/audit fields.
- Reuse of mapping annotations/behavior.
- No entity name/table/hierarchy polymorphism for the parent class.

### 11.4. A mapped superclass is not "cheaper" than every entity inheritance

It is simpler regarding persistence polymorphism, but if you later need cross-subtype repositories/queries or associations to the parent class, choosing a mapped superclass may become a limitation. Decide based on domain use cases, not solely on initial DDL.

---

## 12. Entity inheritance strategies do not apply to mapped superclasses as an entity root

In an entity hierarchy, JPA supports these strategies:

| Strategy | Logical structure | Notes |
|---|---|---|
| `SINGLE_TABLE` | Multiple entity subclasses in one table | Has a discriminator; subclass columns may be nullable |
| `JOINED` | Root entity table and subclass tables, JOINed by ID | Suitable for inheritance with a common base entity |
| `TABLE_PER_CLASS` | Concrete entities have separate tables per strategy | Polymorphic queries are often more complex/costly |

Example:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "payment_kind")
public abstract class Payment {
    @Id
    private Long id;
}
```

`@MappedSuperclass` **is not** an entity root to apply the same polymorphic persistence hierarchy semantics and discriminator.

### 12.1. DDL comparison

```text
Mapped superclass:
  AuditedRecord
      |
      +-- Customer -> customers(id,version,created_at,...)
      +-- Supplier -> suppliers(id,version,created_at,...)

Abstract entity + JOINED:
  Payment -> payments(id,amount,...)
      |
      +-- CardPayment -> card_payments(id,card_network)
      +-- BankTransfer -> bank_transfers(id,bank_reference)
```

### 12.2. An entity can both extend a mapped superclass and be an entity root

Example:

```text
AuditedRecord                 @MappedSuperclass
      |
      v
Payment                       @Entity @Inheritance(...)
      |
      +-- CardPayment         @Entity
      +-- BankTransfer        @Entity
```

Then the audit fields reside on the Payment entity mapping according to the inheritance strategy; the mapped superclass still does not become a standalone entity root.

---

## 13. Embeddable is not an entity association

Two ways to represent an address:

### Approach A: Address is a value of Customer

```java
@Embeddable
public class Address {
    private String street;
    private String city;
}

@Entity
public class Customer {
    @Embedded
    private Address shippingAddress;
}
```

The address has no independent identity. When Customer changes shippingAddress, the owner state is updated according to the mapping.

### Approach B: Address is an independently managed entity

```java
@Entity
public class AddressRecord {
    @Id
    private Long id;

    private String street;
    private String city;
}

@Entity
public class Customer {
    @ManyToOne
    private AddressRecord shippingAddress;
}
```

An AddressRecord can be referenced by multiple Customers and queried/updated/deleted individually by identity.

### 13.1. Choosing by identity and lifecycle

If an address is a snapshot value attached to a Customer/Order with no separate lifecycle, an embeddable is usually appropriate.

If an address has its own ID, approval workflow, multiple objects referencing it, and the business wants updating a shared address to affect references, an entity may make more sense.

### 13.2. Shared mutable state issue

If an `@Embeddable Address` instance is shared in Java across multiple Customers and mutated, owners may change unexpectedly. Designing with value semantics helps avoid this bug.

If using a shared Address entity, updating one row can intentionally affect data referenced by multiple owners. These are very different semantics.

---

## 14. Embeddables can contain associations

You should not say "an embeddable can only contain primitive/string types." Depending on JPA mapping rules and use cases, an embeddable can contain associations such as `@ManyToOne`.

Example of a contact point with a distribution region:

```java
@Embeddable
public class ContactPoint {

    @Column(name = "phone_number")
    private String phoneNumber;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "region_id")
    private Region region;
}
```

Suppose `Region` is an entity with its own ID.

When ContactPoint is embedded in Customer, `phoneNumber` and the **foreign key of the region association** are mapped to the appropriate location of the owner (or collection table if used in a valid mapping).

### 14.1. An association does not turn an embeddable into an entity

`ContactPoint` still has no independent identity/entity lifecycle. `Region` is the entity it references, and has its own identity.

### 14.2. Not every association mapping is valid in every context

Check whether the embeddable is directly embedded or used in `@ElementCollection`, what the owner is, and whether the provider/dialect supports that mapping. Avoid assuming every relationship/cascade kind has identical semantics in all embeddable contexts.

---

## 15. @AssociationOverride differs from @AttributeOverride

`@AttributeOverride` is for **basic/embedded attribute column mappings**. When you need to change the **join column** of an association already declared in an embeddable or mapped superclass, use `@AssociationOverride`.

Example:

```java
@Entity
public class Customer {

    @Id
    private Long id;

    @Embedded
    @AssociationOverride(
        name = "region",
        joinColumns = @JoinColumn(
            name = "shipping_region_id"))
    private ContactPoint shippingContact;
}
```

In this example, `ContactPoint.region` is a `@ManyToOne` association.

### 15.1. Distinguishing by mapping kind

| What needs overriding | Annotation |
|---|---|
| Column `Address.city` | `@AttributeOverride` |
| Inherited column `AuditedRecord.createdAt` | `@AttributeOverride` |
| Join column of `ContactPoint.region` | `@AssociationOverride` |
| Join table of an association with appropriate mapping | `@AssociationOverride` with corresponding mapping |

### 15.2. An association inherited from a mapped superclass

If a mapped superclass declares `@ManyToOne Department department`, a child entity can override the join column using `@AssociationOverride` on the class to fit its own schema.

Do not use `@AttributeOverride` to change an association's FK and expect the provider to infer it.

---

## 16. Nested embeddables

You can place one value object inside another value object.

```java
@Embeddable
public class Coordinates {

    @Column(name = "latitude")
    private BigDecimal latitude;

    @Column(name = "longitude")
    private BigDecimal longitude;

    protected Coordinates() {}

    public Coordinates(
            BigDecimal latitude,
            BigDecimal longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }
}

@Embeddable
public class LocationDetails {

    @Embedded
    private Address address;

    @Embedded
    private Coordinates coordinates;

    protected LocationDetails() {}
}
```

Entity usage:

```java
@Entity
public class Warehouse {

    @Id
    private Long id;

    @Embedded
    private LocationDetails locationDetails;
}
```

### 16.1. Columns can be flattened into the entity table

In typical embedded mapping, basic attributes like `locationDetails.address.city` and `locationDetails.coordinates.latitude` are mapped to Warehouse's table, unless in a different mapping/collection context.

### 16.2. Overriding nested paths

At the owning site, you can override nested attributes using dotted paths of attribute names:

```java
@Embedded
@AttributeOverride(
    name = "address.city",
    column = @Column(name = "warehouse_city"))
private LocationDetails locationDetails;
```

The names in the path are persistent attribute names, not SQL column names.

### 16.3. Do not confuse @Embedded with a JOIN

Nesting in Java does not automatically create a JOIN between SQL tables. An embeddable usually describes mapped storage columns, not a foreign-key relationship to an Address entity.

---

## 17. @ElementCollection: embeddables can reside in a separate table

Another case:

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "customer_saved_addresses",
        joinColumns = @JoinColumn(name = "customer_id"))
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "street")),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "city")),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "postal_code")),
        @AttributeOverride(
            name = "countryCode",
            column = @Column(name = "country_code"))
    })
    private List<Address> savedAddresses =
        new ArrayList<>();
}
```

This is a **standalone simplified Customer example** to illustrate element collection, not a second Customer declaration in the same package as Section 6.

DDL may include:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY
);

CREATE TABLE customer_saved_addresses (
    customer_id BIGINT NOT NULL,
    street VARCHAR(180),
    city VARCHAR(100),
    postal_code VARCHAR(30),
    country_code VARCHAR(2),
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

### 17.1. Having a collection table does not make Address an entity

`@ElementCollection` uses a collection table, but each Address value **has no separate entity identity**. Do not call:

```java
em.find(Address.class, 123L);
```

to fetch individual Address elements by entity PK.

### 17.2. Lifecycle still belongs to the owner

Adding/removing an Address from Customer's collection causes the provider to synchronize collection state according to the mapping. This is not equivalent to separate `persist(address)`/`remove(address)` calls as with an entity association.

### 17.3. Duplicates, equality, and List order

If storing `List<Address>` and order matters, `@OrderColumn` may be needed per mapping; if using `Set<Address>`, value object equality/hashCode must be stable. A collection table may require a specific key or order column depending on design. Do not assume each element automatically has a standalone ID just because it sits in a SQL row.

### 17.4. @ElementCollection is typically LAZY by mapping default, but check

JPA defines the fetch mode for `@ElementCollection`; providers may load using their own strategies. Do not serialize collections on detached entities directly without an appropriate fetch plan/DTO.

---

## 18. @EmbeddedId: an embeddable holding a composite key

There is a case where an embeddable **holds identifier values** yet is still not an entity:

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class ExchangeRateId implements Serializable {

    @Column(name = "base_currency",
            nullable = false, length = 3)
    private String baseCurrency;

    @Column(name = "quote_currency",
            nullable = false, length = 3)
    private String quoteCurrency;

    protected ExchangeRateId() {}

    public ExchangeRateId(
            String baseCurrency,
            String quoteCurrency) {
        this.baseCurrency =
            Objects.requireNonNull(baseCurrency);
        this.quoteCurrency =
            Objects.requireNonNull(quoteCurrency);
    }

    public String getBaseCurrency() {
        return baseCurrency;
    }

    public String getQuoteCurrency() {
        return quoteCurrency;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ExchangeRateId that)) {
            return false;
        }

        return baseCurrency.equals(that.baseCurrency)
            && quoteCurrency.equals(that.quoteCurrency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(baseCurrency, quoteCurrency);
    }
}
```

Entity:

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

import java.math.BigDecimal;

@Entity
@Table(name = "exchange_rates")
public class ExchangeRate {

    @EmbeddedId
    private ExchangeRateId id;

    @Column(name = "rate", nullable = false,
            precision = 19, scale = 8)
    private BigDecimal rate;

    protected ExchangeRate() {}

    public ExchangeRate(
            ExchangeRateId id,
            BigDecimal rate) {
        this.id = id;
        this.rate = rate;
    }

    public ExchangeRateId getId() {
        return id;
    }
}
```

### 18.1. Which one is the entity?

`ExchangeRate` is the entity whose identity is the composite value `ExchangeRateId`. `ExchangeRateId` is an embeddable, not an entity.

### 18.2. @EmbeddedId does not create a separate ID table

DDL:

```sql
CREATE TABLE exchange_rates (
    base_currency VARCHAR(3) NOT NULL,
    quote_currency VARCHAR(3) NOT NULL,
    rate DECIMAL(19,8) NOT NULL,
    PRIMARY KEY (base_currency, quote_currency)
);
```

### 18.3. Finding by embedded ID

```java
ExchangeRateId id =
    new ExchangeRateId("USD", "VND");

ExchangeRate rate =
    em.find(ExchangeRate.class, id);
```

EntityManager finds **ExchangeRate** using the key object, rather than finding ExchangeRateId as an entity.

### 18.4. Composite IDs must have proper equality

Key classes need `equals`/`hashCode` consistent with database identity. Key fields should remain stable after the entity is persisted; do not mutate the ID object in ways that alter identity inside the persistence context.

### 18.5. @IdClass differs from @EmbeddedId

`@IdClass` declares a key class alongside multiple `@Id` fields/properties on the entity. `@EmbeddedId` declares **one embedded ID attribute**. The two styles differ in JPQL paths and code organization; `@IdClass` does not mean its key class automatically becomes an embeddable attribute of the entity.

---

## 19. @MapsId with an embedded composite identifier

In some models, a composite ID contains a foreign key to an owning entity.

For example, OrderLine has composite key `(orderId, lineNumber)`:

```java
@Embeddable
public class OrderLineId implements Serializable {

    private Long orderId;
    private Integer lineNumber;

    protected OrderLineId() {}

    // Constructor, equals, and hashCode using both values.
}

@Entity
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    @MapsId("orderId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;
}
```

Suppose `PurchaseOrder` is an entity with a Long primary key.

### 19.1. Role of @MapsId

`@MapsId("orderId")` links the `order` association to the `orderId` portion of the embedded ID. It allows consistent mapping of composite keys and relationships.

### 19.2. The embeddable key does not become an entity

`OrderLineId` remains a value object for `OrderLine`'s identity; the association target `PurchaseOrder` is a separate entity.

### 19.3. Note on generators and identifier values

Composite assigned IDs have their own lifecycle/validation. Do not naively apply `@GeneratedValue` with `IDENTITY` Long style to parts of a composite ID and expect uniform portable mapping. Choose a clear key strategy and test with your provider.

---

## 20. Field access and property access determine metadata

JPA has two common access strategies:

- **Field access:** mapping annotations on fields.
- **Property access:** annotations on JavaBeans getters.

Field access example:

```java
@Entity
public class Product {

    @Id
    private Long id;

    @Column(name = "product_name")
    private String name;

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

Property access example:

```java
@Entity
public class Product {

    private Long id;
    private String name;

    @Id
    public Long getId() {
        return id;
    }

    @Column(name = "product_name")
    public String getName() {
        return name;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

### 20.1. @Id placement usually determines the default access strategy

Placing `@Id` on a field results in field access per hierarchy mapping rules. Placing it on a getter results in property access. Use `@Access(AccessType.FIELD)` or `PROPERTY` when clarity and explicit mixed-access override rules are needed.

### 20.2. Mapped superclasses must align access

If a mapped superclass puts `@Id` on a getter while a child entity puts annotations on fields without declaring a valid access policy, metadata may behave unexpectedly. JPA hierarchies must follow mixed-access rules.

### 20.3. Embeddables inherit access context per mapping rules

In typical cases, an embeddable uses an access type consistent with its owner/mapping context unless `@Access` is declared. If an annotation is on the wrong access path, an attribute may be ignored or mapped differently than expected.

### 20.4. Use @Transient when excluding an attribute

`@Transient` marks a Java field/property as excluded from persistent state under JPA mapping, differing from Java's `transient` keyword for serialization semantics.

A value computed from Address may not need a column:

```java
@Transient
public String getFormattedAddress() {
    return street + ", " + city;
}
```

If the entity uses field access, adding `@Transient` on a getter under mixed access should not be casually assumed equivalent to annotating the field. Place annotations consistent with the access strategy or ensure getters are not treated as persistent property access.

---

## 21. What is the JPA metamodel?

**Metamodel** is the metadata API provided by `EntityManagerFactory`, describing the managed types and persistent attributes recognized by the JPA provider.

```java
EntityManagerFactory emf = ...;

Metamodel metamodel = emf.getMetamodel();
```

Key interfaces in package `jakarta.persistence.metamodel`:

- `Metamodel`: entry point to the list of managed types.
- `ManagedType<X>`: a type managed by JPA at the metadata layer.
- `EntityType<X>`: metadata for `@Entity`.
- `MappedSuperclassType<X>`: metadata for `@MappedSuperclass`.
- `EmbeddableType<X>`: metadata for `@Embeddable`.
- `IdentifiableType<X>`: metadata for types that can have identity mapping/hierarchy identity.
- `Attribute<X,Y>`: a persistent attribute.
- `SingularAttribute<X,Y>` and `PluralAttribute<X,C,E>`: distinguish singular/plural persistent attributes.
- `Type.PersistenceType`: metadata classification such as ENTITY, MAPPED_SUPERCLASS, EMBEDDABLE, BASIC.

### 21.1. "Managed type" is not synonymous with "entity"

All three kinds can appear in `getManagedTypes()`, but only `EntityType` is an entity type that can be queried/persisted directly.

### 21.2. MappedSuperclassType still has metadata

Because its fields are mapped for child entities, a mapped superclass has its own managed metadata even though it has no standalone table/entity name/query root.

### 21.3. EmbeddableType still has metadata

The provider needs to know the attributes of Address/ExchangeRateId to flatten columns or map composite IDs, so they appear in the metamodel even without an entity-style `@Id`.

---

## 22. Reading all managed types via the Metamodel API

Example:

```java
package demo.inspect;

import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.metamodel.Attribute;
import jakarta.persistence.metamodel.ManagedType;
import jakarta.persistence.metamodel.Metamodel;

public final class JpaMetadataInspector {

    public static void printManagedTypes(
            EntityManagerFactory emf) {

        Metamodel mm = emf.getMetamodel();

        for (ManagedType<?> type : mm.getManagedTypes()) {
            System.out.println(
                type.getJavaType().getName()
                + " => " + type.getPersistenceType()
            );

            for (Attribute<?, ?> attr :
                    type.getDeclaredAttributes()) {

                System.out.printf(
                    "  %s : %s [%s]%n",
                    attr.getName(),
                    attr.getJavaType().getSimpleName(),
                    attr.getPersistentAttributeType()
                );
            }
        }
    }
}
```

### 22.1. Sample output

```text
demo.domain.AuditedRecord => MAPPED_SUPERCLASS
  id : Long [BASIC]
  version : long [BASIC]
  createdAt : Instant [BASIC]

demo.domain.Address => EMBEDDABLE
  street : String [BASIC]
  city : String [BASIC]
  postalCode : String [BASIC]
  countryCode : String [BASIC]

demo.domain.Customer => ENTITY
  displayName : String [BASIC]
  billingAddress : Address [EMBEDDED]
  shippingAddress : Address [EMBEDDED]
```

The iteration order of sets in `getManagedTypes()` and `getDeclaredAttributes()` should not be relied upon as a stable display order; if testing metadata snapshots, sort by name.

### 22.2. getDeclaredAttributes differs from getAttributes

`getDeclaredAttributes()` contains only persistent attributes **declared on the managed type itself** according to metadata.

`getAttributes()` includes attributes inherited from managed supertypes (per hierarchy), so Customer will show `id`, `version`, and `createdAt` as well.

### 22.3. Attribute type is not the SQL type

`attr.getJavaType() == String.class` does not mean the DB column is always `VARCHAR(255)`; there are also `@Column(length)`, converters, enum/LOB mappings, and dialects.

The Metamodel API describes the JPA persistent model, not complete DDL/physical storage metadata.

---

## 23. Distinguishing EntityType, MappedSuperclassType, and EmbeddableType

Reading via the API:

```java
import jakarta.persistence.metamodel.EmbeddableType;
import jakarta.persistence.metamodel.EntityType;
import jakarta.persistence.metamodel.ManagedType;
import jakarta.persistence.metamodel.MappedSuperclassType;
import jakarta.persistence.metamodel.Metamodel;
import jakarta.persistence.metamodel.Type;

Metamodel mm = emf.getMetamodel();

EntityType<Customer> customerType =
    mm.entity(Customer.class);

EmbeddableType<Address> addressType =
    mm.embeddable(Address.class);

ManagedType<AuditedRecord> baseType =
    mm.managedType(AuditedRecord.class);

if (baseType instanceof MappedSuperclassType<?>) {
    System.out.println(
        "AuditedRecord is a mapped superclass");
}

System.out.println(
    customerType.getPersistenceType()
        == Type.PersistenceType.ENTITY);

System.out.println(
    addressType.getPersistenceType()
        == Type.PersistenceType.EMBEDDABLE);
```

### 23.1. Use the right lookup method

`mm.entity(Customer.class)` is valid when Customer belongs to entity metadata.

`mm.embeddable(Address.class)` is valid when Address is recognized as an embeddable.

`mm.managedType(AuditedRecord.class)` retrieves metadata for a mapped superclass.

Do not call `mm.entity(AuditedRecord.class)` expecting it to behave like an entity: that class is not an entity type.

### 23.2. Known types depend on the persistence unit

If Address is unused in mappings, not registered/scanned, or unrecognized by the provider, calling `embeddable(Address.class)` may not find the expected metadata. Metadata comes from **the booted persistence unit**, not every annotated class on the classpath.

### 23.3. Inspecting the EntityType list

```java
for (EntityType<?> entityType :
        emf.getMetamodel().getEntities()) {
    System.out.println(
        entityType.getName()
        + " -> "
        + entityType.getJavaType().getName()
    );
}
```

This list contains only entity types registered with JPA, **not** Address or AuditedRecord as entities.

### 23.4. Inspecting the EmbeddableType list

```java
for (EmbeddableType<?> embeddable :
        emf.getMetamodel().getEmbeddables()) {
    System.out.println(
        embeddable.getJavaType().getSimpleName()
    );
}
```

`@MappedSuperclass` can be identified via `getManagedTypes()` and `getPersistenceType()`; do not assume there is a `getMappedSuperclasses()` method on `Metamodel`.

---

## 24. @Entity(name=...) differs from @Table(name=...)

A very common mistake is confusing the **JPQL entity name** with the SQL table name.

```java
@Entity(name = "Client")
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;
}
```

Then:

```jpql
SELECT c
FROM Client c
```

is JPQL using the configured entity name. Meanwhile, the SQL issued by the provider typically accesses the `customers` table.

### 24.1. @Entity(name) does not change the Java class name

The Java class remains `Customer`; metamodel `entityType.getJavaType()` returns `Customer.class`, while `entityType.getName()` is `"Client"`.

### 24.2. @MappedSuperclass and @Embeddable have no JPQL entity name

You cannot write:

```jpql
SELECT a FROM Address a
```

merely because an Address property is embedded in Customer.

### 24.3. Aliases in JPQL are not directly declared table aliases

`FROM Client c` uses an entity identification variable `c`; the provider is responsible for translating it into SQL FROM/JOIN/aliases per the mapping.

---

## 25. Querying embeddable fields in JPQL

Although Address is not a JPQL root, it can be queried **through an owning entity**.

```jpql
SELECT c
FROM Customer c
WHERE c.billingAddress.city = :city
ORDER BY c.id
```

Where:

- `Customer` is the entity name.
- `billingAddress` is the embedded attribute.
- `city` is a basic attribute of the embeddable.

### 25.1. DTO projection query

```jpql
SELECT NEW demo.dto.CustomerCard(
    c.id,
    c.displayName,
    c.billingAddress.city
)
FROM Customer c
WHERE c.shippingAddress.countryCode = :country
ORDER BY c.displayName, c.id
```

The DTO constructor must match the types and parameter ordering.

### 25.2. Do not JOIN a basic embedded field like an entity association

Do not assume:

```jpql
JOIN c.billingAddress a
```

is a relational entity JOIN like `JOIN c.orders`. Embedded value attributes are typically mapped into the same storage row and accessed by path expressions; JOIN path syntax/support for embedded attributes differs from entity relationships and must follow the JPQL spec/provider. Usually `c.billingAddress.city` is all you need.

### 25.3. Embedded paths affect SQL columns

With overrides, `c.billingAddress.city` translates to the `billing_city` column in the Customer table, not a `city` column in a separate Address table.

---

## 26. Navigating embedded attributes with Criteria API

```java
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Root;

CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> customer =
    cq.from(Customer.class);

cq.select(customer)
  .where(
      cb.equal(
          customer.get("billingAddress").get("city"),
          "Hanoi"
      )
  )
  .orderBy(cb.asc(customer.get("id")));

List<Customer> result =
    em.createQuery(cq).getResultList();
```

### 26.1. Root must be an entity

`cq.from(Customer.class)` is valid because Customer is an entity.

Do not use:

```java
cq.from(Address.class);
```

to create a standalone root if Address is only `@Embeddable`.

### 26.2. Nested paths remain typed

With a generated JPA static metamodel, typed attributes such as `Customer_.billingAddress`/`Address_.city` can be used depending on the toolchain. This reduces typos during refactoring compared to string `"billingAddress"`.

### 26.3. Associations inside an embeddable behave differently

If ContactPoint has `@ManyToOne Region`, navigating `contactPoint.region.name` must translate into a join according to the relationship mapping. Do not apply the assumption "all embeddable properties sit in the same table" to entity associations.

---

## 27. An entity can have multiple embedded values of the same type

Example from a logistics system:

```text
Shipment (@Entity)
  pickupAddress  (@Embedded Address)
  dropoffAddress (@Embedded Address)
  returnAddress  (@Embedded Address)
```

This is the same **Java type** used three times at three different mapping sites.

### 27.1. Do not leave column naming to chance

You should name them:

```text
pickup_street / pickup_city / ...
dropoff_street / dropoff_city / ...
return_street / return_city / ...
```

using explicit overrides or a project-committed naming strategy.

### 27.2. Value objects should represent point-in-time values

A shipping address usually needs a snapshot at the time an order is placed. If Address is embedded in Order, when Customer changes their default address, old Orders are not automatically modified—which is usually desired.

Conversely, if Orders reference a shared Address entity that gets updated, shipping history can change along with the referenced record. That is a crucial domain decision.

---

## 28. Nullability of embeddables and checking persisted state

An embedded object can be null, depending on mapping/constraints. For example:

```java
private Address shippingAddress;
```

When null, the corresponding mapped columns may be NULL. When reading back, whether the provider instantiates an empty `Address` object or returns null in some "all columns null" cases has implementation/mapping details that should be verified.

### 28.1. Use explicit DB constraints when a value is required

If shipping address is required, set `nullable=false` on key columns or enforce appropriate domain validation/constraints. Do not assume `@Embedded` automatically turns the entire value object into a non-null database constraint.

### 28.2. Partial null values

An Address with a street but no city may be an invalid business state, even if the DB allows some columns to be NULL. Validate in the domain constructor and database schema if all write paths must be protected.

### 28.3. Reloading after flush/clear

Unit testing the Address constructor only tests Java invariants; integration tests need `persist(customer)`, `flush()`, `clear()`, then `find` to verify billing/shipping columns are not swapped or colliding.

---

## 29. Value equality differs from entity identity

Two Addresses:

```java
Address first = new Address(
    "12 Lake Road", "Hanoi", "100000", "VN");

Address second = new Address(
    "12 Lake Road", "Hanoi", "100000", "VN");
```

With field-based `equals/hashCode`:

```java
System.out.println(first.equals(second)); // true
```

Two Product entities with the same displayName but different IDs do **not** share the same entity identity. Entity equality/hashCode must account for primary key lifecycle/proxies/generated IDs.

### 29.1. Embeddable equality follows value semantics

For value objects, field-based equality is usually natural. If Address is immutable from the domain's perspective, equality stays stable.

### 29.2. EmbeddedId equality is even more critical

A composite ID class must have `equals/hashCode` matching its identity fields. If the ID object is mutable inside a Map/Set or after being attached to an entity, lookup/identity behavior can fail.

### 29.3. Embeddables do not participate independently in the identity map like entities

The persistence context manages Customer, rather than creating an independent identity entry for each embedded Address field like `Address#ID`.

---

## 30. Change tracking for embeddables relies on the owner

If Customer is managed:

```java
Customer customer = em.find(Customer.class, id);

customer.changeShippingAddress(
    new Address(
        "99 River Street",
        "Danang",
        "550000",
        "VN"
    )
);

em.flush();
```

The provider issues a SQL UPDATE on the Customer table per the mapping, if changes are detected and the transaction permits.

### 30.1. No need for em.persist(newAddress)

`Address` is not an entity; setting the new value on the managed Customer and flushing is the proper workflow for basic embedded mapping.

### 30.2. No cascading persist to Address as an entity

`CascadeType.PERSIST` applies to entity associations, and is not required to save the columns of an `@Embedded Address`. Do not put `cascade=ALL` on an embedded value just to insert `billing_city`.

### 30.3. Deep dirty checking of mutable embeddables

The provider can detect field changes inside an embeddable, though bytecode enhancement, property access, immutability, and equals/dirty-checking implementations can affect behavior. With value objects, replacing the whole embedded value via a domain method is usually easier to reason about and test than mutating a nested mutable field directly.

### 30.4. Owner's version

If Customer has `@Version` from a mapped superclass, when updating the owner via ORM, the version is typically managed. Address has no independent version. Concurrency checks protect the owning entity per mapping, not a separate "Address entity."

---

## 31. Mapped superclasses and lifecycle callbacks

A mapped superclass has no independent entity lifecycle, but **inherited callback methods** can apply to child entities according to lifecycle rules.

Example:

```java
@MappedSuperclass
public abstract class TimestampedBase {

    @Column(name = "updated_at")
    private Instant updatedAt;

    @PreUpdate
    protected void beforeUpdate() {
        updatedAt = Instant.now();
    }
}

@Entity
public class InventoryItem extends TimestampedBase {

    @Id
    private Long id;

    private String label;
}
```

When InventoryItem undergoes an actual UPDATE via the entity lifecycle, the inherited callback can set `updatedAt`.

### 31.1. No "mapped superclass persisted" callback

`@PreUpdate` belongs to the lifecycle of the **InventoryItem entity instance**, not a separate TimestampedBase entity.

### 31.2. Callbacks do not run on bulk JPQL updates

`UPDATE InventoryItem i SET ...` is bulk DML and does not trigger per-managed-entity callbacks like dirty checking.

### 31.3. Callbacks can affect testability

Hardcoding `Instant.now()` makes time-based tests non-deterministic. If strict audit metadata is required, consider service-layer stamping with an injected `Clock` or an auditing framework with a `DateTimeProvider`. A mapped superclass by itself does not provide dependency injection.

---

## 32. @Version and @Id in a mapped superclass

A pattern:

```java
@MappedSuperclass
public abstract class BaseEntity {

    @Id
    @GeneratedValue
    private Long id;

    @Version
    private long version;

    // getters...
}
```

Then:

```java
@Entity
public class Customer extends BaseEntity {
    private String name;
}

@Entity
public class Supplier extends BaseEntity {
    private String companyName;
}
```

### 32.1. IDs can collide across different entity types

Customer ID 42 and Supplier ID 42 are not the same entity. Identity in JPA includes the entity type/hierarchy context and primary key, not just the number `42` across the whole database.

### 32.2. Generation strategy must fit multiple tables

If every child entity uses IDENTITY on its own table, each table can generate its own IDs. If using sequence generation, sequence/generator configuration must be explicit to avoid surprises across database dialects/hierarchies.

### 32.3. @Version on child entities

A version field declared in a mapped superclass is inherited and managed by the child entity. You do not need to place a duplicate `@Version` on every child entity; an entity hierarchy normally has one version attribute under JPA rules.

### 32.4. Do not use @Version in Address hoping to lock Address separately

An embedded Address has no independent entity update/lifecycle. Concurrency is managed on Customer or the owning entity, not a separate version entry for Address.

---

## 33. Choosing superclass or composition?

A mapped superclass is often convenient when multiple entities share identical fields. However, inheritance is not always the best domain design.

### 33.1. When mapped superclass fits

```text
BaseRecord
  id
  version
  createdAt
  createdBy

Customer extends BaseRecord
Product extends BaseRecord
Invoice extends BaseRecord
```

These fields have identical mappings/semantics across multiple entity types.

### 33.2. When embeddable composition fits

```text
Customer
  @Embedded ContactInfo contact

Supplier
  @Embedded ContactInfo contact
```

ContactInfo is a cohesive value concept (phone, email, preferred channel), not an "is-a" relationship.

### 33.3. A design can combine both

```text
@MappedSuperclass AuditedRecord
   |
   +-- @Entity Customer
          |
          +-- @Embedded Address
          +-- @Embedded ContactInfo
```

**Inheritance** is for reusing common mappings; **composition** is for representing domain value concepts. They are not mutually exclusive.

### 33.4. Can an embeddable replace a base class for audit fields?

You can model `@Embedded AuditInfo` containing createdAt/updatedAt/actor fields if the domain wants to group metadata into a value object. However, you must handle lifecycle callbacks/timestamping, column overrides, and attribute access properly. There is no mandatory rule that audit fields must always live in a mapped superclass.

---

## 34. Column naming via @Embedded AuditInfo

Value grouping example:

```java
@Embeddable
public class AuditInfo {
    private Instant createdAt;
    private Instant updatedAt;

    protected AuditInfo() {}
}

@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @Embedded
    private AuditInfo audit;
}
```

This groups fields via **composition** rather than inheritance.

### 34.1. Benefits

Entity code expresses `order.getAudit().getUpdatedAt()`, grouping related metadata. Some entities without auditing also do not need to extend BaseEntity.

### 34.2. Trade-offs

- Longer query paths: `o.audit.updatedAt`.
- `AuditInfo`'s metadata is EMBEDDABLE, not a superclass.
- Audit lifecycle stamping is not automatic just because of `@Embedded`.
- If a common `@Id` is needed, it still must be declared on the entity or a mapped superclass.

### 34.3. Having both BaseEntity and embedded AuditInfo

You can use `BaseEntity` for ID/version and `AuditInfo` for timestamps/actors. This split can provide clear responsibility boundaries, though you should avoid excessive meaningless micro-abstractions.

---

## 35. Relationship to schema generation and database migration

JPA mapping metadata and the physical database schema do not stay automatically aligned at all times.

### 35.1. Mapping model

The provider reads:

```text
Customer @Entity
  inherits AuditedRecord fields
  embeds Address twice with overrides
```

and builds column metadata:

```text
customers.id
customers.version
customers.created_at
customers.billing_city
customers.shipping_city
...
```

### 35.2. Schema generation

If schema generation is enabled, the provider can create the corresponding DDL. However:

- Default column names depend on naming strategies.
- Data types depend on the dialect.
- `@Column(length/nullable/unique)` affects schema metadata.
- Constraints/indexes may require explicit declarations or migrations.
- Inheritance strategies change table layouts.
- Foreign keys and join tables depend on association mappings.

### 35.3. Production should manage migrations in a controlled manner

For production systems, tools like Flyway/Liquibase are typically used to keep DDL aligned with JPA mappings. Do not assume changing `@AttributeOverride` and deploying will safely move data from the old column to the new column.

### 35.4. Schema validation

A JPA provider may offer validate/update/generation options, but they do not replace testing migration data correctness. The metadata inspector reveals attribute types/names; SQL schema checks verify physical tables/columns exist.

### 35.5. @MappedSuperclass does not create a "base record table"

If you need a common table holding all records with foreign keys to each subtype, a plain mapped superclass does not accomplish that. You need entity inheritance/associations or a separate schema design.

---

## 36. Mapping associations via a mapped superclass

A mapped superclass can declare:

```java
@MappedSuperclass
public abstract class DepartmentOwned {

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "department_id")
    private Department department;

    protected DepartmentOwned() {}

    public Department getDepartment() {
        return department;
    }
}
```

Suppose Department is an entity.

Child entity:

```java
@Entity
@Table(name = "employees")
@AssociationOverride(
    name = "department",
    joinColumns = @JoinColumn(
        name = "home_department_id"))
public class Employee extends DepartmentOwned {

    @Id
    private Long id;

    private String fullName;
}
```

### 36.1. The association still belongs to the child entity

DepartmentOwned has no independent foreign-key row. When Employee is saved, `home_department_id` resides on the Employee table per the mapping.

### 36.2. Use override when each entity's schema differs

Another subclass may use the default `department_id`; Employee overrides it to `home_department_id`.

### 36.3. Do not treat inheritance cascading like an entity relationship

Java extending a mapped superclass is not a `@ManyToOne`/`@OneToMany` association and does not use `CascadeType` to "persist the superclass." Inherited fields are persisted as part of the child entity.

---

## 37. When do you need @Entity rather than @Embeddable?

A domain checklist:

| Question | Suggestion |
|---|---|
| Does the object have stable business identity? | Likely an entity |
| Does it need to be looked up individually by ID? | Entity |
| Does it have its own update/approval lifecycle? | Entity |
| Do multiple owners reference **one shared object**? | Entity |
| Should changing the shared object affect all owners? | Entity may make sense |
| Is the object mainly a group of values needing no ID? | Embeddable |
| Do you want to keep a snapshot at order placement time? | Embeddable usually fits |
| Do you want a query root `FROM Address`? | If yes, an entity is needed |
| Only want to reuse mappings across entities? | Mapped superclass |
| Want a polymorphic query root on the parent class? | Abstract entity |

### 37.1. The "everything named Entity" trap

Domain code might name something `MoneyEntity`, but if it only consists of amount and currency and has no identity, embeddable may be more accurate. Conversely, an "Address" could be an entity if it truly has identity and an independent lifecycle.

### 37.2. The "fewer tables is better" trap

Putting every concept into embedded columns can produce very wide tables that are hard to query independently. Creating an entity for every small field can lead to excessive JOINs, cascading, and lifecycle complexity. Choose based on business needs, cardinality, and access patterns.

---

## 38. Relationship with repositories/DAOs

Spring Data JPA repositories typically operate on an **entity root**:

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
```

Class `Customer` must be a JPA-managed entity; `Long` is the ID type.

Do not declare `JpaRepository<Address, Long>` when Address is only an embeddable, because Address has no independent primary key/entity metadata.

### 38.1. Querying by embedded fields in a repository

You can define a repository query:

```java
@Query("""
    SELECT c
    FROM Customer c
    WHERE c.billingAddress.city = :city
    ORDER BY c.id
    """)
List<Customer> findByBillingCity(String city);
```

This is a query on the Customer entity root, requiring no separate repository for Address.

### 38.2. Repository for an abstract entity

With `@Entity abstract Payment` in an inheritance hierarchy, a repository/query on Payment can handle subtypes under JPA semantics. If Payment is only `@MappedSuperclass`, there is no polymorphic JPA entity root of that kind.

### 38.3. CRUD of an embedded value through its owner

Changing an address:

```text
load managed Customer
change shippingAddress
flush / commit
```

not "save Address separately then update the foreign key" unless Address is designed as an entity.

---

## 39. Static metamodel and compile-time type safety

JPA also has the concept of **static metamodel classes**, typically generated by an annotation processor at build time.

Conceptual example:

```java
@StaticMetamodel(Customer.class)
public abstract class Customer_ {

    public static volatile SingularAttribute<Customer, Long> id;

    public static volatile SingularAttribute<Customer, Address>
        billingAddress;

    public static volatile SingularAttribute<Customer, String>
        displayName;
}
```

Actual generated code/members depend on the processor/provider and how JPA superclass attributes are inherited in the static metamodel.

### 39.1. Typed paths in Criteria

Replace:

```java
root.get("billingAddress").get("city")
```

with the corresponding generated static metamodel form if available:

```java
root.get(Customer_.billingAddress)
    .get(Address_.city)
```

Names and types must match the generated metamodel; you cannot use this code if the build does not generate `Customer_`/`Address_`.

### 39.2. Mapped superclasses also have a metamodel type

An annotation processor can generate a metamodel representing AuditedRecord and its inherited attributes, enabling Criteria to access inherited fields without literal strings. This shows that a mapped superclass is known to JPA in metadata even though it is not an entity root.

### 39.3. Do not confuse a metamodel class with an entity class

`Customer_` is a generated metadata helper, not an entity to `persist` and has no table of its own.

---

## 40. Implementing a complete JPA experiment

Suppose the persistence unit has registered the corresponding classes.

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

import java.time.Instant;

public final class MappingExperiment {

    public static Long createCustomer(
            EntityManagerFactory emf) {

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            Address billing = new Address(
                "12 Main Street", "Hanoi", "100000", "VN");

            Address shipping = new Address(
                "7 River Road", "Danang", "550000", "VN");

            Customer customer = new Customer(
                "Nguyen Lan",
                billing,
                shipping,
                Instant.parse("2026-11-15T09:00:00Z")
            );

            em.persist(customer);
            em.flush();

            Long id = customer.getId();

            tx.commit();
            return id;
        } catch (RuntimeException failure) {
            if (tx.isActive()) tx.rollback();
            throw failure;
        } finally {
            em.close();
        }
    }

    public static void verifyCustomer(
            EntityManagerFactory emf,
            Long id) {

        EntityManager em = emf.createEntityManager();

        try {
            Customer loaded =
                em.find(Customer.class, id);

            if (loaded == null) {
                throw new IllegalStateException(
                    "Customer was not persisted");
            }

            System.out.println(
                loaded.getId()
                + " / "
                + loaded.getCreatedAt()
            );

            System.out.println(
                loaded.getBillingAddress().getCity()
                + " -> "
                + loaded.getShippingAddress().getCity()
            );
        } finally {
            em.close();
        }
    }
}
```

### 40.1. Why read with a new EntityManager?

After `persist`, Customer is already managed in the current context. Reading in a fresh context lets you observe the persisted state rather than merely object identity in L1.

### 40.2. L2 cache can affect the number of SQL SELECTs

If the provider has a shared cache enabled, `find` in a new EntityManager may be served from L2. When tests need to verify **physical storage mapping**, use SQL/native inspection, disable/bypass the shared cache, or design tests accordingly.

### 40.3. Transaction model

The code uses `RESOURCE_LOCAL` and `em.getTransaction()`. In Spring/JTA-managed transactions, use the transaction manager/`@Transactional` instead of copying this exact transaction control flow onto a container-managed EntityManager.

---

## 41. Verifying the database schema on the target DBMS

After persisting a Customer:

```sql
SELECT
    id,
    version,
    created_at,
    display_name,
    billing_street,
    billing_city,
    billing_postal_code,
    billing_country_code,
    shipping_street,
    shipping_city,
    shipping_postal_code,
    shipping_country_code
FROM customers
WHERE id = ?;
```

Depending on your SQL client, use the corresponding bind parameter/placeholder.

### 41.1. What to observe

- `id/version/created_at` reside in the `customers` table despite being declared in the mapped superclass.
- `billing_city` and `shipping_city` are distinct.
- No Address table is needed for the two `@Embedded` fields.
- Data read back through JPA matches the SQL columns.
- `@Version` belongs to the owning entity.
- Schema constraints reflect required optionality.

### 41.2. Do not infer exact table names from the entity class name

`@Table(name)` may be declared or a naming strategy may transform the name. You cannot look at class `Customer` alone and assume the SQL table is capitalized `Customer`.

### 41.3. Checking metadata alongside DDL

`getMetamodel()` tells you JPA mapping types; SQL schema inspection tells you physical tables. The two sources complement each other and do not replace one another.

---

## 42. Testing embedded value updates and optimistic versioning

A test:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Customer customer = em.find(Customer.class, customerId);
    long oldVersion = customer.getVersion();

    customer.changeShippingAddress(
        new Address(
            "99 New Road", "Hue", "530000", "VN")
    );

    em.flush();

    long newVersion = customer.getVersion();

    // Check according to provider/ID/version semantics.
    // Ensure owner UPDATE and persistent version change
    // if this is an ORM-managed dirty update.

    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) tx.rollback();
    throw failure;
} finally {
    em.close();
}
```

Reload in a new context to confirm:

```text
shipping_city = "Hue"
billing_city still = "Hanoi"
created_at unchanged
owner version incremented on successful update
```

### 42.1. An embeddable has no separate transaction

Changing an Address value and committing is part of Customer's transaction. There is no standalone `tx.commitAddress()` in JPA.

### 42.2. Value equality helps detect no-ops

If the new Address equals the current Address, the domain may decide not to call the setter or return `false`. However, the actual number of UPDATEs still depends on the mapping/dirty-checking provider and other fields modified in the transaction.

### 42.3. Do not use timestamps as a substitute for version

Timestamps can collide between concurrent changes; optimistic versioning is a dedicated concurrency mechanism.

---

## 43. Behavior with null embeddables in queries

Example:

```jpql
SELECT c
FROM Customer c
WHERE c.shippingAddress.city = :city
```

If `shippingAddress` is null, its columns may be NULL; the query follows SQL NULL semantics.

### 43.1. Do not expect equals null to behave like Java

`c.shippingAddress.city = NULL` is not the valid SQL/JPA condition to find nulls. Use `IS NULL` on the appropriate attribute:

```jpql
SELECT c
FROM Customer c
WHERE c.shippingAddress.city IS NULL
```

### 43.2. An entire null embedded object is not necessarily equivalent to a null city

If an Address object has a null city but a non-null street, `city IS NULL` is still true. If business logic needs to distinguish an absent whole embedded value from partially null values, the schema/mapping/domain needs an explicit indicator or rule.

### 43.3. Nullability constraints

Columns with `nullable=false` reject null at the DB level, regardless of how the Java object graph was constructed. JPA mapping tests should include intentionally invalid scenarios to verify actual constraints.

---

## 44. Common errors and diagnostics

| Symptom | Possible cause | Resolution |
|---|---|---|
| `em.persist(Address)` fails | Address is an embeddable, not an entity | Persist the owner |
| `FROM Address a` JPQL error | Address has no entity name | Query Customer and navigate path |
| `FROM BaseRecord b` error | BaseRecord is a mapped superclass | Query child entity or design abstract entity |
| Duplicate column mapping | Same type embedded multiple times | AttributeOverrides/prefix naming |
| SQL has no AuditedRecord table | Mapped superclass does not create a table | Expected by design; inspect entity table |
| SQL has no Address table | `@Embedded` flattens fields | Expected, no separate table created |
| Table exists for Address values | `@ElementCollection` uses a collection table | Expected, still not an entity |
| `@Id` on base but subclass startup fails | Access strategy/hierarchy mapping | Check `@MappedSuperclass` and annotation placement |
| `created_at` column mapped wrong | AttributeOverride used wrong Java field name | Use persistent attribute name |
| Association FK kept old name | Used AttributeOverride instead of AssociationOverride | Override join column with the proper kind |
| EmbeddedId `find` fails | Wrong equals/hashCode/key values | Ensure key class has proper semantics |
| `@EmbeddedId` class not Serializable | Incomplete composite key contract | Implement Serializable and constructors |
| Changing embedded Address produces no DB update | Detached entity or unexpected dirty checking | Load managed owner, flush/transaction |
| Two embedded fields change together | Reused mutable object instance | Immutable/copy semantics |
| `@Version` missing in subclass | Wrong mapping hierarchy | Declare base mapped superclass properly |
| Cannot use abstract class as query root | Abstract class is mapped superclass, not entity | Use `@Entity` inheritance if polymorphism is needed |
| Repository for embeddable fails | No independent entity ID | Repository for owner |
| Metamodel doesn't see Address | Not used/scanned/registered | Check persistence unit |
| DDL names differ from annotations | Naming strategy/dialect | Inspect actual SQL/schema |
| Overridden nullable/length wrong | Forgot to declare constraints on override | Specify full `@Column` explicitly |
| New EntityManager still doesn't SELECT | L2 cache hit | Bypass/disable when testing physical DB |
| JPQL path to embedded fails | Wrong persistent attribute name/access | Check `metamodel.getAttributes()` |
| MappedSuperclass missing from `getEntities` | Expected because it's not an EntityType | Check `getManagedTypes` |
| `@Table` on mapped superclass doesn't work as expected | Mapped superclass has no own table | Put `@Table` on child entity |
| Record embeddable works on one provider, fails on another | Different extension/version | Check JPA portability |
| `@OneToMany` child change doesn't update parent | Child association doesn't dirty parent basic fields | Touch aggregate root per business rules |
| Column collision in nested `@Embedded` | Insufficient override path | Dotted attribute override/metadata review |

---

## 45. Practice A — Identifying the three types

Given the classes:

```text
Product
Order
Customer
AuditedBase
Address
Money
OrderLineId
Payment
CardPayment
```

1. Classify them by business identity/lifecycle/value/mapping reuse.
2. Mark `@Entity` for Product, Order, and Customer under appropriate assumptions.
3. Mark `@MappedSuperclass` for AuditedBase.
4. Mark `@Embeddable` for Address and Money.
5. Use `@EmbeddedId` for OrderLineId if a composite key model fits.
6. Design Payment as an abstract entity if polymorphic queries are needed.
7. Explain why classification cannot be decided solely from class names.

## 46. Practice B — Mapped superclass containing ID/version

1. Create `AuditedRecord` with `@Id`, `@GeneratedValue`, `@Version`, and `createdAt`.
2. Create `Customer` and `Supplier` extending `AuditedRecord`.
3. Mark both as entities, with separate `@Table` names.
4. Persist a Customer and a Supplier.
5. Verify SQL tables only contain `customers` and `suppliers` for the two entities.
6. Confirm `id/version/createdAt` columns exist on each table.
7. Try `FROM AuditedRecord r` and note why it is not a query root.
8. Try `FROM Customer c` and `FROM Supplier s`.
9. Read the JPA metamodel and distinguish persistence types.

## 47. Practice C — Two embedded Addresses

1. Create an `Address` embeddable with `street/city/postalCode/countryCode`.
2. Add `billingAddress` and `shippingAddress` to `Customer`.
3. Place `@Embedded` on both.
4. Inspect DDL without overrides.
5. Add full `@AttributeOverrides` with `billing_*` and `shipping_*`.
6. Persist a Customer with two different addresses.
7. Flush/clear, reload Customer.
8. Assert `billingAddress` and `shippingAddress` are accurate.
9. Inspect the SQL columns directly.
10. Change `shippingAddress` and verify `billingAddress` remains unchanged.

## 48. Practice D — Entity Address instead of embeddable

1. Define an `AddressRecord` `@Entity` with `@Id`.
2. Link Customer to `AddressRecord` via `@ManyToOne`.
3. Persist two Customers referencing the same `AddressRecord`.
4. Update `AddressRecord` and commit.
5. Observe the shared data across Customers when reloaded.
6. Compare with two snapshot embedded Addresses.
7. Discuss lifecycle/ownership/consistency.
8. Choose the design suited for the shipping address of a finalized order.

## 49. Practice E — Abstract entity vs mapped superclass

1. Create abstract `@Entity Payment`.
2. Add `@Inheritance(strategy=JOINED)`.
3. Create `CardPayment`/`BankTransfer`.
4. Persist both subclasses.
5. Query `FROM Payment p`.
6. Record the SQL JOINs/schema.
7. Try changing Payment to a mapped superclass in a separate model.
8. Observe that the polymorphic JPQL root is no longer equivalent.
9. Explain the difference between Java inheritance and JPA entity inheritance.

## 50. Practice F — @ElementCollection

1. Create Customer with `List<Address> savedAddresses`.
2. Attach `@ElementCollection` and `@CollectionTable`.
3. Persist Customer with three Address values.
4. Inspect table `customer_saved_addresses`.
5. Reload the collection after flush/clear.
6. Try adding an Address, then removing an Address.
7. Observe SQL collection synchronization.
8. Try `em.persist(address)` directly and explain why it is invalid.
9. Try `@OrderColumn` if order has business significance.
10. Compare a collection table with an entity relationship table.

## 51. Practice G — @EmbeddedId

1. Create `ExchangeRateId` containing `baseCurrency` and `quoteCurrency`.
2. Implement Serializable/equals/hashCode.
3. Create `ExchangeRate` entity using `@EmbeddedId`.
4. Persist rate USD/VND.
5. Find using a new `ExchangeRateId` with the same values.
6. Query `r.id.baseCurrency = :code`.
7. Inspect the two-column composite PK.
8. Try a key class lacking equals/hashCode and explain the risk.
9. Compare with `@IdClass`.
10. Try `@MapsId` mapping in `OrderLine` if appropriate.

## 52. Practice H — Metamodel inspection

1. Boot EntityManagerFactory with the managed types registered.
2. Call `getMetamodel().getEntities()`.
3. Call `getMetamodel().getEmbeddables()`.
4. Call `getMetamodel().getManagedTypes()`.
5. Print `getJavaType()` and `getPersistenceType()` for each type.
6. Compare EntityType/EmbeddableType/MappedSuperclassType.
7. Call `getDeclaredAttributes()` and `getAttributes()` on Customer.
8. Confirm inherited `id`, `version`, and `createdAt`.
9. Verify `billingAddress` has persistent type EMBEDDED.
10. Try calling `metamodel.entity(Address.class)` and explain the type mismatch.
11. Sort output by name for deterministic test results.

## 53. Practice I — JPQL and Criteria

1. Create 10 Customers with different billing cities.
2. Write JPQL `WHERE c.billingAddress.city = :city`.
3. Write Criteria `root.get("billingAddress").get("city")`.
4. Compare resulting IDs.
5. Change `@AttributeOverride` for `billing_city`.
6. Verify JPQL/Criteria still use Java attribute names.
7. Enable SQL logging and observe the physical column name.
8. Try using Address as query root and explain the error.
9. If static metamodel is available, replace string paths with `Customer_`/`Address_`.

## 54. Practice J — Association override

1. Create a `Region` entity with an ID.
2. Create a `ContactPoint` embeddable referencing `Region` via `@ManyToOne`.
3. Embed `ContactPoint` into `Customer`.
4. Use `@AssociationOverride` to change FK to `shipping_region_id`.
5. Persist Customer and Region.
6. Verify the FK column in SQL.
7. Try `@AttributeOverride` on `region` and explain why it is the wrong kind.
8. Inspect the JPA metamodel association attribute.

## 55. Practice K — Access type and inheritance

1. Create a mapped superclass with `@Id` on a field.
2. Create a child entity with `@Column` on fields.
3. Record mapping metadata using `getAttributes`.
4. Write another experimental model using getter annotations.
5. Use `@Access` when controlled mixed access is needed.
6. Check for duplicated/missing attributes.
7. Try `@Transient` for a calculated property.
8. Explain why annotation placement affects metadata.
9. Run provider bootstrap/schema validation tests.

## 56. Practice L — Changing embedded values and version

1. Persist Customer with billing/shipping Addresses.
2. Record owner version.
3. Replace `shippingAddress` with a new Address.
4. Flush/commit.
5. Reload Customer in a new context.
6. Verify shipping fields changed and billing fields did not.
7. Verify version incremented per successful ORM update.
8. Try concurrent updates using two EntityManagers.
9. Check the conflict and persisted state after rollback.
10. Explain why Address has no standalone `@Version`.

---

## 57. Design checklist before implementation

| Question | Decision to finalize |
|---|---|
| Does the class have independent business identity? | Choose entity when needed |
| Does it need `EntityManager.find` by ID? | Entity |
| Does it need a query root on this class? | Entity/abstract entity |
| Only need mapping inheritance? | Mapped superclass |
| Need a polymorphic query root for the superclass? | Abstract entity, not mapped superclass |
| Can value-object composition be used? | Embeddable |
| Does the value have meaning independent of its owner? | If yes, consider entity |
| Does the entity hierarchy have a valid ID? | `@Id`/`@EmbeddedId` |
| Does the mapped superclass have shared ID/version? | Proper inherited mapping |
| Using an inheritance strategy? | Only when entity hierarchy requires it |
| Embedding the same embeddable multiple times? | Explicit `AttributeOverrides` |
| Does the embeddable have an association? | `AssociationOverride` for FK |
| Are there nested embeddables? | Dotted attribute paths |
| Is there a collection of value objects? | `ElementCollection` and `CollectionTable` |
| Does the collection need stable ordering? | `@OrderColumn` or appropriate design |
| Is there a composite key? | `EmbeddedId`/`IdClass` + equality |
| Is a relationship part of the ID? | `@MapsId` when appropriate |
| Is the access strategy consistent? | `@Id` placement/`@Access` |
| Does the metamodel recognize the right types? | `getEntities`/`getEmbeddables`/`getManagedTypes` |
| Do queries use entity name or table name? | JPQL uses entity name |
| How are embedded fields queried? | Path through owner |
| Does the mapping create the right columns? | SQL logs/schema inspect |
| Are column nullability/lengths right? | `@Column`/overrides/schema constraints |
| Do child entities inherit callbacks? | Per lifecycle rules |
| Is optimistic versioning needed? | `@Version` on entity/mapped superclass |
| Are embedded values managed like entities? | Do not persist/merge directly |
| Are proxies/lazy loading involved in associations? | Separate fetch plan |
| Tested flush/clear? | Verify persisted state |
| Is second-level cache active during tests? | Avoid mistaking cache hits for SQL absence |
| Are production DDL migrations ready? | Schema managed via migrations |
| Relying on provider-specific record mapping? | Verify portability |
| Are history/snapshot values required? | Domain value semantics |
| Tested concurrent updates? | Owner version/locking |

---

## 58. Misconceptions to avoid

### 58.1. "@MappedSuperclass is an abstract entity"

False. A mapped superclass is not an entity type/query root. An abstract class annotated with `@Entity` remains an entity type usable in polymorphic queries.

### 58.2. "Every entity always has one dedicated SQL table"

False. Entity inheritance can share a table or span multiple tables; `@SecondaryTable` also spreads one entity across multiple tables.

### 58.3. "@MappedSuperclass creates a base table"

False. Mapping declarations are inherited by child entities without creating a separate entity table for the parent class.

### 58.4. "@Embeddable creates a table named Address"

False for ordinary `@Embedded`. However, an element collection of embeddables can use a collection table—which still does not create entity identity per element.

### 58.5. "Having @Column means the class must be an entity"

No. `@Column` can appear in a mapped superclass or embeddable and applies to the storage mapping of the owner/child entity.

### 58.6. "Every object with an ID in Java is a JPA entity"

No. JPA entity identity requires a valid mapping. An embedded ID object holds key values but is not an entity.

### 58.7. "@EmbeddedId turns the ID class into an entity"

No. The ID class is an embeddable; the entity uses it for identification.

### 58.8. "An embeddable can never contain an association"

Too strong. An embeddable can contain associations per mapping rules; the association target remains a separate entity.

### 58.9. "@AttributeOverride overrides every column including FKs"

No. Changing an association's join column requires an appropriate `@AssociationOverride`.

### 58.10. "Modifying an @Embedded Address requires no transaction"

If a managed owner needs changes synchronized to the DB, transaction and flush/commit rules still apply. Embeddables have no separate transactions.

### 58.11. "Persist Address first, then persist Customer"

An Address embeddable is not persisted separately. Assign the value to Customer and persist the owner.

### 58.12. "Use CascadeType.ALL to save basic embedded columns"

Unnecessary. Cascade semantics apply to entity relationships; embedded basic values are mapped as state of the owner.

### 58.13. "Customer and Supplier extending BaseEntity share a domain ID space"

No. They are different entity types; identity is not merely a Long value across the entire application.

### 58.14. "Java extends means JPA polymorphic query"

No. Only a proper entity hierarchy provides entity polymorphism/query roots; a mapped superclass creates no query root.

### 58.15. "@Entity(name) is the SQL table name"

No. `@Entity(name)` sets the JPQL entity name; `@Table(name)` sets the primary table name.

### 58.16. "Query Address via FROM Address because it has metadata"

No. Managed type does not mean entity root. `EmbeddableType` has metadata but is not an `EntityType`.

### 58.17. "EntityManagerFactory.getMetamodel().getEntities() returns all managed classes"

No. Only entity types; `getManagedTypes` includes recognized mapped superclasses and embeddables.

### 58.18. "@Column on a field is always read even when JPA chooses property access"

Not guaranteed. Mapping annotations must obey access type/mixed access rules.

### 58.19. "Two @Embedded fields of the same type automatically name columns portably"

Do not rely on provider implicit naming. Use explicit overrides when a stable schema is needed.

### 58.20. "An embeddable Java object is immutable under JPA"

No. JPA does not forbid field setters/mutation. Value immutability is a design choice; provider support for immutable classes/records has version limitations.

### 58.21. "Embedded basic attributes always live in an unchangeable single table"

No. In `@ElementCollection` there is a collection table; moreover, embeddables can contain associations.

### 58.22. "MappedSuperclass has its own EntityManager lifecycle"

No. Its callbacks/mappings are used by child entities; you do not persist a superclass instance as an entity.

### 58.23. "Seeing updated_at column means @PreUpdate on the mapped superclass runs on bulk UPDATE"

No. Bulk JPQL/native updates do not trigger per-entity lifecycle callbacks like dirty checking.

### 58.24. "Looking only at class annotations is enough to verify the schema"

No. You must inspect inherited mappings, overrides, provider naming strategy, SQL dialect, and physical schema.

---

## 59. Review questions

1. What is the most important difference among the three annotations `@Entity`, `@MappedSuperclass`, and `@Embeddable`?
2. Why is a managed type not necessarily an entity?
3. What is JPA persistent identity?
4. Does a mapped superclass create a separate table?
5. Does an embeddable used with ordinary `@Embedded` create a separate table?
6. When does an embeddable appear in a collection table?
7. How does an abstract class with `@Entity` differ from `@MappedSuperclass`?
8. Can you perform a polymorphic query `FROM Payment` when Payment is a mapped superclass?
9. What different needs do `@Inheritance(JOINED)` and mapped superclasses solve?
10. Why can a single entity use multiple SQL tables?
11. Can Customer's ID be declared in a mapped superclass?
12. Does `@Version` on a mapped superclass apply to child entities?
13. Why can't a mapped superclass instance be persisted directly?
14. Why can't `em.find(Address.class, id)` be used for an embeddable?
15. What signs indicate Address should be an entity rather than an embeddable?
16. Why might an Address value need `equals/hashCode`?
17. Do two Java Address instances equal by value mean the same entity?
18. Why is a shared mutable embeddable instance risky?
19. How are `@AttributeOverrides` used for billing/shipping?
20. Is the `name` parameter of `@AttributeOverride` a Java field name or a SQL column name?
21. When is `@AssociationOverride` used?
22. Does a `@ManyToOne` inside an embeddable turn the embeddable into an entity?
23. How do nested embeddables override attribute paths?
24. How does `@ElementCollection` differ from `@OneToMany` with an entity?
25. Does a collection table guarantee each Address has its own entity ID?
26. What does `@EmbeddedId` represent?
27. Why does an EmbeddedId class need Serializable/equals/hashCode?
28. What type of key object does `EntityManager.find` on `ExchangeRate` accept?
29. How do `@IdClass` and `@EmbeddedId` differ in mapping shape?
30. What mapping does `@MapsId` help resolve?
31. How is JPA field access/property access determined?
32. Why does `@Id` placement affect persistent attributes?
33. When should `@Access` be used?
34. What is the purpose of `@Transient`?
35. Why is metadata not synonymous with physical SQL schema?
36. Where do `EntityType`/`MappedSuperclassType`/`EmbeddableType` differ?
37. Which groups do `getEntities()` and `getManagedTypes()` return?
38. How do `getDeclaredAttributes()` and `getAttributes()` differ?
39. Can `mm.entity(AuditedRecord.class)` be used?
40. Can `mm.embeddable(Address.class)` be used when Address is recognized?
41. Which annotation does `EntityType.getName()` correspond to?
42. When using `@Entity(name="Client")` and `@Table(name="customers")`, which name does JPQL FROM use?
43. How do you write a JPQL filter by `billingAddress.city`?
44. Can a Criteria Root be Address when Address is only `@Embeddable`?
45. What errors does a typed static metamodel help prevent?
46. Why should you test persist/flush/clear/find?
47. When using an L2 cache, is a new EntityManager guaranteed to issue a SQL SELECT?
48. Why does `@Embedded` not require `CascadeType.PERSIST`?
49. Through which entity is concurrency of an embedded Address managed?
50. Does changing Address on a detached Customer automatically save to the DB?
51. When can mapped superclass callbacks run?
52. Why is bulk JPQL UPDATE not equivalent to per-entity dirty checking callbacks?
53. Why must schema migrations be checked when changing AttributeOverrides?
54. When should composition be chosen over inheritance?
55. Why is storing an Address snapshot in Order usually different from referencing Customer's Address entity?
56. What errors tend to arise when mapping the same embeddable twice?
57. What factors besides annotations determine SQL physical columns?
58. When does an abstract parent entity change the query model?
59. What kinds of mistakes does a metadata inspector help detect?
60. Summarize a rule for choosing Entity/MappedSuperclass/Embeddable in your project.

---

## 60. End-of-lesson cheat sheet

| Goal | JPA representation | Note |
|---|---|---|
| Object with own ID and lifecycle | `@Entity` | Valid `@Id`/`@EmbeddedId` |
| Reuse common mappings | `@MappedSuperclass` | No standalone JPQL root/table |
| Represent a group of values | `@Embeddable` | No independent EntityManager lifecycle |
| Embed Address in Customer | `@Embedded` | Columns usually in owner table |
| Embed Address twice | `@AttributeOverrides` | Avoid duplicate columns |
| Change FK of embedded association | `@AssociationOverride` | Different from overriding basic columns |
| Embed nested embeddables | `@Embedded` inside embeddable | Dotted property paths for overrides |
| List of value objects | `@ElementCollection` | Collection table may appear |
| Composite key as value object | `@EmbeddedId` | Key class equals/hashCode |
| FK inside composite ID | `@MapsId` | Linked identity and relationship |
| Polymorphic query by base type | Abstract `@Entity` | Entity inheritance strategy |
| Query child entity | JPQL `FROM Customer c` | Not `FROM AuditedRecord` |
| Filter by embedded city | `c.billingAddress.city` | Path through owner |
| Access metadata | `emf.getMetamodel()` | `ManagedType != EntityType` |
| List entities | `getEntities()` | Excludes mapped superclass/embeddable |
| List managed classes | `getManagedTypes()` | Includes all three groups |
| Choose field/property mapping | `@Id` placement / `@Access` | Follow hierarchy rules |
| Check physical schema | SQL logs + DB inspection | Different from metamodel |
| Test persist mapping | Persist / flush / clear / find | Watch L2 cache |
| Manage updating embedded state | Mutate owner then flush/commit | Do not persist Address separately |
| Concurrency on embedded values | Owner `@Version` | Value object has no standalone version |
| Use record/immutable embeddable | Check provider/version | Not automatically portable |

### Concluding diagram

```text
                    JAVA CLASS TO PERSIST
                              |
                              v
                  Has own identity/lifecycle?
                         /          \
                       YES           NO
                        |             |
                        v             v
                    @Entity       Only shared mapped
                        |         fields across entities?
                        |             /          \
                        |           YES           NO
                        |           |              |
                        |           v              v
                        |    @MappedSuperclass   Is a value component?
                        |                          /        \
                        |                        YES         NO
                        |                        |            |
                        |                        v            v
                        |                   @Embeddable   Java helper/
                        |                                 non-persistent
                        v
                @Id / @EmbeddedId
                        |
                        v
             Identity map + JPA lifecycle
                        |
                        v
                Entity table mapping

@MappedSuperclass:
  attributes inherited by entity metadata and tables

@Embeddable:
  fields embedded into owner mapping or collection table

Metamodel:
  ENTITY / MAPPED_SUPERCLASS / EMBEDDABLE
```

**Closing principle:** `@Entity`, `@MappedSuperclass`, and `@Embeddable` can all contribute persistent attributes to the Java model, but **they do not share the same identity, query semantics, or database mapping responsibility**. An entity is an independently managed JPA object; a mapped superclass shares mappings with entity subclasses without creating an entity root; an embeddable represents a value component stored via its owner. When designing, identify **domain identity and lifecycle** first, then choose annotations, overrides, and inheritance strategies. Finally, verify with the **JPA metamodel**, JPQL/Criteria, SQL schema, and persist/flush/reload tests—never relying solely on class names or the intuition that "one class corresponds to one table."
