# Requirements for a Java Class to Become a Hibernate-Managed Entity

In Java, a class can represent any concept: an order, a customer, a monetary amount, an API response DTO, or a service class. However, **not every class is an entity** for Hibernate to store, read, and track in a relational database.

For a class to become a JPA/Hibernate entity, it must satisfy **class structure requirements**, have an **identifier and mapping metadata**, and be **registered in the persistence model**. Even when a class is already a valid entity, **each specific object is only tracked by Hibernate while it is in the managed state within a persistence context**.

This lesson uses Jakarta Persistence (JPA) with Hibernate ORM. The examples use the `jakarta.persistence.*` namespace commonly seen in Hibernate 6+ and modern Spring Boot applications. Older applications may use `javax.persistence.*`; choose the namespace matching your actual version.

## 1. Distinguishing a Java Class, an Entity Class, and a Managed Entity Instance

Consider a regular class:

~~~java
public class Book {
    private Long id;
    private String title;

    public Book(String title) {
        this.title = title;
    }
}
~~~

The class above only describes a Java data type. Hibernate does not yet have enough information to know that this is an entity, what the primary key is, which table it maps to, and how to instantiate the object.

When adding metadata:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Book {
    @Id
    private Long id;

    private String title;

    protected Book() {
    }

    public Book(Long id, String title) {
        this.id = id;
        this.title = title;
    }
}
~~~

`Book` becomes a valid **entity candidate** with respect to the basic characteristics. However, this class must also be included in a **persistence unit** or the corresponding Hibernate bootstrap mechanism. Finally, an operation such as `find()` or `persist()` places **an instance** under the management scope of an `EntityManager`/`Session`.

| Concept | Example | Meaning |
| --- | --- | --- |
| Regular Java class | `class Book` | Only a Java type definition |
| Entity class | `@Entity class Book` with `@Id`, suitable constructor | Describes an object type with identity that can be relationally mapped |
| Registered/mapped entity | `Book` appears in the factory's metadata | Hibernate knows how to manage and query this class |
| Transient/new instance | `new Book(...)` | New object, not yet managed by a persistence context |
| Managed instance | Instance returned by `em.find()`, or passed to `em.persist()` | Hibernate tracks changes to the object within the current context |
| Detached instance | Entity that was managed, but the context closed or it was detached | Still an object of the entity class, but no longer tracked by the old context |

**"Being an entity" refers to the class and its mapping; "being managed" refers to an object at a point in time.** These two ideas must be kept separate when reading Hibernate errors.

## 2. Core Requirements for an Entity According to Jakarta Persistence

For standard JPA usage, the common requirements are:

1. The class is declared as an entity via `@Entity` or equivalent XML metadata.
2. It has an identifier: a primary key mapped with `@Id`, `@EmbeddedId`, or an appropriate composite key mechanism; the identifier may be inherited from a mapped superclass.
3. It has a **no-argument** constructor with `public` or `protected` visibility.
4. It is a **top-level class** or a **static nested class**. It is not a non-static inner class.
5. The entity class must not be `final`; persistent instance methods and fields according to JPA constraints must also not be `final`.
6. The entity must align with the attribute access mechanism (*field access* or *property access*) used by the metadata.
7. The class must be discovered/recognized by the provider within the scope of the persistence unit being initialized.

Those are the requirements **for the mapping model to be manageable**. To run in practice, the application also needs the JPA/Hibernate dependencies, datasource configuration, matching tables/columns or schema generation mechanism, and proper transactions for write operations.

The JPA standard should be distinguished from Hibernate-specific capabilities: Hibernate may accept some cases that are not fully portable, such as a package-private constructor or certain `final` classes under specific configurations. However, those exceptions can limit proxying/lazy loading and should not be the default pattern when writing JPA applications.

## 3. `@Entity`: Declaring the Class to Be Mapped

The clearest way to declare an entity via annotations:

~~~java
package com.example.library.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "books")
public class Book {
    // @Id, constructor, and attributes will be added below.
}
~~~

- `@Entity` tells the provider that this class represents an entity type with identity.
- `@Table(name = "books")` selects the SQL table. **`@Table` is optional**: if omitted, the provider uses the default table name, which may be affected by a naming strategy.
- A custom entity name can be specified via `@Entity(name = "LibraryBook")`. This name is used in JPQL/HQL; the table name is determined by `@Table`.

Example:

~~~java
@Entity(name = "LibraryBook")
@Table(name = "books")
public class Book {
    // ...
}
~~~

A JPQL query uses the **entity name**:

~~~java
List<Book> books = em.createQuery(
    "select b from LibraryBook b",
    Book.class
).getResultList();
~~~

Meanwhile, direct SQL accesses the **table name**:

~~~sql
SELECT * FROM books;
~~~

### An Entity Defined in XML Does Not Necessarily Require `@Entity`

The Jakarta Persistence specification also supports XML metadata. A class without `@Entity` can still become an entity if it is properly declared in an XML mapping and that mapping is loaded into the persistence unit by the provider.

Therefore, the statement "every entity must have `@Entity` in Java" is not strictly true. **What is required is that Hibernate receives valid entity mapping metadata** from a supported source.

## 4. Every Entity Needs a Stable Identifier

Hibernate must distinguish individual rows of data and recognize when two queries refer to the same entity. Therefore, an entity needs an **identifier** corresponding to the primary key.

Example using a `Long` surrogate key:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

- `@Id`: the attribute participating in the primary identifier.
- `@GeneratedValue`: specifies the key generation strategy; this is a common option, **not a mandatory requirement**. The application can also assign identifiers manually.
- `GenerationType.IDENTITY`: typically uses an identity-generating column in the database; this can affect when Hibernate executes `INSERT` to obtain the ID.

Corresponding illustrative SQL:

~~~sql
CREATE TABLE books (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);
~~~

A `Book` object with `id = 15` can be mapped to the row `books.id = 15`. If there are two `Book` objects with the same key value, Hibernate must respect the identity rule when they appear together in the same persistence context.

### Ways to Declare Keys

| Scenario | Annotation | When to use |
| --- | --- | --- |
| Single key | `@Id` | A single attribute uniquely identifies the entity |
| Auto-generated key | `@Id` + `@GeneratedValue` | The database or provider generates the key |
| Composite key in an ID class | `@EmbeddedId` | Multiple fields form an embedded ID value |
| Composite key with an ID class | `@IdClass` and multiple `@Id` | Composite key mapped via a separate identifier class |
| Key in a mapped superclass | `@Id` in `@MappedSuperclass` parent class | Subclass entities inherit the ID mapping |

You do not need to manually add a new `@Id` to each subclass if the key is already properly inherited from the parent model.

Example of ID inheritance:

~~~java
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.MappedSuperclass;

@MappedSuperclass
public abstract class IdentifiedEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    protected Long id;

    public Long getId() {
        return id;
    }
}
~~~

~~~java
import jakarta.persistence.Entity;

@Entity
public class Category extends IdentifiedEntity {
    private String name;

    protected Category() {
    }

    public Category(String name) {
        this.name = name;
    }
}
~~~

`Category` is an entity; `IdentifiedEntity` is a **mapped superclass** and does not itself become an independent entity that can be queried like `Category`. `Category`'s identifier is provided through the parent class.

**Do not confuse `@Id` with `@Column(unique = true)`.** A unique attribute does not automatically replace the role of an entity identifier. Hibernate's ID and the actual PK/FK constraints in the database need to align with each other.

## 5. No-Argument Constructor for ORM Object Instantiation

Hibernate needs the ability to instantiate objects when reading data from tables or performing internal operations. For a standard JPA entity, the class must have a **no-argument** constructor with `public` or `protected` visibility.

~~~java
@Entity
public class Author {
    @Id
    private Long id;

    private String name;

    protected Author() {
        // Constructor for JPA/Hibernate.
    }

    public Author(Long id, String name) {
        this.id = id;
        this.name = name;
    }
}
~~~

The no-argument constructor **does not have to be public**: `protected` is often preferred to discourage business code from instantiating invalid entities directly.

Java only adds a default no-argument constructor automatically if the class **does not declare any constructor at all**. If you have written:

~~~java
public Author(String name) {
    this.name = name;
}
~~~

then Java does not generate `Author()`. You must explicitly declare a no-argument constructor.

### Inheritance Case

If an entity inherits from a superclass, the constructor call chain must also be valid according to Java rules. The entity's no-argument constructor may call `super()`; the superclass must have a suitable constructor for the code to compile.

In Hibernate, certain mechanisms can instantiate objects using specialized techniques, but relying on them so that the entity no longer meets standard JPA requirements reduces portability and can cause errors when switching providers or proxy generation mechanisms.

## 6. Avoiding `final` for Entities and Persistent Attributes

JPA requires that an entity class not be `final` and not use `final` persistent instance fields or methods. An important technical reason is that Hibernate can often use **proxy subclasses** and bytecode techniques to support data loading and state management.

Example to avoid for JPA entities:

~~~java
@Entity
public final class Book {
    // final class: does not meet standard JPA entity requirements.
}
~~~

For typical entities, prefer:

~~~java
@Entity
public class Book {
    @Id
    private Long id;

    private String title;

    protected Book() {
    }
}
~~~

Related notes:

- Some Hibernate proxy strategies require the ability to subclass the entity and override appropriate methods. `final` can prevent proxies from working and alter lazy loading behavior.
- A Java `record` class is itself `final` and designed with an immutable structure; it is not the typical choice for a JPA entity. A `record` is better suited for DTOs or, in some Hibernate versions, specifically supported value mappings.
- An entity class can be `abstract` if the inheritance model requires it. **Abstract** is not synonymous with **final**.
- An entity should not be an enum or an interface: a JPA entity is a class that can be managed according to the persistence provider's rules.

In projects using Kotlin, data classes are `final` by default; using entities requires paying attention to class-opening plugins and constructors according to Kotlin/JPA conventions. With Java, the simplest approach is to write entities as regular classes.

## 7. Hibernate Must Know How to Read and Write Attributes

An entity can use two main access strategies.

### 7.1. Field Access: Annotations on Fields

~~~java
@Entity
@Access(AccessType.FIELD)
public class Book {
    @Id
    private Long id;

    @Column(nullable = false)
    private String title;

    protected Book() {
    }

    public String getTitle() {
        return title;
    }
}
~~~

With field access, Hibernate reads and writes **directly to fields** according to the metadata. Persistent fields can be `private`; getters and setters are **not a mandatory requirement** for Hibernate to map those fields. Getters and setters remain useful for the application's business API.

If `@Access` is not declared, the placement of `@Id` or `@EmbeddedId` on a field typically determines the corresponding default access mode within the mapping scope.

### 7.2. Property Access: Annotations on Getters

~~~java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
@Access(AccessType.PROPERTY)
public class Magazine {
    private Long id;
    private String name;

    protected Magazine() {
    }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    protected void setName(String name) {
        this.name = name;
    }
}
~~~

With property access, Hibernate interacts through the **getter/setter** of the persistent property. Accessor methods must follow JavaBeans conventions and JPA requirements. Do not place annotations on fields when designing with property access unless `@Access` is explicitly used in the appropriate scope.

| Criterion | Field access | Property access |
| --- | --- | --- |
| Mapping annotation placement | Field | Getter |
| How the provider reads/writes | Directly via field | Via getter/setter |
| Need setters for all persistent fields? | No | Need suitable property update methods |
| Can keep domain API with few public setters? | Convenient | Also possible, but must ensure valid property access |
| Common pitfall | Forgetting `@Transient` on auxiliary fields | Computed getters being treated as persistent properties |

Do not mix annotations on fields and getters arbitrarily. If you want to mix them, declare `@Access` explicitly to eliminate ambiguity.

### Fields That Are Not Persisted

~~~java
@Entity
public class Download {
    @Id
    private Long id;

    private String fileName; // Persistent field under field access.

    @Transient
    private String temporaryDownloadUrl; // Not saved to DB.

    private transient int progressPercent; // Java transient; not persistent.

    private static int activeCounter; // Static field; not persistent.

    protected Download() {
    }
}
~~~

The `@Transient` annotation comes from `jakarta.persistence.Transient`, which is different from Java's `transient` keyword. In common field access cases, both can be used to exclude an attribute from persistent state; `static` is also not per-entity instance data.

## 8. A Complete, Production-Ready Entity Example

A simple `Book` entity with book information, selling price, and key:

~~~java
package com.example.library.domain;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "books")
@Access(AccessType.FIELD)
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    @Column(name = "price", nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    protected Book() {
        // Used by JPA/Hibernate when reconstructing objects.
    }

    public Book(String title, BigDecimal price) {
        changeTitle(title);
        changePrice(price);
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void changeTitle(String newTitle) {
        String value = Objects.requireNonNull(newTitle).trim();
        if (value.isEmpty() || value.length() > 200) {
            throw new IllegalArgumentException("Invalid title");
        }
        this.title = value;
    }

    public void changePrice(BigDecimal newPrice) {
        BigDecimal value = Objects.requireNonNull(newPrice);
        if (value.signum() < 0) {
            throw new IllegalArgumentException("Price must not be negative");
        }
        this.price = value;
    }
}
~~~

This class demonstrates the key characteristics:

- Has `@Entity` and `@Table` defining the entity type and table.
- Has `@Id` and a key generation strategy.
- Has a `protected Book()` constructor.
- Is not `final`; persistent fields are not declared `final`.
- Uses `@Access(AccessType.FIELD)` so Hibernate operates on private fields.
- Has domain methods `changeTitle()` and `changePrice()` protecting application rules.
- Does not require public setters for `id` or every attribute just to satisfy Hibernate.

To illustrate a PostgreSQL schema compatible with the mapping:

~~~sql
CREATE TABLE books (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0)
);
~~~

Database constraints matter because many data write paths may bypass Java checks. `@Column(nullable = false)` describes the mapping and can affect DDL when the provider generates the schema, but actual constraints must be implemented in the database or migrations.

## 9. A Valid Entity Still Needs to Be Registered in the Persistence Unit

A class with `@Entity`, `@Id`, and a constructor is not necessarily managed by the running factory yet.

### 9.1. With Plain JPA: Declaring in `persistence.xml`

Example `src/main/resources/META-INF/persistence.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">

    <persistence-unit name="libraryPU"
                      transaction-type="RESOURCE_LOCAL">
        <provider>
            org.hibernate.jpa.HibernatePersistenceProvider
        </provider>

        <class>com.example.library.domain.Book</class>

        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.postgresql.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:postgresql://localhost:5432/library"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="library_user"/>
            <property name="hibernate.hbm2ddl.auto"
                      value="validate"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

This is an illustrative configuration: the `library` database, connection account, driver, and `books` table must exist; passwords should be passed via an appropriate runtime configuration mechanism, not hardcoded in documentation or repositories.

The `<class>` element explicitly registers `Book`. `<exclude-unlisted-classes>true</exclude-unlisted-classes>` prevents unlisted classes from participating solely through automatic discovery within the corresponding scope.

Creating the factory:

~~~java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("libraryPU");
~~~

In Java SE, the `META-INF/persistence.xml` path must be on the **runtime classpath**. Otherwise, the provider cannot locate the persistence unit by name.

### 9.2. With Spring Boot: Entity Scanning

When using Spring Boot with JPA auto-configuration, entities located in the main application class's package and its subpackages are typically discovered by convention:

~~~text
com.example.library
  LibraryApplication.java
  domain/
    Book.java
~~~

If an entity resides in a package outside the default scope, it can be specified explicitly:

~~~java
@SpringBootApplication
@EntityScan(basePackageClasses = Book.class)
public class LibraryApplication {
    public static void main(String[] args) {
        SpringApplication.run(LibraryApplication.class, args);
    }
}
~~~

This is an illustrative snippet; the corresponding Spring Boot and `Book` imports must be added. `@EntityScan` defines the search scope for **entities**; it does not serve the same purpose as `@ComponentScan` (Spring beans) or `@EnableJpaRepositories` (Spring Data repositories).

### 9.3. With Native Hibernate: `addAnnotatedClass`

If bootstrapping with Hibernate's native API, the class must be added to `MetadataSources`:

~~~java
MetadataSources sources = new MetadataSources(registry)
    .addAnnotatedClass(Book.class);

Metadata metadata = sources.buildMetadata();
SessionFactory sessionFactory = metadata.buildSessionFactory();
~~~

Here `registry` is a `StandardServiceRegistry` that has already been created and configured. Building and closing the registry, factory, and datasource must be managed at the application scope.

Do not confuse:

~~~java
sources.addPackage("com.example.library.domain");
~~~

with automatically registering all entities in a package. `MetadataSources.addPackage(...)` serves package-level metadata, such as annotations declared in `package-info.java`; it **does not replace** `addAnnotatedClass(Book.class)`.

### 9.4. Checking Whether a Class Has Been Recognized by the Factory

Use the JPA Metamodel to inspect which entities are actually registered:

~~~java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("libraryPU");

try {
    for (var entityType : emf.getMetamodel().getEntities()) {
        System.out.println(entityType.getJavaType().getName());
    }
} finally {
    emf.close();
}
~~~

If `Book` is in the metadata, the list will contain:

~~~text
com.example.library.domain.Book
~~~

This checks that **the entity class is present in the factory**; it does not indicate how many book rows exist in the database or which instances are currently managed.

## 10. When Is a Specific Object Managed by Hibernate?

The difference between a **mapped entity class** and a **managed instance** is clearly reflected through the JPA lifecycle.

~~~mermaid
stateDiagram-v2
    [*] --> New: new Book(...)
    New --> Managed: persist(...)
    Managed --> Detached: detach / clear / close context
    Detached --> Managed: merge(...) returns a managed instance
    Managed --> Removed: remove(...)
    Removed --> [*]: flush/commit deletes successfully
~~~

The diagram depicts the typical flow; `merge()` returns the corresponding **managed instance**, rather than mutating the original detached object into a managed one by changing the state of that exact same Java object directly.

| State | Description | Does Hibernate track changes? |
| --- | --- | --- |
| New/transient | Newly created with `new` | No |
| Managed/persistent | Currently belongs to an active `EntityManager` or `Session` | Yes, within the scope of the persistence context |
| Detached | Was managed, but has been detached | No, until merged/handled in a new context |
| Removed | Managed and marked for deletion | Handled as a delete operation upon synchronization |

### From `new` to `persist` and `commit`

Assume the application has initialized `EntityManagerFactory emf` with the `libraryPU` unit. Simple example:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;
import java.math.BigDecimal;

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Book book = new Book(
        "Hibernate Fundamentals",
        new BigDecimal("250000.00")
    );

    // Newly constructed: Hibernate does not manage this instance yet.
    System.out.println(em.contains(book)); // false

    em.persist(book);

    // After persist: the instance belongs to the persistence context.
    System.out.println(em.contains(book)); // true

    tx.commit();
} catch (RuntimeException e) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw e;
} finally {
    em.close();
}
~~~

Key moments to remember:

1. `new Book(...)` only creates an object in the JVM; it does not insert a SQL row.
2. `em.persist(book)` makes the new object managed. Hibernate schedules the insert operation for synchronization; with the IDENTITY strategy, an early `INSERT` may be required to obtain the ID.
3. `flush` synchronizes pending changes to the database, but is not synonymous with commit.
4. `tx.commit()` commits the transaction; if the transaction rolls back, the uncommitted `INSERT` is also reverted.
5. `em.close()` ends the persistence context; Java objects still held in external variables are no longer managed in the closed context.

In the resource-local example above, Hibernate manages write operations within a transaction. With Spring, transaction boundaries are typically placed at the service layer using `@Transactional`, rather than calling `begin()`/`commit()` manually.

### Loading Data with `find`

~~~java
EntityManager em = emf.createEntityManager();
try {
    Book book = em.find(Book.class, 15L);

    if (book != null) {
        System.out.println(em.contains(book)); // true
        System.out.println(book.getTitle());
    }
} finally {
    em.close();
}
~~~

`find()` returns a managed entity if it exists and the context is open; the result may be retrieved from the persistence context before a SQL query is needed. If it does not exist, `find()` returns `null`. A read operation does not automatically commit write operations.

Within the same persistence context, Hibernate/JPA preserves the identity guarantee: the same row and entity type typically correspond to the same managed Java instance. Two different contexts may create **two different Java objects** representing the same SQL row.

### Managed Does Not Mean Data Is Committed

Hibernate can track changes on a managed entity via *dirty checking*:

~~~java
Book book = em.find(Book.class, 15L);
book.changePrice(new BigDecimal("275000.00"));
~~~

If the operation occurs within an appropriate transaction, Hibernate can detect that `price` changed and emit an `UPDATE` on flush. Calling `save()` after every setter of a managed entity is not required. However, if the transaction rolls back, the database data is not committed with the new value.

### Detached State and `merge`

After `em.close()`, the previously loaded instance remains a valid Java object; however, modifying it will not automatically synchronize with the database.

~~~java
Book managedCopy = em.merge(detachedBook);
// managedCopy is the instance managed by the current em.
// detachedBook does not automatically become a managed instance.
~~~

For `merge` to meaningfully persist data, an appropriate context and transaction are required. Do not assume the instance returned by `merge` is the same Java reference as the original object.

## 11. Entities, Value Objects, DTOs, and Regular Classes Differ

Choosing the right class kind is important because **not all data needs an entity with its own identity**.

| Class kind | Has its own JPA identity? | Common usage |
| --- | --- | --- |
| `@Entity` | Yes | Records with an independent lifecycle, managed by EntityManager |
| `@Embeddable` | No independent entity identity | Values embedded into an entity, e.g., an address |
| `@MappedSuperclass` | Not an independent entity | Sharing mapped fields/IDs for entity subclasses |
| DTO/record | No | Transferring data across APIs, returning query results, presentation |
| Service/repository | No | Business processing or data access, not stored as a row itself |

Example of `Address` as an embedded value type:

~~~java
import jakarta.persistence.Embeddable;

@Embeddable
public class Address {
    private String city;
    private String street;

    protected Address() {
    }

    public Address(String city, String street) {
        this.city = city;
        this.street = street;
    }
}
~~~

Entity containing the address:

~~~java
@Entity
public class Customer {
    @Id
    private Long id;

    @Embedded
    private Address address;

    protected Customer() {
    }
}
~~~

`Address` has no primary key of its own; its fields are typically stored in the same row as `Customer`. `@Embedded` comes from `jakarta.persistence.Embedded`.

Example DTO:

~~~java
public record BookResponse(Long id, String title) {
}
~~~

`BookResponse` is appropriate for returning results over an API; do not add `@Entity` just because its fields resemble a SQL table. A DTO can be immutable and lack a no-argument constructor because it does not participate in the entity lifecycle.

## 12. Key Considerations with Proxies and Lazy Loading

Hibernate can use proxies for lazily loaded associations. For example, an invoice with a relation:

~~~java
@Entity
public class Invoice {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    protected Invoice() {
    }
}
~~~

When accessing `invoice.getCustomer()`, Hibernate may return a proxy instead of immediately loading all customer data. Whether proxying works also depends on the class type, methods, bytecode enhancement, and configuration.

Implications for entity design:

- Avoid `final class` and `final` on methods that Hibernate needs to proxy.
- Ensure an appropriate no-argument constructor so the provider can instantiate the object.
- Do not place tasks depending on external services or heavy logic in the no-argument constructor.
- Avoid arbitrarily calling methods that access lazy associations after closing the session; when data needs to be loaded without an active context, a `LazyInitializationException` may occur.
- Do not confuse "the object is a proxy" with "the object is not an entity." A proxy is an implementation technique to represent an entity while loading data.

Not every association or every method uses a proxy; `FetchType.LAZY` itself is a loading strategy hint, and exact behavior must be evaluated according to the actual configuration.

## 13. Common Mistakes When Defining Entities

### 13.1. Missing `@Id`

~~~java
@Entity
public class Product {
    private String sku;
    private String name;

    protected Product() {
    }
}
~~~

Hibernate does not know which attribute is the primary identifier. A key must be declared:

~~~java
@Id
private String sku;
~~~

If `sku` is a business-assigned code, `@GeneratedValue` is not needed; the application must ensure valid, unique, and stable IDs are assigned. If the SKU can change, consider using a surrogate ID and placing a unique constraint on the SKU.

### 13.2. Only Having a Parameterized Constructor

~~~java
@Entity
public class Publisher {
    @Id
    private Long id;

    public Publisher(Long id) {
        this.id = id;
    }
}
~~~

A valid no-argument constructor is missing. Add:

~~~java
protected Publisher() {
}
~~~

If using Lombok `@AllArgsConstructor` or `@Builder`, ensure a no-argument constructor with JPA-compliant visibility is still present (such as configuring `@NoArgsConstructor(access = AccessLevel.PROTECTED)` where appropriate). Avoid using code-generation annotations without understanding the resulting class structure.

### 13.3. Using `final` or `record` as an Entity

~~~java
public record UserRecord(Long id, String email) {
}
~~~

`record` is a useful data type for DTOs, but it does not directly meet standard JPA entity class requirements (`final` nature and constructor/writability). Use a regular class for entities, and use records to carry read data or API responses.

### 13.4. Mixing Up `javax.persistence` and `jakarta.persistence` Imports

A project using modern APIs/providers may not recognize annotations from the old namespace if dependencies mix versions. For Hibernate 6+ applications following Jakarta Persistence, use:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
~~~

Keep Hibernate, framework, JPA API, and XML mapping versions aligned; avoid randomly changing one import while the rest of the project uses a different dependency set.

### 13.5. Forgetting to Register the Entity with the Persistence Unit

If a class has `@Entity` but `persistence.xml` sets `<exclude-unlisted-classes>true</exclude-unlisted-classes>` without listing the class, or the entity is outside Spring Boot's scan scope, Hibernate may report `Unknown entity` or `Not a managed type`.

Resolution: determine how the application bootstraps, then add the class to `<class>`, adjust `@EntityScan`, or call `addAnnotatedClass(...)` accordingly.

### 13.6. Mixing Field Access and Property Access

~~~java
@Entity
public class Example {
    @Id
    private Long id; // Field access.

    private String title;

    @Column(name = "book_title")
    public String getTitle() {
        return title;
    }

    protected Example() {
    }
}
~~~

Placing an annotation on a getter within a field-access mapping can lead to unexpected metadata. Keep annotation placement consistent or use explicit `@Access` when mixing on specific attributes is needed.

### 13.7. Misunderstanding `equals()`, `hashCode()`, and Identity

Entities are often compared by identity information, yet a generated ID may only appear after `persist`/`INSERT`. If `hashCode()` changes while the object is inside a `HashSet` or `HashMap`, collection structures can behave incorrectly.

Additionally, Hibernate proxies and detached states make entity equality more subtle than DTO equality. Do not assume Lombok's `@Data` is a suitable choice for every entity: it can generate `equals`/`hashCode` based on multiple attributes and associations, triggering unintended lazy association fetches or cycles in bidirectional relationships.

### 13.8. Having Annotations Without a Matching Actual Schema

`@Entity` and `@Column` do not guarantee that tables/columns already exist. If using `hibernate.hbm2ddl.auto=validate`, Hibernate validates the schema and may throw an error if it differs from the mapping. If validation is disabled, errors may only surface when SQL executes.

In systems with data to preserve, manage the schema via migrations. Avoid using `create` or `create-drop` on databases containing important data, as those modes can recreate or drop table structures.

## 14. Distinguishing Technical Constraints from Design Recommendations

Some practices make entities easier to maintain but **are not mandatory conditions for Hibernate to recognize an entity**:

| Practice | Mandatory? | Explanation |
| --- | --- | --- |
| Having `@Entity` or equivalent XML mapping | Yes, to define entity mapping | Needs a metadata source identifying the entity type |
| Having an identifier `@Id`/`@EmbeddedId` or proper inheritance | Yes | An entity requires an identifier |
| `public`/`protected` no-arg constructor per JPA | Yes | The JPA provider needs to instantiate the entity |
| Non-`final` class per JPA | Yes | Related to management/proxying capabilities under the standard |
| Having `@Table` | No | Default table naming can be used |
| Having `@Column` on every field | No | Persistent attributes are typically mapped by default |
| Having `@GeneratedValue` | No | Identifiers can be assigned manually |
| Having public getters and setters for every field | No, if using field access | Hibernate can read/write via fields |
| Every entity resides in an `entity` package | No | Package naming is a code organization choice |
| Entity has business constructors and controlled state-mutation methods | Recommended | Helps protect domain invariants |
| Not calling the database from constructors | Recommended | Constructors should remain simple and safe when ORM instantiates objects |
| Separating DTOs from entities used for APIs | Recommended | Reduces persistence coupling, avoids exposing associations/lazy loading |

One key point to remember: **there is no requirement for an entity to extend a special Hibernate class or implement any Hibernate interface**. This is an important advantage of the POJO (*Plain Old Java Object*) model with JPA.

## 15. Observing Managed Entities Using Standard APIs

Assume `Book` has been registered and `EntityManagerFactory` has been initialized. Both **class-level metadata** and **object-level state** can be observed:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;
import java.math.BigDecimal;

public class EntityLifecycleDemo {
    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("libraryPU");

        try {
            // Check whether Book belongs to the factory's entity model.
            boolean registered = emf.getMetamodel()
                .getEntities()
                .stream()
                .anyMatch(type -> type.getJavaType().equals(Book.class));

            System.out.println("Registered: " + registered);

            EntityManager em = emf.createEntityManager();
            EntityTransaction tx = em.getTransaction();

            Book book = new Book(
                "Understanding JPA",
                new BigDecimal("199000.00")
            );

            try {
                System.out.println("Before persist: " + em.contains(book));

                tx.begin();
                em.persist(book);

                System.out.println("After persist: " + em.contains(book));

                tx.commit();
            } catch (RuntimeException e) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw e;
            } finally {
                em.close();
            }
        } finally {
            emf.close();
        }
    }
}
~~~

In the snippet above, `Book` refers to the class declared in the previous section on the classpath; import `com.example.library.domain.Book` if in a different package. The example requires a JDBC driver, persistence unit configuration, and corresponding schema to run. For a validly registered entity, the output means:

~~~text
Registered: true
Before persist: false
After persist: true
~~~

The two `contains` lines depend on **that specific instance and that specific EntityManager**. `contains` is not used to ask "does the table have data" or "is the class registered"; that is why `getMetamodel()` is needed when inspecting class-level configuration.

## 16. Self-Check Questions

**Question 1.** A Java class has `@Entity` and `@Id` but is not included in the persistence unit. Can you call `em.persist(new MyEntity())` and be certain Hibernate will recognize it?

**Answer:** No. Annotations describe the mapping, but the current factory must load that class's mapping. The entity must be registered or scanned within the proper scope.

**Question 2.** An entity uses field access, all its fields are `private`, and it has no public setters. Can it be valid?

**Answer:** Yes. Hibernate can access fields via the field access mechanism, provided the class and metadata meet the other requirements. Public setters are not mandatory for every field.

**Question 3.** Is `@GeneratedValue` mandatory for every entity?

**Answer:** No. An entity must have an identifier, but the key can be assigned by the application; `@GeneratedValue` is a key generation strategy.

**Question 4.** After `new Book(...)`, if the object belongs to an `@Entity` class, are its changes tracked yet?

**Answer:** Not yet. The new object is in the transient state. It becomes managed when placed into a persistence context via a valid operation, such as `persist()`.

**Question 5.** After closing the `EntityManager`, is the previous `Book` instance still a Java object holding data?

**Answer:** Yes. However, it is no longer tracked by the closed persistence context, so subsequent changes are not automatically written to the database.

**Question 6.** An `@Embeddable` class can be used inside an entity. Does it become an independent entity simply because its columns are persisted?

**Answer:** No. It is an embedded value type; it does not have its own entity identity solely by being `@Embeddable`.

**Question 7.** Why are `@EntityScan` and `@ComponentScan` in Spring Boot not interchangeable?

**Answer:** Entity scan locates JPA-managed classes; component scan locates Spring beans such as services, controllers, and configurations. The two mechanisms serve two different management models.

## 17. Summary Diagram: From Class to Managed Object

~~~mermaid
flowchart TD
    A["Java class"] --> B{"Has valid entity mapping?"}
    B -- "No" --> X["Remains a regular Java class"]
    B -- "Yes" --> C{"Structure/ID/constructor satisfy JPA?"}
    C -- "No" --> Y["Fix mapping or class design"]
    C -- "Yes" --> D{"Registered or discovered by factory?"}
    D -- "No" --> Z["Class not yet part of current persistence model"]
    D -- "Yes" --> E["Mapped entity class"]
    E --> F["new Book(...)"]
    F --> G["Transient instance"]
    E --> H["find(...)"]
    H --> I["Managed instance"]
    G --> J["persist(...)"]
    J --> I
    I --> K["flush and commit in transaction"]
    I --> L["detach / close persistence context"]
    L --> M["Detached instance"]
~~~

**Three levels of recognition to remember:** (1) the class has a valid entity mapping; (2) the class's mapping is loaded in the active `EntityManagerFactory`/`SessionFactory`; (3) a specific instance belongs to a particular `EntityManager`/`Session`. When debugging Hibernate, pinpointing which level the issue occurs at helps locate the root cause faster.

With this foundation, you can turn a POJO into a compliant entity, know when Hibernate can instantiate and manage objects, and avoid common pitfalls regarding primary keys, constructors, proxies, package scanning, and persistence context states.
