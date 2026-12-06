# Handling Entities in a `Set` When Keys Are Generated After Creation

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Entities and Identity

A JPA entity is often placed in a `Set` to avoid duplicates—for example, a roster of students enrolled in a course or a set of objects processed within a business unit of work. Trouble appears when the primary key (`id`) **does not exist at object creation** and is only assigned by the provider after `persist`, `flush`, or `INSERT` execution. If `hashCode()` depends directly on `id`, the very same object can change its hash code right after being added to a `HashSet`. Consequently, `contains()` and `remove()` can return incorrect results even though the object is still physically present in the set.

This article explains the root cause in Java's `equals()/hashCode()` contract, distinguishes JPA identity from object identity, and presents how to select a stable equality strategy when entities participate in a `Set`.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why an element's hash code **must not change** while the element resides in a `HashSet` or `HashMap`.
- Distinguish reference identity (`==`), entity identity (entity type + primary key), and business identity (business key).
- Describe when `@GeneratedValue` may assign an `id` value to a new entity.
- Reproduce the `HashSet.contains(entity) == false` bug after JPA assigns an ID.
- Implement `equals()` comparing IDs only when non-`null`, paired with a `hashCode()` that remains stable over the entity lifecycle.
- Choose among default object identity, generated ID, immutable business key, and application-assigned ID based on requirements.
- Recognize additional issues involving Hibernate proxies, entity inheritance, detached entities, and `Set`-mapped associations.
- Avoid wrong fixes such as putting Lombok's `@Data` on entire entities or mutating `hashCode()` across states.

## 2. Background: How Does a `Set` Detect Duplicate Elements?

In Java, `Set` is an interface representing a collection containing no two elements considered equal under their equality contract. `HashSet` typically relies on a hash table for fast lookup.

Suppose:

```java
Set<String> names = new HashSet<>();
names.add("An");
names.add(new String("An"));

System.out.println(names.size()); // 1
```

The two strings are separate objects, yet `equals()` returns `true`, so the `Set` keeps only one element.

### 2.1. The `equals()` and `hashCode()` Contract

`equals()` must obey the familiar properties:

- **Reflexive:** `x.equals(x)` is `true`.
- **Symmetric:** if `x.equals(y)`, then `y.equals(x)`.
- **Transitive:** if `x.equals(y)` and `y.equals(z)`, then `x.equals(z)`.
- **Consistent:** results stay stable while information used for comparison does not change.
- **Non-null:** `x.equals(null)` is `false`.

Contract between the two methods:

> If `a.equals(b)` is `true`, then `a.hashCode() == b.hashCode()` is mandatory.

The reverse is **not required**: two objects with the same hash code may still be unequal.

In a `HashSet`, lookup uses the hash code to locate a storage bucket and then checks equality. When an object's hash code changes after the object has been added to the set, the backing bucket structure does not reorganize itself for the new hash. That is the source of this subtle bug.

### 2.2. Pure Java Example: Mutating a Field Used in Hash Calculation

Without JPA yet, using just an object whose ID starts as `null`:

```java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

final class BadKey {
    Long id;

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof BadKey)) return false;
        return Objects.equals(id, ((BadKey) other).id);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(id);
    }
}

public class Demo {
    public static void main(String[] args) {
        BadKey key = new BadKey();
        Set<BadKey> set = new HashSet<>();

        set.add(key);
        System.out.println(set.contains(key)); // true

        key.id = 42L; // Simulates database/provider assigning ID.
        System.out.println(set.contains(key)); // May be false.
        System.out.println(set.size());         // Still 1.
    }
}
```

`BadKey` also contains another bug: two new objects both having `id == null` are treated as equal. This is unsuitable for many JPA entities because two unpersisted records are not automatically the same entity merely because neither has a key yet.

## 3. Why Does JPA Make This Problem So Visible?

Entities commonly declare auto-generated keys:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class Student {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    protected Student() {}

    public Student(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }
}
```

When code calls `new Student("An")`, the `id` field is typically `null`. Then:

```java
Student student = new Student("An");    // id == null
students.add(student);                 // Set computes hash for the first time

em.persist(student);                   // Entity becomes managed
em.flush();                            // May be needed to ensure INSERT completes
                                       // and generated ID is present in the example
```

When the provider actually assigns the ID depends on the generation strategy and implementation:

| Strategy / ID Source | Typical Behavior | Key Point to Remember |
|---|---|---|
| `GenerationType.IDENTITY` | Database generates key on `INSERT`; provider may execute an early insert to obtain the ID | Do not assume ID only exists after `commit()` |
| `GenerationType.SEQUENCE` | Provider fetches sequence value before insert, possibly right on `persist()` | ID may already exist before the row is committed |
| `GenerationType.TABLE` | Provider uses a helper table to generate IDs | Acquisition timing is determined by provider and management strategy |
| `GenerationType.UUID` / provider-generated UUID (if available) | ID may appear during persist | Can still start out `null` right after `new` |
| Application-assigned ID in constructor | Key already exists when object is created | Safe for hashing only if key never changes after adding to Set |

Therefore, teaching "the ID only appears after `flush`" does not hold for every provider and strategy. The shared condition to handle is that **the ID can transition from `null` to an assigned value while the object is already in a `Set`**.

### 3.1. Timeline of the Bug

```text
t0  Student s = new Student("An")
       id = null
       hashCode() = hash(null) = H0

t1  set.add(s)
       HashSet places s into the bucket corresponding to H0

t2  em.persist(s) / em.flush()
       provider assigns id = 42
       hashCode() = hash(42) = H1

t3  set.contains(s)
       HashSet searches in bucket H1
       s is still sitting in bucket H0
       => may return false
```

Neither `HashSet` is broken nor did Hibernate "lose" the entity: application code mutated the state used to compute the hash while the element sat inside the hash table.

Beyond `contains()`, the bug also hits `remove()`:

```java
boolean removed = set.remove(s); // May return false after id changes.
```

From an API perspective, if an element mutates in a way that affects equality while inside a `Set`, `Set` behavior is no longer guaranteed as intended. Do not rely on the new hash accidentally colliding with the old hash or a single run happening to return `contains() == true`.

## 4. Three Types of Identity to Keep Separate

Before writing `equals()`, decide what "two entities are equal" means in your model.

### 4.1. Reference Identity

```java
Student a = new Student("An");
Student b = new Student("An");

System.out.println(a == b); // false
```

`a == b` is true only when both variables reference the same Java object. Default `Object.equals()` uses this exact meaning, and `Object.hashCode()` remains stable for the same object during a run.

### 4.2. Entity Identity (Entity Type + ID)

```text
Student(id=42) from EntityManager A
Student(id=42) from EntityManager B
```

Two objects can be distinct Java instances yet represent the same `students.id = 42` record. If a `Set` must recognize them as the same entity, `==`-based equality will not suffice.

Note that JPA has a *persistence context identity map*: within a single persistence context, one entity type + ID maps to one managed instance. However, that does not guarantee the same Java reference **across two persistence contexts**, after `detach()`, or when reloaded.

### 4.3. Business Identity

A business key is meaningful, stable information in the domain, such as a governed ISO country code or an immutable identifier assigned right at object creation.

```text
Product(code = "SKU-1001")
```

If a business key is both **immutable** and **unique**, it can be used for `equals()/hashCode()`. However, fields such as `name`, `email`, `price`, or `status` can typically change or have complex uniqueness conditions. Using such fields as hash keys and then editing them while the object is inside a `Set` reintroduces the exact same bug.

**A database surrogate key** (auto-increment ID) and **a business key** (SKU) solve two different needs; they do not both have to participate in equality.

## 5. Common Mistake: `hashCode` Directly Based on a Late-Generated ID

Consider this commonly seen implementation:

```java
@Entity
public class Student {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    // ... constructors, getters ...

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Student)) return false;
        Student that = (Student) other;
        return id != null && id.equals(that.getId());
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(id); // Problematic.
    }
}
```

`equals()` handles two transient entities better by comparing IDs only when non-`null`, yet `hashCode()` still mutates as soon as JPA assigns the ID:

```text
new Student       -> id=null -> hash=0
managed Student   -> id=42   -> hash=42
```

Thus **fixing `equals()` alone is not enough**. You must consider the hash code across the entire entity lifecycle.

### 5.1. Another Trap: `null` Equals `null`

This snippet is even more dangerous:

```java
@Override
public boolean equals(Object other) {
    if (!(other instanceof Student)) return false;
    Student that = (Student) other;
    return java.util.Objects.equals(id, that.getId());
}
```

Two new entities with `id == null` are both considered equal:

```java
Student an = new Student("An");
Student binh = new Student("Binh");

Set<Student> students = new HashSet<>();
students.add(an);
students.add(binh);

System.out.println(students.size()); // Can end up as just 1!
```

Under a database-ID equality strategy, two different transient objects **must not be treated as equal merely because both lack an ID**.

## 6. Common Solution: `equals` by Existing ID, Stable `hashCode`

For an entity with a database-generated ID that needs identity comparison across persistence contexts, a common pattern is:

1. If same reference, they are equal.
2. If different entity type, they are not equal.
3. If ID is not yet assigned, two differently referenced objects are not equal.
4. When ID exists, compare the two IDs.
5. `hashCode()` always returns a stable value per entity type, **independent of ID**.

Example of a standalone `Student` entity without a JPA inheritance hierarchy:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "students")
public class Student {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false)
    private String name;

    protected Student() {
        // JPA requires a no-argument constructor.
    }

    public Student(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void rename(String name) {
        this.name = name;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }

        if (!(other instanceof Student)) {
            return false;
        }

        Student that = (Student) other;
        return getId() != null && getId().equals(that.getId());
    }

    @Override
    public int hashCode() {
        return Student.class.hashCode();
    }
}
```

In this pattern, two `Student` instances sharing the same non-null ID are treated as equal. `hashCode()` returns the hash code of a **fixed class literal** rather than calling runtime `getClass()`, so it never changes as the object transitions new → managed → detached.

With JPA/Hibernate proxies and complex inheritance models, defining "same entity type" requires deeper care (see section 10). The pattern here serves as a clean starting point for an independent entity type like `Student`.

### 6.1. Why Does This Not Violate the Hash Contract?

Suppose:

```java
Student first = ...;  // id=42
Student second = ...; // id=42, different instance
```

Because `first.equals(second) == true` and both return `Student.class.hashCode()`, the "equal objects must share the same hash" requirement is guaranteed.

Conversely:

```java
Student first = ...;  // id=42
Student other = ...;  // id=99
```

Two entities sharing a hash code remain valid because `equals()` distinguishes them. `HashSet` checks equality inside the hash bucket and thus keeps both.

### 6.2. What Happens When the ID Changes?

```text
Before persist:
  id=null
  equals(other transient)=false
  hashCode()=Student.class.hashCode()

After persist / ID assigned:
  id=42
  equals(other with id=42)=true
  hashCode()=Student.class.hashCode()
```

The hash does not change. The set still finds the object in its original bucket because that bucket is also the new hash's bucket.

Distinguish two kinds of stability:

- **Stable hash:** achieved using the fixed class hash.
- **Strictly invariant `equals` relation:** cannot be guaranteed across all situations when an ID transitions from null to a value, or if two different entities are mistakenly assigned the same ID.

This pattern solves the **hash bucket shift** problem when a generated ID appears. Once an entity receives an ID, it can also become equal to another entity already holding that ID; hence you still should not let two representatives of the same row live independently in one Set in an uncontrolled way. Ideally, manage entities consistently and avoid modifying IDs manually.

### 6.3. Do Not Hash by `getId()` Only After the Key Exists

This approach looks plausible but does not fix the bug:

```java
@Override
public int hashCode() {
    return id == null ? 31 : id.hashCode();
}
```

The value still changes from `31` to another hash code once the ID is generated. Any hash structure holding the entity can break. The hash must remain stable **from before adding to the Set** until removal from the Set.

## 7. Practical Experiment with `EntityManager` and `HashSet`

To observe this, create a persistence unit named `studentsPU` using `RESOURCE_LOCAL`, a compatible Hibernate/JPA provider, and a `students` table. An in-memory H2 database works well for lab exercises. Use the `Student` class name and mapping from section 6.

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

import java.util.HashSet;
import java.util.Set;

public class StudentSetDemo {

    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("studentsPU");

        try {
            EntityManager em = emf.createEntityManager();

            try {
                EntityTransaction tx = em.getTransaction();
                tx.begin();

                try {
                    Student student = new Student("An");
                    Set<Student> students = new HashSet<>();

                    students.add(student);

                    System.out.println("Before persist:");
                    System.out.println("id = " + student.getId());
                    System.out.println("contains = " + students.contains(student));

                    em.persist(student);
                    em.flush();

                    System.out.println("After ID generation:");
                    System.out.println("id = " + student.getId());
                    System.out.println("contains = " + students.contains(student));
                    System.out.println("size = " + students.size());

                    tx.commit();

                    System.out.println("After commit:");
                    System.out.println("contains = " + students.contains(student));
                } catch (RuntimeException failure) {
                    if (tx.isActive()) {
                        tx.rollback();
                    }
                    throw failure;
                }
            } finally {
                em.close();
            }
        } finally {
            emf.close();
        }
    }
}
```

Expected behavior with the constant `hashCode()` pattern: `contains(student)` remains `true` both before and after key generation. The exact moment the ID appears may be earlier than the `flush()` call because `IDENTITY` sometimes inserts right on `persist`.

`EntityManager` is created/closed in `try/finally`, and the transaction ends with commit or rollback. Keep **closing the context** separate from **hash stability**: even after the entity becomes detached following `em.close()`, the Java set still holds its reference.

> **Practice note:** `persistence.xml` must declare `studentsPU` and entity `demo.Student` properly, and the project needs the appropriate JPA provider and JDBC driver libraries. This is a raw `EntityManager` demonstration, not Spring `@Transactional` transaction management code.

### 7.1. Comparing Against the Broken `hashCode` Version

If you temporarily replace `Student.hashCode()` with:

```java
@Override
public int hashCode() {
    return java.util.Objects.hashCode(getId());
}
```

and rerun the program in the order **add to Set before JPA assigns ID**, the `contains` result after ID assignment can change. Exact symptoms depend on buckets, yet this already violates the safety invariant for mutable objects in `HashSet`.

Do not patch the Set by removing and re-adding elements whenever the provider assigns an ID, since multiple paths (persist/flush, cascade, associations) make key transitions hard to track. Choosing a stable hash or changing the object-storage strategy is far more reliable.

## 8. Two New Entities with Identical Data: How Should a `Set` Handle Them?

Given two students without IDs yet:

```java
Student an1 = new Student("An");
Student an2 = new Student("An");

Set<Student> students = new HashSet<>();

students.add(an1);
students.add(an2);

System.out.println(students.size()); // 2
```

With generated-ID equality, they are **two independent new entities**. Sharing a name does not prove they are the same business entity. When persisted, they can receive two distinct IDs and exist as two rows unless the database enforces a business constraint preventing that.

`Set` does not replace a `UNIQUE` constraint in the database. If two students cannot share a school code or two products cannot share an SKU, express that rule explicitly via business keys, validation, and appropriate constraints.

### 8.1. If You Need Deduplication Even Before Persisting

Consider three approaches:

1. There is an **immutable business key** supplied upfront and guaranteed unique: business-key equality may fit.
2. Use an **immutable ID assigned by the application right at creation** (such as a UUID) if the design permits: you can hash that stable ID.
3. If the need is only deduplicating by a business column during an import operation, maintain a `Set<String>` or `Map<String, DTO>` of import keys instead of forcing every entity's `equals` onto mutable data.

Never turn `name` into identity just to get `Set.size() == 1` when identical names are valid.

## 9. Choosing an `equals/hashCode` Strategy for Application Needs

There is no single optimal implementation for every domain. Start by asking: **must this set treat two entities from different persistence contexts as one element?**; **does the entity have a stable key right at `new`?**

| Strategy | How It Works | Pros | Risks / Limitations |
|---|---|---|---|
| **Default `Object.equals/hashCode`** | Equal when same Java reference | Stable hash; simple; avoids conflating transient entities | Detached entity and instance reloaded in another context are not equal |
| **DB-generated ID + ID-based hash** | Hash depends on `@GeneratedValue` | Good hash distribution once ID is stable | Breaks if added to a Set before ID is assigned |
| **DB-generated ID + constant hash per entity type** | Equals by non-null ID; unchanging hash | Supports same ID across contexts and stays stable on persist | Many objects share one bucket; proxies/inheritance need intentional handling |
| **Immutable business key** | Equals/hash by business code stable from `new` | Can deduplicate transient entities by domain rules | Key must be genuinely immutable and unique; requires clear design |
| **Upfront application-assigned ID** | UUID/canonical ID exists at object creation | Stable identifier before persist | Requires fitting ID design and DB/provider mapping |

### 9.1. Option A: Keep Default Equality

If the application only needs collections managing **the exact Java objects currently held**, without mixing detached entities with reloaded entities, you can omit overriding `equals()` and `hashCode()`:

```java
@Entity
public class Enrollment {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    // Do not override equals()/hashCode().
}
```

This is not inherently wrong. However, in domains needing to compare entities with the same ID across multiple persistence contexts, the default can introduce database-level duplicates in a `Set`.

### 9.2. Option B: Immutable Business Key

Suppose a `Country` entity has a fixed ISO code assigned prior to persist that **cannot be modified after creation**:

```java
@Entity
public class Country {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "iso_code", nullable = false,
            unique = true, updatable = false, length = 2)
    private String isoCode;

    protected Country() {}

    public Country(String isoCode) {
        this.isoCode = java.util.Objects.requireNonNull(isoCode);
    }

    public String getIsoCode() {
        return isoCode;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Country)) return false;
        Country that = (Country) other;
        return isoCode.equals(that.getIsoCode());
    }

    @Override
    public int hashCode() {
        return isoCode.hashCode();
    }
}
```

Conceptual example: the application must enforce that the code is always normalized (e.g., uppercase), present immediately after creation, and unchangeable; JPA's no-argument constructor may briefly leave the field uninitialized during internal provider phases. In real systems, enforce validation and immutability at the domain level rather than relying solely on `updatable = false`.

If users can edit the code or the business key is determined after the entity is already inside a `Set`, this strategy runs into the exact same mutable-hash bug.

### 9.3. Option C: ID Assigned at Creation Time

If the ID is a UUID generated by the application right on `new`, the stable ID can be used in `hashCode()`:

```java
@Entity
public class Document {

    @Id
    @Column(name = "id", nullable = false, updatable = false)
    private java.util.UUID id;

    protected Document() {
        // For JPA.
    }

    public Document(String title) {
        this.id = java.util.UUID.randomUUID();
        this.title = title;
    }

    @Column(nullable = false)
    private String title;

    public java.util.UUID getId() {
        return id;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Document)) return false;
        Document that = (Document) other;
        return id != null && id.equals(that.getId());
    }

    @Override
    public int hashCode() {
        return id == null ? Document.class.hashCode() : id.hashCode();
    }
}
```

Note that this example is safe only under the premise that **every business object placed into a Set already has a UUID and never changes its ID**. During JPA's instantiation lifecycle, `id` can temporarily be `null` at certain moments. If any flow uses the object while `id` is still `null`, the hash can still mutate; design to avoid that. `@GeneratedValue` does not appear here because the application assigns the ID.

## 10. Hibernate Proxies and Entity Inheritance: Do Not Ignore Entity Types

Hibernate often uses proxies or bytecode enhancement to defer data loading. A proxy can be an object of a runtime-generated subclass:

```java
Student student = em.find(Student.class, id);
Student reference = em.getReference(Student.class, id);
```

If implemented as:

```java
if (getClass() != other.getClass()) {
    return false;
}
```

then a `Student` instance and a `Student` proxy can have different runtime classes despite representing the same record. Using `instanceof Student` in section 6's example avoids normal subclass discrepancies for a standalone entity type.

However, `instanceof` also needs thought under JPA inheritance models:

```text
Person (parent entity)
  |
  +-- Student (child entity)
  |
  +-- Teacher (child entity)
```

If two entity subclasses share IDs in a hierarchy with shared identity, you must define equality in terms of **persistent entity type**, not merely Java class or numeric key. Conversely, if independent entity types happen to share equal IDs, they must not automatically be considered the same record.

### 10.1. Avoid Inconsistent Runtime Class Choices

Potentially broken example:

```java
@Override
public int hashCode() {
    return getClass().hashCode();
}
```

With a proxy subclass, the runtime hash code can differ from the real entity's hash code. Even if IDs match, if `equals()` treats them as equal while hashes differ, the `equals/hashCode` contract is broken.

Some Hibernate-based implementations use provider APIs like `Hibernate.getClass(entity)` or inspect `HibernateProxy` to resolve the persistent class. That can depend on Hibernate version, proxy state, and may affect lazy initialization. When supporting proxies and complex hierarchies, choose an implementation suited to your **provider/version** and explicitly define which entity types may compare equal.

Section 6's `Student.class.hashCode()` pattern deliberately uses a fixed class literal, so **it never changes across proxy subclasses**. For entities with inheritance, establish a consistent equality policy across the hierarchy; do not blindly copy a pattern from a child entity to a parent entity when inheritance is present.

### 10.2. Avoid Accessing Proxy Fields Directly

In `equals()`, calling `that.getId()` is generally more proxy-compatible than reading `that.id` directly. Across many providers and configurations, a proxy's ID can be accessed without loading the full entity, though you should not treat that optimization as guaranteed across every provider.

Strictly avoid dragging lazy associations into `equals()` or `hashCode()`:

```java
// Do not build equality like this:
return java.util.Objects.equals(name, that.name)
    && java.util.Objects.equals(orders, that.orders);
```

Doing so can trigger extra SQL, fail when the context is closed, or cause recursion on bidirectional associations. Entity equality should rely on the **chosen identity**, not the entire graph.

## 11. `Set` in JPA Associations: Why Bugs Ripple Through the Application

An entity can be an element of a plain Java `Set` or an association collection managed by the JPA provider:

```java
@Entity
public class Course {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToMany
    private Set<Student> students = new HashSet<>();

    // ...
}
```

When adding `Student` to `course.students` **before `Student` receives an ID**, ID-based hashing can cause:

- `course.getStudents().contains(student)` to return unexpected results after persist.
- `course.getStudents().remove(student)` to fail even though the student is in the collection.
- Domain-layer membership add/remove logic to misbehave; synchronizing the association to the database becomes unpredictable.
- Provider-managed collection snapshots and dirty checking to become unreliable when element equality/hash mutates.

Example:

```java
Student student = new Student("An");
Course course = new Course();

course.addStudent(student); // Internally uses Set<Student>.

// Within an appropriate transaction, when Student is persisted
// and ID transitions from null -> assigned value:
em.persist(student);

// With a changing hash code, the following operation may fail to find it:
course.removeStudent(student);
```

`Course` in this snippet is a hypothetical example with a constructor and `addStudent/removeStudent` methods wrapping a `Set`, not a complete runnable class. Persisting the association still depends on **owning side, cascade, and transaction**. A stable hash ensures `Set` correctness, yet **does not automatically persist associations** or replace foreign-key/join-table constraints.

### 11.1. Do Not Confuse "`Set` Prevents Duplicates" with "The Database Has No Duplicate Rows"

`HashSet` prevents duplicates based on `equals()` of in-memory objects. The database prevents duplicates via primary keys, unique constraints, and relational rules:

| Situation | What Enforces Deduplication? |
|---|---|
| Adding the same Java reference twice to a `HashSet` | `Set` and equality |
| Adding two detached entities with the same database ID | `equals()/hashCode()` strategy |
| Creating two new entities with the same name | Business validation and unique constraint if required by domain |
| Inserting two rows into an association join table | Constraints/PK/unique on the join table and mapping |
| Concurrent transactions creating records with the same business key | Database constraint and transaction error handling |

Never rely on a `Set` as a substitute for database constraints in systems with concurrent access.

### 11.2. A Practical Technique: A Set of Keys Instead of a Set of Entities

In some use cases where you only need to track processed IDs, data can be stored as:

```java
Set<Long> processedStudentIds = new HashSet<>();
```

A set of IDs avoids entity proxy/lifecycle issues, **provided the ID already exists and is immutable when added to the Set**. While an entity is transient and lacks an ID, `null` cannot serve as a unique identifier; in that case use a stable business key or a dedicated temporary processing key.

This is a clean choice for batch logic, deduplication, or membership checks when the system only needs identity rather than holding managed entities.

## 12. Why Should You Avoid `@Data` to Generate `equals/hashCode` on Entities?

Lombok's `@Data` typically generates `equals()`, `hashCode()`, and `toString()` from class fields. On entities, this can pull unsuitable fields into identity:

```java
// Requires extreme caution; example not recommended:
@Data
@Entity
public class Student {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @OneToMany(mappedBy = "student")
    private Set<Enrollment> enrollments;
}
```

Risks:

1. Late-generated `id` mutates the hash.
2. Business edits to `name` also mutate the hash.
3. `enrollments` can force hash/equality to trigger lazy loading, spend queries, or fail outside a persistence context.
4. Bidirectional associations can cause `toString()/equals()/hashCode()` recursion.
5. Two transient entities with matching field values may be treated as the same entity despite having no database identity.

If using Lombok, consider generating only needed getter/setter/constructor annotations, and explicitly write `equals()/hashCode()` according to your identity policy. Do not assume `@EqualsAndHashCode(onlyExplicitlyIncluded = true)` automatically solves the issue when including a mutable `id` field; hash calculation must still be examined.

## 13. Performance: Does a Constant `hashCode` Make `HashSet` Slow?

Because every `Student` returns `Student.class.hashCode()`, all instances land in one hash bucket. `HashSet` remains semantically correct, yet lookups can take longer than with a well-distributed hash, especially when the Set grows very large.

Look at the actual scale:

- If each Set holds only tens or hundreds of entities, prioritizing correctness is usually reasonable.
- If a single Set holds hundreds of thousands of entities, a constant hash can become a bottleneck; benchmark performance and consider a different data structure.
- Within one persistence context, holding too many managed entities also strains memory and dirty checking; huge Sets should not be a default choice anyway.
- If the application has an **immutable business key** or an **immutable ID assigned before inserting into the Set**, hashing by that key is both stable and well-distributed.

On modern Java versions, `HashMap` uses more sophisticated collision handling than a plain linked list under certain conditions, yet you should not rely on that for performance when all elements intentionally share a single hash code.

The rule to keep: **get the equality contract right first**, then pick data structures, scopes, and keys fitting the data volume.

## 14. Testing Critical Behavior

An entity with a generated ID used inside a `Set` should be tested with scenarios reflecting its real lifecycle, not just when the ID already exists.

### 14.1. Two New Entities Must Stay Distinct

```java
@Test
void twoTransientStudentsRemainDistinct() {
    Student a = new Student("An");
    Student b = new Student("An");

    Set<Student> set = new HashSet<>();
    set.add(a);
    set.add(b);

    assertEquals(2, set.size());
}
```

### 14.2. The Same Object Must Remain Findable in the `Set` After ID Assignment

```java
@Test
void generatedIdMustNotBreakSetLookup() {
    Student student = new Student("An");
    Set<Student> set = new HashSet<>();
    set.add(student);

    EntityTransaction tx = em.getTransaction();
    tx.begin();
    try {
        em.persist(student);
        em.flush();

        assertNotNull(student.getId());
        assertTrue(set.contains(student));
        assertTrue(set.remove(student));
        assertTrue(set.isEmpty());

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
```

Here `em` is a resource-local `EntityManager` created and closed properly by an integration fixture. `@Test` and `assert...` assume JUnit is present in the project. This scenario is more valuable than a unit test setting the ID via reflection because it exercises real key generation from the provider/database.

### 14.3. Detached and Managed Instances with the Same ID

```java
Student detached = ...; // Retrieved from closed context A.
Student managed = em.find(Student.class, detached.getId());

assertNotSame(detached, managed);
assertEquals(detached, managed);
assertEquals(detached.hashCode(), managed.hashCode());
```

For the comparison to test two distinct objects, the fixture must ensure `detached` came from closed context A while `managed` is fetched in context B. Do not assume `assertNotSame` holds if both are retrieved from the same persistence context.

### 14.4. Modifying a Business Field Must Not Change the Hash

```java
Student student = new Student("An");
int before = student.hashCode();

student.rename("An Nguyen");

assertEquals(before, student.hashCode());
```

### 14.5. Test Proxies and Inheritance If Used by the Application

If the provider creates proxies, test symmetric equality between a real entity and a reference with the same ID, along with matching hash codes. If the entity participates in an inheritance hierarchy, add tests for different subclasses and overlapping IDs according to how the provider stores identity. Define expectations before writing `equals()` for a hierarchy to avoid asymmetric results.

**These are recommended test scenarios for this lesson**, not claims that tests were executed in a specific project.

## 15. Frequently Asked Questions

### "Why Is `Set.size()` Still 1 While `contains()` Returns `false`?"

`HashSet` still holds the entry. When the field used by `hashCode()` changes, the entry's bucket placement does not update automatically. `size()` counts stored elements; `contains()` hashes the current state and searches the new bucket, failing to find the entry sitting in the old bucket.

### "If I Add Entities to the `Set` Only After `persist`, Does the Bug Go Away?"

If the ID is definitely already assigned and never changes again, ID-based hashing can stay stable while the entity sits in the Set. However, cascade persist, workflows building new graphs, and operations on transient entities easily violate an "add only after ID exists" discipline. Design for all real execution paths.

### "Should I Manually Set `id` Right After `new` So the Hash Never Changes?"

Never arbitrarily assign IDs manually to an entity using `@GeneratedValue` assuming the provider will accept it. If choosing application-managed IDs, design the mapping and generation mechanism accordingly from the start and keep the ID immutable.

### "Can I Use `Objects.hash(id)` If `equals` Only Compares Non-Null IDs?"

That still suffers from the hash changing when `id` goes from `null` to non-`null`. A valid `equals()` contract cannot keep `HashSet` working properly if a stored element's hash code changes.

### "Must Every JPA Entity Override `equals/hashCode`?"

No. If you only need to identify the same Java object within a single persistence context, default `Object.equals/hashCode` can be enough. Override when domain rules and collections genuinely need the same database identity recognized across contexts or when using a stable business key. A broken implementation is worse than not overriding.

### "Does Class-Based `hashCode` Make Two Entities with the Same ID in Different Tables Equal?"

Not if `equals()` checks entity type properly. Matching hash codes **do not make two objects equal**; `HashSet` still runs `equals()` to distinguish them. For hierarchies or proxies, entity-type discrimination must be consistent.

### "Can I Use `List` Instead of `Set` to Avoid This?"

`ArrayList` does not use hash buckets, so it avoids the specific "lost bucket" bug when hashes mutate. However, `List.contains` and `List.remove(Object)` still rely on `equals()`, which can break if equality shifts; additionally, `List` permits duplicates. Switching to `List` is appropriate only if it matches domain semantics, not as a substitute for a well-defined identity policy.

### "Does Closing the `EntityManager` Change `hashCode`?"

With the fixed `Student.hashCode()` implementation, no. Closing the context turns managed entities into detached ones, yet Java objects and existing IDs remain intact. If a custom hash touches lazy associations/proxies, closing the context can cause errors; that is why equality should stay decoupled from the graph.

## 16. Comprehensive Practice Exercise

Build a "student course enrollment" flow with:

- `Student`: auto-generated ID, mutable name.
- `Course`: auto-generated ID, holds a collection of students.
- A service that adds a new student to `Set<Student>` before JPA persists it.
- Another use case that reloads the student with a fresh `EntityManager` and checks set membership.
- A database with an appropriate foreign-key join table if using a many-to-many relationship.

Follow these steps in order:

1. Implement a `Student.hashCode()` computed from the generated ID. Observe `contains`/`remove` around `persist`.
2. Replace it with the stable implementation from section 6. Keep the workflow identical and observe again.
3. Add two new `Student` instances with the same name; explain why the `Set` keeps both.
4. Load a `Student` from a second persistence context; explain when the two instances are treated as equal.
5. Rename a `Student` already inside the `Set`; verify lookup and removal operations.
6. Introduce a hypothetical unique business key and decide whether equality should switch to that key.
7. Write a brief note distinguishing immutability of a hash key from immutability of business data.
8. Verify foreign keys/join tables, cascade, and transactions independently of the `Set` issue.

When inspecting SQL, remember JPA may run `INSERT` before `commit` to obtain an ID. Record **the moment the ID transitions from `null` to non-`null`**, and compare the same object's hash before and after that point.

## 17. Key Principles to Remember

| Situation | Appropriate Action |
|---|---|
| Entity has generated ID, added to `HashSet` before persist | Do not compute hash from an ID field that will change |
| Two transient entities both have `id == null` | Never automatically treat them as equal |
| Need to recognize the same entity across contexts | Consider `equals` by non-null ID paired with a stable hash |
| No need for database-ID equality | Keep default `Object` equality |
| Immutable and unique business key available | Can base equality/hash on the business key |
| Application-assigned ID present at creation | Can hash by ID if key is strictly never modified while in a Set |
| Hibernate proxies or inheritance involved | Consistently identify persistent entity type; avoid arbitrary runtime class hashing |
| Entity has association collections | Avoid placing mutable/lazy associations in `equals/hashCode` |
| Using Lombok on entities | Do not use `@Data` as a default equality shortcut |
| Very large sets with constant hash | Consider another immutable key, a Set of raw IDs, or an appropriate structure and benchmark |

**Main takeaway:** For JPA entities whose primary key is generated after creation, *database-level entity identity stabilizes after persist, yet the object's hash code must be designed to stay stable from the moment the object enters a `Set`*. If comparing entities by generated ID, checking non-null IDs paired with an ID-independent hash is a common choice; if requirements differ, pick reference identity or an immutable upfront key and apply it consistently across the entire entity lifecycle.
