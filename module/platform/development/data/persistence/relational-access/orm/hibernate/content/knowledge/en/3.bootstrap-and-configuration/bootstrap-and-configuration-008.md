# Configuring Logical Names, Physical Names, Schema, and Catalog in Hibernate

In Hibernate ORM, mapping a Java entity to a SQL table is not simply copying the class name as the table name. Hibernate determines the **logical name** from mapping metadata, transforms it into a **physical name** according to project conventions, and determines which **schema** and **catalog** the table belongs to in the DBMS.

These concepts are especially important when a project uses `snake_case` naming conventions, moves between PostgreSQL and MySQL, works with multiple schemas, or uses Flyway/Liquibase to manage database structures.

## 1. The Big Picture: From Entity to Database Object

Consider a Java entity:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    private String customerCode;
}
```

We might want Hibernate to access table `sales.purchase_order` with columns `id` and `customer_code`. Achieving this involves several distinct steps:

```mermaid
flowchart TD
    A["Java entity and fields<br/>PurchaseOrder, customerCode"]
    B["Determine logical names<br/>PurchaseOrder, customerCode"]
    C["PhysicalNamingStrategy<br/>purchase_order, customer_code"]
    D["Attach schema/catalog<br/>sales.purchase_order"]
    E["Hibernate generates SQL per Dialect"]
    F["JDBC driver sends SQL to DBMS"]
    A --> B --> C --> D --> E --> F
```

**Logical name** answers: "In Hibernate's mapping model, what is this object called?". **Physical name** answers: "In the database, what SQL identifier does this object actually have?". **Schema/catalog** answers: "Which namespace does the object belong to?".

| Concept | Example | Role |
|---|---|---|
| Java entity class name | `PurchaseOrder` | Class name in source code |
| JPA entity name | `PurchaseOrder` or value set in `@Entity(name = ...)` | Entity name used in JPQL/HQL |
| Logical table name | `PurchaseOrder` | Initial name from mapping or inference rules |
| Physical table name | `purchase_order` | Name used in SQL after physical transformation |
| Logical column name | `customerCode` | Initial name for the mapped property |
| Physical column name | `customer_code` | Column name used in SQL |
| Schema | `sales` | Object namespace inside a database in DBMSs with schemas |
| Catalog | `commerce` | Higher-level namespace, often close to a database depending on the DBMS |

Crucially, **the entity name used in HQL/JPQL is not the SQL table name**. For example:

```java
// Query using the entity name and Java property name.
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o where o.customerCode = :code",
    PurchaseOrder.class
).setParameter("code", "CUS-001").getResultList();
```

Hibernate uses mappings to generate SQL with the physical table and column names. Do not replace `PurchaseOrder` with `sales.purchase_order` in JPQL merely because that is the database table name.

## 2. Logical Names and ImplicitNamingStrategy

### 2.1. Explicitly Declared Names

When using annotations like `@Table(name = ...)` or `@Column(name = ...)`, we supply mapping names **explicitly**:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity(name = "Order")
@Table(name = "PurchaseOrder")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "CustomerCode")
    private String customerCode;
}
```

In this example:

- `Order` is the **entity name in JPQL/HQL**.
- `PurchaseOrder` is the table name declared in the mapping.
- `CustomerCode` is the column name declared in the mapping.

These declared `name` values **are not necessarily the final SQL names**. A custom `PhysicalNamingStrategy` can still convert `PurchaseOrder` to `purchase_order` and `CustomerCode` to `customer_code`. Therefore, "writing `@Table(name = ...)`" does not mean "bypassing the physical naming strategy".

### 2.2. Implicitly Inferred Names

If `@Table` omits `name`, or a field lacks `@Column(name = ...)`, Hibernate uses an **implicit naming strategy** to infer the logical name.

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    private String customerCode;
}
```

With basic mapping, Hibernate can infer the logical table name `PurchaseOrder` and logical column name `customerCode`. Logical names for join tables, join columns, collection tables, or association-dependent objects may be derived from multiple components, such as entity names, property names, and related tables.

**`ImplicitNamingStrategy` participates only when inferring an unspecified name.** It does not override annotations where an explicit name is already provided.

In Hibernate, a commonly used JPA-compliant strategy is:

```text
org.hibernate.boot.model.naming.ImplicitNamingStrategyJpaCompliantImpl
```

Class and property names serve as inputs to the naming strategy. Renaming a Java property can change the inferred column name, affecting compatibility with a deployed schema.

### 2.3. Association Example

```java
@Entity
public class Customer {
    @Id
    private Long id;
}

@Entity
public class Invoice {
    @Id
    private Long id;

    @ManyToOne
    private Customer customer;
}
```

Because `Invoice.customer` omits `@JoinColumn`, Hibernate must infer the foreign key column name. Under standard JPA naming conventions, the logical name may be `customer_id`; the physical naming strategy then processes this name further.

If an existing schema uses column `customer_ref`, declare it explicitly:

```java
@ManyToOne
@JoinColumn(name = "customer_ref")
private Customer customer;
```

Whenever a naming convention differs from defaults, explicit mapping declarations avoid relying on assumptions about inferred column names.

## 3. Physical Names and PhysicalNamingStrategy

`PhysicalNamingStrategy` takes a logical name and determines the **identifier used in SQL**. It can transform catalog, schema, table, sequence, and column names.

For example, a strategy converting camel case to lowercase with underscores:

| Logical Name | Desired Physical Name |
|---|---|
| `PurchaseOrder` | `purchase_order` |
| `customerCode` | `customer_code` |
| `CreatedAt` | `created_at` |
| `OrderItem` | `order_item` |

In Hibernate ORM 6, you can use the built-in class:

```text
org.hibernate.boot.model.naming.CamelCaseToUnderscoresNamingStrategy
```

The class above is a built-in Hibernate implementation. If a project uses a different Hibernate version, verify the API of that exact version.

Conversely, `PhysicalNamingStrategyStandardImpl` is the standard strategy that does not intentionally convert logical names into snake case:

```text
org.hibernate.boot.model.naming.PhysicalNamingStrategyStandardImpl
```

### 3.1. Implicit and Physical Naming Working Together

| Mapping Style | Logical Name Determination | Physical Strategy Applied |
|---|---|---|
| No `@Table(name)` | Implicit strategy infers table name | Yes |
| With `@Table(name = "PurchaseOrder")` | Takes `PurchaseOrder` from annotation | Still yes |
| No `@Column(name)` | Implicit strategy infers column name | Yes |
| With `@Column(name = "CustomerCode")` | Takes `CustomerCode` from annotation | Still yes |

Example:

```java
@Entity
@Table(name = "PurchaseOrder")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "CustomerCode")
    private String customerCode;
}
```

If the physical strategy converts camel case to snake case, the final SQL names can become `purchase_order` and `customer_code`, even though names were specified explicitly in annotations.

Note: **each `PhysicalNamingStrategy` implementation can have its own rules**. Do not assume every strategy transforms all names identically, especially quoted identifiers or acronyms.

### 3.2. When Should You Write a Custom Naming Strategy?

A project may enforce conventions such as:

- Table names always start with `tbl_`.
- Sequence names use the prefix `seq_`.
- Java column names follow one rule while table names become snake case.
- Compatibility with a legacy database following a uniform convention.

In those cases, implement `org.hibernate.boot.model.naming.PhysicalNamingStrategy`, which defines transformation methods for catalog, schema, table, sequence, and column identifiers.

The following example adds a prefix only to table names while preserving snake-case behavior for other identifiers:

```java
import org.hibernate.boot.model.naming.CamelCaseToUnderscoresNamingStrategy;
import org.hibernate.boot.model.naming.Identifier;
import org.hibernate.engine.jdbc.env.spi.JdbcEnvironment;

public class PrefixedTableNamingStrategy
        extends CamelCaseToUnderscoresNamingStrategy {

    @Override
    public Identifier toPhysicalTableName(
            Identifier logicalName,
            JdbcEnvironment jdbcEnvironment) {

        Identifier baseName =
                super.toPhysicalTableName(logicalName, jdbcEnvironment);

        if (baseName == null) {
            return null;
        }

        return Identifier.toIdentifier(
                "tbl_" + baseName.getText(),
                baseName.isQuoted()
        );
    }
}
```

For instance, logical table `PurchaseOrder` becomes `tbl_purchase_order`. This is a sample rule; in real systems, define policies for quoted identifiers and legacy/library tables. Remaining methods inherit the superclass behavior.

Register the custom class via property:

```properties
hibernate.physical_naming_strategy=com.example.persistence.PrefixedTableNamingStrategy
```

## 4. Schema and Catalog: Where Do Objects Live?

Schema and catalog are **namespace layers** in a database. Conceptually, a fully qualified table name can be written as:

```sql
catalog.schema.table_name
```

However, how these levels are interpreted and how many parts are permitted in SQL names **vary across DBMSs**. Not every database accepts a three-part structure.

### 4.1. PostgreSQL

In PostgreSQL:

- A **database** is the primary connection unit, e.g., `commerce`.
- Within one database there can be multiple **schemas**, e.g., `public`, `sales`, and `audit`.
- Tables can be referenced as `sales.purchase_order`.

Example:

```sql
CREATE SCHEMA IF NOT EXISTS sales;

CREATE TABLE sales.purchase_order (
    id BIGINT PRIMARY KEY,
    customer_code VARCHAR(100) NOT NULL
);

SELECT id, customer_code
FROM sales.purchase_order;
```

In JDBC metadata terms, PostgreSQL's catalog usually corresponds to the connected database. PostgreSQL does not support arbitrary cross-database queries by prepending a catalog name to a table name like some other DBMSs. Therefore, do not assume Hibernate should emit `commerce.sales.purchase_order` when querying PostgreSQL tables.

PostgreSQL also has `search_path`: if SQL omits a schema, the server looks up tables across configured search-path schemas. That differs from Hibernate explicitly prepending `sales.` to the table name.

### 4.2. MySQL

In MySQL, the terms **database** and **schema** are largely used synonymously at the SQL level. A qualified table name can look like:

```sql
commerce.purchase_order
```

JDBC/Hibernate use catalog and schema concepts to build valid names according to what the dialect and driver report. Do not copy `@Table(schema = "sales")` from PostgreSQL to MySQL expecting identical SQL semantics.

### 4.3. SQL Server

SQL Server distinguishes **database** and **schema**; tables can be referenced as:

```sql
commerce.sales.purchase_order
```

In this usage, `commerce` corresponds to the database/catalog, `sales` to the schema, and `purchase_order` to the table name. Identifier scope and syntax used by Hibernate also depend on the dialect and DBMS version.

| DBMS | Hierarchical Name Example | Notes |
|---|---|---|
| PostgreSQL | `sales.purchase_order` | Schema resides inside the connected database |
| MySQL | `commerce.purchase_order` | Database/schema usually represent the same namespace level |
| SQL Server | `commerce.sales.purchase_order` | Database and schema are two distinct levels |

**Principle:** rely on the semantics of your DBMS and Hibernate Dialect; do not treat `catalog` and `schema` as interchangeable in every case.

## 5. Specifying Names and Schema/Catalog with JPA Annotations

### 5.1. `@Table`

`@Table` allows specifying `name`, `schema`, and `catalog` for the primary table:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_order", schema = "sales")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "customer_code", nullable = false)
    private String customerCode;
}
```

With PostgreSQL and an existing `sales` schema, Hibernate can generate an equivalent query such as:

```sql
SELECT id, customer_code
FROM sales.purchase_order
WHERE id = ?;
```

Aliases, quoting, and exact SQL vary by Hibernate version and dialect, so the query above only illustrates table/column naming.

For a DBMS with an appropriate catalog model, you can configure:

```java
@Table(
    name = "purchase_order",
    schema = "sales",
    catalog = "commerce"
)
```

**Only declare `catalog` when it genuinely fits your DBMS and database access model.** The three-part example above is not a universal pattern for every DBMS.

### 5.2. `@Column` and `@JoinColumn`

These annotations control column names inside a table:

```java
@Entity
@Table(name = "invoice", schema = "sales")
public class Invoice {

    @Id
    private Long id;

    @Column(name = "issued_on")
    private java.time.LocalDate issuedOn;

    @ManyToOne
    @JoinColumn(name = "customer_ref")
    private Customer customer;
}
```

`@Column(name = ...)` specifies the column for a basic attribute; `@JoinColumn(name = ...)` specifies the reference column for an association. If omitted, Hibernate applies the implicit naming strategy followed by the physical naming strategy.

### 5.3. Objects Outside the Primary Table

Not every name is configured via `@Table`. Depending on mappings, also inspect:

- `@JoinTable`: name and schema/catalog of a many-to-many join table.
- `@CollectionTable`: name and schema/catalog of an element-collection table.
- `@SecondaryTable`: name and schema/catalog of a secondary table.
- `@SequenceGenerator`: sequence name and schema/catalog when the ID strategy uses a sequence.
- `@AttributeOverride` and `@AssociationOverride`: overridden column or association names at the usage site.

Example join table placed in schema `sales`:

```java
@ManyToMany
@JoinTable(
    name = "order_tag",
    schema = "sales",
    joinColumns = @JoinColumn(name = "order_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id")
)
private java.util.Set<Tag> tags = new java.util.HashSet<>();
```

This is an illustrative mapping fragment inside an order entity; `Tag` must be declared as a valid entity. If schema is omitted on a secondary/join table, Hibernate resolves the default name from metadata and corresponding settings.

## 6. Configuring Default Schema/Catalog for Hibernate

When many entities belong to the same schema, you do not need to repeat `schema = "sales"` on every `@Table`. Hibernate provides:

```properties
hibernate.default_schema=sales
hibernate.default_catalog=commerce
```

These act as defaults for mappings that do not specify their own values, within what the dialect and DBMS support.

Precedence rules to keep in mind:

1. A mapping declaring an explicit schema/catalog uses that mapping's value.
2. If omitted on the mapping, Hibernate can apply `hibernate.default_schema` or `hibernate.default_catalog`.
3. If neither is specified, resolving unqualified names depends on the DBMS, connection, current user, and database session settings.

This name resolution neither grants permissions nor moves data across schemas. The target schema must exist and the database account must hold sufficient privileges.

### 6.1. Spring Boot Example with PostgreSQL

Suppose:

- Database name is `commerce`.
- Application tables live in schema `sales`.
- Table/column convention is snake case.
- The project already has Spring Data JPA, Hibernate, and PostgreSQL JDBC driver dependencies.

`application.yml` configuration:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/commerce
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}

  jpa:
    hibernate:
      ddl-auto: validate
    properties:
      hibernate:
        default_schema: sales
        implicit_naming_strategy: org.hibernate.boot.model.naming.ImplicitNamingStrategyJpaCompliantImpl
        physical_naming_strategy: org.hibernate.boot.model.naming.CamelCaseToUnderscoresNamingStrategy
```

In this configuration:

- `spring.datasource.url` specifies the **PostgreSQL database to connect to**.
- `hibernate.default_schema` specifies the default schema Hibernate uses for tables without an explicit schema.
- `implicit_naming_strategy` derives logical names when not explicitly declared.
- `physical_naming_strategy` converts logical names to SQL names per convention.
- `ddl-auto: validate` instructs Hibernate to verify mapping compatibility against the existing schema rather than relying on Hibernate to create or alter tables.

Given the entity:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    private String customerCode;
}
```

The expected PostgreSQL names are:

```text
Database  : commerce
Schema    : sales
Table     : purchase_order
Columns   : id, customer_code
SQL name  : sales.purchase_order
```

This is a deliberate configuration example; different Spring Boot/Hibernate versions may have different default naming strategies. **Do not rely on implicit framework defaults when SQL names must remain fixed across environments.**

### 6.2. Configuring Hibernate Without Spring Boot

In applications configuring Hibernate directly, the corresponding properties are:

```properties
hibernate.default_schema=sales
hibernate.implicit_naming_strategy=org.hibernate.boot.model.naming.ImplicitNamingStrategyJpaCompliantImpl
hibernate.physical_naming_strategy=org.hibernate.boot.model.naming.CamelCaseToUnderscoresNamingStrategy
```

These properties can be supplied to Hibernate when creating `SessionFactory`. The exact placement depends on whether the project uses `hibernate.cfg.xml`, `StandardServiceRegistryBuilder`, or another integration mechanism.

### 6.3. How Does Default Schema Differ from `search_path`?

In PostgreSQL, if Hibernate emits the qualified name `sales.purchase_order`, the DBMS accesses the table in schema `sales` explicitly. Only when Hibernate emits an unqualified `purchase_order` does the DBMS look up the table via `search_path`.

Therefore:

- `hibernate.default_schema=sales` controls how Hibernate qualifies database objects in SQL and metadata.
- `search_path` is a name-resolution setting **on the PostgreSQL connection session**.
- Both may point to `sales`, yet they are not the same mechanism.

With a connection pool, never arbitrarily alter `search_path` on a borrowed connection without restoring its state before returning it to the pool. Physical connections are reused by subsequent requests.

## 7. Precedence Across Scenarios

Consider a hypothetical configuration:

```properties
hibernate.default_schema=sales
hibernate.physical_naming_strategy=org.hibernate.boot.model.naming.CamelCaseToUnderscoresNamingStrategy
```

Assuming a DBMS supporting schemas and no special quoting rules, the following mappings lead to these **expected** SQL names:

| Annotation / Mapping | Logical Name | Schema | Expected Physical Name |
|---|---|---|---|
| `@Entity class PurchaseOrder` | `PurchaseOrder` | Default `sales` | `sales.purchase_order` |
| `@Table(name = "PaymentRecord")` | `PaymentRecord` | Default `sales` | `sales.payment_record` |
| `@Table(name = "AuditLog", schema = "audit")` | `AuditLog` | Explicit `audit` | `audit.audit_log` |
| Field `customerCode` without `@Column` | `customerCode` | Follows owning table | `customer_code` |
| `@Column(name = "CreatedAt")` | `CreatedAt` | Follows owning table | `created_at` |

Thus, `hibernate.default_schema` provides the **default location**; `@Table(schema = ...)` overrides that location for a specific table; and the physical naming strategy supplies the **name transformation**.

Contrast this with `@Entity(name = "InvoiceDocument")`: that sets the entity name for JPQL/HQL queries, not a schema or catalog.

## 8. Case Sensitivity, Quoted Identifiers, and SQL Keywords

Several subtle Hibernate errors stem from how a DBMS handles identifiers:

- PostgreSQL folds **unquoted** identifiers to lowercase. Unquoted `PurchaseOrder` resolves differently from quoted `"PurchaseOrder"`.
- Different DBMSs and settings handle case sensitivity differently.
- Table names such as `order`, `group`, `user`, or SQL-reserved words can cause keyword conflicts depending on the dialect.

PostgreSQL example:

```sql
CREATE TABLE sales.purchase_order (
    id BIGINT PRIMARY KEY
);

-- Not the same table name as above:
CREATE TABLE sales."PurchaseOrder" (
    id BIGINT PRIMARY KEY
);
```

These two statements refer to two distinct names. If Hibernate generates SQL for `sales.purchase_order` while the database only contains `sales."PurchaseOrder"`, queries can fail with relation-not-found errors.

Hibernate provides syntax to mark quoted identifiers, such as backticks in mappings per Hibernate convention:

```java
@Table(name = "`PurchaseOrder`", schema = "sales")
```

In the snippet above, the backticks inside the **Java string** tell Hibernate this identifier requires quoting. When rendering SQL, Hibernate applies the quoting characters appropriate for the dialect. For quoted names, decide casing rules upfront and check how your physical naming strategy handles quoted identifiers.

Globally quoting all identifiers can be enabled in certain setups, but it alters generated SQL names and can easily mismatch existing schemas. In new projects, the simplest approach is avoiding SQL reserved words for table/column names and sticking to a consistent casing convention.

## 9. Keeping Hibernate and Migration Tools in Sync

Hibernate can manage schemas to varying degrees, but multi-environment projects normally use Flyway or Liquibase to manage database structural changes.

Suppose a migration creates:

```sql
CREATE SCHEMA IF NOT EXISTS sales;

CREATE TABLE sales.purchase_order (
    id BIGINT PRIMARY KEY,
    customer_code VARCHAR(100) NOT NULL
);
```

If the entity is named `PurchaseOrder` with field `customerCode`, and Hibernate uses `CamelCaseToUnderscoresNamingStrategy` plus `default_schema=sales`, Hibernate's names match the migration above.

Conversely, if the physical naming strategy is changed from snake case to preserving names verbatim, Hibernate may look for `sales.PurchaseOrder` or another variant depending on DBMS rules. That can break table access even without touching entity code.

Essential practices:

1. Choose a clear physical naming convention at the start of the project.
2. Pin naming strategies explicitly in project configuration; do not rely on defaults that shift across framework versions.
3. Align schema/catalog settings with actual DBMS structure and granted privileges.
4. Ensure migrations create the exact schemas, tables, columns, join tables, and sequences expected by mappings.
5. Use `validate` mode where appropriate to detect structural mismatches at startup.
6. Treat changing a naming strategy or default schema as a data- and migration-impacting change, not just a formatting tweak.

Do not assume enabling Hibernate table creation automatically creates every schema/catalog or grants permissions. Those operations depend on the DBMS, dialect, deployment process, and account privileges.

## 10. Multiple Schemas and Multi-Tenancy

An application may organize data groups across multiple schemas:

```text
commerce (PostgreSQL database)
├── sales
│   ├── purchase_order
│   └── invoice
└── audit
    └── action_log
```

If `PurchaseOrder` belongs in `sales` and `ActionLog` in `audit`, explicit `@Table(schema = ...)` annotations separate the tables cleanly.

However, **schema-based multi-tenancy** is more complex. For example, tenant A uses `tenant_a.purchase_order` and tenant B uses `tenant_b.purchase_order` while both share the same entity classes. Hardcoding `@Table(schema = "tenant_a")` cannot dynamically select a schema per request.

In a multi-tenant system, use Hibernate's multi-tenancy support for tenant resolution and connection/schema switching. When switching schemas at the connection level, take great care to reset connection state before returning it to the pool so one tenant's data is never accessed in another tenant's context.

`hibernate.default_schema` applies a fixed default schema; the property itself is not a per-request tenant-routing mechanism.

## 11. Diagnosing Naming and Schema/Catalog Errors

| Symptom | Likely Causes | What to Check |
|---|---|---|
| `relation ... does not exist` | Wrong physical table, wrong schema, wrong case/quoting, or wrong `search_path` | Hibernate-generated SQL, connected database, actual schemas |
| `Table ... doesn't exist` | Name mapping mismatch or wrong selected database/catalog | Check JDBC URL, table name, naming strategy |
| `permission denied for schema/table` | Account lacks privileges on schema or table | `USAGE` and table privileges depending on DBMS |
| Hibernate queries `purchase_order` but DB has `PurchaseOrder` | Physical naming strategy and quoting/casing rules differ | Annotations, naming strategy, quoted identifiers |
| Join/secondary table created in unexpected schema | Mapping omitted schema or default schema does not apply as expected | `@JoinTable`, `@CollectionTable`, `@SecondaryTable` |
| Tables become inaccessible after framework upgrade | Default naming strategy or dialect changed | Compare config and generated SQL before/after upgrade |
| Authentication or DB connection failure | JDBC URL, account, network, or driver issue | Fix connectivity layer first before changing schema mappings |

To pinpoint the mismatch, inspect the **actual SQL Hibernate sends to the DBMS** and compare it against existing tables/columns/schemas rather than staring only at Java class names or annotations.

PostgreSQL inspection example:

```sql
SELECT current_database(), current_schema();
SHOW search_path;

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_name = 'purchase_order';
```

These queries help verify the connected database, current schema, search path, and visible tables in metadata. The querying account needs appropriate privileges to view metadata.

## 12. Practice Exercise: Predicting SQL Names

Suppose an application connects to PostgreSQL database `warehouse` and uses:

```properties
hibernate.default_schema=inventory
hibernate.physical_naming_strategy=org.hibernate.boot.model.naming.CamelCaseToUnderscoresNamingStrategy
```

Mapping:

```java
@Entity
@Table(name = "StockItem")
public class StockItem {

    @Id
    private Long id;

    private String warehouseCode;

    @Column(name = "UpdatedAt")
    private java.time.Instant updatedAt;
}
```

Predict:

1. What is the entity name in JPQL?
2. Which schema does the target table reside in?
3. What are the physical table name and two data column names?
4. If you want to move only `StockItem` to schema `archive` without changing other entities' schemas, where should you configure it?

**Explanatory answers:**

1. The default entity name is `StockItem`; JPQL is written `select s from StockItem s`.
2. The default schema is `inventory` because `@Table` does not specify a schema.
3. The expected table is `inventory.stock_item`, and the columns are `id`, `warehouse_code`, and `updated_at`. Even though `UpdatedAt` is explicitly declared, the physical naming strategy still transforms it.
4. Add `schema = "archive"` on `@Table` for that entity; do not change `hibernate.default_schema` application-wide.

## 13. Key Responsibility Boundaries to Remember

- **Entity name** determines how an object is referenced in HQL/JPQL.
- **ImplicitNamingStrategy** determines logical names when a mapping omits an explicit name.
- **PhysicalNamingStrategy** transforms logical names into SQL identifiers, including explicitly declared names when implemented to do so.
- **`@Table`, `@JoinTable`, `@Column`, and related annotations** describe mappings for specific objects.
- **`hibernate.default_schema` and `hibernate.default_catalog`** supply default namespaces when mappings omit them, with DBMS-dependent semantics.
- **Hibernate Dialect and JDBC driver** generate compatible SQL and execute database access, yet cannot fix mismatches between mappings and the physical schema on their own.

When designing Hibernate mappings, check in order: **which logical name is declared or inferred → how the physical naming strategy transforms it → which schema/catalog is attached → which database object the resulting SQL targets**. Following this chain keeps naming consistent and accelerates troubleshooting when databases have multiple schemas or when naming conventions evolve.
