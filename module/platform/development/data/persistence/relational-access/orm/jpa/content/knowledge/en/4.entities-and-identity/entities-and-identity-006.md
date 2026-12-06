# Distinguishing Java Identity, Entity Identity, and Primary Keys

In an application using JPA/Hibernate, the same product can appear as a **Java object in memory**, an **entity managed by a persistence context**, and **a row in a database**. These three perspectives are related, yet they are not the same concept. Confusing them causes bugs when comparing entities, designing `equals()/hashCode()`, using `HashSet`, calling `merge()`, or choosing primary keys.

For example, two Java variables can point to the same object; two distinct objects can represent the same database record; and a new object may not yet have any database row to represent. To reason accurately, you must answer three separate questions:

1. **Java identity (Java object identity):** is this **the exact same object instance** in the JVM?
2. **Entity identity (JPA entity identity):** is this **the same persistent entity**, identified by its entity type and identifier value?
3. **Primary key (database primary key):** by which column or combination of columns does the database identify **a row in a table**?

> Terminology note: in Java syntax, *identifier* also means the **name** of a variable, class, or method such as `product` or `getId`. In this lesson on entities, "Java identity" refers to **object identity**: the identity of an existing instance in memory, not a variable name.

## 1. Map of the Three Kinds of Identity

| Aspect | Java Identity | JPA Entity Identity | Database Primary Key |
|---|---|---|---|
| What is identified | A Java instance in the JVM | An entity in the persistence model | A row in a table |
| How it is determined | Reference comparison via `==` | Entity type and identifier value declared via `@Id` or `@EmbeddedId` | Column or set of columns under a `PRIMARY KEY` constraint |
| Scope | References to objects while the JVM is running | Entities of the persistence unit; managed instance uniqueness per persistence context | Scope of the relevant table and database/schema |
| Lifetime | Lifetime of the object in memory | Entity lifecycle and state per JPA; identity typically tied to persisted data | As long as the row remains in the database, even across application restarts |
| Managed by | JVM and Java code | JPA provider, e.g., Hibernate | Database Management System |
| Example | `a == b` | `em.find(Product.class, 42L)` | `products.id = 42` |
| What it does NOT guarantee | Equal contents do not mean the same object | Same entity does not mean two references are one object across all contexts | Same numeric value in two tables does not mean the same business entity |

These three layers can be arranged as follows:

~~~text
           JVM MEMORY
    +-----------------------+
    | Java object A         |
    | Product{id=42}        |
    +-----------------------+
                 |
                 | Java reference == ?
                 |
    +-----------------------+
    | Java object B         |
    | Product{id=42}        |
    +-----------------------+

           JPA / ORM
    Entity type = Product
    @Id value   = 42
    Persistence context manages the instance representing that entity

          DATABASE
    products
    +----+-----------+-----------+
    | id | sku       | name      |
    +----+-----------+-----------+
    | 42 | JAVA-042  | Java Book |
    +----+-----------+-----------+
      ^
      PRIMARY KEY
~~~

Within a specific persistence context, JPA maintains a single managed instance representing an entity identity. However, two independent persistence contexts can load the same database row into **two distinct Java objects**. This is the most important practical distinction.

## 2. Java Identity: Object Identity Differs from Value and State

### 2.1. Two Variables Pointing to the Same Object

One object can be referenced by multiple variables:

~~~java
class ProductDraft {
    String sku;
    String name;

    ProductDraft(String sku, String name) {
        this.sku = sku;
        this.name = name;
    }
}

ProductDraft first = new ProductDraft("JAVA-042", "Java Book");
ProductDraft alias = first;

System.out.println(first == alias); // true

alias.name = "Updated Java Book";
System.out.println(first.name);     // Updated Java Book
~~~

`first` and `alias` are **two variable names**, yet both reference **one object instance**. Therefore, `first == alias` evaluates to `true`. Modifying an attribute through one variable is visible through the other.

### 2.2. Same Values Can Still Be Two Objects

~~~java
ProductDraft a = new ProductDraft("JAVA-042", "Java Book");
ProductDraft b = new ProductDraft("JAVA-042", "Java Book");

System.out.println(a == b);      // false
System.out.println(a.equals(b)); // false if equals() is not overridden
~~~

The two objects contain identical data yet were created by two separate `new` expressions. The `==` operator compares them by **reference identity**, not field by field.

If a class does not override `equals()`, the default `Object.equals()` method also checks object identity. However, a class can define value-based equality:

~~~java
record ProductView(String sku, String name) {}

ProductView x = new ProductView("JAVA-042", "Java Book");
ProductView y = new ProductView("JAVA-042", "Java Book");

System.out.println(x == y);      // false
System.out.println(x.equals(y)); // true: records compare component values
~~~

Three checks must be distinguished:

- `a == b`: **Java reference identity**.
- `a.equals(b)`: **equality logic defined by the class**, which may be based on identity, value, or ID.
- `a.hashCode()`: hash code serving data structures like `HashMap`/`HashSet`; it is not a unique identifier.

**`System.identityHashCode(object)` is neither a primary key nor a globally unique ID.** It can collide between objects and is not stable across JVM restarts. Never persist it in a database as a replacement for a primary key.

### 2.3. Java References Do Not Reflect Database Existence

Two distinct Java instances can both hold `id = 42`:

~~~java
ProductView one = new ProductView("JAVA-042", "Java Book");
ProductView two = new ProductView("JAVA-042", "Java Book");
~~~

From `one == two`, `one.equals(two)`, or matching strings alone, you cannot conclude that any database row exists. `ProductView` here is merely a Java record, **not a JPA entity**. Persistence identity requires entity mapping and interaction with the corresponding database/provider.

## 3. Primary Key: Identifying a Row at the Relational Layer

Suppose we use PostgreSQL and a table:

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL
);
~~~

Sample data:

| id | sku | name |
|---:|---|---|
| 42 | JAVA-042 | Java Book |
| 43 | DB-043 | Database Guide |

Here:

- `id` is the **primary key** (abbreviated PK). It uniquely identifies one row in the `products` table.
- `sku` is a **candidate/business key** in this example because it has `UNIQUE` and `NOT NULL` constraints; the system may use SKU to look up products, yet SKU is **not the primary key** of this table.
- `name` is merely a descriptive attribute. Multiple products can share the same name.

### 3.1. Key Properties of a Primary Key

A primary key:

1. **Is unique within the table**: no two rows share the same primary key value.
2. **Is non-NULL**: every row must have a valid primary key value.
3. **Can consist of one or more columns**: single-column key or composite primary key.
4. **Is commonly referenced by other tables via foreign keys**: foreign-key constraints help protect data relationships.
5. **Should be stable**: changing a primary key can ripple across numerous foreign keys and caches; in practical design, keys are normally never changed after creation.

Uniqueness is **table-scoped**. `products.id = 42` and `customers.id = 42` do not conflict; both keys can coexist because they live in different tables. Similarly, two separate databases can share identical table/ID pairs without representing the same business entity.

### 3.2. Primary Key vs. Business Key

There are two common approaches:

| Strategy | Example | Strengths | Considerations |
|---|---|---|---|
| **Natural / business key** | `sku` or country code | Meaningful in the domain; sometimes externally assigned | Business rules may change; strings can be long, case-sensitive, or require normalization |
| **Surrogate key** | Auto-generated `id BIGINT` or UUID | Decoupled from mutable attributes; often convenient for foreign keys | Must add a unique constraint for the business key if required by the domain |

A common pattern is choosing `products.id` as the PK while adding `UNIQUE(sku)` to prevent duplicate SKUs. Using a surrogate key **does not eliminate** the need to enforce business uniqueness with database constraints.

### 3.3. Foreign Keys Referencing Primary Keys

Example of an order-lines table:

~~~sql
CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    CONSTRAINT fk_order_lines_product
        FOREIGN KEY (product_id) REFERENCES products(id)
);
~~~

`order_lines.product_id = 42` is a **foreign key**; it points to row `products.id = 42`. The `product_id` attribute in `order_lines` is not the line item's primary key, because the table already uses `order_lines.id` as its primary key.

A Java object referencing `Product` through a `product` attribute **does not automatically create a physical foreign key** in the database. That depends on the schema and corresponding JPA mapping configuration.

## 4. Entity Identity: `@Id` as the Bridge from Java to Database

A JPA entity is a class managed by the provider under the persistence model. JPA needs to know **which attribute serves as the identifier** to distinguish entities of the same type.

~~~java
package com.example.catalog;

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

    @Column(nullable = false, unique = true, length = 40)
    private String sku;

    @Column(nullable = false, length = 200)
    private String name;

    protected Product() {
        // No-argument constructor for JPA.
    }

    public Product(String sku, String name) {
        this.sku = sku;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public void rename(String newName) {
        this.name = newName;
    }
}
~~~

Each annotation has a distinct role:

| Annotation | Meaning |
|---|---|
| `@Entity` | Registers the class as an entity in the JPA model |
| `@Table(name = "products")` | Maps the entity to the corresponding relational table |
| `@Id` | Designates the entity's identifier attribute |
| `@GeneratedValue(strategy = IDENTITY)` | Requests the provider to coordinate with the database's ID generation mechanism |
| `@Column(unique = true)` on `sku` | Declares an expected unique constraint when the provider generates schema; real schemas must still have proper constraints |

**`@Id` and `@GeneratedValue` are not the same annotation.** `@Id` defines **what the identifier is**; `@GeneratedValue` defines **how its value is supplied** when using an ID-generation strategy. JPA also supports entities whose IDs are manually assigned by the application.

In the example, `Product.id` maps to `products.id`. Once an entity is persisted, the entity's ID value is how both the application and provider refer to the same database record, yet entity identity remains an **ORM-layer concept**, while PK is a **constraint enforced by the database**.

### 4.1. Is a Single Numeric ID Enough to Identify an Entity?

No. If you have `Product(id=42)` and `Customer(id=42)`, those are **two entities of different types**, corresponding to two distinct datasets.

Within a persistence unit, entity identity is usually understood as a pair:

~~~text
(entity type, primary-key value)

(Product, 42)  -> a Product
(Customer, 42) -> a different Customer
~~~

Therefore, do not design a shared business cache storing just `Map<Long, Object>` if it holds multiple entity types. Cache keys must at minimum distinguish entity type (and datasource/tenant if needed), rather than assuming `42` is globally unique across the entire application.

### 4.2. `@Id` Does Not Guarantee Data Already Exists

Consider three cases:

~~~text
new Product("JAVA-042", "Java Book")
    |
    +-- id == null (common with auto-generated IDs)
    +-- currently a new Java object
    +-- no row in the database yet

A Product assigned id=42 in code
    |
    +-- knows the assigned identifier value
    +-- DOES NOT imply row products(id=42) exists yet

em.find(Product.class, 42L) succeeds
    |
    +-- found the entity corresponding to id=42
    +-- returned object is managed in the current persistence context
~~~

When using auto-generated IDs, choosing `Long` instead of `long` makes it easy to represent the unassigned ID state as `null`. With primitive `long`, the default value `0` can be mistaken for a valid ID.

Never assume that `id != null` always means an entity has been persisted. A detached entity has an ID yet is no longer managed by the context; an entity with an application-assigned ID also has an ID before `persist()` is called.

## 5. How Does the Persistence Context Maintain Entity Identity?

A **persistence context** is the scope within which an `EntityManager` tracks managed entities. Within the same context, for a given entity identity, JPA manages one unified representative instance. This behavior is often described as an *identity map* and relates to the ORM's **first-level cache**.

Suppose the database has a `Product` with ID `42`:

~~~java
EntityManager em = entityManagerFactory.createEntityManager();
try {
    Product a = em.find(Product.class, 42L);
    Product b = em.find(Product.class, 42L);

    if (a != null) {
        System.out.println(a == b); // true: same managed instance
        System.out.println(a.getId().equals(b.getId())); // true
    }
} finally {
    em.close();
}
~~~

`em.find` can return `null` if no matching record exists. When the record exists and is managed in the same persistence context, two lookups for that entity return the exact same Java instance per JPA identity semantics.

### 5.1. Same Row, Different Persistence Contexts

Now use two separate `EntityManager` instances:

~~~java
EntityManager em1 = entityManagerFactory.createEntityManager();
EntityManager em2 = entityManagerFactory.createEntityManager();

try {
    Product left = em1.find(Product.class, 42L);
    Product right = em2.find(Product.class, 42L);

    if (left != null && right != null) {
        System.out.println(left == right); // false in two independent contexts
        System.out.println(left.getId().equals(right.getId())); // true
    }
} finally {
    em1.close();
    em2.close();
}
~~~

With two genuinely independent contexts, each context can manage a separate Java object for the same record. **Same entity identity does not require the same Java object identity across different contexts.**

Note: in a Spring application, an injected `EntityManager` may be a proxy to the `EntityManager` bound to the current transaction; do not deduce from the number of Java variables alone that two distinct contexts exist. The snippet above deliberately calls `createEntityManager()` twice to illustrate two separate contexts.

### 5.2. Within the Same Context, Do Lookups Always Fetch the Latest Data?

Not always. Because the context manages a single unified instance, a second `find` may return the already-managed entity rather than reloading data modified by another transaction. When fresh state is required, consider `refresh()`, caching policies, transaction isolation, and appropriate locking mechanisms.

Identity guarantees within a context **are not** a guarantee of globally fresh data, and **are not** a mechanism against *lost updates*. Concurrency must be addressed separately, for example with `@Version` and optimistic locking when appropriate.

## 6. How Entity Lifecycle Changes the Relationship Between Object and ID

Java identity exists the moment an object is created. Entity identity and JPA management depend on the entity's lifecycle state:

~~~text
         new Product(...)
                |
                v
        NEW / TRANSIENT
        Java object already has identity
        May not have @Id value yet
                |
          em.persist(...)
                |
                v
             MANAGED <----------- em.merge(detached)
                |                       |
         flush / commit                 | returns managed copy
                |                       |
                v                       |
          DB row / PK                DETACHED
                ^                    ^    |
                |                    |    |
          persisted data          clear/close/detach
                |
             em.remove(...)
                |
                v
             REMOVED
       (deleted per transaction)
~~~

The diagram illustrates common state transitions and does not mean every entity always passes through every state in that exact order.

| JPA State | Java Object Still Exists? | Provider Tracks Changes? | Typical ID |
|---|---|---|---|
| **New/transient** | Yes | Not yet | `null` if auto-generated; may already be assigned if application-managed |
| **Managed** | Yes | Yes, within the persistence context | Determined by mapping and ID assignment strategy |
| **Detached** | Yes | No longer in the previous context | Usually retains the persisted entity's ID |
| **Removed** | Yes | Marked for deletion in context | May still hold Java ID value; does not mean the row has vanished before commit |

### 6.1. Is the ID Immediately Available After Calling `persist()`?

There is no single timing shared by all key-generation strategies. For example, with `GenerationType.IDENTITY`, the provider may need to execute an early `INSERT` to obtain the database-generated ID. With `SEQUENCE`, the provider may fetch a sequence value before issuing `INSERT`. With provider-generated UUIDs, assignment timing also depends on the mechanism and version used.

~~~java
Product product = new Product("JAVA-042", "Java Book");

// Java object exists; id is normally null with auto-generation.
em.persist(product);

// Entity has been queued for management; when id is populated and SQL runs
// depends on the ID generation strategy and provider.

em.flush(); // Synchronizes changes to database; not commit yet.
~~~

Do not build business logic on assumptions like "the ID is always ready right after `new`" or "`persist()` always executes SQL `INSERT` immediately".

### 6.2. A Detached Entity's Identity Does Not Disappear When Closing the Context

~~~java
EntityManager firstEm = entityManagerFactory.createEntityManager();
Product detached;
try {
    detached = firstEm.find(Product.class, 42L);
} finally {
    firstEm.close();
}

// detached remains a Java object as long as a variable references it.
// However, it is no longer managed by firstEm.
~~~

When closing an `EntityManager`, returned objects do not vanish from memory; they become detached if previously managed. They retain their Java object identity and loaded ID values, yet attribute modifications on them are no longer tracked automatically by the previous context.

### 6.3. `merge()` Does Not "Reconnect" the Old Java Object in the `==` Sense

This is a common point of confusion:

~~~java
EntityManager nextEm = entityManagerFactory.createEntityManager();
EntityTransaction tx = nextEm.getTransaction();

try {
    tx.begin();

    Product managed = nextEm.merge(detached);

    // managed is the instance managed inside nextEm;
    // detached remains a detached object.
    System.out.println(managed == detached); // false for a detached object

    managed.rename("Java Book - 2nd edition");
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    nextEm.close();
}
~~~

`merge(detached)` copies appropriate state into a managed instance and **returns that managed instance**. The object passed in stays detached. If a managed entity with the same ID already exists in the target context, state is merged into that entity; otherwise, the provider loads or creates an appropriate managed instance.

Therefore, after `merge()`, always work with the **returned value** for subsequent updates. Do not rely on `managed == detached`, and do not write `equals` thinking it will "turn two objects into one object".

### 6.4. `remove()` Does Not Delete the Java Object

Calling `em.remove(product)` on a managed entity transitions the entity into the JPA removed state; row deletion is synchronized according to the transaction. The old Java reference can still exist afterward, and the object does not become `null`. After a rollback, state and data must be handled according to transaction/context semantics. Never check `== null` to determine whether a row has been deleted.

## 7. Three Ways of Comparing "Same Product" with Different Results

Suppose we have two references `p` and `q`. Each check answers a different question:

| Question | Common Expression | Conclusion |
|---|---|---|
| Same Java object? | `p == q` | Compares reference identity only |
| Are the two objects considered equal per class contract? | `p.equals(q)` | Depends on how `equals()` is implemented |
| Two entities of the same type with the same non-null ID? | Comparing entity type and non-`null` `getId()` | Can identify the same persistence identity when ID and data source match |
| Do both objects definitely have the exact current DB state? | No simple object comparison | Must consider transaction, version, data, and read timing |
| Does the same SKU mean the same DB row? | Equal `sku` **plus** a unique constraint in the right scope | Only holds when enforced by corresponding domain/schema rules |

**Never use `==` to check "whether two objects have the same ID"**, especially when fetched in different transactions/contexts. Conversely, never use `equals()` to conclude two variables actually reference the exact same instance; `equals()` can return true for two completely separate objects.

### 7.1. Why Is Using `==` on `Long` IDs Also Wrong?

`Long` is a wrapper object. Given two `Long` values, `idA == idB` compares references when both operands are `Long`. Certain small values may share references due to wrapper caching, creating the illusion that the code works—never rely on that.

~~~java
Long idA = Long.valueOf(1000L);
Long idB = Long.valueOf(1000L);

System.out.println(idA.equals(idB)); // true
// Do not use idA == idB to compare identifier values.
~~~

Safe comparison when `null` is possible:

~~~java
import java.util.Objects;

boolean sameValue = Objects.equals(idA, idB);
~~~

For entities with auto-generated IDs, two new objects both have `id == null`; `Objects.equals(null, null)` is `true`, yet **you must not conclude they are the same entity**. When comparing persistence IDs for auto-generated PKs, handle the missing-ID case explicitly.

## 8. `equals()` and `hashCode()`: One of the Most Common Entity Traps

JPA does not force every entity to override `equals()`/`hashCode()` with one universal strategy. However, they become critical when entities are placed in a `Set`, used as `Map` keys, or compared across different transactions.

### 8.1. Keeping `Object`'s Defaults

If `Product` does not override these two methods, `equals()` uses Java object identity. This is consistent when all work occurs inside a single persistence context, since the same managed entity uses one object.

Inconvenience arises when the same record is loaded in two different persistence contexts: two objects share the same database key yet default `equals()` returns false. That is not a JPA bug; it is the semantics of `Object.equals()`.

### 8.2. Error-Prone Implementation: `equals()` and `hashCode()` Directly on Auto-Generated `id`

Example **not to copy blindly**:

~~~java
// Design trap illustration:
@Override
public boolean equals(Object other) {
    if (!(other instanceof Product p)) {
        return false;
    }
    return java.util.Objects.equals(id, p.id);
}

@Override
public int hashCode() {
    return java.util.Objects.hashCode(id);
}
~~~

There are at least two issues:

1. Two newly created `Product` objects with `id == null` are considered equal because `Objects.equals(null, null)` returns true, even though they are two independent new objects.
2. When an entity is added to a `HashSet` before `id` is assigned, and `id` later changes from `null` to a value, `hashCode()` changes. This can prevent `HashSet.contains(product)` from finding the object in its original bucket.

Example:

~~~java
Set<Product> products = new HashSet<>();

Product p = new Product("JAVA-042", "Java Book");
products.add(p); // hashCode may be computed from id == null

em.persist(p);   // id may be assigned immediately or when provider flushes
em.flush();

// If hashCode now differs from the hashCode when added,
// products.contains(p) can return false.
~~~

Putting a database-generated primary key into a hash function that mutates across the entity lifecycle requires careful thought. **Do not modify IDs with a setter to "resync" data**; that is the wrong direction.

### 8.3. A Strategy for Auto-Generated IDs: Compare Only When ID Is Non-Null

For a simple entity class with no entity inheritance hierarchy and no special comparison needs, consider this pattern:

~~~java
// Inside Product class:
@Override
public boolean equals(Object other) {
    if (this == other) {
        return true;
    }
    if (!(other instanceof Product p)) {
        return false;
    }

    Long currentId = getId();
    Long otherId = p.getId();
    return currentId != null && currentId.equals(otherId);
}

@Override
public int hashCode() {
    return Product.class.hashCode();
}
~~~

Idea:

- Same reference is always equal.
- Two new, differently referenced objects without IDs are not treated as the same entity merely because both have `null`.
- Two distinct `Product` instances sharing the same non-null ID can be considered equal by entity identity.
- `hashCode()` remains constant before and after ID generation, preserving the bucket if the object was already placed in a hash collection.

The trade-off is that a constant hash places many entities of the same class into one bucket, which can hurt efficiency for very large sets. This is only an **illustrative pattern for entities without inheritance**. In real projects, Hibernate proxies, entity hierarchies, overriding, tenant scope, and provider proxy generation can make determining "same entity type" more complex than `instanceof`. Choose and test a strategy fitting your actual mapping and provider; no single short `equals()` snippet fits every entity.

### 8.4. When Using an Immutable Business Key

If a business key is genuinely unique and **never changes over the entity's lifecycle**, you can consider basing `equals()/hashCode()` on that key rather than an auto-generated ID. For instance, `sku` is an immutable identifier assigned before creating `Product` and backed by a database unique constraint.

Important conditions:

- The value must be present when the object enters collections and remain stable afterward.
- Java normalization and comparison rules must align with the database unique constraint (e.g., handling case sensitivity or whitespace).
- The value must be unique within the right domain scope; if SKU is only unique **per store**, the store/tenant code may need to be included.
- If business rules allow editing SKUs or reusing codes, that key may be unsuitable for `equals()/hashCode()`.

**Natural keys vs. surrogate keys are data-design choices; business equality vs. persistence identity are object-semantics choices.** They can be related, yet they are not automatically identical.

### 8.5. Watch Out for Proxies and Inheritance

Hibernate can return a **proxy** instead of a plain class instance, especially for lazy associations. In that case:

~~~java
product.getClass() == other.getClass()
~~~

may fail if one side is a proxy subclass of the other. Conversely, using `instanceof` carelessly in a system with entity inheritance can treat two different entity types sharing an ID as equal, violating symmetry/transitivity of `equals()`.

Before choosing an entity comparison approach, clarify:

1. Are Hibernate proxies or bytecode enhancement used?
2. Does the entity participate in inheritance or share a table in a hierarchy?
3. Is the ID assigned upfront or generated after `persist()`?
4. Are entities placed in `HashSet`/`HashMap` while still transient?
5. Does the domain involve multiple datasources/tenants sharing ID ranges?

Avoid blindly using Lombok's `@Data` or `@EqualsAndHashCode` on entities with many associations without controlling which fields participate in comparison. Including lazy associations or bidirectional collections in `equals()/hashCode()` can trigger queries, cause infinite recursion, or mutate hashes.

## 9. Composite Keys: When Entity Identity Consists of Multiple Attributes

Not every primary key is a single `Long id`. A table may need to identify rows by two columns. Example of an enrollment table:

~~~sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
~~~

Here, row `(student_id = 5, course_id = 8)` differs from row `(student_id = 5, course_id = 9)`. A row cannot be identified by `student_id` alone because the same student can enroll in multiple courses.

### 9.1. Mapping with `@EmbeddedId`

Create a value class representing the composite ID:

~~~java
package com.example.school;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class EnrollmentId implements Serializable {
    @Column(name = "student_id")
    private Long studentId;

    @Column(name = "course_id")
    private Long courseId;

    protected EnrollmentId() {}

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
~~~

Entity using the composite key:

~~~java
package com.example.school;

import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.time.Instant;

@Entity
@Table(name = "enrollments")
public class Enrollment {
    @EmbeddedId
    private EnrollmentId id;

    @Column(name = "enrolled_at", nullable = false)
    private Instant enrolledAt;

    protected Enrollment() {}

    public Enrollment(EnrollmentId id, Instant enrolledAt) {
        this.id = id;
        this.enrolledAt = enrolledAt;
    }

    public EnrollmentId getId() {
        return id;
    }
}
~~~

Loading the entity:

~~~java
EnrollmentId key = new EnrollmentId(5L, 8L);
Enrollment enrollment = em.find(Enrollment.class, key);
~~~

With composite keys:

- The entire `EnrollmentId(studentId, courseId)` is the **entity identifier value**, corresponding to the composite PK in the table.
- The PK class must implement component-wise equality and consistent hashing, implement `Serializable`, and provide an appropriate no-argument constructor.
- PK values must remain stable across the entity lifecycle; for persisted entities, do not arbitrarily mutate PK fields.
- If mapping `Student` and `Course` associations alongside the composite key, `@MapsId` can synchronize foreign/primary keys per appropriate mapping. The example here maps only the two ID columns to stay focused on identity concepts.

JPA also supports `@IdClass`. With `@IdClass`, ID components are declared directly on the entity while a separate class describes the composite key. Both approaches map **one multi-column identity**, rather than creating multiple independent identities for the same entity.

### 9.2. Two Entities with the Same Field Values Do Not Necessarily Mean the Same Entity

If `EnrollmentId(5, 8)` and another entity also hold key pair `(5, 8)`, they remain distinct entities because **entity type is also part of identity semantics**. `EnrollmentId` only represents the key value structure, not a row instance or an `EntityManager`.

## 10. Where Are IDs Generated, and How Does That Matter?

JPA allows multiple ID-allocation strategies. When making design decisions, separate **the source of the value** from **the entity's identity**.

| Strategy | Example | Key Characteristics |
|---|---|---|
| Manual assignment | `@Id String code` set in constructor | Application generates ID before `persist()`; does not prove DB row exists |
| `GenerationType.IDENTITY` | DBMS auto-increment/identity column | ID typically supplied by DB on insert; can affect batch-insert capability |
| `GenerationType.SEQUENCE` | Database sequence | Provider fetches sequence value and can assign ID prior to `INSERT` |
| `GenerationType.TABLE` | Supporting ID allocation table | Provider uses a separate table to manage IDs; check contention/performance |
| `GenerationType.UUID` | Provider-generated UUID | Available in Jakarta Persistence 3.1; requires compatible provider and version |
| `GenerationType.AUTO` | Provider selects strategy | Actual mechanism depends on provider and database |

Example using a sequence in PostgreSQL:

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "product_seq_gen"
)
@SequenceGenerator(
    name = "product_seq_gen",
    sequenceName = "product_id_seq",
    allocationSize = 50
)
private Long id;
~~~

When using this mapping, the database schema and ID generation strategy must align with the `product_id_seq` sequence. `allocationSize` relates to how the provider allocates ID ranges, not just syntax. Do not arbitrarily change `IDENTITY` to `SEQUENCE` while the schema still uses an identity column without updating migrations and configuration accordingly.

### 10.1. Does UUID Solve Every Identity Problem?

UUIDs are often helpful when multiple services want to generate identifiers without coordinating directly with a central sequence. However:

- A UUID is an **ID value**, not Java reference identity.
- A UUID in the same field can serve as a primary key if the schema is designed accordingly.
- A UUID does not replace business unique constraints, transactions, or optimistic locking.
- UUID storage type, generation ordering, index locality, and UUID version can affect performance.

Thus, choosing UUID vs. integer keys mainly depends on data architecture and deployment needs; the concept of JPA entity identity itself does not change.

## 11. Identity in `@ManyToOne` Associations

Suppose an `OrderLine` entity references `Product`:

~~~java
@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    protected OrderLine() {}

    public Product getProduct() {
        return product;
    }
}
~~~

Three-layer connection:

~~~text
OrderLine Java object
  |
  | attribute: Product product
  v
Product Java reference / possibly a lazy proxy
  |
  | JPA entity identity: (Product, product.id)
  v
DB: order_lines.product_id ---> products.id (PRIMARY KEY)
~~~

In this example:

- `OrderLine.id` is the entity identity and PK of the **order line**, not of `Product`.
- `OrderLine.product` is a Java reference to a `Product` entity; it may hold a loaded object or a provider-managed lazy proxy.
- `order_lines.product_id` is a foreign key referencing `Product`'s PK.
- One `Product` can be referenced by many `OrderLine` instances; multiple Java references can point to the same managed instance inside the same persistence context.

When only the related entity's key is needed, some providers can extract the ID from a proxy without loading all entity fields; exact behavior depends on provider and access mode. Neither assume every `getProduct().getId()` issues SQL nor assume no SQL is ever issued across every configuration.

## 12. Do Not Confuse IDs with Other Attributes

| Attribute / Mechanism | Characteristic | Is It Entity Identity? |
|---|---|---|
| `@Id` / `@EmbeddedId` | Entity identifier | Yes |
| `@GeneratedValue` | How ID values are generated | Not identity by itself; used alongside `@Id` |
| `@Column(unique = true)` | Declares column/schema uniqueness | Not automatically `@Id` |
| Hibernate `@NaturalId` | Hibernate-specific natural ID declaration | Distinct from JPA `@Id` identity |
| `@Version` | Detects concurrent updates under optimistic locking | No |
| `System.identityHashCode()` | Hash related to JVM object identity | No |
| `equals()/hashCode()` | Java equality contract defined by class | Not automatically entity identity |
| Object reference `==` | Checks same Java instance | Does not imply DB row existence |

### 12.1. `@Version` Is Not Part of the Primary Key

Example:

~~~java
@Version
private long version;
~~~

`version` is used to detect update conflicts under optimistic locking. When a `Product` moves from version 3 to 4, it **is still the Product with ID 42**, not a new entity. A version number is not part of the primary key unless a data model deliberately designs a different key scheme, which is a separate problem.

### 12.2. Display Name vs. ID

A user may see "Java Book" as a `Product`'s name, yet renaming it does not change its PK. Similarly, a user email or displayed order code may be a business key while the primary key remains an internal number/UUID. When building APIs or UIs, clearly distinguish which field identifies the resource and which is merely for display.

## 13. Real-World Scenarios to Test Your Understanding

### Scenario A: Same Instance Within One Transaction

~~~java
Product p1 = em.find(Product.class, 42L);
Product p2 = em.find(Product.class, 42L);
~~~

If the entity exists and both operations share the same persistence context, `p1 == p2` is `true`. The provider manages one instance for identity `(Product, 42)`.

### Scenario B: Same Row, Two Different Requests

Request 1 and Request 2 create separate `EntityManager` instances and both load `Product` ID 42. `p1 == p2` is normally `false`, even though both objects represent the same record. `p1.equals(p2)` depends on how the entity implements `equals()`; there is no global rule forcing every entity to treat instances across two contexts as equal automatically.

### Scenario C: Two New Products Both with `id = null`

~~~java
Product p1 = new Product("JAVA-100", "Java Basics");
Product p2 = new Product("JAVA-200", "Java Advanced");
~~~

Both objects have `getId() == null` under auto-generation. They **are not the same Product**. Calling `Objects.equals(p1.getId(), p2.getId())` alone returns true, leading to a false conclusion.

### Scenario D: Two Entities in Different Tables Both Having `id = 42`

`Product(id=42)` and `Customer(id=42)` share the same **numeric value**, not the same **entity identity**; the primary keys belong to two different tables. Java code using only the numeric ID value to treat two objects as equal will be wrong.

### Scenario E: Merging a Detached Object

A `Product` with ID 42 is loaded in an earlier transaction, and the context then closes. When merged into a new context, the provider returns a managed instance; the old detached object keeps its original Java identity. **Use the instance returned by `merge()`** for subsequent operations in the new context.

### Scenario F: ID Changes After Adding to a `HashSet`

An entity is added to a `HashSet` while its ID is still null, and the provider later assigns an ID. If `hashCode()` depends on the ID, the hash structure may behave unexpectedly. Choose a stable hashing strategy or avoid putting entities with unstable identity into hashed collections.

### Scenario G: Multi-Tenant Applications

If each tenant has its own `products` table and each contains `id=42`, a bare ID alone is insufficient to identify an entity **application-wide**. You must include tenant or namespace in caches, APIs, access checks, and identity models appropriately. JPA persistence identity within a context and a table's primary key do not automatically ensure global uniqueness across tenants.

## 14. Design and Usage Rules in JPA Projects

When designing a new entity:

1. **Choose the right DB primary key**: single or composite, natural or surrogate, ID generation source, and related foreign keys.
2. **Map identity explicitly** via `@Id` or `@EmbeddedId`; ensure schema and mappings stay aligned.
3. **Keep IDs stable** once an entity has been persisted. Do not allow mutating PKs like ordinary business attributes.
4. **Separate business keys from the PK when needed**: a `sku` can be unique without being the primary key.
5. **Understand persistence context scope**: one managed instance per entity identity within a context; different contexts may return different objects.
6. **Define `equals/hashCode` intentionally** based on domain needs, unassigned ID values, entity inheritance, and provider proxies.
7. **Never use Java identity as a database key**: `==`, `Object.hashCode()`, and `System.identityHashCode()` do not replace PKs.
8. **Do not infer transaction state from IDs**: having an ID does not mean a row is committed, and being detached does not mean the entity has disappeared.
9. **Do not ignore DB constraints**: `@Id` and annotations describe mappings, while the database enforces `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY`.
10. **Handle concurrency separately**: the same ID does not guarantee two reads see identical data; use versioning/locking and appropriate transaction isolation.

### Practice Exercises

**Exercise 1.** Suppose `Product a = new Product("A", "One")` and `Product b = new Product("B", "Two")`. Both have `null` for `getId()`. Ask:

- What is `a == b`?
- What is `Objects.equals(a.getId(), b.getId())`?
- Why cannot the two results be used interchangeably to conclude they are the same entity?

**Hint:** They are two distinct Java objects, yet comparing two `null` values yields `true`; neither has a persistence ID capable of identifying them as one entity.

**Exercise 2.** Using the same `EntityManager em`, call `find(Product.class, 42L)` twice. If the row exists, do the results share the same reference? If each call uses an independent `EntityManager`, are they guaranteed to share the same reference?

**Hint:** Instance identity is guaranteed by JPA within the same persistence context, not across independent contexts.

**Exercise 3.** Design table `enrollments(student_id, course_id, enrolled_at)` so each student can enroll in each course only once. Propose the `PRIMARY KEY` and corresponding JPA mapping.

**Hint:** PK `(student_id, course_id)` and `@EmbeddedId` or `@IdClass`.

**Exercise 4.** A `Product` has `id=42` and `version=7`. When its name is updated, `version` becomes `8`. Do entity identity and the database primary key change?

**Hint:** No; `version` serves optimistic locking and does not replace ID.

Remember that **Java identity answers "is it the same object?", entity identity answers "is it the same entity in the persistence model?", and primary key answers "by which key does the database identify this row?"**. Clearly understanding each layer's scope enables accurate mappings, avoids object comparison bugs, and handles entities cleanly as they move across transactions, persistence contexts, and data layers.
