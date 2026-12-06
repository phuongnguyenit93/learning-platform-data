# Static Metamodel and Compile-Time Attribute Name Checking

When writing dynamic queries with the Jakarta Persistence Criteria API, we often see syntax like `root.get("title")` or `root.join("author")`. This syntax is valid, yet it carries a weakness: **attribute names are passed as strings**. If an entity renames `title` to `name` and the string in Criteria is not updated, the Java compiler still succeeds. The error only surfaces when Hibernate analyzes the query at runtime.

**Static metamodel** solves much of this issue by generating Java classes representing mapped entities and attributes. Instead of writing `root.get("title")`, code can use `root.get(Book_.title)`. If an attribute in the entity is deleted or renamed and the annotation processor re-runs, expressions referencing the old member **will no longer compile**. At the same time, the Java type of the path is preserved so the compiler catches many type mismatches at build time.

This lesson is part of the **Criteria and Dynamic Queries** chapter of Hibernate ORM, focusing on:

- How the static metamodel differs from the runtime metamodel.
- How an annotation processor generates classes like `Book_`, `Author_`, and typed metadata.
- How to use `SingularAttribute`, `SetAttribute`, and `ListAttribute` in Criteria.
- How to write dynamic filters, sorts, joins, and projections without arbitrarily concatenating attribute names.
- The real limits of compile-time safety: what the compiler protects and what still requires runtime verification.
- Build configuration and common pitfalls when generating the metamodel in Hibernate 6.x.

Examples use `jakarta.persistence.*` and Hibernate ORM 6.x; artifact names, processors, and generated source paths must match the exact Hibernate version in use. Do not switch code from a legacy project's `javax.persistence` to `jakarta.persistence` without upgrading the entire corresponding stack.

## 1. The Problem with String-Based Attribute Paths

Suppose an entity has a `title` attribute:

~~~java
@Entity
public class Book {
    @Id
    private Long id;

    private String title;

    private BigDecimal price;

    protected Book() {}
}
~~~

Standard Criteria:

~~~java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Book> query = cb.createQuery(Book.class);
Root<Book> book = query.from(Book.class);

query.select(book);
query.where(cb.equal(book.get("title"), "Hibernate in Action"));

List<Book> result =
        entityManager.createQuery(query).getResultList();
~~~

This snippet is valid, yet the compiler has no way of knowing that `"title"` must match a persistent attribute on `Book`. If a developer renames the field to `name`:

~~~java
private String name;
~~~

and forgets the query:

~~~java
book.get("title");
~~~

the program still compiles; only when the query runs does the provider discover the path does not exist and throw an error.

The same issue occurs when:

- Renaming the `author` association to `writer` and forgetting `root.join("author")`.
- Misspelling `"createdAt"` as `"createAt"`.
- Changing a field from `String` to `BigDecimal` while Criteria code still passes `String`.
- Using the database column name `"book_title"` instead of the entity attribute name `"title"`.
- Refactoring via IDE tools without updating free-form string literals.

A safer way to write it:

~~~java
book.get(Book_.title);
~~~

`Book_` is generated from `Book`'s mapping. Referencing `Book_.title` is a **Java member access**, so refactoring tools and the compiler catch errors once the metamodel class is regenerated from the updated mapping.

## 2. What Is the Static Metamodel?

Jakarta Persistence defines a **canonical static metamodel**: each managed class can be represented by a Java class suffixed with an underscore `_`, usually in the same package.

Example:

~~~text
Entity source                  Processor-generated static metamodel
com.example.catalog.Book  --> com.example.catalog.Book_
com.example.catalog.Author --> com.example.catalog.Author_
com.example.catalog.Address -> com.example.catalog.Address_
~~~

Persistent attributes are represented by typed metadata, for example:

| Entity Attribute | Static Metamodel Type | Meaning |
| --- | --- | --- |
| `Book.id: Long` | `SingularAttribute<Book, Long>` | Single-valued attribute of type `Long` |
| `Book.title: String` | `SingularAttribute<Book, String>` | Single-valued attribute of type `String` |
| `Book.price: BigDecimal` | `SingularAttribute<Book, BigDecimal>` | Single-valued attribute of type `BigDecimal` |
| `Book.author: Author` | `SingularAttribute<Book, Author>` | To-one association |
| `Book.tags: Set<String>` | `SetAttribute<Book, String>` | Collection-valued attribute |
| `Author.books: List<Book>` | `ListAttribute<Author, Book>` | List-valued to-many association |

These types live in package `jakarta.persistence.metamodel`. They **describe attributes**; they do not hold data values of a specific book.

### 2.1. Relationship Diagram

~~~mermaid
flowchart LR
    A["Book.java with @Entity"] --> B["javac + annotation processor"]
    B --> C["Book_.java generated"]
    C --> D["Criteria: root.get(Book_.title)"]
    D --> E["Java compiler checks member and type"]
    E --> F["Hibernate builds query from Criteria tree"]
    F --> G["SQL per mapping and Dialect"]
~~~

Two layers operate at independent times:

1. **Build time:** the processor reads annotations/mappings and generates Java source for the static metamodel.
2. **Runtime:** Hibernate builds the persistence metamodel and uses the Criteria tree to generate/execute queries.

`Book_` does not run SQL and does not replace runtime metadata; it gives a way to **reference metadata through Java's type system**.

## 3. Complete Entity Model for the Examples

Suppose an application manages books, authors, and tags.

### 3.1. Book Entity

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private BookStatus status;

    private Instant publishedAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "author_id")
    private Author author;

    @ElementCollection
    @CollectionTable(
        name = "book_tags",
        joinColumns = @JoinColumn(name = "book_id")
    )
    @Column(name = "tag")
    private Set<String> tags = new HashSet<>();

    protected Book() {}
}
~~~

### 3.2. Author Entity and Enum

~~~java
package com.example.catalog;

import jakarta.persistence.*;

@Entity
@Table(name = "authors")
public class Author {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Author() {}
}
~~~

~~~java
package com.example.catalog;

public enum BookStatus {
    DRAFT, PUBLISHED, ARCHIVED
}
~~~

Each `public` class/enum belongs in **its own Java file** inside package `com.example.catalog`. Fields are private because the static metamodel is generated from JPA mappings and does not require public fields. Hibernate uses field access based on `@Id` placement and annotations.

## 4. What Does the Generated Book_ Class Look Like?

After the annotation processor runs, the generated source might look like this:

~~~java
// ILLUSTRATION; do not manually edit generated files.
package com.example.catalog;

import jakarta.persistence.metamodel.*;
import jakarta.persistence.*;

@StaticMetamodel(Book.class)
public abstract class Book_ {
    public static volatile SingularAttribute<Book, Long> id;
    public static volatile SingularAttribute<Book, String> title;
    public static volatile SingularAttribute<Book, BigDecimal> price;
    public static volatile SingularAttribute<Book, BookStatus> status;
    public static volatile SingularAttribute<Book, Instant> publishedAt;
    public static volatile SingularAttribute<Book, Author> author;
    public static volatile SetAttribute<Book, String> tags;
}
~~~

The snippet above shows the **conceptual shape**. Actual generated source may include extra imports, generated-marker annotations, string constants, or additional members depending on the processor version; do not assume every field or annotation has this exact layout.

### 4.1. Why Two Generic Type Parameters?

With:

~~~java
SingularAttribute<Book, BigDecimal> price;
~~~

- `Book` is the entity type **owning** the attribute.
- `BigDecimal` is the Java type of the attribute's **value**.

When calling:

~~~java
Path<BigDecimal> pricePath = book.get(Book_.price);
~~~

the compiler knows the expression is `Path<BigDecimal>`. As a result, the Criteria API can verify that comparison methods receive compatible value types.

With a collection:

~~~java
SetAttribute<Book, String> tags;
~~~

the compiler knows this is a collection on `Book` whose elements are `String`. When joining:

~~~java
SetJoin<Book, String> tagJoin =
        book.join(Book_.tags, JoinType.INNER);
~~~

the type of the joined element is also known.

### 4.2. Meaning of the Static Fields

The field `Book_.title` does not store the title of a specific book. It is a metadata object representing the mapping of the `title` attribute. The provider initializes static metamodel fields during bootstrap.

Do not write:

~~~java
// WRONG: Book_ is not a data-holding entity.
Book_ bookMetadata = new Book_();
~~~

Never edit generated source to add attributes. When mappings change, the next build can overwrite the file and discard your edits.

### 4.3. Static Metamodel May Include Name Constants

Some generators also emit string constants, e.g.:

~~~java
public static final String TITLE = "title";
~~~

Those constants can be used when an API only accepts `String`. However, to get the best type checking in Criteria, use **attribute metadata**:

~~~java
root.get(Book_.title);
~~~

rather than:

~~~java
root.get(Book_.TITLE);
~~~

The second form still resolves to the String overload and loses part of the type safety of `SingularAttribute<Book, String>`. Generated string constants help avoid typos, yet they do not preserve the Java type of the path.

## 5. Configuring the Annotation Processor in Hibernate 6.x

The static metamodel is normally generated at **compile time** by an annotation processor. In Hibernate ORM 6.x, the common artifact is `org.hibernate.orm:hibernate-jpamodelgen`; artifact names and processing mechanisms can change in newer Hibernate lines. Always pick a version compatible with your project's `hibernate-core`.

### 5.1. Maven

Example using Java 21 and Hibernate ORM 6.6.0.Final; in real projects, keep versions aligned via dependency management/BOM or build properties:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.13.0</version>
      <configuration>
        <release>21</release>
        <annotationProcessorPaths>
          <path>
            <groupId>org.hibernate.orm</groupId>
            <artifactId>hibernate-jpamodelgen</artifactId>
            <version>6.6.0.Final</version>
          </path>
        </annotationProcessorPaths>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

The project also needs the corresponding Hibernate ORM/Jakarta Persistence dependencies to compile entities and Criteria code. `annotationProcessorPaths` configures the compile-time processor; it does not replace runtime ORM dependencies.

Generated sources usually appear under:

~~~text
target/generated-sources/annotations/com/example/catalog/Book_.java
~~~

The exact path can vary depending on Maven Compiler Plugin and project settings. Never copy those files into the main source directory and edit them manually.

### 5.2. Gradle, Java Plugin

Groovy DSL example:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation 'org.hibernate.orm:hibernate-core:6.6.0.Final'
    annotationProcessor 'org.hibernate.orm:hibernate-jpamodelgen:6.6.0.Final'
}
~~~

With Gradle, Java annotation-processing sources are normally included in compilation and placed under a path like:

~~~text
build/generated/sources/annotationProcessor/java/main/
~~~

Using Kotlin DSL:

~~~kotlin
plugins {
    java
}

dependencies {
    implementation("org.hibernate.orm:hibernate-core:6.6.0.Final")
    annotationProcessor("org.hibernate.orm:hibernate-jpamodelgen:6.6.0.Final")
}
~~~

Version numbers only illustrate configuration for Hibernate 6.6; do not pair the 6.6 processor with a Hibernate 7 runtime without checking compatibility. If your project uses a Gradle version catalog/BOM, replace literal versions with your dependency-management mechanism.

### 5.3. Maven/Gradle and Newer JDKs

In newer JDK lines, particularly Java 23 onward, how annotation processing is automatically enabled has changed across compilers and build tools. Therefore, **declare processors explicitly** in your build rather than relying on processors appearing accidentally on the classpath.

Some Maven configurations may require choosing an annotation-processing mode such as `proc=full`, depending on plugin and JDK versions; check plugin/processor documentation for your exact stack before adding flags. In Gradle, declaring `annotationProcessor` explicitly is standard for Java sources.

### 5.4. Kotlin Entities, kapt, and Other Tools

Java's `annotationProcessor` does not automatically generate the metamodel for entities defined in Kotlin. Kotlin projects may need **kapt** or another annotation-processing solution compatible with the processor and framework version; check Kotlin build configuration. Do not assume KSP and kapt are interchangeable for every Java annotation processor.

When a project uses Lombok, compilation/annotation processing must be able to see the actual mappings; under JPA access rules, the processor relies on source/annotation metadata. Processor ordering or generated code can affect certain setups; prefer explicit mapping annotations on entities.

## 6. Using the Static Metamodel in CriteriaQuery

### 6.1. A Simple Book Query

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.*;
import java.math.BigDecimal;
import java.util.List;

public List<Book> publishedAffordableBooks(
        EntityManager em,
        BigDecimal maximumPrice
) {
    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Book> cq = cb.createQuery(Book.class);
    Root<Book> book = cq.from(Book.class);

    Predicate published = cb.equal(
            book.get(Book_.status),
            BookStatus.PUBLISHED
    );

    Predicate affordable = cb.lessThanOrEqualTo(
            book.get(Book_.price),
            maximumPrice
    );

    cq.select(book)
      .where(cb.and(published, affordable))
      .orderBy(
          cb.asc(book.get(Book_.title)),
          cb.asc(book.get(Book_.id))
      );

    return em.createQuery(cq).getResultList();
}
~~~

Notice:

- `book.get(Book_.status)` is a `Path<BookStatus>`.
- `book.get(Book_.price)` is a `Path<BigDecimal>`.
- `book.get(Book_.title)` is a `Path<String>`.
- No strings `"status"`, `"price"`, or `"title"` appear in property accesses.
- `setParameter`/Criteria parameters and value binding remain useful for dynamic queries; the static metamodel does not replace parameter binding.

### 6.2. Where Does the Error Appear If an Attribute Is Renamed?

Suppose `Book.title` is renamed to `Book.name` and the metamodel is regenerated. The new `Book_` class has `name` instead of `title`. This code:

~~~java
book.get(Book_.title);
~~~

no longer has a `Book_.title` member to reference, and the compiler reports **cannot find symbol** (or the corresponding member error). This is the biggest advantage over `book.get("title")`.

**Prerequisite:** the annotation processor must actually run, generated sources must be updated, and the build must not rely on stale generated files. If old generated sources remain or the IDE has not refreshed, errors may surface late or look confusing.

## 7. The Compiler Also Checks Value Types

A static metamodel for `Book.price` provides:

~~~java
Path<BigDecimal> price = book.get(Book_.price);
~~~

CriteriaBuilder methods use generic bounds to accept compatible expression types, e.g.:

~~~java
Predicate inRange = cb.between(
        book.get(Book_.price),
        new BigDecimal("10.00"),
        new BigDecimal("50.00")
);
~~~

The compiler catches many type mismatches when the API requires an explicitly typed argument.

For example, trying to pass a `String` into a numeric comparison:

~~~java
// TYPE ERROR: value must be compatible with BigDecimal.
Predicate invalid = cb.greaterThan(
        book.get(Book_.price),
        "100"
);
~~~

With CriteriaBuilder's typed overloads, the compiler cannot find a matching method because a `BigDecimal` expression and `String` do not share a compatible `Comparable` bound under the generic contract.

### 7.1. Compared to Using String Paths

~~~java
Path<BigDecimal> price =
        book.<BigDecimal>get("price");
~~~

When using the String overload, a developer can **manually declare the wrong generic type** or cast incorrectly without the compiler verifying actual metadata:

~~~java
// Compiles, even though "price" is actually BigDecimal, not String.
Path<String> fake = book.get("price");
~~~

Only at runtime does Hibernate/the provider have mapping metadata to detect or handle the mismatch. Static metamodel reduces this possibility by deriving the type directly from generated metadata rather than caller assertions.

### 7.2. Not Every Type Error Is Prevented by the Compiler

Some Criteria methods accept `Object`, `Expression<?>`, or broad generics; Java also allows raw types and unchecked casts. Thus the static metamodel **increases safety**, without guaranteeing the compiler rejects every semantically invalid query.

For example:

~~~java
@SuppressWarnings({"rawtypes", "unchecked"})
Path unsafePath = book.get(Book_.price);
~~~

If code intentionally drops generics and uses unchecked casts, compile-time checking benefits are lost. Preserve generic types across helpers and avoid raw `Path`/`Join` types and unnecessary casts.

## 8. Typed Joins: From Association to Related Entity Attributes

Suppose you need to search books by author name:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

Join<Book, Author> author = book.join(
        Book_.author,
        JoinType.INNER
);

cq.select(book)
  .where(cb.like(
      cb.lower(author.get(Author_.name)),
      "%nguyen%"
  ));

List<Book> books = em.createQuery(cq).getResultList();
~~~

Here:

- `Book_.author` is `SingularAttribute<Book, Author>`.
- `book.join(Book_.author)` returns a join typed with owner and target.
- `Author_.name` is `SingularAttribute<Author, String>`.
- `author.get(Author_.name)` is a `String` path.

If `Author.name` is renamed to `fullName`, code referencing `Author_.name` fails to compile once the metamodel is regenerated.

### 8.1. Comparison with String-Based Joins

~~~java
Join<Book, Author> author = book.join("author");
Path<String> authorName = author.get("name");
~~~

With strings, neither `"author"` nor `"name"` is checked by the compiler against mappings. With the static metamodel, both hops connect through typed attributes.

### 8.2. Inner Join vs. Left Join Remains a Business Decision

The static metamodel does not decide whether Books without an Author should be retained:

~~~java
Join<Book, Author> author = book.join(
        Book_.author,
        JoinType.LEFT
);
~~~

`LEFT` retains root rows under outer-join semantics; `INNER` only keeps rows with a matching association. Choosing the join type still requires understanding business rules, nullability, and WHERE clauses. A misplaced predicate on a left-joined entity can still accidentally turn results into inner-join behavior.

## 9. Collection-Valued Attributes and Typed Joins

For example, `Book.tags` is mapped with `@ElementCollection Set<String>`. The static metamodel uses `SetAttribute<Book, String>`.

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

SetJoin<Book, String> tag =
        book.join(Book_.tags, JoinType.INNER);

cq.select(book)
  .distinct(true)
  .where(cb.equal(tag, "java"));

List<Book> result = em.createQuery(cq).getResultList();
~~~

Each book can have multiple tags. A JOIN can make one Book appear in multiple SQL result rows, so `distinct(true)` may be necessary if the use case expects each entity once.

### 9.1. Collection Metadata Forms

| Java Mapping | Common Static Metadata | Typed Criteria Join |
| --- | --- | --- |
| `Set<Tag>` | `SetAttribute<Book, Tag>` | `SetJoin<Book, Tag>` |
| `List<OrderItem>` | `ListAttribute<Order, OrderItem>` | `ListJoin<Order, OrderItem>` |
| `Map<String, Value>` | `MapAttribute<Entity, String, Value>` | `MapJoin<Entity, String, Value>` |
| `Collection<String>` | `CollectionAttribute<Entity, String>` | `CollectionJoin<Entity, String>` |
| `ManyToOne Author` | `SingularAttribute<Book, Author>` | `Join<Book, Author>` |

The exact type depends on the declared collection type and mapping. The static metamodel for a collection knows both the owner and element type, yet you must still understand SQL join multiplicity, distinct, pagination, and lazy fetching.

### 9.2. The Metamodel Does Not Make Collection Fetch Joins Automatically Safe

If a Criteria query uses:

~~~java
book.fetch(Book_.tags, JoinType.LEFT);
~~~

you must still consider SQL row counts, pagination, and fetching multiple collections. The static metamodel ensures the path exists and is typed; it **does not prevent Cartesian products or `MultipleBagFetchException`**.

## 10. `@Embeddable` and Nested Paths

The static metamodel also applies to `@Embeddable`. Suppose an author has an address:

~~~java
@Embeddable
public class Address {
    private String city;
    private String countryCode;

    protected Address() {}
}
~~~

~~~java
@Embedded
private Address address;
~~~

If `Author` contains `address`, the processor can generate:

~~~java
// ILLUSTRATION:
public static volatile SingularAttribute<Author, Address> address;
// Inside Address_:
public static volatile SingularAttribute<Address, String> city;
~~~

Query:

~~~java
Join<Book, Author> author = book.join(Book_.author);

Path<String> city =
        author.get(Author_.address).get(Address_.city);

cq.where(cb.equal(city, "Ha Noi"));
~~~

The compiler verifies `Author_.address` and `Address_.city`. Every member in the path reflects the Java mapping, not column names inside `@AttributeOverride`.

**Note:** the snippet above only illustrates the relevant fields of Address/Author; a real application must include complete mappings and annotation imports in each class.

## 11. `@MappedSuperclass` and Inherited Attributes

A base class using `@MappedSuperclass`:

~~~java
@MappedSuperclass
public abstract class AuditedEntity {
    @Column(nullable = false)
    private Instant createdAt;
}
~~~

If `Book extends AuditedEntity`, the processor can generate `AuditedEntity_` and establish the corresponding metamodel inheritance relationship.

~~~java
// Access superclass path via metadata.
Path<Instant> created =
        book.get(AuditedEntity_.createdAt);
~~~

Depending on how the generator represents inheritance, superclass fields may also be accessible through the subclass metamodel type. What matters is that **inherited persistent attributes still have metadata**, provided the processor sees the relevant classes/mappings.

If the base class lives in another dependency module, generating/reusing the static metamodel must be designed into module compilation; a child-entity module is not guaranteed to generate sources for an already-compiled dependency if that dependency did not publish generated metadata.

## 12. Dynamic Queries: Combining Optional Filters with the Metamodel

A search endpoint can support multiple optional conditions:

~~~java
public record BookFilter(
        BookStatus status,
        BigDecimal minPrice,
        BigDecimal maxPrice,
        String titleContains,
        Set<String> requiredTags
) {}
~~~

Predicates can be built dynamically while keeping typed paths:

~~~java
public List<Book> searchBooks(EntityManager em, BookFilter filter) {
    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Book> cq = cb.createQuery(Book.class);
    Root<Book> book = cq.from(Book.class);

    List<Predicate> conditions = new ArrayList<>();

    if (filter.status() != null) {
        conditions.add(
                cb.equal(book.get(Book_.status), filter.status())
        );
    }

    if (filter.minPrice() != null) {
        conditions.add(
                cb.greaterThanOrEqualTo(
                        book.get(Book_.price),
                        filter.minPrice()
                )
        );
    }

    if (filter.maxPrice() != null) {
        conditions.add(
                cb.lessThanOrEqualTo(
                        book.get(Book_.price),
                        filter.maxPrice()
                )
        );
    }

    if (filter.titleContains() != null
            && !filter.titleContains().isBlank()) {
        String pattern = "%"
                + escapeLike(filter.titleContains().toLowerCase(Locale.ROOT))
                + "%";
        conditions.add(cb.like(
                cb.lower(book.get(Book_.title)),
                pattern,
                '!'
        ));
    }

    if (filter.requiredTags() != null
            && !filter.requiredTags().isEmpty()) {
        SetJoin<Book, String> tag = book.join(
                Book_.tags, JoinType.INNER
        );
        conditions.add(tag.in(filter.requiredTags()));
        cq.distinct(true);
    }

    cq.select(book);
    cq.where(conditions.toArray(Predicate[]::new));
    cq.orderBy(cb.asc(book.get(Book_.id)));

    return em.createQuery(cq).getResultList();
}
~~~

This example requires imports for `java.util.*`, `java.math.BigDecimal`, and `jakarta.persistence.criteria.*`, plus the `escapeLike` helper for literal substring matching. `requiredTags` illustrates **at least one tag in the requested set** semantics, not "must have all tags"; requiring all tags needs different query/aggregation logic.

### 12.1. Escaping Helper for LIKE

`%` and `_` are wildcards in LIKE. Parameter binding prevents injection, not wildcard interpretation. To search for a literal substring:

~~~java
static String escapeLike(String value) {
    return value
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
}
~~~

In the example above, the `cb.like(Expression<String>, String, char)` overload specifies `'!'` as the escape character. Verify actual database behavior, collation, and case-insensitive requirements.

### 12.2. Data Must Still Be Bound or Handled via Criteria Parameters

The Criteria API typically turns literal values into JDBC parameters on appropriate Hibernate execution paths, yet **you should not treat the static metamodel as an injection-prevention mechanism for every scenario**. When explicit parameter control is desired, use `ParameterExpression`:

~~~java
ParameterExpression<BigDecimal> priceParam =
        cb.parameter(BigDecimal.class, "maximumPrice");

cq.where(cb.lessThanOrEqualTo(
        book.get(Book_.price),
        priceParam
));

TypedQuery<Book> query = em.createQuery(cq);
query.setParameter("maximumPrice", maximumPrice);
~~~

Value binding and typed metadata solve **two separate problems**:

- Static metamodel: attribute name/path and Java type.
- Parameter binding: separating data values from query structure.

## 13. Controlled Dynamic Sorting

Never pass a raw `request.sortBy()` string straight into `root.get(request.sortBy())` just because the Criteria API looks type-safe:

~~~java
// NOT recommended: un-allowlisted field name from client.
cq.orderBy(cb.asc(book.get(request.sortBy())));
~~~

That still invokes the String overload. If the request has a wrong attribute name, the query fails at runtime; if it points to an attribute that should not be exposed, the application could allow sorting on sensitive data or trigger expensive queries.

### 13.1. Mapping API Fields to the Static Metamodel

~~~java
public enum BookSort {
    TITLE,
    PRICE,
    PUBLISHED_AT
}

public enum Direction {
    ASC,
    DESC
}
~~~

Map to compiler-checked paths:

~~~java
Path<?> sortPath = switch (sort) {
    case TITLE -> book.get(Book_.title);
    case PRICE -> book.get(Book_.price);
    case PUBLISHED_AT -> book.get(Book_.publishedAt);
};

Order order = direction == Direction.DESC
        ? cb.desc(sortPath)
        : cb.asc(sortPath);

cq.orderBy(order, cb.asc(book.get(Book_.id)));
~~~

Note that `Order` here is `jakarta.persistence.criteria.Order`, not an entity named Order. In real projects, choose explicit imports/types to avoid name collisions.

Each `switch` branch selects a metadata field present in generated source. If Book renames `price`, code referencing `Book_.price` fails to compile once the processor updates.

### 13.2. Why Is an Allowlist Still Needed Even with the Metamodel?

The static metamodel helps **developers** avoid property-name mistakes at build time; it does not prove **clients** are allowed to use every attribute. An allowlist is still needed to:

- Restrict which fields the API permits for filtering/sorting.
- Prevent querying on sensitive or internal fields.
- Avoid sort paths that force unexpected multi-table joins.
- Apply appropriate indexes and performance bounds.
- Keep the API contract stable when the entity model changes.

Compile-time safety and authorization are two independent layers of protection.

## 14. Projection with CriteriaQuery and the Metamodel

The static metamodel is also beneficial when fetching just a few values instead of hydrating entities.

### 14.1. Scalar Projection

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<String> cq = cb.createQuery(String.class);
Root<Book> book = cq.from(Book.class);

cq.select(book.get(Book_.title))
  .orderBy(cb.asc(book.get(Book_.title)));

List<String> titles = em.createQuery(cq).getResultList();
~~~

`Book_.title` tells the compiler the selection is `String`, matching `CriteriaQuery<String>`.

### 14.2. DTO Constructor Projection

~~~java
public record BookRow(
        Long id,
        String title,
        BigDecimal price
) {}
~~~

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<BookRow> cq = cb.createQuery(BookRow.class);
Root<Book> book = cq.from(Book.class);

cq.select(cb.construct(
        BookRow.class,
        book.get(Book_.id),
        book.get(Book_.title),
        book.get(Book_.price)
));

List<BookRow> rows = em.createQuery(cq).getResultList();
~~~

The metamodel checks paths and types, yet constructor compatibility is verified by the provider when building/executing the Criteria query rather than always being verified by the Java compiler: `cb.construct(...)` takes selections via varargs. If the DTO constructor's parameters or order change, have tests verifying the query.

### 14.3. Count and GROUP BY

~~~java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<Book> book = cq.from(Book.class);

cq.select(cb.count(book));
Long count = em.createQuery(cq).getSingleResult();
~~~

With grouping:

~~~java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Book> book = cq.from(Book.class);

cq.multiselect(
        book.get(Book_.status).alias("status"),
        cb.count(book).alias("total")
);
cq.groupBy(book.get(Book_.status));

List<Tuple> rows = em.createQuery(cq).getResultList();
~~~

Tuple lets you retrieve results by alias; the metamodel preserves path types, but Tuple aliases `"status"` and `"total"` remain developer-chosen strings not checked by the compiler. The static metamodel does not eliminate every string in the query API.

## 15. Static Metamodel vs. Runtime Metamodel

Hibernate/Jakarta Persistence also provides a **runtime metamodel**, accessed via:

~~~java
Metamodel runtimeMetamodel = entityManager.getMetamodel();

EntityType<Book> entityType =
        runtimeMetamodel.entity(Book.class);

SingularAttribute<? super Book, String> title =
        entityType.getSingularAttribute("title", String.class);
~~~

This is **runtime** metadata lookup. It is useful for:

- Entity mapping introspection tools.
- Frameworks generating filters from metadata.
- Handling entity types unknown at compile time.
- Inspecting mapping structure at runtime.

However, looking up `"title"` is still string-based; a wrong name fails only at runtime.

| Criterion | Static Metamodel | Runtime Metamodel |
| --- | --- | --- |
| Source | Generated Java source from processor | Provider metadata at boot |
| Access | `Book_.title` | `metamodel.entity(Book.class).getAttribute("title")` |
| Property name check | Java compiler after regenerating source | Runtime |
| Type information | Java generic metadata | Runtime metadata, generic API available |
| Best suited for | Hand-written Criteria queries, refactoring | Framework introspection, dynamic tooling |
| Build processor dependency | Yes | No static generator needed |
| Replaces runtime metadata? | No | Is the provider's runtime metadata |

In Criteria, the static metamodel serves as **typed input for building expressions**. Hibernate still uses its runtime metamodel, query parser/semantic model, and Dialect to generate SQL.

## 16. Practical Limits of Compile-Time Safety

The static metamodel is very helpful, yet you must understand precisely how far its protection reaches.

### 16.1. Errors Typically Caught at Compile Time

- `Book_.title` missing after renaming the field and regenerating the metamodel.
- Using a `SingularAttribute` from the wrong owner type on methods with generic constraints.
- Using the wrong collection attribute type when calling typed overloads of `join`.
- Assigning `Path<BigDecimal>` to `Path<String>`.
- Calling generic overloads that reject incompatible path/value combinations.
- Referencing a metamodel class that was deleted or moved to another package.

### 16.2. Errors Not Necessarily Caught by the Compiler

- Database column or table renamed while migrations have not run.
- Missing indexes, slow SQL, or Cartesian products.
- Incorrect transaction isolation or locking.
- Nullability mismatches, dirty data, or constraint violations.
- Criteria methods accepting `Object`/raw types that allow wrong types.
- Mismatched DTO constructor parameter order/types in `cb.construct`.
- String-based alias/parameter names failing at runtime.
- Filter logic using AND instead of OR, or missing tenant/authorization predicates.
- `LEFT JOIN` relationships filtered in WHERE in a way that drops null rows.
- Dialect not supporting a chosen function, cast, or operator.
- Mapping errors because the processor missed XML overrides or runtime conventions.

**Summary:** the static metamodel reduces property-access and type-mismatch bugs, but cannot replace integration tests, schema migrations, SQL profiling, or security reviews.

## 17. Relationship to Plain String JPQL/HQL

The static metamodel primarily serves the **Criteria API**. An HQL string:

~~~java
em.createQuery(
    "select b from Book b where b.title = :title",
    Book.class
);
~~~

still contains `b.title` as text, and the Java compiler does not check it like `Book_.title`. The processor does not rewrite HQL literals or raise compile-time errors for paths inside such strings.

If part of a codebase uses plain-string HQL and part uses Criteria, the static metamodel only protects call sites that actually use the generated metadata. Hibernate offers additional processor/validation features depending on version, but do not treat them as guaranteed by the JPA static metamodel contract.

### 17.1. When Should You Keep HQL Strings?

HQL strings are often easier to read for fixed queries, complex joins/aggregates, or Hibernate extensions. Criteria + static metamodel is compelling when:

- Optional filters combine in many ways.
- Dynamic queries traverse many paths.
- Entities are refactored frequently.
- You want predicate-building helpers with clearer types.
- You want to avoid concatenating attribute names as Strings.

Do not force every query in a project into Criteria just to use the metamodel. Choose based on clarity, stability, and query requirements.

## 18. Combining the Static Metamodel with Parameter Binding and Security

The static metamodel **is not an SQL-injection defense mechanism on its own**. It protects **attribute names/paths in code**; request values still must be bound and validated.

Do not do this:

~~~java
// Unsafe: concatenating input into HQL source.
String hql = "from Book b where b.title = '" + userInput + "'";
~~~

Right with HQL:

~~~java
em.createQuery(
        "from Book b where b.title = :title",
        Book.class
    )
    .setParameter("title", userInput)
    .getResultList();
~~~

Right with Criteria:

~~~java
ParameterExpression<String> titleParameter =
        cb.parameter(String.class, "title");

cq.where(cb.equal(
        book.get(Book_.title),
        titleParameter
));

TypedQuery<Book> query = em.createQuery(cq);
query.setParameter("title", userInput);
~~~

For dynamic sorting, pair an enum/allowlist with generated attributes; never accept raw field names. For multi-tenancy, always add a tenant predicate from a trusted security context:

~~~java
conditions.add(
        cb.equal(book.get(Book_.tenantId), currentTenantId)
);
~~~

The snippet assumes `Book` actually maps `tenantId`; otherwise, the processor will not emit `Book_.tenantId` and compilation fails. This demonstrates path type safety, **not that tenant ID was obtained with proper authorization**. Never take a trusted tenant ID solely from an unverified request body.

## 19. Field/Property Access Types and Generated Metadata

The static metamodel describes **persistent attributes** recognized by JPA mapping, not simply every Java field.

If `@Id` is placed on a field:

~~~java
@Id
private Long id;
~~~

JPA normally defaults to **field access** for the entity. If `@Id` is on a getter, JPA may use **property access**. `@Access(AccessType.FIELD)` and `@Access(AccessType.PROPERTY)` can change the strategy per class or attribute.

Therefore:

- A non-persistent Java field may not appear in the generated metamodel.
- A mapped getter under property access can appear even if its backing field has a different name.
- `@Transient` and mapping rules affect the attribute set.
- XML mapping overrides can affect metadata; the processor must be configured to see relevant mapping files if the project uses complex XML.

Do not look solely at Java field names and assume `Book_` definitely contains a matching member. The source of truth is the **JPA persistent mapping**.

## 20. Common Build Errors

### 20.1. Compiler Cannot Find Book_

For example:

~~~text
cannot find symbol
  symbol: class Book_
~~~

Common causes:

- `hibernate-jpamodelgen` was not added to the annotation processor path.
- Annotation processing is disabled in the IDE/build.
- The entity resides in another module that did not generate/package the metamodel.
- Mismatch between `javax.persistence` and `jakarta.persistence` during upgrades.
- Processor version is incompatible with runtime/JDK.
- The IDE has not registered the generated source folder in its project model.

The fix is repairing the **compilation configuration** and re-running the metamodel-generating build, not writing a temporary `Book_` class by hand.

### 20.2. Book_ Exists Yet Lacks a Newly Added Attribute

The processor may not have re-run, generated sources may be stale, or the attribute is not recognized as persistent by JPA. Check access annotations, `@Transient`, module dependencies, and whether generated outputs actually updated after editing the entity.

If the build relies on stale generated files, a refactor may not be reflected accurately. Clean generated outputs when necessary and ensure the CI pipeline always runs annotation processing.

### 20.3. Mixing Up javax and jakarta Imports

Hibernate 6.x uses Jakarta Persistence namespaces:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.metamodel.SingularAttribute;
~~~

A generated metamodel referencing `javax.persistence.metamodel` while entities/runtime use `jakarta.persistence` causes compile errors or incompatibilities. Use a consistent processor and API version rather than manually editing generated sources.

### 20.4. Generated Source Out of Sync Between IDE and CI

An IDE might appear to compile using old generated files while a clean CI build fails, or CI passes while the IDE fails to recognize the generated folder. Let the **build tool drive annotation processing**, sync the IDE project model with Maven/Gradle, and run a clean build when investigating.

### 20.5. Should Generated Sources Be Committed to the Repository?

Normally metamodel sources are **generated during build**, with no manual edits or commits needed when the pipeline runs the processor reliably. Some organizations choose to commit generated sources due to specialized build pipelines; if so, enforce checks ensuring generated code stays in sync with entity sources. Never mix static hand-written sources with generated outputs uncontrollably.

## 21. Static Metamodel in Multi-Module Projects

Suppose the layout is:

~~~text
catalog-domain/
  src/main/java/.../Book.java
  src/main/java/.../Author.java

catalog-query/
  src/main/java/.../BookQueryService.java
~~~

The `catalog-query` module uses `Book_.title`, so `catalog-domain` must generate and publish `Book_` in its compiled artifact or adopt a consistent generation strategy.

The query module does not typically generate static metamodels for entity classes already compiled inside a dependency; Java annotation processing normally operates on sources compiled in the current module. Define clear ownership:

- The module owning the entities configures the processor.
- Generated metamodels are compiled into that module's artifact.
- The query module depends on the artifact containing both entities and metamodels.
- CI builds modules/dependencies in the right order.
- When changing entity properties, rebuild the domain module and then the query module so the compiler flags stale references.

If using JPMS `module-info.java`, also verify module paths, annotation processor paths, and visibility/exports.

## 22. Choosing Between String Paths, Static Metamodel, and Other DSLs

| Criterion | `root.get("title")` | `root.get(Book_.title)` | Other DSL/Codegen |
| --- | --- | --- | --- |
| Initial setup | Minimal | Needs annotation processor | Depends on tool |
| Compiler catches field renames | No, for string literals | Yes, after regeneration | Usually yes, if codegen/type-safe |
| Path Java type | Caller can specify wrongly | From generated metadata | Depends on DSL |
| Dynamic filters | Yes | Yes | Depends on DSL |
| Requires JPA mapping knowledge | At runtime | Also at generate/build time | Varies |
| Refactoring support | Limited with strings | Stronger | Usually strong |
| Guarantees right SQL/index/auth | No | No | Not automatically |
| Best suited for | Small queries, throwaway code, runtime introspection | Stable Criteria codebase, frequent refactoring | When project ecosystem calls for a specialized DSL |

The static metamodel is a powerful tool in the **JPA Criteria API**, though not the only way to write type-safe queries. More important than the specific tool is having clear query contracts, using accurate path metadata, binding values safely, and verifying semantics.

## 23. An End-to-End Example: Search Service with Filters, Joins, and Sorting

Suppose an API needs to search published books by price threshold, author name, and sort order.

~~~java
public record BookSearch(
        BookStatus status,
        BigDecimal minimumPrice,
        String authorName
) {}

public enum SortBy {
    TITLE, PRICE, PUBLISHED_AT
}
~~~

A service method:

~~~java
public List<Book> search(
        EntityManager em,
        BookSearch filter,
        SortBy sortBy,
        boolean descending,
        int page,
        int pageSize
) {
    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Book> cq = cb.createQuery(Book.class);
    Root<Book> book = cq.from(Book.class);

    List<Predicate> predicates = new ArrayList<>();

    if (filter.status() != null) {
        predicates.add(
                cb.equal(book.get(Book_.status), filter.status())
        );
    }

    if (filter.minimumPrice() != null) {
        predicates.add(
                cb.greaterThanOrEqualTo(
                        book.get(Book_.price),
                        filter.minimumPrice()
                )
        );
    }

    if (filter.authorName() != null
            && !filter.authorName().isBlank()) {
        Join<Book, Author> author =
                book.join(Book_.author, JoinType.INNER);
        predicates.add(
                cb.equal(author.get(Author_.name), filter.authorName())
        );
    }

    Path<?> sortPath = switch (sortBy) {
        case TITLE -> book.get(Book_.title);
        case PRICE -> book.get(Book_.price);
        case PUBLISHED_AT -> book.get(Book_.publishedAt);
    };

    cq.select(book)
      .where(predicates.toArray(Predicate[]::new))
      .orderBy(
          descending ? cb.desc(sortPath) : cb.asc(sortPath),
          cb.asc(book.get(Book_.id))
      );

    int size = Math.min(Math.max(pageSize, 1), 100);
    int safePage = Math.max(page, 0);
    long offset = (long) safePage * size;

    if (offset > Integer.MAX_VALUE) {
        throw new IllegalArgumentException("Page offset too large");
    }

    return em.createQuery(cq)
            .setFirstResult((int) offset)
            .setMaxResults(size)
            .getResultList();
}
~~~

Design highlights:

- Filters can be toggled on/off while property paths remain typed metadata.
- Author name is accessed through a typed join.
- Sort fields come solely from an enum allowlist.
- Ordering includes ID as a tie-breaker.
- Pagination is bounded and checked for overflow.
- Code accepts no HQL fragments directly from clients.

Required imports include `java.util.*`, `java.math.BigDecimal`, `jakarta.persistence.*`, `jakarta.persistence.criteria.*`, and the domain classes. In a multi-tenant application, you must still add a server-side tenant predicate or configured tenant isolation mechanism; this example does not cover authorization by itself.

## 24. Self-Check Questions

1. When renaming `Book.title` to `Book.name`, why can `root.get(Book_.title)` produce a compile error while `root.get("title")` does not?
2. Which two generic types does `SingularAttribute<Book, BigDecimal>` represent?
3. Can you use `Book_.price` to read the price value of a specific Book object by reading the static field? Why or why not?
4. When is `SetAttribute` used instead of `SingularAttribute`?
5. Is the static metamodel generated at build time or during query execution?
6. In Hibernate 6.x, what is the role of `hibernate-jpamodelgen`, and why must the annotation processor path be declared?
7. Why does `root.get(Book_.TITLE)` (a String constant) not provide the same level of type safety as `root.get(Book_.title)`?
8. How do `Book_.author` and `Author_.name` work together in a typed join?
9. Does the static metamodel prevent a query from missing a tenant filter or using the wrong transaction isolation?
10. Why might `cb.construct(BookRow.class, ...)` not catch every constructor mistake at compile time?
11. Does a field annotated with `@Transient` appear as a persistent attribute in the generated metamodel?
12. If one module contains entities and another contains Criteria queries, which module should generate `Book_`?
13. An application receives a sort field from an HTTP request. Why is an enum/allowlist still required even with the static metamodel?
14. When the generated metamodel is stale, what symptoms can appear in the IDE or CI?
15. Compare the static metamodel with `EntityManager.getMetamodel()` in terms of timing and type checking.

**Hints:** (1) Java member reference is checked after codegen; strings are not validated as properties by the compiler; (2) owner entity and Java attribute value type; (3) no, the field is metadata; (4) collection-valued Set; (5) build time; (6) processor generates metamodel source; (7) String overload loses the attribute's generic type; (8) join from Book to Author then get typed name; (9) no, those are semantics/authorization; (10) varargs selection and provider resolution; (11) no; (12) the module owning the entity; (13) to restrict permissions and complexity; (14) missing classes/fields, stale imports, IDE/CI divergence; (15) compile-time static metadata vs. runtime introspection.

## 25. References

- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): Criteria, entity mappings, and persistence metamodel.
- [Hibernate ORM 6.6 Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/): Criteria/Hibernate APIs and version-specific tooling.
- [Hibernate ORM Documentation](https://hibernate.org/orm/documentation/): metamodel generator/tooling docs for your ORM version.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): canonical static metamodel, Criteria API, Metamodel API, and portable persistence contract.
- [Jakarta Persistence API Javadocs](https://jakarta.ee/specifications/persistence/): `SingularAttribute`, `SetAttribute`, `CriteriaBuilder`, `Root`, and `Join`.

**Key takeaway:** the static metamodel turns Criteria attribute paths from **strings checked only at runtime** into **typed Java references checked at compile time**. Generate and keep `Book_` updated via annotation processing, use metadata fields instead of string names, and preserve generic types across your queries. Still, compile-time safety only protects one layer: you must still bind values, allowlist dynamic sorts/filters, enforce authorization, manage schemas, and measure SQL and performance against a real database.
