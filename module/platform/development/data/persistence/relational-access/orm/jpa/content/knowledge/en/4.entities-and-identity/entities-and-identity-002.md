# Roles of Entity, Table, and Entity Name in JPA

When starting with the Java Persistence API (JPA), three concepts often appear side by side: **entity**, **table**, and **entity name**. They are directly related to the mapping between Java objects and relational data, yet they do not serve the same role:

- **Entity** is a type of Java object with an identity and lifecycle managed by JPA.
- **Table** is the physical table in a relational database to which the entity is mapped, typically the entity's primary table.
- **Entity name** is the logical name used to identify the entity type within the JPA model, particularly when writing JPQL. This name may differ from both the Java class name and the SQL table name.

In addition, there is the **primary key**, declared via `@Id` or `@EmbeddedId`. This is the identifier of **a single record/instance**, distinct from the entity name, which designates the **entity type**.

This article focuses on the roles, declarations, and relationships among these names, as well as common mistakes when querying with JPQL or modifying mappings.

## 1. The Big Picture: From Java Class to Database Table

Suppose an e-commerce application has a `Customer` class and a `customer_account` table:

~~~text
                        JAVA / JPA LAYER

            package com.example.shop.domain;
                    class Customer
                          |
                 @Entity(name = "CustomerAccount")
                          |
                    entity name: CustomerAccount
                          |
               JPQL: FROM CustomerAccount c
                          |
                     JPA provider
                    (Hibernate, EclipseLink...)
                          |
                 @Table(name = "customer_account")
                          |
                        SQL LAYER

                table sales.customer_account
                  customer_id | full_name
                  ----------- | -----------
                           1  | Lan
                           2  | Minh
~~~

In this example, there are at least four independent names/values:

| Component | Value | What Is It Used For? |
|---|---|---|
| Java class name | `Customer` | Type declaration, object instantiation, references in Java code |
| JPA entity name | `CustomerAccount` | Referring to the entity type in JPQL and JPA metadata |
| SQL table name | `customer_account` | Referring to the physical table when the database executes SQL |
| Primary key | `customer_id`, e.g., `1` | Identifying a specific record and entity identity |

You should not infer the table name solely from the class name, nor use the table name in a JPQL query if the entity has a different logical name.

## 2. `@Entity`: Declaring a Managed Object Type in JPA

### 2.1. Role of `@Entity`

The `@Entity` annotation in `jakarta.persistence` marks a Java class as an entity in the persistence model. An entity can be managed by `EntityManager` inside a *persistence context*, mapped to relational data, and participate in operations such as:

- `persist(entity)`: places a new entity into the managed state to be saved.
- `find(Customer.class, id)`: looks up an entity by Java type and primary key.
- `remove(entity)`: marks a managed entity for deletion.
- `merge(detachedEntity)`: merges the state of a detached entity and returns the managed object.
- Modifying attributes of a managed entity: the JPA provider can detect changes (*dirty checking*) and synchronize them to SQL when needed.

An ordinary Java class does not automatically become an entity simply because it has an `id` field or because the class name matches a table name. The entity type must be declared or mapped through an appropriate JPA mechanism.

Simple example:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String title;

    protected Product() {
        // Constructor for JPA to instantiate the entity.
    }

    public Product(String title) {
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

Here:

- `Product` is the Java class name.
- `@Entity` does not pass `name`, so the default entity name is `Product`.
- `@Id` marks the entity's primary key.
- `@GeneratedValue` requests a primary-key generation mechanism according to the declared strategy.
- There is no `@Table`, so the table name follows JPA's default rules and the provider/framework naming strategy.

### 2.2. Basic Requirements for an Entity Class

To be a valid JPA entity that is portable across providers, a class must follow the specification rules, notably:

1. Have a no-argument constructor with `public` or `protected` visibility.
2. Be a class suitable for JPA management, without declaring `final` on the entity class or on persistent methods/attributes per specification restrictions.
3. Have a primary-key identifier via `@Id` or `@EmbeddedId`, declared on the class or inherited via an appropriate mapping.
4. Configure attribute mappings consistently with the field/property access strategy in use.
5. Be included in the persistence unit scope according to the application configuration.

Depending on the Jakarta Persistence version, providers may support advanced constructs, but you should not rely on proprietary features when portability is the goal.

### 2.3. `@Entity` Does Not Mean "Every Object Always Equals a Persisted Row"

An object `new Product("Pen")` may be in the **new/transient** state, not yet managed by any persistence context. After `persist`, the object becomes managed and SQL is issued at the appropriate time. When the context ends, the object still exists in Java but becomes **detached**; calling setters on a detached object does not automatically write to the database.

`@Entity` states that **this Java type can be managed by JPA**, not that every instance of the class is automatically tracked for its entire lifetime.

## 3. Entity Name: The Logical Name Used by JPQL

### 3.1. Default Value

When writing:

~~~java
@Entity
public class Customer {
    @Id
    private Long id;
}
~~~

The default entity name is normally the **unqualified class name** (without package): `Customer`.

If the class's fully qualified name is `com.example.shop.domain.Customer`, a standard JPQL query still uses:

~~~jpql
SELECT c
FROM Customer c
WHERE c.id = :id
~~~

Do not write the table name `customer` in place of the entity if the project uses a different mapping or entity name.

### 3.2. Specifying an Explicit Entity Name

`@Entity` has a `name` attribute:

~~~java
@Entity(name = "CustomerAccount")
public class Customer {
    @Id
    private Long id;
}
~~~

The official entity name is now `CustomerAccount`. The corresponding JPQL query is:

~~~jpql
SELECT c FROM CustomerAccount c
~~~

`Customer` remains the Java class name in source code, for example:

~~~java
Customer customer = entityManager.find(Customer.class, 42L);
~~~

**`@Entity(name = "...")` does not rename the Java class.** It sets the logical name used in query languages and persistence metadata.

### 3.3. JPQL References Entities, Not SQL Tables

JPQL (*Jakarta Persistence Query Language*) operates on the object model:

~~~java
TypedQuery<Customer> query = entityManager.createQuery(
    "SELECT c FROM CustomerAccount c WHERE c.fullName = :name",
    Customer.class
);
query.setParameter("name", "Lan");
List<Customer> customers = query.getResultList();
~~~

In this query:

- `CustomerAccount` is the entity name.
- `c` is the identification variable in the query.
- `fullName` is the mapped Java attribute name of the entity.
- `:name` is the JPQL parameter.
- The JPA provider translates the query into SQL targeting the physical tables and columns.

If the actual table is named `customer_account` and the actual column is named `full_name`, the JPQL query still references the entity name and Java attribute name. That is the abstraction layer JPA provides.

A table name that happens to match an entity name can make the two kinds of names harder to tell apart. One way to check is to look at where the expression is executed: `createQuery(...)` uses JPQL, whereas `createNativeQuery(...)` uses SQL supplied by the author.

### 3.4. Entity Names Must Be Unique Within a Persistence Unit

Two classes in different packages can share the same simple name `Employee`:

~~~text
com.example.internal.Employee
com.example.partner.Employee
~~~

If both are entities in the same persistence unit and both default to the name `Employee`, the logical names can collide and cause metadata/bootstrap errors. You can give them explicit names:

~~~java
@Entity(name = "InternalEmployee")
class Employee {
    @Id Long id;
}
~~~

and for the `Employee` class in the other package:

~~~java
@Entity(name = "PartnerEmployee")
class Employee {
    @Id Long id;
}
~~~

These are two illustrative snippets in **two separate packages/files**. Separate entity names are assigned so JPQL can unambiguously reference each type. Entity names should be readable and consistent; in queries, use the exact casing declared.

## 4. `@Table`: Specifying the Physical Table Storing Entity Data

### 4.1. Role of `@Table`

`@Table` from `jakarta.persistence` configures the entity's **primary table**:

~~~java
@Entity
@Table(name = "customer_account")
public class Customer {
    @Id
    private Long id;
}
~~~

In this example:

- The default entity name is `Customer`.
- The primary table name is `customer_account`.
- JPQL uses `Customer`, while SQL executes against the `customer_account` table.

An entity can still be valid without `@Table`. JPA has default table-naming rules based on the entity name; however, Hibernate, Spring Boot, or other providers/frameworks may apply a **naming strategy**, such as converting CamelCase to snake_case.

To avoid surprises when working with an existing schema or switching providers, explicitly declare `@Table(name = "...")` for important tables.

### 4.2. The `name`, `schema`, and `catalog` Attributes

Example:

~~~java
@Entity(name = "CustomerAccount")
@Table(name = "customer_account", schema = "sales")
public class Customer {
    @Id
    private Long id;
}
~~~

JPA is instructed to map the `CustomerAccount` entity to the `customer_account` table in the `sales` schema. In PostgreSQL, the resulting SQL typically looks like:

~~~sql
SELECT *
FROM sales.customer_account;
~~~

Common attributes:

| Attribute of `@Table` | Meaning | Example |
|---|---|---|
| `name` | Primary table name | `customer_account` |
| `schema` | Name of the schema containing the table | `sales` |
| `catalog` | Name of the catalog containing the table, if supported in that manner by the DB | `shopdb` |
| `uniqueConstraints` | Describes UNIQUE constraints during DDL generation | `@UniqueConstraint(...)` |
| `indexes` | Describes indexes during DDL generation | `@Index(...)` |

The concepts of *schema* and *catalog* are not used identically across all databases. When deploying, verify how your provider and DBMS interpret these attributes, along with the connection account's permissions.

### 4.3. `@Table` Does Not Automatically Create the Table in Every Application

The `@Table` annotation supplies **mapping metadata**. Actual table creation depends on schema generation configuration and deployment workflows:

- If the application is configured not to generate DDL, the table must be created beforehand via migrations or SQL scripts.
- If schema generation is enabled, the provider may use `@Table` and `@Column` metadata to generate DDL, within its supported capabilities.
- If production data already exists, changing `@Table(name = "...")` in source code **does not safely migrate or rename the existing table**.

Migration tools such as Flyway or Liquibase are commonly used to manage versioned schema changes. JPA mappings must match the existing schema produced by migrations.

### 4.4. `@Table` and `@Column` Serve Different Roles

~~~java
@Entity(name = "CustomerAccount")
@Table(name = "customer_account")
public class Customer {
    @Id
    @Column(name = "customer_id")
    private Long id;

    @Column(name = "full_name")
    private String fullName;
}
~~~

- `@Table(name = "customer_account")` maps the **entity type** to a table.
- `@Column(name = "customer_id")` and `@Column(name = "full_name")` map **basic attributes** to columns.
- `@Id` marks the primary key; it does not set the entity name or table name.
- The Java attribute name `fullName` is what JPQL accesses; the SQL column name `full_name` is what SQL accesses.

Association mappings also have `@JoinColumn` and `@JoinTable`; they have their own responsibilities and do not replace `@Table` for the primary table.

## 5. `@Id`: Identifier of Each Entity, Not the Entity Name

This is an easy point of confusion in the "Entities and Identity" chapter.

| Component | What Does It Identify? | Example |
|---|---|---|
| Entity name | Entity **type** in metadata/JPQL | `CustomerAccount` |
| `@Table(name = ...)` | **Physical table** storing the data | `customer_account` |
| `@Id` / `@EmbeddedId` | **Primary key of each entity instance** | `id = 42` |
| Java class name | **Java type** used in code | `Customer` |
| `@Column(name = ...)` | **SQL column** for an attribute | `customer_id` |

Example:

~~~java
Customer customer = entityManager.find(Customer.class, 42L);
~~~

JPA looks up the instance with primary key `42` of Java type `Customer`. When the JPQL query:

~~~jpql
SELECT c FROM CustomerAccount c WHERE c.id = :id
~~~

is executed with `id = 42`, `CustomerAccount` specifies the **entity type**, `c.id` accesses the identifier attribute, and `42` is the **primary key value**.

Within the same persistence context, JPA guarantees identity for the same entity type and primary key (taking into account inheritance rules of the model). Calling `find` twice for the same entity and ID normally returns the same managed object:

~~~java
Customer first = entityManager.find(Customer.class, 42L);
Customer second = entityManager.find(Customer.class, 42L);

System.out.println(first == second); // true within the same persistence context
~~~

This is unrelated to how many JDBC connections are involved or whether the table name matches the entity name.

## 6. Complete Example: Separating Class Name, Entity Name, Table, and Column

Suppose a PostgreSQL database has a `sales` schema with a table:

~~~sql
CREATE SCHEMA sales;

CREATE TABLE sales.customer_account (
    customer_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE
);
~~~

This is illustrative PostgreSQL DDL; auto-generated primary key syntax may differ in other databases.

Entity definition:

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity(name = "CustomerAccount")
@Table(name = "customer_account", schema = "sales")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "customer_id")
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @Column(name = "email", nullable = false, unique = true, length = 255)
    private String email;

    protected Customer() {
        // JPA requires a no-argument constructor.
    }

    public Customer(String fullName, String email) {
        this.fullName = fullName;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
~~~

Reading the same data from three perspectives:

**A. Java API uses the Java class and primary key**

~~~java
Customer customer = entityManager.find(Customer.class, 42L);
~~~

**B. JPQL uses the entity name and attribute names**

~~~java
List<Customer> customers = entityManager.createQuery(
        "SELECT c FROM CustomerAccount c WHERE c.email = :email",
        Customer.class)
    .setParameter("email", "lan@example.com")
    .getResultList();
~~~

**C. SQL uses the table name and column names**

~~~sql
SELECT customer_id, full_name, email
FROM sales.customer_account
WHERE email = 'lan@example.com';
~~~

In application code, bind parameters for SQL/JPQL instead of concatenating input data into query strings. The SQL above only illustrates table and column names; with actual JDBC, use `PreparedStatement`.

### How Does JPA Generate SQL?

Conceptually, the provider resolves the steps as follows:

~~~text
JPQL: SELECT c FROM CustomerAccount c WHERE c.email = :email
                 |             |
                 v             v
       @Entity(name=...)    field email
                 |             |
                 v             v
          Java class       @Column(name="email")
                 |
         @Table(name="customer_account", schema="sales")
                 |
                 v
SQL: SELECT ... FROM sales.customer_account WHERE email = ?
~~~

Exact SQL syntax may vary by provider, dialect, selected columns, keys, and fetching strategy. However, the mapping principle between **entity/attribute names in JPQL** and **tables/columns in SQL** remains the same.

## 7. What Happens When Names Are Not Explicitly Declared?

Consider the following four cases.

### Case A: Only `@Entity`

~~~java
@Entity
public class Book {
    @Id
    Long id;
}
~~~

Default entity name: `Book`. The default table name is derived from the entity name per JPA rules, while the observed physical table name may be affected by the provider/framework naming strategy.

JPQL:

~~~jpql
SELECT b FROM Book b
~~~

### Case B: `@Table` Present, No `@Entity(name)`

~~~java
@Entity
@Table(name = "library_book")
public class Book {
    @Id
    Long id;
}
~~~

The entity name remains `Book`. The primary table name is `library_book`.

~~~jpql
SELECT b FROM Book b
~~~

### Case C: `@Entity(name)` Present, No `@Table`

~~~java
@Entity(name = "CatalogBook")
public class Book {
    @Id
    Long id;
}
~~~

The entity name is `CatalogBook`. The table name will follow the default mapping tied to the entity name and how the provider handles physical names; do not assume the system will use exact casing `CatalogBook` in SQL across every DB/framework.

~~~jpql
SELECT b FROM CatalogBook b
~~~

### Case D: Both Names Set

~~~java
@Entity(name = "CatalogBook")
@Table(name = "library_book")
public class Book {
    @Id
    Long id;
}
~~~

Entity name: `CatalogBook`. Table name: `library_book`. This is the clearest case to illustrate because both naming layers are explicitly specified.

~~~jpql
SELECT b FROM CatalogBook b
~~~

~~~sql
SELECT * FROM library_book;
~~~

**Conclusion from the four cases:** `@Entity(name = "...")` controls the logical entity name; `@Table(name = "...")` controls the primary table name. Do not swap the two attributes just because both are named `name`.

## 8. JPQL, Native SQL, and Spring Data JPA

### 8.1. With `EntityManager.createQuery`

`createQuery` accepts JPQL, so the `FROM` clause references the entity name:

~~~java
entityManager.createQuery(
    "SELECT c FROM CustomerAccount c WHERE c.fullName = :name",
    Customer.class
);
~~~

If `CustomerAccount` is replaced with `customer_account`, the query usually fails because `customer_account` is a table name, not the declared entity name.

### 8.2. With `EntityManager.createNativeQuery`

`createNativeQuery` accepts native SQL:

~~~java
entityManager.createNativeQuery(
    "SELECT customer_id, full_name, email " +
    "FROM sales.customer_account WHERE customer_id = ?",
    Customer.class
).setParameter(1, 42L).getResultList();
~~~

Here `sales.customer_account` and `customer_id` belong to SQL; `Customer.class` only instructs JPA to map the result to the corresponding entity type. Native SQL result mapping must provide the required columns for the entity according to provider rules and configuration.

### 8.3. With Spring Data JPA `@Query`

When `nativeQuery` is not enabled, the string inside `@Query` is normally JPQL:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;

public interface CustomerRepository extends JpaRepository<Customer, Long> {

    @Query("SELECT c FROM CustomerAccount c WHERE c.email = :email")
    List<Customer> findByEmailJpql(@Param("email") String email);

    @Query(
        value = "SELECT * FROM sales.customer_account WHERE email = :email",
        nativeQuery = true
    )
    List<Customer> findByEmailSql(@Param("email") String email);
}
~~~

In the same interface:

- The first method uses `CustomerAccount` because it is the JPQL entity name.
- The second method uses `sales.customer_account` because `nativeQuery = true`.
- The type `JpaRepository<Customer, Long>` uses the **Java class `Customer`** and the **primary key type `Long`**.

Spring Data also supports *derived query methods* inferred from method names, which likewise use entity attribute metadata; method names do not need to match SQL column names.

## 9. The Relationship Between Entity and Table Is Not Always 1:1

A simple entity example usually maps to one primary table. However, JPA supports more complex mappings.

### 9.1. `@SecondaryTable`: An Entity Can Span Multiple Tables

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.SecondaryTable;
import jakarta.persistence.Table;

@Entity(name = "UserProfile")
@Table(name = "app_user")
@SecondaryTable(name = "user_details")
public class User {

    @Id
    private Long id;

    @Column(name = "login")
    private String login;

    @Column(table = "user_details", name = "bio")
    private String bio;
}
~~~

`app_user` is the primary table and `user_details` is the secondary table. The two tables need an appropriate key relationship so JPA can map records back to the same entity. `@PrimaryKeyJoinColumn` or additional configuration may be needed depending on the actual schema.

The entity name is still `UserProfile`, and JPQL still queries the same entity:

~~~jpql
SELECT u FROM UserProfile u WHERE u.bio IS NOT NULL
~~~

### 9.2. Entity Inheritance Can Change the Number of Tables

With `@Inheritance`:

- `SINGLE_TABLE` typically stores multiple child entity types in the same table.
- `JOINED` may use a parent table and child tables, linked by keys.
- `TABLE_PER_CLASS` models a table per concrete class under its own strategy.

Therefore, you cannot apply a rigid rule that "every `@Entity` always corresponds to one distinct table".

### 9.3. Join Tables in Associations Are Not an Entity's Primary Table

In a many-to-many association, `@JoinTable` can specify the link table:

~~~java
@ManyToMany
@JoinTable(
    name = "student_course",
    joinColumns = @JoinColumn(name = "student_id"),
    inverseJoinColumns = @JoinColumn(name = "course_id")
)
private Set<Course> courses = new HashSet<>();
~~~

Here `student_course` is the association's join table, not the `Student` entity name or its primary table. Similarly, `@JoinColumn` typically specifies a foreign-key column and is not used to rename the entity's table.

### 9.4. `@MappedSuperclass` and `@Embeddable` Are Not Equivalent to `@Entity`

~~~java
@MappedSuperclass
public abstract class AuditedRecord {
    @Column(name = "created_at")
    private java.time.Instant createdAt;
}
~~~

`@MappedSuperclass` contributes attribute mappings to child entities but does not create a named entity that can be queried independently in JPQL.

~~~java
@Embeddable
public class Address {
    private String city;
    private String street;
}
~~~

`@Embeddable` describes a value type that can be embedded into an entity using `@Embedded`; by default it is not an entity with its own identity and separate table created by this annotation alone.

These distinctions are especially helpful when seeing a class with JPA annotations where `SELECT x FROM ClassName x` cannot be written.

## 10. `@Table` and Constraint/Index Declarations

In addition to the table name, `@Table` can describe unique constraints and indexes for schema generation:

~~~java
@Entity(name = "CustomerAccount")
@Table(
    name = "customer_account",
    schema = "sales",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_customer_account_email",
            columnNames = {"email"}
        )
    },
    indexes = {
        @Index(
            name = "idx_customer_account_full_name",
            columnList = "full_name"
        )
    }
)
public class Customer {
    @Id
    private Long id;

    @Column(name = "email", nullable = false)
    private String email;

    @Column(name = "full_name")
    private String fullName;
}
~~~

Meaning:

- `uniqueConstraints` describes table unique constraints in DDL metadata; the `columnNames` attribute references **SQL column names**, not Java fields.
- `indexes` describes indexes for schema generation; `columnList` uses a list of SQL column names with syntax supported by JPA.
- If the production schema is managed via migrations and JPA does not generate DDL, adding the annotation alone does not guarantee the constraint or index exists in the DB.

The database is what actually enforces uniqueness/keys and optimizes queries using indexes. At the application layer, constraint-violation exceptions still need to be handled.

## 11. How to Name Things for Maintainability

### 11.1. Use Meaningful Names at the Right Layer

Example convention:

| Layer | Example | How to Choose |
|---|---|---|
| Java class | `PurchaseOrder` | PascalCase, expressing the domain object |
| Entity name | `PurchaseOrder` or `OrderRecord` | Clear logical name, unique within the PU |
| Table | `purchase_order` or `purchase_orders` | Follows the project's DB convention |
| Java property | `createdAt` | camelCase |
| SQL column | `created_at` | Follows the DB convention |
| Primary key | `id`/`orderId` in Java, `order_id` in DB | Clear and consistent |

JPA does not require all layers to share the exact same name. Choose a convention clear enough that readers know whether Java, JPQL, or SQL is being discussed.

### 11.2. Limit Reliance on Naming Strategies When a Schema Already Exists

One framework might automatically turn `PurchaseOrder` into `purchase_order`; another might generate a different name or require extra configuration. If the database is designed and managed independently of JPA, explicit mapping keeps the code aligned with the schema:

~~~java
@Entity(name = "PurchaseOrder")
@Table(name = "purchase_order")
public class OrderEntity {

    @Id
    @Column(name = "order_id")
    private Long id;
}
~~~

Even though the Java class is named `OrderEntity`, JPQL remains `FROM PurchaseOrder` and SQL continues to target the `purchase_order` table.

### 11.3. Be Careful with Case Sensitivity and SQL Reserved Keywords

Some databases distinguish or normalize identifier casing, especially when quoting table/column names. Names like `user` or `order` can collide with keywords in some DBMSs. Providers offer quoting/escaping mechanisms for identifiers, though syntax and strategies differ.

A practical approach is to choose table names that avoid conflicting keywords (such as `app_user` or `purchase_order`), use consistent lowercase names, and declare mappings accurately. Do not assume that changing `@Entity(name = "...")` will fix a SQL error caused by a reserved-keyword table name.

### 11.4. What Does Renaming at Each Layer Affect?

| Change | Direct Impact |
|---|---|
| Renaming class `Customer` to `Client` | Java code, imports, repositories, reflection, and potentially the default entity name |
| Changing `@Entity(name = "CustomerAccount")` | JPQL, named queries, and logical references to the entity name |
| Changing `@Table(name = "customer_account")` | SQL table mapping; requires keeping database structure/migrations in sync |
| Changing `@Column(name = "full_name")` | SQL column mapping; must match schema and native queries |
| Renaming attribute `fullName` | Java code, JPQL, derived repository methods, and related mappings |
| Changing primary key value `id` | Affects record identity, associations, and referential integrity; not a renaming operation |

In particular, if the entity name defaults to the class name, renaming the class can break existing JPQL even when the database has not changed. You can fix `@Entity(name = "...")` if you need to keep query names stable across class refactoring.

## 12. Common Mistakes and How to Reason About Them

### Mistake 1: JPQL Reports Entity Not Found

Configuration:

~~~java
@Entity(name = "CustomerAccount")
@Table(name = "customer_account")
class Customer {
    @Id
    Long id;
}
~~~

Yet the code runs:

~~~java
entityManager.createQuery("SELECT c FROM Customer c");
~~~

**Cause:** The declared entity name is `CustomerAccount`, not `Customer`.

**Fix:**

~~~java
entityManager.createQuery("SELECT c FROM CustomerAccount c");
~~~

When the query uses `Customer.class` to map results, the class name is still `Customer`.

### Mistake 2: Using the Table Name in JPQL

~~~java
entityManager.createQuery(
    "SELECT c FROM customer_account c WHERE c.full_name = :name");
~~~

In standard JPQL, `customer_account` is not an entity name and `full_name` is not the Java attribute `fullName`.

The corresponding JPQL query is:

~~~jpql
SELECT c FROM CustomerAccount c WHERE c.fullName = :name
~~~

If you want to use SQL tables and columns, choose an appropriate native query.

### Mistake 3: Thinking `@Table` Makes the Table Exist

Entity declared:

~~~java
@Entity
@Table(name = "order_line")
class OrderLine {
    @Id
    Long id;
}
~~~

Yet the database reports that table `order_line` does not exist. **`@Table` is only mapping metadata**; you must verify that the table actually exists in the connected schema/catalog with proper access permissions. If schema generation is enabled, check configuration and execution logs; if using migrations, verify that the migrations have run.

### Mistake 4: Two Entities Sharing the Same Logical Name

Two `User` classes in different packages both have `@Entity` without setting `name`. This can cause an entity name collision within the persistence unit. The solution is to assign distinct logical names via `@Entity(name = "...")`, or adjust the PU scope if that is the cause of the duplication.

### Mistake 5: Wrong Table Executed Even Though `@Table` Looks Right

Check additional factors: `schema`, `catalog`, naming strategy, quoting/case sensitivity, datasource configuration, actual schema version, and the SQL generated by the provider. Changing the entity name usually does not fix a wrong table name if `@Table(name)` is explicitly specified.

### Mistake 6: Renaming an Entity Breaks a Named Query

~~~java
@NamedQuery(
    name = "Customer.findAll",
    query = "SELECT c FROM CustomerAccount c"
)
~~~

`Customer.findAll` is the **named query identifier**; `CustomerAccount` inside is the **JPQL entity name**. The two names serve different roles. When changing an entity name, review the JPQL body of named queries and other queries. Do not mechanically replace every string resembling "Customer".

## 13. Practice Exercises

### Exercise 1: Reading Annotations

Given the class:

~~~java
@Entity(name = "InventoryItem")
@Table(name = "warehouse_product", schema = "warehouse")
public class Product {

    @Id
    @Column(name = "product_id")
    private Long id;

    @Column(name = "product_name")
    private String name;
}
~~~

Identify the Java class name, entity name, table name, primary key, SQL column for `name`, valid JPQL, and corresponding SQL.

**Answer:**

- Java class: `Product`.
- Entity name: `InventoryItem`.
- Table: `warehouse.warehouse_product`.
- Java identifier attribute: `id`, mapped to column `product_id`.
- Java attribute `name` maps to column `product_name`.
- JPQL: `SELECT p FROM InventoryItem p WHERE p.name = :name`.
- SQL (illustrative): `SELECT * FROM warehouse.warehouse_product WHERE product_name = ?`.

### Exercise 2: Predicting the Impact of Renaming

Initially:

~~~java
@Entity
@Table(name = "customer")
class Customer {
    @Id
    Long id;
}
~~~

After renaming the class to `Client` while keeping `@Table(name = "customer")`, what can happen?

**Answer:** Without `@Entity(name = "...")`, the default entity name changes from `Customer` to `Client`. Old JPQL `FROM Customer` must be updated to `FROM Client`, while the primary table mapping remains `customer`. Java code referencing `Customer.class` also needs to be updated to `Client.class`.

### Exercise 3: Recognizing the "id"

There is a managed entity of type `Customer` with `id = 7`. Can you conclude that the table is named `Customer` and the entity name is `7`?

**Answer:** No. `7` is the primary key value of an instance, not the entity name. The entity name comes from `@Entity(name)` or its default; the table name comes from `@Table(name)` or default rules and naming strategies. All three are independent in meaning.

### Exercise 4: Choosing JPQL or SQL

Entity:

~~~java
@Entity(name = "SalesInvoice")
@Table(name = "invoice_header")
class Invoice {
    @Id Long id;
}
~~~

Evaluate each query:

| Query | Conclusion |
|---|---|
| `SELECT i FROM SalesInvoice i` used with `createQuery` | Valid in terms of entity reference |
| `SELECT i FROM invoice_header i` used with `createQuery` | Invalid unless `invoice_header` is declared as the entity name |
| `SELECT * FROM invoice_header` used with `createNativeQuery` | Valid in terms of table reference (if the table exists) |
| `SELECT i FROM Invoice i` used with `createQuery` | Invalid since the entity name has been set to `SalesInvoice` |

Queries with valid naming still depend on the schema, attributes, and execution context; the table only evaluates proper layer naming.

## 14. Key Takeaways

The three naming layers can be visualized as follows:

~~~text
Java code                    JPA / JPQL                 Database / SQL
-------------------------    -----------------------    --------------------------
class Customer               entity CustomerAccount    table sales.customer_account
field fullName               property c.fullName       column full_name
field id                     property c.id             PK column customer_id
Customer.class               FROM CustomerAccount c    FROM sales.customer_account
~~~

- **`@Entity`** confirms that a class is a JPA-managed entity; `@Entity(name)` sets the **logical name** used for querying in JPQL.
- **`@Table`** specifies the **primary table** and optional schema/catalog, without determining the JPQL entity name.
- **`@Id` / `@EmbeddedId`** defines the **primary key of each entity instance**, distinct from the entity type name.
- **JPQL uses entity names and Java attributes; SQL uses table names and column names**.
- An entity may involve multiple tables or share a table under inheritance mapping strategies; `@MappedSuperclass` and `@Embeddable` are not automatically entities.
- Renaming must target the right layer: Java code, entity metadata, JPQL, or database schema; physical table/column changes must be coordinated with migrations.

By clearly distinguishing these concepts, developers can read JPA mappings accurately, write queries in the right language, explain provider-generated SQL, and refactor class or table names without accidentally breaking the rest of the application.
