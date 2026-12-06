# Field or Property Access Strategy in Hibernate Entity Mapping

When Hibernate ORM reads a row from the database to construct an entity, it must populate values into the Java object. When an `INSERT` or `UPDATE` is needed, it must extract the entity's current values to bind them as JDBC parameters. The key question is: **does Hibernate read and write fields directly (`field access`) or through getter/setter methods (`property access`)?**

This decision is called the **access strategy**, or *persistent state access strategy*. It governs where mapping annotations are placed, how Hibernate accesses state, how it interacts with domain model encapsulation rules, and several subtle bugs when refactoring entities.

This lesson uses Jakarta Persistence (`jakarta.persistence.*`) with Hibernate ORM 6.x. Most rules are JPA rules, while certain optimizations and extensions are Hibernate-specific. A **JavaBeans property** must be distinguished from a Java field: both may describe the same business value, yet they are two different access points for the ORM.

## 1. Placing Access Strategy in the ORM Flow

An entity can have both a field and a getter:

```java
private String title;

public String getTitle() {
    return title;
}

public void setTitle(String title) {
    this.title = title;
}
```

Either of the following approaches can represent the `title` value:

- **Field access:** Hibernate operates on the `title` field through internal property accessors (which may rely on reflection, bytecode accessors, or corresponding optimization mechanisms). Hibernate does not need to call `getTitle()`/`setTitle()` merely to read or write this persistent state.
- **Property access:** Hibernate works with the JavaBeans property `title` via the `getTitle()`/`setTitle()` pair; mapping annotations are typically placed on the **getter**.

```mermaid
flowchart TD
    A[Database row via JDBC] --> B[Hibernate entity mapping]
    B --> C{Access strategy}
    C -->|FIELD| D[Read/write Java fields]
    C -->|PROPERTY| E[Invoke JavaBeans getter / setter]
    D --> F[Managed entity state]
    E --> F
    F --> G[Dirty checking and flush]
    G --> H[SQL INSERT / UPDATE when needed]
```

The access strategy does **not** determine the DBMS, SQL column type, or transaction scope. Nor is it `FetchType.LAZY`/`EAGER`: *access* specifies **how values are accessed on the Java object**, whereas *fetch* specifies **when data is loaded**.

## 2. How Does Hibernate/JPA Determine the Default Access Type?

If `@Access` is not declared, JPA infers the default access type from **the placement of mapping annotations** in the entity hierarchy. The most common and recognizable convention is the placement of `@Id` or `@EmbeddedId`:

| Declaration | Typically established access type | Placement of subsequent persistent annotations |
| --- | --- | --- |
| `@Id` on field `private Long id;` | `FIELD` | On fields: `@Column`, `@ManyToOne`, `@Version`, etc. |
| `@Id` on `public Long getId()` | `PROPERTY` | On JavaBeans getters. |
| `@Access(AccessType.FIELD)` on class | Explicit `FIELD` | On fields, except attributes intentionally overridden. |
| `@Access(AccessType.PROPERTY)` on class | Explicit `PROPERTY` | On getters, except attributes intentionally overridden. |

**Key point to remember:** `@Id` placement is a very useful practical indicator, but JPA rules consider the entire set of related entity classes and mapped superclasses. Never assume Hibernate will automatically understand your intent when `@Id` is placed on a field while other annotations are placed arbitrarily on getters. If annotation locations are mixed without explicit `@Access`, mapping behavior may be undefined under JPA or Hibernate may ignore some annotations.

`@Access` comes from `jakarta.persistence.Access` and takes `AccessType.FIELD` or `AccessType.PROPERTY`. It can be declared at the class level or on a specific attribute needing an override. When developing a long-lived system, **declaring it explicitly at the class level** generally makes architectural intent clearer than relying entirely on `@Id` placement.

## 3. Field Access: Hibernate Accesses Java Fields

### 3.1. Complete Entity Using `FIELD`

```java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "accounts")
@Access(AccessType.FIELD)
public class Account {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "email", nullable = false, length = 254)
    private String email;

    @Column(name = "display_name", nullable = false, length = 100)
    private String displayName;

    protected Account() {
        // No-argument constructor for JPA.
    }

    public Account(String email, String displayName) {
        changeEmail(email);
        rename(displayName);
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void changeEmail(String newEmail) {
        if (newEmail == null || newEmail.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
        this.email = newEmail.trim();
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        this.displayName = newName.trim();
    }
}
```

Here:

1. `@Access(AccessType.FIELD)` establishes the entity's strategy; all JPA annotations in this example are on **fields**.
2. The `id` field has no public setter. Hibernate can still assign the generated ID because it accesses the field according to the mapping.
3. `changeEmail()` and `rename()` are the object's business API, used to control how **application code** mutates state.
4. Hibernate can assign `email` and `displayName` when loading the entity **without invoking** those business mutation methods.
5. `private` does not prevent Hibernate from mapping the field; the provider operates according to the selected access mechanism. The entity still needs a no-argument constructor with JPA-compliant visibility (`public` or `protected` is the safe choice for portability).

If `@Access(AccessType.FIELD)` were omitted while keeping `@Id` on the field and all mappings consistent, this example would still typically use field access by default rules.

### 3.2. Main Advantages of Field Access

- **Domain encapsulation:** public getters/setters are not required for every persistent field. An entity can expose `activate()`, `changeEmail()`, or `rename()` instead of arbitrary `setX()` APIs.
- **Separates ORM access from accessor behavior:** Hibernate does not need to execute code inside normal getters/setters merely to hydrate or read state, avoiding unintended accessor side effects.
- **Easy to see persisted data sources:** annotations such as `@Column`, `@ManyToOne`, `@Version`, and `@Embedded` sit right next to field declarations.
- **Fits constraint-heavy domain models:** business methods can perform validation, update multiple fields consistently, and emit domain events by design.

However, field access **does not automatically enforce entity invariants**. When Hibernate hydrates from the database, it can populate fields without going through `changeEmail()`. Thus data integrity still requires DB constraints, validation at appropriate application boundaries, and policies for handling persisted data.

### 3.3. Field Access Does Not Mean Hibernate Always Uses Plain Java Reflection

`FIELD` expresses **access semantics**: reading/writing fields instead of relying on JavaBeans getters/setters. Hibernate may use optimized accessors or bytecode enhancement depending on version and configuration. Do not draw performance conclusions merely from seeing `FIELD` vs. `PROPERTY`; differences in queries, batching, and database round trips usually matter far more.

## 4. Property Access: Hibernate Uses Getters/Setters

### 4.1. Complete Entity Using `PROPERTY`

```java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "library_books")
@Access(AccessType.PROPERTY)
public class Book {

    private Long id;
    private String isbn;
    private boolean available;

    protected Book() {
    }

    public Book(String isbn) {
        this.isbn = isbn;
        this.available = true;
    }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }

    @Column(name = "isbn", nullable = false, unique = true, length = 20)
    public String getIsbn() {
        return isbn;
    }

    protected void setIsbn(String isbn) {
        this.isbn = isbn;
    }

    @Column(name = "is_available", nullable = false)
    public boolean isAvailable() {
        return available;
    }

    protected void setAvailable(boolean available) {
        this.available = available;
    }

    public void lend() {
        if (!available) {
            throw new IllegalStateException("Book is already lent");
        }
        available = false;
    }
}
```

With property access, Hibernate sees the JavaBeans properties `id`, `isbn`, and `available` from getters `getId()`, `getIsbn()`, and `isAvailable()`. Mapping annotations reside on **getters**, even though the actual data is still stored in `private` fields.

Notice the `isAvailable()` / `setAvailable(boolean)` pair: JavaBeans allows `isX()` getters for boolean. Non-standard naming (`getISBN()` paired with `setIsbn()`, getters taking parameters, setters with mismatched types, etc.) can prevent Hibernate/JPA from identifying the property as expected.

**JPA portability:** when using property access, provide matching getters and setters with visibility and return/parameter types compliant with JavaBeans; `public` or `protected` are safe choices. Hibernate may offer extensions for custom accessors, but avoid relying on them if the goal is portability across JPA providers.

### 4.2. Why Is Property Access Useful?

Property access fits when:

- The object model already follows **JavaBeans conventions** and accessors are the natural interface for persistent state.
- You need a persistent value not represented by a field of the same name, or want to control the access path explicitly through getters/setters.
- Inheriting from a class that already uses property access and needing consistency across the hierarchy.
- Parts of the API/framework are already designed around JavaBeans properties, and the team intentionally accepts the consequence of Hibernate invoking accessors during the ORM lifecycle.

However, if `getTotal()` sums a collection, calls a REST API, or reads a file, **do not inadvertently map it to a column with a setter**. A persistent getter can be invoked by Hibernate at times that do not match business API call flows, such as during flush or state snapshotting.

### 4.3. Side Effects to Avoid in Getters/Setters

Example of a getter with side effects:

```java
@Column(name = "visits")
public int getVisits() {
    visits++;          // AVOID: getter mutates the very state it reads.
    return visits;
}
```

With property access, Hibernate may read a property multiple times during an object's lifecycle. Every call to this getter mutates `visits`, producing unstable results and potentially triggering unintended updates. If a setter sends an email or logs a business event, hydrating data from the DB can trigger unexpected behavior.

Design rules:

- Persistent getters should be **simple, stable, free of side effects**, and return the property's current state.
- Persistent setters should primarily assign state with well-understood conversions; do not open transactions, make network calls, or unexpectedly update other aggregates.
- Complex business checks belong in appropriate command/service/domain methods; do not rely entirely on whether the ORM calls a setter.
- If data normalization is needed, choose one consistent processing point; remember that changing setter behavior can affect **the historical data loading path as well** under property access.

## 5. Placing Annotations in the Right Spot: An Easily Missed Bug

An entity whose properties are accessed via getters but places `@Column` on a field may cause Hibernate to fall back to default names, ignore `nullable` or `length` options, or enter undefined behavior. Conversely, with field access, `@Transient` placed on a getter may fail to prevent the corresponding field from being persisted.

| Mapping intent | If `FIELD` | If `PROPERTY` |
| --- | --- | --- |
| Primary key | `@Id` on field | `@Id` on getter |
| Basic column | `@Column` on field | `@Column` on getter |
| Foreign key / entity association | `@ManyToOne`, `@JoinColumn` on field | Those annotations on getter |
| Collection association | `@OneToMany`, `@JoinTable` on field | On getter returning the collection |
| Embedded value | `@Embedded`, `@AttributeOverride` on field | On getter |
| Optimistic locking | `@Version` on field | `@Version` on getter |
| Enum/converter | `@Enumerated`, `@Convert` on field | On getter |
| Do not persist value | `@Transient` on field | `@Transient` on getter |

Once you select a class-level strategy, **place persistence-management annotations consistently according to that strategy**. Annotations from other libraries such as Jackson or Bean Validation have their own field/getter discovery rules; where they appear does not automatically change JPA's access type.

### 5.1. Misplaced Annotation Example

```java
@Entity
public class Customer {
    @Id
    private Long id;  // Default FIELD access

    @Column(name = "contact_email", nullable = false)
    public String getEmail() {
        return email;
    }

    private String email;
}
```

Here `@Id` is on the field, while `@Column` is on the getter. Without `@Access` for an exception, **do not assume `contact_email` will reliably be used**. Fix in one of two ways: move `@Column` down to the `email` field, or switch the whole configuration to property access consistently with `@Id` on the getter along with valid accessors.

### 5.2. Non-Persisted Computed Data

Under field access, a method named `getFullName()` **does not automatically become a column** just because it looks like a getter. It can simply be a computed method:

```java
@Entity
@Access(AccessType.FIELD)
class Contact {
    @Id
    private Long id;

    private String firstName;
    private String lastName;

    public String getFullName() {
        return firstName + " " + lastName;
    }
}
```

`getFullName()` in the example above is not mapped to a column by Hibernate under field access. Under **property access**, since Hibernate treats a JavaBeans getter as an attribute to map, exclude it by placing `@Transient` on the **getter**:

```java
@Transient
public String getFullName() {
    return firstName + " " + lastName;
}
```

Do not confuse JPA's `@Transient` with Java's `transient` keyword or with JSON serialization library ignore rules. Each mechanism has a distinct purpose; misplacing annotations can produce unintended mappings.

## 6. Intentionally Mixing Both Strategies with `@Access`

An entire entity does not have to use the same access mode if there is a valid reason. JPA supports **explicit access overrides** per attribute. However, use this mechanism cautiously because a value can accidentally be mapped twice if both a field and a getter share the same name.

### 6.1. Class Uses Field Access; One Attribute Uses Property Access

```java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Transient;

@Entity
@Access(AccessType.FIELD)
public class Subscriber {

    @Id
    private Long id;

    @Column(name = "login_name")
    private String loginName;

    // Do not map this field under default FIELD access.
    @Transient
    private String normalizedLogin;

    protected Subscriber() {
    }

    @Access(AccessType.PROPERTY)
    @Column(name = "normalized_login", nullable = false)
    public String getNormalizedLogin() {
        return normalizedLogin;
    }

    public void setNormalizedLogin(String value) {
        this.normalizedLogin = value;
    }
}
```

In this example:

1. `id` and `loginName` are persisted via **field access**.
2. The backing field `normalizedLogin` is marked `@Transient` to avoid being mapped as a persistent field under default field access.
3. Getter `getNormalizedLogin()` has `@Access(PROPERTY)` and `@Column`: Hibernate treats this **property** as persistent and uses its accessors.
4. The getter and setter must represent **one consistent source of state**. Do not write a getter that continuously recomputes from `loginName` while the setter writes to another variable unused by Hibernate, as hydrated values may diverge from flushed values.

`normalizedLogin` is stored in a separate column here to illustrate the technical override. In real business designs, if a value can always be recomputed from `loginName`, consider **not persisting derived data** to avoid inconsistency; if a normalized column is needed for indexing/searching, the rule maintaining both columns must be explicit.

### 6.2. When Should Mixed Access Be Avoided?

Avoid mixed access merely for "convenience" in annotation placement or from copy-pasting from another entity. Every override adds another rule readers must keep in mind when inspecting the mapping. If most attributes require property access, consider choosing property access for the entire class and overriding only truly special fields, or vice versa.

**Never place `@Id`/`@Column` simultaneously on both the field and the getter of the same persistent attribute** hoping Hibernate will merge them automatically. That easily leads to duplicate mapping, duplicate column errors, or boot failures. To switch an attribute's strategy, design a single mapping path and declare `@Access` transparently.

## 7. Inheritance Mapping: Entities and `@MappedSuperclass`

The access strategy applies across the **hierarchy**, not just a single Java file. Suppose the primary key is placed in a mapped superclass:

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
    protected Long id;

    public Long getId() {
        return id;
    }
}

@Entity
public class Invoice extends BaseEntity {
    @Column(name = "invoice_no", nullable = false)
    private String invoiceNo;

    protected Invoice() {
    }
}
```

Here persistent fields are declared consistently with field access. The annotation on `BaseEntity.id` participates in `Invoice`'s metadata because a mapped superclass contributes mappings to its child entities.

If you refactor the subclass to move `@Column` onto `getInvoiceNo()` without declaring `@Access(PROPERTY)` for that property, you create an ambiguous mixed configuration. In large hierarchies, choose and explicitly document a convention at the base class (and subclasses where needed), especially when multiple teams contribute entities.

**Do not move `@Id` from a field to a getter just to change coding style.** Doing so can change the inferred access strategy of the entire hierarchy and affect other mappings. When changing access strategy, audit all related entities, mapped superclasses, embeddables, and inherited annotations.

### 7.1. Entity Inheritance Differs from Java Getter Overriding

A subclass may override a getter to customize Java behavior; that does not guarantee JPA automatically interprets mapping intent the same way. For instance, an overridden getter with additional annotations in a subclass can conflict with existing mappings in the superclass. Use dedicated override annotations (`@AttributeOverride`, `@AssociationOverride` in the appropriate scope) or explicit access overrides instead of relying on method overriding as an implicit mapping configuration mechanism.

## 8. `@Embeddable` and the Owning Class's Access Type

An embeddable typically encapsulates the attributes of a value object. Under JPA default rules, **the access type of an embeddable is determined by the entity into which it is embedded**, unless the embeddable specifies `@Access` explicitly.

Example of a value object with explicit field access:

```java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Embeddable
@Access(AccessType.FIELD)
public class PostalAddress {
    @Column(name = "street", nullable = false)
    private String street;

    @Column(name = "city", nullable = false)
    private String city;

    protected PostalAddress() {
    }

    public PostalAddress(String street, String city) {
        this.street = street;
        this.city = city;
    }
}

@Entity
@Access(AccessType.PROPERTY)
public class Shipment {
    private Long id;
    private PostalAddress address;

    protected Shipment() {
    }

    @Id
    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }

    @Embedded
    public PostalAddress getAddress() {
        return address;
    }

    protected void setAddress(PostalAddress address) {
        this.address = address;
    }
}
```

Here `Shipment` uses property access to read/write **the `address` attribute**, while `PostalAddress` explicitly specifies field access for **its internal components**. These are two separate mapping scopes. Embedding an embeddable does not mean setters on each field of the embeddable will be called when the owning entity uses property access.

If `@Access` is omitted on `PostalAddress`, default access must be evaluated in the owner's context. For an embeddable reused across owners with different access strategies, declaring explicit `@Access` on the embeddable prevents behavior from depending on where it is embedded. When using `@AttributeOverride` to rename columns, place the override annotation on the embedded attribute according to the owning entity's strategy.

## 9. Access Strategy in the Entity Lifecycle

### 9.1. Loading Data with `find()`

When the application calls:

```java
Account account = entityManager.find(Account.class, 100L);
```

Hibernate uses the entity mapping to know which columns to fetch. Once data arrives, it instantiates the object and populates state according to the access strategy:

- With field-access `Account`: Hibernate populates ID, email, and display name into the **persistent fields**. `changeEmail()` and `rename()` are not a required part of this process.
- With property-access `Book`: Hibernate may invoke **JavaBeans setters** to populate loaded values into properties; this is why setters need semantics suitable for hydration.

Do not rely on parameterized business constructors for Hibernate entity instantiation. JPA requires a suitable no-argument constructor, and code that only runs in a business constructor will not necessarily run when the ORM reconstructs the entity from the database.

### 9.2. Mutations and Dirty Checking

Example of `Account` using field access:

```java
Account account = entityManager.find(Account.class, 100L);
account.changeEmail("new@example.com");
// Within a transaction, Hibernate can detect the changed state
// and emit an UPDATE at flush/commit time.
```

With property access, Hibernate may read state via getters for dirty checking. When **bytecode enhancement** mechanisms are enabled, Hibernate may use alternative change-tracking strategies for optimization; that does not erase the field/property mapping rules. How Hibernate detects changes also depends on basic types, mutability, collection tracking, and runtime configuration.

**A setter is not a button that immediately fires SQL.** Calling `setIsbn()` does not issue an `UPDATE` at that exact moment. Inside a managed persistence context, Hibernate synchronizes changes at flush time according to the active policy. On a detached entity, merely calling a setter does not write to the database.

### 9.3. Persist and Database-Generated Values

With `@GeneratedValue`, Hibernate must place the ID generated by the database or generator into entity state according to the selected strategy. Consequently, field access can work even without a public setter for `id`; property access requires a suitable setter so the provider can assign the identifier back.

Choosing an access strategy does not turn `GenerationType.IDENTITY` into `SEQUENCE` or make the DB support a different ID style. Those are separate mapping/generator and dialect decisions.

## 10. Lazy Loading, Proxies, and Bytecode Enhancement

Some misconceptions arise because both access strategies and lazy loading can involve getters or bytecode:

| Concept | Question it answers | What should not be inferred |
| --- | --- | --- |
| `FIELD` / `PROPERTY` | Does Hibernate access persistent attributes via fields or getters/setters? | Field access does not default to eager or lazy. |
| `FetchType.LAZY` / `EAGER` | When should related data be loaded? | Property access does not mean Hibernate always queries the DB inside a getter. |
| Proxy | When does Hibernate need to initialize a stand-in for an entity? | Having getters does not mean every getter call initializes every association. |
| Bytecode enhancement | How does the ORM add state-tracking/access capabilities to bytecode? | Enabling enhancement does not make sharing entities/sessions across threads safe. |
| Dirty checking | Which managed state changes must be written to the DB? | Not every setter call immediately issues SQL. |

Example of an association:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer; // A field in a FIELD-access entity.
```

Hibernate can hold a proxy or appropriate lazy loading mechanism for `customer`, even though the mapping annotation is on the field. When application code calls `order.getCustomer().getName()`, initialization behavior depends on loaded state, association type, proxy/enhancement, and whether the persistence context is still available. **Do not choose property access just to "enable lazy loading"**, and do not choose field access to avoid `LazyInitializationException`.

Basic attribute lazy loading (`@Basic(fetch = FetchType.LAZY)`) has its own support prerequisites; in Hibernate, lazily loading basic fields usually requires appropriate bytecode enhancement. Simply choosing `@Access(FIELD)` does not guarantee a basic attribute will be lazily loaded.

## 11. Business Invariants and Encapsulation

This is the most important design consideration when selecting an access mode.

### 11.1. Field Access and Domain Behavior

Suppose business rules forbid transitioning a cancelled order back to paid status. The entity can prevent application code from calling arbitrary setters:

```java
@Entity
@Access(AccessType.FIELD)
public class PurchaseOrder {
    @Id
    private Long id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    protected PurchaseOrder() {
    }

    public void markPaid() {
        if (status == OrderStatus.CANCELLED) {
            throw new IllegalStateException("Cancelled order cannot be paid");
        }
        status = OrderStatus.PAID;
    }
}

enum OrderStatus { NEW, PAID, CANCELLED }
```

With field access, business code goes through `markPaid()` to control state transitions. Hibernate can load `CANCELLED` state from the database without calling `markPaid()`, which makes sense because **restoring persisted state** is different from **executing a new business command**.

However, if the database holds invalid data, the ORM can still construct an entity from those invalid fields. Database constraints, input validation, migrations, and application-level state access controls must work together.

### 11.2. Property Access and Validation in Setters

With property access, a setter that strictly validates state transitions may be invoked by Hibernate during hydration. For example, `setStatus(PAID)` allowing execution only when the current status is `NEW` can fail when Hibernate loads an existing `PAID` record, because the fresh object does not yet have `NEW`. Therefore, do not turn a JPA setter into a full state machine if that setter also serves persistence.

A common approach is to keep setters suitable for state restoration and place transition checks in clearly named business methods (`markPaid()`, `cancel()`). If an invariant must be verified upon reading data, consistency checks can be applied in a layer aligned with the lifecycle or database constraints, accounting for legacy data.

### 11.3. Where Do Bean Validation Annotations Go?

Jakarta Bean Validation annotations like `@NotNull`, `@Size`, and `@Email` can be placed on fields or getters depending on the application's validation strategy. The placement of these annotations **does not automatically determine JPA's access strategy**. Placing the same constraint on both field and getter may cause the validation engine to evaluate it twice. What matters is standardizing the validation convention and knowing when validation runs, rather than assuming Hibernate setters enforce all business checks automatically.

## 12. Modifying Existing Entities: Switching Strategies Can Alter Behavior

A refactor that looks like merely moving annotations can actually affect both entity reads and writes.

**Before:** `@Id` and `@Column` are on fields; the getter contains formatting logic for the UI.

```java
@Column(name = "phone_number")
private String phone;

public String getPhone() {
    return phone == null ? "" : phone.trim();
}
```

If you switch to property access and move `@Column` onto this getter, Hibernate may read the **trimmed value or empty string** instead of the original state. `null` values, whitespace, and legacy data may be handled differently than before, even if the `phone_number` column name does not change.

**Before:** property access uses `setPrice()` to normalize a `BigDecimal`; **after:** field access causes the ORM to bypass the setter during hydration. Normalization rules that previously existed only in the setter may no longer take effect on the read path.

When changing strategy on an entity already in production, review:

1. **Metadata:** placement of `@Id`, `@Column`, `@Version`, associations, converters, and `@Transient` for each attribute.
2. **Read/write paths:** do getters transform data? Do setters have side effects or validation? Which methods should serve only the application?
3. **Inheritance/embeddables:** will base classes and value objects receive a new default access mode?
4. **SQL/schema:** do column names, nullability, uniqueness, or converters change because annotations were moved or missed?
5. **Existing data:** were any legacy values previously fixed/normalized by accessors during loading that no longer will be?
6. **Serialization/other frameworks:** Jackson, mappers, Bean Validation, and Lombok still follow their own rules; changing JPA access does not unify them.

Switching `FIELD` to `PROPERTY` does not automatically require a database migration. If the mapping and data representation remain truly equivalent, the schema can stay unchanged. However, if annotations are misplaced or getters/setters alter semantics, SQL or data can change silently.

## 13. Lombok, Generated Accessors, and Special Java Types

### 13.1. Lombok Does Not Determine Access Type

```java
@Getter
@Entity
@Access(AccessType.FIELD)
class WarehouseItem {
    @Id
    private Long id;

    private String sku;
}
```

In this example assuming Lombok is on the classpath, `@Getter` only generates getters at compile time; Hibernate still maps **fields** due to `@Access(FIELD)`. Adding `@Setter` across the entire entity is not required for Hibernate to update data.

If property access is chosen and Lombok generates getters/setters, pay attention to **which annotations actually appear on the getters in bytecode**. Putting `@Column` on a field for convenience does not automatically guarantee it appears on the generated getter. Lombok may provide ways to copy annotations to generated methods; control this explicitly rather than guessing.

`@Data` on an entity also generates `equals()`, `hashCode()`, and `toString()` using multiple fields. This can cause logging or comparisons to trigger lazy associations, encounter relationship cycles, or change the hash of an entity with a generated ID. That is a different entity design concern from access strategy, though it frequently appears alongside over-reliance on generated getters/setters.

### 13.2. Record Entities, `final` Fields, and Immutable APIs

Java records have accessors like `id()` and `name()` rather than JavaBeans getters `getId()` and `getName()`. Records also have `final` components and lack a standard no-argument constructor for JPA entities. Therefore, **do not treat a Java record as a portable JPA entity simply by choosing property access**. Records generally fit DTOs/projections better; support for records as embeddables or other mappings depends on the Hibernate version and specific mapping.

Similarly, an entity where every persistent field is `final` or that only has an all-arguments constructor is not automatically compatible with JPA/Hibernate instantiation, hydration, and proxying requirements. If API-level immutability is desired, field access with restricted business methods can be used while maintaining compliant constructors and mappings.

### 13.3. Data-Returning Methods That Are Not JavaBeans Properties

Under property access, method names and getter/setter pairs matter greatly. For instance, a record's `email()`, `fetchEmail()`, or `readEmail()` are **not automatically** standard `getEmail()` getters. If portable JPA property access is the goal, follow JavaBeans conventions and place annotations directly on the matching getters.

## 14. Comparing Both Strategies to Choose for Your Project

| Criterion | `FIELD` | `PROPERTY` |
| --- | --- | --- |
| How Hibernate reads/writes persistent values | Java fields | JavaBeans getters and setters |
| Default mapping annotation location | Field | Getter |
| Need public setters for every attribute? | No | Need setters compliant with spec/provider capabilities; can be `protected` |
| Suits entities with strict business APIs | Usually convenient | Requires careful setter design |
| Getters with computation/side effects | Typically not called by ORM just to map fields | Can affect persistence if the getter is a mapped property |
| JPA no-arg constructor | Still required | Still required |
| Determines lazy/eager? | No | No |
| Makes entities thread-safe? | No | No |
| Changes SQL/schema given identical metadata? | In principle no | In principle no |
| When to choose | Want encapsulated state and domain methods controlling mutations | Model intentionally built around JavaBeans accessors or clear reason to use accessors |

**Default recommendation:** for new domain-oriented entities, field access usually makes it easier to preserve encapsulation and avoid side effects during ORM hydration. Property access is completely valid if the codebase has a consistent convention and accessors are properly designed. Both work with Hibernate; the best choice is the one the whole team can **apply consistently while understanding its implications**.

### 14.1. Quick Decision Questions

1. Does the entity need to hide setters to enforce business commands rather than arbitrary `setX()` calls? **Lean toward `FIELD`.**
2. Is the model already JavaBeans with simple, uniform getters/setters and you want ORM traffic going through them? **`PROPERTY` can be chosen.**
3. Are annotations scattered across fields and getters? **Pick one class-level strategy and align consistently**, or mark specific overrides with `@Access`.
4. Are mapped superclasses or embeddables reused across mappings? **Specify the access strategy at the appropriate scope**, avoiding implicit dependence on each owner.
5. Does a property hold computed data, make network calls, or have side effects? **Do not map that getter accidentally**; use `@Transient`, a DTO, or an explicit mapping matching the intent.
6. Want to enable lazy loading, fix `LazyInitializationException`, or improve concurrency? **Do not treat access strategy as the primary tool**; those belong to fetch plans, persistence contexts, transactions, and concurrency design.

## 15. Real-World Errors and Troubleshooting Paths

| Symptom | Possible cause | Approach |
| --- | --- | --- |
| `@Column(name = "...")` seems ignored | Mapping uses field access while annotation is on getter, or vice versa | Inspect `@Access`, `@Id` placement, and annotation placement for that attribute. |
| Hibernate reports duplicate mapping/duplicate column | Both field and getter were mapped as two attributes | Remove duplicate mapping; use one strategy or explicit override while excluding the backing field properly. |
| Getter invoked multiple times during flush | Entity uses property access; Hibernate reads state via accessor | Remove side effects from getter; separate computed properties from persistent properties. |
| Setter throws exception when loading entity | Property access invokes validation/state transitions meant only for business commands | Separate state-restoration setters from business methods; enforce invariants at the right layer. |
| Computed getter gets persisted unexpectedly | JavaBeans getter under property access lacks `@Transient` | Place `@Transient` on the getter or intentionally switch to field access. |
| `private` field without setter still gets saved | Expected behavior of `FIELD` | No need to add public setters just to appease Hibernate. |
| Moving `@Id` changes mapping behavior | Default access type was re-inferred in the hierarchy | Declare `@Access` explicitly and audit base/child class mappings. |
| Cannot load entity having only parameterized constructor | Entity fails JPA/Hibernate instantiation requirements | Add an appropriate no-arg constructor and review final fields/immutable design. |
| `LazyInitializationException` when calling getter | Association not yet loaded and persistence context is no longer available | Fix transaction boundaries and fetch plans; do not blindly change access strategy. |

### 15.1. A Common Misconception: No Setter Yet Updates Work

```java
@Entity
@Access(AccessType.FIELD)
class Task {
    @Id
    private Long id;

    private boolean completed;

    protected Task() {
    }

    void complete() {
        completed = true;
    }
}
```

When a managed `Task` has `task.complete()` called inside a transaction and committed, Hibernate can detect that `completed` changed and update the database. Not having `setCompleted()` is not an error because persistence operates on the field. If `getCompleted()` is added later purely for JSON serialization, that getter does not switch the entity to property access when explicit `@Access(FIELD)` is present.

### 15.2. The Opposite Case: Setter Runs When ORM Reads DB

```java
@Entity
@Access(AccessType.PROPERTY)
class Counter {
    private Long id;
    private long count;

    protected Counter() {
    }

    @Id
    public Long getId() { return id; }
    protected void setId(Long id) { this.id = id; }

    @Column(name = "counter_value")
    public long getCount() { return count; }

    protected void setCount(long count) {
        this.count = count;
    }
}
```

The setter's job is simple state assignment; business counter incrementing belongs in another method, such as `increment()`. If `setCount()` increments `count` by 1 or emits an event on every call, when Hibernate hydrates the record it can corrupt data and cause unpredictable behavior.

## 16. Remembering Responsibility Boundaries

Access strategy is the **communication rule between Hibernate and an entity's Java state**. It answers precisely two questions: **Does Hibernate get/set values via fields or JavaBeans properties? Where must mapping annotations reside?**

Choose **field access** when you want an entity with a clear business API, encapsulated fields, and ORM operations independent of getter/setter logic. Choose **property access** when accessors are an intentional, stable persistence contract. When combining them, use explicit `@Access` at the class or attribute level and avoid mapping the same value twice. When inheritance or embeddables are involved, examine the entire hierarchy and owner rather than a single file.

Keep four decision layers distinct: **access strategy** determines the access point on the object; **mapping metadata** determines tables, columns, and associations; **fetch strategy** determines when data is loaded; **transaction/persistence context** determines management and synchronization scope. Keeping them separate makes entities easier to refactor, prevents lost annotations during code-style changes, and makes Hibernate behavior predictable.
