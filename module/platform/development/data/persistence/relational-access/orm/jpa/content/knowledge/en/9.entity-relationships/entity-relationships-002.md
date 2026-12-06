# Distinguishing Unidirectional and Bidirectional Relationships

In Java, relationships between objects are commonly represented using **references** or **collections**. For example, a book can know its author through `book.getAuthor()`; an author can also know their list of books via `author.getBooks()`. However, allowing Java to navigate from one object to another in one or two directions **does not mean** the database must have one or two foreign keys.

That is the central difference between a **unidirectional association** and a **bidirectional association** in JPA/Jakarta Persistence:

- **Unidirectional:** only one side has a property allowing navigation to the other side.
- **Bidirectional:** both sides have properties representing **the same relationship**, allowing Java code to navigate in both directions.

In JPA mapping, we must also distinguish the **owning side** from the **inverse/non-owning side**. Properly distinguishing these three concepts helps avoid common pitfalls such as updating a collection without changing the foreign key, creating two unintended SQL relationships, or leaving both sides of the object graph in contradictory states.

This lesson is part of the **Entity Relationships** chapter under **Data Persistence, Relational Access, ORM, and JPA**. Examples use annotations from `jakarta.persistence`; older JPA projects may use the corresponding `javax.persistence` package.

## 1. Starting from the Model: One Relationship, Two Perspectives

Suppose there are two entities:

- `Author`: author.
- `Book`: book.

An author can write many books; each book in this example can be linked to one author.

From a relational data perspective, the tables might be:

**`authors`**

| id | name |
| ---: | --- |
| 1 | An |
| 2 | Binh |

**`books`**

| id | title | author_id |
| ---: | --- | ---: |
| 101 | Java Fundamentals | 1 |
| 102 | Practical JPA | 1 |
| 103 | SQL for Applications | 2 |

`books.author_id` is a **foreign key** pointing to `authors.id`. This structure allows querying in both directions:

```sql
-- From book to author:
SELECT a.*
FROM authors a
JOIN books b ON b.author_id = a.id
WHERE b.id = 101;

-- From author to list of books:
SELECT b.*
FROM books b
WHERE b.author_id = 1;
```

The database does not require two reciprocal foreign keys to execute these two queries. A relational database management system can filter and `JOIN` based on the existing columns.

In the object model, we decide which properties we want:

```text
UNIDIRECTIONAL (Book → Author)

Book
  └── author ──────────> Author

Available: book.getAuthor()
Not available: author.getBooks() if class Author does not declare it


BIDIRECTIONAL (Book ↔ Author)

Book ────── author ──────> Author
  ^                           │
  └──────── books ────────────┘

Available: book.getAuthor()
Available: author.getBooks()
```

**Association direction is a characteristic of the object model and JPA mapping**, not "the direction SQL is allowed to query". A unidirectional Java relationship can still be queried in reverse using JPQL/SQL if the query is written appropriately.

## 2. Overview Comparison Table

| Criterion | Unidirectional relationship | Bidirectional relationship |
| --- | --- | --- |
| Navigation in Java | A → B, or B → A | A ↔ B |
| Reference properties | Only the navigating class declares the association | Both classes declare the association |
| JPA mapping | One side is mapped | Both sides are mapped and linked via `mappedBy` on the inverse side |
| Owning side | The sole side declaring the relationship manages the association in mapping | Must designate **one owning side** and one inverse side |
| Object graph updates | Fewer properties to keep synchronized | Application needs to keep both sides consistent in memory |
| Reverse querying | Use a query; cannot call reverse getter if no property exists | Can navigate via getters on both sides |
| Code complexity | Usually lower | Usually more helper methods and conventions |
| Risk of reference cycles | Lower | Easy to encounter in `toString()`, JSON serialization, `equals()` |
| SQL/schema | Depends on relationship type and annotations | Can often use the same schema as the corresponding unidirectional mapping |
| When appropriate | Business logic only needs one direction | Use cases need both directions and benefits are clear |

Not every bidirectional relationship costs an extra table. With `Book.author` and `Author.books`, both mappings can use **the same foreign key `books.author_id`**.

## 3. Unidirectional Many-to-One with `@ManyToOne`

This is a simple and common unidirectional example: `Book` knows `Author`, while `Author` does not declare a book collection.

**`Author.java`**

```java
import jakarta.persistence.*;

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
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name");
        }
        this.name = name.trim();
    }

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

**`Book.java`**

```java
import jakarta.persistence.*;

@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "author_id")
    private Author author;

    protected Book() {}

    public Book(String title, Author author) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title");
        }
        this.title = title.trim();
        this.author = author;
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public Author getAuthor() { return author; }
    public void setAuthor(Author author) { this.author = author; }
}
```

In this example:

- `@ManyToOne` states that **many Books can reference the same Author**.
- `@JoinColumn(name = "author_id")` states the relationship is stored via the foreign key column of the `books` table.
- `FetchType.LAZY` expresses the intent to defer loading the reference, with execution mechanisms depending on the provider.
- `Author` has no `List<Book>`, so you cannot write `author.getBooks()`.
- `Book` is the only side declaring the relationship; updating `book.setAuthor(author)` on a managed entity is the standard way to change the association.

Navigation example:

```java
Book book = entityManager.find(Book.class, 101L);

Author author = book.getAuthor();
System.out.println(author.getName());
```

To retrieve books from `Author`, we can still write JPQL:

```java
List<Book> books = entityManager.createQuery(
    "SELECT b FROM Book b WHERE b.author.id = :authorId",
    Book.class
).setParameter("authorId", 1L)
 .getResultList();
```

Understand this accurately: **"unidirectional" does not mean data can only be looked up in one direction**. It simply means the `Author` class does not hold an inverse property for direct navigation in the object graph.

### Updating the Relationship in the Database

Suppose `Book #101` is currently linked to `Author #1`, and we want to change it to `Author #2`:

```java
Book book = entityManager.find(Book.class, 101L);
Author newAuthor = entityManager.find(Author.class, 2L);

book.setAuthor(newAuthor);
// If book is managed and the transaction commits successfully,
// the provider synchronizes the corresponding foreign key.
```

Semantically equivalent SQL:

```sql
UPDATE books
SET author_id = 2
WHERE id = 101;
```

The JPA provider decides when to emit SQL based on `flush`/transaction. Java getters and setters do not necessarily execute SQL immediately.

## 4. Bidirectional One-to-Many: `@OneToMany` Combined with `@ManyToOne`

Now business requirements expand: besides finding the author from a book, we want to retrieve an author's list of books via `author.getBooks()`.

The common approach is to **keep `Book.author` as the owning side** and add `Author.books` as the inverse side.

**`Author.java`**

```java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@Entity
@Table(name = "authors")
public class Author {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    @OneToMany(mappedBy = "author")
    private List<Book> books = new ArrayList<>();

    protected Author() {}

    public Author(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name");
        }
        this.name = name.trim();
    }

    public Long getId() { return id; }
    public String getName() { return name; }

    public List<Book> getBooks() {
        return Collections.unmodifiableList(books);
    }

    public void addBook(Book book) {
        if (book == null) throw new IllegalArgumentException("book");
        book.setAuthor(this);
    }

    public void removeBook(Book book) {
        if (book != null && book.getAuthor() == this) {
            book.setAuthor(null);
        }
    }

    // Only called from Book.setAuthor() to keep both sides consistent.
    void attachBook(Book book) {
        if (!books.contains(book)) books.add(book);
    }

    void detachBook(Book book) {
        books.remove(book);
    }
}
```

**`Book.java`**

```java
import jakarta.persistence.*;

@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "author_id")
    private Author author;

    protected Book() {}

    public Book(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title");
        }
        this.title = title.trim();
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public Author getAuthor() { return author; }

    public void setAuthor(Author newAuthor) {
        if (this.author == newAuthor) return;

        Author oldAuthor = this.author;
        this.author = newAuthor; // FK owning side.

        if (oldAuthor != null) {
            oldAuthor.detachBook(this);
        }
        if (newAuthor != null) {
            newAuthor.attachBook(this);
        }
    }
}
```

In the code above, `Book.setAuthor()` is the central point for synchronizing both sides. This example **allows books without an author** (the `author_id` foreign key is nullable), so `removeBook()` simply removes the link without deleting the `Book` record.

If business rules require a book to **always have an author**, you need to change the mapping to `optional = false`/`nullable = false` along with a DB constraint, and replace `removeBook()` with an appropriate behavior such as **transferring to another author** or **deleting the book** per business policy. Do not both forbid a `NULL` foreign key and provide a "remove link" operation that sets `author = null` while expecting flush to always succeed.

### Navigating After Bidirectional Mapping

```java
Author author = entityManager.find(Author.class, 1L);

for (Book book : author.getBooks()) {
    System.out.println(book.getTitle());
}

Book book = entityManager.find(Book.class, 101L);
System.out.println(book.getAuthor().getName());
```

Both navigation paths now exist in Java. The database may still only need:

```text
authors(id, name)
books(id, title, author_id → authors.id)
```

**Adding `Author.books` does not automatically create a reverse foreign key in the `authors` table.** `mappedBy = "author"` tells the provider that the association on `Author.books` is the inverse side of the `Book.author` property.

## 5. Distinguishing Navigation Direction from the Owning Side

This is the most important point when working with bidirectional relationships.

### 5.1. What Is the Owning Side?

JPA needs to determine which side **defines and controls mapping the association** to a foreign key column or join table. That side is the *owning side*.

With the `Author`–`Book` example:

```text
Author.books
    @OneToMany(mappedBy = "author")
           │
           │ inverse side
           ▼
Book.author
    @ManyToOne
    @JoinColumn(name = "author_id")
           │
           │ owning side
           ▼
books.author_id → authors.id
```

In a bidirectional one-to-many/many-to-one mapping, the **`@ManyToOne` side is the owning side** according to the standard JPA model. The `@OneToMany(mappedBy = "...")` side is the inverse side.

### 5.2. `mappedBy` References the Java Property Name

Correct example:

```java
// In Author:
@OneToMany(mappedBy = "author")
private List<Book> books;

// In Book:
@ManyToOne
@JoinColumn(name = "author_id")
private Author author;
```

In `mappedBy = "author"`, the string `author` is **Book's field/property name**, not the column name `author_id` and not the table name `authors`.

Incorrect example:

```java
@OneToMany(mappedBy = "author_id") // Wrong if Book has no author_id property.
private List<Book> books;
```

If an incorrect property name is referenced, the provider may report a mapping error when booting the persistence unit.

### 5.3. Having Two Sides Does Not Mean Having Two Owning Sides

Do not declare both sides as two independent relationships if the intent is a single bidirectional association.

Confusing example:

```java
// In Author:
@OneToMany
@JoinColumn(name = "author_id")
private List<Book> books;

// In Book:
@ManyToOne
@JoinColumn(name = "author_id")
private Author author;
```

This **is not** the standard way to declare a bidirectional `mappedBy` association. Both mappings provide column ownership information and can lead to configuration conflicts, unintended SQL writes, or provider interpretations that do not match intent.

The safe approach is to specify explicitly:

```java
// Inverse side:
@OneToMany(mappedBy = "author")
private List<Book> books;

// Owning side:
@ManyToOne
@JoinColumn(name = "author_id")
private Author author;
```

### 5.4. Owning Side Differs from "Domain Owner"

In Domain-Driven Design, an aggregate root can govern the business operations for creating/deleting child entities. That **does not force** the aggregate root to be the owning side of the foreign key in JPA.

For example, `Order` is an aggregate root and has an `addLine()` method, yet in the bidirectional `Order`–`OrderLine` association, the `order_lines.order_id` column is still usually mapped by `OrderLine.order` on the `@ManyToOne` side.

**Domain ownership, object navigation, and JPA mapping ownership are three distinct concepts.**

## 6. Why Must Both Sides Be Synchronized in Memory?

The JPA provider manages synchronizing persistent state with the database, yet **there is no general contract that it will automatically fix every Java reference on the inverse side immediately after you change the owning side**.

Suppose:

```java
Book book = entityManager.find(Book.class, 101L);
Author oldAuthor = book.getAuthor();
Author newAuthor = entityManager.find(Author.class, 2L);

book.setAuthor(newAuthor); // If this is a setter that only assigns the field.
```

If the setter only runs `this.author = newAuthor`, then `oldAuthor.getBooks()` may still contain `book` in the loaded object graph; `newAuthor.getBooks()` may also not yet contain `book`.

The owning side `Book.author` has changed, so the database can be updated properly after `flush`. However, **the object graph in memory is inconsistent**:

```text
book.author = newAuthor

oldAuthor.books still has book      ← out of sync
newAuthor.books does not have book  ← out of sync
```

Conversely, if you only do:

```java
newAuthor.getBooks().add(book);
```

without setting `book.author = newAuthor`, changing the **inverse side** is not the standard way to update the `books.author_id` foreign key.

### The Helper Method Rule

The standard solution is to place association mutation logic in a method that consistently manages both sides, such as `Book.setAuthor()` in the example above, or `Author.addBook()` delegating back to `Book.setAuthor()`.

An author-transfer flow can be depicted as:

```text
author2.addBook(book)
        │
        ▼
book.setAuthor(author2)
        │
        ├── oldAuthor.books.remove(book)
        ├── book.author = author2
        └── author2.books.add(book)
                 │
                 ▼
Consistent object graph
                 │
                 ▼
JPA flushes association via owning side
                 │
                 ▼
books.author_id = author2.id
```

Helper methods must avoid calling each other in infinite recursion. Separating internal `attachBook()/detachBook()` methods in the example only modifies the collection, while `setAuthor()` coordinates the entire process.

**Note on `equals()`:** the example uses `List.contains()` and `List.remove()`; if an entity has a custom `equals()/hashCode()`, ensure identity rules do not produce unexpected results. When entities appear across multiple persistence contexts, reference comparison `==` also does not replace business/primary key identity comparison. The helpers above assume operating on instances within the same managed object graph.

## 7. How Is a Unidirectional One-to-Many Different?

Just because an author has many books does not require declaring both directions. You can have `Author` hold the `books` collection while `Book` does not know `Author`.

Example:

```java
@Entity
@Table(name = "authors")
public class Author {
    @Id
    private Long id;

    @OneToMany
    private List<Book> books = new ArrayList<>();

    protected Author() {}

    public List<Book> getBooks() { return books; }
}

@Entity
@Table(name = "books")
public class Book {
    @Id
    private Long id;

    protected Book() {}
}
```

This is a **unidirectional `@OneToMany`**: from `Author` to `Book`. There is no `Book.author`.

### 7.1. Default Schema May Use a Join Table

With a unidirectional `@OneToMany` **without `@JoinColumn` configured**, JPA typically maps the relationship through a **join table** per the specification's default rules:

```text
authors                  author_books             books
  id ────────────────── author_id
                          book_id ──────────────── id
```

Actual table and column names depend on naming strategies/configuration; `author_books` is only an illustrative name.

A corresponding schema might include:

```sql
CREATE TABLE authors (
    id BIGINT PRIMARY KEY
);

CREATE TABLE books (
    id BIGINT PRIMARY KEY
);

CREATE TABLE author_books (
    author_id BIGINT NOT NULL REFERENCES authors(id),
    book_id   BIGINT NOT NULL REFERENCES books(id),
    CONSTRAINT uq_author_books_book UNIQUE (book_id)
);
```

The unique constraint on `book_id` in the example reflects that each `Book` belongs to only one `Author` in a one-to-many relationship, though default DDL details depend on the provider and schema generation. In real systems, create appropriate keys/constraints and manage migrations.

**Important scenario:** converting one-to-many from unidirectional to bidirectional **does not necessarily mean just adding a field**. If the old unidirectional mapping used a join table while the new bidirectional mapping uses the `books.author_id` foreign key, schema and data must be migrated.

### 7.2. Unidirectional One-to-Many Can Also Use a Child-Table Foreign Key

If you want to keep the foreign key on `books`, you can declare `@JoinColumn` on the collection side:

```java
@Entity
public class Author {
    @Id
    private Long id;

    @OneToMany
    @JoinColumn(name = "author_id")
    private List<Book> books = new ArrayList<>();

    protected Author() {}
}

@Entity
public class Book {
    @Id
    private Long id;

    protected Book() {}
}
```

Here, the relationship **remains unidirectional** because `Book` has no `author`; the `@JoinColumn` annotation merely specifies where the link is stored. `Author.books` is the side controlling the association in this unidirectional mapping.

Illustrative schema:

```text
authors(id)
books(id, author_id → authors.id)
```

Structurally, the tables may resemble the schema of a bidirectional `Author.books ↔ Book.author` relationship, yet the object API and mapping ownership remain different.

**Practical consequence:** unidirectional one-to-many with a foreign key on the child table may cause the provider to issue extra `UPDATE` statements or use a different SQL operation order, depending on key generation strategies and implementation. Do not assume the SQL count is identical to the bidirectional approach just because the schema looks the same; inspect actual SQL when performance matters.

## 8. Unidirectional and Bidirectional One-to-One Relationships

A one-to-one relationship is commonly seen between `UserAccount` and `UserProfile`. It can also be mapped unidirectionally or bidirectionally.

### 8.1. Unidirectional: Account Knows Profile

```java
@Entity
public class UserAccount {
    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "profile_id", unique = true)
    private UserProfile profile;

    protected UserAccount() {}

    public UserProfile getProfile() { return profile; }
}

@Entity
public class UserProfile {
    @Id
    private Long id;

    protected UserProfile() {}
}
```

Here, only `account.getProfile()` exists. `UserProfile` has no `getAccount()`.

A relational schema could be:

```text
user_account(id, profile_id UNIQUE → user_profile.id)
user_profile(id)
```

`unique = true` expresses uniqueness in mapping metadata; an actual unique constraint in the database is needed to protect data against other write paths.

### 8.2. Bidirectional: Profile Also Knows Account

We add the inverse side:

```java
@Entity
public class UserProfile {
    @Id
    private Long id;

    @OneToOne(mappedBy = "profile")
    private UserAccount account;

    protected UserProfile() {}

    public UserAccount getAccount() { return account; }

    void setAccountInternal(UserAccount account) {
        this.account = account;
    }
}
```

In `UserAccount`, the owning side remains `profile` with `@JoinColumn`:

```java
@OneToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "profile_id", unique = true)
private UserProfile profile;

public void setProfile(UserProfile newProfile) {
    if (this.profile == newProfile) return;

    UserProfile previous = this.profile;
    this.profile = newProfile;

    if (previous != null && previous.getAccount() == this) {
        previous.setAccountInternal(null);
    }
    if (newProfile != null) {
        newProfile.setAccountInternal(this);
    }
}
```

This helper example assumes `newProfile` is not already linked to another account. Production code must enforce the invariant "a profile belongs to only one account", handling old links and DB constraints when transferring a profile from another account instead of allowing inconsistent states. An application might enforce `newProfile.getAccount() == null` or build a controlled replace/transfer operation.

For one-to-one relationships, **the side with the foreign key/`@JoinColumn` is usually the owning side**, while the side using `mappedBy` is the inverse side. Do not assume the side with a field named "account" is always the owning side; inspect the actual mapping.

### 8.3. Shared Primary Key and `@MapsId`

One-to-one can also be designed so two entities share a primary key via `@MapsId`. In that case, determining the owning side and ID generation rules depends on the specific mapping. This is a different schema variant from `profile_id UNIQUE`; the distinction between **unidirectional/bidirectional still concerns navigation properties in Java**, regardless of how relationship keys are represented.

## 9. Unidirectional and Bidirectional Many-to-Many Relationships

Suppose a `Student` can enroll in many `Course`s and each `Course` has many `Student`s.

### 9.1. Unidirectional Many-to-Many

Only `Student` knows the list of courses:

```java
@Entity
public class Student {
    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "student_courses",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id")
    )
    private Set<Course> courses = new HashSet<>();

    protected Student() {}
}

@Entity
public class Course {
    @Id
    private Long id;

    protected Course() {}
}
```

The database uses a join table:

```sql
CREATE TABLE student_courses (
    student_id BIGINT NOT NULL REFERENCES students(id),
    course_id  BIGINT NOT NULL REFERENCES courses(id),
    PRIMARY KEY (student_id, course_id)
);
```

Table names `students` and `courses` in the SQL are illustrative; entities can use `@Table(name = "...")` to fix corresponding names. The join table stores pairs of keys, not a list of objects in a single cell.

### 9.2. Bidirectional Many-to-Many

Add `Course.students` as the inverse side:

```java
// In Student — owning side:
@ManyToMany
@JoinTable(
    name = "student_courses",
    joinColumns = @JoinColumn(name = "student_id"),
    inverseJoinColumns = @JoinColumn(name = "course_id")
)
private Set<Course> courses = new HashSet<>();

// In Course — inverse side:
@ManyToMany(mappedBy = "courses")
private Set<Student> students = new HashSet<>();
```

Here, **one side is chosen as the owning side**, and the other uses `mappedBy`. With many-to-many, there is no "the many side is the owner" rule because **both sides are many**; the development team must explicitly pick one side to own the join table mapping.

Note that `mappedBy = "courses"` is the field name in `Student`.

Example helper to synchronize both sides:

```java
// In Student:
public void enroll(Course course) {
    if (course == null) throw new IllegalArgumentException("course");
    if (courses.add(course)) {
        course.attachStudent(this);
    }
}

public void withdraw(Course course) {
    if (course != null && courses.remove(course)) {
        course.detachStudent(this);
    }
}

// In Course (package-private helpers):
void attachStudent(Student student) {
    students.add(student);
}

void detachStudent(Student student) {
    students.remove(student);
}
```

Usage:

```java
student.enroll(course);
student.withdraw(course);
```

`Set` requires stable `equals()/hashCode()` aligned with entity identity. Specifically, if the hash code relies on a DB-generated ID assigned after `persist()`, an element's hash may change after already being placed in a `HashSet`. When designing JPA entities with `Set`, establish a consistent equality strategy to avoid collection bugs. The example above focuses on synchronizing relationship directions; it does not prescribe a single equality strategy for every project.

### 9.3. Do Not Arbitrarily Cascade Remove in Many-to-Many

`Student` and `Course` usually have independent lifecycles. Withdrawing should delete **the link in the join table**, not delete the `Course` record that many other students still use.

Therefore, do not mechanically attach `cascade = CascadeType.REMOVE` or `CascadeType.ALL` to `@ManyToMany`. Distinguish:

- **Deleting the link** `student_courses(student_id, course_id)`.
- **Deleting the Course entity** from the `courses` table.

These two operations have completely different business meanings.

If enrollment has its own data such as `enrolledAt`, `grade`, or `status`, you should usually model **Enrollment** as a separate entity with two `@ManyToOne` relationships rather than using bare `@ManyToMany`. Bidirectional or unidirectional models can still be decided on those associations.

## 10. Cascade and Orphan Removal Do Not Determine Relationship Direction

Two concepts easily mixed up with unidirectional/bidirectional are **cascade** and **orphan removal**.

- `cascade` controls entity lifecycle operations such as `PERSIST`, `MERGE`, and `REMOVE` propagating to related entities per mapping.
- `orphanRemoval = true` indicates that a child entity removed from an exclusively owned relationship can be deleted when the provider synchronizes state per JPA rules.
- **Unidirectional/bidirectional** only describes navigation directions in the object model.

Complete order example:

```java
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public void addLine(OrderLine line) {
        if (line == null) throw new IllegalArgumentException("line");
        if (line.getOrder() != null) {
            throw new IllegalStateException("Line already belongs to an order");
        }
        lines.add(line);
        line.attachTo(this);
    }

    public void removeLine(OrderLine line) {
        if (line != null && lines.remove(line)) {
            line.detach();
        }
    }
}

@Entity
public class OrderLine {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    protected OrderLine() {}

    public PurchaseOrder getOrder() {
        return order;
    }

    void attachTo(PurchaseOrder order) {
        this.order = order;
    }

    void detach() {
        this.order = null;
    }
}
```

In this example, it is assumed `OrderLine` is a child entity belonging to `PurchaseOrder`'s lifecycle, and removing it from `lines` means **deleting the order line** rather than keeping an unattached order line. `orphanRemoval = true` matches that assumption. If the relationship is just a changeable reference where the child entity must continue to exist, `orphanRemoval` may be inappropriate.

`cascade = ALL` on `PurchaseOrder.lines` can be used even though the collection side is the **inverse side** of the bidirectional relationship. Cascade rules **do not turn that side into the owning side** of the foreign key. Thus, keep the two concepts separate: who holds the foreign key, and which lifecycle operations propagate.

## 11. `mappedBy` Is Not Equivalent to `@JoinColumn`

Direct comparison:

| Annotation | Placed where? | Main meaning |
| --- | --- | --- |
| `@JoinColumn(name = "author_id")` | Side defining the foreign key column/relationship per mapping | Links to the SQL column named `author_id` |
| `@OneToMany(mappedBy = "author")` | Inverse side of a bidirectional relationship | Points to the association property `Book.author` on the owning side |
| `@OneToOne(mappedBy = "profile")` | Inverse side of one-to-one | Points to the property `UserAccount.profile` |
| `@ManyToMany(mappedBy = "courses")` | Inverse side of many-to-many | Points to the collection `Student.courses` on the owning side |
| `@JoinTable(...)` | Owning side of a relationship using a join table | Describes the join table and referencing columns |

Easy-to-remember distinction:

- `@JoinColumn` is about **data linkage in the schema**.
- `mappedBy` is about **the name of a relationship property in Java**, indicating two mapped sides belong to the same association.
- `mappedBy` does not determine whether a relationship is "lazy-loaded", does not replace cascade, and is not a foreign key name.

For a `@ManyToOne` relationship, the many side is the owning side and `mappedBy` is not used on the `@ManyToOne` annotation. The corresponding `@OneToMany` side typically declares `mappedBy`.

## 12. How Do One-Sided and Two-Sided Associations Affect API Design?

A good design question is: **Which use cases actually need to navigate from B back to A?**

Book domain example:

- Book detail screen needs the author's name: `Book.author` is enough.
- Author screen needs a list of books: you can choose bidirectional `Author.books` or a repository query by `authorId`.
- Paginated search for books by author: querying `SELECT b FROM Book b WHERE b.author.id = :id` can be simpler than loading all of `author.books`.
- Admin UI needs to edit a book's author: the owning side `Book.author` remains the source for updating the foreign key.

In many applications, **bidirectional mapping is not needed just to support reverse queries**. Repositories/JPQL can easily retrieve data in a direction without a corresponding Java getter.

### When Unidirectional Is Usually Enough

- Business logic mainly goes from child entity to parent entity, such as `Invoice.customer`.
- You want to avoid object models with circular references or massive collections.
- Reverse querying is only needed on a few screens/reports and can use dedicated queries.
- Separating aggregate boundaries; you do not want the parent entity navigating directly to the entire set of child entities.
- You want simpler mappings and relationship update methods.

### When Bidirectional Is Useful

- Business logic frequently traverses the relationship from both sides **within the same object graph**.
- An aggregate root manages child entities through a collection like `order.addLine()`.
- Helper methods are needed to clearly express link/unlink operations between two entities.
- The relationship has an element count and lifecycle suitable for management as a collection.
- Bidirectional navigation makes domain code clearer than multiple independent queries.

Whichever option you choose, evaluate the impact of fetch plans and transactions. Adding a collection to a class does not mean you should load the entire collection when handling an entity.

## 13. Navigation Direction Does Not Determine Fetching Strategy

The following factors are distinct:

1. **Direction:** does object A have field B?
2. **Ownership:** which side manages the association in the SQL mapping?
3. **Fetch strategy:** when loading A, should B be loaded immediately or deferred?
4. **Transaction boundary:** when is the persistence context still active?
5. **Cascade:** do lifecycle changes on A propagate to B?

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Author author;
```

remains **unidirectional** if only `Book` has the `author` field; conversely, a bidirectional collection:

```java
@OneToMany(mappedBy = "author", fetch = FetchType.LAZY)
private List<Book> books;
```

does not become "less bidirectional" just because the data is lazily loaded.

Regarding traditional JPA defaults:

| Relationship type | Default fetch |
| --- | --- |
| `@ManyToOne` | `EAGER` |
| `@OneToOne` | `EAGER` |
| `@OneToMany` | `LAZY` |
| `@ManyToMany` | `LAZY` |

Defaults are not performance advice for every use case. `EAGER` can issue extra queries or load unnecessary data; `LAZY` depends on the provider and persistence context boundaries. When relational data is explicitly needed, JPQL `JOIN FETCH`, entity graphs, or DTO projections can be used.

### The N+1 Problem

Example:

```java
List<Author> authors = entityManager.createQuery(
    "SELECT a FROM Author a", Author.class
).getResultList();

for (Author a : authors) {
    System.out.println(a.getBooks().size());
}
```

With a bidirectional relationship and a lazy collection, the code above can trigger one query for authors plus many queries for `books`. Adding a navigation direction makes code **easier to access data**, yet it can also hide I/O costs in Java.

One solution depending on the use case is an aggregate query:

```java
List<Object[]> counts = entityManager.createQuery(
    "SELECT a.id, COUNT(b) FROM Author a " +
    "LEFT JOIN a.books b GROUP BY a.id",
    Object[].class
).getResultList();
```

If a screen only needs book counts, an aggregate query avoids loading every `Book` object. With collection fetch joins and pagination, also watch out for SQL row multiplication and provider limitations.

**Neither navigation direction guarantees better performance solely based on the number of getters.** Performance depends on query shape, indexes, data, provider, and how associations are used within transactions.

## 14. JSON Serialization and Circular References in Bidirectional Relationships

Returning JPA entities directly from a REST API can cause reference cycles in bidirectional relationships:

```text
Author
  books[0]
    author
      books[0]
        author
          ...
```

A serializer may run into recursion, huge payloads, lazy loading errors, or inadvertently expose more data than intended in the API.

Example to avoid by default:

```java
@GetMapping("/authors/{id}")
public Author getAuthor(@PathVariable Long id) {
    return authorRepository.findById(id).orElseThrow();
}
```

Using `@JsonIgnore`, `@JsonManagedReference`/`@JsonBackReference`, or other Jackson configurations **is not a JPA rule**; it is an API-layer serialization mechanism. It can resolve some cases, yet easily couples the API model to the ORM.

A generally cleaner direction is creating DTOs tailored to endpoint needs:

```java
public record BookView(Long id, String title) {}

public record AuthorView(
    Long id,
    String name,
    List<BookView> books
) {}
```

The repository/service fetches required data and maps it to DTOs. Then JSON will not navigate back from `BookView` to `AuthorView`; the response structure is intentional.

In domain objects, `toString()` and `equals()/hashCode()` must also be careful with bidirectional relationships. Logging or comparing entities should not inadvertently traverse large collections, trigger lazy queries, or cause infinite loops.

## 15. Do Not Confuse Changing a Collection with Changing the DB

Suppose the mapping is:

```java
// In Author:
@OneToMany(mappedBy = "author")
private List<Book> books;

// In Book:
@ManyToOne
@JoinColumn(name = "author_id")
private Author author;
```

The following snippet only edits the inverse side:

```java
author.getBooks().add(book);
```

If `book.author` is not updated, the provider **does not have to treat that operation alone as updating the foreign key** of a bidirectional association. This is a very common bug because the Java collection changed, leading the author to think the data will be saved.

Conversely:

```java
book.setAuthor(author);
```

if this setter updates the owning side, it can change the foreign key on flush, yet `author.books`'s object graph may still be inaccurate if the setter does not synchronize the collection.

Perform updates via a helper:

```java
author.addBook(book);
```

with an implementation updating **both sides** as in the Section 4 example. Providing a public API that lets callers mutate the collection directly can break invariants; returning an unmodifiable view is one way to restrict it, while JPA can still access the persistent field per the mapping.

### `flush()` and `clear()` Do Not Replace Helpers

`flush()` synchronizes the persistence context with the database; it has no contract to automatically repair inverse collections left inconsistent by Java code. `clear()` detaches entities in the current persistence context; upon reloading, the provider can restore state from the DB, yet using clear as a "fix" does not solve the design flaw in association updates.

### Bulk Updates Can Bypass the Managed Object Graph

Suppose you execute:

```java
entityManager.createQuery(
    "UPDATE Book b SET b.author = :newAuthor WHERE b.id = :bookId"
).setParameter("newAuthor", newAuthor)
 .setParameter("bookId", 101L)
 .executeUpdate();
```

Bulk JPQL updates follow their own rules and **do not automatically synchronize all currently loaded managed instances**. If a `Book` or `Author.books` is already loaded, they may retain stale state until refreshed/cleared or persistence context boundaries are redesigned. This is even more critical with bidirectional relationships, as multiple in-memory representations need to stay consistent.

## 16. Unidirectional vs. Bidirectional Does Not Determine How Many Relationships SQL Tables Have

The same domain rule "each Book belongs to one Author" offers the following choices:

| Object mapping | Example properties | Typical schema |
| --- | --- | --- |
| Unidirectional `ManyToOne` | `Book.author` | FK `books.author_id` |
| Default unidirectional `OneToMany` | `Author.books` | Join table connecting `authors` and `books` |
| Unidirectional `OneToMany` with `@JoinColumn` | `Author.books` | FK `books.author_id` |
| Bidirectional `OneToMany`/`ManyToOne` | `Author.books` and `Book.author` | FK `books.author_id` |
| Unidirectional `ManyToMany` | `Student.courses` | Join table `student_courses` |
| Bidirectional `ManyToMany` | `Student.courses` and `Course.students` | Also join table `student_courses` |

This table shows you cannot rely solely on "unidirectional" or "bidirectional" to determine table count or foreign key count. You must also consider **the relationship type** and mapping-control annotations.

In particular, when refactoring:

```text
Author.books (unidirectional @OneToMany)
            ↓
Author.books + Book.author (bidirectional)
```

check whether the existing schema uses a **join table** or a **foreign key on books**. If the relationship is migrated from a join table to a foreign key, association data must be migrated accordingly. Simply adding `mappedBy` and a Java property may not be compatible with the legacy database.

## 17. Combining with Entity Identity and Collections

Bidirectional relationships often contain entity collections, which rely on how Java compares elements.

### 17.1. `List` and `Set` Differ

- `List<Book>` allows positional elements; `List.contains()` usually relies on `equals()` to find elements.
- `Set<Book>` uses `equals()/hashCode()` to determine membership and uniqueness under Java semantics.
- The database enforces duplicates using `PRIMARY KEY`/`UNIQUE` and actual constraints, **not** Java's `equals()` method.

If an entity's `hashCode()` changes when its DB-generated ID is assigned, an entity already inside a `HashSet` can exhibit unpredictable behavior during remove/contains. Therefore, collection choice and equality strategy must align with the entity lifecycle.

### 17.2. Do Not Equate Java References with Database Identity

Within the same persistence context, JPA maintains one managed entity instance per corresponding identity under entity management rules. However, across different contexts, the same DB row can be represented by two distinct Java objects.

Example:

```java
Book fromContextA = emA.find(Book.class, 101L);
Book fromContextB = emB.find(Book.class, 101L);

// Two objects can have different references despite the same primary key.
boolean sameReference = fromContextA == fromContextB;
```

When designing bidirectional sync helpers, operate on instances with clear lifecycles; avoid arbitrarily attaching a detached entity from one context into a managed collection of another context without understanding `merge` and cascade rules.

### 17.3. Do Not Assume Table Ordering in Collections

`List<Book>` does not mean SQL automatically preserves order if the schema lacks a position column or the query lacks `ORDER BY`. Use an appropriate mechanism like `@OrderBy` (sorts by property) or `@OrderColumn` (stores position) as needed.

Unidirectional or bidirectional direction does not determine collection ordering.

## 18. Common Bug Patterns When Writing Bidirectional Relationships

### Mistake 1: `mappedBy` Uses a SQL Column Name

Wrong:

```java
@OneToMany(mappedBy = "author_id")
private List<Book> books;
```

Correct when `Book`'s field is named `author`:

```java
@OneToMany(mappedBy = "author")
private List<Book> books;
```

### Mistake 2: Updating Only the Inverse Side

Wrong intent:

```java
author.getBooks().add(book);
// book.author is unchanged.
```

Use a helper ensuring both the owning side and inverse collection are updated.

### Mistake 3: Declaring Both Sides as Owning Mappings

Avoid using `@JoinColumn` on both sides with the intent of mapping a single bidirectional association. Identify one owning side and use `mappedBy` on the inverse side.

### Mistake 4: Helpers Calling Each Other Infinitely

Example:

```java
// In Author:
void addBook(Book b) {
    books.add(b);
    b.setAuthor(this);
}

// In Book:
void setAuthor(Author a) {
    author = a;
    a.addBook(this); // Calls back, potentially infinite recursion.
}
```

Design one coordinating method; the remaining internal methods should only update the collection/reference without looping back.

### Mistake 5: Forgetting to Remove When Transferring an Entity to a New Owner

If a book belonged to author A and moves to B, remove it from `A.books` and add it to `B.books`, while setting `book.author = B`. Only adding to B can leave the book in both collections in memory.

### Mistake 6: Using `orphanRemoval` When Only Unlinking Is Intended

`orphanRemoval = true` can delete the child entity instead of just setting the foreign key to `NULL`. Use it only when the child entity's lifecycle truly belongs to the corresponding owner.

### Mistake 7: Using Cascade Remove on Many-to-Many

Deleting a `Student` should not also delete shared `Course`s. Deleting a relationship differs from deleting an entity.

### Mistake 8: Exposing Bidirectional Entities Directly as JSON APIs

Easily causes circular references, unintended lazy data loading, and leaks persistence structure. Use-case DTOs are generally safer and clearer.

### Mistake 9: Thinking `LAZY` or `EAGER` Determines Relationship Direction

Fetch type only dictates loading plans; direction decides which Java properties allow navigation.

### Mistake 10: Ignoring Migrations When Switching Unidirectional to Bidirectional

If the existing unidirectional mapping uses a join table while the bidirectional mapping uses an FK on the child table, the database may require schema changes and data migration; you cannot assume editing two classes is enough.

## 19. Case Studies: Choosing the Right Relationship

### Exercise 1: Identifying Unidirectional

Given two classes:

```java
@Entity
public class Invoice {
    @Id
    private Long id;

    @ManyToOne
    private Customer customer;

    protected Invoice() {}
}

@Entity
public class Customer {
    @Id
    private Long id;

    protected Customer() {}
}
```

**Question:** What relationship is this? Can you retrieve a customer's invoices?

**Hint:** This is a unidirectional `Invoice → Customer`. Class `Customer` has no `getInvoices()`, yet you can query `Invoice` by `customer.id`. There is no need to add a bidirectional association just to display an invoice list on a screen.

### Exercise 2: Identifying the Owning Side

Given:

```java
// Department:
@OneToMany(mappedBy = "department")
private List<Employee> employees;

// Employee:
@ManyToOne
@JoinColumn(name = "department_id")
private Department department;
```

**Question:** Which side determines updates to `employees.department_id`?

**Answer:** `Employee.department` is the owning side. `Department.employees` is the inverse side thanks to `mappedBy = "department"`. Modifying the collection without synchronizing `employee.department` is not the standard way to update the foreign key.

### Exercise 3: Choosing `mappedBy`

```java
// Customer:
@OneToMany(mappedBy = "???")
private List<Address> addresses;

// Address:
@ManyToOne
@JoinColumn(name = "customer_id")
private Customer owner;
```

**Question:** What replaces `???`?

**Answer:** `"owner"`, because that is the association field name in `Address`. Do not use `"customer_id"` since that is the SQL column name.

### Exercise 4: Bidirectional References in Two Classes with Wrong Mapping

```java
// Order:
@OneToMany
private List<OrderLine> lines;

// OrderLine:
@ManyToOne
private Order order;
```

**Question:** Why should this not be assumed to be a standard bidirectional association?

**Hint:** The two sides are not linked with `mappedBy`. The provider may treat them as separate association mappings, generating link structures or updates contrary to intent. With foreign key `order_lines.order_id`, change `Order.lines` to `@OneToMany(mappedBy = "order")` and keep `@ManyToOne` on `OrderLine.order`.

### Exercise 5: Course Enrollment with Grades

`Student` has many `Course`s; each `Course` has many `Student`s. The relationship also has `enrolledAt`, `grade`.

**Question:** Should you use bidirectional `@ManyToMany` directly to store grades?

**Hint:** Usually create an `Enrollment` entity containing `student`, `course`, `enrolledAt`, and `grade`. You can add `Student.enrollments` or `Course.enrollments` collections where use cases require navigation; neither side is forced to have a collection.

### Exercise 6: Finding Why a Foreign Key Did Not Update

Inside a transaction:

```java
Author author = em.find(Author.class, 1L);
Book book = em.find(Book.class, 101L);

author.getBooks().add(book);
em.flush();
```

Mapping is `@OneToMany(mappedBy = "author")` on `Author.books` and `@ManyToOne` on `Book.author`.

**Question:** Why might `books.author_id` remain unchanged?

**Answer:** `Author.books` is the inverse side. Simply adding to the collection does not set `book.author`; you must call a helper that updates the association on the owning side and synchronizes the object graph.

### Exercise 7: Evaluating Performance

A list page only needs `Author.name` and book count, yet code calls `author.getBooks().size()` for hundreds of authors.

**Question:** Should you immediately switch from bidirectional to unidirectional?

**Hint:** Not necessarily. First inspect actual SQL and consider an aggregation/projection query to fetch counts in bulk. Direction does not completely dictate performance.

## 20. Relationship Design Checklist Before Writing Annotations

For a pair of related entities, walk through these questions:

1. **What is the cardinality?** One-to-one, one-to-many, many-to-one, or many-to-many?
2. **Which direction(s) do use cases need to navigate?** Only A → B, only B → A, or both?
3. **Where will the schema store the link?** Foreign key on which table, or is a join table needed?
4. **Which side owns the mapping?** If bidirectional, which Java property does `mappedBy` on the inverse side point to?
5. **What are the lifecycles of the related entities?** Are `cascade` or `orphanRemoval` needed?
6. **Is unlinking allowed?** Is the foreign key nullable; if not, does removing the link transfer ownership or delete the entity?
7. **How is the object graph kept consistent?** Are there `add/remove/set` helpers updating both sides?
8. **What queries do use cases need to load data?** Are there risks of N+1, huge collections, or pagination issues?
9. **Does API output need DTOs?** Avoid accidentally serializing reference cycles.
10. **If changing an existing mapping, what migrations are needed?** Check join tables, foreign keys, constraints, indexes, and historical data.

A good design choice is one **sufficient for business needs and consistent with the schema**, rather than trying to add associations on both classes just to feel "more complete".

## 21. Summary Through a Consistent Example

Consider the `Book` and `Author` relationship:

**Unidirectional:**

```java
// Only Book has the association:
@ManyToOne
@JoinColumn(name = "author_id")
private Author author;
```

Java reading:

```text
Book → Author
```

Data:

```text
books.author_id → authors.id
```

**Bidirectional:**

```java
// Book — owning side:
@ManyToOne
@JoinColumn(name = "author_id")
private Author author;

// Author — inverse side:
@OneToMany(mappedBy = "author")
private List<Book> books = new ArrayList<>();
```

Java reading:

```text
Book ↔ Author
```

Data remains:

```text
books.author_id → authors.id
```

**When changing a book's author:**

```java
book.setAuthor(newAuthor);
```

with a setter/helper updating `oldAuthor.books`, `book.author`, and `newAuthor.books` in memory. JPA synchronizes the link through the **owning side** when the persistence context flushes inside a transaction.

The same foreign key can support **two navigation directions in Java**. That is the distinction between relational data structure, association direction in the object model, and JPA mapping ownership.

## Conclusion

A **unidirectional relationship** has a navigation property from one side; a **bidirectional relationship** allows traversing from both sides in the object graph. Bidirectional does not mean the database stores two different relationships: when mapped correctly, two Java properties can point to **a single foreign key or a single join table**.

With bidirectional mappings, it is crucial to identify the **owning side** and the **inverse side**. `@JoinColumn` or `@JoinTable` describes how the link is stored; `mappedBy` identifies the inverse side using the Java property name. Changing only the inverse side is not the standard way to update the database link, and changing only the owning side can leave in-memory collections/references inconsistent without helper methods.

When choosing between unidirectional and bidirectional, base your decision on **business navigation needs, entity lifecycles, existing schema, and data querying patterns**. Always ask: **"Who needs to navigate to whom in Java, which side actually manages the foreign key, and how will a relationship-changing operation keep both the object graph and the database consistent?"**. Answering these three questions is the foundation for designing correct, maintainable JPA relationships.
