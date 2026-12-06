# Distinguishing Java Reference Identity, Persistence Identity, and Business Value Equality

In Hibernate ORM, two Java variables can point to **the same object in memory**, or to **two different objects representing the same database record**, or to **two different records that share the same business values**. These three situations correspond to three concepts: **object identity**, **persistence identity**, and **business/value equality**. They may coincide in a specific case, but they should not be treated as the same thing.

Properly distinguishing these three concepts helps explain why:

- `a == b` is true when reading the same entity twice within one persistence context, but can be false when reading the same row in two different `Session`s.
- Two objects with `id = 42` can represent the same record, even though they are not the same Java object.
- Two customers with the same name are still two different entities if they have two different primary keys.
- A new, unsaved entity has `id = null`; if `equals()` is implemented using only `Objects.equals(id, other.id)`, multiple different new entities will be treated as equal.
- Putting an entity with an auto-generated key into a `HashSet` and then persisting it can cause `contains()` to fail if `hashCode()` changes after the ID is assigned.
- Hibernate proxies, `merge()`, detached state, and multiple persistence contexts make how you compare entities an architectural decision, not just a matter of `equals()` syntax.

> **Scope:** This article uses Jakarta Persistence (`jakarta.persistence`), Hibernate ORM 6.x, and Java 17+ in examples that use records. Hibernate 5 uses `javax.persistence`. Examples involving `Session`, `@NaturalId`, and `HibernateProxy` are Hibernate-specific capabilities; when targeting another JPA provider, portability must be considered. This article focuses on identity and comparison rules and does not assume that every `equals()/hashCode()` implementation fits every entity.

## 1. Three Different Questions About the Same Two Objects

Suppose we have two variables `a` and `b` holding `Customer` entities.

| Question | Concept | Common Check | Meaning |
|---|---|---|---|
| Do both variables point to the **exact same Java object**? | **Java reference identity** | `a == b` | Both references point to the same instance in the JVM. |
| Do both entities represent the **same persisted identifier**? | **Persistence identity** | Compare entity type/scope and `@Id` per mapping | The same identity used by the ORM/database to identify a record. |
| Do both objects have the **same business values** according to domain rules? | **Business equality** | Compare selected business attributes | For example, the same normalized email, same product code per tenant, or same display name; rules depend on the domain. |

An easy-to-visualize example:

~~~text
Java heap                         Database

a ---> Customer object #A -------+
       id=42, name="Lan"          |
                                  +---- customer(id=42, name="Lan")
b ---> Customer object #B -------+
       id=42, name="Lan"

a == b            -> false  (two Java objects)
same persisted ID -> true   (same Customer #42)
same name         -> true   (same value for one field)
~~~

Another example:

~~~text
c ---> Customer object #C -------> customer(id=43, name="Lan")

a == c             -> false
same persisted ID  -> false  (42 differs from 43)
same display name  -> true   ("Lan" is the same)
~~~

In these two examples, "same name" is a **very weak** criterion for business value equality. If the business defines a customer by another code, the equality criterion must follow that rule. Hibernate cannot infer every business rule solely from field names.

## 2. Java Reference Identity: What Does `==` Compare?

In Java, for two reference-type variables, the `==` operator checks whether they point to the **same instance**. It does not compare all fields and does not access the database.

~~~java
Customer a = new Customer("lan@example.com", "Lan");
Customer b = a;
Customer c = new Customer("lan@example.com", "Lan");

System.out.println(a == b); // true
System.out.println(a == c); // false
~~~

`a` and `b` point to the same object; `c` was created by a separate `new` call even though the email/name strings are the same. Any change through `a` is visible through `b` because there is actually only one object:

~~~java
a.rename("Lan Nguyen");
System.out.println(b.getDisplayName()); // Lan Nguyen
~~~

This is a property of the **Java heap**, independent of Hibernate, transactions, or the database.

### `==` and `equals()` Do Not Serve the Same Purpose by Default

~~~java
String first = new String("BOOK");
String second = new String("BOOK");

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
~~~

`String.equals()` compares string contents, and `String` is an immutable value type with clear semantics. A JPA entity typically has a lifecycle, a DB identifier, and relationships to other entities, so you should not copy the "all fields equal means `equals()` is true" mindset from `String` over to entities.

### `System.identityHashCode()` Is Also Not a Primary Key

`System.identityHashCode(object)` returns a hash code based on object identity according to the JVM mechanism, not the `@Id` value, and it is not guaranteed to be unique across all objects. Two different objects can have an identity hash collision. It can be useful when debugging reference identity, but it must never be stored as a foreign key or business identifier.

## 3. Persistence Identity: What Identifier Does Hibernate Use to Recognize an Entity?

An entity annotated with `@Entity` has an identity determined by its mapping, typically consisting of:

1. The corresponding **entity type/entity hierarchy**.
2. The **identifier** mapped by `@Id` or `@EmbeddedId`/`@IdClass`.
3. The relevant **persistence scope**, such as tenant/database/schema when a multi-tenant model has separate ID spaces.

Given the table:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(200) NOT NULL UNIQUE,
    display_name VARCHAR(150) NOT NULL,
    version BIGINT NOT NULL
);
~~~

row:

~~~text
id | email            | display_name | version
---+------------------+--------------+--------
42 | lan@example.com  | Lan          | 3
~~~

then `customer.id = 42` is the primary key identifying the row; email is a **candidate/natural key** if considered unique by the schema; display name is simply a non-unique business field.

In Hibernate, two `Customer` objects with the same ID `42` are understood as having the **same persistent identity** within the same identification domain, even if they currently hold different `displayName` values because they were loaded at different times.

### A Sample Entity

~~~java
import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(
    name = "customer",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customer_email",
        columnNames = "email"
    )
)
@SequenceGenerator(
    name = "customer_id_gen",
    sequenceName = "customer_seq",
    allocationSize = 1
)
public class Customer {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "customer_id_gen"
    )
    private Long id;

    @Column(name = "email", nullable = false, length = 200)
    private String email;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected Customer() {} // JPA requires a no-arg constructor

    public Customer(String email, String displayName) {
        this.email = Objects.requireNonNull(email);
        this.displayName = Objects.requireNonNull(displayName);
    }

    public Long getId() { return id; }
    public String getEmail() { return email; }
    public String getDisplayName() { return displayName; }

    public void rename(String newName) {
        this.displayName = Objects.requireNonNull(newName);
    }
}
~~~

In this version of the class, we **have not overridden `equals()/hashCode()` yet**, because we want to observe the difference between default reference comparison and persistence identity comparison. Later sections cover the options for implementing equality.

Example corresponding PostgreSQL sequence declaration:

~~~sql
CREATE SEQUENCE customer_seq START WITH 1 INCREMENT BY 1;
~~~

### Having an ID Value Does Not Prove the Row Is Committed

With `SEQUENCE`, Hibernate may allocate the ID during `persist()` before the insert; with `IDENTITY`, the ID is usually returned by the DB after the insert, but the transaction may not be committed yet. Therefore:

~~~java
entityManager.persist(customer);
Long id = customer.getId();
~~~

`id != null` usually indicates that an identifier already exists in memory, **not a guarantee that the row has been committed**. When a transaction rolls back, the ID may still remain on the Java object while the corresponding row no longer exists in the database.

## 4. Business Value Equality: You Must Clearly Define What "Same" Means

Entity fields represent different kinds of information:

- **Technical/PK key:** `id = 42`, used for FK relationships, queries, and persistence identity.
- **Business/natural key:** `email = "lan@example.com"`, if the business/schema defines email as unique within some scope.
- **Descriptive value:** `displayName = "Lan"`, not necessarily unique and subject to frequent change.

Two customers with the same name:

~~~java
Customer lanA = new Customer("lan.a@example.com", "Lan");
Customer lanB = new Customer("lan.b@example.com", "Lan");

boolean sameName = lanA.getDisplayName()
    .equals(lanB.getDisplayName()); // true
~~~

`sameName` being true does not mean the two people are the same customer entity. When persisted, the database can assign two different IDs.

### Business Keys Can Have a Scope

A product code `SKU-001` may be unique within a single store but exist across multiple tenants:

~~~text
tenant_id | product_id | sku
----------+------------+--------
10        | 1001       | SKU-001
20        | 1002       | SKU-001
~~~

In this business domain, **`(tenant_id, sku)`** is the unique business key, not `sku` alone. If you compare values by `sku` while ignoring the tenant, two different products could be mistaken for one.

Another principle: **normalization**. Emails may need whitespace trimming or case conventions according to business rules or DB collation; however, you must not assume all email addresses are case-insensitive by default in every system. If a business key is defined via a normalized value, storage and comparison must use the same rules as the database unique constraint.

### Business Keys Can Change

Email is an easy-to-understand example, but in many systems customers can change their email. In that case, email is not a suitable immutable key for every `equals()/hashCode()`. A business key used for entity equality needs to be evaluated for stability throughout the object's lifecycle, not just uniqueness at the current point in time.

## 5. Scenario Matrix: Three Types of "Sameness" Can Diverge

| Scenario | `a == b` | Same persistence identity? | Same business value? |
|---|---|---|---|
| `b = a`, both point to one object | **Yes** | Yes if the object has its corresponding mapped identity; transient object has no persisted identity yet | Same current values because it is one object. |
| Two `find(Customer.class, 42L)` calls in the same persistence context | Usually **yes** | **Yes** | Values loaded in the same instance are identical at comparison time. |
| Loading customer #42 in two different sessions | Usually **no** | **Yes** | May be the same or different depending on snapshot, transaction, and load time. |
| Two customers with IDs #42 and #43, same display name | **No** | **No** | **Yes** by display-name criterion. |
| Two new transient customers, same email | **No** | No database identity assigned yet | Yes by email, even if the schema may not allow persisting both. |
| Detached entity #42 and managed entity #42 after `merge()` | Possibly **no** | **Yes** | May match at a point in time, though their states can diverge later. |

Answers to "same business value" are only meaningful once you define the **set of fields and domain rules**. Whether two customers with the same name but different emails are "equal" depends on whether you are asking "same name" or "same customer by email."

## 6. Persistence Context: Why Reading a Row Twice Usually Returns the Same Object

A Hibernate `Session` or JPA `EntityManager` manages a **persistence context** (first-level cache/identity map). Within that context, the ORM keeps one managed instance per entity identity, avoiding creating multiple independent managed objects for the same row.

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

Customer a = entityManager.find(Customer.class, 42L);
Customer b = entityManager.find(Customer.class, 42L);

System.out.println(a == b); // typically true
System.out.println(entityManager.contains(a)); // true

tx.commit();
~~~

If customer #42 exists and the context is not cleared or detached between the two calls, Hibernate usually returns the same reference. The second lookup typically needs no extra `SELECT` because the identity map already holds the managed entity.

~~~mermaid
flowchart LR
    A["find(Customer, 42)"] --> C["Persistence Context"]
    B["find(Customer, 42) 2nd call"] --> C
    C --> D["Identity key: Customer / 42"]
    D --> E["Managed Customer object #A"]
~~~

This is why a managed entity can be modified in memory and read back from the context with its updated state, even when the SQL `UPDATE` has not yet been flushed to the DB.

### An HQL Query Also Uses Managed Identity

~~~java
Customer a = entityManager.find(Customer.class, 42L);

Customer b = entityManager.createQuery(
    "select c from Customer c where c.id = :id",
    Customer.class
).setParameter("id", 42L)
 .getSingleResult();

System.out.println(a == b); // typically true if in the same managed context
~~~

The query may execute SQL, but when materializing the result, Hibernate references the already-managed entity if that identity is already in the persistence context. **A query returning an entity** differs from a projection returning a DTO or scalar: a DTO is a new object constructed per the constructor/projection rule and does not necessarily use the entity identity map.

### Limits of the Guarantee

Do not build an application that relies absolutely on `==` to confirm two entities represent the same database row. Proxy/lazy reference techniques, bytecode enhancement, and provider-specific behavior can make reference/concrete class observation differ from intuition. The important guarantee is that Hibernate **does not manage two independent entity states for the same entity key in a normal persistence context**; business logic should compare identity explicitly when crossing multiple contexts.

## 7. Two Different Sessions: Same Row, Usually Different Java Instances

The first-level cache belongs to each persistence context. Two Hibernate sessions do not share identity map instances:

~~~java
Customer first;
Customer second;

try (Session s1 = sessionFactory.openSession();
     Session s2 = sessionFactory.openSession()) {
    first = s1.find(Customer.class, 42L);
    second = s2.find(Customer.class, 42L);
}

System.out.println(first == second); // typically false
System.out.println(first.getId().equals(second.getId())); // true
~~~

The example assumes customer #42 exists and the mapping has an ID of type `Long`. In real code, read transactions should be managed appropriately for the database/configuration, and null checks are needed before dereferencing if the row might not exist.

~~~text
Session A                        Session B
IdentityMap A                    IdentityMap B
Customer/42 -> Java #A           Customer/42 -> Java #B
                    \            /
                     \          /
                    database row #42
~~~

**The second-level cache does not change this rule.** If Hibernate's second-level cache is enabled, sessions can reuse cached state data, but each persistence context still manages its own entity instances. Do not expect `s1.find(...) == s2.find(...)` just because a shared cache exists.

### State Can Differ

~~~text
T1: Session A loads #42, displayName = "Lan"
T2: Another transaction updates #42, displayName = "Lan Nguyen", then commits
T3: Session B loads #42, displayName = "Lan Nguyen"
~~~

Both Java objects represent the **same persistence identity**, yet `displayName` can differ at comparison time due to caching and transaction isolation. This is a clear example showing that **having the same ID does not mean all current fields are equal**.

If the application needs the latest DB state, it must consider transaction isolation, refresh/reload, caching, and optimistic locking, not just compare IDs.

## 8. How Do Transient, Managed, Detached, and Removed Affect Comparison?

Entities have lifecycle states:

| State | Meaning | `@Id`/comparison notes |
|---|---|---|
| **Transient/new** | New Java object, not yet managed by Hibernate | Generated ID is usually `null`; two transient objects both with `null` do not share a persistence identity. |
| **Managed** | Managed by a persistence context | Hibernate tracks ID, dirty state, snapshot; repeated lookups usually return the managed instance via identity map. |
| **Detached** | Previously managed, now separated from the context | Still holds its ID, but modifying the object is not automatically flushed to the DB; multiple detached/managed copies with the same ID can exist in the JVM. |
| **Removed** | Marked for deletion in the context | The ID may still be present on the object even though the row is about to be deleted; an in-memory identity does not guarantee the row still exists after commit. |

~~~java
Customer customer = new Customer("a@example.com", "A");
System.out.println(customer.getId()); // usually null before persist

entityManager.persist(customer);      // managed, may be assigned an ID
entityManager.flush();                // writes SQL if needed

entityManager.detach(customer);       // detached
customer.rename("Updated locally");   // not automatically written to DB
~~~

Checking `customer.getId()` alone does not tell you whether the object is managed or detached. To check whether a specific instance is managed by the current context, use `entityManager.contains(customer)`; even if its ID matches another managed instance, a detached instance does not automatically become managed because of that.

### After Rollback an Object Can Have an ID Without a Row

With a generator like a sequence, an entity assigned `id = 120` in a transaction that later rolls back can still carry ID 120. Therefore, comparing IDs to determine whether "two objects represent the same persisted record" must assume the record actually exists/is confirmed. **An assigned key value** and **a committed row** are two different conditions.

## 9. `merge()`: Same Identifier, but the Original Object Does Not Become Managed

This is where many developers confuse the three types of identity:

~~~java
Customer detached = loadCustomerInPreviousSession(42L);
// previous session is closed; detached has id=42

EntityTransaction tx = entityManager.getTransaction();
tx.begin();

Customer managed = entityManager.merge(detached);

System.out.println(detached == managed); // typically false
System.out.println(
    detached.getId().equals(managed.getId())
); // true if same persistent identity

managed.rename("Lan Updated");
tx.commit();
~~~

`merge()` **copies the state of the detached object into the corresponding managed instance** or creates an appropriate managed copy; it **returns the managed instance**. The detached instance passed in does not become managed simply by calling `merge()`.

If the persistence context already contains `Customer#42`, Hibernate typically uses that existing managed instance as the target receiving the state. If it is not present yet, Hibernate may load the row or create a managed instance, depending on mapping and state. Thus `managed == detached` is not a criterion for confirming a successful merge.

### Common Mistake

~~~java
entityManager.merge(detached);
detached.rename("New name after merge");
tx.commit();
~~~

Modifying `detached` after calling merge may not be tracked. Use the return value instead:

~~~java
Customer managed = entityManager.merge(detached);
managed.rename("New name after merge");
tx.commit();
~~~

If you want to compare the entity before and after merge, compare persistence identity when needed or observe the state of the managed instance; do not use `==` between detached and managed as a business condition.

### `persist()` Differs From `merge()`

`persist()` is for new entities under JPA semantics; `merge()` is for copying state into an appropriate managed entity. Do not call `persist()` on a detached entity with an ID expecting Hibernate to "recognize it as the same row and update it" in all cases; you may encounter a detached entity error or duplicate key error.

## 10. Default `Object.equals()`: When Is It Appropriate?

If an entity does not override `equals()`, it inherits `Object.equals()` and `Object.hashCode()`. The default semantics of `equals()` align with reference identity: equal only when it is the same object.

~~~java
Customer a = new Customer("a@example.com", "A");
Customer b = new Customer("a@example.com", "A");

System.out.println(a.equals(b)); // false if not overridden
System.out.println(a == b);      // false
~~~

For entities that only pass through **a single transaction/persistence context** and are not used as keys/elements in collections needing deduplication across multiple contexts, the default can be simple, stable, and free of hash code bugs caused by generated IDs.

Drawback: two detached objects or one detached and one managed entity with the same ID will evaluate `equals() == false` despite having the same persistence identity. When the application uses `Set<Customer>` or compares objects across service/serialization boundaries, this may not match expectations.

### There Is No Rule That "Every JPA Entity Must Override equals"

Whether to override depends on how the domain uses the entity and what collections/APIs require. An entity that does not override `equals` is still a valid entity, and Hibernate still recognizes it by `@Id` and the persistence context. **Hibernate does not rely on `Customer.equals()` itself to decide everything about primary keys in the identity map.**

Conversely, when you choose to override it, you must preserve Java's `equals()/hashCode()` contract and avoid conflicts with proxies, inheritance, ID generation, and mutable business state.

## 11. Three Strategies for Writing `equals()/hashCode()` on an Entity

| Strategy | Equality Definition | Strengths | Risks |
|---|---|---|---|
| **Keep default reference equality** | Only the same Java instance is equal | Simple, stable hash, few lazy side effects | Copies of the same DB row from different sessions are not equal. |
| **Compare persistent ID** | Same entity type/identity scope and non-null `@Id` | Makes sense when frequently comparing entities across contexts | ID generated after persist; must handle transient null, stable hash, and proxies. |
| **Compare immutable business key** | Same stable, properly scoped business key | Can compare entities even while transient; stable hash if key is immutable | Key must be unique/immutable per domain; proxy may trigger load; complex migration/business rules. |

**Do not compare all fields by default.** An entity has bidirectional relationships, lazy collections, version, lastUpdated, editable values, and so on. Comparing all fields is both expensive and causes equality to change over time.

In the following sections, we examine concrete implementations and the limitations of each approach.

## 12. Anti-Pattern: Comparing `@Id` With `Objects.equals()` Without a Null Check

A commonly seen implementation:

~~~java
@Override
public boolean equals(Object other) {
    if (!(other instanceof Customer customer)) return false;
    return Objects.equals(id, customer.id);
}

@Override
public int hashCode() {
    return Objects.hashCode(id);
}
~~~

First problem: two different transient entities usually both have `id = null`:

~~~java
Customer a = new Customer("a@example.com", "A");
Customer b = new Customer("b@example.com", "B");

// id of both a and b is null:
// Objects.equals(a.id, b.id) == true
~~~

If `equals()` returns true, a `HashSet` may keep only one of the two new customers:

~~~java
Set<Customer> customers = new HashSet<>();
customers.add(a);
customers.add(b);
// May contain only 1 element if equals() handles null IDs improperly.
~~~

Second problem: a `hashCode()` derived from the ID changes when Hibernate assigns the ID. This violates the stability assumption of hash-based collections while the object is a member of them.

### Required Rule for Generated-ID Equality

A transient object **must not be considered equal to another transient object just because both `id`s are null**. Once an identifier exists, ID-based equality must check the appropriate type/scope. `hashCode()` must remain stable when the ID transitions from null to a generated value.

## 13. Example of Generated-ID Equality With a Stable Hash Code

This is **one practical option** for an entity without entity subclasses and with a provider-assigned ID. It reflects these goals:

- Same reference is equal.
- Two different new entities with `id = null` are not equal.
- Two instances of the same concrete persistent type and non-null ID are equal.
- `hashCode()` does not change when Hibernate assigns the ID.
- Hibernate proxy classes are handled in a way that reflects the persistent class rather than the Java proxy subclass.

~~~java
import java.util.Objects;
import org.hibernate.proxy.HibernateProxy;

@Entity
@Table(name = "customer")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    // Other fields/methods as in the sample entity section...

    public Long getId() { return id; }

    private static Class<?> persistentClass(Object object) {
        if (object instanceof HibernateProxy proxy) {
            return proxy.getHibernateLazyInitializer()
                        .getPersistentClass();
        }
        return object.getClass();
    }

    private static Object identifier(Customer entity) {
        if (entity instanceof HibernateProxy proxy) {
            return proxy.getHibernateLazyInitializer()
                        .getIdentifier();
        }
        return entity.getId();
    }

    @Override
    public final boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Customer that)) return false;
        if (persistentClass(this) != persistentClass(that)) return false;

        Object thisId = identifier(this);
        Object thatId = identifier(that);
        return thisId != null && Objects.equals(thisId, thatId);
    }

    @Override
    public final int hashCode() {
        return persistentClass(this).hashCode();
    }
}
~~~

**Explanation of each decision:**

1. `this == other` quickly handles the same-object case, even when transient.
2. `instanceof Customer` rejects objects not belonging to the entity type being compared; in models with complex inheritance, separate class-equality rules must be designed.
3. `persistentClass(...)` uses Hibernate proxy metadata to determine the entity class the proxy represents, avoiding directly comparing the proxy subclass's `getClass()` with the regular entity class.
4. `identifier(...)` reads the proxy's identifier via the lazy initializer; for normal entities it reads the getter.
5. `thisId != null` prevents two transient instances with null IDs from being treated as equal.
6. `hashCode()` is based on the persistent class rather than the ID, which changes from null to a number.

In this example, every persisted `Customer` has the same hash code if they share the same entity class. That is **valid** under the Java contract (equal objects must have the same hash; unequal objects are allowed to collide), though hash-based collection performance can degrade if it holds very many entities of the same class. Measure according to actual usage; not every application should copy this exact formula.

### Notes on Proxies and Hibernate Versions

`HibernateProxy` is a Hibernate-specific API. Calling `getIdentifier()` on a proxy may exhibit initialization behavior depending on JPA proxy compliance settings; accessing an entity through a proxy also has limitations with mapping/inheritance. When portable JPA is needed, you cannot assume this class exists on another provider. The approach above is **an intentional example**, not a standard JPA contract for every kind of hierarchy.

### Notes on Inheritance

If `Customer` is the root of a hierarchy, comparing the exact concrete class may require handling two proxies/instances viewed at different levels according to the same hierarchy entity identity semantics. Do not arbitrarily write class comparison or `instanceof` formulas across root and subtype and end up with an asymmetric `equals()`. The next section explains further.

## 14. The Java `equals()/hashCode()` Contract

If you override equality, you must obey:

| Property | Requirement |
|---|---|
| **Reflexive** | `a.equals(a)` is always true for a non-null object. |
| **Symmetric** | `a.equals(b)` and `b.equals(a)` yield the same result. |
| **Transitive** | If `a.equals(b)` and `b.equals(c)`, then `a.equals(c)`. |
| **Consistent** | While the information used for comparison does not change, results must remain consistent across multiple calls. |
| **Non-null** | `a.equals(null)` must be false. |
| **Hash contract** | If `a.equals(b)` is true, then `a.hashCode() == b.hashCode()`. |

Violating the contract causes bugs in `HashMap`, `HashSet`, and many Java Collection algorithms, even when ORM code still runs.

### An Asymmetry Bug Caused by Inheritance

Suppose:

~~~java
class BaseEntity {
    Long id;

    @Override
    public boolean equals(Object o) {
        if (!(o instanceof BaseEntity b)) return false;
        return id != null && id.equals(b.id);
    }
}

class SpecialEntity extends BaseEntity {
    String specialCode;

    @Override
    public boolean equals(Object o) {
        if (!(o instanceof SpecialEntity s)) return false;
        return super.equals(s)
            && Objects.equals(specialCode, s.specialCode);
    }
}
~~~

`BaseEntity.equals(special)` can be true by ID, yet `SpecialEntity.equals(base)` is false because base is not a subtype. This violates symmetry. If JPA inheritance is used, unify a single equality definition across the hierarchy and account for Hibernate proxy behavior.

A simple design is often **not to use entity inheritance merely to reuse equals**, or to use a root entity with consistent identity logic. If a shared base class is needed, clearly restrict which classes share an identity namespace and how subtypes are distinguished.

## 15. Proxies: Same Record Does Not Mean Same Java Runtime Class

Hibernate can create a lazy proxy when calling `getReference()` or accessing an association:

~~~java
Customer reference = entityManager.getReference(Customer.class, 42L);
Customer loaded = entityManager.find(Customer.class, 42L);
~~~

Within the same persistence context, Hibernate typically connects both operations to the same managed identity. However, `reference.getClass()` may return a **proxy subclass**, whereas the original class is `Customer.class`; behavior can differ when Hibernate uses bytecode enhancement or when a provider does not create proxies that way.

~~~java
System.out.println(reference.getClass() == Customer.class);
// May be false because Hibernate generates a proxy subclass.
~~~

This is why writing:

~~~java
if (getClass() != other.getClass()) return false;
~~~

can cause two representations of the same persistent identity to be treated as different classes.

### `Hibernate.getClass()` and Proxy Initialization

Hibernate provides `Hibernate.getClass(object)` to obtain the effective persistent class, but depending on the version it may initialize the proxy or issue extra queries. The `HibernateProxy.getHibernateLazyInitializer().getPersistentClass()` approach in the earlier example avoids relying purely on the proxy subclass's `getClass()`, though it remains a Hibernate-bound API. In particular, do not rely on class comparisons to perform business queries by subtype; in JPQL, use `TYPE()` when filtering on the DB.

### Two Entities With the Same ID in Different Hierarchies

Comparing the numeric `id` alone is insufficient if:

~~~text
Customer(id=1)
PurchaseOrder(id=1)
~~~

Two entity types can have the same numeric key in **two separate tables** and definitely do not share the same persistent identity. This is why generated-ID equality must consider **entity type/namespace**, not compare raw `id` alone.

In `@Inheritance`, multiple subtypes of the same root can share an identity namespace. When designing class-based equality, consider the root type, concrete subtype, and how Hibernate guarantees a row belongs to a specific subtype; do not blindly compare arbitrary classes that happen to share an `id`.

## 16. The `HashSet` Issue When ID Changes After Persist

Suppose `hashCode()` is written as:

~~~java
@Override
public int hashCode() {
    return Objects.hashCode(id);
}
~~~

And then the entity is put into a hash-based collection before persisting:

~~~java
Customer customer = new Customer("a@example.com", "A");
Set<Customer> set = new HashSet<>();

set.add(customer);             // id is currently null
entityManager.persist(customer); // id may be generated here

System.out.println(set.contains(customer)); // may be false
~~~

Because `HashSet` places the object into a bucket based on its hash at `add()` time, and then `hashCode()` changes when the ID is assigned, `contains()` may look in the wrong bucket. Even though `set.add(customer)` succeeded, the collection no longer behaves as expected.

### Ways to Avoid This

**Option 1:** Keep the default reference-based equality when deduplication across contexts is not needed. `Object.hashCode()` is stable per object during normal usage.

**Option 2:** If using generated-ID equality, use a **stable hash code** that does not change when the ID is assigned, such as the constant/class-based hash shown earlier. Then a transient object can already be in the Set before persist and `contains()` will still find it.

**Option 3:** If there is an **immutable natural key** assigned before the entity enters the Set, you can define equality/hash on that key, provided the key is unique and is not mutated.

Note: Do not convert the entire domain model to `Set`s just to deduplicate database records. For operations needing lookup by identity, a `Map<EntityId, Entity>` using a stable ID key can be clearer, especially when entities are not yet persisted.

## 17. Natural/Business Key: When Is It Suitable for Equality?

A natural key is a business-meaningful value used to identify an object, such as an ISO country code, an immutable organizational unit code within a system, or a stable product code within a tenant.

Hibernate provides the `@NaturalId` annotation:

~~~java
import jakarta.persistence.*;
import org.hibernate.annotations.NaturalId;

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
    @Column(
        name = "iso_code",
        nullable = false,
        updatable = false,
        length = 2
    )
    private String isoCode;

    @Column(nullable = false)
    private String name;

    protected Country() {}

    public Country(String isoCode, String name) {
        this.isoCode = java.util.Objects.requireNonNull(isoCode);
        this.name = java.util.Objects.requireNonNull(name);
    }

    public String getIsoCode() { return isoCode; }
}
~~~

In this example, `isoCode` is an **immutable** business key after creation. If every `Country` row always has a normalized ISO code, is unique in the DB, and does not change, comparing equality by `isoCode` can work even when the object is not yet persisted.

Conceptual example:

~~~java
Country a = new Country("VN", "Viet Nam");
Country b = new Country("VN", "Vietnam");

// If Country equality is defined by isoCode:
// a.equals(b) -> true, even though a != b and both a/b are transient.
~~~

This is a **domain decision**: two objects with the same natural key are treated as representing one country by business definition. However, a DB unique constraint is still necessary, because Java `equals()` **cannot prevent two different transactions from inserting duplicate keys**.

### Natural Key vs. Primary Key

| Primary key `@Id` | Natural key `@NaturalId` |
|---|---|
| Used as persistence identity and main reference key in the ORM. | Used to identify by one or more business attributes. |
| Can be auto-generated by the DB/provider. | Usually known by the application beforehand; can be unique per domain. |
| Can be a surrogate number/UUID. | Has business meaning, e.g., ISO country code. |
| Must ensure uniqueness within the identity scope. | Needs an appropriate unique constraint per schema/scope; `@NaturalId` alone does not replace DDL migrations. |
| Should not be arbitrarily changed once the entity is managed. | Can be immutable or mutable depending on mapping/business rules; a mutable key is unsuitable for a stable hash if changed while in a Set. |

### Looking Up an Entity by Natural ID With Hibernate

~~~java
try (Session session = sessionFactory.openSession()) {
    Country country = session.bySimpleNaturalId(Country.class)
                             .load("VN");
}
~~~

Hibernate supports natural-id resolution and has options for caching natural IDs per configuration. This is a separate lookup mechanism; it **does not turn `isoCode` into `@Id`**, nor does it automatically define the entity's `equals()/hashCode()`. If you want natural-key equality, you still must write and maintain the corresponding logic.

## 18. Example of Immutable Business-Key Equality

If you choose to compare `Country` by ISO code, a conceptual implementation might be:

~~~java
@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (!(other instanceof Country country)) return false;
    return isoCode != null
        && isoCode.equals(country.getIsoCode());
}

@Override
public int hashCode() {
    return java.util.Objects.hashCode(isoCode);
}
~~~

This code is only appropriate if:

1. `isoCode` is assigned before the object can appear in a `HashSet` or as a key in a `HashMap`.
2. `isoCode` **does not change** afterward.
3. The key value has been normalized according to business rules.
4. All entities of the same type/scope share the same database uniqueness rule.
5. Proxy/inheritance cases are handled if they occur in the application.

The example above is brief to focus on semantics; with Hibernate proxies, reading the `isoCode` field directly on an uninitialized proxy can cause issues, and calling the getter may trigger lazy initialization. If you want an implementation that truly works with Hibernate proxies, you must also design a safe way to obtain the key (or accept initialization within transaction boundaries). Do not use illustrative code as a "universal template" for every entity.

### Mutable Keys Break Hash-Based Collections

~~~java
Country c = new Country("VN", "Viet Nam");
Set<Country> set = new HashSet<>();
set.add(c);

// If allowed:
c.setIsoCode("XX");

set.contains(c); // may be false because hashCode changed
~~~

That is why business-key equality requires an immutable key, or the application must avoid using the entity as a hash collection key across that mutation. `@NaturalId(mutable = true)` can be a valid mapping, but that does not make it a safe equality key.

## 19. Entity Equality Differs From Value-Object Equality

For an entity, identity is a foundational property: two entities with all identical fields can still be two independent business objects. By contrast, **value objects** are usually equal when all meaningful values are the same.

Java record example:

~~~java
public record Money(
    java.math.BigDecimal amount,
    String currencyCode
) {
    public Money {
        if (amount == null || currencyCode == null) {
            throw new IllegalArgumentException("Money fields required");
        }
    }
}
~~~

~~~java
Money priceA = new Money(new BigDecimal("10.00"), "USD");
Money priceB = new Money(new BigDecimal("10.00"), "USD");

System.out.println(priceA == priceB);      // false
System.out.println(priceA.equals(priceB)); // true
~~~

Note that `BigDecimal.equals()` considers scale as well, so `new BigDecimal("10.0")` and `new BigDecimal("10.00")` are **not equal** in Java even though `compareTo() == 0`; if `Money`'s domain wants to ignore scale, it must define custom normalization/equality.

In JPA, a value object can be mapped with `@Embeddable`:

~~~java
@Embeddable
public class PostalAddress {
    private String city;
    private String street;

    protected PostalAddress() {}

    public PostalAddress(String city, String street) {
        this.city = city;
        this.street = street;
    }

    // value-based equals/hashCode if defined that way by the domain.
}
~~~

An `@Embeddable` has no separate `@Id` like an independent entity; it is usually part of the owning entity's state. Value-based comparison is a more natural design, though you must still choose domain-appropriate fields that remain stable if used in hash collections.

### A Distinguishing Example

Two `PurchaseOrder`s with the same `Money(total = 100 USD)` are not necessarily the same order. Two `Money` instances being equal by value does not imply the orders containing them share the same persistence identity.

## 20. Composite Keys and Identity Scope

Not every entity has a single `id` column. In a multi-tenant system, an identifier might be `(tenantId, localCustomerId)`:

~~~sql
CREATE TABLE tenant_customer (
    tenant_id BIGINT NOT NULL,
    customer_no BIGINT NOT NULL,
    display_name VARCHAR(150),
    PRIMARY KEY (tenant_id, customer_no)
);
~~~

Here:

~~~text
(tenant_id=10, customer_no=42)
(tenant_id=20, customer_no=42)
~~~

are **two different persistence identities**, even though the `customer_no` part is equal.

With `@EmbeddedId`:

~~~java
import jakarta.persistence.*;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class TenantCustomerId implements Serializable {
    @Column(name = "tenant_id")
    private Long tenantId;

    @Column(name = "customer_no")
    private Long customerNo;

    protected TenantCustomerId() {}

    public TenantCustomerId(Long tenantId, Long customerNo) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.customerNo = Objects.requireNonNull(customerNo);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof TenantCustomerId that)) return false;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(customerNo, that.customerNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, customerNo);
    }
}

@Entity
@Table(name = "tenant_customer")
public class TenantCustomer {
    @EmbeddedId
    private TenantCustomerId id;

    @Column(name = "display_name")
    private String displayName;

    protected TenantCustomer() {}
    // constructor, getters, and domain methods...
}
~~~

`TenantCustomerId` is an **identifying value object**: two ID objects with the same two components are equal even without the same Java reference. JPA requires an appropriate primary key class and equality/hash based on the key components. Do not mutate key fields after the entity is persisted; for example, you can provide a constructor/getters and omit public setters.

### Schema/Database Multi-Tenancy

If two tenants are separated into two different schemas or databases and both have `Customer#42`, comparing the number `42` alone is also insufficient to conclude they are the same system-wide record. Persistence identity must be understood within the corresponding **tenant/persistence unit scope**. Thus, ID-based equality without tenant scope can be wrong if the application puts entities from multiple tenants into the same collection.

## 21. `@Version` Detects Conflicts, Not Identity

Suppose:

~~~text
Session A: Customer(id=42, version=3, name="Lan")
Session B: Customer(id=42, version=4, name="Lan Nguyen")
~~~

The two objects represent the **same persistence identity** even though `version` and `displayName` differ. `@Version` is used to detect concurrent updates:

~~~sql
UPDATE customer
SET display_name = ?, version = ?
WHERE id = ? AND version = ?;
~~~

If the row was already updated by another transaction, the old-version condition may affect 0 rows and Hibernate throws an optimistic-lock exception. `version` changes over the lifecycle, so it should generally **not be included in an entity's `equals()/hashCode()`**.

### Why Not Compare Every Field?

If equality includes `version` or `displayName`, an entity before and after an update could change its hash code and "not equal its own detached copy with the same ID" simply because the two represent different snapshots. For entities, this is usually the opposite of what is wanted when `equals` is defined by persistence identity.

The business layer sometimes genuinely needs to compare **state differences**, but that is a different task: you can write `sameContentAs(...)` or diff DTOs/snapshots rather than changing entity-wide equality.

## 22. Hibernate Collections, Set, and Bidirectional Relationships

A `@OneToMany` may be declared as:

~~~java
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
private Set<OrderLine> lines = new HashSet<>();
~~~

If the child entity has a broken `equals()/hashCode()`, Hibernate persistent collections or domain code can exhibit confusing behavior when adding/removing elements:

- Two transient children with `id = null` are treated as equal if equality compares null IDs.
- After `persist()`, the ID is assigned and the hash code changes, causing `lines.remove(line)` to potentially fail.
- Equality comparing the `line.order` association can trigger lazy loading, recurse through `order.lines`, or cause an equals loop.
- Equality comparing multiple mutable fields can make the collection treat an entity as a "different element" after a change.

For a bidirectional relationship:

~~~java
OrderLine line = new OrderLine("BOOK-01", 2);
order.addLine(line); // helper updates both order.lines and line.order
~~~

Domain methods must synchronize both the owning and inverse sides according to the mapping. Child entity equality is **a separate decision**; it does not replace setting `line.order` so that Hibernate writes the FK properly.

### HashSet and Persistent Collections

Choose `Set` if the business genuinely requires unique membership according to defined equality, not just to make "Hibernate automatically drop duplicate DB rows." Database uniqueness should still be protected with primary/unique constraints. For a very large collection, a class-constant hash like the ID-based example can cause many collisions; sometimes a `List` plus membership checks by a stable key or DB query is more appropriate.

## 23. Lombok `@Data` and Entity Equality: Proceed With Caution

Lombok `@Data` typically generates getters, setters, `toString()`, `equals()`, and `hashCode()` based on fields. For JPA entities with associations/lazy fields, this default can cause:

1. `equals()` comparing every field, including collections and mutable state.
2. `hashCode()` changing when setters modify business fields or the ID.
3. `toString()` accessing lazy associations, causing unexpected SQL or `LazyInitializationException` when the session closes.
4. Bidirectional relationships causing infinite recursion through `parent.children -> child.parent`.

An example to avoid applying mechanically:

~~~java
@lombok.Data
@Entity
class PurchaseOrder {
    @Id
    Long id;

    @OneToMany(mappedBy = "order")
    List<OrderLine> lines;
}
~~~

For entities, it is usually better to choose specific Lombok annotations such as `@Getter`, controlled `@Setter`, `@ToString(onlyExplicitlyIncluded = true)`, or write equality manually per domain definition. Do not use `@Data` as a shortcut without inspecting the generated methods.

### If the Business Key Is Email, Should You Use Lombok EqualsAndHashCode(of = "email")?

Only if email is genuinely immutable, unique within the appropriate scope, and proxy/inheritance semantics are handled. If email changes are permitted, the hash code can change. If email uniqueness is not enforced by the DB, two different records can be treated as equal. An annotation does not determine the right domain rule by itself.

## 24. DTOs, JSON, and APIs: Do Not Pass Identity via Java References

When an entity is serialized to JSON and read back in another service, a new Java object is created, no longer holding the original reference:

~~~json
{
  "id": 42,
  "email": "lan@example.com",
  "displayName": "Lan"
}
~~~

A DTO from a request with `id = 42` does not automatically become a managed entity, nor does it prove the database still has row #42. The service layer must verify permissions, load the entity by ID within a transaction, and then apply changes:

~~~java
@Transactional
public void renameCustomer(long id, String newName) {
    Customer managed = entityManager.find(Customer.class, id);
    if (managed == null) {
        throw new IllegalArgumentException("Customer not found");
    }
    managed.rename(newName);
}
~~~

This `@Transactional` example assumes appropriate Spring/Jakarta transaction infrastructure. Hibernate dirty checking tracks managed entities and flushes updates within the transaction. Do not rely on a DTO being `equals` to an entity or JSON containing an ID to skip loading/authorization.

### DTO Value Equality Is Not Entity Equality

~~~java
public record CustomerView(
    Long id, String email, String displayName
) {}
~~~

Two `CustomerView` records are equal if their components are equal under Java record semantics, even if created from two different entity sessions. That is **DTO snapshot/value equality**, not proof that the database is in the same state or that the user has permission to modify the entity.

If you use a DTO to detect changes between two versions, you can compare value snapshots. If you need to reference a business object in the database, use the ID or business key according to service rules.

## 25. Real-World Scenarios Often Confused

### 25.1. "Reading the same row twice yields `==` as false"

Check whether the two calls share the same `Session`/`EntityManager` and persistence context. Two different transactions/contexts can produce two separate Java instances. `==` being false does not prove the two entities have different persistence identities.

### 25.2. "`equals()` is true, yet the DB has two rows"

Equality might be comparing display name or a non-unique business value. Check the `@Id` of both entities, schema unique constraints, and tenant scope. Java `equals()` does not enforce uniqueness in the DB.

### 25.3. "Two new entities are equal even before persisting"

If equality is based on `id` and both have `id = null`, the implementation may be skipping a null check. With generated-ID equality, you must require a non-null ID or use an immutable business key assigned up front.

### 25.4. "Entity disappears from `HashSet` after persist"

A hash code depending on a generated ID changed when the entity was assigned a key. Use a stable hash code, an immutable business key, or change the data structure if entity equality in a Set is not needed.

### 25.5. "`getClass()` differs even though both objects represent the same row"

One object may be a Hibernate proxy subclass. Check the proxy metadata and class semantics of your Hibernate version. Do not rely on raw `getClass()` alone to compare persistent identity if the project uses lazy proxies.

### 25.6. "Modified the old object after `merge()`, but the DB did not change"

`merge()` returns the managed instance; the object passed in remains detached. Work with the returned object inside an appropriate transaction.

### 25.7. "Two sessions see the same ID, but fields differ"

Same persistence identity, but different snapshot/load times. Check transaction isolation, stale contexts, first/second-level caches, optimistic locking, and refresh—do not write an equality comparing all fields to declare "different customers."

### 25.8. "Email is unique, so it must be safe for `equals`"

Not necessarily. Email can change, involve complex normalization/collation, or only be unique per tenant. Verify **stability and scope** before using it as a hash key.

### 25.9. "Different `@Version` means two different entities"

False. Version indicates state generation for optimistic concurrency control. An entity with the same ID across multiple versions is still the same persistence identity.

### 25.10. "The second-level cache makes two Sessions share one Java object"

No. The second-level cache helps reuse data across sessions, but the first-level identity map remains tied to each persistence context and does not share managed instances by default.

## 26. Experiments to Observe the Three Types of Identity

Practice on a test database with the `Customer` mapping from the beginning. In each experiment, keep the transaction/session scope clear and observe `==`, `equals()`, `getId()`, and managed status.

### Experiment A — Java Reference Equality Before Persist

~~~java
Customer a = new Customer("a@example.com", "Same Name");
Customer b = a;
Customer c = new Customer("c@example.com", "Same Name");

System.out.println(a == b); // true
System.out.println(a == c); // false
System.out.println(
    a.getDisplayName().equals(c.getDisplayName())
); // true
~~~

Hibernate is not needed to explain the result: two variables point to one object, whereas two different objects can hold the same descriptive value.

### Experiment B — Identity Map Within One Persistence Context

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

Customer a = entityManager.find(Customer.class, 42L);
Customer b = entityManager.find(Customer.class, 42L);

System.out.println(a == b); // usually true if row #42 exists
System.out.println(entityManager.contains(a)); // true

tx.commit();
~~~

Observe the `SELECT` log: the second lookup is typically satisfied from the persistence context. Real-world results need to distinguish the case where `find` returns null because the row does not exist.

### Experiment C — Detach, Reload, and Merge

~~~java
tx.begin();
Customer original = entityManager.find(Customer.class, 42L);
entityManager.detach(original);

Customer managed = entityManager.find(Customer.class, 42L);

System.out.println(original == managed); // usually false
System.out.println(
    original.getId().equals(managed.getId())
); // true
System.out.println(entityManager.contains(original)); // false
System.out.println(entityManager.contains(managed));  // true

Customer mergeResult = entityManager.merge(original);
System.out.println(mergeResult == managed); // usually true
tx.commit();
~~~

When the context already holds managed `Customer#42`, Hibernate typically copies the detached state into that instance during merge. Do not treat merge as a method that turns `original` into a managed entity.

### Experiment D — Two Customers With the Same Display Name

~~~java
tx.begin();
Customer a = new Customer("a1@example.com", "Lan");
Customer b = new Customer("b1@example.com", "Lan");

entityManager.persist(a);
entityManager.persist(b);
tx.commit();

System.out.println(a.getId().equals(b.getId())); // false if DB assigns separate IDs
System.out.println(
    a.getDisplayName().equals(b.getDisplayName())
); // true
~~~

The result highlights two rows with different persistence identities but the same business field.

### Experiment E — Generated ID and HashSet

Create a test version of the class with ID-based `equals/hashCode` where `hashCode()` returns the ID's hash directly; add a transient entity to a `HashSet`, persist, and call `contains()`. Repeat with a stable hash code. The goal is to observe **hash code changing during the object's lifecycle**, not to test SQL properties.

### Experiment F — Proxy

~~~java
tx.begin();
Customer proxy = entityManager.getReference(Customer.class, 42L);
Customer loaded = entityManager.find(Customer.class, 42L);

System.out.println(proxy.getClass().getName());
System.out.println(loaded.getClass().getName());
System.out.println(proxy.getId());
tx.commit();
~~~

Check whether Hibernate creates a proxy or a bytecode-enhanced object under your actual configuration. Do not call methods accessing lazy state after the session closes if uninitialized; `getReference()` can also defer a "row does not exist" error until the proxy is accessed.

## 27. How to Choose Equality Rules for a New Entity

Before overriding `equals()/hashCode()`, answer:

1. **Will the entity be passed across multiple sessions/transactions?** If not, default reference identity may already suffice.
2. **Does the application need to deduplicate detached/managed copies of the same row?** If so, persistence-ID-based equality may be appropriate.
3. **When is the ID assigned?** With generated IDs, avoid hash codes that change after persist and avoid treating two null IDs as equal.
4. **Is there an immutable, unique natural key assigned at creation time?** If so, business-key equality can be useful; verify normalization/tenant scope.
5. **Does the entity involve inheritance or Hibernate lazy proxies?** You need consistent type comparison rules and an understanding of proxy behavior.
6. **Does the entity have mutable associations/collections?** Do not include these fields in equality mechanically; avoid lazy loading/recursion.
7. **Is the entity required as a key in a HashMap/Set?** If so, equality/hash stability becomes a direct design requirement.
8. **Is the key scoped by tenant or a composite key?** Compare all identifier/scope components.

### Decision Matrix

| Context | Option to Consider | What to Protect |
|---|---|---|
| Entity used only inside one persistence context | Keep default `Object.equals/hashCode` | Do not use `==` when comparing across contexts. |
| Generated ID, must compare detached and managed of the same row | ID-based equals, non-null ID, stable hash | Proxy/type, transient entities, hash collisions. |
| Entity with an immutable natural key assigned up front | Business-key equals/hash | DB uniqueness, normalization, immutability, and scope. |
| Mutable natural key (e.g., changeable email) | Usually do not use directly as a hash equality key | Choose generated ID or reference by ID when needed. |
| Value object/embeddable | Value-based equals/hash | All components have proper semantics and scale/normalization. |
| Multi-tenant/composite identity | Equality considers full identifier and tenant scope | Do not confuse identical local IDs across tenants. |
| Multi-subtype/proxy hierarchy | Design consistent equality at the hierarchy level | Symmetry/transitivity, concrete class, and proxies. |

There is no single optimal `equals()/hashCode()` formula for every Hibernate entity. A good decision is one that **fits domain semantics, lifecycle, and how the object is used in collections**, without obscuring persistence identity.

## 28. Final Mental Model

~~~mermaid
flowchart TD
    A["Two Java variables: a, b"] --> B{"a == b ?"}
    B -- "Yes" --> C["Same Java instance"]
    B -- "No" --> D["Two different Java references/instances"]
    C --> E["Consider persistence identity if entity is identified"]
    D --> E
    E --> F{"Same mapped entity identity and scope?"}
    F -- "Yes" --> G["Can be two representations of the same DB row across contexts"]
    F -- "No / no ID yet" --> H["Different persistent identity or undetermined"]
    G --> I["Consider business value per domain key/fields"]
    H --> I
    I --> J{"Same business value?"}
    J -- "Yes" --> K["Equal under the business criterion under consideration"]
    J -- "No" --> L["Different business value"]
~~~

The three tiers of questions have **different scopes**:

**Same Java reference** answers: "Do both variables point to the exact same object in the JVM?" The check is `==`.

**Same persistence identity** answers: "Are both entity representations recognized by the ORM/database under the same entity key?" The check is usually based on the mapped identifier and the right entity/tenant scope, especially across multiple persistence contexts.

**Same business value** answers: "Are the attributes the domain cares about equal according to business rules?" The check must be clearly defined and may not coincide with Java reference or database identity.

When developing with Hibernate, **explicitly choose which tier of identity you need** before comparing entities. Use the identity map to understand managed objects within a `Session`, use `@Id` and database constraints to identify records, use business keys/DTOs/value objects to express domain-level equality, and only override `equals()/hashCode()` when you have a rule that stays consistent from transient to managed, detached, and proxy states. That way, a simple comparison does not accidentally become a data bug, a collection failure, or a defect that only surfaces when an entity crosses two different transactions.
