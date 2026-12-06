# Checking Relationships with EXISTS, MEMBER OF, and IS EMPTY

In JPQL (*Jakarta Persistence Query Language*), many business questions do not require loading full lists of related entities. They only ask **whether a link exists**, **whether an element belongs to a collection**, or **whether an entity's collection is empty**.

For example, in a library system:

- Which readers **currently have at least one unreturned loan**?
- Which readers **have marked book X as a favorite**?
- Which readers **have never had a loan**?
- Which readers **have no overdue loans**?
- Which readers **have loans, none of which are overdue**?

JPQL provides three key tools to express these questions: **`EXISTS`**, **`MEMBER OF`**, and **`IS EMPTY`**. All three inspect relationships, yet differ in condition type, where they apply, expressiveness, and data scope evaluated.

This lesson belongs to the **Advanced JPQL** chapter of the *Data Persistence Relational Access ORM JPA* topic. We will build a Reader–Loan–Book model, write real queries, explain equivalent SQL, compare against `JOIN`/`COUNT`/`SIZE`, handle `NOT`, `NULL`, and pagination, and apply relationship checks in Java SE and Spring Data JPA.

## 1. Three Expressions Solving Three Types of Questions

| JPQL Expression | Typical Question | Data Inspected |
|---|---|---|
| `EXISTS (subquery)` | Is there **at least one row** satisfying an arbitrary condition? | Subquery result |
| `NOT EXISTS (subquery)` | Are there **no rows** satisfying that condition? | Subquery result |
| `:book MEMBER OF r.favoriteBooks` | Does a specific book belong to the reader's collection? | One element and a collection-valued association |
| `:book NOT MEMBER OF r.favoriteBooks` | Does a specific book not belong to the collection? | One element and a collection |
| `r.loans IS EMPTY` | Does the loans collection contain zero elements? | Collection-valued path |
| `r.loans IS NOT EMPTY` | Does the loans collection contain at least one element? | Collection-valued path |

These expressions typically sit in `WHERE` or `HAVING`, like other boolean conditions.

```jpql
-- Has at least one unreturned loan.
SELECT r
FROM ReaderAccount r
WHERE EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r AND l.returned = false
)

-- Specific book belongs to favorites list.
SELECT r
FROM ReaderAccount r
WHERE :book MEMBER OF r.favoriteBooks

-- Has no loans at all.
SELECT r
FROM ReaderAccount r
WHERE r.loans IS EMPTY
```

Looking at these three queries, we can see:

1. `EXISTS` is strongest when the condition to check is **complex**, such as `returned = false` and `dueDate < :today`.
2. `MEMBER OF` is concise when checking whether **one specific element** is in a collection.
3. `IS EMPTY` is most direct when merely checking **whether a collection has any elements**, regardless of per-element conditions.

## 2. Example Model: Readers, Books, and Loans

We use four concepts:

- `ReaderAccount`: reader, with name and relationships.
- `Book`: book, existing independently of readers.
- `Loan`: a loan pointing to one reader and one book.
- `favoriteBooks` and `interests`: respectively an entity collection and a simple value collection.

```mermaid
erDiagram
    LIBRARY_READER ||--o{ LIBRARY_LOAN : "has loans"
    LIBRARY_BOOK ||--o{ LIBRARY_LOAN : "is borrowed"
    LIBRARY_READER ||--o{ READER_FAVORITE_BOOK : "likes"
    LIBRARY_BOOK ||--o{ READER_FAVORITE_BOOK : "is favorited"
    LIBRARY_READER ||--o{ READER_INTEREST : "interested in genre"
    LIBRARY_READER {
        bigint id PK
        varchar display_name
    }
    LIBRARY_BOOK {
        bigint id PK
        varchar isbn UK
        varchar title
    }
    LIBRARY_LOAN {
        bigint id PK
        bigint reader_id FK
        bigint book_id FK
        date due_date
        boolean returned
    }
    READER_FAVORITE_BOOK {
        bigint reader_id FK
        bigint book_id FK
    }
    READER_INTEREST {
        bigint reader_id FK
        varchar genre_code
    }
```

The collection types JPA supports here:

```java
// One-to-many relationship: collection of Loan entities.
@OneToMany(mappedBy = "reader")
private List<Loan> loans;

// Many-to-many relationship: collection of Book entities.
@ManyToMany
private Set<Book> favoriteBooks;

// Element collection: collection of String values.
@ElementCollection
private Set<String> interests;
```

All three collections can participate in certain JPQL checks; however, the **element type** dictates what values are permitted with `MEMBER OF`.

### Hypothetical Dataset

Queries in this lesson use the following illustrative data:

| Reader | Favorite Books | Loans | Interested Genres |
|---|---|---|---|
| **An** | *JPA Practical*, *Clean Code* | One unreturned overdue loan; one returned loan | `JAVA` |
| **Bình** | *JPA Practical* | No loans yet | `JAVA` |
| **Chi** | *Algorithms* | One unreturned, not-yet-overdue loan | `ALGORITHMS` |
| **Dung** | None | No loans yet | None |

So results do not depend on the run date, we fix the **reference date as 2026-11-15 (15/11/2026)**. A loan is considered overdue if `returned = false` and `dueDate < 2026-11-15`.

This example clarifies the difference between:

- **No loans**: Bình and Dung.
- **Has loans, none overdue**: Chi.
- **No overdue loans**, including never having borrowed: Bình, Chi, and Dung.
- **Has JPA Practical in favorites**: An and Bình.

## 3. EXISTS: Checking Existence of a Subquery Result

`EXISTS` takes a **subquery** and returns true if the subquery has at least one result row.

```jpql
SELECT r
FROM ReaderAccount r
WHERE EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r
)
```

Reading:

> Iterate each ReaderAccount `r`. Keep `r` when at least one `Loan l` exists with `l.reader = r`.

The result is readers with at least one loan: **An** and **Chi**.

### EXISTS Does Not Require Subquery Data to Appear in Output

Inside the subquery:

```jpql
SELECT l.id
```

we select a valid attribute so JPQL has a select expression. Yet `WHERE EXISTS (...)` **only cares whether the subquery has rows**, not using `l.id` values for display.

The SQL counterpart typically looks like:

```sql
SELECT r.*
FROM library_reader r
WHERE EXISTS (
    SELECT 1
    FROM library_loan l
    WHERE l.reader_id = r.id
);
```

This is SQL **illustrating meaning**, not an exact copy of SQL emitted by every JPA provider. Whether the optimizer converts `EXISTS` to a semi-join or how it uses indexes depends on the database.

### Why Is the Link Between l.reader and r Necessary?

The condition:

```jpql
l.reader = r
```

is the **correlation predicate** between the inner and outer queries. If omitted:

```jpql
SELECT r
FROM ReaderAccount r
WHERE EXISTS (
    SELECT l.id
    FROM Loan l
)
```

then the subquery is no longer tied to `r`. As long as **any Loan exists anywhere in the database**, all ReaderAccounts can be returned. That is a very easy logic error to overlook because query syntax remains valid.

## 4. EXISTS with Business Conditions

A major strength of `EXISTS` is checking **multiple attributes and conditions on the related entity itself**.

### 4.1. At Least One Unreturned Loan

```jpql
SELECT r
FROM ReaderAccount r
WHERE EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r
      AND l.returned = false
)
ORDER BY r.id ASC
```

Result: **An, Chi**.

Bình and Dung have no Loans; An's returned loan does not qualify, yet An has another unreturned loan and is still selected.

### 4.2. At Least One Overdue Loan

```jpql
SELECT r
FROM ReaderAccount r
WHERE EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r
      AND l.returned = false
      AND l.dueDate < :today
)
ORDER BY r.id ASC
```

`:today` is a `LocalDate` bound when invoking the query.

Result as of 2026-11-15: **An**.

Here `IS NOT EMPTY` is insufficient, because the question is not "any Loan exists?" but "does a Loan **meeting the overdue criteria** exist?". A correlated subquery expresses that exact criterion.

### 4.3. Checking Existence of a Specific Book

If `Book` has an `isbn` attribute, you can write:

```jpql
SELECT r
FROM ReaderAccount r
WHERE EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r
      AND l.book.isbn = :isbn
)
```

This asks "has the reader ever had a loan for a book with this ISBN?". It **differs** from "has the reader added that book to favoriteBooks?", because loans and favorites lists are **two separate relationships**.

## 5. NOT EXISTS: No Element Matches the Condition

Use `NOT EXISTS` when you want to negate **the existence of a matching row**.

Example: readers **without overdue loans**:

```jpql
SELECT r
FROM ReaderAccount r
WHERE NOT EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r
      AND l.returned = false
      AND l.dueDate < :today
)
ORDER BY r.id ASC
```

Result: **Bình, Chi, Dung**.

An important point: this query still returns **Bình and Dung even though they have no loans**. For someone with zero Loans, no overdue Loan exists, so `NOT EXISTS` holds true.

### What If the Requirement Is "Has Borrowed, but None Overdue"?

We must combine **two conditions**:

```jpql
SELECT r
FROM ReaderAccount r
WHERE EXISTS (
    SELECT anyLoan.id
    FROM Loan anyLoan
    WHERE anyLoan.reader = r
)
AND NOT EXISTS (
    SELECT overdue.id
    FROM Loan overdue
    WHERE overdue.reader = r
      AND overdue.returned = false
      AND overdue.dueDate < :today
)
ORDER BY r.id ASC
```

Result: **Chi**; An has at least one overdue loan and is excluded, while Bình and Dung are excluded because they have never borrowed.

This avoids a **vacuous truth** error: "no violating element exists" is always true when the initial set is empty, whereas business rules may also require the set to be non-empty.

### Distinguishing NOT EXISTS and NOT IN

`NOT EXISTS` negates the existence of **subquery results**. `NOT IN` compares a value against a value set; if the subquery contains `NULL`, SQL three-valued logic can yield unexpected results.

For example, a `NOT IN (SELECT l.reader.id ...)` query must consider nullability and value-set semantics. `NOT EXISTS` with clear correlation predicates is usually easier for expressing **no matching link exists** problems.

Do not conclude `NOT EXISTS` is always faster than `NOT IN` on every DB; inspect SQL and execution plans for real workloads.

## 6. MEMBER OF: Does a Specific Element Belong to a Collection?

`MEMBER OF` checks whether **the left-hand value is an element of the right-hand collection**.

Syntax:

```jpql
:element MEMBER OF entity.collectionProperty
```

Example where `ReaderAccount.favoriteBooks` is `Set<Book>`:

```jpql
SELECT r
FROM ReaderAccount r
WHERE :book MEMBER OF r.favoriteBooks
ORDER BY r.id ASC
```

If `:book` is the `Book` entity representing *JPA Practical*, the result is **An, Bình**.

In Java, bind a Book entity:

```java
Book book = em.getReference(Book.class, bookId);

List<ReaderAccount> fans = em.createQuery(
        """
        SELECT r
        FROM ReaderAccount r
        WHERE :book MEMBER OF r.favoriteBooks
        ORDER BY r.id ASC
        """,
        ReaderAccount.class
    )
    .setParameter("book", book)
    .getResultList();
```

### Important: Book Entity Differs from Book ID

Because `favoriteBooks` is `Set<Book>`, the tested element has type `Book`. Thus the following is **incorrectly typed**:

```java
// Wrong semantics: favoriteBooks holds Book, not Long.
query.setParameter("book", bookId);
```

If the API only has a `Long` ID, you can obtain a reference:

```java
Book bookRef = em.getReference(Book.class, bookId);
query.setParameter("book", bookRef);
```

Or use `JOIN`/`EXISTS` comparing `b.id = :bookId`, shown later.

`getReference` may not load the full Book immediately, yet **does not replace validating that the Book actually exists or that the caller has permission**. Errors related to non-existent IDs may surface when the proxy is accessed or on persistence operations, depending on the provider.

### MEMBER OF Does Not Mean Java Collection.contains()

JPQL:

```jpql
:book MEMBER OF r.favoriteBooks
```

is evaluated under JPA query/database semantics. It **does not require** the application to load the entire `r.favoriteBooks` and run `Set.contains` in the JVM.

Conversely:

```java
ReaderAccount r = em.find(ReaderAccount.class, readerId);
boolean favorite = r.getFavoriteBooks().contains(book);
```

can trigger lazy collection initialization depending on provider/mapping. When only checking relationships, using an explicit query makes data scope more predictable.

## 7. MEMBER OF for Simple-Value Collections

`MEMBER OF` is not limited to entity associations. It can check elements inside an `@ElementCollection`.

For example, `ReaderAccount` holds genre codes:

```java
@ElementCollection
@CollectionTable(
    name = "reader_interest",
    joinColumns = @JoinColumn(name = "reader_id")
)
@Column(name = "genre_code", nullable = false)
private Set<String> interests = new HashSet<>();
```

Query:

```jpql
SELECT r
FROM ReaderAccount r
WHERE :genre MEMBER OF r.interests
ORDER BY r.id ASC
```

Bind:

```java
List<ReaderAccount> javaReaders = em.createQuery(
        """
        SELECT r
        FROM ReaderAccount r
        WHERE :genre MEMBER OF r.interests
        ORDER BY r.id ASC
        """,
        ReaderAccount.class
    )
    .setParameter("genre", "JAVA")
    .getResultList();
```

Result on sample data: **An, Bình**.

Here `:genre` must be a `String` value, because `interests` contains `String`, not a `Genre` entity.

### Note on Strings and Normalization

If genre codes might be stored as `"java"`, `"JAVA"`, or `"Java"`, membership results depend on stored values and DB comparison rules. When business rules require case-insensitive genre codes, **normalize codes before storing and before binding**, e.g. uppercasing consistently.

Do not rely on an unclear collation mechanism assuming `"java"` and `"JAVA"` are always equal across every database.

## 8. NOT MEMBER OF: Negating Membership

Syntax:

```jpql
SELECT r
FROM ReaderAccount r
WHERE :book NOT MEMBER OF r.favoriteBooks
ORDER BY r.id ASC
```

If `:book` is *JPA Practical*, the result is **Chi, Dung**.

- Chi has another favorite (*Algorithms*) but not *JPA Practical*.
- Dung has no favorites, so that book is not a member of the collection either.

This negates membership of **a specific element**, not an empty-collection condition.

Compare:

```jpql
-- Reader does not favorite JPA Practical.
WHERE :book NOT MEMBER OF r.favoriteBooks

-- Reader has no favorite books at all.
WHERE r.favoriteBooks IS EMPTY
```

The two queries differ: Chi satisfies the first query but not the second because Chi has *Algorithms* in favorites.

### Type Mismatch Is a Query Design Error

Do not use:

```jpql
-- Type error: r.favoriteBooks holds Book, not String title.
WHERE :bookTitle MEMBER OF r.favoriteBooks
```

If asking about an element's attribute, use `EXISTS` or `JOIN` with `b.title = :bookTitle`, rather than comparing a String against an entity collection.

## 9. IS EMPTY: Collection Contains Zero Elements

`IS EMPTY` checks the **emptiness of a collection-valued path**.

```jpql
SELECT r
FROM ReaderAccount r
WHERE r.loans IS EMPTY
ORDER BY r.id ASC
```

Result: **Bình, Dung**.

This query does not require `Loan` to satisfy due-date or return-status conditions: as soon as any Loan exists, the collection is no longer empty.

Checking favorites collection:

```jpql
SELECT r
FROM ReaderAccount r
WHERE r.favoriteBooks IS EMPTY
ORDER BY r.id ASC
```

Result: **Dung**.

Checking interests collection:

```jpql
SELECT r
FROM ReaderAccount r
WHERE r.interests IS EMPTY
ORDER BY r.id ASC
```

Result is also **Dung**.

### IS EMPTY Is Not IS NULL

This is an important confusion:

```jpql
r.loans IS EMPTY
```

checks that **the collection has no linked elements**.

Whereas:

```jpql
r.loans IS NULL
```

is not the way to check an empty collection relationship in JPQL. `IS NULL` is suited to **single-valued paths**, such as `l.book IS NULL` if mapping allows it, or `p.reviewedAt IS NULL` for a nullable field.

In Java, a collection may be initialized as `new ArrayList<>()`; when JPA manages the collection, the runtime object may be a lazy wrapper. Whether the Java collection object is `null` **is not** the semantics `IS EMPTY` checks in the database.

## 10. IS NOT EMPTY: At Least One Element Exists

Use `IS NOT EMPTY` when you only need to know whether a collection has elements:

```jpql
SELECT r
FROM ReaderAccount r
WHERE r.loans IS NOT EMPTY
ORDER BY r.id ASC
```

Result: **An, Chi**.

Similarly:

```jpql
SELECT r
FROM ReaderAccount r
WHERE r.favoriteBooks IS NOT EMPTY
ORDER BY r.id ASC
```

Result: **An, Bình, Chi**.

### IS NOT EMPTY Compared to EXISTS

The following two queries share the same intent on the example model:

```jpql
SELECT r
FROM ReaderAccount r
WHERE r.loans IS NOT EMPTY
```

```jpql
SELECT r
FROM ReaderAccount r
WHERE EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r
)
```

`IS NOT EMPTY` is easier to read when only asking **whether any element exists**. `EXISTS` is more flexible when additional `Loan` conditions must be added.

Do not infer that the two queries produce **the exact same SQL string or plan** on every provider/DB. Inspect query plans on high-load data paths.

## 11. How Do EXISTS, MEMBER OF, and IS EMPTY Compare?

| Requirement | Preferred Expression | Example |
|---|---|---|
| Has any Loan | `IS NOT EMPTY` or `EXISTS` | `r.loans IS NOT EMPTY` |
| Has no Loans | `IS EMPTY` | `r.loans IS EMPTY` |
| Has overdue Loan | Conditional `EXISTS` | `EXISTS (SELECT l.id FROM Loan l WHERE l.reader=r AND l.dueDate < :today AND l.returned=false)` |
| Has no overdue Loan | `NOT EXISTS` | Negated subquery filtering overdue |
| Book X in favorites | `MEMBER OF` | `:book MEMBER OF r.favoriteBooks` |
| Book X not in favorites | `NOT MEMBER OF` | `:book NOT MEMBER OF r.favoriteBooks` |
| String code X in interests | `MEMBER OF` | `:genre MEMBER OF r.interests` |
| Has no interests at all | `IS EMPTY` | `r.interests IS EMPTY` |
| Has Loan of Book by ISBN | `EXISTS` or `JOIN` | Condition `l.book.isbn = :isbn` |

Commonality: all three can check relationships **right inside the query**, without forcing the entire object graph into the application.

Differences: `MEMBER OF` requires **a specific element and collection path**, `IS EMPTY` checks **emptiness**, and `EXISTS` checks **the result of an arbitrary subquery**.

## 12. Complete Entity Example: Book

Java SE example using Java 17+, Jakarta Persistence 3.1, Hibernate ORM, and H2.

File `src/main/java/demo/Book.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.Objects;

@Entity
@Table(name = "library_book")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "isbn", nullable = false, unique = true, length = 32)
    private String isbn;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    protected Book() {
        // JPA constructor.
    }

    public Book(String isbn, String title) {
        this.isbn = Objects.requireNonNull(isbn, "isbn");
        this.title = Objects.requireNonNull(title, "title");
        if (isbn.isBlank() || title.isBlank()) {
            throw new IllegalArgumentException("isbn/title is blank");
        }
    }

    public Long getId() {
        return id;
    }

    public String getIsbn() {
        return isbn;
    }

    public String getTitle() {
        return title;
    }
}
```

Book is an independent entity. One book can be favorited by many Readers and appear in many Loans. Therefore, do not enable `CascadeType.REMOVE` on `favoriteBooks` just to let JPA "clean up links": deleting a Reader must not delete Books from the library catalog.

## 13. Complete Entity Example: ReaderAccount

File `src/main/java/demo/ReaderAccount.java`:

```java
package demo;

import jakarta.persistence.CascadeType;
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

@Entity
@Table(name = "library_reader")
public class ReaderAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false, unique = true, length = 80)
    private String displayName;

    @OneToMany(mappedBy = "reader", cascade = CascadeType.PERSIST)
    private List<Loan> loans = new ArrayList<>();

    @ManyToMany
    @JoinTable(
        name = "reader_favorite_book",
        joinColumns = @JoinColumn(name = "reader_id"),
        inverseJoinColumns = @JoinColumn(name = "book_id"),
        uniqueConstraints = @UniqueConstraint(
            name = "uk_reader_favorite",
            columnNames = {"reader_id", "book_id"}
        )
    )
    private Set<Book> favoriteBooks = new HashSet<>();

    @ElementCollection
    @CollectionTable(
        name = "reader_interest",
        joinColumns = @JoinColumn(name = "reader_id")
    )
    @Column(name = "genre_code", nullable = false, length = 40)
    private Set<String> interests = new HashSet<>();

    protected ReaderAccount() {
        // JPA constructor.
    }

    public ReaderAccount(String displayName) {
        this.displayName =
            Objects.requireNonNull(displayName, "displayName");

        if (displayName.isBlank()) {
            throw new IllegalArgumentException(
                "displayName cannot be blank");
        }
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public List<Loan> getLoans() {
        return Collections.unmodifiableList(loans);
    }

    public Set<Book> getFavoriteBooks() {
        return Collections.unmodifiableSet(favoriteBooks);
    }

    public Set<String> getInterests() {
        return Collections.unmodifiableSet(interests);
    }

    public void addFavorite(Book book) {
        favoriteBooks.add(Objects.requireNonNull(book, "book"));
    }

    public void addInterest(String genre) {
        String normalized = Objects.requireNonNull(genre, "genre")
            .trim()
            .toUpperCase(java.util.Locale.ROOT);

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("genre is blank");
        }

        interests.add(normalized);
    }

    public void addLoan(Loan loan) {
        Objects.requireNonNull(loan, "loan");

        ReaderAccount previous = loan.getReader();
        if (previous != null && previous != this) {
            throw new IllegalArgumentException(
                "Loan belongs to another reader");
        }

        for (Loan existing : loans) {
            if (existing == loan) {
                loan.linkToReader(this);
                return;
            }
        }

        loans.add(loan);
        loan.linkToReader(this);
    }
}
```

Explanation of relationships:

- `loans` is `@OneToMany(mappedBy = "reader")`; the `Loan.reader` side owns the FK.
- `favoriteBooks` is `@ManyToMany`; join table `reader_favorite_book` holds reader–book pairs.
- `interests` is `@ElementCollection`, using table `reader_interest` to store Strings.
- Getters return read-only collections so callers cannot accidentally mutate the model improperly.
- `CascadeType.PERSIST` on `loans` assists creating a Reader alongside Loans in the example. **Do not cascade REMOVE** carelessly because loan history in real systems may require preservation/auditing.
- No cascade is declared on favoriteBooks since Book is an independent entity shared by many Readers.

A note on `Set<Book>`: in the example we use managed Book objects from the same `EntityManager` when adding favorites, so `HashSet` recognizes corresponding references by default identity. If an application routinely mixes detached objects/proxies representing the same ID, design `equals/hashCode` carefully around ID lifecycle and provider; do not rely on `Set` to replace DB unique constraints.

## 14. Complete Entity Example: Loan

File `src/main/java/demo/Loan.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

import java.time.LocalDate;
import java.util.Objects;

@Entity
@Table(name = "library_loan")
public class Loan {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "reader_id", nullable = false)
    private ReaderAccount reader;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "book_id", nullable = false)
    private Book book;

    @Column(name = "due_date", nullable = false)
    private LocalDate dueDate;

    @Column(name = "returned", nullable = false)
    private boolean returned;

    protected Loan() {
        // JPA constructor.
    }

    public Loan(Book book, LocalDate dueDate, boolean returned) {
        this.book = Objects.requireNonNull(book, "book");
        this.dueDate = Objects.requireNonNull(dueDate, "dueDate");
        this.returned = returned;
    }

    public Long getId() {
        return id;
    }

    public ReaderAccount getReader() {
        return reader;
    }

    public Book getBook() {
        return book;
    }

    public LocalDate getDueDate() {
        return dueDate;
    }

    public boolean isReturned() {
        return returned;
    }

    void linkToReader(ReaderAccount reader) {
        this.reader = reader;
    }

    public void markReturned() {
        this.returned = true;
    }
}
```

Here fields `returned` and `dueDate` provide the data allowing `EXISTS` to filter **matching Loans**, rather than merely checking whether the collection has elements.

## 15. Java SE Project Configuration and persistence.xml

Sample layout:

```text
jpql-relation-predicates/
├── pom.xml
└── src/
    └── main/
        ├── java/demo/
        │   ├── Book.java
        │   ├── ReaderAccount.java
        │   ├── Loan.java
        │   └── Main.java
        └── resources/
            └── META-INF/
                └── persistence.xml
```

Illustrative `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>jpql-relation-predicates</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.persistence</groupId>
            <artifactId>jakarta.persistence-api</artifactId>
            <version>3.1.0</version>
        </dependency>
        <dependency>
            <groupId>org.hibernate.orm</groupId>
            <artifactId>hibernate-core</artifactId>
            <version>6.6.4.Final</version>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.4.1</version>
                <configuration>
                    <mainClass>demo.Main</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

File `src/main/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
               https://jakarta.ee/xml/ns/persistence
               https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
             version="3.1">
    <persistence-unit name="libraryPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

        <class>demo.Book</class>
        <class>demo.ReaderAccount</class>
        <class>demo.Loan</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:librarydb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

`drop-and-create` is suitable only for **demos/tests** because it can **delete all data**. Production applications should use migrations and verify schemas, indexes, and constraints on the target database.

Dependency versions here are an illustrative set from the same Jakarta Persistence generation; they do not imply being the latest releases.

## 16. Main Program: Seeding Data and Running All Three Condition Types

File `src/main/java/demo/Main.java`:

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

import java.time.LocalDate;
import java.util.List;

public class Main {

    private record SeedIds(Long jpaBookId) {}

    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("libraryPU");

        try {
            SeedIds ids = seed(emf);
            runQueries(emf, ids);
        } finally {
            emf.close();
        }
    }

    private static SeedIds seed(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Book clean = new Book(
                    "9780000000001", "Clean Code");
                Book jpa = new Book(
                    "9780000000002", "JPA Practical");
                Book algorithms = new Book(
                    "9780000000003", "Algorithms");

                em.persist(clean);
                em.persist(jpa);
                em.persist(algorithms);

                ReaderAccount an = new ReaderAccount("An");
                an.addFavorite(jpa);
                an.addFavorite(clean);
                an.addInterest("JAVA");
                an.addLoan(new Loan(
                    clean, LocalDate.of(2026, 10, 1), false));
                an.addLoan(new Loan(
                    jpa, LocalDate.of(2026, 10, 10), true));

                ReaderAccount binh = new ReaderAccount("Bình");
                binh.addFavorite(jpa);
                binh.addInterest("JAVA");

                ReaderAccount chi = new ReaderAccount("Chi");
                chi.addFavorite(algorithms);
                chi.addInterest("ALGORITHMS");
                chi.addLoan(new Loan(
                    algorithms, LocalDate.of(2027, 1, 1), false));

                ReaderAccount dung = new ReaderAccount("Dung");

                // CascadeType.PERSIST on Reader.loans
                // persists new Loans together with Reader.
                em.persist(an);
                em.persist(binh);
                em.persist(chi);
                em.persist(dung);

                tx.commit();
                return new SeedIds(jpa.getId());

            } catch (RuntimeException ex) {
                if (tx.isActive()) tx.rollback();
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    private static void runQueries(
            EntityManagerFactory emf, SeedIds ids) {

        EntityManager em = emf.createEntityManager();

        try {
            LocalDate today = LocalDate.of(2026, 11, 15);

            List<ReaderAccount> activeLoanReaders =
                em.createQuery(
                    """
                    SELECT r
                    FROM ReaderAccount r
                    WHERE EXISTS (
                        SELECT l.id
                        FROM Loan l
                        WHERE l.reader = r
                          AND l.returned = false
                    )
                    ORDER BY r.id
                    """,
                    ReaderAccount.class
                ).getResultList();

            print("EXISTS active loan", activeLoanReaders);

            List<ReaderAccount> noLoans =
                em.createQuery(
                    """
                    SELECT r
                    FROM ReaderAccount r
                    WHERE r.loans IS EMPTY
                    ORDER BY r.id
                    """,
                    ReaderAccount.class
                ).getResultList();

            print("IS EMPTY loans", noLoans);

            List<ReaderAccount> noOverdue =
                em.createQuery(
                    """
                    SELECT r
                    FROM ReaderAccount r
                    WHERE NOT EXISTS (
                        SELECT l.id
                        FROM Loan l
                        WHERE l.reader = r
                          AND l.returned = false
                          AND l.dueDate < :today
                    )
                    ORDER BY r.id
                    """,
                    ReaderAccount.class
                )
                .setParameter("today", today)
                .getResultList();

            print("NOT EXISTS overdue loan", noOverdue);

            Book jpaBook =
                em.getReference(Book.class, ids.jpaBookId());

            List<ReaderAccount> jpaFans =
                em.createQuery(
                    """
                    SELECT r
                    FROM ReaderAccount r
                    WHERE :book MEMBER OF r.favoriteBooks
                    ORDER BY r.id
                    """,
                    ReaderAccount.class
                )
                .setParameter("book", jpaBook)
                .getResultList();

            print("MEMBER OF JPA Practical", jpaFans);

            List<ReaderAccount> javaInterests =
                em.createQuery(
                    """
                    SELECT r
                    FROM ReaderAccount r
                    WHERE :genre MEMBER OF r.interests
                    ORDER BY r.id
                    """,
                    ReaderAccount.class
                )
                .setParameter("genre", "JAVA")
                .getResultList();

            print("MEMBER OF genre JAVA", javaInterests);

            List<ReaderAccount> noFavorites =
                em.createQuery(
                    """
                    SELECT r
                    FROM ReaderAccount r
                    WHERE r.favoriteBooks IS EMPTY
                    ORDER BY r.id
                    """,
                    ReaderAccount.class
                ).getResultList();

            print("IS EMPTY favorites", noFavorites);

            List<ReaderAccount> borrowedButNotOverdue =
                em.createQuery(
                    """
                    SELECT r
                    FROM ReaderAccount r
                    WHERE r.loans IS NOT EMPTY
                      AND NOT EXISTS (
                          SELECT l.id
                          FROM Loan l
                          WHERE l.reader = r
                            AND l.returned = false
                            AND l.dueDate < :today
                      )
                    ORDER BY r.id
                    """,
                    ReaderAccount.class
                )
                .setParameter("today", today)
                .getResultList();

            print("Has loans but none overdue",
                  borrowedButNotOverdue);
        } finally {
            em.close();
        }
    }

    private static void print(
            String label, List<ReaderAccount> readers) {

        String names = readers.stream()
            .map(ReaderAccount::getDisplayName)
            .reduce((a, b) -> a + ", " + b)
            .orElse("(none)");

        System.out.println(label + " => " + names);
    }
}
```

Run:

```bash
mvn compile exec:java
```

Expected main output, ignoring JPA provider logs:

```text
EXISTS active loan => An, Chi
IS EMPTY loans => Bình, Dung
NOT EXISTS overdue loan => Bình, Chi, Dung
MEMBER OF JPA Practical => An, Bình
MEMBER OF genre JAVA => An, Bình
IS EMPTY favorites => Dung
Has loans but none overdue => Chi
```

These are the results of **the illustrative dataset and fixed reference date**, not live data from an actual library system.

### Why Include ORDER BY r.id?

Relationship-check queries do not guarantee ordering on their own. `ORDER BY r.id` keeps display order stable by primary key when the dataset does not change. Without `ORDER BY`, the same Reader set can be returned in varying orders depending on the execution plan.

## 17. Writing Equivalent Queries with JOIN: When Is DISTINCT Needed?

Checking **has unreturned Loan** can also be written using `JOIN`:

```jpql
SELECT DISTINCT r
FROM ReaderAccount r
JOIN r.loans l
WHERE l.returned = false
ORDER BY r.id
```

Because one Reader can have **multiple unreturned Loans**, the join can produce **multiple SQL rows for the same Reader**. `DISTINCT` expresses the intent to retrieve each Reader once in the result.

Meanwhile, the `EXISTS` version:

```jpql
SELECT r
FROM ReaderAccount r
WHERE EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r AND l.returned = false
)
ORDER BY r.id
```

does not multiply Reader in the outer result because the subquery serves purely as a boolean condition.

### There Is No Rule That EXISTS Is Always Faster Than JOIN

The database optimizer can convert existence queries into **semi-joins** or pick another execution plan. `JOIN DISTINCT` can sometimes be effective depending on indexes, row counts, and filter conditions; `EXISTS` usually expresses intent more clearly and avoids thinking about root deduplication.

Measure on real data with `EXPLAIN`/`EXPLAIN ANALYZE`, SQL logs, and returned row statistics. Do not judge based on JPQL line count.

### JOIN Is Appropriate When Data from the Related Entity Is Needed

If you want to display **both the Reader and each matching Loan**:

```jpql
SELECT r, l
FROM ReaderAccount r
JOIN r.loans l
WHERE l.returned = false
ORDER BY r.id, l.id
```

then `JOIN` and an `Object[]`/DTO result make sense because the application needs data from both sides. When only asking "does the Reader have a matching Loan?", `EXISTS` is more expressive.

## 18. How Does MEMBER OF Correspond to JOIN?

The two queries below have equivalent intent on the `favoriteBooks` model:

```jpql
SELECT r
FROM ReaderAccount r
WHERE :book MEMBER OF r.favoriteBooks
ORDER BY r.id
```

```jpql
SELECT DISTINCT r
FROM ReaderAccount r
JOIN r.favoriteBooks b
WHERE b = :book
ORDER BY r.id
```

If you only have a `Long` `bookId` and do not want to create an entity reference, you can write:

```jpql
SELECT DISTINCT r
FROM ReaderAccount r
JOIN r.favoriteBooks b
WHERE b.id = :bookId
ORDER BY r.id
```

Bind:

```java
List<ReaderAccount> readers = em.createQuery(
        """
        SELECT DISTINCT r
        FROM ReaderAccount r
        JOIN r.favoriteBooks b
        WHERE b.id = :bookId
        ORDER BY r.id
        """,
        ReaderAccount.class
    )
    .setParameter("bookId", bookId)
    .getResultList();
```

**Practical choices:**

- Already have `Book` entity and want clear membership semantics → `MEMBER OF`.
- Only have ID and want to filter by other Book attributes → `JOIN`/`EXISTS` with `b.id` and relevant conditions.
- Need to return Book details alongside Reader → `JOIN` + DTO.
- Only need to check link existence on join table → use the mapped relationship structure or direct SQL when special requirements exist.

Do not assume `MEMBER OF` must load the whole collection into the JVM; it is a query expression.

## 19. How Does IS EMPTY Correspond to NOT EXISTS?

With `ReaderAccount.loans`:

```jpql
SELECT r
FROM ReaderAccount r
WHERE r.loans IS EMPTY
```

can be expressed as:

```jpql
SELECT r
FROM ReaderAccount r
WHERE NOT EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r
)
```

Both queries find Readers **with no Loans at all**.

However, this is not equivalent:

```jpql
-- No unreturned Loans.
WHERE NOT EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r
      AND l.returned = false
)
```

The third query still accepts readers whose Loans are **all returned**; `r.loans IS EMPTY` only accepts readers with **zero Loans**.

### Do Not Use Regular JOIN to Find Empty Collections

`INNER JOIN`:

```jpql
SELECT r
FROM ReaderAccount r
JOIN r.loans l
```

returns only Readers with at least one Loan, so it **cannot** be used to find non-borrowers.

You can use `LEFT JOIN` and check that the child side does not exist:

```jpql
SELECT r
FROM ReaderAccount r
LEFT JOIN r.loans l
WHERE l.id IS NULL
```

but `IS EMPTY` or `NOT EXISTS` usually expresses intent more directly. With complex conditions, placing predicates in `WHERE` after `LEFT JOIN` can inadvertently alter outer join semantics; you must understand conditions on the nullable side thoroughly.

## 20. SIZE, COUNT, and Empty Relationships

JPA also provides the `SIZE(collection)` function:

```jpql
SELECT r
FROM ReaderAccount r
WHERE SIZE(r.loans) = 0
```

In many cases, it carries the same intent as:

```jpql
WHERE r.loans IS EMPTY
```

Yet `SIZE`'s goal is to yield **element count**, whereas `IS EMPTY` expresses an **emptiness check**. Do not assume they generate the exact same SQL or carry equal cost.

### When More Than One Element Is Needed

Example: readers with at least three Loans:

```jpql
SELECT r
FROM ReaderAccount r
WHERE SIZE(r.loans) >= 3
```

Or an aggregate query:

```jpql
SELECT r.id, COUNT(l)
FROM ReaderAccount r
LEFT JOIN r.loans l
GROUP BY r.id
HAVING COUNT(l) >= 3
```

When counting is needed, `SIZE`/`COUNT` fit semantically; when only asking **present or absent**, `EXISTS`/`IS EMPTY` are usually clearer and let the DB optimize existence checks.

### COUNT(*) Is Not EXISTS

`COUNT` requires counting per query, whereas `EXISTS` only asks **whether any result exists**. Databases can optimize the two differently. Especially on very large sets, do not force the DB to count all elements merely to distinguish 0 from > 0, unless query plans show counting is superior for that workload.

## 21. NULL and Three-Valued Logic

SQL/JPQL does not yield only true/false for every comparison. When `NULL` is involved, **UNKNOWN** can result, and `WHERE` keeps only rows where the predicate evaluates to true.

### EXISTS with NULL

`EXISTS` inspects only **whether the subquery returns rows**, not whether selected values are `NULL`.

Example:

```jpql
EXISTS (
    SELECT l.dueDate
    FROM Loan l
    WHERE l.reader = r
)
```

Even if a result column were nullable, as long as the subquery has a row, `EXISTS` is true. In the example model `dueDate` is non-nullable so that issue does not arise, yet the semantics of `EXISTS` remain as stated.

### NULL Comparisons in Predicates

Do not use:

```jpql
-- Wrong when checking for NULL values.
l.dueDate = NULL
```

Replace with:

```jpql
l.dueDate IS NULL
```

In the overdue query, we defined `dueDate` as `nullable=false`, so `l.dueDate < :today` has clear meaning. If due dates could be NULL, define whether "no dueDate" counts as overdue and use `IS NULL`/`OR` appropriately.

### MEMBER OF and NULL

When the tested element is `null`, or a value collection contains `NULL`, do not assume membership always behaves like Java `Set.contains(null)`. JPQL/SQL semantics can rely on three-valued logic and provider collection handling. In business APIs, **validate that input elements are non-null** unless there is an explicit requirement to handle null membership.

To find entities where a single-valued association lacks a link, use `IS NULL` on the single-valued path; to find collections with zero elements, use `IS EMPTY`.

## 22. NOT EXISTS and the "Every Element Satisfies" Problem

In set logic, the statement:

> All of the reader's unreturned loans are not overdue yet.

can be written by negating the existence of **a violating element**:

```jpql
SELECT r
FROM ReaderAccount r
WHERE NOT EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r
      AND l.returned = false
      AND l.dueDate < :today
)
```

Reading:

> There does not exist an unreturned loan whose due date is before today.

However, as noted, someone with **no loans** also qualifies.

If the business requires "currently has at least one unreturned loan and none of them are overdue":

```jpql
SELECT r
FROM ReaderAccount r
WHERE EXISTS (
    SELECT active.id
    FROM Loan active
    WHERE active.reader = r
      AND active.returned = false
)
AND NOT EXISTS (
    SELECT overdue.id
    FROM Loan overdue
    WHERE overdue.reader = r
      AND overdue.returned = false
      AND overdue.dueDate < :today
)
ORDER BY r.id
```

This is an important pattern for expressing **"every element in the set satisfies P"** via `NOT EXISTS` of a **counterexample**, combined with `EXISTS` when empty sets should not be accepted.

### Avoid Confusing "There Exists One" and "Every"

These two are different:

```jpql
-- Has at least one on-time Loan.
EXISTS (
    SELECT l.id FROM Loan l
    WHERE l.reader = r AND l.dueDate >= :today
)
```

```jpql
-- Has no unreturned overdue Loans.
NOT EXISTS (
    SELECT l.id FROM Loan l
    WHERE l.reader = r
      AND l.returned = false
      AND l.dueDate < :today
)
```

A reader with one on-time Loan and one overdue Loan satisfies the first, but **does not satisfy** the second.

## 23. Nested EXISTS and Multi-Step Relationships

In complex queries, existence conditions can span multiple entities.

Example: find Readers who have borrowed at least one book **and** have also favorited that exact book:

```jpql
SELECT r
FROM ReaderAccount r
WHERE EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r
      AND l.book MEMBER OF r.favoriteBooks
)
ORDER BY r.id
```

This question is not "Reader has any Loan and any favorite". It requires **the same Book** to be the Loan's book and a member of favorites.

On the sample data:

- An has Loans for *Clean Code* and *JPA Practical*, and favorites both → qualifies.
- Chi has a Loan for *Algorithms* and favorites *Algorithms* → qualifies.
- Bình has no Loans → does not qualify.
- Dung has no Loans → does not qualify.

Result: **An, Chi**.

A common logic error:

```jpql
-- Not equivalent to "borrowed a book they favorite".
WHERE r.loans IS NOT EMPTY
  AND r.favoriteBooks IS NOT EMPTY
```

Two non-empty collections **do not prove the same Book** appears in both. A correlated condition like `l.book MEMBER OF r.favoriteBooks` is required.

### Nesting Subqueries When Multi-Level Conditions Are Needed

Example: readers with at least one Loan whose Book belongs to a set matching an extra condition:

```jpql
SELECT r
FROM ReaderAccount r
WHERE EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r
      AND EXISTS (
          SELECT b.id
          FROM Book b
          WHERE b = l.book
            AND b.title LIKE :prefix
      )
)
```

This nested form is semantically valid, though in this example it can be written more concisely as `l.book.title LIKE :prefix`. Choose the simplest structure that expresses the condition; do not nest EXISTS just to make a query look "advanced".

## 24. Where Are JPQL Subqueries Placed?

Under traditional JPQL semantics, subqueries are used in **`WHERE` and `HAVING` conditions**, such as `EXISTS (SELECT ... )`.

```jpql
SELECT r
FROM ReaderAccount r
WHERE EXISTS (
    SELECT l.id FROM Loan l WHERE l.reader = r
)
```

Do not take native SQL examples such as:

```sql
SELECT ...
FROM (SELECT ... ) AS derived_table
```

and assume JPQL across every version/provider supports derived tables in `FROM` identically. JPQL uses **entities and relationship paths**; native SQL and provider extensions have their own syntactic scopes.

Additionally, JPQL does not need `LIMIT 1` inside `EXISTS` to express existence. To limit outer results, use `setMaxResults` on `TypedQuery`. The provider/DB optimizes existence checks as capable.

## 25. Criteria API Equivalents

When filters are constructed dynamically, the Criteria API lets you express predicates through objects instead of concatenating JPQL strings.

### EXISTS via Subquery and CriteriaBuilder.exists

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<ReaderAccount> cq =
    cb.createQuery(ReaderAccount.class);

Root<ReaderAccount> reader = cq.from(ReaderAccount.class);

Subquery<Long> subquery = cq.subquery(Long.class);
Root<Loan> loan = subquery.from(Loan.class);

subquery.select(loan.get("id"))
    .where(
        cb.equal(loan.get("reader"), reader),
        cb.isFalse(loan.get("returned"))
    );

cq.select(reader)
  .where(cb.exists(subquery))
  .orderBy(cb.asc(reader.get("id")));

List<ReaderAccount> result =
    em.createQuery(cq).getResultList();
```

Required imports:

```java
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Root;
import jakarta.persistence.criteria.Subquery;
import java.util.List;
```

Here `cb.exists(subquery)` corresponds to `WHERE EXISTS (...)`.

### IS EMPTY via CriteriaBuilder.isEmpty

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<ReaderAccount> cq =
    cb.createQuery(ReaderAccount.class);

Root<ReaderAccount> r = cq.from(ReaderAccount.class);

cq.select(r)
  .where(cb.isEmpty(r.get("loans")))
  .orderBy(cb.asc(r.get("id")));

List<ReaderAccount> result =
    em.createQuery(cq).getResultList();
```

### MEMBER OF via CriteriaBuilder.isMember

```java
Book target = em.getReference(Book.class, bookId);

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<ReaderAccount> cq =
    cb.createQuery(ReaderAccount.class);

Root<ReaderAccount> r = cq.from(ReaderAccount.class);

cq.select(r)
  .where(cb.isMember(
      target,
      r.<Set<Book>>get("favoriteBooks")
  ));

List<ReaderAccount> result =
    em.createQuery(cq).getResultList();
```

Need `import java.util.Set;` for the Criteria membership snippet. Static metamodel (`ReaderAccount_.favoriteBooks`) can be used when annotation processing is configured to reduce string field-name errors.

**Note:** checking relationships via Criteria does not automatically make queries faster than JPQL strings. Both are translated to SQL by the provider per metadata and query plans; Criteria's main benefit is **building structured dynamic queries**.

## 26. Spring Data JPA and @Query

In Spring Data JPA, repository methods can be defined as:

```java
public interface ReaderAccountRepository
        extends JpaRepository<ReaderAccount, Long> {

    @Query("""
        SELECT r
        FROM ReaderAccount r
        WHERE EXISTS (
            SELECT l.id
            FROM Loan l
            WHERE l.reader = r
              AND l.returned = false
        )
        ORDER BY r.id
        """)
    List<ReaderAccount> findReadersWithActiveLoans();

    @Query("""
        SELECT r
        FROM ReaderAccount r
        WHERE :book MEMBER OF r.favoriteBooks
        ORDER BY r.id
        """)
    List<ReaderAccount> findReadersWhoLike(
        @Param("book") Book book
    );

    @Query("""
        SELECT r
        FROM ReaderAccount r
        WHERE r.loans IS EMPTY
        ORDER BY r.id
        """)
    List<ReaderAccount> findReadersWithoutLoans();

    @Query("""
        SELECT r
        FROM ReaderAccount r
        WHERE NOT EXISTS (
            SELECT l.id
            FROM Loan l
            WHERE l.reader = r
              AND l.returned = false
              AND l.dueDate < :today
        )
        ORDER BY r.id
        """)
    List<ReaderAccount> findReadersWithoutOverdueLoans(
        @Param("today") LocalDate today
    );
}
```

Import Spring Data `JpaRepository`, `@Query`, `@Param`, and Java `List`/`LocalDate`. These methods return managed/detached ReaderAccounts within Spring's persistence context scope; avoid exposing lazy entity graphs directly in JSON if the endpoint only needs name and ID.

### Check Authorization Attributes

In multi-tenant applications, add tenant/authorization scope predicates to queries. A relationally accurate `EXISTS` query can still leak data across tenants if it omits filtering roots and associations by access policy.

### Do Spring Data Derived Queries Replace Everything?

Some questions can be expressed via method names, yet complex correlated `EXISTS`, `MEMBER OF` for element collections, or combined `NOT EXISTS` are usually easier to read and maintain with `@Query`/Specification/Criteria. Do not craft overly long method names just to avoid writing JPQL.

## 27. Pagination with EXISTS Without Multiplying Roots

Suppose you need the first 20 readers with unreturned Loans:

```java
List<ReaderAccount> page = em.createQuery(
        """
        SELECT r
        FROM ReaderAccount r
        WHERE EXISTS (
            SELECT l.id
            FROM Loan l
            WHERE l.reader = r
              AND l.returned = false
        )
        ORDER BY r.id ASC
        """,
        ReaderAccount.class
    )
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

Because the `EXISTS` subquery only filters Readers, the outer query can return **each root Reader once** without joining all Loans. This is more convenient when paginating root entities than a multi-row join needing `DISTINCT`.

However:

- `ORDER BY r.id` is required so page order is deterministic on static data.
- Adding/removing Loans between pages can cause Readers to enter or leave the matching set, shifting offset pages.
- On very large or frequently changing datasets, consider keyset pagination and suitable snapshot/concurrency rules.
- Returning entities may not be optimal if the UI only needs `id` and `displayName`; a DTO projection can be used.

Example fetching IDs only:

```jpql
SELECT r.id
FROM ReaderAccount r
WHERE r.loans IS EMPTY
ORDER BY r.id
```

This avoids materializing Reader entities solely to get keys.

## 28. Indexes and SQL Plans for Relationship Queries

With `EXISTS` filtering Loans by Reader and overdue status:

```jpql
WHERE EXISTS (
    SELECT l.id
    FROM Loan l
    WHERE l.reader = r
      AND l.returned = false
      AND l.dueDate < :today
)
```

equivalent SQL typically uses conditions:

```sql
WHERE l.reader_id = r.id
  AND l.returned = FALSE
  AND l.due_date < ?
```

An index to consider:

```sql
CREATE INDEX idx_loan_reader_returned_due
ON library_loan(reader_id, returned, due_date);
```

For queries finding readers who favorited a Book by ID, a reverse index on the join table in the Book → Reader direction can help:

```sql
CREATE INDEX idx_favorite_book_reader
ON reader_favorite_book(book_id, reader_id);
```

If the DB already has a unique index on `(reader_id, book_id)`, the reversed index can assist queries from Book to Reader, though **do not create indexes unconditionally**. Each index costs storage and write overhead.

Metrics to measure:

1. Does the DB use index seek, scan, or which join?
2. How many Loan/favorite rows are examined to return one page of Readers?
3. Ratio of Readers with Loans, average Loans, and p95/p99.
4. Are there many overdue Loans or very few?
5. Are there unnecessary joins/duplicates/aggregates?
6. Query latency under concurrent load and cache effects.

Semantically, `EXISTS` is an **existence** check, yet it does not promise the DB always reads just one physical row and stops under every query plan.

## 29. Transactions, Consistency, and Checking Before Writing

A common design mistake is:

```java
boolean alreadyFavorite = ...; // MEMBER OF or EXISTS query.
if (!alreadyFavorite) {
    reader.addFavorite(book);
}
```

If two concurrent transactions both observe the relationship does not exist yet, both may attempt to insert the `(reader_id, book_id)` pair. **Checking beforehand** does not eliminate race conditions.

Therefore:

- Use a unique constraint on the join table if a pair must not duplicate.
- Define behavior when duplicate add-favorite requests arrive: reject or idempotent.
- For complex operations, use appropriate locking/versioning/transaction isolation.
- If a unique error occurs during flush/commit, roll back the failed transaction and handle per business rules.
- Do not treat a query result at T1 as permanent proof that data at T2 will be identical.

Similarly, before allowing a Reader to borrow a book, `NOT EXISTS` can verify no quota-violating Loan exists, yet if concurrent requests run simultaneously, anti-race safeguards are still required when invariants depend on maximum loan counts.

### IS EMPTY Results Can Change Afterward

`WHERE r.loans IS EMPTY` reflects data visible to the transaction/query per isolation and DB state at the right moment. Another transaction can create a Loan right after the query returns. Do not turn a relationship-check result into a concurrency lock without sufficiently strong transactions/locking.

## 30. Separating Relationship Queries from Graph Fetching

A use case only needs a boolean:

> Has Reader #12 favorited Book #7 yet?

No need for:

```java
ReaderAccount reader = em.find(ReaderAccount.class, readerId);
Book book = em.find(Book.class, bookId);

boolean exists = reader.getFavoriteBooks().contains(book);
```

That path can initialize a huge lazy collection and instantiate many managed entities.

ID-based query approach:

```java
boolean exists = !em.createQuery(
        """
        SELECT r.id
        FROM ReaderAccount r
        JOIN r.favoriteBooks b
        WHERE r.id = :readerId
          AND b.id = :bookId
        """,
        Long.class
    )
    .setParameter("readerId", readerId)
    .setParameter("bookId", bookId)
    .setMaxResults(1)
    .getResultList()
    .isEmpty();
```

This query returns at most one ID, avoiding loading the entire favorites collection. Or `MEMBER OF` with a Book reference can be used when it fits service architecture.

### Existence Queries and Graph Fetching Serve Two Goals

- `EXISTS`, `MEMBER OF`, `IS EMPTY`: check **link conditions**.
- `JOIN FETCH`/`EntityGraph`: load **related entity data** for use in Java.

Using fetch join just to see if a collection has an element is unnecessary. Conversely, `EXISTS` does not return details of every Loan if the UI actually needs a Loan list: design a list query/DTO for that case.

## 31. Common Mistakes

### Mistake 1: Forgetting Correlation in EXISTS

```jpql
-- Wrong logic if checking Loans per Reader.
WHERE EXISTS (SELECT l.id FROM Loan l)
```

Add `l.reader = r` or an equivalent linking condition.

### Mistake 2: Using IS EMPTY Instead of Conditional EXISTS

```jpql
-- Checks only no Loans at all, not no overdue Loans.
WHERE r.loans IS EMPTY
```

To express "no overdue Loans", use `NOT EXISTS` with due-date and status conditions.

### Mistake 3: Using ID Instead of Entity in MEMBER OF

`:bookId MEMBER OF r.favoriteBooks` is inappropriate if favoriteBooks is `Set<Book>`. Bind a Book entity or write a JOIN query comparing `b.id`.

### Mistake 4: Using MEMBER OF on a Single-Valued Path

`MEMBER OF` requires a collection-valued path. `:name MEMBER OF r.displayName` is invalid because `displayName` is a single-valued String, not a collection.

### Mistake 5: Using IS NULL to Check an Empty Collection

`r.loans IS NULL` is not how to test an empty collection. Use `r.loans IS EMPTY`.

### Mistake 6: Forgetting That NOT EXISTS Accepts Empty Sets

A Reader with no Loans certainly has no overdue Loans. If requiring Loans to exist and none be overdue, add `r.loans IS NOT EMPTY` or an accompanying `EXISTS`.

### Mistake 7: JOIN Causing Duplicate Roots

`SELECT r FROM ReaderAccount r JOIN r.loans l` can create multiple rows for one Reader. Consider `DISTINCT`, `EXISTS`, or a DTO fitting the requirement.

### Mistake 8: Using COUNT Just for Presence/Absence and Assuming It Is Optimal

`COUNT` returns a quantity; `EXISTS` checks existence. Measure plans on large workloads rather than assuming one is always more efficient.

### Mistake 9: Checking Collection Size in Java Assuming No Query Runs

`reader.getLoans().size()` can trigger lazy loading. `IS EMPTY` in JPQL does not require bringing the entire collection into the JVM.

### Mistake 10: Using NOT MEMBER OF with Null Input Without a Policy

When the bound element is null, logic and provider handling can differ from expectations. Validate inputs or explicitly define NULL cases.

### Mistake 11: Mixing Conditions Across Two Separate Relationships

`r.loans IS NOT EMPTY AND r.favoriteBooks IS NOT EMPTY` does not prove the reader borrowed the exact book they favorited. Use `l.book MEMBER OF r.favoriteBooks` inside EXISTS.

### Mistake 12: Missing Unique Constraints When Writing Links

A membership check does not replace join-table unique constraints under concurrency.

### Mistake 13: Using EXISTS Queries Without Tenant/Authorization Scope

A formally valid query can still expose relationship states of other accounts if not scoped to permitted users/tenants.

### Mistake 14: Expecting Subqueries to Return Data via EXISTS

`EXISTS` serves purely as a predicate. To return specific Loans, select Loan or a DTO in an appropriate outer query.

### Mistake 15: Passing an Unverified Raw ID to getReference Assuming It Validated Existence

`getReference` may not query the DB immediately. Checking existence/permissions is a separate business step and must not be assumed done.

## 32. Expression Selection Process

When encountering a relationship check requirement, ask in sequence:

| Question | Choice |
|---|---|
| Only need to know if collection has at least one element? | `IS NOT EMPTY` |
| Only need to know if collection has zero elements? | `IS EMPTY` |
| Want to check if **a specific entity/value** is in collection? | `MEMBER OF` |
| Want to negate membership of a specific element? | `NOT MEMBER OF` |
| Want to check if a related element satisfies complex conditions? | `EXISTS` with correlated subquery |
| Want to ensure no violating element exists? | `NOT EXISTS` |
| Want "every element satisfies P" and set cannot be empty? | `EXISTS` on base set + `NOT EXISTS` violating element |
| Want to count exact number of elements? | `COUNT`/`SIZE` |
| Want to return detailed related data? | Appropriate `JOIN`/DTO/fetch |
| Want to check by ID without binding entity? | `JOIN`/`EXISTS` comparing `id` or acquire valid entity reference |

```mermaid
flowchart TD
    A["Need to check a relationship"] --> B{"Question about one specific element?"}
    B -->|"Yes"| M["MEMBER OF / NOT MEMBER OF"]
    B -->|"No"| C{"Only asking empty or non-empty?"}
    C -->|"Yes"| E["IS EMPTY / IS NOT EMPTY"]
    C -->|"No"| D{"Conditions on related entity?"}
    D -->|"Yes"| X["EXISTS / NOT EXISTS with correlation"]
    D -->|"No"| Q["Review counting or data loading requirements"]
    Q --> Z["COUNT/SIZE or JOIN/DTO"]
```

The flowchart helps identify concise ways to express queries. Multiple JPQL forms may satisfy the same requirement; the final choice must weigh correctness, maintainability, data scope, and query plans.

## 33. Practice Exercises

### Exercise 1 — Basic EXISTS

Using the example data, write a query getting Readers with at least one Loan. Explain why the result is An and Chi, while Bình/Dung are excluded.

### Exercise 2 — Catching Missing Correlation

Intentionally remove `l.reader = r` from the EXISTS subquery. Observe results and explain why the query can return all Readers when the database has at least one Loan.

### Exercise 3 — Overdue Loans

Write a query getting Readers with at least one unreturned Loan with `dueDate < :today`. Use `LocalDate.of(2026, 11, 15)` and predict An as the result.

### Exercise 4 — NOT EXISTS and Empty Sets

Write a query getting Readers without overdue Loans. Explain why Bình, Chi, and Dung all qualify even though two of them never borrowed.

### Exercise 5 — Has Loans, None Overdue

Combine `IS NOT EMPTY` or `EXISTS` for any Loan with `NOT EXISTS` for overdue Loans. Prove only Chi qualifies on the example dataset.

### Exercise 6 — Entity MEMBER OF

Bind a managed/reference Book representing *JPA Practical* and find Readers who favorited it. Compare the `MEMBER OF` query with `JOIN r.favoriteBooks b WHERE b.id = :id`.

### Exercise 7 — Value MEMBER OF

Add genre `"DATABASE"` to An's `interests`. Write `:genre MEMBER OF r.interests` and compare results with `"JAVA"`.

### Exercise 8 — IS EMPTY Across Three Different Collections

Write three emptiness queries for `loans`, `favoriteBooks`, and `interests`. Explain why each query's results can differ despite identical syntax.

### Exercise 9 — Loan Whose Book Is in favoriteBooks

Write EXISTS with `l.book MEMBER OF r.favoriteBooks`. Explain why two separate `IS NOT EMPTY` checks are insufficient.

### Exercise 10 — JOIN and DISTINCT

Write a JOIN query getting Readers with unreturned Loans. Add another unreturned Loan for An to observe one Reader producing multiple join rows. Compare `SELECT DISTINCT r` with `EXISTS`.

### Exercise 11 — COUNT vs EXISTS

Create a Reader with thousands of Loans. Measure `COUNT(l)` and EXISTS for "has unreturned Loans?" via SQL logs and execution plans. Do not conclude speed from syntax alone.

### Exercise 12 — Criteria API

Use `CriteriaBuilder.exists(...)` to write the query for Readers with unreturned Loans. Then use `cb.isEmpty(...)` for Readers without Loans and `cb.isMember(...)` for favorite Books.

### Exercise 13 — Spotting NULL Bugs

Add a nullable field to Loan in a test schema. Compare `field = NULL` with `field IS NULL`. Describe the impact of null values on conditions inside EXISTS.

### Exercise 14 — Race Condition When Adding Favorites

Simulate two concurrent transactions checking `NOT MEMBER OF` and both adding a Book to favorites. Explain the role of unique constraints and error handling/retry.

### Exercise 15 — Paginating Roots via EXISTS

Create 1,000 Readers with varying Loan counts. Using `EXISTS` and `ORDER BY r.id`, paginate 50 Readers. Explain why root results are not duplicated like a one-to-many join lacking DISTINCT.

## 34. Self-Check Questions

1. **When does `EXISTS` return true?** When the subquery has at least one result row.
2. **Must the value selected inside the subquery be used as output?** No. For EXISTS, what matters is whether rows exist or not.
3. **What is `l.reader = r` for?** Correlating Loan inside the subquery with the Reader evaluated in the outer query.
4. **What can happen if correlation is omitted?** The subquery checks global data, making every root match whenever a single qualifying row exists.
5. **Does `NOT EXISTS` return Readers who never borrowed when checking "no overdue Loans"?** Yes.
6. **What should be added for Readers who have Loans, none overdue?** `IS NOT EMPTY` or an `EXISTS` for any Loan, plus `NOT EXISTS` for overdue Loans.
7. **What does `MEMBER OF` check?** Whether a specific entity/value is an element of a collection-valued path.
8. **For `Set<Book>`, should a Long ID be bound as the element for MEMBER OF?** No. Bind Book or query by b.id via JOIN/EXISTS.
9. **Can `MEMBER OF` be used on `@ElementCollection Set<String>`?** Yes, if the tested element has a compatible type.
10. **Can `IS EMPTY` be used on a single-valued String attribute?** No. It is for collection-valued paths.
11. **Is `IS EMPTY` the same as `IS NULL`?** No. One checks emptiness of a collection; the other checks nullness of a single-valued expression.
12. **Does `IS NOT EMPTY` express "has an overdue Loan"?** No; it only checks whether any Loan exists.
13. **When is `DISTINCT` needed with JOIN?** When a one-to-many join can multiply root entities yet the query needs each root once.
14. **Does `EXISTS` require loading the whole collection into the JVM?** No. It is a query predicate handled by provider/DB.
15. **Do COUNT and EXISTS always have identical performance?** No. Query plans and data dictate cost.
16. **If a Reader has Loans and favorites, did they definitely borrow the exact book they favorite?** No. You must correlate Loan.book with favoriteBooks.
17. **Does `NOT MEMBER OF` for a Book mean `favoriteBooks IS EMPTY`?** No. The Reader may favorite other Books.
18. **Why verify NULL handling in EXISTS predicates?** Comparisons with NULL follow three-valued logic; use `IS NULL` when testing for null.
19. **Does checking non-existence of a link prevent two transactions from concurrently inserting?** No; unique constraints and appropriate transactions/locking are needed.
20. **In the Criteria API, which methods correspond to the three check types?** `cb.exists(...)`, `cb.isMember(...)`, and `cb.isEmpty(...)`.

**Remember:** **`EXISTS`** checks whether a row satisfies a **subquery** and is especially useful for complex relationship conditions; **`MEMBER OF`** checks whether **a specific element** belongs to an entity/value collection; and **`IS EMPTY`** checks whether **a collection contains zero elements**. When negating or combining conditions, decide clearly whether empty sets are accepted, never forget **correlation**, use exact element types, avoid confusing `IS EMPTY` with `IS NULL`, and measure real SQL/indexes when queries sit on critical system paths.
