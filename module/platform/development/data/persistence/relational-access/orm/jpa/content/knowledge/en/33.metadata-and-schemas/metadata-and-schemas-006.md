# Impact of Table, Column, Catalog, and Schema Names

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge Group:** Metadata and Schemas

A Java entity does not automatically know which database table holds its data. **JPA mapping metadata** describes how Java class names, properties, and relationships connect to **table names, column names, catalogs, and schemas** in a database management system. When these names are misconfigured, an application may fail to read data, write to the wrong table, generate invalid SQL, create constraints in the wrong location, or lose compatibility when deployed across environments.

For example, consider a PostgreSQL system storing orders in table **sales.purchase_orders**, with columns **order_id**, **customer_id**, and **order_status**. The Java class is **PurchaseOrder**, yet SQL names do not have to match Java names:

~~~java
@Entity(name = "PurchaseOrder")
@Table(name = "purchase_orders", schema = "sales")
public class PurchaseOrder {

    @Id
    @Column(name = "order_id")
    private Long id;

    @Column(name = "order_status", nullable = false)
    private String status;
}
~~~

The JPA entity can be queried with:

~~~java
em.createQuery(
    "select o from PurchaseOrder o where o.status = :status",
    PurchaseOrder.class
)
.setParameter("status", "PAID")
.getResultList();
~~~

While the corresponding SQL might resemble:

~~~sql
SELECT o.order_id, o.order_status
FROM sales.purchase_orders o
WHERE o.order_status = 'PAID';
~~~

This is **illustrative**, not the exact SQL a provider is strictly required to emit. Key takeaways:

- **PurchaseOrder** and **status** in JPQL are **Java entity/property names**, not SQL tables/columns.
- **sales** is the schema in this PostgreSQL example.
- **purchase_orders**, **order_id**, and **order_status** are physical names inside the database.
- **catalog** has database-dependent semantics; it cannot be equated with schema across every RDBMS.

This lesson explains mapping metadata, default naming, schema/catalog qualification, names for relationships and auxiliary tables, effects on SQL/DDL/migrations, portability, multi-tenant security, common pitfalls, and integration testing.

## 1. Two Naming Systems: Object Model vs Relational Schema

### 1.1. Names on the Java/JPA side

An entity has:
- **Java class name:** com.example.sales.PurchaseOrder;
- **JPA entity name:** defaults to the unqualified class name, or the name specified in @Entity(name=...);
- **Java property names:** id, customer, status, totalAmount;
- **Relationship names:** customer or orderLines;
- **Persistence unit name:** a configuration identifier, not a table name.

These names are used when writing Java code and JPQL.

~~~java
@Entity(name = "OrderRecord")
public class PurchaseOrder {
    @Id
    private Long id;

    private String status;
}
~~~

Valid JPQL uses:

~~~sql
select o from OrderRecord o where o.status = :status
~~~

not:

~~~sql
select o from purchase_orders o where o.order_status = :status
~~~

The second statement is not valid JPQL merely because it resembles SQL. The entity name is declared as OrderRecord, and the Java property remains status.

### 1.2. Names on the database side

A database column/table reference is identified through components such as:

~~~text
[catalog].[schema].[table].[column]
       \       \       \       \
        \       \       \       +-- order_status
         \       \       +---------- purchase_orders
          \       +------------------ sales
           +-------------------------- DBMS-dependent
~~~

Not every DB permits or requires all four parts. An SQL SELECT typically names a table identifier and column references; catalog/schema may be implicitly inferred from the connection/session.

### 1.3. Entity name is not table name

~~~java
@Entity(name = "SalesOrder")
@Table(name = "purchase_orders")
public class PurchaseOrder {
    // ...
}
~~~

There are three independent names:
- Java class: PurchaseOrder;
- JPQL entity: SalesOrder;
- SQL table: purchase_orders.

Changing @Entity(name="...") without changing @Table can break existing JPQL while leaving the database table unchanged. Changing @Table without changing @Entity can break SQL mapping while keeping JPQL entity names intact.

### 1.4. Property name is not column name

~~~java
@Column(name = "order_status")
private String status;
~~~

- Java/JPQL: status;
- Database SQL: order_status.

Renaming Java field **status → state** requires updating JPQL and code referencing the property, without necessarily renaming the column if @Column(name="order_status") stays intact. Conversely, renaming DB column order_status → current_status must be reflected in mappings/migrations even if the Java name stays unchanged.

### 1.5. Significance in production

Misconfigured naming can cause:
- SQL errors such as "table/relation does not exist";
- SQL errors such as "column does not exist/invalid column name";
- Queries reading from the wrong schema;
- Foreign keys referencing the wrong table or column;
- Drift between database migrations and entity metadata;
- Two entities accidentally mapping to the same table;
- Queries failing due to schema/catalog permissions;
- Tests passing on H2 yet failing on PostgreSQL or Oracle.

Therefore, naming metadata is not purely cosmetic; it directly impacts **data correctness, deployment stability, and security boundaries**.

## 2. @Table: Mapping an Entity to a Table

The annotation **jakarta.persistence.Table** specifies the table name, schema, catalog, and certain DDL metadata for an entity's primary table.

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders", schema = "sales")
public class PurchaseOrder {

    @Id
    private Long id;
}
~~~

### 2.1. The name attribute

~~~java
@Table(name = "purchase_orders")
~~~

sets the table name. When omitted, JPA applies default table naming derived from the entity name and provider naming rules. Actual SQL identifiers may also pass through implicit/physical naming strategies, especially in Hibernate/Spring Boot.

Never assume omitting @Table produces **purchase_order** vs **purchase_orders** across every stack. Inspect the actual generated SQL and schema.

### 2.2. The schema attribute

~~~java
@Table(name = "purchase_orders", schema = "sales")
~~~

means on PostgreSQL that the table maps to **schema sales** within the connected database.

The provider may emit SQL similar to:

~~~sql
SELECT ... FROM sales.purchase_orders ...
~~~

If schema `sales` does not exist, the connected role lacks privileges, or the table lives in `public`, queries can fail. Schemas are not automatically created just because their name appears in @Table across all configurations. Schema provisioning is a deployment/migration responsibility.

### 2.3. The catalog attribute

~~~java
@Table(
    name = "purchase_orders",
    catalog = "sales_database",
    schema = "sales"
)
~~~

**catalog** is a top-level namespace identifier in the SQL/JDBC metadata model. However, different DBMSs interpret and support it differently; this example is **not a portable configuration you can copy unchanged across PostgreSQL, Oracle, MySQL, and SQL Server**.

Catalog may correspond to a database in some systems, be unsupported for SQL identifier qualification in others, or only apply to JDBC metadata rather than arbitrary cross-database query syntax.

### 2.4. Omitting schema/catalog to rely on the connection

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder { /* ... */ }
~~~

Here the table is typically resolved in the **default namespace** of the connection or provider. This keeps mappings flexible across environments when DB `search_path`/default schema is configured consistently, yet carries the risk of reading the **wrong** identically named table in another schema.

### 2.5. @Table does not rename existing data

If the database currently has:

~~~sql
sales.orders
~~~

and a developer changes the Java mapping to:

~~~java
@Table(name = "purchase_orders", schema = "sales")
~~~

that **does not guarantee** `sales.orders` is renamed in production. With proper schema migrations, compatible DDL is required, for example:

~~~sql
ALTER TABLE sales.orders
RENAME TO purchase_orders;
~~~

This is illustrative PostgreSQL syntax. Never use auto-DDL updates as a substitute for a reviewed rename/migration process, especially when data, indexes, views, stored procedures, and external services reference the old name.

### 2.6. Other DDL attributes of @Table

~~~java
@Table(
    name = "purchase_orders",
    schema = "sales",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_orders_external_id",
            columnNames = {"external_id"}
        )
    },
    indexes = {
        @Index(
            name = "ix_orders_status",
            columnList = "order_status"
        )
    }
)
~~~

**columnNames/columnList in this example use database column names**, not Java field names. This metadata assists schema generation; it does not automatically add UNIQUE constraints or INDEXes onto an existing production table unless DDL generation/updates are active.

## 3. @Column: Mapping a Property to a Physical Column

~~~java
@Entity
@Table(name = "purchase_orders", schema = "sales")
public class PurchaseOrder {

    @Id
    @Column(name = "order_id")
    private Long id;

    @Column(name = "order_status", nullable = false, length = 24)
    private String status;

    @Column(name = "total_amount", precision = 19, scale = 2)
    private BigDecimal totalAmount;
}
~~~

### 3.1. Column names govern read and write SQL

With `@Column(name="order_status")`, the provider selects or updates SQL column **order_status** for Java property **status**. If the actual schema only has column `status`, SQL execution can fail during prepare/execute.

Mapping table:

| Java property | SQL column | Java type | Illustrative SQL type |
|---|---|---|---|
| id | order_id | Long | BIGINT |
| status | order_status | String | VARCHAR(24) |
| totalAmount | total_amount | BigDecimal | NUMERIC(19,2) |

### 3.2. Default column naming

With only:

~~~java
private BigDecimal totalAmount;
~~~

the provider derives a logical name from the property, and a naming strategy may turn it into **total_amount** or keep **totalAmount** depending on configuration.

Therefore, in projects using `snake_case`, distinguish among:
- JPA mapping omitting `@Column(name=...)`;
- Hibernate implicit naming strategy;
- Hibernate physical naming strategy;
- Spring Boot conventions;
- Database identifier folding.

Do not assume a `camelCase` Java field defaults to `snake_case` in the Jakarta Persistence specification itself.

### 3.3. @Column is not used for all associations

~~~java
@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

This is a foreign-key relationship and uses **@JoinColumn**, rather than placing `@Column` on an association attribute simply because the DB holds `customer_id`.

### 3.4. Column renamed via migration

A migration:

~~~sql
ALTER TABLE sales.purchase_orders
RENAME COLUMN order_status TO status_code;
~~~

requires updating the mapping:

~~~java
@Column(name = "status_code")
private String status;
~~~

JPQL queries continue using **o.status**. Native SQL queries, database views, reports, triggers, and scripts referencing **order_status** must be updated separately.

### 3.5. Column names also appear in Index/UNIQUE

~~~java
@Table(
    name = "purchase_orders",
    indexes = {
        @Index(
            name = "ix_orders_customer_status",
            columnList = "customer_id, order_status"
        )
    }
)
~~~

**customer_id, order_status** are SQL column names. Mistakenly entering **customer, status** (Java field names) can produce invalid DDL or target the wrong columns.

### 3.6. @Column(table=...) for secondary tables

When an attribute is stored in a declared secondary table, `@Column` specifies which table holds the column:

~~~java
@Column(name = "notes", table = "order_details")
private String notes;
~~~

This **differs** from the `name` property of `@Table`: it selects the secondary table for the column and requires a matching `@SecondaryTable` mapping. A full example appears later.

## 4. Catalog and Schema: Two Easily Confused Concepts

### 4.1. Conceptual naming hierarchy

A general model:

~~~text
Database server / cluster
       |
       +-- Catalog (DBMS-dependent)
              |
              +-- Schema
                     |
                     +-- Table
                            |
                            +-- Column
~~~

Not every SQL dialect follows this exact hierarchy or syntax. Some treat catalog and database as roughly equivalent; others emphasize user-owned schemas.

### 4.2. PostgreSQL

In PostgreSQL:
- A connection typically selects **one database**.
- A database holds multiple schemas, e.g., **public**, **sales**, **audit**.
- Tables can be referenced as **schema.table**, e.g., **sales.purchase_orders**.
- **search_path** governs unqualified table lookup.
- Catalog qualification cannot be used to arbitrarily query across different PostgreSQL databases on the same connection.

Example:

~~~sql
CREATE SCHEMA IF NOT EXISTS sales;

CREATE TABLE sales.purchase_orders (
    order_id BIGINT PRIMARY KEY,
    order_status VARCHAR(24) NOT NULL
);

SELECT order_id
FROM sales.purchase_orders;
~~~

With PostgreSQL, many applications only need `@Table(schema="sales")` and **do not need to set catalog**.

### 4.3. SQL Server

In SQL Server, common syntax is:

~~~sql
SELECT order_id
FROM SalesDb.sales.purchase_orders;
~~~

In this example:
- **SalesDb** is the database/catalog;
- **sales** is the schema;
- **purchase_orders** is the table.

Default schemas are tied to DB users/roles and should not be assumed to always be `dbo` for every account. Read/write permissions can differ per database, schema, or table.

### 4.4. MySQL and MariaDB

In MySQL, **database** and **schema** are nearly synonymous in SQL naming:

~~~sql
SELECT order_id
FROM sales_db.purchase_orders;
~~~

Seeing a single namespace component before the table name does not imply a nested schema inside a catalog in the PostgreSQL sense.

Providers/JDBC may represent a **database** through catalog metadata, so combining `@Table(schema=..., catalog=...)` requires verifying the dialect and driver.

### 4.5. Oracle Database

Oracle ties **schema** to the database user/owner in object naming:

~~~sql
SELECT order_id
FROM SALES.PURCHASE_ORDERS;
~~~

Unquoted object names are generally folded to uppercase by Oracle. Catalog in JPA/JDBC should not be assumed to act as a three-part cross-database qualifier like SQL Server.

### 4.6. Comparison table

| DBMS | Typical Namespace | SQL Example | Notes |
|---|---|---|---|
| PostgreSQL | database + schema | sales.purchase_orders | `search_path`; catalog not for arbitrary cross-DB queries |
| SQL Server | database/catalog + schema | SalesDb.sales.purchase_orders | Multi-part names, default schema, permissions |
| MySQL | database/schema nearly synonymous | sales_db.purchase_orders | Verify how provider maps catalog/schema |
| Oracle | owner/schema | SALES.PURCHASE_ORDERS | Uppercase folding when unquoted |
| H2/test DB | Mode/config-dependent | PUBLIC.PURCHASE_ORDERS | Do not extrapolate production dialect |

**Conclusion:** `@Table(catalog=...)` and `@Table(schema=...)` are meaningful metadata, yet **exact SQL generation and support depend on the database and provider**.

## 5. How Do Default Schema and Default Catalog Affect Behavior?

### 5.1. Omitting schema does not mean the table lives in public

On PostgreSQL:

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    // ...
}
~~~

The provider may emit unqualified SQL:

~~~sql
SELECT ... FROM purchase_orders ...
~~~

The database resolves the table using the connection's **search_path**. If `search_path` is **sales, public**, **sales.purchase_orders** may be resolved before **public.purchase_orders**.

Conversely, if the connection uses `search_path` **public**, the query may:
- Fail to find the table; or
- Find an identically named table in `public`, which is **not the intended table**.

### 5.2. search_path is session configuration, not a Java attribute

PostgreSQL example:

~~~sql
SHOW search_path;

SET search_path TO sales, public;

SELECT order_id
FROM purchase_orders;
~~~

This SQL resolves **sales.purchase_orders** depending on which schemas and tables actually exist. With connection pools, modifying **session search_path** requires proper lifecycle cleanup so settings do not leak into subsequent requests.

### 5.3. Hibernate default schema

Hibernate offers provider-specific settings, commonly:

~~~properties
hibernate.default_schema=sales
~~~

In Spring Boot, this can be passed via property namespace:

~~~properties
spring.jpa.properties.hibernate.default_schema=sales
~~~

Because this is a **Hibernate configuration** and not a portable setting across every JPA provider, verify the version, dialect, and how the provider applies `default_schema` in SQL, DDL, and metadata.

### 5.4. Default catalog also depends on provider/dialect

A common Hibernate setting:

~~~properties
hibernate.default_catalog=SalesDb
~~~

Do not arbitrarily leave **SalesDb** as a default catalog when deploying on PostgreSQL, because catalog/database semantics differ from SQL Server. Explicitly target the chosen DBMS and avoid unnecessary hard-coded namespaces.

### 5.5. Explicit names in @Table vs default configuration

~~~java
@Table(name = "purchase_orders", schema = "sales")
~~~

expresses an explicit schema. When both explicit metadata and a default schema exist, check the **effective mapping** produced by the provider. Do not assume a default schema always overrides an explicit schema or that SQL will never include qualification.

### 5.6. JDBC connections hold current catalog/schema

JDBC exposes calls such as:

~~~java
Connection connection = dataSource.getConnection();

try {
    System.out.println(connection.getCatalog());
    System.out.println(connection.getSchema());
} finally {
    connection.close();
}
~~~

Results depend on the driver/DB and may be `null`. **`getSchema()`** does not necessarily reflect the full PostgreSQL `search_path`; it is JDBC state/metadata rather than a portable description of table resolution order across every dialect.

### 5.7. Namespace names affect permissions

Suppose a role only holds privileges on **sales.purchase_orders**:

~~~sql
SELECT ... FROM sales.purchase_orders;
~~~

If the application changes the default schema to **audit** or uses a role lacking `USAGE`/`SELECT` permissions, the query may be denied even though the `sales` table still exists.

**Object existence** and **connection permission on that object** are two separate requirements. When a query fails, do not blindly alter `@Table` names if the root cause is database authorization.

## 6. Case Sensitivity, Quoted Identifiers, and SQL Keywords

The same Java string may be interpreted differently by the database depending on whether an **identifier** is quoted or unquoted.

### 6.1. Unquoted vs quoted names in PostgreSQL

PostgreSQL folds unquoted identifiers to lowercase:

~~~sql
CREATE TABLE SalesOrders (
    OrderId BIGINT PRIMARY KEY
);
~~~

The resulting table is actually named **salesorders** with column **orderid** under PostgreSQL's unquoted identifier rules.

Whereas:

~~~sql
CREATE TABLE "SalesOrders" (
    "OrderId" BIGINT PRIMARY KEY
);
~~~

creates case-sensitive identifiers due to double quotes. Subsequent queries:

~~~sql
SELECT "OrderId"
FROM "SalesOrders";
~~~

are not equivalent to:

~~~sql
SELECT OrderId
FROM SalesOrders;
~~~

if only the quoted mixed-case table exists.

### 6.2. Oracle has different case folding rules

Unquoted identifiers in Oracle are folded to uppercase, while quoted identifiers preserve exact casing. Using quoted mixed-case camelCase identifiers forces migrations and SQL clients to quote consistently.

**Never assume** PostgreSQL, Oracle, SQL Server, and MySQL share one universal case-sensitivity rule.

### 6.3. Reserved words

An entity mapped to SQL table **order** or column **user** can collide with database reserved keywords or built-in functions.

~~~java
@Entity
@Table(name = "order")
public class Order {
    // ...
}
~~~

If the DB treats `ORDER` as a reserved word, the provider can generate failing SQL when the identifier is unquoted.

The simplest strategy is usually picking non-colliding names, such as **purchase_orders** and **account_users** instead of `order`/`user`.

### 6.4. Quoting in metadata

How quoted identifiers are expressed in mapping metadata **depends on the syntax accepted by the JPA provider** and dialect rules. For example, embedding double quotes in the name:

~~~java
@Table(name = "\"SalesOrders\"")
public class SalesOrder {
    // ...
}
~~~

Check the exact SQL generated by the provider and how the database resolves the name. Some providers support specific quoting syntax, backticks, or global identifier quoting flags.

Do not confuse Java string escaping with SQL identifier escaping: the Java string `"\"SalesOrders\""` holds literal quote characters, rather than an unquoted table name `SalesOrders`.

### 6.5. Pros and cons of quoting

| Naming Style | Pros | Risks |
|---|---|---|
| lower_snake_case, unquoted | Ergonomic on PostgreSQL, friendly for SQL scripts | Depends on naming strategy when Java uses camelCase |
| UPPERCASE unquoted | Common in some Oracle schemas | Differences when switching DBs |
| Quoted CamelCase | Preserves exact casing | All SQL must quote consistently |
| Quoted reserved word | Allows mandatory legacy names | Queries/migrations/tools must always quote |
| Non-keyword names | Rarely requires quoting | Sometimes requires migrating legacy schemas |

**Engineering recommendation:** For new schemas, prefer a simple, consistent convention avoiding reserved words; use quoted mixed-case only for legacy compatibility or explicit requirements.

### 6.6. Identifier length limits

Databases enforce maximum byte/character limits on table, column, index, and constraint names. Rules and limits vary; a name like **uk_tenant_products_historical_external_reference_identifier** may be truncated or rejected depending on the DB.

If multiple long constraint names truncate to identical prefixes, migrations can fail or become difficult to debug. Use short, meaningful prefixes and intentional uniqueness.

### 6.7. Identifiers are not bind parameter values

You can bind **values**:

~~~java
query.setParameter("status", "PAID");
~~~

However, you cannot use ordinary JPQL/JDBC bind parameters for **schema/table/column identifiers** like:

~~~sql
SELECT * FROM :schema.:table
~~~

Identifiers must be resolved through mappings, SQL generation, or safe driver/dialect mechanisms. When selecting tenant schemas dynamically, use a **secure multi-tenancy mechanism**, never raw concatenation of HTTP input into SQL.

## 7. Implicit Naming and Physical Naming Strategies

### 7.1. Default JPA mapping is not a portable snake_case policy

When left unspecified:

~~~java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    private Instant createdAt;
}
~~~

the default names and actual SQL can vary across:
- Providers;
- Provider versions;
- Spring Boot configurations;
- Database dialects;
- Physical naming strategies;
- Database identifier case folding.

Do not write a migration with **created_at** purely because Java has `createdAt` without verifying the active naming rule.

### 7.2. What is an implicit naming strategy?

In Hibernate, the implicit naming strategy determines the **logical name** when mappings omit an explicit name—for instance, entity `PurchaseOrder` without `@Table(name=...)` or property `createdAt` without `@Column(name=...)`.

### 7.3. What is a physical naming strategy?

In Hibernate, the physical naming strategy translates logical identifiers into **physical database identifiers**. A strategy may convert:
- `PurchaseOrder` → `purchase_order`;
- `createdAt` → `created_at`;
- `customerID` → `customer_id`, depending on the algorithm.

This is behavior of Hibernate and its specific configuration, not part of `@Column` semantics mandated across every JPA implementation.

### 7.4. Why can these strategies cause schema drift?

Suppose a project ran Hibernate with a strategy generating `snake_case`. When framework or provider configuration changes, SQL may shift from **order_status** to **orderStatus** or vice versa.

If migrations still expect the old table/column names, failures occur at startup or on the first query. Never alter naming strategies without verifying effective metadata and generated SQL.

### 7.5. Can physical strategies transform explicit names?

Depending on the provider and physical naming strategy, even **explicit names** in annotations may still pass through the physical naming step. Therefore:

~~~java
@Column(name = "OrderStatus")
private String status;
~~~

should not be taken as a guarantee that every Hibernate setup emits exact **OrderStatus**. Check generated SQL and quoting behavior. If exact legacy case-sensitive names are required, configure compatible quoting or naming strategies.

### 7.6. Use explicit names for legacy schemas

When integrating with an existing database:

~~~java
@Table(name = "legacy_ord_hdr", schema = "legacy_sales")
public class PurchaseOrder {

    @Id
    @Column(name = "ord_hdr_id")
    private Long id;

    @Column(name = "ord_sts_cd")
    private String status;
}
~~~

is far easier to control than relying on implicit naming strategies to guess abbreviations like **ord_hdr_id** and **ord_sts_cd**.

### 7.7. Process for changing a naming strategy

When migrating conventions:
1. Inventory active entity/table mappings in deployment;
2. Identify all implicit columns and relationships;
3. Map old vs new SQL names;
4. Design a migration and compatibility strategy;
5. Verify SQL/DDL on the target database;
6. Audit native SQL, views, and procedures referencing old names;
7. Roll out the application in a safe sequence.

Do not just swap a strategy class hoping the ORM magically finds existing production tables.

## 8. @JoinColumn: Foreign Key Names and Referenced Columns

Suppose `Order` references `Customer` via SQL column **customer_id**.

~~~java
@Entity
@Table(name = "customers", schema = "sales")
public class Customer {
    @Id
    @Column(name = "customer_id")
    private Long id;

    @Column(name = "display_name")
    private String displayName;
}
~~~

Order:

~~~java
@Entity
@Table(name = "purchase_orders", schema = "sales")
public class PurchaseOrder {
    @Id
    @Column(name = "order_id")
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "customer_id",
        referencedColumnName = "customer_id",
        nullable = false,
        foreignKey = @ForeignKey(name = "fk_order_customer")
    )
    private Customer customer;
}
~~~

### 8.1. name is the FK column on the owning table

**@JoinColumn(name="customer_id")** specifies the column on **purchase_orders** storing the foreign key, not the Java property name `customer`.

### 8.2. referencedColumnName is the column on the referenced table

**referencedColumnName="customer_id"** points to the column in **customers**. If `Customer.id` maps `@Column(name="customer_id")`, default primary key referencing behavior can be used where appropriate instead of specifying it on every relationship.

**Do not enter Java name `id`** in `referencedColumnName` when the physical column is `customer_id`, unless mapping/provider rules specifically require otherwise.

### 8.3. FK constraint name is separate from FK column name

~~~java
@JoinColumn(
    name = "customer_id",
    foreignKey = @ForeignKey(name = "fk_order_customer")
)
~~~

- **customer_id:** SQL column in orders;
- **fk_order_customer:** database `FOREIGN KEY` constraint name;
- **customer:** Java relationship field.

These three names are independent. Renaming an FK constraint does not rename the column.

### 8.4. @JoinColumn does not modify existing tables automatically

If a production table lacks `customer_id` or the FK constraint, adding `@JoinColumn` does not ensure migrations automatically apply the change. Proper DDL is required.

### 8.5. @JoinColumns for composite keys

If `Customer` has a composite primary key consisting of `tenant_id` and `customer_number`, the relationship requires multiple join columns:

~~~java
@ManyToOne
@JoinColumns({
    @JoinColumn(
        name = "customer_tenant_id",
        referencedColumnName = "tenant_id"
    ),
    @JoinColumn(
        name = "customer_number",
        referencedColumnName = "customer_number"
    )
})
private Customer customer;
~~~

This mapping requires a valid `Customer` composite ID (e.g., `@EmbeddedId`) and matching DB columns. **The order and pairing of referenced columns must be exact**; misaligning `tenant_id` risks cross-tenant associations or SQL errors.

### 8.6. @OneToMany(mappedBy) and SQL names

~~~java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
~~~

**mappedBy="customer"** refers to the **Java relationship property on `PurchaseOrder`**, not the SQL column `customer_id`. Refactoring `PurchaseOrder.customer` → `buyer` without updating `mappedBy` can cause startup failure.

### 8.7. @PrimaryKeyJoinColumn and joined inheritance

Strategies such as **@Inheritance(strategy = JOINED)** or `@SecondaryTable` can use `@PrimaryKeyJoinColumn` to specify the primary/foreign key column names in secondary or subclass tables. These names govern join SQL and DDL, and are not automatically inferred correctly if legacy schemas deviate from defaults.

## 9. @JoinTable: Naming Link Tables and Relationship Columns

For a many-to-many relationship, JPA commonly uses a **join table**. When omitted, providers derive names from the two entities and active naming strategy—which often fails to match legacy schemas.

Suppose **Product** and **Tag** link through table **catalog.product_tags**.

### 9.1. ManyToMany example

~~~java
@Entity
@Table(name = "products", schema = "catalog")
public class Product {

    @Id
    @Column(name = "product_id")
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "product_tags",
        schema = "catalog",
        joinColumns = {
            @JoinColumn(
                name = "product_id",
                referencedColumnName = "product_id"
            )
        },
        inverseJoinColumns = {
            @JoinColumn(
                name = "tag_id",
                referencedColumnName = "tag_id"
            )
        }
    )
    private Set<Tag> tags = new HashSet<>();
}
~~~

Tag:

~~~java
@Entity
@Table(name = "tags", schema = "catalog")
public class Tag {

    @Id
    @Column(name = "tag_id")
    private Long id;

    @Column(name = "tag_name")
    private String name;
}
~~~

This is an illustrative mapping; compilation requires Jakarta Persistence imports, `java.util.Set`/`HashSet`, and appropriate constructors/accessors.

### 9.2. Illustrative DDL

~~~sql
CREATE TABLE catalog.product_tags (
    product_id BIGINT NOT NULL,
    tag_id BIGINT NOT NULL,

    CONSTRAINT pk_product_tags
        PRIMARY KEY (product_id, tag_id),

    CONSTRAINT fk_product_tags_product
        FOREIGN KEY (product_id)
        REFERENCES catalog.products(product_id),

    CONSTRAINT fk_product_tags_tag
        FOREIGN KEY (tag_id)
        REFERENCES catalog.tags(tag_id)
);
~~~

**@JoinTable(name="product_tags", schema="catalog")** targets the link table; **joinColumns/inverseJoinColumns** govern FK column names and directions.

### 9.3. Distinguish owning side from inverse side

If `Tag` declares the bidirectional inverse side:

~~~java
@ManyToMany(mappedBy = "tags")
private Set<Product> products;
~~~

**mappedBy="tags"** references the Java property `Product.tags`, not the `product_tags` table. The physical table mapping belongs on the owning side in this example.

### 9.4. Wrong join table schema

A common bug:

~~~java
@Table(name = "products", schema = "catalog")
~~~

paired with:

~~~java
@JoinTable(name = "product_tags")
~~~

omitting `schema`, even though the real table is **catalog.product_tags**. Depending on default schema and provider, JPA may search **public.product_tags** or another schema.

**An entity table's schema should not be assumed to automatically place every join table in the same schema.** Verify default/explicit metadata and generated SQL.

### 9.5. Join table in a different schema

Tables might reside as:

~~~text
catalog.products
catalog.tags
relations.product_tags
~~~

Here `@JoinTable(schema="relations")` targets the separate namespace. Cross-schema foreign keys and privileges depend on the DB, so operators must grant permissions on both **relations** and the referenced tables.

### 9.6. When a join table becomes its own entity

If `product_tags` gains **created_at**, **assigned_by**, **priority**, or business state, consider mapping **ProductTag** as its own entity with `@Table(schema=..., name=...)`. Join columns and entity names are then no longer handled implicitly by `@ManyToMany`.

Such a shift requires migration planning and API compatibility if other SQL writers already use that table.

## 10. @CollectionTable for ElementCollection

An entity holding a list of alias codes does not necessarily need aliases modeled as separate entities. JPA supports **@ElementCollection** stored in a collection table.

~~~java
@Entity
@Table(name = "products", schema = "catalog")
public class Product {

    @Id
    @Column(name = "product_id")
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "product_aliases",
        schema = "catalog",
        joinColumns = @JoinColumn(name = "product_id")
    )
    @Column(name = "alias_name")
    private Set<String> aliases = new HashSet<>();
}
~~~

Corresponding SQL table:

~~~sql
CREATE TABLE catalog.product_aliases (
    product_id BIGINT NOT NULL,
    alias_name VARCHAR(255) NOT NULL,

    CONSTRAINT fk_aliases_product
        FOREIGN KEY (product_id)
        REFERENCES catalog.products(product_id)
);
~~~

### 10.1. Two distinct column names

- **product_id** from `@CollectionTable.joinColumns`: FK pointing to `Product`.
- **alias_name** from `@Column` on the element collection: column storing the `String` value.

Do not confuse the Java collection field **aliases** with the SQL column `alias_name`.

### 10.2. Default collection table naming may miss legacy tables

Omitting `@CollectionTable` causes the provider to derive table names from rules. When legacy schemas already have **catalog.product_aliases**, declaring `name` and `schema` explicitly avoids naming strategy surprises.

### 10.3. @AttributeOverride in Embeddable collections

When `@ElementCollection` holds embeddables, `@AttributeOverride` can rename columns of embedded properties inside the collection table.

~~~java
@Embeddable
public class Dimension {
    private BigDecimal width;
    private BigDecimal height;
}
~~~

Usage example:

~~~java
@ElementCollection
@CollectionTable(
    name = "product_dimensions",
    schema = "catalog",
    joinColumns = @JoinColumn(name = "product_id")
)
@AttributeOverrides({
    @AttributeOverride(
        name = "width",
        column = @Column(name = "dimension_width")
    ),
    @AttributeOverride(
        name = "height",
        column = @Column(name = "dimension_height")
    )
})
private List<Dimension> dimensions = new ArrayList<>();
~~~

**name="width"** in `AttributeOverride` is the Java embeddable property path; **@Column(name="dimension_width")** is the SQL column. Confusing the two namespaces causes column lookup errors or writes to the wrong column.

## 11. @SecondaryTable and Mapping One Entity Across Multiple Tables

Sometimes a single logical entity is split across:
- Primary table **sales.purchase_orders** storing ID, `customer_id`, `status`;
- Secondary table **sales.order_details** storing long notes or supplemental metadata.

JPA supports `@SecondaryTable` for this case.

### 11.1. Illustrative mapping

~~~java
@Entity
@Table(name = "purchase_orders", schema = "sales")
@SecondaryTable(
    name = "order_details",
    schema = "sales",
    pkJoinColumns = @PrimaryKeyJoinColumn(
        name = "order_id",
        referencedColumnName = "order_id"
    )
)
public class PurchaseOrder {

    @Id
    @Column(name = "order_id")
    private Long id;

    @Column(name = "order_status")
    private String status;

    @Column(
        name = "internal_notes",
        table = "order_details"
    )
    private String internalNotes;
}
~~~

Here the Java class is **a single entity**, yet its state lives across two SQL tables joined by primary key.

### 11.2. Illustrative DDL

~~~sql
CREATE TABLE sales.purchase_orders (
    order_id BIGINT PRIMARY KEY,
    order_status VARCHAR(24) NOT NULL
);

CREATE TABLE sales.order_details (
    order_id BIGINT PRIMARY KEY,
    internal_notes TEXT,

    CONSTRAINT fk_details_order
        FOREIGN KEY (order_id)
        REFERENCES sales.purchase_orders(order_id)
);
~~~

### 11.3. @Column(table=...) determines where data is written

Forgetting **table="order_details"** on `internalNotes` lets the provider assume the column belongs on the primary table. If the DB only has that column in the secondary table, SQL fails. Conversely, specifying a nonexistent secondary table name emits JOIN/INSERT/UPDATE targeting an invalid table.

### 11.4. Schema/catalog rules still apply to secondary tables

`@SecondaryTable` can declare its own `schema`/`catalog`. Do not assume `@Table(schema="sales")` puts every secondary table in `sales` under every configuration.

### 11.5. @SecondaryTables when multiple auxiliary tables exist

An entity can declare multiple secondary tables. Secondary table names must unambiguously match `@Column(table=...)`. If similarly named auxiliary tables exist in multiple namespaces, verify how the provider resolves table names in metadata and SQL qualification.

### 11.6. Secondary table differs from a OneToOne entity

`@SecondaryTable` maps **one entity across multiple tables**. `@OneToOne` links **two entities with independent identities and lifecycles**. Given two tables in a 1:1 relation, do not treat these two approaches as equivalent in cascade, locking, versioning, or semantics.

## 12. Sequence and Table Generator Names

When primary keys are database-generated, the namespace of the ID-generating object matters just as much.

### 12.1. Sequence generator

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "purchase_order_seq_gen"
)
@SequenceGenerator(
    name = "purchase_order_seq_gen",
    sequenceName = "purchase_order_seq",
    schema = "sales",
    allocationSize = 50
)
private Long id;
~~~

Certain attributes and capabilities of generators vary across Jakarta Persistence and provider versions. This example uses common parts: the Java metadata **generator name** differs from **SQL sequenceName**, and **schema** identifies the database sequence namespace where supported.

### 12.2. Illustrative PostgreSQL DDL

~~~sql
CREATE SEQUENCE sales.purchase_order_seq
    START WITH 1
    INCREMENT BY 50;
~~~

**INCREMENT BY** in SQL and **allocationSize** in JPA must be compatible with the active strategy and provider. Do not assume `allocationSize=50` implies identical DB sequence DDL across every Hibernate version; check the generator optimizer and migrations.

### 12.3. Sequences do not automatically inherit the table's schema

An entity with `@Table(schema="sales")` does not guarantee an auto-generated or default sequence uses namespace `sales` if generator/provider configs differ. Looking up a sequence in the wrong schema causes `INSERT` failures even when `SELECT` on the primary table works.

### 12.4. TableGenerator also has a namespace

A `@TableGenerator` using a table to hold ID values (e.g., **sales.id_generators**) likewise requires valid table name, schema, catalog, and column metadata. It is an **auxiliary ID generation table**, not the primary entity table.

If the generator table is missing or lacks privileges, the provider fails to allocate IDs. The fault lies outside the entity's `@Table` even though the exception occurs on `persist`.

### 12.5. Avoid cramming qualified names into sequenceName

Some developers put `sequenceName="sales.purchase_order_seq"` alongside `schema="sales"`. Depending on provider and dialect, that can cause double qualification or unexpected quoting. Prefer separating `schema` metadata where supported and verify generated SQL.

## 13. @AttributeOverride, @AssociationOverride, and Embedded Names

### 13.1. Reusing an Embeddable with different column names

~~~java
@Embeddable
public class Money {
    @Column(name = "amount")
    private BigDecimal amount;

    @Column(name = "currency")
    private String currency;
}
~~~

An `Order` holds two `Money` fields:

~~~java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "amount",
        column = @Column(name = "total_amount")
    ),
    @AttributeOverride(
        name = "currency",
        column = @Column(name = "total_currency")
    )
})
private Money total;

@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "amount",
        column = @Column(name = "shipping_amount")
    ),
    @AttributeOverride(
        name = "currency",
        column = @Column(name = "shipping_currency")
    )
})
private Money shipping;
~~~

Without proper overrides, both embeddable properties attempt to map to the same **amount/currency** SQL columns, causing mapping collisions or overwritten values.

### 13.2. Java property paths vs SQL column names

In `@AttributeOverride`:
- **name="amount"** is the embeddable's Java property;
- **column = @Column(name="total_amount")** is the physical column.

For nested embeddables, property paths span multiple levels per the mapping rules, and path syntax/behavior must match spec and provider support.

### 13.3. AssociationOverride

If an embeddable contains an association needing different FK columns across multiple uses, **@AssociationOverride** specifies the respective join columns.

~~~java
@AssociationOverride(
    name = "contact",
    joinColumns = @JoinColumn(
        name = "billing_contact_id"
    )
)
~~~

**contact** is the Java property path, and **billing_contact_id** is the SQL FK column. Do not swap them.

### 13.4. Renaming an embeddable field does not necessarily change the DB

Refactoring Java field **total** to **grandTotal** while keeping `@AttributeOverrides` pointed at the same physical columns does not force a DB rename. Conversely, refactoring Java property **amount → value** inside `Money` requires updating override paths even if the SQL column remains `total_amount`.

## 14. JPQL, Criteria API, and Native SQL Are Affected Differently

### 14.1. JPQL goes through entity metadata

~~~java
List<PurchaseOrder> orders = em.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.status = :status
    """,
    PurchaseOrder.class
)
.setParameter("status", "PAID")
.getResultList();
~~~

The provider uses `@Entity`/`@Table`/`@Column` mappings to translate **PurchaseOrder.status** into the right SQL table/column. Renaming an SQL column in the DB while updating the mapping lets JPQL remain unchanged.

### 14.2. Criteria API uses metamodel attributes

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

cq.select(root).where(
    cb.equal(root.get("status"), "PAID")
);

List<PurchaseOrder> result =
    em.createQuery(cq).getResultList();
~~~

**root.get("status")** is the Java persistent attribute name. Do not replace it with **"order_status"** unless the entity actually defines a property by that name.

With the static JPA metamodel, typed attributes reduce string refactoring mistakes.

### 14.3. Native SQL uses physical names

~~~java
List<?> rows = em.createNativeQuery(
    """
    select o.order_id, o.order_status
    from sales.purchase_orders o
    where o.order_status = :status
    """
)
.setParameter("status", "PAID")
.getResultList();
~~~

Native SQL must follow exact DB syntax and qualification. `@Column(name="order_status")` **does not rewrite an incorrect native SQL string**.

### 14.4. Places easily missed when renaming a DB column

When renaming **order_status → status_code**:
- JPQL using `o.status` can stay unchanged if mappings update;
- Criteria `root.get("status")` can stay unchanged;
- Native SQL must change `order_status` → `status_code`;
- Views, reports, stored procedures, functions, and triggers need review;
- Index and constraint definitions need review;
- DTO projections via native SQL aliases may change;
- Data migrations/backfills may need dual-column compatibility.

### 14.5. Native result mapping and aliases

When using SQL projections:

~~~sql
SELECT o.order_id AS id,
       o.order_status AS status
FROM sales.purchase_orders o;
~~~

**AS id/status** are output aliases; they may be consumed by DTO/result mappings and are not synonymous with real column names. Do not confuse a `SELECT` alias with `@Column(name)` when diagnosing failures.

### 14.6. Schema/column names cannot be bound via :param

In JPQL or native SQL, bind parameters represent **values**, not table/column identifiers. Building dynamic SQL by concatenating raw user input into schema/table names introduces SQL injection and cross-tenant access risks. Use explicit allowlists, metadata, and multi-tenancy strategies instead.

## 15. Physical Names Impact DDL, Constraints, and Indexes

JPA metadata does more than serve `SELECT`/`UPDATE`. When a provider generates schemas, names of **tables, columns, foreign keys, unique constraints, and indexes** appear in the DDL.

### 15.1. Combined metadata example

~~~java
@Entity(name = "PurchaseOrder")
@Table(
    name = "purchase_orders",
    schema = "sales",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_orders_external_ref",
            columnNames = {"external_ref"}
        )
    },
    indexes = {
        @Index(
            name = "ix_orders_customer_status",
            columnList = "customer_id, order_status"
        )
    }
)
public class PurchaseOrder {

    @Id
    @Column(name = "order_id")
    private Long id;

    @Column(name = "external_ref", nullable = false)
    private String externalReference;

    @Column(name = "order_status", nullable = false)
    private String status;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "customer_id",
        referencedColumnName = "customer_id",
        foreignKey = @ForeignKey(
            name = "fk_orders_customer"
        )
    )
    private Customer customer;
}
~~~

This is an illustrative mapping; `Customer` must be declared as an entity with matching imports. **Physical identifiers** in `@UniqueConstraint`, `@Index`, and `@JoinColumn` differ from Java names **externalReference/status/customer**.

### 15.2. Conceptual corresponding DDL

~~~sql
CREATE TABLE sales.purchase_orders (
    order_id BIGINT PRIMARY KEY,
    external_ref VARCHAR(255) NOT NULL,
    order_status VARCHAR(24) NOT NULL,
    customer_id BIGINT NOT NULL,

    CONSTRAINT uk_orders_external_ref
        UNIQUE (external_ref),

    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES sales.customers(customer_id)
);

CREATE INDEX ix_orders_customer_status
ON sales.purchase_orders (
    customer_id,
    order_status
);
~~~

Providers and databases may emit different column types, index syntax, or constraint ordering. This script is not 100% guaranteed across all JPA implementations.

### 15.3. Renaming a constraint does not alter data

Renaming **uk_orders_external_ref** to **uk_purchase_orders_external_reference** keeps data and columns intact; only the constraint object name changes. Still, migration tools, database metadata, and any error handlers matching constraint names must be updated.

### 15.4. Constraint/index names have their own uniqueness scope

In some databases, index names must be unique across the schema/database namespace rather than solely within each table; other databases enforce different rules. Naming every index **ix_status** across entities can cause schema generation collisions. Use descriptive prefixes like `ix_orders_status` and `ix_invoices_status`, and check identifier length limits.

### 15.5. Table/column names in SQL migrations must match mappings

If Java specifies:

~~~java
@Column(name = "external_ref")
private String externalReference;
~~~

while the migration creates **external_reference**, startup schema validation can fail; or if unvalidated, the app fails on the first SQL statement.

Reviews should compare **mappings against migrations**, not merely Java field names.

### 15.6. DDL generation is not a migration engine

JPA/Hibernate schema generation is helpful in dev/test, whereas production normally relies on migrations managed by Flyway, Liquibase, or dedicated pipelines.

**Adding `@Index`, `@UniqueConstraint`, or `@Table(schema=...)` does not guarantee production tables automatically update.** SQL migrations must be deployed and verified.

## 16. Schema Drift and Safe Table/Column Renaming

**Schema drift** happens when application mappings, the live database, and external scripts/tools stop agreeing on object names.

### 16.1. A minor rename can affect many components

Suppose you change:

~~~text
sales.orders → sales.purchase_orders
sales.orders.status → sales.purchase_orders.order_status
~~~

Components that may require updates:
- `@Table` and `@Column`;
- `@JoinColumn`/`@JoinTable` in related entities;
- DDL migrations;
- Views and materialized views;
- Triggers, stored procedures, and functions;
- Native SQL inside the application;
- ETL/batch scripts;
- DB grants;
- Index/constraint names if conventions require;
- Reports/dashboards;
- CDC configurations and downstream consumers;
- Tests, fixtures, and monitoring queries.

Renaming mappings in Java does not fix all downstream dependencies.

### 16.2. In-place rename

Illustrative PostgreSQL migration:

~~~sql
ALTER TABLE sales.orders
RENAME TO purchase_orders;

ALTER TABLE sales.purchase_orders
RENAME COLUMN status TO order_status;
~~~

If only a single application version runs within a maintenance window, this may suffice after checking all dependencies. In multi-version rolling deployments, **the old version may still query `sales.orders`** after the migration has renamed the table.

### 16.3. Expand-and-contract for rolling deployments

When old and new app versions coexist:
1. **Expand:** add columns/tables/mappings compatible with both versions, or establish compatibility views/designed dual-writes.
2. **Backfill:** synchronize legacy data into the new structure.
3. **Deploy:** switch reads and writes to the new names.
4. **Observe:** confirm no clients remain on the old names.
5. **Contract:** remove old columns/tables/views once no dependencies remain.

Not every rename only needs an extra column; triggers or sync protocols may be required to keep data consistent while two schema versions are active.

### 16.4. Changing a table's schema

In PostgreSQL:

~~~sql
ALTER TABLE public.purchase_orders
SET SCHEMA sales;
~~~

This moves the table's namespace; it does not create a copy in `sales`. Consider:
- Privileges;
- Foreign keys and dependent objects;
- Session `search_path`;
- Migration ordering;
- SQL scripts still referencing `public.purchase_orders`;
- Rollback strategy;
- Downtime or lock behavior.

**Never simply edit `@Table(schema="sales")` expecting production to move the table from `public` to `sales` on its own.**

### 16.5. Post-deploy verification

Practical verification steps:
- Connect using the **actual application DB role**;
- Inspect actual tables, columns, schemas, and catalogs;
- Execute a JPA `find` and a JPQL query;
- Execute common relationship joins;
- Test ID generators;
- Test native SQL queries;
- Verify SELECT/INSERT/UPDATE privileges;
- Check across multiple nodes/versions if rollout is still underway.

### 16.6. Schema validation does not prove everything works

Hibernate supports modes like **validate** to cross-check parts of mappings against schemas:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
~~~

However, checking indexes, `CHECK` constraints, privileges, triggers, stored procedures, cross-schema associations, and naming behavior depends on the provider. A clean startup validation **does not guarantee** all SQL paths and business constraints are valid. Integration tests covering critical access paths remain necessary.

### 16.7. Do not disguise a semantic change as a rename migration

If table **orders** currently stores purchase orders, renaming it to **purchase_orders** is purely a rename. Moving a subset of rows to another table while altering constraints is a **data migration**, not just naming metadata. Define semantics, row identities, backfills, and transaction consistency clearly.

## 17. Multi-Tenancy and Schema-per-Tenant

A multi-tenant design may share table names while isolating schemas:

~~~text
Database: app_db
  |
  +-- tenant_acme
  |     +-- purchase_orders
  |     +-- customers
  |
  +-- tenant_beta
  |     +-- purchase_orders
  |     +-- customers
  |
  +-- shared
        +-- currencies
~~~

Each tenant owns a **purchase_orders** table, yet they are distinct tables. **The schema name is part of an SQL object's identity**.

### 17.1. Hard-coding schema in @Table does not fit dynamic tenant switching

~~~java
@Table(
    name = "purchase_orders",
    schema = "tenant_acme"
)
~~~

explicitly binds the mapping to `tenant_acme`. When handling `tenant_beta`, changing a Java `tenantId` variable will not make the annotation rewrite schemas across queries.

Fixed-schema mappings suit single-tenant or shared-table scopes; dynamic schema-per-tenant requires tenant-aware connection management or SQL identifier qualification mechanisms.

### 17.2. Hibernate multi-tenancy is provider-specific

Hibernate provides mechanisms to resolve tenants, manage connections, and adjust namespaces or datasources depending on version and strategy. Interface and property names vary across versions; consult the exact Hibernate release documentation.

**Do not treat Hibernate's multi-tenancy strategy as a portable standard across all Jakarta Persistence providers.**

### 17.3. Changing search_path on pooled connections must be managed carefully

One DB-specific approach sets PostgreSQL `search_path` for a tenant:

~~~sql
SET search_path TO tenant_acme, public;
~~~

If that connection returns to the pool without resetting `search_path`, the next request for `tenant_beta` may inadvertently read **tenant_acme.purchase_orders**.

This is a **cross-tenant data leak**, not merely a "table not found" bug.

Safeguards required:
- Derive the tenant from authenticated identity and server-side authorization;
- Allow only schema names from a server-managed allowlist;
- Set the namespace before any SQL executes in the transaction;
- Reset/restore connection state upon return to the pool;
- Test concurrency across tenants;
- Use reliable provider multi-tenancy/connection management instead of scattering `SET search_path` across repositories.

### 17.4. SET LOCAL in PostgreSQL

Where transaction-scoped behavior applies, an option is:

~~~sql
BEGIN;
SET LOCAL search_path TO tenant_acme, public;
SELECT * FROM purchase_orders;
COMMIT;
~~~

**SET LOCAL** scopes the setting to the PostgreSQL transaction, lowering session leakage risk when used properly. Still, it:
- Does not prevent injection if tenant names come from untrusted input;
- Does not begin a transaction if the app hasn't started one;
- Does not protect connection pools or queries run prior to `SET LOCAL`;
- Does not replace tenant authorization;
- Is not portable across all databases.

### 17.5. Never concatenate raw tenantId into SQL

Extremely dangerous:

~~~java
String sql = "select * from " +
    request.getTenantId() + ".purchase_orders";
~~~

An unvalidated tenant identifier can inject SQL or access arbitrary schemas. JDBC bind parameters cannot bind table/schema identifiers as regular values.

Map **authenticated tenant identity → predefined schema**; enforce identifier quoting/allowlisting and appropriate provider/driver controls.

### 17.6. Separate schemas do not replace row-level authorization

Even with per-tenant schemas, the application must verify:
- Caller is authorized for that tenant;
- Only the matching datasource/schema is selected;
- Shared tables enforce tenant constraints where applicable;
- Background jobs and cache keys isolate tenants;
- Migrations execute against the right tenants.

Merely knowing the string `tenant_acme` must never grant permission to query or modify it.

### 17.7. Multi-tenancy and sequence names

When tenants own separate tables/sequences:
- `tenant_acme.purchase_order_seq`;
- `tenant_beta.purchase_order_seq`;

generators must target the active tenant namespace. Accidentally sharing one sequence alters ID allocation/permissions; a missing tenant-specific sequence fails `persist` even if the table exists.

### 17.8. Per-tenant migrations

Adding `order_status` on `tenant_acme.purchase_orders` while skipping `tenant_beta` creates schema drift. Required practices:
- Migration orchestration per tenant;
- Tracking schema versions per tenant;
- Backward compatibility during rolling deployments;
- Monitoring tenant migration failures;
- Blocking requests to unmigrated tenants when incompatible.

### 17.9. Alternatives: tenant_id and database-per-tenant

Schema-per-tenant is not the only pattern:

| Strategy | Isolation Approach | Metadata Impact |
|---|---|---|
| Shared tables + `tenant_id` | Single table, `tenant_id` discriminator | Needs tenant predicates/RLS and constraints |
| Schema-per-tenant | Identical table names across schemas | Namespace picked per tenant; per-schema migrations |
| Database-per-tenant | Dedicated databases/catalogs/connections | Datasource/catalog routing; multi-DB operations |
| Hybrid | Mixed shared and tenant-specific tables | Clear per-group mapping boundaries |

An application may use a fixed schema for shared tables and dynamic tenant schemas for business tables. Understand each mapping's scope and SQL context instead of setting identical `@Table(schema=...)` everywhere.

## 18. Security: Table and Schema Names Are Not Harmless Metadata

### 18.1. Least privilege

The application DB role should hold only:
- Connect rights to the appropriate DB;
- `USAGE`/`CREATE` privileges on schemas only when genuinely required;
- `SELECT`/`INSERT`/`UPDATE`/`DELETE` on necessary tables;
- Usage privileges on necessary sequences;
- No access to `audit` or private schemas unless required by business function.

Never grant broad privileges just to "fix" a misconfigured `@Table(schema=...)`.

### 18.2. Trusted default search path

In PostgreSQL, `search_path` governs SQL object lookup. If a schema in `search_path` lets untrusted roles create functions or objects, that creates name-resolution security risks beyond reading the wrong table.

Keep untrusted namespaces out of `search_path` during sensitive operations, and apply explicit schema qualification and privilege management.

### 18.3. SQL injection via identifiers vs via values

Binding:

~~~java
query.setParameter("status", userInput);
~~~

handles **values** safely compared to string concatenation. However, `userInput` carrying a **schema/table name** cannot be protected by binding `:status`; enforce identifier allowlists/mappings and never let clients specify raw schema names.

### 18.4. Logging can leak namespaces too

SQL logs can expose tenant schema names, sensitive tables, column names, or bind parameters. Avoid uncontrolled debug SQL/parameter logging in production. In multi-tenant systems, sanitize sensitive identifiers in logs and include correlation IDs.

### 18.5. Schema names do not replace data security

An authorization bug can select the wrong tenant schema even when `@Table` is spotless. Security requires testing per-tenant isolation, DB grants, and application authorization—not merely schema naming conventions.

## 19. Troubleshooting Table, Column, Catalog, and Schema Errors

When a JPA call fails over an SQL name, do not jump straight to assuming the entity or database is corrupt. Determine the **Java name**, **physical identifier**, **connection namespace**, **provider-generated SQL**, and **DB privileges**.

### 19.1. "relation/table does not exist"

PostgreSQL example:

~~~text
ERROR: relation "purchase_orders" does not exist
~~~

Possible causes:
- `@Table(name="purchase_orders")` while DB uses `orders`;
- Table exists in `sales`, query searches `public`;
- Connection `search_path` omits `sales`;
- Migration hasn't run on this database;
- Application connected to the wrong database;
- Quoted mixed-case table differs from unquoted identifier;
- Role lacks visibility/privileges on the object;
- Multi-tenant routing picked the wrong schema.

Checklist:
1. Confirm current JDBC URL, database, and user;
2. Inspect generated SQL;
3. Inspect schemas and tables in DB catalog;
4. Check `search_path`/default schema;
5. Check quoting and casing;
6. Check migration history and grants.

### 19.2. "column does not exist / invalid column name"

Possible causes:
- `camelCase` Java field while physical strategy expects a different `snake_case`;
- Stale `@Column(name=...)` after a rename migration;
- `@JoinColumn` specifies wrong FK column;
- Typo in `@AttributeOverride`;
- `@Column(table=...)` targets wrong secondary table;
- `@Index.columnList` or `@UniqueConstraint.columnNames` uses Java property instead of DB column;
- Native SQL still references old column names.

Read the actual SQL to see **which table the provider expects that column on**, rather than comparing names only against Java source.

### 19.3. Broken foreign key mapping

Example `@JoinColumn`:

~~~java
@JoinColumn(
    name = "customer_id",
    referencedColumnName = "customer_id"
)
~~~

while `Customer` maps its ID as `@Column(name="id")`. If the DB FK actually references **customers.id**, the wrong `referencedColumnName` breaks provider mapping/DDL resolution or joins. Check both the **owning table column** and **referenced table column**.

### 19.4. Startup failures before any SQL SELECT executes

Providers may throw metadata errors at bootstrap if:
- Duplicate logical or physical columns exist;
- `mappedBy` points to a nonexistent property;
- An `AttributeOverride` path is invalid;
- `@Column(table="...")` points to an unmapped table;
- Relationship join references are invalid;
- An entity conflicts between `@Table` and inheritance mapping.

Do not blame everything on "missing tables." Bootstrap mapping errors can stem purely from Java metadata.

### 19.5. Permission denied errors

~~~text
permission denied for schema sales
~~~

requires fixing grants, roles, and schema access; **changing `@Table(schema="public")` just to get a query running** can make the app access the wrong data. Fix roles/privileges or target the designed schema.

### 19.6. "sequence does not exist"

If an entity maps `sales.purchase_orders` while the generator looks for a sequence in `public`, `INSERT` can fail due to missing sequence or missing `USAGE` grant even when `SELECT` works.

Verify sequence name, schema, and generator configuration—not only `@Table`.

### 19.7. Quoted mixed-case lookups

If the actual PostgreSQL table is **"PurchaseOrders"**, SQL:

~~~sql
SELECT * FROM purchaseorders;
~~~

is not equivalent to:

~~~sql
SELECT * FROM "PurchaseOrders";
~~~

Do not arbitrarily mutate Java class casing; verify the quoted physical identifier, mapping, and dialect.

### 19.8. Identical mappings behaving differently across nodes

If node A and node B run identical code yet:
- A connects to the right DB;
- B uses a different JDBC URL;
- A has `search_path=sales`;
- B has `search_path=public`;
- A has newer migrations;
- B has older migrations;

the exact same Java query produces different outcomes. Log safe configuration fingerprints, schema versions, and tenant routing—don't just diff source code.

### 19.9. Quick troubleshooting table

| Symptom | Layer to Inspect | First Check |
|---|---|---|
| JPQL "unknown entity" | JPA entity naming | `@Entity(name)`, persistence unit scanning |
| JPQL "could not resolve property" | Java attribute naming | `status` vs `orderStatus`? |
| SQL "table not found" | `@Table`/default schema | Effective `schema.table`, DB connection |
| SQL "column not found" | `@Column`/naming strategy | Actual physical column |
| Wrong `@ManyToOne` SQL join | `@JoinColumn` | Physical FK/PK names |
| `@OneToMany(mappedBy)` bootstrap error | Java property reference | `mappedBy` is Java field name |
| Join table does not exist | `@JoinTable`/default namespace | Schema of link table |
| `ElementCollection` fails | `@CollectionTable`/`@Column` | FK and element value column |
| Secondary table fails | `@SecondaryTable`/`@Column(table)` | Table and PK join names |
| Cannot obtain generated ID | `@SequenceGenerator`/`TableGenerator` | Generator object schema/permission |
| Quoted identifiers fail | SQL case sensitivity | Double quotes, exact case |
| Works in dev, fails in prod | Migration/dialect/default naming | Actual schema and SQL |
| Cannot read tenant B | Tenant schema routing | Tenant ID → schema mapping |
| Reads another tenant's data | `search_path` leak/security | Connection reset, auth, tests |
| Schema changed yet API fails | Native SQL still uses old names | Search SQL strings and views |
| Index DDL error | `@Index` `columnList` | Physical column names; index namespace |
| Provider validate passes, runtime fails | Validation doesn't cover everything | Run integration queries |
| DB object exists yet permission denied | DB grants/owner | Role, schema privileges |
| Table in `public` instead of `sales` | Default schema/DDL | Migration and `@Table` mapping |
| Right schema name, wrong data | Wrong DB/replica/tenant | JDBC connection/transaction routing |

## 20. Verification Workflow Against a Real Database

A mapping test should answer: **Is JPA reading/writing the right SQL object in the right namespace?** Do not merely test that `em.persist` returns an ID.

### 20.1. Setting up a two-schema fixture with identical table names

On PostgreSQL:

~~~sql
CREATE SCHEMA IF NOT EXISTS sales;
CREATE SCHEMA IF NOT EXISTS archive;

CREATE TABLE sales.purchase_orders (
    order_id BIGINT PRIMARY KEY,
    order_status VARCHAR(24) NOT NULL
);

CREATE TABLE archive.purchase_orders (
    order_id BIGINT PRIMARY KEY,
    order_status VARCHAR(24) NOT NULL
);

INSERT INTO sales.purchase_orders(order_id, order_status)
VALUES (42, 'PAID');

INSERT INTO archive.purchase_orders(order_id, order_status)
VALUES (42, 'ARCHIVED');
~~~

In tests, ensure schemas and fixture rows are provisioned cleanly in isolated test databases, never running destructive DDL in production.

### 20.2. Entity mapping specifying explicit schema

~~~java
import jakarta.persistence.*;

@Entity(name = "PurchaseOrder")
@Table(name = "purchase_orders", schema = "sales")
public class PurchaseOrder {

    @Id
    @Column(name = "order_id")
    private Long id;

    @Column(name = "order_status", nullable = false)
    private String status;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getStatus() { return status; }
}
~~~

### 20.3. Test reading from the sales table, not archive

~~~java
@Test
void readsSalesSchemaNotArchive() {
    EntityManager em = emf.createEntityManager();

    try {
        PurchaseOrder order =
            em.find(PurchaseOrder.class, 42L);

        assertNotNull(order);
        assertEquals("PAID", order.getStatus());
    } finally {
        em.close();
    }
}
~~~

Having the same ID with different statuses in `archive` catches **wrong-schema reads** caused by misconfiguration. A fixture with only one table makes it hard to prove the provider qualified the namespace correctly.

### 20.4. Test JPQL using entity and property names

~~~java
@Test
void jpqlUsesEntityAndAttributeNames() {
    EntityManager em = emf.createEntityManager();

    try {
        List<PurchaseOrder> result = em.createQuery(
            """
            select o
            from PurchaseOrder o
            where o.status = :status
            """,
            PurchaseOrder.class
        )
        .setParameter("status", "PAID")
        .getResultList();

        assertEquals(1, result.size());
        assertEquals(42L, result.get(0).getId());
    } finally {
        em.close();
    }
}
~~~

The test uses **PurchaseOrder** (entity name) and **status** (Java property), not `sales.purchase_orders`/`order_status` inside JPQL.

### 20.5. Test SQL namespace independently of JPA

Using JDBC `DataSource`:

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(
         """
         select order_status
         from sales.purchase_orders
         where order_id = ?
         """
     )) {

    ps.setLong(1, 42L);

    try (ResultSet rs = ps.executeQuery()) {
        assertTrue(rs.next());
        assertEquals("PAID", rs.getString(1));
    }
}
~~~

This queries the database directly via SQL; it proves the `sales` fixture contains `PAID` without proving JPA mapping correctness. **Combining both tests** gives confidence that JPA reads the intended object.

### 20.6. Test omitted default schema

You can configure **a dedicated test persistence unit/mapping** omitting `@Table(schema=...)`, then deliberately set the connection `search_path` to `archive` to observe it reading `archive.purchase_orders`. This demonstrates namespace dependency.

Never try mutating a running mapped entity to swap schemas inside the same `EntityManagerFactory` expecting the provider to rebuild mappings. Mappings are normally fixed when creating the `EntityManagerFactory`.

### 20.7. Inspecting database metadata

JDBC `DatabaseMetaData` provides APIs such as:

~~~java
DatabaseMetaData md = connection.getMetaData();

try (ResultSet tables = md.getTables(
        null,
        "sales",
        "purchase_orders",
        new String[] {"TABLE"}
)) {
    while (tables.next()) {
        System.out.println(
            tables.getString("TABLE_SCHEM") + "." +
            tables.getString("TABLE_NAME")
        );
    }
}
~~~

The **catalog** and **schemaPattern** arguments depend on the JDBC driver and DB; database identifier case folding affects matching. Adjust casing/patterns per DB. Metadata lookup does not replace actual JPA query testing.

### 20.8. Test @JoinColumn and SQL joins

Create `Customer#100` in `sales.customers` and `Order#42` with `customer_id=100`. Test:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 42L);

assertEquals(
    100L,
    order.getCustomer().getId()
);
~~~

This example assumes `PurchaseOrder` has the **customer** field/getter defined earlier; do not copy the test verbatim onto a class lacking that association.

Enable SQL logging to verify the provider joins **sales.customers** on **customer_id**, rather than another table or column chosen by implicit naming.

### 20.9. Test association tables and secondary tables

For `@JoinTable`, `@CollectionTable`, and `@SecondaryTable`, populate fixtures with real data:
- A product having at least one tag;
- Non-empty alias element collection;
- An order with `internalNotes` in the secondary table;
- IDs existing in the expected schema.

Testing only empty collections can leave broken link-table mappings untested.

### 20.10. Test generator schema

Create a new entity using `@SequenceGenerator(sequenceName="purchase_order_seq", schema="sales")` and call `persist`/`flush` inside a test transaction. Namespace or privilege mistakes on sequences surface during ID allocation. Check sequence existence and schema separately via SQL to distinguish permission errors from naming errors.

### 20.11. Test explicit quoted identifiers

If a schema contains a legacy quoted table **"SalesOrders"**, create a matching test mapping and verify:
- Generated SQL quotes properly;
- Connection role holds permissions;
- JPQL entity name remains independent of SQL table name;
- Migrations use identical quoted identifiers.

Do not use H2 defaults as proof of PostgreSQL or Oracle case folding.

### 20.12. Test native SQL after renames

When a migration renames `order_status` → `status_code`, test:
- JPQL `o.status` via updated `@Column`;
- Native SQL querying `status_code`;
- DTO mappings and aliases;
- Any affected stored procedures or reporting SQL.

Calling only `repository.findById` will not catch stale native SQL strings inside infrequently used endpoints.

### 20.13. Test multi-tenant isolation

For schema-per-tenant:
1. Tenant A holds `Order#42` `status=PAID`;
2. Tenant B holds `Order#42` `status=DRAFT`;
3. Request A reads `PAID`;
4. Request B reads `DRAFT`;
5. Reuse connections from the pool across sequence A → B → A;
6. Confirm no `search_path`/session leakage occurs;
7. Verify forged tenant names are rejected;
8. Verify DB grants and schema migration versions.

Running a single tenant in a single JVM test does not prove schema-switching isolation.

### 20.14. SQL logging and security

In tests, enable provider SQL logging to observe generated SQL. In production, never turn on unrestricted SQL debug logging when queries carry sensitive data.

### 20.15. Summary of integration verification

A trustworthy mapping should be verified for:
- Real database schema having tables and columns;
- JPA entities accessing the right row and namespace;
- JPQL using proper entity/property names;
- Native SQL using accurate physical identifiers;
- Relationships and auxiliary tables functioning end-to-end;
- Valid generators and permissions;
- Tenant routing preventing data leaks;
- Migrations matching deployment order.

Never rely solely on reading annotations to conclude runtime metadata is right.

## 21. Example: Migrating from a Legacy Schema to a Modern Schema

Suppose a legacy system has:

~~~text
Database: sales_db
Schema: legacy
Table: ORD_HDR
Columns: ORD_ID, CUST_ID, STS_CD, TOT_AMT
~~~

Modern Java code uses clean domain names:

~~~java
@Entity(name = "PurchaseOrder")
@Table(name = "ORD_HDR", schema = "legacy")
public class PurchaseOrder {

    @Id
    @Column(name = "ORD_ID")
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(
        name = "CUST_ID",
        referencedColumnName = "CUST_ID"
    )
    private Customer customer;

    @Column(name = "STS_CD")
    private String status;

    @Column(name = "TOT_AMT")
    private BigDecimal totalAmount;
}
~~~

### 21.1. No need to alter SQL tables when refactoring Java classes

In JPQL:

~~~sql
select o from PurchaseOrder o where o.status = :status
~~~

still accesses the legacy table cleanly. Benefit: Java code stays readable without forcing an immediate production schema rename.

### 21.2. Legacy uppercase may require clear case rules

On Oracle with unquoted identifiers, uppercase conventions are normal. On PostgreSQL with a quoted legacy table **"ORD_HDR"**, mapping and SQL dialect must quote accurately. Never equate every uppercase string with quoted identifiers.

### 21.3. When deciding to rename the DB later

Suppose you move `legacy.ORD_HDR` → `sales.purchase_orders`:
1. Identify schema owner, grants, and dependencies;
2. Plan migration and backfill;
3. Handle old/new app compatibility;
4. Update `@Table`/`@Column`, joins, secondary tables, and generators;
5. Update native SQL and ETL jobs;
6. Test against a production-like database and role;
7. Monitor errors post-rollout.

### 21.4. Java refactoring and DB changes can be decoupled

| Change | Requires Immediate SQL Schema Edit? | Other Places to Inspect |
|---|---|---|
| Java class `PurchaseOrder` → `SalesOrder`, keeping `@Entity` name | Not necessarily | Imports, Java APIs |
| `@Entity(name="PurchaseOrder")` → `"SalesOrder"` | Not necessarily | JPQL entity references |
| Java field `status` → `state`, keeping `@Column` | Not necessarily | JPQL paths, Criteria, getters |
| `@Column(name="STS_CD")` → `"order_status"` | Yes if DB still has `STS_CD` | Migration/native SQL |
| `@Table(schema="legacy")` → `"sales"` | Yes if table hasn't moved | Namespace, grants, migration |
| SQL table `ORD_HDR` → `purchase_orders` | Yes | `@Table`, scripts, views, grants |
| SQL column `CUST_ID` → `customer_id` | Yes | `@JoinColumn`, FK, SQL |
| Rename constraint | Yes if physical change desired | Migration, error handling |
| Change Hibernate physical naming strategy | Potentially | Effective mapping, migration, SQL logs |

## 22. Practice Exercises

These exercises help identify **which names belong to Java/JPA metadata vs the SQL database**, and evaluate consequences when changing tables, columns, catalogs, and schemas. For each exercise, answer both: "Which mapping/SQL is right?" and "What must be verified against a real database?"

### Exercise 1. Distinguish an entity's three names

Given:

~~~java
@Entity(name = "OrderRecord")
@Table(name = "purchase_orders", schema = "sales")
public class PurchaseOrder {
    @Id
    private Long id;
}
~~~

Identify:
- Java class name;
- JPQL entity name;
- SQL table name;
- SQL schema;
- A valid JPQL SELECT;
- A valid SQL SELECT for PostgreSQL.

### Exercise 2. Property name differs from column name

Field:

~~~java
@Column(name = "order_status")
private String status;
~~~

Write a JPQL WHERE filtering for status `PAID` and the equivalent SQL WHERE. Why is `o.order_status` invalid in JPQL if the entity has no Java property named `order_status`?

### Exercise 3. Renaming a Java field while keeping the DB column

A developer refactors field **status → state** while retaining `@Column(name="order_status")`. Which items must change:
- Java accessors;
- JPQL;
- Criteria `root.get(...)`;
- SQL migration;
- Native SQL?

Explain why the DB column can stay unchanged.

### Exercise 4. Changing @Entity(name) while keeping @Table

Change:

~~~java
@Entity(name = "PurchaseOrder")
~~~

to:

~~~java
@Entity(name = "SalesOrder")
~~~

while keeping `@Table(name="purchase_orders")`. What happens to existing JPQL using `FROM PurchaseOrder`? Must the SQL table change?

### Exercise 5. Default table naming

Remove `@Table` from `PurchaseOrder`. Can you be sure the provider creates/reads table `purchase_order`? Explain the roles of implicit and physical naming strategies.

### Exercise 6. Default @Column

Java field **createdAt** lacks `@Column`. Is the database column guaranteed to be `created_at`? Design a test and SQL log check to confirm the physical name.

### Exercise 7. catalog vs schema

Compare namespaces in PostgreSQL, SQL Server, MySQL, and Oracle:
- How does each DBMS use catalog/database/schema?
- Common qualification syntax?
- Why shouldn't `@Table(catalog="SalesDb", schema="sales")` be copied verbatim across all four DBs?

### Exercise 8. PostgreSQL search_path

Two tables exist:
- `public.purchase_orders`, `status=TEST`;
- `sales.purchase_orders`, `status=PAID`.

The entity only declares `@Table(name="purchase_orders")`. When `search_path` is `public, sales`, what result might return? What if changed to `sales, public`? Suggest ways to avoid accidental table selection.

### Exercise 9. SQL Server database and schema

Write an SQL SELECT querying `SalesDb.sales.purchase_orders`. Identify the catalog/database, schema, and table. Which permissions can fail the query even when the object exists?

### Exercise 10. Quoted identifiers in PostgreSQL

Database created:

~~~sql
CREATE TABLE "SalesOrders" (
    "OrderId" BIGINT PRIMARY KEY
);
~~~

Why might `SELECT * FROM SalesOrders` fail? Write the correct SQL and describe how JPA mappings must align with quoting and casing.

### Exercise 11. Reserved words

An entity `@Table(name="order")` causes a syntax error. Propose two solutions:
- Rename the table to avoid the keyword;
- Quote the identifier per dialect/provider.

Discuss portability trade-offs across databases.

### Exercise 12. Index and constraint names

Given:

~~~java
@Column(name = "external_ref")
private String externalReference;
~~~

When writing `@UniqueConstraint(columnNames=...)`, should you pass `external_ref` or `externalReference`? Write an `@Index` example covering `customer_id` and `order_status`.

### Exercise 13. Foreign key names

~~~java
@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

Distinguish among:
- `customer`;
- `customer_id`;
- `fk_order_customer`.

Which column sits in the `orders` table? Which name identifies the constraint when using `@ForeignKey`?

### Exercise 14. referencedColumnName

`Customer.id` maps `@Column(name="customer_pk")`. `Order.customer` uses `@JoinColumn(name="customer_id")`. If you add `referencedColumnName="id"`, how can it break? When can you omit `referencedColumnName` to rely on the default referenced primary key?

### Exercise 15. mappedBy

Parent declares:

~~~java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
~~~

If the child renames Java field `customer` to `buyer` while the SQL column remains `customer_id`, what should `mappedBy` become? Why should `mappedBy` not become `customer_id`?

### Exercise 16. Composite FK including tenant_id

`Customer` has composite key `tenant_id`/`customer_number`. `PurchaseOrder` has `customer_tenant_id`/`customer_number`. Write `@JoinColumns` and analyze cross-tenant risks if `tenant_id` were dropped from the join.

### Exercise 17. JoinTable schema

`Product` and `Tag` share a many-to-many via `catalog.product_tags`. Write `@JoinTable` with appropriate schema/catalog, `joinColumns` `product_id`, and `inverseJoinColumns` `tag_id`. If `schema` is omitted while the connection defaults to `public`, what errors can occur?

### Exercise 18. ElementCollection

A `Product` holds `Set<String> aliases`, persisted in `catalog.product_aliases(product_id, alias_name)`. Write `@ElementCollection`, `@CollectionTable`, and `@Column`. Distinguish the FK column from the value column.

### Exercise 19. Secondary table

`Order` stores `status` in `sales.purchase_orders` and `notes` in `sales.order_details`. Write `@SecondaryTable` and `@Column(name="internal_notes", table="order_details")`. What happens if the `table` attribute is omitted?

### Exercise 20. Embeddable overrides

`Order` holds `Money total` and `Money shipping`, each `Money` containing `amount` and `currency`. Write `@AttributeOverrides` so columns do not collide. Do the left-hand `name` attribute and the nested `@Column` name live in the same namespace?

### Exercise 21. Sequence namespace

The order table sits in `sales.purchase_orders`, and the sequence sits in `sales.purchase_order_seq`. Write `@SequenceGenerator`. If the provider searches `public.purchase_order_seq`, when might `INSERT` fail? Does the fault necessarily lie in `@Table`?

### Exercise 22. Changing physical naming strategy

An older Spring Boot/Hibernate release produced `order_status`, while a newer version generates `orderStatus`. The DB still has `order_status`. Propose a safe plan for switching strategies or preserving mapping compatibility.

### Exercise 23. Native SQL is not rewritten by metadata

Java field `status` maps to `order_status`. A native query uses `WHERE status = :status`, while the DB only has `order_status`. Why doesn't `@Column` automatically rewrite native SQL strings? Write the corrected query.

### Exercise 24. JPQL and Criteria

Write the same filter `order.status="PAID"` in both JPQL and Criteria API. In Criteria `root.get(...)`, do you pass `status` or `order_status`? Why?

### Exercise 25. Renaming a table in production

Rename `sales.orders` to `sales.purchase_orders`. List all components to review: mappings, migrations, grants, views, ETL, native SQL, sequences, constraints, and rolling deployments. Why isn't changing an annotation a database migration?

### Exercise 26. Moving a table between schemas

Move `public.purchase_orders` to `sales.purchase_orders`. Write illustrative PostgreSQL DDL plus a plan to update `@Table`, default schemas, grants, and services using the old table.

### Exercise 27. Schema drift

The app has `@Column(name="external_ref")`, while the DB column is `external_reference`. What can Hibernate `validate` catch? What further checks remain necessary if validation passes yet runtime queries fail?

### Exercise 28. Schema-per-tenant multi-tenancy

Tenants A and B both have `purchase_orders`, with differing data for `Order#42`. Propose a tenant schema selection architecture and at least five tests proving a tenant B request cannot read tenant A's data.

### Exercise 29. Connection pool search_path leakage

Request A sets `search_path=tenant_acme` and returns the connection to the pool without resetting it. Request B checks out that connection. Describe a data-leak scenario and mitigations using transaction-local settings, provider multi-tenancy, and connection cleanup.

### Exercise 30. SQL injection via schema names

An endpoint reads `tenantSchema` from a query parameter and concatenates:

~~~java
"SELECT * FROM " + tenantSchema + ".purchase_orders"
~~~

Why doesn't `:param` binding solve dynamic SQL identifiers? Propose allowlist mappings and tenant authorization derived from the authenticated context.

### Exercise 31. Database metadata

Using JDBC `DatabaseMetaData.getTables(...)` to list tables in schema `sales`, what differences in `catalog`, `schemaPattern`, and case can make identical code return different results on PostgreSQL vs MySQL?

### Exercise 32. Testing two schemas with identical table names

Create:
- `sales.purchase_orders(order_id=42, order_status=PAID)`;
- `archive.purchase_orders(order_id=42, order_status=ARCHIVED)`.

Write an entity `@Table(schema="sales")` and an integration test asserting `find(42).status == PAID`. Explain why this fixture verifies schema mapping better than testing with a single table.

### Exercise 33. Schema/catalog across PostgreSQL databases

A developer assigns `catalog="inventory_db"` on a PostgreSQL entity hoping to read another database. Why is this non-portable and usually unsuitable for cross-database queries in PostgreSQL? Propose datasource/service boundaries if two separate databases truly exist.

### Exercise 34. Roles and schema permissions

`sales.purchase_orders` exists, yet the application gets permission denied. List checks for DB roles, schema/table grants, sequence permissions, and connection current user. Why is switching `@Table(schema="public")` just to make the query run dangerous?

### Exercise 35. Legacy mapping synthesis

Design mappings for a legacy system:
- Tables **legacy.ORD_HDR**, **legacy.CUST**, **legacy.ORD_DETAIL**;
- PKs **ORD_ID**, **CUST_ID**;
- `Order` has Java properties **id/status/customer/notes**;
- SQL columns **ORD_ID/STS_CD/CUST_ID/NOTE_TEXT**;
- Notes stored in a secondary table;
- Orders use sequence **legacy.ORD_SEQ**;
- JPQL still uses entity name **PurchaseOrder**;
- Reporting native SQL needs to SELECT from `legacy.ORD_HDR`.

Write `@Entity`/`@Table`/`@Column`/`@JoinColumn`/`@SecondaryTable`/`@SequenceGenerator` plus illustrative SQL and JPQL. Highlight portability issues if the DB uses quoted uppercase identifiers.

### Exercise 36. Migrating with multiple versions live

Old app queries `sales.orders`, new app queries `sales.purchase_orders`. Using rolling deployments with zero downtime, design an expand-and-contract / compatibility view strategy ensuring both versions read and write accurately during the rollout window.

### Exercise 37. Rename impact on caching

If an entity mapping switches from `sales.orders` to `sales.purchase_orders` while `EntityManagerFactory` or provider caches still hold prior-deployment state, what must be considered regarding schema migrations, cache regions, invalidation, and compatibility? Can you assume editing `@Table` automatically clears caches?

### Exercise 38. Testing provider migration

An application migrates from Hibernate to another JPA provider. Which implicit naming assumptions require testing:
- Default table/column names;
- Quoting;
- Join tables;
- Secondary tables;
- Schema/catalog;
- Sequences;
- Generated DDL?

Why do explicit mappings and integration tests matter more than clean compilation?

### Exercise 39. Index column list mismatch

`@Table(indexes=@Index(columnList="createdAt"))` while the physical DB column is `created_at`. How should this be fixed? Explain why `@Index.columnList` expects physical column identifiers rather than JPQL property paths.

### Exercise 40. Designing a naming convention

A new project uses PostgreSQL and JPA:
- Choose conventions for tables, columns, indexes, foreign keys, and sequences;
- Decide how schema names are specified;
- Define quoting and reserved-word rules;
- Define explicit mapping policy for legacy tables;
- Define schema migration ownership;
- Define testing standards for JPQL, native SQL, and multi-tenancy.

Discuss trade-offs between implicit naming (fewer annotations) and explicit naming (less coupling to framework configuration).

## 23. Quick Reference on Names and Scope

| Configuration / API | Java/JPA or SQL Name? | Example | Reminder |
|---|---|---|---|
| Java class | Java | PurchaseOrder | Not necessarily the SQL table |
| `@Entity(name)` | JPQL entity | PurchaseOrder | Used after `FROM` in JPQL |
| Java field | Java/JPQL property | status | Used as `o.status` |
| `@Table(name)` | SQL table | purchase_orders | Entity's primary table |
| `@Table(schema)` | SQL schema | sales | DBMS/dialect dependent |
| `@Table(catalog)` | Catalog/database metadata | SalesDb | Not uniformly portable |
| `@Column(name)` | SQL column | order_status | Distinct from property name |
| `@JoinColumn(name)` | Owning table FK SQL column | customer_id | Not relationship property |
| `@JoinColumn(referencedColumnName)` | SQL referenced column | customer_id | Must match target column |
| `@ForeignKey(name)` | SQL constraint | fk_order_customer | Not FK column |
| `@JoinTable(name)` | SQL association table | product_tags | Has its own schema if declared |
| `@CollectionTable(name)` | SQL collection table | product_aliases | For ElementCollection |
| `@SecondaryTable(name)` | SQL secondary table | order_details | One entity across tables |
| `@Column(table)` | SQL secondary table selector | order_details | Not column name |
| `@AttributeOverride(name)` | Java property path | amount | Nested `@Column` picks SQL column |
| `@AssociationOverride(name)` | Java association path | contact | Nested `JoinColumn` is SQL |
| `@OneToMany(mappedBy)` | Owning-side Java field | customer | Not SQL FK column |
| `@SequenceGenerator(name)` | JPA generator name | order_seq_gen | Referenced by `@GeneratedValue(generator=...)` |
| `@SequenceGenerator(sequenceName)` | SQL sequence | purchase_order_seq | Needs right namespace |
| `@UniqueConstraint(columnNames)` | SQL column names | external_ref | DDL metadata |
| `@Index(columnList)` | SQL column identifiers | customer_id,order_status | Never use Java fields |
| JPQL `FROM`/`WHERE` | JPA entity/property | PurchaseOrder/status | Provider translates to SQL |
| Criteria `root.get` | Java persistent attribute | status | Never use physical column name |
| Native SQL | SQL identifiers | sales.purchase_orders | Not rewritten by mapping |
| Default schema | JDBC/provider/DB session | sales | Inconsistent across DBs |
| Hibernate naming strategies | Provider-specific naming | camelCase → snake_case | Must test effective SQL |
| `search_path` | PostgreSQL namespace resolution | sales,public | Carries pool/tenant leak risk |
| Quoted identifier | Exact physical DB name | "SalesOrders" | Case/keyword semantics |

## 24. Checklist for Mapping Table, Column, Catalog, and Schema Names

### 24.1. Verify Java/JPA metadata

1. **Have you separated Java class name from `@Entity(name)`?** Which name does JPQL use?
2. **Does `@Table(name)` match the real physical table?**
3. **Should `@Table(schema)` be declared explicitly?**
4. **Does `@Table(catalog)` fit the target DBMS?**
5. **Does `@Column(name)` match migrated columns?**
6. **Do you keep in mind default names aren't always `snake_case`?**
7. **Have provider implicit and physical naming strategies been identified?**
8. **Did a Hibernate or Spring Boot upgrade change the naming strategy?**
9. **Are there quoted identifiers or case-sensitive names?**
10. **Do any table/column names collide with reserved keywords?**
11. **Do long names exceed database identifier length limits?**
12. **Do two entities accidentally map to the same physical table?**
13. **Are there multiple persistence units with differing defaults?**

### 24.2. Relationships and auxiliary tables

14. **Does `@JoinColumn.name` match the FK column on the owning table?**
15. **Does `referencedColumnName` match the column on the referenced table?**
16. **Do `@ManyToOne(optional=false)` and FK `NOT NULL` reflect the domain?**
17. **Does `mappedBy` use the Java property name rather than an SQL column?**
18. **Do composite `@JoinColumns` cover every PK/FK component?**
19. **Does `@JoinTable` specify the right name/schema/catalog for the link table?**
20. **Are `joinColumns` and `inverseJoinColumns` oriented properly?**
21. **Does `@CollectionTable` point to the table storing the element collection?**
22. **Does `@Column` on an `ElementCollection` name the value column correctly?**
23. **Does `@SecondaryTable` specify the right table name and PK join?**
24. **Does `@Column(table=...)` target the right secondary table?**
25. **Is `@AttributeOverride.name` the right Java embeddable path?**
26. **Does `@AssociationOverride` target the right association property and FK columns?**
27. **Do `JOINED` inheritance and PK join columns fit the schema?**

### 24.3. ID generators, DDL, and database namespaces

28. **Does the sequence/table generator specify the exact SQL object name?**
29. **Are sequence schema/catalog aligned with the entity table and dialect?**
30. **Does `GeneratedValue.generator` match `@SequenceGenerator.name`?**
31. **Are `allocationSize` and sequence increment configured compatibly?**
32. **Does the DB role hold privileges on the sequence/generator table?**
33. **Does `@Index.columnList` use physical column names?**
34. **Does `@UniqueConstraint.columnNames` match actual columns?**
35. **Do FK/unique/index constraint names avoid collisions?**
36. **Were schemas/tables created via migrations rather than annotations alone?**
37. **Has actual DDL been compared across test, staging, and production?**
38. **Are migration history and rollback plans prepared for renames?**
39. **Are data backfill and compatibility strategies ready for rolling deployments?**
40. **Were views, procedures, triggers, reports, ETL, and native SQL audited for old names?**

### 24.4. Catalog/schema and security

41. **Are you connected to the intended database, catalog, server, and role?**
42. **Are default schemas/`search_path` explicitly defined?**
43. **Are there identically named tables across multiple schemas?**
44. **Have app role privileges been verified on the exact schema and table?**
45. **Have you avoided over-granting permissions just to mask bad mappings?**
46. **If multi-tenant, is schema derived strictly from authenticated tenant identity?**
47. **Are schema names validated via an allowlist rather than concatenated user input?**
48. **Does the connection pool reset `search_path`/session state?**
49. **Are migrations/schema versions tracked per tenant?**
50. **Are ID generators and shared tables properly scoped per tenant?**
51. **Do logs avoid leaking sensitive schema/table/parameter details?**
52. **Was tenant A → B → A tested over reused pooled connections?**

### 24.5. Runtime and verification

53. **Is generated SQL logging reasonably enabled during tests?**
54. **Were JPQL entity/property names tested independently of physical names?**
55. **Was native SQL tested with actual SQL table/column names?**
56. **Were relationships, `JOIN FETCH`, and join tables tested?**
57. **Were secondary tables and element collections tested with populated data?**
58. **Were `persist`/`flush` tested with active ID generators?**
59. **Were two schemas holding the same table name tested to catch wrong schema access?**
60. **Were mixed-case/quoted legacy tables tested on the real target dialect?**
61. **Were permissions tested using a production-like DB user?**
62. **Did you verify schema `validate` hasn't skipped specific SQL query quirks?**
63. **Were identifier lengths and name collisions checked across indexes and constraints?**
64. **Do versioned migration tests run on a production-like database?**
65. **Did you avoid treating H2 naming behavior as proof for PostgreSQL/Oracle?**
66. **Did you test after provider, driver, or database upgrades?**
67. **Did you distinguish mapping errors from DB privilege or connection errors?**
68. **Did you confirm which actual SQL object the deployed app reads and writes?**

### 24.6. Decision tree for naming-related errors

~~~text
JPA query/persist throws an SQL object naming error
                         |
                         v
               Failed during JPQL parsing?
                  /            \
                Yes             No
                |                |
      Inspect @Entity(name)      v
      and Java property paths  Has SQL been generated yet?
                                /             \
                               No             Yes
                                |                |
                      Mapping bootstrap        v
                      (mappedBy/override)   What is the SQL name?
                                               |
                          +--------------------+----------------+
                          |                    |                |
                      Table error         Column error    Sequence error
                          |                    |                |
                    @Table name          @Column/Join      @SequenceGenerator
                   schema/catalog        naming strategy   privileges/schema
                          |                    |                |
                          +--------------------+----------------+
                                               |
                                               v
                          Does the object exist in the right DB/schema?
                                  /               \
                                No                Yes
                                 |                  |
                            Migration/DDL       Permissions/case/
                            or connection       quoting/search_path
                                 |                  |
                                 +--------+---------+
                                          |
                                          v
                           Test JPA + native SQL + DB metadata
                                          |
                                          v
                              Is multi-tenant routing accurate?
                                          |
                                          v
                            Rollout + migration + monitoring
~~~

## 25. Summary

In JPA, **table, column, catalog, and schema names** form the bridge between the Java object model and the relational database schema, rather than acting as mere annotation decorations.

Three naming groups must stay distinct:

1. **Java/JPA names:** entity names in `@Entity`, Java attribute names, `mappedBy`, and property paths in JPQL/Criteria.
2. **Database physical names:** `@Table.name`, `@Column.name`, `@JoinColumn.name`, `@JoinTable.name`, `@SecondaryTable`, sequences, and constraint/index names.
3. **Database namespaces:** catalog and schema, plus connection/session defaults, dependent on the DBMS and dialect.

Example:

~~~java
@Entity(name = "PurchaseOrder")
@Table(name = "purchase_orders", schema = "sales")
public class PurchaseOrder {

    @Id
    @Column(name = "order_id")
    private Long id;

    @Column(name = "order_status")
    private String status;
}
~~~

JPQL:

~~~sql
select o
from PurchaseOrder o
where o.status = :status
~~~

Illustrative SQL on PostgreSQL:

~~~sql
SELECT order_id, order_status
FROM sales.purchase_orders
WHERE order_status = 'PAID';
~~~

**Key distinctions to remember:**

- **`@Entity(name)`** renames the entity in JPQL; it **does not change the physical table**.
- **`@Table(name/schema/catalog)`** selects the SQL object in the matching namespace, yet catalog/schema behavior is **not identically portable** across PostgreSQL, SQL Server, MySQL, and Oracle.
- **`@Column(name)`** specifies the physical column for a Java property; JPQL continues using the **property name**, whereas native SQL must use the **actual SQL identifier**.
- **`@JoinColumn`, `@JoinTable`, `@CollectionTable`, `@SecondaryTable`, and generators** carry their own names and schemas; mapping only the primary `@Table` is insufficient.
- **Implicit/physical naming strategies, identifier quoting, case folding, and default schema/`search_path`** can alter runtime SQL. Always verify generated SQL, migrations, and database metadata.
- **Editing annotations does not automatically rename production databases**. Migrations must stay synchronized with old/new app versions, SQL scripts, views, constraints, and privileges.
- **In multi-tenancy**, misconfigured schemas or `search_path`/session cleanup bugs can escalate into **cross-tenant data leaks**, not just SQL syntax failures.
- **Testing against a real database** with identically named tables in two schemas confirms the application accesses the exact SQL object intended.

~~~text
Java PurchaseOrder.status
          |
          v
JPA metadata
  @Entity(name="PurchaseOrder")
  @Table(schema="sales", name="purchase_orders")
  @Column(name="order_status")
          |
          v
Provider naming + SQL dialect
          |
          v
SQL: sales.purchase_orders.order_status
          |
          v
JDBC connection namespace + DB role
          |
          v
Actual database row
~~~

**Practical principle:** Before attributing a query error to JPA, inspect **Java names, physical SQL names, active schema/catalog, naming strategies, and the live database connection**. Only when all five align with migrations and access grants does mapping metadata reliably power accurate queries and stable production operations.
