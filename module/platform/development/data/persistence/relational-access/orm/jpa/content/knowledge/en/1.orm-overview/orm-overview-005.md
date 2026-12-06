# Distinguishing JPA, Hibernate, JDBC, and Spring Data JPA

In a Java application, the same operation—such as saving a book to a relational database—can be written using JDBC, JPA, Hibernate, or Spring Data JPA. These four names frequently appear together, yet they **do not sit at the same abstraction layer**: JDBC is the API for interacting with a database via SQL statements; JPA (now Jakarta Persistence) is the standard specification for object-oriented data management; Hibernate ORM is a popular ORM implementation and also a JPA provider; and Spring Data JPA helps build the repository layer on top of JPA in the Spring ecosystem.

What matters is understanding **who defines the contract, who executes it, who reduces application boilerplate**, and when developers must proactively write SQL.

## 1. First: What Problem Does ORM Solve?

Java applications organize data as objects, whereas relational databases store information in tables, rows, and columns linked by foreign keys. The difference between these two models is commonly called the *object–relational impedance mismatch*.

Suppose a book management system has a table:

~~~sql
CREATE TABLE books (
    id BIGINT PRIMARY KEY,
    title VARCHAR(255) NOT NULL
);
~~~

In Java, a book is represented by a class:

~~~java
public class Book {
    private Long id;
    private String title;

    // Constructor, getters, setters...
}
~~~

Without ORM, developers must write code converting each column from a `ResultSet` into Java attributes, and converting attributes back into SQL parameters when writing data. ORM lets you declare the mapping `Book ↔ books`, `id ↔ id`, `title ↔ title`, thereby supporting querying, change tracking, and object lifecycle management.

However, ORM **does not eliminate** the need to know SQL, primary keys, foreign keys, indexes, transactions, or how the database executes queries. It merely provides an abstraction layer to handle much of the repetitive work.

## 2. Top-Down View: Where Do the Four Technologies Sit?

A common Spring Boot setup has the following call flow:

~~~text
                  Java Business Code
                         |
               Spring Data JPA          (optional)
           Repository / JpaRepository
                         |
                Jakarta Persistence
              JPA API / EntityManager  (standard contract)
                         |
                   Hibernate ORM
              JPA provider / ORM engine
                         |
                        JDBC
             Driver / Connection / SQL
                         |
                Relational Database
~~~

You can write an application going directly from business code to `EntityManager` without Spring Data JPA; call Hibernate's proprietary `Session` API without going through the JPA API; or use JDBC directly without ORM. In a typical relational ORM setup, Hibernate still uses JDBC and the appropriate driver underneath to communicate with the database.

The following table distinguishes their roles:

| Technology | Nature | Common APIs | Primary Responsibility | Implements ORM Itself? |
|---|---|---|---|---|
| **JDBC** | Standard Java API for relational data access | `DataSource`, `Connection`, `PreparedStatement`, `ResultSet` | Sends SQL, retrieves results, controls connection-level transactions | No |
| **JPA / Jakarta Persistence** | Standard specification and API for persistence/ORM | `@Entity`, `EntityManager`, JPQL, Criteria API | Specifies how entities are mapped, queried, and lifecycle-managed | No; requires a provider to execute |
| **Hibernate ORM** | ORM framework; a JPA provider | `Session`, `SessionFactory`; also supports `EntityManager` | Maps and manages entities, generates/executes SQL, dirty checking, caching... | Yes |
| **Spring Data JPA** | Library in Spring Data built on JPA | `Repository`, `JpaRepository`, `@Query` | Reduces repository boilerplate, derives queries from method names, supports paging/sorting | No; requires a JPA provider |

**JPA is not synonymous with Hibernate.** JPA is the standard contract; Hibernate is one implementation of that contract. Other providers, such as EclipseLink, can also implement JPA. **Spring Data JPA does not replace Hibernate either**: it typically uses Hibernate underneath in default Spring Boot configurations, but can work with another JPA provider.

> On naming: JPA originally stood for *Java Persistence API*. After moving to Jakarta EE, the specification is officially named **Jakarta Persistence**, though calling it "JPA" remains very common. Modern projects use the `jakarta.persistence.*` package; older code and documentation may use `javax.persistence.*`. The two package groups belong to different API generations and cannot be mixed arbitrarily in the same configuration.

## 3. JDBC: Writing SQL and Mapping Data Explicitly

JDBC is the closest option to the database among the four technologies. The application prepares SQL, binds parameters, executes it, reads results, and maps them into appropriate objects manually.

Example reading a book by `id`, assuming `dataSource` is configured and `BookRow` is a DTO:

~~~java
public record BookRow(long id, String title) {}

public BookRow findBook(long id) throws SQLException {
    String sql = "SELECT id, title FROM books WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                return null;
            }
            return new BookRow(
                result.getLong("id"),
                result.getString("title")
            );
        }
    }
}
~~~

Here:

1. `DataSource` supplies a `Connection`; real applications typically use a connection pool.
2. `PreparedStatement` passes parameters via binding, helping avoid concatenating user values directly into SQL.
3. `ResultSet` holds result rows; the developer decides how to map them into objects.
4. `try-with-resources` closes resources properly; if `Connection` comes from a pool, `close()` normally returns the connection to the pool.

If an operation requires multiple SQL statements to succeed or fail together, JDBC can control transactions at the connection level:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // Execute multiple INSERT / UPDATE statements on the same connection.
        connection.commit();
    } catch (SQLException | RuntimeException ex) {
        connection.rollback();
        throw ex;
    }
}
~~~

JDBC **does not by default** build relationships between objects, track which attributes changed, or generate `INSERT`/`UPDATE` statements from entities. In return, the developer has direct control over SQL statements, making it well suited for specialized queries or bulk data processing.

## 4. JPA: Standard Specification for Entities and Persistence Context

JPA defines *how a Java application talks to the persistence layer using an entity model*. Core components include:

- **Entity**: an object mapped to persistent storage, typically declared with `@Entity`, `@Id`, `@Column`, and relationship annotations.
- **EntityManager**: the standard API to `persist`, `find`, `remove`, `merge`, and create queries.
- **Persistence context**: the set of managed entities within a given scope. For each entity identifier, the context manages a consistent object instance.
- **JPQL and Criteria API**: ways to express queries based on Java entities and attributes rather than relying entirely on table/column names.
- **Transaction and flush**: define mutation boundaries and when state in the context is synchronized to the database.

### 4.1. Mapping an Entity

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Column;

@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 255)
    private String title;

    protected Book() {} // No-arg constructor for JPA

    public Book(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }
}
~~~

This entity snippet illustrates the declaration; the `books` table needs a primary key generation mechanism compatible with `GenerationType.IDENTITY` in the database in use. The initial schema in section 1 only illustrates structure and does not show database-specific auto-generation syntax.

### 4.2. Working via EntityManager

The example below uses `EntityManager` in *resource-local transaction* mode to clarify JPA's role. In a Spring application, transactions are usually managed via `@Transactional` rather than calling `getTransaction()` directly as shown here.

~~~java
EntityManager em = entityManagerFactory.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Book book = em.find(Book.class, 10L);
    if (book == null) {
        throw new IllegalArgumentException("Book not found");
    }

    book.setTitle("Java Persistence");
    // No need to call an update(...) method.

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

When `em.find(...)` returns a *managed entity*, the provider checks for modifications (*dirty checking*) and synchronizes them into appropriate SQL statements during flush. Flushing usually occurs before or at commit, though SQL execution timing also depends on flush strategy, operation type, and provider. **Flush does not mean commit either**: SQL already sent can still be rolled back if the transaction has not committed.

Not every entity is managed. An object just created with `new` is *new/transient*; after `persist`, it becomes managed. An entity separated from the persistence context is *detached*; you must understand `merge` semantics to synchronize state from a detached object. An entity marked for deletion is in the *removed* state within the context.

### 4.3. How Does JPQL Differ from SQL?

~~~java
List<Book> books = em.createQuery(
        "SELECT b FROM Book b WHERE b.title LIKE :pattern",
        Book.class)
    .setParameter("pattern", "%Java%")
    .getResultList();
~~~

In JPQL, `Book` is the **entity name** and `b.title` is the **Java attribute**, rather than table/column names as in SQL. The provider translates the query into appropriate SQL. JPA also allows executing native SQL when needed, though native queries depend on the schema and potentially database-specific syntax.

JPA standardizes the API, yet **a standard API does not run on its own**. An application needs Hibernate, EclipseLink, or an equivalent provider to actually map entities and interact with the database.

## 5. Hibernate: The ORM Engine Implementing JPA

Hibernate ORM is the framework that performs the heavy lifting of ORM: reading mapping metadata, managing entity state, generating SQL, performing load/persist/update/delete, supporting lazy loading, caching, and various optimizations.

When using Hibernate as a JPA provider, business code may import only `jakarta.persistence.*`. Hibernate sits behind `EntityManager` and supplies the runtime behavior. When Hibernate-specific capabilities are needed, an application can also use native APIs such as `Session` and `SessionFactory`:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Book book = session.get(Book.class, 10L);
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }

        book.setTitle("Hibernate ORM");
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

`Session` is Hibernate's native API; `EntityManager` is JPA's standard API. When Hibernate is the provider, the two APIs offer corresponding capabilities, and the Hibernate API can be accessed from `EntityManager` via `unwrap(...)` when truly needed. However, **writing code coupled to Hibernate APIs reduces provider independence**.

Hibernate does not mean "never write SQL". Applications can still use HQL, JPQL, native SQL, and other query tools. Hibernate also does not guarantee every generated query is optimal: developers must inspect actual SQL, evaluate query counts, indexes, and execution plans when necessary.

## 6. Spring Data JPA: Reducing Repository Boilerplate in Spring Applications

When using JPA alone, many DAO/repository classes repeat operations such as finding by primary key, saving, deleting, pagination, and building simple queries. **Spring Data JPA** provides a model where you declare repository interfaces and it generates the required implementation at runtime.

~~~java
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface BookRepository extends JpaRepository<Book, Long> {
    List<Book> findByTitleContainingIgnoreCase(String keyword);
}
~~~

You do not need to write implementation classes for `findById`, `findAll`, `save`, `deleteById`, or the derived query method `findByTitleContainingIgnoreCase` above. Spring Data JPA parses the method name and works with the JPA provider to execute the query.

Example service using the repository:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookService {
    private final BookRepository books;

    public BookService(BookRepository books) {
        this.books = books;
    }

    @Transactional
    public void rename(Long id, String newTitle) {
        Book book = books.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Book not found"));

        book.setTitle(newTitle);
        // Managed entity will be synchronized when the transaction flushes/commits.
    }
}
~~~

Key distinctions to note:

- `@Transactional` here is provided by **Spring Transaction Management**; it manages the transaction boundary for the service. This annotation is not an exclusive feature of Spring Data JPA.
- `JpaRepository.save(entity)` does not guarantee an SQL `INSERT` executes immediately. Spring Data JPA determines whether an entity is new or existing to invoke the appropriate JPA operation; SQL may be deferred until flush, with exceptions depending on key generation strategy and provider.
- When queries grow complex, you can use `@Query`, `Specification`, Criteria API, custom repository implementations, or native SQL. Spring Data JPA does not forbid writing manual queries.

In a typical Spring Boot project, the `spring-boot-starter-data-jpa` dependency bundles Spring Data JPA and a default JPA provider (usually Hibernate), along with required integration components. The application still needs connection settings and a JDBC driver matching the DBMS.

**Do not confuse Spring Data JPA with Spring JDBC or Spring Data JDBC:** Spring JDBC (e.g., `JdbcTemplate`) reduces JDBC boilerplate; Spring Data JDBC has its own repository model and does not use JPA persistence contexts or Hibernate the way Spring Data JPA does.

## 7. Same Feature, Four Perspectives

Requirement: "Rename the book with `id = 10`".

| Approach | What Does the Developer Typically Write? | Who Manages Object ↔ SQL Conversion? |
|---|---|---|
| JDBC | `UPDATE books SET title = ? WHERE id = ?`; bind parameters, check affected rows | The application code itself |
| JPA | `em.find(Book.class, 10L)` then `book.setTitle(...)` in a transaction | The JPA provider, e.g., Hibernate |
| Hibernate native | `session.get(Book.class, 10L)` then `book.setTitle(...)` in a transaction | Hibernate |
| Spring Data JPA | `repository.findById(10L)` then mutate the entity in a transaction | Spring Data JPA calls JPA; the provider executes ORM |

Important observation: using Spring Data JPA **does not remove** JPA and Hibernate from the underlying layers. Using JPA with Hibernate also usually **does not remove** JDBC from the database access layer.

### Transactions and SQL Execution Timing

With direct JDBC, the developer chooses the SQL and controls transactions via `Connection` (or lets the framework manage them). With JPA/Hibernate, changes on managed entities are tracked in the persistence context and typically sent to the database on flush. Spring Data JPA assists repository calls, while transaction management in Spring applications is usually handled by Spring Transaction Management.

Therefore, do not equate the following steps:

- **Mutating a Java attribute**: data in memory has changed.
- **Flush**: the ORM synchronizes changes as SQL statements sent to the database.
- **Commit**: the transaction is durably confirmed; before commit it can be rolled back.

Certain `persist`/`save` calls can cause SQL to execute earlier, especially when a primary key must be obtained from the database; do not rely on the assumption that "all SQL runs strictly at commit time".

## 8. When to Choose Which Technology?

These are not four mutually exclusive choices. You choose **which API layer to code against**, then configure the underlying components accordingly.

| Context | Suitable Direction | Reason |
|---|---|---|
| Need specialized SQL, heavy use of DBMS-specific features, or row-by-row control | JDBC, often via Spring JDBC/`JdbcTemplate` if using Spring | Explicit SQL, easy to control execution path |
| Non-Spring application needing entity models and standardized ORM | JPA with a provider like Hibernate | Standard API with persistence context, relationships, and dirty checking |
| Need specialized functionality not provided by standard JPA | Hibernate native API when necessary | Direct access to provider-specific capabilities |
| Spring application with CRUD, search, and pagination over relational entities | Spring Data JPA + JPA provider | Concise repositories, strong Spring integration |
| Complex reporting queries or high-volume batching inside a JPA app | Combine JPA with native SQL/JDBC where appropriate | Keep ORM for core domain logic and explicitly optimize critical query paths |

There is no rule saying "ORM is always slower than JDBC" or "Spring Data JPA is always faster than JPA". Actual performance depends on SQL count, data fetching strategy, batching, indexes, transaction size, connection pool, and query design. A well-written SQL query can outperform multiple entity accesses; conversely, a properly configured ORM reduces manual bugs and supports building complex business logic.

## 9. Common Misconceptions in Production Work

### "If there is `@Entity`, we're using JPA and don't need Hibernate anymore?"

Incorrect. `@Entity` is metadata per the JPA specification; a JPA provider is needed to process that metadata and execute persistence operations. The provider typically used by Spring Boot projects is Hibernate.

### "Are Hibernate and JPA competing tools?"

Not quite. Hibernate is one of the JPA implementations. When writing code against the JPA API while using Hibernate as the provider, you are **using both JPA and Hibernate**, just in two different roles.

### "Can Spring Data JPA run without a JPA provider?"

No. Spring Data JPA builds its repository layer on top of JPA, so it still needs an appropriate JPA provider and persistence configuration.

### "Does calling `save()` immediately execute an SQL INSERT?"

Not necessarily. `save()` may correspond to `persist` or `merge` depending on entity state. SQL can run at flush or earlier depending on the case; `saveAndFlush()` triggers a flush, which is still not equivalent to committing the transaction.

### "Using ORM means you don't need to worry about N+1 queries?"

On the contrary, ORM can make the **N+1** problem harder to spot: an initial query loads N entities, and accessing a lazy association then triggers N additional queries. Consider fetch joins, entity graphs, batch fetching, or projections as needed. Lazy loading outside an active persistence context/session can fail in Hibernate.

### "With JPA, should ORM auto-generate the production schema?"

ORM can assist creating/updating schemas in development, but production systems should manage schema evolution in a controlled way using migrations such as Flyway or Liquibase and verify them before deployment. Mapping annotations do not replace a migration strategy.

### "Is `@Query` always SQL?"

By default, queries declared in Spring Data JPA `@Query` are **JPQL**. Only when an explicit native mode is enabled (e.g., `nativeQuery = true`) is the content interpreted as native SQL. Entity and attribute names in JPQL differ from table and column names in SQL.

## 10. How to Identify Layers When Reading a Real Project's Codebase

Look for these clues to tell which layer a project is using:

| Seen in Code | What It Usually Indicates |
|---|---|
| `DriverManager`, `DataSource`, `Connection`, `PreparedStatement`, `ResultSet` | Interacting with JDBC |
| `@Entity`, `@OneToMany`, `EntityManager`, `TypedQuery` | Using the JPA model/API |
| `org.hibernate.Session`, `SessionFactory`, Hibernate-specific annotations | Using Hibernate's proprietary API capabilities |
| `JpaRepository<Book, Long>`, `findByTitle...`, `Pageable` | Using Spring Data JPA repositories |
| `@Transactional` on a Spring service | Spring manages transactions; not enough on its own to tell JDBC vs. JPA |

Try answering three scenarios yourself:

1. **A service only calls `bookRepository.findById(id)`, yet `SELECT ... FROM books` appears in logs. Who generated the query?** Spring Data JPA provides the repository call; the JPA provider (usually Hibernate) handles the query, and JDBC sends the command to the database.
2. **You want to run a special SQL statement for bulk updates—must you abandon Spring Data JPA?** No. You can use a native query or a separate JDBC component, provided transactions and entity states are kept consistent.
3. **Can you swap the provider from Hibernate to EclipseLink while keeping `JpaRepository`?** In principle yes, because Spring Data JPA is built on JPA. However, you must reconfigure and retest provider-specific dependencies, dialects, extensions, and actual runtime behavior.

When designing the persistence layer for a Java application, start from requirements: how much direct SQL control is needed, how complex is the entity model, is Spring used, and which tasks need dedicated optimization. From there, decide whether to write code at the JDBC, JPA, Hibernate API, or Spring Data JPA layer; the other layers may still be present within the same application.
