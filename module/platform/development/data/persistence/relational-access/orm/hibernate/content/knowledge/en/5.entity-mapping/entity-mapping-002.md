# `@Entity`, `@Table`, and the Difference Between Entity Name and Table Name

In Hibernate/Jakarta Persistence, a Java class representing relational data can carry **three different names**: the class name in Java, the entity name in the JPA model, and the table name in the database. Understanding these three naming layers is essential for reading entity mappings, writing correct JPQL/HQL and native SQL, and avoiding bugs that only appear when switching environments or changing database structure.

**Key takeaways:**

- `@Entity` marks a Java class as an **entity** managed by JPA/Hibernate; its `name` attribute specifies the **logical entity name** used in JPQL/HQL.
- `@Table` declares the **primary table** to which the entity maps; its `name` attribute specifies the declared SQL table name.
- **The Java class name** appears in types and APIs such as `entityManager.find(Product.class, 1L)`.
- **The entity name** appears in JPQL/HQL, for example `select p from CatalogItem p`.
- **The table name** appears in SQL, for example `select * from catalog_items`.

The class name, entity name, and table name may be identical, but they do not have to be. In a project with a naming strategy, the final physical table name can even differ from the string declared in the annotation.

## 1. Running Example: Three Names of One Entity

Suppose a catalog management application has a Java class `Product`. In the ORM layer, the team wants to call this entity `CatalogItem`, while the database already has a table `catalog_items`.

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity(name = "CatalogItem")
@Table(name = "catalog_items")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String name;

    protected Product() {
        // JPA requires a no-argument constructor.
    }

    public Product(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

There are now five name concepts to identify (grouped across four pairs plus the class):

| Concept | Example name | Where is it used? |
| --- | --- | --- |
| Java class | `Product` | `Product.class`, Java variables, return types |
| JPA entity name | `CatalogItem` | JPQL/HQL `FROM CatalogItem` |
| SQL table name | `catalog_items` | SQL `FROM catalog_items` |
| Java property | `name` | JPQL `p.name` |
| SQL column | `display_name` | SQL `display_name` |

Corresponding JPQL query:

```java
List<Product> products = entityManager
    .createQuery(
        "select p from CatalogItem p where p.name = :name",
        Product.class)
    .setParameter("name", "Mechanical Keyboard")
    .getResultList();
```

SQL that Hibernate may generate, simplified for readability:

```sql
SELECT id, display_name
FROM catalog_items
WHERE display_name = ?;
```

Here **`CatalogItem` is the logical entity, and `catalog_items` is the physical table**. Similarly, `p.name` is the entity attribute while `display_name` is the database column.

```mermaid
flowchart LR
    J["Java class: Product"] --> E["Entity name: CatalogItem"]
    E --> T["Table: catalog_items"]
    P["Property: name"] --> C["Column: display_name"]
    Q["JPQL: from CatalogItem p"] --> H["Hibernate ORM"]
    H --> S["SQL: from catalog_items"]
```

## 2. `@Entity`: Marking a Class Managed by the ORM

`jakarta.persistence.Entity` is an annotation placed on a Java class. It indicates that the class can participate in the persistence model, be loaded and managed in a Persistence Context, and synchronize changes with the database through Hibernate.

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    private Long id;

    private String fullName;

    protected Customer() {
    }
}
```

Once `Customer` is registered in the persistence unit, Hibernate knows that:

1. `Customer` is an entity type in the metamodel.
2. The entity has an identifier attribute `id`.
3. Loaded objects can be in the managed state within a Persistence Context.
4. JPQL queries can reference the entity by its logical name.
5. Hibernate maps properties to columns according to annotations and active naming rules.

`@Entity` **does not by itself dictate that there must be a table named exactly `Customer`**. The table name is controlled by `@Table` or the default naming strategy.

### Basic Requirements of an Entity

A class with `@Entity` must satisfy JPA mapping requirements: typically having an `@Id` or `@EmbeddedId` primary key, a no-argument constructor with appropriate visibility, and being registered/scanned into the persistence unit. The annotation alone does not guarantee a valid entity or that the table already exists.

In the examples, imports use `jakarta.persistence.*`. Legacy Java EE/JPA applications may use the `javax.persistence.*` namespace; choose the namespace compatible with your framework and do not mix the two generations of annotations.

## 3. The `name` Attribute of `@Entity` Is the Entity Name

Syntax:

```java
@Entity(name = "CustomerAccount")
public class Customer {

    @Id
    private Long id;

    protected Customer() {}
}
```

The entity name of the class is now **`CustomerAccount`**. In JPQL:

```java
List<Customer> customers = entityManager.createQuery(
    "select c from CustomerAccount c",
    Customer.class
).getResultList();
```

**The name `CustomerAccount` is not the SQL table name**, nor does it have to match the class name `Customer`.

If the `name` parameter is omitted:

```java
@Entity
public class Customer {
    @Id
    private Long id;
}
```

the default entity name in JPA is **the unqualified class name**, which is `Customer` here. The two snippets above illustrate two different declaration styles, not two simultaneous `Customer` classes in one project.

### Where Is the Entity Name Used?

- In the `FROM` clause of JPQL: `from CustomerAccount c`.
- In `JOIN`s between entities using appropriate syntax and corresponding HQL queries.
- In `@NamedQuery` using JPQL.
- In Spring Data JPA's default `@Query`.
- In APIs that construct queries based on entity name.

In portable JPQL, do not replace the entity name with the Java class name if a different `@Entity(name)` has been set. Hibernate HQL may support resolving fully qualified class names in certain ways, but you should not rely on that extension while learning standard syntax.

### Entity Name Collisions Across Packages

Suppose an application has:

```text
com.example.sales.Order
com.example.shipping.Order
```

If both classes are annotated with `@Entity` and belong to the same persistence unit, both entities share the default entity name `Order`, which can cause a conflict.

Distinct names can be assigned:

```java
// com.example.sales.Order
@Entity(name = "SalesOrder")
public class Order { /* ... */ }
```

```java
// com.example.shipping.Order
@Entity(name = "ShippingOrder")
public class Order { /* ... */ }
```

Queries then distinguish them clearly:

```sql
select s from SalesOrder s
```

and:

```sql
select s from ShippingOrder s
```

Both statements above are **JPQL**; the `FROM` keyword references an entity type, not a SQL table.

Entity names should carry business meaning, be readable, remain distinct within the same persistence unit, and avoid JPQL/HQL reserved keywords.

## 4. `@Table`: Mapping to the Primary Table in the Database

`jakarta.persistence.Table` lets you specify the primary table corresponding to the entity.

```java
@Entity
@Table(name = "customer_accounts")
public class Customer {

    @Id
    private Long id;
}
```

From the mapping above:

- Java class: `Customer`.
- Default entity name: `Customer`.
- Declared table name: `customer_accounts`.

JPQL query:

```java
List<Customer> result = entityManager.createQuery(
        "select c from Customer c",
        Customer.class)
    .getResultList();
```

Native SQL query:

```sql
SELECT *
FROM customer_accounts;
```

`@Table` does not turn `customer_accounts` into the entity name in JPQL. Each annotation governs a separate layer.

### Is Declaring `@Table` Mandatory?

**No.** The following example is still a valid entity in terms of mapping intent:

```java
@Entity
public class Invoice {
    @Id
    private Long id;
}
```

When `@Table` is absent, JPA/Hibernate derives the table name according to default rules. Under JPA, the default table name is tied to the entity name; Hibernate may apply implicit/physical naming strategies to produce the actual SQL name.

Therefore, do not mechanically conclude that class `InvoiceLine` will definitely access table `invoice_line` or `INVOICE_LINE` in every application. The outcome also depends on Hibernate configuration, framework integration, and how the database handles identifiers.

### Important Attributes of `@Table`

| Attribute | Purpose | Example |
| --- | --- | --- |
| `name` | Sets the primary table name | `name = "customers"` |
| `schema` | Specifies the schema containing the table | `schema = "crm"` |
| `catalog` | Specifies the catalog if supported by the DB | `catalog = "appdb"` |
| `uniqueConstraints` | Declares unique constraints to support schema generation | `@UniqueConstraint(...)` |
| `indexes` | Declares indexes to support schema generation | `@Index(...)` |

Example:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Index;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

@Entity(name = "CustomerAccount")
@Table(
    name = "customers",
    schema = "crm",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_customers_email",
            columnNames = {"email_address"}
        )
    },
    indexes = {
        @Index(
            name = "idx_customers_display_name",
            columnList = "display_name"
        )
    }
)
public class Customer {
    @Id
    private Long id;

    @Column(name = "email_address", nullable = false)
    private String email;

    @Column(name = "display_name")
    private String name;

    protected Customer() {}
}
```

SQL can access the table using the schema-qualified name:

```sql
SELECT id, email_address, display_name
FROM crm.customers;
```

Note: `uniqueConstraints` and `indexes` describe metadata used during schema generation; they **do not automatically modify a running database** if the application does not perform schema creation/updating. In real systems, migrations are typically managed with Flyway or Liquibase.

## 5. Comparison Table of Four Common Declarations

Consider class `OrderLine`, with primary key field `id`. The following four configurations are **mutually alternative** variants.

| Declaration | Entity name in JPQL | Primary table name |
| --- | --- | --- |
| `@Entity` only | `OrderLine` | Derived via default naming rules |
| `@Entity(name = "PurchaseLine")` | `PurchaseLine` | Derived via default naming rules |
| `@Entity` + `@Table(name = "order_line_items")` | `OrderLine` | Declared as `order_line_items` |
| `@Entity(name = "PurchaseLine")` + `@Table(name = "order_line_items")` | `PurchaseLine` | Declared as `order_line_items` |

### `@Entity` Only

```java
@Entity
public class OrderLine {
    @Id
    private Long id;
}
```

JPQL:

```java
"select o from OrderLine o"
```

The physical table is derived from naming configuration.

### Setting Entity Name Only

```java
@Entity(name = "PurchaseLine")
public class OrderLine {
    @Id
    private Long id;
}
```

JPQL:

```java
"select o from PurchaseLine o"
```

The table name remains the default. If you need to **change the JPQL name while keeping the existing table**, set `@Table` explicitly.

### Setting Table Name Only

```java
@Entity
@Table(name = "order_line_items")
public class OrderLine {
    @Id
    private Long id;
}
```

JPQL uses `OrderLine`, while SQL uses table `order_line_items` according to the mapping.

### Setting Both Names

```java
@Entity(name = "PurchaseLine")
@Table(name = "order_line_items")
public class OrderLine {
    @Id
    private Long id;
}
```

JPQL:

```java
"select o from PurchaseLine o"
```

SQL:

```sql
SELECT *
FROM order_line_items;
```

Specifying an explicit table name reduces reliance on how Hibernate derives names when the class name or entity name changes. However, a physical naming strategy can still transform the declared name: this is an important Hibernate characteristic.

## 6. Differences Between JPQL/HQL and Native SQL

**JPQL** is JPA's query language based on the object model. **HQL** is Hibernate's object-oriented query language and supports extended features. **Native SQL** sends queries at the database table/column level.

Given the mapping:

```java
@Entity(name = "CatalogItem")
@Table(name = "catalog_items")
public class Product {

    @Id
    private Long id;

    @Column(name = "display_name")
    private String name;
}
```

Correct JPQL:

```java
List<Product> products = entityManager.createQuery(
        "select p from CatalogItem p where p.name = :name",
        Product.class)
    .setParameter("name", "Notebook")
    .getResultList();
```

Corresponding native SQL:

```java
List<?> products = entityManager.createNativeQuery(
        "select id, display_name " +
        "from catalog_items where display_name = :name",
        Product.class)
    .setParameter("name", "Notebook")
    .getResultList();
```

| Aspect | JPQL/HQL | Native SQL |
| --- | --- | --- |
| Typical API | `createQuery(...)` | `createNativeQuery(...)` |
| `FROM` | Entity name | Table name |
| `WHERE` | Entity attribute name | Physical column name |
| Result | Entity, DTO/projection, or scalar | Result set, scalar, or entity mapping |
| Associations | Uses entity paths, e.g., `p.category` | Uses foreign keys and SQL `JOIN` |
| Portability | Standard JPQL can be portable across JPA providers | Depends on DB and dialect |

A common mistake is writing:

```java
// Semantically WRONG if the entity is not named "catalog_items".
entityManager.createQuery(
    "select p from catalog_items p",
    Product.class
);
```

Hibernate resolves `catalog_items` as an entity name and fails to find it. Fix it to:

```java
entityManager.createQuery(
    "select p from CatalogItem p",
    Product.class
);
```

If you want to access the table directly, switch to `createNativeQuery` and use the corresponding SQL.

### JPQL Uses Property Names, Not Column Names

With `@Column(name = "display_name") private String name;`:

- Correct: `where p.name = :value`.
- Incorrect: `where p.display_name = :value`, unless the entity actually has an attribute named `display_name`.

This follows the same rule as `FROM`: JPQL understands the **entity model**, while SQL understands the **database structure**.

## 7. Distinguishing `@Column`, `@JoinColumn`, and `@Table`

`@Table` specifies the primary table. `@Column` specifies the mapping of a basic column. `@JoinColumn` typically specifies the foreign key column in an association.

Example:

```java
@Entity(name = "EmployeeRecord")
@Table(name = "employees")
public class Employee {

    @Id
    @Column(name = "employee_id")
    private Long id;

    @Column(name = "full_name")
    private String fullName;

    @ManyToOne
    @JoinColumn(name = "department_id")
    private Department department;

    protected Employee() {}
}
```

Meaning:

| In the entity model | In the database |
| --- | --- |
| Entity name `EmployeeRecord` | Table `employees` |
| Property `id` | Column `employee_id` |
| Property `fullName` | Column `full_name` |
| Association `department` | Foreign key `department_id` |

JPQL:

```java
List<Employee> result = entityManager.createQuery(
    "select e from EmployeeRecord e " +
    "join e.department d where d.name = :departmentName",
    Employee.class
).setParameter("departmentName", "Sales")
 .getResultList();
```

JPQL joins via `e.department` rather than manually writing the related table name. Hibernate translates the mapped association into a SQL JOIN based on entity metadata, `@JoinColumn`, and association type.

### Access Type and Property Names

JPA has **field access** or **property access**. Placing `@Id` on a field as in the examples above generally instructs Hibernate to use field access. If mapping annotations are placed on getters, the application may use property access. This choice affects where annotations are placed, but **does not change the principle that JPQL uses mapped attributes rather than physical columns**.

## 8. Naming Strategy: Why Can the Final Table Name Change?

Hibernate distinguishes **implicit naming strategy** and **physical naming strategy**.

### Implicit Naming Strategy

When `@Table(name = "...")` is omitted, Hibernate must derive a logical name from the entity name or mapping metadata. When `@Column(name = "...")` is omitted, it likewise must derive a column name from the property.

Example:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    private String deliveryAddress;
}
```

The table and column names will be derived according to default naming rules. Do not assume the exact physical result is `PurchaseOrder` and `deliveryAddress` in every project.

### Physical Naming Strategy

Once a logical name is determined, Hibernate can transform it into the final SQL identifier. A strategy converting camelCase to snake_case might produce:

| Initial name | Illustrative SQL name |
| --- | --- |
| `PurchaseOrder` | `purchase_order` |
| `deliveryAddress` | `delivery_address` |
| `CustomerAccount` | `customer_account` |

Important point: **a physical naming strategy can also apply to explicitly declared names**, such as `@Table(name = "CustomerAccount")`. Therefore, the `name` string inside an annotation may not be the entire story regarding the name appearing in runtime SQL.

In a Spring Boot application using Hibernate, naming strategies can be configured with properties such as:

```properties
spring.jpa.hibernate.naming.implicit-strategy=org.hibernate.boot.model.naming.ImplicitNamingStrategyJpaCompliantImpl
spring.jpa.hibernate.naming.physical-strategy=org.hibernate.boot.model.naming.CamelCaseToUnderscoresNamingStrategy
```

These are **configuration examples**, not a claim that every Spring Boot version uses these exact two defaults. If you need to preserve logical names verbatim under the standard physical strategy, you can choose:

```properties
spring.jpa.hibernate.naming.physical-strategy=org.hibernate.boot.model.naming.PhysicalNamingStrategyStandardImpl
```

Even so, physical names are still subject to database casing, quoting, and schema rules.

### When Should `@Table(name)` Be Specified?

Consider specifying an explicit name when:

- The database already exists with its own conventions differing from Java class names.
- The team uses migrations with stable table names.
- Renaming a Java class must not rename the table.
- Naming strategies vary across environments.
- You need to distinguish a domain-oriented entity name from a third-party table name.

Even when explicitly declaring table names, keep the **physical naming strategy consistent** across environments.

## 9. `schema`, `catalog`, and Namespaced Table Names

An entity can map to a table in a specific schema.

```java
@Entity(name = "AuditEvent")
@Table(name = "event_log", schema = "audit")
public class AuditLogEntry {

    @Id
    private Long id;

    private String message;

    protected AuditLogEntry() {}
}
```

JPQL:

```java
entityManager.createQuery(
    "select e from AuditEvent e",
    AuditLogEntry.class
).getResultList();
```

Illustrative SQL:

```sql
SELECT id, message
FROM audit.event_log;
```

Components:

- `AuditEvent`: entity name.
- `audit`: database schema.
- `event_log`: table name.
- `AuditLogEntry`: Java class.

`@Table(catalog = "...")` can specify a catalog in DBMSs that support it. The concepts of catalog and schema are not uniform across all DBMSs; how SQL is generated depends on the dialect.

When a separate schema is needed, prefer writing `@Table(name = "event_log", schema = "audit")` rather than combining `audit.event_log` into the `name` attribute and assuming all dialects interpret it identically.

## 10. Case Sensitivity, Reserved Words, and Quoted Identifiers

In JPQL, the entity name is a **logical identifier** in the query language. In the database, the table name is a **SQL identifier** and may be subject to case-sensitivity rules, reserved keywords, or quotation marks.

For instance, choosing a table named `order` can cause issues because `ORDER` is a SQL keyword. Hibernate supports quoted identifiers according to the dialect; with Hibernate, a name requiring quoting can be expressed using provider-specific syntax or global quoting configuration. However, exact quoting behavior should not be inferred solely from Java rules.

For new schemas, names like `purchase_orders` or `customer_accounts` typically avoid far more collisions than `order` or `user`.

Some DBMSs normalize unquoted names, whereas quoted names may be case-sensitive. Thus, `Customer`, `customer`, and a quoted identifier `"Customer"` are not necessarily the same table in every database.

To avoid environment drift:

1. Choose a simple SQL naming convention, such as lowercase with underscores.
2. Keep annotations and migrations consistent.
3. Verify Hibernate's quoting and naming strategies.
4. Inspect generated SQL when diagnosing table name errors.

## 11. Entity Names in Spring Data JPA

Spring Data JPA declares repositories using the **Java type of the entity**:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository
        extends JpaRepository<Product, Long> {

    List<Product> findByName(String name);
}
```

`Product` here is the Java class; `findByName` is based on the `name` property. Repositories do not need to be named after the table.

When writing JPQL with `@Query`:

```java
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Query("select p from CatalogItem p where p.name = :name")
    List<Product> searchByName(@Param("name") String name);
}
```

When setting `nativeQuery = true`:

```java
@Query(
    value = "select * from catalog_items where display_name = :name",
    nativeQuery = true
)
List<Product> searchNative(@Param("name") String name);
```

Distinction:

| Declaration site | Language interpreted |
| --- | --- |
| `JpaRepository<Product, Long>` | Java type `Product` |
| `findByName(...)` | Property `name` |
| `@Query("from CatalogItem ...")` | JPQL using entity name |
| `@Query(..., nativeQuery = true)` | SQL using actual tables/columns |

Spring Data JPA also supports the `#{#entityName}` expression in certain `@Query` queries:

```java
@Query("select p from #{#entityName} p where p.name = :name")
List<Product> search(@Param("name") String name);
```

This expression is processed by Spring Data into the entity name corresponding to the repository. This is a **Spring Data JPA** feature, not standard JPQL syntax that can be passed verbatim to `EntityManager.createQuery()` across providers.

## 12. Does One Entity Always Map to Exactly One Table?

`@Table` specifies the **primary table** of an entity; this does not mean every entity involves exactly one table in all cases.

### Secondary Tables with `@SecondaryTable`

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.SecondaryTable;
import jakarta.persistence.Table;

@Entity(name = "EmployeeProfile")
@Table(name = "employees")
@SecondaryTable(name = "employee_details")
public class Employee {

    @Id
    private Long id;

    private String name;

    @Column(table = "employee_details", name = "biography")
    private String biography;

    protected Employee() {}
}
```

Here:

- Entity name: `EmployeeProfile`.
- Primary table: `employees`.
- Secondary table: `employee_details`.
- JPQL is still written as `select e from EmployeeProfile e`.

Hibernate may need to JOIN multiple tables to fully load the entity depending on the mapping and query.

### Join Tables with `@JoinTable`

For many-to-many relationships:

```java
@ManyToMany
@JoinTable(
    name = "product_categories",
    joinColumns = @JoinColumn(name = "product_id"),
    inverseJoinColumns = @JoinColumn(name = "category_id")
)
private Set<Category> categories;
```

The `product_categories` table stores the **association between entities**, not an entity name in JPQL. JPQL can use `join p.categories c` based on the property, and Hibernate generates the SQL JOIN matching the mapping.

### `@MappedSuperclass` and `@Embeddable`

`@MappedSuperclass` enables mapping inheritance, yet that class **does not itself become a root entity in JPQL**. `@Embeddable` represents an embedded value object and does not have an entity name and primary table of its own like `@Entity`. Different mapping annotations must be distinguished so you do not expect every persistence class to be valid after `FROM` in JPQL.

## 13. Renaming Classes, Entities, or Tables During Maintenance

### Renaming the Java Class

Initially:

```java
@Entity
@Table(name = "accounts")
public class UserAccount { /* ... */ }
```

If the class is renamed to `CustomerAccount` while leaving `@Entity` without `name`, the default entity name changes accordingly. Existing queries written as `from UserAccount` may break.

To keep the old JPQL name during a transition phase:

```java
@Entity(name = "UserAccount")
@Table(name = "accounts")
public class CustomerAccount { /* ... */ }
```

The new Java class is `CustomerAccount`; JPQL still uses `UserAccount`; the table stays `accounts`.

### Renaming the Entity, Keeping the Table

```java
@Entity(name = "CustomerAccount")
@Table(name = "accounts")
public class UserAccount { /* ... */ }
```

JPQL queries using the old name must be updated to `from CustomerAccount`. The database continues using the `accounts` table.

### Renaming the Table, Keeping the Entity

```java
@Entity(name = "CustomerAccount")
@Table(name = "customer_accounts")
public class UserAccount { /* ... */ }
```

JPQL keeps `from CustomerAccount`. Hibernate's SQL targets the new table according to the mapping. **Changing `@Table(name)` does not automatically migrate data** from `accounts` to `customer_accounts`: an appropriate migration is required.

### Changing the Naming Strategy

If entities previously relied on default names, changing the physical naming strategy can cause Hibernate to emit SQL with many different table/column names. JPQL queries using entity and property names may remain unchanged yet still fail against the database. Therefore, treat a naming strategy change as a mapping change that must be coordinated with migrations.

## 14. Common Mistakes

### Mistake 1: Using the Table Name in JPQL

Mapping:

```java
@Entity(name = "CatalogItem")
@Table(name = "catalog_items")
public class Product { /* ... */ }
```

Incorrect:

```java
entityManager.createQuery(
    "select p from catalog_items p",
    Product.class
);
```

Cause: `catalog_items` is the table name; Hibernate looks for an entity with that name and fails to find it. Fix by changing to `from CatalogItem` or using native SQL if the goal is to query the table directly.

### Mistake 2: Using the Column Name in JPQL

Suppose `@Column(name = "display_name") private String name;`.

Incorrect:

```java
"select p from CatalogItem p where p.display_name = :value"
```

Correct:

```java
"select p from CatalogItem p where p.name = :value"
```

JPQL uses the **property name** in the object model.

### Mistake 3: Database Reports Table Does Not Exist

The mapping specifies `@Table(name = "customers")`, but the database contains a table named `customer_account`. The JPQL query still resolves the entity properly; Hibernate only fails when issuing SQL against the nonexistent table.

Check whether the table has been migrated, schema/catalog settings, the connected database, the physical naming strategy, and quoting configuration. Changing `@Entity(name)` usually does not fix this class of error.

### Mistake 4: Two Entities Share the Same Logical Name

Two `Order` classes in different packages registered in the same persistence unit can collide on the default entity name `Order`. Set distinct `@Entity(name)` values or adjust the persistence unit configuration.

### Mistake 5: Renaming an Entity Breaks `@NamedQuery`/`@Query`

Refactoring a Java class or changing `@Entity(name)` does not automatically update every query string. Audit all JPQL/HQL strings, including queries in repositories and named query annotations.

### Mistake 6: Environment-Dependent Table Naming

The application runs with a camelCase-to-snake_case naming strategy in development but uses a different strategy in production. With the same `PurchaseOrder` class, Hibernate may generate two different table names. Keep configuration consistent and declare mappings explicitly where appropriate.

### Mistake 7: Assuming `@Table` Automatically Creates or Alters Database Structure

Annotations only describe mappings. Creating tables and synchronizing DDL depend on schema generation settings and migration tools. In production, do not rely on Hibernate automatically renaming tables when annotations change.

## 15. Practice with an Existing Schema

Suppose we have a SQL table:

```sql
CREATE TABLE catalog_items (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL
);
```

Write the entity:

```java
import java.math.BigDecimal;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity(name = "CatalogItem")
@Table(name = "catalog_items")
public class Product {
    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String name;

    @Column(name = "unit_price", nullable = false)
    private BigDecimal price;

    protected Product() {}

    public Product(Long id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public Long getId() { return id; }

    public String getName() { return name; }

    public BigDecimal getPrice() { return price; }
}
```

### Approach A: Lookup by Java Class

```java
Product product = entityManager.find(Product.class, 10L);
```

`find` requires the **Java entity type** and the primary key. Hibernate uses registered metadata to determine which table to query.

### Approach B: Querying with JPQL

```java
List<Product> products = entityManager.createQuery(
        "select p from CatalogItem p where p.price >= :min",
        Product.class)
    .setParameter("min", new BigDecimal("100.00"))
    .getResultList();
```

JPQL uses entity `CatalogItem` and property `price`. Hibernate compiles it into SQL targeting table `catalog_items` and column `unit_price`.

### Approach C: Querying with Native SQL

```java
List<?> products = entityManager.createNativeQuery(
        "select id, display_name, unit_price " +
        "from catalog_items where unit_price >= :min",
        Product.class)
    .setParameter("min", new BigDecimal("100.00"))
    .getResultList();
```

Native SQL directly uses table and column names. The `Product.class` argument only specifies the entity type used to map the results.

**Connecting the three approaches:** `Product.class` is the Java class, `CatalogItem` is the entity name, and `catalog_items` is the SQL table. The ORM provides the metadata to translate accurately between those three layers.

## 16. Self-Check Questions

**Question 1.** Given the class:

```java
@Entity(name = "Member")
@Table(name = "app_users")
public class User {
    @Id
    private Long id;
}
```

Which JPQL query should be used?

- A. `select u from User u`
- B. `select u from app_users u`
- C. `select u from Member u`

**Answer: C.** `Member` is the entity name. `app_users` is the table; `User` is the Java class.

**Question 2.** If `@Table` is removed and `@Entity` is kept, is the class still an entity?

Yes, provided the rest of the mapping is valid and the class is registered. Hibernate will derive the table name according to its naming strategy.

**Question 3.** Does changing `@Table(name = "orders")` to `@Table(name = "purchase_orders")` change the JPQL entity name?

No. That is a physical table change. A migration is required if the database does not yet have the new table.

**Question 4.** Does changing `@Entity(name = "Order")` to `@Entity(name = "PurchaseOrder")` necessarily change the table?

No. If a stable `@Table(name)` is already declared, the table can stay unchanged; when relying on default names, changing the entity name can affect the derived table name.

**Question 5.** Why might `@Table(name = "CustomerAccount")` result in SQL accessing `customer_account`?

Because Hibernate's physical naming strategy can transform the identifier after it is declared or derived.

**Question 6.** When JPQL writes `where p.name = :x`, is `name` a column name or a property?

It is an entity attribute name. `@Column(name = "display_name")` specifies how that property maps to the database column.

## 17. Key Principles to Remember

1. **`@Entity` identifies an entity**, and `@Entity(name)` defines its logical name in JPQL/HQL.
2. **`@Table` defines the primary table**, along with schema/catalog details and DDL metadata where needed.
3. **Java APIs and repositories use the Java class**; JPQL/HQL uses the entity name and property names; native SQL uses table names and column names.
4. **Hibernate's naming strategies** can affect physical names, including names explicitly declared in annotations.
5. **Renaming an entity affects ORM queries**; renaming a table affects SQL mappings and usually requires a database migration.
6. **Do not confuse `@Table` with `@SecondaryTable` and `@JoinTable`** when an entity spans multiple tables.
7. **Use a consistent naming convention** to reduce reserved-word errors, quoted-identifier issues, and environment discrepancies.

When reading a Hibernate class, identify the **Java class name**, **`@Entity(name)`**, and **`@Table(name)`** in order. These three pieces of information explain why Java code uses `Product`, JPQL queries `CatalogItem`, and SQL accesses `catalog_items`, all representing the same data model.
