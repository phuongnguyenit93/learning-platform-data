# Records, Immutable Classes, and Choosing the Right Model for Entities or Projections in Hibernate

## 1. Architectural Question: Not Every Object Fetched from the Database Is an Entity

In an application using Hibernate ORM, the same `books` record can be represented by several kinds of Java objects:

- **Entity:** an object representing an entity with an identity and lifecycle managed by `Session`/`EntityManager`. Hibernate can track changes and synchronize them to the database.
- **DTO/projection:** an object holding only the values needed for a query, report, or response. It is not managed as an entity and does not automatically emit SQL when its data changes.
- **Value object/embeddable:** an object describing a value belonging to another entity, such as a shipping address or date range. It typically lacks an independent identity and lifecycle.
- **Immutable entity:** an entity treated by Hibernate as read-only with respect to state updates, though it still has an identity and can be queried as an entity.

Java `record`, immutable Java classes, and the `@Immutable` annotation all relate to the idea of "not modifiable," yet **they do not mean the same thing**. Choosing the wrong representation can cause entities to fail mapping, break lazy loading, silently skip updates, or cause projections to pull far too much data.

For example, a book list screen only needs the ID, title, and author name. It does not necessarily need to load full `Book`, `Author`, and other associated entities:

```text
Database
  books(id, title, author_id, available, version, ...)
  authors(id, name, ...)
           │
           ├── Entity query
           │     → Managed Book in persistence context
           │     → has identity, dirty checking, lifecycle
           │
           └── Projection query
                 → BookSummary(id, title, authorName)
                 → plain data snapshot, not managed
```

This chapter focuses on choosing among **records, immutable classes, encapsulated mutable entities**, and **Hibernate immutable entities** for entity mapping and data retrieval.

## 2. Four Different Meanings of Immutability

A Java type can be immutable at one layer while still remaining updatable at another layer.

| Concept | Scope of guarantee | Example | What is not guaranteed |
|---|---|---|---|
| Java record | Record component fields are `final`; cannot be reassigned after construction | `record BookSummary(Long id, String title) {}` | Objects referenced inside the record may still be mutable |
| Immutable Java class | API/design disallows mutating state after construction | `final` class, `private final` fields, defensive copies of mutable data | Does not prevent SQL updates to database records |
| Hibernate `@Immutable` entity | Hibernate skips updating entity state via normal dirty checking | Read-only `CurrencyCode` catalog entity | Not a database constraint blocking all `UPDATE`s, bulk DML, or external actors |
| Business/database immutability | Rule "once an invoice is issued, it cannot be edited" enforced by design | Permissions, constraints, triggers, auditing, versioning model | Does not emerge automatically from Java `final` or `@Immutable` alone |

**Java object** immutability answers "can code mutate this object's state?" **Hibernate mapping** immutability answers "does Hibernate treat this entity's state as something to track for updates?" **Business** immutability answers "is data allowed to change anywhere in the system?"

Do not treat those three layers as interchangeable.

## 3. What Is a Java Record and What Does It Provide?

A Java `record` is concise syntax for describing a structured data aggregate. Records became an official feature in Java 16. Given:

```java
public record BookSummary(Long id, String title, String authorName) {}
```

Java generates the equivalent members:

- Fields holding the three components with `private final` access.
- A canonical constructor accepting the three parameters in declaration order.
- Accessors `id()`, `title()`, `authorName()`, rather than JavaBean getters `getId()`.
- Value-based `equals()` and `hashCode()` over components; `toString()` displaying the data.

Usage example:

```java
BookSummary first = new BookSummary(
        42L, "Hibernate Fundamentals", "Linh");
BookSummary second = new BookSummary(
        42L, "Hibernate Fundamentals", "Linh");

System.out.println(first.title());  // Hibernate Fundamentals
System.out.println(first.equals(second)); // true: equal by value
System.out.println(first);
// BookSummary[id=42, title=Hibernate Fundamentals, authorName=Linh]
```

**Records fit when:** an object simply carries a meaningful set of values, needs no independent identity/lifecycle, needs no proxying/entity enhancement, and needs no field mutation after creation. Because the code is concise and the constructor takes all components, records are especially useful for read models and query projections.

### 3.1. Records Can Include Validation

Records do not have to be completely passive. Invariants can be checked in a compact canonical constructor:

```java
import java.util.Objects;

public record BookSummary(Long id, String title, String authorName) {
    public BookSummary {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(title, "title");
        Objects.requireNonNull(authorName, "authorName");

        if (title.isBlank()) {
            throw new IllegalArgumentException("Book title must not be blank");
        }
    }
}
```

The checks above execute **every time the record is constructed**, including when Hibernate instantiates a projection via constructor expression. If a database column contains `NULL` while the constructor rejects `null`, the query will fail. Projection nullability contracts must match actual data and `LEFT JOIN` semantics.

### 3.2. Record Immutability Is Shallow

Record fields are `final`, yet if a field references a `List`, `Map`, array, or mutable object, the contents of that object can still change:

```java
import java.util.ArrayList;
import java.util.List;

record UnsafeBookCard(Long id, List<String> tags) {}

List<String> source = new ArrayList<>(List.of("JPA"));
UnsafeBookCard card = new UnsafeBookCard(5L, source);

source.add("Hibernate");
System.out.println(card.tags()); // [JPA, Hibernate]

card.tags().add("ORM");          // Still mutates the underlying List!
```

Copy input data to avoid sharing mutable collections:

```java
import java.util.List;
import java.util.Objects;

public record BookCard(Long id, List<String> tags) {
    public BookCard {
        Objects.requireNonNull(id, "id");
        tags = List.copyOf(tags);
    }
}
```

`List.copyOf()` produces an unmodifiable list while also rejecting `null` elements. If elements inside the List are themselves mutable objects, consider **deep copying** where appropriate. Arrays and legacy date types such as `java.util.Date` also require defensive copying when used inside immutable DTOs.

A record can contain methods, static fields, and implement interfaces, yet **cannot extend another class**; every record is `final` and cannot declare additional instance fields beyond its components. This is a crucial limitation when compared with JPA entities.

## 4. Why Are Records Usually Unsuitable as `@Entity`?

A standard JPA entity typically requires:

1. A non-`final` class with a `public` or `protected` no-argument constructor.
2. An `@Id` or `@EmbeddedId` identifier.
3. The ability for Hibernate to instantiate from SQL results, manage state, and bind associations.
4. Support for lazy loading/proxying per configuration, dirty checking, and state mutation.

Records conflict with those traditional requirements: records are `final`, component fields are `final`, the canonical constructor requires all parameters, and records lack a standard empty constructor as expected for JPA entities. Certain Hibernate runtime capabilities may relax some JavaBean requirements, but **do not infer that records are supported as entities merely because Hibernate supports records in other contexts**.

The following example should **not be used as a portable entity**:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

// Anti-pattern: not a standard JPA entity.
@Entity
public record BookRecord(
        @Id Long id,
        String title) {
}
```

Even if a specific version/provider can instantiate it via special mechanisms, a record still fits poorly with managed entity state updates:

- No setters or mutable fields for Hibernate to apply state transitions like a normal entity.
- Being `final` hinders subclass-based proxying; lazy associations require suitable mechanisms.
- Records use value equality across all components, unlike entity identity mapped by primary key.
- A database record can change over time; an existing record instance holds a snapshot of old values, not a live tracked object reflecting updates.

**Default choice:** use a regular JPA class for entities; use records for projections/DTOs. For embedded value objects, some Hibernate versions support records as `@Embeddable`, explained in a later section.

## 5. Entities Can Be Tightly Encapsulated While Remaining Mutable to Hibernate

Not every entity needs public setters for every field. You can design a business-oriented API, hiding state mutations behind methods that enforce invariants.

Example:

```java
package com.example.library.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private boolean available;

    @Version
    private Long version;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "author_id", nullable = false)
    private Author author;

    protected Book() {
        // Constructor for JPA/Hibernate.
    }

    public Book(String title, Author author) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
        if (author == null) {
            throw new IllegalArgumentException("Missing author");
        }
        this.title = title;
        this.author = author;
        this.available = true;
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public boolean isAvailable() { return available; }
    public Author getAuthor() { return author; }
    public Long getVersion() { return version; }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
        this.title = newTitle;
    }

    public void markBorrowed() {
        if (!available) {
            throw new IllegalStateException("Book is already borrowed");
        }
        available = false;
    }
}
```

Related entity:

```java
package com.example.library.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "authors")
public class Author {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Author() {}

    public Author(String name) {
        this.name = name;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

Placing `@Id` on a field selects **field access**; Hibernate can access fields directly rather than depending on public setters. When a `Book` is managed, calling `book.rename(...)` is still observed by Hibernate via dirty checking and synchronized upon flush inside a transaction.

```java
import org.hibernate.Session;
import org.hibernate.Transaction;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Book book = session.get(Book.class, 42L);
        if (book == null) {
            throw new IllegalArgumentException("Book 42 not found");
        }
        book.rename("Hibernate from Basics to Advanced");
        tx.commit(); // Dirty checking → UPDATE when needed.
    } catch (RuntimeException | Error error) {
        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackError) {
                error.addSuppressed(rollbackError);
            }
        }
        throw error;
    }
}
```

The entity above is **not immutable** at the Java state level: it simply restricts how state is modified via the business API. This design fits business entities that undergo state transitions well. Do not equate "no public setters" with "Hibernate will not update."

### Entity Identity Differs from Record Equality

Records `BookSummary(42, "A")` and `BookSummary(42, "B")` are unequal because `title` differs, even though they describe the same ID. In Hibernate, two entity retrievals with the same ID in the same persistence context typically share the same Java object identity. An entity can change attributes while still representing the same entity.

Therefore, do not auto-generate `equals()/hashCode()` on entities based on all mutable fields the way records do. When defining entity equality, consider IDs generated after `persist()`, transient entities, proxies, and hash-based collections. Do not choose a record for an entity just to get "built-in `equals/hashCode`."

## 6. Immutable Class: When You Need an Immutable Class Without Using Record

An immutable DTO can be a regular Java class with `private final` fields exposing only constructors and getters:

```java
package com.example.library.readmodel;

import java.util.List;
import java.util.Objects;

public final class BookDetails {
    private final Long id;
    private final String title;
    private final List<String> tags;

    public BookDetails(Long id, String title, List<String> tags) {
        this.id = Objects.requireNonNull(id);
        this.title = Objects.requireNonNull(title);
        this.tags = List.copyOf(tags);
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public List<String> getTags() { return tags; }
}
```

This option is useful when you need to:

- Follow JavaBean `getXxx()` conventions expected by a specific library or serializer.
- Provide multiple constructors or semantically named factory methods.
- Customize `equals()/hashCode()` or read-model identity logic.
- Hide internal representation and keep a stable public API over time.
- Support Java versions prior to records.

An immutable class does not automatically become a Hibernate entity. When used as a projection, Hibernate simply invokes the matching constructor. If a similar class is intended as an entity, JPA requirements regarding non-final classes, empty constructors, persistent fields, and state hydration still apply. An "immutable Java DTO" and an "immutable Hibernate entity" are two distinct designs.

Records are usually concise and clear for flat data; immutable classes help when APIs or initialization logic require extra customization. Both work well as projections.

## 7. Hibernate `@Immutable`: A Read-Only Entity from the ORM Perspective

Hibernate provides `org.hibernate.annotations.Immutable` to mark an entity as immutable for change tracking. Example of a catalog table that rarely changes at runtime:

```java
package com.example.library.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.Immutable;

@Entity
@Immutable
@Table(name = "language_codes")
public class LanguageCode {
    @Id
    @Column(length = 10)
    private String code;

    @Column(nullable = false, length = 100)
    private String displayName;

    protected LanguageCode() {}

    public String getCode() { return code; }
    public String getDisplayName() { return displayName; }
}
```

`LanguageCode` entities still have identity, are loaded, and participate in the persistence context. The difference is that Hibernate **does not dirty-check/flush `UPDATE`s** from normal state changes on an entity marked immutable. This can reduce snapshot-retention overhead for dirty checking on read-only data.

Example illustrating behavior not to misunderstand:

```java
LanguageCode language = session.get(LanguageCode.class, "vi");
// No public setter exists in the design above.
// Even if reflection or an internal method mutates displayName,
// @Immutable still causes Hibernate to skip updating that entity
// via standard dirty checking.
```

**`@Immutable` does NOT mean:**

- Hibernate locks the database table or revokes `UPDATE` privileges from the JDBC user.
- All `INSERT`s, `DELETE`s, native SQL, or bulk DML are completely blocked.
- Every object referenced by the entity becomes deeply immutable.
- Data cannot be modified by other actors such as migrations, admin tools, or independent services.

For HQL/JPQL bulk updates targeting an immutable entity, behavior and warning/error levels depend on Hibernate configuration and version. Do not rely on `@Immutable` as a data security mechanism. If a table must be immutable system-wide, add database privileges, constraints/triggers, or an append-only business design.

### 7.1. Why Is It Still a Regular Class?

The `LanguageCode` entity still:

- Has `@Entity` and `@Id`.
- Has a protected no-arg constructor.
- Does not declare the class `final`.
- Allows Hibernate to instantiate objects via standard mapping rules.

The `@Immutable` annotation governs the ORM's **update policy**; it does not turn the entity into a Java record. Therefore, these two designs are fundamentally different:

```java
@Entity
@Immutable
class LanguageCode { /* Entity with identity, managed by Session */ }

record LanguageOption(String code, String label) {
    // Plain projection, not an entity.
}
```

### 7.2. Be Especially Careful with the Second-Level Cache

Slowly changing reference data can fit Hibernate's second-level cache, yet `@Immutable` **does not automatically enable second-level caching**. Caching requires configuring a provider and region; for entities that truly never change, a read-only cache strategy may be appropriate.

If the table is updated outside the application, even `@Immutable` entities can become stale in cache. Use an appropriate invalidation/expiry strategy, or avoid caching that data. An ORM immutability policy does not turn the database into a frozen data source.

## 8. Do Not Confuse `@Immutable` with Read-Only Sessions and `updatable=false`

Hibernate/JPA offers several mechanisms affecting updates, operating at different scopes:

| Mechanism | Primary effect | Typical scope | Appropriate when |
|---|---|---|---|
| `@Immutable` on entity | Hibernate skips state updates via dirty checking | Mapping of the entire entity | Reference data / objects treated as virtually fixed |
| `session.setReadOnly(entity, true)` | Marks one managed instance read-only in the current session | A specific entity instance | A query/workload only needs to read |
| `session.setDefaultReadOnly(true)` | Defaults subsequent entity loads to read-only | A session | Processing controlled read-heavy blocks |
| `@Column(updatable = false)` | Excludes that column from entity-mapping SQL `UPDATE` | A single column | Column written only on insert, e.g., `createdAt` |
| `@Transactional(readOnly = true)` | Framework transaction hint/policy | A method/transaction | Optimizing read workloads in Spring |
| DB permissions/constraints | Prevents unauthorized operations at the database | Database/table/column | Protecting data independently of applications |

With `@Column(updatable = false)`:

```java
import jakarta.persistence.Column;
import java.time.Instant;

@Column(nullable = false, updatable = false)
private Instant createdAt;
```

Hibernate omits `createdAt` from SQL `UPDATE` generated from normal mappings, while other entity fields can still update. This does not make the Java object itself immutable.

With `session.setDefaultReadOnly(true)` or `setReadOnly(entity, true)`, do not confuse their goal with "consistent reads under snapshot isolation." Consistency guarantees depend on database transaction isolation. Also note that read-only flags affect how Hibernate dirty-checks entities, not database permissions.

In Spring, `@Transactional(readOnly = true)` is typically an optimization hint for the transaction manager/ORM; depending on configuration, it may alter flush mode or pass JDBC hints. It is not a hard barrier blocking all SQL writes. If read-only enforcement is a safety rule, design proper database permissions and business-layer checks.

## 9. Records as Projections: Clean and Clear Read Models

A **projection** is a query result containing only the needed fields. Hibernate can instantiate classes or records via JPQL/HQL constructor expressions. Projections work well for lists, reports, aggregations, and API responses.

Assume the `Book` and `Author` entities from section 5 have the `Book.author` association mapped. A read model:

```java
package com.example.library.readmodel;

public record BookSummary(
        Long id,
        String title,
        String authorName) {}
```

Querying with JPA `EntityManager`:

```java
import com.example.library.readmodel.BookSummary;
import jakarta.persistence.EntityManager;
import java.util.List;

public List<BookSummary> findAvailableBooks(EntityManager em) {
    return em.createQuery(
            "select new com.example.library.readmodel.BookSummary(" +
            "    b.id, b.title, a.name" +
            ") " +
            "from Book b " +
            "join b.author a " +
            "where b.available = :available " +
            "order by b.id",
            BookSummary.class)
            .setParameter("available", true)
            .getResultList();
}
```

HQL/JPQL constructor expression `select new ...` requires the **fully qualified** class name and a constructor matching the order and types of the expressions. For a record, that is typically the canonical constructor. If you reorder `BookSummary(Long id, String title, String authorName)` and forget to update the query, Hibernate can throw a result-construction error when creating or executing the query.

Data flow:

```text
SELECT b.id, b.title, a.name
FROM ...
      │
      ▼
Hibernate reads scalar values
      │
      ▼
new BookSummary(id, title, authorName)
      │
      ▼
Record holds values only; not in persistence context
```

The example above **does not require** loading entire `Book` or `Author` managed entities just to extract three values, provided the query truly selects only those three scalar expressions. Hibernate still executes the SQL/joins implied by the query. Projections do not guarantee every query is faster: performance also depends on indexes, predicates, joins, pagination, and data volume.

### 9.1. DTO Projections Are Snapshots and Do Not Self-Update

```java
BookSummary dto = em.createQuery(
        "select new com.example.library.readmodel.BookSummary(" +
        "b.id, b.title, a.name) " +
        "from Book b join b.author a where b.id = :id",
        BookSummary.class)
        .setParameter("id", 42L)
        .getSingleResult();

String title = dto.title();
// Cannot call dto.setTitle(...); records have no setters.
// Hibernate does not track BookSummary to UPDATE the database.
```

To rename a book, load the managed entity in a transaction and invoke the business method:

```java
Book managed = em.find(Book.class, dto.id());
managed.rename("New Title");
// Commit/flush in transaction synchronizes the entity when needed.
```

A projection does not automatically become a managed entity merely because a component is named `id`. Having the primary key only lets callers read it or use it to load the real entity when executing a write command.

### 9.2. Record DTOs Also Fit Aggregate Queries

A projection does not have to correspond one-to-one with a table row or entity. It works well for reporting:

```java
package com.example.library.readmodel;

public record AuthorBookCount(Long authorId,
                              String authorName,
                              Long bookCount) {}
```

```java
List<AuthorBookCount> counts = em.createQuery(
        "select new com.example.library.readmodel.AuthorBookCount(" +
        "  a.id, a.name, count(b)" +
        ") " +
        "from Author a left join a.books b " +
        "group by a.id, a.name " +
        "order by a.name",
        AuthorBookCount.class)
        .getResultList();
```

Querying `a.books` assumes `Author` has a `@OneToMany(mappedBy = "author")` collection; the simple `Author` class in section 5 did not declare that collection. Without mapping `a.books`, query from `Book` and join to `Author` according to your actual model.

With `count()`, the typical JPQL result type is `Long`. For `sum`, `avg`, `coalesce`, or casts, check the expression's return type so the record constructor matches. When using native SQL, dedicated result mapping may be required; do not assume every native query automatically invokes a record constructor like a JPQL constructor expression.

### 9.3. Projections Can Return Immutable Classes

There is no requirement that projections must be records. An immutable class with a matching constructor also works:

```java
package com.example.library.readmodel;

public final class BookRow {
    private final Long id;
    private final String title;

    public BookRow(Long id, String title) {
        this.id = id;
        this.title = title;
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
}
```

```java
List<BookRow> rows = em.createQuery(
        "select new com.example.library.readmodel.BookRow(b.id, b.title) " +
        "from Book b order by b.id",
        BookRow.class)
        .getResultList();
```

Choose records for concise data carriers; choose classes when you need getter APIs, compatibility with older tools, or custom constructors/factories.

## 10. Queries Selecting Entities vs. Selecting Projections

These two queries have different semantics:

```java
// Query A: fetches Session-managed entities.
List<Book> entities = em.createQuery(
        "select b from Book b where b.available = true",
        Book.class)
        .getResultList();

// Query B: fetches only the fields needed for display.
List<BookSummary> summaries = em.createQuery(
        "select new com.example.library.readmodel.BookSummary(" +
        "  b.id, b.title, b.author.name" +
        ") " +
        "from Book b where b.available = true",
        BookSummary.class)
        .getResultList();
```

| Characteristic | Entity query | DTO/record projection |
|---|---|---|
| Result | Managed entity (while session is open) | New object carrying only values |
| Persistence context identity | Yes, per entity by ID | No for DTO |
| Dirty checking | Yes for mutable entities | No |
| Lazy associations | May be proxies/lazy collections | Only contains data selected into the DTO |
| Business updates | Ideal: load entity and call domain methods | Does not update directly |
| Selecting only a few columns | Usually loads basic mapped columns of the entity; depends on fetch plan | Explicitly selects expressions/columns |
| Use outside transaction/session | Detached entities carry lazy loading risks | Usually safe if DTO contains only scalar values |
| Equality | Decided by identity/domain semantics | Record defaults to comparing all components |
| Purpose | Domain model and state changes | Read models, UI/API, reports |

When an endpoint only displays the 20 newest books, a projection query with pagination typically creates a cleaner data contract. When handling "borrow book," "change author," or "cancel order," managed entities and transactions ensure business mutations are synchronized by Hibernate.

### Do Not Wrap a Managed Entity Inside a Record Thinking It Is Detached

Example:

```java
public record BookWrapper(Book book) {}
```

`BookWrapper` is a record, yet component `book` is still a mutable entity. If the `Book` object remains managed in the session, mutating it can still trigger SQL. If detached, accessing uninitialized lazy associations can still throw errors. A record is only immutable with respect to its **references**; it does not make referenced objects immutable or detached.

To keep DTOs independent of Hibernate, choose scalar values or appropriate immutable value objects:

```java
public record BookResponse(Long id,
                           String title,
                           String authorName,
                           boolean available) {}
```

If nested DTOs are needed, map data before closing the session. Be careful not to trigger N+1 queries inside a loop converting entities to DTOs.

## 11. Records as `@Embeddable`: A Different Case from `@Entity`

An **embeddable** is a value object stored as part of its owning entity. Unlike an entity, an embeddable typically has no ID and no independent persistence lifecycle.

Starting with Hibernate ORM 6.2+, Hibernate supports using Java records as embeddables in supported mappings. Example:

```java
package com.example.library.domain;

import jakarta.persistence.Embeddable;

@Embeddable
public record PostalAddress(String street, String city) {}
```

Owning entity:

```java
package com.example.library.domain;

import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "members")
public class Member {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(name = "street",
                column = @Column(name = "shipping_street")),
        @AttributeOverride(name = "city",
                column = @Column(name = "shipping_city"))
    })
    private PostalAddress shippingAddress;

    protected Member() {}

    public void changeShippingAddress(String street, String city) {
        this.shippingAddress = new PostalAddress(street, city);
    }

    public PostalAddress getShippingAddress() {
        return shippingAddress;
    }
}
```

The schema might be:

```sql
CREATE TABLE members (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    shipping_street VARCHAR(255),
    shipping_city VARCHAR(255)
);
```

When Hibernate reads the record, it constructs `PostalAddress` from the corresponding columns. Because a record does not allow mutating `street` or `city`, business operations typically **replace the entire value**:

```java
Member member = em.find(Member.class, memberId);
member.changeShippingAddress(
        "123 Nguyen Trai", "Ha Noi");
// Flush/commit evaluates changes on the Member entity.
```

Key takeaways:

- `Member` remains a normal managed entity; `PostalAddress` is simply a value belonging to the entity.
- Record `PostalAddress` has no `@Id` of its own and needs no separate identity map by key.
- Record embeddable support is a **Hibernate/version capability**. If the project must run across multiple JPA providers or older versions, verify actual support or use an embeddable class with a no-arg constructor.
- Do not assume every `@Embeddable` usage can become a record, especially composite identifiers, nested associations, or provider-specific configurations. Verify support for your exact version.

### 11.1. Embeddable Class When Portability Is Required

A traditional version:

```java
import jakarta.persistence.Embeddable;

@Embeddable
public class PostalAddressValue {
    private String street;
    private String city;

    protected PostalAddressValue() {}

    public PostalAddressValue(String street, String city) {
        this.street = street;
        this.city = city;
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }
}
```

This class has no public setters, yet Hibernate can populate fields via field access. API-level immutability differs from making every field `final`. You must respect the ORM's instantiation constraints when portable mappings are required.

### 11.2. Avoid Confusing Embeddables with JSON/Serialized Values

`@Embedded` typically maps value-object attributes into columns on the **owning entity's table**. It does not automatically create a JSON column or serialize the entire record into a blob. Using JSON mappings, custom types, or converters is a different mechanism from ordinary `@Embeddable` structures and requires corresponding configuration.

## 12. Should Records Be Used as Identifiers?

A composite identifier represents multiple key columns, such as `OrderLineId(orderId, lineNumber)`. Records offer convenient value equality, making it tempting to use a record as an ID.

However, composite IDs sit at the intersection of the JPA specification and Hibernate's support for embeddables/identifiers:

- For **portable JPA** code, an ID class or embeddable class following specification and target-provider rules is a more predictable choice.
- Some Hibernate versions support records in certain embeddable forms, but do not assume every `@EmbeddedId`, `@IdClass`, or composite-key record works across all versions.
- Identifiers must remain **stable** across the entity lifecycle. Mutating key components after an entity is managed is an entirely different matter from replacing an embedded address.

Traditional example:

```java
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {
    private Long orderId;
    private Integer lineNumber;

    protected OrderLineId() {}

    public OrderLineId(Long orderId, Integer lineNumber) {
        this.orderId = orderId;
        this.lineNumber = lineNumber;
    }

    public Long getOrderId() { return orderId; }
    public Integer getLineNumber() { return lineNumber; }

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

This class satisfies the common pattern for embeddable composite keys: no-arg constructor, `Serializable`, and `equals()`/`hashCode()` based on key components. The exact choice between `@EmbeddedId` and `@IdClass` also depends on the domain's associations and schema.

## 13. Data Lifecycle: Choosing Which Type for Each Use Case

Decision tree:

```text
Does the object have identity and need Hibernate lifecycle management?
                  │
           ┌──────┴──────┐
           │             │
          Yes            No
           │             │
           ▼             ▼
     @Entity class   Is it a value belonging to an entity?
           │             │
           │       ┌─────┴─────┐
           │       │           │
           │      Yes          No
           │       │           │
           │       ▼           ▼
           │   @Embeddable    Projection / DTO
           │   class/record      │
           │   (version-dep.)    ├── record: concise data carrier
           │                     └── immutable class: flexible API
           ▼
   Does state need to mutate across transactions?
           │
      ┌────┴────┐
      │         │
     Yes        No
      │         │
      ▼         ▼
 Managed       @Immutable entity
 mutable       if DB row is read-only data
 entity        for Hibernate
```

Some concrete scenarios:

| Scenario | Typically appropriate choice | Reason |
|---|---|---|
| Books with available/borrowed state changing per business rules | Mutable `Book @Entity` class with invariant-checking methods | Has ID, version, dirty checking, and transactions |
| Book listing with ID, title, authorName | `record BookSummary(...)` | Reads only a few columns; no entity tracking needed |
| Language or country code tables that rarely change | `@Entity @Immutable` class | Still referenced by ID and mapped in associations; reduces dirty checking |
| Member's shipping address | `@Embeddable` class, or record when Hibernate/version supports it | No independent identity; replaced as a whole value |
| Report of book counts per author | `record AuthorBookCount(...)` | Aggregate result; does not represent an entity |
| Command changing order state | Managed entity with domain methods and `@Version` | Requires commit, rollback, and concurrency control |
| Immutable API payload needing JavaBean getters/legacy serializer | Immutable Java class | Controls API and compatibility |
| Snapshots/audits requiring multiple persisted versions | Dedicated entity per audit row or append-only model | Business immutability requires long-term write/storage rules |
| Data updated externally that the app only views | Projection or read-only entity with proper refresh/cache strategy | Avoids unintended synchronization and keeps freshness intentional |

These choices are not rigid rules. For instance, a tiny lookup table can be fetched as a DTO record if used purely for display. `@Immutable` is helpful when other entities reference that lookup table via associations or need to query it as an entity.

## 14. Immutable Entities in Transactional and Concurrent Systems

A read-only entity does not by itself guarantee consistency across a multi-step read-and-write workflow.

For example, a user opens a book edit screen:

1. Transaction A queries `BookSummary(42, "Old Title", "Linh")`.
2. Transaction B changes the book's title and commits.
3. The user in Transaction A submits an edit request based on the data they saw.
4. The application must load the current entity and decide whether to permit the edit based on version/business conditions.

The record in step 1 is a **value snapshot of a query result**; it does not track database changes. Do not treat an "immutable record" as a guarantee that the database did not change while the user was viewing the screen.

In the `Book` entity from section 5, `@Version` supports optimistic locking when the entity is updated. If the client needs to detect stale updates across separate requests, the application can also return the version in the DTO:

```java
public record BookEditView(Long id,
                           String title,
                           Long version) {}
```

Then the service checks the expected version when processing the command and uses an appropriate transaction. The system must still handle optimistic-lock exceptions or update conflicts. Merely reading `version` into a record does not trigger locking by itself.

Conversely, `@Immutable` on `LanguageCode` means "the application does not update this catalog via dirty checking." It does not prevent migrations/admins from editing the table. When the database changes externally, the persistence context or second-level cache may hold stale data until refreshed, evicted, or a new session is created according to cache policy.

## 15. Boundaries Between Entities, DTOs, and API Responses

A common architectural mistake is returning entities directly in JSON responses and letting the serializer touch lazy associations. That can cause:

- `LazyInitializationException` if the session has already closed.
- N+1 queries if the serializer iterates across associations while the session is open.
- Bidirectional reference cycles in the entity graph.
- Exposing internal fields the API never intended to publish.
- Tightly coupling clients to database mapping structure.

Record DTOs help define clear response contracts:

```java
public record BookListItem(
        Long id,
        String title,
        String authorName,
        boolean available) {}
```

In the query layer, fetch only the needed fields and return the data:

```java
public List<BookListItem> listBookItems(EntityManager em) {
    return em.createQuery(
            "select new com.example.library.readmodel.BookListItem(" +
            "b.id, b.title, a.name, b.available) " +
            "from Book b join b.author a order by b.id",
            BookListItem.class)
            .setMaxResults(50)
            .getResultList();
}
```

`BookListItem` must be placed in the exact package `com.example.library.readmodel` specified in HQL. The result holds plain values, so JSON serialization does not need to touch additional lazy relationships. In large datasets, add filters, stable pagination, and matching indexes instead of returning every row.

You do not have to share the exact same record across the persistence layer and public API. API contracts may require versioning, custom field names, or mapping from internal read models to separate response models. In particular, adding a component to a record alters its canonical constructor and positional instantiations, so consider query and consumer compatibility.

### 15.1. N+1 Does Not Disappear Just by Choosing Records

If you write:

```java
List<Book> books = em.createQuery(
        "select b from Book b", Book.class).getResultList();

List<BookListItem> results = books.stream()
        .map(b -> new BookListItem(
                b.getId(),
                b.getTitle(),
                b.getAuthor().getName(),
                b.isAvailable()))
        .toList();
```

then `b.getAuthor().getName()` can trigger extra queries for lazy associations. Having a record as the output cannot fix input data that was loaded in an N+1 pattern.

Constructor-expression projection queries with explicit joins selecting `a.name` are generally clearer for list use cases. However, joining across collection associations, pagination, and aggregations must be designed carefully to avoid duplicate rows or broken page results.

### 15.2. Projections Can Contain Nulls

Suppose `Book.author` is optional and the query uses a `left join`; `a.name` can be `null`. If the record constructor requires non-null values, the query will fail when encountering a book without an author. The solution lies in the data contract: allow nulls intentionally, use `coalesce(a.name, 'Unknown')`, or filter out unmatched records with a predicate. Do not remove validation merely to hide unexpected schema errors.

## 16. Memory and Performance Optimization: Do Not Choose by Shortest Syntax

The cost of a Hibernate query includes SQL, network, JDBC row materialization, entity hydration, persistence context overhead, dirty checking, and serialization. Projections can reduce some of those costs, though optimization depends on query type.

| Factor | Loading entities | Scalar projection → record |
|---|---|---|
| Selected columns | Per entity mapping/fetch plan | Only requested expressions |
| Entity state tracking | Yes for managed entities | None for the DTO itself |
| First-level cache | Managed by identity | Records are not placed in the identity map |
| Dirty checking | Yes for mutable entities | None for records |
| Lazy associations | May create proxies and be accessed later | Contains only data passed to constructor |
| DTO allocation | May require an extra mapping step | Record instantiated directly from query |
| SQL joins | Depends on fetch plan/query | Depends on HQL/JPQL expressions |
| Suitable for updates | Yes | Requires loading entity for commands |

Practical notes:

- Projections save resources only when the query actually selects less data or avoids unnecessary managed entities.
- Entities are advantageous when the same transaction has already loaded that entity and performs multiple related operations; the identity map avoids creating multiple managed instances for the same identifier.
- Projections returning large volumes still consume memory per record; paginate, stream/chunk, or batch appropriately.
- Records holding many strings, lists, or nested DTOs are not free. Deep copies increase allocations yet remain necessary when true immutability is required.
- Do not put `List<Book>` of managed entities inside a record expecting to eliminate persistence context overhead.

For read-only data that rarely changes, `@Immutable` entities with second-level caching can be a different optimization from projections. Choose based on query patterns, update frequency, and consistency needs, rather than which construct is "newer."

## 17. A Complete Flow: Reading with Records, Writing with Entities

Here is how both representations combine in application services.

**Reading lists** uses projections:

```java
package com.example.library.service;

import com.example.library.readmodel.BookSummary;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookQueryService {
    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public List<BookSummary> findAvailable() {
        return em.createQuery(
                "select new com.example.library.readmodel.BookSummary(" +
                "b.id, b.title, a.name) " +
                "from Book b join b.author a " +
                "where b.available = true order by b.id",
                BookSummary.class)
                .setMaxResults(100)
                .getResultList();
    }
}
```

**Writing mutations** uses managed entities:

```java
package com.example.library.service;

import com.example.library.domain.Book;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookCommandService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void borrow(Long bookId) {
        Book book = em.find(Book.class, bookId);
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }
        book.markBorrowed();
        // When the transaction commits, Hibernate flushes as needed.
    }
}
```

Both services use the same `Book` mapping yet have distinct responsibilities:

```text
GET /books
    → BookQueryService
    → SELECT id, title, authorName
    → List<BookSummary> (record)
    → JSON response

POST /books/42/borrow
    → BookCommandService
    → EntityManager.find(Book.class, 42)
    → Managed Book, book.markBorrowed()
    → Transaction commit → UPDATE books ...
```

This example uses Spring `@Transactional` to show business boundaries. Plain Hibernate applications can do the same with `SessionFactory.openSession()` and `Transaction`, managing commit/rollback/close with try/finally. Choosing records or entities does not replace the application's transaction policy.

## 18. Common Mistakes and Correct Mental Models

| Misconception or practice | Why it is problematic | Right approach |
|---|---|---|
| "Records are immutable, so use them directly as `@Entity`" | Final record, final fields, constructor, and lifecycle do not fit standard JPA entity requirements | Use classes for entities; records for DTOs/projections or supported embeddables |
| "Without setters, Hibernate cannot update" | Under field access, dirty checking still observes fields modified via business methods | Distinguish API encapsulation from `@Immutable` |
| "`@Immutable` protects the database from all updates" | Native SQL, bulk DML, admins, and other services can still alter data | Add DB constraints and permissions if immutability is a hard rule |
| "A record holding a List makes the whole List immutable" | Records only freeze the reference | Defensive copy; consider deep copying |
| "A projection has an ID, so Hibernate manages it as an entity" | DTOs are not attached to the persistence context | To write, load the managed entity inside a transaction |
| "Records prevent every N+1 issue" | N+1 depends on how queries/associations are fetched | Use scalar projections and appropriate joins/fetches |
| "`@Transactional(readOnly=true)` forbids DB updates" | Typically an optimization hint, not an authorization mechanism | Design proper permissions and transaction/database policies |
| "`@Embeddable` records work on every JPA provider" | Support depends on JPA/Hibernate version and mapping style | Verify compatibility or use an embeddable class |
| "Projection snapshots always reflect the latest database" | Values can become stale as soon as another transaction commits | Define freshness requirements; re-query/lock/version as needed |
| "`@Immutable` entities always fit low-write tables" | Periodic updates, cache invalidation, and bulk maintenance may still be needed | Design explicit reference-data update lifecycles |
| "Renaming a record component alone leaves queries unaffected" | Constructor expressions depend on order/types; Java callers depend on accessors | Synchronize read models, HQL, and response contracts |

## 19. Choosing Models from Business Requirements

Suppose a library system has four requirements:

**Requirement A — Changing borrow/return status.** Books have an ID, version, and status changing inside transactions. Choose mutable entity class `Book`, business API `markBorrowed()`/`markReturned()`, and `@Version` when conflict detection is needed. Do not use a record as the entity.

**Requirement B — Displaying the 20 newest books.** The UI only needs ID, title, and author. Choose a `BookSummary` record via constructor projection with stably ordered pagination. Do not pass raw entity graphs to HTTP responses.

**Requirement C — Publication language codes.** The `language_codes` table has an ID and is generally read-only. If multiple entities reference it as an entity, `LanguageCode @Entity @Immutable` works well. If only a dropdown list is needed, a `LanguageOption` projection may suffice.

**Requirement D — Member address.** Addresses have no separate ID, are stored as columns in `members`, and are usually replaced as a whole value. Use an `@Embeddable` class, or a record when your Hibernate stack supports that mapping. Do not create a separate entity just to use a record.

From those four requirements emerges the primary criterion: **the object's role in the persistence lifecycle**, followed by immutability needs and Java syntax.

## 20. Remembering Responsibility Boundaries

```text
JAVA RECORD / IMMUTABLE DTO CLASS
  ├─ Holds values for read models / APIs / reports
  ├─ Has immutable constructor and API by design
  └─ Not managed by Hibernate as an entity

JPA / HIBERNATE ENTITY CLASS
  ├─ Has identity, mapping, lifecycle
  ├─ Can be managed inside Session / EntityManager
  ├─ Supports dirty checking and UPDATEs in transactions
  └─ Can restrict mutation API via domain methods

@IMMUTABLE ENTITY
  ├─ Still an entity with ID and mapping
  ├─ Hibernate treats entity state as read-only for dirty checking
  └─ Does not create database-wide immutability constraints

@EMBEDDABLE VALUE OBJECT
  ├─ Belongs to another entity; has no independent entity lifecycle
  ├─ Regular class is the portable choice
  └─ Record supported in certain Hibernate versions/mappings
```

When designing with Hibernate, ask in sequence: **Is this an entity managed by identity? Does its state need to be updated across transactions? Is it merely a value belonging to another entity or projected data from a query?** Answering these three questions helps you choose consistently among entity classes, immutable entities, embeddables, and record DTOs.
