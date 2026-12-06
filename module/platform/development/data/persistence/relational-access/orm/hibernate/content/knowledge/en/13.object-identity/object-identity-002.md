# Choosing Attributes for Entity `equals` and `hashCode` in Hibernate ORM

In Hibernate ORM, an entity can appear in several forms: a newly instantiated Java object via `new`, an object managed by a `Session`/`EntityManager`, a *detached* copy, or a proxy created for lazy loading. Two different Java objects can still represent the **exact same data row** in the database.

This leads to an important design question: **when are two entities considered equal in Java, and which attributes should `hashCode()` be computed from?**

If you choose poorly, the program can run into subtle bugs:

- Two new, unsaved entities are treated as the same object simply because both have a `null` primary key.
- `HashSet.contains(entity)` or `HashMap.get(entity)` fails after Hibernate assigns an ID.
- `equals()` accidentally accesses a `LAZY` association, triggering extra SQL queries or a `LazyInitializationException`.
- Two entities representing the same row but loaded in different Sessions compare inconsistently with expectations.
- Changing a name, email, status, or collection alters the hash code.
- A Hibernate proxy and a real entity are treated as different types simply because `getClass()` returns different runtime classes.

This lesson builds a systematic approach to selecting attributes for `equals()`/`hashCode()` based on **domain identity**, **identifier type**, **persistence lifecycle**, **immutability**, and **how entities participate in Java collections**.

## 1. Three Identity Concepts to Distinguish

### 1.1. Java Object Identity: Reference Identity

If two variables point to the same Java instance, the `==` operator returns `true`:

```java
Customer first = new Customer("C-001");
Customer second = first;

System.out.println(first == second); // true
```

If you create two different instances:

```java
Customer first = new Customer("C-001");
Customer second = new Customer("C-001");

System.out.println(first == second); // false
```

By default, if not overridden, `Object.equals()` compares by reference identity. This is valid semantics for many entities, though it does not express that two objects in different persistence contexts represent the same database row.

### 1.2. Persistence Identity: Entity Type + Primary Key

In an ORM, a row's identity typically consists of the **entity type** and the **`@Id` identifier value**, within the scope of an appropriate persistence unit/database/tenant.

For example, two objects both represent `Customer(id = 42)` but were loaded through two different `EntityManager`s:

```java
Customer a = em1.find(Customer.class, 42L);
Customer b = em2.find(Customer.class, 42L);

// Two Java instances can be different:
System.out.println(a == b); // May be false.
```

At the business layer, they may be considered two representations of the same customer. However, if `Object.equals()` is kept untouched, `a.equals(b)` may be `false`.

Within the **same persistence context**, Hibernate maintains an *identity map*: when retrieving the same entity type and ID, Hibernate normally maintains a single corresponding managed instance:

```java
Customer a = em.find(Customer.class, 42L);
Customer b = em.find(Customer.class, 42L);

System.out.println(a == b); // Typically true in the same context.
```

This reduces the need to write custom equality when the application only operates on managed entities within **a single Session**.

### 1.3. Business Identity: Business/Natural Key

Sometimes a domain has an attribute that establishes identity from the moment the object is created, for example:

- A normalized ISO country code.
- A standardized currency code.
- A catalog code issued by an external system and guaranteed to be unique.
- An immutable `(issuer, externalReference)` pair enforced as unique.

This is a **business key** or **natural key**, distinct from a database-generated technical key.

Example:

```text
Country:
    id       = 7251          (technical key)
    isoCode  = "VN"          (immutable business key)
    name     = "Việt Nam"    (mutable attribute)
```

If `isoCode` is always stable and unique, two `Country` instances can be defined as sharing the same identity even **before the database generates an ID**.

**Decision point:** there is no rule that "every entity must use `id`" or "every entity must use a business key." You must choose based on actual domain invariants and the object's lifecycle.

## 2. The Java Contract of `equals` and `hashCode`

Before choosing attributes, you must understand Java's contract.

### `equals()`

For any valid object, comparison must satisfy:

1. **Reflexive:** `x.equals(x)` is always true.
2. **Symmetric:** if `x.equals(y)` then `y.equals(x)`.
3. **Transitive:** if `x.equals(y)` and `y.equals(z)` then `x.equals(z)`.
4. **Consistent:** while the information defining equality does not change, repeated calls return consistent results.
5. **Non-null:** `x.equals(null)` is always false.

### `hashCode()`

There are two critical requirements:

- If `a.equals(b)` is true, then **`a.hashCode() == b.hashCode()` must be true**.
- Two unequal objects **are allowed** to have the same hash code. Hash codes do not need to be unique.

The hash code is commonly used to choose the storage slot (*bucket*) in `HashSet` and `HashMap`.

Example:

```java
Set<Customer> customers = new HashSet<>();
customers.add(customer);

boolean found = customers.contains(customer);
```

If `customer.hashCode()` changes while the object remains in the set, `contains` may search the wrong bucket and return `false` even though the object was added.

This is why **hash code stability over time** matters for entities, especially entities whose ID is generated late or whose business attributes can change.

## 3. Entity Lifecycle Makes Equality Harder Than for Value Objects

An entity in Hibernate can pass through these states:

```text
new Customer()
      |
      | persist()
      v
  managed entity --------> flush / commit
      |
      | detach(), clear(), close()
      v
  detached entity
      |
      | merge() returns a different managed instance
      v
  managed copy

managed -- remove() --> removed state
```

State names and lifecycle details depend on context, but their implications for equality are as follows:

| State | What might the ID look like? | Key Notes |
|---|---|---|
| Transient/new with generated ID | Usually `null` | Two different new entities must not be equal just because both IDs are null |
| Transient/new with assigned business ID | May already be non-null | Can be compared early if the ID is immutable and unique |
| Managed | Usually has an ID or is about to be assigned one by a generator | Hibernate unifies the instance within a single persistence context |
| Detached | Usually retains its existing ID | Can be compared with a managed instance of a different reference |
| Removed | May still retain the ID in Java | Having an ID does not prove the row still exists in the DB |
| Object after rollback | May still retain the assigned ID | Having an ID does not prove the transaction committed |

With `GenerationType.SEQUENCE`, Hibernate often assigns the ID before `INSERT`. With `IDENTITY`, an insert is typically required to obtain the ID; with provider-generated UUIDs, the ID may exist before insert. **The timing of when the ID transitions from null to non-null varies**, yet any late ID generation strategy poses the same issue if the entity already entered a hash collection earlier.

## 4. What Criteria Should Guide Attribute Selection?

For each attribute you consider putting into `equals()`, ask these questions:

1. **Does the attribute identify the same entity in the domain?** Two people sharing a name are not necessarily one person.
2. **Is the value available immediately when the object is created?** If it only appears after `persist`, a hash code based on it can change.
3. **Is the value immutable throughout the entity's lifecycle?** Email, display name, status, and price can often change.
4. **Can it be null?** Two new entities both with null may be compared erroneously.
5. **Is the value unique and protected by the database?** A convention that it "usually doesn't collide" is weaker than an actual unique constraint.
6. **Does reading the value require LAZY loading or SQL?** Avoid equality that forces association initialization.
7. **Does the value depend on locale, formatting, normalization, or tenant?**
8. **Is the comparison stable when the entity is a proxy or part of an inheritance hierarchy?**

Quick evaluation table:

| Candidate | Should it define equality? | Why |
|---|---|---|
| Auto-generated `@Id` | Conditionally | Compare only when non-null; do not let hash depend on a newly generated ID |
| Application-assigned, immutable `@Id` | Often suitable | Identifier is available early, if uniqueness scope is clear |
| Immutable, unique, non-null business key | Often suitable | Stable equality before and after persistence |
| Display name | Usually no | Mutable and multiple entities can share the same name |
| User email | Usually no, if mutable | Can change, be reused, and requires normalization and uniqueness verification |
| Amount, quantity, status | No | Mutable state attributes, not identity |
| `@Version` | No | Increments on updates, causing hash to change |
| `createdAt`/`updatedAt` | Usually no | Timestamps may arrive late, are not unique, and can change |
| `@OneToMany` collection | No | May be lazy, mutable, and contain circular references |
| `@ManyToOne` to parent | Usually avoid | May be lazy, mutable when reparenting, and easily triggers traversal chains |
| Computed field from mutable data | No | Value changes along with source data |
| Immutable composite business key | Possible | Requires normalization, uniqueness control, and proxy/tenant semantics |

Do not put all fields of an entity into equality out of habit. **An entity represents a thing with identity; it is not a value object compared by full state.**

## 5. You Can Choose Not to Override `equals`/`hashCode`

Before writing a single line of `equals`, ask: **does the application truly need two different Java instances representing the same row to be considered equal?**

If all operations happen inside a single `EntityManager`, Hibernate generally guarantees one managed instance per identity. Keeping default `Object.equals` can be simple and consistent.

Example:

```java
Customer customer = em.find(Customer.class, 42L);

Order order = new Order();
order.assignCustomer(customer);

// All operations occur in one persistence context;
// no need to compare Customer across Sessions.
```

Keeping the default has advantages:

- No hash code changing due to a generated ID.
- No accessing lazy associations inside `equals`.
- No having to handle complex proxy/hierarchy comparison rules.

But the trade-off is:

```java
Customer first = em1.find(Customer.class, 42L);
Customer second = em2.find(Customer.class, 42L);

System.out.println(first.equals(second)); // May be false.
```

For applications passing detached entities, using `Set<Entity>` across multiple Sessions, or comparing a managed copy after `merge()` with the source object, this may not meet expectations.

**Principle:** not overriding is an intentional choice, not a bug. Override only when there are clear equality semantics and a real use case requiring it.

## 6. Common Mistake: Using a Generated ID Without a Null Check

Suppose we have an entity:

```java
@Entity
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;
}
```

Wrong implementation:

```java
@Override
public boolean equals(Object other) {
    if (!(other instanceof Product that)) {
        return false;
    }

    return java.util.Objects.equals(id, that.id);
}
```

Two new objects:

```java
Product a = new Product("Bàn phím");
Product b = new Product("Chuột");

// a.id == null
// b.id == null

System.out.println(a.equals(b)); // true with the wrong implementation.
```

Two new products are **not one entity** merely because neither has been assigned a key yet. This equality can cause a `HashSet` to drop one element before they are saved.

How to handle generated IDs:

- `this == other` is always considered equal.
- Two different instances with null IDs are **not equal**.
- Compare IDs only when non-null.
- Include a check for the actual entity type.

Conceptual example:

```java
if (this == other) {
    return true;
}
if (!(other instanceof Product that)) {
    return false;
}
return getId() != null
    && getId().equals(that.getId());
```

This pattern solves **null IDs in equals**, yet a major issue remains: how `hashCode()` is computed.

## 7. Second Mistake: `hashCode` Depending on a Changing Generated ID

An intuitive implementation:

```java
@Override
public int hashCode() {
    return java.util.Objects.hashCode(id);
}
```

But for an entity with a generated ID:

```java
Product product = new Product("Bàn phím");

Set<Product> products = new HashSet<>();
products.add(product);

boolean before = products.contains(product); // true

entityManager.persist(product);

boolean after = products.contains(product);
// May be false if hashCode changed when the ID was assigned.
```

When `product` is added, the hash code is computed from `id == null`. After `persist`, the ID may become `123`, giving a different hash code. `HashSet` does not automatically move the object to the new bucket.

A similar bug happens if the entity is used as a `HashMap` key:

```java
Map<Product, String> labels = new HashMap<>();

labels.put(product, "new");
entityManager.persist(product);

String label = labels.get(product); // May be null even though the key is still in the map.
```

**General rule:** never use a field that can change while an object is in a hash collection to compute that object's `hashCode`.

### Common Solution: A Stable `hashCode` by Entity Type

With a generated ID, one approach is for every instance of the same entity type to return **the same hash code** regardless of ID:

```java
@Override
public int hashCode() {
    return Product.class.hashCode();
}
```

A constant hash code per entity type does not distribute as evenly as an ID-based hash, but it does not change when `id` goes from null to a value. Because the Java contract only requires equal objects to have equal hashes, this is valid.

Trade-off: if you place hundreds of thousands of entities of the same type into a single `HashSet`, many elements land in the same bucket and performance can suffer. When collections grow very large, consider better structures like `Map<Long, DTO>` once IDs exist, or an immutable business key.

**Do not optimize hash distribution at the expense of correctness.**

## 8. Pattern for `equals`/`hashCode` Based on a Generated ID

Here is a pattern for an **entity without a complex inheritance hierarchy**, using a provider-generated `Long` ID:

```java
import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Product() {
    }

    public Product(String name) {
        this.name = Objects.requireNonNull(name);
    }

    public Long getId() {
        return id;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Product that)) {
            return false;
        }

        return getId() != null
            && getId().equals(that.getId());
    }

    @Override
    public int hashCode() {
        return Product.class.hashCode();
    }
}
```

This pattern has the following properties:

- Two new objects with different references, both with null ID: **not equal**.
- An object compared with itself: **equal**.
- Two `Product` objects with non-null, equal IDs: **equal** under this policy.
- Hash code **does not change** when Hibernate assigns the ID.
- Does not use `name`, since names are not necessarily unique and can be edited.

### Limitations of the `instanceof` Check

If `Product` has real entity subclasses and they are allowed to have overlapping IDs in different identity spaces, `instanceof Product` may be too broad. In an inheritance hierarchy, the equality choice must match:

- How Hibernate maps inheritance.
- Whether IDs are shared across subtypes.
- Whether Java proxies subclass entities.
- Whether the domain accepts different child entity types as sharing the same identity.

The pattern above is a pragmatic choice for a **concrete entity class without complex inheritance**, not an absolute formula for all entity models.

### Why Use the ID Getter?

The example uses `getId()` instead of directly reading `that.id`. On a Hibernate proxy, the identifier may be managed through the proxy initializer; direct field access does not always reflect the same semantics as the getter.

That **does not guarantee** the ID getter will never trigger SQL in every version/configuration, especially if the proxy gets initialized during `equals()` or under specific JPA compliance settings. You must understand how your provider handles proxies in your specific application.

## 9. Hibernate Proxies and Entity Type Checks

A lazy association may be a proxy:

```java
Product reference =
    entityManager.getReference(Product.class, 42L);
```

Under subclass-based proxying, the runtime type of `reference` can differ from the original Java class:

```java
reference.getClass() == Product.class // May be false.
```

Therefore, an implementation like:

```java
if (getClass() != other.getClass()) {
    return false;
}
```

can wrongly compare a **Product proxy** with a **Product instance**.

Conversely, using only `instanceof` on a root entity with multiple subtypes can mix business types that ought to be distinguished.

### A Hibernate-Specific Helper to Obtain the Entity Class Across Proxies

If you want to compare by the **actual entity type** in Hibernate, you can use the `HibernateProxy` contract:

```java
import org.hibernate.proxy.HibernateProxy;

public final class EntityTypes {
    private EntityTypes() {
    }

    public static Class<?> persistentClass(Object entity) {
        if (entity instanceof HibernateProxy proxy) {
            return proxy.getHibernateLazyInitializer()
                .getPersistentClass();
        }
        return entity.getClass();
    }
}
```

In the standard proxy case, the helper above retrieves the entity class represented by the proxy rather than the runtime subclass. APIs/details may vary by version and bytecode enhancement; the code depends on Hibernate and is no longer pure portable Jakarta Persistence.

Do not blindly replace it with `Hibernate.getClass(proxy)` without reading the Javadoc of the version in use: some class-inspection APIs may need to **initialize the proxy** and have SQL side effects. If avoiding lazy initialization is a requirement, you must verify the exact contract.

### Pattern Based on Generated ID and Persistent Class

For an **entity without cross-subtype equality semantics**:

```java
import org.hibernate.proxy.HibernateProxy;

@Entity
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    private static Class<?> entityClass(Object object) {
        return object instanceof HibernateProxy proxy
            ? proxy.getHibernateLazyInitializer()
                   .getPersistentClass()
            : object.getClass();
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (other == null
                || entityClass(this) != entityClass(other)) {
            return false;
        }

        Product that = (Product) other;

        return getId() != null
            && getId().equals(that.getId());
    }

    @Override
    public int hashCode() {
        return entityClass(this).hashCode();
    }
}
```

Key ideas:

- Entity type is determined consistently for real objects and standard Hibernate proxies.
- IDs are compared only when non-null.
- `hashCode()` is stable per persistent class and independent of the ID.

**Technical note:** proxies can intercept `equals()` calls, and initialization behavior also depends on how bytecode/proxies are generated. This example is an application-level equality strategy, not a promise that "calling equals on a proxy never runs a query." A complex inheritance hierarchy needs its own policy.

### Relationship With `getReference()` and `find()`

When a Session already holds a managed entity, Hibernate can reuse the same reference identity across lookups for the same ID. When comparing across Sessions, one side may be an uninitialized proxy and the other a loaded entity.

Therefore, if the business truly requires equality across Sessions, include proxies in your test model rather than only testing with two `new` objects.

## 10. Immutable Business Keys: When Are They Better Than IDs?

Sometimes an entity has a natural key that exists as soon as the object is created and is never allowed to change during its lifecycle.

For example, `Country` with a normalized two-letter ISO code:

```java
import jakarta.persistence.*;
import java.util.Locale;
import java.util.Objects;

@Entity
@Table(
    name = "countries",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_country_iso",
        columnNames = "iso_code"
    )
)
public class Country {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(
        name = "iso_code",
        nullable = false,
        updatable = false,
        length = 2
    )
    private String isoCode;

    @Column(nullable = false)
    private String displayName;

    protected Country() {
    }

    public Country(String isoCode, String displayName) {
        if (isoCode == null || !isoCode.matches("[A-Za-z]{2}")) {
            throw new IllegalArgumentException("Invalid ISO code");
        }
        this.isoCode = isoCode.toUpperCase(Locale.ROOT);
        this.displayName = Objects.requireNonNull(displayName);
    }

    public String getIsoCode() {
        return isoCode;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Country that)) {
            return false;
        }
        return Objects.equals(
            getIsoCode(), that.getIsoCode()
        );
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(getIsoCode());
    }
}
```

In this example, `isoCode`:

1. Is assigned immediately upon entity creation.
2. Is normalized according to a consistent rule.
3. Has no public setter.
4. Has a unique constraint in the database.
5. Does not depend on an auto-generated ID.
6. Carries durable business meaning, unlike `displayName`.

As a result, `hashCode()` never needs to change after `persist()`.

### "No Setter" Is Not Enough to Prove Immutability

`@Column(updatable = false)` can make Hibernate omit the column from SQL `UPDATE` in normal ORM write paths, but it **does not prevent Java code/reflection from modifying the field**, does not prevent direct SQL from changing the value, and does not guarantee uniqueness if the actual schema lacks a constraint.

To use a business key for equality, you must protect immutability across **the domain layer, mapping, and actual schema**. If a business key can be changed by migrations, operational procedures must understand the impact on caches and objects currently residing in hash collections.

### When a Business Key Can Change

Login email is a classic example:

```java
private String email;
```

Even if email is unique at a given moment, a user may change their email, and the old address might later be assigned to someone else. When email is used in `hashCode`, changing it causes `HashSet` and `HashMap` to suffer the same bug as generated IDs.

Therefore, **unique does not mean immutable**. To use email as identity, the domain must genuinely commit that email will never change, or else rely on another durable identifier.

## 11. Composite Business Keys

A business key sometimes must be a **combination of fields**, where no single field is unique on its own.

For example, a product code from an external system is only unique per supplier:

```text
supplierCode = "SUP-01"
externalSku  = "A-100"
```

The pair `(supplierCode, externalSku)` together identifies the product.

Illustrative entity:

```java
@Entity
@Table(
    name = "supplier_products",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_supplier_product",
        columnNames = {"supplier_code", "external_sku"}
    )
)
public class SupplierProduct {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "supplier_code", nullable = false, updatable = false)
    private String supplierCode;

    @Column(name = "external_sku", nullable = false, updatable = false)
    private String externalSku;

    protected SupplierProduct() {
    }

    public SupplierProduct(String supplierCode, String externalSku) {
        this.supplierCode = java.util.Objects.requireNonNull(supplierCode);
        this.externalSku = java.util.Objects.requireNonNull(externalSku);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof SupplierProduct that)) {
            return false;
        }
        return java.util.Objects.equals(
                supplierCode, that.supplierCode)
            && java.util.Objects.equals(
                externalSku, that.externalSku);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(supplierCode, externalSku);
    }
}
```

This pair of attributes is suitable only when:

- Both are supplied before the object enters a hash collection.
- Neither changes over the entity's lifecycle.
- There is a properly scoped unique constraint.
- Whitespace, casing, Unicode, or symbols are normalized if required by the system.
- Two different entity types are not ambiguously compared.

If `supplierCode` were a `@ManyToOne` entity instead of a string, you should not mechanically put the entire `Supplier` entity into `equals`. Instead, choose an immutable code or a value object containing a stable identifier, avoiding triggering lazy loading.

### Multi-Tenancy and Business Keys

An `externalSku` may be unique within **one tenant**, not system-wide. When defining equality across tenants, include the tenant in the business key:

```text
(tenantId, supplierCode, externalSku)
```

If two objects in different tenants share the same `supplierCode` and `externalSku` but `equals` ignores the tenant, they could be treated as a single entity.

Hence, "unique" must always be understood together with its **scope**, not just by field name.

## 12. How Does `@NaturalId` Relate to `equals`/`hashCode`?

Hibernate has a dedicated `@NaturalId` annotation to describe natural identifiers:

```java
import org.hibernate.annotations.NaturalId;

@NaturalId(mutable = false)
@Column(nullable = false, unique = true, updatable = false)
private String isoCode;
```

Natural IDs help Hibernate understand certain lookups and can integrate with natural-id caching when configured. However:

- **`@NaturalId` does not automatically generate `equals()` or `hashCode()`.**
- It **does not require** the application to use that field for Java equality.
- `mutable = false` expresses immutability intent in the mapping; it does not replace full constraints or domain rules.
- With a mutable natural ID (`mutable = true`), using it in `hashCode` is dangerous if the entity resides in a hash collection before being modified.

Example natural-ID lookup in the Hibernate API:

```java
Country country = session.bySimpleNaturalId(Country.class)
    .load("VN");
```

This is a way to look up an entity by natural ID, **distinct** from defining Java object equality.

### Can a Mutable `@NaturalId` Be Used for Equality?

Exercise great caution. If a field is allowed to change, the entity remains the same business entity even when the natural code changes. Equality based on the new value can differ between two points in time and break `Set`/`Map`.

In most cases with a mutable natural ID, an unchanging technical key or another immutable business identity is better suited to represent long-term identity.

## 13. Assigned IDs and Application-Generated UUIDs

If the ID is assigned **before the entity can enter any collection**, using the ID in `equals/hashCode` is simpler.

Example UUID generated in the constructor:

```java
import java.util.UUID;
import jakarta.persistence.*;

@Entity
public class AuditEvent {

    @Id
    private UUID id;

    @Column(nullable = false)
    private String eventType;

    protected AuditEvent() {
    }

    public AuditEvent(String eventType) {
        this.id = UUID.randomUUID();
        this.eventType = eventType;
    }

    public UUID getId() {
        return id;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof AuditEvent that)) {
            return false;
        }
        return id != null && id.equals(that.getId());
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(id);
    }
}
```

The ID here is an **assigned UUID**, issued in the application constructor. Thus a valid new object has an ID as soon as it is created and an ID-based hash can be stable.

However, remember:

- JPA still requires a no-arg constructor; objects hydrated from the database by Hibernate receive their ID through the persistence mechanism.
- Code must not change `id` after object creation.
- Some test/deserialization flows might construct invalid objects with a null ID; clear handling rules are needed.
- If the application switches to `@GeneratedValue(strategy = UUID)` where the ID is **not available until `persist` is called**, an ID-based hash risks changing again.

**It is not "UUID" itself that makes a hash stable; what matters is **when the ID is assigned** and whether it stays immutable afterward.**

### Partner-Assigned IDs

If the key is an `externalId` issued by an external system, make sure:

- It does not collide within the expected data scope.
- It is not reused by the partner after a record is deleted.
- It does not change when the partner edits a display code.
- It is normalized consistently before being used in `equals`.

A code that looks like an ID yet changes over time is not stable enough for hashing.

## 14. Composite Keys: `@EmbeddedId` and `equals`/`hashCode`

For an entity with a **composite primary key**, equality design usually splits into two concerns:

1. **The key class** (`@Embeddable`) must have `equals()/hashCode()` consistent with the key components.
2. **The entity** may use that key for equality, provided the key represents a stable identity and is assigned at the right time.

Example of an enrollment row with a key composed of `studentId` and `courseId`:

```java
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class EnrollmentId implements Serializable {

    private Long studentId;
    private Long courseId;

    protected EnrollmentId() {
    }

    public EnrollmentId(Long studentId, Long courseId) {
        this.studentId = Objects.requireNonNull(studentId);
        this.courseId = Objects.requireNonNull(courseId);
    }

    public Long getStudentId() {
        return studentId;
    }

    public Long getCourseId() {
        return courseId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof EnrollmentId that)) {
            return false;
        }
        return Objects.equals(studentId, that.studentId)
            && Objects.equals(courseId, that.courseId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(studentId, courseId);
    }
}
```

Entity:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "enrollments")
public class Enrollment {

    @EmbeddedId
    private EnrollmentId id;

    @Column(nullable = false)
    private String status;

    protected Enrollment() {
    }

    public Enrollment(EnrollmentId id, String status) {
        this.id = id;
        this.status = status;
    }

    public EnrollmentId getId() {
        return id;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Enrollment that)) {
            return false;
        }
        return id != null && id.equals(that.getId());
    }

    @Override
    public int hashCode() {
        return id == null ? 0 : id.hashCode();
    }
}
```

In this example, `EnrollmentId` is created with both components **before** the entity enters any collection and is not allowed to change in the domain. When that condition holds, hashing by the composite ID is appropriate.

If part of the key can be filled in late (`studentId` initially null and assigned later), the entity's `hashCode` can change. In that situation, redesign when the key is assigned or use a stable hash strategy as with generated IDs.

### What About `@IdClass`?

With `@IdClass`, the key class must also implement `equals()/hashCode()` properly over the key components. The entity itself may still need its own equality policy if the application uses it in collections. Do not rely on `@IdClass` for Hibernate to "automatically fix" the entity's `equals` method.

### Avoid Using Entity Objects as Key Components When Unnecessary

Durable composite keys are usually easier to handle when they contain scalar IDs or stable value objects. Putting an entire lazy association into key equality can complicate comparisons and trigger queries.

If a mapping uses `@MapsId`, understand when the ID components become populated and avoid placing the entity in hash collections before the key is stable.

## 15. Do Not Include Collections and Lazy Associations in Equality

Suppose:

```java
@Entity
public class Order {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    private String status;
}
```

An implementation comparing all fields:

```java
return Objects.equals(id, that.id)
    && Objects.equals(customer, that.customer)
    && Objects.equals(lines, that.lines)
    && Objects.equals(status, that.status);
```

has several problems:

- `status` changes during the order lifecycle without making the order a different entity.
- `customer` may be a proxy; calling `equals` on it can trigger lazy initialization.
- `lines` is a mutable collection; adding/removing a line changes equality/hash.
- `OrderLine` may reference back to `Order`, causing recursion when comparing the whole graph.
- Two objects representing the same Order ID may hold different line states in two Sessions, causing `equals` to return false.
- Merely to compare two Orders, the program may emit numerous SQL queries or throw `LazyInitializationException` once the Session is closed.

**Principle:** in an entity, associations and mutable state attributes generally **do not belong to identity** and should not be included in `equals()/hashCode()`.

### Intentional Exceptions

A business key may include the **immutable code of a related entity** — for example `(issuerCode, documentNumber)`. In that case, represent the key with an appropriate scalar/value object rather than comparing the entire `Issuer` entity and invoking `issuer.getDocuments()`.

If the domain genuinely defines identity through an association, ensure obtaining the key component does not cause unintended lazy access and has immutable semantics. This is a serious modeling decision, not something to infer automatically from `@ManyToOne`.

## 16. Avoid Putting Mutable Attributes and Hibernate-Managed Fields in `hashCode`

The following fields should generally not be used:

### 16.1. `@Version`

```java
@Version
private long version;
```

The version value can increment on every update. If the hash depends on version, an entity sitting in a `HashSet` can become unfindable after flush.

In addition, two instances with the same entity ID can hold different versions because they were loaded at different times; that does not make them two different entities.

### 16.2. Timestamps

```java
private Instant createdAt;
private Instant updatedAt;
```

`createdAt` may be populated in a callback or by the database on insert. `updatedAt` can change on every update. Neither determines identity by default, and they are usually not unique.

### 16.3. Soft Status / Soft Delete

```java
private boolean deleted;
private boolean active;
```

An entity keeps the same identity even when deactivated or soft-deleted. If equality changes with `deleted`, the same row can be treated as a different object when its state changes.

### 16.4. Name, Description, Price, Quantity

These fields belong to entity **state**; they can change without changing identity. Do not include them just because the IDE has a "Generate equals/hashCode from all fields" button.

### 16.5. Decimal Types With Specific Semantics

If a business key genuinely contains a `BigDecimal`, keep in mind that `BigDecimal.equals` considers scale:

```java
new BigDecimal("2.0").equals(new BigDecimal("2.00")) // false
```

A business key needing numeric comparison may require scale normalization and a stable representation. However, **do not simply substitute `compareTo` in `equals` while forgetting to design a matching hash**, because whenever `equals` considers two values equal, `hashCode` must match.

For business keys containing strings, Unicode normalization/collation, casing, and whitespace rules are equally important.

## 17. Lombok on Entities: Convenient, Yet Easy to Generate Wrong Semantics

Lombok reduces Java boilerplate, but certain annotations can generate undesirable equality for entities.

Example:

```java
@Data
@Entity
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @OneToMany(mappedBy = "customer")
    private Set<Order> orders;
}
```

`@Data` typically generates `equals()`, `hashCode()`, and `toString()` from fields according to Lombok rules. Fields such as a late-generated `id`, mutable `name`, and lazy `orders` make the default implementation ill-suited for entities.

Potential consequences include:

- Two transient entities with null IDs are unexpectedly treated as equal.
- State changes alter the hash.
- `equals` or `toString` traverses lazy collections.
- Bidirectional `Customer ↔ Order` relationships can cause recursion.
- Unintended queries appear during logging or JSON serialization.

### Using Lombok Intentionally

You can use only:

```java
@Getter
@Setter
@Entity
public class Customer {
    // ...
}
```

and define `equals/hashCode` manually according to identity. If using `@EqualsAndHashCode(onlyExplicitlyIncluded = true)`, understand that including a generated ID **does not automatically solve** null IDs or hashes changing after persist.

Example:

```java
@EqualsAndHashCode(onlyExplicitlyIncluded = true)
public class Customer {

    @EqualsAndHashCode.Include
    private Long id;
}
```

Code like this can produce unintended semantics for two transient entities both having null IDs. "Including only ID" **is not equivalent to** the safe pattern "ID must be non-null and hash must be stable."

For entities with multiple relationships, writing equality explicitly is usually easier to control and explain than relying on code-generation configuration.

## 18. Interaction With Hibernate `Set`, `List`, and `Map`

Java collections have different requirements:

| Collection | Depends on element `equals`/`hashCode`? | Notes |
|---|---|---|
| `HashSet` | Yes | Hash must remain stable while the element is in the set |
| `HashMap<Entity, V>` | Yes, for entity keys | Changing a key's hash breaks lookup |
| `TreeSet` | Depends on comparator/`Comparable` | Comparator must be consistent and stable; mutating sort keys also breaks it |
| `ArrayList` | `contains`/`remove(Object)` use `equals` | Does not use hash for bucketing, but broken equality still causes wrong behavior |
| Hibernate persistent `Set` | May depend on equality in collection management and Java operations | Generated/null IDs can affect the set before persisting |
| Hibernate persistent `List` | May use `equals` in Java operations; DB ordering is a separate concern | Does not automatically handle ownership/cascade/lifecycle |

### Example: Two New Children in a `HashSet`

```java
OrderLine a = new OrderLine("SKU-01", 1);
OrderLine b = new OrderLine("SKU-02", 2);

Set<OrderLine> lines = new HashSet<>();
lines.add(a);
lines.add(b);
```

If `OrderLine.equals` only compares `id` and both null IDs are treated as equal, the set may end up with **only one element** before Hibernate even persists. This can cause business data loss before any SQL runs.

### When Should You Use a `List`?

If children do not yet have an assigned identity and business rules need to hold multiple new elements, a `List` usually depends less on element hashes than a `HashSet`. However, `List` does not fix everything:

- `remove(Object)` still calls `equals`.
- Duplicates can occur if the domain does not guard against them.
- Database ordering requires appropriate mapping/column/order configuration.
- Both sides of a bidirectional relationship still need synchronization.

Choose the collection based on **domain semantics**, not merely to avoid fixing `equals`.

### Using IDs or Immutable Keys in `Map`

Instead of:

```java
Map<Customer, DiscountRule> rules;
```

you can use:

```java
Map<Long, DiscountRule> rulesByCustomerId;
```

once every Customer has a stable ID. In a multi-tenant application, the key may need to be a composite `(tenantId, customerId)` so data is not mixed.

When working with new entities that do not have IDs yet, use a well-defined immutable business key or keep a temporary list structure until persistence completes.

## 19. Entities, Value Objects, and DTOs Have Different Equality

Entities differ from value objects:

- **Entity:** identity persists across state changes.
- **Value object:** generally considered equal when all **meaningful values** are equal; ideally immutable.
- **DTO/projection:** mainly carries data; can use value equality when appropriate for the use case.

Value object example:

```java
import java.math.BigDecimal;

public record Money(BigDecimal amount, String currency) {
}
```

A Java record automatically generates `equals/hashCode` from its components. For immutable value objects, that is usually the natural semantics.

Whereas an entity:

```java
@Entity
public class Invoice {
    @Id
    private Long id;

    private BigDecimal total;

    private String status;
}
```

should not treat two Invoices as equal merely because `total` and `status` match. Two different invoices can share the same amount and status, while one invoice can change its total/status and remain the same invoice.

### Do Not Use `record` as a Traditional JPA Entity

Java records have final fields and an immutable class structure by design, which does not fully satisfy traditional JPA entity requirements such as suitable constructors, proxying, and persistence enhancement. Records are generally better suited for **DTOs or value objects**. When using a Hibernate version that supports records in specialized scenarios, consult the API/configuration docs; do not assume records are a drop-in replacement for every entity.

## 20. Equality, `merge`, and Detached Objects

One scenario where applications want to override `equals` is the `merge` operation:

```java
Customer detached = ...; // Object from a closed Session.

Customer managed = entityManager.merge(detached);
```

The `merge` contract returns a **managed instance**; the object passed in does not automatically become managed due to this call.

Therefore:

```java
System.out.println(detached == managed); // May be false.
```

If both represent the same entity ID, business logic may want:

```java
System.out.println(detached.equals(managed)); // true under ID policy.
```

However, also understand:

- `equals` does not automatically synchronize the detached entity with the managed entity.
- Two objects having the same ID does not mean their field states are identical.
- `merge` may overwrite certain managed state from the detached state per JPA semantics and mapping.
- `equals` does not replace optimistic locking with `@Version`.
- After a rollback, an assigned ID may still remain on the object, even though the insert/update did not commit.

**Equality answers "are these considered the same identity?", not "is the data the latest, persisted, or committed?"**

## 21. Database Existence Differs From Entity Equality

Suppose:

```java
Product oldProduct = em.find(Product.class, 42L);
em.remove(oldProduct);
```

In Java, `oldProduct.getId()` may still be `42`. If another instance also carries ID 42, an ID-based `equals` policy may treat both objects as equal.

That **does not prove** row 42 still exists or has not been deleted. `equals` is not an existence check. Nor should you query the database inside `equals` to "verify" identity; doing so gives comparisons side effects, couples them to transactions, and makes them very difficult to use in collections.

When you need to check persistence state in the **current EntityManager**:

```java
boolean managedHere = em.contains(product);
```

`contains` tells you whether the instance is managed by this context, not whether a transaction has committed.

When you need to check whether a row exists or is valid in the business domain, query/check via a service within a suitable transaction and authorization check.

## 22. Entity Inheritance and Identity Scope

A single ID may not distinguish two entities of different types:

```text
Customer(id = 10)
Supplier(id = 10)
```

They share the number `10`, but they are two separate entity types and should not be equal.

That is why ID-based policies usually include the **entity type**, at least at the level corresponding to the persistent class.

### Entity Inheritance Can Complicate Rules

Suppose:

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment {
    @Id
    private Long id;
}

@Entity
public class CardPayment extends Payment {}

@Entity
public class BankTransfer extends Payment {}
```

In a JPA hierarchy with shared identity, two subtypes can share the same root table and ID range. If you want equality based on the **root hierarchy's persistent identity**, the policy must consistently handle root type + ID.

However, if a `Payment` root proxy is created before the concrete subtype is fully known, comparing strictly by **concrete runtime class** may not express expectations in every situation. Conversely, using a broad `instanceof Payment` may merge two objects considered distinct identities in a different design.

Therefore, for entity inheritance:

1. Decide whether identity is shared at the **root hierarchy** or subtypes must be distinguished.
2. Ensure `equals` is **symmetric** across root/proxy/subtypes.
3. Ensure all subtypes follow the **same `hashCode` rule** when equality can treat them as equal.
4. Avoid overriding `equals` differently on root and subclasses without designing a shared contract.

There is no "always `getClass()`" or "always `instanceof`" formula for every hierarchy. The identity scope must be determined from the mapping and domain.

## 23. Separating Identity From Presentation Data and State

An entity design might contain:

```java
@Id
@GeneratedValue
private Long id;

@Column(nullable = false)
private String displayName;

private boolean active;

@Version
private long version;

@ManyToOne(fetch = FetchType.LAZY)
private Department department;
```

If all four factors besides `id` can change, defining equality by ID (when non-null) usually reflects accurately that the entity remains the **same user/unit** after updates.

If an immutable business key is used, that key can stand in for the ID in equality, while presentation/state fields should still be excluded from comparison.

### Do Not Use Timestamps or Surrogate IDs as "Ordering" for Domain Comparisons

An auto-incrementing ID is not proof of commit order; a timestamp is not proof of uniqueness. `equals` should be based on identity, not on identity-like values that easily collide or lack stability.

### Soft Delete and Business Key Reuse

If a business key can be **reused after an entity is soft-deleted**, two objects from two eras can share the same key yet represent two different records.

For instance, customer code `C-001` is deactivated, and later the system creates a new Customer also having code `C-001`. If equality checks only the code, the two entities will be considered equal even though the domain may require otherwise.

When choosing a business key for equality, examine the **reuse policy** and uniqueness over time, not just uniqueness at the current instant.

## 24. Do Not Put Database Queries Into `equals`/`hashCode`

An implementation might try to compare entities by calling the database each time:

```java
@Override
public boolean equals(Object other) {
    // Do not do this:
    // return repository.findById(id).equals(...);
    return false;
}
```

This is an anti-pattern because:

- `equals` can be called very frequently by Java collections.
- Comparisons can happen outside a transaction.
- Throwing exceptions/doing I/O while computing hash or equals makes collections behave unpredictably.
- Repeated `equals` calls could observe different database states, causing consistency issues.
- The entity and repository become circularly coupled and hard to test.

Equality should rely on **identity values already available on the object** or supported proxy identifier metadata, without issuing new business queries.

If you need to answer "do two records refer to the same customer based on current data?", that is a **business query/service operation**, not something to hide inside `equals`.

## 25. Deciding by Practical Scenario

| Scenario | Approach to Consider | Why |
|---|---|---|
| Entity used only inside one persistence context, no cross-Session comparison needed | Can keep default `Object.equals/hashCode` | Simple, no dependency on generated ID |
| Generated `Long` ID, need to compare detached and managed of the same row | `equals` by non-null ID + entity type; stable `hashCode` | Avoids null IDs and changing hashes |
| Immutable, unique, non-null business key available from constructor | Use the business key in both `equals`/`hashCode` | Has identity before persist and a stable hash |
| Assigned UUID generated in constructor and never changed | Can use UUID for both | ID exists early and is stable |
| UUID generated by Hibernate after object creation | Treat like a generated ID | UUID-based hash can change at `persist` |
| Fully assigned, immutable composite ID | Key class implements equality; entity may use composite ID | Identity consists of multiple stable components |
| Editable email or name | Do not use for hash/equality | Mutable and potentially reusable |
| Entity with many lazy associations | Do not include associations/collections in equality | Avoids N+1, recursion, lazy initialization |
| Complex entity inheritance/proxy model | Design holistically per hierarchy's identity scope | Avoids violating symmetry/transitivity |
| Multi-tenant or multi-database data | Include tenant/source in identity scope | IDs can collide across regions |

### Decision Process

**Step 1 — Define what "same entity" means.**  
Do two instances from two Sessions with the same ID need to be considered equal? If not, keeping reference identity may be enough.

**Step 2 — Look for an immutable identity available at creation.**  
Is there a unique natural key that never changes over the lifecycle? If so, it is a good candidate. Otherwise, consider the generated ID.

**Step 3 — Determine when the ID gets its value.**  
If Hibernate generates the ID after the object already exists, do not hash directly on the ID unless collection usage is strictly controlled and guaranteed by the application.

**Step 4 — Identify entity type and tenant scope.**  
Distinguish tables/hierarchies/tenants whose keys might overlap.

**Step 5 — Exclude all mutable/lazy non-identity fields from equality.**  
Avoid collections, version, timestamps, status, labels, and associations that only carry reference data.

**Step 6 — Design `equals` and `hashCode` together.**  
If `equals` treats two instances as equal by ID, their `hashCode` must match. If the ID is generated late, `hashCode` must stay stable before and after persist.

**Step 7 — Account for proxy and detached behavior.**  
Do not assume `getClass()` on a proxy equals the entity class; nor use an overly broad `instanceof` in a hierarchy with distinct semantics.

**Step 8 — Maintain the contract long-term.**  
When choosing a business key, enforce immutability, uniqueness, normalization, and proper migration handling.

## 26. Broken Examples and How to Fix Them

### Mistake 1: Two Transient Entities Equal Because of Null ID

```java
@Override
public boolean equals(Object o) {
    return o instanceof User that
        && Objects.equals(id, that.id);
}
```

**Fix:** require `id != null`, or use an immutable business key if one exists.

### Mistake 2: Hashing by a Newly Generated ID

```java
@Override
public int hashCode() {
    return Objects.hash(id);
}
```

**Fix:** for late-assigned generated IDs, use a stable hash per entity type or another truly immutable strategy.

### Mistake 3: Hashing by a Mutable Email

```java
@Override
public int hashCode() {
    return email.toLowerCase().hashCode();
}
```

**Fix:** if email is mutable, do not use it as identity in the hash; find a technical key or another unchanging business key. Normalization does not solve mutability.

### Mistake 4: Comparing the Whole Object Graph

```java
return Objects.equals(orders, that.orders)
    && Objects.equals(profile, that.profile);
```

**Fix:** do not use lazy collections/associations as identity, barring a very special, fully controlled domain design.

### Mistake 5: Using `getClass` on a Proxy Subclass

```java
if (getClass() != other.getClass()) {
    return false;
}
```

**Fix:** determine the persistent entity type consistently with the Hibernate proxy and inheritance mechanism in use, or choose an appropriate `instanceof` pattern for a concrete class without complex inheritance.

### Mistake 6: Using Lombok `@EqualsAndHashCode` Including Only a Late-Generated ID

Auto-generating code does not eliminate the requirements for distinct null IDs and a stable hash.

**Fix:** write entity equality logic deliberately; if using Lombok, inspect the generated methods and their contract rather than assuming a field-selection annotation suffices.

### Mistake 7: Using `@Version` in `hashCode`

```java
return Objects.hash(id, version);
```

**Fix:** version represents concurrency state, not identity. Never include version in equality/hash.

## 27. Cases to Include in Design Tests

When verifying an equality choice in a module, key scenarios include:

1. Two different new entity instances, both with null ID.
2. An entity compared to itself.
3. An entity added to a `HashSet` before `persist`, after which the ID is generated.
4. Two entities with the same ID retrieved from **two different Sessions**.
5. A managed entity and a detached entity with the same ID.
6. A proxy from `getReference` and an entity with loaded data.
7. An entity with a business key normalized by the same rule in the constructor and when loaded from the DB.
8. An entity whose name, status, version, or associations change while preserving identity.
9. Two entities of different types with the same ID value.
10. Two entities belonging to different tenants with the same ID, if tenant is part of the identity scope.
11. Two subtypes in a hierarchy according to the chosen equality policy.
12. A composite key assigned before the entity enters a collection and unchanged afterward.

Some pure-Java checks can illustrate the contract:

```java
Product first = new Product("A");
Product second = new Product("B");

assert !first.equals(second);
assert first.equals(first);

Set<Product> set = new HashSet<>();
set.add(first);

// After persist generates the ID, we must expect:
assert set.contains(first);
```

This example illustrates the condition to guarantee; in a real environment you need an appropriate transaction, mapping, and database to perform the `persist` part. For proxies, have an integration test running on the Hibernate version your application uses, because a test with two `new` objects cannot verify lazy/proxy behavior.

## 28. Summary

- **Java reference identity**, **persistence identity**, and **business identity** are three concepts that may overlap but are not synonymous.
- Hibernate normally maintains a single managed instance for the same identity within **one persistence context**, but two Sessions can create two different objects for the same row.
- **Not every entity needs to override `equals()/hashCode()`**. Only do so when the use case requires comparing instances by an identity beyond Java reference.
- If using a **generated ID**, treat two different entity instances as equal only when the ID is **non-null** and matches entity type/scope.
- When a generated ID can transition from null to non-null after the object already exists, **do not use the changing ID as `hashCode`** if the object may sit in a `HashSet`/`HashMap`.
- A stable hash code per entity type is a pragmatic solution for late-generated IDs, with a trade-off in hash distribution.
- **Immutable, unique, non-null business keys available early** are good candidates for equality; however, unique does not mean immutable.
- For **composite IDs**, the key class must implement equality properly, and key components must be stable; assignment timing still matters.
- **Do not use mutable fields, collections, lazy associations, `@Version`, or timestamps** to define entity identity out of habit.
- Hibernate proxies and entity inheritance make type checking subtle: both `getClass()` and `instanceof` have limitations depending on the mapping.
- Default Lombok `@Data` or `@EqualsAndHashCode` does not understand domain identity; generated code must be chosen and controlled intentionally.
- Equality is a **Java object comparison rule**, not a check for whether a row still exists, is committed, or holds the latest state in the database.

**Key takeaway:** choosing attributes for a Hibernate entity's `equals()` and `hashCode()` is a decision about **persistent identity**, not a decision about "how many fields to include." A sound policy must align with the domain, remain immune to unexpected changes across the persistence lifecycle, respect Java's collection contracts, and behave consistently whether the entity appears as managed, detached, or a proxy.
