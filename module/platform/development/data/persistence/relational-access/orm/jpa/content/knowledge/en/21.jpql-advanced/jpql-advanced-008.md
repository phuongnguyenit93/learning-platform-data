# Expressing Conditionals with CASE, COALESCE, and NULLIF

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Advanced JPQL

When writing JPA queries, many business scenarios need to **compute a value conditionally** right at the query side: displaying a preferred name, classifying customers by points, showing labels for order statuses, replacing `NULL` with a default, or treating an empty string as missing data.

JPQL (Jakarta Persistence Query Language) supports three especially useful conditional expression constructs:

- **`CASE`**: selects a result based on one or more conditions.
- **`COALESCE`**: returns the first expression that is not `NULL`.
- **`NULLIF`**: returns `NULL` if two expressions are equal, otherwise returns the first expression.

They let you express **query-oriented** logic without loading all entities just to run `if/else` in Java. However, you must accurately understand **SQL three-valued logic**, `NULL` handling, return types, JOIN behavior, and the limits of translating JPQL to SQL. A short expression can yield wrong results or hinder index usage if placed carelessly.

This lesson uses consistent examples with `Customer` and `PurchaseOrder`, covering syntax through usage in `SELECT`, `WHERE`, `ORDER BY`, aggregates, DTOs, and Spring Data JPA.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Write **searched CASE** accurately: `CASE WHEN ... THEN ... ELSE ... END`.
2. Write **simple CASE** accurately: `CASE expression WHEN value THEN ... END`.
3. Distinguish condition ordering, the `ELSE` branch, and `NULL` results.
4. Use `COALESCE` to select fallback values with compatible types.
5. Use `NULLIF` to turn a specific sentinel value into `NULL` on equality.
6. Combine `TRIM`, `NULLIF`, and `COALESCE` to normalize display data.
7. Explain `IS NULL`, `IS NOT NULL`, `TRUE/FALSE/UNKNOWN` logic, and differences between `NULL`, empty strings, and zero.
8. Place conditional expressions in `SELECT`, `WHERE`, `ORDER BY`, `HAVING`, and aggregate queries appropriately.
9. Use `LEFT JOIN` to preserve records without associations and avoid misreading `NULL`s introduced by joins.
10. Build DTO projections from JPQL constructor expressions containing `CASE` or `COALESCE`.
11. Use query parameters safely and control types for enums, numbers, and strings.
12. Evaluate how placing expressions in filters/sorts affects indexes and query plans.
13. Identify provider/database differences that need testing before production use.

## 2. Running Business Context

Suppose a sales system has two entities:

```text
Customer
  id: Long
  fullName: String
  nickname: String?             (nullable or blank string)
  phone: String?                (nullable)
  loyaltyPoints: Integer?       (nullable)
  status: CustomerStatus
  orders: List<PurchaseOrder>

PurchaseOrder
  id: Long
  customer: Customer
  status: OrderStatus
  totalAmount: BigDecimal
```

Several requirements:

- Display `nickname` if present, otherwise `fullName`.
- If nickname contains only spaces, treat it as missing too.
- Undetermined loyalty points are displayed as 0 **in reports**.
- Convert `CustomerStatus` into readable labels.
- Classify customers into **GOLD**, **SILVER**, **BRONZE** by point thresholds.
- Display the sum of paid orders; customers without paid orders show 0.
- Sort active customers first.
- Distinguish **missing data** from **an actual zero value**.

`CASE`, `COALESCE`, and `NULLIF` address these requirements in different ways.

### 2.1. Sample Data

| Customer ID | fullName | nickname | phone | loyaltyPoints | status |
|---|---|---|---|---:|---|
| 1 | Nguyễn An | An | NULL | 80 | ACTIVE |
| 2 | Trần Bình | NULL | 0902000000 | NULL | SUSPENDED |
| 3 | Lê Chi | space-only string | NULL | 0 | ACTIVE |
| 4 | Phạm Dung | NULL | NULL | 35 | INACTIVE |

Some orders:

| Order ID | customer_id | status | totalAmount |
|---|---:|---|---:|
| 101 | 1 | PAID | 150.00 |
| 102 | 1 | NEW | 60.00 |
| 103 | 2 | CANCELLED | 90.00 |

Customers 3 and 4 have no orders yet. We will use this dataset to predict query results. Statuses are declared as Java enums; in the database, examples use `EnumType.STRING`.

## 3. JPQL Is Not Raw SQL

JPQL example:

```jpql
SELECT c.fullName
FROM Customer c
WHERE c.status = :status
```

In which:

- `Customer` is the **JPA entity name**, not table `customers`.
- `c.fullName` is the **Java persistent attribute name**, not column `full_name`.
- `:status` is a **named parameter**.
- The JPA provider parses JPQL and generates SQL according to mappings and SQL dialect.

Equivalent SQL might look roughly like:

```sql
SELECT c.full_name
FROM customers c
WHERE c.customer_status = ?;
```

The same applies to conditional expressions: write them in **JPQL** syntax, not directly using table/column names unless using native SQL.

## 4. Entity Model for Running Examples

### 4.1. Status Enums

```java
package demo.domain;

public enum CustomerStatus {
    ACTIVE,
    SUSPENDED,
    INACTIVE
}
```

```java
package demo.domain;

public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
```

### 4.2. Customer

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @Column(name = "nickname", length = 80)
    private String nickname;

    @Column(name = "phone", length = 30)
    private String phone;

    @Column(name = "loyalty_points")
    private Integer loyaltyPoints;

    @Enumerated(EnumType.STRING)
    @Column(name = "customer_status", nullable = false, length = 20)
    private CustomerStatus status;

    @OneToMany(mappedBy = "customer")
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {
        // JPA requires a no-arg constructor.
    }

    public Customer(String fullName, CustomerStatus status) {
        this.fullName = Objects.requireNonNull(fullName);
        this.status = Objects.requireNonNull(status);
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getNickname() {
        return nickname;
    }

    public String getPhone() {
        return phone;
    }

    public Integer getLoyaltyPoints() {
        return loyaltyPoints;
    }

    public CustomerStatus getStatus() {
        return status;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }

    public void setPhone(String phone) {
        this.phone = phone;
    }

    public void setLoyaltyPoints(Integer points) {
        if (points != null && points < 0) {
            throw new IllegalArgumentException("Negative points");
        }
        this.loyaltyPoints = points;
    }
}
```

### 4.3. PurchaseOrder

```java
package demo.domain;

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
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(
        name = "total_amount",
        nullable = false,
        precision = 19,
        scale = 2
    )
    private BigDecimal totalAmount;

    protected PurchaseOrder() {
        // JPA
    }

    public PurchaseOrder(
            Customer customer,
            OrderStatus status,
            BigDecimal totalAmount) {

        this.customer = Objects.requireNonNull(customer);
        this.status = Objects.requireNonNull(status);
        this.totalAmount = Objects.requireNonNull(totalAmount);

        if (totalAmount.signum() < 0) {
            throw new IllegalArgumentException(
                "Total amount cannot be negative");
        }
    }

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

In the bidirectional relationship, `PurchaseOrder.customer` is the owning side of the foreign key. Most JPQL examples below are read-only and do not depend on cascade persist/remove.

### 4.4. Illustrative Schema

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    nickname VARCHAR(80),
    phone VARCHAR(30),
    loyalty_points INTEGER,
    customer_status VARCHAR(20) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(19, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

This DDL illustrates a suitable relational DBMS. Production requires migrations, constraints, indexes, and enum storage aligned with the actual database.

---

## 5. First: Understanding NULL in JPQL

`NULL` represents **no defined value**. It differs from:

- Empty string `''`.
- Space-only string `'   '`.
- Number 0.
- Boolean `false`.
- An application-defined special enum value such as `UNKNOWN`.

In SQL and JPQL, comparisons involving `NULL` usually follow **three-valued logic**:

| Expression | Logical Result |
|---|---|
| `5 = 5` | TRUE |
| `5 = 6` | FALSE |
| `5 = NULL` | UNKNOWN |
| `NULL = NULL` | UNKNOWN |
| `NULL <> 5` | UNKNOWN |
| `NULL IS NULL` | TRUE |
| `5 IS NOT NULL` | TRUE |

`UNKNOWN` is not Java `false`, though in `WHERE` only rows whose predicate evaluates to TRUE are kept. In `CASE WHEN`, a branch is selected only when its condition is TRUE; both FALSE and UNKNOWN fail to trigger that branch.

### 5.1. Do Not Compare NULL Using Equals

Wrong:

```jpql
SELECT c
FROM Customer c
WHERE c.nickname = NULL
```

Right:

```jpql
SELECT c
FROM Customer c
WHERE c.nickname IS NULL
```

Similarly, use `IS NOT NULL` instead of `<> NULL`.

### 5.2. How Does UNKNOWN Affect CASE?

Suppose `loyaltyPoints` is NULL:

```jpql
CASE
    WHEN c.loyaltyPoints >= 50 THEN 'HIGH'
    ELSE 'OTHER'
END
```

The condition `NULL >= 50` evaluates to UNKNOWN, so the `WHEN` branch **does not execute** and the result is `'OTHER'`.

If the business needs to distinguish **no points yet** from **low points**, write an explicit `IS NULL` branch or apply `COALESCE` intentionally.

---

## 6. Conditional CASE: Searched CASE

Searched CASE is the closest expression to an `if / else if / else` chain in Java:

```jpql
CASE
    WHEN condition_1 THEN result_1
    WHEN condition_2 THEN result_2
    ELSE default_result
END
```

JPA evaluates conditions in order. **The first WHEN branch whose condition is TRUE** determines the return value. If no condition is TRUE, `ELSE` is used; if ELSE is omitted, the default result is `NULL`.

### 6.1. Classifying Customers by Points

```jpql
SELECT
    c.id,
    c.fullName,
    CASE
        WHEN c.loyaltyPoints >= :goldMin
            THEN 'GOLD'
        WHEN c.loyaltyPoints >= :silverMin
            THEN 'SILVER'
        ELSE 'BRONZE'
    END
FROM Customer c
ORDER BY c.id
```

Parameter binding:

```java
List<Object[]> rows = em.createQuery(
    "SELECT c.id, c.fullName, " +
    "CASE " +
    "  WHEN c.loyaltyPoints >= :goldMin THEN 'GOLD' " +
    "  WHEN c.loyaltyPoints >= :silverMin THEN 'SILVER' " +
    "  ELSE 'BRONZE' END " +
    "FROM Customer c ORDER BY c.id",
    Object[].class)
    .setParameter("goldMin", 70)
    .setParameter("silverMin", 30)
    .getResultList();

for (Object[] row : rows) {
    Long id = (Long) row[0];
    String name = (String) row[1];
    String tier = (String) row[2];

    System.out.println(id + " " + name + " " + tier);
}
```

With the sample data:

| Customer | Points | Result |
|---|---:|---|
| Nguyễn An | 80 | GOLD |
| Trần Bình | NULL | BRONZE |
| Lê Chi | 0 | BRONZE |
| Phạm Dung | 35 | SILVER |

Trần Bình's result is noteworthy: `NULL` is not categorized separately and falls into ELSE. This is **only right if the business genuinely intends to treat "no points yet" as BRONZE**.

### 6.2. Handling NULL Explicitly in CASE

If you want label `UNRATED`:

```jpql
CASE
    WHEN c.loyaltyPoints IS NULL THEN 'UNRATED'
    WHEN c.loyaltyPoints >= :goldMin THEN 'GOLD'
    WHEN c.loyaltyPoints >= :silverMin THEN 'SILVER'
    ELSE 'BRONZE'
END
```

Then Trần Bình gets tier `UNRATED` instead of BRONZE.

### 6.3. WHEN Order Determines the Result

Logic error:

```jpql
CASE
    WHEN c.loyaltyPoints >= 30 THEN 'SILVER'
    WHEN c.loyaltyPoints >= 70 THEN 'GOLD'
    ELSE 'BRONZE'
END
```

A customer with 80 points enters `SILVER` at the very first condition. The GOLD branch never gets a chance.

Correct:

```jpql
CASE
    WHEN c.loyaltyPoints >= 70 THEN 'GOLD'
    WHEN c.loyaltyPoints >= 30 THEN 'SILVER'
    ELSE 'BRONZE'
END
```

**Searched CASE picks the first matching branch**, not automatically the "most specific" branch.

---

## 7. Value-Matching CASE: Simple CASE

Simple CASE is used when comparing **one expression** against multiple values:

```jpql
CASE expression
    WHEN value_1 THEN result_1
    WHEN value_2 THEN result_2
    ELSE default_result
END
```

Example converting Customer status to display labels:

```jpql
SELECT
    c.fullName,
    CASE c.status
        WHEN :activeStatus THEN 'Active'
        WHEN :suspendedStatus THEN 'Suspended'
        ELSE 'Inactive'
    END
FROM Customer c
```

Java:

```java
List<Object[]> rows = em.createQuery(
    "SELECT c.fullName, " +
    "CASE c.status " +
    "  WHEN :active THEN 'Active' " +
    "  WHEN :suspended THEN 'Suspended' " +
    "  ELSE 'Inactive' END " +
    "FROM Customer c",
    Object[].class)
    .setParameter("active", CustomerStatus.ACTIVE)
    .setParameter("suspended", CustomerStatus.SUSPENDED)
    .getResultList();
```

`CustomerStatus.ACTIVE` and `CustomerStatus.SUSPENDED` are enum values. Using parameter binding separates enum values from user-supplied strings and avoids relying on how a provider writes enum literals in JPQL.

### 7.1. How Do Simple CASE and Searched CASE Differ?

These two expressions:

```jpql
CASE c.status
    WHEN :active THEN 'ACTIVE'
    ELSE 'OTHER'
END
```

and:

```jpql
CASE
    WHEN c.status = :active THEN 'ACTIVE'
    ELSE 'OTHER'
END
```

have similar meaning when checking equality against an enum value.

However, searched CASE is more flexible because each condition can be a completely different predicate:

```jpql
CASE
    WHEN c.status = :suspended THEN 'BLOCKED'
    WHEN c.loyaltyPoints >= :threshold THEN 'VIP'
    WHEN c.phone IS NULL THEN 'NO_PHONE'
    ELSE 'STANDARD'
END
```

Simple CASE is only suitable when comparing a single expression against matching values.

### 7.2. Do Not Use WHEN NULL in Simple CASE to Test for Null

Do not write:

```jpql
CASE c.nickname
    WHEN NULL THEN c.fullName
    ELSE c.nickname
END
```

Because `NULL = NULL` does not return TRUE, this branch is not a reliable way to detect null.

Use searched CASE instead:

```jpql
CASE
    WHEN c.nickname IS NULL THEN c.fullName
    ELSE c.nickname
END
```

Or more concisely: `COALESCE(c.nickname, c.fullName)`.

---

## 8. The ELSE Branch and NULL Results

`ELSE` in CASE can be omitted:

```jpql
CASE
    WHEN c.status = :active THEN 'ENABLED'
END
```

When the condition is not TRUE, the result is `NULL`.

Sometimes that is valid intent, such as using an expression as a label that only applies to one category of record. However, if a DTO or Java code expects a non-null String, omitting ELSE can cause errors or missing display values.

A simple rule:

- If every record needs a label, use an explicit `ELSE`.
- If `NULL` means "not applicable", you can omit ELSE, provided the DTO permits null.
- Do not put an arbitrary default just to dodge NULL if doing so erases a business distinction.

### 8.1. CASE Can Return Numeric Values

```jpql
CASE
    WHEN c.status = :active THEN 0
    WHEN c.status = :suspended THEN 1
    ELSE 2
END
```

This returns a numeric rank, useful for sorting.

### 8.2. CASE Can Return Strings

```jpql
CASE
    WHEN c.phone IS NULL THEN 'Not provided'
    ELSE c.phone
END
```

All branches should have compatible result types. Do not mix a String branch with an Integer branch expecting the provider to resolve it portably.

### 8.3. Nested CASE

JPQL can express multi-level decisions:

```jpql
CASE
    WHEN c.status = :active THEN
        CASE
            WHEN c.loyaltyPoints >= :vipMin
                THEN 'ACTIVE_VIP'
            ELSE 'ACTIVE_REGULAR'
        END
    WHEN c.status = :suspended THEN 'SUSPENDED'
    ELSE 'INACTIVE'
END
```

Nested CASE is conceptually valid, yet if multiple levels hurt readability, consider:

- Splitting expressions into separate reporting steps.
- Designing a DTO projection with simple attributes.
- Moving complex business policies into a domain service for testability and versioning.
- Avoiding duplicating formulas across multiple repositories.

Do not use JPQL CASE to replace all business rules of the system.

---

## 9. COALESCE: Selecting the First Non-NULL Value

Syntax:

```jpql
COALESCE(expression_1, expression_2, ..., expression_n)
```

The result is **the first expression whose value is not `NULL`**. If all are NULL, the result is NULL.

Example:

```jpql
SELECT
    c.id,
    COALESCE(c.nickname, c.fullName)
FROM Customer c
ORDER BY c.id
```

With the sample data:

| Customer | nickname | fullName | COALESCE |
|---|---|---|---|
| 1 | An | Nguyễn An | An |
| 2 | NULL | Trần Bình | Trần Bình |
| 3 | space-only string | Lê Chi | space-only string |
| 4 | NULL | Phạm Dung | Phạm Dung |

**COALESCE checks only for NULL; it does not check whether the content is empty or whitespace-only.**

### 9.1. Multiple Fallback Levels

```jpql
COALESCE(c.nickname, c.fullName, :unknownName)
```

It tries in order:

1. `nickname` if non-NULL.
2. If nickname is NULL, `fullName` if non-NULL.
3. If both are NULL, `:unknownName`.

With the current mapping where `fullName` forbids NULL, the third fallback is normally unused when data follows the schema. Yet the example demonstrates the fallback chain.

### 9.2. COALESCE with Numbers

```jpql
SELECT
    c.fullName,
    COALESCE(c.loyaltyPoints, 0)
FROM Customer c
```

If `loyaltyPoints` is NULL, the expression evaluates to 0.

**However, distinguish the data layer from the display layer:**

- `NULL` may mean **points not yet determined**.
- 0 may mean **points determined to be 0**.

Using `COALESCE(..., 0)` in a report is convenient, yet **does not update the underlying data to 0**, and can make two distinct business states look identical. If you need to distinguish them, use CASE or add a status-describing field.

### 9.3. COALESCE Is Not OR

`COALESCE` picks a **value**, not the first true predicate. It is not equivalent syntax for a chain of Boolean conditions joined by `OR`.

To check "has a phone number or nickname", use an appropriate predicate:

```jpql
WHERE c.phone IS NOT NULL
   OR c.nickname IS NOT NULL
```

Do not put a bare `COALESCE(c.phone, c.nickname)` in WHERE assuming it acts as a Boolean.

---

## 10. NULLIF: Returning NULL When Two Expressions Are Equal

Syntax:

```jpql
NULLIF(expression_1, expression_2)
```

Semantics:

- If `expression_1 = expression_2` is TRUE, return `NULL`.
- Otherwise, return the value of `expression_1`.
- The result type matches the first expression per provider compatibility.

Example:

```jpql
SELECT
    c.fullName,
    NULLIF(c.nickname, '')
FROM Customer c
```

With nickname `''`, the expression returns NULL. With nickname `'An'`, it returns `'An'`. If the input nickname is already NULL, the result is also NULL.

### 10.1. Which CASE Is NULLIF Equivalent To?

In comparison semantics:

```jpql
NULLIF(c.nickname, '')
```

is conceptually equivalent to:

```jpql
CASE
    WHEN c.nickname = '' THEN NULL
    ELSE c.nickname
END
```

If nickname is NULL, comparing with empty string yields UNKNOWN, and the ELSE branch returns nickname NULL itself.

### 10.2. NULLIF Does Not Pick a Fallback

`NULLIF` can **produce NULL**, yet it does not pick a replacement value on its own. To provide a fallback, combine it with `COALESCE`:

```jpql
COALESCE(NULLIF(c.nickname, ''), c.fullName)
```

Meaning:

1. If nickname equals empty string, turn it into NULL.
2. If nickname is NULL after that step, use fullName.

### 10.3. NULLIF with a Special Marker

Suppose legacy data has `phone='N/A'`. If the business considers `'N/A'` as having no phone number:

```jpql
NULLIF(c.phone, :missingMarker)
```

Binding:

```java
.setParameter("missingMarker", "N/A")
```

When phone equals the marker, the expression returns NULL. This is a query-result transformation; it **does not update the phone column in the DB**.

---

## 11. Combining TRIM, NULLIF, and COALESCE to Handle Blank Strings

A practical formula:

```jpql
COALESCE(
    NULLIF(TRIM(c.nickname), ''),
    c.fullName
)
```

Steps:

1. `TRIM(c.nickname)` removes leading/trailing spaces per JPQL/database TRIM semantics.
2. `NULLIF(..., '')` turns a trimmed empty nickname into NULL.
3. `COALESCE(..., c.fullName)` picks fullName when nickname has no usable value.

### 11.1. Results on Sample Data

| nickname | TRIM(nickname) | NULLIF(TRIM(...), '') | Final Result |
|---|---|---|---|
| `"An"` | `"An"` | `"An"` | An |
| NULL | NULL | NULL | fullName |
| `"   "` | `""` | NULL | fullName |
| `"  Binh  "` | `"Binh"` | `"Binh"` | Binh |

This formula only handles **spaces** under default TRIM rules. Tabs, newlines, Unicode whitespace, or person-name normalization rules may need different handling in the application layer or database.

### 11.2. Complete Query

```jpql
SELECT
    c.id,
    COALESCE(
        NULLIF(TRIM(c.nickname), ''),
        c.fullName
    )
FROM Customer c
ORDER BY c.id
```

The application can use the result directly as the display name without writing fallback logic on every screen.

### 11.3. Beware Databases Treating Empty Strings as NULL

Some DBMSs have specific semantics for empty strings (e.g., Oracle commonly treats empty strings in `VARCHAR2` columns as NULL). In production runs, check `TRIM` and `NULLIF` behavior on your database, especially with legacy data.

Not every database distinguishes `''` from `NULL` identically across all column types.

---

## 12. Combining CASE with COALESCE

A typical requirement: assign tiers by points, treating NULL as 0 **solely inside the tiering formula**.

```jpql
CASE
    WHEN COALESCE(c.loyaltyPoints, 0) >= :goldMin
        THEN 'GOLD'
    WHEN COALESCE(c.loyaltyPoints, 0) >= :silverMin
        THEN 'SILVER'
    ELSE 'BRONZE'
END
```

No separate `IS NULL` branch is needed if business policy treats NULL as 0.

Conversely, if you want to distinguish "unrated":

```jpql
CASE
    WHEN c.loyaltyPoints IS NULL THEN 'UNRATED'
    WHEN c.loyaltyPoints >= :goldMin THEN 'GOLD'
    WHEN c.loyaltyPoints >= :silverMin THEN 'SILVER'
    ELSE 'BRONZE'
END
```

These two queries **are not business-equivalent**. The right formula is the one reflecting the intended policy.

### 12.1. Which One Should You Choose?

| Need | Suggestion |
|---|---|
| Missing points count as 0 for tiering | `COALESCE(points, 0)` |
| Missing points must be a separate status | `CASE WHEN points IS NULL ...` |
| Only want to display 0 in a report | `SELECT COALESCE(points, 0)` |
| Need to clean stored data to eliminate NULLs | Controlled migration/update, not just COALESCE |
| Complex, frequently changing tier logic | Consider a domain service/rule engine or centrally managed policy |

---

## 13. Using CASE in SELECT

A common pattern computes display columns instead of returning entire entities.

```jpql
SELECT
    c.id,
    c.fullName,
    CASE
        WHEN c.status = :active THEN 'Active'
        WHEN c.status = :suspended THEN 'Suspended'
        ELSE 'Inactive'
    END
FROM Customer c
```

If using `Object[]`, positions are:

```text
row[0] -> Long ID
row[1] -> String fullName
row[2] -> String label computed by CASE
```

Data produced by CASE **does not become a persistent field** of the entity. Calling `SELECT c` later still uses the entity's mapping; a CASE in another query does not add a `statusLabel` column to the entity.

### 13.1. Using Constructor Expressions Instead of Object[]

To avoid positional casts, define a DTO:

```java
package demo.dto;

public record CustomerCard(
    Long id,
    String displayName,
    String statusLabel,
    Integer displayedPoints
) {}
```

JPQL:

```jpql
SELECT NEW demo.dto.CustomerCard(
    c.id,
    COALESCE(
        NULLIF(TRIM(c.nickname), ''),
        c.fullName
    ),
    CASE c.status
        WHEN :active THEN 'Active'
        WHEN :suspended THEN 'Suspended'
        ELSE 'Inactive'
    END,
    COALESCE(c.loyaltyPoints, 0)
)
FROM Customer c
ORDER BY c.id
```

Java:

```java
List<CustomerCard> cards = em.createQuery(
    """
    SELECT NEW demo.dto.CustomerCard(
        c.id,
        COALESCE(NULLIF(TRIM(c.nickname), ''), c.fullName),
        CASE c.status
            WHEN :active THEN 'Active'
            WHEN :suspended THEN 'Suspended'
            ELSE 'Inactive'
        END,
        COALESCE(c.loyaltyPoints, 0)
    )
    FROM Customer c
    ORDER BY c.id
    """,
    CustomerCard.class)
    .setParameter("active", CustomerStatus.ACTIVE)
    .setParameter("suspended", CustomerStatus.SUSPENDED)
    .getResultList();
```

Examples use Java text blocks (Java 15+) and records (Java 16+); on older Java versions, use concatenated Strings and a DTO class with a matching public constructor.

### 13.2. Requirements for Constructor Projection to Work

- Use the fully qualified class name `demo.dto.CustomerCard` in `NEW`.
- The class has an accessible constructor with the exact parameter count and types.
- Types of CASE and COALESCE match the constructor's parameter types.
- If an expression can return NULL, the DTO should use wrapper/reference types rather than primitives that reject null.
- The provider must support constructor expression syntax/types for your JPA/Jakarta Persistence version.

A public record has a public canonical constructor; if an older provider/version is incompatible, use a traditional POJO DTO instead.

---

## 14. Result Types of CASE, COALESCE, and NULLIF

JPQL is a typed query language. Do not construct completely incompatible branches:

```jpql
CASE
    WHEN c.status = :active THEN 'ACTIVE'
    ELSE 0
END
```

One String branch and one Integer branch easily cause parse errors or non-portable type conversions.

Use matching types:

```jpql
CASE
    WHEN c.status = :active THEN 'ACTIVE'
    ELSE 'OTHER'
END
```

or:

```jpql
CASE
    WHEN c.status = :active THEN 1
    ELSE 0
END
```

### 14.1. Numbers and BigDecimal

Suppose Order has `totalAmount: BigDecimal`:

```jpql
COALESCE(o.totalAmount, :zeroAmount)
```

Java:

```java
.setParameter("zeroAmount", BigDecimal.ZERO)
```

This preserves decimal intent. Not every provider/dialect handles mixing an Integer literal `0` with `BigDecimal` identically; bind typed parameters for important expressions.

### 14.2. NULLIF Preserves the Type Semantics of the First Expression

Example:

```jpql
NULLIF(o.totalAmount, :zeroAmount)
```

Returns `o.totalAmount` if non-zero, or NULL if equal to zero. Do not pass a String parameter to compare against `BigDecimal` expecting reliable automatic conversion.

### 14.3. Aggregate Return Types

When `SUM` runs on a BigDecimal attribute, the result is typically BigDecimal per JPQL aggregate rules. For `COUNT`, the result type is Long. When passing these into a constructor projection, declare matching constructor parameter types.

### 14.4. NULL Literal in CASE

```jpql
CASE
    WHEN c.status = :active THEN c.phone
    ELSE NULL
END
```

The result can be NULL; the DTO should use `String` (reference type). With numeric CASEs having `ELSE NULL`, do not use primitive `int` in the constructor if NULL is possible.

---

## 15. Using Expressions in WHERE

In `WHERE`, CASE, COALESCE, or NULLIF can participate in a predicate.

### 15.1. Filtering by Points with NULL Defaulting to 0

```jpql
SELECT c
FROM Customer c
WHERE COALESCE(c.loyaltyPoints, 0) >= :minimum
```

If `minimum = 30`:

- Nguyễn An (80) is selected.
- Phạm Dung (35) is selected.
- Trần Bình (NULL → 0) is not selected.
- Lê Chi (0) is not selected.

### 15.2. Filtering Customers with a Usable Nickname

```jpql
SELECT c
FROM Customer c
WHERE NULLIF(TRIM(c.nickname), '') IS NOT NULL
```

Customers whose nickname is NULL, empty, or space-only are excluded, per TRIM and database semantics.

### 15.3. CASE Returning a Number for Comparison

```jpql
SELECT c
FROM Customer c
WHERE
    CASE
        WHEN c.status = :active THEN
            COALESCE(c.loyaltyPoints, 0)
        ELSE 0
    END >= :threshold
```

In business terms, only ACTIVE customers meeting the point threshold are selected. Yet this query is **harder to read** than an equivalent Boolean predicate:

```jpql
SELECT c
FROM Customer c
WHERE c.status = :active
  AND COALESCE(c.loyaltyPoints, 0) >= :threshold
```

Usually prefer direct Boolean predicates in `WHERE` because they are easier to explain and can help the optimizer, rather than packing every condition into CASE.

### 15.4. CASE Is Not a Boolean Predicate by Default

Do not write a String-returning CASE bare in `WHERE`:

```jpql
WHERE CASE
    WHEN c.status = :active THEN 'YES'
    ELSE 'NO'
END
```

`WHERE` requires a boolean condition; a String is not a predicate. You could compare the CASE result against a value:

```jpql
WHERE (
    CASE
        WHEN c.status = :active THEN 'YES'
        ELSE 'NO'
    END
) = 'YES'
```

Yet that is usually a roundabout way to write:

```jpql
WHERE c.status = :active
```

---

## 16. Using CASE in ORDER BY

A practical need is sorting by business priority rather than alphabetical order.

For example, priority status order:

1. ACTIVE.
2. SUSPENDED.
3. INACTIVE.

```jpql
SELECT c
FROM Customer c
ORDER BY
    CASE
        WHEN c.status = :active THEN 0
        WHEN c.status = :suspended THEN 1
        ELSE 2
    END ASC,
    c.id ASC
```

This sorts by a **numeric rank expression**. Adding `c.id ASC` as a secondary key gives a stable order when multiple Customers share the same rank, which is critical for pagination.

### 16.1. COALESCE in ORDER BY

```jpql
SELECT c
FROM Customer c
ORDER BY COALESCE(c.loyaltyPoints, 0) DESC,
         c.id ASC
```

Customers without points are treated as 0 in the sort order.

If you want NULLs always last without mixing them with 0:

```jpql
SELECT c
FROM Customer c
ORDER BY
    CASE WHEN c.loyaltyPoints IS NULL THEN 1 ELSE 0 END,
    c.loyaltyPoints DESC,
    c.id ASC
```

With the `0/1` rank, rows with real points come before NULL rows; within the real-points group, order is descending.

### 16.2. Notes on ORDER BY

- JPQL field names are Java attributes.
- Computed sort expressions can force the DB to evaluate them across many rows.
- In some cases, an index on the base column cannot be used directly for a computed sort order.
- Complex expression support and SQL generation vary by provider/dialect; test the query on your target stack.
- With pagination, add a tie-breaker like ID to prevent unpredictable order shifts across pages.

---

## 17. CASE, COALESCE, and Aggregation

Conditional expressions are especially helpful in reports, though you must distinguish `NULL` caused by unmatched join rows from `NULL` in column data.

### 17.1. SUM When No Matching Rows Exist

Suppose you want the sum of `totalAmount` for paid orders per Customer. One approach uses a JPQL association join with an ON condition:

```jpql
SELECT
    c.id,
    c.fullName,
    COALESCE(SUM(o.totalAmount), :zeroAmount)
FROM Customer c
LEFT JOIN c.orders o
    ON o.status = :paid
GROUP BY c.id, c.fullName
ORDER BY c.id
```

Binding:

```java
.setParameter("paid", OrderStatus.PAID)
.setParameter("zeroAmount", BigDecimal.ZERO)
```

Expected results:

| Customer | PAID Orders | SUM before COALESCE | Final Result |
|---|---|---|---:|
| Nguyễn An | 150.00 | 150.00 | 150.00 |
| Trần Bình | None | NULL | 0.00 |
| Lê Chi | None | NULL | 0.00 |
| Phạm Dung | None | NULL | 0.00 |

`SUM` over an empty or effectively all-null value set normally returns NULL; `COALESCE` turns it into 0 for reporting.

### 17.2. Why Use LEFT JOIN?

`LEFT JOIN` preserves Customer even when there are no matching orders:

```text
Customer ---- LEFT JOIN ---- PurchaseOrder
     |
     +-- Has orders   -> retrieves matched rows
     |
     +-- No orders    -> still keeps Customer
                         Order-side columns can be NULL
```

If using `INNER JOIN`, Customers without Orders disappear completely. `COALESCE(SUM(...), 0)` **cannot resurrect Customers already dropped by INNER JOIN**.

### 17.3. Why Place the PAID Condition in ON Instead of WHERE?

Compare:

```jpql
FROM Customer c
LEFT JOIN c.orders o ON o.status = :paid
```

with:

```jpql
FROM Customer c
LEFT JOIN c.orders o
WHERE o.status = :paid
```

In the second form, when there is no PAID Order, `o.status` can be NULL, the WHERE condition fails to be TRUE, and the **Customer is dropped**. LEFT JOIN then fails to preserve customers without paid orders as desired.

This is a common reason "zero-total" reports lose customers.

### 17.4. COUNT Differs from SUM

`COUNT` typically returns `Long` and equals 0 when no matching values/rows exist in the group. `SUM` can return NULL when there are no matching values.

Therefore:

```jpql
COUNT(o)
```

does not need `COALESCE(..., 0)` just to handle a "0-order group" if the Customer group remains thanks to LEFT JOIN. Yet if the group was dropped by WHERE/INNER JOIN, neither COUNT nor COALESCE can return that group.

---

## 18. CASE with Aggregate Results

Example classifying customers by order count:

```jpql
SELECT
    c.id,
    c.fullName,
    CASE
        WHEN COUNT(o) = 0 THEN 'NO_ORDERS'
        WHEN COUNT(o) >= :frequentMin THEN 'FREQUENT'
        ELSE 'OCCASIONAL'
    END
FROM Customer c
LEFT JOIN c.orders o
GROUP BY c.id, c.fullName
ORDER BY c.id
```

Results with `frequentMin = 2`:

- Nguyễn An has two orders → `FREQUENT`.
- Trần Bình has one order → `OCCASIONAL`.
- Lê Chi has zero orders → `NO_ORDERS`.
- Phạm Dung has zero orders → `NO_ORDERS`.

### 18.1. Aggregate First, CASE After

`COUNT(o)` computes the group's order count, and CASE uses that result to choose a label.

This is not the same formula as "counting PAID orders". To count only PAID orders, place the proper condition on the JOIN or use a separate query clarifying which orders are counted.

### 18.2. Expressions in GROUP BY and Portability

JPQL requires non-aggregate selected expressions to be validly grouped. In the example, `c.id` and `c.fullName` appear in `GROUP BY` so the query is portable and clear.

Some SQL dialects allow grouping by complex expressions, aliases, or just primary key via functional dependency; however, JPQL and providers have constraints. **Do not assume** every CASE/COALESCE expression can be placed directly in `GROUP BY` or referenced by SELECT alias across every JPA provider.

If a report needs grouping by a CASE-computed "point tier", often cleaner options are:

- Query the required components and group in the application when datasets are small enough.
- Use native SQL or views when reports are heavy or need DB-specific syntax.
- Store a dedicated tier field if it needs indexing and has a clear update lifecycle.
- Test the JPQL query on your target provider before committing to it.

---

## 19. Using CASE or COALESCE in HAVING

`HAVING` filters **groups after aggregation**, whereas `WHERE` filters individual rows before aggregation.

Example: fetch Customers whose PAID total meets a threshold:

```jpql
SELECT
    c.id,
    c.fullName,
    COALESCE(SUM(o.totalAmount), :zeroAmount)
FROM Customer c
LEFT JOIN c.orders o ON o.status = :paid
GROUP BY c.id, c.fullName
HAVING COALESCE(SUM(o.totalAmount), :zeroAmount)
       >= :minimumTotal
```

Binding:

```java
.setParameter("paid", OrderStatus.PAID)
.setParameter("zeroAmount", BigDecimal.ZERO)
.setParameter("minimumTotal", new BigDecimal("100.00"))
```

A CASE expression can also reference aggregate results in SELECT/HAVING as supported by the JPQL provider. Still, if you only need "sum >= threshold", comparing the aggregate directly as above is easier to read than wrapping an unnecessary CASE.

### 19.1. WHERE and HAVING Differ

| Position | Logical Timing | Example |
|---|---|---|
| WHERE | Filter rows before grouping | `WHERE c.status = :active` |
| JOIN ON | Restrict matched rows per join condition | `LEFT JOIN c.orders o ON o.status = :paid` |
| HAVING | Filter groups after aggregation | `HAVING SUM(o.totalAmount) >= :min` |

Do not place Order conditions in WHERE when wanting to preserve Customers without matching Orders, unless you have analyzed the exact intended semantics.

---

## 20. NULLIF in Numeric Formulas

One use of `NULLIF` is marking a special numeric value as "cannot be used as a denominator".

Suppose a reporting entity has:

```text
totalAmount: BigDecimal
discountAmount: BigDecimal
```

Discount ratio is normally:

```text
discountAmount / totalAmount
```

Yet when `totalAmount = 0`, division can fail or produce unwanted results.

Illustrative expression:

```jpql
o.discountAmount / NULLIF(o.totalAmount, :zeroAmount)
```

If the denominator equals 0, `NULLIF` returns NULL, so the arithmetic expression can yield NULL under database numeric semantics instead of dividing by zero.

**Portability note:** decimal division, result types, precision, and how databases handle expressions containing NULL vary. Test on the real dialect, especially for financial reports. The earlier example entity did not have `discountAmount`; this section describes a hypothetical extended mapping.

If expressing the outcome with CASE:

```jpql
CASE
    WHEN o.totalAmount = :zeroAmount THEN NULL
    ELSE o.discountAmount / o.totalAmount
END
```

Still, do not treat CASE as a guarantee against eager evaluation errors across all DBMSs; optimizer expression evaluation order can differ. For critical business logic, validate input data and test formulas on the real DB.

### 20.1. NULLIF with a "Sentinel" Value

Besides 0, NULLIF can turn convention values like `'N/A'`, `'-'`, or `'UNKNOWN'` into NULL in projections.

However, if sentinels exist in the database due to legacy design, the long-term solution is migration and proper constraints rather than wrapping every query in NULLIF forever.

---

## 21. Combining Expressions in an Aggregated Report

Suppose you want a Customer list with:

- ID.
- Normalized display name.
- Status label.
- Displayed points.
- Total amount of PAID orders.

Define DTO:

```java
package demo.dto;

import java.math.BigDecimal;

public record CustomerSummary(
    Long id,
    String displayName,
    String statusLabel,
    Integer displayedPoints,
    BigDecimal paidTotal
) {}
```

JPQL:

```jpql
SELECT NEW demo.dto.CustomerSummary(
    c.id,
    COALESCE(
        NULLIF(TRIM(c.nickname), ''),
        c.fullName
    ),
    CASE c.status
        WHEN :active THEN 'Active'
        WHEN :suspended THEN 'Suspended'
        ELSE 'Inactive'
    END,
    COALESCE(c.loyaltyPoints, 0),
    COALESCE(SUM(o.totalAmount), :zeroAmount)
)
FROM Customer c
LEFT JOIN c.orders o
    ON o.status = :paid
GROUP BY
    c.id,
    c.fullName,
    c.nickname,
    c.status,
    c.loyaltyPoints
ORDER BY c.id
```

Here:

1. `NULLIF(TRIM(...), '')` handles blank nicknames.
2. `COALESCE` chooses the display name.
3. `CASE` maps enum to label.
4. `COALESCE(loyaltyPoints, 0)` provides default points in the DTO.
5. `LEFT JOIN ... ON ...` preserves Customers without PAID orders.
6. `COALESCE(SUM(...), zeroAmount)` makes PAID total 0 in the DTO.
7. `GROUP BY` lists all non-aggregate Customer attributes used in the projection.

### 21.1. Why Not GROUP BY the COALESCEd Nickname Directly?

Some providers/DBMSs allow grouping by complex expressions or aliases; however, the more portable JPQL approach is grouping by the underlying state-valued path expressions and placing the computed expression in SELECT. For complex reports, always test JPQL on the target provider version.

### 21.2. Can JOIN Multiply Rows Here?

Each Customer can have multiple Orders; the SQL JOIN produces multiple rows before aggregation. Therefore:

- Do not select Order columns outside aggregates or GROUP BY if they change the report's grain.
- Distinguish totals over all orders from PAID-only totals.
- Joining another collection (e.g., Customer has multiple Addresses) can multiply rows, causing `SUM` to double-count.
- Do not blindly patch it with `DISTINCT`; design the query at the exact grain you want to group.

This is independent of CASE/COALESCE, yet critical whenever expressions enter reports.

---

## 22. Spring Data JPA with @Query

In Spring Data JPA, queries and DTO projections can be declared directly on repositories.

```java
package demo.repository;

import demo.domain.Customer;
import demo.domain.CustomerStatus;
import demo.dto.CustomerCard;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;

public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    @Query("""
        SELECT NEW demo.dto.CustomerCard(
            c.id,
            COALESCE(NULLIF(TRIM(c.nickname), ''), c.fullName),
            CASE c.status
                WHEN :active THEN 'Active'
                WHEN :suspended THEN 'Suspended'
                ELSE 'Inactive'
            END,
            COALESCE(c.loyaltyPoints, 0)
        )
        FROM Customer c
        ORDER BY c.id
        """)
    List<CustomerCard> findCustomerCards(
        @Param("active") CustomerStatus active,
        @Param("suspended") CustomerStatus suspended
    );
}
```

Calling from a service:

```java
@Service
public class CustomerQueryService {

    private final CustomerRepository repository;

    public CustomerQueryService(CustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<CustomerCard> listCards() {
        return repository.findCustomerCards(
            CustomerStatus.ACTIVE,
            CustomerStatus.SUSPENDED
        );
    }
}
```

Spring imports `@Service` and `@Transactional` are omitted from the service snippet for brevity; the class needs `org.springframework.stereotype.Service` and `org.springframework.transaction.annotation.Transactional` when running.

### 22.1. Why Do DTOs Suit Computed Expressions?

When an API only needs display fields, DTOs avoid:

- Returning managed entities outside transactions.
- Accidental lazy loading during serialization.
- Re-implementing fallback logic across multiple layers.
- Loading associations unneeded for list screens.
- Coupling response schemas directly to entity schemas.

Still, calculation logic in JPQL does not automatically become a business invariant. If the system needs the same rule elsewhere, manage policy definitions consistently.

### 22.2. Named Parameters Instead of String Concatenation

Good:

```java
.setParameter("active", CustomerStatus.ACTIVE)
.setParameter("minimum", 30)
```

Do not concatenate user input directly into JPQL:

```java
String jpql = "SELECT c FROM Customer c WHERE c.fullName = '"
    + userInput + "'";
```

String concatenation invites JPQL injection, quoting errors, and prevents query plan reuse. Use bound parameters, including for comparison values inside CASE and NULLIF.

---

## 23. Performance: Expressions Can Make Indexes Harder to Use

Suppose table `customers` has an index:

```sql
CREATE INDEX idx_customers_loyalty
ON customers (loyalty_points);
```

A query:

```jpql
WHERE COALESCE(c.loyaltyPoints, 0) >= :min
```

can force the database to evaluate the expression on the column before comparing, instead of directly using the column index optimally. Some DBMSs offer function-based/expression indexes or optimizer rewrites, though that behavior is DB-specific.

### 23.1. Predicates Can Sometimes Be Rewritten

If `:min` is always positive and NULL is treated as 0, then:

```jpql
WHERE c.loyaltyPoints >= :min
```

produces the same row selection: NULL values do not satisfy the condition, and 0 does not reach a positive threshold either.

If `:min = 0`, the two expressions are no longer identical:

- `COALESCE(NULL, 0) >= 0` is TRUE.
- `NULL >= 0` is UNKNOWN, so the row is dropped.

Thus you cannot drop COALESCE without proving boundary conditions.

A transparent way to write it when NULL should count as 0 for non-negative thresholds:

```jpql
WHERE c.loyaltyPoints >= :min
   OR (c.loyaltyPoints IS NULL AND :min <= 0)
```

Which is faster depends on data, indexes, execution plans, and parameter types. Benchmark rather than assuming "OR is always better than COALESCE".

### 23.2. CASE in ORDER BY Can Require Sorting

```jpql
ORDER BY
    CASE
        WHEN c.status = :active THEN 0
        ELSE 1
    END,
    c.id
```

Sorting by a computed rank can prevent the DB from directly using a simple index on `customer_status` for the full order. For large queries, inspect `EXPLAIN` and consider expression indexes or an explicitly updated rank column if workloads demand it.

### 23.3. Repeating Formulas in Multiple Places

If the same `CASE` appears in SELECT, ORDER BY, HAVING, and across many endpoints:

- Queries become hard to read and maintain.
- Business policy changes easily drift across endpoints.
- Developers may forget to update one spot.
- The optimizer may handle repeated expressions differently.

Consider building a query builder/repository abstraction, materialized/reporting views, or moving policy into services when datasets are small and DB-level filtering/sorting is unnecessary.

Do not create computed columns/indexes automatically for every CASE: measure whether the query is actually a bottleneck.

---

## 24. Portable Limits of JPQL and Providers

`CASE`, `COALESCE`, and `NULLIF` belong to JPQL's conditional syntax. However, when combined in complex positions, databases and JPA providers can differ:

- **Literal types:** Integer, Long, BigDecimal, String, and enums must align.
- **Enum mapping:** parameter/literal comparison differs between STRING and ORDINAL mappings.
- **NULL and empty string:** Oracle and some databases have notable behavior.
- **TRIM/Unicode strings:** does not normalize all whitespace/diacritics automatically.
- **ORDER BY expressions:** push-down sort capabilities and alias/position support differ.
- **GROUP BY expressions:** syntax valid on one database is not automatically portable JPQL.
- **Nested CASE in aggregates:** provider support varies, especially when aggregates wrap complex expressions.
- **Hibernate-specific HQL:** includes extensions beyond standard JPA syntax.
- **Native SQL functions:** use only after deliberately accepting dialect dependency.
- **Parameter inference:** COALESCE with mixed types or NULL parameters can trigger type inference errors.

**Principle:** write JPQL first with entity attributes, compatible types, and standard structures. When query needs exceed portable limits, deliberately use extensions/native SQL, document the dependency, and test on the deployment database.

---

## 25. Common Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| `CASE` gives unexpected result on NULL field | Predicate with NULL evaluates to UNKNOWN | Use `IS NULL` or intentional COALESCE |
| Customer with 80 points becomes SILVER instead of GOLD | Less strict WHEN appears first | Order conditions from highest priority down |
| `CASE nickname WHEN NULL` fails to match | Simple CASE cannot test NULL with `=` | Use searched CASE with `IS NULL` |
| COALESCE returns a space-only string | Blank string differs from NULL | `NULLIF(TRIM(...), '')` |
| Query misses customers with zero orders | INNER JOIN or WHERE on LEFT JOIN side | Use LEFT JOIN and ON in the right place |
| Total revenue returns NULL | SUM has no values | `COALESCE(SUM(...), zeroAmount)` |
| Customer still vanishes despite COALESCE | Row already dropped by JOIN/WHERE | Analyze cardinality before applying fallback |
| DTO constructor error | Parameter count/types mismatch | Match Long/Integer/BigDecimal/String, handle NULLs |
| CASE returns String in one branch, number in another | Incompatible types | Use identical result types |
| Filter query is slow | Wrapping column in function hinders index use | Check EXPLAIN, consider rewrite/index |
| JPQL reports unknown column | SQL column name used in JPQL | Use Java attribute and entity name |
| GROUP BY fails | Selecting unaggregated, ungrouped attribute | Group by matching state-valued paths |
| COUNT returns 0 while SUM returns NULL | Aggregate semantics differ | Apply fallback properly on SUM |
| NULLIF does not write NULL to DB | NULLIF is only a query expression | Updating data requires update/migration |
| Query concatenates user input strings | Injection/syntax bugs | Use named parameters |
| Paginated sort is unstable | Multiple rows tie on CASE rank | Add secondary key like c.id |
| Wrong results with non-standard whitespace | TRIM does not strip all whitespace | Design input normalization |
| Query runs on Hibernate, fails on other providers | Using non-portable extension | Check spec, adjust query, or document dependency |

### 25.1. CASE Does Not Replace Data Validation

A `COALESCE(loyaltyPoints, 0)` query does not make the `loyalty_points` column valid. If the domain forbids negative points, proper validation and constraints are still required.

### 25.2. Do Not Use CASE to Force Incompatible Types Together

`CASE WHEN ... THEN c.fullName ELSE c.loyaltyPoints END` has no clear result type and easily fails during provider parsing or DB execution. If two data types are needed, return two columns or convert intentionally in application/DB per chosen technology.

### 25.3. Do Not Assume All NULL Cases Mean the Same Thing

`COALESCE(phone, 'Not provided')` substitutes NULL in the **query result**, not updating missing phone numbers in the database. Do not write projection values back onto entities without distinguishing original values.

---

## 26. Practice A — CASE Customer Classification

1. Create `Customer` and sample data from section 2.
2. Query `CASE WHEN points >= 70 THEN GOLD ...`.
3. Record results for 80, 35, 0, NULL.
4. Reverse the WHEN order to observe the effect.
5. Add `WHEN points IS NULL THEN 'UNRATED'`.
6. Compare with `COALESCE(points, 0)`.
7. Explain why UNRATED and BRONZE do not always mean the same thing.

**Result Log Table:**

| Points | CASE without separate NULL handling | CASE with IS NULL branch |
|---:|---|---|
| 80 | GOLD | GOLD |
| 35 | SILVER | SILVER |
| 0 | BRONZE | BRONZE |
| NULL | BRONZE | UNRATED |

## 27. Practice B — Simple CASE with Enum

1. Create ACTIVE, SUSPENDED, INACTIVE statuses.
2. Write `CASE c.status WHEN :active ...`.
3. Bind enum parameters with proper types.
4. Read label results for each status.
5. Write the equivalent expression using searched CASE.
6. Try a nullable field in simple CASE and see why `WHEN NULL` does not replace `IS NULL`.

## 28. Practice C — Display Name

Create nicknames:

```text
"An"
NULL
""
"   "
"  Chi  "
```

Compare three formulas:

```jpql
COALESCE(c.nickname, c.fullName)
```

```jpql
COALESCE(NULLIF(c.nickname, ''), c.fullName)
```

```jpql
COALESCE(NULLIF(TRIM(c.nickname), ''), c.fullName)
```

Tasks:

1. Predict results for each case.
2. Run queries and verify.
3. Identify which formula handles space-only strings.
4. Check how your chosen database handles empty strings.
5. Explain why COALESCE alone is insufficient for blank nicknames.

## 29. Practice D — WHERE and Indexes

1. Create an index on `customers.loyalty_points`.
2. Run `WHERE COALESCE(c.loyaltyPoints, 0) >= :min`.
3. Compare with `WHERE c.loyaltyPoints >= :min` when min = 30.
4. Compare when min = 0.
5. Inspect NULL records.
6. Run `EXPLAIN` on the SQL emitted by the JPA provider.
7. Record row counts and index usage without guessing from syntax.

## 30. Practice E — PAID Total and LEFT JOIN

1. Create customers with various Order statuses: PAID, NEW, CANCELLED.
2. Add a customer with no Orders.
3. Run `LEFT JOIN c.orders o ON o.status = :paid`.
4. Group by `c.id, c.fullName`.
5. Query `SUM(o.totalAmount)` and observe NULL results.
6. Apply `COALESCE(SUM(...), :zeroAmount)`.
7. Change JOIN to INNER JOIN and compare Customer counts.
8. Move the PAID condition from ON down to WHERE and explain why customers without PAID orders get dropped.

## 31. Practice F — CASE and COUNT in Reports

1. Use `COUNT(o)` per Customer with LEFT JOIN.
2. Use CASE to classify `NO_ORDERS`, `OCCASIONAL`, `FREQUENT`.
3. Change `frequentMin` from 2 to 3 to see the impact.
4. Add another Order to Customer 2 and inspect groups.
5. Use `HAVING COUNT(o) >= :min` to return only qualifying groups.
6. Compare with pre-filtering via WHERE.

## 32. Practice G — DTO Projection

1. Create record `CustomerCard` from section 13.
2. Write JPQL `SELECT NEW` with COALESCE, NULLIF, and CASE.
3. Verify constructor types.
4. Run the query via `EntityManager.createQuery(..., CustomerCard.class)`.
5. Compare against a query returning `Object[]`.
6. Add a CASE without ELSE and observe NULL when the DTO field allows it.
7. Try an unsuitable primitive with NULL and explain the error.
8. Reflect on why DTOs are handier than returning managed entities directly to APIs.

## 33. Practice H — Priority ORDER BY

1. Write CASE sorting ACTIVE first, SUSPENDED second, INACTIVE last.
2. Add secondary key `c.id`.
3. Paginate the list using `setFirstResult` and `setMaxResults`.
4. Try removing the secondary key and observe ordering when multiple Customers share a status.
5. Compare CASE sorting with alphabetical sorting on enum strings.
6. With a sufficiently large dataset, inspect SQL sorting and indexes.

## 34. Capstone Exercise

Requirement: write a JPQL query for a dashboard:

- Only ACTIVE Customers.
- Display name: trimmed, non-empty nickname; if unavailable, use fullName.
- Show 0 points if loyaltyPoints is NULL.
- Tier label: GOLD from 70 points, SILVER from 30 points, BRONZE otherwise.
- Total amount sums only PAID Orders.
- ACTIVE Customers without PAID Orders must still appear with total 0.
- Sort GOLD before SILVER before BRONZE, then by ID.
- Return DTOs, not entities.
- Consider indexes and pagination stability.

**Analysis Hints:**

- `WHERE c.status = :active`.
- Name: `COALESCE(NULLIF(TRIM(c.nickname), ''), c.fullName)`.
- Points: `COALESCE(c.loyaltyPoints, 0)`.
- Tier: searched CASE ordered from highest threshold down.
- Revenue: `LEFT JOIN c.orders o ON o.status = :paid` and `COALESCE(SUM(o.totalAmount), :zeroAmount)`.
- Group by Customer attributes not inside aggregates.
- Order by CASE rank and ID; test provider behavior when combining CASE sort with grouped queries.

For large-data dashboards, inspect real query plans. A single JPQL query is not always faster than two well-scoped queries; optimization should follow workload rather than code line count.

---

## 35. Review Questions

1. What are the two main syntax forms of JPQL `CASE`?
2. How does searched CASE differ from simple CASE in condition selection?
3. When multiple WHENs are TRUE, which branch is chosen?
4. If there is no ELSE and no WHEN is TRUE, what value does CASE return?
5. Why is `CASE c.nickname WHEN NULL` not a valid way to detect a NULL nickname?
6. What is the difference between `NULL`, empty string, and space-only string?
7. In what order does `COALESCE(a, b, c)` pick a value?
8. If all COALESCE arguments are NULL, what is the result?
9. When does `NULLIF(a, b)` return NULL?
10. How does `NULLIF` differ from `COALESCE` in data transformation direction?
11. Why can `COALESCE(nickname, fullName)` return a space-only string?
12. What problem does `COALESCE(NULLIF(TRIM(nickname), ''), fullName)` solve?
13. Why is `NULL = NULL` not TRUE in three-valued logic?
14. When `points=NULL`, what logical value does `points >= 70` have?
15. When should NULL points be treated as 0 vs preserved as UNRATED?
16. Why should CASE branches have compatible result types?
17. Should String and Integer be mixed inside the same CASE?
18. What kind of sorting does using CASE in `ORDER BY` solve?
19. Why is a stable secondary key needed when paginating?
20. How can COALESCE in WHERE affect index usability?
21. Why can dropping COALESCE from a condition change results when threshold equals 0?
22. Do SUM and COUNT handle groups with no values identically?
23. Why is `LEFT JOIN` needed to preserve Customers without Orders?
24. Why can placing an Order condition in WHERE lose rows from LEFT JOIN?
25. How do `GROUP BY` and `HAVING` differ from `WHERE`?
26. What advantages does `SELECT NEW` constructor expression have over `Object[]`?
27. Should a DTO use wrapper or primitive types when expressions can return NULL?
28. Does a query using CASE update persistent entity columns automatically?
29. Does NULLIF modify legacy data in the database?
30. When should a complex reporting formula move from JPQL to native SQL/views or a domain service?
31. Why is a query running on one provider not guaranteed portable to another provider?
32. If `COALESCE(SUM(...), 0)` still fails to return customers without orders, which part of the query will you inspect?

---

## 36. Cheat Sheet

| Problem | JPQL Expression |
|---|---|
| Classify by multiple conditions | `CASE WHEN condition THEN value ELSE value END` |
| Map enum to label | `CASE c.status WHEN :active THEN 'Active' ELSE 'Other' END` |
| Pick first non-NULL value | `COALESCE(c.nickname, c.fullName)` |
| Turn empty string into NULL | `NULLIF(c.nickname, '')` |
| Handle space-only strings | `NULLIF(TRIM(c.nickname), '')` |
| Display name with fallback | `COALESCE(NULLIF(TRIM(c.nickname), ''), c.fullName)` |
| Display points defaulting to 0 | `COALESCE(c.loyaltyPoints, 0)` |
| Distinguish missing points | `CASE WHEN c.loyaltyPoints IS NULL THEN 'UNRATED' ... END` |
| Order sum when no orders | `COALESCE(SUM(o.totalAmount), :zeroAmount)` |
| Priority sort rank | `ORDER BY CASE WHEN ... THEN 0 ELSE 1 END, c.id` |
| Check missing nickname after normalization | `NULLIF(TRIM(c.nickname), '') IS NULL` |
| Avoid dividing by zero denominator | `NULLIF(denominator, :zero)`, check dialect and types |
| Return DTO | `SELECT NEW demo.dto.CustomerCard(...)` |
| Preserve records without children | `LEFT JOIN` with appropriate `ON` condition |

### Summary Diagram

```text
                   JPQL DATA
                       |
          +------------+------------+
          |            |            |
         CASE       COALESCE       NULLIF
          |            |            |
   Pick branch by    Pick first   Return NULL when
   condition or      non-NULL     two values are
   matched value     value        equal
          |            |            |
          +------------+------------+
                       |
             SELECT / WHERE / ORDER BY
               HAVING / REPORT / DTO
                       |
               SQL generated by JPA
                       |
             DATABASE handles NULLs,
             data types, JOINs, indexes
```

**Final rule:** use **`CASE`** when you need *conditional decisions*, **`COALESCE`** when you need *a fallback for NULL values*, and **`NULLIF`** when you need *to convert a special value to NULL*. Combine them intentionally with `IS NULL`, JOINs, and aggregations; always distinguish **NULL from 0/empty string**, control return types, and measure SQL on the actual provider/database. These expressions make queries clearer and stronger when they accurately model data semantics, not when they mask undefined business rules.
