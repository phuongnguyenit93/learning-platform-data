# Testing Symmetry, Transitivity, and Behavior Before and After Saving

When working with Hibernate/Jakarta Persistence, **object identity** is not just the `@Id` column in the database. The same data row can appear as a newly constructed object, a *managed* entity, a *detached* entity separated from the persistence context, or a Hibernate proxy. How `equals()`/`hashCode()` are implemented and tested determines whether those objects are treated as equivalent in Java.

This lesson focuses on **testing *symmetry*, *transitivity*, and behavior before and after saving (`persist`, `flush`, `commit`, `detach`, `merge`)**. These tests are essential when designing entities with auto-generated IDs, business keys, inheritance, proxies, and when storing entities in `HashSet`/`HashMap`.

> **Core takeaway:** Hibernate guarantees entity identity within **a single persistence context**, yet does not automatically guarantee that objects pointing to the same row have `equals() == true` across **different persistence contexts**. That is an `equals()`/`hashCode()` design decision. An implementation that looks right once an entity has an ID can still fail severely **before the first persist**.

## 1. Three Tiers of Identity to Distinguish

| Tier | Question | Mechanism | Scope |
| --- | --- | --- | --- |
| **Reference identity** | Do two variables point to the exact same Java object? | `a == b` | Current JVM object |
| **Persistent identity** | Do two entities represent the same row in the database? | Entity type + primary key | Hibernate/JPA mapping and DB |
| **Logical equality** | Are two objects treated as equal by the application? | `equals()` and `hashCode()` | All Java code, collections, tests |

Example:

```java
PurchaseOrder order1 = em.find(PurchaseOrder.class, 100L);
PurchaseOrder order2 = em.find(PurchaseOrder.class, 100L);

System.out.println(order1 == order2);      // Usually true within the same persistence context.
System.out.println(order1.equals(order2)); // True even without overriding equals().
```

Within the **same** persistence context, JPA manages a single object representing an entity identity. Yet if you load the same key across two different `EntityManager`s:

```java
PurchaseOrder first;

try (EntityManager em1 = emf.createEntityManager()) {
    first = em1.find(PurchaseOrder.class, 100L);
}

PurchaseOrder second;

try (EntityManager em2 = emf.createEntityManager()) {
    second = em2.find(PurchaseOrder.class, 100L);
}

System.out.println(first == second); // Usually false.
```

If the entity still uses default `Object.equals()`, `first.equals(second)` is also usually `false`, **even though both represent the same database row**. This is not necessarily a bug: some projects intentionally rely only on identity within a persistence context. However, if entities are compared across requests/transactions or placed into collections, the **domain's equality contract** must be defined.

### 1.1. Two Objects With the Same Data Are Not Necessarily the Same Entity

```text
PurchaseOrder(id=100, number="PO-100")
PurchaseOrder(id=101, number="PO-100")
```

If two rows with different primary keys share the same `number` (for instance, when historical data allows it), they are still two distinct persistent identities. An `equals()` based on `number` would treat them as equal, potentially against intent if `number` lacks a UNIQUE constraint.

Conversely:

```text
Object A: PurchaseOrder(id=100, status="DRAFT")
Object B: PurchaseOrder(id=100, status="PAID")
```

Two objects may reflect the same entity at two different points in time. If equality is based on `id`, they are equal despite differing `status`. That is usually the goal when comparing **entity identity**, rather than comparing full snapshots.

## 2. The Java `equals()` Contract

According to `java.lang.Object`, `equals()` must satisfy these properties:

| Property | Condition | Illustration |
| --- | --- | --- |
| **Reflexive** | `x.equals(x)` is always `true` for `x != null` | `a.equals(a)` |
| **Symmetric** | If `x.equals(y)` then `y.equals(x)` | Compare both directions |
| **Transitive** | If `x.equals(y)` and `y.equals(z)` then `x.equals(z)` | Compare three objects |
| **Consistent** | Result is stable while equality data does not change | Does not depend on random timing |
| **Non-null** | `x.equals(null)` is always `false` | Use `other == null` guard |

At the same time, `hashCode()` must satisfy:

1. If `a.equals(b)` is `true`, `a.hashCode() == b.hashCode()` is mandatory.
2. While the information determining equality does not change, the hash code must stay stable under the Java contract.
3. If `a` and `b` are unequal, their hash codes are **not required** to differ. Hash *collisions* are valid, though excessive collisions can degrade hash collection performance.

**Comparing `equals()` results alone without checking `hashCode()` is not enough.** Conversely, sharing the same hash code does not prove two objects are equal.

### 2.1. Symmetry Example

A broken implementation can yield:

```text
a.equals(b) = true
b.equals(a) = false
```

Commonly occurs when one class uses `instanceof` while a subclass uses `getClass()`, or when one side includes extra business-key comparison logic.

### 2.2. Transitivity Example

Another implementation can produce:

```text
a.equals(b) = true
b.equals(c) = true
a.equals(c) = false
```

Any case like this violates Java's contract, regardless of how many rows exist in the database. With entity inheritance and proxies, transitivity is especially vulnerable if subtypes pick different comparison rules.

## 3. Entity Lifecycle Complicates Things

| State | Where is the entity? | What might the ID be? | What to Observe |
| --- | --- | --- | --- |
| **Transient/New** | Constructor just called, unmanaged | For auto-generated IDs, usually `null` | Two new objects are not automatically treated as the same entity |
| **Managed** | Inside a persistence context | ID assigned by provider per strategy | `find` with the same identity usually returns the same object |
| **Flushed** | SQL synchronized, though transaction may not be committed yet | ID usually present if save succeeded | `flush()` differs from `commit()` |
| **Detached** | Entity no longer attached to a context | ID remains on the object | Compared with objects loaded in another context |
| **Merged** | `merge(detached)` returns a managed instance | Usually same persistent ID | Passed-in object remains detached |
| **Removed** | `remove` called on a managed entity | ID may still remain on the object | `equals()` does not confirm the row still exists in the DB |
| **Proxy/Reference** | Hibernate may supply a proxy instead of a fully loaded entity | Usually has identifier before initialization | `getClass()`, lazy loading, symmetric `equals()` |

Diagram:

```text
new PurchaseOrder(...)
      |
      | em.persist(order)
      v
  MANAGED ------------- em.detach(order) / em.close()
      |                              |
      | em.flush()                   v
      |                           DETACHED
      |                              |
      |                              | managedCopy = em.merge(order)
      |                              v
      +--------------------------> MANAGED COPY
      |
      | em.remove(order)
      v
   REMOVED
```

**Auto-generated IDs do not have a single fixed assignment timing across all strategies.** `IDENTITY` usually needs an INSERT to obtain the ID, whereas `SEQUENCE` can allocate an ID before INSERT; provider and flush mode also affect timing. Therefore, tests verifying the ID after saving should use `flush()` inside a transaction instead of always expecting an ID immediately after `persist()`.

## 4. Classic Bug: Two New Entities Both Have `null` IDs

A plausible-looking yet broken implementation:

```java
@Override
public boolean equals(Object other) {
    if (this == other) {
        return true;
    }
    if (!(other instanceof PurchaseOrder that)) {
        return false;
    }
    return java.util.Objects.equals(id, that.id);
}

@Override
public int hashCode() {
    return java.util.Objects.hashCode(id);
}
```

Suppose:

```java
PurchaseOrder a = new PurchaseOrder("PO-A");
PurchaseOrder b = new PurchaseOrder("PO-B");

// Both a.id and b.id are null.
System.out.println(a.equals(b)); // true — WRONG for identity.
```

`Objects.equals(null, null)` returns `true`. Consequence:

```java
Set<PurchaseOrder> orders = new HashSet<>();
orders.add(a);
orders.add(b);

System.out.println(orders.size()); // May be only 1, despite two new orders.
```

Minimum rule when using database-generated IDs:

```text
this == other                     → true
two different objects, null ID    → false
two objects same entity type,
same non-null ID                  → true
```

In other words, **a null ID is not a "key value" that can be used to assert two entities are equal**.

## 5. Second Bug: `hashCode` Changes After `persist`

Another common implementation:

```java
@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (!(other instanceof PurchaseOrder that)) return false;
    return id != null && id.equals(that.id);
}

@Override
public int hashCode() {
    return id == null ? 0 : id.hashCode();
}
```

It handles two null IDs properly **yet changes the hash code when the ID is assigned**.

```java
PurchaseOrder order = new PurchaseOrder("PO-1");

Set<PurchaseOrder> set = new HashSet<>();
set.add(order); // Hash based on null.

em.persist(order);
em.flush(); // Suppose ID is allocated; hashCode now depends on ID.

boolean found = set.contains(order); // May be false!
```

**Reason:** `HashSet` placed the object into a bucket based on its old hash. When the ID transitions from `null` to `100`, `hashCode()` changes, yet Java does not automatically move the element to the new bucket. Thus `contains()` and `remove()` can fail even though the object is still present in the set when iterating.

This clearly shows why testing equality **only after saving** misses critical bugs **before and after saving**.

### 5.1. Do Not Arbitrarily Use Another Mutable Field as Hash Code

Suppose equality is based on `orderNumber`, yet that code can be modified:

```java
order.setOrderNumber("PO-2");
```

`hashCode()` also changes if it depends on `orderNumber`. The risk to `HashSet` mirrors auto-generated IDs. If you choose **business-key equality**, that business key must genuinely remain stable from before persist through the end of the object's lifecycle in usage.

## 6. A Strategy for Entities Using Auto-Generated IDs

One common choice is:

- Entities that are the **same instance** are always equal.
- Two different instances are equal only if they share the same **entity type** and **non-null ID**.
- `hashCode()` is a stable value per **entity type**, independent of the auto-generated ID.

Example Java/Jakarta Persistence entity combined with Hibernate proxy handling:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.proxy.HibernateProxy;

import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderNumber) {
        this.orderNumber = Objects.requireNonNull(orderNumber);
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    private static Class<?> persistentType(Object object) {
        if (object instanceof HibernateProxy proxy) {
            return proxy.getHibernateLazyInitializer().getPersistentClass();
        }
        return object.getClass();
    }

    @Override
    public final boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (other == null || persistentType(this) != persistentType(other)) {
            return false;
        }

        PurchaseOrder that = (PurchaseOrder) other;

        // Compare only when ID is non-null; use accessor rather than directly
        // reading the ID field which may not be populated on a proxy object.
        Long thisId = getId();
        return thisId != null && thisId.equals(that.getId());
    }

    @Override
    public final int hashCode() {
        // Stable before and after persist; independent of generated ID.
        return persistentType(this).hashCode();
    }
}
```

Each part of this example plays a distinct role:

1. `@Id` and `@GeneratedValue` define the persistent identifier.
2. Two new objects with `id = null` are **not** equal unless they are the same reference.
3. Once two objects have the same ID and same persistent type, `equals()` returns `true`.
4. `hashCode()` is based on type, so it **does not change when the provider assigns the ID**.
5. `persistentType()` recognizes `HibernateProxy` to compare entity types per mapping rather than merely calling `getClass()` on the proxy.
6. `getId()` avoids directly reading the `id` field on an uninitialized proxy object.

This is **one concrete strategy**, not a mandatory JPA requirement. For systems with complex entity inheritance, bytecode enhancement, composite IDs, or non-Hibernate providers, adjust type/proxy rules and test under the exact configuration.

### 6.1. Why Is a Class-Fixed `hashCode` Valid?

Two different objects of the same entity type can share the same hash code:

```text
PurchaseOrder(id=100) → hashCode = PurchaseOrder.class.hashCode()
PurchaseOrder(id=101) → hashCode = PurchaseOrder.class.hashCode()
```

This **does not violate** the Java contract, because the requirement is *equals true ⇒ same hash*; the reverse is not required.

In return, very many `PurchaseOrder`s in a `HashSet` will cause hash collisions, making operations less efficient than a well-distributed ID-based hash. Therefore:

- Suits small/medium entity sets where **stability across persist** matters more than peak hash speed.
- For very large collections, benchmark performance and consider an immutable business key or constructor-assigned ID.
- Do not "optimize" `hashCode()` to use ID if entities can be added to hash collections **before** the ID is assigned.

### 6.2. Why Not Just Call `getClass()`?

Hibernate can return a **proxy subclass** of the entity:

```text
PurchaseOrder.class
PurchaseOrder$HibernateProxy$...class
```

Thus:

```java
this.getClass() == other.getClass()
```

can be `false` between a real entity and a proxy for the same row.

Conversely, overly broad `instanceof PurchaseOrder` can cause **two different subtypes** in an entity hierarchy to be treated as equal simply because of matching ID values, if ID rules allow overlaps. A consistent type rule matching the hierarchy is needed, along with testing both `entity.equals(proxy)` and `proxy.equals(entity)`.

The `HibernateProxy` example above is a **Hibernate-specific** solution. In a system needing portability across JPA providers, consider equality based on a **stable business key** or type criteria supported by the target provider, backed by integration tests.

### 6.3. Role of `final` in `equals`/`hashCode`

Some strategies mark both methods `final` to prevent subclasses from altering equality rules and reduce discrepancies between entities and proxies. Hibernate proxies/enhancement and JPA rules still impose constraints, so **do not conclude the entire entity class should be marked `final`**.

If a project uses bytecode enhancement or custom proxies, tests must mirror the actual configuration. `final` methods in the example are not a guarantee that every proxy mechanism in every library behaves identically.

## 7. Another Strategy: Immutable Business Keys

Not every entity needs equality based on a generated ID. If the domain has a **unique natural/business key known at creation that never changes**, you can use it.

Country code example:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "countries")
public class Country {

    @Id
    @Column(name = "iso_code", length = 2, nullable = false)
    private String isoCode;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Country() {
    }

    public Country(String isoCode, String displayName) {
        this.isoCode = Objects.requireNonNull(isoCode);
        this.displayName = Objects.requireNonNull(displayName);
    }

    public String getIsoCode() {
        return isoCode;
    }

    public String getDisplayName() {
        return displayName;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Country that)) return false;
        return isoCode != null && isoCode.equals(that.isoCode);
    }

    @Override
    public int hashCode() {
        return isoCode == null ? 0 : isoCode.hashCode();
    }
}
```

In this example, `isoCode` is a **key assigned by the application before persisting** with no setter to change it afterward. Thus `hashCode()` is stable from instantiation:

```java
Country a = new Country("VN", "Việt Nam");
Country b = new Country("VN", "Vietnam");

System.out.println(a.equals(b)); // true: same identity by isoCode.
```

For business-key equality to be safe:

- The key must be **genuinely unique** in the database, typically backed by a `PRIMARY KEY` or `UNIQUE` constraint.
- The key must exist **before the object enters a hash collection**.
- The key must not change while the entity is used as a set member or map key.
- Normalization rules must align between Java and the database: case, whitespace, Unicode, locale, collation.
- When using entity inheritance, account for type checks and proxies rather than mechanically copying `instanceof`.

Hibernate provides `@NaturalId` to describe natural keys in certain scenarios, yet it does not create a complete `equals()`/`hashCode()` policy for you.

### 7.1. When Is a Business Key Unsuitable?

If an order number can change due to business edits, or is not guaranteed unique at `new` time, using that code in equality can cause an object **already sitting in a `HashSet` to change its hash code**.

For instance, a mutable `username` is not always a suitable business key. `email` may need verification, changes, or normalization; do not assume it is an immutable identity. Distinguish **a column with a UNIQUE constraint** from **a business key stable enough for equality**.

## 8. Creation-Time Assigned ID Strategy: UUID

Another option is assigning an ID to the entity right in the constructor/factory, for example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.util.UUID;

@Entity
public class Document {

    @Id
    private UUID id;

    protected Document() {
    }

    public Document(String title) {
        this.id = UUID.randomUUID();
        this.title = title;
    }

    private String title;

    public UUID getId() {
        return id;
    }
}
```

If the ID is assigned **before adding the object to a set**, an ID-based hash code can be stable from the beginning. However:

- This is an **assigned ID**, unlike `@GeneratedValue(strategy = GenerationType.UUID)` where the provider may generate the ID during `persist()`.
- UUIDs have minuscule collision probability yet still require a PK/UNIQUE constraint in the database.
- Using an ID assigned before persisting may require clearer configuration in frameworks/repositories (such as Spring Data JPA) for detecting new vs. existing entities.
- Equality must still check the right entity type/proxy and guarantee the ID does not change after creation.

There is no one-size-fits-all choice for every system; select based on identity semantics, lifecycle, ID generation strategy, and collection needs.

## 9. Symmetry and Transitivity Bugs Under Inheritance

A subtle bug occurs when parent and child classes define equality differently.

Suppose:

```java
class BaseEntity {
    Long id;

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof BaseEntity that)) {
            return false;
        }
        return id != null && id.equals(that.id);
    }
}

class SpecialEntity extends BaseEntity {
    String region;

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof SpecialEntity that)) {
            return false;
        }
        return super.equals(other) &&
               java.util.Objects.equals(region, that.region);
    }
}
```

Given `BaseEntity(id=1)` and `SpecialEntity(id=1, region="A")`:

```text
base.equals(special)    → true
special.equals(base)    → false
```

**Symmetry is broken.** This situation can occur when an entity hierarchy applies `instanceof` on the base while a subtype requires its own attributes.

Transitivity can also break when classes use slightly different "roughly compatible" type checks, or when a key/field used in equality mutates between calls.

Design rules:

1. Define identity with **one shared policy across the entire hierarchy**.
2. If subtypes are **distinct entity types**, consider equality requiring the same persistent type.
3. Never let individual subtypes arbitrarily add mutable fields to equality.
4. Test both real entities and Hibernate proxies.
5. Test trios of objects belonging to the same and different subtypes if the model allows them.

Some inheritance hierarchies share a primary key across the hierarchy and identify by root type; others treat subtypes as distinct types. Therefore choosing `instanceof` vs. strict persistent class must be aligned with the **identity model**, not just copied from a snippet.

## 10. Unit Test Suite for the Java Contract

You can use JUnit 5 (`org.junit.jupiter.api.Test`, assertions in `Assertions`) to verify equality before needing a database.

Assume `PurchaseOrder` uses the implementation from Section 6.

### 10.1. Reflexivity, Null, and Two New Objects

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PurchaseOrderEqualityUnitTest {

    @Test
    void newEntityIsReflexiveAndNotEqualToNull() {
        PurchaseOrder order = new PurchaseOrder("PO-1");

        assertEquals(order, order);
        assertNotEquals(null, order);
        assertFalse(order.equals(null));
    }

    @Test
    void twoDifferentNewEntitiesAreNotEqual() {
        PurchaseOrder first = new PurchaseOrder("PO-1");
        PurchaseOrder second = new PurchaseOrder("PO-1");

        assertNull(first.getId());
        assertNull(second.getId());
        assertNotEquals(first, second);
        assertNotEquals(second, first);
    }
}
```

Two new orders with the same `orderNumber` yet no ID **are not equal** under the chosen ID-based equality strategy. If choosing business-key equality, adjust this expectation to match the domain contract.

### 10.2. Symmetry Must Test Both Directions

```java
static void assertSymmetric(Object first, Object second) {
    boolean forward = first.equals(second);
    boolean backward = second.equals(first);

    assertEquals(
        forward,
        backward,
        "equals() must be symmetric"
    );
}
```

Do not write only:

```java
assertEquals(a, b);
```

because assertion frameworks often invoke `a.equals(b)` in one direction only. If a broken implementation returns `true` on `a`'s side, that test can pass even though `b.equals(a)` is `false`.

Use two explicit assertions when equality is expected:

```java
assertTrue(a.equals(b));
assertTrue(b.equals(a));
```

### 10.3. Transitivity: Three Objects Sharing One Identity

```java
static void assertTransitive(Object a, Object b, Object c) {
    assertTrue(a.equals(b));
    assertTrue(b.equals(c));
    assertTrue(a.equals(c));

    // Not strictly required by the definition of transitivity,
    // yet good to check symmetry for every pair.
    assertTrue(b.equals(a));
    assertTrue(c.equals(b));
    assertTrue(c.equals(a));
}
```

Inputs must be prepared so that **`a`, `b`, `c` truly represent the same identity** under the active policy. If you construct three new entities with null IDs under ID-based equality, they **should not** satisfy this condition; that is not a transitivity bug, just an invalid test setup.

### 10.4. Hash Codes of Equal Objects

```java
static void assertEqualHash(Object a, Object b) {
    assertTrue(a.equals(b));
    assertTrue(b.equals(a));
    assertEquals(a.hashCode(), b.hashCode());
}
```

Do not write tests requiring **unequal objects to have different hashes**: the Java contract does not require that.

## 11. Integration Testing Before and After `persist()`

The unit tests in Section 10 do not exercise **when Hibernate assigns the ID**. To catch hash-mutation bugs in `HashSet`, you need a test with a real `EntityManagerFactory` and a test database.

### 11.1. Test Infrastructure Assumptions

The following examples assume:

- `emf` is an `EntityManagerFactory` created for the persistence unit mapping `PurchaseOrder`.
- Tests use **resource-local** transactions (`em.getTransaction()`).
- The test database already has the `purchase_orders` table and an appropriate ID generation strategy.
- Each test explicitly opens/closes its `EntityManager`.
- Tests generate unique order numbers to avoid `UNIQUE` violations.
- If using Spring Boot/JTA, use the appropriate transaction manager/test slice rather than copying `getTransaction()` verbatim.

### 11.2. Testing `HashSet.contains` Does Not Change After Hibernate Assigns ID

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;
import org.junit.jupiter.api.Test;

import java.util.HashSet;
import java.util.Set;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class PurchaseOrderPersistenceTest {

    // Initialize/close emf in @BeforeAll/@AfterAll or a test fixture.
    private final jakarta.persistence.EntityManagerFactory emf;

    PurchaseOrderPersistenceTest(
        jakarta.persistence.EntityManagerFactory emf
    ) {
        this.emf = emf;
    }

    @Test
    void hashSetStillFindsEntityAfterIdAssignment() {
        String number = "PO-" + UUID.randomUUID();
        PurchaseOrder order = new PurchaseOrder(number);

        Set<PurchaseOrder> set = new HashSet<>();
        set.add(order);

        int beforeHash = order.hashCode();
        assertNull(order.getId());
        assertTrue(set.contains(order));

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();
            em.persist(order);
            em.flush();

            assertNotNull(order.getId());
            assertEquals(beforeHash, order.hashCode());
            assertTrue(set.contains(order));

            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        } finally {
            em.close();
        }

        assertTrue(set.contains(order)); // Order is detached, yet hash stays stable.
    }
}
```

**Implementation note:** JUnit 5 does not automatically inject `EntityManagerFactory` into constructors as shown in this snippet; you must **configure a fixture/extension, or initialize `emf` in `@BeforeAll` and close it in `@AfterAll`**. The snippet highlights the verification logic; a real project should use its existing test lifecycle fixture so the runner can instantiate the test class.

To make the setup completely self-contained, you can use:

```java
static EntityManagerFactory emf;

@BeforeAll
static void setup() {
    emf = Persistence.createEntityManagerFactory("identity-test");
}

@AfterAll
static void cleanup() {
    if (emf != null) {
        emf.close();
    }
}
```

paired with a `META-INF/persistence.xml` file and matching JDBC/Hibernate dependencies. No production database is needed: a dedicated test database or Testcontainers with the target DBMS is usually safer.

### 11.3. Testing Two New Entities Are Not Merged in a `Set`

```java
PurchaseOrder first = new PurchaseOrder("PO-A");
PurchaseOrder second = new PurchaseOrder("PO-B");

Set<PurchaseOrder> set = new HashSet<>();
set.add(first);
set.add(second);

assertEquals(2, set.size());
assertNotEquals(first, second);
assertNotEquals(second, first);
```

This test catches the `Objects.equals(null, null)` bug from Section 4, even without running the ORM.

### 11.4. If Testing With Another ID Strategy

Do not hardcode expectations like "ID is definitely null right after `persist()`" or "already present before flush" when switching among `SEQUENCE`, `IDENTITY`, `UUID`, or assigned IDs. Stable expectations for generated-ID tests are:

```text
Before first persist:
    id == null (if constructor/application does not assign it)

After em.persist(...) + em.flush():
    id != null (when flush succeeds under a matching strategy)

Before and after ID assignment:
    hashCode stays stable if the object is already in a hash collection
```

## 12. Comparing Across Two Different `EntityManager`s

With ID-based equality, two Java objects representing the same row must compare equal despite differing references.

Helper pattern to create a record:

```java
static Long createOrder(
    EntityManagerFactory emf,
    String orderNumber
) {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();
        PurchaseOrder order = new PurchaseOrder(orderNumber);
        em.persist(order);
        em.flush();

        Long id = order.getId();
        tx.commit();
        return id;
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

Using two `EntityManager`s:

```java
Long id = createOrder(emf, "PO-UNIQUE-101");

PurchaseOrder a;
PurchaseOrder b;

EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

try {
    a = em1.find(PurchaseOrder.class, id);
    b = em2.find(PurchaseOrder.class, id);

    assertNotNull(a);
    assertNotNull(b);

    assertNotSame(a, b);
    assertTrue(a.equals(b));
    assertTrue(b.equals(a));
    assertEquals(a.hashCode(), b.hashCode());
} finally {
    em1.close();
    em2.close();
}
```

`assertNotSame(a, b)` shows there are **two object references**. Proper identity-based `equals()` allows them to be **equal in the domain**. This test cannot be replaced by calling `find()` twice on the same `EntityManager`, because that usually returns the exact same object and `equals()` passes via `this == other` without testing the ID-based logic.

## 13. Testing Transitivity Across Three Persistence Contexts

A stronger test uses three objects with the same key from **three contexts**:

```java
Long id = createOrder(emf, "PO-TRANSITIVE");

EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();
EntityManager emC = emf.createEntityManager();

try {
    PurchaseOrder a = emA.find(PurchaseOrder.class, id);
    PurchaseOrder b = emB.find(PurchaseOrder.class, id);
    PurchaseOrder c = emC.find(PurchaseOrder.class, id);

    assertNotSame(a, b);
    assertNotSame(b, c);
    assertNotSame(a, c);

    assertTrue(a.equals(b));
    assertTrue(b.equals(c));
    assertTrue(a.equals(c));

    assertTrue(b.equals(a));
    assertTrue(c.equals(b));
    assertTrue(c.equals(a));

    assertEquals(a.hashCode(), b.hashCode());
    assertEquals(b.hashCode(), c.hashCode());
} finally {
    emA.close();
    emB.close();
    emC.close();
}
```

Verification value: `a.equals(b)` and `b.equals(c)` are both `true`, so `a.equals(c)` **must** be `true`. Otherwise, the equality logic violates transitivity. Reverse checks further verify the symmetry contract.

With business-key equality, a similar test can use three new objects with the same immutable key, avoiding inserting multiple rows that violate `UNIQUE`; persist only one object, while the remaining objects can be loaded representations or unpersisted instances depending on the use case.

## 14. Testing Real Entities and Hibernate Proxies

Hibernate can return an incompletely loaded reference via `EntityManager.getReference()` or `Session.getReference()`. Equality must be designed so that **the real object and a proxy with the same identity do not contradict each other**.

```java
Long id = createOrder(emf, "PO-PROXY-101");

EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

try {
    PurchaseOrder actual = em1.find(PurchaseOrder.class, id);
    PurchaseOrder reference = em2.getReference(PurchaseOrder.class, id);

    assertNotNull(actual);
    assertNotNull(reference);

    // If using ID-based equality, expect both directions:
    assertTrue(actual.equals(reference));
    assertTrue(reference.equals(actual));

    assertEquals(actual.hashCode(), reference.hashCode());
} finally {
    em1.close();
    em2.close();
}
```

**This is an integration test**, because proxy behavior depends on Hibernate version, proxy/enhancement configuration, and entity mapping. Never substitute `new PurchaseOrder(...)` for `reference` in a unit test and conclude it is proxy-safe.

Things to observe when testing proxies:

- `getReference()` is not guaranteed to always create a subclass proxy; it may return an already-managed object or use another enhancement strategy.
- Accessing a non-ID property may **initialize the proxy**, emit SQL, or throw `EntityNotFoundException` if the row does not exist.
- `equals()`/`hashCode()` should not traverse LAZY associations or invoke `toString()`/business-data getters just to compare identity.
- Calling `getClass()` directly on a proxy vs. a real entity can return different classes.
- `Hibernate.getClass(proxy)` in some Hibernate versions can trigger initialization; if avoiding SQL is required, use the proxy API suited to your running version and verify via tests.
- You must test `actual.equals(reference)` **and** `reference.equals(actual)`; testing only one direction can hide symmetry bugs.

## 15. Detached and `merge()`: Same Identity, Different Reference

`EntityManager.merge(detached)` **does not turn the passed-in detached object into a managed one**. It returns a managed object representing the merged state:

```java
Long id = createOrder(emf, "PO-MERGE-101");

PurchaseOrder detached;
EntityManager loadEm = emf.createEntityManager();
try {
    detached = loadEm.find(PurchaseOrder.class, id);
} finally {
    loadEm.close();
}

EntityManager mergeEm = emf.createEntityManager();
EntityTransaction tx = mergeEm.getTransaction();

try {
    tx.begin();

    PurchaseOrder managed = mergeEm.merge(detached);

    assertNotSame(detached, managed);
    assertTrue(detached.equals(managed));
    assertTrue(managed.equals(detached));
    assertEquals(detached.hashCode(), managed.hashCode());

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    mergeEm.close();
}
```

Meaning: both represent the same **persistent identity**, so ID-based equality must agree despite different object references and managed/detached states.

**Do not use `merge()` as a "way to assign an ID to a new object" just to get comparable entities.** For transient objects, `merge()` can create a new persistent instance separate from the input object, leading to different test conditions. Distinguish merging a detached entity with an existing ID from merging a transient entity.

## 16. `HashMap` and `HashSet`: Behavior Across States

When objects serve as keys in a `HashMap`, the same hash issues occur:

```java
PurchaseOrder order = new PurchaseOrder("PO-HASHMAP");
Map<PurchaseOrder, String> notes = new HashMap<>();

notes.put(order, "priority");
String before = notes.get(order);

em.persist(order);
em.flush();

String after = notes.get(order);
```

If `hashCode()` changes when the ID is assigned, `after` may be `null`. With a class-constant hash code strategy, both `before` and `after` are `"priority"`.

### 16.1. Test More Than `contains`

A minimal set of expectations as an object transitions from transient to managed:

```java
int hashBefore = order.hashCode();
set.add(order);

em.persist(order);
em.flush();

assertEquals(hashBefore, order.hashCode());
assertTrue(set.contains(order));
assertTrue(set.remove(order));
```

Replace `HashSet` with `HashMap` if the entity is genuinely used as a map key. Failures in `remove()` often surface only during cleanup code, causing object leaks or stale collection updates.

### 16.2. Do Not Mutate a Business Key After Using It as a Hash Key

If equality is based on `orderNumber`, tests around mutating the business key should assert **that the application forbids mutating it**, or that mutations never occur while the object serves as a key. It is best to restrict public APIs and enforce database constraints rather than writing tests expecting `HashSet` to adapt to mutations.

## 17. Consistency Across `flush()`, `clear()`, and Transactions

A test suite can touch these milestones:

```text
new
  → persist
  → flush
  → commit
  → clear/close
  → find in a new EntityManager
  → getReference/proxy
  → merge
```

These milestones do not share the same meaning:

- `persist()` transitions a new entity to managed per JPA rules; the ID may or may not appear yet depending on the generator.
- `flush()` synchronizes pending changes to the database; **does not commit automatically**.
- `commit()` completes the transaction so data becomes visible to other contexts per isolation level.
- `clear()`/`detach()` makes the entity no longer managed in the current persistence context.
- `find()` after `clear()` may instantiate a different object representing the same identity.
- `getReference()` may provide a proxy without reading all columns yet.
- `merge()` returns a managed copy and does not equate the input object with the returned object.

When testing **the same row across multiple contexts**, persist and **commit successfully** before opening another context; if you only `flush()` without committing the transaction, queries from another context may not see the row due to isolation. When using per-test rollback, opening another context also needs a suitable transaction strategy.

## 18. `equals/hashCode` With Composite IDs

Entities using `@EmbeddedId` or `@IdClass` have an additional requirement: **the composite key class must implement equality over its key components**, matching the database key.

Example:

```java
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {

    private Long orderId;
    private Integer lineNo;

    protected OrderLineId() {
    }

    public OrderLineId(Long orderId, Integer lineNo) {
        this.orderId = orderId;
        this.lineNo = lineNo;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderLineId that)) return false;
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(lineNo, that.lineNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNo);
    }
}
```

Test:

```java
OrderLineId a = new OrderLineId(10L, 1);
OrderLineId b = new OrderLineId(10L, 1);
OrderLineId c = new OrderLineId(10L, 1);

assertTrue(a.equals(b));
assertTrue(b.equals(c));
assertTrue(a.equals(c));

assertEquals(a.hashCode(), b.hashCode());
```

Here both `orderId` and `lineNo` are **fully assigned and stable**. When using `@MapsId` to map a parent FK into an `EmbeddedId`, a key component can start out `null` and get populated by Hibernate from the parent after persist/flush. **Never put an `OrderLineId` object with missing components into a `HashMap`/`HashSet` and then mutate the ID field**; the changing-hash risk applies to embeddable IDs as well.

### 18.1. Avoid Comparing Composite Keys via Entity Associations

A portable composite ID class should contain **key values**, rather than relying on `@ManyToOne` inside it to compare via proxies. That can trigger lazy loading, cause cycles if related entities also use associations in equality, and complicate simple key comparisons.

## 19. Do Not Put LAZY Associations and Collections Into `equals`

A dangerous implementation:

```java
@Override
public boolean equals(Object other) {
    if (!(other instanceof Customer that)) return false;

    return Objects.equals(name, that.name)
        && Objects.equals(orders, that.orders);
}
```

Consequences:

1. `orders` is a lazy collection, so comparing can emit SQL or throw `LazyInitializationException` after the session closes.
2. If `Order` references back to `Customer`, Lombok or IDE-generated `equals()` can cause **infinite recursion/`StackOverflowError`**.
3. Mutable collections make equality change after add/remove operations.
4. `hashCode()` can traverse the whole data graph, causing N+1 queries and severe slowdowns.
5. Two objects with the same primary key but differently loaded collections can compare unequal.

**Entity identity equality** usually needs only type + assigned ID, or **an immutable business key**. Never add associations/collections just because an IDE or Lombok suggests "include all fields."

### 19.1. Lombok `@Data` and `@EqualsAndHashCode`

`@Data` includes field-based `equals()`/`hashCode()` generation. On JPA entities with generated IDs, lazy relationships, and mutable fields, that default may not be the desired contract.

If using Lombok, specify the **exact** attributes participating in equality and account for proxies, null IDs, and hash stability. Do not slap `@Data` on an entity and conclude it is right from a unit test on a single managed object.

## 20. Value Comparisons in Business Keys Must Also Be Consistent

Even without proxies or generated IDs, key components can exhibit Java vs. SQL differences.

`BigDecimal` example:

```java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

a.equals(b);           // false: scales differ.
a.compareTo(b) == 0;   // true: numeric values match.
```

If an entity uses a business key containing `BigDecimal` and `equals()` compares with `compareTo() == 0`, **`hashCode()` must be built from a compatibly normalized representation**. You cannot use raw `BigDecimal.hashCode()` for two values treated as equal with different scales, because that violates equal ⇒ same hash.

Similarly:

- Strings may be compared case-insensitively by the database per collation while `String.equals()` is case-sensitive.
- `Timestamp`/`Instant` values may have precision truncated by the database, creating a mismatch between objects before and after persist.
- Approximate `double`/`float` types are generally unsuitable as keys.
- UUIDs/case-insensitive identifiers need a single normalization policy across Java and schema.

**Tests must cover data at the Java ↔ JDBC ↔ SQL boundary**, especially when choosing business keys instead of generated IDs.

## 21. Comparing `getClass()` and `instanceof`: Choose by Domain

Two commonly seen approaches:

```java
// A: strict class check
if (getClass() != other.getClass()) return false;

// B: supertype check
if (!(other instanceof PurchaseOrder)) return false;
```

Neither simple check is universally right:

| Approach | Benefit | Risk |
| --- | --- | --- |
| `getClass()` | Does not treat two different subclasses as the same type | Hibernate proxy subclass can return false despite same row |
| `instanceof` | Usually accepts proxies of the entity | In an entity hierarchy, can treat different subtypes as equal |
| Hibernate proxy-aware persistent type | Compares by mapped class instead of proxy runtime class | Depends on Hibernate API/version and inheritance strategy |
| Business-key equality | Can be stable before persist | Requires a unique, immutable, normalized, proxy-safe key |

In an entity hierarchy, also weigh the **ID uniqueness scope**: subclasses of the same entity root can share keys; independent entity roots can have overlapping numeric IDs. Thus `id=10` on `PurchaseOrder` **does not mean** equal to `id=10` on `Customer`.

Your test suite should include:

```text
PurchaseOrder(id=10) vs PurchaseOrder proxy(id=10)  → true under ID equality
PurchaseOrder(id=10) vs Customer(id=10)             → false
SubtypeA(id=10) vs SubtypeB(id=10)                  → per hierarchy policy, consistent
```

Especially verify symmetry in both directions for every pair.

## 22. Minimal Test Matrix for a Generated-ID Entity

| Case | Object A | Object B | Expected with type + non-null ID strategy |
| --- | --- | --- | --- |
| 1 | `new A(id=null)` | A itself | `equals=true` |
| 2 | `new A(id=null)` | `new B(id=null)` | `equals=false` |
| 3 | `new A(id=null)` | `null` | `equals=false` |
| 4 | A before persist | A after ID assignment | Hash of the **same object** unchanged |
| 5 | A in `HashSet` before persist | A after flush | `set.contains(A)=true` |
| 6 | Managed A | `em.find(A.id)` in same context | Usually same reference |
| 7 | Detached A | Loaded B same ID in another context | Bidirectional `equals=true` |
| 8 | Loaded A | Proxy B same ID | Bidirectional `equals=true`; same hash |
| 9 | A, B, C same ID in different contexts | Compare three pairs | Transitive and symmetric |
| 10 | A same type, different ID from B | B | `equals=false` |
| 11 | A type X, ID=10 | B type Y, ID=10 | `equals=false` if policy separates entity types |
| 12 | Detached A | `merge(A)` returning managed B | Same identity, equality per policy |
| 13 | Managed A | Managed B same ID in another context | No need for `==`; equality per identity |
| 14 | A after remove | Object loaded before remove with same ID | `equals()` may still be true; does not represent DB existence |
| 15 | A in `HashMap` before persist | A after flush | `map.get(A)` still readable |

This table is a **test behavior specification**, not executed test results.

### 22.1. When Do Expectations Differ?

- With **business-key equality**, two transient objects with the same immutable key can compare equal before persisting.
- With **reference equality** (default `Object.equals`), two objects from two persistence contexts are not equal despite sharing a primary key.
- With **assigned UUIDs** from the constructor, the entity has an ID at creation; `id==null` tests do not apply.
- With **composite IDs**, equality and hashing must also verify the ID class, especially when part of the key arrives via `@MapsId`.

Pick **one clear policy** and test against it; never mix expectations from multiple strategies on the same entity.

## 23. Property-Based Tests and Extended Testing

The example tests above use three fixed objects. For systems with many entities/subtypes, **property-based testing** can generate large sets of combinations:

```text
For all non-null x:
    equals(x,x) = true
    equals(x,null) = false

For all pairs x,y:
    equals(x,y) = equals(y,x)

For all triples x,y,z:
    if equals(x,y) and equals(y,z) then equals(x,z)

For all pairs x,y:
    if equals(x,y) then hash(x) = hash(y)

For any entity placed into a Set before persist:
    contains(entity) remains true after persist + flush
```

Do not generate ORM states randomly without control, because tests will easily create transient entities missing constraints, rolled-back transactions, or proxies pointing to non-existent rows. Separate:

1. **Unit property tests** for the Java contract using validly constructed objects.
2. **Integration tests** for the ORM lifecycle and proxies with a real database.
3. **Concurrency tests** when identities/natural keys can be duplicated or modified across multiple transactions.

Libraries like EqualsVerifier can help catch several standard `equals()/hashCode()` bugs, yet **do not replace Hibernate proxy + persist + detach integration tests**. Similarly, JUnit tests passing on H2 do not guarantee ID generation timing/mapping matches production PostgreSQL/Oracle.

## 24. Effective Testing Strategy in a Hibernate Project

A progressive workflow from simple to thorough:

### Step 1 — Write Down the Identity Rules Explicitly

Example:

```text
PurchaseOrder:
    Entity type: PurchaseOrder
    ID: database-generated Long
    Equality: same instance or same type + same non-null ID
    Hash: stable per class from instantiation
```

Or:

```text
Country:
    ID: isoCode assigned at creation
    Equality: same normalized country code
    Hash: based on immutable isoCode
```

### Step 2 — Write Unit Tests for the Java Contract

Verify reflexivity, null handling, symmetry, and transitivity on valid objects; verify equal hashes. Do not test `equals()` in only one direction.

### Step 3 — Test Two Transient Entities

Especially vital for null generated IDs: they must **not** be treated as equal under ID-based equality.

### Step 4 — Test Hash Collections Before and After `persist`

Put objects into `HashSet`/`HashMap` before `persist`, then `flush`. Hash must not change if the entity remains in use as a key. Verify `contains`, `get`, and `remove`.

### Step 5 — Test Multiple Persistence Contexts

Use a committed ID to `find()` from two or three different `EntityManager`s; verify same identity despite different references, symmetry, transitivity, and hashes.

### Step 6 — Test Proxies

Use `getReference` from another context and test both directions; observe whether equality unexpectedly initializes the proxy. Also test closed-session cases if the equality policy expects not needing to load beyond the ID.

### Step 7 — Test Detached and `merge`

Verify `merge()` returns a managed copy with a different reference yet the same identity, while the input object remains detached. With `@EmbeddedId`, verify the key is stable before serving as a hash key.

### Step 8 — Test Inheritance and Edge-Case Data

Include pairs of different types sharing an ID, composite IDs, business keys with mixed case, `BigDecimal` with differing scales, or differing timestamp precisions.

### Step 9 — Test Against a Production-Like Database and Mapping

Run on a DBMS/driver matching production, because ID generation behavior and data types can differ across databases. Verify schema constraints and actual flush timing.

## 25. Common Misconceptions

**"Two `find()` calls with the same ID always return the same Java object."** The identity map guarantee holds only within **the same persistence context**. Two contexts can create two objects with different references.

**"Having `@Id` makes Hibernate automatically override `equals()`."** No. JPA/Hibernate does not write an `equals()/hashCode()` policy for your Java entities.

**"Null IDs on two new entities mean the two entities are equal."** No, if the equality strategy is based on generated IDs. `null` is not a key representing a row.

**"Hash code should always come from the ID because the database uses the PK."** Not if the ID is assigned after the object has already entered a `HashSet`/`HashMap`.

**"Testing `a.equals(b)` already tests symmetry."** No; you must also test `b.equals(a)`.

**"Same hash code means equals is true."** False. Hash collisions are valid.

**"An entity proxy with a different `getClass()` from the real entity is definitely a different entity."** False; a proxy usually represents the same persistent identity.

**"Comparing all fields makes equals more accurate."** No; mutable/lazy/association fields can make equality unstable and emit SQL.

**"After `merge()`, the detached object becomes managed."** False; `merge()` returns a managed object, while the input object retains its detached state.

**"`flush()` has committed, so it can be loaded from another context."** False; commit depends on transactions and isolation. Never rely on uncommitted data for cross-context comparisons.

**"Two objects being equals true means the row still exists in the database."** No; equality is a Java rule and does not verify existence, soft-delete state, or transactions.

## 26. Scenario Exercises

### Scenario A — Two New `Order`s

```java
Order a = new Order();
Order b = new Order();
```

Both IDs are null. Their `equals` method is `Objects.equals(id, other.id)`. What result is wrong?

**Answer:** `a.equals(b)` will return true even though they are two different objects. An `id != null` guard is needed when using generated-ID equality, outside the `this == other` case.

### Scenario B — `HashSet` After Persisting

An object's `hashCode()` returns `id.hashCode()` when ID is non-null, and `0` before persisting. `set.contains(entity)` is false after flush. Cause?

**Answer:** The object was placed into the old hash bucket while its ID was null; the hash changed when the provider assigned the ID. Use a hash that is stable from when the object enters the collection, or avoid using entities with unstable IDs as hash keys.

### Scenario C — JPA Context Identity

```java
Entity x = em.find(Entity.class, 5L);
Entity y = em.find(Entity.class, 5L);
```

Should this case serve as proof of proper equality across two contexts?

**Answer:** No. Within one persistence context, `x` and `y` usually share the same reference. Even default `Object.equals()` passes; you must load from another context to test ID-based equality.

### Scenario D — Symmetry With Subclasses

The base class compares using `instanceof Base`, while a subclass requires `instanceof Subclass` and adds a field. What can happen?

**Answer:** `base.equals(subclass)=true` yet `subclass.equals(base)=false`. A shared equality policy for the hierarchy and bidirectional tests are required.

### Scenario E — Three Contexts

Three instances A, B, C of the same entity ID are loaded in three contexts. `A.equals(B)=true` and `B.equals(C)=true`, yet `A.equals(C)=false`. What bug is this?

**Answer:** Violation of **transitivity**. Investigate type checks, IDs, proxies, subclasses, and mutable fields participating in comparisons.

### Scenario F — Hibernate Proxy

`actual.getClass()` differs from `proxy.getClass()` even for the same row. Should `equals` immediately return false?

**Answer:** Not if the policy is persistent-identity equality. Compare types in a proxy-aware way and test symmetry and absence of unexpected SQL against a real Hibernate configuration.

### Scenario G — Merging Detached

`managed = em.merge(detached)` returns a different reference. How should ID-based equality behave?

**Answer:** If both share the same persistent type and the same non-null ID, `detached.equals(managed)` and the reverse must be true; their hashes must also be equal per the contract.

### Scenario H — Mutable Business Key

An entity uses `email` for equality/hashing, yet email can be edited while the entity sits in a `HashSet`. What is the risk?

**Answer:** Changing the hash causes `contains/remove` to fail. Either use a genuinely immutable business key or change the identity/collection strategy.

### Scenario I — Same PK Across Two Entity Types

Are `Customer(id=10)` and `PurchaseOrder(id=10)` equal?

**Answer:** No under an entity-type + ID strategy. Equal numeric IDs in two different entity roots do not make two objects represent the same persistent identity.

### Scenario J — Composite ID and `@MapsId`

An `OrderLineId` is placed into a `HashMap` while `orderId=null`, and Hibernate later populates `orderId=200`. Result?

**Answer:** If `OrderLineId.hashCode()` depends on `orderId`, the key's hash changes and lookups can fail. Use composite IDs as map keys only after all key components are populated, or use a normalized immutable key snapshot.

## 27. References

- [Java SE `Object.equals()` and `hashCode()`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Object.html): reflexive, symmetric, transitive, consistent contract and equals/hash relationship.
- [Hibernate ORM User Guide — Implementing equals() and hashCode()](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#mapping-model-pojo-equalshashcode): examples of business keys, generated IDs, and hash collections.
- [Hibernate ORM 7.2 User Guide](https://docs.hibernate.org/orm/7.2/userguide/html_single/): entity model, persistent identity, equality, proxies, and lifecycle; consult the sections matching your version.
- [Hibernate Javadoc — `HibernateProxy`](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/proxy/HibernateProxy.html): how to recognize proxies and access the lazy initializer.
- [Jakarta Persistence Specification 3.2](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): entity identity, lifecycle (`persist`, `merge`, `detach`), primary keys, and composite identifiers.
- [Jakarta Persistence API `EntityManager`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/entitymanager): `find`, `getReference`, `persist`, `flush`, `clear`, `merge`.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): structuring unit/integration tests, assertions, and test fixture lifecycles.

## Conclusion

Correct `equals()`/`hashCode()` in Hibernate is not just comparing whether two objects share the same ID after database saving. You must define policies for **reference identity, persistent identity, and business equality**, and then test **reflexivity, symmetry, transitivity, consistency, and the hash code contract**.

For entities with **generated IDs**, two different objects both with `id=null` must not be equal by default; simultaneously, `hashCode()` must not change after persist if the entity is already inside a `HashSet`/`HashMap`. For objects from **different persistence contexts**, detached/managed instances, and proxies, test symmetry and transitivity using distinct-reference instances sharing the same persistent identity. For **business keys** or **composite IDs**, use only stable, normalized key components consistent with the database.

A suite of unit tests for the Java contract combined with integration tests covering **new → persist → flush → commit → detach → find/getReference → merge** will uncover bugs that testing a single managed entity within one `EntityManager` usually misses.
