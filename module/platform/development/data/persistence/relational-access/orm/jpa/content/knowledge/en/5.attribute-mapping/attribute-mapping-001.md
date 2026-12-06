# Mapping Basic Attributes with @Basic and @Column in JPA

## 1. What Is a Basic Attribute?

In Jakarta Persistence (JPA), an **entity** is a Java object with a persistent identity, mapped to data in a relational database. In addition to its primary key and associations with other entities, an entity contains simple attributes such as a name, price, quantity, creation date, status, or a piece of text. Those attributes are typically mapped to **table columns**.

For example, a product has the following data:

| Java Attribute | Java Type | Table Column |
|---|---|---|
| id | Long | id |
| sku | String | sku |
| displayName | String | display_name |
| unitPrice | BigDecimal | unit_price |
| stockQuantity | int | stock_quantity |
| active | boolean | active |

In the basic case, one Java attribute corresponds to one SQL column; JPA reads the column value into the attribute and writes the attribute value back to the column when the persistence context is synchronized. Two important annotations for adjusting that behavior are:

- **@Basic**: describes how JPA manages a basic attribute, primarily through data loading options and value optionality.
- **@Column**: describes the corresponding physical column in the table, such as column name, nullability, length, precision, and writability during INSERT or UPDATE.

Both annotations can be placed on the same attribute because they address **two different layers of concerns**. In particular, most basic attributes do not require writing both annotations; JPA provides default values.

> This lesson focuses on mapping basic entity attributes with Jakarta Persistence. The package name in the examples is **jakarta.persistence**, suitable for modern JPA versions. Projects using older JPA 2.x may use the **javax.persistence** package; the two annotation systems should not be mixed in a single project.

## 2. Default Mapping Mechanism

Consider a minimal entity:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class Product {
    @Id
    @GeneratedValue
    private Long id;

    private String name;
    private int quantity;

    protected Product() {
    }

    public Product(String name, int quantity) {
        this.name = name;
        this.quantity = quantity;
    }
}
~~~

Here, **name** and **quantity** do not have @Basic or @Column. Because they are fields with basic data types supported by JPA, they are still treated as persistent attributes according to the default mapping rules. By default, JPA uses the attribute name to derive the column name; the provider and naming strategy may adjust the actual physical name.

This means:

1. You do not need to write **@Basic** just to persist a String or int to the database.
2. You do not need to write **@Column** if the default values already match the schema.
3. You should write **@Column** when you need to express the data contract explicitly: for example, the **product_name** column has a maximum length of 150 characters or **unit_price** has a precision of 13 digits.
4. When working with an existing database, you must verify the actual column names. Do not rely on guessing the naming strategy.

### 2.1. How Does JPA Determine Field or Getter Access?

The placement of the identifier annotation, usually **@Id**, determines the default access type of the entity:

**Field access**: @Id is placed on a field; JPA works directly with fields.

~~~java
@Entity
public class Customer {
    @Id
    private Long id;

    @Column(name = "full_name")
    private String fullName;

    protected Customer() {}

    public String getFullName() {
        return fullName;
    }
}
~~~

**Property access**: @Id is placed on a getter; mapping annotations are placed on getters.

~~~java
@Entity
public class Customer {
    private Long id;
    private String fullName;

    protected Customer() {}

    @Id
    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    @Column(name = "full_name")
    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }
}
~~~

If you use field access and place @Column only on a getter, expecting the getter's mapping to take effect is a mistake in how annotations are organized. Mixing field and property access without consistent specification can lead to unpredictable mapping; when combining them is genuinely needed, **@Access** must be used to explicitly specify the strategy for the appropriate part.

## 3. The @Basic Annotation

@Basic marks an attribute that has a basic type managed by JPA. Syntax:

~~~java
import jakarta.persistence.Basic;
import jakarta.persistence.FetchType;

@Basic(optional = false, fetch = FetchType.EAGER)
private String title;
~~~

Main configuration attributes:

| @Basic Attribute | Default Value | Meaning |
|---|---|---|
| **optional** | **true** | Whether the attribute value is allowed to be absent/null at the JPA mapping level |
| **fetch** | **FetchType.EAGER** | Hints to the provider how to load the attribute: eager or lazy |

The following examples are equivalent in terms of default declaration:

~~~java
private String title;

@Basic
private String title;

@Basic(optional = true, fetch = FetchType.EAGER)
private String title;
~~~

The three lines above are **three alternative ways to declare it**, not three fields in the same entity. You can omit @Basic if you do not need to change the default behavior.

### 3.1. optional = false

~~~java
@Basic(optional = false)
private String title;
~~~

This declaration states that for a basic attribute of a reference type, **JPA does not consider null a valid value according to the mapping**. This is information for the provider to apply related constraints. However, it should not be treated as a Java input validation command with a uniform error message before SQL execution; error detection behavior depends on the provider, flush timing, and validation configuration.

If you want to specify the constraint explicitly at the database layer as well, it is common to also declare:

~~~java
@Basic(optional = false)
@Column(name = "title", nullable = false, length = 200)
private String title;
~~~

For primitive types such as **int**, **long**, and **boolean**, the value cannot be Java null, so the optional attribute of @Basic essentially does not have the same meaning as it does for String, Long, or BigDecimal. If the application needs to distinguish between "quantity unknown" and "quantity equals 0", use **Integer**, not int.

### 3.2. fetch = EAGER and LAZY

~~~java
@Basic(fetch = FetchType.EAGER)
private String title;

@Basic(fetch = FetchType.LAZY)
private String longDescription;
~~~

- **EAGER**: the provider must satisfy the requirement to load the attribute so that the data is ready when the entity is loaded.
- **LAZY**: is a **hint** to the provider to defer loading the attribute; the provider is allowed to load eagerly. For basic attributes, lazy support may require bytecode enhancement/weaving depending on the provider.

You should not write code assuming that @Basic(fetch = LAZY) **definitely** excludes the column from the initial SELECT statement. To determine how much data is actually queried, use a DTO projection, a query selecting only the needed fields, or provider-appropriate fetch features.

A design-meaningful example:

~~~java
@Entity
public class Document {
    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false, length = 180)
    private String title;

    @Basic(fetch = FetchType.LAZY)
    @Column(name = "raw_content")
    private String rawContent;

    protected Document() {}
}
~~~

If **rawContent** is large, a lazy basic attribute can help reduce loaded data in some configurations, but the application still needs to verify the actual lazy capability of the ORM and the behavior when accessing the entity after the context has closed.

### 3.3. Data Types Commonly Used with @Basic

Common basic types include:

| Group | Java Examples | Design Suggestions |
|---|---|---|
| Strings | String, char/Character | Use @Column(length = ...) if storing in bounded VARCHAR |
| Integers | byte, short, int, long and corresponding wrappers | Wrappers allow null; primitives do not |
| Decimal numbers | BigDecimal, BigInteger | BigDecimal suits monetary values; declare appropriate precision/scale |
| Floating-point | float, double and wrappers | Beware of representation errors when calculating money |
| Boolean | boolean, Boolean | Boolean can represent a null state if business logic requires |
| Date/Time | LocalDate, LocalTime, LocalDateTime and temporal types supported by the JPA version | Choose the right date, time, and time zone semantics |
| Binary data | byte[] and types supported by the provider | Very large data may require @Lob or a separate storage strategy |
| Enum | Java Enum | Define @Enumerated or a converter instead of relying on ordinal order |

The list of standardized types varies by Jakarta Persistence version. When using a specialized Java type, confirm whether it is a **standard basic type**, a provider-supported mapping, or requires an **AttributeConverter**.

## 4. The @Column Annotation

@Column describes **the SQL column storing the attribute**. It specifies schema details and how JPA includes the value in INSERT/UPDATE statements.

~~~java
import jakarta.persistence.Column;

@Column(
    name = "product_name",
    nullable = false,
    length = 150
)
private String name;
~~~

### 4.1. Important Parameters

| @Column Attribute | Common Annotation Default | Effect |
|---|---|---|
| **name** | Java attribute name | Mapped column name; may be processed by a naming strategy |
| **unique** | false | Specifies a unique constraint on the column; shortcut for a single-column unique constraint during schema generation |
| **nullable** | true | Whether the column accepts SQL NULL when JPA generates schema |
| **insertable** | true | Whether to include the column in INSERT statements generated by JPA for that mapping |
| **updatable** | true | Whether to include the column in UPDATE statements generated by JPA for that mapping |
| **length** | 255 | Length used for fixed/bounded-length string columns, typically VARCHAR |
| **precision** | 0 (unspecified) | Total number of digits for exact numeric columns such as DECIMAL/NUMERIC |
| **scale** | 0 (unspecified) | Number of fractional digits for exact numeric columns |
| **columnDefinition** | Empty string | Requested SQL column definition when creating schema |
| **table** | Entity's primary table | Specifies the table containing the column when the entity maps to secondary tables |

Note: the default value **0** for precision/scale represents a state where no specific guidance is provided; do not interpret it as meaning monetary columns default to DECIMAL(0,0). Final DDL depends on the Java type, dialect, and schema-generation rules.

One annotation can declare multiple parameters:

~~~java
@Column(
    name = "unit_price",
    nullable = false,
    precision = 13,
    scale = 2,
    insertable = true,
    updatable = true
)
private BigDecimal unitPrice;
~~~

@Column does not automatically make a field persistent if that field is excluded from mapping, for instance marked with **@Transient** or Java **transient** according to JPA rules. Conversely, many basic fields are still persisted even without declaring @Column.

## 5. Complete Entity Example with @Basic and @Column

Suppose we are building a product catalog management feature. We want to ensure:

- SKU cannot be empty at the data level and must be unique.
- Product name is required, up to 160 characters according to the schema.
- Product price uses an exact decimal number with 13 total digits, of which 2 are fractional digits.
- Stock quantity defaults to 0 at the object level.
- Internal note allows null and has a maximum length of 1000 characters in DDL.

~~~java
package com.example.catalog;

import jakarta.persistence.Basic;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "catalog_products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "product_id")
    private Long id;

    @Basic(optional = false)
    @Column(name = "sku", nullable = false, unique = true, length = 40)
    private String sku;

    @Basic(optional = false)
    @Column(name = "display_name", nullable = false, length = 160)
    private String displayName;

    @Basic(optional = false)
    @Column(name = "unit_price", nullable = false, precision = 13, scale = 2)
    private BigDecimal unitPrice;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    @Column(name = "active", nullable = false)
    private boolean active = true;

    @Column(name = "internal_note", length = 1000)
    private String internalNote;

    protected Product() {
        // Constructor for JPA.
    }

    public Product(String sku, String displayName, BigDecimal unitPrice) {
        this.sku = sku;
        this.displayName = displayName;
        this.unitPrice = unitPrice;
        this.stockQuantity = 0;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getDisplayName() {
        return displayName;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public int getStockQuantity() {
        return stockQuantity;
    }

    public String getInternalNote() {
        return internalNote;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Price must be non-negative");
        }
        this.unitPrice = newPrice;
    }

    public void changeQuantity(int newQuantity) {
        if (newQuantity < 0) {
            throw new IllegalArgumentException("Quantity must be non-negative");
        }
        this.stockQuantity = newQuantity;
    }

    public void setInternalNote(String internalNote) {
        this.internalNote = internalNote;
    }
}
~~~

This uses field access because @Id is placed on a field. Not having public setters for all attributes **does not prevent** JPA from manipulating mapped fields when using field access.

An illustrative DDL for PostgreSQL, if the schema is designed to match the requirements above, might be:

~~~sql
CREATE TABLE catalog_products (
    product_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(160) NOT NULL,
    unit_price NUMERIC(13, 2) NOT NULL,
    stock_quantity INTEGER NOT NULL,
    active BOOLEAN NOT NULL,
    internal_note VARCHAR(1000)
);
~~~

This DDL is an **independent illustration**, not an exact guarantee of the SQL Hibernate or any provider will generate. Naming, column types, and key generation syntax depend on the dialect, provider, schema-generation settings, and database. Real data should be managed using controlled schema migrations.

## 6. Differences Between @Basic(optional = false) and @Column(nullable = false)

These two options are often used together, but they are not the same:

| Aspect | @Basic(optional = false) | @Column(nullable = false) |
|---|---|---|
| Expression layer | Mapping the optionality of a basic attribute in JPA | Mapping the nullability of a column |
| Primary meaning | The basic attribute value must not be considered optional | Suggests a NOT NULL constraint during schema generation |
| Java check before write | May affect how the provider validates state | Does not guarantee a Java check before SQL |
| Impact on schema generation | May be used by the provider when inferring constraints | Explicitly states the nullable requirement for the column |
| Replaces Bean Validation? | No | No |
| Guarantees existing DB already has NOT NULL? | No | No, unless the corresponding DDL has been applied |

Example:

~~~java
@Basic(optional = false)
@Column(name = "email", nullable = false, length = 254)
private String email;
~~~

Here, both the entity mapping and the expectation for the DB column are clearly expressed. However, if the application is using an existing schema where the **email** column allows NULL, merely adding annotations **does not automatically alter the schema** in every environment.

If you want to validate input at the application layer, you can combine Jakarta Validation:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

@NotBlank
@Size(max = 254)
@Basic(optional = false)
@Column(name = "email", nullable = false, length = 254)
private String email;
~~~

**@NotBlank** checks that the String contains at least one non-whitespace character; **@Size(max = 254)** checks length according to Bean Validation semantics. **@Column(length = 254)** is a schema description for the column, not a command to truncate strings or a standard validator across all write paths.

When Bean Validation integration with JPA is enabled, checks can run automatically at appropriate entity lifecycle points. Still, validators, JPA, and DB constraints belong to different layers of responsibility; the application should handle errors at each layer.

### 6.1. Null, Empty Strings, and Default Values

The following states are different:

~~~java
String a = null;
String b = "";
String c = "   ";
~~~

- **null** represents the absence of a Java value; in standard mapping it corresponds to SQL NULL.
- **""** is an empty string, which is not synonymous with NULL in all DBs. For example, some DBMSs have special rules for handling empty strings; you must check the dialect and schema in use.
- **"   "** is a string consisting of whitespace; **nullable = false** does not forbid it.

With **int quantity**, the default Java value is 0, which does not mean the DB has DEFAULT 0. If a SQL INSERT omits the column because of **insertable = false**, the 0 in the Java object does not automatically cause the DB to write 0. You must clearly understand the difference between **a Java default**, **a value sent by the ORM**, and **a database DEFAULT**.

## 7. Naming Columns with @Column(name = ...)

~~~java
@Column(name = "created_at")
private LocalDateTime createdAt;
~~~

The field name is **createdAt**, while the DB column is **created_at**. In JPQL, you query using the **entity attribute name**, not the physical column name:

~~~java
List<Product> products = em.createQuery(
    "select p from Product p where p.unitPrice >= :minPrice",
    Product.class
).setParameter("minPrice", new BigDecimal("100.00"))
 .getResultList();
~~~

JPQL uses **p.unitPrice**, not **p.unit_price**. Native SQL, on the other hand, uses the actual column name:

~~~sql
SELECT product_id, unit_price
FROM catalog_products
WHERE unit_price >= 100.00;
~~~

Pay special attention when working with a schema designed by someone else: Java field names may use camelCase while SQL columns use snake_case. If the database is case-sensitive or a name is a SQL keyword, consider renaming it in the schema or configuring quoting according to the provider/dialect. Do not assume that a quoted identifier will have the same semantics in every DB.

## 8. length, precision, and scale

### 8.1. length for Strings

~~~java
@Column(name = "short_code", length = 32, nullable = false)
private String shortCode;
~~~

**length = 32** describes the string column length in schema generation (typically corresponding to VARCHAR(32) when the mapping fits). It does not automatically:

- Truncate Strings longer than 32 characters before INSERT.
- Guarantee form or API input validation.
- Alter an existing column from VARCHAR(255) to VARCHAR(32) when schema migration is not run.

Whether length is measured in characters, bytes, code points, or subject to DB-specific limits can vary by DBMS and encoding. If there are strict requirements around Unicode or storage size, verify the rules of the database in use.

### 8.2. precision and scale for Decimals

~~~java
@Column(
    name = "amount",
    nullable = false,
    precision = 12,
    scale = 2
)
private BigDecimal amount;
~~~

For SQL DECIMAL/NUMERIC types, **precision** is the total number of digits and **scale** is the number of digits after the decimal point. For example, NUMERIC(12,2) can represent values within the corresponding range, consisting of at most 10 integer digits and 2 fractional digits.

| Value | Fits NUMERIC(12,2) digit count? | Notes |
|---|---|---|
| 123.45 | Yes | 5 significant digits |
| 9999999999.99 | Yes | Typical positive upper bound |
| 10000000000.00 | No | 11 integer digits |
| 12.345 | Depends on rounding rules | DB/provider may round or reject, depending on the system |

Do not rely on the DB to automatically handle monetary amounts with more than 2 decimal places. You can normalize **BigDecimal** according to an explicit rounding policy before saving:

~~~java
BigDecimal normalized = input.setScale(2, RoundingMode.HALF_UP);
~~~

This example requires importing **java.math.RoundingMode** and choosing a rounding mode aligned with business rules. Do not use **double** as the basis for exact monetary calculations if avoidable, because double is stored in binary and suffers from representation errors.

### 8.3. Attributes Not Supported Uniformly Across All Types

Setting **precision/scale** on a String does not turn the String into a DECIMAL. Similarly, setting **length** on a BigDecimal is not used to determine the number of digits. How a provider interprets these parameters depends on the Java type, JDBC mapping, and SQL dialect.

## 9. unique and Data Constraints

~~~java
@Column(name = "sku", unique = true, nullable = false, length = 40)
private String sku;
~~~

**unique = true** expresses the expectation that values in this column are unique within the table during schema generation. It does not mean JPA will query beforehand to check every duplicate SKU and produce a nice business error. A UNIQUE constraint in the DB is what actually protects the data when two concurrent transactions insert the same SKU.

If uniqueness spans multiple columns, such as **tenant_id + code**, you can declare the constraint on @Table:

~~~java
@Entity
@Table(
    name = "tenant_products",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_tenant_product_code",
        columnNames = {"tenant_id", "product_code"}
    )
)
public class TenantProduct {
    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "product_code", nullable = false, length = 40)
    private String productCode;

    protected TenantProduct() {}
}
~~~

**columnNames** here refers to column names in the table, not JPQL properties. To use this example, import the appropriate annotations from **jakarta.persistence**.

UNIQUE rules for NULL values can vary across DBs and constraint modes. If business logic requires exactly one record per specific key, combine constraints, NOT NULL, and the appropriate key design. Under concurrent access, catch unique violation errors from the DB and translate them into an appropriate business message.

## 10. insertable and updatable

These two @Column attributes directly affect the SQL JPA generates for the mapping:

~~~java
@Column(name = "external_ref", insertable = false, updatable = false)
private String externalReference;
~~~

| Configuration | INSERT generated by JPA | UPDATE generated by JPA | Suitable Use Case |
|---|---|---|---|
| insertable=true, updatable=true | May include the column | May include the column | Normal read/write attribute |
| insertable=true, updatable=false | May include the column | Excludes the column from UPDATE | Value written initially and not modified through this mapping |
| insertable=false, updatable=true | Excludes the column from INSERT | May include the column on UPDATE | Column initially populated by DB but editable afterward |
| insertable=false, updatable=false | Excludes the column from both | Excludes the column from both | DB-computed column, trigger-managed column, or read-only mapping |

**Warning:** "not updatable" does not mean the Java object is immutable. A setter can still change the field value in memory; it only means that change **is not written to the column by JPA via a standard UPDATE**. Upon reloading or refreshing, the value may differ from what was assigned in Java.

### 10.1. Database-Generated Columns

For example, the DB has:

~~~sql
CREATE TABLE audit_records (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    description VARCHAR(200) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);
~~~

The entity can map this as:

~~~java
@Entity
@Table(name = "audit_records")
public class AuditRecord {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String description;

    @Column(name = "created_at", insertable = false, updatable = false)
    private LocalDateTime createdAt;

    protected AuditRecord() {}

    public AuditRecord(String description) {
        this.description = description;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }
}
~~~

JPA omits **created_at** from the INSERT statement, letting the DB apply DEFAULT CURRENT_TIMESTAMP. Do not assume the **createdAt** field in the Java entity will automatically have the new value immediately after **persist()**: you may need **flush()** and **refresh()** inside an appropriate transaction, or provider-specific generated-value retrieval features.

~~~java
tx.begin();
AuditRecord record = new AuditRecord("created");
em.persist(record);
em.flush();
em.refresh(record);
LocalDateTime valueFromDatabase = record.getCreatedAt();
tx.commit();
~~~

If the DB has no matching DEFAULT or trigger, insertable=false does not generate a column value by itself. When the column also has a NOT NULL constraint, the INSERT may fail.

### 10.2. insertable/updatable Is Not Security

Setting **updatable=false** on an entity only prevents the ORM from writing the column via that mapping. It does not prevent access via native SQL, a database tool, or another service. Protecting data requires DB privileges, API authorization, business constraints, and proper update design.

## 11. columnDefinition and SQL Dialect Dependency

**columnDefinition** allows supplying a SQL fragment used in the column definition when the provider generates the schema:

~~~java
@Column(
    name = "status",
    nullable = false,
    columnDefinition = "varchar(24) default 'PENDING'"
)
private String status;
~~~

Advantage: you can use database-specific SQL syntax, such as DEFAULT or a specific column type.

Limitations:

- The definition may **not be portable** across PostgreSQL, Oracle, MySQL, SQL Server, etc.
- The declaration may conflict with other attributes (length, nullable) or with an existing schema.
- The DEFAULT value only takes effect when the DB handles the column under default semantics; if JPA sends an explicit NULL in INSERT, the DB typically does not apply DEFAULT as it would when the column is omitted from INSERT.
- Editing columnDefinition in code does not automatically update the schema of an already deployed system.

If the goal is long-term production operation, it is common to use explicit SQL migrations (Flyway, Liquibase, or an equivalent workflow) and let annotations reflect the finalized schema. Use columnDefinition only when database dependency is intentional.

## 12. The table Attribute and Secondary Tables

Normally, a basic attribute resides in the entity's primary table. The **table** parameter on @Column can point to a secondary table when the entity uses **@SecondaryTable**:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.SecondaryTable;
import jakarta.persistence.Table;

@Entity
@Table(name = "employee")
@SecondaryTable(name = "employee_details")
public class Employee {
    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "biography", table = "employee_details")
    private String biography;

    protected Employee() {}
}
~~~

Here, **displayName** is stored in the **employee** table, while **biography** is stored in the **employee_details** table linked by the identifier according to the secondary table mapping. The example assumes the foreign key/primary key uses compatible default rules; special schemas may require configuring **@PrimaryKeyJoinColumn** or related options.

Simply setting **@Column(table = "employee_details")** without declaring the matching secondary table will not produce a valid persistence model. This maps **columns of the same entity spread across multiple tables**, which is different from **@ManyToOne** or **@OneToMany** associations between multiple entities.

## 13. How Do @Basic and @Column Differ from Related Annotations?

An attribute using both @Basic and @Column is still a **basic attribute**. However, certain values require additional mapping styles:

| Need | Commonly Used Annotation/Mechanism | Relationship to @Basic/@Column |
|---|---|---|
| Do not store a field in the database | @Transient or Java transient per mapping rules | Field is excluded from persistence; @Column does not apply to it |
| Store an enum by name | @Enumerated(EnumType.STRING) | @Column sets column name/length; @Enumerated determines representation |
| Store large data | @Lob | Describes large-object storage; @Column can provide the column name |
| Convert domain type to DB type | @Convert and AttributeConverter | Converter transforms the value; @Column describes the column |
| Map attribute to another table of the same entity | @SecondaryTable, @Column(table=...) | Can still be a basic attribute |
| Map relationship to another entity | @ManyToOne, @OneToMany, ... | Uses association mapping, not treated simply as @Basic |
| Entity identifier | @Id, @GeneratedValue | Primary key can use @Column for column name but has its own rules |
| Validate input data | @NotNull, @NotBlank, @Size and validation layer | Complementary, not a column mapping mechanism |

Enum example:

~~~java
public enum ProductStatus {
    DRAFT, ACTIVE, ARCHIVED
}

@Enumerated(EnumType.STRING)
@Column(name = "status", nullable = false, length = 20)
private ProductStatus status;
~~~

Storing with **EnumType.STRING** is usually easier to understand and more stable than ordinal when adding or reordering enum values; renaming enum constants still needs to be managed because the strings stored in the DB must remain compatible.

Converter example for mapping a domain type:

~~~java
@Converter(autoApply = false)
public class YesNoConverter implements AttributeConverter<Boolean, String> {
    @Override
    public String convertToDatabaseColumn(Boolean value) {
        if (value == null) return null;
        return value ? "Y" : "N";
    }

    @Override
    public Boolean convertToEntityAttribute(String value) {
        if (value == null) return null;
        return "Y".equals(value);
    }
}

@Convert(converter = YesNoConverter.class)
@Column(name = "enabled_flag", length = 1)
private Boolean enabled;
~~~

The converter translates data between Boolean ↔ String; **length = 1** describes the column storing the indicator character. Applying converters with other attribute types or mapping annotations has specification limits; verify configuration when using @Convert alongside @Enumerated or special mappings.

## 14. How Attribute Changes Are Synchronized to the Database

Within a Unit of Work, a **managed** entity is tracked by JPA. When the application changes a basic mapped attribute:

~~~java
EntityTransaction tx = em.getTransaction();
tx.begin();

Product product = em.find(Product.class, 5L);
if (product == null) {
    throw new IllegalArgumentException("Product not found");
}

product.changePrice(new BigDecimal("149.90"));
product.setInternalNote("Price updated for new stock batch");

tx.commit();
~~~

The snippet assumes **em** is a validly created RESOURCE_LOCAL EntityManager, closed by the caller, with rollback handling on errors. There is no need for **em.update(product)** because JPA has no such API; dirty checking inspects the state of mapped attributes upon synchronization.

Overview diagram:

~~~mermaid
flowchart LR
    A[Managed Product Entity] --> B[Modify Java Attribute]
    B --> C[Tracked by Persistence Context]
    C --> D[Flush]
    D --> E[SQL UPDATE Writable Columns]
    E --> F[Commit or Rollback]
~~~

If an attribute has **updatable = false**, the provider does not update that column with a standard SQL UPDATE even when the attribute is modified in Java. If the entity is **detached**, modifying an attribute does not automatically trigger an UPDATE either; when state needs to be merged, use **merge()** properly and work with the returned managed entity.

Do not assume the provider always generates a SQL UPDATE containing only the changed fields: SQL generation strategies, dirty checking, and dynamic updates are ORM implementation details. What you should rely on as standard is the **semantics of the mapping and transaction**.

## 15. Schema Generation, Migrations, and Existing Data

Attributes **nullable**, **unique**, **length**, **precision**, **scale**, and **columnDefinition** are especially useful when **JPA generates the schema** or when a provider uses them to infer SQL. They are **not a complete migration tool** for a database that already contains data.

Distinguish three layers:

1. **Java/JPA mapping:** defines which attributes belong to the entity and which columns they correspond to.
2. **Database:** existing columns, data types, constraints, and indexes are what enforce limits in the DB.
3. **Deployment workflow:** creating or modifying the schema via migrations and verifying compatibility with legacy data.

Suppose **sku** was originally stored in VARCHAR(255), and later changed to:

~~~java
@Column(name = "sku", length = 40, nullable = false, unique = true)
private String sku;
~~~

In a running system, you must check whether existing SKUs are longer than 40 characters, whether NULL values exist, whether duplicates exist, and which migration is needed to alter the column and add constraints. Merely editing the annotation does not automatically resolve those issues.

During development, the provider's schema auto-generation/validation features can be helpful. In production, it is generally best to use versioned migrations and explicitly control changes that drop or transform data.

## 16. Common Pitfalls When Using @Basic and @Column

### 16.1. Assuming @Column(nullable = false) Is an HTTP Request Validator

~~~java
@Column(nullable = false)
private String name;
~~~

The mapping expresses that the column does not accept NULL, but does not ensure the user immediately receives a "Name must not be empty" error upon input. Validate the request/DTO and business rules while keeping the constraint in the DB.

### 16.2. Using @Column(length) to Restrict In-Memory Values

~~~java
@Column(length = 20)
private String code;
~~~

A 200-character String can still be assigned to **code** in Java. An error might only appear at flush/commit time, or the provider/DB might behave differently. Validate length before saving when required by the API contract.

### 16.3. Using double for Monetary Amounts

~~~java
@Column(precision = 13, scale = 2)
private double amount;
~~~

Merely setting precision/scale does not fix the binary representation errors of **double**. Prefer **BigDecimal** for money, and specify the rounding policy and currency.

### 16.4. Using fetch = LAZY and Assuming Queries Are Guaranteed to Be Lightweight

~~~java
@Basic(fetch = FetchType.LAZY)
private String largeText;
~~~

This is a hint for basic attributes and may require bytecode enhancement to actually defer loading. If guaranteed optimization is needed, use a query projection selecting only the required columns and measure the actual SQL in the deployment environment.

### 16.5. Placing Annotations on the Wrong Access Side

If @Id is on a field while @Column is on a getter, the mapping should not be expected to follow the getter. Standardize on field access or property access, or specify **@Access** explicitly per JPA rules.

### 16.6. Misunderstanding insertable = false

**insertable = false** does not mean the column will automatically receive a value. If the DB does not generate a value and the column is NOT NULL, the INSERT may fail. If the DB has a default, the Java object does not necessarily see that default until it is reloaded/refreshed.

### 16.7. Using unique = true Instead of a Multi-Column Unique Constraint

**unique = true** works as a shortcut for a single column. Business rules like "each tenant has its own unique product code" must declare a unique constraint over **tenant_id, product_code** at the table level and ensure the constraint actually exists in the DB.

### 16.8. Confusing Field Names with Column Names in JPQL

In **select p from Product p where p.displayName = :name**, **displayName** is the Java attribute name. In native SQL, the actual column is **display_name** per @Column. Using the wrong name causes a query parse error or incorrect results.

### 16.9. Re-reading Managed Entities After Direct SQL Updates

If a native SQL statement or JPQL bulk UPDATE modifies the table, already managed entity instances may still hold stale values. @Column does not trigger automatic refreshes. When mixing bulk DML with a persistence context, proactively synchronize or clear/refresh the context at the appropriate point.

## 17. Practice Exercises

### Exercise 1: Mapping a Customer

Create a **Customer** entity with:

- Primary key **id** of type Long, generated by the DB.
- **fullName**: required, column **full_name**, max 120 characters.
- **email**: required, column **email_address**, max 254 characters, unique.
- **loyaltyPoints**: type int, column **loyalty_points**, SQL NULL not allowed.

An illustrative solution:

~~~java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Basic(optional = false)
    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    @Basic(optional = false)
    @Column(
        name = "email_address",
        nullable = false,
        unique = true,
        length = 254
    )
    private String email;

    @Column(name = "loyalty_points", nullable = false)
    private int loyaltyPoints;

    protected Customer() {}

    public Customer(String fullName, String email) {
        this.fullName = fullName;
        this.email = email;
        this.loyaltyPoints = 0;
    }
}
~~~

For input data coming from an API, appropriate validation should be added. Verify that the DDL and unique constraint exist before relying on DB constraints.

### Exercise 2: Explaining a Mapping

~~~java
@Basic(optional = false, fetch = FetchType.LAZY)
@Column(name = "summary", nullable = false, length = 500)
private String summary;
~~~

**Question:** Can we guarantee the attribute is only loaded when calling the getter?

**Answer:** No. LAZY on a basic attribute is a hint and may require provider bytecode enhancement support. **optional = false** and **nullable = false** relate to null value validity at the mapping/schema layer, and do not guarantee lazy loading.

### Exercise 3: Analyzing Inconsistent Configuration

~~~java
@Column(name = "price", nullable = false, precision = 10, scale = 2)
private BigDecimal price;
~~~

If the actual table has a column **price VARCHAR(30)**, is the application guaranteed to read/write properly?

**Answer:** No. The Java mapping expects a BigDecimal value with appropriate JDBC conversion, whereas the actual schema uses a string. The provider may be incompatible, or the DB may perform type conversion with a risk of errors. You need to align the mapping and schema via migrations or an explicit mapping/converter.

### Exercise 4: Database-Generated Date Column

Requirement: **created_at** is set automatically by the DB on INSERT and the application does not UPDATE it. What is a reasonable declaration?

~~~java
@Column(name = "created_at", insertable = false, updatable = false)
private LocalDateTime createdAt;
~~~

**Explanation:** A corresponding DEFAULT/trigger must be added in the DB. After INSERT, the value must be reloaded appropriately if Java code needs to use the creation date immediately.

### Exercise 5: Choosing a Mapping for a Display Identifier

An e-commerce system has **orderNumber** as a human-readable string, up to 30 characters; each order number must be unique. The technical primary key remains **id** of type Long.

~~~java
@Basic(optional = false)
@Column(name = "order_number", nullable = false, unique = true, length = 30)
private String orderNumber;
~~~

**Explanation:** **orderNumber** is a business key with its own unique constraint, not necessarily replacing the technical primary key **id**. Ensure the order number generation process avoids concurrent collisions and handles unique errors from the DB.

## 18. Quick Reference Table

| What do you want to do? | What should you use? |
|---|---|
| Persist a String/int/BigDecimal with default mapping | Neither @Basic nor @Column is strictly required |
| Indicate a basic attribute value cannot be null | @Basic(optional = false), often combined with @Column(nullable = false) |
| Rename a column in the DB | @Column(name = "...") |
| Limit VARCHAR column length during schema generation | @Column(length = ...) |
| Specify digit counts for DECIMAL | @Column(precision = ..., scale = ...) with BigDecimal |
| Single-column unique constraint | @Column(unique = true) and ensure the constraint exists in the DB |
| Multi-column unique constraint | @Table(uniqueConstraints = ...) |
| Exclude column from ORM-generated INSERT/UPDATE | @Column(insertable = false/updatable = false) |
| Hint lazy loading for a basic attribute | @Basic(fetch = LAZY), noting provider dependency |
| Use a specific SQL column definition | @Column(columnDefinition = "..."), considering portability |
| Store attribute in a secondary table of the same entity | @SecondaryTable + @Column(table = "...") |
| Validate data before saving | Validation, business logic, and DB constraints |

When designing a JPA attribute, identify the **Java type**, **SQL column type**, **null/unique/length rules**, **fetch behavior**, **INSERT/UPDATE participation**, and **current schema**. @Basic describes the semantics of a basic attribute in JPA; @Column refines how the attribute binds to a physical column. Understanding both parts clearly makes mappings easier to maintain and prevents many errors that only surface when the application flushes or commits data.
