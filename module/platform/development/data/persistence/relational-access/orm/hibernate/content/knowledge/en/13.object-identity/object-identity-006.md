# Entities in a `HashSet` or as `HashMap` Keys When Attributes Mutate

A Hibernate entity often has attributes that change during its lifecycle: `id` can transition from `null` to a database-generated value upon `persist()`; email, business code, status, or quantity can be modified via setters; a `parent` association can also change when the object is moved to another collection. If those attributes participate in `equals()` or `hashCode()`, placing the entity in a `HashSet` or using it as a `HashMap` key can cause a subtle bug: **the element is still in the collection, yet `contains()`, `get()`, or `remove()` can no longer find it**.

This is not a special bug of Hibernate collections. It stems from **Java's hashing contract** combined with the **lifecycle and identity of JPA entities**. Hibernate makes the issue more visible because many entities receive their ID after being added to a collection, exist in transient/managed/detached states, are represented by lazy proxies, or have copies across multiple persistence contexts.

In this article, we move from `HashSet`/`HashMap` mechanics to entity design, safe ways to write equality in each scenario, and verification techniques. Examples focus on Hibernate ORM 6.x with `jakarta.persistence`; Hibernate 5 uses `javax.persistence` and differs in certain proxy/ID-generation details.

## 1. Opening Scenario: An Entity "Disappears" From a `HashSet`

Suppose `Customer` includes its email in both `equals()` and `hashCode()`:

~~~java
import java.util.Objects;

public class MutableCustomer {
    private String email;

    public MutableCustomer(String email) {
        this.email = email;
    }

    public void changeEmail(String newEmail) {
        this.email = newEmail;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof MutableCustomer that)) return false;
        return Objects.equals(email, that.email);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(email);
    }
}
~~~

Usage code:

~~~java
MutableCustomer customer = new MutableCustomer("old@example.com");
Set<MutableCustomer> customers = new HashSet<>();

customers.add(customer);
System.out.println(customers.contains(customer)); // true

customer.changeEmail("new@example.com");
System.out.println(customers.contains(customer)); // may be false!
System.out.println(customers.size());              // still 1
~~~

The "may be false" behavior is intentional: `HashSet` picks the lookup slot using the key's hash **at the time of each lookup**; when the hash changes, the new location may not contain the node stored at the old location. Exact results depend on the hashes, table capacity, element count, and JVM implementation; not every mutation is guaranteed to make `contains()` false. However, **you must never rely on it coincidentally remaining true**.

If you attempt to remove it:

~~~java
boolean removed = customers.remove(customer); // may be false
System.out.println(customers.size());         // may still be 1
~~~

The Java object was not removed from memory; the entry in the hash table simply **can no longer be located by its current hash**. If that collection represents `@OneToMany(orphanRemoval = true)`, this bug can also prevent the business relationship removal from happening as the author intended.

## 2. How Do `HashSet` and `HashMap` Work?

Structurally, `HashSet<E>` is backed by a hash table (in OpenJDK typically an internal `HashMap`), while `HashMap<K,V>` stores key-value pairs. Both require:

1. **`hashCode()`** to compute a hash and determine the candidate group/bucket.
2. **`equals()`** to distinguish keys within that candidate group.

Conceptually:

~~~mermaid
flowchart TD
    A["set.add(entity)"] --> B["Compute entity.hashCode() = h1"]
    B --> C["Place entry into bucket for h1"]
    C --> D["Entity attribute used in hashCode() is mutated"]
    D --> E["hashCode() now returns h2"]
    E --> F["set.contains(entity) recomputes h2"]
    F --> G{"Does h2 map to the old bucket?"}
    G -- "No" --> H["Entry not found even though object is still in Set"]
    G -- "Yes" --> I["May find it; design is still unsafe"]
~~~

Simplified via a bucket model:

~~~text
When added:
  customer.email = "old@example.com"
  hashCode() = h1
  hash bucket[h1] -> customer

After mutation:
  customer.email = "new@example.com"
  hashCode() = h2
  HashSet still keeps the entry in bucket[h1]

When looking up:
  contains(customer) looks in bucket[h2]
  -> may miss the entry stored in bucket[h1].
~~~

Hibernate does not need to be involved for this structure to fail: an ordinary mutable POJO can cause it. What is specific to Hibernate is that **the provider can generate an ID value after the entity is already inside a collection**, even if the application calls no setters.

### Why Is `size()` Still One?

`HashSet.size()` reflects the number of nodes the collection holds; it does not prove every node can still be looked up accurately by its current hash. `iterator()` can still visit that entity while `contains(entity)` returns false.

### Why Can't You Fix It by Calling `add()` Again?

Once the hash has changed, `set.add(customer)` can insert **another entry referencing the exact same object** in the new bucket because it cannot find the old entry. Then the collection can hold two entries pointing to the same Java instance; this makes the data structure even harder to predict. Never use `add()` to "resynchronize" a `HashSet` after key mutation.

## 3. The Java `equals`/`hashCode` Contract

A class used as a key in a hash table must obey these principles:

| Rule | Meaning |
|---|---|
| `equals` is reflexive | `a.equals(a)` must be true for non-null `a`. |
| `equals` is symmetric | `a.equals(b)` and `b.equals(a)` give the same result. |
| `equals` is transitive | If `a.equals(b)` and `b.equals(c)` then `a.equals(c)`. |
| `equals` is consistent | While equality information does not change, the result does not change. |
| Never equal to null | `a.equals(null)` must be false. |
| Hash matches equality | If `a.equals(b)` then `a.hashCode() == b.hashCode()`. |
| Hash stable while used as key | Fields affecting `equals/hashCode` must not change while the object is in a hash-based collection. |

The last rule is especially important: Java allows a mutable object to have a `hashCode()` that changes when state changes; **however, `HashMap`/`HashSet` do not rehash stored entries automatically** when that state changes. Therefore the application must keep keys stable while the object is actively used as a key.

**There is no requirement that two unequal objects must have different hashes.** Collisions are valid, though excessive collisions can degrade performance. Conversely, having no hash collisions is **not enough** to conclude equality is correct: `equals()` must still reflect the intended identity definition.

## 4. Why Can a JPA Entity's Hash Change Even Without Calling an ID Setter?

Suppose:

~~~java
@Entity
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    private String sku;

    protected Product() {}

    public Product(String sku) {
        this.sku = sku;
    }

    public Long getId() { return id; }
}
~~~

With the `SEQUENCE` generator, before `persist()` the entity usually has `id = null`. After `persist()`, Hibernate may allocate the ID before the insert; with `IDENTITY`, the ID is typically obtained when the insert runs, which may be earlier or later depending on transaction/provider. Thus:

~~~java
Product product = new Product("SKU-001");
System.out.println(product.getId()); // null before persist

entityManager.persist(product);
System.out.println(product.getId()); // usually has ID, depending on generator
~~~

If `hashCode()` depends on `id`, the hash value can change at a step not caused by any business setter. This is the intersection of entity lifecycle and hash-based collections.

### Three Moments Not to Confuse

| Moment | Meaning |
|---|---|
| Entity is assigned `@Id` | The ORM has an identifier value for the object. |
| SQL `INSERT` executes | The database received the operation; may not be committed yet. |
| Transaction `commit` succeeds | Data is confirmed under DB semantics. |

An ID can be assigned before the row is inserted; a rollback can happen after the ID was assigned. Thus an ID used for persistence identification **is not a "committed" flag**.

## 5. Anti-Pattern: `equals` by ID, `hashCode` Also by ID

A reasonable-looking implementation:

~~~java
@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (!(other instanceof Product p)) return false;
    return id != null && id.equals(p.id);
}

@Override
public int hashCode() {
    return id == null ? 0 : id.hashCode();
}
~~~

The `equals()` part avoids the bug of treating two transient entities with `null` as equal. Yet `hashCode()` still **changes when Hibernate generates the ID**:

~~~java
Product p = new Product("SKU-001");
Set<Product> products = new HashSet<>();

products.add(p);             // hashCode() based on id == null
entityManager.persist(p);    // id assigned, hashCode() changes

boolean found = products.contains(p); // may be false
boolean deleted = products.remove(p); // may be false
~~~

With `HashMap`:

~~~java
Map<Product, Integer> quantities = new HashMap<>();
Product product = new Product("SKU-001");

quantities.put(product, 10);   // hash when id == null
entityManager.persist(product);

Integer quantity = quantities.get(product); // may be null
~~~

The issue lies in **locating entries by hash**, not in transaction isolation or Hibernate caching.

### An Even Worse Anti-Pattern: Treating Two Null IDs as Equal

~~~java
@Override
public boolean equals(Object other) {
    if (!(other instanceof Product p)) return false;
    return Objects.equals(id, p.id);
}
~~~

Two different transient products both having null IDs will be equal:

~~~java
Product a = new Product("SKU-A");
Product b = new Product("SKU-B");

// id == null on both:
// a.equals(b) == true with the wrong implementation above.
~~~

`HashSet` can drop an element right on insertion; this bug occurs **even before calling Hibernate**. If defining equality based on a generated ID, you must explicitly distinguish the unallocated-ID state.

## 6. How Can `HashMap` Be Even More Dangerous?

`HashMap` stores keys and values; if a key changes its hash after `put()`:

~~~java
Map<Product, String> labels = new HashMap<>();
Product p = new Product("SKU-001");

labels.put(p, "in stock");
entityManager.persist(p);

String value = labels.get(p);          // may be null
boolean exists = labels.containsKey(p); // may be false
String removed = labels.remove(p);     // may be null
~~~

This can break in-memory lookup in business flows such as:

- Mapping entities to order quantities.
- Mapping entities to validation results or error messages.
- Request-scoped caches keyed by entity instance.
- Mapping aggregate roots to batch processing state.
- Mapping entities to UI metadata or synchronization jobs.

If you call `labels.put(p, "updated")` after the hash changes, the Map can add another entry for the same Java object. Do not assume `labels.size() == 1` always holds just because you only have one variable `p`.

### Is Mutating the Value Okay?

~~~java
Map<Long, Product> productsById = new HashMap<>();
productsById.put(p.getId(), p);
p.changeDescription("Updated"); // does not alter the Long key
~~~

Here the key is an immutable `Long`, so modifying the `Product` value does not change the key's bucket. This is the fundamental difference between **an entity as a Map value** and **an entity as a Map key**.

If the value itself is also used as a key in another Map/Set, the constraints of that other collection still apply independently.

## 7. Two Types of Identity: Object Identity and Persistence Identity

Java `==` checks whether two references point to the same object; Hibernate entity identity is based on the mapped entity type and identifier within the relevant persistence scope.

~~~java
Product first;
Product second;

try (Session s1 = sessionFactory.openSession();
     Session s2 = sessionFactory.openSession()) {
    first = s1.find(Product.class, 42L);
    second = s2.find(Product.class, 42L);
}

System.out.println(first == second); // usually false
System.out.println(first.getId().equals(second.getId())); // true
~~~

Two sessions typically load two different Java instances for the same database row. Within one persistence context, Hibernate usually returns the same managed instance when loading the same entity identity again:

~~~java
Product a = entityManager.find(Product.class, 42L);
Product b = entityManager.find(Product.class, 42L);
System.out.println(a == b); // usually true within the same persistence context
~~~

**Why does this relate to `HashSet`?** If an entity keeps default reference equality, two instances from two sessions can be held as two separate Set elements even though they represent the same row. If the application wants to deduplicate by database identity, it needs equality criteria or a separate key. Yet fixing `equals()` by ID must also avoid the trap of hashes changing before/after persist.

### Business Key Comparison Is a Third Matter

Two products with the same `sku` can share the same business value under one rule, yet if `sku` is unique only per tenant, `tenantId` must be added to the criterion. Two entities with identical name/description do not by default represent the same row or domain identity.

## 8. Option A: Keep the Default `Object.equals`/`hashCode`

Not overriding `equals()` and `hashCode()` is also **an intentional strategy**:

~~~java
@Entity
public class Product {
    @Id
    @GeneratedValue
    private Long id;

    private String name;

    // Do not override equals()/hashCode().
}
~~~

With `Object`'s default implementation, equality aligns with reference identity and the hash does not change when Hibernate assigns the ID field. A `Product` in a `HashSet` can still be found by **that same reference** when the object's fields change.

Advantages:

- Simple; does not make the hash change when `@Id` is assigned.
- Does not accidentally trigger lazy loading through `equals()/hashCode()`.
- Suitable when the entity is only used within one persistence context or does not need deduplication of detached copies.

Limitations:

- Two entity instances representing the same row but loaded from different sessions will still have `equals() == false`.
- If business logic needs to compare persistence identity across transactions, ID/type must be compared explicitly or a separate key used.

There is no general JPA requirement that every entity **must** override `equals()/hashCode()`. Override only when you have clearly defined what equality means and how the entity is actually used.

## 9. Option B: Generated-ID `equals` With a Stable `hashCode`

If business logic frequently has to compare detached and managed copies of the same row, identifier-based equality may fit. The critical requirement is that **the hash code must not change when the ID transitions from null to a generated value**.

Basic example for an entity with no hierarchy:

~~~java
@Entity
@Table(name = "product")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "sku", nullable = false)
    private String sku;

    protected Product() {}

    public Product(String sku) {
        this.sku = sku;
    }

    public Long getId() {
        return id;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Product that)) return false;
        return getId() != null && getId().equals(that.getId());
    }

    @Override
    public int hashCode() {
        return Product.class.hashCode();
    }
}
~~~

Notable points:

1. `this == other` preserves reflexivity, even for an entity without an ID yet.
2. `getId() != null` prevents two different transient entities with null IDs from being treated as equal.
3. Once a non-null ID exists, two objects of the same type can compare equal by persistence identity.
4. `Product.class.hashCode()` **does not change** when Hibernate assigns the ID or when `sku` is mutated.

This pattern **illustrates one design approach**, not a formula suitable for every entity:

- If `Product` has entity subclasses, `instanceof` and a class constant can produce unwanted equality semantics across subtypes. Design hierarchy rules before implementing.
- Hibernate lazy proxies can affect `equals()`, `getId()`, and class checks; later sections explain the caveats.
- Every `Product` shares the same hash value; this **does not violate the Java contract**, though it can reduce performance on large Sets/Maps due to high collisions.

### Why Can a Constant Hash Be Technically Valid?

The Java rule only requires:

~~~text
a.equals(b) == true  =>  a.hashCode() == b.hashCode()
~~~

It **does not require**:

~~~text
a.equals(b) == false => a.hashCode() != b.hashCode()
~~~

Therefore a hash per entity class can be valid, as long as equality stays consistent with the rules. However, if a Set holds hundreds of thousands of entities, a single shared hash is a CPU/performance trade-off; consider not using entities as keys or using a separate immutable identifier key.

## 10. The Trap of Trying to "Optimize" `hashCode` Once an ID Exists

The following approach is wrong if the entity can be added to a Set before persisting:

~~~java
@Override
public int hashCode() {
    if (id == null) {
        return Product.class.hashCode();
    }
    return id.hashCode(); // hash changes after persist!
}
~~~

Sometimes developers think "only transient needs a constant hash; once persisted with an ID, hash by ID for speed." Yet **`HashSet` does not know when an entity changes state** and will not automatically move the entry to the new bucket.

Principle:

> If an entity can exist in a `HashSet` or as a `HashMap` key **before and after** being assigned a generated ID, `hashCode()` must stay stable across that transition.

A `Map<Long, Value>` created **only after the ID actually exists** can safely leverage `Long`'s hashing without hitting this trap.

## 11. Option C: Immutable Natural-Key Equality

Sometimes an entity has a unique, stable business key **right from creation**. For example, `Country` identified in business terms by a normalized, uneditable ISO code:

~~~java
import jakarta.persistence.*;
import org.hibernate.annotations.NaturalId;
import java.util.Objects;

@Entity
@Table(
    name = "country",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_country_iso_code",
        columnNames = "iso_code"
    )
)
public class Country {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @NaturalId(mutable = false)
    @Column(name = "iso_code", nullable = false, updatable = false, length = 2)
    private String isoCode;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Country() {}

    public Country(String isoCode, String displayName) {
        this.isoCode = Objects.requireNonNull(isoCode);
        this.displayName = Objects.requireNonNull(displayName);
    }

    public String getIsoCode() {
        return isoCode;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Country that)) return false;
        return isoCode != null && isoCode.equals(that.getIsoCode());
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(isoCode);
    }
}
~~~

In this example, the ISO code is passed into the constructor and has **no setter**, so the hash is already stable before `persist()`:

~~~java
Country vn = new Country("VN", "Viet Nam");
Set<Country> countries = new HashSet<>();

countries.add(vn);
entityManager.persist(vn);     // generated ID may transition null -> number

System.out.println(countries.contains(vn)); // expected true
~~~

A hash based on `isoCode` is unaffected when Hibernate assigns `id`.

### Conditions for a Natural Key to Be Truly Safe

- The key must be **unique** within the business scope (system-wide or per tenant).
- The key must be **assigned before serving as a `HashMap` key/`HashSet` element**.
- The key must be **immutable while the object is used as a hash key**.
- Normalization rules (casing, whitespace, Unicode, collation) must match the database.
- The DB needs an appropriate unique constraint; Java `equals()` does not prevent races between different transactions.
- Lazy proxies can affect accessing the key via getters; clearly decide how uninitialized entities are compared.

`@NaturalId` is a **Hibernate extension** supporting natural-id mapping/lookup; it **does not auto-generate `equals()/hashCode()`** and does not replace designing an immutable key. `@Column(updatable = false)` restricts SQL column updates per mapping, yet does not make the Java field automatically immutable if a setter still exists; domain code must uphold the invariant.

## 12. What If the Business Key Can Change?

Email is a clear example:

~~~java
@Entity
class UserAccount {
    @Id
    @GeneratedValue
    Long id;

    @Column(unique = true)
    String email;
}
~~~

If `equals/hashCode` is computed from `email`, calling:

~~~java
account.changeEmail("new@example.com");
~~~

can break Set/Map key lookup. This remains true even when the database still enforces the unique constraint and Hibernate updates the email successfully.

Do not solve this by forbidding users from changing their email just to make `HashSet` work. If the domain requires a mutable email, choose one of these options:

1. Use **reference equality** for the entity if cross-context comparison is unnecessary.
2. Use **generated-ID equality with a stable hash** when persistence identity comparison is needed.
3. Use a **separate immutable key** for Maps, such as `UserKey(tenantId, userId)` or an unchanging application-assigned UUID.
4. If you genuinely want a Map keyed by email, use `Map<String, Value>` and **explicitly re-key** when the email changes.

Example of properly re-keying a `String`-keyed Map:

~~~java
Map<String, UserView> usersByEmail = new HashMap<>();

String oldEmail = "old@example.com";
String newEmail = "new@example.com";

UserView value = usersByEmail.remove(oldEmail);
if (value != null) {
    usersByEmail.put(newEmail, value);
}
~~~

Note that if the application has concurrent writers or email normalization, atomicity, collisions, and business validation must be handled at the right layer. A Map is only an in-memory structure and does not guarantee uniqueness in the database.

## 13. When You Genuinely Must Mutate a Key: Remove First, Mutate Second, Re-Add

For an **application-owned mutable POJO** (not attached to a Hibernate persistent collection with special lifecycle), if you are forced to alter an attribute used as a hash key, the safe procedure is to **remove it from the collection while the old hash is still active**, mutate it, and add it back:

~~~java
MutableCustomer customer = new MutableCustomer("old@example.com");
Set<MutableCustomer> customers = new HashSet<>();
customers.add(customer);

boolean removed = customers.remove(customer); // old hash still valid
if (!removed) {
    throw new IllegalStateException("Customer not in set");
}

customer.changeEmail("new@example.com");
boolean added = customers.add(customer);       // new hash
if (!added) {
    // Another object is equal under the new key; business conflict must be resolved.
}
~~~

With `HashMap`:

~~~java
Map<MutableCustomer, Integer> map = new HashMap<>();
map.put(customer, 5);

Integer quantity = map.remove(customer);  // remove while hash has not changed
customer.changeEmail("another@example.com");
if (quantity != null) {
    map.put(customer, quantity);           // insert with new hash
}
~~~

**Limitation:** this only illustrates keeping hash structures consistent when the application genuinely controls every collection containing the object. If the same object is a key in multiple Maps/Sets, **all** of them must be re-keyed; if another collection is being iterated or multiple threads read concurrently, synchronization is required. Because of the high risk, designing **immutable keys** is usually far better.

### Do Not Apply Mechanically to `@OneToMany(orphanRemoval = true)`

`persistentCollection.remove(child)` can signify **changing an ORM relationship** and trigger orphan removal/dirty tracking, not merely reorganizing a hash table. Removing and re-adding a child just to change a field can cause unintended lifecycle behavior. For persistent Sets, fix **equality design and domain methods** rather than using remove/mutate/add as a blanket workaround for entities.

## 14. `HashMap` With Immutable ID Keys: Often the Clearer Choice

Instead of:

~~~java
Map<Product, Integer> quantityByProduct = new HashMap<>();
~~~

consider:

~~~java
Map<Long, Integer> quantityByProductId = new HashMap<>();

Product p = entityManager.find(Product.class, 42L);
quantityByProductId.put(p.getId(), 10);

p.changeDescription("Updated product");
Integer quantity = quantityByProductId.get(42L); // independent of p's state
~~~

Advantages:

- `Long` is immutable, so the hash does not change when entity setters run.
- The same entity loaded from two different sessions still uses the same ID key.
- No need to initialize lazy associations or depend on proxy classes just to find a Map entry.
- Easy to serialize, log, and pass across service boundaries.

Limitations:

- If the entity **does not have an ID yet**, you cannot rely on `null` as a unique key for multiple new entities.
- If data spans multiple entity types or tenants with overlapping IDs, the key must include sufficient **type/scope**.
- If an ID changes by special design (discouraged for managed entities), revisit the concept of persistent identity.

### Composite Key for Multi-Tenancy

~~~java
public record ProductKey(long tenantId, long productId) {}

Map<ProductKey, Integer> quantities = new HashMap<>();
quantities.put(new ProductKey(10L, 42L), 5);
quantities.put(new ProductKey(20L, 42L), 8);
~~~

Primitive `long` record components are immutable; equality/hashing is generated by the record from the values of both components. Two products with local ID `42` in two tenants are not mixed up.

If the scope also includes entity type, a record like `EntityKey(String entityType, long tenantId, long id)` can be used under a clear internal convention.

## 15. Unpersisted Entities: What Should Be Used as the Key?

A generated ID may not exist yet while constructing a large object graph:

~~~java
Product p1 = new Product("SKU-A");
Product p2 = new Product("SKU-B");
// p1.getId() == null, p2.getId() == null
~~~

Do not do:

~~~java
Map<Long, Product> byId = new HashMap<>();
byId.put(p1.getId(), p1);
byId.put(p2.getId(), p2); // null key overwritten; only one null entry remains
~~~

The right choice depends on purpose:

**By object reference within a unit of work:** use `IdentityHashMap<Product, V>` if you genuinely want keys compared with `==` regardless of whether the entity overrides `equals`:

~~~java
Map<Product, String> temporaryNotes = new IdentityHashMap<>();
temporaryNotes.put(p1, "first");
temporaryNotes.put(p2, "second");
~~~

`IdentityHashMap` has **different semantics from a standard Map**: it intentionally uses reference identity (`==`) and identity hash codes. It fits certain object-graph algorithms in a narrow scope, but does not replace a Map keyed by persistence identity across sessions.

**By immutable business key:** use `Map<String, Product>` keyed by normalized SKU if SKU is guaranteed unique/immutable within scope.

**By temporary application-assigned identifier:** use a UUID/record created in the constructor, such as an unchanging `creationToken` to identify objects in a batch; once persisted, map business objects to DB IDs separately.

**By primary key:** wait for Hibernate to assign the ID and ensure it is populated before inserting into `Map<Long,...>`, while not confusing having an ID with transaction commit.

## 16. `HashSet` in `@OneToMany` Relationships: ORM Impact

Example:

~~~java
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private Set<OrderLine> lines = new HashSet<>();

    // ...
}

@Entity
public class OrderLine {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    // ...
}
~~~

Suppose `OrderLine.hashCode()` is computed directly from the generated ID:

~~~java
OrderLine line = new OrderLine("BOOK", 2);
order.addLine(line);          // added to HashSet while id == null

entityManager.persist(order); // cascade persist, line gets an id
order.removeLine(line);       // HashSet.remove may fail!
~~~

If `removeLine()` assumes `lines.remove(line)` always succeeds, the code may fail to clear the owning side `line.order`, fail to update the collection, and fail to trigger orphan deletion as expected.

### Why Is the Problem Not Limited to Java `Set`?

Hibernate typically uses collection wrappers like `PersistentSet` to track collection state and changes. When an entity's `equals`/`hashCode` is unstable:

- `contains/remove` operations can fail at the collection layer.
- Snapshot-vs-current collection comparisons to detect inserts/deletes can become unpredictable.
- Domain code can synchronize bidirectional sides incompletely when one branch depends on `remove()`'s return value.
- `orphanRemoval` may not execute as intended if the collection does not change as expected.

Do not claim Hibernate will always emit one fixed wrong SQL statement in every situation; exact behavior depends on state, persistence context, cascades, flush, and the Hibernate version's collection implementation. The design guarantee remains: **never mutate values governing hash/equality while the entity is inside a hash-based persistent collection**.

### Domain Helpers Need Two-Sided Synchronization

~~~java
public void addLine(OrderLine line) {
    if (lines.add(line)) {
        line.attachTo(this); // owning side: @ManyToOne order
    }
}

public void removeLine(OrderLine line) {
    if (lines.remove(line)) {
        line.attachTo(null);
    }
}
~~~

These helpers rely on `Set.add/remove` behaving properly according to entity equality. If `hashCode()` changes, the bidirectional sync logic also becomes unreliable. For entities that do not truly need Set semantics, `List` plus domain validation/DB constraints can be a clearer choice.

## 17. `Set` or `List`: Choose for the Domain, Not Just Syntax

| Criterion | `Set<Entity>` | `List<Entity>` |
|---|---|---|
| Primary goal | No duplicates under defined `equals()`. | Keeps elements in a list structure, possibly ordered. |
| Risk when `hashCode` changes | Direct and severe with `HashSet`/`PersistentSet`. | Does not rely on hash buckets for normal list operations, though equality still affects `contains/remove`. |
| DB uniqueness guarantee | **Does not replace** unique constraints. | **Does not replace** unique constraints. |
| Generated-ID entities | Requires well-designed equality/hashCode. | Often simpler for many new graphs; still needs domain rules to avoid duplicates. |
| Persistence ordering | Set has no guaranteed order. | List has Java order, though DB ordering needs `@OrderBy`/`@OrderColumn` to remain stable after reload. |

`List.remove(Object)` generally relies on `equals()`, so if equality mutates with fields, operations can still produce unwanted results (e.g., removing the wrong object that happens to compare equal by a business field). However, it **does not suffer from the wrong-bucket bug** characteristic of `HashSet` when `hashCode()` changes.

Do not pick `Set` just so Hibernate "won't create duplicate SQL rows." Database uniqueness must be protected by PK/unique constraints, while the collection type expresses Java semantics.

## 18. `HashMap` and Entity Proxies: `equals`/`getClass` Can Break Lookups

Hibernate may return a proxy for lazy-loaded entities:

~~~java
Product reference = entityManager.getReference(Product.class, 42L);
Product loaded = entityManager.find(Product.class, 42L);
~~~

In terms of persistence identity, they may represent the same `Product#42`. Yet the proxy's runtime class can be a Hibernate-generated subclass. If equality is written as:

~~~java
if (getClass() != other.getClass()) return false;
~~~

then a proxy and a regular entity instance can compare unequal despite having the same ID. When using the entity as a `HashMap` key, `get(reference)` may fail to find an entry inserted via another instance not only because a hash changed, but also because **the type-equality rule does not accommodate proxies**.

### One Way to Obtain the Persistent Class in Hibernate

~~~java
import org.hibernate.proxy.HibernateProxy;

static Class<?> persistentClass(Object object) {
    if (object instanceof HibernateProxy proxy) {
        return proxy.getHibernateLazyInitializer().getPersistentClass();
    }
    return object.getClass();
}
~~~

This code uses Hibernate-specific APIs. Other approaches like `Hibernate.getClass(object)` may initialize the proxy depending on version/configuration. Additionally, `getIdentifier()` on Hibernate's lazy initializer has caveats regarding JPA proxy compliance. Never copy an equality snippet calling getters/fields arbitrarily into every class without understanding proxy mapping and inheritance.

### Generated-ID Equality With Proxies Must Be Consistent

A proxy-aware implementation can compare:

1. Reference identity (`this == other`).
2. Persistent class or appropriate hierarchy identity scope.
3. Non-null identifier.
4. Stable hash code based on persistent class/hierarchy, not generated ID.

If an entity has inheritance, comparing exact subtype vs. root proxy can involve special cases: equality design should be consistent across the entire hierarchy and obey symmetry/transitivity. This article does not prescribe a single proxy-aware formula for every entity hierarchy.

## 19. An Example of ID-Based Equality Accounting for Proxies

For an entity with no business subclasses, a Hibernate-specific implementation could look like:

~~~java
import jakarta.persistence.*;
import org.hibernate.proxy.HibernateProxy;
import java.util.Objects;

@Entity
@Table(name = "catalog_item")
public class CatalogItem {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false)
    private String title;

    protected CatalogItem() {}

    public CatalogItem(String title) {
        this.title = title;
    }

    public Long getId() { return id; }

    private static Class<?> effectiveClass(Object value) {
        if (value instanceof HibernateProxy proxy) {
            return proxy.getHibernateLazyInitializer()
                        .getPersistentClass();
        }
        return value.getClass();
    }

    private static Object effectiveId(CatalogItem value) {
        if (value instanceof HibernateProxy proxy) {
            return proxy.getHibernateLazyInitializer()
                        .getIdentifier();
        }
        return value.getId();
    }

    @Override
    public final boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof CatalogItem that)) return false;
        if (effectiveClass(this) != effectiveClass(that)) return false;

        Object myId = effectiveId(this);
        Object otherId = effectiveId(that);
        return myId != null && Objects.equals(myId, otherId);
    }

    @Override
    public final int hashCode() {
        return effectiveClass(this).hashCode();
    }
}
~~~

`hashCode()` is based on the entity's class so it does not change with `title`/ID, while `equals()` treats two different instances as equal only when an ID exists and the types match.

**Limitations to keep in mind:**

- This is a **Hibernate-specific** example, not pure portable JPA.
- Hibernate version/proxy compliance can affect reading the ID without initializing the proxy; check your runtime configuration.
- If the application has inheritance subtypes or multi-tenant identity namespaces, class + ID equality as shown above may be insufficient or mismatch the domain.
- `final` methods and proxy/enhancement behavior vary by Hibernate; ensure method invocation rules match the mapping.
- Constant/class hashes create collisions among entities of the same type; measure performance if Sets/Maps are large.

Do not change only `hashCode()` while leaving `equals()` comparing mutable fields; although the hash stays stable, equality still changes while the entity sits in the collection, which can cause duplicate logical keys and other anomalies.

## 20. Detached and `merge`: Same Row, Two Different Objects

An entity can travel across multiple transactions:

~~~java
CatalogItem detached = loadInPreviousSession(42L);
CatalogItem managed;

EntityTransaction tx = entityManager.getTransaction();
tx.begin();

managed = entityManager.merge(detached);
tx.commit();

System.out.println(detached == managed); // usually false
System.out.println(detached.getId().equals(managed.getId())); // true
~~~

`merge()` typically creates or selects a managed instance and copies state from the detached one; it **does not turn the original detached instance into a managed one**.

### Impact on `Set`

~~~java
Set<CatalogItem> items = new HashSet<>();
items.add(detached);
items.add(managed);
~~~

- With default `Object.equals()`, the Set can hold **two entries** because the two references differ.
- With non-null ID and type equality, the Set usually keeps **one logical entry**, because both objects represent the same row.
- With mutable `title` equality, the two objects may or may not be equal depending on `title` at comparison time; this is generally unsuitable for identifying the same entity.

There is no single absolute choice. If the collection's goal is "object instances currently being processed," reference identity may fit. If the goal is "unique database entities," an ID key or ID-based equality may fit better.

### Avoid Mutating a Detached Key While Still in a `Map`

Even after merge, a detached instance may still be held by the application as a Map key. When modifying a business key on the detached object or managed copy, the two snapshots can diverge; a Map keyed by mutable entities makes reasoning even harder. Keeping a separate immutable key clarifies the boundary between object state and identity.

## 21. Manually Setting `@Id` Is Not a Solution

Some try to work around `HashSet` by pre-assigning `id` on an entity:

~~~java
Product p = new Product("SKU-A");
p.setId(999L); // invalid design if the provider generates @Id
~~~

If the mapping uses `@GeneratedValue`, the application **should not manually assign or modify the ID** after creation or while managed. Doing so can cause:

- Primary key collisions on insert.
- The entity being treated as detached or invalid for `persist()`.
- Desynchronized identity maps and FK associations.
- Behavioral differences across versions/providers.

If an identifier is needed right at object construction, consider an **application-assigned immutable UUID/ULID or business key** per your mapping and migrations, rather than writing into a field meant for Hibernate key generation.

### What Changes With Application-Assigned IDs?

For example, a UUID field assigned in the constructor and never mutated:

~~~java
@Entity
public class ExternalTask {
    @Id
    private UUID id;

    protected ExternalTask() {}

    public ExternalTask() {
        this.id = UUID.randomUUID();
    }

    public UUID getId() { return id; }
}
~~~

Because the ID exists from object creation, equality/`hashCode` based on the immutable ID can fit better. However, ensure assigned-ID rules align when Hibernate hydrates entities and when the application creates tasks, enforce uniqueness in the DB, and verify `persist()/merge()` semantics. This approach still does not make the key "unchangeable" if the class exposes a public setter or reflection/business code mutates it.

## 22. `@Embeddable`, Composite Keys, and Mutable ID Components

With `@EmbeddedId`, the key object usually has value-based `equals/hashCode`:

~~~java
@Embeddable
public class TenantSkuId implements Serializable {
    @Column(name = "tenant_id")
    private Long tenantId;

    @Column(name = "sku")
    private String sku;

    protected TenantSkuId() {}

    public TenantSkuId(Long tenantId, String sku) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.sku = Objects.requireNonNull(sku);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof TenantSkuId that)) return false;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(sku, that.sku);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, sku);
    }
}
~~~

A composite key like `(tenantId, sku)` must be treated as **immutable once it serves as identity**. If the application modifies `sku` inside the ID object while it is serving as a `HashMap` key, the bucket-shift bug still occurs even though the object is `@Embeddable` rather than `@Entity`.

Key points:

- The composite key class must base equality/hashing on its key components.
- Those components must remain stable while the object is used as a hash key.
- Do not edit a managed entity's identifier to change a business SKU; if SKU must change, do not use it as an immutable primary key.
- If a Map is keyed by a key object, the key class should be genuinely immutable; a Java record or immutable DTO can be easier to safeguard in plain Java, whereas a JPA embeddable must satisfy provider requirements for constructors/access.

## 23. `@MapKey` and Map-Valued Associations Also Require Key Design

JPA can map collections as `Map<K,V>`:

~~~java
@Entity
class Catalog {
    @Id
    private Long id;

    @OneToMany(mappedBy = "catalog")
    @MapKey(name = "sku")
    private Map<String, CatalogItem> itemsBySku = new HashMap<>();
}
~~~

`@MapKey(name = "sku")` can use the `sku` attribute of the value entity as the map key. However, **changing `CatalogItem.sku` does not mean Hibernate/JPA will automatically move the entry from the old key to the new key inside an already-loaded Map**. The Map holding the current key and the modified entity value are two states that must be kept synchronized according to the mapping.

Object-graph example:

~~~java
CatalogItem item = catalog.getItemsBySku().get("SKU-OLD");
item.changeSku("SKU-NEW");

// The already-loaded Map may still use key "SKU-OLD".
// Do not assume get("SKU-NEW") automatically finds item.
~~~

If the domain allows changing SKU, design a domain method to update the Map keys (or reload/adjust mapping) while safeguarding transactions, uniqueness, and DB schema. If SKU is an immutable business identity, omit operations that mutate the key.

Maps with **entities as keys** (`Map<Entity, Value>`) are also directly subject to the entity key's hash/equality rules. Distinguish:

1. Map key is an immutable string/identifier.
2. Map key is an entity object.
3. Hibernate `@MapKey(name=...)` derives the key from a property of the value entity.

They share the same `Map` API yet have different synchronization requirements.

## 24. Why Should You Not Use All Fields in `equals`/`hashCode`?

An entity typically has:

~~~java
@Entity
class CustomerOrder {
    @Id
    Long id;

    String orderCode;
    BigDecimal total;

    @ManyToOne(fetch = FetchType.LAZY)
    Customer customer;

    @OneToMany(mappedBy = "order")
    Set<OrderLine> lines;
}
~~~

If a code generator like Lombok `@Data` creates `equals/hashCode` from all fields:

- `total` changes when adding a line → hash changes.
- `customer` can be a lazy proxy → calling equals/hash can trigger SQL or `LazyInitializationException`.
- `lines` and `line.order` create a reference cycle → can cause infinite recursion.
- The `lines` collection changes after cascade persist → equality/hash changes.
- `toString()` can also pull entire lazy collections into logs unexpectedly.

### Do Not Let Lombok Accidentally Decide Domain Identity

~~~java
@lombok.Data
@Entity
class CustomerOrder {
    @Id
    Long id;

    @OneToMany(mappedBy = "order")
    Set<OrderLine> lines;
}
~~~

Instead of defaulting to `@Data`, consider `@Getter`, controlled setters, `@ToString(onlyExplicitlyIncluded = true)`, and an equality implementation following your chosen policy. `@EqualsAndHashCode(onlyExplicitlyIncluded = true)` can be used intentionally, yet if the included field is a mutable generated ID, it still carries the same changing-hash trap.

## 25. Is It Safe to Mutate Fields That Do Not Participate in Equality?

Not every attribute change breaks `HashSet`/`HashMap`. Consider:

~~~java
@Override
public boolean equals(Object other) {
    // compare non-null id and matching entity type
}

@Override
public int hashCode() {
    return Product.class.hashCode();
}
~~~

With this design, editing `description` or `price` **does not change `equals`/`hash` results**:

~~~java
Product p = entityManager.find(Product.class, 42L);
Set<Product> products = new HashSet<>();
products.add(p);

p.changePrice(new BigDecimal("129.00"));
System.out.println(products.contains(p)); // expected true
~~~

Hibernate can dirty-check and flush `UPDATE product SET price=...`; that ORM activity is independent of hashing. The rule is not "an entity cannot mutate while in a Set," rather:

> **Do not mutate attributes that govern equality and hash code while the entity resides in a hash-based collection**, unless the collection is re-managed safely in accordance with the domain.

If entity equality is based on an immutable business key, modifying descriptive fields outside the key is completely normal.

## 26. Changing Equality Even With an Unchanged Hash Can Still Cause Logic Bugs

Suppose `hashCode()` always returns a constant:

~~~java
@Override
public int hashCode() {
    return 31;
}
~~~

yet `equals()` compares a mutable email:

~~~java
@Override
public boolean equals(Object other) {
    if (!(other instanceof UserAccount that)) return false;
    return Objects.equals(email, that.email);
}
~~~

When email changes, the bucket does not change, so `contains(object)` may still return true for that exact reference. However, another problem arises:

~~~java
UserAccount a = new UserAccount("a@example.com");
UserAccount b = new UserAccount("b@example.com");

Set<UserAccount> users = new HashSet<>();
users.add(a);
users.add(b);

b.changeEmail("a@example.com");
// a.equals(b) is now true by email
// The Set may now hold two elements that are considered equal.
~~~

`HashSet` does not re-scan and remove duplicates when `equals()` changes. Thus **a constant `hashCode` cannot rescue an `equals` written on mutable fields**. For an entity to be a stable hash collection member, you must keep **both equality and hash** governed by rules that do not change while the key is held.

## 27. Concurrency: Correct Key Hashing Is Still Not Thread Safety

Standard `HashMap` and `HashSet` are not thread-safe. If multiple threads concurrently write/read a Map or mutate attributes of entity keys, there are **two independent classes of risk**:

1. Hash/equality mutation making keys unstable.
2. Concurrent modification without synchronization breaking Map/Set internals or causing data races.

`ConcurrentHashMap` solves part of the concurrency problem per its contract, **yet does not solve mutable-key hashing**. A key whose `hashCode()` changes while inside a `ConcurrentHashMap` is still an unsafe design.

Hibernate `Session` is also not thread-safe. Never share a Session-bound managed entity graph across worker threads while mutating state and using it as Map keys. In asynchronous workflows, pass immutable IDs/DTOs, open appropriate transactions/contexts in the processing thread, and use synchronization/concurrency controls for shared data structures.

### Do Not Confuse Optimistic Locking With `HashMap` Stability

`@Version` helps Hibernate detect concurrent DB update conflicts. It does not cause `HashMap` to rehash when a Java field changes. Conversely, hash stability does not replace transaction isolation or optimistic locking for the database.

## 28. Debugging When an Entity Can No Longer Be Removed From a `Set`

In a debugging environment, you can inspect:

~~~java
System.out.println("size = " + set.size());
System.out.println("contains = " + set.contains(entity));
System.out.println("currentHash = " + entity.hashCode());

for (Product p : set) {
    System.out.println(
        "sameRef = " + (p == entity)
        + ", id = " + p.getId()
        + ", hashNow = " + p.hashCode()
    );
}
~~~

If the iterator finds the exact reference yet `contains(entity)` is false, that is a strong signal the collection stored the entry under an old hash or was mutated outside its contract. `iterator()` does not locate entries using the entity's hash the way `contains()` does.

### How to Recover a Broken `Set` State?

For an **ordinary application `HashSet`**, you can build a new Set from the current entries to place buckets under current hashes:

~~~java
Set<Product> rebuilt = new HashSet<>();
for (Product p : damagedSet) {
    rebuilt.add(p);
}
~~~

This is a **temporary** structural recovery, not a fix for the equality design. If elements now compare equal under new values, rebuilding may **collapse elements**. Understand domain uniqueness first and do not do this silently with important data.

**Do not arbitrarily apply rebuilding to Hibernate persistent collections** attached to managed entities: replacing the collection wrapper can interfere with dirty tracking, orphan removal, or throw collection-ownership exceptions. For persistent collections, roll back the failing transaction, fix the mapping/domain methods, and process data in a properly designed transaction.

## 29. Testing: Generated ID Does Not Break `HashSet`

An important test adds the entity **before** persisting:

~~~java
@Test
void generatedIdDoesNotBreakHashSet() {
    Product p = new Product("SKU-NEW");
    Set<Product> set = new HashSet<>();

    set.add(p);
    int hashBefore = p.hashCode();

    entityManager.getTransaction().begin();
    entityManager.persist(p);
    entityManager.flush();

    int hashAfter = p.hashCode();

    assertEquals(hashBefore, hashAfter);
    assertTrue(set.contains(p));
    assertTrue(set.remove(p));
    entityManager.getTransaction().rollback();
}
~~~

The example assumes JUnit 5 and an application-managed `EntityManager` with `RESOURCE_LOCAL` transactions. In Spring/JTA projects, transactions should be managed by the framework. In real test code, ensure rollback/close in `finally` or the test lifecycle; `flush()` does not commit a transaction.

With a `hashCode()` computed directly from a generated ID, the test can fail. With a constant/class-based hash or immutable natural key, the hash before and after is preserved.

### Why Must You Also Test `remove()`?

`contains()` returning true does not prove all logical Set operations are sound, especially when other elements' `equals` values have changed. Testing `remove()` catches bugs where a domain method needs to delete a child. With `@OneToMany(orphanRemoval = true)`, also write an integration test checking SQL/DB state after flush, clear, and reload.

## 30. Testing: `HashMap` Keys After `merge` and Across Sessions

Test another requirement: a collection deduplicating **by database identity**, not just Java reference.

~~~java
Product first = loadInSessionA(42L);
Product second = loadInSessionB(42L);

Map<Product, String> byEntity = new HashMap<>();
byEntity.put(first, "loaded-A");

String found = byEntity.get(second);
~~~

The outcome depends on `equals/hashCode`:

- Default reference equality: `found` is usually null because they are two different Java objects.
- ID-based equality with stable hash and matching entity type/tenant scope: `found` can be `"loaded-A"`.
- Business-key equality: depends on key and state; can accidentally treat two different rows as the same entity.

If the true requirement is lookup by row, a clearer design is usually:

~~~java
Map<Long, String> byId = new HashMap<>();
byId.put(first.getId(), "loaded-A");

String foundById = byId.get(second.getId());
~~~

Here there is no need to expect two entity instances to share a Java reference or carry identical state snapshots.

### Adding a Transient Case

~~~java
Product a = new Product("A");
Product b = new Product("B");
Set<Product> set = new HashSet<>();
set.add(a);
set.add(b);
~~~

With generated-ID equality, the Set must retain **two distinct objects when both IDs are null**. If only one remains, check whether `equals()` treats two null IDs as equal.

## 31. Hands-On Mutation Test Suite

A self-contained set of experiments can use these operations:

| Experiment | Operation | What to Observe |
|---|---|---|
| A: Mutable business key | Add to Set with old email; change email | `contains/remove` may be false while `size` still includes the entry. |
| B: Generated ID | Add transient entity; persist; flush | Hash before/after, `contains/remove`, when ID is assigned. |
| C: Immutable natural key | Add `Country(isoCode)`; persist | Hash does not change when `@Id` is assigned. |
| D: Detached copy | Load same ID from two sessions; add both | Outcome depends on reference equality vs. ID-based equality. |
| E: Hibernate proxy | `getReference()` vs. loaded entity | Whether proxy class/identifier and equals logic match. |
| F: @OneToMany Set | Add transient child; cascade persist; remove | Whether relationship/orphan deletion works per mapping. |
| G: Mutable Map key | Put entity in Map; mutate field in hash | Whether `get/containsKey/remove` can still find it. |
| H: Value mutation | Map `Long -> Product`; modify Product | Lookup by `Long` remains stable. |
| I: Composite key | Use `TenantSkuId`, try mutating component | Contrast immutable key vs. broken hash. |
| J: Constant hash + mutable equals | Two initially distinct objects mutated to become equal | Set can hold two logical duplicates even though hashes never changed. |

These checks do not replace application unit/integration tests, yet they let you directly observe the requirement of **stable hash/equality while serving as a key**, which is easily hidden when testing only the happy path after an entity already has an ID.

## 32. Choosing a Strategy for Application Needs

| Need | Approach Worth Considering | Caveat |
|---|---|---|
| Working only within one Session, no copy deduplication needed | Keep default reference equality | Different sessions produce different objects. |
| Entity needs cross-Session equality by DB ID | ID-based `equals()` + stable hash | Do not treat null IDs as equal; consider proxies/hierarchy/tenant. |
| Business key stable from constructor and unique | Equality/hash based on immutable natural key | Do not use mutable keys; have DB unique constraints. |
| Map lookup for entities that already have IDs | `Map<Long, Value>` or immutable composite key record | ID must exist before `put`; consider tenant/type. |
| Map lookup by business identifier | `Map<ImmutableBusinessKey, Value>` | Deliberately re-key if the business identifier is allowed to change. |
| New objects without IDs needing per-instance keys | `IdentityHashMap` in a narrow scope | Does not compare persistent identity; not thread-safe. |
| Hibernate collection not needing Set semantics | `List` plus domain methods and DB constraints | List still needs attention to `equals` for `remove/contains`. |
| Persistent `@OneToMany Set` with generated-ID children | Lifecycle-stable equality/hash and bidirectional helpers | Test insert, detach, orphanRemoval, proxies. |
| Multiple threads using a shared map | Immutable keys + appropriate concurrent structure | `ConcurrentHashMap` does not fix mutable-key bugs. |

When considering overriding `equals/hashCode`, ask: **Do we need to compare the same Java object, the same database row, or the same business value?** Never write equality over all fields just because an IDE or Lombok can generate it.

## 33. Closing Mental Model

~~~mermaid
flowchart TD
    A["Entity about to be used in HashSet / as HashMap key"] --> B{"What do equals/hashCode depend on?"}
    B -- "Default reference identity" --> C["Changing ID/fields does not change object identity hash"]
    B -- "Generated @Id" --> D{"Does hash change when id goes null -> value?"}
    D -- "Yes" --> E["Risk of wrong-bucket lookup/removal"]
    D -- "No" --> F["Still verify null-ID equals, proxies, tenant"]
    B -- "Business key" --> G{"Is business key immutable?"}
    G -- "No" --> E
    G -- "Yes" --> H["Ensure uniqueness, normalization, scope"]
    C --> I["Check requirements across multiple persistence contexts"]
    F --> I
    H --> I
    I --> J["Consider a separate immutable ID/record key when appropriate"]
~~~

**Conclusion:** A Hibernate entity can freely mutate fields that do not participate in equality, yet **must never mutate values governing `equals()/hashCode()` while the entity resides in a hash-based collection**. Generated IDs are often assigned **after the entity is created**, making an ID-based `hashCode()` a trap if the entity enters a Set/Map while transient. Mutable business keys create a similar trap, and a constant hash solves only half the problem if `equals()` still relies on mutable state.

Safe design starts by distinguishing **Java reference**, **persistence identity**, and **business equality**. Pick a stable rule compatible with proxies and entity lifecycle; or simpler yet, use **separate immutable keys such as Long/UUID/composite records** for `HashMap`. With `@OneToMany Set`, also synchronize both sides of the association and test cascade/orphanRemoval behavior. By clarifying these boundaries, you avoid "the element is still there but cannot be found/removed" bugs and keep object graphs consistent between Java collections and Hibernate.
