# Avoiding Lazy Associations in `equals`, `hashCode`, and `toString`

When designing **entities and identity** in JPA, three familiar Java methods—`equals()`, `hashCode()`, and `toString()`—can trigger unexpected SQL queries if they access *lazy associations*. Worse, in bidirectional association models, they can cycle between entities and cause infinite recursion. When the `EntityManager` is already closed, accessing an uninitialized association can throw a loading exception.

The foundational rule is:

> **Do not include `@ManyToOne`, `@OneToMany`, `@OneToOne`, `@ManyToMany` associations or entity collections in `equals()`, `hashCode()`, and `toString()`.** Choose a stable identity criterion, use only the required attributes, and avoid traversing the entity graph from these methods.

This lesson explains how these bugs happen, how to select an entity equality strategy, caveats around Hibernate proxies, and how to use Lombok safely in a JPA application.

## 1. These Three Methods Are Called More Often Than You Think

`equals`, `hashCode`, and `toString` serve different roles:

| Method | When It Is Called | Entity Design Requirement |
|---|---|---|
| `equals(Object)` | Comparing two objects, finding elements in collections, checking duplicates | Reflect the chosen equality concept; avoid accessing associations |
| `hashCode()` | Inserting objects into a `HashSet`, using as `HashMap` keys | Consistent with `equals`; never change while acting as a key |
| `toString()` | Logging, debugging, inspecting objects, or string concatenation | Concise, safe, never automatically traverses related data |

Even when developers do not call them directly, logging frameworks, IDE debuggers, and auto-generation libraries still invoke them.

Example:

```java
log.debug("Order: {}", order);  // Logger may invoke order.toString().
Set<Book> books = new HashSet<>();
books.add(book);                 // HashSet invokes book.hashCode().
boolean found = books.contains(book);  // Uses hashCode and may use equals.
```

If these methods traverse `order.getCustomer()` or `book.getReviews()`, what looks like plain in-memory Java code can trigger SQL queries or fail unexpectedly.

## 2. How Does Lazy Loading Relate to `equals`, `hashCode`, and `toString`?

### 2.1. How Lazy Associations Work

Suppose `Book` references `Author`:

```java
@Entity
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String title;

    @ManyToOne(fetch = FetchType.LAZY)
    private Author author;
}
```

When querying `Book`, the JPA provider may defer loading the full `Author` data. In Hibernate, the association may be represented via a proxy or bytecode enhancement. When code actually accesses the related content, the provider may need to run an extra query.

```java
Book book = em.find(Book.class, bookId);

// In some cases, this issues extra SQL to load Author:
String authorName = book.getAuthor().getName();
```

Note JPA defaults: `@ManyToOne` and `@OneToOne` default to `FetchType.EAGER`, whereas `@OneToMany` and `@ManyToMany` default to `FetchType.LAZY`. Thus, to express lazy-loading intent on `@ManyToOne`, explicitly declare `fetch = FetchType.LAZY`. Whether lazy loading actually occurs still depends on association type, provider, and configuration.

### 2.2. Accessing Associations in Seemingly Harmless Methods

A dangerous implementation:

```java
@Override
public String toString() {
    return "Book{" +
            "id=" + id +
            ", title='" + title + '\'' +
            ", author=" + author +
            '}';
}
```

Concatenating `author` into the string can invoke `author.toString()`. If `author` is an uninitialized proxy, the provider may query the database to fetch the author's data. When fetching a list of many `Book` items and logging each element, this easily inflates query counts and even causes an N+1 query issue.

```mermaid
flowchart TD
    A["Log a Book"] --> B["Book.toString()"]
    B --> C["Access book.author"]
    C --> D{"Is Author already loaded?"}
    D -->|No, persistence context open| E["May issue extra SQL"]
    D -->|No, context closed| F["May throw lazy initialization error"]
    D -->|Already loaded| G["Call Author.toString()"]
    E --> G
    G --> H["If Author.toString() traverses books: possible recursion"]
```

Key point: **`FetchType.LAZY` is a strategy for deferring loads**, not a guarantee that a Java method call will strictly avoid issuing SQL. With Hibernate proxies, even calling a method on the proxy itself (including an entity-overridden method) can sometimes initialize the proxy. Nevertheless, removing association access from these three methods eliminates the most common path that traverses the entire entity graph.

## 3. Bugs That Can Happen When Including Associations in These Three Methods

### 3.1. N+1 Queries Triggered by `toString` or `equals`

Example:

```java
List<Book> books = em.createQuery(
        "SELECT b FROM Book b", Book.class
).getResultList();

for (Book book : books) {
    System.out.println(book); // If toString traverses author, it causes extra loads.
}
```

The main query may fetch only the book list; each `toString()` reading an uninitialized author's attribute can trigger an additional query. The exact SQL count depends on shared authors, caching, and the provider.

With `equals()` or `hashCode()`, the issue is even harder to spot: a single `Set.contains(book)` call can indirectly traverse an association.

### 3.2. Errors When the `EntityManager` Is Closed

Previously loaded objects become *detached* when the `EntityManager` closes. If a lazy association was not loaded yet and `toString()` attempts to access it, Hibernate may throw `LazyInitializationException`:

```java
Book book;

EntityManager em = emf.createEntityManager();
try {
    book = em.find(Book.class, bookId);
} finally {
    em.close();
}

// Not guaranteed to be safe if toString() crosses a lazy association.
System.out.println(book);
```

Whether this error occurs depends on the association's actual load state and provider implementation. Do not "fix" this by blindly changing every association to `EAGER`, as that can cause the application to load far more data than needed.

### 3.3. Infinite Recursion with Bidirectional Associations

Bidirectional structure example:

```java
@Entity
class Author {
    @Id
    private Long id;

    @OneToMany(mappedBy = "author")
    private List<Book> books = new ArrayList<>();
}

@Entity
class Book {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Author author;
}
```

If `Book.toString()` prints `author`, while `Author.toString()` prints `books`, the two methods can loop:

```text
Book.toString()
  -> Author.toString()
       -> Book.toString()
            -> Author.toString()
                 -> ...
```

The result can be a `StackOverflowError`. The same issue arises when `equals()` or `hashCode()` compares full bidirectional associations.

### 3.4. Mutating Collections Make `hashCode` Unstable

Suppose `Book.hashCode()` is computed from `reviews`. When a new review is added to the collection, the book's hash code can change. If the book is already inside a `HashSet`, subsequent `contains` or `remove` calls may fail to locate it.

Even when the collection is fully loaded, **using a mutable association to compute `hashCode` violates the `HashMap`/`HashSet` contract**.

### 3.5. Risk of Data Leaks in Logs

Entity associations can hold customer emails, internal details, or extensive data that should not be logged. A `toString()` printing the entire graph makes logs overly verbose and exposes sensitive data. Print only fields deliberately chosen for observability.

## 4. Understand Entity Identity Before Writing `equals`

In JPA, distinguish three concepts:

1. **Java reference equality:** `a == b`, meaning the exact same object in memory.
2. **Database record equality:** two entities representing the same primary key within the same entity type and identity scope.
3. **Business equality:** two objects sharing the same stable business key, such as a system-assigned unique product code.

Within a single persistence context, JPA maintains one managed instance per identity. However, when two different `EntityManager` instances load the same record, you can receive two distinct Java objects:

```java
Book fromFirstManager = em1.find(Book.class, 42L);
Book fromSecondManager = em2.find(Book.class, 42L);

// Do not assume two Java references are the same.
boolean sameReference = fromFirstManager == fromSecondManager;

// Whether they compare equal depends on the equals() strategy.
boolean sameEntity = fromFirstManager.equals(fromSecondManager);
```

There is no single `equals/hashCode` formula suitable for every entity. Choose a policy matching the entity's lifecycle and collection usage.

### Three Common Strategies

| Strategy | Suitable When | Notes |
|---|---|---|
| Do not override `equals/hashCode` | Working mainly with managed entities in one persistence context; no need to compare detached objects by DB identity | Two instances loaded in different contexts do not automatically compare equal |
| Use an immutable business key (*natural key*) | There is a unique attribute present right at entity creation that never changes over its lifetime | Enforce uniqueness in the database; do not put associations in the key |
| Use the database primary key | Two persisted entities of the same type and ID must be treated as equal | ID may be `null` before persist; hash code must stay stable across ID assignment; mind proxies and inheritance |

**Do not use all fields** to compare entities. Mutable attributes or associations can alter `equals` results, causing side effects when objects sit in hash-based structures.

## 5. Safe Entity Example Using a Database-Generated Primary Key

A pragmatic approach for an entity with `@GeneratedValue` is:

- Use a non-`null` ID to determine whether two persisted entities are equal.
- Do not treat two new entities with `null` IDs as equal, unless they are the same reference.
- Use a constant `hashCode` per entity type so the value does not change when the ID is assigned.
- Never read associations inside `equals`, `hashCode`, or `toString`.

Java 17 example with Jakarta Persistence:

```java
package example.domain;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "books")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "author_id", nullable = false)
    private Author author;

    @OneToMany(mappedBy = "book", fetch = FetchType.LAZY)
    private List<Review> reviews = new ArrayList<>();

    protected Book() {
        // No-argument constructor for JPA.
    }

    public Book(String title, Author author) {
        this.title = Objects.requireNonNull(title);
        this.author = Objects.requireNonNull(author);
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public Author getAuthor() {
        return author;
    }

    public List<Review> getReviews() {
        return reviews;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Book that)) {
            return false;
        }

        Long currentId = getId();
        return currentId != null && currentId.equals(that.getId());
    }

    @Override
    public int hashCode() {
        return Book.class.hashCode();
    }

    @Override
    public String toString() {
        return "Book{id=" + getId()
                + ", title='" + title + "'}";
    }
}
```

In this example, `Author` and `Review` are other properly mapped entities in the application. We focus only on the parts relevant to `Book`'s identity and core methods.

### Why Are `author` and `reviews` Excluded from All Three Methods?

For `equals` and `hashCode`, they **do not define a book's identity**. Adding a new review or reassigning an author (if business rules permit) should not turn the same book record into a different key in a `Set`.

For `toString`, they are associations that may be lazy-loaded. Printing the ID and title is enough to identify the book in logs while avoiding traversing dozens of reviews or authors.

### Why Check That ID Is Non-Null?

Two newly created `Book` objects do not yet have DB primary keys:

```java
Book first = new Book("Java", author);
Book second = new Book("Java", author);

// first and second are two distinct new objects.
// They must not be treated as the same record merely because both IDs are null.
System.out.println(first.equals(second)); // false
System.out.println(first.equals(first));  // true
```

If you wrote `Objects.equals(this.id, other.id)` without checking `id != null`, two new entities both having `null` would compare equal—a widespread bug.

### Why Is `hashCode` Not Computed from ID?

Buggy example:

```java
@Override
public int hashCode() {
    return Objects.hashCode(id);
}
```

When a new entity is added to a `HashSet` before `persist`, `id` may be `null`. Once persisted and the key is generated, `id` changes, altering the hash code:

```java
Book book = new Book("Java Persistence", author);
Set<Book> set = new HashSet<>();

set.add(book);

// After persist(book), the provider assigns an ID.
// If hashCode() depends on ID, Set lookup buckets can drift.
em.persist(book);

boolean stillFound = set.contains(book);
```

`stillFound` becomes unreliable if the hash code changes while the object remains in the set. Using `Book.class.hashCode()` produces a constant hash code for all `Book` instances, so ID assignment does not change it.

Trade-off: many entities of the same class share the same hash bucket, which can degrade hash collection efficiency for very large sets. This is a deliberate trade-off to preserve stability; do not switch to hashing a generated ID while ignoring the entity lifecycle.

### Applicability Scope of the Example

This is an **illustrative strategy for a `Book` entity not using complex entity inheritance**. `instanceof Book` handles typical proxy subclasses extending `Book`, yet in a hierarchy with multiple concrete entity subclasses or differing identity strategies, comparisons may need to resolve the **actual persistent entity type**. Do not copy this formula verbatim into every hierarchy.

Additionally, on an uninitialized Hibernate proxy, calling `equals` or `toString` on the proxy itself can still trigger proxy initialization depending on how the provider implements method interception. The code above guarantees it does not intentionally access associations, yet it is **not a promise that every call on a proxy issues zero SQL**.

## 6. Controlling Proxies and Entity Types During Comparison

Hibernate can create subclass proxies for lazy entities. Therefore:

```java
Book entity = em.find(Book.class, bookId);
Book reference = em.getReference(Book.class, bookId);
```

`reference` may be a proxy and not share the same `getClass()` as a regular `Book` instance. Thus, the check below can easily cause asymmetry or treat two objects for the same row as unequal:

```java
if (this.getClass() != other.getClass()) {
    return false;
}
```

For entities without complex inheritance hierarchies, `instanceof` paired with the ID check may suffice for application needs. When comparing actual entity types is needed (e.g., subclasses that could share ID values), provider metadata can be used.

**Hibernate-specific** example:

```java
import org.hibernate.proxy.HibernateProxy;

static Class<?> effectiveEntityClass(Object value) {
    if (value instanceof HibernateProxy proxy) {
        return proxy.getHibernateLazyInitializer().getPersistentClass();
    }
    return value.getClass();
}
```

From there, you can compare `effectiveEntityClass(this)` and `effectiveEntityClass(other)` before comparing IDs, while using the same effective entity class consistently for `hashCode`. This is a Hibernate API, **not a portable Jakarta Persistence API**. Proxy-based strategies must stay consistent between `equals` and `hashCode`, especially when using entity inheritance.

Do not use an association like `getAuthor().getId()` to "compensate" for entity-type discrimination. That drags associations back into identity logic and deepens coupling to lazy proxies.

## 7. When an Immutable Natural Key Exists, You Can Use the Business Key

Suppose the system has a unique product `sku` assigned right when the object is created and **never modified** afterward. This can be a better choice than a generated ID when the application needs to compare newly created unpersisted entities as well.

```java
@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, updatable = false)
    private String sku;

    @ManyToOne(fetch = FetchType.LAZY)
    private Category category;

    protected Product() {
    }

    public Product(String sku, Category category) {
        this.sku = Objects.requireNonNull(sku);
        this.category = category;
    }

    public String getSku() {
        return sku;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Product that)) {
            return false;
        }
        return sku != null && sku.equals(that.getSku());
    }

    @Override
    public int hashCode() {
        return sku == null ? 0 : sku.hashCode();
    }

    @Override
    public String toString() {
        return "Product{sku='" + sku + "'}";
    }
}
```

The snippet assumes `Category` is a separate entity. `sku` is provided at construction and must remain stable before the entity is ever placed in a `HashSet` or used as a `HashMap` key. Once the object is stored in a hash collection, **never modify `sku`**. A database unique constraint is required to guarantee uniqueness even under concurrent transactions.

`updatable = false` only controls the `UPDATE` SQL generated by JPA for that column; it does not prevent Java object mutation, direct SQL, or external updates. Immutability must be enforced consistently as a domain rule.

Never use a *mutable* field such as title, selling price, display name, or shipping address as a natural key. Even a scalar field that is mutable makes `equals/hashCode` hazardous.

## 8. Lombok: A Common Source of Bugs in JPA Entities

### 8.1. Avoid `@Data` on Entities with Associations

Lombok's `@Data` generates getters, setters, `toString`, `equals`, `hashCode`, and more based on the class's fields. If applied carelessly to an entity with associations, generated methods can include `author`, `reviews`, or fields that should not participate in identity.

Example to avoid:

```java
@Data
@Entity
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String title;

    @ManyToOne(fetch = FetchType.LAZY)
    private Author author;

    @OneToMany(mappedBy = "book")
    private List<Review> reviews = new ArrayList<>();
}
```

Bidirectional associations heighten recursion risk; lazy collections turn query counts and persistence context lifecycles into hard-to-control problems.

### 8.2. Using Lombok Selectively

You can generate only getters and build `toString` solely from explicitly included fields:

```java
@Getter
@ToString(onlyExplicitlyIncluded = true)
@Entity
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @ToString.Include
    private Long id;

    @ToString.Include
    private String title;

    @ManyToOne(fetch = FetchType.LAZY)
    private Author author;

    @OneToMany(mappedBy = "book")
    private List<Review> reviews = new ArrayList<>();

    protected Book() {
    }

    // equals/hashCode: written manually per the chosen ID strategy.
}
```

The example above illustrates Lombok annotations; compiling requires the Lombok dependency and configuration. With `onlyExplicitlyIncluded = true`, only `id` and `title` appear in `toString`. At the same time, Lombok is not asked to auto-generate `equals/hashCode` from all entity state.

If a project already uses default `@ToString` or `@EqualsAndHashCode`, individual associations can be excluded with:

```java
@ToString.Exclude
@EqualsAndHashCode.Exclude
@ManyToOne(fetch = FetchType.LAZY)
private Author author;
```

and similarly for collections. **However, excluding associations alone is not enough to make `equals/hashCode` right**: if Lombok still puts a generated ID into the hash code, the hash value can mutate upon persist. Choose an explicit identity strategy instead of merely adding exclusion annotations.

### 8.3. Why Avoid Arbitrary `@EqualsAndHashCode.Include`?

`@EqualsAndHashCode.Include` works well with a **truly immutable natural key**. However, marking `@Id @GeneratedValue` as the sole included field can make two new entities with `null` IDs equal and mutate the hash code after persist. That is why writing `equals/hashCode` manually for generated IDs is usually easier to reason about and control.

Additionally, superclass fields or getter-mapped associations must also be factored into Lombok usage. Avoid letting annotations silently dictate identity semantics that maintainers cannot easily see.

## 9. Safe `toString` for Logging and Debugging

The simplest approach is printing **the ID and a few scalar fields**:

```java
@Override
public String toString() {
    return "Order{id=" + id + ", status=" + status + "}";
}
```

There is no need to print `customer`, `items`, `payments`, or `shipments`. When related details are needed, fetch and format them **intentionally** in a service or query built for logging, with explicit data limits and access controls.

Instead of:

```java
log.info("Saved order: {}", order); // Dangerous if toString traverses associations.
```

Prefer:

```java
log.info("Saved order id={}, status={}",
        order.getId(), order.getStatus());
```

When calling `getId()` or `getStatus()` directly on an **uninitialized entity proxy**, whether SQL fires still depends on the provider and field access; this logging style avoids **association traversal**, though it does not mean every getter on a proxy is free.

### DTOs for Data Intended for Display

Do not turn an entity's `toString()` into a full report. If you need to return product data and category names, use a projection query or dedicated DTO:

```java
public record BookSummary(
        Long id,
        String title,
        String authorName
) {}
```

```java
List<BookSummary> summaries = em.createQuery(
        """
        SELECT new example.dto.BookSummary(
            b.id, b.title, a.name
        )
        FROM Book b JOIN b.author a
        ORDER BY b.id
        """,
        BookSummary.class
).getResultList();
```

This assumes `BookSummary` is in package `example.dto` and `Author` has a `name` field. This query explicitly states the selected data and join rather than waiting for a logger to accidentally trigger lazy getters. DTOs keep data contracts for APIs, logs, and reports independent of the entity graph.

Distinguish this as well: JSON serializers like Jackson can also traverse lazy associations if serializing entities directly. `@ToString.Exclude` **does not control JSON serialization**. For APIs, use DTOs or dedicated serialization configuration; do not assume fixing `toString` solves every lazy-loading path.

## 10. Real-World Scenarios and Fixes

| Scenario | Symptom | Resolution |
|---|---|---|
| Entity uses Lombok `@Data` and has `@OneToMany` | Logging or `HashSet` triggers unexpected queries | Split annotations; exclude associations from the three methods |
| `Book.toString()` calls `Author.toString()`, which prints `books` | `StackOverflowError` | Print only selected scalar fields |
| `equals` compares all fields including `reviews` | Entity comparisons are slow and may hit the DB | Use an identity policy: reference, stable natural key, or DB ID |
| `hashCode` depends on generated ID | `Set.contains` can fail after persist | Keep hash stable across ID assignment, or avoid placing entities in hash collections before ID exists |
| `getClass()` used directly with Hibernate proxies | Same record treated as different type | Design consistent type checks accounting for proxies and inheritance |
| Logging a detached entity with unloaded lazy association | `LazyInitializationException` | Do not traverse associations in logs; query a DTO if data is needed |
| Changing all `LAZY` to `EAGER` to avoid exceptions | Endpoints load huge graphs uncontrollably | Design proper transaction boundaries and fetch plans per use case |
| Directly JSON-serializing entities with bidirectional associations | Huge payloads or serialization cycles | Use DTOs or API-contract serialization rules |

## 11. Practice Exercises: Observing the Difference

### Exercise 1 — Detecting Log-Induced Queries

Create two entities `Author` and `Book` with `Book.author` declared `fetch = FetchType.LAZY`. Load a list of books and log each `Book`. Try two versions:

- Version A: `Book.toString()` appends `author.getName()`.
- Version B: `Book.toString()` prints only `id` and `title`.

Enable SQL logging in a test environment and observe query counts. Depending on caching and provider, exact counts vary, yet the exercise reveals why logging an object can trigger DB access.

### Exercise 2 — Reproducing a Bidirectional Cycle

Have `Author` hold `List<Book>` and `Book` hold `Author`. Temporarily write `toString` printing the association on both sides against small test data, then replace with `toString` printing only scalar fields. Explain why the cycle occurred.

### Exercise 3 — Checking `hashCode` Across `persist`

Build `Book` with an auto-generated ID and add a new `Book` into a `HashSet` before `persist`. Compare behavior when `hashCode()` uses `id` vs. constant `Book.class.hashCode()`. The goal is understanding hash collection rules, **not** query optimization.

### Exercise 4 — Comparing Objects Across Two `EntityManager`s

Use two `EntityManager` instances to load the same book record. Check `a == b` and `a.equals(b)` under the comparison strategies learned. Then try `em.getReference(Book.class, id)` to observe provider proxy behavior.

### Exercise 5 — Auditing Lombok Usage

Replace `@Data` on an entity with `@Getter` and `@ToString(onlyExplicitlyIncluded = true)`; manually write `equals/hashCode` according to an appropriate identity strategy. Compare the generated code and runtime behavior when calling `toString` on collections with lazy associations.

## 12. Guidelines for Entities in Projects

- **Identity:** Clarify whether an entity needs detached-instance comparison. If not, default `equals/hashCode` may suffice; if yes, use an immutable business key or generated ID with clear rules.
- **Stability:** Fields that change after an object enters `HashSet`/`HashMap` must never alter the hash code.
- **Associations:** Never allow associations, entity collections, or attributes derived from them to participate in `equals`, `hashCode`, or `toString`.
- **Proxies:** Understand the possibility of lazy initialization when calling methods on proxies. Account for proxies and entity inheritance if equality distinguishes runtime types.
- **Logging:** Print only IDs, status, codes, or selected scalar fields; never print the full entity graph or sensitive data.
- **Lombok:** Avoid `@Data` on entities with associations. Generate methods selectively or implement manually when identity has specific rules.
- **SQL Inspection:** When unexpected queries are suspected, inspect the actual SQL and call paths. Never fix `toString` issues by making all associations eager.

**Conclusion:** In JPA, associations carry data-loading mechanisms and persistence context lifecycles. By contrast, `equals` and `hashCode` must describe stable identity, and `toString` should only provide concise identifying information. Keeping these three methods independent of lazy associations prevents accidental queries, detached-entity errors, cyclic recursion, and hash-collection failures.
