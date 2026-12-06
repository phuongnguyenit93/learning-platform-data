# Mapping Legacy Schemas with Special Names, Legacy Column Types, or Unusual Structures

When starting a greenfield project, developers typically design entities first and let migrations create matching tables. For systems that have operated for years, the workflow can run in reverse: **the database already exists** with production data, constraints, and legacy naming conventions; JPA/Hibernate's job is to map that schema accurately while preserving the behavior of existing applications.

Common challenges include table names with spaces or SQL reserved words, case-sensitive identifiers, `CHAR(1)` status flags, dates stored as `CHAR(8)`, monetary amounts stored as integers, composite keys, foreign keys referencing business codes, tables without primary keys, read-only views, or one entity spanning multiple tables. These do not necessarily require rewriting all data; Hibernate offers various mapping mechanisms, though each has limits.

This lesson belongs to the **Advanced Mapping** chapter of *Data Persistence Relational Access ORM Hibernate*, using Jakarta Persistence (`jakarta.persistence.*`) alongside select Hibernate ORM extensions. SQL examples use **PostgreSQL** to illustrate identifier quoting; quote characters and specialized types vary across database management systems.

## 1. Database-First Mindset: Mapping the Existing Contract Accurately

With a new schema, we typically start with:

~~~text
Java entity → migration → tables, columns, keys, indexes
~~~

With a legacy schema, the workflow is:

~~~text
Actual schema + data + legacy access rules
                        ↓
                 Mapping analysis
                        ↓
       Entities, identifiers, converters,
       relationships, and Hibernate metadata
                        ↓
     Querying/writing existing data accurately
~~~

A mapping that "compiles" can still be wrong if it reads the wrong column, picks the wrong Java type, mishandles `CHAR` padding, or assumes a keyless table can be managed by Hibernate like a regular entity.

Distinguish four layers:

| Layer | Example | What to Verify |
| --- | --- | --- |
| Physical structure | `"Legacy"."Order Archive"`, `"Amt_Cents"`, `CHAR(8)` | Exact names, column types, nullability, constraints, indexes |
| Data contract | `N` = New; date `20261201`; money stored in cents | Meaning, units, encoding, historical values |
| ORM mapping | `@Table`, `@Column`, `@Convert`, `@EmbeddedId` | Whether entity loads/writes the right tables, keys, and types |
| Business rules | No negative amounts, no altering saved order IDs | Value checks and proper transaction boundaries |

**The goal is not merely "Hibernate can read one row."** Writes, relationships, key lookups, concurrent locking, and other systems sharing that database must remain consistent.

## 2. A Sample Legacy Schema with Old Names and Types

Suppose a system stores purchase orders from a legacy application. In PostgreSQL, the schema name has uppercase letters, table and column names contain spaces, and some columns use custom data formats.

~~~sql
CREATE SCHEMA "Legacy";

CREATE TABLE "Legacy"."Customer Registry" (
    "Cust No"      CHAR(8) PRIMARY KEY,
    "Display Name" VARCHAR(80) NOT NULL
);

CREATE TABLE "Legacy"."Order Archive" (
    "Order No"     BIGINT PRIMARY KEY,
    "Cust No"      CHAR(8) NOT NULL,
    "Amt_Cents"    BIGINT NOT NULL,
    "Status Flag"  CHAR(1) NOT NULL,
    "Planned Date" CHAR(8),
    "Created At"   TIMESTAMP WITHOUT TIME ZONE NOT NULL,

    CONSTRAINT "fk_order_customer"
        FOREIGN KEY ("Cust No")
        REFERENCES "Legacy"."Customer Registry"("Cust No"),

    CONSTRAINT "ck_order_status"
        CHECK ("Status Flag" IN ('N', 'C')),

    CONSTRAINT "ck_order_amount"
        CHECK ("Amt_Cents" >= 0)
);
~~~

Sample data:

~~~sql
INSERT INTO "Legacy"."Customer Registry"
    ("Cust No", "Display Name")
VALUES ('CUST0001', 'An Company');

INSERT INTO "Legacy"."Order Archive"
    ("Order No", "Cust No", "Amt_Cents",
     "Status Flag", "Planned Date", "Created At")
VALUES
    (10001, 'CUST0001', 157500, 'N', '20261201',
     TIMESTAMP '2026-11-15 09:30:00');
~~~

In this schema:

- `"Order Archive"` and `"Cust No"` contain spaces; PostgreSQL requires **double quotes** to preserve exact names.
- `"Legacy"` has uppercase letters and must be quoted properly under case-sensitive identifier rules.
- `"Order No"` is an ID assigned by the legacy system, with no identity/sequence declaration.
- `"Amt_Cents"` stores **minor currency units** as `BIGINT`, not monetary `DECIMAL`.
- `"Status Flag"` uses codes `N`/`C`.
- `"Planned Date"` stores dates as `yyyyMMdd` strings.
- `"Created At"` is a timestamp **without time zone**.
- `"Cust No"` is an FK pointing to the customer table, not an object nested in a cell.

We will use this example to map from the existing schema to clean, readable Java types.

## 3. Table, Column, and Schema Names and Identifier Quoting

In JPA, `@Table` and `@Column` can specify exact names:

~~~java
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    @Column(name = "order_id")
    private Long id;
}
~~~

For special names, distinguish the **Java string** from the **quoted SQL name**. To map `"Legacy"."Order Archive"` in Hibernate:

~~~java
@Entity
@Table(
    name = "\"Order Archive\"",
    schema = "\"Legacy\""
)
public class LegacyOrder {
    @Id
    @Column(name = "\"Order No\"")
    private Long orderNumber;

    // ...
}
~~~

The Java string `"\"Order Archive\""` evaluates to `"Order Archive"` with **two literal double quotes** passed into metadata, telling Hibernate this identifier must be quoted.

For a column:

~~~java
@Column(name = "\"Status Flag\"")
private String statusCode;
~~~

Generated SQL will reference it like:

~~~sql
SELECT o."Order No", o."Status Flag"
FROM "Legacy"."Order Archive" o;
~~~

Special identifier cases that commonly require quoting:

| Scenario | Example | Note |
| --- | --- | --- |
| Contains spaces | `"Order Archive"` | Cannot be written as a bare SQL identifier |
| Matches SQL keyword | `"Order"`, `"User"` | Reserved keyword list depends on dialect/database |
| Case-sensitive | `"Cust No"`, `"MixedCase"` | Quoting preserves casing in PostgreSQL |
| Special characters | `"net-amount"` | May need quoting because hyphens parse as operators |
| Standard clean name | `customer_id` | Usually does not require quoting |

**Not all DBMSs use the same quoting syntax.** PostgreSQL and many SQL databases use double quotes, MySQL may use backticks, and SQL Server uses its own quoting delimiters. The Hibernate Dialect formats quoted identifiers appropriately for the target database.

### Java Entity Name Differs from SQL Table Name

~~~java
@Entity(name = "ArchivedOrder")
@Table(name = "\"Order Archive\"", schema = "\"Legacy\"")
public class LegacyOrder {
}
~~~

Here:

- `LegacyOrder` is the Java class name.
- `ArchivedOrder` is the **entity name** used in JPQL/HQL.
- `"Legacy"."Order Archive"` is the **SQL table name**.

JPQL query:

~~~java
List<LegacyOrder> orders = em.createQuery(
    "select o from ArchivedOrder o",
    LegacyOrder.class
).getResultList();
~~~

JPQL uses entity names and Java properties; do not write `FROM "Legacy"."Order Archive"` unless writing native SQL.

## 4. Global Quoting and Naming Strategies

Hibernate provides an option to quote all identifiers, typically via:

~~~properties
hibernate.globally_quoted_identifiers=true
~~~

Depending on version and configuration, Hibernate also has keyword auto-quoting:

~~~properties
hibernate.auto_quote_keyword=true
~~~

The two options are not identical:

- **Global quoting:** quotes every Hibernate-managed identifier, including normal names.
- **Auto-quote keywords:** selectively quotes names recognized as keywords per metadata/dialect.
- **Explicit quoting** in `@Table(name = "\"...\"")` and `@Column(name = "\"...\"")`: controls each specific name.

Do not turn on global quoting just because one table has special characters and assume existing schemas will remain compatible. On databases that treat quoted names case-sensitively, `customer` and `"Customer"` can be **two different identifiers**. Global quoting can turn names that previously relied on database case folding into exact-match names.

### Naming Strategies Can Alter Final Names

Hibernate distinguishes **implicit naming strategy** and **physical naming strategy**:

- **Implicit:** derives logical names when annotations omit explicit names.
- **Physical:** transforms logical names into final physical names, e.g. `camelCase` → `snake_case`.

Spring Boot often configures its own naming conventions, so `@Column(name="CustomerNo")` alone does not guarantee final SQL uses that exact spelling under every naming strategy.

For legacy databases, you should:

1. Declare actual table/column names explicitly via annotations.
2. Check which physical naming strategy is configured.
3. To preserve declared names verbatim, use a corresponding strategy like Hibernate's `org.hibernate.boot.model.naming.PhysicalNamingStrategyStandardImpl` after reviewing its impact on the **entire model**.
4. Inspect generated SQL and verify the schema matches exact identifiers.

Spring Boot configuration example:

~~~properties
spring.jpa.hibernate.naming.physical-strategy=org.hibernate.boot.model.naming.PhysicalNamingStrategyStandardImpl
~~~

This is a **Hibernate/Spring Boot** property, not a standard Jakarta Persistence property. Class names and property keys must match your framework version.

## 5. `@Id` Identifiers in Legacy Schemas: Do Not Force Key Generators

In our example schema:

~~~sql
"Order No" BIGINT PRIMARY KEY
~~~

The column has no `GENERATED ... AS IDENTITY` or attached sequence. Thus the entity can map it as an **application- or legacy-assigned ID**:

~~~java
@Id
@Column(name = "\"Order No\"", nullable = false, updatable = false)
private Long orderNumber;
~~~

Business constructor accepting the ID:

~~~java
public LegacyOrder(Long orderNumber, CustomerRecord customer) {
    this.orderNumber = Objects.requireNonNull(orderNumber);
    this.customer = Objects.requireNonNull(customer);
}
~~~

When persisting, the application must supply a valid, unique `orderNumber` before sending the insert.

**Do not blindly add `@GeneratedValue(strategy = GenerationType.IDENTITY)` to a column lacking an ID generator** merely because greenfield entities use IDENTITY. Hibernate would emit SQL expecting the database to generate the key while the database expects the application to supply it.

In other schemas, if IDs come from a **sequence**, map via `@SequenceGenerator` / `@GeneratedValue(strategy=SEQUENCE)` with matching sequence name, schema, and `allocationSize`. If IDs come from legacy **triggers, defaults, or stored procedures**, verify how the provider retrieves generated values; do not assume every trigger works out of the box with `GenerationType.IDENTITY`.

### IDs Cannot Be Mutated Arbitrarily

Even when a schema uses a legacy code as PK, an entity's ID must remain immutable once persistent. If a business code changes frequently, place it in a separate unique-constrained column if schema evolution is possible. Modifying PKs on managed entities breaks persistence context tracking and associations.

## 6. Mapping the Customer Class with a `CHAR(8)` Key

**`CustomerRecord.java`:**

~~~java
package com.example.legacy.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(
    name = "\"Customer Registry\"",
    schema = "\"Legacy\""
)
public class CustomerRecord {
    @Id
    @Column(name = "\"Cust No\"", length = 8, nullable = false)
    private String customerNumber;

    @Column(name = "\"Display Name\"", length = 80, nullable = false)
    private String displayName;

    protected CustomerRecord() {
    }

    public CustomerRecord(String customerNumber, String displayName) {
        this.customerNumber = customerNumber;
        this.displayName = displayName;
    }

    public String getCustomerNumber() {
        return customerNumber;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

`@Id` does not use `@GeneratedValue` because customer numbers come from legacy data.

**`CHAR(8)` differs from `VARCHAR(8)`.** `CHAR` has fixed-length semantics; some drivers/databases pad trailing spaces on store/read. For example, `"A123"` may come back with trailing spaces depending on query and driver.

For keys used in `JOIN`s, comparisons, or caches, never apply `trim()` indiscriminately. Understand the database's `CHAR` comparison semantics, how the legacy app assigns codes, and whether trailing spaces are significant. In this example, `CUST0001` is 8 characters long, avoiding padding ambiguity.

Note also that standard JPA converters are **not guaranteed to apply to `@Id` identifiers**, so for legacy IDs prefer supported Java/JDBC types, preserve raw key formatting, and pick an intentional mapping strategy.

## 7. Mapping Foreign Keys with Special Names

`"Order Archive"` has FK column `"Cust No"` referencing `"Customer Registry"."Cust No"`. In Java, this can be mapped as an entity association:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(
    name = "\"Cust No\"",
    referencedColumnName = "\"Cust No\"",
    nullable = false
)
private CustomerRecord customer;
~~~

Meaning:

| Metadata | Physical Column / Table |
| --- | --- |
| Owning entity | `"Legacy"."Order Archive"` |
| `name` on `@JoinColumn` | `"Order Archive"."Cust No"` |
| `referencedColumnName` | `"Customer Registry"."Cust No"` |
| Java object | `CustomerRecord customer` |

You do not need to construct a new `CustomerRecord` just to carry the FK value. Once the proper `CustomerRecord` is loaded or obtained as a managed reference, Hibernate extracts the referenced entity's identifier to populate the FK.

Query:

~~~java
List<LegacyOrder> orders = em.createQuery(
    "select o from LegacyOrder o join fetch o.customer",
    LegacyOrder.class
).getResultList();
~~~

uses association metadata to JOIN the two properly quoted tables. If an entity has a custom `@Entity(name = "...")`, JPQL must use that entity name.

### Foreign Keys Referencing Non-PK Columns

Some legacy schemas point FKs to a **unique business code** rather than the primary key. `@JoinColumn(referencedColumnName = "...")` can target a properly mapped column and is supported by Hibernate for non-PK associations, though you must carefully verify uniqueness and provider behavior.

Conceptual example:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(
    name = "\"Customer External Code\"",
    referencedColumnName = "\"External Code\""
)
private CustomerRecord customer;
~~~

Ensure `"External Code"` is mapped and **unique**, matches length/type, and has corresponding target rows. Never point an association at a column where multiple rows share the same value expecting Hibernate to guess which object to return.

If a legacy schema has composite FKs, use `@JoinColumns` with matching referenced column pairs and check the target entity's composite key. Do not concatenate two foreign keys into one string `@Column` when the real relationship is relational.

## 8. Legacy Data Needs Purposeful Type Conversion

Even when SQL columns are `BIGINT` or `CHAR`, a modern application often wants Java types expressing domain meaning. That is where **`AttributeConverter<X,Y>`** fits.

In our example:

| Legacy Column | SQL Type | Real Meaning | Desired Java Type |
| --- | --- | --- | --- |
| `"Amt_Cents"` | `BIGINT` | Amount in minor units | `MoneyInCents` |
| `"Status Flag"` | `CHAR(1)` | `N` = New, `C` = Closed | `OrderStatus` |
| `"Planned Date"` | `CHAR(8)` | Date `yyyyMMdd` | `LocalDate` |
| `"Created At"` | `TIMESTAMP WITHOUT TIME ZONE` | Local date/time | `LocalDateTime` |

A converter implements:

~~~java
Y convertToDatabaseColumn(X attribute);
X convertToEntityAttribute(Y dbData);
~~~

`X` is the desired Java type and `Y` is a basic type Hibernate/JDBC can map to the column. Converters transform **one attribute to one column representation**—they do not create joins, add tables, or split one object across multiple columns.

### Do Not Use `columnDefinition` as a Converter

~~~java
@Column(columnDefinition = "CHAR(8)")
private LocalDate plannedDate;
~~~

This does not define how to convert `LocalDate` into `"20261201"`. `columnDefinition` primarily supplies DDL column type text for schema generation, whereas data conversion requires JDBC mapping and/or an appropriate converter.

## 9. Converter for Status Stored as `CHAR(1)`

First define the business enum:

**`OrderStatus.java`:**

~~~java
package com.example.legacy.domain;

public enum OrderStatus {
    NEW,
    CLOSED
}
~~~

Converter:

**`OrderStatusConverter.java`:**

~~~java
package com.example.legacy.persistence;

import com.example.legacy.domain.OrderStatus;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class OrderStatusConverter
        implements AttributeConverter<OrderStatus, String> {

    @Override
    public String convertToDatabaseColumn(OrderStatus value) {
        if (value == null) {
            return null;
        }

        return switch (value) {
            case NEW -> "N";
            case CLOSED -> "C";
        };
    }

    @Override
    public OrderStatus convertToEntityAttribute(String dbData) {
        if (dbData == null) {
            return null;
        }

        return switch (dbData.trim()) {
            case "N" -> OrderStatus.NEW;
            case "C" -> OrderStatus.CLOSED;
            default -> throw new IllegalArgumentException(
                "Unknown legacy order status: " + dbData
            );
        };
    }
}
~~~

Using `trim()` on read here is specific to **a single-character status code**, where `CHAR` padding has no business meaning. Do not blindly copy this pattern to every column, especially identifiers or strings where whitespace is meaningful.

In the entity:

~~~java
@Convert(converter = OrderStatusConverter.class)
@Column(name = "\"Status Flag\"", length = 1, nullable = false)
private OrderStatus status;
~~~

**Do not place `@Enumerated` on the same field using a converter.** `@Enumerated(EnumType.STRING)` expects to store `NEW` and `CLOSED`, which is incompatible with legacy codes `N` and `C`. Choose one mapping approach: standard enum mapping or custom converter.

## 10. Converter for Dates Stored as `yyyyMMdd`

The `"Planned Date" CHAR(8)` column is not a true SQL `DATE`. We can map it to `LocalDate` via a converter:

**`LegacyDateConverter.java`:**

~~~java
package com.example.legacy.persistence;

import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;

@Converter(autoApply = false)
public class LegacyDateConverter
        implements AttributeConverter<LocalDate, String> {

    private static final DateTimeFormatter FORMAT =
        DateTimeFormatter.BASIC_ISO_DATE;

    @Override
    public String convertToDatabaseColumn(LocalDate value) {
        return value == null ? null : FORMAT.format(value);
    }

    @Override
    public LocalDate convertToEntityAttribute(String dbData) {
        if (dbData == null) {
            return null;
        }

        String normalized = dbData.trim();
        if (normalized.isEmpty()) {
            return null; // Only if business rules define blank string = missing date.
        }

        return LocalDate.parse(normalized, FORMAT);
    }
}
~~~

In the entity:

~~~java
@Convert(converter = LegacyDateConverter.class)
@Column(name = "\"Planned Date\"", length = 8)
private LocalDate plannedDate;
~~~

`DateTimeFormatter.BASIC_ISO_DATE` parses values like `20261201`. If the real database contains sentinel values such as `00000000`, `99999999`, or blanks with special meanings, handle them **per business documentation** rather than assuming every value is a valid date.

**Do not add `@Temporal` to `LocalDate` in this example.** `@Temporal` is for legacy date/time types like `java.util.Date`/`Calendar`; attributes marked `@Temporal` are also excluded from standard JPA converter application.

### Query Limitations of String-Formatted Dates

If a column reliably stores valid `yyyyMMdd` dates of uniform length, lexicographical string comparisons align with chronological order in some queries; still, the database treats it as `CHAR`, not `DATE`. Date arithmetic, timezones, conversion-expression indexes, and date validation become harder.

When schema evolution is allowed, gradually migrating to a true `DATE` column is usually better long-term. Until then, converters let the domain use proper Java types without breaking the legacy format.

## 11. Money Stored as Minor-Unit Integers

`"Amt_Cents" BIGINT` stores money in cents. You cannot read `157500` and display it as `157500.00` major units without accounting for storage scale.

A value object for money in cents:

**`MoneyInCents.java`:**

~~~java
package com.example.legacy.domain;

import java.math.BigDecimal;
import java.util.Objects;

public final class MoneyInCents {
    private final long cents;

    private MoneyInCents(long cents) {
        if (cents < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
        this.cents = cents;
    }

    public static MoneyInCents ofCents(long cents) {
        return new MoneyInCents(cents);
    }

    public long cents() {
        return cents;
    }

    public BigDecimal toMajorUnits() {
        return BigDecimal.valueOf(cents, 2);
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MoneyInCents that
            && cents == that.cents;
    }

    @Override
    public int hashCode() {
        return Long.hashCode(cents);
    }

    @Override
    public String toString() {
        return Objects.toString(toMajorUnits());
    }
}
~~~

This **assumes minor units have 2 decimal places**. That rule does not fit all currencies; if the system uses VND (no cents) or another storage unit, name the value object and scale conversion to match your exact data contract.

Converter:

**`MoneyInCentsConverter.java`:**

~~~java
package com.example.legacy.persistence;

import com.example.legacy.domain.MoneyInCents;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class MoneyInCentsConverter
        implements AttributeConverter<MoneyInCents, Long> {

    @Override
    public Long convertToDatabaseColumn(MoneyInCents amount) {
        return amount == null ? null : amount.cents();
    }

    @Override
    public MoneyInCents convertToEntityAttribute(Long stored) {
        return stored == null ? null : MoneyInCents.ofCents(stored);
    }
}
~~~

In the entity:

~~~java
@Convert(converter = MoneyInCentsConverter.class)
@Column(name = "\"Amt_Cents\"", nullable = false)
private MoneyInCents amount;
~~~

`AttributeConverter<MoneyInCents, Long>` fits the `BIGINT` column in this example. If a legacy column is `DECIMAL(19,0)` or Oracle `NUMBER(19,0)`, verify the JDBC driver and metadata before picking `Y`. Never assume every unscaled numeric column fits in a 64-bit `Long` if values can exceed its range.

## 12. Combining Mappings in the `LegacyOrder` Entity

With `CustomerRecord` and the converters ready, we can write the entity mapping the entire order table.

**`LegacyOrder.java`:**

~~~java
package com.example.legacy.domain;

import com.example.legacy.persistence.LegacyDateConverter;
import com.example.legacy.persistence.MoneyInCentsConverter;
import com.example.legacy.persistence.OrderStatusConverter;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.Objects;

@Entity
@Table(
    name = "\"Order Archive\"",
    schema = "\"Legacy\""
)
public class LegacyOrder {
    @Id
    @Column(name = "\"Order No\"", nullable = false, updatable = false)
    private Long orderNumber;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "\"Cust No\"",
        referencedColumnName = "\"Cust No\"",
        nullable = false
    )
    private CustomerRecord customer;

    @Convert(converter = MoneyInCentsConverter.class)
    @Column(name = "\"Amt_Cents\"", nullable = false)
    private MoneyInCents amount;

    @Convert(converter = OrderStatusConverter.class)
    @Column(name = "\"Status Flag\"", nullable = false, length = 1)
    private OrderStatus status;

    @Convert(converter = LegacyDateConverter.class)
    @Column(name = "\"Planned Date\"", length = 8)
    private LocalDate plannedDate;

    @Column(name = "\"Created At\"", nullable = false)
    private LocalDateTime createdAt;

    protected LegacyOrder() {
    }

    public LegacyOrder(
        Long orderNumber,
        CustomerRecord customer,
        MoneyInCents amount,
        LocalDate plannedDate,
        LocalDateTime createdAt
    ) {
        this.orderNumber = Objects.requireNonNull(orderNumber);
        this.customer = Objects.requireNonNull(customer);
        this.amount = Objects.requireNonNull(amount);
        this.plannedDate = plannedDate;
        this.createdAt = Objects.requireNonNull(createdAt);
        this.status = OrderStatus.NEW;
    }

    public Long getOrderNumber() {
        return orderNumber;
    }

    public CustomerRecord getCustomer() {
        return customer;
    }

    public MoneyInCents getAmount() {
        return amount;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public LocalDate getPlannedDate() {
        return plannedDate;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public void close() {
        this.status = OrderStatus.CLOSED;
    }
}
~~~

The class keeps readable Java names while annotations point to quoted legacy SQL names. In Java:

~~~java
LegacyOrder order = em.find(LegacyOrder.class, 10001L);

System.out.println(order.getStatus()); // NEW
System.out.println(order.getAmount().toMajorUnits()); // 1575.00
System.out.println(order.getPlannedDate()); // 2026-12-01
~~~

This snippet assumes the sample row exists, a valid factory is configured, and both entities and converters are registered.

In the database, legacy data remains unchanged:

~~~text
"Order No"     = 10001
"Amt_Cents"    = 157500
"Status Flag"  = N
"Planned Date" = 20261201
~~~

**A clean domain model does not force immediate renaming of the legacy database.** Java names and SQL names are two layers bridged via mapping metadata.

## 13. Distinguishing Java Type, JDBC Type, and Actual SQL Type

Legacy mappings often break when people assume all three type layers match:

~~~text
Java Type         →  Java/JDBC binding        →  Actual SQL Column
OrderStatus       →  String("N")              →  CHAR(1)
LocalDate         →  String("20261201")       →  CHAR(8)
MoneyInCents      →  Long(157500)             →  BIGINT
LocalDateTime     →  JDBC timestamp           →  TIMESTAMP WITHOUT TIME ZONE
~~~

`@Column(columnDefinition = "...")` does not replace type resolution or converters. If a driver returns an unexpected type, inspect type mappings and corresponding Hibernate APIs.

### Common Legacy Column Patterns

| SQL Column or Type | Default Mapping Risk | Handling Strategy |
| --- | --- | --- |
| `CHAR(n)` | Values may be space-padded | Verify how the driver returns strings and whitespace semantics |
| `NUMBER(p,0)` / `NUMERIC(p,0)` | Mapping to `Long` can overflow at high precision | Check value range; consider `BigDecimal` or suitable numeric type |
| `DECIMAL(p,s)` | Using `double` loses decimal precision | Use `BigDecimal` with accurate precision/scale |
| `SMALLINT`/`TINYINT` for status | Fails to convey business meaning | Use status-code converter or suitable enum mapping |
| `CHAR(1)` like `Y/N`, `0/1` | Not standard SQL boolean | Boolean ↔ legacy code converter; avoid inverted meanings |
| `DATE` storing time components in some DBs | Java `LocalDate` loses time portion | Verify driver behavior and real column content |
| `TIMESTAMP WITHOUT TIME ZONE` | Easily confused with UTC `Instant` | Pick matching type and explicitly document business timezone |
| `VARCHAR` storing `yyyyMMdd` dates | Not a SQL date | Converter, sentinel handling, and invalid-data checks |
| `BLOB`/`CLOB`/`LONGTEXT` | Large payload loading, driver differences | `@Lob`, streaming/dedicated APIs when needed |
| `BINARY`/`VARBINARY` | Byte sequences, not UTF-8 text | `byte[]` or specialized type mapping |
| `UUID` stored as string/binary | Column may not be native UUID | Use matching converter/type mapping and consistent encoding |
| `JSON`/`JSONB` | JDBC mapping differs from plain text | Version-appropriate Hibernate JSON type or text converter |

**Never guess from column names.** A `PRICE` column might store cents, thousandths, major units, or a legacy convention. Verify actual data and business contracts rather than relying solely on `BIGINT`.

## 14. Database-Specific SQL Types and Hibernate 6 APIs

In Hibernate 6, beyond `AttributeConverter`, specialized type-mapping mechanisms exist such as `@JdbcTypeCode`, `@JdbcType`, `@JavaType`, and Hibernate's basic type system.

Example mapping a property via a specific JDBC type code:

~~~java
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@JdbcTypeCode(SqlTypes.JSON)
@Column(name = "metadata_json")
private Map<String, Object> metadata;
~~~

This example is **Hibernate-specific**, requiring a Hibernate version, JDBC driver, and SQL dialect supporting the corresponding JSON type. A legacy column might be `TEXT` containing JSON rather than `JSONB`; forcing `SqlTypes.JSON` without checking actual column types can trigger validation or binding errors.

For fixed-length character columns, Hibernate also offers JDBC type codes such as `SqlTypes.CHAR` in appropriate mappings. However, `@JdbcTypeCode` only instructs JDBC binding/extraction—it **does not trim whitespace, decode business statuses, or validate data**.

### When to Use a Converter vs. a Custom Type?

| Requirement | Usually Suitable Mechanism |
| --- | --- |
| `N/C` to `OrderStatus` enum | `AttributeConverter<OrderStatus,String>` |
| `yyyyMMdd` in `CHAR(8)` to `LocalDate` | `AttributeConverter<LocalDate,String>` |
| Wrapping a `BIGINT` value | `AttributeConverter<ValueObject,Long>` |
| Specifying JDBC type in Hibernate 6 | `@JdbcTypeCode` or corresponding basic type mapping |
| Vendor-specific SQL type with complex bind/extract | Hibernate type APIs designed for your running version |
| One object spanning two independent columns | `@Embeddable` or multiple mapped attributes |
| One entity spanning multiple tables | `@SecondaryTable` or entity association |
| Restructuring data, joins, or aggregation | Views, native SQL, or another data-access model |

Older Hibernate codebases may contain `UserType`, `BasicType`, or custom type libraries. **Their SPIs changed significantly across major Hibernate versions.** Do not copy a Hibernate 5 `UserType` blindly into Hibernate 6; use the API for your version and test driver bind/extract behavior.

## 15. Legacy Dates/Times and Timezone Issues

PostgreSQL's `TIMESTAMP WITHOUT TIME ZONE` stores calendar date and time **without offset or zone**. Mapping to `LocalDateTime` fits when the application wants to preserve the stored hour/minute values without asserting an absolute instant on the timeline.

For example:

~~~java
@Column(name = "\"Created At\"", nullable = false)
private LocalDateTime createdAt;
~~~

If `2026-11-15 09:30:00` was actually interpreted by the legacy system as Hanoi time or UTC, document that convention explicitly. Changing the Java field to `Instant` alone does not guarantee proper conversion; JDBC drivers, JVM/session default timezones, and SQL types can introduce time shifts.

Simple decision table:

| Legacy Data | True Meaning | Java Type to Consider |
| --- | --- | --- |
| Date-only `DATE` | Calendar date without time | `LocalDate` |
| `TIMESTAMP WITHOUT TIME ZONE` as local clock | Date and time without zone | `LocalDateTime` |
| Timestamp storing an absolute point in time | Instant on the timeline | `Instant`/`OffsetDateTime` with matching mapping and DB type |
| Numeric epoch seconds/millis | Time encoded as an integer | Converter after confirming exact **unit** |
| `yyyyMMdd` string | Legacy formatted date | Converter to `LocalDate` |

**Epoch seconds and epoch milliseconds differ by a factor of 1,000.** A legacy `BIGINT` timestamp column with undocumented units is a frequent bug source; inspect docs, sample values, and legacy source code before writing a converter.

## 16. Composite Keys in Legacy Tables

Legacy schemas frequently use multi-column primary keys, such as order line items:

~~~sql
CREATE TABLE "Legacy"."Order Item" (
    "Order No" BIGINT NOT NULL,
    "Line No"  INTEGER NOT NULL,
    "SKU"      VARCHAR(32) NOT NULL,
    "Qty"      INTEGER NOT NULL,

    PRIMARY KEY ("Order No", "Line No"),
    FOREIGN KEY ("Order No")
        REFERENCES "Legacy"."Order Archive"("Order No")
);
~~~

In Java, a composite key must be declared accurately, for example using `@EmbeddedId`:

**`OrderItemId.java`:**

~~~java
package com.example.legacy.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderItemId implements Serializable {
    @Column(name = "\"Order No\"")
    private Long orderNumber;

    @Column(name = "\"Line No\"")
    private Integer lineNumber;

    protected OrderItemId() {
    }

    public OrderItemId(Long orderNumber, Integer lineNumber) {
        this.orderNumber = Objects.requireNonNull(orderNumber);
        this.lineNumber = Objects.requireNonNull(lineNumber);
    }

    public Long getOrderNumber() {
        return orderNumber;
    }

    public Integer getLineNumber() {
        return lineNumber;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof OrderItemId that)) {
            return false;
        }
        return Objects.equals(orderNumber, that.orderNumber)
            && Objects.equals(lineNumber, that.lineNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderNumber, lineNumber);
    }
}
~~~

**`OrderItem.java`:**

~~~java
package com.example.legacy.domain;

import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.MapsId;
import jakarta.persistence.Table;

@Entity
@Table(name = "\"Order Item\"", schema = "\"Legacy\"")
public class OrderItem {
    @EmbeddedId
    private OrderItemId id;

    @MapsId("orderNumber")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "\"Order No\"",
        referencedColumnName = "\"Order No\""
    )
    private LegacyOrder order;

    @Column(name = "\"SKU\"", nullable = false, length = 32)
    private String sku;

    @Column(name = "\"Qty\"", nullable = false)
    private Integer quantity;

    protected OrderItem() {
    }

    public OrderItem(
        LegacyOrder order,
        int lineNumber,
        String sku,
        int quantity
    ) {
        this.order = order;
        this.id = new OrderItemId(order.getOrderNumber(), lineNumber);
        this.sku = sku;
        this.quantity = quantity;
    }
}
~~~

`@MapsId("orderNumber")` tells Hibernate that the FK of `order` also supplies the **`orderNumber` component of the composite key**. This is derived identity; you do not need a separate unrelated mapping for `"Order No"`.

Notes:

- `OrderItemId` is an identifier value object requiring `Serializable` and proper `equals`/`hashCode`.
- The field name `orderNumber` in `@MapsId` must match the property on `OrderItemId`.
- `"Order No"` and `"Line No"` together uniquely identify one row.
- Never change a key component after the entity is persistent.
- If a composite FK maps to two columns of a parent entity, `@JoinColumns` and `@MapsId` must align with that key structure.

**Do not add `@GeneratedValue` to `"Line No"`** hoping Hibernate auto-increments line numbers per order. Per-order line numbering usually requires domain rules, locking, or dedicated transaction handling to avoid collisions under concurrent edits.

## 17. Tables Without a Primary Key: A Fundamental JPA Entity Limit

Some legacy systems contain tables like:

~~~sql
CREATE TABLE "Legacy"."Import Log" (
    "File Name" VARCHAR(255),
    "Message"   TEXT,
    "Logged At" TIMESTAMP
);
~~~

The table has no `PRIMARY KEY` and can hold identical rows. A JPA entity **requires an identifier** to distinguish instances by data. Without a stable key, Hibernate cannot reliably manage individual rows for updates or deletes.

Options depending on schema-change permissions:

1. **If database changes are allowed:** add a stable ID column (e.g. identity/sequence), migrate existing rows, and create a real primary key.
2. **If a set of columns is truly unique and immutable:** consider a composite key via `@EmbeddedId`/`@IdClass`, ideally backed by a database unique/PK constraint.
3. **If the data is read-only and has no reliable ID:** use native SQL, JDBC, projections/DTOs, or reporting queries instead of forcing a managed entity with a fake identity.
4. **If presenting a view:** map read-only when the view has a stable key, or use DTOs if the view lacks an identifier.

**Do not arbitrarily use `row_number() over (...)` as a long-lived entity ID** if row order can change across queries. Dynamic row numbers do not preserve consistent identity for a record; caches and persistence contexts will confuse rows.

A table that "looks like it has a key" because current data happens to have no duplicates still gives no guarantee of future uniqueness. Mapping quality rests on **constraints and real data guarantees**, not luck during one test run.

## 18. One Entity Spanning Two Tables: `@SecondaryTable`

A legacy schema may split rarely used columns into a supplementary table sharing the **same primary key**:

~~~sql
CREATE TABLE "Legacy"."Order Extra" (
    "Order No" BIGINT PRIMARY KEY
        REFERENCES "Legacy"."Order Archive"("Order No"),
    "Operator Note" VARCHAR(500)
);
~~~

If `Order Extra` simply provides 1:1 supplementary fields for `LegacyOrder`, JPA supports `@SecondaryTable`:

~~~java
@Entity
@Table(
    name = "\"Order Archive\"",
    schema = "\"Legacy\""
)
@SecondaryTable(
    name = "\"Order Extra\"",
    schema = "\"Legacy\"",
    pkJoinColumns = @PrimaryKeyJoinColumn(
        name = "\"Order No\"",
        referencedColumnName = "\"Order No\""
    )
)
public class LegacyOrder {
    @Id
    @Column(name = "\"Order No\"")
    private Long orderNumber;

    @Column(
        table = "\"Order Extra\"",
        name = "\"Operator Note\"",
        length = 500
    )
    private String operatorNote;

    // Other fields ...
}
~~~

This snippet illustrates **annotation additions** for the entity defined earlier; in real code, include the `jakarta.persistence` imports and merge the annotations into **the same class** rather than declaring two separate `LegacyOrder` classes.

`@SecondaryTable` lets fields of **one entity** reside across two tables linked by primary key. Compare with `@OneToOne`:

| Case | `@SecondaryTable` | `@OneToOne` |
| --- | --- | --- |
| Both tables represent one entity identity | Good fit | Possible, but creates two entities |
| Supplementary table has its own business lifecycle | Usually unsuitable | Usually clearer |
| Need to query/update supplementary rows independently | Limited | More convenient |
| Supplementary table shares exact PK with main table | Good fit | Can use shared PK |
| 1:N relationship | No | Use `@OneToMany` or child entity |

If the supplementary table does not guarantee at most one row per primary key, uses a different key, or can have multiple rows, `@SecondaryTable` is the wrong choice. If the secondary row can be absent, inspect optionality, write/update semantics, and Hibernate-version behavior rather than assuming secondary-table fields behave identically to primary-table columns.

## 19. Views, Summary Tables, and Read-Only Access

A view can join multiple tables when the application only needs to read:

~~~sql
CREATE VIEW "Legacy"."Order Summary" AS
SELECT o."Order No" AS "Order No",
       c."Display Name" AS "Customer Name",
       o."Amt_Cents" AS "Amt_Cents"
FROM "Legacy"."Order Archive" o
JOIN "Legacy"."Customer Registry" c
  ON c."Cust No" = o."Cust No";
~~~

If every row in the view has a **stable, unique identifier** (here `"Order No"`), Hibernate can map the view as a read entity:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.Immutable;

@Entity
@Immutable
@Table(
    name = "\"Order Summary\"",
    schema = "\"Legacy\""
)
public class OrderSummary {
    @Id
    @Column(name = "\"Order No\"")
    private Long orderNumber;

    @Column(name = "\"Customer Name\"")
    private String customerName;

    @Column(name = "\"Amt_Cents\"")
    private Long amountCents;

    protected OrderSummary() {
    }
}
~~~

`@Immutable` is a Hibernate-specific annotation declaring the entity is not tracked for scalar updates via normal dirty checking. It reinforces **read-only intent**, though actual write permissions still depend on database privileges, configurations, and other access paths; do not treat the annotation as a security barrier for all SQL.

For complex views, Hibernate also offers mechanisms like `@Subselect` to define an entity from a SQL query, usually paired with `@Immutable`. This is **Hibernate-specific**, requires a reliable identifier, and needs data-sync/caching considerations. Never map an aggregated view with duplicate keys as an ordinary managed entity.

### When to Prefer DTOs Over Entities?

If data is used for summary reports, requires no updates, and lacks a stable key, DTO projections from native queries or `JdbcTemplate` are usually clearer. For instance, "monthly order totals" may lack a natural entity ID. Using a DTO models the result cleanly without inventing a fake PK just to satisfy `@Id`.

## 20. Computed Columns, Formulas, and Specialized SQL Functions

Legacy schemas sometimes omit a desired column that can be computed via SQL expressions. Hibernate supports `@Formula`:

~~~java
import org.hibernate.annotations.Formula;

@Formula("\"Amt_Cents\" / 100.0")
private BigDecimal amountInMajorUnits;
~~~

This is a **Hibernate-specific**, generally **read-only** mapping: the value is computed on query rather than stored as a writable column. The expression must fit your dialect/database; quoting and integer vs. decimal division rules vary across DBMSs. In many cases, converting in the domain via `MoneyInCents.toMajorUnits()` remains simpler to understand.

When the database requires **SQL functions on both read and write of a column**, Hibernate provides `@ColumnTransformer`. Idea:

~~~java
@ColumnTransformer(
    read = "decrypt(data_ciphertext)",
    write = "encrypt(?)"
)
private String sensitiveData;
~~~

This is **illustrative syntax**, not advice to roll your own security. `encrypt`/`decrypt` functions depend on the database and key-management design; syntax, privileges, and sensitive-data handling must be engineered separately. Write expressions must obey Hibernate's placeholder rules (typically one `?` for the written value).

Distinguish:

- `@Formula`: a **read expression**, not an independent writable column.
- `@ColumnTransformer`: transforms SQL expressions when reading/writing a property.
- `AttributeConverter`: converts values **in Java** before JDBC bind and after extraction.
- Database **generated column**: physical or virtual column computed by the database, requiring matching writability and generation-timing mappings.

Do not pick `@Formula` blindly for complex expressions; if expensive or spanning multiple tables, projections and dedicated queries offer better performance control.

## 21. Database-Managed Columns: Defaults, Triggers, and Generated Values

A legacy schema may populate timestamps or statuses via defaults:

~~~sql
ALTER TABLE "Legacy"."Order Archive"
ALTER COLUMN "Created At"
SET DEFAULT CURRENT_TIMESTAMP;
~~~

With:

~~~java
@Column(name = "\"Created At\"", nullable = false)
private LocalDateTime createdAt;
~~~

Hibernate may include the property in `INSERT`. If Java leaves it `null` and Hibernate inserts `NULL`, the database default **may not fire**, because many DBs apply defaults only when the column is omitted from `INSERT` or the `DEFAULT` keyword is used.

Depending on requirements, consider:

- Assigning the value in Java on entity creation.
- Using `@Column(insertable = false, updatable = false)` for DB-managed columns, paired with reading the value back after insert.
- Using Hibernate's generated-property mechanism for your version.
- Inspecting the actual schema for triggers, stored procedures, or special defaults.

Do not set `insertable=false` indiscriminately on legacy columns to "dodge errors." Doing so can omit needed values, leaving incomplete data or diverging from legacy application behavior.

### Data Modified by Triggers

A trigger can automatically adjust prices, statuses, timestamps, or codes. After `persist`/`flush`, the Java object may not reflect the final database value unless the mapping configures generated-value retrieval. Understand how Hibernate synchronizes entity state, call `refresh()` when appropriate, and watch for limits around trigger-generated identifiers or version columns.

## 22. Read-Only Properties and Per-Column Writability

Some columns are owned by legacy apps or the database and only read by the new app. JPA supports:

~~~java
@Column(
    name = "\"External Audit Code\"",
    insertable = false,
    updatable = false
)
private String externalAuditCode;
~~~

Meaning:

- `insertable = false`: Hibernate omits the column from mapping-generated SQL `INSERT`.
- `updatable = false`: Hibernate omits the column from mapping-generated SQL `UPDATE`.

These are **ORM SQL-generation rules for the property**, not database access permissions. Other applications or native SQL with privileges can still modify that column.

If the same FK is mapped twice—say both a scalar `customerNo` and an association `CustomerRecord customer`—designate **one writable path** and mark the other read-only where appropriate:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "\"Cust No\"")
private CustomerRecord customer;

@Column(
    name = "\"Cust No\"",
    insertable = false,
    updatable = false
)
private String customerNo;
~~~

This illustrates dual mapping of a single FK; it increases the risk of out-of-sync Java state if application code relies on both fields. **Use it only with clear justification**, managing access and reloads consistently.

## 23. Soft Deletes, Active Flags, and Historical Data

Legacy schemas sometimes avoid physical deletes by setting a column:

~~~text
"Deleted Flag" CHAR(1): 'Y' / 'N'
~~~

In a new Hibernate application, you can:

1. Map this flag as a normal property via a converter.
2. Apply query predicates to exclude logically deleted rows.
3. Consider Hibernate soft-delete mechanisms if compatible with your version and schema.
4. Keep deletion/state-transition operations inside dedicated services to prevent accidental hard deletes.

Some Hibernate versions provide annotations like `@SQLDelete`, `@SQLRestriction`, or `@SoftDelete` (capabilities and syntax vary by version; `@SoftDelete` was introduced in Hibernate 6.4). Do not assume those annotations work out of the box with **`Y/N` char columns and space-containing column names**.

Conceptual **idea**, not a complete entity mapping:

~~~sql
UPDATE "Legacy"."Order Archive"
SET "Deleted Flag" = 'Y'
WHERE "Order No" = ?;
~~~

If implementing custom SQL deletion, account for optimistic locking, affected row counts, collections, caches, and Hibernate's parameter-binding expectations. When you only need to filter active records on reads, repository/query predicates may suffice without altering entity deletion semantics globally.

## 24. Querying When SQL Names and Java Names Differ

Suppose an entity has fields:

~~~java
private Long orderNumber;
private CustomerRecord customer;
private MoneyInCents amount;
private OrderStatus status;
~~~

A JPQL query:

~~~java
List<LegacyOrder> orders = em.createQuery(
    "select o from LegacyOrder o " +
    "where o.status = :status " +
    "order by o.orderNumber desc",
    LegacyOrder.class
)
.setParameter("status", OrderStatus.NEW)
.getResultList();
~~~

JPQL uses **`status`** and **`orderNumber`**, the Java properties. Hibernate uses the converter to bind `OrderStatus.NEW` as SQL `'N'` and emits SQL referencing `"Status Flag"` and `"Order No"`.

With native SQL:

~~~java
List<?> ids = em.createNativeQuery(
    "select \"Order No\" from \"Legacy\".\"Order Archive\" " +
    "where \"Status Flag\" = :code"
)
.setParameter("code", "N")
.getResultList();
~~~

Native SQL uses **SQL identifiers** directly and raw stored values like **`N`**. Do not assume the provider automatically applies `OrderStatusConverter` to a native SQL parameter unbound to a JPA attribute path.

### Testing Two-Way Mapping

A read/write verification flow may include:

1. Loading an existing order via `em.find(LegacyOrder.class, 10001L)`.
2. Checking Java receives `OrderStatus.NEW`, `MoneyInCents.ofCents(157500)`, and date `2026-12-01`.
3. Calling `order.close()` inside a transaction and committing.
4. Querying directly via SQL to verify `"Status Flag" = 'C'` while other columns remain intact.
5. Opening a fresh persistence context, reloading, and confirming `OrderStatus.CLOSED`.

This describes how to observe the **read/write contract**; results depend on your actual environment and data. Step 4 here illustrates the idea rather than executing tests.

## 25. Hibernate Schema Validation and Its Limits

With an existing database, prevent Hibernate from arbitrarily creating or altering tables. A common setting:

~~~properties
hibernate.hbm2ddl.auto=validate
~~~

In Spring Boot, the corresponding property is usually:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
~~~

`validate` checks certain schema aspects against provider metadata, catching missing or mismatched tables/columns. However, **validation is not proof that all legacy data is valid**:

- `Status Flag = 'X'` can still exist if the DB lacks a CHECK constraint; the converter only fails when reading that row.
- `Planned Date = '20261399'` satisfies `CHAR(8)` length yet is an invalid date.
- An assumed-unique business key might contain duplicates.
- A `TIMESTAMP` column may match JDBC type yet violate timezone conventions.
- Money amounts may match `BIGINT` while the application misinterprets units.

Never use `update` as a default production migration strategy on a legacy schema: the provider may generate DDL incompatible with legacy rules, keys, privileges, or data. Use controlled migrations (e.g. Flyway/Liquibase or DBA processes) and review changes before applying.

## 26. Observing SQL and Parameter Binding During Troubleshooting

When Hibernate throws "column not found," "relation does not exist," or "cannot convert value," inspect **the actual emitted SQL** instead of staring only at annotations.

In Hibernate 6, logging properties include:

~~~properties
hibernate.show_sql=true
hibernate.format_sql=true
~~~

With SLF4J/Logback or your logging framework, enable SQL logging:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
~~~

In Spring Boot, to observe bound parameters in Hibernate 6:

~~~properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

**Be cautious with sensitive data in parameter logs**: trace logs can expose PII, tokens, or payment details. Enable only in appropriate dev/test environments with proper log handling.

When inspecting logs, ask in order:

- Did Hibernate quote `"Legacy"` and `"Order Archive"` properly?
- Do column names match exact spaces, casing, and physical naming?
- Was `OrderStatus.NEW` bound as `'N'` rather than `'NEW'`?
- Was the date bound as `'20261201'` rather than `'2026-12-01'`?
- Does FK `"Cust No"` have the right type and customer code?
- Did SQL accidentally write a column owned by a trigger or legacy app?
- Did the query run inside an appropriate transaction and persistence context?

These practical checks pinpoint mismatches across Java, JDBC, and SQL.

## 27. Evolving a Legacy Schema in Small Steps

When database improvements are permitted, gradual changes are safer than a big-bang rewrite. For example, migrating `"Planned Date" CHAR(8)` to a real `DATE` column:

~~~text
Old column: "Planned Date" CHAR(8)
                    ↓
Add new nullable DATE column
                    ↓
Backfill data and handle sentinel values
                    ↓
Application reads both representations during transition
                    ↓
Start writing new format per rollout plan
                    ↓
Verify data, add constraints, drop old column when safe
~~~

Steps to weigh:

| Step | Question |
| --- | --- |
| Investigation | Are there invalid values, nulls, whitespace, sentinels, or duplicate keys? |
| Migration | Does the conversion statement succeed on every row? |
| Compatibility | Which column do older app versions still read/write during rollout? |
| Concurrency | Are transactions writing old-format data while the migration runs? |
| Constraints | When can `NOT NULL`, FK, unique, and CHECK be added without blocking apps? |
| Mapping | When do converters and annotations switch to the new column? |
| Rollback | If rolling back to the previous app version, can it understand data written by the new version? |

**Changing a Java field from `String` to `LocalDate` does not migrate physical database data.** Converters maintain compatibility during transition, while schema and data-contract changes require separate migrations.

### Do Not Use Global Quoting to Fix Wrong-Case Schema Data

If a table was created as `"Orders"` while the entity targets `orders`, toggling global quoting does not rename the table in the database. Identify the true physical name and update mappings or migrations deliberately. Identifier quoting controls **name referencing**, not data cleanup or schema alteration.

## 28. Transactions, Concurrency Locks, and Caching in Legacy Schemas

A legacy schema may be accessed concurrently by:

- The new Hibernate application.
- Legacy desktop applications using direct SQL.
- Nightly batch jobs.
- Stored procedures and triggers.
- Third-party data-import tools.

Therefore, correct entity mappings alone **are not enough** to prevent two applications from overwriting each other. `@Version` supports optimistic locking if the schema has a version column and all relevant writers update it cooperatively. If legacy writers ignore version columns, Hibernate cannot catch all concurrent edits via annotations alone.

When data changes outside Hibernate:

- Loaded managed entities may hold stale values in the persistence context.
- Query caches or second-level caches (if enabled) may miss invalidations.
- `em.refresh(entity)`, ending contexts, clearing caches, or explicit synchronization may be required depending on the flow.
- Native SQL/bulk updates do not automatically refresh existing managed objects.

Do not enable second-level caching across legacy entities accessed by external writers without an explicit invalidation strategy. For tables frequently updated by external jobs, querying on demand is often safer than long-lived caching.

## 29. Common Errors and How to Locate Them

| Symptom | Likely Cause to Check | Resolution |
| --- | --- | --- |
| PostgreSQL says `relation does not exist` | Missing quotes or wrong casing on schema/table | Check `@Table(schema,name)`, actual SQL, and permissions |
| Hibernate says column not found | `@Column` missing exact name or physical naming strategy altered it | Compare JDBC metadata and quoted identifiers |
| JPQL reports unknown entity | Used table name instead of entity name, or entity unregistered | Use `@Entity(name=...)` and verify persistence unit |
| `CHAR` column reads trailing spaces | Fixed-length char padding | Handle per data rules; never trim IDs unconditionally |
| Converter hits unknown status code | DB contains `'X'`, blank, or undocumented legacy value | Audit data and define accurate mapping/migration |
| `yyyyMMdd` date parsing fails | Malformed strings or sentinel dates | Define null/sentinel rules and clean data |
| Money displays off by 100x | Misunderstood cents vs. major units | Define value objects and converters with exact units |
| Schema validation reports wrong column type | JDBC type or `columnDefinition` mismatches actual DB | Check driver, Dialect, converter/custom type |
| Insert fails with null ID | PK lacks a generator assumed by annotations | Use assigned IDs or a compatible generator |
| `@ManyToOne` fails to resolve customer | Wrong FK/`referencedColumnName`, non-unique target, or char padding | Verify FKs and column data types |
| Duplicate entities in context on keyless table | No truly stable identifier | Add key, or use DTOs/JDBC for keyless data |
| Trigger-assigned column invisible in object | ORM didn't reload generated value | Configure generated property or refresh appropriately |
| Editing entity fails on non-updatable view/table | Mapped to read-only view or lacking privileges | Use `@Immutable`/DTOs or write to the underlying table |
| Dual-mapped column loses changes | Duplicate writable mappings or converter incompatibility | Keep one clear write path, migrations, and version contracts |
| Entity loads fine, yet cache returns stale data | External writer updated DB outside Hibernate | Sync caches/contexts or disable caching for that data |

### When Facing Mapping Errors, Read from the Inside Out

~~~mermaid
flowchart TD
    A["Error loading/writing legacy entity"] --> B{"SQL table/column names right?"}
    B -- "No" --> C["Fix @Table/@Column/@JoinColumn and quoting"]
    B -- "Yes" --> D{"JDBC types and bound values right?"}
    D -- "No" --> E["Fix converter, type, units, or timezone"]
    D -- "Yes" --> F{"Keys/relationships have valid constraints?"}
    F -- "No" --> G["Check @Id, @EmbeddedId, FK, and unique"]
    F -- "Yes" --> H{"Write rights, triggers, cache, tx right?"}
    H -- "No" --> I["Fix lifecycle mapping and data access"]
    H -- "Yes" --> J["Inspect actual legacy rows and exact SQL"]
~~~

This flowchart isolates root causes layer by layer: **identifiers → type conversion → identity/relationships → lifecycle/transactions**. It avoids random annotation edits before pinpointing where the mismatch lives.

## 30. Practice Exercises

### Exercise 1 — Table Name with Spaces and Uppercase Letters

SQL query:

~~~sql
SELECT "Display Name"
FROM "Legacy"."Customer Registry";
~~~

Write the annotations on entity `CustomerRecord` and field `displayName`.

**Answer:**

~~~java
@Entity
@Table(name = "\"Customer Registry\"", schema = "\"Legacy\"")
public class CustomerRecord {
    @Id
    @Column(name = "\"Cust No\"")
    private String customerNumber;

    @Column(name = "\"Display Name\"")
    private String displayName;

    protected CustomerRecord() {}
}
~~~

### Exercise 2 — `Y/N` Status Flag

A legacy table has column `"Active Flag" CHAR(1)` storing `Y` for true and `N` for false. The application wants `Boolean`. Which mapping should you choose?

**Answer:** use an `AttributeConverter<Boolean,String>` converting `true↔"Y"`, `false↔"N"`, and handling `null` per business rules. Do not assume Hibernate treats every `CHAR(1)` as a standard SQL boolean automatically. If using Hibernate-specific built-in boolean mappings, verify support and legacy values.

### Exercise 3 — Table with Composite Key

`"Order Item"` has PK `("Order No","Line No")` and FK `"Order No"` pointing to `"Order Archive"`. What should be used?

**Answer:** `@EmbeddedId` or `@IdClass`; if mapping the relationship to the order where the FK is also part of the ID, use `@MapsId("orderNumber")`. Keep keys stable once the entity is persistent.

### Exercise 4 — Keyless Log Table

`"Import Log"` can contain two completely identical rows. Can you arbitrarily put `@Id` on a field like `"Message"` so Hibernate manages it?

**Answer:** Not reliably. `Message` is not unique, so multiple rows share the same entity ID, breaking the identity map. If a stable key cannot be added, use projections, native SQL, or JDBC for read reporting.

### Exercise 5 — Renaming in Java While Preserving Data

The DB stores `"Planned Date" CHAR(8)` as `yyyyMMdd`. The application wants `LocalDate` without permission to alter the schema yet. How do you implement this?

**Answer:** put `@Column(name = "\"Planned Date\"")` and `@Convert(converter = LegacyDateConverter.class)` with `AttributeConverter<LocalDate,String>`, explicitly handling `null`/sentinels and format.

### Exercise 6 — Summary View

A view produces monthly rows without a stable unique key. Should you map an entity with `@Id` on the month?

**Answer:** Only if every month value uniquely identifies one row across the entire view and data conditions. If the view has multiple rows per month by customer or region, `month` is insufficient. Usually use DTO projections or design an actually suitable composite key.

### Exercise 7 — Database-Generated Column

The schema has default `CURRENT_TIMESTAMP` on `"Created At"`, yet Java sends `NULL` on insert. Why might the default fail to run?

**Answer:** Defaults normally apply only when the column is omitted from `INSERT` or when SQL passes `DEFAULT`. Configure the DB-managed field appropriately, or supply the timestamp from Java per the application contract.

### Exercise 8 — Data Modified by a Legacy System

Hibernate reads order 10001, then a SQL batch updates `"Status Flag"` in the database. Does the managed object update immediately?

**Answer:** No. The persistence context may hold the old snapshot. Implement appropriate refresh/reload and cache-invalidation strategies; transactions and converter annotations do not track SQL from external systems.

## 31. Choosing Mechanisms by Legacy Characteristic

| Legacy Schema Characteristic | First Mechanism to Consider |
| --- | --- |
| Special table/column names or differing Java names | `@Table`, `@Column`, quoted identifiers |
| Different schema/catalog | `@Table(schema=..., catalog=...)`, matching permissions |
| Naming strategy alters names | Physical naming strategy and explicit quoting |
| `CHAR(1)`/`SMALLINT` status codes | `AttributeConverter` or supported type mapping |
| Dates stored as strings/epochs | Converter with explicit format, units, null, and sentinel rules |
| Driver/dialect-specific column type | Version-appropriate Hibernate JDBC type/custom mapping |
| Unusual FK name or pointing to non-PK unique column | `@JoinColumn(referencedColumnName=...)`, verify uniqueness |
| Composite key | `@EmbeddedId`, `@IdClass`, `@MapsId` when needed |
| One entity across two tables sharing PK | `@SecondaryTable` |
| Join table carrying business attributes | Intermediate entity with `@ManyToOne` |
| View with stable identifier | Read-only entity (Hibernate `@Immutable`) |
| View or table lacking a stable ID | Native query/JDBC/DTO projection |
| Computed column, read expression | `@Formula` or database view |
| Column transformed on read/write | `@ColumnTransformer` or suitable converter |
| Legacy soft delete | Flag mapping + query predicates, or version/schema-compatible Hibernate feature |
| Default/trigger-populated value | Generated-value mapping, column writability flags, refresh when needed |
| Data modified by non-Hibernate writers | Transaction and cache-invalidation strategy |

**There is no single annotation that "fixes every legacy schema."** Classify each issue as identifier naming, data typing, identity, relationships, multi-table layout, or read/write lifecycle, and choose the matching mechanism.

## 32. Summary Principles

An existing schema always carries an **actual data contract**, including conventions not fully captured in DDL. Hibernate can map structures with awkward names or legacy types, provided it is guided explicitly:

1. **Keep SQL names exact:** use `@Table`, `@Column`, `@JoinColumn`, and dialect-appropriate quoted identifiers; control naming strategies.
2. **Preserve semantic values:** use converters or JDBC type mappings for legacy codes, monetary units, date formats, and special SQL types.
3. **Never compromise identity:** identify real PKs, composite keys, and FKs; tables without stable IDs should generally not be forced into managed entities.
4. **Pick the right structural mapping:** `@SecondaryTable` for columns of the same entity in an extra table, associations/intermediate entities for independent lifecycles, DTOs for keyless reporting results.
5. **Respect the live database:** avoid auto-DDL altering production schemas; account for triggers, defaults, transactions, caches, and non-Hibernate writers.
6. **Evolve contracts via migrations:** when renaming, retyping, or reformatting, deploy incrementally so legacy data and concurrent app versions remain handled properly.

With these principles in mind, you can build a **clean, strongly typed Java domain model** atop a legacy database while preserving data, relational keys, and transactional integrity. That is the practical value of advanced mapping in JPA/Hibernate: adapting the persistence layer to existing structures while paving the way for controlled schema improvements.
