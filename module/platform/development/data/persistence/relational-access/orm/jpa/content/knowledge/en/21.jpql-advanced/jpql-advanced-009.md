# Choosing String, Numeric, and Date/Time Functions by JPQL Specification Version

## 1. Why Check the Jakarta Persistence Version Before Writing JPQL Functions?

In JPA, **JPQL** (*Java/Jakarta Persistence Query Language*) queries **mapped entities and attributes**, not table names directly like raw SQL. Beyond filtering, joining, and sorting, JPQL supports **function expressions** to manipulate strings, numbers, and date/time values right inside queries.

For example, a sales application needs to:

- Search customers case-insensitively.
- Round monetary amounts, compute differences, or classify orders by amount.
- Extract year/month from order placement timestamps.
- Display the first three characters of an order code.
- Filter orders placed today.
- Normalize a code containing spaces and hyphens.

A developer accustomed to SQL might write:

```sql
-- This is a dialect-dependent SQL example, not portable JPQL.
SELECT DATE_TRUNC('month', placed_at), SUM(total_amount)
FROM sales_orders
GROUP BY DATE_TRUNC('month', placed_at);
```

and copy `DATE_TRUNC` verbatim into JPQL. The query may run on one provider/database yet **is not guaranteed portable by the JPA specification**.

Another example:

```sql
SELECT ROUND(o.totalAmount, 2)
FROM SalesOrder o
```

In **Jakarta Persistence 3.1 and later**, `ROUND` is a **standardized** numeric function in JPQL. In earlier versions, a provider might support it as an extension, but it was not guaranteed by the older specification.

Similarly, the expression:

```sql
SELECT REPLACE(o.code, '-', '')
FROM SalesOrder o
```

only became a **standard JPQL** string function in **Jakarta Persistence 3.2**. Running on 3.0/3.1, a specific provider might accept it, yet it is not portable under that specification level.

**Lesson objective:** know **which functions are guaranteed by which specification**, choose syntax suited to your actual version, distinguish provider/database extensions from standard JPQL, and know when to move transformations to Java, the Criteria API, native SQL, or `FUNCTION(...)`.

---

## 2. Three Compatibility Layers to Verify

A query succeeding depends simultaneously on at least three layers:

```text
Java Application
  |
  | Which syntax and functions do JPQL / Criteria API use?
  v
JPA / Jakarta Persistence Specification Version
  |
  | Which standard features + extensions does the provider implement?
  v
Provider: Hibernate / EclipseLink / ...
  |
  | Which DB expressions does the SQL dialect translate to?
  v
Database: PostgreSQL / MySQL / Oracle / H2 / ...
```

Do not conflate:

1. **Specification**: defines the minimum portable language and API contract.
2. **Provider**: parses JPQL/Criteria, translates ASTs to SQL, and may support extra extension functions.
3. **Database/dialect**: executes the final SQL, with its own data type rules, collation, timezones, rounding, and index behavior.

An important example: a modern provider might support `ROUND` even if the project declares an older persistence API. That **does not turn `ROUND` into a standard function of the older JPA version**.

Conversely, merely adding the `jakarta.persistence-api:3.2` dependency does not guarantee your provider implements all of JPQL 3.2 or that your database dialect supports the required expression.

### 2.1. API Version and Provider Version Must Be Compatible

Three separate questions:

- Which **API** does the project compile against: `javax.persistence` or `jakarta.persistence`, version 3.0, 3.1, or 3.2?
- Which **provider version** is running, and does it declare support for that specification level?
- Does the **database/dialect** execute it and return the expected data types?

Provider documentation may describe **HQL** or an extended query language; not all such features belong to standard JPQL. An HQL pattern running on Hibernate **is not automatically portable JPQL** on EclipseLink.

## 3. Key Specification Milestones to Remember

| Version | Characteristics for String/Numeric/Date-Time Functions | Selection Rule |
|---|---|---|
| **JPA 2.2** (`javax.persistence`) | Classic string/numeric/date-time set: `CONCAT`, `SUBSTRING`, `TRIM`, `LOWER`, `UPPER`, `LENGTH`, `LOCATE`, `ABS`, `SQRT`, `MOD`, `CURRENT_DATE`, `CURRENT_TIME`, `CURRENT_TIMESTAMP`; plus `FUNCTION` for DB functions. | Use the basic set when targeting legacy stacks. |
| **Jakarta Persistence 3.0** (`jakarta.persistence`) | Primarily shifts namespace from `javax.persistence` to `jakarta.persistence`; foundational JPQL functions largely inherit JPA 2.2. | **Do not assume** all new 3.1 functions exist just because you moved to `jakarta`. |
| **Jakarta Persistence 3.1** | Adds `CEILING`, `EXP`, `FLOOR`, `LN`, `POWER`, `ROUND`, `SIGN`; `LOCAL DATE`, `LOCAL TIME`, `LOCAL DATETIME`; `EXTRACT`. Criteria API adds matching methods for math and local date/time. | Can adopt the new math and time functions as **standard functions**. |
| **Jakarta Persistence 3.2** | Adds `REPLACE`, `LEFT`, `RIGHT`, string concatenation operator `||`, `CAST`; Criteria API expands correspondingly, adding `extract(...)` and several overloads. | Gains standard choices for string manipulation and casting; still verify dialect/type semantics. |
| **Jakarta Persistence 4.0 (in development)** | Drafts/milestones exist, yet syntax from drafts should not be relied on as a stable-release compatibility commitment. | Clearly separate **released** standards from in-development drafts when setting portability policy. |

As of **November 2026**, **3.2** is a released standard milestone suited for comparing functions in this lesson; version 4.0 has development documentation. When upgrading projects, base choices on the actually deployed API/provider versions rather than inferring from "the newest version online".

### 3.1. Quick Selection Matrix

Legend:

- **Yes** = belongs to the standard function/operator set in that version.
- **No** = not guaranteed by that version; provider extensions may support it.
- **Yes from 3.1/3.2** = present from the noted milestone onward.

| JPQL Function/Expression | JPA 2.2 | Jakarta 3.0 | Jakarta 3.1 | Jakarta 3.2 |
|---|:---:|:---:|:---:|:---:|
| `CONCAT`, `SUBSTRING`, `TRIM`, `LOWER`, `UPPER` | Yes | Yes | Yes | Yes |
| `LENGTH`, `LOCATE` | Yes | Yes | Yes | Yes |
| `ABS`, `SQRT`, `MOD` | Yes | Yes | Yes | Yes |
| `SIZE`, `INDEX` | Yes | Yes | Yes | Yes |
| `CURRENT_DATE`, `CURRENT_TIME`, `CURRENT_TIMESTAMP` | Yes | Yes | Yes | Yes |
| `FUNCTION('db_function', ...)` | Yes | Yes | Yes | Yes |
| `CEILING`, `FLOOR`, `ROUND` | No | No | Yes | Yes |
| `POWER`, `EXP`, `LN`, `SIGN` | No | No | Yes | Yes |
| `LOCAL DATE`, `LOCAL TIME`, `LOCAL DATETIME` | No | No | Yes | Yes |
| `EXTRACT(... FROM ...)` | No | No | Yes | Yes |
| `REPLACE`, `LEFT`, `RIGHT` | No | No | No | Yes |
| String operator `||` | No | No | No | Yes |
| `CAST(... AS STRING/INTEGER/LONG/FLOAT/DOUBLE)` | No | No | No | Yes |

**Note:** `COUNT`, `SUM`, `AVG`, `MIN`, `MAX` are long-standing **aggregate functions**, not new numeric functions introduced in 3.1. Likewise, `CASE`, `COALESCE`, and `NULLIF` construct conditional value expressions rather than being new 3.2 string functions.

### 3.2. Do Not Use Package Name as Sole Proof

`import jakarta.persistence.EntityManager;` only shows the application uses the Jakarta namespace. It does not indicate whether the provider implements JPQL 3.0, 3.1, or 3.2.

Example:

```java
import jakarta.persistence.EntityManager;
```

In a project implementing only Jakarta Persistence 3.0, `REPLACE(...)` is still not standard syntax at specification level 3.0.

---

## 4. Sample Entity and Data

For consistent illustration, use a `SalesOrder` entity with customer name, order code, amount, and creation time.

```java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.Objects;

@Entity
@Table(name = "sales_orders")
public class SalesOrder {

    public enum Status {
        DRAFT, PAID, CANCELLED
    }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true,
            length = 40)
    private String code;

    @Column(name = "customer_name", nullable = false, length = 150)
    private String customerName;

    @Column(name = "total_amount", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "placed_at", nullable = false)
    private LocalDateTime placedAt;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 16)
    private Status status;

    protected SalesOrder() {
        // No-arg constructor for JPA.
    }

    public SalesOrder(
            String code,
            String customerName,
            BigDecimal totalAmount,
            LocalDateTime placedAt,
            Status status
    ) {
        this.code = Objects.requireNonNull(code).trim();
        this.customerName = Objects.requireNonNull(customerName).trim();
        this.totalAmount = Objects.requireNonNull(totalAmount);
        this.placedAt = Objects.requireNonNull(placedAt);
        this.status = Objects.requireNonNull(status);

        if (this.code.isEmpty() || this.customerName.isEmpty()
                || totalAmount.signum() < 0) {
            throw new IllegalArgumentException(
                "Invalid order data"
            );
        }
    }

    public Long getId() {
        return id;
    }

    public String getCode() {
        return code;
    }

    public String getCustomerName() {
        return customerName;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public LocalDateTime getPlacedAt() {
        return placedAt;
    }

    public Status getStatus() {
        return status;
    }
}
```

An illustrative SQL schema:

```sql
CREATE TABLE sales_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(40) NOT NULL UNIQUE,
    customer_name VARCHAR(150) NOT NULL,
    total_amount DECIMAL(15, 2) NOT NULL,
    placed_at TIMESTAMP NOT NULL,
    status VARCHAR(16) NOT NULL
);
```

Data table for reasoning:

| Code | Customer Name | Amount | Placed At | Status |
|---|---|---:|---|---|
| `SO-2026-001` | `  An  ` | 120000.50 | 2026-10-30 09:15:00 | PAID |
| `SO-2026-002` | `Bình` | 250000.00 | 2026-10-31 22:30:00 | PAID |
| `SO-2026-003` | `chi` | 75000.25 | 2026-11-01 00:05:00 | DRAFT |
| `SO-2026-004` | `Dũng` | 0.00 | 2026-11-02 14:20:00 | CANCELLED |

The first row's name has spaces to illustrate `TRIM`; the entity constructor above includes a trim step, so seeding via that constructor normalizes names before saving. To test `TRIM` accurately against whitespace stored in the DB, fixtures must deliberately seed raw data or use a separate migration; **do not confuse illustrative table data with a guarantee that the constructor preserves spaces**.

All JPQL below uses `SalesOrder`, `code`, `customerName`, `totalAmount`, `placedAt`, and `status` as **entity and property names**, never `sales_orders` or `placed_at` directly inside JPQL queries.

## 5. Basic String Functions: Portable Since JPA 2.2

### 5.1. `LOWER` and `UPPER`

```sql
SELECT o
FROM SalesOrder o
WHERE LOWER(o.customerName) = LOWER(:name)
```

Java:

```java
List<SalesOrder> orders = em.createQuery(
    """
    SELECT o
    FROM SalesOrder o
    WHERE LOWER(o.customerName) = LOWER(:name)
    """,
    SalesOrder.class
)
.setParameter("name", "AN")
.getResultList();
```

`LOWER` and `UPPER` are long-standing standards. They convert case according to database collation/locale semantics, which does not always match `String.toLowerCase(Locale.ROOT)` in Java identically.

If the application requires accent-insensitive search, special Unicode normalization, or languages with complex case-folding rules, `LOWER` alone is not a guarantee of uniform matching.

### 5.2. `TRIM`

Typical syntaxes:

```sql
SELECT TRIM(o.customerName)
FROM SalesOrder o
```

```sql
SELECT TRIM(BOTH FROM o.customerName)
FROM SalesOrder o
```

```sql
SELECT TRIM(LEADING FROM o.customerName)
FROM SalesOrder o
```

```sql
SELECT TRIM(TRAILING FROM o.customerName)
FROM SalesOrder o
```

When no trim character is specified, space is the default; if `LEADING`/`TRAILING` is omitted, `BOTH` is default. You can also specify **one character** to strip using standard syntax:

```sql
SELECT TRIM(BOTH '-' FROM o.code)
FROM SalesOrder o
```

`TRIM` removes characters from **the start/end**; it does not remove hyphens in the middle of a string. To replace all hyphens, `REPLACE` is the standard choice from 3.2.

### 5.3. `CONCAT`

```sql
SELECT CONCAT(o.code, ' - ', o.customerName)
FROM SalesOrder o
```

`CONCAT` concatenates string expressions. Standard syntax in later specifications allows two or more arguments; when supported at the target specification level, multiple arguments work as shown above.

For legacy stacks with restricted providers or simplicity:

```sql
SELECT CONCAT(CONCAT(o.code, ' - '), o.customerName)
FROM SalesOrder o
```

This nests concatenation using only two arguments at a time.

If an argument can be `NULL`, do not assume every database concatenates null as an empty string. To state fallback values explicitly:

```sql
SELECT CONCAT(o.code, COALESCE(o.customerName, ''))
FROM SalesOrder o
```

`COALESCE` selects the first non-null expression, though DBMS null/type rules still apply.

### 5.4. `SUBSTRING`

```sql
SELECT SUBSTRING(o.code, 1, 2)
FROM SalesOrder o
```

With `code = 'SO-2026-001'`, the result is `SO`.

Syntax:

```text
SUBSTRING(string, start_position [, length])
```

- **The first position is 1**, not 0 as in Java's `String.substring`.
- The third parameter is **length**, not endIndex.
- The length parameter can be omitted in current standard syntax, taking characters from start_position to the end of the string.

Example:

```sql
SELECT SUBSTRING(o.code, 4, 4)
FROM SalesOrder o
```

With `SO-2026-001`, starting at position 4 and taking 4 characters yields `2026`.

**Familiar mistake:**

```sql
-- Wrong intent if wanting four characters starting at position 4:
SUBSTRING(o.code, 4, 8)
```

Parameter `8` does not mean "up to position 8"; it means "take 8 characters".

### 5.5. `LENGTH`

```sql
SELECT o
FROM SalesOrder o
WHERE LENGTH(o.code) > 10
```

`LENGTH` returns the character count of a string as an integer query type. Do not equate character length with UTF-8 byte count: a single Unicode character can occupy multiple bytes.

### 5.6. `LOCATE`: Easily Swapped Argument Order

JPQL syntax:

```text
LOCATE(search_string, source_string [, start_position])
```

Example:

```sql
SELECT LOCATE('-', o.code)
FROM SalesOrder o
```

With `SO-2026-001`, the first hyphen is at **position 3**, so the value is 3.

Specifically:

- `LOCATE` **returns 0 if not found**.
- Default start position is **1**.
- Order is **needle first, haystack second** in JPQL.
- Parameter order differs from some Criteria API methods or provider-specific SQL functions.

Example filtering codes containing a hyphen:

```sql
SELECT o
FROM SalesOrder o
WHERE LOCATE('-', o.code) > 0
```

If you only need prefix/suffix pattern matching, `LIKE` can be easier to read; for plain equality, use `=` or `LOWER` as required.

### 5.7. `LIKE` Is Not a Function, Yet Frequently Accompanies String Processing

```sql
SELECT o
FROM SalesOrder o
WHERE LOWER(o.customerName) LIKE :pattern
```

```java
.setParameter("pattern", "%an%")
```

Notes:

- `%` matches any sequence of characters.
- `_` matches any single character.
- If user input is used as a **literal search**, escape wildcards rather than accidentally turning input into a pattern.
- Parameterizing queries avoids injecting JPQL syntax from user data; never concatenate untrusted input into query strings.

Do not use `FUNCTION('lower', ...)` when standard `LOWER` already meets the need.

## 6. New String Functions in Jakarta Persistence 3.2

Jakarta Persistence 3.2 added functions already familiar across many SQL dialects that **previously were not part of portable core JPQL**.

### 6.1. `REPLACE`

```sql
SELECT REPLACE(o.code, '-', '')
FROM SalesOrder o
```

With `SO-2026-001` → `SO2026001`.

Three arguments:

```text
REPLACE(source_string, search_string, replacement_string)
```

It replaces **all occurrences** of the search string per defined semantics, unlike `TRIM` which only affects both ends.

Usage:

```sql
SELECT o
FROM SalesOrder o
WHERE REPLACE(o.code, '-', '') = :normalizedCode
```

However, filtering with a function over a column can prevent an ordinary index on `order_code` from being used effectively. If normalized codes are searched frequently, consider storing a separate `normalizedCode` column with an appropriate unique constraint/index.

### 6.2. `LEFT` and `RIGHT`

```sql
SELECT LEFT(o.code, 2)
FROM SalesOrder o
```

```sql
SELECT RIGHT(o.code, 3)
FROM SalesOrder o
```

With `SO-2026-001`:

- `LEFT(..., 2)` → `SO`.
- `RIGHT(..., 3)` → `001`.

Before 3.2, extracting a prefix could be written with `SUBSTRING(o.code, 1, 2)`. Extracting a suffix portably without `RIGHT` was harder to read, though `LENGTH` and `SUBSTRING` could be combined when valid positions were ensured.

Conceptual three-character suffix on older stacks:

```sql
SELECT SUBSTRING(o.code, LENGTH(o.code) - 2, 3)
FROM SalesOrder o
WHERE LENGTH(o.code) >= 3
```

The `LENGTH >= 3` guard prevents invalid start positions on short strings. When 3.2 is supported, `RIGHT` expresses intent directly.

### 6.3. String Concatenation Operator `||`

Starting in 3.2, standard JPQL includes the string concatenation operator:

```sql
SELECT o.code || ' - ' || o.customerName
FROM SalesOrder o
```

In older versions, use `CONCAT`:

```sql
SELECT CONCAT(o.code, ' - ', o.customerName)
FROM SalesOrder o
```

**Do not treat the database supporting `||` as proof that JPQL 3.0 supports it.** A provider may accept it as an extension, yet when writing queries that must be portable across providers or adhere to older specifications, `CONCAT` is the safe choice.

### 6.4. `CAST`

Jakarta Persistence 3.2 standardizes certain cast operations:

```sql
SELECT CAST(o.id AS STRING)
FROM SalesOrder o
```

Returns an expression of type `String`.

Suppose a database has a string column containing valid ASCII numeric codes:

```sql
SELECT CAST(o.externalNumericCode AS LONG)
FROM SalesOrder o
```

This example **assumes the entity has a String attribute `externalNumericCode`**, which is not part of the sample `SalesOrder` in section 4.

The minimum cast targets required by 3.2 from providers include:

| From → To | Syntax |
|---|---|
| Scalar expression → String | `CAST(expression AS STRING)` |
| String expression → Integer | `CAST(expression AS INTEGER)` |
| String expression → Long | `CAST(expression AS LONG)` |
| String expression → Float | `CAST(expression AS FLOAT)` |
| String expression → Double | `CAST(expression AS DOUBLE)` |

Do not infer that 3.2 standardizes **every** SQL cast such as `CAST(... AS DECIMAL(18,2))` or `CAST(... AS DATE)`. Some providers/dialects offer extensions, yet the minimum standard does not cover arbitrary SQL target types.

**Beware dirty data:** if a string source holds `'N/A'` and is cast to a number, the database can fail or apply dialect-specific semantics. If you already know a field is numeric, **map it as a numeric Java type from the start** rather than casting strings in every query.

## 7. Basic Numeric Functions: Since JPA 2.2

### 7.1. `ABS`: Absolute Value

```sql
SELECT ABS(o.totalAmount - :expected)
FROM SalesOrder o
```

Usage: obtain the absolute difference between actual and expected amounts.

If `totalAmount = 120000.50` and `expected = 120000.00`, the difference is `0.50`.

`ABS` has been in the standard numeric function set since JPA versions prior to 3.1.

### 7.2. `SQRT`: Square Root

```sql
SELECT SQRT(o.someMetric)
FROM SalesOrder o
```

The example assumes the entity has a non-negative numeric `someMetric`. `SQRT` returns a floating-point result per specification.

Do not apply square root to negative numbers assuming every database returns the same value; out-of-domain behavior/errors vary by database.

### 7.3. `MOD`: Integer Modulo Remainder

```sql
SELECT o
FROM SalesOrder o
WHERE MOD(o.id, 2) = 0
```

Example selecting even-ID orders to illustrate syntax. `MOD` accepts two **integer arguments** per the spec; do not use it directly to compute fractional parts of `BigDecimal`.

Modulo with negative numbers or division by 0 may depend on database semantics/errors; avoid using `MOD` for arithmetic rules outside standard integer domains without testing.

### 7.4. Arithmetic Operators

Arithmetic operators can be used directly in JPQL:

```sql
SELECT o.totalAmount * :taxRate
FROM SalesOrder o
```

```sql
SELECT o
FROM SalesOrder o
WHERE o.totalAmount - :discount >= :minimum
```

Operators `+`, `-`, `*`, `/` and numeric promotion rules did not first appear in 3.1.

Do not confuse **new numeric functions** with basic arithmetic capabilities that existed long before.

## 8. Numeric Functions Added in Jakarta Persistence 3.1

Jakarta Persistence 3.1 expanded the function set for richer numeric processing without calling database-specific functions.

| Function | Meaning | JPQL Example |
|---|---|---|
| `CEILING(x)` | Rounds up to the nearest integer toward +∞. | `CEILING(o.totalAmount)` |
| `FLOOR(x)` | Rounds down to the nearest integer toward -∞. | `FLOOR(o.totalAmount)` |
| `ROUND(x, n)` | Rounds number `x` to precision/scale `n`. | `ROUND(o.totalAmount, 0)` |
| `POWER(x, y)` | Exponentiation `x^y`. | `POWER(o.someScore, 2)` |
| `EXP(x)` | Base `e` exponential function. | `EXP(o.someRate)` |
| `LN(x)` | Natural logarithm. | `LN(o.positiveMetric)` |
| `SIGN(x)` | Sign of number: negative, 0, or positive. | `SIGN(o.totalAmount - :target)` |

`someScore`, `someRate`, and `positiveMetric` are hypothetical attributes for mathematical illustration; the sample `SalesOrder` entity only declares the fields in section 4.

### 8.1. `CEILING` and `FLOOR` Are Not "Nearest Round"

For `x = 12.3`:

```text
CEILING(12.3) = 13
FLOOR(12.3)   = 12
```

For `x = -12.3`:

```text
CEILING(-12.3) = -12
FLOOR(-12.3)   = -13
```

Mnemonic:

- `CEILING` moves toward **+∞**.
- `FLOOR` moves toward **-∞**.

If used in pricing, define rounding policies clearly. `CEILING` is not equivalent to Java's `RoundingMode.HALF_UP`.

### 8.2. `ROUND` Takes Two Arguments

```sql
SELECT ROUND(o.totalAmount, 0)
FROM SalesOrder o
```

The second argument is an integer specifying the precision/scale for rounding per function semantics. For instance, `ROUND(120000.50, 0)` expresses rounding to whole units.

**Caution:** midpoint `x.5` tie-breaking rules, return types, and database/dialect differences must be tested for financial business logic. Do not assume database `ROUND` always matches Java's `BigDecimal.setScale(..., RoundingMode.HALF_EVEN)`.

If a financial system requires identical exact results across environments, it is usually better to define the algorithm, precision, scale, and rounding in Java decimal arithmetic and persist the computed value. Using JPQL `ROUND` for reports can work, but clarify whether it is the business source of truth.

### 8.3. `POWER`, `EXP`, `LN`, and Floating-Point Types

```sql
SELECT POWER(2, 3)
FROM SalesOrder o
```

`POWER(2,3)` equals 8 mathematically, yet per the spec this group of functions has result type rules distinct from ordinary integer multiplication; `POWER`, `EXP`, `LN`, and `SQRT` can return floating-point `Double`.

In high-precision math, floating-point operations carry representation inaccuracies. Especially when handling `BigDecimal`, avoid putting critical interest/currency calculations into floating-point exponentiation if the business requires deterministic decimal algorithms.

`LN` only has real values for positive arguments. `EXP` with large inputs can overflow. Enforce data types and domain checks before sending to SQL.

### 8.4. `SIGN`

```sql
SELECT SIGN(o.totalAmount - :target)
FROM SalesOrder o
```

With `target = 100000`:

- Total less than target → -1.
- Equal to target → 0.
- Greater than target → 1.

In older versions, this can be expressed directly using `CASE WHEN`:

```sql
SELECT CASE
         WHEN o.totalAmount < :target THEN -1
         WHEN o.totalAmount > :target THEN 1
         ELSE 0
       END
FROM SalesOrder o
```

This is a portable fallback where standard `SIGN` is unavailable. If `totalAmount` is nullable, define null handling explicitly before relying on `ELSE 0`; the sample entity declares it NOT NULL.

### 8.5. Choosing Fallbacks When Stuck on JPA 2.2/3.0

| Desired Operation | How to Replace on Older Stacks? | Trade-offs |
|---|---|---|
| `CEILING`/`FLOOR` | Compute in Java when data is small / DB filtering unneeded; or intentional DB function. | Cannot simply substitute integer cast in all cases, especially negative numbers. |
| `SIGN` | `CASE WHEN x < 0 THEN -1 WHEN x > 0 THEN 1 ELSE 0 END`. | Longer, yet readable and portable. |
| `ROUND` | Process decimal in Java or `FUNCTION('round', ...)` if DB supports it. | Must verify rounding semantics. |
| `POWER`/`EXP`/`LN` | Compute in Java or DB-specific function. | Data transfer overhead or dialect lock-in. |

Do not "simulate" a math function using mathematically incorrect expressions merely to avoid upgrading versions. For example, truncation to integer is not equivalent to `FLOOR` for negative numbers.

## 9. `SIZE` and `INDEX`: Collection-Related Functions

Besides numeric attribute functions, JPQL has two functions relating to collections/ordered lists:

### 9.1. `SIZE`

Suppose `Customer` has:

```java
@OneToMany(mappedBy = "customer")
private List<SalesOrder> orders;
```

```sql
SELECT c
FROM Customer c
WHERE SIZE(c.orders) > 3
```

`SIZE` returns the element count in a collection association. If the collection is empty, its value is 0 per the spec.

Do not confuse `SIZE(c.orders)` with `LENGTH(c.name)`:

- `SIZE` measures a **collection**.
- `LENGTH` measures a **string**.

`SIZE` may be implemented by providers via subqueries/counts or other forms. For heavy reporting queries, compare execution plans against `JOIN + GROUP BY`/`EXISTS` as needed.

### 9.2. `INDEX`

`INDEX` is used on the identification variable of an **ordered list with `@OrderColumn`**.

Example:

```java
@OneToMany(mappedBy = "course")
@OrderColumn(name = "position_index")
private List<Student> waitlist;
```

JPQL:

```sql
SELECT s
FROM Course c JOIN c.waitlist s
WHERE INDEX(s) = 0
```

Index values typically start at 0 per order column semantics. `INDEX` is not a function to get the Nth character of a string, and should not be used on a `List` lacking an order column merely because Java collections are indexed.

## 10. Null, `COALESCE`, `NULLIF`, and `CASE` When Calling Functions

JPQL expressions apply null rules. If a function argument is null/unknown, the result usually does not behave like passing a valid string/number.

Example:

```sql
SELECT LOWER(o.customerName)
FROM SalesOrder o
```

If the field were nullable and `null`, do not expect `LOWER` to return `''`. Our demo entity specifies `nullable = false`, though real systems may have legacy data or different mappings.

Some options:

```sql
SELECT LOWER(COALESCE(o.customerName, ''))
FROM SalesOrder o
```

`COALESCE` returns the first non-null expression.

```sql
SELECT NULLIF(o.code, '')
FROM SalesOrder o
```

`NULLIF` returns null if both expressions are equal.

```sql
SELECT CASE
         WHEN o.totalAmount IS NULL THEN 0
         ELSE o.totalAmount
       END
FROM SalesOrder o
```

With `CASE`, ensure consistent result types. Do not mix `String`, `Double`, and `BigDecimal` across branches when a DTO constructor expects a specific type.

### 10.1. `COUNT` and `SUM` Do Not Share the Same Null Behavior

Suppose a group has no matching numeric values:

- `COUNT(expression)` returns count, which can be 0.
- `SUM(expression)` can return null when there are no values to sum.

To display 0:

```sql
SELECT COALESCE(SUM(o.totalAmount), 0)
FROM SalesOrder o
WHERE o.status = :status
```

If the expected result is `BigDecimal`, check type inference/DTO constructors when using literal `0`. Mapping null to `BigDecimal.ZERO` in Java avoids relying on subtle provider type promotions.

---

## 11. Classic Date/Time Functions: `CURRENT_DATE`, `CURRENT_TIME`, `CURRENT_TIMESTAMP`

In JPA 2.2/3.0, JPQL provides the trio:

```sql
SELECT CURRENT_DATE
FROM SalesOrder o
```

```sql
SELECT CURRENT_TIME
FROM SalesOrder o
```

```sql
SELECT CURRENT_TIMESTAMP
FROM SalesOrder o
```

These functions obtain the current date/time from the **database server** (and corresponding session/SQL rules), not necessarily from the JVM's `Clock.systemDefaultZone()`.

According to the spec, result types:

| Expression | Result Java Type |
|---|---|
| `CURRENT_DATE` | `java.sql.Date` |
| `CURRENT_TIME` | `java.sql.Time` |
| `CURRENT_TIMESTAMP` | `java.sql.Timestamp` |

Note `CURRENT_DATE` is a keyword/function without mandatory parentheses in standard JPQL syntax. Do not equate it with `LocalDate.now()` without considering timezones.

### 11.1. Filtering Data Before the Current Time

```sql
SELECT o
FROM SalesOrder o
WHERE o.placedAt <= CURRENT_TIMESTAMP
```

This conveys the query idea. However, in our demo entity `placedAt` is `LocalDateTime`, whereas `CURRENT_TIMESTAMP` returns `java.sql.Timestamp` per the spec. Direct comparison support and type inference must be tested on your provider/version; for new designs using `java.time`, prefer `LOCAL DATETIME` from 3.1 or passing `LocalDateTime` via parameter.

Do not hide Java temporal type mismatch risks just because the SQL backend stores both as TIMESTAMP.

### 11.2. Do "Current" Functions Depend on Timezone?

Possibly. Important distinctions:

- The JVM has a default timezone.
- The JDBC driver has conversion rules for temporal values.
- The database session/server has a timezone.
- `TIMESTAMP WITHOUT TIME ZONE` columns do not store an instant/timezone.
- Timezone-aware columns or UTC-storing apps need clear conventions.

"Orders placed today" depends on **the day in the business timezone**, not merely the server OS clock.

## 12. `LOCAL DATE`, `LOCAL TIME`, `LOCAL DATETIME` Since 3.1

Jakarta Persistence 3.1 added current-time functions aligned with `java.time`:

```sql
SELECT LOCAL DATE
FROM SalesOrder o
```

```sql
SELECT LOCAL TIME
FROM SalesOrder o
```

```sql
SELECT LOCAL DATETIME
FROM SalesOrder o
```

Result table:

| JPQL 3.1+ Expression | Java Type |
|---|---|
| `LOCAL DATE` | `java.time.LocalDate` |
| `LOCAL TIME` | `java.time.LocalTime` |
| `LOCAL DATETIME` | `java.time.LocalDateTime` |

**Very important syntax detail:** per the spec, write **`LOCAL DATE`** with a space, do not change it to `LOCAL_DATE` just because many SQL dialects use underscores.

Example:

```java
LocalDate dbToday = em.createQuery(
    "SELECT LOCAL DATE FROM SalesOrder o",
    LocalDate.class
)
.setMaxResults(1)
.getSingleResult();
```

Careful with that pattern: because `FROM SalesOrder o` may have **0 rows**, `getSingleResult()` can throw `NoResultException` even though the date expression makes sense. If you simply want the database's current date/time independently of entities, consider a one-row native SQL query, an application clock, or a JPQL query tied to an entity guaranteed to exist in the use case.

A more practical example:

```sql
SELECT o
FROM SalesOrder o
WHERE o.placedAt <= LOCAL DATETIME
```

With `LocalDateTime placedAt`, `LOCAL DATETIME` shares the same Java type family and expresses intent more clearly than legacy `CURRENT_TIMESTAMP`. Still, remember it uses the **database clock**, not the application's Clock.

### 12.1. When to Use Java `Clock` Instead of `LOCAL DATETIME`?

When the business requires:

- Deterministic testing at a fixed point in time.
- Synchronizing "now" across multiple calculations in the application layer.
- Enforcing a business timezone.
- Independence from DB server clocks.
- Evaluating conditions across multiple non-DB data sources.

A service can accept a `Clock` and pass the cutoff as a parameter:

```java
LocalDateTime now = LocalDateTime.now(clock);

List<SalesOrder> orders = em.createQuery(
    """
    SELECT o
    FROM SalesOrder o
    WHERE o.placedAt <= :now
    """,
    SalesOrder.class
)
.setParameter("now", now)
.getResultList();
```

`Clock` can be injected in tests. Note `LocalDateTime` carries no timezone: `Clock` must match the exact timezone convention used when storing `placedAt`.

If storing UTC timestamps or `Instant`, prefer parameter types matching the mapping and timezone policy; do not convert arbitrarily through default timezones.

## 13. `EXTRACT` in Jakarta Persistence 3.1

Before 3.1, getting `YEAR` or `MONTH` from a timestamp typically required:

- Provider extensions like `YEAR(...)`.
- DB functions via `FUNCTION(...)`.
- Filtering by time ranges computed in Java.
- Native SQL.

Starting in 3.1, **`EXTRACT`** is standardized:

```sql
SELECT EXTRACT(YEAR FROM o.placedAt)
FROM SalesOrder o
```

```sql
SELECT EXTRACT(MONTH FROM o.placedAt)
FROM SalesOrder o
```

```sql
SELECT EXTRACT(DAY FROM o.placedAt)
FROM SalesOrder o
```

Syntax:

```text
EXTRACT(part FROM datetime_expression)
```

**Do not equate with SQL Server `DATEPART('year', ...)` or PostgreSQL `DATE_TRUNC('month', ...)`**, even though providers may translate the JPQL expression into suitable SQL.

### 13.1. Standardized Parts

| Part | Meaning | Result Shape |
|---|---|---|
| `YEAR` | Calendar year. | Integer. |
| `QUARTER` | Quarter, 1 to 4. | Integer. |
| `MONTH` | Month, starting at 1. | Integer. |
| `WEEK` | ISO-8601 week. | Integer. |
| `DAY` | Day of month, starting at 1. | Integer. |
| `HOUR` | Hour 0 to 23. | Integer. |
| `MINUTE` | Minute 0 to 59. | Integer. |
| `SECOND` | Second, may include fractional part. | Floating-point/decimal number. |
| `DATE` | Date part of datetime. | Date part per temporal mapping. |
| `TIME` | Time-of-day part of datetime. | Time part per temporal mapping. |

Not every temporal type contains every part. For example, `LocalDate` has no `HOUR`, and `LocalTime` has no `YEAR`. The spec does not permit extracting a part that the temporal expression does not contain.

### 13.2. Querying Monthly Total Revenue

```sql
SELECT
    EXTRACT(YEAR FROM o.placedAt),
    EXTRACT(MONTH FROM o.placedAt),
    SUM(o.totalAmount)
FROM SalesOrder o
WHERE o.status = :status
GROUP BY
    EXTRACT(YEAR FROM o.placedAt),
    EXTRACT(MONTH FROM o.placedAt)
ORDER BY
    EXTRACT(YEAR FROM o.placedAt),
    EXTRACT(MONTH FROM o.placedAt)
```

This requires at least **Jakarta Persistence 3.1** for `EXTRACT` to be standard JPQL; the provider and dialect must still support translation and exact data types.

If you are on JPA 2.2/3.0 and your provider accepts `YEAR(o.placedAt)`, that is a provider-specific capability, not portable syntax at level 2.2/3.0.

### 13.3. Extracting Date and Time with `EXTRACT`

```sql
SELECT
    EXTRACT(DATE FROM o.placedAt),
    EXTRACT(TIME FROM o.placedAt)
FROM SalesOrder o
```

This is standard syntax from 3.1. It distinguishes two groups:

- `EXTRACT(YEAR|MONTH|DAY|...)` returns numeric parts.
- `EXTRACT(DATE|TIME)` extracts the date/time part.

Verify Java projection types per mapping and provider when constructing typed DTO queries; do not force temporal results to `java.sql.Date` if entities use `java.time.LocalDate`.

### 13.4. A Note on `WEEK` and Year Boundaries

An ISO-8601 week can start in late December and end in early January. **Week number** and **calendar year** do not automatically form the same concept as **ISO week-based year**.

If reporting by ISO week and ISO year, define how "week-year" is computed explicitly, avoiding blindly combining `EXTRACT(YEAR ...)` with `EXTRACT(WEEK ...)` assuming it always identifies weeks cleanly across year boundaries.

If a use case demands exact ISO week-based year and the JPQL spec lacks a corresponding field, evaluate DB-specific expressions or compute calendar logic in the application layer using a fixed timezone.

## 14. Filtering by Date: Half-Open Ranges Usually Beat Wrapping Columns in Functions

A common requirement:

> Find all orders created on 2026-11-01 in the business timezone.

An easy-to-think-of query in 3.1:

```sql
SELECT o
FROM SalesOrder o
WHERE EXTRACT(DATE FROM o.placedAt) = :targetDate
```

It is concise, yet has two drawbacks:

1. The DB may have to apply a function to **every value in the `placed_at` column**; ordinary indexes on that column may not be used efficiently.
2. With timezone-aware data or local-date rules, the meaning of `DATE` depends on storage and conversion conventions.

A portable approach even on older versions:

```sql
SELECT o
FROM SalesOrder o
WHERE o.placedAt >= :startInclusive
  AND o.placedAt < :endExclusive
```

Java:

```java
LocalDate day = LocalDate.of(2026, 11, 1);

LocalDateTime start = day.atStartOfDay();
LocalDateTime end = day.plusDays(1).atStartOfDay();

List<SalesOrder> orders = em.createQuery(
    """
    SELECT o
    FROM SalesOrder o
    WHERE o.placedAt >= :start
      AND o.placedAt < :end
    """,
    SalesOrder.class
)
.setParameter("start", start)
.setParameter("end", end)
.getResultList();
```

Strengths:

- Does not require 3.1's `EXTRACT`.
- Can utilize an index on `placed_at` more effectively, depending on DB/query plan.
- Does not rely on microsecond/nanosecond precision to compute "end of day".
- Exactly represents the interval **[start of day, start of next day)**.

**However**, with `LocalDateTime`, the example assumes DB timestamps follow the same **local wall-clock convention** as the business day. If storing UTC `Instant` or timezone-aware timestamps, convert **both day boundaries in the business zone** into corresponding instants instead of using zoneless `LocalDateTime`.

### 14.1. Days with DST Are Not Always 24 Hours Long

In a timezone with daylight saving time:

```java
ZoneId businessZone = ZoneId.of("Europe/Berlin");
LocalDate targetDay = LocalDate.of(2026, 3, 29);

Instant from = targetDay
        .atStartOfDay(businessZone)
        .toInstant();

Instant to = targetDay.plusDays(1)
        .atStartOfDay(businessZone)
        .toInstant();
```

The duration between `from` and `to` can differ from 24 hours on clock-change days. If orders store UTC `Instant` and the provider supports the mapping, pass these two `Instant` values as half-open interval parameters.

Do not replace calendar `plusDays(1)` with `plusSeconds(86400)` when computing **a local day** in a DST zone.

### 14.2. Comparing "Today" in the Database vs "Today" for the User

`LOCAL DATE` and `CURRENT_DATE` fetch the current date per the DB; a user in a different timezone from the DB may be on a different date. If reporting by the user's day, **define the timezone at the application boundary** and convert to standard time ranges. Do not blindly rely on the database server's default timezone.

---

## 15. Temporal Types in Entities and Changes in 3.2

`java.time` already played a major role in JPA mappings prior to 3.1. When choosing functions, separate:

1. **The Java type stored by the entity**.
2. **Which JPQL function creates/extracts temporal values**.
3. **How JDBC/dialect maps and compares them**.

Example:

```java
@Column(name = "placed_at")
private LocalDateTime placedAt;
```

`LocalDateTime` carries no timezone. It describes calendar date and time, not a global absolute instant.

### 15.1. Common Temporal Types

| Java Type | Meaning | Considerations |
|---|---|---|
| `LocalDate` | Date without time/zone. | Fits birthdays, calendar dates. |
| `LocalTime` | Time of day without date/zone. | Fits scheduled opening hours. |
| `LocalDateTime` | Local date + time without zone. | Needs timezone policy if representing event instants. |
| `Instant` | Absolute point on the UTC timeline. | Fits audit/event times when provider/DB mapping supports it. |
| `OffsetDateTime` | Date/time with an offset. | Check how the database preserves offsets and compares values. |
| `java.sql.Date/Time/Timestamp` | Legacy JDBC types. | Legacy APIs remain, though 3.2 encourages `java.time` for new code. |

Jakarta Persistence 3.2 added standard support for `java.time.Instant` and `java.time.Year`, while **deprecating** several legacy temporal APIs (such as `Temporal`, `TemporalType`, and `java.sql.Date/Time/Timestamp` for new applications) in favor of `java.time`.

**Supporting mapping a Java type** does not imply JPQL has a matching standard "`CURRENT_INSTANT`" function. Check the JPQL function list separately.

### 15.2. Using the Matching Parameter Type

If the entity field is `LocalDateTime`:

```java
LocalDateTime cutoff = LocalDateTime.of(
    2026, 11, 1, 0, 0
);

List<SalesOrder> result = em.createQuery(
    """
    SELECT o
    FROM SalesOrder o
    WHERE o.placedAt >= :cutoff
    """,
    SalesOrder.class
)
.setParameter("cutoff", cutoff)
.getResultList();
```

Do not arbitrarily convert `cutoff` to `java.util.Date` or `String` when the provider understands the exact Java temporal mapping of the attribute.

### 15.3. Keep Timezone Policies Consistent

A common design:

- Store event timestamps in UTC/`Instant`.
- Compute day/month boundaries in the **business ZoneId**.
- Pass UTC-converted start/end instants to queries.
- Format in the user's zone at the presentation layer.

Another system may intentionally store `LocalDateTime` in the store's timezone, yet the contract must be documented explicitly; you cannot infer timezone from a standalone `LocalDateTime` value.

## 16. Criteria API Equivalents for Foundational Functions

String-based JPQL queries are one option; the **Criteria API** builds typed/dynamic expressions, especially when search criteria vary by input.

Suppose you need case-insensitive filtering on customer name:

```java
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Root;
import java.util.List;
import java.util.Locale;

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<SalesOrder> query =
        cb.createQuery(SalesOrder.class);

Root<SalesOrder> order = query.from(SalesOrder.class);

query.select(order).where(
    cb.equal(
        cb.lower(order.get("customerName")),
        "an"
    )
);

List<SalesOrder> rows = em.createQuery(query).getResultList();
```

`cb.lower(...)` corresponds to JPQL `LOWER`.

Long-standing Criteria API functions:

| JPQL | Common Criteria API |
|---|---|
| `LOWER(x)` | `cb.lower(x)` |
| `UPPER(x)` | `cb.upper(x)` |
| `LENGTH(x)` | `cb.length(x)` |
| `SUBSTRING(x, start, length)` | `cb.substring(x, start, length)` |
| `TRIM(x)` | `cb.trim(x)` |
| `CONCAT(a,b)` | `cb.concat(a,b)` |
| `ABS(x)` | `cb.abs(x)` |
| `SQRT(x)` | `cb.sqrt(x)` |
| `MOD(a,b)` | `cb.mod(a,b)` |
| `CURRENT_DATE` | `cb.currentDate()` |
| `CURRENT_TIME` | `cb.currentTime()` |
| `CURRENT_TIMESTAMP` | `cb.currentTimestamp()` |

**Mind the argument order of `LOCATE`:** JPQL uses `LOCATE(needle, haystack)`; Criteria API `cb.locate(x, pattern)` normally takes **source string first, search pattern second**. For example:

```java
// JPQL: LOCATE('-', o.code)
cb.locate(order.get("code"), "-");
```

Do not copy JPQL's argument order directly into the Criteria API.

## 17. Criteria API Additions by Version

### 17.1. Jakarta Persistence 3.1: Numeric Functions

From 3.1, CriteriaBuilder adds matching methods such as:

```java
cb.ceiling(order.get("totalAmount"));
cb.floor(order.get("totalAmount"));
cb.round(order.get("totalAmount"), 0);
cb.sign(order.get("totalAmount"));
```

Additional methods include `exp`, `ln`, and `power`. Exact generic/type inference depends on Java expression types; in production code, rely on the compiler and typed Criteria API rather than raw `Expression` casts.

Example query selecting orders whose absolute difference from a threshold exceeds a tolerance:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<SalesOrder> query =
        cb.createQuery(SalesOrder.class);

Root<SalesOrder> order =
        query.from(SalesOrder.class);

var diff = cb.diff(
        order.<BigDecimal>get("totalAmount"),
        new BigDecimal("100000.00")
);

query.select(order).where(
    cb.greaterThan(
        cb.abs(diff),
        new BigDecimal("50000.00")
    )
);

List<SalesOrder> result =
        em.createQuery(query).getResultList();
```

`cb.abs` and `cb.diff` existed prior to 3.1; the example illustrates typed numeric expressions, not implying `ABS` is new in 3.1.

### 17.2. Jakarta Persistence 3.1: Local Date/Time

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

var dbDate = cb.localDate();
var dbTime = cb.localTime();
var dbDateTime = cb.localDateTime();
```

These expressions correspond to `LocalDate`, `LocalTime`, and `LocalDateTime`.

Example:

```java
CriteriaQuery<SalesOrder> query =
        cb.createQuery(SalesOrder.class);

Root<SalesOrder> order = query.from(SalesOrder.class);

query.select(order).where(
    cb.lessThanOrEqualTo(
        order.<LocalDateTime>get("placedAt"),
        cb.localDateTime()
    )
);
```

### 17.3. `EXTRACT` in Criteria API: Watch the 3.2 Milestone

An easy point to miss:

- **JPQL `EXTRACT` was standardized in 3.1.**
- **`CriteriaBuilder.extract(...)`** was added in **3.2**.

Therefore, in an application using **Jakarta 3.1**, the JPQL string `EXTRACT(YEAR FROM ...)` is standard, yet do not assume CriteriaBuilder 3.1 has `extract(...)`.

If you need dynamic Criteria with YEAR on 3.1:

- Use `cb.function("...", resultType, ...)` on a verified dialect.
- Or express time boundaries as parameters, which is usually more portable and index-friendly.
- Or move that specific report into a JPQL string query using standard 3.1 `EXTRACT`.

From 3.2, `CriteriaBuilder.extract(...)` can be used with matching temporal field/value types per API version, with proper generic typing. Do not assume it exists in `jakarta.persistence-api:3.1`.

### 17.4. Criteria 3.2 String Functions and Casts

In 3.2, the Criteria API expanded alongside `LEFT`, `RIGHT`, `REPLACE`, `CAST`, and `CONCAT` overloads. If a codebase must remain compatible with 3.1, you cannot use the new methods simply by "importing the right class"—the `CriteriaBuilder` class name is unchanged, yet **older API versions lack the new method signatures**.

When just joining two strings, classic `cb.concat(a,b)` remains broadly compatible.

## 18. `FUNCTION('...')`: Escape Hatch for Database Functions

Since JPA versions prior to 3.1, JPQL has supported calling DB functions:

```text
FUNCTION('database_function_name', arg1, arg2, ...)
```

Example for a database having `DATE_TRUNC`:

```sql
SELECT FUNCTION('date_trunc', 'month', o.placedAt)
FROM SalesOrder o
```

This is **database/dialect-specific**, not a date truncation function guaranteed by standard JPQL across all RDBMSs.

### 18.1. When Does FUNCTION Make Sense?

- The project is pinned to JPA 2.2/3.0, yet the database has an SQL function urgently needed by a use case.
- The database offers extensions like full-text search, regex, JSON, geospatial, or date bucketing.
- The provider lacks a corresponding JPQL function and you do not want to rewrite the whole query in native SQL.
- The report targets a fixed dialect with appropriate integration tests.

Example filtering a code with special characters via a DB function:

```sql
SELECT o
FROM SalesOrder o
WHERE FUNCTION('my_normalize', o.code) = :normalized
```

Requires the database to actually have `my_normalize` or the provider to have matching translation/registry rules.

### 18.2. Three Kinds of Incompatibility to Separate

Suppose:

```sql
WHERE FUNCTION('date_trunc', 'month', o.placedAt) = :bucket
```

You can encounter:

1. **JPQL parsing/type error**: provider does not know the return type or forbids calling the function in that position.
2. **SQL generation error**: provider emits syntax invalid for the dialect.
3. **Database execution error**: function does not exist, argument types mismatch, or DB user lacks permissions.

Having `FUNCTION` syntax in JPA does not guarantee **function names, argument lists, and return types** are portable.

### 18.3. Criteria `cb.function(...)`

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<SalesOrder> query =
        cb.createQuery(SalesOrder.class);

Root<SalesOrder> root = query.from(SalesOrder.class);

// Example assuming database/provider has function my_normalize(String).
var normalized = cb.function(
    "my_normalize",
    String.class,
    root.get("code")
);

query.select(root).where(
    cb.equal(normalized, "SO2026001")
);
```

`String.class` declares the **Java result type** Criteria expects; it does not prove every backend possesses that function.

### 18.4. Never Take Function Names Directly from User Input

User data belongs in **query parameters**. Function names and query syntax are part of **query structure**, and must be chosen from an application-controlled list.

Never write:

```java
String jpql = "SELECT FUNCTION('" + userInput
        + "', o.code) FROM SalesOrder o";
```

with untrusted `userInput`. That risks invalid queries, unintended computational exposure, or injection depending on the provider.

Use a whitelist for allowed operations; pass parameter values via `setParameter(...)`.

### 18.5. When to Use Native SQL Instead of FUNCTION?

Native SQL is better when needing:

- Window functions or SQL constructs unsupported by your JPQL version.
- CTEs/recursive queries or database-specific analytic clauses.
- Complex function return types where native projections are clearer.
- Joins to tables/views unmapped in the entity model.
- Specifically verified query plans.

Trade-off: SQL table/column names, dialect, result mappings, and migration tests must be maintained, losing JPQL portability.

## 19. Database Function or Java Processing?

There is no fixed answer saying "always compute in DB" or "always compute in Java" is best.

| Requirement | Consider DB/JPQL When | Consider Java When |
|---|---|---|
| `LOWER`/`TRIM` for filtering | Filtering across millions of rows, wanting DB to return exact matches. | Normalizing input before persisting to avoid repeated function calls. |
| Currency `ROUND` | Reports using rounding policies verified on the dialect. | Business calculations needing exact precision/scale/rounding with deterministic tests. |
| `EXTRACT(YEAR)` | Grouping reports directly in DB with acceptable query plans. | Only displaying year from a small list of retrieved DTOs. |
| `LOCAL DATETIME` | "Now" must follow the DB clock. | Needing a fake clock / deterministic tests or business timezone. |
| `REPLACE` on identifiers | Ad-hoc data cleanup/reporting. | Normalizing code once on write, storing an indexed normalized field. |
| `POWER/EXP/LN` | Large-scale numerical analysis without exact decimal requirements. | Complex domain algorithms with explicit floating-point policies. |

**A small transformation on a few hundred already-loaded objects** does not merit another SQL query. Conversely, **loading millions of rows to filter in Java** wastes memory. Distinguish **DB filtering/aggregation** from **Java presentation transformation**.

## 20. Indexes and Placing Functions in `WHERE`

A query:

```sql
SELECT o
FROM SalesOrder o
WHERE LOWER(o.customerName) = :search
```

can make it harder for the optimizer to use an ordinary index on `customer_name`, depending on the database. Similarly:

```sql
WHERE EXTRACT(YEAR FROM o.placedAt) = 2026
```

can reduce the usability of an ordinary index on `placed_at`.

Do not equate standard JPQL syntax with automatic optimization.

### 20.1. Solutions for Strings

- Use **collation/case-insensitive indexes** if DB-supported and semantics match.
- Store a normalized field (when normalized search is needed) with clear constraints and update lifecycle.
- Use functional/expression indexes if DB-supported and query expressions match.
- Inspect actual execution plans.

Expression indexes are **SQL dialect-specific**, not something a portable `@Column` annotation creates automatically across every database.

### 20.2. Solutions for Date/Time

Replace:

```sql
WHERE EXTRACT(YEAR FROM o.placedAt) = :year
```

with a half-open range:

```sql
WHERE o.placedAt >= :startOfYear
  AND o.placedAt < :startOfNextYear
```

when **filtering by year** with a known timezone. This is usually clearer and avoids forcing the DB to evaluate a function on every row.

### 20.3. Grouping by Month Still Shows EXTRACT's Value

For reports:

```sql
SELECT EXTRACT(YEAR FROM o.placedAt),
       EXTRACT(MONTH FROM o.placedAt),
       SUM(o.totalAmount)
FROM SalesOrder o
GROUP BY EXTRACT(YEAR FROM o.placedAt),
         EXTRACT(MONTH FROM o.placedAt)
```

grouping in the DB can beat pulling every order into Java to group. Still, compare real performance across row count, indexes, memory, and query plans. **Filtering by range first, then grouping the bounded subset** is often a sound combination.

## 21. Using Functions in `SELECT`, `WHERE`, `GROUP BY`, and `HAVING`

### 21.1. `SELECT`: Computed Projections

```sql
SELECT
    o.code,
    UPPER(o.customerName),
    ROUND(o.totalAmount, 0)
FROM SalesOrder o
```

Requires **3.1** because of `ROUND`; `UPPER` existed earlier.

The result is a tuple/projection, not managed `SalesOrder` entities when only scalar expressions are selected.

### 21.2. `WHERE`: Filtering

```sql
SELECT o
FROM SalesOrder o
WHERE LENGTH(o.code) >= :minimum
  AND ABS(o.totalAmount - :target) <= :tolerance
```

These functions belong to the foundational set, usable in JPA 2.2 when argument types match.

### 21.3. `GROUP BY` and `HAVING`: Grouping and Filtering Groups

Example grouping revenue by year:

```sql
SELECT EXTRACT(YEAR FROM o.placedAt), SUM(o.totalAmount)
FROM SalesOrder o
WHERE o.status = :paid
GROUP BY EXTRACT(YEAR FROM o.placedAt)
HAVING SUM(o.totalAmount) > :minimumRevenue
```

`EXTRACT` requires 3.1; `SUM` and `HAVING` existed earlier.

### 21.4. `ORDER BY`: Mind Version and Expressions

Example:

```sql
SELECT o
FROM SalesOrder o
ORDER BY LOWER(o.customerName)
```

Standard behavior for placing arbitrary scalar expressions in `ORDER BY` was clarified/expanded in 3.2; in older JPQL, `ORDER BY` syntax limits must be checked against the spec/provider. A provider may accept `ORDER BY LOWER(...)` on an older JPA version, yet for strict portability verify against the target standard.

When sorting by complex expressions, a DTO query exposing the expression in `SELECT` or a normalized sort column can reduce ambiguity.

## 22. DTO Constructors and Function Return Types

When using JPQL `SELECT NEW`, the Java constructor must match **the count and data types** of the expressions.

Example DTO:

```java
package com.example.orders;

import java.math.BigDecimal;

public record MonthlyRevenue(
    Integer year,
    Integer month,
    BigDecimal total
) {}
```

JPQL:

```java
List<MonthlyRevenue> rows = em.createQuery(
    """
    SELECT NEW com.example.orders.MonthlyRevenue(
        EXTRACT(YEAR FROM o.placedAt),
        EXTRACT(MONTH FROM o.placedAt),
        SUM(o.totalAmount)
    )
    FROM SalesOrder o
    WHERE o.status = :status
    GROUP BY
        EXTRACT(YEAR FROM o.placedAt),
        EXTRACT(MONTH FROM o.placedAt)
    """,
    MonthlyRevenue.class
)
.setParameter("status", SalesOrder.Status.PAID)
.getResultList();
```

The example requires **3.1** or later, provider support for numeric/temporal results per the spec, and `BigDecimal totalAmount` mapping.

### 22.1. Check Return Types Against the Specification

| Expression | Result Type to Watch |
|---|---|
| `LENGTH`, `LOCATE` | Integer. |
| `MOD`, `SIZE`, `INDEX` | Integer. |
| `SIGN` | Integer. |
| `SQRT`, `EXP`, `LN`, `POWER` | Floating-point/`Double`. |
| `ROUND(x,n)` | Matches numeric type of argument `x` per standard rules. |
| `EXTRACT(YEAR|MONTH|DAY|...)` | Integer (except `SECOND` which is floating/decimal). |
| `LOCAL DATE` | `LocalDate`. |
| `LOCAL TIME` | `LocalTime`. |
| `LOCAL DATETIME` | `LocalDateTime`. |
| `CURRENT_DATE` | `java.sql.Date`. |
| `CURRENT_TIME` | `java.sql.Time`. |
| `CURRENT_TIMESTAMP` | `java.sql.Timestamp`. |
| `CAST(expr AS LONG)` (3.2) | `Long`. |
| `CAST(expr AS STRING)` (3.2) | `String`. |

Do not force every numeric result into `BigDecimal` merely because the source column is decimal; several functions carry **specific return types per the specification**.

### 22.2. `ROUND` and Monetary Calculations

Example:

```java
BigDecimal databaseResult = em.createQuery(
    """
    SELECT ROUND(o.totalAmount, 0)
    FROM SalesOrder o
    WHERE o.id = :id
    """,
    BigDecimal.class
)
.setParameter("id", orderId)
.getSingleResult();
```

In systems using BigDecimal, integration-test the result type and rounding behavior on the deployed provider/database before relying on it for real money.

If the domain rule is `BigDecimal.setScale(0, RoundingMode.HALF_EVEN)`, **do not assume database `ROUND` always applies that exact tie-breaking**.

## 23. A Strategy Usable Across Multiple Versions

When a library must run across different JPA versions, design query APIs for the **lowest required compatibility level**.

### 23.1. String Prefix: Use SUBSTRING Across Versions

If only the first two characters of code are needed:

```sql
SELECT SUBSTRING(o.code, 1, 2)
FROM SalesOrder o
```

Works in JPA 2.2/3.0/3.1/3.2. No need to force 3.2's `LEFT` unless the codebase has already standardized on 3.2 and prefers directness.

### 23.2. Filtering by Year: Use Ranges When EXTRACT Is Unavailable

```java
LocalDateTime start = LocalDateTime.of(
    2026, 1, 1, 0, 0
);
LocalDateTime end = LocalDateTime.of(
    2027, 1, 1, 0, 0
);

List<SalesOrder> orders = em.createQuery(
    """
    SELECT o FROM SalesOrder o
    WHERE o.placedAt >= :from
      AND o.placedAt < :to
    """,
    SalesOrder.class
)
.setParameter("from", start)
.setParameter("to", end)
.getResultList();
```

This avoids `EXTRACT` and is more index-friendly for filtering. When needing **GROUP BY year** right in the DB, 3.1's `EXTRACT` holds its own value.

### 23.3. Concatenation: CONCAT Instead of `||`

```sql
SELECT CONCAT(o.code, o.customerName)
FROM SalesOrder o
```

to support versions prior to 3.2.

### 23.4. `SIGN`: Use CASE When Supporting JPA 2.2

```sql
SELECT CASE
         WHEN o.totalAmount > :target THEN 1
         WHEN o.totalAmount < :target THEN -1
         ELSE 0
       END
FROM SalesOrder o
```

No function extensions required.

### 23.5. `REPLACE`: Consider Normalizing at Write Time

If `-` must be stripped from order codes across all versions, it is often better to enforce a normalization rule in the application:

```java
public static String normalizeOrderCode(String code) {
    return code.replace("-", "").trim();
}
```

and store/query an indexed normalized field if searched often. `REPLACE` in 3.2 suits transformations on existing DB data; not every use case needs normalization logic pushed down into SQL.

## 24. Concrete Decision Matrix by Business Requirement

| Requirement | Minimum Standard JPQL Version | Formulation / Fallback |
|---|---|---|
| Case-insensitive name search | Classic JPA | `LOWER(name) = LOWER(:name)`. |
| First two characters | Classic JPA | `SUBSTRING(code, 1, 2)`; 3.2 has `LEFT(code, 2)`. |
| Last three characters | 3.2 for `RIGHT` | Older stacks consider `SUBSTRING` + `LENGTH` with guard. |
| Remove all hyphens | 3.2 for `REPLACE` | Older stacks use Java normalization or intentional `FUNCTION`. |
| Concatenate fields | Classic JPA | `CONCAT`; 3.2 adds `||`. |
| String length/position | Classic JPA | `LENGTH`, `LOCATE`. |
| Absolute value/sqrt/mod | Classic JPA | `ABS`, `SQRT`, `MOD`. |
| Rounding/power/log | 3.1 | `ROUND`/`POWER`/`LN`; older stacks use Java or DB functions. |
| Classify negative/0/positive | 3.1 for `SIGN` | Older stacks use `CASE WHEN`. |
| DB date/time as java.sql | Classic JPA | `CURRENT_DATE`/`CURRENT_TIME`/`CURRENT_TIMESTAMP`. |
| DB date/time as java.time | 3.1 | `LOCAL DATE`/`LOCAL TIME`/`LOCAL DATETIME`. |
| Extract year/month/quarter from timestamp | 3.1 | `EXTRACT`; older stacks use range filters/DB-specific functions. |
| Criteria API standard temporal extraction method | 3.2 | `CriteriaBuilder.extract(...)`; 3.1 has JPQL `EXTRACT` but not this Criteria method. |
| Cast scalar to string or string to allowed numeric types | 3.2 | `CAST`; older stacks handle in mapping/Java or DB-specific function. |
| DB full-text/regex/date_trunc queries | Not core functions in these versions | `FUNCTION` or native SQL, test dialect and types. |

**Read the "minimum version" column as "guaranteed by specification", not "impossible for every older provider to parse".**

## 25. Query Naming and Isolating Non-Portable Parts

A clean architecture gathers dialect-specific queries into repository/query adapters rather than scattering `FUNCTION` across all services.

```text
Application Service
        |
        v
SalesOrderRepository
        |
        +-- Portable JPQL
        |     - range filters
        |     - CONCAT / LOWER / LENGTH
        |     - ABS / MOD
        |
        +-- Dialect-specific analytics adapter
              - DATE_TRUNC
              - regex normalization
              - window functions
```

Benefits:

- Easy to locate what needs updating when upgrading providers.
- Easy to write dialect-specific integration tests.
- Business services do not need to know PostgreSQL/MySQL/Oracle function names.
- A query can migrate back to standard JPQL upon upgrading spec levels without changing service contracts.

### 25.1. If Supporting Multiple Databases Simultaneously

Instead of assuming `DATE_TRUNC` is uniform, define an interface:

```java
public interface MonthlyRevenueQuery {
    List<MonthlyRevenue> find(
        LocalDateTime from,
        LocalDateTime to
    );
}
```

Each adapter implements it using standard JPQL `EXTRACT` (if sufficient) or dialect-specific native SQL; the service layer receives only DTOs. Do not over-engineer abstractions if the product targets a single fixed database, yet remember **portability is an architectural decision**, not an automatic property of a query.

## 26. Matrix Compatibility Testing, Not Just H2

A JPQL query can pass on in-memory H2 yet fail on the production database because of:

- Different function names.
- Different parameter usage / implicit casting rules.
- Different null handling.
- Different locales/collations.
- Different rounding tie-breaking.
- Different session timezones.
- Different query optimizers or indexes.
- Different provider versions between test and production.

### 26.1. Create Three Test Groups

**Group A — Standard syntax and semantics**

Run `LOWER`, `SUBSTRING`, `LOCATE`, `ABS`, `CURRENT_DATE` queries against the chosen minimum standard API/provider.

**Group B — Version-added functions**

For 3.1: `ROUND`, `POWER`, `LOCAL DATE`, `EXTRACT`.

For 3.2: `REPLACE`, `LEFT`, `RIGHT`, `CAST`, `||`.

**Group C — Provider/dialect extensions**

All `FUNCTION('date_trunc',...)`, regex, JSON, timezone conversions, or non-standard functions.

Do not test a 3.2 syntax and conclude JPA 2.2 must accept it.

### 26.2. Choose Fixtures Containing Tricky Values

| Type | Fixture | What to Verify |
|---|---|---|
| String | `"  An  "` | Does `TRIM` strip leading/trailing spaces properly? |
| String | `"SO-2026-001"` | `SUBSTRING` starts at 1; `LOCATE('-',...) = 3`. |
| String | `"X"` | Does getting last three characters error on short strings? |
| String | `null` in nullable field | How do `COALESCE` and predicates behave? |
| Number | `12.3` and `-12.3` | `CEILING` differs from `FLOOR` on negative numbers. |
| Number | `2.5`, `-2.5` | `ROUND` midpoint policy. |
| Number | `0` | `SIGN` and modulo behavior. |
| Time | `2026-12-31 23:59:59` | Year/day grouping, avoiding boundary drift. |
| Time | DST transition day in business zone | Local day duration may not be 24 hours. |
| Time | Moment near ISO year boundary | Do not wrongly combine `WEEK` with calendar year. |

### 26.3. Verify Projection Data Types

An integration test can inspect `Object[]` first to observe actual result types:

```java
List<Object[]> rows = em.createQuery(
    """
    SELECT
        o.code,
        LENGTH(o.code),
        ABS(o.totalAmount)
    FROM SalesOrder o
    """,
    Object[].class
).getResultList();

for (Object[] row : rows) {
    String code = (String) row[0];
    Integer length = (Integer) row[1];
    Number absolute = (Number) row[2];

    System.out.println(code + " / " + length + " / " + absolute);
}
```

This check prevents assuming every numeric expression returns `BigDecimal` or `Double` without verifying return types.

### 26.4. Tests Should Observe Actual SQL

Enable SQL logging/metrics in test environments as appropriate to verify:

- Which DB function `FUNCTION(...)` translated to?
- What SQL `EXTRACT` translated to on the dialect?
- Did the query use an index or scan?
- Did `LOWER(column)` change the query plan?
- Did implicit casts affect arithmetic/rounding?

**Never guess SQL from JPQL** because the provider controls final SQL generation.

## 27. Common Errors When Choosing Functions Without Checking Versions

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `ROUND(...)` fails to parse on old stack | Not yet standard in pre-3.1 JPQL; old provider lacks extension. | Upgrade API/provider or use verified Java/`FUNCTION`/native SQL. |
| `EXTRACT(YEAR FROM ...)` syntax error | Running JPA 2.2/3.0 or provider lacks 3.1 support. | Use range filtering for date filters; upgrade if grouping by part is required. |
| `LOCAL_DATE` invalid | Wrong name/form; standard is `LOCAL DATE`. | Write exact space-separated keyword and use 3.1+ stack. |
| `LOCAL DATETIME` differs from JVM clock | Function uses DB/session time and timezone. | Define clock/timezone policy; consider passing parameter. |
| `REPLACE` runs on Hibernate, fails on other providers on older JPA | Function became standard JPQL only in 3.2. | Upgrade to 3.2 or isolate in DB-specific adapter. |
| Operator `||` works in SQL, fails in JPQL 3.1 | `||` became standard JPQL operator only in 3.2. | Use `CONCAT` for portability. |
| `CAST(... AS DECIMAL(18,2))` not portable | JPA 3.2 only mandates a minimal set of cast targets. | Use standard numeric mapping or tested native SQL. |
| `SUBSTRING(..., 0, 3)` gives confusing results | JPQL indexes from 1, not 0. | Use `SUBSTRING(..., 1, 3)`. |
| `LOCATE(o.code, '-')` returns wrong result | Swapped needle/haystack positions. | JPQL `LOCATE('-', o.code)`. |
| `LOCATE` misses match yet code checks `-1` | In JPQL, not found returns 0. | Check `= 0` or `> 0`. |
| `TRIM` leaves hyphens in middle of string | TRIM only strips start/end. | Use 3.2 `REPLACE` or normalize in Java. |
| `LOWER` results differ across DBs | Different collation/locale/case folding. | Design unified collation and normalization. |
| `ROUND` money differs from Java | Rounding mode, tie-breaking, numeric type differ. | Define monetary standards and test DB/Java; prefer domain decimals. |
| `POWER` has decimal precision errors | Returns floating-point, not exact decimal. | Never use for exact financial rules. |
| `LN(0)` or negative input fails | Input outside domain. | Enforce `x > 0` or explicit error policy. |
| `MOD` on `BigDecimal` invalid | Standard `MOD` takes integer arguments. | Choose right operation/type and domain policy. |
| `CURRENT_TIMESTAMP` returns `java.sql.Timestamp`, DTO expects `LocalDateTime` | Type mismatch between legacy and java.time. | Use 3.1+ `LOCAL DATETIME` or typed parameters. |
| Daily report skewed by timezone | Using DB day instead of business/user day. | Define ZoneId and convert time boundaries. |
| Filtering by `EXTRACT(YEAR FROM column)` is very slow | Expression on column prevents ordinary index usage. | Switch to range predicates or intentional expression index. |
| `CriteriaBuilder.extract(...)` fails to compile on API 3.1 | JPQL EXTRACT is in 3.1, Criteria method added in 3.2. | Upgrade API or use JPQL/function/range. |
| `cb.locate(...)` searches backwards | Criteria `locate` takes source then pattern, opposite of JPQL. | Check CriteriaBuilder signature. |
| `FUNCTION('date_trunc',...)` fails on another DB | DB-specific function, not portable. | Split adapter by dialect or use standard queries. |
| `FUNCTION` query returns unexpected type | Provider cannot infer standard return type for external function. | Verify types/projections, register function if provider supports it. |
| Assuming `COUNT` and `SUM` share default 0 | Confused aggregate semantics. | `COUNT` counts, `SUM` can be null; use `COALESCE` when needed. |
| Upgraded API dependency only, new query still fails at runtime | Provider/dialect not upgraded to match. | Upgrade stack per compatibility matrix, run integration tests. |
| Code from HQL docs fails on EclipseLink | HQL has extensions beyond standard JPQL. | Check target spec, write portable JPQL or adapter. |

## 28. Practice Exercises

### Exercise 1 — Order Codes Starting with `SO`, Supporting JPA 2.2

Write the query without 3.2's `LEFT`.

**Solution:**

```sql
SELECT o
FROM SalesOrder o
WHERE SUBSTRING(o.code, 1, 2) = 'SO'
```

You can also use `LIKE 'SO%'` if semantics are strictly a fixed prefix and no substring extraction is needed.

### Exercise 2 — Order Codes Without Hyphens, Requiring 3.2

**Solution:**

```sql
SELECT REPLACE(o.code, '-', '')
FROM SalesOrder o
```

On older stacks, consider a normalized field or Java transformation rather than assuming REPLACE is portable.

### Exercise 3 — Last Two Characters, 3.2 Stack

**Solution:**

```sql
SELECT RIGHT(o.code, 2)
FROM SalesOrder o
```

### Exercise 4 — Absolute Difference of Monetary Amount, Supporting JPA 2.2

**Solution:**

```sql
SELECT ABS(o.totalAmount - :target)
FROM SalesOrder o
```

### Exercise 5 — Sign of Difference Without SIGN

**Solution:**

```sql
SELECT CASE
    WHEN o.totalAmount > :target THEN 1
    WHEN o.totalAmount < :target THEN -1
    ELSE 0
END
FROM SalesOrder o
```

### Exercise 6 — Revenue Report by Year and Month, 3.1 Stack

**Solution:**

```sql
SELECT
    EXTRACT(YEAR FROM o.placedAt),
    EXTRACT(MONTH FROM o.placedAt),
    SUM(o.totalAmount)
FROM SalesOrder o
WHERE o.status = :paid
GROUP BY
    EXTRACT(YEAR FROM o.placedAt),
    EXTRACT(MONTH FROM o.placedAt)
```

### Exercise 7 — Filter Orders in November 2026, Running on Older Stacks

**Solution:**

```sql
SELECT o
FROM SalesOrder o
WHERE o.placedAt >= :start
  AND o.placedAt < :end
```

Set `start = 2026-11-01T00:00` and `end = 2026-12-01T00:00` per the column's time convention. Do not use `EXTRACT(MONTH ...) = 11` omitting the year.

### Exercise 8 — Query Timestamps "Up to Current DB Time" When Entity Uses LocalDateTime

If stack is **3.1+**:

```sql
SELECT o
FROM SalesOrder o
WHERE o.placedAt <= LOCAL DATETIME
```

If needing to test with a fixed Clock or application timezone, pass a `:now` parameter computed in Java instead of relying on the DB.

### Exercise 9 — Using Round at JPA 3.0 Level

**Question:** Is writing `ROUND(o.totalAmount, 0)` guaranteed portable?

**Answer:** No. `ROUND` is a standard numeric function added in 3.1. On 3.0, a provider might support it as an extension, yet if portability is required, use Java decimal rounding per business rules or a tested DB function/native SQL.

### Exercise 10 — Criteria API EXTRACT on 3.1

**Question:** Why does `EXTRACT(YEAR FROM o.placedAt)` work in JPQL while `cb.extract(...)` does not compile?

**Answer:** JPQL EXTRACT was added in 3.1, whereas `CriteriaBuilder.extract(...)` was added in 3.2. Upgrade the API, use a JPQL string, or choose a fallback.

## 29. Self-Check Questions

**1. How do `java.persistence` and `jakarta.persistence` differ?**

There is no standard `java.persistence` package in this context. JPA 2.x uses `javax.persistence`, while Jakarta Persistence 3.x uses `jakarta.persistence`.

**2. Does changing the namespace to Jakarta Persistence 3.0 automatically add standard `ROUND` and `EXTRACT`?**

No. Those functions were standardized in 3.1.

**3. From which version are `REPLACE` and `LEFT` standard JPQL?**

Jakarta Persistence 3.2.

**4. How does `CURRENT_DATE` differ from `LOCAL DATE`?**

Both represent the current date per DB; `CURRENT_DATE` returns legacy `java.sql.Date`, while `LOCAL DATE` (3.1+) returns `java.time.LocalDate`.

**5. Is the valid syntax `LOCAL_DATE` or `LOCAL DATE`?**

Under standard JPQL 3.1/3.2, use `LOCAL DATE`.

**6. What does `LOCATE('-', o.code)` search for, and what does it return if absent?**

Searches for `-` inside `o.code`, returning a 1-based position; returns 0 if not found.

**7. Does `SUBSTRING(o.code, 1, 2)` use index 0 or 1?**

Starts at 1; takes 2 characters.

**8. Does `TRIM` replace `REPLACE`?**

No. TRIM strips ends, while REPLACE substitutes occurrences throughout the string.

**9. Should `POWER` and `LN` be used directly for monetary calculations requiring exact decimals?**

Exercise extreme caution; these functions carry floating-point result semantics. Critical monetary math should use explicit decimal/rounding policies and tests.

**10. Can `EXTRACT(MONTH FROM o.placedAt) = 11` retrieve November 2026?**

Not by itself, as it matches November of every year. Include the year or use the time range [2026-11-01, 2026-12-01).

**11. Why can range filtering beat EXTRACT on a column?**

Because it avoids applying a function to every column value and lets the optimizer use ordinary indexes more effectively.

**12. Is JPQL `FUNCTION('date_trunc', ...)` portable?**

The FUNCTION syntax is standard, yet the **specific `date_trunc` function** is not guaranteed by JPQL across all DBs.

**13. Did `CriteriaBuilder.extract` appear in the same milestone as JPQL `EXTRACT`?**

No: JPQL 3.1, Criteria method 3.2.

**14. In the Criteria API, is `cb.locate(source, pattern)` ordered identically to JPQL `LOCATE(pattern, source)`?**

No; argument order differs, so check the signature carefully.

**15. If using Jakarta Persistence API 3.2, will every provider run `CAST`?**

You cannot conclude that from the API dependency alone. Both the provider implementation and database dialect must support it.

**16. Does `CAST(o.id AS STRING)` mean every SQL cast type is standardized in 3.2?**

No; 3.2 mandates only a specific set of casts. Other casts require verifying provider/dialect support.

**17. When should DTO projections be used instead of fetching entities and transforming them?**

When needing only display/aggregate values or many rows; DTOs cut data transfer and unnecessary managed JPA state.

**18. Why test against a production-matching database when using `ROUND` or timezone logic?**

Because numeric types, rounding rules, DB/session clocks, collations, and SQL dialects can differ between test DBs and production.

## 30. Summary: Choosing Functions with a Clear Priority Order

Choosing functions in advanced JPQL is not merely "writing the shortest syntax". A sound decision weighs:

1. **The lowest specification level the project commits to support.**
2. **Whether the provider actually implements that standard function.**
3. **Whether the database/dialect provides the desired result semantics.**
4. **Whether Java/projection types match the function.**
5. **Whether functions in WHERE/GROUP BY impact indexes and performance.**
6. **Whether a more portable alternative exists via range predicates, CASE, CONCAT, or DTOs.**
7. **Which parts require business exactness (money/timezones) vs display/reporting only.**

Reference Cheat Sheet:

```text
JPA 2.2 / Jakarta 3.0
  String: CONCAT, SUBSTRING, TRIM, LOWER, UPPER, LENGTH, LOCATE
  Math:   ABS, SQRT, MOD (+ SIZE, INDEX, and arithmetic operators)
  Time:   CURRENT_DATE, CURRENT_TIME, CURRENT_TIMESTAMP
  Other:  CASE, COALESCE, NULLIF, FUNCTION('db_name', ...)

Jakarta Persistence 3.1
  + CEILING, FLOOR, ROUND, POWER, EXP, LN, SIGN
  + LOCAL DATE, LOCAL TIME, LOCAL DATETIME
  + EXTRACT(YEAR|MONTH|...|DATE|TIME FROM datetime)

Jakarta Persistence 3.2
  + REPLACE, LEFT, RIGHT
  + string concatenation operator ||
  + CAST across specified target conversions
  + CriteriaBuilder.extract(...) and Criteria enhancements
```

Two most useful practical rules:

- **Prefer standard JPQL functions at the right version** when database-side processing is truly needed.
- **When a capability is not standardized**, choose deliberately between **rewriting with older features**, **moving processing to Java**, **`FUNCTION(...)`**, or **native SQL**, and test against your target provider/database.

For date/time, always **specify timezone and type**; for money, always **specify precision/rounding**; for strings, always **specify collation/normalization**. Only then will a JPQL query that runs successfully also produce business-accurate results.

### Official References

- [Jakarta Persistence — specification versions](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence 3.0 — specification document](https://jakarta.ee/specifications/persistence/3.0/)
- [Jakarta Persistence 3.1 — full specification text](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)
- [Jakarta Persistence 3.1 — release change notes](https://projects.eclipse.org/projects/ee4j.jpa/releases/3.1)
- [Jakarta Persistence 3.2 — full specification text](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html)
- [Jakarta Persistence 3.2 — new features list](https://jakarta.ee/specifications/persistence/3.2/)
- [Jakarta Persistence 4.0 — development status](https://jakarta.ee/specifications/persistence/4.0/)
