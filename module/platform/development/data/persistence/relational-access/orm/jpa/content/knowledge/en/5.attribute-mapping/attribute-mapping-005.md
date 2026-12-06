# Mapping Integers, Decimals, and `precision`, `scale` in JPA

## 1. From Numbers in Java to Numeric Columns in the Database

When building an application using **Jakarta Persistence (JPA)**, a numeric attribute in an entity is stored in a column with a corresponding numeric data type in the relational database. Choosing the right Java type, SQL type, and digit limits directly affects:

- **Value range** that can be stored: inventory quantities, access counts, identifiers, monetary amounts.
- **Calculation accuracy**: especially critical for currency, taxes, rates, and quantities requiring exact decimal results.
- **Data integrity**: values exceeding limits, having too many decimal digits, or violating database constraints may be rejected or handled according to the DBMS's rules.
- **Cross-database compatibility**: numeric type syntax and ranges can differ across PostgreSQL, MySQL, SQL Server, Oracle, H2, and other systems.

JPA uses a **provider** (such as Hibernate ORM or EclipseLink) to translate entity state into JDBC data and SQL. In an entity, you declare the Java type and can add mapping metadata with `@Column`:

```java
@Column(name = "unit_price", precision = 15, scale = 2)
private BigDecimal unitPrice;
```

This snippet expresses the intent to use an **exact decimal column** with 15 total digits, of which at most 2 digits sit after the decimal point. The actual SQL type is determined by the provider and database dialect; it typically corresponds to `DECIMAL(15, 2)` or `NUMERIC(15, 2)`.

In this lesson, API syntax uses the `jakarta.persistence` package from modern Jakarta Persistence. Older JPA projects may use `javax.persistence`; the principles for mapping numeric types are essentially the same, though dependencies must stay consistent with the project's provider version.

## 2. Mapping Integer Types

### 2.1. Common Integer Types

Java provides primitive and wrapper integer types. JPA can store them as SQL integer columns or suitable numeric types:

| Java Attribute Type | Common SQL Types | Typical Use Cases | Notes |
|---|---|---|---|
| `byte`, `Byte` | `SMALLINT` or small integer type chosen by dialect | Small encoded flags/statuses, small counts | `TINYINT` exists in some databases; exact mapping is not uniform. |
| `short`, `Short` | `SMALLINT` | Small quantities, levels | Java range from -32,768 to 32,767. |
| `int`, `Integer` | `INTEGER` / `INT` | Quantities, positions, counts | Java range from -2,147,483,648 to 2,147,483,647. |
| `long`, `Long` | `BIGINT` | IDs, large counters | Java `long` is a 64-bit signed integer. |
| `BigInteger` | `NUMERIC` / `DECIMAL` or suitable type chosen by provider | Integers exceeding the `long` range | Actual SQL type and range must be configured/verified. |

These are **common** SQL types, not a promise that JPA will always generate the exact same type name on every database. For instance, a provider may choose `SMALLINT` instead of `TINYINT` for `Byte`, or map `BigInteger` to the dialect's exact numeric type.

The range of `long` is **-9,223,372,036,854,775,808** to **9,223,372,036,854,775,807**. Even if a SQL column represents 19 digits, the values it allows still depend on the exact column type and database; a signed 64-bit `BIGINT` cannot hold every 19-digit integer.

### 2.2. Primitive vs. Wrapper: Distinguishing `null`

With the attribute:

```java
private int quantity;
```

`quantity` always has a Java value, defaulting to `0` if unassigned. Meanwhile:

```java
private Integer quantity;
```

can hold `null`, making it possible to distinguish **missing data** from **zero quantity**. If the data is required to have a value, declare:

```java
@Column(name = "quantity", nullable = false)
private Integer quantity;
```

`nullable = false` describes the column's nullability constraint for schema generation and mapping metadata. It does not replace input validation at the Java layer. If the project uses Jakarta Bean Validation, you can add `@NotNull` or `@Min(0)` to validate according to business rules.

**Choose primitive or wrapper based on data semantics**, not merely because both map to `INTEGER`. Auto-generated IDs commonly use `Long` instead of `long`: `null` on a new object usefully represents an identifier not yet assigned by the database.

### 2.3. Example Mapping Quantities and Identifiers

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "quantity", nullable = false)
    private Integer quantity;

    @Column(name = "reorder_threshold", nullable = false)
    private int reorderThreshold;

    protected InventoryItem() {
        // JPA requires a public/protected no-arg constructor.
    }

    public InventoryItem(Integer quantity, int reorderThreshold) {
        if (quantity == null || quantity < 0 || reorderThreshold < 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        this.quantity = quantity;
        this.reorderThreshold = reorderThreshold;
    }

    public Long getId() {
        return id;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void receive(int added) {
        if (added <= 0) {
            throw new IllegalArgumentException("Added quantity must be positive");
        }
        this.quantity = Math.addExact(this.quantity, added);
    }
}
```

On many databases, the provider maps `id` to `BIGINT` or the corresponding identity type, while `quantity` and `reorderThreshold` typically become `INTEGER`. `@Column(precision = ..., scale = ...)` is **not the primary tool for specifying the bit width of an integer column**; for fixed-width integers, pick the right Java type, use `@Column` for name/nullability, and specify SQL types selectively with control when needed.

The `Math.addExact` method detects `int` overflow during addition instead of silently wrapping around. If business logic may involve quantities larger than `int`, switch to `Long` or an appropriate type from the start.

## 3. Two Groups of Decimals: Exact and Approximate

This is the most important distinction before discussing `precision` and `scale`.

### 3.1. `BigDecimal` for Exact Decimals

`java.math.BigDecimal` stores a decimal value as an **unbounded-magnitude integer combined with a scale**, allowing exact representation of values such as `0.1`, `12.50`, and `1999999.99` when constructed properly.

```java
BigDecimal price = new BigDecimal("125000.50");
BigDecimal taxRate = new BigDecimal("0.08");
BigDecimal tax = price.multiply(taxRate);
```

`BigDecimal` is suitable for:

- Sale prices, discounts, payment amounts, balances.
- Exchange rates, tax rates, and quantities that must obey deterministic rounding rules.
- Measurements where preserving exact decimal digits is a business requirement.

JPA typically maps `BigDecimal` to SQL `DECIMAL` or `NUMERIC`, which are **exact numeric** types. From there, `@Column(precision = p, scale = s)` carries clear meaning for column design.

### 3.2. `float` and `double` for Approximate Numbers

`float` / `Float` and `double` / `Double` store numbers in **binary floating-point** format. Many simple decimal values such as `0.1` cannot be represented with absolute exactness in binary.

```java
double a = 0.1;
double b = 0.2;

System.out.println(a + b); // Often prints 0.30000000000000004
```

These types are useful for scientific measurements, simulations, coordinates, or calculations that tolerate rounding error. They are usually mapped to SQL `REAL`, `FLOAT`, or `DOUBLE PRECISION` depending on the database.

**Do not use `double` or `float` simply to "get more decimal places" when storing money.** `@Column(precision = 15, scale = 2)` describes an **exact decimal** column structure; this annotation does not turn binary `double` data into exact monetary arithmetic.

| Goal | Usually Suitable Java Type | Suggested SQL Type |
|---|---|---|
| Integer quantities | `Integer` or `Long` | `INTEGER` / `BIGINT` |
| Very large integers | `BigInteger` | `NUMERIC(p, 0)`, considering limits |
| Monetary prices with 2 decimal places | `BigDecimal` | `DECIMAL(p, 2)` |
| Percentages with fixed resolution | `BigDecimal` | `DECIMAL(p, s)` |
| Measurements tolerating approximate error | `Double` | `DOUBLE PRECISION` or equivalent |

## 4. What Are `precision` and `scale`?

### 4.1. Meaning of `DECIMAL(p, s)`

For an exact decimal column:

- **Precision (`p`)** is the **total number of decimal digits** the column type is designed to store, counting both to the left and right of the decimal point; the minus sign and decimal point are not counted.
- **Scale (`s`)** is the **number of digits in the fractional part**, i.e., to the right of the decimal point.
- In the standard SQL `DECIMAL(p, s)` model, the integer part can have at most **`p - s` digits**.

Example:

```text
DECIMAL(8, 2)
        |  |
        |  +-- scale = 2 digits after the decimal point
        +----- precision = 8 digits total

        123456.78
        |----| ||
          6     2

p - s = 8 - 2 = 6 integer digits
```

With `DECIMAL(8, 2)`, valid values typically range from **-999999.99 to 999999.99**, incrementing in steps of **0.01** when normalized to two decimal places. How the system handles inputs with more decimal places depends on the database, SQL mode, and driver: some systems round according to their rules, while others throw errors; do not rely on a single universal behavior.

### 4.2. Limit Calculation Examples

| Column Configuration | Total Digits (`p`) | Fractional Digits (`s`) | Max Integer Digits | Largest Positive Value in Common Range |
|---|---:|---:|---:|---:|
| `DECIMAL(5, 0)` | 5 | 0 | 5 | `99999` |
| `DECIMAL(7, 2)` | 7 | 2 | 5 | `99999.99` |
| `DECIMAL(10, 2)` | 10 | 2 | 8 | `99999999.99` |
| `DECIMAL(15, 2)` | 15 | 2 | 13 | `9999999999999.99` |
| `DECIMAL(18, 6)` | 18 | 6 | 12 | `999999999999.999999` |
| `DECIMAL(19, 4)` | 19 | 4 | 15 | `999999999999999.9999` |

For standard column forms, we generally choose **`p >= s >= 0`**. Some RDBMSs support extensions such as negative scale or vendor-specific precision caps; when portability is required, stick to `DECIMAL(p, s)` configurations supported across all target DBMSs.

Quick check formula:

```text
Max integer digits = precision - scale

Examples:
DECIMAL(15, 2) -> 13 integer digits + 2 fractional digits
DECIMAL(12, 4) ->  8 integer digits + 4 fractional digits
DECIMAL(9,  0) ->  9 integer digits + 0 fractional digits
```

**Precision is not "the number of digits before the decimal point."** Confusing this easily leads to choosing a column that is too small. If you need **12 integer digits and 4 fractional digits**, pick a precision of at least **16**, i.e., `DECIMAL(16, 4)`, not `DECIMAL(12, 4)`.

### 4.3. Negative Values, Zero, and Extra Decimal Digits

The negative sign does not count toward precision. With `DECIMAL(5, 2)`, `-123.45` uses 5 digits and fits the standard range.

Zero or values smaller than 1 can still be stored in a decimal column. For example, `0.05` is stored accurately with scale 2; whether Java displays `0.05` or `0.050` depends on the `BigDecimal` and formatting, while the database has its own storage/retrieval rules for fixed-scale columns.

Crucially, **the precision and scale of a SQL column are not properties automatically imposed on every `BigDecimal` object living in Java memory**. A `BigDecimal("1.2345")` still has scale 4 right after creation, regardless of whether the application will later write it into `DECIMAL(10, 2)`.

## 5. Mapping `precision` and `scale` with `@Column`

In JPA, `@Column` provides the attributes:

```java
@Column(
    name = "unit_price",
    nullable = false,
    precision = 15,
    scale = 2
)
private BigDecimal unitPrice;
```

Meaning:

- `name`: SQL column name.
- `nullable`: whether the column is allowed to accept SQL `NULL` during schema generation.
- `precision`: total number of digits for the decimal/exact numeric column.
- `scale`: number of fractional digits for the decimal/exact numeric column.

If the provider uses that exact metadata to generate the schema, a common result is:

```sql
unit_price DECIMAL(15, 2) NOT NULL
```

The actual SQL type name, constraint syntax, and whether an **existing** table gets updated depend on the JPA provider, SQL dialect, and schema management strategy. `@Column` is mapping metadata; **it is not a guaranteed automatic schema migration tool**.

When `precision` / `scale` are omitted, JPA/the provider applies defaults or infers an appropriate SQL type. Do not assume the default is always `DECIMAL(19,2)` or a fixed value applicable across every provider.

### 5.1. Entity Example with Multiple Numeric Types

```java
package com.example.catalog;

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

    @Column(name = "stock_quantity", nullable = false)
    private Integer stockQuantity;

    @Column(name = "unit_price", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal unitPrice;

    @Column(name = "weight_kg",
            precision = 12, scale = 3)
    private BigDecimal weightKg;

    @Column(name = "discount_rate", nullable = false,
            precision = 7, scale = 6)
    private BigDecimal discountRate;

    protected Product() {
        // No-arg constructor for JPA.
    }

    public Product(Integer stockQuantity,
                   BigDecimal unitPrice,
                   BigDecimal weightKg,
                   BigDecimal discountRate) {
        if (stockQuantity == null || stockQuantity < 0) {
            throw new IllegalArgumentException("Invalid stock quantity");
        }
        if (unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid unit price");
        }
        if (discountRate == null ||
                discountRate.compareTo(BigDecimal.ZERO) < 0 ||
                discountRate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException(
                    "Discount rate must be within [0, 1]");
        }
        if (weightKg != null && weightKg.signum() < 0) {
            throw new IllegalArgumentException("Invalid weight");
        }

        this.stockQuantity = stockQuantity;
        this.unitPrice = unitPrice.setScale(2);
        this.weightKg = weightKg == null
                ? null
                : weightKg.setScale(3);
        this.discountRate = discountRate.setScale(6);
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public BigDecimal getDiscountRate() {
        return discountRate;
    }

    public BigDecimal discountedPrice() {
        return unitPrice
                .multiply(BigDecimal.ONE.subtract(discountRate))
                .setScale(2, java.math.RoundingMode.HALF_EVEN);
    }
}
```

Values passed into this example's constructor must already have a matching scale when calling `setScale(2)`, `setScale(3)`, and `setScale(6)` **without specifying a rounding mode**. If normalization would discard significant digits, Java throws `ArithmeticException` instead of silently rounding. This pattern can be used to reject inputs with improper units; if business rules allow rounding, the application must explicitly specify a `RoundingMode`.

The corresponding data columns are typically:

| Entity Attribute | Java Type | Expected SQL Column | Meaning |
|---|---|---|---|
| `id` | `Long` | `BIGINT` / appropriate identity type | Auto-generated identifier key |
| `stockQuantity` | `Integer` | `INTEGER NOT NULL` | Integer quantity |
| `unitPrice` | `BigDecimal` | `DECIMAL(15,2) NOT NULL` | Price with 2 decimal places |
| `weightKg` | `BigDecimal` | `DECIMAL(12,3)` | Weight with 3 decimal places |
| `discountRate` | `BigDecimal` | `DECIMAL(7,6) NOT NULL` | Rate from 0 to 1, 6-digit resolution |

`DECIMAL(7,6)` has one integer digit, so it can hold `1.000000` or `0.125000`; however, it **does not automatically forbid** invalid business values such as `2.000000` or negative numbers. Constructors, validation, or a database `CHECK` constraint must enforce the 0-to-1 rule.

### 5.2. Field-to-Column Diagram

```text
Entity Product
|
+-- Long id
|      -> BIGINT / identity
|
+-- Integer stockQuantity
|      -> INTEGER
|
+-- BigDecimal unitPrice
|      -> DECIMAL(15, 2)
|             p=15, s=2
|             up to 13 integer digits
|
+-- BigDecimal weightKg
|      -> DECIMAL(12, 3)
|             p=12, s=3
|             up to 9 integer digits
|
+-- BigDecimal discountRate
       -> DECIMAL(7, 6)
              p=7, s=6
              up to 1 integer digit
```

An illustrative SQL DDL—**not a guarantee of every provider's output**—might be:

```sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    stock_quantity INTEGER NOT NULL,
    unit_price DECIMAL(15, 2) NOT NULL,
    weight_kg DECIMAL(12, 3),
    discount_rate DECIMAL(7, 6) NOT NULL
);
```

Identity syntax differs across DBMSs; when running real DDL, use the dialect or migration scripts suited to the target database.

## 6. Rounding and Normalizing `BigDecimal`

### 6.1. Constructing `BigDecimal` Properly

**Prefer:**

```java
BigDecimal price = new BigDecimal("199.99");
BigDecimal rate = new BigDecimal("0.075");
BigDecimal fee = BigDecimal.valueOf(0.1);
```

**Avoid when an exact decimal value is needed:**

```java
BigDecimal wrong = new BigDecimal(0.1);
```

`new BigDecimal(0.1)` transfers the exact binary value of the `double` into the decimal, which can contain a long unwanted sequence of digits. `new BigDecimal("0.1")` represents the exact decimal value 0.1; `BigDecimal.valueOf(0.1)` uses the canonical decimal string representation of `double` and is therefore usually preferable when starting from an existing approximate numeric value.

### 6.2. `BigDecimal` Scale vs. Column Scale

`BigDecimal` has a `scale()` method:

```java
BigDecimal a = new BigDecimal("12.3");
BigDecimal b = new BigDecimal("12.30");

System.out.println(a.scale()); // 1
System.out.println(b.scale()); // 2
```

These two objects have the same mathematical value but different scales. `@Column(scale = 2)` specifies a decimal column mapping requirement; **it does not guarantee every Java `BigDecimal` automatically has `scale() == 2`** after reading or before saving on all providers/databases.

When business logic needs to operate consistently with two decimal places, normalize intentionally:

```java
BigDecimal input = new BigDecimal("12.345");

BigDecimal rounded =
        input.setScale(2, RoundingMode.HALF_UP);

System.out.println(rounded); // 12.35
```

Common `RoundingMode` strategies:

| Strategy | Behavior (when digits must be discarded) | When to Consider |
|---|---|---|
| `UNNECESSARY` | Disallows rounding; throws `ArithmeticException` if needed. | Rejecting data without the required number of decimal places. |
| `HALF_UP` | Values halfway between two levels round away from zero. | Certain specified monetary/tax calculation rules. |
| `HALF_EVEN` | Halfway values round toward the nearest even digit. | Repeated calculations and rules minimizing cumulative bias. |
| `DOWN` | Discards excess digits toward zero. | Deliberate truncation scenarios. |
| `UP` | Rounds away from zero if any discarded fraction remains. | Special rules requiring magnitude always to increase. |

There is no single `RoundingMode` right for every domain. Follow accounting rules, contracts, tax policies, and the meaning of the quantity; do not blindly default to `HALF_UP` in every case.

### 6.3. Addition, Multiplication, and Division

Standard `BigDecimal` addition and multiplication preserve decimal exactness, though the result may have a larger scale than the target storage:

```java
BigDecimal unitPrice = new BigDecimal("19.95");
BigDecimal quantity = BigDecimal.valueOf(3);
BigDecimal total = unitPrice.multiply(quantity);

System.out.println(total); // 59.85
```

When multiplying by a rate:

```java
BigDecimal rate = new BigDecimal("0.075");
BigDecimal tax = total.multiply(rate);

System.out.println(tax); // 4.48875
```

If `tax` needs to be stored in `DECIMAL(15,2)`, round according to business rules **before saving**:

```java
BigDecimal taxForStorage =
        tax.setScale(2, RoundingMode.HALF_EVEN);
```

When division does not yield a terminating decimal result, specify the scale and rounding mode (or an appropriate `MathContext`):

```java
BigDecimal average = new BigDecimal("10")
        .divide(new BigDecimal("3"), 2, RoundingMode.HALF_UP);

System.out.println(average); // 3.33
```

`new BigDecimal("10").divide(new BigDecimal("3"))` without specifying how to handle a non-terminating result throws `ArithmeticException`.

### 6.4. `equals()` and `compareTo()`

`BigDecimal.equals()` compares both value and scale:

```java
BigDecimal x = new BigDecimal("10.0");
BigDecimal y = new BigDecimal("10.00");

System.out.println(x.equals(y));        // false
System.out.println(x.compareTo(y) == 0); // true
```

When comparing monetary amounts or rates mathematically in business code, `compareTo()` is the common choice. When strictly matching both representation and scale, `equals()` has a different meaning. Note the implications when using `BigDecimal` as keys in collections relying on `equals/hashCode`.

## 7. Precision and Scale Do Not Replace Validation

### 7.1. Three Layers of Data Protection

A price attribute can be protected at three levels:

1. **Java business logic:** reject negative prices, normalize fractional digits, bound values during entity creation/mutation.
2. **Jakarta Bean Validation:** check constraints such as `@NotNull`, `@PositiveOrZero`, and `@Digits` when framework/validation integration is enabled.
3. **Database:** `DECIMAL(p,s)` columns, `NOT NULL`, `CHECK`, and other constraints protect data written from any client.

For example, Bean Validation:

```java
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotNull;

@NotNull
@DecimalMin("0.00")
@Digits(integer = 13, fraction = 2)
@Column(nullable = false, precision = 15, scale = 2)
private BigDecimal unitPrice;
```

Here:

- `@Digits(integer = 13, fraction = 2)` checks at most **13 integer digits** and **2 fractional digits**; matching the intent of `DECIMAL(15,2)`.
- `@DecimalMin("0.00")` rejects negative prices.
- `@NotNull` requires non-null input at the validation layer.
- `@Column(nullable = false, precision = 15, scale = 2)` describes column mapping and expected DDL.

For annotations in `jakarta.validation` to execute, the project needs the Bean Validation API and an implementation, along with appropriate validation integration. Validation annotations alone do not mean every setter immediately runs checks; validation timing depends on application flow and framework integration.

**Do not confuse the two counting methods:** `@Digits(integer=13, fraction=2)` specifies integer and fractional parts separately; `@Column(precision=15, scale=2)` defines **15 total digits**, of which 2 are fractional.

### 7.2. What Happens If Data Exceeds Precision/Scale?

Suppose the column is `DECIMAL(6,2)`:

| Input | Assessment |
|---|---|
| `1234.56` | 4 integer digits + 2 fractional digits, fits. |
| `9999.99` | Reaches positive boundary of standard range. |
| `10000.00` | Requires 5 integer digits, exceeds limit of 4. |
| `12.345` | Has 3 fractional digits, exceeds scale 2. |
| `-1.20` | Negative sign does not count toward precision; fits. |

For values exceeding the **integer range**, databases usually reject them or report a numeric overflow error. For values with excess fractional digits, some databases **round**, while others fail or depend on strict system modes. Do not rely on driver/database auto-handling because financial results become hard to control.

In Java, checking before writing produces clearer error messages. Example:

```java
public static BigDecimal normalizeMoney(BigDecimal value) {
    if (value == null || value.signum() < 0) {
        throw new IllegalArgumentException("Invalid monetary amount");
    }

    BigDecimal normalized =
            value.setScale(2, RoundingMode.UNNECESSARY);

    if (normalized.precision() > 15) {
        throw new IllegalArgumentException(
                "Amount exceeds DECIMAL(15,2) range");
    }

    return normalized;
}
```

`setScale(2, UNNECESSARY)` here actively rejects values that would require rounding; `precision()` after normalization is a way to check the digit count for standard decimal values. When building real systems, add boundary tests, type handling, negative-number rules, and domain-specific edge cases.

## 8. `@Column(columnDefinition)` and Portability

You can request a specific SQL type:

```java
@Column(
    name = "amount",
    columnDefinition = "NUMERIC(19,4)"
)
private BigDecimal amount;
```

Differences:

- `precision` / `scale` describe the numeric attribute using **standard JPA metadata**, allowing the dialect to generate SQL suited to each database.
- `columnDefinition` supplies a raw SQL string used for the column when the provider generates DDL. This string may be database-dependent, reduce portability, and even conflict with other metadata.

**Prefer `precision` / `scale`** if you only need an exact decimal column. Use `columnDefinition` when there is a clear technical reason, such as wanting a database-specific SQL type that standard JPA metadata does not express properly. If the database does not support that exact SQL type, schema generation will fail.

`@Column(length = ...)` applies primarily to string/binary columns per the specification, **not for limiting decimal digit counts**. When bounding numeric magnitude, choose appropriate precision, scale, and validation.

## 9. `BigInteger` and Integers Beyond 64 Bits

`BigInteger` holds integers of arbitrary magnitude on the Java side, useful when values exceed `Long.MAX_VALUE`:

```java
import java.math.BigInteger;

BigInteger value =
        new BigInteger("123456789012345678901234567890");
```

In an entity you can declare:

```java
@Column(name = "external_counter", precision = 30, scale = 0)
private BigInteger externalCounter;
```

The intent here is a `NUMERIC(30,0)` column or equivalent. Keep in mind:

- `BigInteger` has no fractional part; `scale = 0` expresses the intent to store an exact integer.
- The provider/dialect must support mapping `BigInteger` to a suitable SQL numeric type; verify the actual schema.
- `BigInteger` can be huge in Java, whereas the SQL column is bounded by `precision` and the database's maximum limits.
- If data only needs 64-bit range, `Long` and `BIGINT` are usually simpler.

Be careful when converting:

```java
BigInteger huge = new BigInteger("12345678901234567890");

// Checks range overflow; throws ArithmeticException if it does not fit:
long result = huge.longValueExact();
```

Methods such as `longValue()` or `intValue()` can **discard high-order bits**, causing silent data loss. When converting a `BigDecimal` to an integer, use `toBigIntegerExact()` or `longValueExact()` if you need to reject any fractional part or overflow.

## 10. Practicing Persistence and Querying of Numeric Attributes

### 10.1. Saving Integers and `BigDecimal` Using a Resource-Local Transaction

Suppose an `EntityManagerFactory emf` has been created from a `RESOURCE_LOCAL` persistence unit and the `Product` entity from section 5 is registered:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Product product = new Product(
                25,
                new BigDecimal("1299000.00"),
                new BigDecimal("1.250"),
                new BigDecimal("0.075000")
        );

        em.persist(product);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
} finally {
    em.close();
}
```

Meaningful values:

- Stock **25**: `Integer`, expected to be stored in `INTEGER`.
- Unit price **1,299,000.00**: `BigDecimal`, expected to be stored in `DECIMAL(15,2)`.
- Weight **1.250 kg**: `BigDecimal`, expected to be stored in `DECIMAL(12,3)`.
- Discount **0.075000 = 7.5%**: `BigDecimal`, expected to be stored in `DECIMAL(7,6)`.

Do not construct money from binary floating-point numbers and pass them straight into constructors when exact currency amounts are required. `new BigDecimal("1299000.00")` states the decimal value explicitly.

### 10.2. JPQL and `BigDecimal` Parameters

Query products priced at least 100,000:

```java
List<Product> products = em.createQuery(
        "SELECT p FROM Product p WHERE p.unitPrice >= :minimum",
        Product.class
    )
    .setParameter("minimum", new BigDecimal("100000.00"))
    .getResultList();
```

JPQL uses the **entity attribute name** `unitPrice`, not the SQL column name `unit_price`. The provider is responsible for generating SQL and binding the parameter to the appropriate JDBC type.

Avoid string concatenation to build input numeric literals:

```java
// Avoid:
String jpql = "SELECT p FROM Product p WHERE p.unitPrice >= "
        + userInput;
```

Use parameter binding to preserve types, avoid syntax/locale-dependent issues, and reduce injection risks.

### 10.3. Aggregate Operations on Numeric Types

JPA supports aggregates such as `SUM`, `AVG`, and `COUNT`. Example:

```java
BigDecimal totalPrice = em.createQuery(
        "SELECT SUM(p.unitPrice) FROM Product p",
        BigDecimal.class
).getSingleResult();
```

Per JPQL rules, `SUM` on a `BigDecimal` attribute returns `BigDecimal`; `SUM` on integer attributes typically uses `Long`; `COUNT` returns `Long`. On an empty dataset or when all values are null, aggregates other than `COUNT` can return `null`. Think carefully about business meaning before summing or averaging; this aggregate sums **listed prices per row**, without multiplying by quantity, so it does not automatically represent total inventory value.

Some arithmetic expressions in SQL/JPQL may cause the database to compute precision and scale for **intermediate results** using its own rules. Especially when multiplying or dividing multiple `DECIMAL` columns, verify the expression's output type and precision rather than assuming the result retains the exact scale of a source column.

## 11. Changing Precision/Scale on a Running Database

Suppose the `products` table currently has:

```sql
unit_price DECIMAL(10, 2)
```

Over time, business needs to support larger prices and wants to switch to `DECIMAL(15, 2)`.

Merely changing the entity from:

```java
@Column(precision = 10, scale = 2)
private BigDecimal unitPrice;
```

to:

```java
@Column(precision = 15, scale = 2)
private BigDecimal unitPrice;
```

**does not guarantee the actual column in the database will change** when the application starts. Whether schemas are created or updated depends on the provider's schema management mode and the database; in production environments, use controlled migrations such as Flyway, Liquibase, or reviewed SQL scripts.

When changing the schema:

1. **Increasing precision, keeping scale:** typically expands the integer range, though column type/dialect and storage impact still need checking.
2. **Decreasing precision:** may cause existing values to no longer fit in the column.
3. **Decreasing scale:** risks rounding, loss of decimal data, or conversion errors.
4. **Increasing scale while keeping precision:** **reduces the number of integer digits**; for example, `DECIMAL(10,2)` has 8 integer digits whereas `DECIMAL(10,4)` leaves only 6.
5. **Changing integer type to decimal or vice versa:** review ranges, conversions, queries, indexes, validation, and corresponding Java code.

A practical migration workflow requires checking existing data, deciding how out-of-range values are handled, testing on a data copy, and deploying according to system plans. Never use `drop-and-create` on a database whose data must be preserved.

## 12. Common Pitfalls and How to Avoid Them

| Situation | Cause / Resolution |
|---|---|
| Declaring `BigDecimal` yet omitting precision/scale for monetary prices | Provider picks unpredictable defaults; explicitly declare `@Column(precision = ..., scale = ...)` per business range. |
| Interpreting `precision = 12` as 12 integer digits when `scale = 2` | Max integer part is typically only `12 - 2 = 10` digits. |
| Using `double` to store money | Binary floating-point cannot represent all decimal fractions accurately; use `BigDecimal`. |
| Using `new BigDecimal(0.1)` | Converts binary float value into a long decimal; use a string or `BigDecimal.valueOf`. |
| Calling `setScale(2)` on values with more than two significant decimal places | If rounding is needed without specifying a mode, Java throws `ArithmeticException`; pick a rounding policy or reject input. |
| Assuming `flush()` means data is durably saved | Flush is not commit; the transaction can still roll back or fail on commit. |
| Out-of-range values left to database handling alone | Validate bounds at business/validation layers while keeping DB constraints, clarifying whether to round or reject. |
| Using `@Column(length = 20)` to increase numeric digit count | `length` does not control precision of numeric columns; use `precision` and `scale`. |
| Changing annotations alone and expecting production schema to update | Use migrations and audit existing data; annotations do not replace schema migrations. |
| Using `BigDecimal.equals()` to compare money | `10.0` and `10.00` differ in scale so `equals()` returns `false`; use `compareTo()` for mathematical value comparison. |
| Using `Integer` for counters that can exceed ~2.1 billion | Java/SQL column type lacks range; choose `Long` or an appropriate type. |
| Putting `precision/scale` on `Double` expecting exact decimal math | These attributes target exact numeric decimal columns; use `BigDecimal` when exact decimals are required. |
| Using `DECIMAL(7,6)` to restrict a rate to [0,1] | Decimal definitions do not enforce domain range constraints; add validation or a database `CHECK` constraint. |
| Using `BigDecimal` from an API without knowing units | Data might be percentage `7.5` rather than ratio `0.075`; verify unit/scale from the data contract before saving. |

## 13. How to Choose `precision` and `scale` from Business Requirements

A useful design process:

**Step 1: Identify the quantity.** Is it an integer count, identifier, money, weight, or rate? If integer, prefer integer types; if exact decimal representation is needed, prefer `BigDecimal`.

**Step 2: Determine the maximum supported value.** For example, expected maximum product price does not exceed `9,999,999,999.99`, corresponding to at most **10 integer digits**.

**Step 3: Choose fractional digits according to unit and rounding rules.** For example, money has 2 fractional digits, weight has 3, rates require 6. Do not assume every currency has two decimal places; certain currencies and accounting systems have different requirements.

**Step 4: Calculate precision.** Add max integer digits plus scale:

```text
max integer digits = 10
scale              = 2
precision          = 10 + 2 = 12

=> DECIMAL(12, 2)
=> @Column(precision = 12, scale = 2)
```

**Step 5: Enforce data constraints at the right layers.** Use validation/domain rules to control values, input scale, and rounding; use database constraints to protect data independently of the application.

**Step 6: Verify the actual dialect/schema.** Inspect generated DDL or applied migrations, verify RDBMS limits, and run boundary test cases during deployment/QA. Schema verification is a real-world engineering step that cannot be replaced by merely reading annotations.

### Selection Examples

| Quantity | Sample Value | Recommended Java Type | Recommended SQL Column |
|---|---|---|---|
| Warehouse stock quantity | `1200` | `Integer` | `INTEGER` |
| Large cumulative view count | `8500000000` | `Long` | `BIGINT` |
| Sale price with 2 decimal digits | `1299000.50` | `BigDecimal` | `DECIMAL(15,2)` |
| Weight accurate to 0.001 kg | `1.235` | `BigDecimal` | `DECIMAL(12,3)` |
| Discount rate from 0 to 1, six decimal places | `0.075000` | `BigDecimal` | `DECIMAL(7,6)` |
| Integer exceeding 64 bits | `123456789012345678901234567890` | `BigInteger` | `NUMERIC(30,0)` or larger column if needed |

## 14. Self-Check Questions

**1. With `DECIMAL(12, 3)`, what is the maximum number of integer digits?**

**9 digits**: `12 - 3 = 9`. Total precision is 12, of which 3 digits belong to the fractional part.

**2. Does `@Column(precision = 10, scale = 2)` automatically round a Java `BigDecimal` object to two decimal places?**

No. The annotation is column mapping metadata; the application should normalize or validate the value before saving. How the database handles fractional digits exceeding scale depends on configuration and the RDBMS.

**3. Why should `Double` not be used for monetary prices?**

Because approximate binary values can introduce representation/arithmetic errors with decimal numbers. `BigDecimal` paired with SQL decimal and explicit rounding rules is more appropriate.

**4. Can `10000.00` be stored in `DECIMAL(6,2)`?**

No under standard decimal ranges: the column allows at most **4 integer digits**, whereas `10000` has 5 digits.

**5. Are `@Digits(integer=13, fraction=2)` and `@Column(precision=15, scale=2)` the same?**

They express matching digit limits at **two different layers**. `@Digits` is a validation constraint when integrated and executed; `@Column` is metadata for SQL column mapping.

**6. Should `BigInteger` be used for all integers so they "never overflow"?**

Not necessarily. `BigInteger` in Java has a massive range, yet DB columns still have limits; `Integer` or `Long` is usually easier to use, more storage-efficient, and better suited when business ranges allow.

**7. If 12 integer digits and 4 fractional digits need to be stored, what configuration should be chosen?**

Choose at least `DECIMAL(16,4)`, corresponding to `@Column(precision=16, scale=4)`.

**8. When updating `@Column(precision=...)`, does existing data convert automatically?**

There is no universal guarantee. Check the provider's schema creation/update configuration and use migrations suited to the actual database.

## 15. Summary

To map numbers in JPA according to requirements:

1. Choose **`Integer`/`Long`** for integers within standard ranges, **`BigInteger`** for very large integers, **`BigDecimal`** for decimals requiring exact base-10 precision, and **`Float`/`Double`** for quantities tolerating binary approximation error.
2. For SQL `DECIMAL(p,s)`, remember **`precision = total digits`**, **`scale = fractional digits`**, and **`max integer digits = p - s`**.
3. Declare **`@Column(precision, scale)`** on exact decimal attributes like `BigDecimal` to state schema intent clearly.
4. Handle **rounding rules, validation, value ranges, and transactions** at the appropriate layers; mapping metadata does not replace business rules or database constraints.
5. Verify the column structure actually used by the provider and dialect, especially when data requires portability across RDBMSs or when schemas already exist.

Mastering the relationship **Java type ↔ JDBC/provider ↔ SQL type**, together with calculating `precision` and `scale`, helps prevent subtle arithmetic bugs in JPA applications—especially in financial and high-precision data.
