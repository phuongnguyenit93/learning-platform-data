# `@Column`, Column Names, and Basic Mapping Options

## 1. What Problem Does `@Column` Solve?

In a Java application using a relational database, an **entity** typically represents a table row and the entity's attributes represent the data to be stored in columns. Jakarta Persistence (commonly still called JPA) allows declaring that mapping with annotations. **`@Column`** is the standard annotation in the `jakarta.persistence` package used to customize the mapping of a basic attribute to a database column.

For example, an entity has a Java attribute `unitPrice` while the database names the column `unit_price`:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "unit_price")
    private BigDecimal unitPrice;

    protected Product() {}
}
```

In this example:

- `Product` is the default entity name used in JPQL.
- `products` is the table name declared with `@Table`.
- `unitPrice` is the Java attribute name.
- `unit_price` is the column name in the `products` table.
- Hibernate ORM can act as the **persistence provider**: reading Jakarta Persistence annotations, building mappings, and generating SQL to store and read data.

When writing JPQL, developers use the **Java attribute name**:

```java
List<Product> products = entityManager.createQuery(
        "select p from Product p where p.unitPrice >= :minimum",
        Product.class)
    .setParameter("minimum", new BigDecimal("100.00"))
    .getResultList();
```

Hibernate can then generate semantically equivalent SQL:

```sql
SELECT p.id, p.unit_price
FROM products p
WHERE p.unit_price >= ?;
```

The SQL above is illustrative only; exact aliases, column lists, and syntax depend on the Hibernate version, dialect, and query.

**Important note:** not every attribute of an entity requires `@Column`. For basic fields, JPA already provides default mapping rules. Add `@Column` only when you want to explicitly configure the column name or characteristics such as `nullable`, `length`, `precision`, `scale`, `insertable`, or `updatable`.

## 2. Distinguishing `@Entity`, `@Table`, `@Id`, and `@Column`

These four annotations frequently appear together, yet they have different scopes:

| Annotation | Placed on | Primary function |
|---|---|---|
| `@Entity` | Class | Marks the class as managed as a JPA entity |
| `@Table(name = "...")` | Class | Specifies the primary table and certain table-level constraints |
| `@Id` | Field or getter | Specifies the entity's identifier key |
| `@Column(name = "...")` | Mapped field or getter | Configures the column for a basic attribute |

Visualize the mapping as follows:

```text
Java                                 Database
--------------------------------    ----------------------
@Entity Product                      Table products
  id: Long             ----------->    id (primary key)
  sku: String          ----------->    product_sku
  unitPrice: BigDecimal ----------->    unit_price
  quantity: int        ----------->    quantity

@Table(name = "products")
@Column(name = "product_sku")    used with attribute sku
@Column(name = "unit_price")     used with attribute unitPrice
```

`@Column` does not turn an ordinary class into an entity and does not create an identifier on its own. Conversely, `@Entity` does not require declaring `@Column` on every field. Attributes that should not be persisted to the database must be handled according to JPA rules, such as marking them with `@Transient`.

## 3. Complete Example: `InventoryItem` Entity

Consider an inventory management system. The database has an `inventory_items` table with SKU, product name, price, quantity, status, and notes.

```java
package example.inventory;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 40)
    private String sku;

    @Column(name = "display_name", nullable = false, length = 160)
    private String displayName;

    @Column(name = "unit_price", nullable = false, precision = 12, scale = 2)
    private BigDecimal unitPrice;

    @Column(name = "quantity_on_hand", nullable = false)
    private Integer quantityOnHand;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private ItemStatus status;

    @Column(name = "internal_note", length = 1000)
    private String internalNote;

    protected InventoryItem() { // Mandatory constructor for JPA
    }

    public InventoryItem(String sku, String displayName,
                         BigDecimal unitPrice, Integer quantityOnHand) {
        this.sku = sku;
        this.displayName = displayName;
        this.unitPrice = unitPrice;
        this.quantityOnHand = quantityOnHand;
        this.status = ItemStatus.ACTIVE;
    }

    public enum ItemStatus { ACTIVE, INACTIVE }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getDisplayName() { return displayName; }
    public BigDecimal getUnitPrice() { return unitPrice; }
    public Integer getQuantityOnHand() { return quantityOnHand; }
    public ItemStatus getStatus() { return status; }
    public String getInternalNote() { return internalNote; }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }

    public void setInternalNote(String internalNote) {
        this.internalNote = internalNote;
    }
}
```

A **reference** SQL schema might look similar to:

```sql
CREATE TABLE inventory_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(160) NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    quantity_on_hand INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    internal_note VARCHAR(1000)
);
```

The DDL above describes the mapping intent; it **does not guarantee** that Hibernate will emit the exact SQL keywords on every database. For example, identity syntax, constraint names, `VARCHAR` types, and enum representations can vary by dialect and version. In production projects, tables are typically created or modified via controlled migrations, and the ORM is configured to match that schema.

This example demonstrates multiple uses of `@Column`:

- `name`: the actual column name.
- `nullable = false`: intent for the column to disallow `NULL` in DDL.
- `unique = true`: declares single-column uniqueness during schema generation.
- `length`: suggested length for string types.
- `precision`, `scale`: precision and decimal digits for decimal numeric types.

`@Enumerated(EnumType.STRING)` handles how the enum is converted to column data; `@Column` only specifies the corresponding column's properties. The two annotations can be combined because they address two different aspects of the mapping.

## 4. Commonly Used Attributes of `@Column`

`@Column` is a standard annotation. The following basic elements appear across many Jakarta Persistence/JPA versions:

| Attribute | Default value | Effect |
|---|---|---|
| `name` | `""` | Column name; leaving it empty applies provider implicit naming rules and naming strategy |
| `nullable` | `true` | Whether the column is allowed to contain `NULL` at the DDL generation metadata level |
| `unique` | `false` | Requests a unique constraint on the column during DDL generation |
| `length` | `255` | Expected length for string columns; affects schema depending on provider/dialect |
| `precision` | `0` | Total number of decimal digits; `0` means not explicitly specified |
| `scale` | `0` | Number of digits after the decimal point; evaluate alongside `precision` and data type |
| `insertable` | `true` | Whether to include this column in ORM-generated SQL `INSERT` for that attribute |
| `updatable` | `true` | Whether to include this column in ORM-generated SQL `UPDATE` for that attribute |
| `columnDefinition` | `""` | Custom SQL column definition used in DDL when genuinely needed |
| `table` | `""` | Table containing the column; leaving empty targets the entity's primary table |

Newer Jakarta Persistence versions may introduce additional configuration elements. When using a less common element, check the exact Javadoc of the **Jakarta Persistence version your project depends on**, as Hibernate's support for an element also depends on the Hibernate version.

A common point of confusion is that this table describes **mapping metadata**. It does not mean every attribute acts as a Java runtime data validator. Hibernate interprets metadata to generate SQL and, when enabled, generate or validate the schema. The database is ultimately where constraints actually created in the schema are enforced.

## 5. Column Naming: Default, Explicit, and Naming Strategy

### 5.1. Default Column Names

If `@Column` is omitted, a basic attribute can still be mapped:

```java
@Entity
public class Customer {
    @Id
    private Long id;

    private String email;
    private String displayName;

    protected Customer() {}
}
```

At the implicit rule level, column names generally originate from attribute names (`email`, `displayName`). However, the **final physical name** can be affected by naming strategy configuration. For example, an application might configure Hibernate to convert `displayName` to `display_name`, but you cannot assume every JPA application or every Spring/Hibernate setup does so by default.

Hibernate distinguishes two conceptual steps:

1. **Implicit naming:** proposes a name when no explicit name is given in the annotation.
2. **Physical naming:** transforms the logical name into the actual SQL object name according to the application's naming policy.

Even when `@Column(name = "display_name")` is written, a custom `PhysicalNamingStrategy` can still transform that identifier. Therefore, to know the actual SQL, inspect the provider configuration, schema, and emitted SQL. Once a team agrees on a naming convention, stick to it consistently rather than mixing inferred and explicit names haphazardly.

### 5.2. Declaring Explicit Names

```java
@Column(name = "customer_email")
private String email;

@Column(name = "created_at")
private java.time.Instant createdAt;
```

The Java attributes remain `email` and `createdAt`. If a column is renamed in the DB without updating the mapping or corresponding migration, the application may encounter errors like "column not found". Conversely, changing `name` in the annotation alone **does not automatically rename an existing column** when the application runs against a migration-managed schema.

### 5.3. Column Names Colliding with SQL Keywords

For example, columns named `order` or `user` can collide with DBMS keywords or special rules. Prefer clear names such as `sort_order` or `user_name` instead of relying on escaping/quoting column names.

If you are forced to use an identifier requiring quotes, JPA/Hibernate can work with quoted identifiers, though syntax and case-sensitivity rules can vary by dialect. Hibernate supports mechanisms for quoting identifiers; do **not** manually concatenate quote characters into every column name and expect compatibility across all databases. For instance, PostgreSQL quoted identifiers can be case-sensitive, whereas unquoted identifiers are typically normalized.

### 5.4. `name` Does Not Specify the Table

`@Column(name = "street")` only specifies the column. The primary table is typically specified by `@Table(name = "customers")`. If an attribute belongs to a secondary table declared with `@SecondaryTable`, use `@Column(table = "...")`; you cannot change the table using `name` alone.

## 6. `nullable` and `unique`: Data Constraint Metadata

### 6.1. `nullable = false`

```java
@Column(name = "full_name", nullable = false, length = 100)
private String fullName;
```

When Hibernate is used to generate DDL, this configuration typically produces a `NOT NULL` column. However, keep the layers distinct:

- **In Java:** the `fullName` variable can still hold `null` if code assigns it that way.
- **In ORM:** Hibernate may detect certain nullability violations during synchronization, depending on mapping and configuration, but it should not be treated as a complete input validator.
- **In the database:** `NOT NULL` is only guaranteed if that constraint actually exists in the running schema.

To validate data at application boundaries, combine with Bean Validation:

```java
import jakarta.validation.constraints.NotBlank;

@NotBlank
@Column(name = "full_name", nullable = false, length = 100)
private String fullName;
```

`@NotBlank` handles string **validation**, whereas `nullable = false` expresses the column rule. Bean Validation requires an appropriate dependency/provider and must be invoked or integrated into the processing flow. For critical business invariants, still validate in the domain/service layer and enforce constraints in the DB.

For primitive types like `int` or `boolean`, Java variables cannot hold `null`, though that does not automatically create constraints on pre-existing schemas. For wrapper types like `Integer` or `Boolean`, `null` values can still be represented and an explicit decision is needed on whether they are allowed.

### 6.2. `unique = true`

```java
@Column(name = "sku", nullable = false, unique = true, length = 40)
private String sku;
```

Depending on schema generation configuration and dialect, Hibernate can generate a corresponding unique constraint/index. However, `unique = true` **does not replace** creating the constraint in migrations for an independently managed schema.

Even if a service checks "does this SKU already exist?", two concurrent transactions can both pass that check. A unique constraint in the DB is the final line of defense; the application must handle constraint violation errors and respond appropriately.

The behavior of `UNIQUE` regarding `NULL` values, collation, case sensitivity, and indexes can vary across databases. If SKU must not be null, declare `nullable = false` separately and create the corresponding constraint.

### 6.3. Unique Constraints Across **Multiple Columns**

`@Column(unique = true)` only expresses uniqueness of a **single column**. If an SKU only needs to be unique per warehouse, use a composite constraint:

```java
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

@Entity
@Table(
    name = "inventory_items",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_inventory_warehouse_sku",
        columnNames = { "warehouse_id", "sku" }
    )
)
public class InventoryItem {
    @Id
    private Long id;

    @Column(name = "warehouse_id", nullable = false)
    private Long warehouseId;

    @Column(name = "sku", nullable = false, length = 40)
    private String sku;

    protected InventoryItem() {}
}
```

In this example, do **not** add `unique = true` to `sku` alone, because doing so would forbid duplicate SKUs across warehouses, contradicting the business requirement. The names in `columnNames` are the mapped column names, not the Java getter/field names. Explicit constraint names also make migrations and DB error diagnostics easier to manage.

## 7. `length`, `precision`, `scale`: Size and Precision

### 7.1. `length` for Strings

```java
@Column(name = "title", nullable = false, length = 150)
private String title;

@Column(name = "description", length = 2000)
private String description;
```

`length` typically affects the length of character columns in DDL, such as `VARCHAR(150)`. The default value of `length` is `255`, while the actual SQL type is chosen by the provider and dialect. It does not mean Hibernate automatically truncates overly long strings or checks every Java assignment.

If input must be at most 150 characters, `@Size(max = 150)` from Jakarta Validation can be used in the validation flow while setting an appropriate physical column length. For very long strings, consider an appropriate storage type (`@Lob`, DB `TEXT` type, or another strategy), rather than arbitrarily setting a huge `length` and assuming every database handles it identically.

### 7.2. `precision` and `scale` for Decimal Numbers

```java
@Column(name = "unit_price", precision = 12, scale = 2, nullable = false)
private BigDecimal unitPrice;
```

`precision` is the **total number of significant digits** permitted in the SQL decimal type. `scale` is the **number of digits in the fractional part**. With `DECIMAL(12,2)`, up to 12 digits total, including 2 digits after the decimal point; format-wise this accommodates 10 integer digits and 2 fractional digits, while exact bounds depend on the DB and sign.

Some examples:

| Value | With `DECIMAL(6,2)` | Explanation |
|---|---|---|
| `1234.56` | Within range | 4 digits before decimal point, 2 after |
| `9999.99` | Within range | Largest positive value with 4 integer digits |
| `10000.00` | Out of range | Has 5 integer digits |
| `12.345` | Rounded/rejected depending on DB and config | Has 3 fractional digits while scale is 2 |

In Java, use `BigDecimal` for money or quantities requiring exact decimal arithmetic:

```java
BigDecimal price = new BigDecimal("1234.56");
```

Avoid `new BigDecimal(0.1)` because binary floating-point `double` cannot represent most decimal fractions accurately. `precision` and `scale` on `@Column` **do not replace** monetary rounding rules in the domain model; choose an explicit `RoundingMode` and currency policy in the business layer.

### 7.3. Java Types Affect SQL Types

`@Column(length = 20)` does not automatically turn every Java type into `VARCHAR(20)`. Hibernate also relies on the Java type, converters, JDBC mappings, and dialect to determine the SQL type. For example:

- `String` typically leads to character types; `length` applies directly.
- `BigDecimal` typically maps to `DECIMAL`/`NUMERIC`; `precision` and `scale` are key parameters.
- `Integer`, `Long`, `Boolean`, `LocalDate`, and `Instant` have their own type mappings; some require considering time/time-zone compatibility and dialect specifics.
- `enum` requires specifying the representation when business needs dictate; `@Enumerated(EnumType.STRING)` is usually easier to maintain than storing ordinal position if the enum list may change.

Do not use `columnDefinition` merely to force types when Hibernate already has an appropriate standard mapping. Column type selection should align with the schema and actual query requirements.

## 8. `insertable` and `updatable`: Does the Column Participate in Write SQL?

These two attributes often cause confusion because they sound like "data edit permissions." In reality, they control **whether the provider includes the corresponding column in ORM-generated `INSERT`/`UPDATE` statements for that mapping**.

### 8.1. `insertable = false`

```java
@Column(name = "created_at", insertable = false, updatable = false)
private java.time.Instant createdAt;
```

In this mapping, Hibernate does not use the entity's `createdAt` value to write the column during insert/update. This can be appropriate when the database manages the value via a default or trigger:

```sql
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
```

However, declaring `insertable = false` **does not create** `DEFAULT CURRENT_TIMESTAMP`. If the column has no default and is `NOT NULL`, `INSERT` can fail. Conversely, if the DB generates the value, the Java object may not immediately reflect it; `refresh()` or a provider-supported generated-value readback mechanism may be needed.

### 8.2. `updatable = false`

```java
@Column(name = "external_reference", updatable = false, length = 64)
private String externalReference;
```

The `externalReference` field can be populated on `INSERT`, yet Hibernate will not include that column in the entity's SQL `UPDATE` if the value changes later. This does **not** make the Java field `final` or prevent code from calling a setter. Nor does it prevent another actor from directly modifying the value in the database.

### 8.3. Behavior Table

| Mapping | On ORM `INSERT` | On ORM `UPDATE` |
|---|---|---|
| Default `true/true` | Column can participate in `INSERT` | Column can participate in `UPDATE` |
| `false/true` | Excluded from `INSERT` via this mapping | Can participate in `UPDATE` |
| `true/false` | Can participate in `INSERT` | Excluded from `UPDATE` via this mapping |
| `false/false` | Excluded from `INSERT` via this mapping | Excluded from `UPDATE` via this mapping |

The `false/false` case is often used for DB-generated data or a read-only attribute mapping the same column already mapped with write capability by another attribute. When the same column is mapped multiple times, Hibernate needs a clear owner responsible for writes to avoid "repeated column mapping" errors.

**Do not use `updatable = false` as an authorization mechanism.** Restrictions that are business rules must be enforced in the service/domain layer; restrictions preventing writes from any source must be further protected via database permissions or policies.

## 9. `columnDefinition`: Explicitly Defining SQL at the Cost of Database Coupling

Normally, let Hibernate pick the appropriate column type from the Java type, `length`/`precision`/`scale` attributes, and dialect. When DDL requires a specific SQL clause, `columnDefinition` provides an escape hatch:

```java
@Column(
    name = "order_state",
    nullable = false,
    columnDefinition = "varchar(20) default 'NEW'"
)
private String orderState;
```

The definition above is an application-supplied SQL column definition fragment. Its support and semantics depend on the database; while `varchar(20)` and `default` are common, many specialized syntaxes are not portable.

Important notes:

1. `columnDefinition` primarily concerns **DDL during schema generation**, not a Java value converter.
2. A DB default only takes effect when the column is omitted from `INSERT` or appropriate SQL/DB logic applies. If the ORM explicitly sends `NULL` for the column, the default might not be applied.
3. For schemas managed by Flyway/Liquibase or DBAs, changing the annotation does not update tables in the DB; a corresponding migration must be created.
4. Syntax differences across PostgreSQL, MySQL, Oracle, SQL Server, H2, etc. can prevent schema initialization or produce an unexpected schema.
5. If the goal is a business default value, it is usually easier to control by initializing in constructors/services alongside consistent DB constraints, rather than relying solely on DDL defaults.

Hibernate also provides its own annotation such as `@ColumnDefault` to express defaults in DDL in certain cases. It belongs to `org.hibernate.annotations`, **not Jakarta Persistence**. Use this extension when the team accepts Hibernate coupling and understands the difference between a database default and an in-memory object value.

## 10. `table`: Does the Column Belong to the Primary or Secondary Table?

Most entities map to a single table, so `@Column(table = "")` defaults to the primary table. Occasionally an entity spans multiple tables—for instance, `customers` holds core data while `customer_profiles` holds extended information.

In that case, `@SecondaryTable` declares the secondary table and `@Column(table = "customer_profiles")` specifies columns residing there:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PrimaryKeyJoinColumn;
import jakarta.persistence.SecondaryTable;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
@SecondaryTable(
    name = "customer_profiles",
    pkJoinColumns = @PrimaryKeyJoinColumn(
        name = "customer_id", referencedColumnName = "id"
    )
)
public class Customer {
    @Id
    private Long id;

    @Column(name = "email", nullable = false)
    private String email;

    @Column(table = "customer_profiles", name = "biography", length = 500)
    private String biography;

    protected Customer() {}
}
```

`Customer` remains a single entity, yet two groups of columns live in two tables linked by primary key according to `@SecondaryTable` rules. `table` in `@Column` must reference a properly declared table; it does **not** automatically create a new `@OneToOne` association.

If you want to store objects with independent lifecycles and identifiers, declaring an association between two entities with `@OneToOne`/`@ManyToOne` may be a better model than splitting one entity across multiple tables. Choose the mapping based on the data model and query needs.

## 11. When to Use `@Column`, `@JoinColumn`, or `@AttributeOverride`?

All of these annotations deal with columns, but they serve different kinds of mappings.

| Case | Commonly used annotation | Explanation |
|---|---|---|
| Basic attribute `String`, `BigDecimal`, `Integer`, `LocalDate` | `@Column` | Configures the column holding the attribute's value |
| Foreign key of `@ManyToOne`, `@OneToOne` association | `@JoinColumn` | Configures the joining column and referenced column |
| Attribute inside `@Embedded` needing column renaming | `@AttributeOverride` combined with `@Column` | Overrides the mapping of an attribute inside an embeddable |
| Attribute not to be persisted | `@Transient` | Excludes from persistence mapping |
| Computed Java field, not persisted | Computed getter or `@Transient` | Does not require a separate column |

### 11.1. Foreign Keys Use `@JoinColumn`

Example of an order referencing a customer:

```java
@Entity
@Table(name = "orders")
public class Order {
    @Id
    private Long id;

    @jakarta.persistence.ManyToOne
    @jakarta.persistence.JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected Order() {}
}
```

Here `customer` is an **association to another entity**, so `@JoinColumn` is used to specify the foreign key column. Putting `@Column(name = "customer_id")` on the same association attribute does not carry the same meaning and is usually an incorrect declaration.

### 11.2. Embedded Objects Use `@AttributeOverride`

Suppose an address is reused in multiple places:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class Address {
    @Column(name = "street", length = 150)
    private String street;

    @Column(name = "postal_code", length = 12)
    private String postalCode;

    protected Address() {}
}
```

If an entity needs to rename columns according to the address's role:

```java
@jakarta.persistence.Embedded
@jakarta.persistence.AttributeOverrides({
    @jakarta.persistence.AttributeOverride(
        name = "street",
        column = @Column(name = "shipping_street", length = 150)
    ),
    @jakarta.persistence.AttributeOverride(
        name = "postalCode",
        column = @Column(name = "shipping_postal_code", length = 12)
    )
})
private Address shippingAddress;
```

`name` in `@AttributeOverride` is the **attribute name inside `Address`** (`street`, `postalCode`), whereas `name` in `@Column` is the **SQL column name**. Separating these two naming levels avoids very common mapping bugs when renaming or reusing embeddables.

### 11.3. Non-Persisted and Derived Attributes

```java
@Column(name = "unit_price", precision = 12, scale = 2)
private BigDecimal unitPrice;

@Column(name = "quantity")
private int quantity;

@jakarta.persistence.Transient
public BigDecimal getTotalValue() {
    return unitPrice.multiply(BigDecimal.valueOf(quantity));
}
```

In this example, the entity uses **field access** because `@Id` is on a field in the full class. The computed getter is not treated as a persistent field. Marking `@Transient` on the getter still communicates intent clearly. If you want a computed value to actually be a database column or SQL-evaluated expression, choose a different mapping rather than simply placing `@Column` on any getter.

## 12. Annotation Placement and Attribute Access Strategy

JPA supports two common strategies:

- **Field access:** identifier annotation (`@Id`) is placed on a field; the provider reads and writes state via fields.
- **Property access:** identifier annotation is placed on a JavaBeans getter; the provider operates via getters/setters.

Field access example:

```java
@Entity
public class Category {
    @Id
    private Long id;

    @Column(name = "category_name", length = 100)
    private String name;

    protected Category() {}
}
```

Property access example:

```java
@Entity
public class Supplier {
    private Long id;
    private String name;

    protected Supplier() {}

    @Id
    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    @Column(name = "supplier_name", length = 100)
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

The placement of `@Column` must align with the active access strategy. Placing `@Id` on a field while putting `@Column` on a getter and expecting Hibernate to always read the getter annotation can lead to configuration not being applied as intended. If you truly need to mix both strategies, Jakarta Persistence provides `@Access` to specify the scope explicitly; do not mix arbitrarily.

In addition:

- `static` fields do not represent per-entity instance state.
- Java `transient` and JPA `@Transient` have different effects across Java systems in general; understand each one's purpose before using it.
- Getters/setters do not replace the requirements for valid entity constructors and mappings.
- Entities using Lombok or records must be designed carefully according to JPA requirements; do not treat `@Column` alone as sufficient for the provider to manage every class kind.

## 13. `@Column` in Hibernate's Read and Write Lifecycle

Consider the `InventoryItem` entity with `sku`, `unitPrice`, and `internalNote`:

```java
entityManager.getTransaction().begin();

InventoryItem item = new InventoryItem(
    "JAVA-BOOK-01", "Java Persistence Guide",
    new BigDecimal("249.00"), 25
);
entityManager.persist(item);

entityManager.getTransaction().commit();
```

Hibernate reads `@Column` metadata to know how to place values into the appropriate `INSERT`. While an entity remains managed, subsequent changes can be detected by dirty checking:

```java
entityManager.getTransaction().begin();

InventoryItem managed = entityManager.find(InventoryItem.class, itemId);
managed.setUnitPrice(new BigDecimal("259.00"));

entityManager.getTransaction().commit();
```

Depending on flush timing, Hibernate may issue an `UPDATE` at commit or earlier when synchronization is needed. If the `unit_price` column is marked `updatable = false`, this Java price change will not be used to update the column via that mapping. If the property is mapped normally, the new data can be synchronized upon flush within a successful transaction.

Another important point: `@Column(name = "unit_price")` **does not change the attribute name in JPQL**. The following is valid:

```java
entityManager.createQuery(
    "select i from InventoryItem i where i.unitPrice < :limit",
    InventoryItem.class
);
```

Writing `i.unit_price` is generally invalid in JPQL unless the entity actually has a Java attribute named `unit_price`. Native SQL, on the other hand, uses the database's real column name `unit_price`.

## 14. Schema Generation, Schema Validation, and Migration

Seeing `@Column(nullable = false, length = 100)`, beginners often assume Hibernate will automatically alter existing tables. In practice, three distinct activities must be separated:

1. **Declaring mapping metadata:** annotations describe how the entity reads/writes columns and state expected schema traits.
2. **ORM schema generation/validation:** depending on configuration, Hibernate can use metadata to create, update, or validate the schema; each mode differs in capability and safety.
3. **Controlled schema migration:** changing actual tables via scripts and tools like Flyway/Liquibase or DBA workflows.

For example, changing:

```java
@Column(name = "product_name", length = 100)
private String name;
```

to:

```java
@Column(name = "product_name", length = 200)
private String name;
```

only changes metadata in the application. If the production database still has `VARCHAR(100)`, the application can fail when writing values longer than 100, even though the annotation now says `length = 200`. A migration widening the column is required, accounting for existing data and proper deployment ordering.

Similarly, changing `nullable = true` to `nullable = false` requires handling existing rows containing `NULL` before adding `NOT NULL`. Changing `unique = false` to `true` can fail if the table already contains duplicate values. These are part of schema evolution, not merely Java syntax.

In development environments, schema generation modes help with rapid prototyping. In production, it is generally better to use explicit, reviewable, incremental migrations while letting Hibernate validate that mappings match the schema.

## 15. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| SQL reports column not found | Wrong `name`, unexpected naming strategy, unmigrated schema | Check actual column names and generated SQL |
| `NOT NULL` violation on insert | Null value; missing DB default; `insertable=false` on required column | Check input data, defaults, and write mapping |
| Unique constraint violation | Duplicate records, race condition, actual unique index present | Verify business rules and handle conflict |
| Saved data truncated / too-long error | `length` mismatched with schema, missing validation | Align schema and enforce data length |
| Monetary values rounded incorrectly | Wrong scale/precision or using `double` | Use `BigDecimal`, rounding rules, and appropriate DB type |
| Java field modified but DB not updated | `updatable=false`, detached entity, not flushed/committed | Check lifecycle, transaction, and mapping |
| DB default not applied | ORM explicitly inserts `NULL` instead of omitting column from `INSERT` | Clarify which side generates the value |
| "Repeated column" error in mapping | Two attributes both write to the same column | Designate a single writable mapping or adjust mapping model |
| HQL/JPQL reports property does not exist | Using SQL column name instead of field/property name | Write JPQL using entity attribute names |
| Annotation on getter has no effect | Entity is using field access | Place annotation in the right spot or configure `@Access` |
| DDL runs on H2 but fails on PostgreSQL/MySQL | Dialect-dependent `columnDefinition`, quoting, or SQL type | Use migrations and test against target DB |

Remember when troubleshooting to inspect **Java metadata**, **SQL actually emitted by Hibernate**, **the real database schema**, and **transaction/entity state** together. The same symptom can have multiple causes; looking at a single annotation is rarely enough to draw a conclusion.

## 16. Example of Choosing Mappings from Business Requirements

Suppose an ordering service needs the following columns:

- Order code as a string, non-null and unique.
- Monetary amount stored accurately to two decimal places.
- Note that may be null, up to 500 characters.
- Order creation timestamp populated automatically by the database.
- External integration ID that must not be updated after creation.

One way to express this in JPA:

```java
@Entity
@Table(name = "customer_orders")
public class CustomerOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true, length = 32)
    private String orderCode;

    @Column(name = "total_amount", nullable = false, precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "note", length = 500)
    private String note;

    @Column(name = "created_at", insertable = false, updatable = false)
    private java.time.Instant createdAt;

    @Column(name = "external_ref", updatable = false, length = 64)
    private String externalReference;

    protected CustomerOrder() {}
}
```

For this design to work properly, the schema needs corresponding `NOT NULL`/`UNIQUE` constraints; `created_at` must have a DB default/trigger or compatible generation mechanism; and the service must validate `orderCode`, `totalAmount`, and `note` according to business rules. `external_ref` is not updated by the ORM after insert through this mapping, though if the rule is "nobody may alter it," corresponding DB or application-layer protections are still needed.

In particular, `nullable = false` on `totalAmount` does not prevent negative numbers. If the total must be non-negative, add validation/domain invariants and consider a check constraint in the schema. `@Column` does not try to express every possible business rule.

## 17. Self-Practice Questions

**Scenario 1:** You have field `private String fullName` while the DB uses column `full_name`. Should you use `@Column(name = "full_name")`?

Yes. That is explicit and easy to understand. If the project already configures a naming strategy that automatically converts camelCase to snake_case, the same outcome may be achieved without declaring it, but you must verify the actual naming strategy.

**Scenario 2:** You have `@Column(length = 20) private String code;`. A user submits a 30-character string. Does the annotation guarantee a Java validation error before SQL is sent?

No. `length` primarily describes mapping/DDL and is not equivalent to `@Size(max = 20)`. The system should validate input data and have corresponding schema constraints.

**Scenario 3:** Each user must have a unique display name within each organization, but different organizations are allowed to share names. Is placing `@Column(unique = true)` on `displayName` correct?

No, because it can impose uniqueness across the entire column. A composite unique constraint on `organization_id` and `display_name` at the table level is required.

**Scenario 4:** A column has a DB default of `CURRENT_TIMESTAMP`, yet when persisting, Hibernate still sends `NULL`. What should be examined?

Check whether the ORM is including the column in `INSERT`, whether the DB default already exists, and whether `insertable = false` or a Hibernate-supported mechanism for reading DB-generated values is needed. Also check when the Java object is updated with the returned value.

**Scenario 5:** Entity `Order` has `private Customer customer` and table `orders` has column `customer_id`. Which annotation should be used to map the foreign key?

Use `@ManyToOne` combined with `@JoinColumn(name = "customer_id")`, because this is an association to another entity. `@Column` is primarily for basic attributes.

## 18. Key Takeaways

`@Column` is the tool for **customizing the mapping of a basic attribute to a column** in Jakarta Persistence; Hibernate reads and executes that metadata as the persistence provider. The most important choices are usually:

- **Naming:** `name` identifies the column; JPQL still uses Java attribute names, while SQL uses database column names.
- **DDL constraints:** `nullable` and `unique` describe the intended schema; they do not replace validation/domain logic and actual database constraints.
- **Size/precision:** `length` fits strings; `precision` and `scale` must be designed alongside `BigDecimal` and rounding rules.
- **Data writes:** `insertable` and `updatable` control whether the column participates in ORM-generated write SQL, not authorization.
- **Advanced structure:** `columnDefinition` carries custom SQL; `table` designates a declared secondary table; associations use `@JoinColumn` and embedded mappings can use `@AttributeOverride`.

Sustainable practice means using clear annotations, understanding Hibernate's naming strategy, managing schemas through migrations, and verifying behavior against the actual database. When you understand the differences among **Java property**, **mapping metadata**, **generated SQL**, and **database constraint**, entity design becomes consistent and far easier to maintain.

### Official Documentation

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — standard definitions of entities, `@Column`, and mapping metadata.
- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/) — check version-specific guides for naming strategies, basic mappings, and schema generation.
- [Jakarta Persistence API Javadocs](https://jakarta.ee/specifications/persistence/) — inspect the signatures of `@Column`, `@Table`, `@JoinColumn`, and `@AttributeOverride` attributes by version.
