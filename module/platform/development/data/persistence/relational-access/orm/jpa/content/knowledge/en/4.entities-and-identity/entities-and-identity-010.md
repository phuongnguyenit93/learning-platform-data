# Entity Class Constraints and Support for Immutable Objects Across Versions

In plain Java, an *immutable object* is typically designed with a `final class`, `private final` fields, full initialization via constructor, and no state mutation after creation. This design has clear advantages: easier reasoning, fewer bugs from unintended mutation, and convenience as a value object.

However, **a JPA entity is not an arbitrary Java object**. An entity has durable identity in the database, must be instantiated by the provider during queries, is tracked in a persistence context, and can be synchronized back when its state changes. Therefore, the JPA specification imposes constraints on **class kind, constructors, the `final` modifier, fields, and state access**.

A common point of confusion is conflating **preventing business code from mutating an entity** with **strict Java-level immutability**. A class without public setters can still be completely valid in JPA; conversely, a Java `record` is immutable yet cannot be annotated with `@Entity` under Jakarta Persistence 3.2. Support for using `record` in mappings also differs across specification versions.

This lesson explains those constraints, how to design entities with controlled mutability, and how to leverage immutable value objects while preserving JPA compatibility.

## 1. Why Does JPA Impose Constraints on Entities?

A simple snippet:

```java
Book book = em.find(Book.class, 42L);
book.changeTitle("Jakarta Persistence");
// At flush/commit, the provider can detect changes and send an UPDATE.
```

Behind `find()`, the provider performs multiple tasks:

1. Uses metadata to determine which table `Book` maps to and where its primary key lies.
2. Creates or retrieves a corresponding instance in the persistence context.
3. Reads data from JDBC and populates the mapped attributes.
4. Optionally prepares proxies or bytecode enhancement for lazy loading and change tracking.
5. Detects modifications on managed entities and synchronizes them to the database.

An object designed as a `final class` with only an all-arguments constructor and all `final` fields does not directly satisfy these mechanisms under JPA's portable contract. Some providers support additional proprietary cases; however, **working with one provider does not mean specification compliance for migrating to another**.

### Entities and Value Objects Have Different Jobs

| Characteristic | Entity | Value Object |
|---|---|---|
| How the same domain object is identified | Based on stable identity, such as a primary key | Based on attribute values |
| Lifecycle | New, managed, detached, removed | Typically created and replaced wholesale with another instance |
| Relationship with JPA | Has persistence identity and persistence context | Typically basic types, embeddables, or DTOs |
| Mutability | Tracked and updated by the provider | Usually prefers immutability |
| Examples | `Book`, `Customer`, `Order` | `Address`, `Money`, `DateRange` |

In Domain-Driven Design (DDD), making value objects immutable and constraining entity mutations complement each other: entities hold identity, while constituent values can be replaced as whole units.

## 2. Mandatory Requirements for `@Entity` Classes

Under **Jakarta Persistence 3.2**, the core rules in the *The Entity Class* section are:

- The class is annotated with `@Entity` or declared as an entity in XML mapping.
- The entity must be a **top-level class** or a **static nested class** (`static nested class`). `enum`, `record`, and `interface` cannot be used as entities.
- The entity must have a **`public` or `protected` no-argument constructor** so the provider can instantiate it. Additional constructors may exist for application code.
- The entity class itself **must not be `final`**.
- Entity methods and **persistent instance fields** **must not be `final`**.
- An entity can be an `abstract` class or a concrete class, and can participate in suitable inheritance hierarchies.
- Persistent state must be represented via fields or JavaBeans properties following JPA access-type rules.
- Every entity must have a primary key, declared on the root entity or a mapped superclass in the hierarchy.

These rules are requirements of the **specification**. A provider may extend mapping capabilities beyond the specification, but code relying on extended behavior sacrifices portability.

### 2.1. Valid Entity Using Field Access

```java
package example.domain;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "books")
@Access(AccessType.FIELD)
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @Version
    private long version;

    protected Book() {
        // JPA provider uses this constructor when instantiating the entity.
    }

    public Book(String title) {
        changeTitle(title);
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public void changeTitle(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        this.title = newTitle;
    }
}
```

`Book` is non-`final`, has `protected Book()`, has non-`final` persistent fields, and has an `@Id`. Thanks to `@Access(AccessType.FIELD)`, the provider can read/write mapped fields without the application exposing public setters for `id` or `version`.

The application still enforces a **controlled domain API**: changing the title must go through `changeTitle()`, which validates business rules. This is an example of **encapsulation / controlled mutability**, not a strictly immutable object.

### 2.2. The No-Argument Constructor Is for Provider Instantiation

**Invalid if portability is required:**

```java
@Entity
public class Book {
    @Id
    private Long id;
    private String title;

    public Book(String title) {
        this.title = title;
    }
}
```

When a developer declares a parameterized constructor, Java stops generating a no-argument constructor automatically. The entity above lacks the constructor JPA requires.

**Fix:**

```java
@Entity
public class Book {
    @Id
    private Long id;
    private String title;

    protected Book() {
    }

    public Book(String title) {
        this.title = title;
    }
}
```

The no-argument constructor does not need to repeat all logic from the business constructor. The provider may instantiate a blank instance and then populate state from the database. Therefore, avoid putting critical business logic in the no-arg constructor assuming all fields already hold complete values at that instant.

`private` or package-private constructors may be accepted by certain providers under specific conditions, yet they fail the portable `public`/`protected` requirement of Jakarta Persistence 3.2.

### 2.3. Entities Must Not Be `final`

```java
@Entity
public final class Book { // Invalid under standard JPA.
    @Id
    private Long id;

    protected Book() {}
}
```

One practical reason is that many providers use **subclass proxies extending the entity** to implement lazy loading. A `final` class cannot be subclassed; `final` methods cannot be overridden. However, the `final` restriction is a specification requirement, not merely a trick to avoid lazy-loading bugs: even if a given query uses no proxy, a `final` class is still not a portable entity design.

`abstract` entities are allowed and useful for inheritance mapping. For example, an abstract `Payment` entity can have child entities `CardPayment` and `TransferPayment`. Making an entity `abstract` does not remove constructor or persistent-field rules.

### 2.4. Persistent Fields Must Not Be `final`

```java
@Entity
public class Book {
    @Id
    private final Long id;      // Invalid under standard JPA.

    private final String title; // Persistent fields must also not be final.

    // ...
}
```

Java `final` fields can typically only be assigned once during initialization. By contrast, the provider needs to populate database query results into the entity according to the access strategy and may update state during merge, refresh, or association synchronization.

Field `final` must also be distinguished from **business-level identifier immutability**. Preventing callers from changing the primary key **does not require declaring the Java field `final`**. You can use `private Long id`, omit `setId()`, and expose only `getId()`. The provider can still hydrate/assign `id` as needed.

Constants that are not persistent state, such as `private static final String TYPE = "BOOK";`, do not fall under *persistent instance variables*. Avoid misunderstanding this as forbidding every `final` declaration on any constant inside an entity.

### 2.5. Field Visibility and Access Type

Per the specification, entity instance fields representing state must have `private`, `protected`, or package-private visibility. Persistent fields should not be exposed as `public`.

JPA has two primary access strategies:

| Access Strategy | Where Metadata Typically Sits | How the Provider Reads and Writes Values |
|---|---|---|
| **Field access** | Fields, e.g., `@Id private Long id` | Provider accesses fields directly |
| **Property access** | Getters, e.g., `@Id public Long getId()` | Provider uses JavaBeans property accessors |

With **field access**, setters can be omitted and only business methods exposed. With **property access**, getters must have suitable visibility, and property accessors must allow the provider to perform necessary reads and writes. The specification details requirements for JavaBeans properties; never delete setters arbitrarily under property access just to force a class to look "immutable".

Property access example:

```java
@Entity
@Access(AccessType.PROPERTY)
public class Category {
    private Long id;
    private String name;

    protected Category() {}

    @Id
    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    protected void setName(String name) {
        this.name = name;
    }
}
```

Business code sees no public setters here, while the provider still has the setters it needs. In practice, field access is usually simpler when designing entities around domain behaviors instead of bulk setters.

### 2.6. Entity Identity and Persistent State

An entity needs an `@Id` or `@EmbeddedId` primary key to establish identity in the persistence context and database. **Immutability of the primary key once an entity is persistent** is an important rule:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;

public Long getId() {
    return id;
}

// Do not provide public setId(Long).
```

While an entity is managed, the application should never alter its primary key. Mutating the primary key of an already-persistent entity has no portable semantics guaranteed by JPA. If a mutable business code is needed, model it as a separate attribute rather than the identifier.

An entity differs from an immutable value object by having **identity and lifecycle**. Within the same persistence context, JPA maintains one consistent managed instance for a given entity identity; to update that entity, you normally mutate state on the managed instance rather than creating a brand-new instance every time like replacing a `record`.

## 3. How Do Java Immutable Objects and "Read-Only Entities" Differ?

The concept of "immutability" spans at least four levels that are easily conflated:

| Goal | Common Implementation | Does It Make the Entity a Java Immutable Object? |
|---|---|---|
| **Hide mutation APIs** | Private fields, no public setters, business methods only | No; fields still change internally / via provider |
| **Prevent updating certain columns after INSERT** | Mapping such as `@Column(updatable = false)` | No; only affects generated SQL updates for that column |
| **Provider treats an entity as read-only** | Provider-specific mechanism such as Hibernate `@Immutable` | No; the Java object can still be mutated in RAM |
| **True language-level immutability** | `final class`, `private final` fields, full constructor / `record` | Not portable as `@Entity` under JPA 3.2 |

Example:

```java
@Column(name = "created_by", updatable = false)
private String createdBy;
```

`updatable = false` omits this column from `UPDATE` statements generated from the mapping. It **does not prevent** code from calling a setter or modifying the field in memory, does not guard records against direct SQL, and does not automatically make the whole entity read-only.

Similarly, `@Version` supports **optimistic locking** to detect concurrent update conflicts. It does not make an entity immutable.

### "No Setters" Does Not Equal Immutable

```java
@Entity
public class UserAccount {
    @Id
    private Long id;

    private String displayName;

    protected UserAccount() {}

    public String getDisplayName() {
        return displayName;
    }

    public void rename(String newName) {
        this.displayName = newName;
    }
}
```

At the API level, external code cannot assign arbitrarily via `setDisplayName(...)`. Yet `rename()` still mutates state. When the entity is managed, the provider can dirty-check and update the DB.

That is usually the **more appropriate design for JPA entities**: constraining mutation entry points and protecting invariants while still allowing the provider to run the ORM lifecycle.

## 4. Evolution of Rules Across JPA / Jakarta Persistence Versions

Entity constraints have a long history and generally do not change abruptly. Notable changes around immutable data objects mainly concern **embeddables and composite-key classes**, not turning `@Entity` into a Java `record`.

| Specification | Namespace / Characteristics | Entity Class | Support for Immutable Records |
|---|---|---|---|
| **JPA 2.2** | `javax.persistence` | Top-level class; `public`/`protected` no-arg; non-`final` class/methods/persistent fields | Java `record` is not a portable JPA 2.2 model |
| **Jakarta Persistence 3.0** | Moved to `jakarta.persistence` | Keeps top-level, non-final, no-arg requirements | Record embeddable not yet standardized |
| **Jakarta Persistence 3.1** | Added APIs, kept core class constraints | Still requires top-level, non-final, no-arg | Records are not yet portable embeddables in 3.1 |
| **Jakarta Persistence 3.2** | Expanded class and key models | Entity may be top-level **or static nested**; still rejects `record`/`final` | **Allows `record` as `@Embeddable` and composite primary key classes** |
| **Jakarta Persistence 4.0 (working draft)** | API under active design and evolution | Drafts still keep entities non-final, no-arg, without records as entities | Rely only on finalized features supported by your provider at deployment |

**Version note:** the table above describes **specification** guarantees, not claims that every Hibernate/EclipseLink release implements every feature completely. Before choosing record-based mappings, verify *Jakarta Persistence API version*, *provider*, *Java version*, and test results on the target DB.

### 4.1. Switching `javax.persistence` to `jakarta.persistence` Does Not Remove Entity Constraints

Two imports from two API generations:

```java
// JPA 2.2
import javax.persistence.Entity;

// Jakarta Persistence 3.x
import jakarta.persistence.Entity;
```

Changing the namespace is an important dependency and runtime migration step. It **does not automatically allow** `final` entities, `record @Entity`, or omitting no-arg constructors in portable code.

### 4.2. The 3.2 Milestone: Records as Embeddables, Not Entities

Java `record` naturally fits **value** containers. In Jakarta Persistence 3.2, a `record` can be annotated with `@Embeddable`:

```java
package example.domain;

import jakarta.persistence.Embeddable;

@Embeddable
public record Address(
        String street,
        String city,
        String countryCode
) {}
```

A record has `final` components and a canonical constructor taking values, with no no-argument constructor. In version 3.2, this is a **valid embeddable per the specification** because records are supported via instantiation through the constructor matching their components.

Records still **cannot** be declared as:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity // Invalid under Jakarta Persistence 3.2.
public record Book(Long id, String title) {}
```

The reason is not invalid Java syntax for the annotation, but that a `record` does not satisfy JPA entity class requirements: the record itself is `final`, its components are `final`, it lacks the entity mutation/state model, and it violates entity rules.

## 5. Designing a Controlled-Mutability Entity + Immutable Embeddable

A strong pattern is letting the entity hold the primary key and lifecycle, while value-based descriptors are modeled as immutable records.

### 5.1. Entity Owning an Immutable `Address`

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

    private String name;

    @Embedded
    private Address address;

    protected Customer() {}

    public Customer(String name, Address address) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        if (address == null) {
            throw new IllegalArgumentException("address must not be null");
        }
        this.name = name;
        this.address = address;
    }

    public Long getId() {
        return id;
    }

    public Address getAddress() {
        return address;
    }

    public void moveTo(Address newAddress) {
        if (newAddress == null) {
            throw new IllegalArgumentException("address must not be null");
        }
        this.address = newAddress;
    }
}
```

When changing address:

```java
Customer customer = em.find(Customer.class, 10L);
customer.moveTo(new Address(
    "12 Nguyen Hue",
    "Ho Chi Minh City",
    "VN"
));
```

There is no `customer.getAddress().setCity(...)` because `Address` is an immutable record. Instead of editing individual attributes of a value object, the application **creates a new value and assigns it to the managed entity's field**. The provider detects that the entity's state changed and synchronizes the address columns according to the mapping.

Important distinctions:

- `Customer` remains a mutable entity: the `address` field is not `final`.
- `Address` is an embeddable without its own identity: its values live as part of `Customer`'s state.
- Do not call `em.persist(address)` to save `Address` independently like an entity.
- Do not treat one embedded object shared across multiple entities as an object with an independent lifecycle; with an immutable record, values can be reused at the Java layer, yet each embeddable mapping remains state belonging to its owning entity.

### 5.2. Pre-3.2 Example: Plain Embeddable Class

In JPA 2.2 or Jakarta Persistence 3.0/3.1, to keep code portable, `Address` can be modeled as a regular `@Embeddable` class:

```java
import jakarta.persistence.Embeddable;

@Embeddable
public class Address {
    private String street;
    private String city;
    private String countryCode;

    protected Address() {}

    public Address(String street, String city, String countryCode) {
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
}
```

This snippet uses the Jakarta 3.0/3.1 namespace; if compiling against JPA 2.2, change the import to `javax.persistence.Embeddable`.

This class has no public setters, making external mutation difficult. Still, its fields are **not `final`**, and the class is structured so the provider can instantiate and populate data. This provides a **near-immutable API**, though not language-level immutability in Java.

If an older provider supported record embeddables through proprietary extensions prior to Jakarta Persistence 3.2, that is a **provider-specific** capability and should not be cited as a Jakarta Persistence 3.1 guarantee.

### 5.3. When You Need an Immutable Composite Key

In Jakarta Persistence 3.2, a composite primary key class can be a Java record. Example using `@EmbeddedId`:

```java
package example.domain;

import jakarta.persistence.Embeddable;

@Embeddable
public record OrderLineId(
    Long orderId,
    Integer lineNo
) {}
```

```java
package example.domain;

import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @EmbeddedId
    private OrderLineId id;

    private String productName;

    protected OrderLine() {}

    public OrderLine(OrderLineId id, String productName) {
        this.id = id;
        this.productName = productName;
    }

    public OrderLineId getId() {
        return id;
    }
}
```

The `OrderLineId` key has **value** semantics and Java-generated `equals()` and `hashCode()`. That is a real benefit of records for composite keys, though note:

- Key components must have types matching the DB columns.
- Key equality must stay consistent with equality of the database data types.
- Once the entity is saved, never replace `id` with a different primary key value.
- Using a record as `@EmbeddedId` or `@IdClass` requires a provider actually supporting Jakarta Persistence 3.2 or an equivalent feature.

Composite keys with `@IdClass` can also use records starting in 3.2, provided attribute name and type mappings between the id class and entity follow JPA rules. Never infer from this that **every record** is an entity; the record here merely acts as the **key representation class**.

## 6. How Might Hibernate Accept Non-Standard Designs?

Hibernate ORM provides more flexibility than portable JPA requires. For example, depending on version and bytecode enhancement configuration:

- It may accept `final` entities or `final` methods in certain cases; however, proxy-based lazy loading can be limited.
- It may accept package-private no-arg constructors, or synthesize constructors during enhancement.
- It may handle certain `final` persistent fields; however, value hydration, reflection, and Java-version compatibility carry risks.
- It supported record value types before the feature was standardized.

Therefore, the question should never be just **"Does Hibernate run it?"**, but also:

1. Does the Hibernate version in use support this case?
2. Do enhancement settings and proxy generation impose side effects?
3. When switching providers or upgrading Java/JPA, will the code keep working?
4. Do we genuinely need to break standard constraints, or can we simply hide setters and use immutable embeddables?

If the goal is JPA fundamentals and cross-provider portability, **adhere to non-final + no-arg + non-final persistent fields** for entities. Use provider-specific exceptions only after accepting the technical trade-offs and verifying their impact.

### 6.1. Hibernate's `@Immutable` Does Not Turn an Entity into a Java Record

Hibernate offers `org.hibernate.annotations.Immutable`:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import org.hibernate.annotations.Immutable;

@Entity
@Immutable
public class AuditSnapshot {
    @Id
    private Long id;

    private String message;

    protected AuditSnapshot() {}

    public Long getId() {
        return id;
    }

    public String getMessage() {
        return message;
    }
}
```

For an entity annotated with Hibernate `@Immutable`, in-memory state changes **are not synchronized down to the database** as normal updates by Hibernate; Hibernate can also reduce dirty-checking/snapshot overhead for that entity. This is a **Hibernate runtime ORM policy**.

It **does not mean**:

- The class becomes Java `final` or fields become `final`.
- State is protected from direct SQL statements, other systems, or non-ORM access.
- `@Immutable` is portable JPA across all providers; this annotation belongs to Hibernate.
- Every state modification throws an exception. Per Hibernate documentation, in-memory changes on immutable entities are typically ignored during synchronization.

In applications needing mandatory immutability at the **database level**, you may need database permissions, constraints, triggers, or an append-only insert architecture per business requirements. An ORM annotation alone is neither a security boundary nor an absolute integrity guarantee.

### 6.2. `@Column(updatable = false)` vs. `@Immutable`

| Setting | Scope | Limitations to Understand |
|---|---|---|
| `@Column(updatable = false)` | Individual column in JPA-generated SQL `UPDATE` | Does not block in-RAM mutations; column is still included in `INSERT` |
| Hibernate `@Immutable` | Entity/collection/attribute within Hibernate annotation scope | Not portable; does not alter Java `final` rules |
| No public setters | Java class API | Provider still retains permission to hydrate or modify persistent fields |
| DB constraints | Enforced by DBMS via schema/permissions | Does not determine whether an entity is valid under JPA |

## 7. Choosing an Immutability Design Fitted to Each Layer

Not every object holding database data needs to be an entity. Proper classification usually solves immutability needs better than forcing an entity to be `final`.

### 7.1. Entities with Identity: Manage Mutations Through Domain Behavior

Account example:

```java
@Entity
public class Account {
    @Id
    @GeneratedValue
    private Long id;

    private boolean active;

    protected Account() {}

    public void deactivate() {
        if (!active) {
            return;
        }
        this.active = false;
    }

    public boolean isActive() {
        return active;
    }
}
```

External callers have no `setActive(boolean)` to flip state arbitrarily; `deactivate()` expresses a domain state transition. The provider can still manage and synchronize this change.

### 7.2. Value Objects Without Independent Identity: Prefer Records When Version Permits

Money example:

```java
import java.math.BigDecimal;
import jakarta.persistence.Embeddable;

@Embeddable
public record Money(BigDecimal amount, String currencyCode) {
    public Money {
        if (amount == null || currencyCode == null || currencyCode.isBlank()) {
            throw new IllegalArgumentException("Invalid money value");
        }
    }
}
```

In Jakarta Persistence 3.2, `Money` can serve as an embeddable value object. Real domains should add currency normalization/rounding rules; the example simply illustrates holding values in a record.

An entity can contain:

```java
@Embedded
private Money unitPrice;

public void reprice(Money newPrice) {
    if (newPrice == null) {
        throw new IllegalArgumentException("Price required");
    }
    this.unitPrice = newPrice;
}
```

Depending on mapping and context, `@AttributeOverride` may be needed to name columns or avoid column collisions when the same entity holds multiple embedded objects of the same type.

### 7.3. Output DTOs: Records Are Independent of Entity Mapping

Records also fit **DTOs/projections**, even when entities must be mutable classes:

```java
package example.api;

public record BookView(Long id, String title) {}
```

```java
List<BookView> views = em.createQuery(
        "select new example.api.BookView(b.id, b.title) from Book b",
        BookView.class)
    .getResultList();
```

`BookView` has no `@Entity`, is not tracked by the persistence context, and needs no no-argument constructor. It is simply a data carrier holding query results.

This is very helpful when APIs need to return an immutable structure without accidentally leaking managed entities and lazy associations across transaction boundaries.

### 7.4. Exposing Collections via Read-Only Views

An entity with a `@OneToMany` association usually lets the provider manage the collection. You can restrict callers from mutating it directly:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL, orphanRemoval = true)
private List<OrderLine> lines = new ArrayList<>();

public List<OrderLine> getLines() {
    return Collections.unmodifiableList(lines);
}

public void addLine(OrderLine line) {
    // Validate business rules and synchronize both sides of the association.
    lines.add(line);
    line.attachTo(this);
}
```

This snippet illustrates API design, assuming `OrderLine.attachTo(...)` is defined appropriately. The internal persistent collection remains mutable for the provider and business methods to manage, while the returned list prevents callers from modifying it directly. If `lines` is lazy-loaded, accessing it still obeys the persistence context lifecycle.

## 8. Code Patterns to Avoid When Optimizing for Immutability

### 8.1. Putting `@Entity` on a `record`

```java
@Entity
public record Customer(@Id Long id, String name) {}
```

**Issue:** `record` is invalid as an entity in Jakarta Persistence 3.2; Java supporting records does not mean the ORM treats them as entities. Convert the record to `@Embeddable` if it is a value object, or keep the entity as a non-final class and use records for DTOs.

### 8.2. Using Lombok `@Value` for Portable Entities

```java
@Entity
@lombok.Value
public class Customer {
    @Id
    Long id;

    String name;
}
```

Lombok `@Value` targets immutable value classes, typically generating a `final` class, `final` fields, and an all-args constructor; this conflicts with portable entity requirements. When using Lombok with JPA, verify the post-processed code to ensure a valid no-arg constructor exists and neither the class nor persistent fields are `final`.

### 8.3. Marking All Getters `final`

```java
@Entity
public class Customer {
    @Id
    private Long id;

    public final Long getId() {
        return id;
    }
}
```

`final` methods violate portable entity requirements. With proxy-based lazy loading, `final` methods can also block the provider from overriding data-access behavior.

### 8.4. Replacing a Managed Entity with a New Object Like Swapping a Record

```java
Book existing = em.find(Book.class, 7L);
Book replacement = new Book("New title");
// 'replacement' does not automatically replace 'existing' in the persistence context.
```

Creating a new instance does not carry the same semantics as updating a managed entity. Calling `persist(replacement)` asks to create a new entity, not update `existing`'s row. To modify an existing entity's data, call business methods on the managed entity or use `merge()` appropriately with a detached entity holding the right identity.

### 8.5. Mistaking `@Version` for "Class Version Supporting Immutability"

```java
@Version
private long version;
```

`@Version` in JPA refers to **an entity record's version for optimistic locking**, not the Jakarta Persistence specification version, and it does not make objects immutable. This lesson compares *JPA versions* where mapping rules evolve; do not confuse that with the `@Version` attribute.

## 9. Illustrative Problem: Shipping Address Must Not Be Partially Edited

Suppose an order system requires shipping addresses to stay consistent as an atomic bundle: street, city, and country code must always move together. Exposing individual setters would allow the object to enter a half-updated state temporarily.

A design under Jakarta Persistence 3.2:

```java
@Embeddable
public record ShippingAddress(
    String street,
    String city,
    String countryCode
) {
    public ShippingAddress {
        if (street == null || street.isBlank()
                || city == null || city.isBlank()
                || countryCode == null || countryCode.length() != 2) {
            throw new IllegalArgumentException("Invalid shipping address");
        }
    }
}
```

```java
@Entity
@Table(name = "orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Embedded
    private ShippingAddress shippingAddress;

    protected PurchaseOrder() {}

    public PurchaseOrder(ShippingAddress shippingAddress) {
        changeShippingAddress(shippingAddress);
    }

    public void changeShippingAddress(ShippingAddress newAddress) {
        if (newAddress == null) {
            throw new IllegalArgumentException("Address required");
        }
        this.shippingAddress = newAddress;
    }

    public ShippingAddress getShippingAddress() {
        return shippingAddress;
    }
}
```

Business usage:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
order.changeShippingAddress(
    new ShippingAddress("45 Le Loi", "Ho Chi Minh City", "VN")
);
```

This design achieves three goals:

1. **The entity stays JPA-compatible:** `PurchaseOrder` is a non-final class with a `protected` no-arg constructor and non-`final` persistent fields.
2. **The address value is immutable:** `ShippingAddress` exists only as a complete record; individual components cannot be mutated.
3. **The provider works normally:** it tracks the managed entity and synchronizes replacing the embeddable value.

When running on a stack supporting only Jakarta Persistence 3.1, use a normal `@Embeddable class` with a no-arg constructor, non-final fields, and no public setters. That captures most of the **encapsulation** benefits without full language-level record immutability.

## 10. Provider Portability and Version Upgrades

When an application migrates from JPA 2.2/`javax.persistence` to Jakarta Persistence 3.x/`jakarta.persistence` or upgrades its provider, check:

| What to Verify | How to Check |
|---|---|
| Which version is the API dependency? | Inspect `javax.persistence`/`jakarta.persistence` and artifact versions |
| Which specification does the provider support? | Check official release notes and compatibility matrices |
| Does the Java runtime support records? | Records are a modern Java feature; Jakarta Persistence 3.2 requires Java SE 17+ |
| Do entity classes obey the specification? | No-arg, non-final, valid class kind, identifier, and access strategy |
| Are record embeddables / composite keys used? | Treat as portable only when both the spec and provider support them |
| Are provider-specific annotations present? | Distinguish `org.hibernate.annotations.Immutable` from standard annotations |
| Are lazy loading and proxies affected? | Check enhancement settings, `final` modifiers, and actual queries |
| Is data read and updated accurately? | Verify mappings, entity lifecycle, transactions, and SQL for business scenarios |

Do not check merely that the application boots. A mapping can load metadata cleanly yet fail on lazy associations, merge, refresh, detach, dirty checking, or key generation in other execution paths.

**Regarding Java records as embeddables:** when upgrading to Jakarta Persistence 3.2, you can consider refactoring value objects from plain classes to records. That changes value representation and instantiation; still verify column mappings, nullability, validation, equality, and legacy data.

## 11. Frequently Asked Questions

**1. Is an entity without setters valid?**

Yes, potentially. With field access, the provider can manipulate persistent fields directly, so an entity may expose only getters and business methods. Lacking public setters does not mean all state is immutable.

**2. Can an entity be declared `final` when using Hibernate?**

Some Hibernate versions/configurations may handle it, yet it is not a portable JPA design. A `final` entity can limit proxy lazy loading or depend on bytecode enhancement. Prefer non-final entities for standard compliance.

**3. If I never want the primary key to change, should I write `private final Long id`?**

No. A `final` persistent field conflicts with standard constraints. Keep `id` non-final, omit a public setter, and never modify `id` once the entity has identity.

**4. Does Jakarta Persistence 3.2 allow `record` as an entity yet?**

No. Version 3.2 allows records as embeddables and composite primary key classes, yet `@Entity` still requires an appropriate non-final class.

**5. Can records be used for JPQL results in older JPA versions?**

A record is a Java class with a canonical constructor, so it can serve as a DTO via constructor projections if the Java runtime and provider support instantiating it. This is **not** an `@Entity` or `@Embeddable` mapping, so distinguish it from standardized record embeddables in 3.2.

**6. Is an entity annotated with `@Immutable` immutable across every layer?**

No. Hibernate's `@Immutable` affects how the ORM synchronizes state; Java code and other clients can still alter data via other paths. Database-level guarantees require database-level mechanisms.

**7. Should I use a `record` for `@EmbeddedId`?**

It can be a great fit in Jakarta Persistence 3.2 because composite keys naturally carry value semantics. Still ensure mappings and equality align with the database, and never change an entity's identity after persisting.

**8. Since which version can a `static nested` class be an entity?**

Jakarta Persistence 3.2 permits entities to be top-level or static nested classes. In older versions, the portable design is a top-level class.

**9. Does `@Version` relate to Java immutable objects?**

Not directly. `@Version` manages optimistic locking for concurrent updates; it neither forbids mutating entity attributes nor determines whether a class can be `final`.

## 12. Design Reminders

When needing a data model that is both clean and JPA-compatible, divide responsibilities:

- **Entity:** has identity, non-final, `public`/`protected` no-arg constructor, non-final persistent fields, no need for public setters on every attribute. Use business methods to guard invariants.
- **Embeddable / value object:** describes values without independent identity; with Jakarta Persistence 3.2, Java records can provide stronger immutability.
- **Composite key:** prioritize stability and value equality; record keys are standard starting in Jakarta Persistence 3.2.
- **DTO:** records work well for passing immutable data out through APIs, decoupled from entity persistence lifecycles.
- **Provider-specific read-only features:** use only when you understand their exact effects, dependencies, and boundaries.

For systems spanning multiple JPA versions, **never equate domain-level immutability with the `final` keyword on entities**. Entities should **encapsulate change**, while value-semantic components are the proper place to apply immutable design.

## References

- [Jakarta Persistence 3.2 Specification — 2.1 The Entity Class](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html#the-entity-class)
- [Jakarta Persistence 3.2 Specification — 2.4.1 Composite primary keys](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html#composite-primary-keys)
- [Jakarta Persistence 3.2 Specification — 2.7 Embeddable Classes](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html#embeddable-classes)
- [Jakarta Persistence 3.2 — Changes and additions](https://jakarta.ee/specifications/persistence/3.2/)
- [Jakarta Persistence 3.1 Specification — entity class requirements](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)
- [Jakarta Persistence 4.0 — under development](https://jakarta.ee/specifications/persistence/4.0/)
- [Hibernate ORM User Guide — Entity classes and attribute access](https://docs.hibernate.org/orm/8.0/userguide/html_single/)
- [Hibernate `@Immutable` Javadoc](https://docs.hibernate.org/orm/7.0/javadocs/org/hibernate/annotations/Immutable.html)
