# Distinguishing Column `nullable` from Value-Check Constraints

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge Area:** Data Validation

When mapping a Java entity to a relational database, we frequently see the annotation:

~~~java
@Column(nullable = false)
private BigDecimal price;
~~~

Beginners easily misread this as: "The `price` field is already validated." That understanding is **incomplete**. The attribute `nullable = false` expresses **disallowing SQL `NULL`** in the corresponding column, particularly when the JPA provider generates schema DDL. It **does not express** rules such as a nonnegative price, a string not consisting solely of whitespace, a quantity not exceeding inventory, an end date after a start date, or a discount not exceeding the list price.

Example:

~~~text
price = NULL     → Violates NOT NULL if the schema has NOT NULL
price = -100     → Does NOT violate NOT NULL
price = 0        → Valid for NOT NULL; may violate other business rules
price = 100      → Valid if all relevant conditions hold
~~~

To **validate values**, applications can use Jakarta Bean Validation constraints such as `@NotNull`, `@NotBlank`, `@PositiveOrZero`, `@DecimalMin`, and `@Size`; to enforce constraints in the database even when SQL comes from other tools, you need `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, or appropriate schema constraints.

This lesson clearly distinguishes four layers:

1. **JPA mapping**: How an entity field maps to a column and DDL metadata such as `@Column(nullable = false)`.
2. **Jakarta Bean Validation**: Validating objects and returning structured violation details suited for Java/APIs.
3. **Database constraints**: `NOT NULL`, `CHECK`, and constraints enforced by the database regardless of whether the writer is JPA, JDBC, or external SQL.
4. **Business rules and transactions**: Conditions referencing multiple records, access permissions, time, or concurrency that cannot be expressed by `nullable` alone.

**Goal:** Read any field or SQL statement and identify whether it merely forbids `NULL` or actually restricts the **value domain**, as well as when and in which layer errors are detected.

## 1. Start with the Question: How Does `NULL` Differ from an Invalid Value?

A column in the `Product` table can receive many kinds of inputs:

| Value | `NULL`? | Can It Violate Business Requirements? |
|---|---|---|
| `NULL` | Yes | Yes, when the field is required |
| Empty string: `""` | No | Yes, for a product name that requires characters |
| Whitespace-only string: `"   "` | No | Yes, when blank names are disallowed |
| Number `-10` | No | Yes, for nonnegative stock/price |
| Number `0` | No | Yes, if price must be strictly positive |
| Number `999999999` | No | Yes, if exceeding business limits |
| End date before start date | Not necessarily | Yes, for valid date ranges |
| Email `"abc"` | No | Yes, if email syntax is required |
| Nonexistent referenced ID | No | Yes, per `FOREIGN KEY` |
| Duplicate SKU across rows | No | Yes, per `UNIQUE` |

**Forbidding `NULL` is only a small part of data validation.** Other conditions require other constraints.

### 1.1. SQL `NULL` Is Not Always Identical to `null` in a DTO

In Java:

~~~java
String name = null;
~~~

represents a reference pointing to no object. In SQL:

~~~sql
INSERT INTO products (name) VALUES (NULL);
~~~

is a SQL `NULL` value. When JPA writes a Java `null` into a nullable column, it maps to SQL `NULL`; yet other cases exist:
- JSON omits the field entirely;
- JSON sends the field with `null`;
- The Java field has a default value;
- The database column has a `DEFAULT`;
- The column is omitted from `INSERT`;
- `@Column(insertable = false)` prevents JPA from writing the column.

Do not assume **an omitted JSON field**, **Java `null`**, **SQL `NULL`**, and **database `DEFAULT`** always mean the same thing.

### 1.2. `NULL` and the Value `0`

An `Integer` can hold `null`:

~~~java
private Integer stockQuantity;
~~~

An `int` has no Java `null` and defaults to `0`:

~~~java
private int stockQuantity;
~~~

Thus `@Column(nullable = false)` on an `int` aligns with a `NOT NULL` schema, yet **does not prove `0` is an acceptable business value**. Furthermore, if a request omits `stockQuantity`, Java `int` silently holds `0` without detecting the missing field. DTOs using `Integer` + `@NotNull` expose missing required fields more clearly.

### 1.3. Non-`NULL` Yet Meaningless

~~~java
@Column(nullable = false)
private String sku;
~~~

Even when the DB forbids `NULL`, it can still accept:

~~~text
sku = ""
sku = "     "
sku = "!!!"
sku = "A" repeated very long (without a length limit)
~~~

You also need **string checks**, **length bounds**, and possibly DB `CHECK` or `UNIQUE` constraints.

## 2. What Does `@Column(nullable = false)` Actually Do?

This annotation belongs to Jakarta Persistence:

~~~java
import jakarta.persistence.Column;

@Column(nullable = false)
private String name;
~~~

The `nullable` attribute of `@Column` defaults to `true` when omitted.

### 2.1. Primary Role: Column Metadata and DDL Generation

When the provider generates schemas, metadata:

~~~java
@Column(name = "product_name", nullable = false)
private String name;
~~~

can be translated into DDL such as:

~~~sql
product_name VARCHAR(255) NOT NULL
~~~

That is the main purpose of `nullable = false`: describing column nullability for ORM mapping and schema generation.

### 2.2. Annotations Do Not Automatically Alter an Existing Production Schema

Suppose the `products` table currently has:

~~~sql
product_name VARCHAR(255) NULL
~~~

After a developer adds:

~~~java
@Column(nullable = false)
private String name;
~~~

and the application runs with **automatic schema updates disabled**, the production column still permits `NULL`.

**A Java annotation is not an applied migration.** For the database to reject `NULL`, the physical schema must actually have `NOT NULL`. Use a migration tool like Flyway/Liquibase or controlled DDL processes.

### 2.3. Does Provider-Level Nullability Checking Exist?

Some JPA providers may detect null fields before issuing SQL depending on configuration and mapping, yet **never treat `@Column(nullable = false)` as a portable substitute for Jakarta Bean Validation**.

Distinguish:

- **Mapping metadata:** `nullable = false`.
- **Object validation:** `@NotNull` and Bean Validation constraints.
- **Database enforcement:** physical schema already has `NOT NULL`.

Do not claim that adding `@Column(nullable = false)` causes **every setter call with `null` to immediately throw a Java validation exception**. Regular setters merely assign fields:

~~~java
product.setName(null); // If a setter exists, it does not auto-run JPA validation.
~~~

The error may surface only at flush/commit, or not be blocked by the DB if the physical schema remains nullable.

### 2.4. DDL Generation May Be Disabled

In Spring Boot or Jakarta Persistence setups, schemas are commonly managed by migrations rather than Hibernate auto-DDL. That is standard production practice.

When auto-DDL is off, `@Column(nullable = false)` **remains model metadata**, while DB enforcement depends on deployed DDL.

### 2.5. Other `@Column` Attributes

~~~java
@Column(
    name = "unit_price",
    nullable = false,
    precision = 12,
    scale = 2,
    insertable = true,
    updatable = true
)
private BigDecimal price;
~~~

These attributes serve distinct purposes:

| Attribute | Primary Purpose | What It Does Not Guarantee |
|---|---|---|
| `name` | Column name | Does not validate content |
| `nullable` | Nullability in mapping/DDL | Does not forbid `-10` or blank strings |
| `length` | Character column length in DDL generation | Does not replace `@Size` validation |
| `precision` | Decimal precision in DDL generation | Does not check business rules |
| `scale` | Stored fractional digits | Not a monetary rounding policy |
| `unique` | Hint to create a uniqueness constraint during DDL generation | Does not replace migrations or catch errors in setters |
| `insertable` | Whether JPA includes the column in `INSERT` | Does not affect external SQL writers |
| `updatable` | Whether JPA includes the column in `UPDATE` | Does not block native SQL/trigger updates |

A column with `nullable = false, precision = 12, scale = 2` still accepts negative numbers unless the schema has a `CHECK` constraint and the application validates values.

### 2.6. `@Column(nullable = false)` Is Not `@NotNull`

Both look similar in expressing "must have a value," yet differ in scope:

~~~java
@Column(nullable = false)
private String name;
~~~

and:

~~~java
@NotNull
private String name;
~~~

`@Column` belongs to JPA/database mapping metadata. `@NotNull` belongs to Jakarta Bean Validation and inspects object state when validation runs. They complement each other.

## 3. `NOT NULL` in the Database

SQL constraint:

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL
);
~~~

requires the `name` column never to store SQL `NULL`.

### 3.1. `NOT NULL` Protects Every Write Path Reaching the Database

Once the database enforces `NOT NULL`, it blocks:

~~~sql
INSERT INTO products (id, name)
VALUES (1, NULL);
~~~

and:

~~~sql
UPDATE products
SET name = NULL
WHERE id = 1;
~~~

whether the SQL comes from:
- a JPA provider;
- JDBC;
- a query tool;
- an ETL job;
- a migration;
- another service;
- a stored procedure (aside from any special DB-permitted behaviors).

That is why **DB constraints form the final line of defense for persistent data**.

### 3.2. `NOT NULL` Does Not Forbid Empty or Negative Values

~~~sql
INSERT INTO products (id, name)
VALUES (2, '');
~~~

typically passes `NOT NULL` because an empty string is not `NULL`. **Important exception:** some databases such as Oracle treat empty strings in `VARCHAR2` specially, so never claim identical behavior across every RDBMS.

Similarly:

~~~sql
INSERT INTO products (id, name)
VALUES (3, '   ');
~~~

is non-`NULL` in many databases. To forbid whitespace-only strings, add dedicated validation or checks.

### 3.3. `NOT NULL` May Be Reported at Flush or Commit

In JPA:

~~~java
Product p = new Product();
p.setName(null);
em.persist(p);
~~~

`persist` does not necessarily issue `INSERT` right away. Depending on ID generation and flush timing, SQL may run early or only at flush/commit. The database reports a `NOT NULL` violation when the DML statement executes, not necessarily when the Java setter runs.

### 3.4. `DEFAULT` Does Not Automatically Permit `NULL`

A column:

~~~sql
quantity INTEGER NOT NULL DEFAULT 0
~~~

defaults to `0` when an `INSERT` omits the column per DB semantics. However:

~~~sql
INSERT INTO inventory(quantity) VALUES (NULL);
~~~

still violates `NOT NULL`: an explicit `NULL` differs from an omitted column. If JPA always sends the column with `null`, the DB default may not be applied.

Using a database default requires designing mapping/INSERT behavior accordingly, not merely adding `@Column(nullable = false)`.

## 4. Value-Check Constraints: `CHECK`

**`CHECK`** is a database constraint expressing a boolean condition over row data.

Example:

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price NUMERIC(12, 2) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT ck_products_price_nonnegative
        CHECK (price >= 0),
    CONSTRAINT ck_products_quantity_nonnegative
        CHECK (quantity >= 0)
);
~~~

Now the database enforces **two distinct groups of rules**:
- **`NOT NULL`:** price and quantity cannot be `NULL`;
- **`CHECK`:** price and quantity cannot be negative.

### 4.1. Concrete Comparison

| Input `price` | `NOT NULL` | `CHECK(price >= 0)` | Result When Both Exist |
|---:|---|---|---|
| `NULL` | Fails | `UNKNOWN` | Rejected by `NOT NULL` |
| `-10.00` | Passes | `FALSE` | Rejected by `CHECK` |
| `0.00` | Passes | `TRUE` | Accepted by both constraints |
| `99.99` | Passes | `TRUE` | Accepted |
| `999999999999.99` | Passes | `TRUE` for nonnegativity | May exceed column precision |

**Neither constraint completely replaces the other.**

### 4.2. SQL `CHECK` Uses Three-Valued Logic

A very easy trap:

~~~sql
CHECK (price >= 0)
~~~

**does not necessarily reject `NULL`**. Comparing SQL `NULL` with `0` evaluates to **`UNKNOWN`**. Under standard SQL `CHECK` semantics, `CHECK` rejects only `FALSE`; `TRUE` and `UNKNOWN` pass.

Consequently:

~~~sql
price NUMERIC(12, 2)
    CHECK (price >= 0)
~~~

may still allow SQL `NULL`. To require a nonnegative price to be present:

~~~sql
price NUMERIC(12, 2) NOT NULL
    CHECK (price >= 0)
~~~

This is the core distinction of this lesson: **`NOT NULL` checks presence, `CHECK` checks value conditions; both are often needed**.

### 4.3. `CHECK` Can Constrain Relationships Across Multiple Columns

For example, sale price must not exceed list price:

~~~sql
CREATE TABLE product_prices (
    id BIGINT PRIMARY KEY,
    list_price NUMERIC(12, 2) NOT NULL,
    sale_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT ck_prices_nonnegative
        CHECK (list_price >= 0 AND sale_price >= 0),
    CONSTRAINT ck_sale_not_greater_than_list
        CHECK (sale_price <= list_price)
);
~~~

`@Column(nullable = false)` on both fields only forbids `NULL`; it **cannot express `sale_price <= list_price`**.

### 4.4. `CHECK` Cannot Replace All Business Validation

Some rules require:
- Querying inventory in another table;
- Checking user permissions;
- Comparing against another transaction's state;
- Calling an external service;
- Rules involving current wall-clock time;
- Aggregating across multiple rows.

`CHECK` fits row/column conditions supported by the RDBMS, not arbitrary Java business logic or cross-row transaction protocols.

### 4.5. Constraint Names Aid Debugging

~~~sql
CONSTRAINT ck_products_price_nonnegative
    CHECK (price >= 0)
~~~

Clear naming helps:
- Identify which constraint failed from DB exceptions;
- Write migrations altering rules;
- Map errors cleanly in error handling;
- Avoid depending on raw vendor error text.

Never build an API that returns raw SQL exception messages containing SQL or parameters to clients; classify the error and map it to a safe business message.

## 5. Jakarta Bean Validation: Validating Java Objects

Jakarta Bean Validation provides constraints describing **valid values** for Java properties, parameters, and return values. With a compatible Bean Validation provider, annotations can be checked by:
- Explicit `Validator.validate(...)` calls;
- The web layer validating request DTOs;
- JPA lifecycle validation, when integration and validation mode are enabled;
- Service method validation, when supported by framework configuration.

Example:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;

@NotBlank
private String name;

@NotNull
@PositiveOrZero
private BigDecimal price;
~~~

The three constraints **`@NotBlank`**, **`@NotNull`**, and **`@PositiveOrZero`** verify **different things**.

### 5.1. `@NotNull`

~~~java
@NotNull
private BigDecimal price;
~~~

Checks that the reference **is not null**. With `value = BigDecimal("-100")`, `@NotNull` still **passes**.

### 5.2. `@NotBlank`

~~~java
@NotBlank
private String name;
~~~

Applies to `CharSequence`, checking that it is non-null and not whitespace-only after trimming. Ideal for required names with meaningful text.

Comparison:

| `name` | `@NotNull` | `@NotBlank` |
|---|---|---|
| `null` | Violated | Violated |
| `""` | Valid | Violated |
| `"   "` | Valid | Violated |
| `"ABC"` | Valid | Valid |

With `@NotBlank`, `"ABC"` passes presence/non-blankness, **not necessarily pattern, length, or uniqueness rules**.

### 5.3. `@NotEmpty`

~~~java
@NotEmpty
private String tags;
~~~

For `String`, `@NotEmpty` requires non-null and length > 0, yet **does not reject whitespace-only strings**. It also applies to collections, maps, and arrays supported by the spec.

For a product name needing visible characters, **`@NotBlank`** fits better than `@NotEmpty`.

### 5.4. `@Positive` and `@PositiveOrZero`

~~~java
@Positive
private BigDecimal salePrice;
~~~

requires the number to be **strictly greater than 0**.

~~~java
@PositiveOrZero
private BigDecimal stockValue;
~~~

requires the number to be **greater than or equal to 0**.

Note that numeric Bean Validation constraints like `@PositiveOrZero` **do not treat `null` as invalid**. To make the value mandatory, combine with **`@NotNull`**:

~~~java
@NotNull
@PositiveOrZero
private BigDecimal price;
~~~

### 5.5. `@Min`, `@Max`, and Decimal Constraints

~~~java
@NotNull
@Min(0)
@Max(1000)
private Integer quantity;
~~~

Expresses a quantity range from 0 to 1000.

For `BigDecimal`:

~~~java
@NotNull
@DecimalMin(value = "0.00", inclusive = true)
@DecimalMax(value = "999999.99", inclusive = true)
private BigDecimal price;
~~~

Decimal constraints accept explicit decimal strings, avoiding floating-point literal inaccuracy.

**Do not assume `@Min(0)` on floating-point types gives exact monetary precision.** For currency, use `BigDecimal` with explicit units, precision, scale, and rounding policies.

### 5.6. `@Size` and `@Column(length)`

~~~java
@NotBlank
@Size(max = 200)
@Column(nullable = false, length = 200)
private String name;
~~~

- **`@Size(max = 200)`:** validates Java value length when validation runs;
- **`@Column(length = 200)`:** column length metadata for DDL generation;
- **`VARCHAR(200)`:** physical limit enforced by the database column.

These layers can differ in **Unicode character counting**, database collation, and driver encoding. Never assume `@Size(max = 200)` has identical byte/code-point semantics to every database's `VARCHAR(200)`.

### 5.7. `@Digits` and Database `NUMERIC` Precision/Scale

~~~java
@NotNull
@PositiveOrZero
@Digits(integer = 10, fraction = 2)
@Column(
    nullable = false,
    precision = 12,
    scale = 2
)
private BigDecimal price;
~~~

**`@Digits`** checks allowed integer/fractional digit counts in Java when validation runs. **`NUMERIC(12,2)`** limits how the DB stores values, which may trigger rounding, overflow, or constraint errors depending on the DB.

For example, `"100.999"` is rejected by `@Digits(fraction = 2)` when validation runs; if validation is bypassed and raw SQL is sent, the database may silently round or error depending on dialect. Define an explicit `BigDecimal` normalization policy rather than relying on implicit DB rounding.

### 5.8. `@Pattern`, `@Email`, and Syntactically Valid Values

~~~java
@NotBlank
@Pattern(regexp = "[A-Z0-9-]{3,64}")
@Column(nullable = false, length = 64)
private String sku;
~~~

`@Pattern` defines code shape. It **does not ensure the SKU is unique across rows**. Uniqueness requires a database constraint or concurrency-safe protocol, not Bean Validation alone.

Similarly, `@Email` checks basic email syntax; it does not prove the mailbox exists, is owned by the user, or is authorized.

### 5.9. Bean Validation Does Not Automatically Write `CHECK` Constraints into Every Database

Do not assume:

~~~java
@PositiveOrZero
private BigDecimal price;
~~~

means the production schema automatically contains:

~~~sql
CHECK (price >= 0)
~~~

Some providers may incorporate constraint metadata into schema generation in certain setups, yet **there is no portable guarantee that every Bean Validation annotation translates into a database `CHECK`**.

When the database must protect data from external SQL, manage constraints in **explicit migrations and DDL**.

## 6. Core Comparison Table: `@Column`, Bean Validation, and Database

| Mechanism | Example | Checks `NULL`? | Checks Value Domain? | Protects Non-JPA SQL Writers? |
|---|---|---|---|---|
| `@Column(nullable=false)` | JPA metadata | Describes non-null/DDL | No | Only if DB schema already has constraint |
| `@NotNull` | Java constraint | Yes, when validation runs | Non-null only | No |
| `@NotBlank` | Java String constraint | Yes, when validation runs | Forbids empty/whitespace | No |
| `@PositiveOrZero` | Java numeric constraint | Does not forbid null | Forbids negative numbers | No |
| `@Size(max=200)` | Java constraint | Does not forbid null | Limits length | No |
| SQL `NOT NULL` | `name TEXT NOT NULL` | Yes | Does not forbid negatives/whitespace | **Yes** |
| SQL `CHECK` | `CHECK(price >= 0)` | **Not necessarily** | Yes | **Yes** |
| SQL `UNIQUE` | `UNIQUE(sku)` | Does not replace `NOT NULL` | Prevents duplicates per DB semantics | **Yes** |
| SQL `FOREIGN KEY` | `customer_id REFERENCES customers` | Does not replace `NOT NULL` | Must reference valid key if non-null | **Yes** |
| Domain method | `product.changePrice(...)` | Implementation-dependent | Any programmed business rule | No, if SQL bypasses app |
| API validation | `@Valid` request DTO | Depends on constraints | Early input check | No |

The crucial distinction is **where errors are caught and scope of protection**. A `Product` with `@NotNull` and `@PositiveOrZero` in Java can still receive a negative price from external SQL if the DB lacks `CHECK`; conversely, `NOT NULL`/`CHECK` in the DB still protects data even if application validation is forgotten.

### 6.1. Coordinating Multiple Layers Is Not Wasteful Duplication

When the same rule appears in Java and SQL:

~~~java
@NotNull
@PositiveOrZero
@Column(nullable = false, precision = 12, scale = 2)
private BigDecimal price;
~~~

and:

~~~sql
price NUMERIC(12,2) NOT NULL
    CHECK (price >= 0)
~~~

each plays a different role:
- Java: returns clear errors early to users/clients when validation runs;
- Domain: preserves invariants through entity methods;
- Database: final safeguard across all SQL writers.

This is **defense in depth**, not redundant duplication. Still, keep **both layers consistent** whenever business rules evolve.

### 6.2. What If Two Layers Disagree?

Example:
- `@PositiveOrZero` permits `0`;
- `CHECK(price > 0)` forbids `0`.

A request with price `0` passes Bean Validation yet fails at flush/commit. That is a contract contradiction. When business requirements change, update **DTO/entity validation + database migration + tests + error handling** together.

### 6.3. Do Not Use `@Column` as the Sole Input Validation

A JSON POST:

~~~json
{
  "name": "   ",
  "price": -500.00
}
~~~

contains no SQL `NULL`. Even if all entity fields have `@Column(nullable = false)`, both values violate business rules. Use `@NotBlank`/`@PositiveOrZero` or explicit business validation alongside DB `CHECK` constraints to protect all writers.

## 7. `@Basic(optional = false)` Differs from `@Column(nullable = false)`

Besides `@Column`, JPA provides **`@Basic(optional = false)`**:

~~~java
@Basic(optional = false)
private String name;
~~~

In JPA, `optional = false` expresses that a basic attribute is non-optional in the object persistence model. It can affect schema generation, nullability checks, and mapping semantics depending on provider.

Meanwhile:

~~~java
@Column(nullable = false)
private String name;
~~~

primarily describes column nullability for DDL.

### 7.1. When Combined

~~~java
@Basic(optional = false)
@Column(nullable = false)
private String name;
~~~

Expresses non-optionality in both object mapping and DB column metadata. Still, to fail early with validation errors, use `@NotNull`/`@NotBlank` as required, and keep real `NOT NULL` in the production schema.

### 7.2. Default of `@Basic(optional)`

When omitted, `optional` defaults to `true`. On Java primitive fields, `optional` behaves differently because primitives cannot be null.

Do not mechanically put both `@Basic(optional = false)` and `@Column(nullable = false)` on every field; use them intentionally with an understanding of mapping and DDL behavior.

### 7.3. To-One Relationships Also Have `optional`

Example:

~~~java
@ManyToOne(optional = false, fetch = FetchType.LAZY)
@JoinColumn(name = "category_id", nullable = false)
private Category category;
~~~

Here:
- **`@ManyToOne(optional = false)`:** relationship is non-optional in mapping;
- **`@JoinColumn(nullable = false)`:** foreign-key column must be `NOT NULL` during schema generation;
- **`FOREIGN KEY`:** when present in DB, ensures referenced IDs exist per DB constraints.

**`@Column(nullable = false)` is not the annotation for relationship join columns.** Use `@JoinColumn` when mapping FK relationships.

Even a `NOT NULL` foreign key does not replace business rules like "the category must be active."

## 8. Cases Where `@Column(nullable = false)` Is Insufficient

### 8.1. Nonnegative Price

~~~java
@Column(nullable = false)
private BigDecimal price;
~~~

does not forbid `-1`. You need:

~~~java
@NotNull
@PositiveOrZero
@Column(nullable = false)
private BigDecimal price;
~~~

and a database `CHECK` to protect against external writers:

~~~sql
CHECK (price >= 0)
~~~

### 8.2. Discount Percentage from 0 to 100

~~~java
@NotNull
@DecimalMin("0")
@DecimalMax("100")
@Column(nullable = false, precision = 5, scale = 2)
private BigDecimal discountPercent;
~~~

SQL:

~~~sql
discount_percent NUMERIC(5,2) NOT NULL
    CHECK (discount_percent BETWEEN 0 AND 100)
~~~

Do not rely only on `@Column(nullable = false, precision = 5, scale = 2)`; numeric columns still accept negative numbers or values above 100 within precision bounds without a `CHECK`.

### 8.3. Non-Whitespace-Only Strings

~~~java
@NotBlank
@Size(max = 200)
@Column(nullable = false, length = 200)
private String productName;
~~~

A PostgreSQL-style `CHECK` might use:

~~~sql
CONSTRAINT ck_product_name_nonblank
CHECK (length(btrim(product_name)) > 0)
~~~

**`btrim`** is PostgreSQL syntax; other databases have different `TRIM` functions and semantics. Verify Unicode whitespace and normalization: Java `@NotBlank` does not necessarily share the exact same whitespace set as SQL `btrim`. Define an explicit policy for consistent contracts.

### 8.4. End Date After Start Date

~~~java
@Column(nullable = false)
private LocalDate startDate;

@Column(nullable = false)
private LocalDate endDate;
~~~

forbids `NULL` when schema-enforced, yet does not prevent `endDate` preceding `startDate`.

SQL:

~~~sql
CONSTRAINT ck_valid_date_range
CHECK (end_date >= start_date)
~~~

In Java, add a class-level custom validation or domain method checking both fields. Cross-field constraints cannot rely on `@NotNull` alone.

### 8.5. Status Restricted to Allowed Set

~~~java
@Enumerated(EnumType.STRING)
@Column(nullable = false)
private ProductStatus status;
~~~

`@Enumerated` defines persistence representation of the enum. It does not prevent external SQL from storing unrecognized statuses if the DB column is an unconstrained `VARCHAR`.

SQL:

~~~sql
CHECK (status IN ('DRAFT', 'ACTIVE', 'ARCHIVED'))
~~~

Keep this constraint synchronized with schema migrations and application enum changes. When multiple service versions run concurrently, plan backward/forward-compatible migrations to avoid rejecting new values.

### 8.6. Unique SKU

~~~java
@NotBlank
@Column(nullable = false, unique = true, length = 64)
private String sku;
~~~

Uniqueness enforces **distinctness**, not mere presence. Production needs a physical `UNIQUE` constraint. A pre-check like:

~~~java
if (!repository.existsBySku(sku)) {
    repository.save(product);
}
~~~

does not guarantee uniqueness under concurrent requests; two transactions can both see "does not exist." Database `UNIQUE` is the decisive barrier.

### 8.7. Stock Quantity and Race Conditions

~~~java
@Min(0)
@Column(nullable = false)
private int stockQuantity;
~~~

checks a value at one Java point and/or schema DDL. When multiple writers decrement stock concurrently, concurrency control and DB `CHECK` are needed:

~~~sql
CHECK (stock_quantity >= 0)
~~~

When reserving inventory, use optimistic locking, pessimistic locking, or atomic conditional SQL. Value constraints and concurrency control are two distinct layers.

## 9. Complete Example: `Product` with Multiple Validation Layers

Let's build a `Product` with JPA mapping, Bean Validation, and purposeful domain methods.

### 9.1. `Product` Entity

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(
    name = "products",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_products_sku",
            columnNames = {"sku"}
        )
    }
)
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @NotBlank(message = "Product name must not be blank")
    @Size(max = 200)
    @Column(name = "name", nullable = false, length = 200)
    private String name;

    @NotBlank
    @Pattern(regexp = "[A-Z0-9-]{3,64}")
    @Column(nullable = false, length = 64)
    private String sku;

    @NotNull
    @PositiveOrZero
    @Digits(integer = 10, fraction = 2)
    @Column(
        nullable = false,
        precision = 12,
        scale = 2
    )
    private BigDecimal price;

    @NotNull
    @Min(0)
    @Column(name = "stock_quantity", nullable = false)
    private Integer stockQuantity;

    @NotNull
    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 16)
    private ProductStatus status;

    protected Product() {}

    public Product(
            String sku,
            String name,
            BigDecimal price,
            Integer stockQuantity) {
        changeSku(sku);
        changeName(name);
        changePrice(price);
        setStock(stockQuantity);
        this.status = ProductStatus.DRAFT;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getName() { return name; }
    public String getSku() { return sku; }
    public BigDecimal getPrice() { return price; }
    public Integer getStockQuantity() { return stockQuantity; }
    public ProductStatus getStatus() { return status; }

    public void changeSku(String nextSku) {
        if (nextSku == null || nextSku.isBlank()) {
            throw new IllegalArgumentException(
                "SKU must not be blank");
        }
        this.sku = nextSku;
    }

    public void changeName(String nextName) {
        if (nextName == null || nextName.isBlank()) {
            throw new IllegalArgumentException(
                "Product name must not be blank");
        }
        this.name = nextName.trim();
    }

    public void changePrice(BigDecimal nextPrice) {
        Objects.requireNonNull(nextPrice, "price");
        if (nextPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Price must not be negative");
        }
        this.price = nextPrice;
    }

    public void setStock(Integer nextStock) {
        Objects.requireNonNull(nextStock, "stockQuantity");
        if (nextStock < 0) {
            throw new IllegalArgumentException(
                "Stock must not be negative");
        }
        this.stockQuantity = nextStock;
    }

    public void activate() {
        if (price.signum() <= 0) {
            throw new IllegalStateException(
                "Only products with positive price can be sold");
        }
        this.status = ProductStatus.ACTIVE;
    }
}
~~~

Enum:

~~~java
package com.example.catalog;

public enum ProductStatus {
    DRAFT,
    ACTIVE,
    ARCHIVED
}
~~~

**These examples highlight the roles of multiple layers**, not a mandate that every entity duplicate every rule in both setters and annotations. In real projects, invariants can live in factories/domain methods while Bean Validation describes input/output boundaries.

### 9.2. Where Does Each Rule Live?

| Field / Rule | JPA Mapping | Bean Validation | Domain Method | DB Schema |
|---|---|---|---|---|
| `name` non-NULL | `@Column(nullable=false)` | `@NotBlank` includes non-null | `changeName` rejects null | `NOT NULL` |
| `name` non-blank | No | `@NotBlank` | `changeName` | Non-blank `CHECK` if needed |
| `name` max 200 | `@Column(length=200)` | `@Size(max=200)` | Can enforce | `VARCHAR(200)` |
| `sku` format | `@Column(length=64)` | `@Pattern`, `@NotBlank` | `changeSku` can check further | Pattern `CHECK` if needed |
| `sku` unique | `@UniqueConstraint` | Does not replace uniqueness | Insufficient due to race | `UNIQUE` |
| `price` non-NULL | `@Column(nullable=false)` | `@NotNull` | `requireNonNull` | `NOT NULL` |
| `price` nonnegative | No | `@PositiveOrZero` | `changePrice` | `CHECK(price >= 0)` |
| `price` precision | `precision/scale` | `@Digits` | Decimal policy | `NUMERIC(12,2)` |
| `stock` non-NULL | `@Column(nullable=false)` | `@NotNull` | `setStock` | `NOT NULL` |
| `stock` nonnegative | No | `@Min(0)` | `setStock` | `CHECK(stock_quantity>=0)` |
| `status` non-NULL | `@Column(nullable=false)` | `@NotNull` | Constructor/transition | `NOT NULL` |
| `status` only `DRAFT/ACTIVE/ARCHIVED` | `@Enumerated(EnumType.STRING)` | Enum type | Domain transitions | `CHECK IN (...)`, if needed |
| `ACTIVE` requires `price > 0` | No | Custom class-level if needed | `activate` | Cross-column `CHECK` if required for all writers |

### 9.3. Corresponding PostgreSQL DDL

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY
        PRIMARY KEY,
    version BIGINT NOT NULL,
    name VARCHAR(200) NOT NULL,
    sku VARCHAR(64) NOT NULL,
    price NUMERIC(12, 2) NOT NULL,
    stock_quantity INTEGER NOT NULL,
    status VARCHAR(16) NOT NULL,

    CONSTRAINT uk_products_sku
        UNIQUE (sku),

    CONSTRAINT ck_products_name_nonblank
        CHECK (length(btrim(name)) > 0),

    CONSTRAINT ck_products_price_nonnegative
        CHECK (price >= 0),

    CONSTRAINT ck_products_stock_nonnegative
        CHECK (stock_quantity >= 0),

    CONSTRAINT ck_products_status
        CHECK (status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')),

    CONSTRAINT ck_products_active_has_price
        CHECK (
            status <> 'ACTIVE'
            OR price > 0
        )
);
~~~

This DDL is not automatically generated in full by JPA from entity annotations. **All `CHECK` constraints must be included in migrations** or provider-specific config, and the deployed schema must be verified.

Note that adding a new enum status requires updating both the Java enum and the DB constraint under a safe rollout plan.

### 9.4. Why Use Both Domain Methods and Constraints?

- Domain methods prevent invalid state transitions in Java logic.
- Bean Validation surfaces request/entity violations via the validation mechanism.
- Database `CHECK` protects data if a writer is JDBC, ETL, or another service bypassing `Product.activate()`.
- Concurrency/versioning coordinates multiple writers changing records over time; `CHECK` does not resolve "who wins."

A solid solution does not merely "have enough annotations"; it specifies **which write paths can bypass which layers**.

## 10. When Does Bean Validation Run?

Crucially, a validation annotation **does not run automatically on every field assignment**.

### 10.1. Explicit `Validator` API

You can invoke Jakarta Bean Validation directly:

~~~java
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import jakarta.validation.ConstraintViolation;
import java.util.Set;

try (ValidatorFactory factory =
         Validation.buildDefaultValidatorFactory()) {

    Validator validator = factory.getValidator();

    Product product = ...;

    Set<ConstraintViolation<Product>> violations =
        validator.validate(product);

    for (ConstraintViolation<Product> violation : violations) {
        System.out.println(
            violation.getPropertyPath() + ": " +
            violation.getMessage()
        );
    }
}
~~~

A compatible Bean Validation implementation must be present. **The annotation API JAR alone does not guarantee a runtime provider exists on the classpath.**

### 10.2. Violations Are Returned as a Result Set

`Validator.validate(product)` normally returns:
- An empty set if valid;
- A set of `ConstraintViolation` objects if invalid.

Calling `validate` **does not automatically throw `ConstraintViolationException`** simply because violations exist. The application throws explicitly when appropriate:

~~~java
Set<ConstraintViolation<Product>> violations =
    validator.validate(product);

if (!violations.isEmpty()) {
    throw new ConstraintViolationException(
        "Invalid Product data",
        violations
    );
}
~~~

**`ConstraintViolationException`** here is **`jakarta.validation.ConstraintViolationException`**, distinct from database/provider constraint exceptions.

### 10.3. JPA Lifecycle Integration

When Jakarta Bean Validation is integrated with JPA and enabled by the validation mode, the provider checks constraints prior to lifecycle write operations like entity INSERT and UPDATE.

A persisted `Product`:

~~~java
em.persist(product);
em.flush();
~~~

can be rejected by Bean Validation before the DB executes DML. However, exact timing and active validation groups depend on configuration and lifecycle.

Never assume:
- `@NotBlank` always runs immediately in the constructor;
- `@NotNull` always runs inside a setter;
- `em.persist` always throws before flush;
- Every schema automatically gets `CHECK` constraints generated from Bean Validation;
- Request DTO validation automatically runs on arbitrary Java method calls.

### 10.4. Persistence Validation Mode

Jakarta Persistence defines validation modes in persistence-unit configuration, including:
- **`AUTO`**: integrates when a compatible provider is present per runtime rules;
- **`CALLBACK`**: requires callback validation when configured properly;
- **`NONE`**: disables automatic lifecycle validation via JPA.

Depending on the Jakarta/JPA deployment, configuration properties live under namespaces like:

~~~text
jakarta.persistence.validation.mode
~~~

plus properties for pre-persist/pre-update/pre-remove validation groups.

Thus the exact same entity with `@NotNull` may be validated during the JPA lifecycle in one application yet skip automatic validation in another if disabled or lacking a provider. Database constraints remain necessary whenever data must always stay valid.

### 10.5. Validation in Spring MVC

Request DTO:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;
import java.math.BigDecimal;

public record CreateProductRequest(
    @NotBlank String sku,
    @NotBlank String name,
    @NotNull @PositiveOrZero BigDecimal price
) {}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/products")
public class ProductController {

    private final ProductApplicationService service;

    public ProductController(
            ProductApplicationService service) {
        this.service = service;
    }

    @PostMapping
    public ProductView create(
            @Valid @RequestBody CreateProductRequest request) {
        return service.create(request);
    }
}
~~~

In Spring MVC, compatible validation integration/dependencies are needed; **`@Valid`** triggers request DTO validation in the binding pipeline. On invalid input, the app can return HTTP 400 via exception handling. This mechanism **differs** from database `NOT NULL`/`CHECK` failures thrown at commit.

### 10.6. `@Valid` Does Not Replace Database Constraints

An external tool sending SQL:

~~~sql
UPDATE products
SET price = -100
WHERE id = 42;
~~~

never touches Spring MVC, DTO validators, or `Product.changePrice`. Without a DB `CHECK`, that SQL succeeds. Therefore **putting `@Valid` on a controller does not protect all writers**.

### 10.7. Validation Groups

Different operations can require different validation rules:
- Create: SKU required;
- Update: SKU may be immutable;
- Draft: positive selling price not yet required;
- Activate: requires `price > 0`.

Jakarta Validation supports **groups** and class-level/custom constraints for these cases. Yet avoid cramming every business workflow into an intricate validation group graph; separate domain methods or command DTOs are often clearer.

### 10.8. Bean Validation Is Not Authorization

A value constraint like `@PositiveOrZero` does not verify whether the caller is allowed to sell that `Product`. Authorization, tenant isolation, and business permissions belong at the application service and query boundaries.

## 11. Order of Errors When Writing Through JPA

Consider the workflow:

~~~text
HTTP JSON
    |
    v
DTO binding
    |
    v
DTO validation (@Valid)
    |
    v
Application/domain service
    |
    v
Entity state changes
    |
    v
JPA lifecycle Bean Validation (if enabled)
    |
    v
SQL INSERT / UPDATE at flush/commit
    |
    v
Database constraints (NOT NULL, CHECK, UNIQUE, FK...)
    |
    v
Transaction COMMIT or ROLLBACK
~~~

**Not every write path goes through all steps.** JDBC, native SQL, and SQL scripts bypass DTOs, domain methods, and lifecycle Bean Validation.

### 11.1. Violation at the DTO Layer

Request:

~~~json
{
  "name": "   ",
  "sku": "ABC-01",
  "price": 100.00
}
~~~

With `@NotBlank` on the DTO, validation rejects the request before the service persists any entity. Users get feedback close to the input contract.

### 11.2. Violation at the Entity Layer

An internal service constructs a `Product` via a constructor/builder outside REST, then calls `em.persist`. If entity Bean Validation is active, `@NotBlank`/`@PositiveOrZero` can catch invalid values before SQL runs.

However, if the constructor or domain method already threw `IllegalArgumentException` earlier, that is a **domain exception**, not a Bean Validation exception.

### 11.3. Violation at the Database Layer

Even when DTO/entity validation passes, the DB can reject:
- `UNIQUE` SKU because a concurrent transaction just inserted the same SKU;
- Cross-column `CHECK` constraints;
- Missing parent `FK`;
- `NOT NULL` caused by mismatched mapping or external SQL writers;
- Precision/scale overflowing column definitions.

Thus services must handle transaction rollbacks and map errors properly; "`@Valid` passed" is no promise that `INSERT` will succeed.

### 11.4. Detection Timing Is Not Always `em.persist`

~~~java
Product product = ...;
em.persist(product);

// INSERT may not have been sent yet depending on provider/ID strategy.

em.flush(); // May trigger validation/database errors.

transaction.commit(); // May also trigger deferred/transaction errors.
~~~

`IDENTITY` generation may INSERT early to obtain an ID; `SEQUENCE` or batching may delay DML. Never wrap exception handling solely around `em.persist` when critical writes occur at flush or commit.

### 11.5. Failed Transactions Must Roll Back

After a `CHECK`, `UNIQUE`, or `NOT NULL` database exception, never assume the persistence context or transaction remains healthy. Safe practices:
- Let the error propagate to the transaction boundary;
- Roll back the unit of work properly;
- Do not continue writing in a transaction already marked failed by the DB;
- Do not emit "saved successfully" side effects before commit.

In Spring, exceptions may be translated to `DataIntegrityViolationException`; in plain JPA/providers, they may be wrapped in `PersistenceException`/`RollbackException`. Classify via cause chains and constraint metadata rather than raw message matching.

## 12. SQL `NULL` and Three-Valued Logic: Why `CHECK` Needs `NOT NULL`

SQL evaluates expressions using **TRUE, FALSE, UNKNOWN** in the presence of `NULL`.

### 12.1. `NULL` Comparisons

~~~sql
SELECT NULL >= 0;
~~~

evaluates in SQL semantics to `UNKNOWN`, not `TRUE` or `FALSE`, with display varying by DB client.

Similarly:

~~~sql
SELECT NULL = NULL;
~~~

is not `TRUE`. To test for `NULL` in `WHERE`, use:

~~~sql
WHERE price IS NULL
~~~

or:

~~~sql
WHERE price IS NOT NULL
~~~

Never rely on `price = NULL` as a portable test for `NULL`.

### 12.2. Consequence for `CHECK`

~~~sql
CHECK (price >= 0)
~~~

rejects rows only when the expression evaluates to `FALSE`. If `price` is `NULL`, `UNKNOWN` passes `CHECK`. To forbid `NULL` as well:

~~~sql
price NUMERIC(12, 2) NOT NULL
    CHECK (price >= 0)
~~~

### 12.3. Consequence for Multi-Column Constraints

~~~sql
CHECK (sale_price <= list_price)
~~~

If either `sale_price` or `list_price` is `NULL`, the expression evaluates to `UNKNOWN` and `CHECK` does not reject it. To require both:

~~~sql
list_price NUMERIC(12,2) NOT NULL,
sale_price NUMERIC(12,2) NOT NULL,
CHECK (sale_price <= list_price)
~~~

### 12.4. What If `NULL` Carries Business Meaning?

Sometimes `sale_price` is optional, with `NULL` meaning "no discount." Then `CHECK` expresses that policy:

~~~sql
sale_price NUMERIC(12,2),
CHECK (
    sale_price IS NULL
    OR (
        sale_price >= 0
        AND sale_price <= list_price
    )
)
~~~

with `list_price` `NOT NULL`. Here **`nullable = true` is completely valid**; never forbid `NULL` mechanically when the domain genuinely models "not applicable / unset."

### 12.5. Nullability Should Derive from the Domain Model

The real question is not "should every column be `nullable = false`?" but:
- In which states is the field required?
- Does `NULL` represent unknown or inapplicable?
- Is there a valid default value?
- Must external SQL writers supply this column?
- How do partial-update APIs distinguish **omitted** from **explicit `null`**?

A sound schema separates **presence requirements** from **value domains** according to business contracts rather than annotation habit.

## 13. Schema Migrations: Annotations Are Not Deployed Constraints

An application may declare:

~~~java
@Column(nullable = false)
private BigDecimal price;
~~~

while the production database still has:

~~~sql
price NUMERIC(12,2) NULL
~~~

because the schema was created years ago and Hibernate DDL generation is off. Non-JPA SQL can write `NULL` into the column; if the JPA provider does not catch it at runtime, corrupt data enters.

### 13.1. Two Explicit Sets of Changes Are Needed

When changing a field from optional to required, typically update:

1. Java domain/API contract: field required on create/update.
2. Java validation: matching `@NotNull` or `@NotBlank`.
3. JPA mapping: `nullable = false` to keep metadata aligned.
4. DB schema migration: `NOT NULL`, `CHECK`, and constraints actually applied.
5. Existing data: clean up or backfill invalid rows.
6. External writers: ensure compliance after deployment.
7. Tests/observability: verify both API and DB reject invalid values.

Changing only annotations without migrating the schema leaves the contract change incomplete.

### 13.2. Migrations Cannot Ignore Existing Data

Suppose the table already holds many products:

~~~sql
SELECT COUNT(*)
FROM products
WHERE price IS NULL
   OR price < 0;
~~~

If null or negative rows remain, adding `NOT NULL`/`CHECK` will fail—or, if added as unvalidated constraints, leaves invalid legacy debt. Decide a data remediation policy first.

Never blindly convert all `NULL` prices to `0`: **`0` can mean "free," whereas `NULL` meant "unpriced."** Backfills need business approval, auditing, and rollback plans.

### 13.3. Example PostgreSQL Migration Workflow

Suppose we need `price` non-NULL and nonnegative. A conceptual strategy:

~~~sql
-- 1) Inspect invalid data.
SELECT id, price
FROM products
WHERE price IS NULL OR price < 0;

-- 2) Backfill per business decision;
-- do not blindly set NULL to 0 if semantically wrong.

-- 3) Once data is clean, add constraints.
ALTER TABLE products
    ALTER COLUMN price SET NOT NULL;

ALTER TABLE products
    ADD CONSTRAINT ck_products_price_nonnegative
    CHECK (price >= 0);
~~~

This is **illustrative PostgreSQL DDL**, not universal syntax across RDBMSs. On large tables, adding constraints or `NOT NULL` may require table locks, scans, and multi-step migrations to minimize downtime.

### 13.4. Expand-and-Contract Across Rolling App Versions

During rolling deployments:
1. Old versions may still write `NULL` or negative prices;
2. New versions add `@NotNull`/`@PositiveOrZero`;
3. DB schema adds `NOT NULL`/`CHECK`.

Adding the constraint too early breaks old running instances. Adding Java validation too early without the DB constraint still lets external writers store bad data.

Plan carefully:
- Deploy writers compliant with the new rule;
- Backfill legacy data;
- Monitor violations;
- Deploy schema migration;
- Drop support for the old contract once all clients migrate.

The exact sequence depends on compatibility requirements, migration tools, and uptime targets.

### 13.5. Changing One Rule Often Updates Multiple Layers

Suppose the rule changes from "`price >= 0`" to "`price > 0` for `ACTIVE`, `0` allowed for `DRAFT`."

This may require updating:
- Domain transition: `activate()` checks positive price;
- Class-level validation when `status` is `ACTIVE`;
- Cross-column SQL `CHECK`;
- Operation-specific API errors;
- Tests covering `DRAFT`, `ACTIVE`, `ARCHIVED`;
- Migration handling existing rows.

Do not simply change `@PositiveOrZero` to `@Positive` on `price` if `DRAFT` still permits `0`.

### 13.6. Inspect the Actual Schema Instead of Just Entity Classes

Techniques:
- Query database catalogs / `information_schema`;
- Review migration history;
- Inspect constraint definitions;
- Use provider schema validation;
- Run invalid `INSERT`/`UPDATE` tests inside rolled-back test transactions;
- Compare DDL across environments.

Reading an annotation in source code proves nothing about what constraints are live in production.

### 13.7. Do Not Rely on DDL Auto-Update Instead of Migration Reviews

Hibernate auto-update/schema generation helps in dev/test, yet converting nullable columns to `NOT NULL` or adding `CHECK` constraints with existing data, locks, and downtime requires deliberate migrations. Production DDL should be explicit, reviewed, and scheduled.

## 14. Implementing `CHECK` via Database vs. ORM Extensions?

Jakarta Persistence has `@Column(nullable)`, but offers no simple portable standard annotation equivalent to arbitrary SQL `CHECK` expressions across all providers and dialects.

### 14.1. `CHECK` in Migrations Is the Portable Schema-Management Path

SQL `CHECK` is universal in relational databases, though functions, regexes, and validation syntax vary.

Broadly portable example:

~~~sql
CONSTRAINT ck_products_price_nonnegative
    CHECK (price >= 0)
~~~

Whereas:

~~~sql
CHECK (length(btrim(name)) > 0)
~~~

is PostgreSQL-specific and cannot be assumed portable verbatim across all DBs.

### 14.2. Provider-Specific Annotations Require Version Verification

Some ORMs like Hibernate provide extension annotations/metadata to declare SQL `CHECK`s in mappings. When using extensions:
- Check exact package/API for your version;
- Verify whether schema generation is enabled;
- Verify the dialect emits the expected `CHECK`;
- Never expect an ORM annotation to migrate an existing production table automatically;
- Still test the physical database constraint.

Do not mistake a provider extension for the **Jakarta Persistence standard**.

### 14.3. Domain Checks + Database Checks Often Belong Together

Nonnegative price example:

~~~java
public void changePrice(BigDecimal nextPrice) {
    if (nextPrice == null
            || nextPrice.signum() < 0) {
        throw new IllegalArgumentException(
            "Invalid price");
    }
    this.price = nextPrice;
}
~~~

DB:

~~~sql
CHECK (price >= 0)
~~~

The domain method catches invalid values early in Java. The DB `CHECK` catches external SQL bypassing the domain. Both must enforce the same rule.

### 14.4. Conditional `CHECK` and Nullable Columns

When `salePrice` is `NULL` if no discount applies:

~~~sql
sale_price NUMERIC(12,2) NULL,
list_price NUMERIC(12,2) NOT NULL,
CHECK (
    sale_price IS NULL
    OR sale_price BETWEEN 0 AND list_price
)
~~~

Not every column should be `nullable = false`. Optional values are **valid domain modeling**; in those cases `CHECK` expresses the rule when the value is present.

### 14.5. When Requirements Depend on Other Tables

For example, "reserved stock must not exceed total available inventory across multiple tables." Do not force cross-table logic into a `CHECK` when DBs disallow subqueries in `CHECK` or when cross-row concurrency is involved.

Consider:
- Transaction and concurrency control;
- Atomic SQL updates;
- Foreign keys;
- Triggers/stored procedures when justified;
- Domain services paired with supporting DB constraints;
- Eventual consistency in distributed setups.

**`@Column(nullable = false)`** does nothing to solve such invariants.

## 15. Diagnosing Errors: Validation Exceptions vs. Database Constraint Exceptions

An API receiving invalid product data can fail at different layers. Distinguish them so clients receive clear messages without hiding system bugs.

### 15.1. Common Error Categories

| Layer | Example Cause | Typical Java Exception / Outcome |
|---|---|---|
| DTO validation | `@NotBlank` on `name` fails in Spring MVC | Spring MVC binding/validation exception |
| Bean `Validator.validate` | `@PositiveOrZero` fails | `ConstraintViolation` collection |
| JPA lifecycle Bean Validation | Negative entity `price` at pre-persist/update | `jakarta.validation.ConstraintViolationException` when integrated |
| Domain method | `changePrice(-10)` | `IllegalArgumentException` / domain exception |
| Database `NOT NULL` | `price` SQL `NULL` | JDBC SQL exception, JPA `PersistenceException` wrapper |
| Database `CHECK` | `price` SQL `-10` | DB constraint exception, JPA/Spring wrapper |
| Database `UNIQUE` | Duplicate SKU | `DataIntegrityViolationException` or provider/SQL exception |
| Foreign key | Nonexistent `Category` ID | SQL integrity violation |
| Optimistic locking | Stale `@Version` | `OptimisticLockException` or wrapper |
| Transaction/connection | DB connection failure | Persistence/DataAccess exception |

This table is illustrative. Exact exceptions depend on JPA provider, transaction manager, driver, and exception translation layers.

### 15.2. `jakarta.validation.ConstraintViolationException`

Bean Validation error:

~~~java
catch (jakarta.validation.ConstraintViolationException ex) {
    ex.getConstraintViolations()
        .forEach(v -> {
            System.out.println(
                v.getPropertyPath() + ": " +
                v.getMessage());
        });
}
~~~

This is a Java object constraint violation. Despite the confusingly similar "ConstraintViolation" name, it differs from SQL constraint violations.

### 15.3. Database Constraint Exceptions

When the DB rejects SQL:

~~~sql
INSERT INTO products (sku, name, price, stock_quantity, status)
VALUES ('ABC-01', 'Item', -100, 0, 'DRAFT');
~~~

the database reports **`ck_products_price_nonnegative`** along with its SQLSTATE/error code. Hibernate and Spring may wrap this across several exception layers.

Never assume a database exception is `jakarta.validation.ConstraintViolationException`; it is a **database integrity violation**, not Bean Validation.

### 15.4. Spring `DataIntegrityViolationException`

In Spring applications, `NOT NULL`/`CHECK`/`UNIQUE`/`FK` violations are commonly translated into `org.springframework.dao.DataIntegrityViolationException` (or subclasses/causes).

However:
- Do not map every `DataIntegrityViolationException` to one single field error;
- Do not assume exceptions always fire inside `repository.save`;
- Do not expose raw constraint details containing SQL to clients;
- Do not rely solely on message text without SQLSTATE, constraint names, or cause classification.

### 15.5. Errors Occur at Flush or Commit

~~~java
@Transactional
public void createProduct(CreateProductRequest request) {
    Product product = ...;
    em.persist(product);

    // Method may return before SQL executes.
}
~~~

In Spring, the transaction interceptor commits after the method body finishes; DB errors surface outside a `try/catch` inside the method body. Design global exception handling at the wider application boundary.

To force checks earlier inside the method, call `em.flush()`, keeping in mind **`flush` does not commit** and errors may still arise later.

### 15.6. HTTP Status Codes for Invalid Input

Common choices:
- **400 Bad Request** for request DTO validation/binding errors;
- **422 Unprocessable Content** for business validation failures depending on API contract;
- **409 Conflict** for uniqueness or state conflicts;
- **500** for unexpected system errors.

Do not treat every database `CHECK` failure as a client error if internal code generated bad SQL. Classify by ownership, data contract, and policy.

### 15.7. Never Send Raw Database Exceptions to Users

Raw SQL errors can expose:
- Internal table and column names;
- SQL fragments or parameters;
- Sensitive data;
- Schema details;
- Stack traces.

Instead, return structured responses with stable codes and messages:

~~~json
{
  "code": "PRODUCT_PRICE_INVALID",
  "field": "price",
  "message": "Price must be greater than or equal to 0."
}
~~~

Backend logs should capture correlation IDs, exception types, and constraint names needed for debugging while redacting secrets and unnecessary personal data.

## 16. SQL Writers Outside JPA: Why Database Constraints Matter

Suppose an ETL job writes straight to `products`:

~~~sql
UPDATE products
SET price = -100
WHERE id = 42;
~~~

All of these layers are **skipped**:
- Spring `@Valid` request DTOs;
- Bean `Validator` on entities;
- `Product.changePrice()`;
- JPA lifecycle callbacks;
- JPA `@Column` mappings.

If the database has only:

~~~sql
price NUMERIC(12,2) NOT NULL
~~~

then `-100` **does not violate `NOT NULL`**. If the database also has:

~~~sql
CONSTRAINT ck_products_price_nonnegative
    CHECK (price >= 0)
~~~

the DB rejects the `UPDATE`.

### 16.1. With Batch Data Imports

An import file contains:
- `product_name = "Item"`;
- `price = -200`;
- `quantity = -5`.

If imports go through DTO/validation/domain code, errors are caught before SQL. If imports run `COPY`/`INSERT` directly, only DB constraints and import-specific validation protect table state.

Good design includes:
1. Staging and import validation;
2. Per-row error reporting;
3. Database `NOT NULL`/`CHECK`/`UNIQUE`/`FK` constraints;
4. Appropriate transaction chunking;
5. Quarantining invalid rows instead of polluting main tables;
6. Metrics/alerts on violations.

### 16.2. Does `CHECK` Keep Java Entities Updated with New Prices?

No. `CHECK` only ensures prices stored in the DB satisfy the expression. If a managed entity in a persistence context holds an old price, `CHECK` does not call `em.refresh`. Never confuse **data validity** with **data freshness**.

### 16.3. Does `CHECK` Prevent Lost Updates?

Not by itself. Two transactions can write valid values where the second overwrites the first. Optimistic `@Version`, locking, or conditional updates are required. Prices staying nonnegative does not prove updates preserved user intent.

### 16.4. `UNIQUE` and Concurrency

A Java pre-check:

~~~java
if (!productRepository.existsBySku(sku)) {
    productRepository.save(product);
}
~~~

can pass in two concurrent transactions. Both try to `INSERT` the same SKU; only a DB `UNIQUE` constraint decides that one must fail. `@Column(nullable = false)` and `@Pattern` do not solve cross-row uniqueness.

### 16.5. `FOREIGN KEY` and Optionality

A `category_id` column can be:
- **`NULL`** if the relationship is optional;
- **`NOT NULL`** if mandatory;
- **`REFERENCES categories(id)`** to guarantee referenced IDs exist.

A nullable FK still permits `NULL` per DB semantics. Requiring both a Category and a valid reference needs **`NOT NULL` + `FOREIGN KEY`**, mirroring `NOT NULL` + `CHECK` for prices.

### 16.6. Constraints Are Not an Access-Control Solution

`CHECK(price >= 0)` does not decide which user may change prices. Authorization and tenant isolation belong in appropriate application/database security layers. Having DB constraints does not mean every request is authorized.

## 17. Testing Bean Validation vs. Database Constraints

To verify Java rules, use Jakarta `Validator` with JUnit 5 independently of the database.

### 17.1. DTO for Validation Tests

~~~java
import jakarta.validation.constraints.*;
import java.math.BigDecimal;

public record ProductInput(
    @NotBlank @Size(max = 200)
    String name,

    @NotBlank
    @Pattern(regexp = "[A-Z0-9-]{3,64}")
    String sku,

    @NotNull @PositiveOrZero
    @Digits(integer = 10, fraction = 2)
    BigDecimal price,

    @NotNull @Min(0)
    Integer quantity
) {}
~~~

Tests require a `Validator` initialized from a `ValidatorFactory`, JUnit assertions, and matching imports.

### 17.2. Whitespace-Only Name

~~~java
@Test
void whitespaceNameIsInvalid() {
    ProductInput input = new ProductInput(
        "   ", "ABC-001",
        new BigDecimal("100.00"), 3
    );

    Set<ConstraintViolation<ProductInput>> violations =
        validator.validate(input);

    assertTrue(violations.stream().anyMatch(v ->
        v.getPropertyPath().toString().equals("name")
    ));
}
~~~

With `@NotNull` alone on `name`, `"   "` is non-null and passes; `@NotBlank` captures the intent accurately.

### 17.3. Negative Price Is Not `NULL`

~~~java
@Test
void negativePriceIsInvalid() {
    ProductInput input = new ProductInput(
        "Keyboard", "ABC-001",
        new BigDecimal("-1.00"), 3
    );

    assertTrue(validator.validate(input).stream()
        .anyMatch(v ->
            v.getPropertyPath().toString().equals("price")
        ));
}
~~~

With `@NotNull` alone, `price = -1` passes. With `@PositiveOrZero`, it fails.

### 17.4. `NULL` Differs from `0`

~~~java
@Test
void nullAndZeroHaveDifferentMeanings() {
    ProductInput missing = new ProductInput(
        "Item", "ABC-001", null, 3
    );
    ProductInput free = new ProductInput(
        "Item", "ABC-002", BigDecimal.ZERO, 3
    );

    assertFalse(validator.validate(missing).isEmpty());
    assertTrue(validator.validate(free).isEmpty());
}
~~~

This demonstrates that **`0` is valid for `@PositiveOrZero`**. If business rules forbid price `0`, apply a stricter constraint rather than adjusting nullability alone.

### 17.5. Decimal Precision

~~~java
@Test
void rejectsMoreThanTwoFractionDigits() {
    ProductInput input = new ProductInput(
        "Item", "ABC-001",
        new BigDecimal("10.999"), 3
    );

    assertFalse(validator.validate(input).isEmpty());
}
~~~

`@Digits(fraction = 2)` rejects three fractional digits before SQL. Database `NUMERIC(12,2)` might round or error depending on dialect and value. Never let the database decide monetary rounding policies implicitly.

### 17.6. Where Does `ConstraintViolationException` Come From?

`Validator.validate` returns a **violation set** and does not throw automatically. The application throws when needed:

~~~java
Set<ConstraintViolation<ProductInput>> violations =
    validator.validate(input);

if (!violations.isEmpty()) {
    throw new jakarta.validation.ConstraintViolationException(
        "Invalid data", violations
    );
}
~~~

Distinguish this exception from SQL constraint errors thrown by the database on `INSERT`/`UPDATE`.

## 18. Integration Tests: Proving DB `NOT NULL` and `CHECK`

These tests verify the **actual schema**, rather than merely reading Java annotations.

### 18.1. PostgreSQL Test Schema

~~~sql
CREATE TABLE constraint_demo (
    id BIGINT PRIMARY KEY,
    price NUMERIC(12,2) NOT NULL,
    CONSTRAINT ck_demo_price_nonnegative
        CHECK (price >= 0)
);
~~~

Use a real database / Testcontainers with a JDBC `DataSource`. Never assume H2 behaves identically to PostgreSQL, MySQL, or Oracle.

### 18.2. Testing That SQL `NULL` Is Rejected

~~~java
@Test
void databaseRejectsNull() throws Exception {
    try (Connection c = dataSource.getConnection()) {
        c.setAutoCommit(false);

        try (PreparedStatement ps = c.prepareStatement(
                "INSERT INTO constraint_demo(id, price) VALUES (?, ?)"
        )) {
            ps.setLong(1, 901L);
            ps.setNull(2, Types.NUMERIC);

            assertThrows(
                SQLException.class,
                ps::executeUpdate
            );
        } finally {
            c.rollback();
        }
    }
}
~~~

Requires `java.sql.Connection`, `PreparedStatement`, `Types`, `SQLException`, and JUnit 5 `assertThrows`. DB `NOT NULL` rejects `NULL` without any JPA lifecycle validation.

### 18.3. Testing That Negative Prices Are Rejected by `CHECK`

~~~java
@Test
void databaseRejectsNegative() throws Exception {
    try (Connection c = dataSource.getConnection()) {
        c.setAutoCommit(false);

        try (PreparedStatement ps = c.prepareStatement(
                "INSERT INTO constraint_demo(id, price) VALUES (?, ?)"
        )) {
            ps.setLong(1, 902L);
            ps.setBigDecimal(
                2, new BigDecimal("-100.00")
            );

            assertThrows(
                SQLException.class,
                ps::executeUpdate
            );
        } finally {
            c.rollback();
        }
    }
}
~~~

If the table had only `NOT NULL` and lacked `CHECK`, `-100` would not be `NULL`; thus `NOT NULL` tests **cannot substitute** for `CHECK` tests.

### 18.4. Testing That `0` Is Permitted Under Nonnegative Rules

~~~java
@Test
void zeroIsAllowedByNonnegativeCheck() throws Exception {
    try (Connection c = dataSource.getConnection()) {
        c.setAutoCommit(false);

        try (PreparedStatement ps = c.prepareStatement(
                "INSERT INTO constraint_demo(id, price) VALUES (?, ?)"
        )) {
            ps.setLong(1, 903L);
            ps.setBigDecimal(2, BigDecimal.ZERO);
            assertEquals(1, ps.executeUpdate());
        } finally {
            c.rollback();
        }
    }
}
~~~

If the rule changes from nonnegative to strictly positive, update `CHECK` from `>= 0` to `> 0` and update this test accordingly.

### 18.5. Testing `CHECK` Without `NOT NULL`

~~~sql
CREATE TABLE check_only (
    id BIGINT PRIMARY KEY,
    price NUMERIC(12,2),
    CONSTRAINT ck_check_only
        CHECK (price >= 0)
);

INSERT INTO check_only(id, price)
VALUES (1, NULL);
~~~

Under standard SQL `CHECK` semantics, this `INSERT` succeeds because `CHECK(UNKNOWN)` is not `CHECK(FALSE)`. **`CHECK` alone does not require a column to be non-null.**

### 18.6. Testing Two-Column Constraints

~~~sql
CREATE TABLE price_pairs (
    id BIGINT PRIMARY KEY,
    list_price NUMERIC(12,2) NOT NULL,
    sale_price NUMERIC(12,2) NOT NULL,
    CONSTRAINT ck_sale_not_above_list
        CHECK (sale_price <= list_price)
);

-- Both are non-NULL yet violate the rule:
INSERT INTO price_pairs(id, list_price, sale_price)
VALUES (1, 100.00, 120.00);
~~~

`NOT NULL` cannot detect invalid relationships between two columns; cross-column `CHECK` rejects it.

### 18.7. PostgreSQL Transactions After an Error

When a statement violates a constraint, PostgreSQL puts the transaction in an aborted state until rollback (unless savepoints are properly used). These tests always roll back in `finally` so connections do not return to the pool in an aborted state.

### 18.8. Testing the JPA Lifecycle

Test entity:

~~~java
@Entity
@Table(name = "validation_demo")
public class ValidationDemo {

    @Id
    private Long id;

    @NotNull
    @PositiveOrZero
    @Column(nullable = false)
    private BigDecimal value;

    protected ValidationDemo() {}

    public ValidationDemo(Long id, BigDecimal value) {
        this.id = id;
        this.value = value;
    }
}
~~~

With Bean Validation integration active, `em.persist`/`flush` with `value = -10` can be rejected prior to `INSERT`. Yet if the DB also has `CHECK`, inspect the exception/cause/SQL to verify which layer caught it. Asserting merely "an error occurred" does not prove Bean Validation ran.

### 18.9. Testing Errors at Flush or Commit

~~~java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();
    em.persist(
        new ValidationDemo(
            901L, new BigDecimal("-10.00")
        )
    );

    em.flush();  // May trigger validation or DB failure.
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

Do not catch only around `em.persist`; SQL may be deferred until flush or commit.

### 18.10. Testing Schema Drift

A valuable CI check:
- Migration creates `price NUMERIC(12,2) NOT NULL`;
- `CHECK (price >= 0)` is physically applied;
- JDBC `INSERT` of `NULL` and `-1` are both rejected by the DB;
- Application Bean Validation and schema express the same rule.

If Java code has `@Column(nullable = false)` yet a JDBC `INSERT NULL` succeeds, the schema violates the contract regardless of how accurate the Java annotations look.

### 18.11. Testing Concurrent Uniqueness

Two transactions both verify an SKU does not exist and then `INSERT`. `existsBySku` before `save` cannot replace a DB `UNIQUE` constraint. Tests need two transactions/physical connections to reproduce the race, confirming the DB blocks duplicates and the losing transaction rolls back.

### 18.12. Testing External SQL

Using a JDBC writer bypassing JPA:

~~~sql
UPDATE products
SET stock_quantity = -10
WHERE id = 42;
~~~

If the schema has `CHECK(stock_quantity >= 0)`, the database rejects it. This proves the DB protection layer holds even without Spring `@Valid`, entity `@Min`, or domain methods.

### 18.13. Testing Against the Target Database

JPA-generated H2 schemas in unit tests can diverge from production PostgreSQL/MySQL migrations. For critical constraints, run integration tests executing real migrations on a production-compatible DB and verify behavior, SQLSTATE/cause, and rollback.

## 19. Assigning Responsibility for Each Rule

| Requirement | Java/API Constraint | DB Constraint | Notes |
|---|---|---|---|
| Non-null name | `@NotNull`/`@NotBlank` | `NOT NULL` | `@NotBlank` also forbids whitespace |
| Nonnegative price | `@NotNull` + `@PositiveOrZero` | `NOT NULL` + `CHECK >= 0` | `0` is valid here |
| Positive price | `@NotNull` + `@Positive` | `NOT NULL` + `CHECK > 0` | Distinct from nonnegative |
| Max two decimal places | `@Digits` / `BigDecimal` normalization | `NUMERIC(12,2)` | Requires rounding policy |
| Patterned SKU | `@Pattern`/`@NotBlank` | `CHECK`/regex if needed | Regex dialects differ |
| Unique SKU | Pre-check for UX only | `UNIQUE` | DB required against races |
| Category exists | Service validation | `FOREIGN KEY` | Add `NOT NULL` if mandatory |
| Valid date range | Class-level/domain check | `CHECK(end >= start)` | Cross-field rule |
| `ACTIVE` requires `price > 0` | Domain transition / group validation | Cross-column `CHECK` | Status-dependent |
| Nonnegative stock | `@Min(0)` | `CHECK >= 0` | Concurrency needs separate guard |
| User authorized to edit | Authorization | RLS / DB privileges if used | Not `nullable` |
| Prevent duplicate user orders | Domain / idempotency key | Appropriate `UNIQUE` | Distinct from `@NotNull` |

Choose layers by protection scope and rule nature, rather than forcing one annotation to do everything.

## 20. Practice Exercises

These exercises focus on distinguishing **data presence**, **value domains**, **enforcement layers**, and **error detection timing**. Practice with the `Product`/`ProductInput` models and PostgreSQL schema shown earlier.

### Exercise 1. Choosing Annotations for a Required Price

Requirement: `Product.price` must be present and nonnegative.

A developer writes:

~~~java
@Column(nullable = false)
private BigDecimal price;
~~~

Identify what is covered and what is missing. Add appropriate Bean Validation and DB constraints.

### Exercise 2. Whitespace-Only Strings

Suppose `name = "   "` and column `name VARCHAR(200) NOT NULL`. Will the value pass `NOT NULL`? How do `@NotNull`, `@NotEmpty`, and `@NotBlank` behave on it?

### Exercise 3. Negative Price Is Still Non-`NULL`

Given `price = -100.00`, `@Column(nullable = false)`, and a schema with `NOT NULL` but no `CHECK`.

If SQL runs `UPDATE ... SET price = -100`, is it guaranteed to be rejected? Add appropriate `CHECK`/Bean Validation constraints.

### Exercise 4. SQL `CHECK` with `NULL`

A table has:

~~~sql
price NUMERIC(12,2),
CHECK (price >= 0)
~~~

Predict the result of `INSERT` with `price = NULL` under standard SQL `CHECK` semantics. Explain `UNKNOWN` and why `NOT NULL` is needed when required.

### Exercise 5. Checking Zero

Compare:
- `CHECK(price >= 0)`;
- `CHECK(price > 0)`;
- `@PositiveOrZero`;
- `@Positive`.

In which combinations is `0` valid? When business rules allow `0` only in `DRAFT` status, what additional condition is needed?

### Exercise 6. `@Size` and `@Column(length)`

Field:

~~~java
@Size(max = 200)
@Column(length = 200, nullable = false)
private String name;
~~~

Explain each annotation's role. Are Java character counting and `VARCHAR(200)` guaranteed identical in every database?

### Exercise 7. `@Digits`, Precision, and Scale

Field:

~~~java
@Digits(integer = 10, fraction = 2)
@Column(precision = 12, scale = 2)
private BigDecimal price;
~~~

Why is an explicit monetary rounding/normalization policy still needed when input is `10.999`? Where can `@Digits` and `NUMERIC(12,2)` behave differently?

### Exercise 8. Primitive vs. Boxed Types

Compare:

~~~java
private int stockQuantity;
private Integer stockQuantity;
~~~

When a request omits `quantity`, which type can hold Java `null` so `@NotNull` detects the missing field? Does `@Column(nullable = false)` distinguish "omitted" from "`0` sent"?

### Exercise 9. Database `DEFAULT`

Column `quantity INTEGER NOT NULL DEFAULT 0`. Compare:
- `INSERT` omitting `quantity`;
- `INSERT` with `quantity = NULL`.

When does the database default apply? If JPA inserts an explicit `null`, will the default save it?

### Exercise 10. `@Basic(optional = false)`

Declare a `String name` field with `@Basic(optional = false)`, `@Column(nullable = false)`, and `@NotBlank`. State the distinct purpose of each annotation rather than treating them as synonyms.

### Exercise 11. Mandatory `ManyToOne` Relationship

`Category` is mandatory. Given:

~~~java
@ManyToOne(optional = false)
@JoinColumn(name = "category_id", nullable = false)
private Category category;
~~~

Explain why a `FOREIGN KEY` is still required in the database. Does a nullable FK forbid `NULL` by itself?

### Exercise 12. SKU Format and Uniqueness

`Product.sku` must match `[A-Z0-9-]{3,64}` and be unique.

Does `@Pattern` replace `UNIQUE`? Does `@Column(unique = true)` replace a database migration on an existing table? Describe the race between two transactions both checking `existsBySku`.

### Exercise 13. Two-Column Constraint

Both `sale_price` and `list_price` are `NOT NULL`, yet `sale_price = 120`, `list_price = 100`. Write the SQL `CHECK` and Java validation; why is `nullable = false` on both fields insufficient?

### Exercise 14. Start Date and End Date

A `Period` entity has `startDate` and `endDate` `NOT NULL`. Design `CHECK(end_date >= start_date)` and a corresponding domain method or class-level Bean Validation.

### Exercise 15. Optional Sale Price

`NULL` `sale_price` means "no discount." Design:
- `@Column(nullable = true)` or omitted `nullable`;
- `CHECK` validating `sale_price` range only when present;
- DTO validation not requiring `salePrice`;
- API behavior when the client sends `null` to clear a discount.

### Exercise 16. Enum Status

`ProductStatus` has `DRAFT`, `ACTIVE`, `ARCHIVED`. An external SQL writer sends `status = "BROKEN"`.

Does `@Enumerated(EnumType.STRING)` prevent the database from accepting that value in a `VARCHAR(16)` column? Propose a `CHECK IN` constraint and a rollout strategy when adding a new status.

### Exercise 17. DTO and Entity Validation

Create `CreateProductRequest` with `@NotBlank name`, `@NotNull @PositiveOrZero price`. Use `@Valid` in a Spring Controller. Why can an external SQL tool still bypass all Java validation?

### Exercise 18. Validation Timing

An invalid entity is persisted. List all points where errors can appear:
- Domain constructor;
- Bean Validator / DTO binding;
- `em.persist`;
- `em.flush`;
- Transaction commit.

Why should error handling never catch only around `em.persist`?

### Exercise 19. Two `ConstraintViolationException` Classes

Explain the difference between:
- `jakarta.validation.ConstraintViolationException`;
- Hibernate/JDBC database integrity violations;
- Spring `DataIntegrityViolationException`.

Do not rely on the word `"ConstraintViolation"` to treat them as the same error class.

### Exercise 20. JPA Schema Generation Disabled

An entity added `@Column(nullable = false)`, yet the production table still permits `NULL`. Outline how to inspect the live schema and the migration steps to fix it.

### Exercise 21. Existing `NULL` Data

A table has 50,000 rows, with 1,000 rows having `price = NULL`. The team wants to add `NOT NULL`.

Should all `NULL`s immediately be updated to `0`? Describe the audit, business-approved backfill, migration, and rollback policy.

### Exercise 22. Cross-State Business Rule

`ACTIVE` requires `price > 0`; `DRAFT` allows `0`. Write a `CHECK` like:

~~~sql
CHECK (status <> 'ACTIVE' OR price > 0)
~~~

Explain whether `NOT NULL` is needed for `status`/`price` and how to add domain validation for early errors.

### Exercise 23. Misaligned Java and SQL Constraints

Java `@PositiveOrZero` accepts `0`, while SQL `CHECK(price > 0)` rejects `0`. Describe the errors seen at each layer and how to align contracts when rules change.

### Exercise 24. External SQL Writer

An ETL script runs `UPDATE products SET stock_quantity = -5 WHERE id = 42`. If the entity has `@Min(0)` but the DB lacks `CHECK`, what happens? Explain why DB constraints are necessary.

### Exercise 25. Transactions and Rollback

A service persists a `Product` and sends an email before committing. At commit, the DB rejects a `UNIQUE` SKU. Which states changed? Design an outbox/after-commit workflow to avoid false success reporting.

### Exercise 26. Testing `CHECK` Without Testing `NOT NULL`

A test inserts `price = -1` and verifies the DB rejects it. Is that enough to prove `price` is required? Add a `NULL` test and explain SQL `UNKNOWN`.

### Exercise 27. Standalone JDBC Test

Write a JUnit 5 test using `DataSource`/`PreparedStatement` to `INSERT` `NULL` and `-1` into `constraint_demo`. Why is `validator.validate` on the entity insufficient evidence of a schema `CHECK`?

### Exercise 28. Testing Generated Schema vs. Migrations

An H2 test with Hibernate `auto-ddl` passes, yet production PostgreSQL runs older migrations. Propose an integration test executing real migrations and verifying constraints via DB catalogs or SQL DML.

### Exercise 29. Money and Rounding

Business policy allows at most 2 decimal places, while the API receives `19.999`. Pick a policy:
- Reject early;
- Round explicitly per rule;
- Convert to minor currency units.

Why must `NUMERIC(12,2)` never silently round without explicit policy?

### Exercise 30. Inventory and Concurrency

The DB has `CHECK(stock_quantity >= 0)`. Two transactions both decrement stock by computing from values they read.

Is `CHECK` enough to prevent lost updates? Distinguish the "nonnegative" invariant from "each order decrements stock exactly once." Propose locking, conditional updates, and idempotency.

### Exercise 31. Stable Error Mapping

The DB rejects constraint `ck_products_price_nonnegative`. Design an HTTP response containing code, field, message, and correlation ID. Why must raw SQL exception messages never reach the user?

### Exercise 32. Rolling-Deploy Migration

Old app versions allow `name = ""`, while the new version requires `@NotBlank` and a DB `CHECK`. Propose an ordering for:
- Deploying writers compliant with the new rule;
- Backfilling data;
- Applying constraints;
- Ensuring old clients stop producing bad data;
- Post-migration verification.

### Exercise 33. Referenced Resource Constraints

`Order.customerId` is non-`NULL`, yet points to a deleted customer ID. Does `NOT NULL` catch this? Which DB constraint solves it? When are `ON DELETE` behaviors and application policies needed?

### Exercise 34. Distinguishing 400, 409, and System Errors

Given three errors:
- JSON `price = -10` caught by DTO validation;
- Duplicate SKU from concurrent `INSERT`s;
- Missing column in the DB schema due to a broken migration.

Choose HTTP responses, transaction handling, and logging for each; never collapse all three into `"Invalid value"`.

### Exercise 35. End-to-End `Product` Design

Requirements:
- `name` required, non-blank, max 200 chars;
- `sku` patterned and unique;
- `price` nonnegative, 2 decimal places;
- `stock` quantity nonnegative;
- `status` limited to three values;
- `ACTIVE` requires positive price;
- `category` required with valid reference;
- Non-JPA SQL writers blocked on invalid data.

Write:
1. JPA entity annotations;
2. Bean Validation annotations;
3. Domain methods;
4. SQL migration for `NOT NULL`/`CHECK`/`UNIQUE`/`FK`;
5. Tests for Java input, external JDBC, and DB constraints;
6. Error handling and transaction boundaries.

## 21. Common Pitfalls and How to Handle Them

| Symptom | Possible Cause | Fix |
|---|---|---|
| `@Column(nullable=false)` yet DB accepts `NULL` | Schema not updated | Real `NOT NULL` migration |
| `name="   "` still gets saved | `NOT NULL` allows whitespace | `@NotBlank` + DB check if needed |
| `price=-100` still gets saved | Missing `CHECK`/value validation | `@PositiveOrZero` + DB `CHECK` |
| `CHECK(price>=0)` yet `NULL` still saves | `CHECK` accepts `UNKNOWN` | Add `NOT NULL` |
| `@NotNull` yet API accepts negative price | `@NotNull` only forbids null | Add numeric constraint |
| `@PositiveOrZero` yet `null` passes | Numeric constraints don't require presence | Add `@NotNull` |
| `@NotEmpty` still permits `"   "` | Whitespace strings are non-empty | Use `@NotBlank` |
| `@Size` doesn't block overly long external SQL | Bean Validation skips external SQL | DB `VARCHAR` length/constraint |
| `@Digits` passes yet DB rejects price | Precision/scale or normalization mismatch | Align policy, model, and schema |
| `@Column(length=200)` doesn't fix prod | DDL generation disabled | Controlled migration |
| Constraint fails at commit, not `persist` | Flush/transaction timing | Handle around transaction boundary |
| Spring `@Valid` doesn't run | Missing provider/config or annotation at entrypoint | Verify validation integration |
| Entity validation doesn't run before SQL | Persistence validation mode/provider | Configure mode or validate explicitly |
| Schema has `NOT NULL` yet API returns 500 | Missing integrity error mapping | DTO validation + exception translation |
| Duplicate SKU despite `existsBySku` returning false | Concurrent request race | DB `UNIQUE` |
| Invalid FK reference yet non-null | `NOT NULL` doesn't check referenced row | `FOREIGN KEY` |
| `status="BROKEN"` from external SQL | JPA enum mapping doesn't protect external SQL | DB `CHECK`/domain contract |
| `sale_price > list_price` with both non-null | Needs cross-column constraint | `CHECK(sale<=list)` |
| DB rejects `NULL` after migration | Old data or old writers incompatible | Expand-and-contract / backfill |
| `@Version` conflict despite `CHECK` passing | Valid values yet stale concurrency | Optimistic locking / conflict handling |
| `CHECK` passes yet balance is wrong | Row-level rule cannot cover business invariants | Transactions / ledger / concurrency |
| API returns raw SQL error | Handler leaks internals | Stable error codes, sanitized logs |
| Java `@Positive` vs. DB `CHECK >= 0` | Inconsistent rules | Sync constraints and tests |
| DB silently rounds monetary amounts | Missing rounding policy | Validate/normalize before saving |
| `@ManyToOne(optional=false)` yet no FK | DB schema lacks FK | Migration for `NOT NULL` + `FOREIGN KEY` |
| Primitive `int` defaults to `0`, hiding missing input | No null state | DTO `Integer` + `@NotNull` |
| Empty string becomes `NULL` in a DB | Dialect-specific semantics | Test target DB; never assume portability |
| Stored procedure writes bad data | Bypasses Bean Validation | DB constraints |
| H2 tests pass, PostgreSQL prod fails | Different schemas/dialects | Test migrations on target DB |

## 22. Quick Reference Table

| To Guarantee | Java / JPA | Database |
|---|---|---|
| Non-`NULL` | `@NotNull` / `@Column(nullable=false)` | `NOT NULL` |
| Non-empty / non-blank | `@NotBlank` | Dialect-appropriate `CHECK` |
| Nonnegative | `@PositiveOrZero` or `@Min(0)` | `CHECK(value >= 0)` |
| Greater than 0 | `@Positive` or `@DecimalMin(inclusive=false)` | `CHECK(value > 0)` |
| Within range | `@Min`/`@Max`, `@DecimalMin`/`@DecimalMax` | `CHECK BETWEEN` |
| Max characters | `@Size(max=...)` / `@Column(length=...)` | `VARCHAR` length/constraint |
| Valid decimal digits | `@Digits`, `BigDecimal` policy | `NUMERIC(precision,scale)` + policy |
| Pattern | `@Pattern` | `CHECK`/regex if DB supports |
| Unique | Service pre-check for UX | `UNIQUE` |
| Reference exists | `@ManyToOne` mapping/service check | `FOREIGN KEY` |
| Mandatory relationship | `optional=false` / `@JoinColumn(nullable=false)` | `NOT NULL` FK column |
| Two-column relationship | Domain/class-level validation | Cross-column `CHECK` |
| Prevent stale updates | `@Version` | Conditional `UPDATE`/locking |
| Validate API input | `@Valid` on DTO | Not directly |
| Guard SQL outside JPA | Not Java annotations alone | `NOT NULL`/`CHECK`/`UNIQUE`/`FK` |
| Enforce rules on old data | Migration/backfill design | `ALTER TABLE` + validation |
| Return friendly errors | Error handlers/validation messages | SQLSTATE/constraint name for classification |

## 23. Checklist for Applying `nullable` and Value Checks

### 23.1. Business Analysis

1. **Is the field truly mandatory?** Could SQL `NULL` mean "unknown" or "not applicable"?
2. **Are empty values valid?** Distinguish `null`, `""`, `"   "`, and defaults.
3. **What does `0` mean?** Valid, free, unpriced, or strictly positive required?
4. **Are negative values allowed?** Prices/stock differ from adjustments.
5. **Are there min/max bounds?** Clarify numeric, date, and string limits.
6. **Must `BigDecimal` be normalized?** Define scale and rounding policies.
7. **Are there multi-column constraints?** `salePrice <= listPrice`, `endDate >= startDate`.
8. **Do rules vary by status?** `DRAFT` vs. `ACTIVE`.
9. **Are `UNIQUE`/`FK` or cross-row invariants required?**
10. **Which writers touch the DB?** JPA, JDBC, ETL, SQL scripts, other services?

### 23.2. JPA Mapping

11. **Is `@Column(nullable = false)` placed on the right persistent field?**
12. **Do you keep in mind `nullable` defaults to `true`?**
13. **Have you distinguished `@Basic(optional = false)` from `@Column(nullable = false)`?**
14. **For relationships, are `@JoinColumn(nullable)` and `FOREIGN KEY` configured properly?**
15. **Is database `DEFAULT` actually triggered when JPA inserts the column?**
16. **Have you avoided primitive `int = 0` masking missing input fields?**
17. **Do `@Column(length)` and `@Size` match the schema?**
18. **Do `precision`/`scale` align with `@Digits` and rounding policies?**
19. **Does `@Enumerated(STRING)` have a matching DB `CHECK` on allowed values if needed?**
20. **Is `@Column(unique = true)` backed by a real `UNIQUE` migration in production?**
21. **Do you remember `insertable`/`updatable` do not replace constraints?**
22. **Is `@Version`/locking needed against concurrent lost updates?**

### 23.3. Bean Validation

23. **Are `@NotNull`, `@NotBlank`, and `@NotEmpty` used with accurate semantics?**
24. **Are numeric constraints paired with `@NotNull` when required?**
25. **Do `@Min`/`@Max`/`@DecimalMin`/`@DecimalMax` express the exact bounds?**
26. **Does `@Digits` match currency precision?**
27. **Is a Bean Validation provider actually active at runtime?**
28. **Is `@Valid` triggered at the appropriate API entrypoints?**
29. **Is the JPA lifecycle validation mode configured properly?**
30. **Do validation groups accurately reflect Create/Update/Activate?**
31. **Do domain methods enforce critical invariants?**
32. **Do you remember `Validator.validate` returns a set rather than throwing automatically?**
33. **Is value validation kept distinct from authorization?**

### 23.4. Database Constraints and Migrations

34. **Does the physical schema actually have `NOT NULL`?** Do not trust entity classes alone.
35. **Do nonnegative prices have a database `CHECK`?**
36. **Could `CHECK` admit `NULL` via `UNKNOWN` due to a missing `NOT NULL`?**
37. **Do optional fields with `CHECK` handle `NULL` accurately per business rules?**
38. **Are SKUs or unique business keys protected by `UNIQUE`?**
39. **Are references guarded by `FOREIGN KEY`s?**
40. **Are cross-field `CHECK`s named and managed via migrations?**
41. **Do SQL syntax, regexes, and trim functions match the production dialect?**
42. **Has existing data been cleaned/backfilled?**
43. **Are locks, scans, downtime, and rollback plans accounted for in migrations?**
44. **Could rolling deployments leave old writers violating the new contract?**
45. **Are JDBC `INSERT`/`UPDATE` tests proving the DB rejects invalid values?**

### 23.5. Transactions and Error Handling

46. **Are errors handled at the flush/commit boundary?**
47. **Do transactions roll back after DB constraint failures?**
48. **Are `jakarta.validation.ConstraintViolationException` and SQL integrity errors distinguished?**
49. **Is Spring `DataIntegrityViolationException` classified by cause/constraint name?**
50. **Does the API return stable error codes instead of raw SQL exceptions?**
51. **Are logs protected from SQL parameters, PII, and secrets?**
52. **Are concurrent `UNIQUE` and inventory updates tested?**
53. **Do tests run against a production-like DB rather than just H2 auto-DDL?**
54. **Are `NULL`, negative numbers, `0`, empty strings, whitespace, and boundary prices tested separately?**
55. **When rules change, are Java, DB, and tests updated together?**
56. **Do external SQL writers obey constraints and version policies?**
57. **Is there a remediation path for invalid legacy rows?**
58. **Are value validity and transactional consistency distinguished?**
59. **Are schema constraint names managed for debuggability?**
60. **Is it clear DB constraints do not replace authentication/authorization?**

### 23.6. Decision Diagram

~~~text
A field needs checking on save
                |
                v
        Is NULL permitted?
          /            \
         No            Yes
          |              |
  Java: @NotNull/        |  Keep optional if domain allows
        @NotBlank        |
  JPA: nullable=false    |
  DB: NOT NULL           |
          \              /
           +------------+
                  |
                  v
       Are there value-domain limits?
          /              \
         No              Yes
          |                |
      No needless      Java: @Min/@Positive
      CHECK out of           @Pattern/@Size
      habit            Domain cross-field checks
                       DB: appropriate CHECK
          \              /
           +------------+
                  |
                  v
     Is there a unique/reference invariant?
          /              \
        Yes               No
          |                |
      DB UNIQUE/FK      Continue
          \                /
           +--------------+
                  |
                  v
      Are there SQL writers outside Java?
                  |
          +-------+-------+
          |               |
         Yes              No
          |               |
    Database constraints remain
    the final line of defense
                  |
                  v
      Migrations + testing + monitoring
                  |
                  v
      Flush/commit + rollback + error mapping
~~~

## 24. Conclusion

**`@Column(nullable = false)`** and **value-check constraints** both help keep data valid, yet **they are not equivalent**.

- **`@Column(nullable = false)`:** JPA column nullability metadata, especially for schema generation. Does not forbid `-100` or whitespace-only strings; production databases must enforce real `NOT NULL` constraints.
- **`@NotNull`/`@NotBlank`/`@PositiveOrZero`/...:** validate Java objects or API DTOs when Jakarta Bean Validation runs. Provide early errors, yet **do not run for SQL outside JPA**.
- **SQL `NOT NULL`:** forbids `NULL`, without forbidding negatives or empty strings.
- **SQL `CHECK`:** validates value domains such as `price >= 0`, `stock >= 0`, `sale_price <= list_price`. **`CHECK` alone does not forbid `NULL`** because `UNKNOWN` passes.
- **`UNIQUE`/`FK`:** separate constraints for uniqueness and referential integrity.
- **Domain methods/transactions:** guard workflows and concurrency; cannot be replaced by `nullable` alone.

Java example for a required, nonnegative price:

~~~java
@NotNull
@PositiveOrZero
@Digits(integer = 10, fraction = 2)
@Column(
    nullable = false,
    precision = 12,
    scale = 2
)
private BigDecimal price;
~~~

And the actual database constraints:

~~~sql
price NUMERIC(12, 2) NOT NULL,
CONSTRAINT ck_products_price_nonnegative
    CHECK (price >= 0)
~~~

Summary of four scenarios:

~~~text
price = NULL
  @NotNull can reject when Java validation runs.
  SQL NOT NULL rejects at INSERT/UPDATE.

price = -100
  @NotNull does not consider this invalid.
  @PositiveOrZero rejects when Java validation runs.
  SQL CHECK(price >= 0) rejects even when the writer uses JDBC.

price = 0
  Satisfies nonnegative and non-null rules.
  May still be invalid if business requires a positive price.

price = 10.999
  @Digits(fraction=2) can reject it.
  NUMERIC(12,2) stores/rounds according to database rules.
  Needs an explicit precision/scale and rounding policy.
~~~

**Rule to remember:** **`nullable`** answers *"Can the value be missing?"*, whereas **value-check constraints** answer *"When present, what conditions must the value satisfy?"* In real JPA systems, combine mapping annotations, Bean Validation, domain methods, and migrated database constraints to keep data valid across all write paths.
