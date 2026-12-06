# Designing `equals` and `hashCode` Around the Identity Lifecycle

In Java, `equals(Object)` determines whether two objects are considered equal; `hashCode()` helps `HashMap`, `HashSet`, and other hash-based structures locate elements efficiently. For a **JPA entity**, designing these two methods is harder than for ordinary Java classes because an entity's identifier may **not exist at object creation, be generated during persist/flush, and continue existing once the entity is detached**. Moreover, the same database row can appear as different Java objects or behind an ORM proxy.

The core question is not "how do I write `equals` in as few lines as possible?", but rather:

> As an entity moves from newly created, to persisted, to detached from a persistence context, and then reloaded, **what makes us conclude two objects represent the same entity**, and how does that conclusion affect hash-based collections?

This article uses Jakarta Persistence (JPA), referencing Hibernate when discussing proxy specifics. The `equals`/`hashCode` contract rules belong to Java; ID generation and proxy behavior also depend on JPA provider configuration.

## 1. Distinguishing Three Kinds of "Sameness"

Suppose two transactions read the same product with primary key `id = 42`:

```java
Product a = entityManager1.find(Product.class, 42L);
Product b = entityManager2.find(Product.class, 42L);

System.out.println(a == b);           // Typically false: two Java objects
System.out.println(a.getId());         // 42
System.out.println(b.getId());         // 42
```

There are three interpretations:

| Concept | How It Is Recognized | Meaning |
|---|---|---|
| **Reference identity** | `a == b` | Both variables point to the same Java object in memory. |
| **Persistence identity** | Same entity type, same primary key within the proper data scope | Both objects describe the same database row. |
| **Business/value equality** | Matching domain-meaningful attributes, such as an immutable country code | Both objects are treated as the same value under domain rules. |

JPA normally guarantees an **identity map within a single persistence context**: looking up the same entity by the same identifier usually returns the same managed instance. However, that **does not mean** separate persistence contexts, sessions, or loads will return the same Java object.

An entity may base `equals` on database ID, on an immutable business key, or simply retain default reference identity. **All three can be valid in different contexts**, provided the design stays consistent with how the entity is used.

## 2. Java's `equals` and `hashCode` Contract

### 2.1. Mandatory Rules

For objects `x`, `y`, `z` whose comparison fields are not modified during observation:

1. **Reflexive:** `x.equals(x)` must be `true`.
2. **Symmetric:** `x.equals(y)` and `y.equals(x)` return the same result.
3. **Transitive:** if `x.equals(y)` and `y.equals(z)`, then `x.equals(z)`.
4. **Consistent:** results do not change as long as the information determining equality does not change.
5. **With `null`:** `x.equals(null)` is `false`.
6. **Relation to hash:** if `x.equals(y)` is `true`, then **`x.hashCode() == y.hashCode()`**. The converse is not required: two unequal objects may share the same hash code.

For example, `HashSet` uses the hash code to pick a storage bucket and then uses `equals` to compare elements. Changing an element's hash **after adding it to a Set** can cause `contains`/`remove` to fail to find that element.

### 2.2. Why Do Entities Violate This So Easily in Practice?

Ordinary Java objects can have an ID at construction time. In JPA, the ID is often `null` when an entity is new:

```java
Product product = new Product("Notebook");
System.out.println(product.getId()); // null before JPA assigns an ID
```

Once the application calls `persist` and the JPA provider completes key generation, the ID becomes a value such as `42`. **Exact timing** depends on the generation strategy and provider: `IDENTITY` usually requires an `INSERT` to obtain the ID, `SEQUENCE` can allocate an ID prior to `INSERT`, and UUIDs may be assigned via another mechanism. Never assume an ID definitely appears immediately upon `persist()` or only upon commit.

If `hashCode` is computed directly from the ID, the object **changes its hash bucket mid-lifecycle**. This is a common design bug when entities are placed into collections before saving.

## 3. How Does the JPA Lifecycle Affect Equality?

| State / Situation | Entity and ID | Impact on `equals`/`hashCode` |
|---|---|---|
| **Transient/new** | Newly created with `new`; auto-generated ID usually missing (`null`) | Do not treat two entities both having `null` ID as equal. |
| **Managed before key generation completes** | Tracked by persistence context; ID may still be `null` depending on strategy | Hash must remain stable if the entity is already in a `HashSet`. |
| **Managed after ID is assigned** | Has an identifier known to JPA | Can compare database identity across instances. |
| **Detached** | No longer tracked by context; ID is usually retained | A detached object and a managed object may represent the same row. |
| **`merge`** | JPA returns a managed instance; the passed object stays detached | Two distinct Java objects may need to be treated as the same entity. |
| **Removed** | Entity marked for deletion; ID is not necessarily cleared from the object | ID-based equality may still return true, even though database existence changed. |
| **Proxy / lazy reference** | ORM uses a representative object, possibly a runtime-generated subclass | `getClass()` and attribute reads must account for proxy behavior. |

The lifecycle is illustrated by a typical flow:

```text
new Product()                 persist()               detach()/close()
    |                             |                         |
    v                             v                         v
TRANSIENT ---------------> MANAGED (may generate ID) -----> DETACHED
                                ^                              |
                                |                         merge() returns
                                +------------------------- managed instance

getReference()/lazy relationships may use a proxy to represent the entity
```

State transitions **do not guarantee preserving the same Java object** across multiple persistence contexts. Hence, if business logic needs to compare instances from different sessions, keeping default `Object.equals` may fall short.

## 4. Two Common Bugs with Auto-Generated IDs

### 4.1. First Bug: Two New Entities Both Have `null` IDs

A frequently seen snippet:

```java
@Override
public boolean equals(Object other) {
    if (!(other instanceof Product p)) {
        return false;
    }
    return Objects.equals(this.id, p.id);
}
```

Suppose two products have not been saved yet:

```java
Product first = new Product("A");
Product second = new Product("B");

// first.id == null and second.id == null
System.out.println(first.equals(second)); // true: unintended result
```

`Objects.equals(null, null)` returns `true`. Yet two separately created new entities **have no basis to be considered the same single record**. For primary-key-based equality, the rule generally needed is:

- Same Java reference means equal.
- Two different references are equal only if **both belong to the appropriate entity type and have non-null, equal IDs**.
- Two distinct entities with `id == null` are not equal.

### 4.2. Second Bug: Hash Changes When ID Is Assigned

A broken implementation when the ID is generated after entity creation:

```java
@Override
public int hashCode() {
    return Objects.hashCode(id);
}
```

Scenario:

```java
Product product = new Product("A");
Set<Product> products = new HashSet<>();

products.add(product);      // Hash based on id = null

entityManager.persist(product);
entityManager.flush();      // Illustrates the point when ID has been generated

System.out.println(products.contains(product));
// May be false if hash after ID generation differs from hash at add time.
```

`HashSet` does not automatically move elements to a new bucket when the fields used to compute the hash change. Even if `equals` handles IDs carefully, **a changing `hashCode` still breaks collections**.

Do not solve this by calling `remove` and re-adding after every persist: that creates fragile obligations, especially when an entity resides in multiple collections or maps.

## 5. Design Pattern for JPA-Generated IDs

A common strategy is to **compare IDs only after the ID is non-null**, while returning a **constant, ID-independent hash** that remains stable across the entity lifecycle.

### 5.1. Example for an Entity Outside a JPA Inheritance Hierarchy

```java
package com.example.shop.domain;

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

    private String name;

    protected Product() {
        // JPA requires a no-argument constructor.
    }

    public Product(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Product that)) {
            return false;
        }

        Long currentId = getId();
        return currentId != null && currentId.equals(that.getId());
    }

    @Override
    public int hashCode() {
        return Product.class.hashCode();
    }
}
```

Explanation of each decision:

- `this == other` preserves reflexivity, even when ID is still `null`.
- `instanceof Product` accepts proxy objects subclassing `Product` under Hibernate's common subclass proxy model.
- `currentId != null` prevents two different transient entities from being treated as equal.
- `getId()` expresses reading the key from the entity rather than accessing the opposing object's field directly; this matters when the other object is an uninitialized proxy.
- `Product.class.hashCode()` does not change when ID transitions from `null` to a generated value. Two distinct `Product` instances share a hash; **this is permitted** under Java's contract.

The pattern above **assumes `Product` does not have entity subclasses compared together**. In a JPA inheritance hierarchy, `instanceof` may be too broad; an entity-type discrimination policy must be decided before applying it.

When comparing a saved entity with an entity loaded from another persistence context, if both share the same valid ID then `equals` returns true. If both entities lack IDs and are different references, `equals` returns false.

### 5.2. Hash Stability Property

Suppose `product` is added to a Set while still transient:

```java
Product product = new Product("A");
Set<Product> products = new HashSet<>();

products.add(product);

int beforePersist = product.hashCode();

entityManager.persist(product);
entityManager.flush();

int afterPersist = product.hashCode();

System.out.println(beforePersist == afterPersist); // true
System.out.println(products.contains(product));    // true
```

In this example, the hash value is always the hash of the class literal `Product.class`, independent of `id` or `name`. This is **the reason for using a constant per-entity-type hash**, not a performance optimization: many `Product` objects share the same hash and require more `equals` checks.

**Trade-off:** for very large hash collections containing many elements of the same type, a constant hash can noticeably degrade performance due to collisions. When indexing tens or thousands of objects by key, it is usually better to use a `Map<Long, Product>` keyed by stable IDs or a dedicated data structure, rather than placing all entities into a `HashSet` with this pattern.

### 5.3. This Pattern Does Not Eliminate All Risks of Mutable Equality

A stable hash keeps elements from "getting lost in buckets" when the ID appears. However, **the entity's equality relationship still changes** from "no identifier yet, so unequal" to "same ID, so equal". Therefore, do not design business logic assuming Set membership automatically reconciles identity transitions among different objects.

For instance, avoid mixing detached, managed, and proxy objects representing the same row in one Set while expecting the Set to resolve all duplicates if IDs or entity types shift. When a stable key is needed for hash structures, prefer **immutable identifier values** over entity objects themselves.

## 6. Choosing an Immutable Business Key (Natural Key)

### 6.1. When Is a Natural Key Appropriate?

Sometimes an entity has a domain attribute that is **truly unique and immutable from creation to deletion**, such as an ISO country code in a well-defined scope or an immutable catalog code assigned at construction. In that case, `equals` and `hashCode` can be based on the business key without waiting for a database-generated ID.

A natural key should satisfy:

1. Has a value as soon as the object becomes a valid entity.
2. Never changes throughout the application lifecycle; no setter or mutation path exists.
3. Is unique within the exact entity identification scope (e.g., system-wide or per tenant).
4. Has clear normalization rules: casing, whitespace, diacritics, Unicode, etc.
5. Is enforced in the database via `UNIQUE` or a corresponding key constraint, not only checked in Java.

### 6.2. Example with an Immutable Country Code

```java
package com.example.catalog.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.Locale;
import java.util.Objects;

@Entity
@Table(name = "countries")
public class Country {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "iso_code", nullable = false,
            unique = true, updatable = false, length = 2)
    private String isoCode;

    protected Country() {
        // JPA instantiates and hydrates fields.
    }

    public Country(String isoCode) {
        this.isoCode = Objects.requireNonNull(isoCode)
                              .trim()
                              .toUpperCase(Locale.ROOT);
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
        return getIsoCode() != null
                && getIsoCode().equals(that.getIsoCode());
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(getIsoCode());
    }
}
```

A `Country("VN")` and a `Country("vn")` normalize to the same code, so they can be equal **even while transient**, whether database IDs are non-null or missing. This is valid **provided the business domain truly considers them the same country**.

Cautions:

- `updatable = false` is a JPA column-write directive; it is **not enough** to prevent application code from mutating the field via reflection, raw SQL outside JPA, or other paths. Maintain immutability at both the domain and schema layers.
- If a code can be renamed, reused, reassigned, or change meaning over time, it is **not a good equality key**.
- On an uninitialized proxy, accessing `getIsoCode()` may force the ORM to execute a `SELECT`; if the session is already closed, the operation can fail. Natural-key equality is not immune to lazy loading.
- If a code is unique **only per tenant**, comparing `isoCode` alone is wrong: two records in two different tenants can have the same code. Include a stable tenant identifier or use a key guaranteed unique within the application scope.

In Hibernate, `@NaturalId` can assist natural-ID mapping/lookup; this is a **Hibernate-specific feature**, not a prerequisite for Java `equals` to work. Adding `@NaturalId` also **does not replace** `equals`/`hashCode` rules or database constraints.

### 6.3. When Should You Avoid a Natural Key?

Fields generally **unsuitable** as natural keys if they can change:

- Email, phone number, username in systems allowing edits.
- Product name, order status, address, quantity.
- Price, last modified date, computed total.
- An association collection such as `Set<OrderLine>`, especially with lazy loading.

These values can change while the entity is already inside a `HashSet` or serving as a `HashMap` key, leading to the same unstable-hash bug as post-persist generated IDs.

## 7. Assigning a Stable ID at Object Creation

Another option is to **assign an immutable identifier upfront before the entity is used**, such as generating a UUID in the constructor and using it for equality and hashing. This is an **assigned identifier**, distinct from the provider supplying an ID after `persist`.

```java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.Objects;
import java.util.UUID;

@Entity
@Table(name = "shipments")
public class Shipment {

    @Id
    @Column(name = "id", nullable = false, updatable = false)
    private UUID id;

    protected Shipment() {
        // Constructor for JPA; ID will be loaded from DB.
    }

    public Shipment(String reference) {
        this.id = UUID.randomUUID();
        this.reference = Objects.requireNonNull(reference);
    }

    @Column(name = "reference", nullable = false)
    private String reference;

    public UUID getId() {
        return id;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Shipment that)) return false;

        UUID currentId = getId();
        return currentId != null && currentId.equals(that.getId());
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(getId());
    }
}
```

Here, the business constructor sets the ID **before the object ever appears in a collection**. Because the ID is never changed afterward, ID-based hashing can stay stable from transient through detached. The no-argument constructor exists solely for JPA instantiation and field hydration; never place an entity whose ID has not yet been hydrated into a collection.

Distinguish this from:

```java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
```

`@GeneratedValue(strategy = UUID)` delegates ID creation to the JPA provider; **it does not guarantee the ID exists right when the user constructor runs**. When using generated IDs, you still must account for the `null` phase prior to `persist` and `hashCode` stability.

Assigned identifiers carry responsibilities: ensuring uniqueness, never changing the ID, configuring columns/schemas suitably for UUID types, and handling rare collisions if applicable. Not every entity should choose UUIDs solely to simplify `equals`.

## 8. Proxies, `getClass()`, and Entity Inheritance

### 8.1. Why Can `getClass()` Cause Surprises?

Hibernate often uses proxies when traversing lazy relationships or calling `getReference`. A proxy can be a runtime-generated subclass:

```text
Product                      Product$HibernateProxy$...
   ^                                     |
   |-------------------------------------+
      proxy extends Product
```

In that case:

```java
managedProduct.getClass() == proxyProduct.getClass()
```

can be `false` even though both represent the same row. If `equals` insists on `getClass() == other.getClass()`, the two instances can be treated as unequal. Using `instanceof Product` is usually more compatible with proxies extending `Product`, yet it is only safe when the hierarchy's equality policy permits it.

Some Hibernate APIs can resolve the "persistent class" of a proxy. However, methods like `Hibernate.getClass(proxy)` may initialize the proxy in certain versions/contexts; if invoked solely to compute equality, that could trigger queries or fail outside a session. Never assume every class-inspection API is completely free.

### 8.2. Pitfalls with Inheritance

Suppose:

```java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class Payment {
    @Id
    private Long id;
}

@Entity
public class CardPayment extends Payment {
}

@Entity
public class CashPayment extends Payment {
}
```

If `Payment.equals` only checks `other instanceof Payment` and `id`, a `CardPayment(id=7)` and a `CashPayment(id=7)` could be considered equal even though they are **two different types/entities** if key allocation allows overlapping values. Even when IDs are system-wide unique, business semantics must still decide whether subtypes should compare equal across types.

When entity inheritance exists, clarify:

- Should equality distinguish **concrete persistent entity types** or treat the whole hierarchy as one type?
- Are IDs unique across the entire hierarchy, or only per table/subtype?
- Does an uninitialized proxy reflect the concrete type?
- Could a subclass override `equals` and break symmetry/transitivity of the base class?

A strategy based on **concrete persistent class + non-null ID** often fits when subtypes are distinct entity kinds. Yet resolving the concrete persistent class behind a proxy **is provider-dependent**, especially with polymorphic associations; do not blindly apply a generic `getClass()` or `instanceof` utility without defining the policy clearly.

If a project uses Hibernate directly and knows proxies are involved, you can inspect metadata via `HibernateProxy`:

```java
import org.hibernate.proxy.HibernateProxy;

static Class<?> persistentClass(Object object) {
    if (object instanceof HibernateProxy proxy) {
        return proxy.getHibernateLazyInitializer().getPersistentClass();
    }
    return object.getClass();
}
```

This is a **Hibernate-specific API example**, not part of standard Jakarta Persistence. In some polymorphic mappings, a proxy may be created for the declared association type before the concrete subtype is known, so the class value must be understood in context. If used, `equals` and `hashCode` must **share the exact same classification policy** and must not accidentally trigger lazy queries or asymmetry.

### 8.3. Avoid Reading Proxy Fields Directly in `equals`

On an uninitialized proxy, code like:

```java
return id != null && id.equals(((Product) other).id);
```

may read an unhydrated field on the proxy, causing equality to fail even when the proxy knows the row's ID. Calling the `getId()` getter is usually better because proxies/providers have dedicated paths to resolve identifiers. However, whether ID access avoids initialization still depends on the provider, mapping, and proxy compliance mode; do not rely on an assumption that SQL will never run.

**Do not add `final` to an entity class just to lock down `equals`/`hashCode`** when the application needs subclass proxies: in many ORM setups, `final` classes or `final` methods restrict proxy generation/interception.

## 9. `merge`, Detached, and Managed: Comparing Across Sessions

A typical example:

```java
// em1 and em2 are two separate EntityManagers.
// Product has a JPA-assigned ID and non-null ID equality.

Product detached;
EntityManager em1 = emf.createEntityManager();
try {
    detached = em1.find(Product.class, 42L);
} finally {
    em1.close(); // detached after context closes
}

EntityManager em2 = emf.createEntityManager();
try {
    em2.getTransaction().begin();
    Product managed = em2.merge(detached);

    System.out.println(detached == managed);      // May be false
    System.out.println(detached.equals(managed)); // true if same ID and type
    em2.getTransaction().commit();
} finally {
    em2.close();
}
```

`merge(detached)` **returns the managed instance** after merging state; it does not turn the passed object itself into a managed entity. Inside the same context, the corresponding managed entity may already exist. Therefore, reference identity is not a reliable way to logically link detached DTOs/view models with managed entities.

Distinguish **two kinds of questions**:

- "Do the two objects share the same database identity?" → ID-based equality can be helpful.
- "Do the two objects have the exact same content/state right now?" → compare selected fields, DTOs, or versions; having the same ID does not mean updated attributes match.

For example, an older detached copy with `name = "Old"` and a newer managed copy with `name = "New"` can still be equal by ID because they represent the **same row**, even though observed data differs. To detect concurrent write conflicts, use `@Version` and an appropriate optimistic locking mechanism; `equals` does not resolve update conflicts.

## 10. Composite IDs and Value Objects

### 10.1. Difference Between Entity Equality and Composite Primary Keys

With `@EmbeddedId` or `@IdClass`, **the class representing the composite primary key** needs `equals` and `hashCode` based on **the key components**. This is a contract for **key values**, unlike an entity whose generated ID transitions from null to non-null.

Example key for an order line consisting of `orderId` and `lineNumber`:

```java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {

    @Column(name = "order_id")
    private Long orderId;

    @Column(name = "line_number")
    private Integer lineNumber;

    protected OrderLineId() {
    }

    public OrderLineId(Long orderId, Integer lineNumber) {
        this.orderId = Objects.requireNonNull(orderId);
        this.lineNumber = Objects.requireNonNull(lineNumber);
    }

    public Long getOrderId() {
        return orderId;
    }

    public Integer getLineNumber() {
        return lineNumber;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderLineId that)) return false;

        return Objects.equals(orderId, that.orderId)
            && Objects.equals(lineNumber, that.lineNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNumber);
    }
}
```

Can be used inside an entity:

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    // Other business fields ...
}
```

Here, two `OrderLineId(42L, 1)` instances share the same value and hash. Key components must remain **stable while the object is used as a key**; never change `orderId` or `lineNumber` after inserting into a `HashMap`. When JPA uses `@MapsId` to derive part of a composite key from a parent association, be mindful of when the parent ID is assigned; the composite key may be incomplete while the child entity is still transient.

In the `@IdClass` model, the key class must also implement equality/hash based on the corresponding ID attributes and satisfy key-class requirements. For other `@Embeddable` value objects, value equality also generally makes sense when the defining fields are clear.

### 10.2. Avoid Including Entire Entity Associations in a Key's Hash

A key holding a `Long orderId` is far more stable and understandable than holding a full `Order` object with potentially lazy attributes and collections. If a key's `hashCode` traverses `order.getLines()` or related entities, it can trigger data loading, relationship cycles, or even `StackOverflowError`.

When a child entity has both a composite key and a parent association, separate **key values** from the **object graph**. Use only the identifier components actually needed for key comparison.

## 11. Implementations to Avoid

| Approach | Problem | Alternative Thinking |
|---|---|---|
| `Objects.equals(id, other.id)` without handling `null` | Two distinct transient entities with null IDs are treated as equal | If using ID equality: same reference or non-null equal IDs |
| `hashCode() = id.hashCode()` with generated IDs | Hash changes before vs. after ID generation | Constant hash per entity type, or immutable ID assigned at creation |
| Using all fields in `equals` | Fields may be mutable; lazy associations can issue queries or loop | Choose identity key or immutable business key |
| Using `getClass()` directly with proxies | Proxy subclasses have a different runtime class from the real entity | Define strategy for proxies and entity hierarchies |
| Using `instanceof` blindly across all entity hierarchies | Different subtypes may compare equal if IDs collide | Define entity type and ID uniqueness scope |
| Assuming `@Id` makes `equals` automatically right | The annotation only declares the persistence ID; it does not generate Java `equals` | Implement equality intentionally if the application needs it |
| Using Lombok `@Data` on every entity | Can generate equals/hash/toString over fields/associations, triggering SQL and cycles | Generate only reviewed methods; write equals/hash explicitly |
| `@EqualsAndHashCode(of = "id")` directly with generated IDs | Suffers from both `null` comparison and mutating hash issues | Verify contract before choosing generated annotations |
| Comparing entities using `@OneToMany` collections | Collections are mutable, potentially lazy, and prone to recursion | Compare IDs or stable keys; put content comparison elsewhere |
| Using entities as `Map` keys everywhere | Keys may be generated late and depend on proxies/types/tenants | Use immutable IDs/DTOs/keys as map keys when suitable |

### 11.1. Special Caution with Lombok

An entity with:

```java
@Data
@Entity
class Order {
    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;
}
```

can receive generated `equals`, `hashCode`, and `toString` covering multiple attributes, including associations, depending on Lombok configuration. This can lead to:

- Loading lazy collections simply because logging calls `toString` or a collection calls `hashCode`.
- Infinite recursion when `Order` references `OrderLine` and `OrderLine` references back to `Order`.
- Mutating hashes when adding/removing order lines or when IDs are generated.

You can selectively use `@Getter`/`@Setter` in a controlled way and write equality manually following entity principles. Do not conclude "all annotations are bad"; the issue is **whether the generated rules fit the entity lifecycle**.

## 12. When Is Keeping Default `equals`/`hashCode` Reasonable?

Not every entity has to override them. `Object`'s default implements **reference identity**:

```java
Product a = entityManager.find(Product.class, 42L);
Product b = entityManager.find(Product.class, 42L);

// Within the same persistence context, normally the same managed instance.
System.out.println(a == b); // true
```

If entities are only manipulated **within a single persistence context**, are not placed in Sets or used as Map keys by database identity, and the application does not compare detached/managed instances across contexts, keeping the defaults can be simple and safe.

However, when using `Set<Entity>` to model domain collections, returning entities from APIs and merging them into collections, or combining multiple data sources, reference identity is often too weak. In those cases, select an equality policy before the entity spreads through application code.

One important awareness point: "same class, same ID" identity also depends on **database scope**. If the same `Product` class maps to two tenants/schemas/databases that can both contain `id = 42`, comparing only `Product.class` and `42` will treat two independent records as equal. In multi-tenant architectures, design identity unique to the object's usage scope, or avoid mixing entities across tenants without proper equality semantics.

## 13. Choosing a Strategy Based on Needs

| Situation | Recommendation | Conditions to Maintain |
|---|---|---|
| Entity has DB/provider-generated ID, must compare detached/managed | Non-null ID equality + stable ID-independent hash | Handle proxies, subtypes, and tenant scope properly |
| Entity has a unique, immutable business code from creation | Natural-key equality and hash based on key | Value always present, stable normalization, DB unique constraint |
| Application assigns immutable UUID/ID right in constructor | Equality/hash based on assigned ID | ID never changes; never use uninitialized objects |
| Entity lives only within one persistence context, no cross-context comparison needed | Can keep default reference equality | Do not expect instances reloaded from another context to compare equal |
| Composite primary key class `@EmbeddedId`/`@IdClass` | Value equality/hash across all key components | Key components stay stable while used as key |
| Complex entity inheritance and lazy proxies | Controlled policy based on persistent type and ID | Do not break symmetry/transitivity; avoid unintended loads |
| Very large ID-indexed lookup collections | `Map<Id, Entity>` with immutable keys | IDs populated, proper key scope, and unchanging |

A practical decision order:

1. **Do you need to compare two instances from different persistence contexts?** If not, consider keeping reference identity.
2. **Is there a truly immutable, unique business key present at creation?** If yes, natural-key equality is a strong candidate.
3. **Is a stable ID assigned upfront before the entity is used?** If yes, ID can drive both equality and hash.
4. **Is the ID generated after entity creation?** If overriding, use the non-null ID rule with a stable hash; carefully review collection usage.
5. **Are proxies, inheritance, or multi-tenancy involved?** Define the appropriate type and identity scope before rolling out a template across all entities.

This is a selection guide, not a one-size-fits-all formula for an entire domain model. Different aggregates may occasionally need different strategies, yet **within the same entity type, the entire application must follow one consistent rule**.

## 14. Practice Scenarios to Explain to Yourself

### Scenario A: New Entities in a `HashSet`

You create two `Product` objects, each with `id == null`, and add both to a `HashSet`. One object is then persisted. Answer:

- If `equals` uses `Objects.equals(id, other.id)`, can the Set even hold both elements at the start?
- If `hashCode` depends on ID, why can `contains(product)` return false after persist?
- What results change with the non-null ID + class-constant hash pattern? What is the performance trade-off?

### Scenario B: Detached and Merged

An entity is loaded in session A and then detached from the context. In session B, the same ID is reloaded or merged with `merge`. Explain why `==` can be false while ID-based `equals` is true, and why that **does not mean the two objects have identical contents**.

### Scenario C: Proxies

A repository returns an initialized entity; a lazy association returns a proxy for the same ID. Compare `getClass()`, `instanceof`, and `getId()`. Predict where differing behaviors could arise under another provider or mapping.

### Scenario D: Mutable Business Key

A `User` entity compares by email, yet the application lets users change their email. If a user is placed into `HashMap<User, Permission>` and then changes email, what happens? Should email or a more immutable identifier be used as the key?

### Scenario E: Two Tenants

Two independent databases both contain `Product(id=10)`. If objects from both databases enter the same processing batch, does `Product.class + id` equality still distinguish the two entities? Should you restrict collection scope or include tenant identity in the key representation?

## 15. Key Takeaways

**A JPA entity's `equals` must reflect the chosen identity concept; `hashCode` must remain consistent with that identity and stay stable while the entity sits in hash structures.**

With generated IDs, two distinct new entities must never compare equal simply because both have `id == null`, and hash codes must not be computed directly from IDs that can appear after adding the object to a Set. With business keys or assigned IDs, using the key for equality/hashing is only appropriate when the key is genuinely **unique, immutable, and present from the moment of use**.

Beyond Java rules, ORMs introduce proxies, persistence contexts, `merge`, entity inheritance, and database/tenant scopes. Good design therefore considers the **entire identity lifecycle**, not just the moment an entity already has an ID.
