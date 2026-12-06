# Filtering Data with Comparison, Logical, and NULL Conditions

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge group:** JPQL Basics

In JPA applications, queries usually do not just fetch every entity; they need to **filter for the exact dataset matching business conditions**: products priced within an allowed range, unshipped orders, customers with an email, active accounts, or records not yet assigned to any category. **JPQL (Jakarta Persistence Query Language)** provides the **WHERE** clause, **comparison** operators, **logical** operators, **NULL checks**, and convenient expressions such as **BETWEEN**, **IN**, and **LIKE** to express those requirements at the level of **entities and Java attributes**.

Example:

~~~java
List<Product> products = em.createQuery(
    """
    select p
    from Product p
    where p.price >= :minPrice
      and p.active = true
      and p.deletedAt is null
    order by p.price asc
    """,
    Product.class
)
.setParameter("minPrice", new BigDecimal("100000.00"))
.getResultList();
~~~

The JPQL snippet reads entity attributes **p.price**, **p.active**, and **p.deletedAt**, rather than writing database column names like **unit_price**, **is_active**, or **deleted_at** if the Java properties have different names. The JPA provider is responsible for translating JPQL into SQL matching the mapping and dialect.

The easiest place to introduce subtle bugs is not **>** or **=**, but **NULL**: in SQL/JPQL, comparing against a NULL value usually yields **UNKNOWN** rather than **TRUE** or **FALSE**. Therefore:

~~~sql
-- Wrong idea for a query checking NULL values:
WHERE p.deletedAt = NULL

-- Correct way in JPQL:
WHERE p.deletedAt IS NULL
~~~

This lesson moves from basic syntax to combining multiple conditions, three-valued truth tables, safe parameters, optional relationships, performance, and testing. After studying it, you will be able to write accurate JPQL filters even when data has missing values or users provide optional search criteria.

## 1. JPQL Filters Entities, Not SQL Tables Directly

JPQL looks like SQL, but uses **entity names** and **persistent attributes**:

~~~java
select p
from Product p
where p.price > :minimum
~~~

Here:

- **Product** is the JPA entity name, defaulting to the class name unless overridden in **@Entity(name = "...")**.
- **p** is the identification variable (alias) representing the `Product` entity.
- **p.price** is the JPA-mapped property path.
- **:minimum** is a named parameter; the provider binds its value when the query runs.
- **WHERE** selects entities satisfying the conditional expression; it does not directly modify the database.
- **SELECT p** returns `Product` entities; scalars/DTOs can be selected in other use cases.

The corresponding SQL might be:

~~~sql
SELECT p.id, p.code, p.name, p.unit_price, p.is_active, p.deleted_at
FROM products p
WHERE p.unit_price > ?;
~~~

The SQL is purely illustrative: column lists, aliases, SQL casts, and placeholder styles are decided by the provider.

### 1.1. Do Not Use Table/Column Names in JPQL

If the entity is declared as:

~~~java
@Entity
@Table(name = "products")
public class Product {
    @Column(name = "unit_price")
    private BigDecimal price;
}
~~~

then JPQL uses **Product** and **p.price**, not **products** and **p.unit_price**:

~~~java
// Correct:
"select p from Product p where p.price >= :minPrice"

// Incorrect for the given mapping:
"select p from products p where p.unit_price >= :minPrice"
~~~

When table/column-based syntax is genuinely needed, that is **native SQL** (e.g., `EntityManager.createNativeQuery`), not JPQL.

### 1.2. WHERE Only Affects Selected Rows

A query:

~~~java
select p from Product p where p.active = true
~~~

does not modify `active`, does not delete inactive records, and does not alter the persistence context on its own just because `WHERE` has a condition. It determines the set of entities returned at query execution time based on database state, transaction, flush mode, and provider.

## 2. Data Model Used Throughout the Lesson

We use **Product** optionally associated with **Category**, having price, name, status, and soft-deletion timestamp. Some sample data intentionally holds NULL to illustrate behavior.

### 2.1. Category Entity

~~~java
package com.example.catalog;

import jakarta.persistence.*;

@Entity
@Table(name = "categories")
public class Category {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 100)
    private String name;

    protected Category() { }

    public Category(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Tên danh mục không hợp lệ");
        }
        this.name = name;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
}
~~~

### 2.2. Product Entity

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "code", nullable = false, unique = true, length = 40)
    private String code;

    @Column(name = "name", nullable = false, length = 160)
    private String name;

    @Column(name = "unit_price", precision = 19, scale = 2)
    private BigDecimal price;

    @Column(name = "stock_quantity")
    private Integer stockQuantity;

    @Column(name = "is_active", nullable = false)
    private boolean active;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    protected Product() { }

    public Product(
            String code,
            String name,
            BigDecimal price,
            Integer stockQuantity,
            boolean active,
            Category category) {
        this.code = Objects.requireNonNull(code);
        this.name = Objects.requireNonNull(name);
        this.price = price;
        this.stockQuantity = stockQuantity;
        this.active = active;
        this.category = category;
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public Integer getStockQuantity() { return stockQuantity; }
    public boolean isActive() { return active; }
    public Instant getDeletedAt() { return deletedAt; }
    public Category getCategory() { return category; }

    public void markDeleted(Instant when) {
        this.deletedAt = Objects.requireNonNull(when);
    }
}
~~~

Here **price**, **stockQuantity**, **category**, and **deletedAt** can be NULL; **active** is a primitive boolean so it cannot hold NULL in the Java object. This is a choice for the example, not a universal rule for all `Product` entities.

### 2.3. Illustrative SQL Schema

~~~sql
CREATE TABLE categories (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    unit_price NUMERIC(19, 2),
    stock_quantity INTEGER,
    is_active BOOLEAN NOT NULL,
    deleted_at TIMESTAMP WITH TIME ZONE,
    category_id BIGINT REFERENCES categories(id)
);
~~~

The syntax above is a PostgreSQL example; data types and ID generation vary by RDBMS. JPQL is largely independent of those SQL differences.

### 2.4. Hypothetical Dataset for Predicting Results

| Code | Name | Price (VND) | Quantity | Active | deletedAt | Category |
|---|---|---:|---:|---|---|---|
| P01 | Laptop Basic | 12000000 | 4 | true | NULL | Electronics |
| P02 | Mouse Wireless | 350000 | 20 | true | NULL | Electronics |
| P03 | Chair Office | 950000 | 0 | true | NULL | Furniture |
| P04 | Desk Wood | 2500000 | NULL | false | NULL | Furniture |
| P05 | Mystery Box | NULL | NULL | true | NULL | NULL |
| P06 | Keyboard Old | 700000 | 3 | true | Has timestamp | Electronics |
| P07 | Cable USB | 100000 | 15 | true | NULL | NULL |
| P08 | Monitor | 3500000 | 2 | false | NULL | Electronics |

This table is merely a dataset for explaining expressions, not data automatically written into a DB. Subsequent examples assume corresponding values exist.

## 3. Common Comparison Operators

JPQL supports comparison operators applicable to expressions of compatible types:

| Operator | Meaning | Example |
|---|---|---|
| **=** | Equal | p.code = :code |
| **<>** | Not equal | p.code <> :code |
| **>** | Greater than | p.price > :price |
| **>=** | Greater than or equal to | p.price >= :minPrice |
| **<** | Less than | p.stockQuantity < :limit |
| **<=** | Less than or equal to | p.price <= :maxPrice |

**<>** is the standard inequality operator in JPQL. Do not use Java operators **!=** or **==** in portable JPQL queries, even though some providers may support them as extensions.

### 3.1. Filtering for an Exact Value

~~~java
Product found = em.createQuery(
    """
    select p
    from Product p
    where p.code = :code
    """,
    Product.class
)
.setParameter("code", "P02")
.getSingleResult();
~~~

If no matching record exists, **getSingleResult()** may throw **NoResultException**; if multiple rows match, it may throw **NonUniqueResultException**. Even if `code` is unique in the database (at most one row), you still need to handle the non-existent case.

An alternative when a record might not be found:

~~~java
List<Product> found = em.createQuery(
    "select p from Product p where p.code = :code",
    Product.class
)
.setParameter("code", "P02")
.setMaxResults(1)
.getResultList();
~~~

### 3.2. Filtering by Greater-Than / Less-Than Thresholds

~~~java
List<Product> expensive = em.createQuery(
    """
    select p
    from Product p
    where p.price > :threshold
    """,
    Product.class
)
.setParameter("threshold", new BigDecimal("1000000.00"))
.getResultList();
~~~

With the dataset, products priced **greater than 1,000,000** are P01, P04, and P08, including inactive ones because the query does not filter `active`. P05 has `price` NULL and **does not match**, not because price is treated as zero, but because comparing against NULL evaluates to UNKNOWN.

### 3.3. Distinguishing `>` and `>=` at Boundaries

~~~java
// Include products priced at exactly 350000:
"select p from Product p where p.price >= :minPrice"
~~~

If `minPrice = 350000`, P02 is kept. With **p.price > :minPrice**, P02 is excluded. Inclusive/exclusive boundaries matter greatly for prices, due dates, cursor pagination, or "at least" policies.

### 3.4. Comparing Different Data Types

- **BigDecimal/BigInteger and numeric fields:** use parameters of the matching type; do not compare monetary values as strings.
- **Integer/Long:** numeric comparisons must match the JPA/provider types.
- **String:** equality often depends on database/collation string comparison rules, especially letter casing, Vietnamese diacritics, and Unicode.
- **Instant/LocalDate/LocalDateTime:** time comparisons depend on column type, precision, and mapping timezone.
- **Enum:** compare with the corresponding enum value; do not hardcode string names in the query when you can bind a typed enum.
- **Entity-valued associations:** you can compare associations with an appropriate entity reference, or compare IDs via a path.

Do not apply every operator to every type. For example, ordering (`>`) on entity objects is not a portable sorting operation; compare meaningful scalar attributes instead.

### 3.5. Parameter Binding Instead of String Concatenation

Do not write:

~~~java
String jpql =
    "select p from Product p where p.code = '" + userInput + "'";
~~~

Use:

~~~java
TypedQuery<Product> query = em.createQuery(
    "select p from Product p where p.code = :code",
    Product.class
);
query.setParameter("code", userInput);
~~~

Parameter binding separates query structure from input data, reducing injection risks and quote/escape bugs, and allows the provider to handle typing appropriately.

**Parameters only substitute data, not entity names, columns, aliases, or arbitrary JPQL snippets.** For dynamic sorting or dynamic predicates, use a controlled whitelist of attributes/query structures.

## 4. Logical Operators AND, OR, NOT

A `WHERE` expression can combine multiple conditions:

~~~java
select p
from Product p
where p.active = true
  and p.price >= :minPrice
  and p.deletedAt is null
~~~

Here a product must satisfy **all** conditions simultaneously:
1. `active = true`;
2. `price >= minPrice`;
3. `deletedAt IS NULL`.

### 4.1. AND: Every Condition Must Be True

~~~java
List<Product> available = em.createQuery(
    """
    select p
    from Product p
    where p.active = true
      and p.stockQuantity > 0
      and p.deletedAt is null
    """,
    Product.class
).getResultList();
~~~

In the dataset, P01, P02, and P07 are selected. P03 has `stockQuantity = 0`; P05 has `stockQuantity` NULL; P06 has `deletedAt`; P04/P08 are not active.

### 4.2. OR: At Least One Branch Must Be True

~~~java
List<Product> selected = em.createQuery(
    """
    select p
    from Product p
    where p.stockQuantity = 0
       or p.price < :budget
    """,
    Product.class
)
.setParameter("budget", new BigDecimal("200000.00"))
.getResultList();
~~~

P03 has `stockQuantity = 0` and P07 has `price = 100000`, so both are selected. Rows where both sides are UNKNOWN are not selected; this is explained by three-valued logic.

### 4.3. NOT: Negating an Expression

~~~java
select p
from Product p
where not (p.active = true)
~~~

For a non-nullable `active` field, this is effectively equivalent to **p.active = false**, selecting P04 and P08. However, for expressions involving NULL, **NOT UNKNOWN remains UNKNOWN**, not TRUE.

For example:

~~~java
select p
from Product p
where not (p.price > :threshold)
~~~

does not select P05 whose `price` is NULL, because **NOT (NULL > threshold)** is UNKNOWN. If you want to treat NULL as "not priced above the threshold," write it explicitly:

~~~java
where p.price <= :threshold or p.price is null
~~~

### 4.4. Operator Precedence

In JPQL conditions, **NOT** has higher logical precedence than **AND**, and **AND** has higher precedence than **OR**. Therefore:

~~~java
where p.active = true
  or p.stockQuantity = 0
  and p.deletedAt is null
~~~

is grouped logically as:

~~~java
where p.active = true
   or (p.stockQuantity = 0 and p.deletedAt is null)
~~~

If business logic actually requires **active or stock equal to 0**, while always being non-deleted, you must add parentheses:

~~~java
where (p.active = true or p.stockQuantity = 0)
  and p.deletedAt is null
~~~

These two queries can return very different results. **Use parentheses proactively** whenever mixing `AND` and `OR`, even if you already know precedence; it helps maintainers understand the exact requirement.

### 4.5. A Multi-Condition Business Example

Requirement: "Find products that are not deleted, currently active, and **either** in stock **or** priced under 500,000."

~~~java
List<Product> results = em.createQuery(
    """
    select p
    from Product p
    where p.deletedAt is null
      and p.active = true
      and (
          p.stockQuantity > 0
          or p.price < :cheapPrice
      )
    """,
    Product.class
)
.setParameter("cheapPrice", new BigDecimal("500000.00"))
.getResultList();
~~~

In the dataset, P01, P02, and P07 are kept because `stock > 0`; P03 does not have `stock > 0` and its price is 950000; P05 has `stock` NULL and `price` NULL so both sides of `OR` are UNKNOWN and it is excluded.

## 5. Three-Valued Logic: TRUE, FALSE, UNKNOWN

This is central when filtering data that may contain NULL. In SQL and JPQL, a conditional expression can evaluate to one of three states:

- **TRUE**: the condition is confirmed true.
- **FALSE**: the condition is confirmed false.
- **UNKNOWN**: insufficient information to conclude true/false, usually due to comparing with NULL.

When `WHERE` is applied, **only rows whose predicate evaluates to TRUE are returned**. Rows evaluating to FALSE or UNKNOWN do not pass the filter.

### 5.1. Why Is NULL Not Zero or an Empty String?

**NULL** represents the absence of a value in the relational model. It is not automatically treated as:
- The number 0;
- An empty string;
- A default date/time;
- Boolean `false`;
- An entity "with ID 0."

If `Product.price` is NULL, **p.price > 100000** does not return `false` in the ordinary mathematical sense; the result is UNKNOWN.

### 5.2. Direct Comparisons Against NULL

| Expression | Result if `price` is NULL |
|---|---|
| `price = 100000` | UNKNOWN |
| `price <> 100000` | UNKNOWN |
| `price > 100000` | UNKNOWN |
| `price >= 100000` | UNKNOWN |
| `price < 100000` | UNKNOWN |
| `price <= 100000` | UNKNOWN |
| `price = NULL` | UNKNOWN; do not use to check for NULL |
| `price <> NULL` | UNKNOWN; do not use to find NOT NULL |
| `price IS NULL` | TRUE |
| `price IS NOT NULL` | FALSE |

This is why neither **= NULL** nor **<> NULL** is the proper way to check for NULL values in JPQL.

### 5.3. Truth Table for NOT

| P | NOT P |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

### 5.4. Truth Table for AND

| P | Q | P AND Q |
|---|---|---|
| TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE |
| TRUE | UNKNOWN | UNKNOWN |
| FALSE | TRUE | FALSE |
| FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE |
| UNKNOWN | TRUE | UNKNOWN |
| UNKNOWN | FALSE | FALSE |
| UNKNOWN | UNKNOWN | UNKNOWN |

**FALSE AND UNKNOWN = FALSE** because a single false side makes the entire `AND` condition impossible to be true.

### 5.5. Truth Table for OR

| P | Q | P OR Q |
|---|---|---|
| TRUE | TRUE | TRUE |
| TRUE | FALSE | TRUE |
| TRUE | UNKNOWN | TRUE |
| FALSE | TRUE | TRUE |
| FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | UNKNOWN |
| UNKNOWN | TRUE | TRUE |
| UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN |

**TRUE OR UNKNOWN = TRUE** because one side is definitely true.

### 5.6. Example Explaining Non-Intuitive Results

Suppose P05 has **price = NULL**, **stockQuantity = NULL**, **active = true**.

~~~java
where p.price >= :minimum or p.active = true
~~~

Evaluation for P05:

~~~text
NULL >= 100000  → UNKNOWN
active = true   → TRUE
UNKNOWN OR TRUE → TRUE
~~~

P05 is returned.

However:

~~~java
where p.price >= :minimum and p.active = true
~~~

becomes:

~~~text
UNKNOWN AND TRUE → UNKNOWN
~~~

P05 is not returned.

Similarly:

~~~java
where not (p.price >= :minimum)
~~~

becomes **NOT UNKNOWN = UNKNOWN**, so P05 is still not selected.

**Core conclusion:** comparisons on data containing NULL cannot be reasoned about purely with Java's two-valued boolean logic.

## 6. IS NULL and IS NOT NULL: Checking Missing Data

To find rows with a NULL value, use **IS NULL**:

~~~java
List<Product> productsWithoutPrice = em.createQuery(
    """
    select p
    from Product p
    where p.price is null
    """,
    Product.class
).getResultList();
~~~

With the dataset, this query returns **P05**, because its **price** is NULL.

To find rows with a known price:

~~~java
select p
from Product p
where p.price is not null
~~~

The query returns every `Product` except P05, regardless of `active` or `deletedAt` unless additional conditions are added.

### 6.1. Wrong: Using `= null` or `<> null`

~~~java
// Wrong:
where p.category = null

// Wrong:
where p.deletedAt <> null

// Right:
where p.category is null

// Right:
where p.deletedAt is not null
~~~

**IS NULL** is a special predicate for checking absence. **=** and **<>** are value comparisons; when NULL is involved, they do not evaluate to TRUE as many expect.

JPQL keywords are case-insensitive, but you should keep casing consistent across the project.

### 6.2. Checking an Optional Association

Since `Product.category` is a nullable `@ManyToOne` association:

~~~java
List<Product> uncategorized = em.createQuery(
    """
    select p
    from Product p
    where p.category is null
    """,
    Product.class
).getResultList();
~~~

This query selects **P05** and **P07**.

When checking **has a category**:

~~~java
where p.category is not null
~~~

The condition can be translated by the provider into checking FK **category_id IS NOT NULL** or an equivalent SQL expression. Do not assume a query must JOIN `categories` merely to check whether the association is NULL.

### 6.3. Checking Soft Delete

For example, `Product` has:

~~~java
@Column(name = "deleted_at")
private Instant deletedAt;
~~~

"Not soft-deleted" rule:

~~~java
where p.deletedAt is null
~~~

"Marked as deleted" rule:

~~~java
where p.deletedAt is not null
~~~

To list products currently on sale:

~~~java
where p.active = true
  and p.deletedAt is null
~~~

**The two attributes `active` and `deletedAt` have distinct meanings.** `active = false` may mean temporarily paused from sale without being deleted; non-null `deletedAt` means soft-deleted in this model.

Do not omit the soft-delete condition in business queries just because short `WHERE` examples leave it out. In multi-tenant systems, tenant conditions must also be applied consistently or via an appropriate access-control mechanism.

### 6.4. NULL on Enum/Boolean

Suppose there is an enum:

~~~java
public enum ReviewStatus {
    PENDING, APPROVED, REJECTED
}
~~~

and field:

~~~java
@Enumerated(EnumType.STRING)
private ReviewStatus reviewStatus;
~~~

then you can filter:

~~~java
where p.reviewStatus is null
~~~

if the field is nullable. On the other hand, if a boolean field is primitive:

~~~java
private boolean active;
~~~

then **active** in the Java object cannot be null, and the schema declares `NOT NULL`. If you want three states **true/false/undetermined**, use the **`Boolean`** wrapper with a nullable mapping and define business semantics clearly; in that case **where e.flag = false** will not return rows where `flag` is NULL.

### 6.5. NULL Columns vs. Empty Strings

Condition:

~~~java
where p.name is null
~~~

differs from:

~~~java
where p.name = ''
~~~

In many RDBMSs, an empty string is a concrete value; in some products like Oracle, empty strings have special NULL rules. Do not write a JPQL query expecting every database to distinguish NULL and empty strings identically in every configuration.

In the sample model, `name` is `NOT NULL`, yet an application might still encounter **name = ''** if data was valid at the DB level while disallowed in the domain. Enforce proper validation/constraints instead of relying on query filters to mask invalid data.

## 7. BETWEEN: Filtering Values Within a Range

**BETWEEN** expresses a range condition **inclusive of both endpoints**.

~~~java
List<Product> midRange = em.createQuery(
    """
    select p
    from Product p
    where p.price between :minimum and :maximum
    """,
    Product.class
)
.setParameter("minimum", new BigDecimal("300000.00"))
.setParameter("maximum", new BigDecimal("1000000.00"))
.getResultList();
~~~

In the dataset: P02 (350000), P03 (950000), and P06 (700000) match; P06 still appears because the query does not filter `deletedAt`.

### 7.1. BETWEEN Is Equivalent to Two Inclusive Comparisons

Semantically:

~~~java
p.price between :min and :max
~~~

is equivalent to:

~~~java
p.price >= :min and p.price <= :max
~~~

for typical operands of compatible types. If `price` is NULL, the result is UNKNOWN and the row is not selected.

### 7.2. NOT BETWEEN

~~~java
where p.price not between :min and :max
~~~

corresponds to negating the in-range condition. However, **NULL price is not automatically considered outside the range**: `NOT UNKNOWN` remains `UNKNOWN`.

If business logic says "outside the range or unpriced," write:

~~~java
where p.price not between :min and :max
   or p.price is null
~~~

### 7.3. Time Intervals and Day Boundaries

Suppose an **Order** entity has:

~~~java
@Column(name = "created_at", nullable = false)
private Instant createdAt;
~~~

To fetch orders from `start` **inclusive** to `end` **exclusive**:

~~~java
List<Order> orders = em.createQuery(
    """
    select o
    from Order o
    where o.createdAt >= :start
      and o.createdAt < :end
    """,
    Order.class
)
.setParameter("start", startInstant)
.setParameter("end", endInstant)
.getResultList();
~~~

This example assumes `Order` is a mapped entity with a `createdAt` property. The **[start, end)** interval is convenient when partitioning consecutive days/months, because you do not need to guess an "end of day" timestamp down to milliseconds/microseconds/nanoseconds.

~~~text
Day 01: [00:00 Day 01, 00:00 Day 02)
Day 02: [00:00 Day 02, 00:00 Day 03)
~~~

If using **BETWEEN**, `end` is inclusive, so `end` must be defined strictly according to business rules. Pay attention to timezones, DB precision, and the differences between **Instant**, **LocalDateTime**, and **LocalDate**.

### 7.4. Ensure Minimum Is Not Greater Than Maximum

If a user sends `minPrice > maxPrice`, a `BETWEEN` query may return zero rows instead of reporting a validation error. In the API, validate:

~~~java
if (minPrice != null && maxPrice != null
        && minPrice.compareTo(maxPrice) > 0) {
    throw new IllegalArgumentException(
        "minPrice không được lớn hơn maxPrice");
}
~~~

Handling invalid input is the responsibility of the application layer, not an automatic task of JPQL.

## 8. IN and NOT IN: Filtering Multiple Values

**IN** tests whether a value belongs to a set.

~~~java
List<Product> products = em.createQuery(
    """
    select p
    from Product p
    where p.code in :codes
    """,
    Product.class
)
.setParameter("codes", List.of("P01", "P03", "P07"))
.getResultList();
~~~

In the dataset, the query selects P01, P03, and P07. In a real application, the list may come from a validated request.

### 8.1. IN with a Fixed Set

~~~java
select p
from Product p
where p.code in ('P01', 'P02', 'P03')
~~~

This is JPQL syntax with string literals. However, for user-supplied values, bind parameters rather than concatenating literals.

### 8.2. IN with a Collection Parameter

~~~java
TypedQuery<Product> query = em.createQuery(
    "select p from Product p where p.code in :codes",
    Product.class
);

query.setParameter(
    "codes",
    List.of("P02", "P08")
);
~~~

Collection binding is standard practice with Hibernate and modern JPA providers supporting collection-valued parameters in `IN`. Exact portability and how the provider expands placeholders depend on spec/provider versions; verify your target configuration, especially for empty collections and large lists.

### 8.3. Empty Set: Do Not Generate `IN ()`

An input:

~~~java
List<String> codes = List.of();
~~~

should not blindly be bound to **IN :codes** expecting every database/provider to behave identically. SQL **IN ()** is invalid syntax in many dialects.

Choose explicit business semantics:
- Empty filter list means **select nothing**: return `List.of()` without querying.
- Empty list means **no filter applied**: omit the `IN` predicate.
- Empty list is an invalid request: throw a validation error.

Example when empty means no results:

~~~java
public List<Product> findByCodes(
        EntityManager em, List<String> codes) {
    if (codes == null || codes.isEmpty()) {
        return List.of();
    }

    return em.createQuery(
        "select p from Product p where p.code in :codes",
        Product.class
    )
    .setParameter("codes", codes)
    .getResultList();
}
~~~

### 8.4. NOT IN and the NULL Trap

~~~java
where p.code not in :excludedCodes
~~~

If **excludedCodes contains NULL**, the expression can evaluate to UNKNOWN even for values not in the list. Specifically in SQL, **NOT IN (1, NULL)** generally matches nothing other than failing on `1` because **NOT (value = 1 OR value = NULL)** evaluates to UNKNOWN.

Logic example:

~~~text
code = 'P02'
'P02' IN ('P01', NULL)
  = FALSE OR UNKNOWN
  = UNKNOWN

'P02' NOT IN ('P01', NULL)
  = NOT UNKNOWN
  = UNKNOWN
→ WHERE does not select P02.
~~~

**Do not accidentally allow NULL inside a collection passed to `NOT IN`.** Validate or filter out null values according to business rules.

If you want to exclude rows based on a complex query result, consider **NOT EXISTS** with explicit correlation, especially when the subquery might return NULL. Do not claim `NOT EXISTS` and `NOT IN` are always equivalent in the presence of NULL.

### 8.5. Very Large IN Lists

A list of tens of thousands of IDs can produce huge SQL, exceed DB/driver bind-parameter limits, or yield poor execution plans.

For large volumes, you can:
- Partition the input into manageable chunks and merge results intentionally;
- Use temporary/staging tables, table-valued parameters, or DB-specific native SQL;
- Use a subquery/join instead of transferring all IDs to Java and back;
- Inspect execution plans and dialect limits.

This is a query/filter performance problem, not solvable merely by tweaking `IN` syntax.

## 9. LIKE: Pattern Matching on Strings

**LIKE** is used for string pattern matching. Two common special characters in patterns are:

- **%**: represents **zero or more** characters.
- **_**: represents **a single** character.

Example:

~~~java
List<Product> laptops = em.createQuery(
    """
    select p
    from Product p
    where p.name like :pattern
    """,
    Product.class
)
.setParameter("pattern", "Laptop%")
.getResultList();
~~~

With the dataset, the result is P01.

### 9.1. Basic LIKE Patterns

| Pattern | Meaning |
|---|---|
| `'Laptop%'` | Starts with Laptop |
| `'%Wireless%'` | Contains Wireless |
| `'%Office'` | Ends with Office |
| `'P0_'` | Three characters: P, 0, and any single character |
| `'%'` | Matches any non-NULL string, including empty strings depending on DB semantics |

Note that **LIKE '%'** does not find rows where the property is NULL. `NULL LIKE '%'` is UNKNOWN, so NULL rows are still excluded.

### 9.2. LIKE Parameters Must Include Wildcards When Needed

To search for strings containing a phrase:

~~~java
String keyword = "Wireless";

query.setParameter("pattern", "%" + keyword + "%");
~~~

Do not confuse **LIKE :keyword** with the provider automatically adding `%`; it does not do so. If `keyword = "Wireless"` without `%`, the query normally matches only strings equal to `"Wireless"` per LIKE semantics.

### 9.3. Case-Insensitive Matching: Considering LOWER

~~~java
List<Product> matched = em.createQuery(
    """
    select p
    from Product p
    where lower(p.name) like :pattern
    """,
    Product.class
)
.setParameter("pattern", "%wireless%")
.getResultList();
~~~

Lowercasing the input:

~~~java
String normalized =
    keyword.toLowerCase(Locale.ROOT);
String pattern = "%" + normalized + "%";
~~~

This is a common way to do case-insensitive searches via case folding, yet **actual results still depend on Unicode, locale, collation, and the database**. Vietnamese diacritics may not be handled as users expect with `LOWER` alone; design appropriate search/collation/full-text strategies.

In addition, wrapping a column in **lower(p.name)** can make it harder for the database to use a standard index on `name`; function-based indexes or dedicated search engines may be needed.

### 9.4. Escaping `%` and `_` in User Input

If a user enters a string containing **%** or **_**, concatenating it directly into the pattern gives those characters wildcard meaning instead of literal meaning.

For instance, a user searches for the **%** character in a product name. To make `LIKE` treat `%` as an ordinary character, use **ESCAPE** in JPQL.

~~~java
TypedQuery<Product> query = em.createQuery(
    """
    select p
    from Product p
    where p.name like :pattern escape '!'
    """,
    Product.class
);
~~~

Helper function to build the literal pattern segment:

~~~java
static String escapeLike(String text) {
    return text
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}
~~~

Bind:

~~~java
String pattern = "%" + escapeLike(userInput) + "%";
query.setParameter("pattern", pattern);
~~~

Here **!** is chosen as the escape character:
- **!%** means a literal `%` character;
- **!_** means a literal `_` character;
- **!!** means a literal `!` character.

Escaping wildcards is **different** from preventing SQL injection. **Named parameters** bind data instead of concatenating query syntax; **escapeLike** preserves literal search semantics for `%` and `_` in the pattern. The two solve different problems.

### 9.5. NOT LIKE with NULL

~~~java
where p.name not like :pattern
~~~

does not automatically select rows with **name NULL**. If `name` is nullable and you want "does not match pattern or has no name yet," add:

~~~java
where p.name not like :pattern
   or p.name is null
~~~

In the sample entity, `name` is `NOT NULL`, so NULL is prevented by the DB constraint if the schema is consistent.

### 9.6. LIKE Does Not Replace Full-Text Search

A leading-wildcard pattern:

~~~java
where lower(p.name) like '%keyword%'
~~~

may scan many rows, especially on large tables. For natural language search, Vietnamese text, multi-keyword queries, typo tolerance, or ranking, consider full-text indexes or dedicated search engines. JPQL `LIKE` is best suited for simple string filters whose semantics users understand.

## 10. Logical Operators and NULL Sets with IS EMPTY, MEMBER OF

Beyond **IS NULL**, JPA offers predicates for collection-valued associations such as **IS EMPTY** and **MEMBER OF**. These differ from checking a nullable scalar property.

For example, entity `Category` has a collection:

~~~java
@OneToMany(mappedBy = "category")
private List<Product> products = new ArrayList<>();
~~~

Then:

~~~java
select c
from Category c
where c.products is empty
~~~

finds `Category` entities with no associated `Product` according to the mapping.

Contrast with:

~~~java
select p
from Product p
where p.category is null
~~~

which finds `Product` entities without a `Category`. The two queries return **two different entity types** and ask different questions:
- Which `Category` has **no associated child elements**?
- Which `Product` has **no parent reference**?

You can also use **IS NOT EMPTY** and **MEMBER OF** when collection mappings apply:

~~~java
select c
from Category c
where :product member of c.products
~~~

Do not write **c.products is null** to check for an "empty collection" in JPQL. An empty collection association is not the same as a scalar NULL; use **IS EMPTY**.

### 10.1. Caution with NULL Entity Parameters

If you bind an entity object to **:product**, it must have the right type/identity. Passing a null parameter hoping to find Categories containing a "NULL product" is not natural `MEMBER OF` semantics; handle null at the service layer or define a different query.

## 11. NULL Parameters: Why `setParameter(null)` Does Not Become `IS NULL`

A common misconception:

~~~java
TypedQuery<Product> query = em.createQuery(
    """
    select p
    from Product p
    where p.category = :category
    """,
    Product.class
);

query.setParameter("category", null);
~~~

When **:category** holds NULL, a regular comparison **p.category = NULL** does not portably transform into **p.category IS NULL**. Comparing with NULL produces UNKNOWN, so Products without a Category will typically not be returned.

### 11.1. Two Different Business Intents

Suppose a nullable `categoryId` parameter is accepted. You must decide **what null means**:

**Intent A: null means "find only uncategorized products."**

~~~java
String jpql = categoryId == null
    ? "select p from Product p where p.category is null"
    : "select p from Product p where p.category.id = :categoryId";
~~~

When `categoryId` is non-null, bind the ID; when null, use the **IS NULL** predicate.

**Intent B: null means "do not filter by category."**

~~~java
String jpql = """
    select p
    from Product p
    where (:categoryId is null or p.category.id = :categoryId)
    """;
~~~

When `categoryId` is null, the **:categoryId IS NULL** branch is TRUE and the query does not restrict by category. However, there is a nuance with **implicit joins** and how providers translate **p.category.id**, analyzed in section 12; to preserve Products without a category cleanly, avoid complex path navigation via dynamic predicates or explicit `LEFT JOIN` when appropriate.

**Intent C: null is invalid input.**

~~~java
Objects.requireNonNull(categoryId, "categoryId");
~~~

When searching by category is mandatory, rejecting null in the service is better than running an ambiguous query.

### 11.2. NULL Does Not Automatically Mean "No Filter"

With `minimumPrice`:

~~~java
where p.price >= :minimumPrice
~~~

if you bind **minimumPrice = null**, JPQL does not automatically interpret that as "all prices accepted." To omit the condition when `minPrice` is absent:

~~~java
where (:minimumPrice is null or p.price >= :minimumPrice)
~~~

With **minimumPrice = null**, the first branch is TRUE, so the OR expression becomes TRUE even when `p.price` is NULL. When `minimumPrice` is non-null, NULL `p.price` still yields UNKNOWN and is excluded.

### 11.3. Optional Parameter Pattern

A handy pattern for small queries:

~~~java
List<Product> result = em.createQuery(
    """
    select p
    from Product p
    where p.deletedAt is null
      and (:minPrice is null or p.price >= :minPrice)
      and (:maxPrice is null or p.price <= :maxPrice)
    order by p.id asc
    """,
    Product.class
)
.setParameter("minPrice", minPrice)
.setParameter("maxPrice", maxPrice)
.getResultList();
~~~

Key points:
- Parameter null here means **skip filter**.
- Rows with NULL **p.price** are kept if both `minPrice` and `maxPrice` are null.
- As soon as at least one price bound is provided, Products with NULL price are excluded.
- The **p.deletedAt IS NULL** condition applies in all cases.

### 11.4. Type Inference Limitations When Binding Null

A JPQL parameter appearing in:

~~~java
:minimumPrice is null
~~~

can trouble some providers/drivers/dialects when the bound value is actually null and JDBC type cannot be cleanly inferred. When the same parameter also appears in **p.price >= :minimumPrice**, the provider usually has extra type context; even so, do not assume every DBMS behaves identically.

If you want portability and optimal performance across many filter combinations, **building dynamic predicates and omitting conditions when parameters are null** is usually easier to control than **:param IS NULL OR ...**.

### 11.5. Intentional "Null-Safe Equality" Expression

Suppose a business rule considers two NULL values "equivalent":

~~~java
where p.someField = :value
   or (p.someField is null and :value is null)
~~~

This is sometimes used for equality between a nullable field and a nullable parameter, though type inference and provider behavior need attention. A cleaner option is **building the query with an `IS NULL` predicate when `value` is null, and equality otherwise**.

Standard JPQL does not provide **IS NOT DISTINCT FROM** portably across all providers/dialects; some DBs have dedicated null-safe equality syntax, so do not put raw SQL syntax into JPQL without verifying support.

## 12. NULL and Association Paths: Implicit JOINs Can Drop Records

This is a real-world trap when filtering on attributes of an optional association.

Entity `Product` has:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "category_id")
private Category category;
~~~

For a `Product` with no category, the **p.category** reference is NULL.

### 12.1. Filtering by Category Name

~~~java
select p
from Product p
where p.category.name = :categoryName
~~~

The path **p.category.name** traverses the `Category` association. In many mappings/queries, the provider may generate an **implicit inner join** to access `Category` attributes. Products without a category are excluded from the results.

That makes sense for "Category must have name X," but can be wrong when the condition sits inside an `OR`.

### 12.2. Trap with OR and Association Paths

Suppose the requirement is:

> Fetch Products in the Electronics Category **or** Products with no Category.

An intuitive query that should not rely on provider join handling:

~~~java
select p
from Product p
where p.category.name = :categoryName
   or p.category is null
~~~

If **p.category.name** produces an implicit inner join, rows without a `Category` may already be dropped from the intermediate join set before evaluating `OR`. Even though **p.category IS NULL** would be true, the row never emerges from the inner join.

### 12.3. Using Explicit LEFT JOIN

The clear approach:

~~~java
List<Product> products = em.createQuery(
    """
    select p
    from Product p
    left join p.category c
    where c.name = :categoryName
       or p.category is null
    """,
    Product.class
)
.setParameter("categoryName", "Electronics")
.getResultList();
~~~

**LEFT JOIN** preserves Products without a `Category`, filling the `Category` side with NULL. The **p.category IS NULL** predicate can then match unlinked Products.

With the dataset, results are P01, P02, P05, P06, P07, and P08. P06 is still selected because its category is Electronics despite `deletedAt` having a timestamp; to exclude soft-deleted Products, add a separate condition.

### 12.4. LEFT JOIN and Conditions in WHERE

~~~java
select p
from Product p
left join p.category c
where c.name = :categoryName
~~~

Even with `LEFT JOIN`, the `WHERE` condition **c.name = :categoryName** still filters out rows with a NULL Category; the effect on uncategorized Products is the same as an inner join for this condition.

To keep **uncategorized Products alongside Electronics**, you must write the explicit `OR` logic shown above.

### 12.5. ON Condition vs. WHERE

Modern JPA versions support join conditions with **ON** in JPQL:

~~~java
select p
from Product p
left join p.category c on c.name = :categoryName
~~~

Putting the `Category` name filter in **ON** limits which `Category` rows match the join, while **keeping all `Product` rows** from the left side even when no category matches. Because this query has no `WHERE`, it can return **every Product**, not just Electronics.

Compare:

~~~java
// Idea 1: only Products belonging to Electronics:
select p
from Product p
join p.category c
where c.name = :categoryName
~~~

~~~java
// Idea 2: all Products; join Category only when name matches:
select p
from Product p
left join p.category c on c.name = :categoryName
~~~

The semantics of `ON` and `WHERE` with outer joins differ; do not move a condition from `WHERE` to `ON` just to "keep NULLs" without checking which entity set should be returned.

### 12.6. Simpler Check for Missing Association

If you only want Products without a Category, writing:

~~~java
where p.category is null
~~~

is usually clearer and simpler than a `LEFT JOIN` followed by **c.id IS NULL**. Only when you need to inspect `Category` status or metadata is an explicit join needed.

### 12.7. Fetch Join Is Not a Default Filter

~~~java
select p
from Product p
left join fetch p.category
where p.active = true
~~~

**LEFT JOIN FETCH** controls eager association loading in the query; it does not replace filtering **p.active** or **category IS NULL**. Use fetch join when the result consumer needs to read `Category`, not simply because a `WHERE` clause joins it. With collection fetches, there are also row multiplication and pagination risks; in this example `Category` is to-one, so it is simpler.

## 13. Booleans, Enums, and Dates/Times in JPQL Conditions

### 13.1. Boolean Literals

~~~java
select p
from Product p
where p.active = true
~~~

or:

~~~java
select p
from Product p
where p.active = false
~~~

With a nullable `Boolean`, **= false** will not include NULL. When business logic means "not confirmed true" (both `false` and `NULL`), write:

~~~java
where p.flag = false or p.flag is null
~~~

However, null might mean **undetermined** rather than false; do not merge the two states if business rules need to distinguish them.

### 13.2. Enum Parameters

Suppose an `Order` entity has:

~~~java
public enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}
~~~

and:

~~~java
@Enumerated(EnumType.STRING)
@Column(name = "status", nullable = false)
private OrderStatus status;
~~~

JPQL:

~~~java
List<Order> paid = em.createQuery(
    """
    select o
    from Order o
    where o.status = :status
    """,
    Order.class
)
.setParameter("status", OrderStatus.PAID)
.getResultList();
~~~

Binding the typed enum instead of concatenating string literals preserves mapping types and avoids depending on whether the enum is stored as `STRING` or `ORDINAL`. **ORDINAL** risks corrupting data meaning if enum constants are reordered, so long-lived systems usually store enums as `STRING` or stable codes.

### 13.3. Instant and LocalDate Are Not Directly Interchangeable

Example:

~~~java
where o.createdAt >= :start
  and o.createdAt < :end
~~~

should bind **Instant** when `createdAt` is an `Instant`. If a user selects a **LocalDate**, the service must convert it into timestamps in an explicit business timezone (e.g., UTC or store timezone), rather than assuming every day is 24 hours in every timezone.

A day in a region with daylight saving time may not last exactly 24 hours. When constructing a day range, use the appropriate timezone and compute **start-of-next-day**, instead of blindly adding 24 hours when the requirement is a local calendar day.

### 13.4. NULL in Expiration Dates

Suppose `Promotion.expiresAt` is nullable, where null means **never expires**. Filter "still valid at `now`":

~~~java
where (p.expiresAt is null or p.expiresAt > :now)
~~~

If there is also a `startsAt` condition:

~~~java
where p.startsAt <= :now
  and (p.expiresAt is null or p.expiresAt > :now)
~~~

Choosing **>** vs. **>=** depends on what "expires at `expiresAt`" means. The example above treats a promotion as expired **as soon as `now` equals `expiresAt`**.

### 13.5. Avoid Arbitrary Non-Portable Functions

Time expressions, case-insensitive searches, or JSON operators may be supported by provider/dialect extensions. When portable logic is required, prefer standard JPQL operators/functions and bind pre-computed parameters from the application layer when reasonable.

Do not paste raw SQL fragments like **DATE_TRUNC(...)** into JPQL unless supported by the provider; use **FUNCTION(...)** per spec/provider or native SQL when truly needed, and document the database dependency.

## 14. COALESCE, NULLIF, and CASE in Filtering

When you need to transform a NULL value into a meaningful fallback before comparing, JPQL provides helpful expressions.

### 14.1. COALESCE

**COALESCE(expr1, expr2, ...)** returns the first non-NULL expression.

Suppose `stockQuantity` null means "inventory not updated yet," yet a screen wants to **temporarily treat it as 0**:

~~~java
select p
from Product p
where coalesce(p.stockQuantity, 0) = 0
~~~

This selects P03 (`stockQuantity = 0`) and P04/P05 (`stockQuantity = NULL`). This is a **query-specific business convention**; it does not mean NULL and 0 are equivalent everywhere.

If you want to distinguish "out of stock" from "unknown inventory," use:
- **p.stockQuantity = 0** for confirmed out-of-stock;
- **p.stockQuantity IS NULL** for unknown.

### 14.2. COALESCE with Display Names

A `Customer` entity has a nullable **nickname**:

~~~java
select c
from Customer c
where coalesce(c.nickname, c.fullName) like :pattern
~~~

The query filters by `nickname` if present, otherwise by `fullName`. Argument types must be compatible.

### 14.3. NULLIF

**NULLIF(a, b)** returns NULL if the two expressions are equal, otherwise returns `a`. For example, a legacy text field contains empty strings and you want to treat empty strings as NULL:

~~~java
where nullif(p.name, '') is null
~~~

The predicate can match NULL names or empty-string names per DB SQL semantics. In the sample entity, `name` is `NOT NULL`, though empty strings could still exist if inserted bypassing the constructor.

Do not use `NULLIF` unconditionally to work around missing data constraints: when domain data is invalid, fix it with migrations, validation, and constraints.

### 14.4. CASE

A `CASE` expression handles conditional branches:

~~~java
select p
from Product p
where
    case
        when p.stockQuantity is null then 0
        else p.stockQuantity
    end > :minimumStock
~~~

This illustrates converting NULL to 0 before filtering. For simple fallbacks, **coalesce(p.stockQuantity, 0)** is more concise.

`CASE` is useful for complex conditional logic or status projections. However, too many functions/cases in `WHERE` can hinder index utilization and query optimization.

### 14.5. Indexes and Sargability

Direct comparison:

~~~java
where p.price >= :minimum
~~~

is generally more likely to use an index on `unit_price` than wrapping the column in an expression:

~~~java
where coalesce(p.price, 0) >= :minimum
~~~

Depending on the DB, function-based/expression indexes may exist; not every function prevents index usage, yet you should check the query plan and get semantics right before optimizing.

## 15. Criteria API: Building Dynamic Predicates Safely

When a search form has many optional fields, a JPQL query with many **:param IS NULL OR ...** branches becomes long and hard to maintain. The **Criteria API** lets you construct conditions dynamically based on present values.

Example input:

~~~java
public record ProductFilter(
    BigDecimal minPrice,
    BigDecimal maxPrice,
    Boolean active,
    String keyword,
    Long categoryId,
    boolean onlyUncategorized
) {}
~~~

Designed semantics:
- `minPrice`/`maxPrice` null: **do not apply bound**.
- `active` null: **do not filter active state**.
- `keyword` null or blank: **do not filter name**.
- `categoryId` null: **do not filter category** unless `onlyUncategorized=true`.
- `onlyUncategorized=true`: **filter for NULL Category**, not "skip filter."

### 15.1. Building a List of Predicates

~~~java
public List<Product> searchProducts(
        EntityManager em, ProductFilter filter) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Product> cq = cb.createQuery(Product.class);
    Root<Product> p = cq.from(Product.class);

    List<Predicate> predicates = new ArrayList<>();

    // Rule that is always applied.
    predicates.add(cb.isNull(p.get("deletedAt")));

    if (filter.minPrice() != null) {
        predicates.add(cb.greaterThanOrEqualTo(
            p.get("price"), filter.minPrice()));
    }

    if (filter.maxPrice() != null) {
        predicates.add(cb.lessThanOrEqualTo(
            p.get("price"), filter.maxPrice()));
    }

    if (filter.active() != null) {
        predicates.add(cb.equal(
            p.get("active"), filter.active()));
    }

    if (filter.keyword() != null
            && !filter.keyword().isBlank()) {
        String pattern = "%"
            + filter.keyword().toLowerCase(Locale.ROOT)
            + "%";

        predicates.add(cb.like(
            cb.lower(p.get("name")), pattern));
    }

    if (filter.onlyUncategorized()) {
        predicates.add(cb.isNull(p.get("category")));
    } else if (filter.categoryId() != null) {
        Join<Product, Category> category =
            p.join("category", JoinType.INNER);

        predicates.add(cb.equal(
            category.get("id"), filter.categoryId()));
    }

    cq.select(p)
      .where(cb.and(predicates.toArray(Predicate[]::new)))
      .orderBy(cb.asc(p.get("id")));

    return em.createQuery(cq)
             .setMaxResults(100)
             .getResultList();
}
~~~

Corresponding imports:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
~~~

This is a modern Java example (**toArray(Predicate[]::new)**), replaceable by **toArray(new Predicate[0])** if needed. `Product`/`Category` are the entities from the start of the lesson.

### 15.2. Reading Criteria Semantics Clearly

~~~java
cb.equal(path, value)
~~~

expresses equality with a known value. If **value = null**, do not assume `equal` portably turns into `IS NULL`. Use:

~~~java
cb.isNull(path)
~~~

or:

~~~java
cb.isNotNull(path)
~~~

for NULL checks.

When an optional condition has no value, **not adding the predicate** expresses "skip filter." That is completely different from adding a predicate comparing against NULL.

### 15.3. AND/OR/NOT in Criteria

~~~java
Predicate active = cb.isTrue(p.get("active"));
Predicate inStock = cb.greaterThan(
    p.get("stockQuantity"), 0);

Predicate match = cb.or(active, inStock);
Predicate visible = cb.isNull(p.get("deletedAt"));

cq.where(cb.and(match, visible));
~~~

This is equivalent to:

~~~java
where (p.active = true or p.stockQuantity > 0)
  and p.deletedAt is null
~~~

**cb.and** and **cb.or** group conditions cleanly. For negation, use **cb.not(predicate)** or `predicate.not()` per the API.

### 15.4. Criteria API Does Not Solve Everything Automatically

Even without manual JPQL string building, you still must handle:
- NULL semantics and optional filters;
- Implicit/explicit joins and dropping rows missing associations;
- `LIKE` wildcards;
- Tenant/authorization filters;
- Pagination and stable ordering;
- N+1/execution plans/indexes;
- Never passing arbitrary user-supplied property names directly into `path`.

Criteria helps **build query structure safely and composably**, but does not automatically enforce business correctness.

## 16. Spring Data JPA: Repository Methods and `@Query`

When using Spring Data JPA, you can express `WHERE` conditions with **derived query methods** or JPQL inside **@Query**.

### 16.1. Derived Query Methods

Example:

~~~java
public interface ProductRepository
        extends JpaRepository<Product, Long> {

    List<Product> findByActiveTrueAndDeletedAtIsNull();

    List<Product> findByPriceGreaterThanEqualAndDeletedAtIsNull(
        BigDecimal minPrice
    );

    List<Product> findByCategoryIsNull();

    List<Product> findByNameContainingIgnoreCase(String keyword);
}
~~~

Spring Data derives predicates from entity property names:
- **ActiveTrue** corresponds to `active = true`.
- **DeletedAtIsNull** corresponds to `deletedAt IS NULL`.
- **PriceGreaterThanEqual** corresponds to `price >= parameter`.
- **CategoryIsNull** corresponds to NULL association.
- **ContainingIgnoreCase** performs pattern string search per provider/framework behavior.

These derived methods are a Spring Data JPA feature, **not standard JPQL syntax**. When filtering rules get complex, method names grow long and unreadable; switch to `@Query`, Specifications/Criteria, or a dedicated query service.

### 16.2. Explicit JPQL via `@Query`

~~~java
public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Query("""
        select p
        from Product p
        where p.deletedAt is null
          and p.active = true
          and p.price between :minPrice and :maxPrice
        order by p.price asc, p.id asc
        """)
    List<Product> findActiveInPriceRange(
        @Param("minPrice") BigDecimal minPrice,
        @Param("maxPrice") BigDecimal maxPrice
    );
}
~~~

Imports needed:
- **org.springframework.data.jpa.repository.JpaRepository**;
- **org.springframework.data.jpa.repository.Query**;
- **org.springframework.data.repository.query.Param**;
- **java.math.BigDecimal**;
- **java.util.List**.

The example uses a range inclusive of both endpoints; if `minPrice`/`maxPrice` can be null, handle inputs upfront or write separate optional predicates rather than expecting `BETWEEN` to skip conditions.

### 16.3. Avoid Static `@Query` with Too Many Optional OR Conditions

Example:

~~~java
@Query("""
    select p
    from Product p
    where p.deletedAt is null
      and (:active is null or p.active = :active)
      and (:minPrice is null or p.price >= :minPrice)
      and (:maxPrice is null or p.price <= :maxPrice)
      and (:keyword is null or lower(p.name) like :keyword)
    """)
List<Product> search(
    Boolean active,
    BigDecimal minPrice,
    BigDecimal maxPrice,
    String keyword
);
~~~

This pattern works for small forms, yet introduces several issues to manage:
- **keyword** must be prepared with intended `LIKE` semantics, including wildcard escaping if needed.
- **null parameter type inference** varies across dialects and providers.
- OR predicates can prevent the optimizer from using indexes effectively in certain combinations.
- When a form grows to 20–30 filters, the query becomes hard to maintain.
- Mandatory security/tenant/soft-delete predicates must still be enforced.

With many optional conditions, Criteria API or Spring Data Specifications make **adding/omitting predicates** much cleaner.

## 17. Distinguishing Filtering Conditions from NULL Sorting

**WHERE** decides which rows are kept; **ORDER BY** decides the order of those rows.

~~~java
select p
from Product p
where p.price is not null
order by p.price asc
~~~

Here NULL `price` rows are filtered out in `WHERE`, so NULL ordering does not matter.

However:

~~~java
select p
from Product p
order by p.price asc
~~~

will include NULL `price` rows unless another filter removes them. **NULL placement in ORDER BY can vary by database/provider and dialect.** Do not assume NULLs always sort first or last across all databases.

If you need a more portable rule, use `CASE` in `ORDER BY`:

~~~java
select p
from Product p
order by
    case when p.price is null then 1 else 0 end asc,
    p.price asc,
    p.id asc
~~~

Meaning:
1. Non-NULL prices first (`CASE = 0`);
2. NULL prices last (`CASE = 1`);
3. Within each group, sort by price and ID.

Adding **p.id** stabilizes ordering when multiple products share the same price, which is critical for pagination. Some JPQL providers support extended **NULLS FIRST / NULLS LAST** syntax, though you should not assume it is portable across all JPA setups.

## 18. Filtering Accurately When Related Data Is NULL

### 18.1. Does "Not Electronics" Include Unassigned Category?

Ambiguous requirement:

> Show Products not belonging to Electronics.

There are two interpretations:

**Interpretation A:** Only Products that have a Category, whose name is not Electronics.

~~~java
select p
from Product p
join p.category c
where c.name <> :electronics
~~~

In the dataset, P03 and P04 have Category Furniture, so they are selected (without soft-delete filtering). P05 and P07 have no Category and are excluded.

**Interpretation B:** All Products not belonging to Electronics, including uncategorized Products.

~~~java
select p
from Product p
left join p.category c
where c.name <> :electronics
   or c.id is null
~~~

In the dataset, P03, P04, P05, and P07 are selected. The difference is not accidental syntax, but the **business definition of "not belonging to" when category data is absent**.

### 18.2. Does "Price Not Higher Than X" Include Unpriced Items?

Expression:

~~~java
where p.price <= :maximum
~~~

selects only products with a comparable price not exceeding X. Products with NULL price are excluded.

If you want **unpriced** items to also count as "not exceeding X":

~~~java
where p.price <= :maximum
   or p.price is null
~~~

This is a semantic choice that should be clarified with users, not a mandatory mathematical equivalence.

### 18.3. "Not Inactive" with a Nullable Boolean

If `state` uses a nullable `Boolean`:

~~~java
where p.active <> false
~~~

does not select `active` NULL. If business logic wants every state except `false`:

~~~java
where p.active = true
   or p.active is null
~~~

A system with multiple states should consider an explicit enum like `ACTIVE/SUSPENDED/PENDING`, rather than using a nullable `Boolean` as an undocumented three-state enum.

### 18.4. NULL in the FK Column vs. NULL in the Target Table

A Product with **category_id NULL** is missing an association; a Product with **category_id** pointing to an existing `Category` whose `Category.name` is NULL (if allowed) **has an association but lacks a name**.

Two different conditions:
- **p.category IS NULL**: no linked Category.
- **c.name IS NULL** via `LEFT JOIN`: can match both unlinked Products **and** Products with a Category whose name is NULL.

To separate them:
- No Category: **p.category IS NULL**.
- Has Category with NULL name: **p.category IS NOT NULL AND c.name IS NULL** with an explicit `LEFT JOIN`.
- Any case lacking a Category name: `LEFT JOIN` and **c.name IS NULL**, knowing it combines both causes.

When data carries distinct meanings, use predicates reflecting that distinction rather than treating all NULLs alike.

## 19. Subqueries, EXISTS, and NULL in Filters

Even though this lesson focuses on basic JPQL, you should understand the basics of NULL handling when a condition depends on another result set.

Suppose you want Categories **with no Products**. If `Category` maps a `products` collection, you can use:

~~~java
select c
from Category c
where c.products is empty
~~~

Another way is a correlated subquery:

~~~java
select c
from Category c
where not exists (
    select p.id
    from Product p
    where p.category = c
)
~~~

**EXISTS** checks whether at least one row comes back from the subquery, rather than comparing each value against a list that might contain NULL. Therefore, in many situations avoiding the `NOT IN` NULL trap, **NOT EXISTS** is easier to reason about.

### 19.1. Comparing NOT IN and NOT EXISTS

A query:

~~~java
where c.id not in (
    select p.category.id
    from Product p
)
~~~

can mislead because the subquery pulls category IDs from Products with a nullable category; NULL in the subquery set gives **NOT IN** three-valued semantics that may not match the author's intent. Additionally, path navigation can introduce joins affecting null behavior.

Writing:

~~~java
where not exists (
    select p.id
    from Product p
    where p.category = c
)
~~~

directly expresses "there is no Product belonging to this Category."

Do not claim **NOT EXISTS is always faster than NOT IN** because of this. Choose for correct semantics first, then inspect execution plans on the actual database.

### 19.2. Distinguishing an Empty Set from an Element Equal to NULL

In set/subquery logic:
- **Zero rows returned** is an empty set.
- **One row carrying a NULL value** is a set containing a NULL element.

These two cases can produce different outcomes with `NOT IN`, `ANY/ALL`, and comparisons. When querying nullable associations, clarify whether you are checking **no record exists** or **a record exists with a NULL field**.

## 20. Performance and Correctness of JPQL Filters

A "syntactically valid" JPQL query is not guaranteed to be business-correct or fast at scale.

### 20.1. Do Not Move WHERE Logic Into Java

Avoid doing:

~~~java
List<Product> all = em.createQuery(
    "select p from Product p",
    Product.class
).getResultList();

List<Product> selected = all.stream()
    .filter(p -> p.getPrice() != null)
    .filter(p -> p.getPrice().compareTo(minPrice) >= 0)
    .toList();
~~~

when filtering can happen in the database:

~~~java
List<Product> selected = em.createQuery(
    """
    select p
    from Product p
    where p.price >= :minPrice
    """,
    Product.class
)
.setParameter("minPrice", minPrice)
.getResultList();
~~~

Filtering in the DB reduces rows transferred over the network, ORM entity instantiation, memory consumption, and dirty-checking overhead. Exceptions apply when a condition cannot be expressed in the DB or business logic legitimately requires RAM processing on an already bounded dataset.

### 20.2. Do Not Wrap Columns in Functions Unnecessarily

Direct comparison:

~~~java
where p.price >= :minimum
~~~

is more likely to use an index on `unit_price` than:

~~~java
where coalesce(p.price, 0) >= :minimum
~~~

and the second one also has **different NULL semantics**, so it is not merely an optimization concern. Always pick the semantically right condition first.

### 20.3. Indexes for Common Filters

Schema example:

~~~sql
CREATE INDEX idx_products_active_deleted
    ON products(is_active, deleted_at);

CREATE INDEX idx_products_price
    ON products(unit_price);

CREATE INDEX idx_products_category
    ON products(category_id);
~~~

These are illustrative indexes, not a mandatory list. Effectiveness depends on selectivity, row count, DB optimizer behavior, and workload. Indexing a low-cardinality boolean may be ineffective if most rows share one value; composite or partial indexes may fit better depending on the database.

When reading `EXPLAIN`/`EXPLAIN ANALYZE`, look at scanned rows, index usage, joins, sorts, memory, and actual timing. Never judge speed solely by JPQL string length.

### 20.4. Optional ORs Can Affect Execution Plans

~~~java
where (:minimum is null or p.price >= :minimum)
~~~

is convenient for reusing a single query across cases, yet depending on the DB, cached query plans, and parameter binding, OR conditions may optimize worse than a query containing only **p.price >= :minimum** when the parameter is non-null.

If a screen has many optional filters and large tables, Criteria API or a query builder generating **only the active predicates** can yield cleaner SQL. Do not claim all ORs are slow; measure on realistic data.

### 20.5. Result Limits and Stable Ordering

~~~java
List<Product> page = em.createQuery(
    """
    select p
    from Product p
    where p.deletedAt is null
    order by p.price asc, p.id asc
    """,
    Product.class
)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
~~~

If sorting by `price` with NULLs, NULL ordering depends on the DB; for cross-dialect consistency, add `CASE` as in section 17. Adding **ID** as a tie-breaker stabilizes ties, though `OFFSET` pagination can still drift under concurrent inserts/deletes.

### 20.6. N+1 Is Separate from WHERE Logic

A query:

~~~java
select p
from Product p
where p.category is not null
~~~

only filters `Product`. If `category` is `LAZY` and code subsequently loops over every `Product` calling **p.getCategory().getName()**, it may issue N+1 SELECTs.

When `Category` data is needed in the same response, use **join fetch**, entity graphs, or an appropriate DTO projection. Do not confuse referencing an association in `WHERE` with having fetched that association.

### 20.7. Security Filters Are Not Optional Inputs

If a system has **tenantId**, **ownerId**, **visibility**, or soft-delete policies, never let users bypass security predicates via null parameters. For example:

~~~java
where p.tenantId = :authorizedTenantId
  and p.deletedAt is null
  and (:minimum is null or p.price >= :minimum)
~~~

This example assumes `Product` has an appropriate `tenantId` field. **authorizedTenantId** must be resolved from the server's trusted authentication/authorization context, never trusting request input blindly.

Optional filters should apply only to **search criteria**; security/access-control predicates are business invariants that must always execute.

## 21. Testing JPQL Filters and NULLs

Good tests need sufficiently diverse data to catch operator precedence bugs, boundary values, NULLs, and optional associations. Testing only with "clean" rows that have every field populated misses critical bugs.

### 21.1. Preparing Test Datasets

Create Products with:
- prices 100000, 350000, 950000, NULL;
- stock 0, positive, and NULL;
- active true/false;
- deletedAt NULL/timestamp;
- category linked/unlinked;
- names starting/ending/containing a keyword, plus a name containing a literal wildcard character such as **20% OFF**.

Use production-like migrations/schemas when possible. Database differences in NULL ordering, collation, and `LIKE` are key reasons to run integration tests against the target DB rather than relying solely on mocked Java unit tests.

### 21.2. Testing IS NULL and IS NOT NULL

~~~java
@Test
void findsProductsWithoutPrice() {
    List<Product> result = em.createQuery(
        """
        select p
        from Product p
        where p.price is null
        """,
        Product.class
    ).getResultList();

    assertTrue(
        result.stream().anyMatch(p -> "P05".equals(p.getCode()))
    );
}
~~~

This snippet assumes the fixture includes P05 as shown earlier; for thorough tests, assert the complete expected set of codes for your fixed test fixture.

### 21.3. Testing BETWEEN Boundaries

~~~java
@Test
void betweenIncludesBothBoundaries() {
    List<Product> result = em.createQuery(
        """
        select p
        from Product p
        where p.price between :min and :max
        """,
        Product.class
    )
    .setParameter("min", new BigDecimal("350000.00"))
    .setParameter("max", new BigDecimal("950000.00"))
    .getResultList();

    Set<String> codes = result.stream()
        .map(Product::getCode)
        .collect(Collectors.toSet());

    assertTrue(codes.contains("P02"));
    assertTrue(codes.contains("P03"));
}
~~~

This uses JUnit with **java.util.Set** and **java.util.stream.Collectors**. The test relies on a fixture having those exact prices.

### 21.4. Testing AND/OR Precedence

Two queries:

~~~java
where p.active = true
   or (p.stockQuantity = 0 and p.deletedAt is null)
~~~

and:

~~~java
where (p.active = true or p.stockQuantity = 0)
  and p.deletedAt is null
~~~

can yield different result sets, e.g., P06 is active yet deleted: the first query keeps P06 because its `active` branch is TRUE; the second excludes P06 because `deletedAt` is non-NULL. Tests should assert this distinction so a future maintainer removing parentheses does not silently break semantics.

### 21.5. Testing NULL with NOT

~~~java
where not (p.price > :threshold)
~~~

must not return Products with NULL `price`. Also test:

~~~java
where p.price <= :threshold or p.price is null
~~~

to verify the case where NULLs are intentionally included is written explicitly.

### 21.6. Testing Category NULL with LEFT JOIN

For:

~~~java
select p
from Product p
left join p.category c
where c.name = :name
   or p.category is null
~~~

the test must include at least one uncategorized Product. If you only test Products with categories, you will fail to detect a bug replacing `LEFT JOIN` with an implicit `INNER JOIN`.

### 21.7. Testing Literal LIKE Wildcards

Create a Product named with **20% OFF** and another named **20X OFF**. A query searching for the literal **%** character must match only the name with an actual percent sign, not treating `%` in the input as a wildcard. Use **ESCAPE** and the corresponding `escapeLike` function.

### 21.8. Testing Optional Parameters

Test at least:
- `minPrice = null`, `maxPrice = null`;
- `minPrice` present, `maxPrice = null`;
- `minPrice = null`, `maxPrice` present;
- both present;
- `minPrice > maxPrice`;
- `categoryId` null meaning skip filter;
- `onlyUncategorized` true meaning `category IS NULL`;
- blank `keyword`;
- empty `code` list;
- `NOT IN` list containing NULL if that error must be rejected.

### 21.9. Do Not Test Only Against Java Streams

Do not fetch all Products, filter them with Java streams in a test, and assume JPQL works without executing the query. Integration tests should execute the **actual `TypedQuery`** against the persistence provider/database and assert the expected IDs/codes.

If a test needs to verify persisted state, flush/clear before querying so you do not accidentally read stale/in-memory state from the persistence context. Note that flushing/clearing checks readback and query semantics, not commit behavior while a transaction remains open.

## 22. Practice Exercises

Exercises use the `Product` dataset from section 2 unless stated otherwise. **Write JPQL**, predict results, and explain NULL behavior clearly. For Java code exercises, use named parameters and `TypedQuery`.

### Exercise 1. Basic Price Comparison

Write JPQL to fetch Products priced **greater than or equal to 350,000**, sorted ascending by price. In the dataset, which codes are selected? Why is Product P05 not in the result?

**Guidance:**

~~~java
select p
from Product p
where p.price >= :minPrice
order by p.price asc
~~~

P05 has NULL `price`; comparing against `minPrice` yields UNKNOWN, so it is excluded.

### Exercise 2. Distinguishing `>` and `>=`

`minPrice` is **350,000**. Compare:

~~~java
where p.price > :minPrice
~~~

with:

~~~java
where p.price >= :minPrice
~~~

Which query retains P02? If the requirement says "at least 350,000," which operator should be used?

### Exercise 3. Filtering Non-Deleted Active Products

Requirement: Products with **active = true** and **deletedAt NULL**.

Write JPQL along with Java `TypedQuery`. Predict whether P06 is selected. Explain why checking `active = true` alone is insufficient in a soft-delete model.

### Exercise 4. Finding Stock Quantity Equal to 0

Write a query finding Products with **stockQuantity = 0**. Should P04/P05 (NULL `stockQuantity`) be treated as out of stock?

Write two versions:
1. Only stock equal to 0;
2. Convention treating NULL as 0.

**Guidance:** version one uses **p.stockQuantity = 0**; version two can use **p.stockQuantity = 0 OR p.stockQuantity IS NULL** or `COALESCE` if business rules approve.

### Exercise 5. Filtering Products in a Price Range

Fetch Products priced from **350,000** to **950,000**, inclusive of both endpoints. Use:
1. `BETWEEN`;
2. `>=` and `<=`.

Explain why both have the same semantics for normal prices and how NULL is handled.

### Exercise 6. Multi-Branch Conditions

Requirement: Products **not deleted** and (**in stock** or **priced under 500,000**). Write JPQL with explicit parentheses:

~~~java
where p.deletedAt is null
  and (p.stockQuantity > 0 or p.price < :limit)
~~~

If parentheses are omitted and OR/AND order changes, which deleted product might appear? Use P06 to explain.

### Exercise 7. Three-Valued Truth Table

Given:
- A = UNKNOWN;
- B = TRUE;
- C = FALSE.

Evaluate:
1. A AND B;
2. A OR B;
3. NOT A;
4. A AND C;
5. A OR C;
6. NOT (A AND C).

Then explain which result values are kept by a `WHERE` clause.

### Exercise 8. Mistake with NOT

A developer writes:

~~~java
where not (p.price > :threshold)
~~~

and expects NULL-priced Products to count as "not expensive." Why is P05 not selected? Rewrite to include NULL:

~~~java
where p.price <= :threshold
   or p.price is null
~~~

Analyze the difference in business meaning.

### Exercise 9. NULL Category

Fetch Products with no Category assigned using **p.category IS NULL**. In the dataset, which codes match?

Then write a query fetching Products that have a Category and filtering by name `Furniture`, without using the column name **category_id** directly in JPQL.

### Exercise 10. Implicit INNER JOIN vs. LEFT JOIN

A JPQL query:

~~~java
select p
from Product p
where p.category.name = :name
   or p.category is null
~~~

what problem might occur for uncategorized Products if path navigation creates an implicit join?

Rewrite using **LEFT JOIN p.category c** and predict results for `name = "Electronics"`. Explain why putting **c.name = :name** in `WHERE` without the `OR` branch drops uncategorized Products.

### Exercise 11. Three Different Meanings of a NULL Parameter

An API accepts a nullable **categoryId**. Design three versions:
1. null means **uncategorized**;
2. null means **skip filter**;
3. null is **invalid input**.

Why can you not use just:

~~~java
where p.category.id = :categoryId
~~~

and bind null to satisfy all three goals?

### Exercise 12. IN with a List of Codes

Input contains **P01, P03, P07**. Write JPQL using a named collection parameter. If input is empty:
- When should you return `List.of()`?
- When should you omit the predicate?
- Why should you not blindly generate SQL `IN ()`?

### Exercise 13. NOT IN and NULL Elements

Given code list:

~~~text
['P01', NULL]
~~~

Explain why:

~~~java
where p.code not in :excludedCodes
~~~

does not automatically return all Products except P01. Use **UNKNOWN** logic to analyze. Propose service-layer NULL validation/filtering or a **NOT EXISTS** query if business logic requires it.

### Exercise 14. Searching Names Containing a Literal `%`

A user searches for Products whose name contains the exact string **20% OFF**.

Write:
1. JPQL `LIKE` with **ESCAPE '!'**;
2. A function escaping **!**, **%**, and **_** in input;
3. Binding a pattern with wildcards on both ends.

Explain why both parameter binding and wildcard escaping are needed under `LIKE` semantics.

### Exercise 15. Case-Insensitive Search

Write a query finding Products whose name contains **wireless**, regardless of case. Use **LOWER** and a named parameter. If data contains Vietnamese diacritics, why might results still depend on collation/Unicode?

### Exercise 16. Finding Orders in a Time Interval

An `Order` has `createdAt` of type `Instant`. A user wants all Orders on November 15 in the store's timezone. Design the **[startOfDay, startOfNextDay)** interval and JPQL:

~~~java
where o.createdAt >= :start
  and o.createdAt < :end
~~~

Why is this safer than `BETWEEN` with `"23:59:59.999"`? What must be specified when converting `LocalDate` to `Instant`?

### Exercise 17. Intentional Use of COALESCE

A report treats NULL `stockQuantity` as 0. Write a query using **COALESCE** to find Products whose normalized stock is 0.

Then explain why in data quality reports, you should use **IS NULL** separately to distinguish "missing data" from "genuinely out of stock."

### Exercise 18. Building Conditional Criteria API Queries

Given inputs:
- optional `minPrice`;
- optional `maxPrice`;
- optional `active`;
- boolean `onlyUncategorized`.

Create a list of `Predicate`s, adding price bounds only when parameters are non-null, using **cb.isNull** to filter NULL `Category`, and **cb.and** to combine them.

Explain why **cb.equal(path, null)** should not be used instead of `cb.isNull`.

### Exercise 19. Optimizing a Search Screen

A screen has 20 optional filters over a table of millions of Products. A developer writes a huge `@Query` using **(:param IS NULL OR ...)** for every filter.

Analyze:
- Semantic clarity;
- Type inference for NULL parameters;
- Index usage plans;
- Building optimal SQL from Criteria/Specifications;
- Measuring with `EXPLAIN` and DB statistics;
- Enforcing tenant/soft-delete filters unconditionally.

Do not conclude "OR is always slow"; propose an appropriate measurement approach.

### Exercise 20. Testing Filters Against NULL Bugs

Design test fixtures with:
- a Product with NULL price;
- a Product with stock 0;
- a Product with NULL stock;
- a Product with NULL category;
- a Product with active true yet non-NULL deletedAt;
- a Product whose name contains `%`.

Write test cases for **IS NULL, NOT, AND/OR precedence, LEFT JOIN**, and **LIKE ESCAPE**, then explain why fixtures containing only non-NULL values miss bugs.

### Exercise 21. Soft Delete and Tenant Isolation

A multi-tenant system has `Product`. Requirements:
- return only records belonging to the authenticated tenant;
- always exclude non-NULL `deletedAt`;
- allow the user to specify an optional `minPrice`.

Write JPQL with mandatory **tenantId** and **deletedAt IS NULL** conditions, while skipping `minPrice` when not provided. Why must `tenantId` not be taken directly from a user-editable request field?

### Exercise 22. Stable Price and NULL Sorting

Write JPQL fetching all Products, sorted by:
1. non-NULL price first;
2. ascending price;
3. ascending ID when prices tie;
4. NULL price last.

Use **CASE WHEN p.price IS NULL THEN 1 ELSE 0 END** in `ORDER BY`. Explain why you cannot always rely on default NULL ordering across databases.

### Exercise 23. Querying "No Children"

`Category` has a mapped `products` collection. Write:
1. **c.products IS EMPTY**;
2. a correlated **NOT EXISTS**.

Explain why **c.products IS NULL** is not the right empty-collection check and why **NOT IN** can cause trouble when the subquery set contains NULL.

### Exercise 24. Choosing Correctly When Requirements Are Ambiguous

Business asks: "Fetch items that are not expensive and not in Electronics." Ask two clarifying questions:
- Should NULL price count as "not expensive"?
- Should NULL Category count as "not in Electronics"?

Write two different queries for the two interpretations (excluding NULL vs. including NULL), using `LEFT JOIN` where needed. This exercises modeling **business meaning** before choosing operators.

## 23. Quick Reference Table

| Requirement | JPQL Pattern |
|---|---|
| Equal to value | `p.code = :code` |
| Not equal to value | `p.code <> :code` |
| Greater than | `p.price > :threshold` |
| Greater than or equal to | `p.price >= :minimum` |
| Less than | `p.price < :maximum` |
| Less than or equal to | `p.price <= :maximum` |
| Both conditions satisfied | `conditionA AND conditionB` |
| At least one condition satisfied | `conditionA OR conditionB` |
| Negate condition | `NOT (condition)` |
| Logical grouping | `(A OR B) AND C` |
| NULL | `p.price IS NULL` |
| Not NULL | `p.price IS NOT NULL` |
| Inclusive range | `p.price BETWEEN :min AND :max` |
| Outside range | `p.price NOT BETWEEN :min AND :max` |
| In set | `p.code IN :codes` |
| Not in set | `p.code NOT IN :codes` |
| Starts with pattern | `p.name LIKE :prefixPattern` |
| Contains pattern | `p.name LIKE :containsPattern` |
| Escape wildcard | `p.name LIKE :pattern ESCAPE '!'` |
| Unassigned association | `p.category IS NULL` |
| Assigned association | `p.category IS NOT NULL` |
| Empty collection | `c.products IS EMPTY` |
| At least one matching child | `EXISTS (subquery)` |
| No matching child | `NOT EXISTS (subquery)` |
| Fallback for NULL | `COALESCE(p.stockQuantity, 0)` |
| Null if two expressions equal | `NULLIF(a, b)` |
| Apply filter only if parameter has value | Dynamic predicates or `:p IS NULL OR ...` |

This table is illustrative notation. When writing complete queries, include **SELECT ... FROM ...** and bind parameters with proper types; many snippets here cannot stand alone as independent JPQL queries.

## 24. Checklist Before Shipping JPQL Filters to Production

1. **Using entity/property names?** JPQL uses `Product.price`, not `products.unit_price`.
2. **Right boundary operator?** Check `>` vs. `>=`, `<` vs. `<=`.
3. **Parentheses around combined AND/OR?** Prevent precedence from altering semantics.
4. **Can NULL affect results?** Comparing NULL produces UNKNOWN.
5. **Using IS NULL / IS NOT NULL?** Never use `= NULL` or `<> NULL`.
6. **Does NOT need to include NULL rows?** `NOT UNKNOWN` remains `UNKNOWN`.
7. **Can the IN list be empty or contain NULL?** Define semantics before binding.
8. **Can NOT IN encounter NULL?** Consider `NOT EXISTS` or validation.
9. **Are BETWEEN endpoints meant to be inclusive?** For timestamps, consider `[start, end)`.
10. **Does LIKE need to escape `%` and `_` from input?** Parameter binding does not escape wildcards automatically.
11. **Does case/diacritics need normalization?** Check collation/Unicode/locale.
12. **What does a NULL parameter mean?** Skip filter, find NULL, or invalid?
13. **Navigating a nullable association?** Watch implicit joins and `LEFT JOIN`.
14. **Do ON/WHERE conditions alter outer joins?** Inspect the actual result row set.
15. **Confusing empty collections with scalar NULL?** Use `IS EMPTY` for collections.
16. **Does nullable Boolean carry three business states?** Do not silently treat NULL as false.
17. **Safe DTOs/dynamic queries?** Do not map partial DTOs into entities or rely on magic filters.
18. **Tenant/authorization/soft delete enforced?** Never make security filters optional.
19. **Result size bounded?** Use pagination, stable ordering, avoid loading the entire DB.
20. **Risk of N+1?** Filtering an association does not automatically fetch it.
21. **Appropriate DB indexes and query plans?** Measure on realistic data.
22. **Integration tests covering NULLs/boundaries/wildcards?** Test missing-data scenarios too.
23. **SQL/dialect specifics documented?** Do not assume all providers share extensions.
24. **Do results match business definitions?** Especially "not in," "not expensive," "unassigned," and "not expired."

### 24.1. Quick Decision Tree for Filtering an Attribute

~~~text
Need to filter attribute X
        |
        +-- X cannot be NULL?
        |       |
        |       +-- Compare equality/threshold/range/set/pattern
        |           with parameter of matching type and semantics
        |
        +-- X can be NULL?
                |
                +-- Find rows missing X?
                |       → X IS NULL
                |
                +-- Find rows having X?
                |       → X IS NOT NULL
                |
                +-- Compare X to value V?
                |       → X <op> :value
                |         remember X NULL → UNKNOWN
                |
                +-- Must negation include X NULL?
                |       → (negated condition) OR X IS NULL
                |
                +-- Can parameter V be NULL?
                        |
                        +-- NULL means "skip filter"?
                        |       → omit predicate dynamically
                        |         or :v IS NULL OR ...
                        |
                        +-- NULL means "find X NULL"?
                        |       → X IS NULL
                        |
                        +-- NULL is invalid?
                                → validate before query
~~~

### 24.2. Complete Example Combining Key Topics

Requirements:
- Fetch only **non-soft-deleted** Products;
- Optionally filter by **minimum/maximum price**;
- Optionally filter by **name containing a string**;
- Optionally select **only uncategorized products**;
- Sort by **non-NULL price first**, then price and ID.

A static query version for price and name conditions, with the category filter chosen upfront in the service:

~~~java
String jpql = """
    select p
    from Product p
    where p.deletedAt is null
      and (:minPrice is null or p.price >= :minPrice)
      and (:maxPrice is null or p.price <= :maxPrice)
      and (:pattern is null or lower(p.name) like :pattern escape '!')
    order by
      case when p.price is null then 1 else 0 end asc,
      p.price asc,
      p.id asc
    """;

// To find only uncategorized Products, add the predicate
// "and p.category is null" into WHERE before ORDER BY using
// a query builder/Criteria instead of appending after ORDER BY.
~~~

When a form has many optional combinations, prefer the Criteria API to build exact predicates; the snippet above only illustrates `WHERE`/`ORDER BY` expressions. **pattern** must be built with `escapeLike` and case-normalized if input is present, or bound to null to skip the filter by design. For the category filter, never append clauses after `ORDER BY`; choose the query shape/Criteria from the start.

The Criteria example in section 15 demonstrated proactively adding filters based on present parameters while always enforcing **p.deletedAt IS NULL**.

## 25. Summary

Filtering data in JPQL means expressing **which rows belong to the result set** at the entity-model layer. Operators **=, <>, >, >=, <, <=, BETWEEN, IN, and LIKE** compare attributes; **AND, OR, and NOT** combine conditions; **IS NULL / IS NOT NULL** handle missing values accurately.

Three core principles:

~~~text
1. JPQL uses entities and Java attributes.
   FROM Product p WHERE p.price >= :minimum

2. NULL does not behave like an ordinary value.
   p.price = NULL       → not how to check for NULL
   p.price IS NULL      → correct
   NOT UNKNOWN          → still UNKNOWN
   WHERE keeps only TRUE

3. Filter semantics must be defined before syntax.
   Null parameter = skip filter? find NULL? or invalid?
   Does "not in X" include unassigned X?
   Does "not exceeding price" include unpriced?
~~~

When expressions grow to include multiple optional conditions, nullable associations, or security constraints, proactively use parentheses, parameter binding, **LEFT JOIN** when unlinked rows must be preserved, and the **Criteria API** to construct semantically accurate predicates. Finally, verify filters using integration tests containing **NULL** data, boundary values, and strings with wildcards to avoid silent wrong results from syntactically valid JPQL queries.






