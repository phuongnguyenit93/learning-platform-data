# Roles of CriteriaBuilder, CriteriaQuery, and Root

In JPA (Jakarta Persistence), the **Criteria API** allows you to build queries using Java objects instead of concatenating JPQL strings. This is an especially useful option when a query must vary based on search parameters, optional filter conditions, data access permissions, or parts of an advanced search screen.

The three most frequently encountered components are:

- **`CriteriaBuilder`:** the toolkit for creating queries, conditions, expressions, comparison operations, logical combinators, aggregates, and many other components.
- **`CriteriaQuery<T>`:** the object describing a **SELECT query** and its result type `T`, including selection, filter conditions, ordering, grouping, having, and distinct.
- **`Root<X>`:** represents the **root entity in the FROM clause**, serving as the starting point for accessing attributes and navigating relationships of entity `X`.

Minimal example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

cq.select(book)
  .where(cb.isTrue(book.get("published")));

List<Book> result = em.createQuery(cq).getResultList();
```

In this snippet:

1. `cb` creates Criteria constructs.
2. `cq` describes a query returning `Book`.
3. `book` represents the `Book` entity in the FROM clause.
4. `cb.isTrue(...)` builds a condition.
5. `cq.select(...).where(...)` attaches the SELECT/WHERE parts to the query.
6. `em.createQuery(cq)` turns the Criteria tree into an executable JPA `TypedQuery<Book>`.
7. `getResultList()` executes the query and returns the results.

The lesson **"Roles of CriteriaBuilder, CriteriaQuery, and Root"** belongs to the **Criteria API** chapter in the **Data Persistence Relational Access ORM JPA** topic. Its contents move from the mental model and Java types, through practical query examples, to distinguishing `Root` from `Path`/`Join`, building dynamic conditions, projections, aggregations, query parameters, pagination, CriteriaUpdate/Delete, and common pitfalls.

The examples use the `jakarta.persistence` package from Jakarta Persistence. Legacy JPA projects using the `javax.persistence` package have corresponding concepts; keep the API version consistent across the project.

## 1. Comparing Criteria API with JPQL

Suppose you want to find published books priced no lower than a certain value, sorted by price.

With JPQL:

```java
List<Book> books = em.createQuery(
    "SELECT b FROM Book b " +
    "WHERE b.published = true AND b.price >= :minPrice " +
    "ORDER BY b.price ASC",
    Book.class
).setParameter("minPrice", new BigDecimal("100000"))
 .getResultList();
```

With the Criteria API:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

Predicate published = cb.isTrue(book.get("published"));

Predicate priceAtLeast = cb.greaterThanOrEqualTo(
    book.<BigDecimal>get("price"),
    new BigDecimal("100000")
);

cq.select(book)
  .where(cb.and(published, priceAtLeast))
  .orderBy(cb.asc(book.get("price")));

List<Book> books = em.createQuery(cq).getResultList();
```

Both approaches describe the same **query intent**. The Criteria API does not inherently guarantee faster SQL or fewer statements than JPQL. Both are ultimately compiled by the JPA provider into queries suited to the database, mapping, and dialect.

Criteria is usually more verbose for very simple static queries, but has advantages when:

- Users can toggle many filter criteria on and off.
- Conditions are reused via helper methods.
- You want to build queries structurally rather than by string concatenation.
- You want to leverage the **static metamodel** to check attribute names and types at compile time.
- A query varies according to permissions or application context.

**The Criteria API is a structured query representation, not a separate ORM outside JPA.**

## 2. The Query Tree Model

You can think of a Criteria query as a syntax tree representing a query:

```text
                    EntityManager
                          │
             getCriteriaBuilder()
                          │
                          ▼
                   CriteriaBuilder
                          │
                 createQuery(Book.class)
                          │
                          ▼
                 CriteriaQuery<Book>
                    │     │      │
        from(Book)  │     │      └─ orderBy(...)
              │     │     └─ where(...)
              ▼     │
         Root<Book> │
              │     └─ select(book)
              │
         book.get("price")
              │
        Path<BigDecimal>
              │
     cb.greaterThanOrEqualTo(...)
              │
           Predicate
              │
              └── attached to CriteriaQuery.where(...)
                          │
                em.createQuery(cq)
                          │
                          ▼
                  TypedQuery<Book>
                          │
             setParameter / getResultList
                          │
                          ▼
                      Database
```

This is a conceptual diagram to understand the query-building flow; it does not mandate that providers implement it internally using a specific AST class.

Key things to remember:

- `CriteriaBuilder` **creates** the components.
- `CriteriaQuery` **holds the SELECT query structure**.
- `Root` **locates the entity in FROM**.
- `Predicate`/`Expression`/`Path`/`Join` **express computations and conditions**.
- `TypedQuery` **is the executable query object** created by `EntityManager` from the Criteria query.

## 3. Sample Entities for Learning Criteria API

We use `Book` and `Author`, where many books can belong to the same author.

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.LocalDate;

@Entity
@Table(name = "books")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean published;

    @Column(nullable = false)
    private LocalDate createdDate;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "author_id", nullable = false)
    private Author author;

    protected Book() {}

    public Book(
            String title,
            BigDecimal price,
            boolean published,
            LocalDate createdDate,
            Author author) {
        this.title = title;
        this.price = price;
        this.published = published;
        this.createdDate = createdDate;
        this.author = author;
    }

    public Long getId() { return id; }

    public String getTitle() { return title; }

    public BigDecimal getPrice() { return price; }

    public boolean isPublished() { return published; }

    public LocalDate getCreatedDate() { return createdDate; }

    public Author getAuthor() { return author; }
}
```

`Author` entity:

```java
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

    @Column(nullable = false, length = 120)
    private String name;

    protected Author() {}

    public Author(String name) {
        this.name = name;
    }

    public Long getId() { return id; }

    public String getName() { return name; }
}
```

Illustrative relational schema:

```sql
CREATE TABLE authors (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE books (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    price DECIMAL(14, 2) NOT NULL,
    published BOOLEAN NOT NULL,
    created_date DATE NOT NULL,
    author_id BIGINT NOT NULL,
    CONSTRAINT fk_books_author
        FOREIGN KEY (author_id) REFERENCES authors(id)
);
```

The DDL is a conceptual example. ID generation syntax and BOOLEAN/DATE types may differ across databases and dialects.

These fields are sufficient to demonstrate boolean filtering, price ranges, dates, titles, author joins, sorting, projections, and aggregations.

## 4. `CriteriaBuilder`: The Query and Expression Toolkit

JPA provides `CriteriaBuilder` via `EntityManager`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
```

Some representative methods:

| Functional group | Examples |
| --- | --- |
| Create SELECT query | `cb.createQuery(Book.class)` |
| Create Tuple query | `cb.createTupleQuery()` |
| Create Criteria UPDATE | `cb.createCriteriaUpdate(Book.class)` |
| Create Criteria DELETE | `cb.createCriteriaDelete(Book.class)` |
| Equality/inequality comparison | `cb.equal(...)`, `cb.notEqual(...)` |
| Order comparison | `cb.greaterThan(...)`, `cb.lessThan(...)` |
| Logical combination | `cb.and(...)`, `cb.or(...)`, `cb.not(...)` |
| Null checks | `cb.isNull(...)`, `cb.isNotNull(...)` |
| String matching | `cb.like(...)`, `cb.lower(...)` |
| Range check | `cb.between(...)` |
| Constant true/false conditions | `cb.conjunction()`, `cb.disjunction()` |
| Aggregations | `cb.count(...)`, `cb.sum(...)`, `cb.avg(...)` |
| Ordering | `cb.asc(...)`, `cb.desc(...)` |
| Constructor projection | `cb.construct(Dto.class, ...)` |
| Parameters | `cb.parameter(String.class, "pattern")` |

A call like `cb.equal(...)` does not go to the database by itself:

```java
Predicate titleMatches = cb.equal(
    book.get("title"),
    "JPA căn bản"
);
```

It creates a component representing a condition. That condition must be attached to a Criteria query, and the query must then be executed via `EntityManager`.

### CriteriaBuilder Is Not an Execution Object

The following snippet does not run SQL:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

Predicate p = cb.equal(book.get("title"), "JPA căn bản");
cq.where(p);
```

Only when creating and executing the query:

```java
List<Book> books = em.createQuery(cq).getResultList();
```

does the provider need to process the query to return results. The exact flush timing and SQL still depend on context, query, provider, and transaction.

## 5. `CriteriaQuery<T>`: The SELECT Description and Result Type

A Criteria SELECT query is created with:

```java
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
```

The generic parameter `Book` represents the **result type desired by the application**.

Commonly used operations:

```java
cq.select(...)
  .where(...)
  .orderBy(...)
  .distinct(true);
```

In addition, `CriteriaQuery` supports `groupBy(...)` and `having(...)`, depending on the query type.

Example:

```java
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

cq.select(book)
  .where(cb.isTrue(book.get("published")))
  .orderBy(cb.desc(book.get("createdDate")));
```

Here:

- `select(book)` requests returning `Book` entities.
- `where(...)` defines the filtering condition.
- `orderBy(...)` defines the result ordering.
- The type of `cq` is `CriteriaQuery<Book>`, so passing it to `EntityManager` yields a `TypedQuery<Book>`.

### CriteriaQuery Is a Structure Under Construction

Methods like `where` and `orderBy` modify the current query structure; do not assume that calling `where` permanently appends a condition to a list automatically.

Easy mistake:

```java
cq.where(cb.isTrue(book.get("published")));

cq.where(cb.greaterThan(
    book.<BigDecimal>get("price"),
    BigDecimal.ZERO
));
```

The second `where(...)` call **replaces the previous restriction** on the query rather than automatically appending it with AND. If you want both, combine them into one Predicate:

```java
Predicate published = cb.isTrue(book.get("published"));

Predicate pricePositive = cb.greaterThan(
    book.<BigDecimal>get("price"),
    BigDecimal.ZERO
);

cq.where(cb.and(published, pricePositive));
```

Or build a list of conditions and call `where` once.

This is an important reason to be careful when building dynamic filters.

## 6. `Root<X>`: The Starting Point of FROM

`Root<Book>` is created by:

```java
Root<Book> book = cq.from(Book.class);
```

It corresponds conceptually to the identification variable `b` in JPQL:

```sql
SELECT b FROM Book b
```

In Criteria:

```java
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);
cq.select(book);
```

Root serves as the **starting path** for accessing attributes of `Book`:

```java
Path<Long> id = book.get("id");
Path<String> title = book.get("title");
Path<BigDecimal> price = book.get("price");
```

Through `Root`, the provider knows which entity in the query `title` and `price` belong to.

### Root Is Not an Actual Book Entity

`book` here is a **query representation**. It is not a `Book` loaded from the database.

Wrong:

```java
// Root<Book> does not mean Book:
Book actualBook = book; // Does not compile.
```

Right:

```java
List<Book> actualBooks = em.createQuery(cq).getResultList();
```

Root is used to **describe how to find entities**, while the result list contains actual `Book` entities according to JPA semantics.

### Root Can Access Associations

```java
Path<Author> authorPath = book.get("author");
Path<String> authorName = book.get("author").get("name");
```

However, when you need to control the join type, using an explicit `join(...)` is usually clearer and safer:

```java
Join<Book, Author> author = book.join("author", JoinType.INNER);
```

We will look at the distinction between `Root` and `Join` in a later section.

## 7. Walkthrough: Reading a Criteria Query from Start to Finish

A query with title filtering and sorting:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> root = cq.from(Book.class);

Predicate titleMatches = cb.like(
    cb.lower(root.get("title")),
    "%jpa%"
);

cq.select(root)
  .where(titleMatches)
  .orderBy(cb.asc(root.get("title")));

TypedQuery<Book> query = em.createQuery(cq);

List<Book> results = query.getResultList();
```

Comparison with JPQL:

```sql
SELECT b
FROM Book b
WHERE LOWER(b.title) LIKE '%jpa%'
ORDER BY b.title ASC
```

Line-by-line reading table:

| Code | Meaning |
| --- | --- |
| `em.getCriteriaBuilder()` | Obtain the Criteria builder tool |
| `cb.createQuery(Book.class)` | Create a SELECT query returning `Book` |
| `cq.from(Book.class)` | Set `Book` as the root data source |
| `root.get("title")` | Reference the `title` attribute of `Book` |
| `cb.lower(...)` | Expression converting text to lowercase |
| `cb.like(..., "%jpa%")` | Pattern-matching Predicate |
| `cq.select(root)` | Results are `Book` entities |
| `cq.where(titleMatches)` | Attach the WHERE condition |
| `cq.orderBy(cb.asc(...))` | Sort by title |
| `em.createQuery(cq)` | Create executable query |
| `getResultList()` | Execute and receive results |

**The three central objects do not replace one another:** `CriteriaBuilder` creates conditions, `CriteriaQuery` assembles the structure, and `Root` identifies which source the attributes belong to.

## 8. How `Path`, `Expression`, and `Predicate` Relate to Root

In the Criteria API, related types form a hierarchical expression model.

### `Path<T>`

`Path<T>` describes an access path to an attribute or part of the entity model.

```java
Path<String> title = root.get("title");
Path<BigDecimal> price = root.get("price");
```

These paths do not hold the title/price value of a specific `Book`, but represent the **column/attribute to reference when querying**.

### `Expression<T>`

`Expression<T>` represents a value or expression of type `T` in a query. Many `Path<T>` instances can also be used where an `Expression<T>` is expected.

```java
Expression<String> lowerTitle =
    cb.lower(root.get("title"));
```

`cb.lower(...)` creates a new expression; it does not rename the Java field and does not automatically update data.

### `Predicate`

`Predicate` is a logical conditional expression.

```java
Predicate condition = cb.like(
    cb.lower(root.get("title")),
    "%jpa%"
);
```

A Predicate can be combined with other Predicates:

```java
Predicate available = cb.isTrue(root.get("published"));

Predicate expensive = cb.greaterThan(
    root.<BigDecimal>get("price"),
    new BigDecimal("200000")
);

Predicate finalCondition = cb.and(available, expensive);
```

Mental flow:

```text
Root<Book>
    │
    └── get("price") → Path<BigDecimal>
                              │
             cb.greaterThan(path, amount)
                              │
                              ▼
                           Predicate
                              │
                   cq.where(predicate)
```

### `Selection<T>`

`Selection<T>` describes the component selected in SELECT. A root or expression can be used as a selection; when projecting multiple columns, `Tuple` or constructor projection can be used.

This explains why:

```java
cq.select(root);
```

and:

```java
cq.select(root.get("title"));
```

return different result types when `CriteriaQuery` is declared accordingly.

## 9. Filtering by Multiple Conditions with CriteriaBuilder

Example: find Books that are:

- Published.
- Priced between 100,000 and 500,000.
- Title containing "java".
- Created on or after a specified date.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

Predicate published = cb.isTrue(
    book.get("published")
);

Predicate priceRange = cb.between(
    book.<BigDecimal>get("price"),
    new BigDecimal("100000"),
    new BigDecimal("500000")
);

Predicate titleContains = cb.like(
    cb.lower(book.get("title")),
    "%java%"
);

Predicate afterDate = cb.greaterThanOrEqualTo(
    book.<LocalDate>get("createdDate"),
    LocalDate.of(2025, 1, 1)
);

Predicate all = cb.and(
    published,
    priceRange,
    titleContains,
    afterDate
);

cq.select(book)
  .where(all)
  .orderBy(cb.asc(book.get("id")));

List<Book> books = em.createQuery(cq).getResultList();
```

Predicates do not execute SQL individually. They are condition nodes used by `CriteriaQuery` when the query runs.

### AND vs. OR

```java
Predicate inexpensive = cb.lessThan(
    book.<BigDecimal>get("price"),
    new BigDecimal("100000")
);

Predicate premium = cb.greaterThan(
    book.<BigDecimal>get("price"),
    new BigDecimal("500000")
);

Predicate specialPrice = cb.or(inexpensive, premium);
```

Conceptual equivalent:

```sql
WHERE price < 100000 OR price > 500000
```

AND/OR can be nested:

```java
Predicate rule = cb.and(
    cb.isTrue(book.get("published")),
    cb.or(inexpensive, premium)
);
```

Equivalent to:

```sql
WHERE published = TRUE
  AND (price < 100000 OR price > 500000)
```

Always make logical parentheses explicit; an incorrect AND/OR condition can return data outside the scope a user is allowed to view.

## 10. Building Dynamic Queries: The Most Important Use Case of the Criteria API

Suppose a search API accepts optional criteria:

```java
public record BookSearch(
    String titleKeyword,
    BigDecimal minPrice,
    BigDecimal maxPrice,
    Boolean published,
    Long authorId
) {}
```

With string-concatenated JPQL, code easily gets messy when many parameters are absent. With Criteria, you can create a list of Predicates and append only when a criterion is present.

```java
public List<Book> searchBooks(
        EntityManager em, BookSearch input) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Book> cq = cb.createQuery(Book.class);
    Root<Book> book = cq.from(Book.class);

    List<Predicate> conditions = new ArrayList<>();

    if (input.titleKeyword() != null &&
        !input.titleKeyword().isBlank()) {

        String pattern =
            "%" + input.titleKeyword().trim().toLowerCase(Locale.ROOT) + "%";

        conditions.add(cb.like(
            cb.lower(book.get("title")),
            pattern
        ));
    }

    if (input.minPrice() != null) {
        conditions.add(cb.greaterThanOrEqualTo(
            book.<BigDecimal>get("price"),
            input.minPrice()
        ));
    }

    if (input.maxPrice() != null) {
        conditions.add(cb.lessThanOrEqualTo(
            book.<BigDecimal>get("price"),
            input.maxPrice()
        ));
    }

    if (input.published() != null) {
        conditions.add(cb.equal(
            book.get("published"),
            input.published()
        ));
    }

    if (input.authorId() != null) {
        conditions.add(cb.equal(
            book.get("author").get("id"),
            input.authorId()
        ));
    }

    cq.select(book)
      .where(conditions.toArray(new Predicate[0]))
      .orderBy(cb.asc(book.get("id")));

    return em.createQuery(cq).getResultList();
}
```

The code above uses:

- `CriteriaBuilder` to create each comparison.
- `Root<Book>` to locate attributes.
- `CriteriaQuery<Book>` to assemble all Predicates and select the result.
- `EntityManager` to execute.

You only need to add a new condition to the list when the user supplies the corresponding criterion.

### Handling an Empty Condition List

When the `conditions` list is empty:

```java
cq.where(new Predicate[0]);
```

According to the Criteria API, passing an empty restriction array clears existing restrictions, meaning no WHERE condition from that list. This may be right when searching everything is permitted, but in APIs with sensitive data, **never accidentally drop authorization conditions**.

For example, with a tenant filter, the tenant condition must always be added regardless of whether the user selects other filters.

### Watch Out for LIKE Wildcards

The snippet:

```java
String pattern = "%" + keyword + "%";
```

is not purely a "literal substring search": SQL LIKE characters `%` and `_` have wildcard meanings. If the user enters these characters, results can be broader than expected.

When literal substring matching is required, escape wildcards properly and use the `CriteriaBuilder.like(...)` overload with an escape character compatible with the database/provider. Similarly, limit keyword length and paginate; do not assume every pattern will use an index efficiently.

## 11. Where to Obtain CriteriaBuilder and Its Scope

`CriteriaBuilder` can be obtained from `EntityManager`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
```

Or `EntityManagerFactory`:

```java
CriteriaBuilder cb = emf.getCriteriaBuilder();
```

It is a tool for building query structures, **not a connection to the database**.

It differs from:

- `EntityManager`: manages the persistence context and persistence operations.
- `CriteriaQuery`: describes a specific SELECT query.
- `TypedQuery`: the query object executed by the application with parameters, pagination, and flush mode.
- `Root`: represents an entity source inside a specific `CriteriaQuery`.

### Do Not Create Root from EntityManager

There is no rule like:

```java
// Wrong concept:
Root<Book> book = em.from(Book.class);
```

Root is created from the query:

```java
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);
```

Reason: Root must belong to a **specific query tree** so expressions and predicates reference the right FROM clause.

### Do Not Reuse the Same Root for Another Query

Scope mistake:

```java
CriteriaQuery<Book> first = cb.createQuery(Book.class);
Root<Book> rootFirst = first.from(Book.class);

CriteriaQuery<Book> second = cb.createQuery(Book.class);

// Do not take rootFirst from first as the Root for second.
second.select(rootFirst);
```

A Root/Path/Join is bound to the query structure in which it was created. For the second query, call:

```java
Root<Book> rootSecond = second.from(Book.class);
second.select(rootSecond);
```

This is especially important when building Predicate helpers. Helpers should **accept the current query's Root** or be called again with the new root, rather than storing an old Predicate/Root in a static field to reuse across queries.

## 12. CriteriaQuery Result Type Determines TypedQuery Type

Selecting the entity:

```java
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

cq.select(book);

TypedQuery<Book> query = em.createQuery(cq);
List<Book> books = query.getResultList();
```

Selecting the title attribute:

```java
CriteriaQuery<String> cq = cb.createQuery(String.class);
Root<Book> book = cq.from(Book.class);

cq.select(book.get("title"));

TypedQuery<String> query = em.createQuery(cq);
List<String> titles = query.getResultList();
```

Selecting the ID:

```java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<Book> book = cq.from(Book.class);

cq.select(book.get("id"));

List<Long> ids = em.createQuery(cq).getResultList();
```

Important points:

- `CriteriaQuery<Book>` does not mean the query can only filter on Book; it means the **result element type** is Book.
- `Root<Book>` means the **root entity** of the query is Book.
- The two generics can be the same or different.

Example:

```java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<Book> book = cq.from(Book.class);

cq.select(cb.count(book));
```

Here Root is Book, and the result is Long.

## 13. Root and Join: Navigating Multi-Table Relationships

Book is linked to Author:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Author author;
```

Wanting to find books whose author's name contains `"Nguyễn"`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

Join<Book, Author> author = book.join(
    "author",
    JoinType.INNER
);

Predicate authorMatches = cb.like(
    cb.lower(author.get("name")),
    "%nguyễn%"
);

cq.select(book)
  .where(authorMatches)
  .orderBy(cb.asc(book.get("title")));

List<Book> result = em.createQuery(cq).getResultList();
```

Equivalent JPQL:

```sql
SELECT b
FROM Book b JOIN b.author a
WHERE LOWER(a.name) LIKE '%nguyễn%'
ORDER BY b.title ASC
```

Distinction:

| Component | Role |
| --- | --- |
| `Root<Book> book` | Represents the `Book` entity source in FROM |
| `Join<Book, Author> author` | Represents the link from `Book` to `Author` |
| `author.get("name")` | Represents the `name` attribute of `Author` |
| `cb.like(...)` | Creates a Predicate filtering on Author name |
| `cq.select(book)` | Returns `Book`, not `Author` |

**Join does not replace the Root of Book.** It extends the navigation path across the association declared in the mapping.

### JoinType.INNER and LEFT

```java
book.join("author", JoinType.INNER);
book.join("author", JoinType.LEFT);
```

- `INNER` typically keeps only Books that have a matching Author association per the join condition.
- `LEFT` can keep a Book even when the association has no matching record, depending on WHERE and mapping.

With the `author` field declared `optional = false`, all valid Books must have an Author, though the LEFT concept remains useful when learning optional relationships.

### Filtering in WHERE Can Make LEFT JOIN Behave Like INNER JOIN

Example:

```java
Join<Book, Author> author =
    book.join("author", JoinType.LEFT);

cq.where(cb.equal(author.get("name"), "An"));
```

When Author is null, the Predicate on Author name usually does not match, so Books without an Author may be excluded. If you want to keep Books lacking an Author, design the condition carefully, such as combining with `isNull` depending on business logic.

You cannot look solely at `JoinType.LEFT` and conclude the query always preserves every left-side row after WHERE.

## 14. One Root or Multiple Roots?

Queries usually have one Root:

```java
Root<Book> book = cq.from(Book.class);
```

The Criteria API also allows multiple Roots:

```java
Root<Book> book = cq.from(Book.class);
Root<Author> author = cq.from(Author.class);
```

However, multiple independent Roots inherently describe multiple sources in FROM, usually equivalent to a **Cartesian product / cross join** before joining predicates are applied.

Dangerous example:

```java
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);
Root<Author> author = cq.from(Author.class);

cq.select(book);
```

If there are 100 Books and 50 Authors, the query can theoretically produce up to 5,000 pairs before filtering, leading to duplicate Book results and high cost.

If the entity already has an association, prefer:

```java
Join<Book, Author> author = book.join("author");
```

instead of adding an unnecessary second Root.

If you genuinely need multiple Roots for an independent condition, define appropriate linking predicates and understand the cross-join effect. Do not call `cq.from(...)` a second time merely to filter on an attribute of a related entity.

## 15. Static Metamodel: More Type-Safe Attribute Access

The previous examples used string attribute names:

```java
root.get("title")
root.get("price")
```

This is convenient, yet error-prone during refactoring:

```java
root.get("titel") // Typo that may only be caught at runtime.
```

JPA supports a **static metamodel**, usually generated by an annotation processor during the build.

For entity `Book`, the metamodel generator can produce a `Book_` class similar to:

```java
@StaticMetamodel(Book.class)
public abstract class Book_ {

    public static volatile SingularAttribute<Book, Long> id;

    public static volatile SingularAttribute<Book, String> title;

    public static volatile SingularAttribute<Book, BigDecimal> price;

    public static volatile SingularAttribute<Book, Boolean> published;

    public static volatile SingularAttribute<Book, LocalDate> createdDate;

    public static volatile SingularAttribute<Book, Author> author;
}
```

This illustrates the structure; **you do not necessarily write the `Book_` class manually**. In real projects, it is usually generated from the entity model.

With the metamodel:

```java
Root<Book> book = cq.from(Book.class);

Path<String> title = book.get(Book_.title);
Path<BigDecimal> price = book.get(Book_.price);
```

Benefits:

- Renaming the `title` field can be caught via compile errors when code still references `Book_.title`.
- The `BigDecimal` type of `price` is explicitly represented.
- The IDE can autocomplete attributes.

### Distinguish Type-Safe from Catching All Query Bugs at Compile Time

Static metamodels help catch many attribute-naming and type mistakes, but do not guarantee the query is valid in every respect:

- The mapping might mismatch the DB schema.
- A join might produce duplicate results.
- AND/OR conditions might have wrong logic.
- The provider might generate suboptimal SQL.
- Transaction/flush/fetch policies might differ from expectations.

**A type-safe API reduces one class of bugs, but does not replace integration tests.**

## 16. Comparing Data Types and the `get("...")` Issue

When using:

```java
root.get("price")
```

the compiler may lack enough information to infer the intended type in some overloads. Therefore, examples often use:

```java
root.<BigDecimal>get("price")
```

Then:

```java
Predicate minPrice = cb.greaterThanOrEqualTo(
    root.<BigDecimal>get("price"),
    new BigDecimal("100000")
);
```

The generic type `BigDecimal` helps select the right overload of `greaterThanOrEqualTo`, which requires compatible comparable expressions.

With the static metamodel:

```java
Predicate minPrice = cb.greaterThanOrEqualTo(
    root.get(Book_.price),
    new BigDecimal("100000")
);
```

this is usually cleaner and requires fewer explicit type witnesses.

### Do Not Confuse `Path.as(...)` with Portable SQL CAST

The Criteria API has an `as(Class<X>)` method to represent an expression as a requested type, but how SQL type conversion works and whether a database supports the conversion depends on the JPA version and provider. Do not use `root.get("price").as(String.class)` as an untested trick to alter data semantics.

It is much better to model fields with the right Java types from the start and use compatible comparison expressions.

## 17. Literal Values and ParameterExpression

There are two ways to construct predicates:

### Placing Values Directly When Building Criteria

```java
Predicate p = cb.equal(root.get("published"), true);
```

The JPA provider decides how to handle literals or bound parameters in SQL.

### Declaring Parameters and Binding at Execution Time

```java
ParameterExpression<BigDecimal> minPrice =
    cb.parameter(BigDecimal.class, "minPrice");

Predicate filter = cb.greaterThanOrEqualTo(
    root.<BigDecimal>get("price"),
    minPrice
);

cq.select(root).where(filter);

TypedQuery<Book> query = em.createQuery(cq);

query.setParameter("minPrice", new BigDecimal("120000"));

List<Book> books = query.getResultList();
```

Multiple `TypedQuery` executions with different parameter values can be created from a suitable criteria structure. However, do not share a mutable `TypedQuery` across multiple threads.

### Binding Parameters with the Right Type

If `minPrice` is a `BigDecimal`, bind a corresponding `BigDecimal`:

```java
query.setParameter("minPrice", new BigDecimal("120000"));
```

Do not pass the string `"120000"` hoping the provider converts it automatically in every situation.

### Why Care About SQL Injection?

The Criteria API structures attribute names and values, reducing direct JPQL string concatenation. Business values should be passed via **parameter binding** where appropriate.

However, if sort or property names are constructed from user input strings:

```java
root.get(userProvidedFieldName)
```

even though it is not direct SQL string injection in the traditional sense, the application still risks allowing access or sorting on non-whitelisted attributes, causing broken queries or overly heavy queries.

Whitelist the attributes allowed for searching/sorting instead of passing arbitrary strings from an HTTP request directly.

## 18. Null, Boolean, and IN Conditions

### Null Checks

```java
Predicate missingAuthor = cb.isNull(root.get("author"));
```

`isNull` expresses a null check in the query:

```sql
WHERE author_id IS NULL
```

Do not replace it with:

```java
cb.equal(root.get("author"), null)
```

because `= NULL` semantics in SQL are not equivalent to `IS NULL` and provider handling of null in the API may not match your intent. Use `isNull`/`isNotNull` for clarity.

In the sample entity, `author` is required, so `missingAuthor` will normally yield no results if data complies with constraints. Null conditions are more useful for optional associations or fields.

### Boolean

```java
Predicate published = cb.isTrue(root.get("published"));
Predicate unpublished = cb.isFalse(root.get("published"));
```

Or:

```java
Predicate published = cb.equal(root.get("published"), true);
```

These are two basic ways to express boolean filtering, depending on desired nullability/semantics. With a non-null primitive `boolean` field, the situation is simpler.

### IN with a Set of Values

Suppose `category` is a string attribute on another entity, or you want to find Books whose ID is in a set:

```java
List<Long> ids = List.of(10L, 20L, 30L);

Predicate selected = root.get("id").in(ids);

cq.where(selected);
```

For an empty list, do not assume every provider/DB handles SQL `IN ()` identically. Decide the business behavior:

- If an empty list means no restriction, **do not add a predicate**.
- If an empty list means no results, add `cb.disjunction()` (a false condition).

Example:

```java
Predicate idFilter = ids.isEmpty()
    ? cb.disjunction()
    : root.get("id").in(ids);
```

Handling it explicitly is clearer than passing an empty list to the provider and hoping for portable behavior.

## 19. `conjunction()` and `disjunction()` When Building Dynamic Conditions

`CriteriaBuilder` provides:

```java
Predicate alwaysTrue = cb.conjunction();
Predicate alwaysFalse = cb.disjunction();
```

In combination semantics:

- `conjunction()` initially corresponds to **true**, suitable as a starting point for an AND chain.
- `disjunction()` initially corresponds to **false**, suitable as a starting point for an OR chain.

Example building AND:

```java
Predicate where = cb.conjunction();

where = cb.and(
    where,
    cb.isTrue(root.get("published"))
);

if (minPrice != null) {
    where = cb.and(
        where,
        cb.greaterThanOrEqualTo(
            root.<BigDecimal>get("price"),
            minPrice
        )
    );
}

cq.where(where);
```

Example building OR:

```java
Predicate any = cb.disjunction();

if (wantFree) {
    any = cb.or(
        any,
        cb.equal(root.get("price"), BigDecimal.ZERO)
    );
}

if (wantPremium) {
    any = cb.or(
        any,
        cb.greaterThan(
            root.<BigDecimal>get("price"),
            premiumThreshold
        )
    );
}
```

If no criteria are enabled, `disjunction()` remains false and the query returns no results. That may be right or wrong depending on business rules; decide explicitly.

Do not confuse "no condition" with "always-false condition".

## 20. Projection: Selecting an Entity, Single Field, Tuple, or DTO

`CriteriaQuery<T>` lets you describe several result types.

### 20.1. Selecting an Entity

```java
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

cq.select(book);
```

The result is `Book` entities, normally managed if loaded under JPA semantics.

### 20.2. Selecting a Single Field

```java
CriteriaQuery<String> cq = cb.createQuery(String.class);
Root<Book> book = cq.from(Book.class);

cq.select(book.get("title"));
```

The result is `String`, not `Book` entities.

### 20.3. Selecting a Tuple

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Book> book = cq.from(Book.class);

cq.multiselect(
    book.get("id").alias("bookId"),
    book.get("title").alias("bookTitle")
);

List<Tuple> rows = em.createQuery(cq).getResultList();

for (Tuple row : rows) {
    Long id = row.get("bookId", Long.class);
    String title = row.get("bookTitle", String.class);
    System.out.println(id + ": " + title);
}
```

`Tuple` works well for queries selecting columns of different types without wanting to create a dedicated DTO. However, reading by alias is prone to name typos and requires managing types.

### 20.4. Constructor Projection with CriteriaBuilder

Define a DTO:

```java
public record BookSummary(Long id, String title) {}
```

Build the query:

```java
CriteriaQuery<BookSummary> cq =
    cb.createQuery(BookSummary.class);

Root<Book> book = cq.from(Book.class);

cq.select(cb.construct(
    BookSummary.class,
    book.get("id"),
    book.get("title")
));

List<BookSummary> summaries =
    em.createQuery(cq).getResultList();
```

`cb.construct(...)` creates a **constructor projection**, conceptually equivalent to JPQL `SELECT NEW ...`. The target constructor must match in parameter count and types; not all mismatches are caught at compile time when using string attribute names.

### Why Do Projections Matter?

If a screen only needs ID and title, you do not necessarily need to load the entire `Book` entity with all its state and associations. DTO/scalar projections can reduce persistence context overhead and data transferred between the DB and the application.

Choosing the `CriteriaQuery<T>` type helps describe the exact result you want to receive.

## 21. DISTINCT When a Join Duplicates Book

Suppose `Book` has many `Tag`s via an association, and a query joins `Tag`:

```java
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

Join<Book, Tag> tag = book.join("tags");

cq.select(book)
  .where(cb.equal(tag.get("name"), "JAVA"));
```

If a Book matches multiple join rows or the query joins another collection, the result list can contain repeated references to the same Book entity, depending on query semantics and provider.

To deduplicate at the SELECT level:

```java
cq.select(book).distinct(true);
```

Similar to JPQL:

```sql
SELECT DISTINCT b FROM Book b JOIN b.tags t
```

Notes:

- `distinct(true)` expresses the intent to deduplicate results.
- The exact SQL or how the provider deduplicates may vary.
- Collection JOIN FETCH and pagination have specific limitations; do not treat `distinct(true)` as a universal solution for every case.

The `Tag` example merely illustrates an assumed association added to `Book` and does not necessarily exist in the sample entity at the start of the lesson. If using this example in a project, declare `Book.tags` and the `Tag` entity appropriately.

## 22. Sorting and Pagination in CriteriaQuery

Defining order:

```java
cq.orderBy(
    cb.asc(book.get("price")),
    cb.desc(book.get("id"))
);
```

Meaning:

1. Sort by price ascending.
2. For equal prices, sort by ID descending.

Pagination is not configured directly on `CriteriaQuery`, but on `TypedQuery`:

```java
TypedQuery<Book> query = em.createQuery(cq);

List<Book> page = query
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

This is a clear example of separation of responsibilities:

- `CriteriaQuery` describes the **query** and ORDER BY.
- `TypedQuery` configures **execution** such as page offset, max results, and parameter binding.

### Why Must ORDER BY Be Deterministic?

If you paginate without an order, the database can return rows in an unstable order. Under concurrent data changes, offset pagination can also skip or duplicate records.

Include a unique tie-breaker, such as ID:

```java
cq.orderBy(
    cb.asc(book.get("createdDate")),
    cb.asc(book.get("id"))
);
```

When paginating over collection fetch joins, consider splitting into a query for IDs and a query fetching associations; do not assume `setMaxResults` always limits the exact number of SQL join rows intuitively.

## 23. Dynamic ORDER BY Needs a Whitelist

When the frontend sends parameters:

```text
sort=price&direction=desc
```

Do not use arbitrary field names from the request directly:

```java
root.get(requestSortField)
```

even though the Criteria API does not concatenate raw SQL strings directly. Invalid field names cause runtime errors; disallowing unsafe sort fields avoids expensive queries or leaking schema details.

A safe approach:

```java
Expression<?> sortPath = switch (sortField) {
    case "title" -> book.get("title");
    case "price" -> book.get("price");
    case "createdDate" -> book.get("createdDate");
    default -> book.get("id");
};

Order order = descending
    ? cb.desc(sortPath)
    : cb.asc(sortPath);

cq.orderBy(order, cb.asc(book.get("id")));
```

With a Java 17 switch expression as above, `sortField` must be non-null or normalized beforehand. Authorization and validation must happen before building the query.

With a static metamodel, you can use `Book_.title`/`Book_.price` attributes instead of string literals.

## 24. Group By and Having

`CriteriaQuery` supports aggregation. For example, counting books per author:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Book> book = cq.from(Book.class);

Join<Book, Author> author =
    book.join("author", JoinType.INNER);

Expression<Long> bookCount = cb.count(book);

cq.multiselect(
    author.get("id").alias("authorId"),
    bookCount.alias("bookCount")
);

cq.groupBy(author.get("id"));

List<Tuple> result = em.createQuery(cq).getResultList();
```

Equivalent JPQL:

```sql
SELECT a.id, COUNT(b)
FROM Book b JOIN b.author a
GROUP BY a.id
```

Filter authors with at least 5 books:

```java
cq.having(
    cb.ge(bookCount, 5L)
);
```

In the Criteria API:

- `cb.count(book)` creates an aggregate expression returning Long.
- `cq.groupBy(...)` builds GROUP BY.
- `cq.having(...)` builds conditions on groups.
- `cq.multiselect(...)` describes the output structure.

Not every selected field is valid when the query has GROUP BY. JPQL/SQL group-by rules still apply; you cannot arbitrarily select columns not included in the group or an aggregate.

### Count and Result Type

`cb.count(...)` returns `Expression<Long>`. Therefore:

```java
CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);

Root<Book> book = countQuery.from(Book.class);

countQuery.select(cb.count(book));

Long total = em.createQuery(countQuery).getSingleResult();
```

This is a very clear example showing that `Root<Book>` does not force `CriteriaQuery<Book>`.

## 25. Separate Count Query for Pagination

In a paginated API, you usually need:

1. Page content query: `CriteriaQuery<Book>`.
2. Total elements query: `CriteriaQuery<Long>`.

Both queries can use the same input filter, **but must create the Root and Predicates appropriate for each query**.

Helper method example:

```java
private static List<Predicate> buildFilters(
        CriteriaBuilder cb,
        Root<Book> root,
        BookSearch input) {

    List<Predicate> predicates = new ArrayList<>();

    if (input.published() != null) {
        predicates.add(cb.equal(
            root.get("published"),
            input.published()
        ));
    }

    if (input.minPrice() != null) {
        predicates.add(cb.greaterThanOrEqualTo(
            root.<BigDecimal>get("price"),
            input.minPrice()
        ));
    }

    if (input.authorId() != null) {
        predicates.add(cb.equal(
            root.get("author").get("id"),
            input.authorId()
        ));
    }

    return predicates;
}
```

Content query:

```java
CriteriaQuery<Book> dataQuery =
    cb.createQuery(Book.class);

Root<Book> dataRoot = dataQuery.from(Book.class);

dataQuery.select(dataRoot)
    .where(buildFilters(
        cb, dataRoot, input
    ).toArray(new Predicate[0]))
    .orderBy(cb.asc(dataRoot.get("id")));

List<Book> page = em.createQuery(dataQuery)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
```

Total count query:

```java
CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);

Root<Book> countRoot = countQuery.from(Book.class);

countQuery.select(cb.count(countRoot))
    .where(buildFilters(
        cb, countRoot, input
    ).toArray(new Predicate[0]));

Long total = em.createQuery(countQuery)
    .getSingleResult();
```

Most important point: **do not reuse `dataRoot` or Predicates attached to `dataQuery` in `countQuery`**. Each query has its own expression tree. Reuse the function describing the logic, not the nodes created for a different query.

When the data query has a collection join, the count query may need `countDistinct(countRoot)` or a strategy to avoid multiplying records. Do not blindly copy all joins/fetches from the data query to the count query.

## 26. Subqueries and the Role of Root in Nested Queries

The Criteria API supports subqueries—for example, finding Books that have at least one Review rated 4 or higher.

Suppose there is a `Review` entity:

```java
@Entity
public class Review {

    @Id
    private Long id;

    @ManyToOne
    private Book book;

    private int rating;

    protected Review() {}
}
```

Creating the subquery:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

Subquery<Long> sq = cq.subquery(Long.class);
Root<Review> review = sq.from(Review.class);

sq.select(cb.literal(1L))
  .where(
      cb.equal(review.get("book"), book),
      cb.greaterThanOrEqualTo(
          review.<Integer>get("rating"),
          4
      )
  );

cq.select(book)
  .where(cb.exists(sq));

List<Book> books = em.createQuery(cq).getResultList();
```

JPQL concept:

```sql
SELECT b
FROM Book b
WHERE EXISTS (
    SELECT 1
    FROM Review r
    WHERE r.book = b
      AND r.rating >= 4
)
```

Key points to remember:

- The outer query has Root `Book`.
- The subquery has its own Root `Review`.
- The condition `r.book = b` correlates the subquery with the outer entity.
- `cb.exists(sq)` creates a Predicate for the outer query.
- `CriteriaBuilder` creates expressions for both.
- The outer `CriteriaQuery` holds the final SELECT structure, while `Subquery` holds the nested SELECT structure.

A Root does not exist globally on its own. It is always bound to a position inside a query or subquery.

## 27. CriteriaQuery Differs from CriteriaUpdate/CriteriaDelete

`CriteriaBuilder` also creates:

```java
CriteriaUpdate<Book> update =
    cb.createCriteriaUpdate(Book.class);

CriteriaDelete<Book> delete =
    cb.createCriteriaDelete(Book.class);
```

These **are not `CriteriaQuery<T>`** because they describe bulk UPDATE/DELETE instead of SELECT.

### Bulk Update

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<Book> update =
    cb.createCriteriaUpdate(Book.class);

Root<Book> book = update.from(Book.class);

update.set("published", false)
      .where(cb.lessThan(
          book.<LocalDate>get("createdDate"),
          LocalDate.of(2020, 1, 1)
      ));

em.getTransaction().begin();

int affected = em.createQuery(update).executeUpdate();

em.getTransaction().commit();
```

### Bulk Delete

```java
CriteriaDelete<Book> delete =
    cb.createCriteriaDelete(Book.class);

Root<Book> book = delete.from(Book.class);

delete.where(cb.isFalse(book.get("published")));

em.getTransaction().begin();

int affected = em.createQuery(delete).executeUpdate();

em.getTransaction().commit();
```

**Important warning:** Criteria bulk UPDATE/DELETE carry bulk JPQL DML semantics. They are not the same as modifying individual managed entities with dirty checking:

- They can bypass state synchronization for managed entities currently in the persistence context.
- They do not automatically execute all entity lifecycle callbacks/cascades like per-entity operations.
- Versioning and optimistic locking are not applied automatically as with normal managed entity updates.
- They can leave the context holding stale state after the bulk operation.
- They require an appropriate transaction and must account for foreign key constraints.

Do not use `CriteriaDelete` for a use case that deletes an aggregate with cascade/orphanRemoval expecting it to behave like `em.remove(rootEntity)`.

This lesson focuses on the three components `CriteriaBuilder`, `CriteriaQuery`, and `Root` for SELECT; the bulk examples only serve to define role boundaries. In both SELECT and bulk DML, `Root` still represents the entity source, but the objects describing the operation are different.

## 28. Criteria API Does Not Change Entity Lifecycle Rules

When a query returns entities:

```java
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);
cq.select(book);

Book result = em.createQuery(cq)
    .setMaxResults(1)
    .getResultStream()
    .findFirst()
    .orElse(null);
```

If `result` is non-null, it can be a managed entity in the current persistence context. Using Criteria instead of JPQL does not change the rules for:

- Entity identity and first-level cache.
- Dirty checking.
- Lazy/eager fetch semantics per mapping and query.
- Flush mode.
- Transaction isolation and locking.
- Cascade and orphanRemoval.
- Managed/detached lifecycle.

If using `getResultStream()`, close the stream with `try-with-resources` because the provider may hold JDBC resources while iterating:

```java
Book result;

try (Stream<Book> rows = em.createQuery(cq)
        .setMaxResults(1)
        .getResultStream()) {

    result = rows.findFirst().orElse(null);
}
```

Criteria is only a way to describe queries. It does not automatically make the provider any more resource-safe or thread-safe than JPQL.

## 29. Join Fetch: Loading Related Entities Before Access

If a service needs `Book` and `Author` in the same read operation:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

book.fetch("author", JoinType.INNER);

cq.select(book);

List<Book> result = em.createQuery(cq).getResultList();
```

`root.fetch(...)` describes a **fetch join**, unlike an ordinary `root.join(...)`:

- `join(...)` is typically used to represent an association in conditions and projections.
- `fetch(...)` declares fetch semantics to load the association alongside the query using an appropriate strategy.

`Fetch<Book, Author>` should not be cast to `Join<Book, Author>` as a portable rule to both fetch and filter by attributes; some providers allow such casts/extensions, but you should not rely on it if the project requires standard JPA.

When you need to filter by `Author` while also loading `Author`, you can create a separate join for the Predicate and a separate fetch, then inspect the SQL generated by the provider. If the query produces duplicate joins or is suboptimal, consider an entity graph or adjust the query design.

### Collection Fetch and Pagination

Collection fetch joins can multiply SQL rows and complicate pagination. Do not call `setMaxResults(20)` on a query fetching a collection and assume the database processes exactly 20 root entities in the most efficient way.

An often clearer option: retrieve the page IDs first, then fetch the necessary Books/associations for those IDs in a second query.

## 30. CriteriaBuilder Is Not an SQL String Builder

A common misconception is treating the Criteria API merely as a way to concatenate SQL strings manually:

```java
String where = "b.title = '" + userInput + "'";
```

The Criteria API does not require building WHERE strings that way. Instead:

```java
ParameterExpression<String> title =
    cb.parameter(String.class, "title");

cq.where(cb.equal(root.get("title"), title));

TypedQuery<Book> query = em.createQuery(cq);
query.setParameter("title", userInput);
```

Components are mapped by the provider through the entity model metadata. This reduces syntax errors when combining conditions, makes code more reusable, and makes structure easier to determine.

However, do not mistake the Criteria API for automatic protection against all security flaws:

- Authorization conditions can be forgotten.
- Attribute paths can be taken from non-whitelisted input.
- `LIKE` patterns can be manipulated by users to broaden searches.
- Page sizes can be set excessively large.
- Dynamic queries can create Cartesian products and too many JOINs.
- The provider can generate complex SQL requiring proper DB indexes.

A syntactically valid query is not guaranteed to be correct in terms of authorization or performance.

## 31. CriteriaBuilder, CriteriaQuery, and Root in a Layered Application

A common structure:

```text
Controller / API
      │
      ▼
BookSearchRequest
      │
      ▼
Service (validation and authorization)
      │
      ▼
Repository / Query component
      │
      ├── CriteriaBuilder
      ├── CriteriaQuery<Book>
      ├── Root<Book>
      ├── Predicates / Joins
      └── em.createQuery(...)
      │
      ▼
Book DTOs / paged result
```

Query building usually lives in the repository/query component to:

- Avoid placing persistence logic directly in controllers.
- Centralize rules converting filter DTOs into Predicates.
- Reuse whitelisted sorting/projections.
- Easily unit test input conversion logic and integration test actual queries.
- Manage transactions and `EntityManager` at the proper boundaries.

### A Reusable Predicate Helper

```java
public final class BookPredicates {

    private BookPredicates() {}

    public static Predicate published(
            CriteriaBuilder cb,
            Root<Book> book) {

        return cb.isTrue(book.get("published"));
    }

    public static Predicate minPrice(
            CriteriaBuilder cb,
            Root<Book> book,
            BigDecimal value) {

        return cb.greaterThanOrEqualTo(
            book.<BigDecimal>get("price"),
            value
        );
    }
}
```

Usage:

```java
cq.where(cb.and(
    BookPredicates.published(cb, root),
    BookPredicates.minPrice(
        cb, root, new BigDecimal("120000")
    )
));
```

Always **pass the current CriteriaBuilder and Root** to the helper. Do not store a static `Root<Book>` or query-bound `Predicate` to reuse across different EntityManagers or queries.

## 32. Caution When Reusing and Modifying CriteriaQuery

`CriteriaQuery` is a mutable description during construction. For example:

```java
cq.where(cb.isTrue(root.get("published")));

TypedQuery<Book> first = em.createQuery(cq);

// Later modifying cq:
cq.where(cb.isFalse(root.get("published")));

TypedQuery<Book> second = em.createQuery(cq);
```

Do not write code that depends on `first` automatically changing with `cq` or `first` being completely unaffected across all implementations. Build a **separate CriteriaQuery** for independent use cases and treat each query definition as complete before creating the executable query.

Similarly, do not share a mutable `CriteriaQuery`/`Root`/`TypedQuery` across multiple threads. If queries must be generated per request, build a new structure for each invocation within the appropriate context.

Some providers have query plan caching mechanisms, but that does not mean the application should treat a mutable `CriteriaQuery` instance as a singleton.

## 33. Criteria API and Integration with Specification

In Spring Data JPA, `Specification<T>` builds on similar concepts:

```java
@FunctionalInterface
public interface Specification<T> {

    Predicate toPredicate(
        Root<T> root,
        CriteriaQuery<?> query,
        CriteriaBuilder criteriaBuilder
    );
}
```

This signature illustrates the concept of `Specification` in Spring Data JPA. It is a framework abstraction, **not a standard `Specification` interface from Jakarta Persistence**.

Usage example in Spring:

```java
Specification<Book> published = (root, query, cb) ->
    cb.isTrue(root.get("published"));

Specification<Book> minPrice = (root, query, cb) ->
    cb.greaterThanOrEqualTo(
        root.<BigDecimal>get("price"),
        new BigDecimal("100000")
    );

Specification<Book> combined =
    published.and(minPrice);
```

Here it is easy to see why the callback receives all three parameters:

- `root`: identifies the entity's attributes.
- `query`: allows adjusting the query structure when appropriate.
- `cb`: builds Predicates and expressions.

Although Specifications are very convenient, do not arbitrarily modify `query.orderBy(...)` or `query.fetch(...)` inside every small Specification if those components are reused for count queries or pagination; some operations are unsuitable when the repository builds a count query.

Understanding the three core Criteria components from plain JPA helps you use `Specification` more accurately.

## 34. Queries Are Still Governed by JPA Transactions and Flush Mode

A query built with Criteria:

```java
Book book = em.find(Book.class, 42L);
book.rename("Tên mới");

CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> root = cq.from(Book.class);

cq.select(root).where(
    cb.equal(root.get("title"), "Tên mới")
);

List<Book> result = em.createQuery(cq).getResultList();
```

Under `FlushModeType.AUTO` in a persistence context joined to a transaction, the provider must ensure that pending changes that could affect query results are reflected when processing the query. A common way to achieve this is flushing before the SELECT.

With `FlushModeType.COMMIT`, the visibility of pending changes to a query before commit does not carry the same guarantee as AUTO.

The Criteria API does not alter that nature. `CriteriaBuilder` does not determine transaction isolation; `Root` does not make a detached entity managed again; `CriteriaQuery` does not automatically synchronize Java state to the DB.

If a query triggers a unique constraint error before returning results, the cause may be write SQL flushed before the query, not a fault in the SELECT itself.

## 35. Testing Criteria Queries

Criteria methods form a structure-building API, but query logic still requires integration tests against an appropriate JPA provider and database.

JUnit example with a resource-local `EntityManager`:

```java
@Test
void findsPublishedBooksAboveMinimumPrice() {
    EntityManager em = emf.createEntityManager();

    try {
        CriteriaBuilder cb = em.getCriteriaBuilder();

        CriteriaQuery<Book> cq = cb.createQuery(Book.class);
        Root<Book> book = cq.from(Book.class);

        cq.select(book)
          .where(cb.and(
              cb.isTrue(book.get("published")),
              cb.greaterThanOrEqualTo(
                  book.<BigDecimal>get("price"),
                  new BigDecimal("150000")
              )
          ))
          .orderBy(cb.asc(book.get("id")));

        List<Book> books =
            em.createQuery(cq).getResultList();

        assertTrue(
            books.stream().allMatch(
                b -> b.isPublished()
                    && b.getPrice().compareTo(
                        new BigDecimal("150000")
                    ) >= 0
            )
        );
    } finally {
        em.close();
    }
}
```

The test above illustrates asserting conditions on the returned data. To avoid a "green test when the query returns empty", a complete integration test must seed a known fixture with at least one matching record and some non-matching records, then assert the exact expected IDs.

Cases that should be tested:

| Case | What to verify |
| --- | --- |
| Single condition | Predicate is applied properly |
| Multiple AND conditions | Conditions are not lost across `where` calls |
| OR nested in AND | Logical parentheses are correct |
| Empty filter | Does not accidentally return unauthorized data |
| LIKE containing `%` or `_` | Escaping/validation as required |
| Min/max price | Boundary equal to the limit value |
| Join Author | Does not mix in Books of other authors |
| Multiple Roots | Does not accidentally cause Cartesian product |
| DTO projection | Constructor and result types match |
| Count/page | Total count is accurate, no join multiplication |
| Sort | Deterministic order and field is whitelisted |
| NULL | Uses `isNull`/`isNotNull` with right semantics |
| Empty IN | Returns no results or no filter per policy |
| Bulk Update/Delete | Verify DB data and stale state after operation |
| Transaction/flush | Query works properly in appropriate context/transaction |

**A query built successfully with Criteria does not mean its business conditions are correct.**

## 36. Common Misconceptions

### Misconception 1: CriteriaBuilder Is a Query

False. `CriteriaBuilder` is the tool that creates expressions and query definitions; `CriteriaQuery` is the SELECT query structure.

### Misconception 2: Root Is a Loaded Entity

False. `Root<Book>` represents `Book` in FROM, not a Java `Book` returned by the query.

### Misconception 3: `get("title")` Returns the Title Value of a Book

False. It returns a Path/Expression representing the attribute in the query, not a String from a specific row.

### Misconception 4: Creating a CriteriaQuery Executes SQL

False. You must call `em.createQuery(cq)` and then execute via `getResultList()`, `getSingleResult()`, or the corresponding terminal API.

### Misconception 5: Calling `where(...)` Multiple Times Automatically Combines with AND

False. Each call setting the `where` restriction can replace the previous restriction. Combine Predicates with `cb.and` or a list/array and call `where` properly.

### Misconception 6: `CriteriaQuery<Book>` Requires `Root<Book>` Exclusively

No. Result type and data source are two separate concepts. `CriteriaQuery<Long>` can have `Root<Book>` to compute a count.

### Misconception 7: Always Add Another Root to Query Related Tables

Multiple Roots usually create independent sources / cross joins. If an association exists, use `root.join(...)` appropriately.

### Misconception 8: String-Based Paths Are Compile-Time Safe

No. `root.get("titel")` may only fail at runtime. Static metamodels catch attribute errors better.

### Misconception 9: Using `equal(path, null)` Instead of `isNull`

Not recommended. Use `cb.isNull(path)` to express SQL null semantics clearly.

### Misconception 10: `cb.construct(...)` Always Creates Managed Entities

No. Constructor projections usually create DTOs. Even if the constructor target has a structure similar to an entity, do not treat DTO results as managed entities.

### Misconception 11: Criteria API Prevents All Security Bugs

No. You still must enforce authorization, whitelist sort/filter fields, cap page sizes, and escape LIKE wildcards when appropriate.

### Misconception 12: Criteria Is Always Faster Than JPQL

No. The provider translates both into SQL based on mappings. Performance depends on actual SQL, indexes, joins, projections, and data volume.

### Misconception 13: CriteriaQuery Can Reuse Another Query's Root

No. Root/Path/Join are nodes belonging to a specific query tree. Use helpers that accept the current Root rather than keeping a global Root.

### Misconception 14: Criteria JOIN FETCH Always Works Well with Pagination

No. Collection fetches can multiply rows and complicate pagination. Proper query design is needed.

### Misconception 15: CriteriaDelete Is Equivalent to `em.remove(entity)`

No. Bulk delete has different semantics regarding cascades, callbacks, and the persistence context.

### Misconception 16: Criteria API Does Not Trigger Flushing Before Querying

False. It is still subject to flush mode and transaction semantics just like JPQL.

## 37. Practical Exercises

### Exercise 1: Identifying the Three Roles

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> book = cq.from(Book.class);

cq.where(cb.isTrue(book.get("published")));
```

**Question:** Which line creates the builder, which defines the SELECT query, and which creates the FROM source?

**Answer:** `getCriteriaBuilder` creates the builder; `createQuery(Book.class)` creates the `CriteriaQuery` returning `Book`; `cq.from(Book.class)` creates the `Root` representing `Book` in FROM.

### Exercise 2: Converting JPQL to Criteria

JPQL:

```sql
SELECT b FROM Book b
WHERE b.price < :maxPrice
ORDER BY b.title
```

One way to write it:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Book> cq = cb.createQuery(Book.class);
Root<Book> b = cq.from(Book.class);

ParameterExpression<BigDecimal> max =
    cb.parameter(BigDecimal.class, "maxPrice");

cq.select(b)
  .where(cb.lessThan(b.<BigDecimal>get("price"), max))
  .orderBy(cb.asc(b.get("title")));

List<Book> result = em.createQuery(cq)
    .setParameter("maxPrice", new BigDecimal("200000"))
    .getResultList();
```

### Exercise 3: Why Did the First Condition Disappear?

```java
cq.where(cb.isTrue(root.get("published")));
cq.where(cb.equal(root.get("author").get("id"), 10L));
```

**Question:** Why does the query only filter by author?

**Answer:** The second `where` call replaces the first restriction. Use `cb.and(...)` or a Predicate list and attach it once.

### Exercise 4: Root Differs from Result Type

```java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<Book> book = cq.from(Book.class);
cq.select(cb.count(book));
```

**Question:** Is this a generic mismatch?

**Answer:** No. Root is `Book`, while the SELECT clause returns `Long` from the count aggregate.

### Exercise 5: Dynamic Filter

Allow users to specify `minPrice` and `published`. If both are null, follow a policy that allows searching all.

**Hint:** Create a `List<Predicate>`, add conditions for each non-null field, then call `where(predicates.toArray(new Predicate[0]))`. Remember to add mandatory authorization conditions in a multi-tenant domain.

### Exercise 6: Joining by Author

**Requirement:** Find Books by an Author named "An".

```java
Join<Book, Author> author =
    root.join("author", JoinType.INNER);

cq.where(cb.equal(author.get("name"), "An"));
```

**Answer:** Join represents the association from Book to Author; Root Book remains the result source when `cq.select(root)` is used.

### Exercise 7: Handling an Empty IN

```java
List<Long> ids = List.of();
Predicate p = root.get("id").in(ids);
```

**Question:** If an empty list means no records are allowed, what should be done?

**Answer:** Use `cb.disjunction()` or return an empty result early by design. Do not rely on provider/database SQL `IN ()` behavior.

### Exercise 8: DTO Projection

**Requirement:** Read only the ID and title of Book.

**Suggested answer:** Use `CriteriaQuery<BookSummary>` and `cb.construct(BookSummary.class, root.get("id"), root.get("title"))`. No need to load the full Book when only two fields are required.

### Exercise 9: Count Query

**Question:** Why can't a Predicate created from `dataRoot` be reused on `countRoot`?

**Answer:** Predicates and Paths reference the original query tree. The count query needs its own Root; recreate the Predicate via a helper accepting the count query's root.

### Exercise 10: Finding Books with Good Reviews

**Requirement:** Find Books with at least one Review having rating >= 4.

**Hint:** Use a `Subquery<Long>` with `Root<Review>`, correlate `review.book = outerBook` and the rating predicate, then attach `cb.exists(subquery)` to the outer query.

### Exercise 11: Criteria UPDATE

**Question:** After a `CriteriaUpdate<Book>`, why might an already-loaded managed Book still hold old state?

**Answer:** Bulk DML modifies the DB directly and does not automatically synchronize all managed state in the persistence context. An appropriate transaction/context strategy is needed.

### Exercise 12: Dynamic Sorting

User sends `sortField = "price"`.

**Question:** Should `root.get(sortField)` be called with an arbitrary string from the HTTP request?

**Answer:** No. Whitelist allowed fields, limit page size, and control the query. Criteria does not automatically replace business authorization.

## 38. Checklist When Building a Criteria Query

Before considering a Criteria query complete, ask yourself:

1. **Was `CriteriaBuilder` obtained from the proper JPA API?**
2. **Does the `CriteriaQuery<T>` type match the expected Selection/DTO?**
3. **Was Root created from the current CriteriaQuery itself?**
4. **Do Paths access the right entity attributes?**
5. **Is a static metamodel needed to increase type safety?**
6. **Are AND/OR conditions grouped properly?**
7. **Is `where` accidentally called multiple times, dropping earlier conditions?**
8. **Are parameters bound with the right types?**
9. **Are `isNull`/`isNotNull` used for nulls where appropriate?**
10. **Are empty IN lists handled according to business rules?**
11. **Are LIKE wildcards and Unicode/locale handled as required?**
12. **Are tenant/authorization conditions enforced?**
13. **Are dynamic fields and sorts whitelisted?**
14. **Do Joins use association mappings instead of adding unnecessary Roots?**
15. **Is WHERE causing a LEFT JOIN to drop non-matching rows?**
16. **Is `distinct` needed due to collection joins?**
17. **Can projections avoid loading unnecessary entities?**
18. **Is ORDER BY deterministic for pagination?**
19. **Does the count query use its own Root and Predicates?**
20. **Is a collection fetch join being used with pagination in a problematic way?**
21. **Is CriteriaUpdate/Delete accidentally used instead of per-entity lifecycle operations?**
22. **Can the query trigger flushing of pending changes in the transaction?**
23. **Are CriteriaQuery/TypedQuery created and used in the appropriate thread/request scope?**
24. **Are there integration tests with both matching and non-matching data?**
25. **Have actual SQL, indexes, and round trips been checked for performance-critical queries?**

This checklist covers common risks when using the CriteriaBuilder–CriteriaQuery–Root trio in real repositories.

## Conclusion

**`CriteriaBuilder`, `CriteriaQuery`, and `Root` hold three distinct yet complementary roles in the JPA Criteria API.**

- **`CriteriaBuilder`** is the tool for building query definitions and components such as `Predicate`, `Expression`, comparisons, aggregates, ordering, and constructor projections.
- **`CriteriaQuery<T>`** represents the **SELECT query** structure and result type `T`, connecting SELECT with FROM, WHERE, ORDER BY, GROUP BY, HAVING, and DISTINCT.
- **`Root<X>`** represents the source entity `X` in **FROM**, serving as the starting point for `Path` attribute accesses and `Join` relationships.

The typical workflow is **obtain CriteriaBuilder → create CriteriaQuery → declare Root → build conditions/selection → assemble into query → create TypedQuery via EntityManager → bind parameters and execute**. The first three objects only describe the query; creating them does not immediately make the database execute SQL.

When a query has many optional filters, the Criteria API is especially useful because it allows assembling structured Predicates instead of concatenating JPQL strings. However, you must understand Root scoping per query, how `where` replaces prior restrictions, the difference between `Root<Book>` and `CriteriaQuery<Long>`, as well as the limits of static metamodels, projections, joins, and bulk DML.

Always ask yourself: **"What expression is the builder creating? What result type will the query return? Which entity in FROM does this Root represent, and are the conditions genuinely attached to the right query tree?"** If you can answer those four questions, you have grasped the most important foundation for building clear, safe, and extensible Criteria queries.
