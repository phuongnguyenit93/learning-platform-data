# Mapping a Hierarchy with JOINED in JPA

In object-oriented programming, **inheritance** lets multiple subclasses share attributes and behavior from a parent class. For example, a publishing system has a `Publication` class representing publications in general; two classes `Book` and `Magazine` add information specific to each type.

In Java, the inheritance relationship is easy to express:

```java
public abstract class Publication {
    protected String title;
}

public class Book extends Publication {
    private String isbn;
}

public class Magazine extends Publication {
    private Integer issueNumber;
}
```

However, relational databases do not have an `extends` concept like Java. When persisting these objects into a database using **Jakarta Persistence (JPA)**, you must choose an **inheritance mapping strategy** to represent shared and subtype-specific attributes as tables and columns.

**`InheritanceType.JOINED`** is the strategy in which:

- **One root table** stores the primary key and shared attributes of the hierarchy.
- **Each subclass table** stores attributes specific to that subclass.
- **The primary key of a subclass row is simultaneously a foreign key** referencing the primary key of the root row.
- To construct a full subclass object, JPA usually needs to **combine data from the root table and the subclass table**, via a `JOIN` or an equivalent query plan.

The standout feature of JOINED is **keeping the data structure relatively normalized and avoiding repeating shared columns in every subclass table**, while still allowing JPA to execute polymorphic queries on the superclass. In return, read/write operations may need to work across multiple tables.

This lesson moves from Java models, SQL schemas, annotations, and entity lifecycles to polymorphic queries, constraints, performance, migrations, and common mistakes when implementing JOINED.

## 1. From Java inheritance to relational tables

Suppose an application manages three concepts:

- `Publication`: every publication has `id`, `title`, `publisher`.
- `Book`: in addition to shared info, has `isbn` and `pageCount`.
- `Magazine`: in addition to shared info, has `issueNumber` and `issueDate`.

Class diagram:

```text
                     Publication
                  -----------------
                  id : Long
                  title : String
                  publisher : String
                  version : Long
                         ^
                         |
            +------------+------------+
            |                         |
           Book                    Magazine
       -------------            -------------
       isbn : String            issueNumber : int
       pageCount : int          issueDate : LocalDate
```

Suppose we have data:

```text
Book
  id          = 101
  title       = "Advanced Java"
  publisher   = "Publisher A"
  isbn        = "978-1-2345"
  pageCount   = 420

Magazine
  id          = 102
  title       = "Tech June"
  publisher   = "Publisher B"
  issueNumber = 6
  issueDate   = 2027-06-01
```

With `JOINED`, the data is split into tables:

```text
publications
+-----+----------------+-------------+---------+
| id  | title          | publisher   | version |
+-----+----------------+-------------+---------+
| 101 | Advanced Java  | Publisher A |   0     |
| 102 | Tech June      | Publisher B |   0     |
+-----+----------------+-------------+---------+
      ^                                   ^
      |                                   |
      | PK = FK                           | PK = FK
      |                                   |
books                                 magazines
+----------------+------------+-----------+
| publication_id | isbn       | page_count|
+----------------+------------+-----------+
| 101            | 978-1-2345 | 420       |
+----------------+------------+-----------+

magazines
+----------------+--------------+----------------+
| publication_id | issue_number | issue_date     |
+----------------+--------------+----------------+
| 102            | 6            | 2027-06-01     |
+----------------+--------------+----------------+
```

For a `Book` with ID 101, JPA needs to combine:

1. Row `publications.id = 101` to get the shared data.
2. Row `books.publication_id = 101` to get data belonging only to `Book`.

**There are not two separate identifiers** for a book. `Publication#101` and `Book#101` are not two independent entities needing separate creation; they are **one entity of concrete type `Book`**, whose state is stored across two tables.

## 2. @Inheritance and InheritanceType.JOINED

JPA declares the inheritance strategy at the **root entity** of the hierarchy:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;

@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Publication {
    // Shared attributes and @Id go here.
}
```

Role of the components:

| Component | Role |
| --- | --- |
| `@Entity` | Declares `Publication` as an entity in the persistence model. |
| `@Inheritance` | Declares how entity inheritance is mapped in the hierarchy. |
| `InheritanceType.JOINED` | Chooses the approach using a root table and child tables joined by primary key. |
| `abstract` | Disallows directly calling `new Publication()` in Java; **does not prevent** JPA from querying from the root type. |
| `@Entity` on `Book`, `Magazine` | Declares each concrete subclass as an entity in the same hierarchy. |
| `@Table` | Sets the corresponding table name for each entity class. |
| `@PrimaryKeyJoinColumn` | Optionally declares the subclass table's primary key column referencing the parent table's primary key. |

**Place `@Inheritance` at the root of the hierarchy**; do not scatter different strategies across subclasses of the same hierarchy expecting JPA to stitch them into separate independent models.

### 2.1. Parent @Entity vs. @MappedSuperclass

A parent class annotated with `@Entity` creates an **entity type that can participate in polymorphic queries**, and in JOINED, it has a root table to store shared attributes.

Conversely:

```java
@MappedSuperclass
public abstract class Auditable {
    private java.time.Instant createdAt;
}
```

`@MappedSuperclass` only provides mappings to inheriting entity classes. It **does not become a distinct entity**, has no separate table for `Auditable` itself, and is not a polymorphic root in JPQL like an `@Entity`.

Therefore, if the goal is to have a **root table `publications`** and be able to write `SELECT p FROM Publication p`, `Publication` must be an `@Entity` using `JOINED`, not merely a `@MappedSuperclass`.

A system can combine both: `Publication extends Auditable`, where `Auditable` is a mapped superclass sharing timestamps, and `Publication` is the JOINED entity root. Fields inherited from the mapped superclass are then mapped to the appropriate table according to the entity model.

## 3. Complete example: superclass Publication

We use an illustrative PostgreSQL schema with a `Long` identifier generated by an identity column on the **root table**. Corresponding entity declaration:

```java
package com.example.library;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "publications")
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Publication {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id")
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    @Column(name = "publisher", nullable = false, length = 120)
    private String publisher;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected Publication() {
        // No-arg constructor for JPA.
    }

    protected Publication(String title, String publisher) {
        this.title = title;
        this.publisher = publisher;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public String getPublisher() {
        return publisher;
    }

    public Long getVersion() {
        return version;
    }

    public void rename(String title) {
        this.title = title;
    }
}
```

Points to remember:

- `@Id` and `@GeneratedValue` are declared **once on the root entity**. Subclasses **inherit that identifier**.
- `@Version` on the root entity helps organize optimistic locking for the state of an entity in the hierarchy. It does not create a new ID per table.
- `Publication` is abstract, yet still an `@Entity`. You can query `Publication` to retrieve `Book` or `Magazine` instances.
- `@Inheritance(strategy = JOINED)` sits at the root. Subclasses are mapped into separate tables under this strategy.
- The example picks `IDENTITY` for ID because the PostgreSQL schema later illustrates an identity column. In other projects, you may choose `SEQUENCE` or `AUTO` if the generator, schema, and provider are compatible.

Distinguish **Java state** from **table rows**: a `Book` object holds `title`, `publisher`, `isbn`, and `pageCount` in memory, yet those values are written into different tables.

## 4. Subclass Book and primary key that is also a foreign key

`Book` inherits `Publication`'s attributes and adds its own fields:

```java
package com.example.library;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.PrimaryKeyJoinColumn;
import jakarta.persistence.Table;

@Entity
@Table(name = "books")
@PrimaryKeyJoinColumn(
    name = "publication_id",
    referencedColumnName = "id"
)
public class Book extends Publication {

    @Column(name = "isbn", nullable = false, length = 20)
    private String isbn;

    @Column(name = "page_count", nullable = false)
    private int pageCount;

    protected Book() {
    }

    public Book(
            String title,
            String publisher,
            String isbn,
            int pageCount) {
        super(title, publisher);
        this.isbn = isbn;
        this.pageCount = pageCount;
    }

    public String getIsbn() {
        return isbn;
    }

    public int getPageCount() {
        return pageCount;
    }

    public void changePageCount(int pageCount) {
        this.pageCount = pageCount;
    }
}
```

Here:

- `@Entity` marks `Book` as a concrete entity.
- `@Table(name = "books")` specifies the subclass's own table.
- `@PrimaryKeyJoinColumn(name = "publication_id", referencedColumnName = "id")` states that **the `books.publication_id` column is the key joining to `publications.id`**.
- `Book` **does not declare an additional `@Id` or `@GeneratedValue`**. It uses the ID inherited from `Publication`.
- `title` and `publisher` are not redeclared in `Book`; they are already mapped in the root table.

In the `JOINED` model, the relationship between the two tables is **one-to-one sharing the same identifier**. There is no case where a `Book` has `books.id = 5` while `publications.id = 101` under a second independent ID. Both rows carry the key value 101.

### 4.1. What if @PrimaryKeyJoinColumn is not declared?

`@PrimaryKeyJoinColumn` is usually **optional** if you accept the default column naming convention applied by the provider/JPA for subclasses.

For example:

```java
@Entity
@Table(name = "books")
public class Book extends Publication {
    // Subclass-specific attributes.
}
```

In a simple mapping, the subclass's primary join column usually takes a name matching the parent table's primary key. If the schema already has a `publication_id` column instead of `id`, declare `@PrimaryKeyJoinColumn` explicitly so the mapping matches the real schema.

With a composite root primary key, `@PrimaryKeyJoinColumns` and full mapping of all composite key columns may be needed. This lesson uses a single `Long id` to clarify JOINED principles first.

## 5. Subclass Magazine

`Magazine` adds a different data structure:

```java
package com.example.library;

import java.time.LocalDate;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.PrimaryKeyJoinColumn;
import jakarta.persistence.Table;

@Entity
@Table(name = "magazines")
@PrimaryKeyJoinColumn(
    name = "publication_id",
    referencedColumnName = "id"
)
public class Magazine extends Publication {

    @Column(name = "issue_number", nullable = false)
    private int issueNumber;

    @Column(name = "issue_date", nullable = false)
    private LocalDate issueDate;

    protected Magazine() {
    }

    public Magazine(
            String title,
            String publisher,
            int issueNumber,
            LocalDate issueDate) {
        super(title, publisher);
        this.issueNumber = issueNumber;
        this.issueDate = issueDate;
    }

    public int getIssueNumber() {
        return issueNumber;
    }

    public LocalDate getIssueDate() {
        return issueDate;
    }
}
```

Both `Book` and `Magazine` share:

- **The `publications` table** for `id`, `title`, `publisher`, `version`.
- **The corresponding `books` or `magazines` table** for specialized data.

Java code can use polymorphism:

```java
Publication first = new Book(
    "Advanced Java",
    "Publisher A",
    "978-1-2345",
    420
);

Publication second = new Magazine(
    "Tech June",
    "Publisher B",
    6,
    java.time.LocalDate.of(2027, 6, 1)
);
```

In both cases, the variable has type `Publication` while the actual object has a concrete subclass type. JPA supports this property in both the persistence context and JPQL.

## 6. Designing JOINED tables in SQL

An illustrative PostgreSQL schema corresponding to the annotations above:

```sql
CREATE TABLE publications (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    publisher VARCHAR(120) NOT NULL,
    version BIGINT NOT NULL
);

CREATE TABLE books (
    publication_id BIGINT PRIMARY KEY,
    isbn VARCHAR(20) NOT NULL,
    page_count INTEGER NOT NULL,

    CONSTRAINT fk_books_publications
        FOREIGN KEY (publication_id)
        REFERENCES publications(id)
);

CREATE TABLE magazines (
    publication_id BIGINT PRIMARY KEY,
    issue_number INTEGER NOT NULL,
    issue_date DATE NOT NULL,

    CONSTRAINT fk_magazines_publications
        FOREIGN KEY (publication_id)
        REFERENCES publications(id)
);
```

Each subclass table uses **`publication_id` as both `PRIMARY KEY` and `FOREIGN KEY`**.

Meaning of the two constraints:

1. `PRIMARY KEY(publication_id)` on the child table: there cannot be two `books` rows pointing to the same root row.
2. `FOREIGN KEY(publication_id) REFERENCES publications(id)`: a `books` row cannot exist without its corresponding `publications` row.

The same applies to `magazines`.

Inserting data for a book:

```sql
INSERT INTO publications (id, title, publisher, version)
OVERRIDING SYSTEM VALUE
VALUES (101, 'Advanced Java', 'Publisher A', 0);

INSERT INTO books (publication_id, isbn, page_count)
VALUES (101, '978-1-2345', 420);
```

`OVERRIDING SYSTEM VALUE` here only illustrates explicit ID insertion capability in PostgreSQL; with a `GENERATED BY DEFAULT AS IDENTITY` column, inserting an explicit ID usually does not need this syntax, and if seeding manually you also need to align the identity sequence. In a JPA application, **do not manually run these inserts for each entity**; `persist(book)` coordinates saving both the root and child tables.

In a real database, if IDs are automatically generated sequentially, the business logic can be illustrated as:

```sql
-- Idea: insert into publications to obtain the newly assigned ID,
-- then insert into books with that exact ID in the same transaction.
-- How the ID is retrieved depends on the DBMS/driver/provider.
```

### 6.1. Not two independent primary keys

A mistake is designing:

```sql
CREATE TABLE books (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    publication_id BIGINT REFERENCES publications(id),
    isbn VARCHAR(20) NOT NULL
);
```

This creates **two identifier values**: `books.id` and `books.publication_id`. That resembles a design of two related entities, **not the standard JOINED approach used with a single inherited identity**.

With JOINED, a subclass row is identified by the **same key value** as the superclass row. Even if column names differ, **the values match** and the primary/foreign key relationship must reflect that.

### 6.2. Subtype-specific columns are allowed to be NOT NULL

In the `SINGLE_TABLE` strategy, subtype-specific fields may need to allow `NULL` on rows belonging to other subtypes because all entity types share one table. JOINED moves subtype fields to subclass tables; thus you can declare:

```sql
books.isbn VARCHAR(20) NOT NULL
magazines.issue_number INTEGER NOT NULL
```

A `Magazine` has no row in `books`, so it is not forced to have an `isbn`. This is an advantage of JOINED regarding **nullability constraints for specialized attributes**.

### 6.3. Which constraints are not automatically guaranteed by the three tables?

The PK/FK on `books` and `magazines` guarantee **a child row has a root row** and each child table does not have two rows with the same ID. However, **with just those constraints**:

- The database could still contain a `publications` row without a row in any child table.
- One ID in SQL could appear simultaneously in both `books` and `magazines` if there is no additional safeguard preventing it.

If `Publication` is abstract, these two states **are not valid entity shapes desired by the application**. A JPA provider normally maintains consistency when it persists entities itself, but non-JPA writers, migrations, or manual SQL can still break the invariant.

If the system must strictly enforce subtype exclusivity at the database tier, you must additionally design an appropriate **discriminator, trigger, or data rules**. A discriminator column alone does not automatically create a cross-table constraint ensuring exactly one subtype row exists; the protection level must be specifically designed and verified.

## 7. How does persisting a subclass happen?

Suppose `EntityManager` is inside a transaction and has a new `Book`:

```java
Book book = new Book(
    "Advanced Java",
    "Publisher A",
    "978-1-2345",
    420
);

entityManager.persist(book);
```

Logically, JPA needs to save:

```text
1. INSERT into root table publications
       title      = "Advanced Java"
       publisher  = "Publisher A"
       id         = assigned ID
       version    = initial version value

2. INSERT into child table books
       publication_id = same ID
       isbn           = "978-1-2345"
       page_count     = 420
```

Equivalent illustrative SQL:

```sql
INSERT INTO publications (title, publisher, version)
VALUES (?, ?, ?);

-- After obtaining the publication ID:
INSERT INTO books (publication_id, isbn, page_count)
VALUES (?, ?, ?);
```

The SQL above is illustrative. The provider may use `RETURNING`, JDBC generated keys, sequences, or other mechanisms to retrieve the identifier; exact order and execution timing depend on the key generation strategy and flush.

Crucially, **both save operations belong to the same appropriate transaction**. If inserting the root row succeeds while inserting the child row fails, the transaction must roll back to avoid leaving inconsistent hierarchy data.

### 7.1. Example using EntityManager with RESOURCE_LOCAL

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public final class PublicationWriter {
    private final EntityManagerFactory factory;

    public PublicationWriter(EntityManagerFactory factory) {
        this.factory = factory;
    }

    public Long createBook() {
        EntityManager em = factory.createEntityManager();
        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Book book = new Book(
                    "Advanced Java",
                    "Publisher A",
                    "978-1-2345",
                    420
                );

                em.persist(book);
                tx.commit();

                return book.getId();
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }
}
```

The example assumes an `EntityManagerFactory` is configured with a `RESOURCE_LOCAL` persistence unit and entities are registered. With Jakarta EE/JTA or Spring `@Transactional`, the framework manages transactions instead of calling `EntityTransaction` manually.

**Do not call `persist` separately with another `Publication` object to "create the root row".** JPA receives a `Book` instance, determines its actual type, and handles writing the tables in the hierarchy automatically.

### 7.2. One ID for the entire object

After saving successfully:

```java
Long id = book.getId();
```

That ID works to look up the object by the `Book` type or by the root `Publication` type:

```java
Book bookAgain = entityManager.find(Book.class, id);
Publication publicationAgain =
    entityManager.find(Publication.class, id);
```

If the ID truly belongs to `Book`, both calls can represent the same managed entity, though the declared type of the second variable is `Publication`. Under identity map semantics, a persistence context should not maintain two independent managed entities for the same entity identity in a hierarchy.

You cannot fetch a `Magazine` merely by knowing a `Book`'s ID:

```java
Magazine magazine = entityManager.find(Magazine.class, id);
// If the ID does not belong to Magazine, the result is not a valid Magazine.
```

Do not rely on provider behavior when trying to coerce an ID into the wrong subtype; query the right type and check the result properly.

## 8. Polymorphic queries with JOINED

A major advantage of entity inheritance is **polymorphism**: you can request data at the root type and receive actual subclass instances.

### 8.1. Finding by root type Publication

```java
List<Publication> publications = entityManager.createQuery(
        "SELECT p FROM Publication p ORDER BY p.title",
        Publication.class
    )
    .getResultList();
```

The list can contain both `Book` and `Magazine`:

```java
for (Publication publication : publications) {
    System.out.println(publication.getTitle());

    if (publication instanceof Book book) {
        System.out.println("ISBN: " + book.getIsbn());
    } else if (publication instanceof Magazine magazine) {
        System.out.println(
            "Issue number: " + magazine.getIssueNumber()
        );
    }
}
```

Pattern matching `instanceof` in the example requires a Java version that supports it. If the project uses older Java, you can use traditional `instanceof` and casting.

The provider must determine the **actual entity type** of each row, typically via a discriminator (if present) or combining data from subclass tables. Consequently, root queries can cost more than a simple `SELECT` from a single `publications` table.

### 8.2. Illustrative SQL JOIN

One way SQL can represent a query on the root:

```sql
SELECT
    p.id,
    p.title,
    p.publisher,
    p.version,
    b.isbn,
    b.page_count,
    m.issue_number,
    m.issue_date
FROM publications p
LEFT JOIN books b
    ON b.publication_id = p.id
LEFT JOIN magazines m
    ON m.publication_id = p.id
ORDER BY p.title;
```

Thanks to `LEFT JOIN`, a `Publication` row belonging to `Book` still appears even without a `Magazine` row sharing the same ID, and vice versa.

**This is SQL to explain the principle, not SQL the JPA provider is mandated to emit.** Providers may use discriminators, supplemental queries, subtype optimizations, caches, fetch plans, or different dialect syntax.

Especially when a hierarchy has **many subtypes**, polymorphic queries from the root may have to combine many tables or data sources; this must be considered when designing high-volume read features.

### 8.3. Querying Book directly

If the application only needs books, query the subtype directly:

```java
List<Book> books = entityManager.createQuery(
        "SELECT b FROM Book b WHERE b.pageCount >= :pages",
        Book.class
    )
    .setParameter("pages", 300)
    .getResultList();
```

Conceptual SQL:

```sql
SELECT
    p.id,
    p.title,
    p.publisher,
    p.version,
    b.isbn,
    b.page_count
FROM books b
JOIN publications p
    ON p.id = b.publication_id
WHERE b.page_count >= ?;
```

Subtype queries still need root table data for shared attributes, yet can avoid touching unrelated subclass tables.

### 8.4. TYPE and TREAT in JPQL

JPA supports expressions related to polymorphic types.

Use `TYPE` to select one entity type:

```java
List<Publication> onlyBooks = entityManager.createQuery(
        "SELECT p FROM Publication p WHERE TYPE(p) = Book",
        Publication.class
    )
    .getResultList();
```

`Book` here is the entity name in JPQL per the JPA mapping, not a SQL string literal or the `books` table name. In applications declaring `@Entity(name = "...")`, the JPQL entity name must use the configured name.

Use `TREAT` to access fields existing only on a subclass:

```java
List<Publication> matches = entityManager.createQuery(
        "SELECT p FROM Publication p " +
        "WHERE TREAT(p AS Book).isbn = :isbn",
        Publication.class
    )
    .setParameter("isbn", "978-1-2345")
    .getResultList();
```

`TREAT` allows expressing a type cast in JPQL while querying through the root. If the use case only works with `Book`, querying `Book` directly is usually easier to read:

```java
Book match = entityManager.createQuery(
        "SELECT b FROM Book b WHERE b.isbn = :isbn",
        Book.class
    )
    .setParameter("isbn", "978-1-2345")
    .getResultStream()
    .findFirst()
    .orElse(null);
```

If ISBN must be unique, place a `UNIQUE` constraint on the `books` table and handle the not-found case explicitly. Do not rely on `findFirst()` to mask duplicate data when the schema should only allow one result.

## 9. Discriminator in the JOINED strategy

A **discriminator** is a value used to indicate the subtype of a root row, such as `"BOOK"` or `"MAGAZINE"`. In the `SINGLE_TABLE` strategy, the discriminator is especially critical because all subtypes share one table. With `JOINED`, some providers can infer the subtype from the subclass tables, so **an explicit discriminator column is not always required**.

If you want to declare a discriminator intentionally, you can additionally configure:

```java
@Entity
@Table(name = "publications")
@Inheritance(strategy = InheritanceType.JOINED)
@DiscriminatorColumn(
    name = "publication_type",
    discriminatorType = DiscriminatorType.STRING,
    length = 20
)
public abstract class Publication {
    // @Id, shared attributes...
}
```

Subclasses:

```java
@Entity
@DiscriminatorValue("BOOK")
@Table(name = "books")
public class Book extends Publication {
    // ...
}

@Entity
@DiscriminatorValue("MAGAZINE")
@Table(name = "magazines")
public class Magazine extends Publication {
    // ...
}
```

These examples **illustrate supplementary annotations** for the model above, not declaring duplicate classes with the same names in the same project. When choosing a discriminator, the root table schema needs an appropriate `publication_type` column and legacy data must be handled.

Points to understand:

- `@DiscriminatorColumn` declares the subtype-identifying column; it **does not replace** the primary/foreign key joining tables in JOINED.
- `@DiscriminatorValue` defines the value used for a subclass if a corresponding discriminator mechanism exists.
- The exact effect of discriminators in the JOINED strategy, especially when not explicitly declared, can depend on the provider and version; inspect the actual schema/SQL.
- A discriminator does not automatically create a cross-table constraint guaranteeing that `publication_type = 'BOOK'` always has exactly one row in `books` and no row in `magazines`. If absolute guarantees are required with external non-JPA writers, design corresponding constraints/triggers and write procedures.

**Do not treat a discriminator as a way to switch from JOINED back to SINGLE_TABLE.** Even with a discriminator, `Book`-specific data still resides in `books` and `Magazine`-specific data still resides in `magazines`.

## 10. Adding multiple inheritance levels

JOINED is not limited to one parent class and two direct subclasses. A hierarchy can have multiple levels:

```text
             Publication
                  |
          PrintedPublication
                  |
                 Book
```

Example:

- `Publication`: `id`, `title`.
- `PrintedPublication`: `printEdition`.
- `Book`: `isbn`.

If **all three are `@Entity` in a JOINED system**, the table model normally corresponds to:

```text
publications
    id (PK)
    title

printed_publications
    publication_id (PK, FK -> publications.id)
    print_edition

books
    publication_id (PK, FK -> printed_publications.publication_id)
    isbn
```

A `Book` then has data spread across **three tables**. To instantiate a full Book, the provider needs to coordinate the corresponding tables in the hierarchy.

Intermediate class declaration snippet:

```java
@Entity
@Table(name = "printed_publications")
@PrimaryKeyJoinColumn(name = "publication_id")
public abstract class PrintedPublication extends Publication {
    private Integer printEdition;

    protected PrintedPublication() {
    }

    protected PrintedPublication(
            String title,
            String publisher,
            Integer printEdition) {
        super(title, publisher);
        this.printEdition = printEdition;
    }
}
```

If `Book` extends `PrintedPublication` instead of `Publication` directly, `Book`'s schema and constructors must be adjusted accordingly. This is **a separate variant**, not used simultaneously with the `Book extends Publication` classes from the previous example.

### 10.1. An intermediate @MappedSuperclass is different

If `PrintedPublication` is `@MappedSuperclass` instead of `@Entity`, it has no table of its own. Attributes declared in the mapped superclass are mapped into the appropriate entity tables in the hierarchy. Thus, changing a class from `@Entity` to `@MappedSuperclass` can **change the number of tables and where columns reside**, not just swap a Java annotation.

### 10.2. Depth of the inheritance tree affects SQL

In a deep JOINED inheritance chain:

```text
Root -> Level1 -> Level2 -> ConcreteLeaf
```

the entity at the bottom tier may need data from multiple consecutive tables. If the hierarchy is deep and has many branches, polymorphic queries or updates can become more complex.

Therefore, do not use multi-level inheritance just to reuse a few common fields. For shared values that do not need polymorphic identity, consider `@Embeddable` or `@MappedSuperclass` if it fits the domain.

## 11. Relationships to the root type and polymorphic queries

Another entity can hold a link to `Publication` instead of a specific subclass.

For example, a `reading_list_items` table stores publications users want to read:

```sql
CREATE TABLE reading_list_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    publication_id BIGINT NOT NULL,
    CONSTRAINT fk_reading_list_publication
        FOREIGN KEY (publication_id)
        REFERENCES publications(id)
);
```

Entity:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "reading_list_items")
public class ReadingListItem {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "publication_id", nullable = false)
    private Publication publication;

    protected ReadingListItem() {
    }

    public Publication getPublication() {
        return publication;
    }
}
```

The foreign key `reading_list_items.publication_id` references the **root table `publications`**. This identifier can belong to a `Book` or a `Magazine`.

When accessing:

```java
Publication publication = item.getPublication();
```

the provider needs to represent the association with declared type `Publication` while recognizing the actual subtype when needed. With a LAZY mapping, resolving the subclass or fetching subclass data may require extra queries depending on the provider, proxies, and execution mode.

In this model, `ReadingListItem` does not need two separate foreign key columns `book_id` and `magazine_id`. One foreign key to the root table supports **polymorphic relationships to the entire hierarchy**.

### 11.1. What if the relationship only accepts Book?

If an association is only valid for books, the field can be declared:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "book_id")
private Book book;
```

The foreign key column should be designed to match **`Book`'s table/key** under the JOINED mapping. Depending on the model, it can reference `books.publication_id` rather than relying solely on the root table, enforcing "this is actually a Book" at the database layer.

However, do not guess column names and target constraints across every schema; check the JPA/provider DDL and write consistent migrations.

### 11.2. Cascade does not depend on the inheritance strategy

If `ReadingListItem` has a relationship to `Publication`, using `JOINED` **does not automatically enable cascade PERSIST/MERGE/REMOVE**. Cascade is an option on the association, distinct from the strategy for storing tables of an entity.

For example:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Publication publication;
```

does not cascade operations by default. Deleting a reading list item normally **must not delete the Book or Magazine** referenced by many users. Do not set `CascadeType.REMOVE` just because you think the `books` row depends on the `publications` row under JOINED: that is a relationship between **tables storing the same entity**, not an ownership relationship between two separate business entities.

## 12. UPDATE and DELETE in JOINED

### 12.1. Updating shared attributes

Suppose:

```java
Book book = entityManager.find(Book.class, bookId);
book.rename("Advanced Java - Revised");
```

`title` is declared on `Publication` and mapped to the `publications` table. At flush, the provider may generate a statement similar to:

```sql
UPDATE publications
SET title = ?,
    version = ?
WHERE id = ?
  AND version = ?;
```

Optimistic locking details depend on the provider, yet **the title field does not live in the `books` table**.

### 12.2. Updating subtype-specific attributes

```java
Book book = entityManager.find(Book.class, bookId);
book.changePageCount(450);
```

`pageCount` lives in the `books` table. The provider must synchronize the `books.page_count` column while handling version according to the active optimistic locking model.

SQL might take the form:

```sql
UPDATE books
SET page_count = ?
WHERE publication_id = ?;
```

With `@Version` placed on the root, the provider may need an extra operation against the root table to check/increment version; do not assume changing only a subtype field always produces strictly **one** SQL UPDATE statement.

### 12.3. Deleting a Book

```java
Book book = entityManager.find(Book.class, bookId);
entityManager.remove(book);
```

JPA must remove the entity state from **the corresponding tables**. One possible SQL flow:

```sql
DELETE FROM books
WHERE publication_id = ?;

DELETE FROM publications
WHERE id = ?;
```

Actual order and statement count depend on the schema, foreign keys, provider, and transaction. If the database has `ON DELETE CASCADE`, SQL execution behavior may differ, yet the persistence context and cache must remain consistent.

**Do not delete only the `books` row while leaving `publications` behind** if the goal is to delete the Book entity completely. Both rows together constitute one entity.

### 12.4. Relationships and lifecycles are not the same

In `JOINED`, having two tables does not mean there are two entities to apply `CascadeType.REMOVE` to. `Book` and its inherited `Publication` part are **one entity**, so removing Book handles its tables according to the inheritance mapping.

Conversely, if `Book` has `@OneToMany List<Review>`, the `Review`s are separate entities; deleting reviews along with Book requires cascade/orphanRemoval or explicit business logic.

## 13. Optimistic locking and @Version in a JOINED system

When multiple transactions modify the same entity concurrently, `@Version` can detect updates based on stale state:

```java
@Version
@Column(name = "version", nullable = false)
private Long version;
```

Placing version in `Publication` lets both `Book` and `Magazine` inherit versioning.

Example scenario:

```text
Transaction A                       Transaction B
    |                                   |
Read Book#101, version=0            Read Book#101, version=0
    |                                   |
Change title                        Change pageCount
    |                                   |
Commit succeeds                     Commit on stale version
version -> 1                        -> May encounter optimistic locking conflict
```

Because the same `Book` is an entity with ID 101 and a shared version in the JPA model, changes to root fields and subclass fields both affect the state of **the same entity**.

The provider may use one or more SQL statements to check and increment the version; the API normally reports conflicts via `OptimisticLockException` or a corresponding transaction exception. SQL details should not be hardcoded into business assumptions.

**Do not declare an independent `@Version` on each subclass** as if each table had a separate versioning mechanism for the same entity. When using version mapping, organize it consistently for the hierarchy, typically at the root.

If the business has multiple transactions editing related records concurrently, such as a `ReadingListItem` and a `Book`, `Book`'s version **does not automatically solve all concurrency outside that entity**. Consider transactions and locking across the actual scope of the invariants.

## 14. JOINED and query performance

JOINED has the advantage of data normalization, yet query costs are notable in three cases.

### 14.1. Querying one subtype requires data from multiple tables

To construct a `Book` object with both `title` and `isbn`, the provider normally must combine `publications` and `books`. The database needs to process joins on the keys.

Because both sides join on PK/FK that already have appropriate indexes/constraints, joining a single book by ID is usually quite natural for the optimizer. However, actual cost still depends on table size, indexes, number of subtypes, system load, and execution plans.

### 14.2. Querying from the root can involve many subclasses

`SELECT p FROM Publication p` is a polymorphic query. If the system has 20 subtypes, the provider may need to generate a more complex read plan than reading a single table.

If a screen only needs `title` and `publisher` of 1,000 publications, loading **full entities** can force the provider to process subtype identification and unneeded fields. In some use cases, a **projection** fetching only needed data can be more efficient.

Example JPQL scalar projection:

```java
List<Object[]> rows = entityManager.createQuery(
        "SELECT p.id, p.title FROM Publication p",
        Object[].class
    )
    .getResultList();

for (Object[] row : rows) {
    Long id = (Long) row[0];
    String title = (String) row[1];
    System.out.println(id + ": " + title);
}
```

This is just a minimal data query example, not a guarantee that the provider will never touch subclass tables in every SQL plan.

With modern Java, you can use DTO projections to avoid `Object[]` at the application layer when a more type-safe API is needed.

### 14.3. Queries combining relationships can add complexity

If `Book` also has `@OneToMany List<Review>`, a query fetching Book, Publication fields, and reviews may combine:

- JOINing the root table.
- JOINing the subclass table.
- JOINing the review relationship table or running extra queries to load the collection.

Issues like **N+1**, eager fetching, fetch joins, and pagination still exist just as with ordinary entities; JOINED can add inheritance tables to the query plan.

Do not enable `FetchType.EAGER` by default on every association just to reduce JOINs from inheritance. **Inheritance JOINs** and **association fetching** are two separate concerns.

### 14.4. INSERT, UPDATE, and DELETE also carry multi-table costs

A new Book usually requires at least:

1. Writing the root row.
2. Writing the subclass row.

Deleting a Book also touches both tables, while updating shared/subtype fields can touch one or more tables depending on versioning and the provider.

In a system writing very many entities per second, the number of tables touched can be an important factor. Key generation strategy also impacts batching: `GenerationType.IDENTITY` may require fetching the ID from the root INSERT, whereas `SEQUENCE` may allow pre-allocating IDs to optimize certain operations, depending on the DBMS and provider.

**Do not conclude JOINED is always slow.** When data has many fields belonging only to certain subtypes, separating tables can also reduce irrelevant columns and allow effective per-table indexes and constraints. Decisions should rest on actual workloads and inspecting SQL/query plans.

## 15. Indexes and constraints in JOINED

Important constraints:

- `PRIMARY KEY(publications.id)`.
- `PRIMARY KEY(books.publication_id)`, simultaneously a FK to the root.
- `PRIMARY KEY(magazines.publication_id)`, simultaneously a FK to the root.
- `NOT NULL` for required fields of each subtype.
- `UNIQUE` on values required to be unique per the domain.

Example unique ISBN among books:

```sql
ALTER TABLE books
ADD CONSTRAINT uq_books_isbn UNIQUE (isbn);
```

An index serving frequent queries by ISBN can be created by the database via the unique constraint. For finding magazines by issue number and date:

```sql
CREATE INDEX idx_magazines_issue
ON magazines(issue_number, issue_date);
```

Do not add indexes indiscriminately: write costs and storage space also grow with the number of indexes.

### 15.1. Unique on a shared attribute

If `Publication` has a code shared across all publication types, such as `globalCode`, storing this attribute in the root table lets you place `UNIQUE` **on one table**, applying to both Book and Magazine.

If each subclass keeps the code in its own table, a unique constraint in `books` does not protect `magazines` data. Deciding where shared vs. subtype fields belong must be considered from the domain model onward.

### 15.2. Cross-subtype constraints do not exist automatically

Assuming each `Book` has at most one subclass row, PK already enforces that. However, the constraint "one root ID belongs to strictly one of the two tables `books` or `magazines`" **is not automatically enforced by simple FKs/PKs**.

If data is only written through the JPA provider without mapping bugs, the provider handles entity types by runtime class. If there are other SQL writers, you should have proper rules and controls to prevent:

```text
publications.id = 101
books.publication_id = 101
magazines.publication_id = 101   <-- same root ID appears in two types
```

Do not consider a `CHECK(publication_type IN (...))` constraint on the root table sufficient to prevent inconsistent data between two child tables; that only checks values within one table, without protecting the entire cross-table relationship.

## 16. Comparing JOINED with SINGLE_TABLE and TABLE_PER_CLASS

JPA has three common entity inheritance strategies:

| Strategy | How attributes are stored | Key strengths | Key limitations |
| --- | --- | --- | --- |
| `SINGLE_TABLE` | Entire hierarchy in **one table**; shared and subtype columns sit side by side. | Polymorphic queries can be simple, avoiding JOINs across inheritance tables. | Many columns inapplicable to a subtype must allow NULL; schema gets wide, subtype constraints complex. |
| **`JOINED`** | Root table holds shared fields; each subclass has its own table holding subtype fields; linked via PK/FK. | Relatively normalized, avoids repeating shared columns, easy to set `NOT NULL` for subtype fields. | Loading subtypes and polymorphic queries often coordinate multiple tables; writes/deletes may use multiple SQL statements. |
| `TABLE_PER_CLASS` | Each concrete entity has a table containing both inherited and subtype fields. | Querying concrete subtypes can use a single table without inheritance joins. | Shared fields repeat across tables; root queries may need union; ID/schema management is more complex. |

Example with `Publication`, `Book`, `Magazine`:

**SINGLE_TABLE:**

```text
publications(
  id, publication_type, title, publisher,
  isbn, page_count, issue_number, issue_date
)
```

**JOINED:**

```text
publications(id, title, publisher)
books(publication_id, isbn, page_count)
magazines(publication_id, issue_number, issue_date)
```

**TABLE_PER_CLASS:**

```text
books(id, title, publisher, isbn, page_count)
magazines(id, title, publisher, issue_number, issue_date)
```

The three strategies target the same OO inheritance idea while trading off differently on schemas and SQL. No strategy is always right in every project.

### 16.1. When JOINED usually fits

JOINED is worth considering when:

- Multiple subclasses **genuinely have an is-a relationship** with the root and need polymorphic queries.
- Shared attributes are relatively stable and share the same meaning across all subtypes.
- Each subtype has many subtype-specific fields needing `NOT NULL` or distinct constraints.
- You do not want to repeat all shared fields across concrete subtype tables.
- The database handles JOINs well and the workload accepts the number of tables involved.

### 16.2. When to consider alternatives

You may not want to choose JOINED when:

- The inheritance tree is overly deep with very many subtypes, and most queries read from the root.
- The workload is mainly heavy reporting requiring ultra-simple SQL and very low latency.
- Business types look similar yet **have no true is-a relationship**, merely overlapping a few fields.
- A subtype's data is accessed, authorized, schema-upgraded, and operated completely independently from other subtypes.

In the last case, **composition** with `@Embeddable`, separate entities, or `@MappedSuperclass` may be clearer than inheritance.

## 17. JOINED and @SecondaryTable are not the same

JPA also has `@SecondaryTable` to split **one entity** across multiple tables:

```java
@Entity
@Table(name = "users")
@SecondaryTable(name = "user_profiles")
public class User {
    @Id
    private Long id;

    @Column(table = "user_profiles")
    private String biography;
}
```

Here there is no subclass `UserProfile extends User`. `User` is a single entity stored across two tables.

Comparison:

- **`@SecondaryTable`**: splits **attributes of the same entity class** across multiple tables.
- **`InheritanceType.JOINED`**: splits **shared and specific attributes of multiple entity types in an inheritance hierarchy** across tables.

Both can use PK joins, yet their **design reasons differ**. Do not create a hierarchy just to move a group of rarely used columns to another table; consider a secondary table when appropriate.

## 18. Schema management and migrations with JOINED

In real projects, schemas are usually managed using Flyway, Liquibase, or migration workflows instead of relying entirely on ORM auto-table creation.

### 18.1. Create the root table before child tables

Because `books.publication_id` references `publications.id`, when creating the schema you should:

1. Create the root table `publications`.
2. Create `books` with PK and FK to the root table.
3. Create `magazines` with PK and FK to the root table.
4. Add unique constraints, indexes, and appropriate reference data.

When dropping schemas, the order is usually reversed unless appropriate cascade DDL mechanisms are used.

### 18.2. Adding a new subclass

Suppose you add `AudioBook extends Publication` with `durationMinutes`. In JOINED you may need:

```sql
CREATE TABLE audio_books (
    publication_id BIGINT PRIMARY KEY,
    duration_minutes INTEGER NOT NULL,
    CONSTRAINT fk_audio_books_publications
        FOREIGN KEY (publication_id)
        REFERENCES publications(id)
);
```

And the class:

```java
@Entity
@Table(name = "audio_books")
@PrimaryKeyJoinColumn(
    name = "publication_id",
    referencedColumnName = "id"
)
public class AudioBook extends Publication {
    @Column(name = "duration_minutes", nullable = false)
    private int durationMinutes;

    protected AudioBook() {
    }

    public AudioBook(
            String title,
            String publisher,
            int durationMinutes) {
        super(title, publisher);
        this.durationMinutes = durationMinutes;
    }
}
```

Adding a subclass does not necessarily force modifying any columns on the root table, unless discriminators, constraints, indexes, or shared fields also need changes. This is a benefit of JOINED when a hierarchy gains new subtypes with their own fields.

### 18.3. Migrating data from SINGLE_TABLE to JOINED

If all publications previously resided in one table with a discriminator and subtype columns, moving to JOINED requires planning to **preserve primary keys**:

```text
Old table publications_all
    id, kind, title, publisher, isbn, page_count,
    issue_number, issue_date
                       |
                       v
New table publications
    id, title, publisher
                       |
                       +--> books(publication_id, isbn, page_count)
                       |
                       +--> magazines(publication_id, issue_number, issue_date)
```

Steps typically include:

- Create new tables and PK/FK constraints.
- Copy shared fields into the root table.
- Classify data by subtype to copy subtype fields into the right subclass tables.
- Keep IDs consistent; update the ID generation source if using sequences/identity.
- Repoint foreign keys of other entities to reference the root table where appropriate.
- Synchronize discriminator settings if used.
- Plan deployment/rollback with transactions, maintenance windows, or suitable online migration mechanisms.

**Do not just change `@Inheritance(strategy = JOINED)` and start up against the old SINGLE_TABLE schema expecting JPA to migrate data accurately on its own.** That is a storage model change requiring controlled migration.

### 18.4. Renaming the subclass table's PK column

If the class uses:

```java
@PrimaryKeyJoinColumn(name = "publication_id", referencedColumnName = "id")
```

then the migration must create `books.publication_id`. If the actual table uses `id`, fix the annotation or the schema so they match.

Renaming PK/FK columns can affect indexes, constraints, native queries, views, and other integrations. Do not rename annotations while skipping data migration.

## 19. Common mistakes when using JOINED

### Mistake 1 — Forgetting @Inheritance(strategy = JOINED) on the root

```java
@Entity
public abstract class Publication {
    @Id
    private Long id;
}
```

If the root does not select a strategy, JPA defaults to `SINGLE_TABLE` for entity inheritance per the specification. Thus, merely creating `@Entity` subclasses is not enough to guarantee separate tables per subtype.

### Mistake 2 — Turning the root into @MappedSuperclass yet expecting a root table

`@MappedSuperclass` does not create a polymorphic root entity. If you want `publications` to hold shared fields and `Book`/`Magazine` to join to it via FK/PK, the root must be an `@Entity` in a JOINED system.

### Mistake 3 — Declaring separate @Id on each subclass

```java
// Wrong idea for a JOINED hierarchy:
// Publication already has @Id Long id.
@Entity
public class Book extends Publication {
    @Id
    @GeneratedValue
    private Long bookId;
}
```

A subclass in a hierarchy does not need a JPA primary key distinct from the inherited key. It must use the same ID to join tables.

### Mistake 4 — Creating a new primary key for the subclass table without enforcing a shared PK

If the `books` table has both its own identity `id` and an independent `publication_id` FK, the schema no longer reflects the `JOINED` shared primary key model in use. Make `publication_id` **both PRIMARY KEY and FOREIGN KEY**.

### Mistake 5 — Confusing @PrimaryKeyJoinColumn with an association's @JoinColumn

`@PrimaryKeyJoinColumn` in a hierarchy joins **tables of the same entity via inheritance**. `@JoinColumn` on `@ManyToOne` usually joins **two different entities** in an association.

Do not declare `Book` as `@OneToOne Publication` just to replace `extends Publication` if the domain genuinely needs entity inheritance and polymorphic queries.

### Mistake 6 — Thinking JOINED always requires a discriminator

In JOINED, a discriminator is not strictly mandatory in every mapping/provider. If used, declare and manage the column explicitly, understand how the provider handles it, and do not confuse it with shared PK/FK.

### Mistake 7 — Thinking root queries only read the root table

`SELECT p FROM Publication p` must return objects of the actual subtype. The provider may have to perform extra JOINs or subtype resolution. Do not assume every case executes only a simple `SELECT * FROM publications`.

### Mistake 8 — Thinking persisting Book only inserts into the books table

In JOINED, shared data of Book is stored in `publications`. Persisting a new Book must populate both shared and subtype-specific parts.

### Mistake 9 — Thinking deleting the books row suffices to delete a Book entity

A `Book` entity spans multiple tables. Deleting the entity must handle all rows composing the entity according to the mapping and transaction.

### Mistake 10 — Failing to create proper FKs for subclass tables

If `books.publication_id` lacks a FK to `publications.id`, external writers can create orphan subclass rows. Proper database constraints are needed to protect shared identity.

### Mistake 11 — Assuming FK/PK automatically guarantees strictly one subtype per root

PK/FK on individual child tables does not automatically prevent the same ID from appearing in **two different subclass tables**, or a root having no subclass despite an abstract root. If there are write paths outside JPA, protect invariants with modeling and dedicated data controls.

### Mistake 12 — Treating Hibernate-specific behavior as an absolute JPA rule

Automatic sequence names, subtype resolution mechanisms, SQL JOIN counts, proxies, and batching can differ across providers/versions. Distinguish **JPA contract** from **provider implementation details**.

### Mistake 13 — Making subclass fields nullable because they do not exist on other subtypes

In JOINED, each subtype has its own table, so `books.isbn NOT NULL` creates no trouble for `Magazine`. There is no need to allow NULL on all subtype columns just because the system has multiple subtypes.

### Mistake 14 — Confusing JOINED inheritance with relationship join fetch

`JOINED` in `InheritanceType.JOINED` is an entity inheritance storage strategy. `JOIN FETCH` in JPQL is a tool to load associations in a query. One does not automatically trigger the other or replace `FetchType.LAZY/EAGER` decisions.

### Mistake 15 — Ignoring polymorphic query costs in large hierarchies

Many subtypes and many inheritance levels can generate complex SQL. Monitor high-frequency queries, and use subtype-specific queries or projections if only partial data is needed.

## 20. Guided practice scenarios

### Scenario A — Saving a new Book

The application creates:

```java
Book book = new Book(
    "System Design",
    "Publisher C",
    "978-9-8765",
    580
);

entityManager.persist(book);
```

**Question:** Which rows are needed in the database?

**Explanation:** One `publications` row containing `id`, `title`, `publisher`, `version`; one `books` row with `publication_id` equal to the root ID, `isbn`, and `page_count`. Both belong to the same Book entity.

### Scenario B — Querying Publication

```java
List<Publication> result = entityManager.createQuery(
    "SELECT p FROM Publication p",
    Publication.class
).getResultList();
```

**Question:** Can `Book` and `Magazine` instances be returned?

**Explanation:** Yes. This is a polymorphic query on the entity root. JPA can return actual subtypes based on stored data and hierarchy mapping.

### Scenario C — Changing only ISBN

```java
Book book = entityManager.find(Book.class, id);
// Suppose the entity has a changeIsbn(newIsbn) method.
```

**Question:** Which table does the ISBN field belong to?

**Explanation:** `books`, because `isbn` is declared on the `Book` subclass. If the entity version is managed with `@Version` on the root, the provider must also handle optimistic locking per the entity model, not solely depending on the ISBN column.

### Scenario D — Adding a new subtype

Add `AudioBook` with `durationMinutes`.

**Question:** Is it strictly necessary to add a nullable `duration_minutes` column to the root `publications` table?

**Explanation:** Not with JOINED. You can create an `audio_books` table with a `duration_minutes` column and shared PK/FK to the root.

### Scenario E — An external writer inserts bad data

A script inserts:

```text
publications.id = 50
books.publication_id = 50
magazines.publication_id = 50
```

**Question:** Will simple PK/FK definitely reject this?

**Explanation:** No. Each subclass table only sees one row with ID 50, and both FKs point to a valid root. Separate controls are required if you must guarantee an ID belongs to strictly one subtype.

### Scenario F — Another entity references Publication

`ReadingListItem.publication` has type `Publication`.

**Question:** Which table should the foreign key column point to if it wants to accept any subtype?

**Explanation:** Normally the root `publications` table because every Book/Magazine shares an ID there. When loading the association, JPA resolves the actual subtype according to the mapping.

### Scenario G — Designing data with only two shared fields

A system has 30 distinct document types sharing only `createdAt` and `createdBy`, while all behaviors/queries are completely separate.

**Question:** Is JOINED necessarily the best choice?

**Explanation:** No. If there is no true is-a relationship or no need for polymorphic queries, `@MappedSuperclass` or composition can be simpler with fewer JOINs. Inheritance should not be used merely to reuse a couple of attributes.

## 21. Self-check questions

**1. Where does `InheritanceType.JOINED` store shared and subtype-specific attributes?**

Shared attributes reside in the root entity's table; subtype-specific attributes reside in the corresponding subclass tables. Tables link via primary/foreign keys sharing the same value.

**2. In `books`, is `publication_id` an ID independent from `publications.id`?**

No. It is a shared primary key: the child table's primary key is simultaneously a foreign key referencing the root ID.

**3. Do you need to redeclare `@Id` in `Book extends Publication`?**

No. `Book` inherits its ID from root `Publication`, only adding its own fields and subclass table mapping.

**4. Why can `SELECT p FROM Publication p` cost many JOINs?**

Because querying the root is polymorphic, the provider must identify and build actual subclass types. With JOINED, subclass data lives across multiple separate tables.

**5. What is `@PrimaryKeyJoinColumn` used for?**

To specify the subclass table's primary key column referencing the parent table's primary key, especially when you want a column name different from the default convention.

**6. Does a discriminator replace the shared PK/FK in JOINED?**

No. A discriminator is subtype identification info; the shared PK/FK represents the relationship between rows storing the same entity.

**7. Does `@MappedSuperclass` create a JOINED root table and support `SELECT p FROM Base p`?**

No. `@MappedSuperclass` is not an entity, has no independent table, and is not a polymorphic entity query root.

**8. When deleting a `Book` with `EntityManager.remove()`, which tables must be handled?**

The rows constituting the entity in both `books` and `publications` according to the mapping and transaction. Do not delete from only one table if removing the entire entity.

**9. Why is JOINED more favorable than SINGLE_TABLE when a subclass has required fields?**

Because subtype-specific fields have their own table, allowing `NOT NULL` on that column without forcing other subtypes to supply a corresponding value.

**10. Where does a FK from `reading_list_items` usually point if it wants to reference any Publication type?**

It points to `publications.id` on the root table. JPA handles the subtype of the referenced entity.

**11. When adding a subclass, is creating only the Java class enough?**

Not if the schema is managed by migrations. You must create the subclass table with shared PK/FK and subtype columns, and synchronize JPA configuration and existing data.

**12. Can you rely on an IDENTITY generator on the `books` table to assign a separate new ID for Book?**

Not under the illustrated JOINED model. The generator assigns the ID at the root, and the subclass table uses **the same value**; there is no second independent ID.

## 22. Key takeaways

**`InheritanceType.JOINED` maps an entity hierarchy into multiple tables linked by the same identifier.** The root table contains `@Id` and shared attributes; each subclass table contains its specific attributes; the subclass table's primary key is simultaneously a foreign key to the parent table. A `Book` object can span two or more rows across different tables while remaining **one single entity in JPA**.

Place `@Inheritance(strategy = InheritanceType.JOINED)` on the root entity, mark subclasses with `@Entity`, and use `@PrimaryKeyJoinColumn` if you need to name the join column explicitly. JPA supports polymorphic queries from the root via JPQL and direct subtype queries; the provider performs appropriate data combinations. Do not confuse this mechanism with cascades between entities, `@SecondaryTable`, or `JOIN FETCH` on associations.

JOINED is a suitable choice when you need **true inheritance, polymorphic queries, non-duplicated shared data, and distinct constraints per subtype**. In return, pay attention to **JOINs and SQL statement counts, root-level key generation, PK/FK on child tables, optimistic locking, performance, and migrations**. Designing both the Java hierarchy and the database schema properly keeps saving, reading, updating, and deleting inherited entities consistent.
