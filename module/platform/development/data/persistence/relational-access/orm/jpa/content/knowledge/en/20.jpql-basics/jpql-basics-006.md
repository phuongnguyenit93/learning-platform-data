# Using LIKE, BETWEEN, and IN According to JPQL Semantics

## 1. Role of the Three Operators in JPA Queries

In Jakarta Persistence (JPA), **JPQL (Jakarta Persistence Query Language)** queries the **entity and Java attribute** model rather than querying table/column names directly like ordinary SQL. Three very common filtering conditions for list queries are:

- **`LIKE`:** matches strings against a **character pattern**; used for prefixes, suffixes, keywords, and wildcards.
- **`BETWEEN`:** checks whether a value falls within a **range inclusive of both endpoints**, such as prices, dates, or quantities.
- **`IN`:** checks whether a value belongs to **a set of choices** or a subquery result; used for lists of IDs, statuses, or groups.

For example, a product listing screen allows searching for products whose name contains "keyboard", priced between 200,000 and 2,000,000 VND, and in either `ACTIVE` or `DRAFT` status:

```jpql
SELECT p
FROM Product p
WHERE LOWER(p.name) LIKE :namePattern
  AND p.price BETWEEN :minimumPrice AND :maximumPrice
  AND p.status IN :statuses
ORDER BY p.id
```

All three operators reside in the `WHERE` clause, yet **each has its own rules regarding data types, parameters, boundaries, and null values**. Understanding those rules prevents bugs such as misinterpreting `%`, missing records at the end of a day, empty `IN` conditions, or `NOT IN` returning fewer results than expected.

**Lesson goal:** write semantically accurate JPQL queries, bind parameters safely, predict results, and choose filtering approaches suited to real-world needs.

## 2. Sample Entities and Illustrative Data

### 2.1. JPQL Uses Entity Names and Attributes

We use the `Product` and `Category` model. The `Product` entity has:

- `name`: display name.
- `sku`: product SKU.
- `description`: nullable description.
- `price`: `BigDecimal` unit price.
- `stock`: stock quantity.
- `status`: status enum.
- `createdAt`: creation `Instant`.
- `category`: `@ManyToOne` association to `Category`.

**`ProductStatus.java`**

```java
package com.example.catalog;

public enum ProductStatus {
    DRAFT,
    ACTIVE,
    ARCHIVED
}
```

**`Category.java`**

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "categories")
public class Category {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "category_name", nullable = false)
    private String name;

    @Column(name = "enabled", nullable = false)
    private boolean enabled;

    protected Category() {
    }

    public Long getId() {
        return id;
    }
}
```

**`Product.java`**

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 64)
    private String sku;

    @Column(name = "product_name", nullable = false, length = 160)
    private String name;

    @Column(name = "description", length = 1000)
    private String description;

    @Column(name = "unit_price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal price;

    @Column(name = "stock", nullable = false)
    private int stock;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 24)
    private ProductStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public ProductStatus getStatus() {
        return status;
    }
}
```

Constructors and setters for initializing data are omitted to focus on querying. In a real application, entities still need valid domain creation and mutation methods.

Hypothetical sample data:

| ID | `name` | `sku` | `price` | `status` | `stock` |
|---:|---|---|---:|---|---:|
| 1 | Bàn phím cơ | KB-001 | 890000.00 | ACTIVE | 12 |
| 2 | Bàn phím văn phòng | KB-002 | 250000.00 | ACTIVE | 0 |
| 3 | Chuột không dây | MS-001 | 390000.00 | DRAFT | 8 |
| 4 | Bàn phím mini | KB_003 | 1200000.00 | ARCHIVED | 2 |
| 5 | USB 100% chính hãng | USB-010 | 190000.00 | ACTIVE | 24 |
| 6 | Bàn di chuột | PAD-001 | 150000.00 | DRAFT | 30 |

The sample above is only for explaining results; default ordering is **not guaranteed** if a query lacks `ORDER BY`.

### 2.2. Distinguishing JPQL from SQL

JPQL:

```jpql
SELECT p
FROM Product p
WHERE p.name LIKE :pattern
```

Corresponding SQL might be:

```sql
SELECT p.*
FROM products p
WHERE p.product_name LIKE ?
```

Differences:

- `Product` is the **entity name** (`@Entity`), not the `products` table.
- `p.name` is the **Java attribute**, not the `product_name` column name.
- `:pattern` is a bound JPQL parameter, not a value concatenated into the query string.
- The JPA provider translates JPQL into SQL compatible with the database dialect.

Throughout the lesson, JPQL queries use Java attribute paths like `p.price` and `p.createdAt`. Physical column names only appear in SQL/DDL examples.

### 2.3. TypedQuery Execution Pattern

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;

TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p WHERE p.status = :status",
    Product.class
);

query.setParameter("status", ProductStatus.ACTIVE);

List<Product> results = query.getResultList();
```

`em` is a valid `EntityManager`, and `results` is the list of entities returned by the query. Subsequent examples use this `TypedQuery<Product>` pattern. Import `java.util.List` when running the snippet in a Java class.

## 3. `LIKE`: String Pattern Matching

### 3.1. Syntax and Three Key Characters

General syntax:

```jpql
string_expression [NOT] LIKE pattern [ESCAPE escape_character]
```

Special characters in `LIKE`:

| Character | Meaning in `LIKE` Pattern | Example |
|---|---|---|
| `%` | Matches **zero or more** characters | `'Bàn%'`: starts with "Bàn" |
| `_` | Matches **exactly one** character | `'KB_001'`: "KB" + one character + "001" |
| Chosen escape character | Causes `%` or `_` to be treated as a literal character | `'100!%' ESCAPE '!'`: matches the text "100%" |

Note: `%` can also match an **empty string**. Underscore `_` does not match an arbitrary substring; it matches **one** character per database matching semantics.

### 3.2. Matching a Prefix

```jpql
SELECT p
FROM Product p
WHERE p.name LIKE 'Bàn%'
ORDER BY p.name
```

The pattern `'Bàn%'` means:

- The beginning must be the string "Bàn".
- What follows can be empty or any number of characters.

In the illustrative dataset, names like "Bàn phím cơ", "Bàn phím mini", and "Bàn di chuột" match, assuming DB case-sensitivity and collation match that spelling.

If the prefix comes from a user, pass it via a parameter:

```java
String prefix = "Bàn";

List<Product> items = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.name LIKE :pattern ORDER BY p.name",
        Product.class
    )
    .setParameter("pattern", prefix + "%")
    .getResultList();
```

Do not concatenate `prefix` directly into the **JPQL string**; only construct the **parameter value**.

### 3.3. Matching a Suffix

```jpql
SELECT p
FROM Product p
WHERE p.name LIKE :suffixPattern
```

```java
query.setParameter("suffixPattern", "%không dây");
```

The pattern `'%không dây'` matches strings ending with "không dây" per database matching rules.

### 3.4. Matching a Substring

```jpql
SELECT p
FROM Product p
WHERE p.name LIKE :containsPattern
```

```java
query.setParameter("containsPattern", "%phím%");
```

This is a **substring** search, not a standalone word search or *full-text search*. The pattern `'%phím%'` matches any string containing "phím", even when inside a longer word.

### 3.5. Pattern with a Wildcard in the Middle

```jpql
SELECT p FROM Product p
WHERE p.sku LIKE 'KB_001'
```

This pattern **does not mean** "SKU equals literally `KB_001`." The underscore is a single-character wildcard; it can match `KB-001`, `KB_001`, or `KBX001` under `LIKE` semantics.

If you need an **exact** SKU match, use:

```jpql
SELECT p FROM Product p
WHERE p.sku = :sku
```

With `:sku = "KB_001"`, the `=` operator avoids all wildcard rules. Use `LIKE` when you genuinely want pattern matching; do not turn equality checks into `LIKE` needlessly.

## 4. `ESCAPE`: Matching Literal `%` and `_` Characters

### 4.1. Why Escape?

Suppose a user searches for products containing the exact string `100%`:

```text
User enters: 100%
Intent: search for an actual percent sign.
```

If you write:

```java
String pattern = "%100%%";
```

the `%` entered by the user remains a wildcard. That pattern can match "100 sản phẩm" or "100abc", not just strings containing "100%".

You must choose an escape character (e.g., `!`) and write:

```jpql
SELECT p
FROM Product p
WHERE p.name LIKE :pattern ESCAPE '!'
```

```java
query.setParameter("pattern", "%100!%%");
```

Breaking down `%100!%%`:

- Leading `%`: allows any characters before "100".
- `100`: three literal characters.
- `!%`: **literal** percent sign.
- Trailing `%`: allows any characters after.

In the illustrative data, "USB 100% chính hãng" matches.

### 4.2. Escaping Underscore

To find SKUs starting literally with `KB_`:

```jpql
SELECT p
FROM Product p
WHERE p.sku LIKE 'KB!_%' ESCAPE '!'
```

`!_` is interpreted as a real underscore character, while the trailing `%` remains a wildcard. This pattern **does not** match `KB-001`, yet matches `KB_003`.

### 4.3. Escaping the Escape Character Itself

If `!` is used as the escape character and the search text also contains `!`, it must be escaped properly:

```text
User enters: A!B
Pattern to match literal "A!B": %A!!B%
```

`!!` represents a literal `!` character when `ESCAPE '!'` is applied.

### 4.4. Java Helper for Preparing Safe Search Patterns

A helper for *literal substring* matching:

```java
public final class LikePatterns {

    private LikePatterns() {
    }

    public static String containsLiteral(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Từ khóa không được null");
        }

        String escaped = raw
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");

        return "%" + escaped + "%";
    }
}
```

Used in JPQL:

```java
String text = "100%";

List<Product> products = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.name LIKE :pattern ESCAPE '!'",
        Product.class
    )
    .setParameter("pattern", LikePatterns.containsLiteral(text))
    .getResultList();
```

Order inside the helper matters: **escape `!` first**, then escape `%` and `_`. Doing it in reverse would re-escape the `!` characters just added by the helper and corrupt the pattern.

This policy enables **literal substring search**. If the UI intentionally lets users enter advanced wildcard patterns, you must design a separate input contract and document `%`/`_` usage. Do not mix both interpretations in a single search box without an explicit convention.

### 4.5. ESCAPE Defines Pattern Semantics, Not Parameter Binding

The two solve separate problems:

- `setParameter` keeps bound values separate from JPQL/SQL syntax, avoiding concatenating user text into the query.
- `ESCAPE` prevents `%`/`_` inside the user's value from being interpreted as wildcards when literal matching is intended.

Even when using bind parameters, **`LIKE :pattern` still interprets wildcards inside the parameter value**. Conversely, escaping wildcards does not make it safe to concatenate raw user text into JPQL structure.

## 5. `LIKE`, Case Sensitivity, and Vietnamese Diacritics

### 5.1. Do Not Assume LIKE Is Case-Insensitive by Default

`LIKE` cannot be assumed case-insensitive in every database. Behavior depends on the DBMS, collation, and column/query configuration.

Example:

```jpql
SELECT p FROM Product p
WHERE p.name LIKE :pattern
```

With `:pattern = "%bàn%"`, results can differ across DBs/collations when data starts with `"Bàn"`.

If the application wants fairly portable case-insensitive matching, you can lowercase both sides:

```jpql
SELECT p
FROM Product p
WHERE LOWER(p.name) LIKE :pattern ESCAPE '!'
ORDER BY p.id
```

```java
import java.util.Locale;

String keyword = "BÀN PHÍM";

String pattern = LikePatterns
    .containsLiteral(keyword.toLowerCase(Locale.ROOT));

List<Product> products = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE LOWER(p.name) LIKE :pattern ESCAPE '!'",
        Product.class
    )
    .setParameter("pattern", pattern)
    .getResultList();
```

`LOWER` is a JPQL string function translated by the provider to the database. Using `Locale.ROOT` in Java avoids surprises from the host machine's default locale.

### 5.2. Case-Insensitive Does Not Mean Accent-Insensitive

The strings `"ban phim"` and `"bàn phím"` differ in diacritics. Lowercasing **does not automatically strip Vietnamese accents**. Whether matching ignores accents depends on collation, Unicode normalization, and/or search strategy.

If accent-insensitive search is required, establish a consistent mechanism across:

- Data stored in the DB.
- Search terms entered by users.
- Collation or normalized columns.
- Search indexes.
- Unicode and accent normalization rules.

Do not claim `LOWER` automatically handles accent-insensitive matching, Unicode quirks, or abbreviations.

### 5.3. Functions on Columns Affect Indexes

Condition:

```jpql
WHERE LOWER(p.name) LIKE :pattern
```

can prevent a regular B-tree index on `name` from being used as expected, depending on the database. Functional indexes or suitable collations may be needed, which is a database-level decision rather than a guaranteed JPA feature.

Searches like `'%keyword%'` (leading wildcard) also struggle to utilize prefix lookups on B-tree indexes. For large datasets and natural-language search, consider full-text search or specialized database index structures.

## 6. `NOT LIKE` and Null Values

### 6.1. Negating a Pattern

```jpql
SELECT p
FROM Product p
WHERE p.name NOT LIKE :pattern
```

This returns products whose names **do not match** the pattern, provided the value is defined enough to evaluate.

It can be combined:

```jpql
WHERE p.name NOT LIKE :pattern
  AND p.status = :status
```

Do not confuse `NOT LIKE` with "all remaining entities, including null names."

### 6.2. Null and Three-Valued Logic

SQL/JPQL operates under **TRUE, FALSE, UNKNOWN** logic when `NULL` is present. If `p.description` is `NULL`:

```jpql
p.description LIKE :pattern
```

does not evaluate to TRUE, and:

```jpql
p.description NOT LIKE :pattern
```

does **not** evaluate to TRUE either. Both expressions can yield `UNKNOWN`; rows not evaluating to `TRUE` are excluded by `WHERE`.

If you want both null descriptions and non-matching descriptions:

```jpql
SELECT p
FROM Product p
WHERE p.description IS NULL
   OR p.description NOT LIKE :pattern
```

Use parentheses when additional `AND` conditions exist:

```jpql
SELECT p
FROM Product p
WHERE p.status = :status
  AND (
      p.description IS NULL
      OR p.description NOT LIKE :pattern
  )
```

If parentheses are omitted, `AND` and `OR` precedence can return products in unintended statuses.

### 6.3. Passing a Null Pattern Does Not Mean "Skip Filter"

```java
query.setParameter("pattern", null);
```

This is not an instruction for the provider to omit the `LIKE` condition. Comparing against a null value can yield UNKNOWN and return no expected rows.

For optional filters, **add the `LIKE` condition only when a valid keyword is present**, or construct an explicit conditional expression. `COALESCE` and `OR :param IS NULL` are techniques that can be used, though typing, query plans, and exact logic requirements must be evaluated.

## 7. `BETWEEN`: Range Inclusive of Both Endpoints

### 7.1. Syntax

```jpql
value_expression [NOT] BETWEEN lower_bound AND upper_bound
```

For valid comparable values, the condition:

```jpql
p.price BETWEEN :minPrice AND :maxPrice
```

has semantics equivalent to:

```jpql
p.price >= :minPrice AND p.price <= :maxPrice
```

**`BETWEEN` includes both the lower bound and the upper bound.** This is a key difference from many code-level intervals designed as half-open `[from, to)`.

### 7.2. Unit Price Filtering Example

```jpql
SELECT p
FROM Product p
WHERE p.price BETWEEN :minPrice AND :maxPrice
ORDER BY p.price ASC, p.id ASC
```

```java
import java.math.BigDecimal;

BigDecimal minimum = new BigDecimal("250000.00");
BigDecimal maximum = new BigDecimal("890000.00");

List<Product> matches = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.price BETWEEN :minPrice AND :maxPrice " +
        "ORDER BY p.price ASC, p.id ASC",
        Product.class
    )
    .setParameter("minPrice", minimum)
    .setParameter("maxPrice", maximum)
    .getResultList();
```

In the hypothetical data, products priced at exactly `250000.00` and `890000.00` **are both selected** unless another condition excludes them.

Use `BigDecimal` for monetary types in Java; avoid converting money to `double` and hoping binary representation stays exact. Mapping and database `precision`/`scale` must fit the domain.

### 7.3. Single-Point Range

If `minPrice = maxPrice = 250000.00`:

```jpql
p.price BETWEEN :minPrice AND :maxPrice
```

matches only prices equal to that point (for non-null values and compatible comparison types).

### 7.4. Reversed Bounds Are Not Automatically Swapped

If `minPrice = 900000` and `maxPrice = 100000`, `BETWEEN` **does not swap the two bounds automatically**. For normal numeric data, no value is simultaneously `>= 900000` and `<= 100000`.

Validate input before executing the query:

```java
if (minimum != null
        && maximum != null
        && minimum.compareTo(maximum) > 0) {
    throw new IllegalArgumentException(
        "Giá tối thiểu phải nhỏ hơn hoặc bằng giá tối đa");
}
```

Depending on business rules, you could swap the bounds, but that must be a documented API/UI decision rather than default JPQL behavior.

### 7.5. Equivalent Form of `NOT BETWEEN`

```jpql
SELECT p FROM Product p
WHERE p.price NOT BETWEEN :minPrice AND :maxPrice
```

For non-null values, its semantics are:

```jpql
WHERE p.price < :minPrice OR p.price > :maxPrice
```

A price equal to either endpoint is **not outside the range**. If `p.price` or a bound is null, `UNKNOWN` logic applies; do not assume negation selects null.

## 8. `BETWEEN` with Dates and Timestamps

### 8.1. `LocalDate`: Date Without Time

Suppose the entity has:

```java
@Column(name = "available_date")
private LocalDate availableDate;
```

If you only want calendar-date filtering on `LocalDate`, a `BETWEEN` inclusive of both dates is straightforward:

```jpql
SELECT p
FROM Product p
WHERE p.availableDate BETWEEN :fromDate AND :toDate
```

```java
LocalDate from = LocalDate.of(2026, 11, 1);
LocalDate to   = LocalDate.of(2026, 11, 30);

query.setParameter("fromDate", from);
query.setParameter("toDate", to);
```

Both `2026-11-01` and `2026-11-30` fall inside the range. This example assumes the `availableDate` field exists and is mapped as `LocalDate`. It is independent of `Product.createdAt` of type `Instant` in the base entity.

### 8.2. `Instant` or Timestamp: Beware End-of-Day Boundaries

Suppose you want products created on November 15, 2026 in Vietnam timezone. An easy mistake:

```java
Instant start = ...; // 00:00:00 on Nov 15.
Instant end = ...;   // 00:00:00 on Nov 15.

query.setParameter("from", start);
query.setParameter("to", end);
```

Using `BETWEEN start AND end` with both bounds at `00:00` of the same day selects only a single instant, not the whole day.

Another error-prone approach is setting the upper bound to `23:59:59`, because data with millisecond, microsecond, or nanosecond precision can fall after that moment on the same day.

### 8.3. Half-Open Interval `[start, endExclusive)`

When filtering timestamp data by **calendar day**, usually prefer:

```jpql
SELECT p
FROM Product p
WHERE p.createdAt >= :startInclusive
  AND p.createdAt < :endExclusive
ORDER BY p.createdAt, p.id
```

Example computing both bounds using `ZoneId`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate chosenDate = LocalDate.of(2026, 11, 15);

Instant startInclusive = chosenDate
    .atStartOfDay(businessZone)
    .toInstant();

Instant endExclusive = chosenDate
    .plusDays(1)
    .atStartOfDay(businessZone)
    .toInstant();

List<Product> matches = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.createdAt >= :startInclusive " +
        "AND p.createdAt < :endExclusive",
        Product.class
    )
    .setParameter("startInclusive", startInclusive)
    .setParameter("endExclusive", endExclusive)
    .getResultList();
```

The `>=` and `<` condition is **half-open**:

```text
Selected day in businessZone:

[startInclusive ------------------------- endExclusive)
  00:00 Nov 15                             00:00 Nov 16

Includes every instant during Nov 15.
Excludes the start of Nov 16.
```

This avoids guessing the smallest fractional precision stored by the database. It also prevents adjacent days from overlapping at boundary points.

### 8.4. Why Not Use `start.plus(1, DAYS)` for Every Timezone?

A calendar day in timezones observing DST may not last exactly 24 hours. Computing `endExclusive` as **the start of the next day in the exact business `ZoneId`** accurately represents a calendar day range instead of assuming every day is 86,400 seconds.

While modern `Asia/Ho_Chi_Minh` does not observe DST transitions, using `LocalDate.plusDays(1).atStartOfDay(zone)` remains good practice when applications span multiple timezones.

### 8.5. When to Use `BETWEEN` for Timestamps?

`BETWEEN` fits when the requirement is **genuinely a closed interval**, meaning both start and end instants must be included:

```jpql
WHERE p.createdAt BETWEEN :exactStart AND :exactEnd
```

For example, a report fetching records from instant A up to and **including instant B**. However, if the upper bound represents the ending calendar date from a UI, half-open `>= from AND < nextDayStart` is generally less error-prone.

### 8.6. Temporal Data and Mapping

- `LocalDate`: calendar date without time of day.
- `LocalDateTime`: date and time without offset/zone; requires consistent data conventions.
- `Instant`: absolute point in time, convenient for audit timestamps.
- `OffsetDateTime`: includes offset; understand how the JPA provider/DB stores and reads it.
- `java.util.Date` or `Calendar` in legacy code have their own temporal mapping rules.

`BETWEEN` does not know the user's intended timezone on its own. **Convert input data to the right type and time range before binding.**

## 9. `BETWEEN` with Null and Open-Ended Ranges

### 9.1. Null Makes the Condition Undetermined

If `p.price` is null, or a comparison bound is null, `BETWEEN` does not automatically ignore the null part. It can evaluate to UNKNOWN under three-valued logic (or be rejected at binding/type-checking depending on context).

Do not write:

```java
query.setParameter("minPrice", null);
query.setParameter("maxPrice", maximum);
```

expecting it to act as `price <= maximum`. JPQL does not turn a null bound into "unbounded."

### 9.2. Lower Bound Only

```jpql
SELECT p FROM Product p
WHERE p.price >= :minPrice
```

### 9.3. Upper Bound Only

```jpql
SELECT p FROM Product p
WHERE p.price <= :maxPrice
```

### 9.4. Both Bounds Present

```jpql
SELECT p FROM Product p
WHERE p.price BETWEEN :minPrice AND :maxPrice
```

For optional filters, generate **exact predicates matching the bounds supplied by the user**, or use the Criteria API to compose conditions intentionally. Passing `null` into `BETWEEN` expecting the provider to infer an open-ended range is a common design mistake.

### 9.5. BETWEEN with Strings

Some forms of `BETWEEN` in JPQL also work with comparable string expressions, though string ordering depends on **database collation and sort rules**:

```jpql
SELECT p FROM Product p
WHERE p.sku BETWEEN :fromSku AND :toSku
```

Do not assume `'SKU-2'` always comes before `'SKU-10'` numerically. With strings, ordering follows lexicographic/collation order, not "natural sort." If you actually need numeric ordering within codes, store a structured numeric column.

## 10. `IN`: Set Membership

### 10.1. Basic Syntax

`IN` tests whether a value equals **at least one** element in a comparison set:

```jpql
SELECT p
FROM Product p
WHERE p.status IN (
    com.example.catalog.ProductStatus.ACTIVE,
    com.example.catalog.ProductStatus.DRAFT
)
```

This illustrates fully qualified enum literals; in applications, **bind enum values** instead of hardcoding package names in JPQL.

A closer example with IDs:

```jpql
SELECT p
FROM Product p
WHERE p.id IN (1, 3, 5)
ORDER BY p.id
```

Logical meaning:

```text
p.id = 1 OR p.id = 3 OR p.id = 5
```

With the illustrative dataset, this returns Products with IDs 1, 3, and 5.

### 10.2. Using a Collection Parameter

A common case is an API receiving a list of IDs:

```java
List<Long> requestedIds = List.of(1L, 3L, 5L);

List<Product> products = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.id IN :ids ORDER BY p.id",
        Product.class
    )
    .setParameter("ids", requestedIds)
    .getResultList();
```

JPQL supports collection parameters for `IN` conditions in standard/common JPA usage. Some codebases/providers also write `IN (:ids)`; use syntax consistent with your JPA/provider version and avoid manually joining lists into SQL strings.

`IN :ids` is illustrated for **multi-element parameters**, whereas a single `Long` parameter fits `= :id`. Use a collection typed to match the entity key type.

### 10.3. `IN` with Enums

With `@Enumerated(EnumType.STRING)` on `Product.status`:

```java
List<ProductStatus> statuses = List.of(
    ProductStatus.ACTIVE,
    ProductStatus.DRAFT
);

List<Product> products = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.status IN :statuses",
        Product.class
    )
    .setParameter("statuses", statuses)
    .getResultList();
```

JPA knows the enum metadata of `p.status` and binds appropriately. **Do not convert `List<ProductStatus>` to `List<String>` just because the database stores `'ACTIVE'` strings.** JPQL operates on Java attribute types, while the provider handles conversion to the database representation.

When using `@Enumerated(EnumType.STRING)`, renaming an enum constant may require migrating stored data. That is a mapping decision independent of `IN` syntax.

### 10.4. `NOT IN`

```jpql
SELECT p
FROM Product p
WHERE p.status NOT IN :excludedStatuses
```

With a non-null list containing `ARCHIVED`, the query selects products whose status is not `ARCHIVED`.

However, `NOT IN` **is not strictly equivalent to "everything except the elements in the list" when null is involved**, because three-valued logic affects the outcome.

## 11. `IN` with Empty Lists and Null

### 11.1. The Empty List Problem

Suppose an API receives:

```java
List<Long> ids = List.of();
```

and executes:

```jpql
WHERE p.id IN :ids
```

Do not assume every JPA provider and database handles empty collections the same way. A provider might reject it, generate invalid SQL `IN ()` on some DBMSs, or apply custom rewrites.

Handling should reflect business intent.

**Case A — user requests an empty set of IDs, meaning no results:**

```java
public List<Product> findByIds(
        EntityManager em,
        List<Long> ids) {

    if (ids == null) {
        throw new IllegalArgumentException("ids không được null");
    }

    if (ids.isEmpty()) {
        return List.of();
    }

    return em.createQuery(
            "SELECT p FROM Product p WHERE p.id IN :ids",
            Product.class
        )
        .setParameter("ids", ids)
        .getResultList();
}
```

**Case B — status filter is optional; empty list means no filter:**

```java
if (statuses == null || statuses.isEmpty()) {
    // Do not add the "p.status IN :statuses" predicate.
}
```

These two meanings differ. "Fetch exactly the selected IDs" with an empty list should return an empty result; "no status filter selected" can return all statuses. **The API contract must distinguish them.**

### 11.2. Null Inside the List

Suppose:

```text
IN ('ACTIVE', NULL)
```

For `'ACTIVE'`, the `IN` expression evaluates to TRUE because it matches an element. For values other than `'ACTIVE'` and non-null, comparison with `NULL` yields UNKNOWN instead of FALSE.

More critically with `NOT IN`:

```text
status NOT IN ('ARCHIVED', NULL)
```

Even a status not equal to `ARCHIVED` **is not guaranteed to be selected**, because comparison against `NULL` remains UNKNOWN. `NOT IN` can return an unexpectedly empty result.

**Safe practice:** filter out or reject `null` values in lists passed to `IN`/`NOT IN` per input validation rules; especially never let null slip into an exclusion list.

### 11.3. Finding Null Columns Requires `IS NULL`

If `p.description` is nullable and you want Products with a null description **or** matching a list of descriptions:

```jpql
SELECT p
FROM Product p
WHERE p.description IS NULL
   OR p.description IN :descriptions
```

Likewise, `p.description NOT IN :values` does not automatically include rows with a null description.

### 11.4. Null for the Collection Parameter

```java
query.setParameter("ids", null);
```

should not be treated as "skip `IN`." Beyond UNKNOWN semantics, the provider may fail to infer how to bind a collection when passed null. Use conditional branching to build a query matching API logic.

## 12. `IN` with Subqueries

### 12.1. Static Lists vs. Subqueries

`IN` can use a **subquery** instead of a literal/parameter list:

```jpql
SELECT p
FROM Product p
WHERE p.category.id IN (
    SELECT c.id
    FROM Category c
    WHERE c.enabled = TRUE
)
```

This selects Products belonging to an enabled `Category`. The subquery returns `Category.id` values matching the type of `p.category.id`.

The JPQL does not write `FROM products` or `FROM categories`; it still uses the `Product` and `Category` entity names and attribute paths.

### 12.2. When Is `JOIN` Better?

The same problem can be written:

```jpql
SELECT p
FROM Product p
JOIN p.category c
WHERE c.enabled = TRUE
```

Both can have equivalent meaning for this mapping and condition, though execution strategies depend on the optimizer and database. **`IN (subquery)` is not inherently faster or slower than `JOIN`** in all scenarios.

Choose the clearest expression for the requirement, then inspect the generated SQL and execution plan with realistic data when performance matters.

### 12.3. `IN` Is Not a General Collection-Relationship Check

If `Product` has `@ManyToMany Set<Tag> tags`, syntax like:

```jpql
-- Do not use a collection-valued path directly like a scalar:
WHERE p.tags IN :tags
```

is not the right way to filter by multiple tag IDs. Join the collection elements:

```jpql
SELECT DISTINCT p
FROM Product p
JOIN p.tags t
WHERE t.id IN :tagIds
```

`DISTINCT` should be considered because a `Product` can match multiple tags and appear multiple times in the joined rows. For a single specific tag, `:tag MEMBER OF p.tags` can be used when it fits the model and query goal.

Do not confuse **"a scalar attribute belonging to a set of values"** (`IN`) with **"an entity belonging to a collection relationship"** (`MEMBER OF` or `JOIN`).

### 12.4. `NOT IN` Subquery and NULL

`NOT IN (subquery)` is also affected by NULLs in the subquery's result set. If a null row appears, the negated condition can return unexpectedly few results.

When the intent is **"no matching related row exists,"** `NOT EXISTS` usually expresses it more clearly:

```jpql
SELECT p
FROM Product p
WHERE NOT EXISTS (
    SELECT c.id
    FROM Category c
    WHERE c = p.category
      AND c.enabled = FALSE
)
```

You also need to decide the meaning of `p.category IS NULL`: with `NOT EXISTS`, Products without a `Category` can still be selected, whereas an inner `JOIN` would drop them. Design according to the domain and check null behavior explicitly.

## 13. Parameter Types and Comparison Semantics

### 13.1. Parameters Must Match Attribute Types

Common mappings:

| JPQL | Java Attribute | Parameter Type to Use |
|---|---|---|
| `p.name LIKE :pattern` | `String` | `String` |
| `p.price BETWEEN :min AND :max` | `BigDecimal` | `BigDecimal` |
| `p.stock BETWEEN :low AND :high` | `int` / `Integer` | Appropriate `Integer` |
| `p.createdAt >= :from` | `Instant` | `Instant` |
| `p.status IN :statuses` | `ProductStatus` | `Collection<ProductStatus>` |
| `p.id IN :ids` | `Long` | `Collection<Long>` |
| `p.category.id IN :categoryIds` | `Long` | `Collection<Long>` |

JPQL is typed around the entity model. Values from JSON/HTTP often start as strings; parse and validate them in the service before binding. Do not expect the provider to guess that `"250000"` should become `BigDecimal` in every mapping.

### 13.2. Named Parameters

```jpql
WHERE p.price BETWEEN :minPrice AND :maxPrice
```

```java
query.setParameter("minPrice", minPrice);
query.setParameter("maxPrice", maxPrice);
```

Named parameters must match consistently. Do not include the `:` when passing the name to `setParameter`; pass `"minPrice"`.

### 13.3. Positional Parameters

JPQL also supports positional parameters:

```jpql
SELECT p
FROM Product p
WHERE p.price BETWEEN ?1 AND ?2
```

```java
query.setParameter(1, minPrice);
query.setParameter(2, maxPrice);
```

In queries with many filters, named parameters are usually easier to read and less error-prone when reordering conditions. Do not mix parameter binding styles arbitrarily in one query.

### 13.4. Do Not Concatenate Raw Input Into JPQL

An approach to avoid:

```java
String jpql = "SELECT p FROM Product p " +
              "WHERE p.name LIKE '%" + userInput + "%'";
```

This mixes user data into query syntax; besides injection risks, it breaks on quotes and escape characters. Use instead:

```java
String jpql =
    "SELECT p FROM Product p " +
    "WHERE p.name LIKE :pattern ESCAPE '!'";

List<Product> rows = em.createQuery(jpql, Product.class)
    .setParameter(
        "pattern",
        LikePatterns.containsLiteral(userInput)
    )
    .getResultList();
```

Only append **fixed fragments controlled by the application** to a JPQL string; never concatenate untrusted values directly.

## 14. Combining `LIKE`, `BETWEEN`, and `IN`

### 14.1. Integrated JPQL Query

Suppose an admin screen needs to filter by:

- Name containing a keyword (case-insensitive).
- Price within a closed range.
- Status in a selected list.
- Created before a reporting cutoff instant.

```jpql
SELECT p
FROM Product p
WHERE LOWER(p.name) LIKE :namePattern ESCAPE '!'
  AND p.price BETWEEN :minPrice AND :maxPrice
  AND p.status IN :statuses
  AND p.createdAt < :beforeExclusive
ORDER BY p.createdAt DESC, p.id DESC
```

`AND` requires all conditions to be TRUE. If any condition is FALSE or UNKNOWN due to null, that row is not selected.

### 14.2. Binding Example

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Locale;

String keyword = "Bàn phím";
String namePattern = LikePatterns.containsLiteral(
    keyword.toLowerCase(Locale.ROOT)
);

BigDecimal minPrice = new BigDecimal("200000.00");
BigDecimal maxPrice = new BigDecimal("1200000.00");

List<ProductStatus> statuses = List.of(
    ProductStatus.ACTIVE,
    ProductStatus.DRAFT
);

Instant beforeExclusive =
    Instant.parse("2026-12-01T00:00:00Z");

List<Product> rows = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE LOWER(p.name) LIKE :namePattern ESCAPE '!' " +
        "AND p.price BETWEEN :minPrice AND :maxPrice " +
        "AND p.status IN :statuses " +
        "AND p.createdAt < :beforeExclusive " +
        "ORDER BY p.createdAt DESC, p.id DESC",
        Product.class
    )
    .setParameter("namePattern", namePattern)
    .setParameter("minPrice", minPrice)
    .setParameter("maxPrice", maxPrice)
    .setParameter("statuses", statuses)
    .setParameter("beforeExclusive", beforeExclusive)
    .getResultList();
```

This assumes the user **supplied all mandatory filters**. If a filter is omitted, you should not mechanically pass null or an empty collection; choose explicit optional-filter logic.

### 14.3. Precedence of `AND` and `OR`

`AND` has higher precedence than `OR` in standard conditional expressions. Consider:

```jpql
WHERE p.status = :active
   OR p.status = :draft
  AND p.price < :maxPrice
```

It is not equivalent to:

```jpql
WHERE (p.status = :active OR p.status = :draft)
  AND p.price < :maxPrice
```

In the first form, the price condition binds only to the `DRAFT` branch due to precedence. If you want the price bound to apply to both statuses, use parentheses or `IN`:

```jpql
WHERE p.status IN :statuses
  AND p.price < :maxPrice
```

### 14.4. When Is `IN` Better Than a Chain of `OR`s?

```jpql
WHERE p.status = :active OR p.status = :draft
```

can be written concisely as:

```jpql
WHERE p.status IN :statuses
```

when all options apply to the same attribute. `IN` is easier to maintain as a list grows from 2 to many values; collection binding avoids creating a new parameter per element. However, if `OR` branches involve **different columns** or distinct logic, they cannot be replaced by a single `IN`.

## 15. Optional Filters: Building Semantically Correct Queries

### 15.1. API Rules Must Be Clear

Suppose an API accepts a filter:

```java
public record ProductFilter(
    String keyword,
    BigDecimal minPrice,
    BigDecimal maxPrice,
    List<ProductStatus> statuses
) {}
```

A common design:

- `keyword == null` or blank -> do not filter by name.
- `minPrice == null` -> no lower bound.
- `maxPrice == null` -> no upper bound.
- `statuses == null` or empty -> do not filter by status.

**This is the example API's policy**, not automatic JPQL semantics. For an API meaning "fetch only the exact statuses selected by the user," an empty list might need to return an empty list; decide upfront.

### 15.2. Combining Fixed Fragments and Binding Parameters

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public final class ProductQueries {

    public List<Product> search(
            EntityManager em, ProductFilter filter) {

        List<String> predicates = new ArrayList<>();

        StringBuilder jpql = new StringBuilder(
            "SELECT p FROM Product p"
        );

        boolean hasKeyword = filter.keyword() != null
            && !filter.keyword().isBlank();

        if (hasKeyword) {
            predicates.add(
                "LOWER(p.name) LIKE :namePattern ESCAPE '!'"
            );
        }

        if (filter.minPrice() != null) {
            predicates.add("p.price >= :minPrice");
        }

        if (filter.maxPrice() != null) {
            predicates.add("p.price <= :maxPrice");
        }

        boolean hasStatuses = filter.statuses() != null
            && !filter.statuses().isEmpty();

        if (hasStatuses) {
            predicates.add("p.status IN :statuses");
        }

        if (!predicates.isEmpty()) {
            jpql.append(" WHERE ");
            jpql.append(String.join(" AND ", predicates));
        }

        jpql.append(" ORDER BY p.id");

        TypedQuery<Product> query =
            em.createQuery(jpql.toString(), Product.class);

        if (hasKeyword) {
            query.setParameter(
                "namePattern",
                LikePatterns.containsLiteral(
                    filter.keyword().toLowerCase(Locale.ROOT)
                )
            );
        }

        if (filter.minPrice() != null) {
            query.setParameter("minPrice", filter.minPrice());
        }

        if (filter.maxPrice() != null) {
            query.setParameter("maxPrice", filter.maxPrice());
        }

        if (hasStatuses) {
            query.setParameter("statuses", filter.statuses());
        }

        return query.getResultList();
    }
}
```

Here conditions are added to the query using **fixed hardcoded strings in source code**, while user values always pass through `setParameter`. Thus this does not concatenate raw input into JPQL syntax.

When both `minPrice` and `maxPrice` are present, we use `>=` and `<=`, equivalent to closed `BETWEEN`. That lets the same code structure handle one or both bounds seamlessly.

### 15.3. Validating Bounds and Limiting Inputs

Before calling the search method, validate:

```java
if (filter.minPrice() != null
        && filter.maxPrice() != null
        && filter.minPrice().compareTo(filter.maxPrice()) > 0) {
    throw new IllegalArgumentException(
        "minPrice phải nhỏ hơn hoặc bằng maxPrice");
}
```

Also enforce limits on keyword length, ID/status list size, result count, and pagination. A syntactically valid query can still overload the system if it permits `'%...%'` searches over huge tables with unbounded results.

### 15.4. `OR :param IS NULL`: Convenient, Yet Not Always Optimal

A common style:

```jpql
WHERE (:minPrice IS NULL OR p.price >= :minPrice)
  AND (:maxPrice IS NULL OR p.price <= :maxPrice)
```

This keeps a single static query, yet watch out for **null parameter typing** and database execution plans. Some DBs/providers struggle to infer parameter types in `IS NULL` checks or generate suboptimal plans.

Do not treat this as mandatory. For complex filters with many optional fields, constructing predicates conditionally via the Criteria API or fixed JPQL fragments is usually easier to control.

## 16. Criteria API: Expressing the Same Operators in Java

JPQL is not the only way to build these conditions. The JPA Criteria API constructs expressions structurally, which helps as the number of dynamic filters grows.

### 16.1. LIKE via CriteriaBuilder

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Product> cq =
    cb.createQuery(Product.class);

Root<Product> p = cq.from(Product.class);

String pattern = LikePatterns.containsLiteral("bàn");

Predicate nameCondition = cb.like(
    cb.lower(p.get("name")),
    pattern,
    '!'
);
```

Here `cb.like` expresses `LOWER(p.name) LIKE :pattern ESCAPE '!'` with the same matching intent. `CriteriaBuilder.like` overloads accept pattern and escape character appropriately.

### 16.2. BETWEEN via CriteriaBuilder

```java
Path<BigDecimal> pricePath = p.get("price");

Predicate priceCondition = cb.between(
    pricePath,
    new BigDecimal("250000.00"),
    new BigDecimal("890000.00")
);
```

`cb.between` uses the same inclusive endpoint semantics as JPQL `BETWEEN`.

When only one bound is present:

```java
Predicate minPriceCondition = cb.greaterThanOrEqualTo(
    pricePath,
    new BigDecimal("250000.00")
);
```

### 16.3. IN via CriteriaBuilder

```java
List<ProductStatus> statuses = List.of(
    ProductStatus.ACTIVE,
    ProductStatus.DRAFT
);

Predicate statusCondition = p.get("status").in(statuses);
```

Or use `cb.in(expression)` and add values as needed.

Check for empty lists per **API semantics** before building `in`; do not assume an empty `IN` behaves portably across all providers.

### 16.4. Combining Conditions

```java
cq.select(p)
  .where(cb.and(
      nameCondition,
      priceCondition,
      statusCondition
  ))
  .orderBy(cb.asc(p.get("id")));

List<Product> result =
    em.createQuery(cq).getResultList();
```

The snippets in this section illustrate **one combined flow** within a method, with imports from `jakarta.persistence.criteria` alongside `BigDecimal` and `List`. In real code, only add each `Predicate` when its filter is supplied by the user; this cleanly handles single-bounded ranges or omitted statuses.

### 16.5. When to Choose JPQL vs. Criteria API?

| Need | Suggestion |
|---|---|
| Fixed query, few filters | JPQL is concise and readable |
| Few optional filters, simple assembly | JPQL with fixed fragments and named parameters |
| Many dynamic filters, nested AND/OR branches | Criteria API can be easier to organize |
| Compile-time property type checking needed | Criteria metamodel supports this better than string paths |
| Performance-critical query | Compare generated SQL and execution plan; neither API guarantees faster execution on its own |

Both approaches require understanding **`LIKE`, `BETWEEN`, `IN`, and null logic** correctly.

## 17. Performance and Index Design

### 17.1. LIKE with a Leading Wildcard

```jpql
WHERE p.name LIKE '%phím%'
```

A leading `%` wildcard generally prevents standard B-tree prefix index usage. On small tables this may be negligible; on millions of products, the query may have to scan many rows.

If only prefix matching is needed:

```jpql
WHERE p.name LIKE 'Bàn%'
```

the database has a better chance of using an index, depending on collation, operator class, and query plan.

If arbitrary accented/unaccented substring search is required, consider full-text, trigram, or search-engine solutions; those are **system-dependent choices**, not portable JPQL syntax.

### 17.2. LOWER and Functional Indexes

Condition:

```jpql
WHERE LOWER(p.name) LIKE :pattern
```

applies a function to the column; a regular index on `product_name` may not serve it well. Some databases support expression/functional indexes on `LOWER(product_name)` or specialized collations/indexes.

Do not create indexes blindly without knowing workload, selectivity, and query structure. Inspect execution plans with database tools.

### 17.3. BETWEEN and Range Scans

`BETWEEN` on an appropriately indexed numeric/date column often has a chance to use a range scan:

```jpql
WHERE p.price BETWEEN :minPrice AND :maxPrice
```

However, effectiveness still depends on range width, data statistics, combined conditions, and sorting. If the range covers nearly the entire table, the optimizer may prefer a table scan.

### 17.4. IN with Very Large Lists

`IN :ids` with a few values is completely different from a list of tens of thousands of IDs. The DBMS/driver may impose parameter count or SQL length limits; execution planning and parse/bind overhead also grow.

For large lists, consider:

- Capping the number of IDs accepted by the API.
- Batching within database limits and merging results per application semantics.
- Using temporary tables, value tables, table-valued parameters, or DB-specific mechanisms.
- Using `IN (subquery)` instead of pulling all IDs into Java and pushing them back to the DB when the data already lives in a filterable table.
- Checking duplicate IDs, nulls, and output ordering.

**`IN` does not preserve the element order of the input list.** If results must follow the user-supplied ID order, implement explicit sorting rules.

### 17.5. Pagination and ORDER BY

Filtering accurately while still returning tens of thousands of entities remains problematic. Bound the result set:

```java
List<Product> page = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.name LIKE :pattern ESCAPE '!' " +
        "ORDER BY p.id",
        Product.class
    )
    .setParameter("pattern", "%bàn%")
    .setFirstResult(0)
    .setMaxResults(50)
    .getResultList();
```

`setFirstResult`/`setMaxResults` paginate query results. `ORDER BY` makes order predictable; sorting by a non-unique column when paginating easily causes duplicates/skips across pages, so add `p.id` as a tie-breaker.

Never assume a table has inherent order without `ORDER BY`, even when an index optimizes the query.

## 18. Common Mistakes

| Situation | Why It Happens | Fix |
|---|---|---|
| Searching `100%` matches `100abc` too | `%` in `LIKE` is a wildcard | Use `ESCAPE` and escape user input |
| Searching SKU `KB_003` matches `KB-003` | `_` matches any single character | Use `=` for exact match, or `LIKE ... ESCAPE` |
| `LIKE '%term%'` behaves unexpectedly on casing | Case sensitivity depends on DB/collation | `LOWER` both sides or use appropriate collation |
| User types unaccented text against accented data | Lowercasing does not remove Vietnamese accents | Define appropriate normalization/collation/search |
| Query uses `products.product_name` in JPQL | JPQL uses entity and property names | `FROM Product p WHERE p.name ...` |
| Concatenated raw user keyword into query | Mixes input with syntax, quote/injection bugs | Bind `:pattern` via `setParameter` |
| Upper bound price is included | `BETWEEN` is inclusive of both endpoints | If upper bound must be excluded, use `< :max` |
| Daily report misses end-of-day records | Used `23:59:59` as upper bound | Use `>= start AND < nextDayStart` |
| Passed `from > to` without swapping | `BETWEEN` does not reorder bounds | Validate before querying |
| Passed null to a `BETWEEN` bound | Null does not mean "infinite" | Only add predicate for non-null bounds |
| Empty `IN :ids` fails or acts strangely | Empty collections are not portable | Handle empty branch per API intent |
| `NOT IN` returns zero rows when list has null | UNKNOWN in three-valued logic | Strip/reject nulls in the list |
| `NOT LIKE` skips rows with null description | UNKNOWN is not selected by `WHERE` | Add `IS NULL OR ...` when needed |
| `IN` with string enum list fails type check | Entity attribute has enum type | Bind `ProductStatus` instead of arbitrary strings |
| `p.tags IN :tags` is invalid | `p.tags` is a collection-valued path | `JOIN p.tags t WHERE t.id IN :ids` |
| `IN` with multiple IDs returns wrong order | `IN` does not preserve input order | Add explicit `ORDER BY`/sort rule |
| Combining `OR` and `AND` returns extra rows | Operator precedence | Use parentheses matching logic |
| `LIKE`/`LOWER` on large table is slow | Leading wildcard, functions, unindexed columns | Check SQL/plan; consider specialized indexes/search |
| Null optional predicate drops all rows | Comparing with null yields UNKNOWN | Build dynamic query conditionally |
| Valid JPQL matches differently on DB | Collation, timezone, types, dialect | Test against realistic data and target DB |

## 19. Practice Exercises

### Exercise 1 — Distinguishing Three Forms of LIKE

Using the illustrative `Product` table, write three queries:

1. Name starting with `"Bàn"`.
2. Name ending with `"không dây"`.
3. Name containing `"phím"` anywhere.

Specify the `LIKE` pattern to bind and predict which Products could be selected under your active collation.

### Exercise 2 — Matching a Literal Percent Sign

Add a Product named `"USB 100% chính hãng"`. Build a literal substring search for `"100%"`. Compare:

```jpql
WHERE p.name LIKE :pattern
```

with:

```jpql
WHERE p.name LIKE :pattern ESCAPE '!'
```

Use the `LikePatterns.containsLiteral` helper and check which names are returned. Explain why `%100%%` is not a valid literal pattern.

### Exercise 3 — Matching SKUs with Underscores

Given two SKUs: `KB_003` and `KB-003`. Write a condition using `=` to select only the first SKU, then write a `LIKE ... ESCAPE '!'` condition selecting SKUs with literal prefix `KB_`.

Explain the difference between a literal `_` and the single-character wildcard.

### Exercise 4 — Inclusive BETWEEN Bounds

Create Products priced at exactly `250000.00`, `500000.00`, and `890000.00`. Use:

```jpql
WHERE p.price BETWEEN :min AND :max
```

with `min = 250000` and `max = 890000`. Predict which three products are selected. Then change the upper bound to `p.price < :max` and explain the difference.

### Exercise 5 — Time Interval for a Single Day

Insert several Products with `createdAt` at:

- `00:00:00` on Nov 15 in business timezone.
- `12:30:00` on the same day.
- `23:59:59.900` on the same day.
- `00:00:00` on Nov 16.

Write a `>= startInclusive AND < endExclusive` condition for Nov 15 and determine which records are selected. Compare with `BETWEEN` using `23:59:59` as the upper bound.

### Exercise 6 — IN with Enums and Empty Lists

Create Products in `ACTIVE`, `DRAFT`, and `ARCHIVED` statuses. Write:

```jpql
WHERE p.status IN :statuses
```

Bind `List.of(ACTIVE, DRAFT)`. Next, test an empty list and design two policies: returning an empty result or skipping the status filter. Which type of API suits each policy?

### Exercise 7 — NOT IN with Null

Imagine an exclusion set containing `ARCHIVED` and `NULL`. Analyze why an `ACTIVE` Product might not be selected by `NOT IN`. Sanitize input so the exclusion list cannot contain null, or use separate conditions when handling null statuses.

### Exercise 8 — JPQL Subqueries

Write a query fetching all Products belonging to an enabled `Category` using `IN (SELECT ...)`. Rewrite it using `JOIN p.category c` and compare the meaning. Inspect the SQL generated by your provider to see how relationship paths map to FKs and JOINs.

### Exercise 9 — Optional Filters

Build an API accepting `keyword`, `minPrice`, `maxPrice`, and `statuses`. Handle:

- Only `keyword`.
- Only `minPrice`.
- Both `min` and `max`.
- Only `statuses`.
- No filters.
- Empty `statuses` list.

Use fixed JPQL fragments or the Criteria API to add exact predicates. Do not pass null into `BETWEEN` or empty collections into `IN` by default.

### Exercise 10 — Chaining AND/OR Conditions

Compare:

```jpql
WHERE p.status = :active
   OR p.status = :draft
  AND p.price < :maximum
```

and:

```jpql
WHERE (p.status = :active OR p.status = :draft)
  AND p.price < :maximum
```

Create an `ACTIVE` Product priced above `maximum` and predict which query may return it. Rewrite the second form using `IN`.

### Exercise 11 — Measuring Performance

Generate enough data to observe query plans. Compare:

```jpql
WHERE p.name LIKE :prefixPattern
```

with:

```jpql
WHERE p.name LIKE :containsPattern
```

and:

```jpql
WHERE LOWER(p.name) LIKE :containsPattern
```

Measure execution plans on your database. Explain why a B-tree index does not inherently optimize substring searches with a leading `%`.

## 20. Core Takeaways

**`LIKE`, `BETWEEN`, and `IN` are three filtering tools with distinct semantics in JPQL**: `LIKE` matches string patterns using `%`/`_`, `BETWEEN` checks a range **inclusive of both endpoints**, and `IN` checks whether a value belongs to a set of choices or a subquery result.

When using `LIKE` with user keywords, **bind parameters** and use **`ESCAPE`** if `%`/`_` must be treated literally. When filtering timestamps by calendar day, prefer **`>= startInclusive AND < endExclusive`** instead of guessing end-of-day timestamps. When using `IN`, pass properly typed collections, **handle empty lists and nulls intentionally**, and be especially cautious with `NOT IN`.

Finally, JPQL operates on **entity attributes and types**, while actual matching behavior also depends on collations, timezones, transactions, and the database. Optional conditions should be constructed explicitly rather than using null as a "skip filter" command. Semantically accurate queries, safe parameterization, and sound indexing/pagination strategies keep data-filtering APIs clear, reliable, and scalable.
