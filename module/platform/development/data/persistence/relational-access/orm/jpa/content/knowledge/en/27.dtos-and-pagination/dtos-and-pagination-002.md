# Designing DTOs Without Persistence Context Management Rights

In JPA, an **entity** can be managed by an `EntityManager` through a **persistence context**. While an entity is in the managed state, the JPA provider tracks its persistent attributes, maintains an identity map, performs dirty checking, and can synchronize changes to the database on flush or commit.

In contrast, a **Data Transfer Object (DTO)** is an object used to transfer data between layers, between a service and an API client, or between processing units. A DTO **is not a managed JPA entity** and does not carry the right to be managed by the persistence context.

Example:

```java
public record BookCard(
    Long id,
    String title,
    String authorName,
    BigDecimal price
) {}
```

A `BookCard` holds values to display. Changing a book title by instantiating another `BookCard` does not cause JPA to emit `UPDATE books`. It is not managed merely because it has an `id` field matching a `Book` ID.

**The goal of DTO design** is not just "do not return entities from controllers," but also to:

1. Define a clear **data contract** independent of the ORM.
2. Carry only the values needed for the use case.
3. Prevent lazy proxies, persistent collections, or managed graphs from escaping the transaction.
4. Prevent consumers from assuming that modifying a DTO triggers dirty checking or flushing.
5. Avoid mistaking a DTO for a detached entity and calling `merge()` indiscriminately.
6. Paginate and run query projections efficiently without loading unnecessary object graphs.
7. Separate **data reading** operations from **update commands**.

The lesson **"Designing DTOs Without Persistence Context Management Rights"**, in the **DTOs and Pagination** chapter of the **Data Persistence Relational Access ORM JPA** module, clarifies this mechanism through sample entities, DTOs for list and detail views, JPQL/Criteria/native SQL projections, pagination, lazy loading, optimistic locking, update APIs, and integration tests.

The examples use Java 17+, Jakarta Persistence (`jakarta.persistence`), and occasionally Spring Data JPA where explicitly noted. DTOs do not have to be Java records; they can be immutable classes or classes with setters depending on framework requirements, as long as the ownership contract and persistence semantics remain clear.

---

## 1. What Does It Mean for a Persistence Context to Manage an Entity?

An `EntityManager` has a persistence context where the JPA provider manages entity instances bound to database identities.

```java
Book book = em.find(Book.class, 42L);

book.rename("Deep Dive JPA");

// If book is managed in a valid transaction,
// persistent changes can be dirty-checked and flushed.
em.flush();
```

Some characteristics of a managed entity:

- JPA maintains the mapping between entity type + ID and the Java instance inside the persistence context.
- JPA can track persistent changes by comparing snapshots or using bytecode enhancement.
- On flush, pending changes can translate into `INSERT`, `UPDATE`, or `DELETE`.
- Relationships such as `@ManyToOne`, `@OneToMany`, `@OneToOne`, and `@ManyToMany` have specific fetch, cascade, and lifecycle semantics.
- An entity may hold lazy proxies or persistent collections that require an active context.
- Entities with the same ID typically share the same managed representative within the same persistence context.
- After `clear()`, `detach()`, or `close()`, an entity is no longer managed, yet it remains an **entity instance**.

A DTO **is not registered in JPA's identity map** because it represents presentation/exchange data with no entity mapping to manage.

### Foundational Question

If:

```java
BookCard card = new BookCard(
    42L,
    "Deep Dive JPA",
    "Nguyen An",
    new BigDecimal("250000")
);
```

then `card.id() == 42L` does **not** mean JPA is managing `card` as Book #42. The ID value inside a DTO is data, not management authority or a handle to a row that automatically persists changes.

## 2. Distinguishing Managed Entities, Detached Entities, and DTOs

These three objects are often conflated because they share similar fields.

| Criterion | Managed Entity | Detached Entity | DTO |
| --- | --- | --- | --- |
| Has `@Entity` mapping? | Yes | Yes | Usually no |
| Currently in a persistence context? | Yes | No | No |
| Has JPA persistent identity? | Yes | Yes, based on entity type/ID | Only carries an ID value if designed to include one |
| Automatic dirty checking? | Yes, in a valid context/transaction | No | No |
| Can use `merge()` per entity semantics? | Yes, though usually unnecessary | Possible, requires care | Not an entity, so do not use |
| Has lazy associations/proxies? | Possible | May still hold uninitialized proxies | **Should not** |
| Suitable directly as a JSON response? | Usually no | Also usually not by default | Yes, when the API contract is clear |
| Can be passed across transaction boundaries? | Should not rely on context outside | Possible, but prone to stale/lazy errors | Designed specifically for this |
| Does modifying the object update the DB? | Possible via dirty checking/flush | No | No |

The crucial distinction: **a detached entity is still a JPA entity in type and mapping; a DTO is not**.

Example:

```java
Book managed = em.find(Book.class, id);
em.detach(managed);

managed.rename("Name on detached object");
```

`managed` is now detached, yet it still carries `@Entity` annotations and `Book` associations. If the application later calls `merge(managed)`, the provider may copy detached state into another managed entity.

Conversely:

```java
BookCard dto = new BookCard(
    id, "Name in DTO", "Author", price
);
```

`dto` is not an entity just because its data resembles `Book`. It is not managed by JPA and is not an object to pass to `em.merge(dto)`.

### Do Not Use a DTO as a "Renamed Detached Entity"

Do not design a DTO as a full entity graph copy and expect `merge()` to turn it into a managed entity. They are two distinct abstractions:

- Entity: persistence model and domain lifecycle.
- DTO: data contract for a use case/transport.

A DTO can intentionally omit fields, aggregate multiple entities, or rename fields to fit the API; this is a benefit, not a flaw.

## 3. Sample Entities: Book and Author

We use two entities:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "authors")
public class Author {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    protected Author() {}

    public Author(String name) { this.name = name; }

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "books")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean published;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "author_id", nullable = false)
    private Author author;

    protected Book() {}

    public Book(String title, BigDecimal price, Author author) {
        this.title = title;
        this.price = price;
        this.author = author;
        this.published = false;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getTitle() { return title; }
    public BigDecimal getPrice() { return price; }
    public boolean isPublished() { return published; }
    public Author getAuthor() { return author; }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
        title = newTitle.trim();
    }

    public void changePrice(BigDecimal value) {
        if (value == null || value.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        price = value;
    }
}
```

`Book` has a relationship to `Author`, and fields like `version` and `published` may be needed for specific use cases.

**Not every endpoint needs all of these fields.** An API listing 20 books typically needs only ID, title, authorName, and price; a detail page may additionally need `version` and `published` status.

Proper DTO design means selecting data according to requirements, rather than exposing the full entity by default.

## 4. List DTOs and Detail DTOs Should Differ

A DTO for lists:

```java
public record BookCard(
    Long id,
    String title,
    String authorName,
    BigDecimal price
) {}
```

A DTO for details:

```java
public record BookDetail(
    Long id,
    String title,
    BigDecimal price,
    boolean published,
    Long version,
    AuthorSummary author
) {}

public record AuthorSummary(
    Long id,
    String name
) {}
```

Why not use one large DTO everywhere?

- Lists need many items; every extra field increases bandwidth and CPU usage.
- Detail graphs may contain large or sensitive associations.
- Fetch plans for lists and details differ.
- API contracts need stability even when entity mappings change.
- Small DTOs are easy to optimize using SQL projections.

Diagram:

```text
Database
   │
   ├── SELECT id, title, price, author_name
   │       ▼
   │     BookCard (list endpoint)
   │
   └── SELECT detailed fields / bounded associations
           ▼
         BookDetail (detail endpoint)
```

**Do not let the size of the persistence graph dictate the size of the HTTP payload.** The use case and API contract must drive it.

## 5. Why Returning Entities Directly Tends to Leak Management Context

A hypothetical controller:

```java
@GetMapping("/books/{id}")
public Book findBook(@PathVariable Long id) {
    return bookService.findEntity(id);
}
```

Risks:

- The entity has an unloaded lazy association `author`.
- The JSON serializer may invoke getters and trigger SQL outside the service scope.
- If the context is closed, lazy initialization errors can occur.
- If the context remains open (Open Session in View), serialization can cause N+1 queries.
- JSON may accidentally include internal fields like `version`, audit metadata, or undisclosed relations.
- Bidirectional relationships can cause reference cycles.
- The API schema becomes tightly coupled to entity mappings.
- Consumers might mistakenly assume the response is a managed object.
- Refactoring the entity unintentionally alters the API.

A DTO establishes a clean boundary:

```java
@GetMapping("/books/{id}")
public BookDetail findBook(@PathVariable Long id) {
    return bookService.findDetail(id);
}
```

The service runs the query/projection and returns an object with no persistence links. After the transaction finishes, the client still has all the DTO data it needs.

### DTOs Are Not Automatic Security Tools

If a DTO contains a private email or internal cost, sensitive data can still be leaked. DTOs help **explicitly select fields**, but the application must still enforce authorization, tenant isolation, and security checks before returning data.

## 6. Signs That a DTO Is "Leaking" the Persistence Context

The following structures look like DTOs but still drag along the JPA graph:

```java
public record BadBookDto(
    Long id,
    String title,
    Author author
) {}
```

The `author` field is still an entity. If `author` is managed or a lazy proxy, the DTO holds a reference to a JPA object.

Another form:

```java
public class BadBookDto {

    private final Book book;

    public BadBookDto(Book book) {
        this.book = book;
    }

    public String getAuthorName() {
        return book.getAuthor().getName();
    }
}
```

This DTO is **not truly decoupled from the persistence context**, because the getter still accesses the entity when the caller reads it. Once the context closes, a lazy exception can occur.

Yet another form:

```java
public record BadBookListDto(
    Long id,
    List<Review> reviews
) {}
```

`Review` is an entity and `List<Review>` may be a persistent collection wrapper or contain managed/detached entities.

### Design Rules

A good DTO typically contains only:

- Primitives / boxed primitives.
- `String`.
- `BigDecimal`, `BigInteger`, and appropriate immutable value types.
- `LocalDate`, `Instant`, `OffsetDateTime` per the time contract.
- Enums if stable in the API, or intentional string values.
- Other nested DTOs, never entities.
- Collections of DTOs/value objects copied as needed.
- IDs and version tokens when required by the use case.

**Do not place `EntityManager`, `Query`, `PersistenceContext`, Hibernate proxies, `PersistentCollection`, or entities with lazy associations directly inside a DTO.**

## 7. JPQL Constructor Projection: Creating DTOs Directly from Queries

This is the classic way to return DTOs without hydrating full `Book` and `Author` entities.

```java
List<BookCard> cards = em.createQuery(
    "SELECT NEW com.example.dto.BookCard(" +
    "b.id, b.title, a.name, b.price) " +
    "FROM Book b JOIN b.author a " +
    "WHERE b.published = true " +
    "ORDER BY b.id",
    BookCard.class
).getResultList();
```

Requirements:

- `com.example.dto.BookCard` is the fully qualified class name; adjust to the actual package.
- The constructor has parameters compatible with the order and types of the selected expressions.
- The query returns one DTO per result row.
- DTOs are not managed by JPA just because they were instantiated by JPQL.
- If `Book` has associations causing row multiplication, design the join/projection to avoid returning duplicate DTOs.

### Why Is Constructor Projection Beneficial?

Compare:

```java
// Approach prone to N+1:
List<Book> books = em.createQuery(
    "SELECT b FROM Book b",
    Book.class
).getResultList();

List<BookCard> cards = books.stream()
    .map(book -> new BookCard(
        book.getId(),
        book.getTitle(),
        book.getAuthor().getName(),
        book.getPrice()
    ))
    .toList();
```

The mapping loop accesses `Author`. If not fetched, it can trigger N+1 queries.

Projection:

```java
SELECT NEW ...BookCard(b.id, b.title, a.name, b.price)
FROM Book b JOIN b.author a
```

pulls the exact columns needed into the query, generally avoiding subsequent lazy-loading of each `Author`. It also avoids `Book` managed identity/snapshots per row when only scalar fields are selected.

### Can Records Be Used?

A Java record has a canonical constructor; when the constructor parameters match the result expressions and the provider supports calling it appropriately, it can be used as a JPQL constructor projection. Test this with your actual JPA provider/version.

A record is often a good fit because the output data is fixed and needs no setters. However, a record's immutability **does not automatically make nested objects immutable**, especially `List`, `Map`, or mutable date classes.

## 8. DTOs Created via Mappers Are Still Valid

Not every DTO needs to be created directly in JPQL.

Example:

```java
Book book = em.createQuery(
    "SELECT b FROM Book b " +
    "JOIN FETCH b.author " +
    "WHERE b.id = :id",
    Book.class
).setParameter("id", id)
 .getSingleResult();

BookDetail detail = new BookDetail(
    book.getId(),
    book.getTitle(),
    book.getPrice(),
    book.isPublished(),
    book.getVersion(),
    new AuthorSummary(
        book.getAuthor().getId(),
        book.getAuthor().getName()
    )
);
```

The DTO is constructed after the entity is loaded, yet it contains only values and a nested DTO. Once the `EntityManager` closes, `detail` remains an independent DTO.

This approach fits when:

- Domain logic needs a managed entity before computing output data.
- Mapping multiple fields depends on business methods.
- An aggregate intentionally fetched needs to be reused.
- A query constructor expression would become overly complex.

**The decisive factor is not whether the DTO is instantiated in SQL or Java, but that the final DTO holds no reference to a JPA-managed graph and mapping causes no unexpected N+1 queries.**

### Mapping Before Closing the Context

If a mapper invokes lazy associations, it must execute inside a valid transaction/context with a suitable fetch plan:

```java
BookDetail detail;

try {
    Book book = em.find(Book.class, id);
    detail = mapToDetail(book); // Inside context.
} finally {
    em.close();
}

return detail; // No further lazy loading needed.
```

Do not create a DTO with lazy methods that consumers call only after the context is closed.

## 9. DTOs Have No Dirty Checking: Verification Example

Suppose:

```java
BookCard card = em.createQuery(
    "SELECT NEW com.example.dto.BookCard(" +
    "b.id, b.title, a.name, b.price) " +
    "FROM Book b JOIN b.author a " +
    "WHERE b.id = :id",
    BookCard.class
).setParameter("id", 42L)
 .getSingleResult();
```

Now create another DTO:

```java
BookCard modified = new BookCard(
    card.id(),
    "New UI Title",
    card.authorName(),
    card.price()
);
```

Even with an active transaction, JPA does not automatically run:

```sql
UPDATE books SET title = 'New UI Title' WHERE id = 42;
```

because `BookCard` is not a managed entity.

Similarly, if using a mutable class:

```java
public class BookEditView {
    private Long id;
    private String title;

    public void setTitle(String value) { title = value; }
}
```

then:

```java
view.setTitle("New Title");
em.flush();
```

does not issue an `UPDATE` just because `view` has an ID matching a `Book`. JPA only dirty-checks persistent entity state managed by the context; it does not scan every Java object on the heap.

### Can a DTO Be Passed to `persist()` or `merge()`?

Not in the way entities are. The `persist`/`merge` APIs accept entity instances per JPA semantics. Passing an unmapped DTO can throw `IllegalArgumentException` or a corresponding provider error.

An update command must be **applied to a managed entity** using business logic, not by passing the raw DTO into `em.merge()`.

## 10. Distinguishing Response DTOs and Command DTOs

Sometimes the same data type is used for both reading and writing, leading to ownership confusion:

```java
public record BookDto(
    Long id,
    String title,
    BigDecimal price
) {}
```

If returned by `GET` and accepted in `PUT`, difficult questions arise:

- Is the client allowed to edit the ID?
- Is the version checked?
- Is the client authorized to change price or only title?
- Does an omitted field mean "keep as-is" or "clear"?
- Is every field in the response writable?
- Does the entity have domain invariants to enforce?

Usually it is better to separate them:

```java
public record BookDetail(
    Long id,
    String title,
    BigDecimal price,
    boolean published,
    Long version
) {}

public record ChangeBookTitleCommand(
    String newTitle,
    Long expectedVersion
) {}
```

These are two distinct contracts:

- **Response DTO:** data read for presentation.
- **Command DTO:** update intent containing only permitted fields.

There is no need to copy the entire entity into the command. The ID typically sits in the route/command identity, while mutable fields are explicitly validated.

## 11. Safe Updates Using Commands and Managed Entities

A resource-local JPA service:

```java
public void renameBook(
        EntityManagerFactory emf,
        Long bookId,
        ChangeBookTitleCommand command) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Book book = em.find(Book.class, bookId);

        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }

        if (!Objects.equals(
                book.getVersion(), command.expectedVersion())) {
            throw new OptimisticLockException(
                "Book version changed"
            );
        }

        book.rename(command.newTitle());

        em.getTransaction().commit();
    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            try {
                em.getTransaction().rollback();
            } catch (RuntimeException rollbackFailure) {
                ex.addSuppressed(rollbackFailure);
            }
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

Flow:

1. Accept a pure-data command.
2. Open a transaction/context.
3. Load the **managed `Book`** by ID.
4. Check business version if the client sent a version.
5. Call the `rename` domain method with validation.
6. Let JPA dirty checking/`@Version` handle persistence within the transaction.
7. Do not call `merge()` on the DTO.
8. Close the context after the transaction.

### A DTO's Version Does Not Automatically Enable Optimistic Locking

`BookDetail.version()` is **a value**. When the client sends the version back, the application must use it to check or perform a conditional update.

`@Version` on the entity enables JPA to detect concurrent modifications when the provider performs a managed update. However, a version stored inside a DTO does not carry persistence context management rights on its own.

### Why Must Version Still Be Checked at Commit Time?

Two transactions can read the same version. Comparing versions in Java is an early check, but **it does not replace** database-level optimistic locking performed by JPA `@Version` or atomic conditional SQL. Another transaction can commit after our check and before the current transaction flushes.

Therefore, you must still handle `OptimisticLockException` or the corresponding error at flush/commit.

## 12. Avoiding Overposting / Mass Assignment

An anti-pattern:

```java
public void update(BookUpdateDto input) {
    Book book = em.find(Book.class, input.id());

    book.setTitle(input.title());
    book.setPrice(input.price());
    book.setPublished(input.published());
    book.setOwnerId(input.ownerId());
}
```

If an endpoint is only supposed to change the title while the DTO also includes `price`/`published`/`ownerId`, the application can easily let clients alter unauthorized data.

Split commands by use case:

```java
public record RenameBookCommand(String title) {}
public record ChangePriceCommand(BigDecimal newPrice) {}
public record PublishBookCommand() {}
```

Each command goes through service methods enforcing specific permissions and invariants.

**An unmanaged DTO is a convenient boundary for controlling update intent**, but it is only safe if you do not blindly copy every field into a managed entity.

## 13. Nested DTOs: Copy Values, Do Not Copy Entity References

Wrong:

```java
public record OrderDto(
    Long id,
    Customer customer,
    List<OrderLine> lines
) {}
```

`Customer` and `OrderLine` may be entities, and `lines` may be a persistent collection. The DTO remains tied to the persistence lifecycle and can trigger lazy loading during serialization.

Better:

```java
public record CustomerSummary(
    Long id,
    String displayName
) {}

public record OrderLineDto(
    Long id,
    String productName,
    int quantity
) {}

public record OrderDetail(
    Long id,
    CustomerSummary customer,
    List<OrderLineDto> lines
) {
    public OrderDetail {
        lines = List.copyOf(lines);
    }
}
```

A constructor mapper:

```java
OrderDetail detail = new OrderDetail(
    order.getId(),
    new CustomerSummary(
        order.getCustomer().getId(),
        order.getCustomer().getDisplayName()
    ),
    order.getLines().stream()
        .map(line -> new OrderLineDto(
            line.getId(),
            line.getProduct().getName(),
            line.getQuantity()
        ))
        .toList()
);
```

This mapping **must execute within a scope having an appropriate fetch plan**, because `order.getLines()` and `line.getProduct()` can emit SQL/N+1 queries. The final DTO carries no entities, yet the process of building the DTO can still be query-heavy if written carelessly.

### Deep Immutability

`List.copyOf(lines)` prevents structural modification of the list stored in the record, but does not make mutable elements immutable. In this example, `OrderLineDto` is a record holding value types, so it is relatively safe. If a nested DTO is a mutable class or holds `Date` or `byte[]`, appropriate defensive copying is required.

## 14. DTOs and Pagination: Fetch Only the Needed Page

A list endpoint typically returns:

```java
public record PageDto<T>(
    List<T> items,
    long totalElements,
    int page,
    int size
) {
    public PageDto {
        items = List.copyOf(items);
    }
}
```

Page query via JPQL projection:

```java
public PageDto<BookCard> findBookCards(
        EntityManager em,
        int page,
        int size) {

    if (page < 0 || size < 1 || size > 100) {
        throw new IllegalArgumentException("Invalid pagination");
    }

    int offset = Math.multiplyExact(page, size);

    List<BookCard> cards = em.createQuery(
        "SELECT NEW com.example.dto.BookCard(" +
        "b.id, b.title, a.name, b.price) " +
        "FROM Book b JOIN b.author a " +
        "ORDER BY b.id",
        BookCard.class
    ).setFirstResult(offset)
     .setMaxResults(size)
     .getResultList();

    Long total = em.createQuery(
        "SELECT COUNT(b) FROM Book b",
        Long.class
    ).getSingleResult();

    return new PageDto<>(
        cards,
        total,
        page,
        size
    );
}
```

This is a basic example. If the page query has a `WHERE` filter, the count query **must apply the same logical conditions** so the total reflects the paginated dataset.

### Why Limit Size?

If a client sends `size = 1_000_000`, the query can load massive amounts of data into RAM, even with DTOs. The API needs to cap page size per use case.

### Stable Ordering

`ORDER BY b.id` ensures an explicit key order in the example. When sorting by `title`, add an ID tiebreaker to avoid unstable order when titles match:

```sql
ORDER BY b.title ASC, b.id ASC
```

And if data changes between page requests, offset pagination still risks duplicating or skipping rows; keyset pagination or a consistency policy is required if the business demands it.

## 15. DTOs Help Avoid the Collection Fetch + Pagination Problem

Suppose a `Book` has 100 `Reviews`. If querying:

```java
SELECT b FROM Book b LEFT JOIN FETCH b.reviews
```

and setting `setMaxResults(20)`, collection fetch join can multiply SQL rows and make root `Book` pagination hard to optimize.

If the list only needs:

```text
Book ID + title + reviewCount
```

use an aggregate DTO projection:

```java
public record BookReviewCard(
    Long id,
    String title,
    Long reviewCount
) {}
```

```java
List<BookReviewCard> cards = em.createQuery(
    "SELECT NEW com.example.dto.BookReviewCard(" +
    "b.id, b.title, COUNT(r)) " +
    "FROM Book b LEFT JOIN b.reviews r " +
    "GROUP BY b.id, b.title " +
    "ORDER BY b.id",
    BookReviewCard.class
).setFirstResult(offset)
 .setMaxResults(size)
 .getResultList();
```

The query only needs the aggregate result per `Book`, without loading all `Reviews`.

Verify the SQL on the actual DB/provider, especially grouping, pagination, and large datasets. When there are multiple collection associations or complex permission filters, two queries or subqueries may be needed to avoid duplicate/count distortion.

**You do not have to turn every relation graph into nested DTOs when the UI only needs aggregate numbers.**

## 16. When DTOs Have Nested Collections: Two-Stage Pagination

A list detail view may need each `Book` along with its top `Reviews`. Simple JPQL constructor projection does not automatically construct a `List<ReviewDto>` per `Book` from multiple SQL rows.

One strategy:

1. Query the page of `Book` IDs and scalar fields.
2. Query `Reviews` for all `Book` IDs in the page **in a single batch**.
3. Convert each `Review` to `ReviewDto`.
4. Group by `Book` ID.
5. Attach the lists to the `Book` DTOs preserving page order.
6. Return complete DTOs without holding JPA entities/collections.

Conceptual example:

```java
List<Long> bookIds = em.createQuery(
    "SELECT b.id FROM Book b ORDER BY b.id",
    Long.class
).setFirstResult(offset)
 .setMaxResults(size)
 .getResultList();

List<ReviewRow> reviewRows = bookIds.isEmpty()
    ? List.of()
    : em.createQuery(
        "SELECT NEW com.example.dto.ReviewRow(" +
        "r.book.id, r.id, r.rating) " +
        "FROM Review r WHERE r.book.id IN :ids",
        ReviewRow.class
    ).setParameter("ids", bookIds)
     .getResultList();
```

Record:

```java
public record ReviewRow(
    Long bookId,
    Long reviewId,
    int rating
) {}
```

Group:

```java
Map<Long, List<ReviewRow>> byBook = reviewRows.stream()
    .collect(Collectors.groupingBy(ReviewRow::bookId));
```

Build the nested DTO from the queried IDs and scalar/`BookCard` rows. In production code, explicitly specify review ordering, limit reviews per `Book` if applicable, and handle `Books` without `Reviews` using an empty list.

### Why Does This Avoid N+1?

Instead of issuing one query per `Book` to fetch `Reviews`, we execute **one query for the entire set of `Book` IDs on the page**. Round trips generally scale with the number of batches, not per `Book`.

### Limitations to Consider

- DBs have limits on `IN` clause elements or bind parameters.
- Large page sizes may require batch splitting.
- One `Book` with too many `Reviews` still produces large data.
- Queries across two steps can see different snapshots if another transaction commits updates.
- Ensuring the page represents a consistent snapshot may require dedicated transaction isolation/consistency.

DTOs help represent results, but they do not automatically guarantee transactional consistency.

## 17. DTOs with Criteria API

JPA Criteria API also supports constructor projections:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<BookCard> cq =
    cb.createQuery(BookCard.class);

Root<Book> book = cq.from(Book.class);
Join<Book, Author> author =
    book.join("author", JoinType.INNER);

cq.select(cb.construct(
    BookCard.class,
    book.get("id"),
    book.get("title"),
    author.get("name"),
    book.get("price")
));

cq.orderBy(cb.asc(book.get("id")));

List<BookCard> cards = em.createQuery(cq)
    .setFirstResult(offset)
    .setMaxResults(size)
    .getResultList();
```

Here:

- `CriteriaBuilder` creates the constructor expression.
- `CriteriaQuery<BookCard>` declares the result type.
- `Root<Book>` identifies the `Book` source.
- `Join<Book, Author>` retrieves `authorName`.
- `BookCard` receives values via its constructor and does not become a managed entity.

Typos in string-based attribute names like `"titel"` may only surface at runtime. The static metamodel can improve type safety, but does not alter the unmanaged nature of DTOs.

## 18. Native SQL and DTOs: Do Not Expose `Object[]` as an API Contract

With native SQL:

```java
List<?> rows = em.createNativeQuery(
    "SELECT b.id, b.title, a.name, b.price " +
    "FROM books b JOIN authors a ON a.id = b.author_id " +
    "ORDER BY b.id"
).setFirstResult(offset)
 .setMaxResults(size)
 .getResultList();
```

Each multi-column row is typically `Object[]`. Map it immediately in the repository:

```java
List<BookCard> cards = rows.stream()
    .map(raw -> {
        if (!(raw instanceof Object[] cols) || cols.length != 4) {
            throw new IllegalStateException("Unexpected native row");
        }

        Long id = toLongExact(cols[0]);
        String title = (String) cols[1];
        String authorName = (String) cols[2];
        BigDecimal price = toBigDecimal(cols[3]);

        return new BookCard(id, title, authorName, price);
    })
    .toList();
```

`toLongExact` and `toBigDecimal` are application-defined helpers; handle `Number`/`BigInteger`/`BigDecimal` types per driver without truncating monetary values. Do not always cast native `BIGINT` directly to `Long`, as JDBC/providers may return other `Number` types.

Another option is `@SqlResultSetMapping` with `@ConstructorResult` so the provider constructs the DTO via alias/constructor mapping. Either way, **the resulting DTO remains a value projection and is not dirty-checked by JPA**.

### Direct Native Mapping into Entities Differs from DTOs

`em.createNativeQuery(sql, Book.class)` can instantiate/return managed `Book` entities per mapping; this is **not a DTO projection**. Do not pass an entity as `resultClass` merely to avoid casting `Object[]` when your goal is to return small data without ORM lifecycle overhead.

## 19. Spring Data JPA Interface Projections: Distinguishing Framework Proxies from JPA Entities

Spring Data JPA offers interface projections such as:

```java
public interface BookCardView {
    Long getId();
    String getTitle();
    BigDecimal getPrice();
}
```

Repository:

```java
public interface BookRepository
        extends JpaRepository<Book, Long> {

    List<BookCardView> findByPublishedTrue();
}
```

This is a **Spring Data JPA feature**, not a `BookCardView` managed JPA entity. The framework may use proxy/projection objects to expose the data.

However:

- Closed interface projections can help limit selected fields depending on query and framework.
- Open projections using SpEL/expressions or nested projections can cause the framework to materialize more data, or even traverse associations.
- Do not assume every projection generates SQL selecting only the displayed columns.
- If a nested projection returns an entity reference or lazy object, the DTO contract still needs inspection.

**Distinguish Spring projection proxies from JPA entity lazy proxies.** A projection interface with getters does not mean it has become a managed entity.

When strict SQL control is required, class/record constructor projections are generally more transparent.

## 20. DTOs and Updates from Responses

A common mistake:

```java
BookDetail detail = service.findDetail(id);

BookDetail changed = new BookDetail(
    detail.id(),
    "Title edited in UI",
    detail.price(),
    detail.published(),
    detail.version(),
    detail.author()
);

// No automatic SQL UPDATE happens.
```

To save, the caller must send a command:

```java
ChangeBookTitleCommand command =
    new ChangeBookTitleCommand(
        changed.title(),
        changed.version()
    );

service.renameBook(id, command);
```

The service must:

- Verify permission to modify the `Book`.
- Verify the entity exists within the appropriate tenant/scope.
- Validate the title.
- Check optimistic version if required.
- Call the domain method on the managed `Book`.
- Commit the transaction.
- Return a new response DTO if required by the API.

**DTOs are input/output data, not remote controls for the persistence context.**

## 21. Should a DTO Hold an Entity ID?

Yes, when the ID is a useful part of the contract:

```java
public record BookCard(Long id, String title) {}
```

However:

- The ID does not make the DTO managed.
- The ID does not prove the entity still exists; the record may have been deleted.
- The ID may belong to another tenant, requiring service-level authorization.
- The ID may be an internal key that should not be exposed in certain APIs; an external identifier can be used instead.
- A client sending an ID does not mean the client is authorized to edit/delete that row.
- The version token may already be stale.

Distinguish **data identification** from **access and modification permissions**.

Do not use a DTO ID to bypass domain validation:

```java
em.createQuery(
    "UPDATE Book b SET b.price = :price WHERE b.id = :id"
).setParameter("price", input.price())
 .setParameter("id", input.id())
 .executeUpdate();
```

if the use case needs owner/tenant checks, optimistic locking, auditing, and domain invariants. Bulk updates have different semantics from managed entity updates and do not automatically invoke entity callbacks.

## 22. DTOs and Optimistic Locking on Client Updates

A client may read:

```json
{
  "id": 42,
  "title": "JPA Basics",
  "version": 3
}
```

Then two users edit concurrently:

```text
User A reads version 3 ── renames title ── commits version 4
User B reads version 3 ── renames title ── conflict
```

User B's DTO holding version 3 does not prevent overwrites on its own. The service must verify the version and rely on actual `@Version` or conditional updates to detect conflicts.

Example command:

```java
public record RenameBookCommand(
    String title,
    Long expectedVersion
) {}
```

The server loads the managed `Book`, compares versions per API contract, and commits. If a concurrent transaction executes between the check and flush, `@Version` provides the necessary protection.

If the application uses HTTP `ETag`/`If-Match`, the version can be encoded as a token rather than a JSON field; this is a different API design with the same goal of preventing lost updates.

## 23. DTOs Do Not Carry Lifecycle/Cascade Effects

A `PurchaseOrder` entity has `@OneToMany(cascade = ALL, orphanRemoval = true)` to `OrderLine`. If a DTO has:

```java
public record OrderDetail(
    Long id,
    List<OrderLineDto> lines
) {}
```

and a user removes a line from the DTO list, JPA **does not automatically run `orphanRemoval`**.

Only when the service translates the removal intent into an operation on the **managed association**:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

OrderLine line = findLineOwnedBy(order, lineId);

order.removeLine(line);
```

under an appropriate mapping and transaction can orphan removal be applied.

**All cascading, dirty checking, and orphan removal belong to the managed entity graph, not to a nested DTO graph.**

This ensures DTOs do not trigger unintended side effects when an API client merely edits a draft or screen filter.

## 24. DTOs Should Not Contain PersistentCollections

Anti-pattern:

```java
public record BadOrderDto(
    Long id,
    List<OrderLine> lines
) {}

return new BadOrderDto(order.getId(), order.getLines());
```

`order.getLines()` may be a wrapper managing a lazy collection, or a list holding managed/detached entities. After the context closes, callers may hit lazy-loading issues; while open, serialization may trigger extra queries.

Create a DTO list:

```java
List<OrderLineDto> lineDtos = order.getLines().stream()
    .map(line -> new OrderLineDto(
        line.getId(),
        line.getProduct().getName(),
        line.getQuantity()
    ))
    .toList();

return new OrderDetail(
    order.getId(),
    lineDtos
);
```

`List.copyOf(...)` in `OrderDetail`'s canonical constructor creates a list independent of the persistent collection.

Note: Reading `getProduct().getName()` can cause N+1 queries if the fetch plan is inadequate. DTO design and query/fetch plan design must go hand in hand.

## 25. DTOs and Transaction Lifecycles

A service typically has a boundary:

```text
HTTP request
     │
     ▼
Service transaction
     │
     ├── query entity / projection
     ├── map to DTO
     ├── close stream/query resources if any
     └── commit/rollback
     │
     ▼
Context-independent DTO
     │
     ▼
HTTP serializer → JSON
```

The goal is for the serializer to read only pre-populated data without initializing lazy associations.

### When Using Direct DTO Projection

```java
public BookCard findCard(EntityManager em, Long id) {
    return em.createQuery(
        "SELECT NEW com.example.dto.BookCard(" +
        "b.id, b.title, a.name, b.price) " +
        "FROM Book b JOIN b.author a " +
        "WHERE b.id = :id",
        BookCard.class
    ).setParameter("id", id)
     .getSingleResult();
}
```

The method returns a DTO with all scalar fields populated, holding no managed `Book`.

### When Using an Entity Mapper

Mapping must happen while the context is open:

```java
Book book = em.find(Book.class, id);

BookCard dto = mapToCard(book);

// After mapping finishes, the context can close.
```

If the mapper needs unloaded associations, choose a fetch plan or projection up front rather than extending the transaction just to avoid errors.

## 26. Spring @Transactional: Return DTOs Instead of Live Entity Graphs

Example:

```java
@Service
public class BookReadService {

    private final BookRepository repository;

    public BookReadService(BookRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public BookCard findCard(Long id) {
        return repository.findCardById(id)
            .orElseThrow(() ->
                new IllegalArgumentException("Book not found")
            );
    }
}
```

In this example, `repository.findCardById` is assumed to be a projection query method returning `Optional<BookCard>`. Spring's annotation is a framework feature, not standard JPA.

`readOnly = true` helps express read intent and enables provider-specific optimizations; it **does not guarantee every query automatically returns a DTO or that entities inside the transaction cannot be modified**.

What matters is that the service returns a self-contained DTO. Ending the transaction does not affect reading record fields afterward.

## 27. DTOs and Lazy Initialization Issues

Error case:

```java
Book book = em.find(Book.class, id);
em.close();

String author = book.getAuthor().getName();
```

This can fail when `author` is uninitialized. However, if the service constructs the DTO inside the transaction:

```java
BookCard card = new BookCard(
    book.getId(),
    book.getTitle(),
    book.getAuthor().getName(),
    book.getPrice()
);

em.close();

String authorName = card.authorName();
```

then `card.authorName()` simply reads a `String`, requiring no connection or session.

Distinguish:

- **Detached entity:** may still contain uninitialized lazy proxies.
- **DTO:** must hold data already materialized as values, carrying no proxies.

A DTO holding a field `Supplier<String> authorNameSupplier` whose lambda calls `book.getAuthor().getName()` also leaks the dependency, even though the field does not look like an entity. Avoid delayed callbacks holding references to a managed graph.

## 28. DTOs as Snapshots, Not Live Data

A DTO is usually a **snapshot at the time of the query/mapping**:

```java
BookCard card = service.findCard(42L);
```

If another transaction subsequently updates Book #42, `card.title()` does not automatically change. This is **desired** behavior: a DTO is not a live view synchronized with the database.

This has two consequences:

1. A DTO can become stale if held in a cache or on a client for a long time.
2. Updates based on a DTO must check concurrency/version if data may have changed.

### DTOs Do Not Use refresh

`em.refresh(card)` is invalid because `card` is not a managed entity. To get fresh data, execute the query/projection again:

```java
BookCard latest = service.findCard(42L);
```

This is also why DTOs fit layers that should not hold a persistence context: consumers know they are working with a point-in-time snapshot.

## 29. DTO Caches Differ from the ORM Second-Level Cache

If an application caches `BookCard`:

```java
Map<Long, BookCard> cache;
```

that is an **application-level DTO cache**, not automatically synchronized with the JPA second-level cache or dirty checking. When a `Book` changes, the application needs its own invalidation/TTL/event strategy.

Advantages of caching DTOs:

- Holds no managed entities, lazy proxies, or persistent collections.
- Easier serialization.
- Does not carry a transaction context outside the service.

Risks:

- DTOs can become stale.
- DTOs containing personal data may require expiry/deletion policies.
- DTO versions must be validated when used as update inputs.
- Cache keys must include tenant/authorization context if data is permission-dependent.

Do not confuse "unmanaged DTO" with "always fresh data." It simply lacks persistence lifecycle side effects.

## 30. DTOs and Multi-Tenant Authorization

A response:

```java
public record BookCard(
    Long id,
    String title,
    String authorName,
    BigDecimal price
) {}
```

may only be authorized for the tenant owning the `Book`. Because a DTO holds no JPA context, it also **does not automatically enforce tenant filters**.

The repository/service must apply the predicate:

```java
"SELECT NEW com.example.dto.BookCard(" +
"b.id, b.title, a.name, b.price) " +
"FROM Book b JOIN b.author a " +
"WHERE b.tenant.id = :tenantId " +
"ORDER BY b.id"
```

This example assumes `Book` has a `tenant` relationship. If the model uses a `tenantId` field instead of an association, adjust the query accordingly.

Important points:

- The tenant ID must come from a trusted security context; do not trust client input without verification.
- The pagination count query must include the same tenant filter.
- The API must not expose unauthorized fields simply because the entity/DTO includes them.
- Update commands must check ownership when loading the managed entity.

**DTO projections make returned fields explicit, but authorization must still protect lists, details, and write operations.**

## 31. DTOs, Time, and Currency

When building DTOs, choose explicit value types:

```java
public record BookPriceDto(
    Long id,
    BigDecimal amount,
    String currencyCode,
    Instant lastUpdatedAt
) {}
```

Reasons:

- `BigDecimal` handles exact decimal values better than `double` in many financial domains.
- `currencyCode` makes the unit explicit, avoiding mixing currencies.
- `Instant` represents an absolute point in time, suited for multi-timezone systems.
- Do not return `java.sql.Timestamp` or driver-specific objects directly when the API can use more stable types.
- Using records/immutable value objects makes DTOs less likely to be mutated unexpectedly.

However, native database queries may return `BigInteger`, `BigDecimal`, or `Timestamp` depending on the driver/provider. Map them cleanly to the contract in the repository before constructing the DTO.

If a DTO uses mutable `Date` or `byte[]`, use defensive copies to avoid inadvertently sharing mutable state.

## 32. Having Many Fields in a Read DTO Does Not Grant Write Access to All of Them

Consider:

```java
public record BookDetail(
    Long id,
    String title,
    BigDecimal price,
    boolean published,
    Long version,
    AuthorSummary author
) {}
```

The response includes `price` for viewing; that does not mean the client may send a request to change the price if their role forbids it.

Likewise, `AuthorSummary` includes ID/name; that does not mean the client may reassign the `Book`'s author or update the `Author` record.

Therefore, write services must maintain a **per-use-case field allowlist**, rather than copying every field present in a response DTO onto the entity.

Some applications use JSON Patch/merge patch; even when partial updates are needed, map the patch into a validated command and apply domain rules, rather than reflection-copying onto the entity.

## 33. Nulls and Absent Fields in Write DTOs

Example:

```java
public record UpdateBookRequest(
    String title,
    BigDecimal price
) {}
```

If `title == null`, there are two possible meanings:

- The client does not want to update `title`.
- The client wants to clear `title` (if the field is nullable).

This record cannot distinguish **absent field** from **present field = null** when JSON binding has no explicit convention.

Solutions depending on the API:

- Use specific commands like `RenameBookCommand` with required fields.
- Use wrapper types that represent presence explicitly.
- Follow `PATCH` semantics with tri-state support.
- Use `PUT` endpoints requiring the full valid state if appropriate for the business contract.

Do not blindly translate every `null` in a DTO into `entity.setField(null)`, as this can cause data loss.

A response DTO containing `null` due to a missing DB value is entirely different from a command intending to delete data.

## 34. Do Not Reuse DTOs from Failed Transactions as Committed State

When a transaction rolls back:

```java
Book book = em.find(Book.class, id);
book.rename("New Title");
em.getTransaction().rollback();
```

The `book` object may still hold the new title on the heap, even though the database reverted the change. If you build a DTO from that object after rollback:

```java
BookCard dto = mapToCard(book);
```

the DTO will contain **uncommitted** data.

DTOs are unmanaged, yet that **does not guarantee the source of their values was committed**. What matters is when you map and from what data source.

The reliable approach after a rollback is to close the failed context, re-read the data in a new context, and then construct the DTO.

If you need to preserve user-entered input after an error, retain the **command/form DTO**, rather than relying on an entity from a rolled-back transaction as committed state.

## 35. DTOs Do Not Automatically Solve N+1 in Mappers

Code:

```java
List<Book> books = em.createQuery(
    "SELECT b FROM Book b",
    Book.class
).getResultList();

List<BookCard> cards = books.stream()
    .map(book -> new BookCard(
        book.getId(),
        book.getTitle(),
        book.getAuthor().getName(),
        book.getPrice()
    ))
    .toList();
```

This can trigger N+1 queries if each `Author` is lazy-loaded individually. The resulting DTO is the right abstraction, but **the process of constructing the DTO is inefficient**.

Two approaches:

**Direct projection:**

```java
SELECT NEW ...BookCard(b.id, b.title, a.name, b.price)
FROM Book b JOIN b.author a
```

**Or an explicit fetch plan before mapping:**

```java
SELECT b FROM Book b JOIN FETCH b.author
```

Then map inside the transaction. Choose based on whether business logic requires a managed entity or only scalar values.

If the DTO contains a collection, avoid issuing one collection query per `Book`. Use aggregates, batch queries by IDs, or two-stage pagination.

## 36. DTOs and Performance: More Than Just Fewer Entities

A DTO projection can typically reduce:

- The number of fields transferred from the DB.
- The number of entity objects hydrated.
- Persistence context dirty-checking/snapshot overhead.
- Lazy association traversals.
- JSON payload returned to the client.

But it does not automatically guarantee:

- SQL always uses optimal indexes.
- Join queries always yield one row per `Book`.
- No N+1 queries in nested DTO queries.
- Stable pagination.
- Accurate cache invalidation.
- No leakage of sensitive data.

For example, a DTO projection with:

```java
SELECT NEW ...BookCard(...)
FROM Book b
JOIN b.author a
JOIN b.reviews r
```

can produce duplicate `Book` rows if a `Book` has multiple `Reviews`. When you need one DTO per `Book`, determine the right cardinality, aggregation, `DISTINCT`, or query strategy.

**DTOs constrain the graph; query shape determines actual cost.**

## 37. DTOs vs Java Maps and Object[]

You can use `Map<String, Object>` or `Object[]` as repository results:

```java
Object[] row = (Object[]) nativeQuery.getSingleResult();
```

However, passing them deep into services/controllers causes problems:

- The meaning of `row[2]` is unclear.
- Numeric types are easy to miscast.
- Column positions break easily when SQL changes.
- Nullability is not clearly expressed.
- API contract mismatches are hard to catch at compile time.

A DTO:

```java
public record BookCard(
    Long id,
    String title,
    String authorName,
    BigDecimal price
) {}
```

has stable field names and types. Mapping from native `Object[]` should happen inside the repository, along with column count, null, and type conversion checks.

Still, if a short internal query fetches `COUNT(*)`, returning `long` directly may suffice; there is no need to create a DTO for every scalar query.

## 38. Unit Testing That DTOs Are Independent of Entities

A pure Java test:

```java
@Test
void dtoIsJustValuesNotLiveEntity() {
    BookCard before = new BookCard(
        42L,
        "Old Title",
        "Author A",
        new BigDecimal("100000")
    );

    BookCard after = new BookCard(
        before.id(),
        "New Title",
        before.authorName(),
        before.price()
    );

    assertEquals("Old Title", before.title());
    assertEquals("New Title", after.title());
}
```

This test demonstrates record value semantics, **not that JPA emits no SQL**. To verify persistence isolation, write an integration test with an `EntityManager`.

## 39. Integration Test: Reading a DTO Without Creating a Managed Book

A conceptual example:

```java
@Test
void projectionReturnsDtoWithoutManagedBookGraph() {
    Long id = seededBookId;

    EntityManager em = emf.createEntityManager();

    try {
        BookCard dto = em.createQuery(
            "SELECT NEW com.example.dto.BookCard(" +
            "b.id, b.title, a.name, b.price) " +
            "FROM Book b JOIN b.author a " +
            "WHERE b.id = :id",
            BookCard.class
        ).setParameter("id", id)
         .getSingleResult();

        assertEquals(id, dto.id());

        // DTO is not an @Entity; do not call em.contains(dto).
        // Goal is to verify query returns DTO value fields,
        // not a managed Book.
    } finally {
        em.close();
    }
}
```

Note: `EntityManager.contains(Object)` requires an entity instance per contract and may throw `IllegalArgumentException` if given a non-entity DTO. Thus **do not use `assertFalse(em.contains(dto))` as a portable assertion**.

Instead, verify the query result type, ensure no entities/proxies/references are held, and test that modifying the DTO does not trigger a database update.

### Testing That Modifying a DTO Does Not Change the DB

```java
@Test
void changingDtoValueDoesNotUpdateBook() {
    Long id = seededBookId;

    String originalTitle = loadCommittedTitle(id);

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        BookCard dto = loadBookCard(em, id);

        BookCard changed = new BookCard(
            dto.id(),
            "Title only in DTO",
            dto.authorName(),
            dto.price()
        );

        assertEquals("Title only in DTO", changed.title());

        em.flush();
        em.getTransaction().commit();
    } finally {
        em.close();
    }

    String databaseTitle = loadCommittedTitle(id);

    assertEquals(originalTitle, databaseTitle);
}
```

`loadBookCard` and `loadCommittedTitle` are test-defined helpers. The DB verification helper should use a fresh persistence context and stable fixture to avoid interference from another transaction's changes.

This test verifies the core property: **creating a new DTO does not trigger dirty checking to update `Book`**.

## 40. Integration Test: DTO Remains Usable After Context Closes

```java
@Test
void dtoDoesNotNeedPersistenceContextAfterQuery() {
    EntityManager em = emf.createEntityManager();
    BookCard card;

    try {
        card = loadBookCard(em, seededBookId);
    } finally {
        em.close();
    }

    assertNotNull(card.id());
    assertNotNull(card.title());
    assertNotNull(card.authorName());
    assertNotNull(card.price());
}
```

This is a simple yet important test: the DTO already holds scalar values and requires no lazy loading after the context closes.

If the DTO held an `Author` entity instead of `String authorName`, this test might still pass when only reading `title`, but fail when accessing the nested lazy field. Therefore, a thorough DTO test should **read all nested DTO fields after closing the context** and ensure no entities/proxies reside inside.

## 41. Integration Test: Verifying Correct Page Subset and Total Count

For a list page, set up a fixture:

- 25 published `Books`.
- 10 unpublished `Books`.
- Multiple different `Authors`.
- Some `Books` sharing the same title to test the sort tiebreaker.

Query:

```java
List<BookCard> page = em.createQuery(
    "SELECT NEW com.example.dto.BookCard(" +
    "b.id, b.title, a.name, b.price) " +
    "FROM Book b JOIN b.author a " +
    "WHERE b.published = true " +
    "ORDER BY b.title ASC, b.id ASC",
    BookCard.class
).setFirstResult(10)
 .setMaxResults(10)
 .getResultList();
```

Count:

```java
Long total = em.createQuery(
    "SELECT COUNT(b) FROM Book b " +
    "WHERE b.published = true",
    Long.class
).getSingleResult();
```

The test should assert:

- The page has at most 10 items.
- IDs match the expected slice in order.
- `total` equals 25 in the isolated fixture.
- No unpublished `Books` appear.
- No duplicate items due to joins.
- DTO fields are accurate and usable after the transaction.
- Query count does not scale with the number of `Authors` when building the response.
- Filter and count queries share the same conditions.

Be cautious when using Spring `@DataJpaTest` with default rollback transactions: if testing post-commit state, manage separate transactions and persistence contexts rather than asserting solely on objects in the same context.

## 42. Testing to Prevent Entities/Proxies from Leaking into DTOs

Several formatting/verification guidelines:

1. Use reflection or schema review to verify DTO fields belong only to allowed types.
2. Ensure no direct fields of type `Book`, `Author`, or `Collection<Review>` if those are JPA entities.
3. Nested DTOs contain only DTOs/value types, no lazy suppliers/callbacks querying `EntityManager`.
4. DTO mapping completes inside the transaction.
5. After closing the context, serializing the DTO to JSON emits no SQL.
6. With larger datasets, verify no N+1 queries occur in the DTO mapper.
7. Verify field privacy and authorization.
8. Verify explicit version/ID conversion.

Avoid relying on Hibernate-specific proxy class names in a test meant to be provider-portable. If the project is tightly coupled to Hibernate, you may use Hibernate utilities to detect proxies, but mark that as a provider-specific integration test.

## 43. Common Mistakes

### Mistake 1: DTO Holds an Entity Reference

`record BookDto(Long id, Author author)` can still drag along a lazy proxy. Include only `AuthorSummary` or required scalar fields.

### Mistake 2: DTO Holds an Entity and Computes Fields When a Getter Is Called

If a DTO getter runs `book.getAuthor().getName()` after the transaction, it is not independent of the persistence context. Compute values during mapping.

### Mistake 3: Converting Entities to DTOs in the Controller After the Transaction Closes

Mapping may encounter lazy initialization errors. Map in the service/transaction or use direct projection.

### Mistake 4: Assuming a DTO with an ID Will Be Dirty-Checked

DTOs are unmanaged. Creating/editing a DTO emits no SQL `UPDATE`.

### Mistake 5: Passing a DTO to `em.merge()`

`merge` applies entity semantics and does not arbitrarily convert a DTO into an entity. Load the managed entity and apply the command.

### Mistake 6: Using a Detached Entity Instead of a DTO

Detached entities still carry mappings/proxies/graphs and can be stale. A DTO is a different abstraction.

### Mistake 7: Copying All Fields from a DTO onto an Entity

Prone to mass assignment, permission violations, or overwriting absent fields. Use use-case-specific commands.

### Mistake 8: DTO Holds a List of Entities or a Persistent Collection

When traversed by a serializer, it can still lazy-load or expose the entity graph. Copy into a list of DTO values.

### Mistake 9: Reading the Entire Graph When Only a Small List Is Needed

Use projection and pagination instead of fetching all associations.

### Mistake 10: DTO Mapper Causes N+1

Multiple DTOs where each `Book` lazy-loads `Author`/`Reviews` individually. Use an appropriate fetch plan, projection, or batching.

### Mistake 11: Fetching Pages via Collection Join Fetch and Slicing in Java

Risks row multiplication and high memory usage. Use page IDs or projections as appropriate.

### Mistake 12: Count Query Missing Filter/Tenant Scope

The list page displays right, yet `totalElements` is wrong or leaks info. Apply identical authorization predicates.

### Mistake 13: Record with Mutable List Lacking Defensive Copy

Records are only shallowly immutable; they do not make nested collections immutable. Use `List.copyOf` and immutable DTOs.

### Mistake 14: Client Sends an Old Version Without Server Validation

DTO version is only data. Enforce real optimistic locking in the service/DB.

### Mistake 15: Using a DTO Built from an Entity After Rollback as Committed State

An entity may retain mutated fields even after DB rollback. Re-read in a fresh context.

### Mistake 16: Native `Object[]` Sent Directly to HTTP

Hard to govern shape/types and prone to data leaks. Map inside the repository.

### Mistake 17: Treating a Spring Interface Projection as a JPA Entity

Projections may use framework proxies, yet lack JPA-managed entity semantics. Inspect query shape and avoid nested entity leakage.

### Mistake 18: Mistaking a DTO Cache for a JPA Cache

Application DTO caches need their own TTL, invalidation, and security rules.

### Mistake 19: Exposing Internal Fields Because the DTO Mirrors the Entity Model

DTOs must be designed around API contracts and permissions, not by copying all entity fields by default.

### Mistake 20: Not Checking DTO Query Performance

A DTO projection with multiple `JOIN`/`GROUP` clauses can still be expensive. Measure actual SQL, rows, and memory.

## 44. Practice Exercises

### Exercise 1: Distinguishing Entities and DTOs

```java
Book book = em.find(Book.class, 42L);
BookCard card = new BookCard(
    book.getId(),
    book.getTitle(),
    book.getAuthor().getName(),
    book.getPrice()
);
```

**Question:** Which object can JPA dirty-check?

**Answer:** `Book`, if managed within an appropriate persistence context/transaction. `BookCard` is a DTO and is not managed by JPA.

### Exercise 2: DTO with an ID

`BookCard(42L, "A", "...", ...)` is created via `new`.

**Question:** Can you call `em.merge(card)` to save the title?

**Answer:** No. `BookCard` is not an entity. Use a command and load the managed `Book` to update.

### Exercise 3: DTO Containing an Entity

`record BookDto(Long id, Author author)`.

**Question:** What is the risk?

**Answer:** `Author` is an entity that may hold a lazy proxy/state tied to the persistence context. Accessing/serializing it after the transaction risks lazy errors or accidental SQL queries. Use `AuthorSummary`.

### Exercise 4: Lazy-Loading After Transaction

A DTO getter contains `return book.getAuthor().getName()` and the service has already closed the `EntityManager`.

**Question:** Is the DTO truly independent?

**Answer:** No. It holds a `Book` reference and lazy computation. Resolve `authorName` to a `String` while mapping inside the context.

### Exercise 5: JPQL Projection

**Requirement:** Return ID, title, authorName, and price.

**Answer:** Use `SELECT NEW com.example.dto.BookCard(b.id,b.title,a.name,b.price) FROM Book b JOIN b.author a` with a matching constructor.

### Exercise 6: Editing a DTO

A user edits `BookCard` title in the UI and submits it back.

**Question:** Does an automatic SQL update happen?

**Answer:** No. The service must accept a command, check permissions/version, load the managed `Book`, and call the domain method.

### Exercise 7: Pagination

An API allows a page size of 100,000.

**Question:** What is the issue?

**Answer:** DTOs still have to be materialized/serialized, which can exhaust memory and overload the DB. Cap page size by policy.

### Exercise 8: Review Count

A `Book` has 1,000 `Reviews`; the list only needs the review count.

**Question:** Should you return a full `List<ReviewDto>`?

**Answer:** No need. Use an aggregate `COUNT(r)` query for `BookReviewCard` or batch aggregation.

### Exercise 9: Nested DTO

`OrderDetail` contains a `List<OrderLineDto>` built from a persistent collection.

**Question:** How do you prevent context leakage?

**Answer:** Convert each child entity into a pure-data DTO inside the transaction, copy the list, and do not retain `OrderLine` entities/proxies.

### Exercise 10: Version

Client has DTO version 3, while server `Book` is already at version 4.

**Question:** Does DTO version 3 automatically make JPA reject the update?

**Answer:** Not yet. The service must check version/optimistic locking via the entity or conditional SQL.

### Exercise 11: DTO and Rollback

A transaction changes `Book` title and then rolls back. Afterward, a mapper turns the old entity into a `BookDto`.

**Question:** Is the DTO guaranteed to reflect the DB?

**Answer:** No. The DTO only reflects the mapped source object; the old entity may retain rolled-back state. Re-read in a new context.

### Exercise 12: Native SQL Projection

A native `SELECT` returns `Object[]` with ID, title, and price.

**Question:** Should `Object[]` be exposed directly from the REST API?

**Answer:** Generally no in most applications. Map it to a DTO with field names, validate types/nulls/indices, and expose only allowed fields.

### Exercise 13: N+1 Optimization

A mapper loops over 100 `Books` and calls `book.getAuthor().getName()`.

**Question:** Has using a DTO already prevented N+1?

**Answer:** Not necessarily. Mapping may trigger 100 secondary `SELECT`s. Use a JPQL constructor projection or an appropriate fetch plan.

### Exercise 14: Data Security

The `Book` entity has `internalCost` and `publicPrice`; the API may only return `publicPrice`.

**Question:** What should the DTO contain?

**Answer:** Only allowed fields such as ID, title, and `publicPrice`. Repository/authorization checks enforce permissions; do not expose `internalCost` just for convenience when copying the entity.

### Exercise 15: Snapshot

A DTO has been cached for an hour while the `Book` changed.

**Question:** Does the DTO synchronize itself automatically?

**Answer:** No. You need cache invalidation, TTL, versioning, or re-querying per consistency requirements.

## 45. Checklist for Designing DTOs Without Persistence Contexts

Before placing a DTO across an API/service boundary, verify:

1. Is the DTO genuinely **unannotated with `@Entity`** and not treated as an entity?
2. Are DTO fields strictly value types, IDs, or valid nested DTOs?
3. Does it hold any entity, proxy, persistent collection, `EntityManager`, or `Query`?
4. Are there any getters/lambdas/suppliers holding entity references that lazy-load after the transaction?
5. Is the DTO fully constructed before the context closes?
6. For nested lists/maps, have collections been copied and mutability controlled?
7. Do response fields match the exact use case without leaking internal fields?
8. Are tenant/authorization filters enforced in queries/services?
9. Do DTO lists use `setFirstResult`/`setMaxResults` and cap page size?
10. Is `ORDER BY` deterministic for pagination?
11. Does the count query apply the same filters/authorization?
12. Does a collection join multiply rows and produce duplicate DTOs?
13. Can direct projection be used instead of loading a managed entity graph?
14. If mapping from entities, does the fetch plan avoid N+1 queries?
15. Can nested collections be batch-loaded by page IDs?
16. Does the DTO carry a version token when write operations need optimistic locking?
17. Does the write service load a managed entity and apply a command instead of calling `merge(dto)`?
18. Are validation and field update allowlists explicit?
19. Are DTOs created after a rollback based on committed state?
20. Does any DTO cache have its own refresh/invalidation policy?
21. Are native query `Object[]` rows type-converted and mapped in the repository?
22. Are there integration tests reading the DTO after the context closes?
23. Are there tests verifying that modifying a DTO does not update the database?
24. Are there tests for pagination, total count, and tenant isolation?
25. Is the DTO treated as a snapshot rather than live managed state?

## Conclusion

**A DTO does not carry persistence context management rights because it is a data contract, not a managed JPA entity.** A DTO can contain IDs, versions, and values derived from entities, but those fields do not make it subject to JPA dirty checking, flushing, cascading, or orphan removal. Modifying a DTO does not automatically update the database; nor is `merge()` a mechanism for arbitrarily turning DTOs into managed entities.

Good design requires **severing the persistence boundary**: read via JPQL/Criteria/native projections or map entities into complete DTOs inside a transaction; carry only scalars, value objects, and nested DTOs across service/API boundaries; and avoid holding entities, lazy proxies, or persistent collections. When fresh data is needed, re-query instead of refreshing a DTO. When updates are needed, accept a dedicated command, check permissions and optimistic version, load the managed entity, and apply domain methods.

For large lists, DTOs go hand in hand with **pagination, deterministic `ORDER BY`, properly filtered count queries, and anti-N+1 fetch plans**. DTOs help select the exact columns needed, yet they do not replace query optimization, transaction isolation, or authorization.

Ask yourself four questions when designing a response: **"Does the DTO hold values or entity references? Does it still need an `EntityManager` after being returned? Could modifying the DTO be mistaken for modifying the database? Does the query load only the data required for the current page?"** Answering those four questions clearly keeps the JPA persistence lifecycle separate from exchange data, reducing lazy-loading errors, stale state, and unintended updates.
