# Declaring Column Names, Nullability, and Mapping Attributes in JPA

In JPA (Jakarta Persistence), an **entity** represents data using Java attributes, while a relational database stores data via tables and columns. These two representations do not necessarily share the same names, data types, or value acceptance rules. Mapping annotations allow developers to express explicitly which column a Java attribute corresponds to, whether the column may contain `NULL`, what the length or precision of the data is, and whether the provider may include that column in `INSERT`/`UPDATE` statements.

For example, `unitPrice` in Java can map to `unit_price` in the `inventory_items` table, requiring a non-null value and two decimal places:

```java
@Column(name = "unit_price", nullable = false, precision = 19, scale = 2)
private BigDecimal unitPrice;
```

To use this annotation properly, you need to distinguish three layers: **mapping rules in Java/JPA**, **DDL defining the table structure**, and **constraints actually enforced by the database**. Changing an annotation does not inherently alter an existing database structure.

## 1. From Java Attributes to Table Columns

Suppose the `customers` table is defined as follows:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email_address VARCHAR(254),
    loyalty_points INTEGER NOT NULL
);
```

We can map it using an entity:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @Column(name = "customer_id")
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @Column(name = "email_address", length = 254)
    private String email;

    @Column(name = "loyalty_points", nullable = false)
    private Integer loyaltyPoints;

    protected Customer() {} // No-arg constructor for JPA
}
```

| Java Attribute | SQL Column | Mapping Rules |
|---|---|---|
| `id` | `customer_id` | Primary key, column name specified via `@Column`. |
| `fullName` | `full_name` | Required non-`NULL`, length limit 150 in the intended schema. |
| `email` | `email_address` | Nullable (`NULL` allowed), declared length 254. |
| `loyaltyPoints` | `loyalty_points` | Required non-`NULL`. |

**`@Table` selects the table; `@Column` configures the column for a basic attribute.** `@Id` marks the primary key. If the database uses a column name different from the attribute name, `name` makes the mapping explicit. An entity typically has multiple attributes mapped to columns of the same table, though there are also other cases such as embedded objects, secondary tables, or associations across entities.

### Not Every Attribute Needs `@Column`

For a basic attribute, JPA can map it even without writing `@Column`:

```java
@Entity
public class Notebook {
    @Id
    private Long id;

    private String title; // Basic attribute mapped by default
}
```

The default column name is determined from the attribute name according to JPA rules and the naming strategy configured by the provider/framework. For example, Spring Boot using Hibernate may apply rules converting `createdAt` to `created_at`; plain JPA applications or different configurations may yield different results. When stable mapping to an existing schema is needed, declare column names explicitly.

## 2. Important Parameters of `@Column`

`@Column` belongs to the `jakarta.persistence` package in projects using Jakarta Persistence; older JPA projects may encounter `javax.persistence`. Common attributes:

| Attribute | Common JPA Default | Effect |
|---|---|---|
| `name` | `""` (name derived from attribute) | Specifies the column name in the table. |
| `nullable` | `true` | Declares whether the column allows SQL `NULL` in mapping/schema metadata. |
| `unique` | `false` | Declares a unique constraint on a single column, mainly used during schema generation. |
| `length` | `255` | Length for string or appropriate character-typed columns. |
| `precision` | Unspecified (`0` in standard API versions) | Total number of digits for decimal columns, when applicable. |
| `scale` | Unspecified or API/provider default | Number of digits after the decimal point, when applicable. |
| `insertable` | `true` | Allows JPA to include the column in generated `INSERT` statements. |
| `updatable` | `true` | Allows JPA to include the column in generated `UPDATE` statements. |
| `columnDefinition` | `""` | Provides a SQL DDL fragment for the column, DBMS-dependent. |
| `table` | `""` (primary table) | Identifies the table holding the column if the entity maps across multiple tables. |

Some newer Jakarta Persistence versions may add parameters for DDL purposes. When you need those parameters, check the API version in use; the attributes in the table above are the core ones commonly encountered across versions.

A crucial point is that the attributes above **do not provide the same kind of guarantee**. `name`, `insertable`, and `updatable` directly affect the generated SQL mapping; `length`, `nullable`, `unique`, and `columnDefinition` usually have their clearest impact during schema generation or when matching against existing columns. The database is what enforces actual constraints on written data.

## 3. Declaring Column Names with `name`

This is the most common need when Java attribute names use `camelCase` while SQL columns use `snake_case`:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @Column(name = "order_id")
    private Long id;

    @Column(name = "customer_reference")
    private String customerReference;

    @Column(name = "submitted_at")
    private java.time.Instant submittedAt;

    protected PurchaseOrder() {}
}
```

When the provider generates SQL, the database column names are based on the mapping, for example:

```sql
SELECT order_id, customer_reference, submitted_at
FROM purchase_orders
WHERE order_id = ?;
```

This is an illustrative SQL shape; the provider may add aliases, quote identifiers, or reorder columns differently.

### Column Names in JPQL and SQL Are Not the Same

JPQL queries by **entity name and Java attribute name**:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
        "select p from PurchaseOrder p where p.customerReference = :ref",
        PurchaseOrder.class
    )
    .setParameter("ref", "CUS-2026-01")
    .getResultList();
```

Conversely, native SQL queries by **actual table name and column name**:

```java
List<?> rows = entityManager.createNativeQuery(
        "select * from purchase_orders where customer_reference = :ref",
        PurchaseOrder.class
    )
    .setParameter("ref", "CUS-2026-01")
    .getResultList();
```

Writing `p.customer_reference` in JPQL is typically wrong because that is a column name, not an attribute name. Likewise, writing `customerReference` in native SQL will fail if the database only has the `customer_reference` column.

### Default Names, Naming Strategies, and Case Sensitivity

A provider may apply an **implicit naming strategy** when no name is declared and a **physical naming strategy** when translating logical names to physical identifiers. Thus even if you write `@Column(name = "customerReference")`, specific Hibernate/Spring Boot configurations can still affect how the name appears in SQL. To know the actual name, inspect the configuration and generated SQL.

Names containing spaces, case sensitivity, or matching SQL keywords may require database-specific quoting. For example, a column named `order` easily collides with a SQL keyword; a better approach when designing a new schema is to name it `sort_order` or `order_number`. Quoting solves some cases but makes the mapping more dependent on dialect and naming rules.

## 4. `nullable`: Can `NULL` Be Stored?

In SQL, `NULL` represents a missing or unknown value under database semantics. `NULL` is different from an empty string `''`, the number `0`, `false`, or a default value. In Java, reference types such as `String`, `Integer`, and `BigDecimal` can hold `null`; primitive types such as `int`, `long`, and `boolean` cannot hold `null`.

```java
@Column(name = "display_name", nullable = false)
private String displayName;

@Column(name = "middle_name", nullable = true)
private String middleName;

@Column(name = "retry_count", nullable = false)
private Integer retryCount;
```

If the schema is generated by JPA using this metadata, the intended structure typically corresponds to:

```sql
display_name VARCHAR(255) NOT NULL,
middle_name VARCHAR(255) NULL,
retry_count INTEGER NOT NULL
```

**`@Column(nullable = false)` is not a Java instruction that automatically rejects `setter(null)` in every situation.** Its effect relates to mapping metadata, DDL, and provider-level checks. When sending SQL to a column that truly has `NOT NULL`, the database will reject `NULL`; the error may appear at flush or commit time. Some providers may also detect it earlier.

### Four Commonly Confused Layers

| Mechanism | Where It Lives | Meaning and Validation Timing |
|---|---|---|
| `@Column(nullable = false)` | JPA mapping | Declares column nullability requirement; serves schema generation and some provider mechanisms. |
| `@Basic(optional = false)` | JPA mapping | Declares that a basic attribute has no valid `null` value; may affect schema and provider checks. |
| `@NotNull` | Jakarta Bean Validation | Validates object values when validation is invoked or integrated into the JPA lifecycle. |
| `NOT NULL` | Database table structure | Blocks `NULL` from any application or SQL statement writing to the column. |

Example combining both mapping and validation:

```java
import jakarta.persistence.Basic;
import jakarta.persistence.Column;
import jakarta.validation.constraints.NotBlank;

@Basic(optional = false)
@NotBlank
@Column(name = "full_name", nullable = false, length = 150)
private String fullName;
```

`@NotBlank` is helpful for `String` because it requires the string to be non-`null` and contain at least one non-whitespace character. `@NotNull` only checks non-`null`, and still accepts `""` or `"   "`. A Bean Validation library/implementation is required for validation constraints to take effect; JPA does not automatically turn every Bean Validation annotation into an exception when a setter is called.

In other words, you can combine:

1. **Business checks / Bean Validation** to return clear errors at the application layer.
2. **JPA mapping** to document the column's meaning and assist the provider/schema.
3. **Database constraints** to protect data even when written via SQL outside JPA.

### Why Does the Java Type Also Matter?

```java
@Column(name = "rating")
private int rating;       // Cannot represent null with a Java primitive

@Column(name = "review_count")
private Integer reviewCount; // Can represent null
```

If a SQL column can contain `NULL`, consider a wrapper type (`Integer`, `Long`, `Boolean`) for fields that can have missing values. Using a primitive for a nullable column can cause errors when reading or result in a Java model that fails to represent the data state accurately.

Conversely, using `Integer` with `nullable = false` still allows Java code to assign `null`; declaring a required column does not cause Java to convert it into a primitive.

### `nullable` Does Not Determine a Default Value

```java
@Column(name = "enabled", nullable = false)
private Boolean enabled;
```

The annotation above **does not automatically assign `true` or `false`** to `enabled`. If a new entity has `enabled == null` and SQL writes `NULL` into a `NOT NULL` column, the operation may fail. A proactive approach is to initialize the value in a constructor, factory, or business logic:

```java
private Boolean enabled = Boolean.TRUE;
```

Database-defined default values are a separate mechanism, covered in the sections on `insertable` and `columnDefinition`.

## 5. String Length with `length`

`length` is primarily used to describe the length for string or character columns during schema generation:

```java
@Column(name = "sku", nullable = false, length = 40)
private String sku;

@Column(name = "description", length = 2000)
private String description;
```

DDL on common DBMSs might correspond to:

```sql
sku VARCHAR(40) NOT NULL,
description VARCHAR(2000)
```

If `length` is omitted, `@Column` has a common default of `255`. This is mapping/schema metadata; it **does not replace length validation at the application layer**. If data exceeds the actual column limit, the database may return an error or exhibit conversion/truncation behavior depending on the DBMS and configuration.

Example when string length validation is needed:

```java
import jakarta.validation.constraints.Size;

@Size(max = 40)
@Column(name = "sku", nullable = false, length = 40)
private String sku;
```

`@Size(max = 40)` applies validation to the `String` length in Java, whereas `VARCHAR(40)` belongs to the database schema. These two length measurements may not be strictly equivalent across all charsets/databases (e.g., byte limits, character limits, or Unicode rules), so you need to understand how your DBMS stores data.

For very long text content, consider `TEXT` or a database-appropriate LOB type such as `@Lob`; avoid specifying an enormous `length` assuming every database will create the same column type.

## 6. Decimals with `precision` and `scale`

Financial values, measurements, or ratios requiring exactness are usually mapped with `BigDecimal`:

```java
@Column(name = "unit_price", nullable = false, precision = 19, scale = 2)
private BigDecimal unitPrice;
```

In a database supporting `DECIMAL`/`NUMERIC` types, the corresponding column may be:

```sql
unit_price NUMERIC(19, 2) NOT NULL
```

`precision = 19` is the **total number of decimal digits**; `scale = 2` is the number of digits to the right of the decimal point. With `NUMERIC(19,2)`, typically up to 17 digits are in the integer part and 2 digits are in the fractional part, excluding the negative sign. For example, `123456.78` fits the digit limit, while an overly large value may exceed the limit.

| Declaration | Typical Meaning | Use Case |
|---|---|---|
| `precision=19, scale=2` | 19 total digits, 2 fractional digits | Prices, balances, money. |
| `precision=12, scale=4` | 12 total digits, 4 fractional digits | High-precision unit prices. |
| `precision=8, scale=6` | 8 total digits, 6 fractional digits | Rates or measurements accurate to 6 decimal places. |

`precision`/`scale` apply when the SQL column type supports the corresponding concept; do not expect them to turn `double` or `float` into exact decimal arithmetic. For money, `BigDecimal` is generally more suitable than binary floating-point types. Beyond column limits, business logic must also define rounding rules:

```java
BigDecimal normalized = amount.setScale(2, java.math.RoundingMode.HALF_UP);
```

Some databases automatically round or reject values whose scale exceeds the declaration, depending on the type and conversion rules. If rounding behavior matters, handle it explicitly before writing to avoid relying on implicit database behavior.

## 7. `unique`: Single-Column and Multi-Column Uniqueness

A column can be declared unique:

```java
@Column(name = "email_address", unique = true, length = 254)
private String email;
```

`unique = true` serves to describe a single-column unique constraint for schema generation. For production systems, the `UNIQUE` constraint in the database migration/schema is the final enforcement point. Two requests may both pass an "email does not exist yet" check in Java, yet the later write request will still be rejected by the database upon insert or commit.

When the uniqueness rule spans **multiple columns**, declare it at the table level:

```java
@Entity
@Table(
    name = "tenant_customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_tenant_customer_email",
        columnNames = {"tenant_id", "email_address"}
    )
)
public class TenantCustomer {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "email_address", nullable = false, length = 254)
    private String email;

    protected TenantCustomer() {}
}
```

Meaning: the email only needs to be unique **within a single tenant**. `columnNames` accepts **database column names**, not Java names `tenantId`/`email`. If you used `@Column(unique = true)` on `email` in this example, you would unintentionally require emails to be unique across the entire table, violating multi-tenant business logic.

For nullable columns, how `UNIQUE` treats multiple rows containing `NULL` varies by database; do not assume only one `NULL` value is allowed. Case-insensitivity for emails does not automatically come from `unique = true` either: you may need value normalization, collation, or a database-compatible expression-based unique index.

## 8. `insertable` and `updatable`: Should JPA Include the Column in Write SQL?

By default, both attributes are `true`:

```java
@Column(name = "reference_code", insertable = true, updatable = true)
private String referenceCode;
```

You can set values to `false` when the column is managed by another mechanism or follows a rule that only writes at creation time.

| Declaration | Effect on JPA-Generated SQL | Example Cases |
|---|---|---|
| `insertable=true, updatable=true` | Column can appear in both `INSERT` and `UPDATE`. | Price, name, normal mutable status. |
| `insertable=true, updatable=false` | Can be written at creation, omitted in subsequent `UPDATE`s. | Data source code or field immutable after creation. |
| `insertable=false, updatable=true` | JPA does not write the column on insert, may write it later. | Field with a separate initial population mechanism. |
| `insertable=false, updatable=false` | JPA excludes the column from SQL `INSERT` and `UPDATE` generated by this mapping. | DB-read column, computed value, or duplicate column mapping. |

Example of a reference code generated on insert and not modified afterward:

```java
@Column(name = "external_ref", nullable = false,
        length = 64, updatable = false)
private String externalReference;
```

`updatable = false` **does not make the Java field immutable**; code can still call a setter or assign a value. It only states that this JPA mapping does not use that column in generated `UPDATE`s. A direct SQL query, trigger, or another application can still modify the column unless database-level protections are in place. If business logic requires immutability, design the API/domain and database privileges accordingly.

### Columns Populated with Default Values by the Database

Suppose the schema is managed via migrations:

```sql
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
```

The mapping can be:

```java
@Column(name = "created_at", insertable = false, updatable = false)
private java.time.LocalDateTime createdAt;
```

On insert, JPA omits this column; the database has the opportunity to apply `DEFAULT CURRENT_TIMESTAMP`. However, **the Java entity is not guaranteed to automatically populate `createdAt` immediately after `persist()`**. You may need `flush()` followed by `refresh(entity)`, or provider-supported generated-value mappings, if the value is needed right away. Some DBMSs also provide `RETURNING` or dedicated mechanisms to return generated values.

If you keep `insertable=true`, JPA may send the column with a `NULL` value; having a database default does not guarantee the default is applied when `NULL` is explicitly written.

Another way to set the timestamp on the application side is a callback:

```java
@PrePersist
void beforeInsert() {
    createdAt = java.time.Instant.now();
}
```

In this case, the mapping needs `insertable=true` and a compatible column type. An "application timestamp" differs from a "database timestamp"; choose the appropriate time source for the system and maintain consistency.

### One Column Mapped via Multiple Paths

In an entity with associations, you may want both to read the foreign key as a simple attribute and map the relationship:

```java
@Column(name = "customer_id", insertable = false, updatable = false)
private Long customerId;

@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

In this example, `customer` is the side writing the foreign key, while `customerId` is a read-only mapping of that same column. If both mappings try to write to the same column, the provider may report a repeated column mapping error. After changing the association in memory, `customerId` does not necessarily synchronize immediately before reloading; you need to understand which attribute owns the written value.

## 9. `columnDefinition`: DDL Control at the Cost of Portability

`columnDefinition` provides a SQL definition fragment for the column when the provider creates the schema, for example:

```java
@Column(name = "notes", columnDefinition = "TEXT")
private String notes;
```

Or with a dialect/database supporting the corresponding syntax:

```java
@Column(
    name = "created_at",
    nullable = false,
    insertable = false,
    updatable = false,
    columnDefinition = "TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL"
)
private java.time.LocalDateTime createdAt;
```

Points to understand:

- The value of `columnDefinition` is database-dependent SQL. Syntax for `TEXT`, `TIMESTAMP`, `JSONB`, `DEFAULT`, `GENERATED`, or `BOOLEAN` can vary across PostgreSQL, Oracle, MySQL, and other DBMSs.
- The annotation serves **mapping metadata and generated DDL**; it does not automatically run an `ALTER TABLE` statement to modify an existing database in every configuration.
- `columnDefinition` does not change the nature of the Java type and does not replace JDBC type mappings or converters needed for special data.
- If the project manages schema via Flyway/Liquibase, place the real constraints in migrations and use compatible annotations so JPA works correctly with that schema.

Only use `columnDefinition` when a specific feature is needed or default mappings do not meet requirements. For common types, `length`, `precision`, `scale`, and standard JPA annotations are usually easier to maintain and less vendor-dependent.

## 10. `@Basic` and Basic Attribute Types

`@Column` commonly accompanies fields that JPA maps as **basic attributes**: strings, numbers, booleans, dates/times, enums (when configured), UUIDs/common types depending on provider version, and data requiring converters.

```java
@Basic(optional = false)
@Column(name = "display_label", nullable = false)
private String displayLabel;
```

`@Basic` has two main parameters:

- `optional`: whether the basic attribute allows `null` according to the mapping.
- `fetch`: `EAGER` or `LAZY`; `LAZY` on a basic attribute is usually only a hint and is not guaranteed to defer reading the field by every provider without appropriate enhancement/mechanisms.

If `@Basic` is omitted, a basic attribute is still mapped under default rules. `@Basic` does not replace `@Column`: the two annotations answer different questions—one about basic attribute characteristics and one about the SQL column.

### Guidance Table for Java Types and SQL Columns

| Java Type | Common SQL Types | Notes |
|---|---|---|
| `String` | `VARCHAR`, `CHAR`, `TEXT` | `length` is useful for bounded string columns. |
| `Integer`, `Long` | `INTEGER`, `BIGINT` | Use wrappers when `NULL` needs to be represented. |
| `BigDecimal` | `DECIMAL`, `NUMERIC` | Choose `precision` and `scale` based on value range. |
| `Boolean` | `BOOLEAN`, `BIT`, numeric/char types depending on DB | Actual column type depends on the dialect. |
| `LocalDate` | `DATE` | No time or time zone component. |
| `LocalTime` | `TIME` | No date component. |
| `LocalDateTime` | `TIMESTAMP` or equivalent | Contains no inherent time zone. |
| `Instant` | Provider/dialect-appropriate timestamp type | Requires consistent time zone handling and JDBC configuration. |
| `byte[]` + `@Lob` | `BLOB` or equivalent | Serves large binary data. |
| `String` + `@Lob` | `CLOB` or equivalent | Serves large text; actual support depends on DB/provider. |

Mapping Java types to JDBC/SQL also depends on the JPA version, Hibernate version, dialect, and driver. The table above is design guidance, not an exact DDL guarantee for every DBMS.

## 11. Enums, Date/Time, LOBs, and Converters

### Enums: Specify Storage Strategy Explicitly

```java
public enum OrderStatus {
    DRAFT, CONFIRMED, CANCELLED
}

@Enumerated(EnumType.STRING)
@Column(name = "order_status", nullable = false, length = 20)
private OrderStatus status;
```

`EnumType.STRING` stores the enum constant name as a string value, such as `"CONFIRMED"`. `EnumType.ORDINAL` stores the numeric position of the constant, risking data corruption in meaning if enum constants are inserted or reordered. When stable codes independent of constant names are needed, an `AttributeConverter` can be used to map custom codes. With `STRING`, renaming a constant is also a change that may require data migration.

### Date and Time with `java.time`

```java
@Column(name = "registered_on", nullable = false)
private java.time.LocalDate registeredOn;

@Column(name = "last_seen_at")
private java.time.Instant lastSeenAt;
```

Modern `java.time` types are usually supported directly by providers; do not use `@Temporal` for `LocalDate`, `LocalDateTime`, or `Instant`. `@Temporal` is mainly for legacy date/time types such as `java.util.Date` and `Calendar`. When a system works across multiple time zones, decide on the timestamp format, UTC storage/retrieval, and display rules separately from column naming.

### Large Data with `@Lob`

```java
@Lob
@Column(name = "document_body")
private String body;

@Lob
@Column(name = "file_bytes")
private byte[] content;
```

`@Lob` requests LOB mapping for large data; the SQL type chosen depends on the provider/dialect. For real-world large files, consider transaction limits, memory, and storage design; do not assume LOBs are always streamed optimally when loaded/saved.

### `AttributeConverter`: Converting Domain Types to Storage Representations

For example, suppose you want to keep `Currency` in Java while storing ISO 4217 codes in `VARCHAR(3)`:

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;
import java.util.Currency;

@Converter
public class CurrencyCodeConverter
        implements AttributeConverter<Currency, String> {

    @Override
    public String convertToDatabaseColumn(Currency attribute) {
        return attribute == null ? null : attribute.getCurrencyCode();
    }

    @Override
    public Currency convertToEntityAttribute(String dbData) {
        return dbData == null ? null : Currency.getInstance(dbData);
    }
}
```

Apply it to an attribute:

```java
@Convert(converter = CurrencyCodeConverter.class)
@Column(name = "currency_code", nullable = false, length = 3)
private java.util.Currency currency;
```

`@Convert` determines **value conversion** between the Java type and database type; `@Column` determines **column metadata**. In this case, the converter's storage type is `String`, so a 3-character limit fits well. If using `@Converter(autoApply = true)`, the converter can automatically apply to compatible attributes per JPA rules; consider the scope of impact.

## 12. `@Transient`: Java Attributes Not Mapped to Columns

Not every field in an entity needs to be stored in the database. For derived data or temporary state:

```java
@Transient
private String formattedPrice;

public String getFormattedPrice() {
    return unitPrice == null ? "" : unitPrice.toPlainString() + " VND";
}
```

JPA's `@Transient` (`jakarta.persistence.Transient`) tells the provider not to persist that attribute. The Java `transient` keyword can also cause a field not to be persisted under default rules, though it also carries meaning in Java serialization. The two concepts differ: when expressing mapping intent clearly in an entity, `@Transient` is the standard approach.

`static` fields are also not ordinary persistent attributes. If an attribute is computed from existing columns, you can use a derived getter instead of creating a column and synchronizing it manually.

## 13. Field Access and Property Access: Where to Place Annotations?

JPA has two ways of accessing entity state:

- **Field access**: identifier annotations, such as `@Id`, are placed on fields; the provider reads/writes fields according to its access mechanism.
- **Property access**: identifier annotations are placed on getters; the provider reads/writes through JavaBean properties.

Field access example:

```java
@Entity
public class Account {
    @Id
    private Long id;

    @Column(name = "account_name", nullable = false)
    private String name;

    protected Account() {}
}
```

Property access example:

```java
@Entity
public class AccountView {
    private Long id;
    private String name;

    protected AccountView() {}

    @Id
    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    @Column(name = "account_name", nullable = false)
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

Do not arbitrarily place `@Id` on a field while placing `@Column` on a getter under the same default access model. The annotation may not be interpreted by the provider as expected. When combining both access styles is necessary, use `@Access(AccessType.FIELD)` or `@Access(AccessType.PROPERTY)` to declare it explicitly within supported scopes, while avoiding duplicate mappings for the same data.

## 14. Attributes in `@Embeddable`: Renaming Columns with `@AttributeOverride`

A value object can be embedded into an entity. For example, an address reused across multiple entities:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class Address {
    @Column(name = "street", length = 180)
    private String street;

    @Column(name = "city", length = 100)
    private String city;

    protected Address() {}
}
```

A customer having two addresses of the same Java type:

```java
@Entity
@Table(name = "customer_profiles")
public class CustomerProfile {
    @Id
    private Long id;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street", column = @Column(name = "billing_street", length = 180)),
        @AttributeOverride(
            name = "city", column = @Column(name = "billing_city", length = 100))
    })
    private Address billingAddress;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street", column = @Column(name = "shipping_street", length = 180)),
        @AttributeOverride(
            name = "city", column = @Column(name = "shipping_city", length = 100))
    })
    private Address shippingAddress;

    protected CustomerProfile() {}
}
```

Thanks to `@AttributeOverride`, the same `Address.street` is stored in `billing_street` and `shipping_street` depending on the embedded position. Without overrides, the two embedded objects would collide on column names. `@AttributeOverride` applies to basic attributes inside embedded objects, whereas overriding associations uses corresponding mechanisms such as `@AssociationOverride`.

### Entity Relationships Use `@JoinColumn`, Not `@Column`

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

This is an association mapping, where `customer_id` is a foreign key column. `@JoinColumn` has attributes such as `name`, `nullable`, `insertable`, and `updatable` for the foreign key. `@Column` is for basic attributes; do not use it to replace `@JoinColumn` on `@ManyToOne` or `@OneToOne` relationships.

## 15. When Columns Reside in a Secondary Table: `table`

Normally all basic columns belong to the primary table declared with `@Table`. If an entity has additional data in a secondary table, JPA supports `@SecondaryTable`:

```java
@Entity
@Table(name = "user_accounts")
@SecondaryTable(
    name = "user_profiles",
    pkJoinColumns = @PrimaryKeyJoinColumn(name = "user_id")
)
public class UserAccount {
    @Id
    @Column(name = "id")
    private Long id;

    @Column(name = "username", nullable = false)
    private String username;

    @Column(name = "biography", table = "user_profiles", length = 2000)
    private String biography;

    protected UserAccount() {}
}
```

`@Column(table = "user_profiles")` tells JPA to fetch `biography` from the declared secondary table. The secondary table links to the primary table via the primary key per `@SecondaryTable` configuration. This is a specialized case; do not use `table` just to pick an arbitrary table without setting up the appropriate entity mapping.

## 16. Complete Example: Mapping an Inventory Item

The example below combines column naming, nullability, length, precision, unique constraints, enums, timestamps, and optimistic locking. It uses Jakarta Persistence and Jakarta Bean Validation; the system requires the corresponding dependencies.

```java
import jakarta.persistence.*;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.math.BigDecimal;
import java.time.Instant;

enum InventoryStatus {
    ACTIVE, INACTIVE, DISCONTINUED
}

@Entity
@Table(
    name = "inventory_items",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_inventory_items_sku",
        columnNames = "sku"
    )
)
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id", updatable = false)
    private Long id;

    @NotBlank
    @Column(name = "sku", nullable = false, length = 40, updatable = false)
    private String sku;

    @NotBlank
    @Column(name = "display_name", nullable = false, length = 160)
    private String displayName;

    @Column(name = "description", length = 2000)
    private String description;

    @NotNull
    @Column(name = "unit_price", nullable = false, precision = 19, scale = 2)
    private BigDecimal unitPrice;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private InventoryStatus status;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected InventoryItem() {}

    public InventoryItem(String sku, String displayName, BigDecimal unitPrice) {
        this.sku = sku;
        this.displayName = displayName;
        this.unitPrice = unitPrice;
        this.stockQuantity = 0;
        this.status = InventoryStatus.ACTIVE;
    }

    @PrePersist
    void beforeInsert() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
    }

    @PreUpdate
    void beforeUpdate() {
        updatedAt = Instant.now();
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Price must be non-negative");
        }
        unitPrice = newPrice;
    }
}
```

`@PrePersist` and `@PreUpdate` illustrate application-side callbacks. If no change causes the entity to be updated, `@PreUpdate` is not a periodic timer. `@Version` enables the provider to detect many cases of concurrent modification. Annotations `@NotBlank`/`@NotNull` validate data when validation is enabled; for higher-level business rules (such as non-negative stock quantity), domain logic and/or database constraints are still required.

A conceptually compatible **illustrative** PostgreSQL schema could be:

```sql
CREATE TABLE inventory_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL,
    display_name VARCHAR(160) NOT NULL,
    description VARCHAR(2000),
    unit_price NUMERIC(19, 2) NOT NULL,
    stock_quantity INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT uk_inventory_items_sku UNIQUE (sku)
);
```

This is hand-written DDL to explain column meanings, **not a guarantee that Hibernate will generate these exact lines**. The SQL type for `Instant`, `IDENTITY` generation syntax, constraint names, and versioning behavior depend on the dialect, provider, and migrations.

### What Happens When Persisting?

```java
@Transactional
public void createItem(EntityManager entityManager) {
    InventoryItem item = new InventoryItem(
        "SKU-001", "USB-C cable", new BigDecimal("129000.00")
    );
    entityManager.persist(item);
    // Provider generates INSERT per mapping metadata and current transaction.
}
```

In a typical transaction, JPA manages the new entity; upon flush, the provider executes `INSERT`. With `GenerationType.IDENTITY`, the provider may need an early `INSERT` to obtain the primary key. `nullable = false` does not supply missing values; if `displayName` or `unitPrice` is forgotten, validation or the database may reject it.

When a managed entity is modified via `changePrice(...)`, JPA may generate `UPDATE inventory_items SET unit_price = ...` and other necessary columns according to the mapping/provider. It does not rewrite `sku` because `updatable = false`; `@Version` is used to check for update conflicts. Flushed SQL can still roll back if the transaction does not commit.

## 17. Do Mapping Annotations Automatically Create or Alter Database Columns?

There is no single answer without knowing how the project manages its schema. Certain schema generation modes can instruct the provider to create tables from annotations; many production systems use separate migrations and configure JPA to validate or leave the schema untouched.

In a Spring Boot application using Hibernate, an example configuration prioritizing validation of an existing schema:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
```

Modes like `create`, `create-drop`, `update`, `validate`, and `none` have different meanings; `create`/`create-drop` risk recreating structures and losing data depending on the environment, while `update` does not replace reliable migrations for all schema changes. For real-world applications, Flyway or Liquibase is typically used to apply structural and data changes across controlled versions.

For example, if you change:

```java
@Column(name = "display_name", nullable = false, length = 160)
private String displayName;
```

to:

```java
@Column(name = "display_name", nullable = false, length = 240)
private String displayName;
```

do **not assume** the existing `display_name` column has become `VARCHAR(240)`. A corresponding database migration is needed, taking into account existing data and other applications sharing the schema.

A migration script on PostgreSQL might contain:

```sql
ALTER TABLE inventory_items
ALTER COLUMN display_name TYPE VARCHAR(240);
```

When switching from `nullable = true` to `nullable = false`, adding `NOT NULL` may fail if legacy rows contain `NULL`. Before applying the constraint, you need a policy for handling legacy data and valid required values; Java annotations do not resolve this automatically.

## 18. Practical Flow from Annotation to SQL Statement

```mermaid
flowchart TD
    A[Java Attributes and JPA Annotations] --> B[Provider Builds Mapping Metadata]
    B --> C[Entity Persisted or Modified While Managed]
    C --> D[Flush: Generates SQL per Metadata]
    D --> E[Database Executes Against Existing Schema]
    E --> F{Constraints Valid?}
    F -->|No| G[Exception; Transaction May Roll Back]
    F -->|Yes| H[Wait for Transaction End]
    H --> I{Commit Succeeded?}
    I -->|Yes| J[Data Persisted Durably]
    I -->|No| K[Roll Back Uncommitted SQL Changes]
```

Suppose an entity has `emailAddress = null` while its mapping declares `nullable = false`:

1. Java can still hold the `emailAddress` field with value `null`.
2. During `persist` and flush, the provider may detect the nullability violation before sending SQL, or proceed to generate SQL.
3. If the database has `NOT NULL`, writing `NULL` is invalid.
4. The transaction must handle the error appropriately and typically rolls back; you cannot judge merely from a successful `persist()` call that the data has been durably written.

The reverse is also worth remembering: if `@Column(nullable = false)` appears in code while the actual SQL column still allows `NULL` and another application writes directly via SQL, the JPA annotation **cannot protect data written outside JPA**.

## 19. Common Pitfalls in Attribute Mapping

| Symptom | Common Cause | Approach |
|---|---|---|
| SQL reports `column ... does not exist` | Wrong `@Column(name)` or unexpected naming strategy. | Cross-check actual column name, generated SQL, dialect, and schema/search path. |
| JPQL reports attribute not found | Used SQL column name instead of Java attribute name. | Write JPQL with entity and property names; native SQL with actual column names. |
| Writing `null` fails though Java reported no error | Database has `NOT NULL`, or provider/validation checked on flush. | Synchronize required rules across domain, validation, mapping, and schema. |
| `@Column(nullable = false)` yet table still allows `NULL` | Schema already existed and has not been migrated. | Inspect current DDL and write appropriate migrations. |
| String rejected for being too long | `length` and `VARCHAR(n)` do not fit data. | Choose reasonable limits and validate input; migrate if altering schema. |
| Monetary amount rounded or out of range | `precision`/`scale` insufficient for value or rounding unclear. | Use `BigDecimal`, choose limits, and enforce explicit rounding policies. |
| Changed attribute but no `UPDATE` seen for column | `updatable=false`, detached entity, or unmapped field. | Check entity state, access type, flags, and transaction/flush. |
| DB has default but insert fails with `NOT NULL` | JPA sends `NULL` instead of omitting column from `INSERT`. | Check `insertable`, initial values, and default/returning design. |
| Unique constraint has no effect | `unique=true` only on entity, database lacks the constraint. | Create constraint/index in schema via migration. |
| Query returns wrong enum or conversion error | Changed `ORDINAL`/`STRING`, renamed/reordered enum, or invalid DB value. | Define explicit enum mapping and migrate data on changes. |
| Duplicate column mapping | Same column appears via both basic field and association as writable. | Identify the owning writer, use read-only flags intentionally. |
| Annotation on getter not applied | Entity uses field access or mixes annotation placement. | Standardize annotation placement and declare `@Access` if needed. |

When investigating mapping errors, look at: entity definitions, actual table structure, SQL and bind parameters generated by the provider, flush/commit timing, and the root exception from JDBC/database. SQL logging in development helps trace statements; avoid logging sensitive bind values in uncontrolled environments.

## 20. An Example Choosing Mappings from Business Requirements

Suppose the requirements for `catalog_products` are:

- Product code `code` is a string up to 32 characters, required, unique in the table, and cannot be modified after creation.
- Display name `displayName` is required and at most 180 characters.
- Short description `shortDescription` can be empty or `NULL`.
- Price `listPrice` supports up to 15 total digits, 2 decimal places.
- Creation time is populated by the database and must not be updated by JPA.

The mapping can be written as:

```java
@Entity
@Table(
    name = "catalog_products",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_catalog_product_code", columnNames = "product_code"
    )
)
public class CatalogProduct {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "product_code", nullable = false,
            length = 32, updatable = false)
    private String code;

    @Column(name = "display_name", nullable = false, length = 180)
    private String displayName;

    @Column(name = "short_description", length = 500)
    private String shortDescription;

    @Column(name = "list_price", nullable = false, precision = 15, scale = 2)
    private java.math.BigDecimal listPrice;

    @Column(name = "created_at", insertable = false, updatable = false)
    private java.time.LocalDateTime createdAt;

    protected CatalogProduct() {}
}
```

Along with the mapping, the database migration must declare `NOT NULL`, `UNIQUE`, length, precision, and `DEFAULT` on `created_at` per requirements. If `created_at` must always be required in the database, `NOT NULL` is needed in DDL; declaring `insertable=false` only controls JPA-generated SQL and does not generate default values by itself.

An input with `code = "PRD-0001"`, `displayName = "Wireless keyboard"`, `listPrice = 259000.00`, and `shortDescription = null` satisfies the stated nullability/length rules; additional business validations such as non-negative price or SKU format must still be defined separately.

## 21. Checklist When Designing Entity Attributes

When encountering a new field in JPA, determine in order:

1. **Where is the column located and what is its name?** Identify the primary table, `@Column(name)`, and naming strategy; if it is an association, use `@JoinColumn` or an appropriate relationship mapping.
2. **Can the value be absent?** Choose a Java type that can/cannot represent `null`, `nullable`, Bean Validation, and `NOT NULL` in the database according to business semantics.
3. **What limits apply to the data?** Use `length` for strings, `precision`/`scale` for decimals, and appropriate SQL types; validate data before writing.
4. **Who owns writing the column?** Understand `insertable`/`updatable`, default values, computed columns, enums, converters, and associations; do not map two attributes as writers to the same column without a reason.
5. **Does the real schema match the mapping?** Annotations describe intent; migrations and database constraints enforce integrity. Always verify the schema in the deployment environment.

The central takeaway of this lesson is: **column names** dictate where JPA reads/writes; **nullability and data limits** express what data is valid; **other mapping attributes** govern conversion and SQL generation. When these three aspects align with the schema and business rules, Java entities become a data model that is easy to read, easy to maintain, and free of unexpected surprises during persistence or updates.
