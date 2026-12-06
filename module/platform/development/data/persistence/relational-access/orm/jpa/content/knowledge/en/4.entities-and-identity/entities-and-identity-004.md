# Distinguishing Field Access and Property Access

When using **Jakarta Persistence API (JPA)** to map Java objects to a relational database, the persistence provider (such as Hibernate) must know **where to read and write an entity's persistent state**. JPA has two primary access types:

- **Field access (`AccessType.FIELD`):** JPA maps and operates directly on the object's **fields**.
- **Property access (`AccessType.PROPERTY`):** JPA maps state through **JavaBeans properties**, typically represented by getter/setter method pairs.

Both styles can store the exact same table structure and data. The difference lies in the **contract between JPA and the Java class**: which members JPA inspects, where mapping annotations are placed, how the object is hydrated, and what side effects arise when getters/setters contain business logic.

In the **Entities and Identity** chapter, this choice is especially important because the placement of `@Id` or `@EmbeddedId` usually determines the entity's default access type when `@Access` is not explicitly specified.

## 1. Concept: Java Fields vs. JavaBeans Properties

Consider a plain Java class:

```java
public class Customer {
    private Long id;
    private String name;

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

In this example:

| Component | Nature | Example |
|---|---|---|
| **Field** | Member variable declared inside the class | `private String name;` |
| **Getter** | Method that reads a value | `getName()` |
| **Setter** | Method that assigns a value | `setName(String name)` |
| **JavaBeans property** | Logical property identified by naming convention and accessor method signatures | Property `name` corresponds to `getName()` and `setName(...)` |
| **Persistent attribute** | Attribute mapped by JPA to store/read state | Can be field `name` or property `name`, depending on access type |

A property does not necessarily correspond to a single backing field. A getter may read multiple fields or compute a result. This explains why choosing `FIELD` or `PROPERTY` can affect the meaning of mapped data.

**Note:** JPA's "property access" refers to how persistence state is accessed. It **does not mean** fields must be declared `public`, nor is it directly related to HTTP, REST, JSON, SQL permissions, or `FetchType.LAZY` relationships.

## 2. Field Access — `AccessType.FIELD`

### 2.1. Characteristics

In `FIELD` mode, JPA works with fields considered persistent. Annotations such as `@Id`, `@Column`, `@Version`, `@ManyToOne`, `@Embedded`, and `@Transient` are placed on the corresponding **field declarations**.

JPA can use reflection, bytecode enhancement, or other implementation mechanisms to read and write fields, including `private` fields, without having to invoke application-provided getters/setters.

Standalone example:

```java
package com.example.persistence;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import jakarta.persistence.Version;

@Entity
@Table(name = "customer")
@Access(AccessType.FIELD)
public class CustomerFieldAccess {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String name;

    @Version
    private Long version;

    @Transient
    private String displayCache;

    protected CustomerFieldAccess() {
        // JPA uses the no-argument constructor.
    }

    public CustomerFieldAccess(String name) {
        rename(name);
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.name = newName;
        this.displayCache = null;
    }

    public String getDisplayLabel() {
        if (displayCache == null) {
            displayCache = "Customer: " + name;
        }
        return displayCache;
    }
}
```

Here:

1. `@Id` is placed on the `id` field, so this is the entity's identifier attribute.
2. `@Column` on the `name` field configures the `full_name` column in the `customer` table.
3. `@Version` on the `version` field configures the version attribute for optimistic locking.
4. `@Transient` on the `displayCache` field marks temporary data that is not persisted to the table.
5. `getDisplayLabel()` is a method that computes a display label. With `FIELD`, JPA does not automatically treat an arbitrary getter as a persistent attribute.

The `FieldAccess` suffix in the class name is only for distinguishing the example. JPA does not require such a suffix. In real applications, you normally only need one `Customer` entity class for the model; the two example classes `CustomerFieldAccess` and `CustomerPropertyAccess` in this article are **two alternative designs**, not two entities to be registered simultaneously for the same table.

### 2.2. Are Getters/Setters Still Needed?

**Not for JPA to access fields.** When field access applies, JPA can populate `id` and `name` into the fields without calling `setId()` or `setName()`.

However, the application may still need:

- Getters for business code to read data.
- Business methods such as `rename()` or `changeAddress()` to mutate state validly.
- Constructors or factories to guarantee proper initial data.
- Methods supporting serialization, presentation, or other libraries.

The entity still needs a no-argument constructor meeting JPA requirements (typically `public` or `protected`), regardless of whether access type is `FIELD` or `PROPERTY`.

A major benefit of `FIELD` is keeping the entity's API clean and avoiding exposing unrestricted setters for sensitive values:

```java
// Application invokes a domain-meaningful method:
customer.rename("Nguyễn An");

// No need for a public setter for ID:
Long customerId = customer.getId();
```

### 2.3. Which Fields Are Mapped?

With field access, eligible fields are usually treated as persistent **even without `@Column`**. JPA only needs annotations when extra configuration is required or when excluding a field.

Example:

```java
@Entity
@Access(AccessType.FIELD)
public class Product {
    @Id
    private Long id;

    private String sku;              // Persistent by default mapping.

    @Transient
    private String cachedLabel;      // Not persistent.

    private transient String secret; // Java transient: not persistent.

    private static int instanceCount; // Static: not persistent.

    protected Product() {
    }
}
```

Key points to note:

- `@Transient` here is `jakarta.persistence.Transient`, a JPA annotation distinct from Java's `transient` keyword.
- `static` and `transient` fields are not part of default persistent state.
- Placing `@Transient` on a **getter** of a field-access entity is not the standard way to exclude the corresponding field from mapping; place it on the **field**.
- Persistent fields must obey JPA constraints on mappable field kinds; do not assume every Java field (such as a `final` field) is supported by providers for hydration as an ordinary persistent attribute.

## 3. Property Access — `AccessType.PROPERTY`

### 3.1. Characteristics

With `PROPERTY`, JPA maps via **JavaBeans properties**; annotations are placed on **getters**. For an ordinary persistent attribute, an appropriate pair of accessor methods is needed, such as `getName()` and `setName(String)`. Boolean properties may use the `isActive()` form per JavaBeans convention.

Alternative example for the entity in the previous section:

```java
package com.example.persistence;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import jakarta.persistence.Version;

@Entity
@Table(name = "customer")
@Access(AccessType.PROPERTY)
public class CustomerPropertyAccess {

    private Long id;
    private String name;
    private Long version;
    private String displayCache;

    protected CustomerPropertyAccess() {
        // JPA.
    }

    public CustomerPropertyAccess(String name) {
        setName(name);
    }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }

    @Column(name = "full_name", nullable = false, length = 150)
    public String getName() {
        return name;
    }

    public void setName(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.name = name;
        this.displayCache = null;
    }

    @Version
    public Long getVersion() {
        return version;
    }

    protected void setVersion(Long version) {
        this.version = version;
    }

    @Transient
    public String getDisplayLabel() {
        if (displayCache == null) {
            displayCache = "Customer: " + name;
        }
        return displayCache;
    }
}
```

In this example, mappings reside on the getters:

- `getId()`: `@Id` and `@GeneratedValue`.
- `getName()`: `@Column(name = "full_name", ...)`.
- `getVersion()`: `@Version`.
- `getDisplayLabel()`: `@Transient` to explicitly indicate this is not a persistent attribute.

In this mode, `private String name;` is the **backing field**; the field declaration itself is not the default location for mapping annotations. The provider must observe the corresponding property when performing persistence access. How the provider executes this at the bytecode level may be optimized, but the JPA contract of property access is tied to the accessors.

### 3.2. The Getter/Setter Pair Is Part of the Mapping Contract

Typically, a persistent property requires:

```java
public String getName() {
    return name;
}

public void setName(String name) {
    this.name = name;
}
```

Other common getter forms:

```java
public boolean isActive() {
    return active;
}

public void setActive(boolean active) {
    this.active = active;
}
```

Pay close attention to:

- Mapping annotations are placed on the **getter**, not on the setter.
- Names and types of getters/setters must follow property conventions; avoid unusual names and expecting JPA to guess them.
- Getters should return stable state and avoid side effects.
- Setters must accept valid states that JPA may need to restore from the database.
- Do not place external service calls, event publishing, or database queries inside getters/setters that JPA may invoke multiple times.

Example of a getter with side effects:

```java
@Column(name = "access_count")
public int getAccessCount() {
    return ++accessCount; // Avoid: merely reading can mutate data.
}
```

If JPA reads the value via this getter during a synchronization cycle, the counter increments just from a read operation. Persistence getters should avoid such behavior.

### 3.3. A Computed Getter Can Accidentally Become a Property

Suppose an entity uses `PROPERTY` and has a getter/setter pair for UI purposes:

```java
public String getDisplayName() {
    return name.toUpperCase();
}

public void setDisplayName(String displayName) {
    // Example API setting display value, not an intended mapping.
    this.name = displayName;
}
```

If not properly marked for exclusion, JPA may treat the `displayName` property as persistent state under default mapping rules. As a result, the provider may look for a `displayName` column or a column derived from a naming strategy, even though the schema has none.

To express the intent **not to persist** an auxiliary property:

```java
@Transient
public String getDisplayName() {
    return name.toUpperCase();
}
```

Here, `@Transient` must be placed on the **getter** because the entity uses property access. If the entity used field access, a computed method not tied directly to a persistent field normally needs no exclusion annotation; the corresponding cache field would need `@Transient` if not persisted.

## 4. How Does JPA Determine the Access Type?

There are **two ways**: determining it **by default** from mapping annotation placement per JPA rules, or declaring it **explicitly** with `@Access`.

### 4.1. Default When `@Access` Is Not Declared

For a hierarchy with consistent mapping, the placement of `@Id` or `@EmbeddedId` generally determines the default access type:

**`@Id` placed on a field:**

```java
@Entity
public class Author {
    @Id
    private Long id; // => Default FIELD access.

    @Column(name = "pen_name")
    private String penName;

    protected Author() {
    }

    public Long getId() { return id; }
    public String getPenName() { return penName; }
}
```

**`@Id` placed on a getter:**

```java
@Entity
public class Publisher {
    private Long id;
    private String name;

    protected Publisher() {
    }

    @Id
    public Long getId() { return id; } // => Default PROPERTY access.
    protected void setId(Long id) { this.id = id; }

    @Column(name = "publisher_name")
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

Default determination also considers the **entity and mapped superclass hierarchy**, not just a single subclass in isolation. For instance, if a `@MappedSuperclass` defines `@Id` on a field and a child entity inherits that identifier, do not assume that moving a few annotations in the child class to getters will switch the entire hierarchy to property access.

### 4.2. Explicit Declaration with `@Access`

The clearest way to state intent is:

```java
@Entity
@Access(AccessType.FIELD)
public class Invoice {
    @Id
    private Long id;

    private String description;

    protected Invoice() {
    }
}
```

Or:

```java
@Entity
@Access(AccessType.PROPERTY)
public class Payment {
    private Long id;

    protected Payment() {
    }

    @Id
    public Long getId() { return id; }
    protected void setId(Long id) { this.id = id; }
}
```

`@Access` belongs to the `jakarta.persistence` package. Its two constants are `AccessType.FIELD` and `AccessType.PROPERTY`.

**Quick decision table:**

| Configuration | What Does JPA Treat as Primary Persistent Members? | Where Are Mapping Annotations Placed? |
|---|---|---|
| `@Id` on field, no `@Access` | Fields (by default rules, when hierarchy is consistent) | Fields |
| `@Id` on getter, no `@Access` | Properties | Getters |
| `@Access(FIELD)` on entity | Fields, except validly overridden attributes | Fields |
| `@Access(PROPERTY)` on entity | Properties, except validly overridden attributes | Getters |
| `@Access` on a specific member | Can override access type for that member | Place annotations where the new access type requires |

**Design priority:** If you want all members to use a single mechanism, put `@Access` on the class and keep all annotations consistent. Only override per member when there is a real need.

### 4.3. Why Should You Avoid Accidentally Mixing Annotations?

Problematic example:

```java
@Entity
public class WrongCustomer {

    @Id
    private Long id; // Default FIELD access.

    private String name;

    @Column(name = "full_name") // Annotation is on the getter!
    public String getName() {
        return name;
    }

    protected WrongCustomer() {
    }
}
```

In this code, `@Id` placement indicates `FIELD`, whereas `@Column` is attached to the getter. **Mixing where mapping annotations are placed without proper `@Access` declarations** leads to undefined behavior under JPA's access rules. Depending on the provider, the application may throw a mapping error or map columns differently than expected.

Fix this in **one** of two ways:

- Keep field access and move `@Column` onto the `name` field.
- Use property access, move `@Id` onto `getId()`, and provide complete getters/setters; or apply valid explicit access when mixing is genuinely needed.

There is no need to rename Java fields to match SQL column names. `@Column(name = "...")` is already the place to declare that mapping.

## 5. Diagram: JPA Reads/Writes the Same Data via Two Paths

```text
                         Table customer
                       +------------------+
                       | id | full_name   |
                       +------------------+
                       | 12 | "Nguyễn An" |
                       +------------------+
                                |
                  JPA reads data / writes changes
                                |
              +----------------+----------------+
              |                                 |
              v                                 v
       FIELD access                       PROPERTY access
     +-------------------+               +-----------------------+
     | @Id private id    |               | @Id getId()           |
     | @Column private   |               | @Column getName()     |
     | name              |               | setName(String)       |
     +-------------------+               +-----------------------+
              |                                 |
      Read/write field                     Access property
      (getters may only                    (getters/setters are
       serve the API)                       mapping contract)
              |                                 |
              +----------------+----------------+
                                |
                     Same business values
```

Choosing `FIELD` or `PROPERTY` by itself **does not change the database schema**. Two entities can map to the exact same columns when declared equivalently; the difference lies in how the ORM extracts values from objects and writes values back into objects.

## 6. Implications for `@Id` and `@EmbeddedId` Identity

### 6.1. An Entity Still Has the Same Identity Under Both Modes

Field access:

```java
@Id
@GeneratedValue
private Long id;
```

Property access:

```java
@Id
@GeneratedValue
public Long getId() {
    return id;
}
```

In both cases, `id` is the entity's JPA identifier. Access type does not change the meaning of identity, the persistence context mechanism, or the distinction between managed and detached entities.

Within the same persistence context, JPA identifies an entity by entity type and identifier value. An entity whose `name` changes still represents the same entity.

### 6.2. Composite Identifiers and `@EmbeddedId`

With `@EmbeddedId`, keep the annotation on the accessed member:

```java
@Embeddable
public class OrderLineId implements java.io.Serializable {
    private Long orderId;
    private Integer lineNo;

    protected OrderLineId() {
    }

    public OrderLineId(Long orderId, Integer lineNo) {
        this.orderId = orderId;
        this.lineNo = lineNo;
    }

    public Long getOrderId() { return orderId; }
    public Integer getLineNo() { return lineNo; }

    // Requires equals/hashCode matching the composite key values.
}
```

Entity using field access:

```java
@Entity
@Access(AccessType.FIELD)
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    private String sku;

    protected OrderLine() {
    }
}
```

If the entity uses property access, `@EmbeddedId` must be placed on the appropriate `getId()` getter. For composite keys, the ID class must satisfy JPA requirements such as serializability, a no-argument constructor, and equality rules consistent with the key components; the code above illustrates structure rather than a full production composite key implementation.

### 6.3. Do Not Confuse Access Type with Key Generation Strategy

`@GeneratedValue` selects an identifier generation strategy such as `IDENTITY`, `SEQUENCE`, `TABLE`, or `AUTO` depending on requirements and DBMS; `FIELD`/`PROPERTY` only determines **where annotations sit and how JPA accesses attributes**.

For example, `@GeneratedValue(strategy = GenerationType.IDENTITY)` carries the exact same meaning whether placed on the `id` field under field access or on `getId()` under property access. Whether the ID appears before or after flush also depends on the ID generation strategy, provider, and transaction, not only on access type.

## 7. Combining Both Modes with Member-Level `@Access`

JPA allows **overriding the access type of a specific attribute** using `@Access`. This mechanism is helpful when most of an entity uses field access, yet one attribute needs to be mapped through a getter.

Illustrative example:

```java
@Entity
@Access(AccessType.FIELD)
public class Article {

    @Id
    private Long id;

    private String title;

    @Transient
    private String searchCode;

    protected Article() {
    }

    @Access(AccessType.PROPERTY)
    @Column(name = "search_code")
    public String getSearchCode() {
        return searchCode;
    }

    public void setSearchCode(String searchCode) {
        this.searchCode = searchCode;
    }
}
```

Meaning:

- `id` and `title` are mapped using the class's field access.
- The backing field `searchCode` is excluded from field mapping with `@Transient`, preventing the same value from being mapped twice.
- The `getSearchCode()/setSearchCode()` property is explicitly mapped with `PROPERTY` and uses the `search_code` column.

The reverse case can also occur: a class defaulting to `PROPERTY` can put `@Access(FIELD)` on a chosen field, along with properly excluding the same-named property to prevent duplicate mapping.

**Principle:** a persistent attribute must have **only one intentional mapping**. If using mixed access, make mapping ownership explicit for both the backing field and the JavaBeans property. Unless there is a specific reason, choosing one consistent access type across the entity is easier to read and maintain.

## 8. Impact on Lifecycle, Dirty Checking, and Encapsulation

### 8.1. Dirty Checking Exists in Both Modes

Suppose a `Customer` entity is managed by JPA inside a transaction:

```java
Customer customer = entityManager.find(Customer.class, 12L);
customer.rename("Nguyễn An");

// At flush/commit, JPA can detect the modified state
// and issue a corresponding UPDATE if needed.
```

If `rename()` modifies a persistent field, then:

- With **field access**, JPA tracks and synchronizes the state of that field.
- With **property access**, JPA tracks and synchronizes the state of the corresponding persistent property according to the provider's mechanism.

You cannot conclude that "only changes via setters undergo dirty checking". ORMs use several change-detection strategies, such as snapshot comparison or bytecode enhancement; technical details vary by provider. What matters is that **the entity is managed, the attribute is mapped, and the transaction is properly controlled**.

Conversely, modifying a **detached** entity does not automatically synchronize to the database regardless of whether `FIELD` or `PROPERTY` is used.

### 8.2. Are Business Setters Called When Loading an Entity?

With `FIELD`, the ORM can access fields directly and **skip setters**. Therefore, do not place an important business invariant **solely** inside a setter while assuming JPA will validate it when hydrating the entity.

With `PROPERTY`, getters/setters form the persistence access surface. This creates risks if a setter:

- Publishes events, sends emails, or calls external APIs.
- Uses values of multiple properties that have not been hydrated yet to perform cross-field validation.
- Contains logic sensitive to the order in which setters are called.
- Automatically mutates associated objects and inadvertently corrupts relationships.
- Transforms values irreversibly, making subsequent reads differ from original data.

Example of setter logic poorly suited to hydration:

```java
public void setBalance(java.math.BigDecimal balance) {
    if (balance.signum() < 0) {
        throw new IllegalArgumentException("Balance cannot be negative");
    }
    // If services are called or events emitted here,
    // JPA state restoration could also trigger side effects.
    this.balance = balance;
}
```

A negative-balance check may make sense for a specific business rule, yet you must consider existing records, legacy data, and attribute hydration order. Separate side-effecting business operations into dedicated methods, apply validation at input boundaries, and enforce appropriate database constraints.

### 8.3. Field Access Supports State Encapsulation

An entity can omit a `public` setter for its ID and expose state updates via domain methods:

```java
public void activate() {
    if (this.deleted) {
        throw new IllegalStateException("Deleted entity cannot be activated");
    }
    this.active = true;
}
```

JPA still maps `private boolean active;` when the class uses field access. This is why field access often fits behavior-focused domain entities well.

Property access can also encapsulate logic, provided the accessors used by JPA are designed to be stable, predictable, and free of side effects.

### 8.4. `@PostLoad` Does Not Replace Access Type

The `@PostLoad` callback is invoked after an entity is loaded per the JPA lifecycle. Callbacks can be used for initializing caches or non-persistent derived state, but should not be used to hide a broken mapping or rely on setters with side effects.

Regardless of which access type is chosen, critical invariants should still be protected via domain design, transactions, and database constraints as needed.

## 9. Inheritance and `@MappedSuperclass`

An entity can inherit from a superclass containing the ID and shared attributes:

```java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.MappedSuperclass;

@MappedSuperclass
@Access(AccessType.FIELD)
public abstract class BaseEntity {

    @Id
    @GeneratedValue
    private Long id;

    public Long getId() {
        return id;
    }
}

@Entity
@Access(AccessType.FIELD)
public class BlogPost extends BaseEntity {

    private String title;

    protected BlogPost() {
    }

    public String getTitle() {
        return title;
    }
}
```

Meaning:

- `BaseEntity` is a mapped superclass, not an entity that can be queried independently.
- `@Id` is placed on the superclass field and inherited into the child entity mapping.
- Keeping field access uniform between superclass and subclass avoids confusion over where mapping annotations belong.
- If a subclass uses property access or specific members use a different access type, `@Access` must be configured in the proper scope and follow JPA override rules.

Do not move `@Id` arbitrarily between fields and getters in a hierarchy. Inconsistent annotation placement can leave the mapping resolved differently from what the author intended.

**Good design:** establish a default access type for the hierarchy, mark exceptions explicitly with `@Access`, and keep mapping annotations on the class owning each persistent member.

## 10. `@Embeddable` and Access Type

An entity can use an embeddable object to group values:

```java
@Embeddable
public class Address {
    private String street;
    private String city;

    protected Address() {
    }

    public Address(String street, String city) {
        this.street = street;
        this.city = city;
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }
}
```

```java
@Entity
@Access(AccessType.FIELD)
public class Warehouse {

    @Id
    private Long id;

    @Embedded
    private Address address;

    protected Warehouse() {
    }
}
```

When an embeddable does not explicitly declare `@Access`, its default access type is influenced by how it is used in the owning entity per JPA rules. Therefore, if the same `Address` class is embedded across multiple entities with different access types, adding `@Access(AccessType.FIELD)` or `@Access(AccessType.PROPERTY)` directly on the embeddable makes the intent unambiguous.

Example:

```java
@Embeddable
@Access(AccessType.FIELD)
public class Address {
    private String street;
    private String city;

    protected Address() {
    }

    public Address(String street, String city) {
        this.street = street;
        this.city = city;
    }
}
```

Annotations such as `@AttributeOverride` are used to rename columns when embedding and do not replace deciding the access type. Embedded objects must also have a structure compatible with JPA's embeddable requirements.

## 11. Common Misconceptions

### 11.1. "Having a Getter Means Property Access Is Being Used"

**False.** Almost every entity using field access still has getters so application code can read state. Access type is determined by mapping annotations and `@Access`, not by the mere existence of getters.

```java
@Id
private Long id; // FIELD.

public Long getId() {
    return id; // Does not make JPA switch to PROPERTY.
}
```

### 11.2. "JPA Cannot Persist `private` Fields"

**False.** Field access allows mapping `private` fields via the provider's mechanisms. There is no need to make fields `public` just for ORM access.

### 11.3. "Put `@Column` on Both the Field and the Getter Just to Be Sure"

**Do not do this.** Duplicate mappings or placing annotations in multiple locations outside explicit `@Access` rules can cause broken or undefined mappings. Each persistent attribute should have one clear configuration source.

### 11.4. "Property Access Is the Same as JSON Properties"

**False.** JPA and JSON libraries (such as Jackson) have separate rules. A getter may carry `@JsonProperty`, yet JPA still maps via fields if the entity uses field access. Renaming a JSON property does not rename the SQL column.

### 11.5. "Property Access Makes Hibernate Call Getters on Every SQL Statement"

Do not assume such internal implementation details. JPA defines how persistent state is mapped and accessed; providers may use reflection, proxies, interception, and bytecode enhancement. How often getters/setters are actually called can vary across versions, configurations, and entity states. Designing safe getters/setters with minimal side effects remains essential.

### 11.6. "Using FIELD Means No Lazy Loading"

**False.** Field/property access and `FetchType.LAZY` are orthogonal axes. Lazy loading depends on association kind, mapping, provider capabilities, proxies/enhancement, and persistence context state. Choosing field access does not automatically make all attributes eager or lazy.

### 11.7. "`@Transient` Can Be Placed Anywhere"

**False.** `@Transient` must be placed on the **member** corresponding to the active access type. Java's `transient` keyword has its own language-level semantics; it is not a universal substitute for every property-access configuration.

### 11.8. "Using FIELD Prevents All Invalid Invariants"

**False.** Field access can bypass setters during hydration, so database data must still be valid. If a table contains corrupt data or concurrent operations violate invariants, field access cannot repair it automatically. Combine appropriate validation, transactions, constraints, and domain logic.

### 11.9. "Changing Access Type Is Just Moving Annotations"

Not quite. When switching from `FIELD` to `PROPERTY`, you must verify whether all persistent properties have valid getters/setters, whether any derived properties might accidentally get mapped, whether getters/setters mutate data, and whether hierarchies or embeddables rely on default access.

### 11.10. "A Java `record` Is a Natural Substitute for a JPA Entity in Any Mode"

Java `record` is great for DTOs and many value objects, but standard JPA entities have requirements regarding constructors, manageability, and class structure that do not match an immutable Java record. Choosing `FIELD` does not turn a Java `record` into a valid JPA entity. Using records as embeddables or projections depends on the specific specification version and provider.

## 12. Direct Comparison

| Criterion | FIELD access | PROPERTY access |
|---|---|---|
| **Member serving as mapping basis** | Field | JavaBeans property |
| **Where `@Id`/`@Column` are placed** | On fields | On getters |
| **Default when `@Id` is at that location** | `@Id` on field | `@Id` on getter |
| **Setters required by JPA?** | Not required for persistent fields | Appropriate accessors needed for ordinary persistent properties |
| **`private` fields** | Directly mapped | Internal backing fields; JPA works through properties |
| **Logic inside getters/setters** | Not necessarily invoked when ORM accesses fields | Requires special care because accessors participate in the persistence contract |
| **Excluding auxiliary fields/properties** | `@Transient` on field, or Java `transient` with default fields | `@Transient` on getter |
| **Supporting behavioral encapsulation** | Easy to keep business setters narrow | Possible, but accessors must be designed cleanly for JPA |
| **Supports associations, versions, composite IDs** | Yes | Yes |
| **Dirty checking** | Yes for managed entities | Yes for managed entities |
| **Determines table/column names itself?** | No | No |
| **When to choose** | Want internal state mapped directly while getters/setters serve the domain | Want getters/setters to be an intentional, stable mapping surface |

Neither access type is universally "faster" or "more correct" for every project. Real-world performance depends heavily on queries, fetch plans, indexes, batching, caching, and provider internals. First and foremost, choose based on encapsulation requirements and entity design.

## 13. End-to-End Example: An Update Transaction

Suppose the table is:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    version BIGINT NOT NULL
);
```

With row:

| id | full_name | version |
|---:|---|---:|
| 12 | Nguyễn An | 0 |

The application looks up the customer and renames them:

```java
CustomerFieldAccess customer =
    entityManager.find(CustomerFieldAccess.class, 12L);

customer.rename("Trần An");

// Within the transaction, JPA detects managed state changes.
// At the appropriate flush/commit, the database may receive an UPDATE.
```

An illustrative SQL statement could be:

```sql
UPDATE customer
SET full_name = 'Trần An',
    version = 1
WHERE id = 12 AND version = 0;
```

Exact SQL depends on the provider, database, and version configuration. The goal of this example is to show:

- In **field access**, `rename()` modifies the `name` field; the ORM tracks the persistent attribute mapped on the field.
- In **property access**, the rename operation can go through `setName()`; the ORM maps the attribute via the corresponding property.
- In both modes, `@Version` lets JPA enforce optimistic locking when mapped properly.
- `flush()` synchronizes SQL within the transaction, whereas `commit` confirms the transaction. Access type does not alter that principle.

If you move `@Version` alone from a field to a getter without aligning the access type, version mapping may behave unexpectedly. The same rule applies to `@Embedded`, `@ManyToOne`, and `@OneToMany`.

## 14. Choosing in Real Projects

When designing a new entity, reason through these steps:

1. **Determine identity.** Does the entity use `@Id` or `@EmbeddedId`? Is the ID attribute declared on the current class or a `@MappedSuperclass`?
2. **Choose the persistent state surface.** Do you want the ORM to work directly with fields or through getters/setters?
3. **Declare consistently.** Add explicit `@Access` whenever it removes ambiguity; place `@Id`, `@Column`, associations, `@Version`, and `@Transient` consistently.
4. **Separate business logic from persistence access.** Getters/setters used for persistence should be safe; complex state transitions should have clear domain methods.
5. **Keep auxiliary state out of mappings.** Caches, display labels, and computed results must be excluded properly according to the access type.
6. **Stay consistent across inheritance and embedded types.** Check mapping intent on mapped superclasses and embeddables, and use `@Access` to handle intentional exceptions.

Common selection scenarios:

| Scenario | Typically Convenient Choice | Why |
|---|---|---|
| Entity with many invariants wanting to restrict public setters | `FIELD` | JPA maps state directly; application uses business methods |
| Legacy entity already having clean, stable JavaBeans getters/setters | `PROPERTY` | Keeps mapping tied to the existing accessor contract |
| ID declared as a field in a mapped superclass | Keep `FIELD` consistently across the hierarchy | Reduces risk of mixing annotations |
| One specific attribute needs a getter as its mapping surface | `@Access(PROPERTY)` on that specific attribute | Clear override, prevents double mapping |
| Want to rename a column while keeping the Java field name | Both use `@Column(name = "...")` | Access type does not dictate column names |
| Want to return JSON differing from the entity structure | Separate DTO | JSON contract and JPA mapping are separate concerns |

## 15. Identification Exercises

### Scenario A: Predicting Access Type

```java
@Entity
public class Movie {
    @Id
    private Long id;

    private String title;

    public Long getId() { return id; }
    public String getTitle() { return title; }

    protected Movie() {}
}
```

**Question:** Does JPA default to field or property access? Where should `@Column(name = "movie_title")` be placed?

**Hint:** `@Id` is on the field, so the default is **field access** when the hierarchy is consistent. Place `@Column` on the `title` field.

### Scenario B: Reading Code with Misplaced Annotations

```java
@Entity
public class Device {
    private Long id;
    private String serialNumber;

    @Id
    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    @Column(name = "serial_no")
    private String getSerialNumberInternal() {
        return serialNumber;
    }

    protected Device() {}
}
```

**Question:** Is the `serialNumber` mapping valid as intended?

**Hint:** No. Property access is defaulted because `@Id` is on the getter, yet the mapping is placed on a private method that is not the corresponding JavaBeans getter. Either provide proper `getSerialNumber()`/`setSerialNumber()` and put `@Column` on the real getter, or switch the entity consistently to field access.

### Scenario C: Model Containing a Cache

```java
@Entity
@Access(AccessType.FIELD)
public class Report {
    @Id
    private Long id;

    private String content;
    private String cachedPreview;

    protected Report() {}
}
```

**Question:** Is `cachedPreview` considered persistent if no annotation is added?

**Hint:** Likely **yes**, because fields are mapped by default under `FIELD`. If it is a non-persisted cache, mark the field `@Transient` or use an appropriate exclusion mechanism.

### Scenario D: Adding a Getter That Transforms Data

```java
@Entity
@Access(AccessType.PROPERTY)
public class Item {
    private Long id;
    private String code;

    @Id
    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getCode() {
        return code == null ? null : code.trim().toUpperCase();
    }

    public void setCode(String code) {
        this.code = code;
    }

    protected Item() {}
}
```

**Question:** What is the risk?

**Hint:** The getter transforms the value, so the value JPA reads through the property can differ from the original backing field. Discrepancies can occur during save/load round-trips and dirty-checking logic. If normalization is a business rule, consider normalizing on input and storing a consistent value rather than unexpectedly mutating it inside a persistence getter.

### Scenario E: Switching Access Type

An entity currently has `@Id` on a field and already has getters. You move `@Id` onto the getter while leaving `@Column` annotations on the fields.

**Question:** Can you just change that one line and call it done?

**Hint:** No. When default access switches to property access, you must move all related mappings onto the proper getters or configure explicit overrides, while also checking for properties that might be unintentionally mapped and checking setter requirements.

## 16. Conclusion

**Field access** and **property access** are the two ways JPA determines **where an entity's persistent state lives and how it is read and written**:

- **`FIELD`:** annotations are placed on fields; JPA accesses fields; getters/setters can be designed primarily for domain behavior.
- **`PROPERTY`:** annotations are placed on getters; JavaBeans properties form the persistence surface; getter/setter behavior must be carefully controlled.
- **`@Id`/`@EmbeddedId`** usually indicates the default access type when mappings are consistent, while **`@Access`** declares it explicitly and enables intentional overrides.
- This rule also affects annotations such as `@Column`, `@Version`, `@Transient`, `@Embedded`, and associations, especially across hierarchies and embeddables.
- Regardless of which mode is used, entities still follow JPA identity, lifecycle, and dirty checking; table/column names, ID generation strategies, and transactions are independent dimensions.

When reading an unfamiliar entity, **check `@Id` placement first, inspect `@Access`, and verify that all other annotations are placed consistently**. This habit helps spot and prevent many subtle mapping bugs in ORM/JPA projects.
