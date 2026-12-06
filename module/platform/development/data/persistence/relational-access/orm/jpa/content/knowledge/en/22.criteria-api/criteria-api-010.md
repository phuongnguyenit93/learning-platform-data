# Using Conditional Expressions and Functions in Criteria

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Criteria API

When writing JPQL, developers express `WHERE c.status = :status`, `CASE WHEN ... THEN ... END`, `COALESCE(...)`, or `LOWER(...)` as strings. With the **JPA Criteria API**, those expressions are constructed from Java objects: `CriteriaBuilder`, `CriteriaQuery`, `Root`, `Path`, `Expression`, and `Predicate`.

Criteria API is especially valuable when users submit arbitrary subsets of optional filters: customer status, point range, name keyword, order date, or revenue tier. Instead of concatenating JPQL strings manually, the application builds a **structured expression tree** and lets the JPA provider translate it into SQL.

Core expression groups covered in this lesson:

- **Conditions:** `equal`, `notEqual`, `greaterThan`, `between`, `like`, `isNull`, `in`, `and`, `or`, `not`.
- **Value selection:** `selectCase`, `coalesce`, `nullif`.
- **String functions:** `lower`, `upper`, `trim`, `concat`, `substring`, `length`, `locate`.
- **Numeric and aggregate functions:** `sum`, `diff`, `prod`, `quot`, `abs`, `count`, `avg`, `min`, `max`.
- **Temporal functions:** `currentDate`, `currentTime`, `currentTimestamp`, and `LocalDateTime` comparisons.
- **Database-specific functions:** `function` along with portability limits.

Although written in Java, Criteria queries obey **relational query semantics**. Accurate results require understanding `NULL`, `JOIN`, `GROUP BY`, cardinality, indexes, and SQL dialects.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish `Expression<T>`, `Predicate`, `Path<T>`, and `Root<T>`.
2. Use `CriteriaBuilder` to build comparison, `NULL`, `LIKE`, and `IN` predicates.
3. Combine `AND`/`OR`/`NOT` with proper grouping.
4. Construct dynamic request filters without unsafe JPQL string concatenation.
5. Write searched `CASE` and simple `CASE` expressions, respecting branch order.
6. Apply `COALESCE`, `NULLIF`, and `TRIM` to handle defaults and blank strings.
7. Use string, numeric, temporal, and custom database functions intentionally.
8. Place expressions across `SELECT`, `WHERE`, `ORDER BY`, `JOIN ON`, and `HAVING`.
9. Implement conditional aggregation via `CASE` inside `SUM`.
10. Project DTOs using `CriteriaBuilder.construct` instead of always returning entities.
11. Build `GROUP BY` queries that retain unlinked records via `LEFT JOIN`.
12. Evaluate how expressions affect generated SQL, indexes, and pagination.
13. Know when to choose Criteria API, static JPQL, or native SQL.

---

## 2. Components in Criteria API

| Component | Role |
|---|---|
| `EntityManager` | Provides the builder and executes queries |
| `CriteriaBuilder` | Builds expressions, functions, predicates, and queries |
| `CriteriaQuery<T>` | Represents a SELECT query returning type `T` |
| `Root<T>` | Root entity in the `FROM` clause |
| `Path<T>` | Navigation path to a persistent attribute |
| `Expression<T>` | An expression evaluating to type `T` |
| `Predicate` | Conditional expression evaluating to TRUE/FALSE/UNKNOWN in SQL |
| `Join<X,Y>` | Association `JOIN` between root/entities |
| `ParameterExpression<T>` | Typed parameter bound at execution time |
| `Order` | Sort directive in `ORDER BY` |
| `Selection<T>` | Element projected in `SELECT` |

JPQL example:

```jpql
SELECT c
FROM Customer c
WHERE c.status = :status
  AND c.loyaltyPoints >= :minimum
ORDER BY c.id
```

Equivalent Criteria:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> c = cq.from(Customer.class);

Predicate statusMatches = cb.equal(
    c.get("status"),
    CustomerStatus.ACTIVE
);

Predicate enoughPoints = cb.ge(
    c.<Integer>get("loyaltyPoints"),
    50
);

cq.select(c)
  .where(cb.and(statusMatches, enoughPoints))
  .orderBy(cb.asc(c.get("id")));

List<Customer> result =
    em.createQuery(cq).getResultList();
```

`cq.select`, `where`, and `orderBy` merely build the query model. Upon calling `getResultList()`, the provider translates Criteria to SQL and executes it. Pending persistence-context changes may flush prior to execution depending on transaction state and flush mode.

### 2.1. Root and Path

```java
Root<Customer> c = cq.from(Customer.class);

Path<String> name = c.get("fullName");
Path<Integer> points = c.get("loyaltyPoints");
Path<CustomerStatus> status = c.get("status");
```

Because `get(String)` takes a field name string, you can supply an explicit type witness when nesting expressions:

```java
c.<Integer>get("loyaltyPoints")
c.<String>get("fullName")
c.<CustomerStatus>get("status")
```

This helps Java select the proper overload for `greaterThan`, `lower`, or `selectCase`.

**Important:** use **Java persistent attribute names** in Criteria, not database column names. `c.get("loyaltyPoints")` is right when the Java field is `loyaltyPoints`, even if the SQL column is `loyalty_points`.

---

## 3. Running domain model

Consider a sales system:

```text
Customer 1 -------- N PurchaseOrder

Customer:
  id: Long
  fullName: String
  nickname: String?
  city: String?
  email: String?
  loyaltyPoints: Integer?
  status: CustomerStatus

PurchaseOrder:
  id: Long
  customer: Customer
  status: OrderStatus
  totalAmount: BigDecimal
  createdAt: LocalDateTime
  shippedAt: LocalDateTime?
```

Two enums:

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

### 3.1. Customer entity

```java
package demo.domain;

import jakarta.persistence.*;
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

    @Column(name = "city", length = 100)
    private String city;

    @Column(name = "email", length = 180)
    private String email;

    @Column(name = "loyalty_points")
    private Integer loyaltyPoints;

    @Enumerated(EnumType.STRING)
    @Column(name = "customer_status", nullable = false, length = 20)
    private CustomerStatus status;

    @OneToMany(mappedBy = "customer")
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Customer(String fullName, CustomerStatus status) {
        this.fullName = Objects.requireNonNull(fullName);
        this.status = Objects.requireNonNull(status);
    }

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
    public String getNickname() { return nickname; }
    public String getCity() { return city; }
    public String getEmail() { return email; }
    public Integer getLoyaltyPoints() { return loyaltyPoints; }
    public CustomerStatus getStatus() { return status; }
    public List<PurchaseOrder> getOrders() { return orders; }

    public void setNickname(String value) { nickname = value; }
    public void setCity(String value) { city = value; }
    public void setEmail(String value) { email = value; }

    public void setLoyaltyPoints(Integer value) {
        if (value != null && value < 0) {
            throw new IllegalArgumentException("Negative points");
        }
        loyaltyPoints = value;
    }
}
```

### 3.2. PurchaseOrder entity

```java
package demo.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;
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

    @Column(name = "total_amount", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @Column(name = "shipped_at")
    private LocalDateTime shippedAt;

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer,
                         OrderStatus status,
                         BigDecimal totalAmount,
                         LocalDateTime createdAt) {
        this.customer = Objects.requireNonNull(customer);
        this.status = Objects.requireNonNull(status);
        this.totalAmount = Objects.requireNonNull(totalAmount);
        this.createdAt = Objects.requireNonNull(createdAt);
    }

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public LocalDateTime getCreatedAt() { return createdAt; }
    public LocalDateTime getShippedAt() { return shippedAt; }
}
```

### 3.3. Sample dataset

| Customer | nickname | city | points | status |
|---|---|---|---:|---|
| Nguyễn An | An | Hà Nội | 80 | ACTIVE |
| Trần Bình | NULL | Đà Nẵng | NULL | SUSPENDED |
| Lê Chi | whitespace-only string | Hà Nội | 0 | ACTIVE |
| Phạm Dung | NULL | NULL | 35 | INACTIVE |
| Hoàng Em | Em | Huế | 60 | ACTIVE |

| Order | Customer | status | totalAmount |
|---|---|---|---:|
| 101 | Nguyễn An | PAID | 150.00 |
| 102 | Nguyễn An | NEW | 70.00 |
| 103 | Trần Bình | CANCELLED | 100.00 |
| 104 | Hoàng Em | PAID | 250.00 |

Lê Chi and Phạm Dung have zero orders; Trần Bình has zero `PAID` orders. These edge cases are ideal for practicing `LEFT JOIN` and aggregates.

### 3.4. Standard imports

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Expression;
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.ParameterExpression;
import jakarta.persistence.criteria.Path;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
```

Subsequent snippets assume `Customer`/`PurchaseOrder` and the enums reside in `demo.domain`, and `em` is a valid `EntityManager` inside an active unit of work.

---

## 4. Basic comparison predicates

### 4.1. equal and notEqual

```java
Predicate active = cb.equal(
    c.get("status"),
    CustomerStatus.ACTIVE
);

Predicate notSuspended = cb.notEqual(
    c.get("status"),
    CustomerStatus.SUSPENDED
);
```

Corresponding JPQL conditions:

```jpql
c.status = :active
c.status <> :suspended
```

Because `status` is an enum, pass `CustomerStatus.ACTIVE` rather than an arbitrary `"ACTIVE"` string.

### 4.2. Numeric comparisons

```java
Predicate min50 = cb.ge(
    c.<Integer>get("loyaltyPoints"),
    50
);

Predicate lessThan100 = cb.lt(
    c.<Integer>get("loyaltyPoints"),
    100
);
```

Operator family:

| Meaning | CriteriaBuilder |
|---|---|
| Equal | `equal` |
| Not equal | `notEqual` |
| Greater than | `gt` or `greaterThan` |
| Greater than or equal | `ge` or `greaterThanOrEqualTo` |
| Less than | `lt` or `lessThan` |
| Less than or equal | `le` or `lessThanOrEqualTo` |
| Within range | `between` |

Overloads `gt/ge/lt/le` operate on numeric types; `greaterThan/lessThan` handle JPA-supported `Comparable` types including numbers, strings, and temporal types.

### 4.3. BETWEEN

```java
Predicate midTier = cb.between(
    c.<Integer>get("loyaltyPoints"),
    30,
    69
);
```

Equivalent to `loyaltyPoints BETWEEN 30 AND 69`, inclusive on both bounds. When `points` is `NULL`, the predicate does not evaluate to TRUE.

### 4.4. IN

```java
List<CustomerStatus> allowed = List.of(
    CustomerStatus.ACTIVE,
    CustomerStatus.SUSPENDED
);

Predicate allowedStatus =
    c.get("status").in(allowed);
```

Or:

```java
CriteriaBuilder.In<CustomerStatus> inStatus =
    cb.in(c.<CustomerStatus>get("status"));

inStatus.value(CustomerStatus.ACTIVE);
inStatus.value(CustomerStatus.SUSPENDED);
```

For empty filter lists, define semantics explicitly:

- "No filter selected" → omit the predicate.
- "Valid empty set selected" → query matches zero rows → use `cb.disjunction()`.

Never assume all providers handle `IN ()` identically.

---

## 5. NULL and three-valued logic

`NULL` is not 0, an empty string, or false. In SQL logic:

| Expression | Result |
|---|---|
| `5 = 5` | TRUE |
| `5 = 6` | FALSE |
| `5 = NULL` | UNKNOWN |
| `NULL = NULL` | UNKNOWN |
| `NULL >= 30` | UNKNOWN |
| `NULL IS NULL` | TRUE |

In `WHERE`, only rows evaluating to TRUE survive; both FALSE and UNKNOWN are excluded.

### 5.1. isNull and isNotNull

```java
Predicate emailMissing = cb.isNull(
    c.get("email")
);

Predicate hasCity = cb.isNotNull(
    c.get("city")
);
```

Never write:

```java
cb.equal(c.get("email"), null);
```

assuming it always translates to `IS NULL`. `cb.isNull` is explicit and portable.

### 5.2. NOT does not automatically include NULL

```java
Predicate notHanoi = cb.notEqual(
    c.get("city"),
    "Hà Nội"
);
```

A customer with `city` `NULL` is excluded because `NULL <> 'Hà Nội'` is `UNKNOWN`.

To retain customers whose city is `NULL`:

```java
Predicate otherOrUnknown = cb.or(
    cb.notEqual(c.get("city"), "Hà Nội"),
    cb.isNull(c.get("city"))
);
```

**Note:** `NULL` interpretation is query-dependent. One report treats `NULL` as "unspecified", another defaults it to a label; no single convention fits all domains.

---

## 6. AND, OR, NOT, and condition grouping

### 6.1. AND

```java
Predicate active = cb.equal(
    c.get("status"), CustomerStatus.ACTIVE);

Predicate atLeast50 = cb.ge(
    c.<Integer>get("loyaltyPoints"), 50);

cq.where(cb.and(active, atLeast50));
```

### 6.2. OR

```java
Predicate hanoi = cb.equal(
    c.get("city"), "Hà Nội");

Predicate hue = cb.equal(
    c.get("city"), "Huế");

cq.where(cb.or(hanoi, hue));
```

### 6.3. NOT

```java
cq.where(
    cb.not(cb.equal(
        c.get("status"),
        CustomerStatus.SUSPENDED
    ))
);
```

### 6.4. Grouping with exact intent

Requirement: ACTIVE AND (in Hà Nội OR Huế):

```java
cq.where(
    cb.and(
        cb.equal(
            c.get("status"),
            CustomerStatus.ACTIVE
        ),
        cb.or(
            cb.equal(c.get("city"), "Hà Nội"),
            cb.equal(c.get("city"), "Huế")
        )
    )
);
```

Tree:

```text
              AND
             /   \
         ACTIVE    OR
                  /  \
               HANOI  HUE
```

Changing this to `cb.or(cb.and(active, hanoi), hue)` leaks every customer in Huế regardless of status. Criteria builds an expression tree, yet correct Boolean logic remains your responsibility.

### 6.5. conjunction and disjunction

```java
Predicate trueCondition = cb.conjunction();
Predicate falseCondition = cb.disjunction();
```

- `conjunction()` evaluates TRUE, convenient for starting an `AND` chain.
- `disjunction()` evaluates FALSE, convenient for starting an `OR` chain.

Never use `disjunction()` to mean "no filter applied": it yields empty results.

---

## 7. Dynamic filters with List<Predicate>

Practical case: an API accepting optional filter fields.

```java
public record CustomerFilter(
    CustomerStatus status,
    String nameContains,
    Integer minPoints,
    String city
) {}
```

Repository method:

```java
public List<Customer> search(
        EntityManager em,
        CustomerFilter filter) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Customer> cq =
        cb.createQuery(Customer.class);
    Root<Customer> c = cq.from(Customer.class);

    List<Predicate> predicates = new ArrayList<>();

    if (filter.status() != null) {
        predicates.add(
            cb.equal(c.get("status"), filter.status())
        );
    }

    if (filter.minPoints() != null) {
        predicates.add(
            cb.ge(
                c.<Integer>get("loyaltyPoints"),
                filter.minPoints()
            )
        );
    }

    if (filter.city() != null
            && !filter.city().isBlank()) {
        predicates.add(
            cb.equal(c.get("city"), filter.city().trim())
        );
    }

    if (filter.nameContains() != null
            && !filter.nameContains().isBlank()) {

        String term = escapeLike(
            filter.nameContains()
                .trim()
                .toLowerCase(java.util.Locale.ROOT)
        );

        predicates.add(
            cb.like(
                cb.lower(c.<String>get("fullName")),
                "%" + term + "%",
                '\\'
            )
        );
    }

    cq.select(c)
      .where(predicates.toArray(Predicate[]::new))
      .orderBy(cb.asc(c.get("id")));

    return em.createQuery(cq).getResultList();
}

private static String escapeLike(String value) {
    return value
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_");
}
```

When all filter fields are absent, `predicates` is empty and the query returns all customers instead of forcing `field = NULL`.

### 7.1. Why escape LIKE?

- `%` matches any sequence of zero or more characters.
- `_` matches any single character.

If a user searches literally for `%` without escaping, the query could match every name. `escapeLike` escapes backslashes, percent signs, and underscores so they act as literals; the overload `cb.like(..., '\\')` declares the escape character.

### 7.2. Never concatenate raw JPQL from requests

Never embed client-supplied column names, operators, or SQL fragments directly in queries. For dynamic sorting, maintain an allowed field whitelist mapped to `Path` objects.

### 7.3. When to use ParameterExpression?

`CriteriaBuilder.parameter` constructs typed query parameters:

```java
ParameterExpression<Integer> minimum =
    cb.parameter(Integer.class, "minimum");

cq.where(
    cb.ge(
        c.<Integer>get("loyaltyPoints"),
        minimum
    )
);

List<Customer> customers = em.createQuery(cq)
    .setParameter("minimum", 50)
    .getResultList();
```

Bind values with their matching types, especially enums, temporal values, and `BigDecimal`. When a `NULL` filter input means "skip filtering", omitting the predicate is cleaner than binding `NULL` into comparisons.

---

## 8. Searched CASE with selectCase()

JPQL provides:

```jpql
CASE
    WHEN condition_1 THEN value_1
    WHEN condition_2 THEN value_2
    ELSE default_value
END
```

CriteriaBuilder:

```java
Expression<Integer> points =
    c.<Integer>get("loyaltyPoints");

Expression<String> tier =
    cb.<String>selectCase()
        .when(cb.ge(points, 70), "GOLD")
        .when(cb.ge(points, 30), "SILVER")
        .otherwise("BRONZE");
```

On sample data:

| Customer | points | tier |
|---|---:|---|
| Nguyễn An | 80 | GOLD |
| Trần Bình | NULL | BRONZE |
| Lê Chi | 0 | BRONZE |
| Phạm Dung | 35 | SILVER |
| Hoàng Em | 60 | SILVER |

### 8.1. Only the first matching WHEN branch is chosen

Buggy ordering:

```java
cb.<String>selectCase()
    .when(cb.ge(points, 30), "SILVER")
    .when(cb.ge(points, 70), "GOLD")
    .otherwise("BRONZE");
```

80 points immediately matches `>= 30` and returns `SILVER`. Place stricter/higher-priority conditions first.

### 8.2. NULL falls through to ELSE

When `points` is `NULL`, both `points >= 70` and `points >= 30` evaluate to `UNKNOWN`. Neither `WHEN` is TRUE, so `BRONZE` returns.

If domain logic requires `UNRATED`:

```java
Expression<String> tierWithUnknown =
    cb.<String>selectCase()
        .when(cb.isNull(points), "UNRATED")
        .when(cb.ge(points, 70), "GOLD")
        .when(cb.ge(points, 30), "SILVER")
        .otherwise("BRONZE");
```

This alters **business semantics**, not merely syntax.

### 8.3. CASE returning numbers

```java
Expression<Integer> priority =
    cb.<Integer>selectCase()
        .when(
            cb.equal(c.get("status"), CustomerStatus.ACTIVE), 0)
        .when(
            cb.equal(c.get("status"), CustomerStatus.SUSPENDED), 1)
        .otherwise(2);
```

This helps sort by business priority in `ORDER BY` rather than alphabetical enum names.

### 8.4. ELSE is optional, with consequences

Omitting `otherwise(...)` lets `CASE` evaluate to `NULL` when no `WHEN` branch matches. If a DTO maps that column to a primitive `int` or non-null label, omitting `ELSE` causes errors or unexpected nulls.

---

## 9. Simple CASE with selectCase(expression)

Simple `CASE` compares **one expression** against equality values:

```java
CriteriaBuilder.SimpleCase<CustomerStatus, String> statusCase =
    cb.<CustomerStatus, String>selectCase(
        c.<CustomerStatus>get("status")
    );

Expression<String> label = statusCase
    .when(CustomerStatus.ACTIVE, "Active")
    .when(CustomerStatus.SUSPENDED, "Suspended")
    .when(CustomerStatus.INACTIVE, "Inactive")
    .otherwise("Unknown");
```

Equivalent JPQL:

```jpql
CASE c.status
    WHEN :active THEN 'Active'
    WHEN :suspended THEN 'Suspended'
    ELSE 'Inactive'
END
```

### 9.1. When to use simple CASE?

Use it when every branch tests equality of the exact same attribute against distinct values.

When conditions vary in shape or operator, use searched `CASE`:

```java
Expression<String> description =
    cb.<String>selectCase()
        .when(cb.isNull(c.get("email")), "Missing email")
        .when(cb.ge(points, 70), "VIP customer")
        .otherwise("Standard customer");
```

### 9.2. Never use WHEN NULL instead of IS NULL

To detect a NULL `nickname`, write:

```java
cb.<String>selectCase()
    .when(
        cb.isNull(c.get("nickname")),
        "No nickname"
    )
    .otherwise("Has nickname");
```

Simple `CASE` checks equality; `NULL = NULL` is never TRUE. Therefore never rely on `when(null, ...)` to catch NULLs.

---

## 10. COALESCE: first non-NULL value

JPQL:

```jpql
COALESCE(c.nickname, c.fullName)
```

Criteria:

```java
Expression<String> displayName = cb.coalesce(
    c.<String>get("nickname"),
    c.<String>get("fullName")
);
```

Returns `nickname` when non-NULL, otherwise `fullName`.

### 10.1. COALESCE does not treat whitespace strings as NULL

If `nickname` holds three spaces, `COALESCE` returns those three spaces because that string is non-NULL. To treat blank strings as missing, combine `trim` and `nullif`.

### 10.2. Multi-level fallbacks

```java
CriteriaBuilder.Coalesce<String> fallback =
    cb.<String>coalesce();

fallback.value(c.<String>get("nickname"));
fallback.value(c.<String>get("fullName"));
fallback.value(cb.literal("Customer"));

Expression<String> result = fallback;
```

The `Coalesce<String>` builder evaluates candidates in order. If all inputs are NULL, it returns NULL; here the final literal guarantees a non-null fallback.

### 10.3. COALESCE with numbers

```java
Expression<Integer> displayedPoints =
    cb.coalesce(
        c.<Integer>get("loyaltyPoints"),
        0
    );
```

NULL points render as 0 inside the query expression. **It never modifies entities or emits an `UPDATE` to the database**.

When `NULL` means "unrated", consider a `CASE` returning `UNRATED` rather than conflating it with 0.

---

## 11. NULLIF: converting sentinel values into NULL

JPQL:

```jpql
NULLIF(c.nickname, '')
```

Criteria:

```java
Expression<String> cleaned = cb.nullif(
    c.<String>get("nickname"),
    ""
);
```

If both expressions match, returns `NULL`; otherwise returns the first expression.

Examples:

| nickname | NULLIF(nickname, "") |
|---|---|
| An | An |
| empty string | NULL |
| NULL | NULL |
| whitespace string | stays whitespace string |

### 11.1. Combining TRIM + NULLIF + COALESCE

```java
Expression<String> displayName = cb.coalesce(
    cb.nullif(
        cb.trim(c.<String>get("nickname")),
        ""
    ),
    c.<String>get("fullName")
);
```

Data flow:

```text
nickname = "   "
      |
      v
TRIM -> ""
      |
      v
NULLIF("", "") -> NULL
      |
      v
COALESCE(NULL, fullName) -> fullName
```

For `"  An  "`, trimming leaves `"An"`. For `NULL`, it falls back to `fullName`.

### 11.2. NULLIF with numbers

```java
Expression<BigDecimal> nonZeroAmount =
    cb.nullif(
        o.<BigDecimal>get("totalAmount"),
        BigDecimal.ZERO
    );
```

Useful in formulas where zero cannot act as a divisor, though always verify division semantics, return types, and rounding on the actual provider/database. Never mistake `NULLIF` for financial data validation.

### 11.3. Comparing CASE, COALESCE, NULLIF

| Mechanism | Primary purpose |
|---|---|
| `selectCase` | Pick value from conditional branches |
| `coalesce` | Pick first non-NULL expression |
| `nullif` | Return NULL when two expressions match |
| `isNull` | Test whether an expression is NULL |
| `trim` | Strip characters/spaces per string rules |

---

## 12. String functions in CriteriaBuilder

| Method | Meaning |
|---|---|
| `lower` | Convert to lowercase |
| `upper` | Convert to uppercase |
| `trim` | Strip leading/trailing whitespace per DB semantics |
| `concat` | Concatenate strings |
| `substring` | Extract substring |
| `length` | String length |
| `locate` | Find substring position |

### 12.1. LOWER, UPPER

```java
Expression<String> lowerName = cb.lower(
    c.<String>get("fullName")
);

Expression<String> upperName = cb.upper(
    c.<String>get("fullName")
);
```

`LOWER` supports case-insensitive matching under compatible collations, yet does not strip Vietnamese diacritics. Accent-insensitive search and Unicode normalization require dedicated design.

### 12.2. CONCAT

```java
Expression<String> caption = cb.concat(
    c.<String>get("fullName"),
    cb.literal(" - Customer")
);
```

When concatenating nullable fields, verify your database's `NULL` concatenation semantics. Wrap nullable parts with `COALESCE` when needed.

### 12.3. SUBSTRING

```java
Expression<String> prefix = cb.substring(
    c.<String>get("fullName"),
    1,
    3
);
```

In JPQL, `SUBSTRING` indexing is **1-based**, unlike Java's 0-based `String.substring`.

### 12.4. LENGTH

```java
Predicate longName = cb.gt(
    cb.length(c.<String>get("fullName")),
    20
);
```

Database string length does not always match UI grapheme/character counts across Unicode text.

### 12.5. LOCATE

```java
Expression<Integer> index = cb.locate(
    c.<String>get("fullName"),
    "An"
);
```

Position and not-found/`NULL` behavior follow JPQL and database semantics. When simply checking substring presence, `LIKE` or full-text search usually reads cleaner.

### 12.6. Directional TRIM

```java
Expression<String> trimmed = cb.trim(
    CriteriaBuilder.Trimspec.LEADING,
    '-',
    c.<String>get("nickname")
);
```

`LEADING` removes the specified character from the start; `TRAILING` and `BOTH` are also available. `TRIM` does not replace regex processors or full Unicode normalization.

---

## 13. LIKE and wildcards

`cb.like` builds string pattern predicates:

```java
Predicate nameContainsAn = cb.like(
    c.<String>get("fullName"),
    "%An%"
);
```

Two wildcards:

- `%`: matches any sequence of zero or more characters.
- `_`: matches a single character.

For user inputs, supply an escape character to match `%` or `_` literally:

```java
String escaped = input
    .replace("\\", "\\\\")
    .replace("%", "\\%")
    .replace("_", "\\_");

Predicate predicate = cb.like(
    cb.lower(c.<String>get("fullName")),
    "%" + escaped.toLowerCase(java.util.Locale.ROOT) + "%",
    '\\'
);
```

Even though Criteria API avoids raw JPQL string building, bind user values cleanly and whitelist any dynamic column names, sort fields, or functions.

**Performance:** `LIKE '%text%'` generally cannot use a standard B-tree index due to the leading wildcard. On large tables, evaluate full-text search or specialized index types.

---

## 14. Numeric functions and arithmetic expressions

With `BigDecimal` `PurchaseOrder.totalAmount`:

```java
Expression<BigDecimal> amount =
    o.<BigDecimal>get("totalAmount");

Expression<BigDecimal> afterDiscount = cb.diff(
    amount,
    new BigDecimal("10.00")
);

Predicate over100 = cb.ge(
    amount,
    new BigDecimal("100.00")
);
```

| Method | Meaning |
|---|---|
| `sum(x, y)` | Add two numbers |
| `diff(x, y)` | Subtract |
| `prod(x, y)` | Multiply |
| `quot(x, y)` | Divide |
| `mod(x, y)` | Integer modulo |
| `abs(x)` | Absolute value |
| `sqrt(x)` | Square root |
| `neg(x)` | Negation |

### 14.1. Binary sum vs aggregate sum

`cb.sum(x, y)` adds two expressions. Meanwhile:

```java
cb.sum(o.<BigDecimal>get("totalAmount"))
```

is the aggregate `SUM` across rows in a group or result set. Despite sharing a name, the overloads differ completely.

### 14.2. Numeric types inside expressions

- Use `BigDecimal` for exact decimal monetary values per domain rules.
- Never mix `String` and numbers inside one `CASE` expecting automatic coercion.
- Be cautious comparing literal `Integer` 0 against `BigDecimal`; `BigDecimal.ZERO` expresses intent cleanly.
- Division and `AVG` follow JPA/DB precision rules; verify scale and rounding for financial logic.

### 14.3. NULLs in arithmetic

If either operand is `NULL`, standard arithmetic yields `NULL`. `coalesce` provides an **in-query** fallback when domain logic allows, without modifying stored data.

---

## 15. Temporal functions and date ranges

`CriteriaBuilder` provides database temporal functions:

```java
Expression<java.sql.Date> today =
    cb.currentDate();

Expression<java.sql.Time> timeNow =
    cb.currentTime();

Expression<java.sql.Timestamp> timestampNow =
    cb.currentTimestamp();
```

These evaluate on the database/provider side, not literally `LocalDateTime.now()` inside the JVM.

### 15.1. Predicates on LocalDateTime

For `Order.createdAt` of type `LocalDateTime`:

```java
LocalDateTime start = LocalDateTime.of(
    2026, 11, 1, 0, 0);

LocalDateTime endExclusive = LocalDateTime.of(
    2026, 12, 1, 0, 0);

Predicate withinNovember = cb.and(
    cb.greaterThanOrEqualTo(
        o.<LocalDateTime>get("createdAt"),
        start
    ),
    cb.lessThan(
        o.<LocalDateTime>get("createdAt"),
        endExclusive
    )
);
```

The half-open interval **`[start, endExclusive)`** is standard best practice: inclusive at period start, exclusive at next month start, avoiding fragile fractional-second assumptions at midnight.

### 15.2. Timezones and temporal types

`LocalDateTime` carries no timezone or offset. If application servers and databases operate under mismatched timezone conventions, daily reports drift. Standardize UTC/local conventions, JDBC mappings, DB column types, and timezone conversions upfront.

### 15.3. Avoid wrapping timestamp columns in unnecessary functions

`DATE(created_at) = :day` depends on dialect and often prevents index range scans on `created_at`. Half-open range comparisons on the raw timestamp column are more portable and index-friendly.

---

## 16. Database-specific functions with function()

`CriteriaBuilder` exposes:

```java
Expression<T> value = cb.function(
    "function_name",
    ResultType.class,
    expression1,
    expression2
);
```

Example when the DB provides `unaccent`:

```java
Expression<String> normalizedName =
    cb.function(
        "unaccent",
        String.class,
        c.<String>get("fullName")
    );
```

You can combine this with `lower` and `like` for accent-insensitive matching. Keep in mind:

- `unaccent` is not a portable standard JPA function across all DBMSs.
- The database must have the function installed and the provider/dialect must support calling it.
- Declared return types must match the function result.
- Wrapping columns in functions affects index usability.
- Never take a function name directly from client input.

Do not reach for `function(...)` when standard APIs like `lower`, `trim`, or `coalesce` already exist.

---

## 17. CASE in ORDER BY

To sort `ACTIVE` customers first, then `SUSPENDED`, and `INACTIVE` last:

```java
Expression<Integer> priority =
    cb.<Integer>selectCase()
        .when(
            cb.equal(c.get("status"), CustomerStatus.ACTIVE),
            0
        )
        .when(
            cb.equal(c.get("status"), CustomerStatus.SUSPENDED),
            1
        )
        .otherwise(2);

cq.select(c)
  .orderBy(
      cb.asc(priority),
      cb.asc(c.get("id"))
  );
```

`id` serves as a tie-breaker so rows with matching priority stay deterministically ordered, critical for `OFFSET`/`LIMIT` pagination.

### 17.1. Placing NULLs last

Sort points descending without equating `NULL` to 0:

```java
Expression<Integer> missingRank =
    cb.<Integer>selectCase()
        .when(
            cb.isNull(c.get("loyaltyPoints")),
            1
        )
        .otherwise(0);

cq.orderBy(
    cb.asc(missingRank),
    cb.desc(c.get("loyaltyPoints")),
    cb.asc(c.get("id"))
);
```

Using `CASE` to rank NULLs avoids relying on dialect-specific `NULLS FIRST`/`LAST` syntax.

---

## 18. LEFT JOIN and ON conditions

Report: total `PAID` order revenue per `Customer`, **including customers with zero `PAID` orders**.

Equivalent JPQL:

```jpql
SELECT c.id, c.fullName,
       COALESCE(SUM(o.totalAmount), :zero)
FROM Customer c
LEFT JOIN c.orders o
    ON o.status = :paid
GROUP BY c.id, c.fullName
```

Criteria:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<CustomerRevenue> cq =
    cb.createQuery(CustomerRevenue.class);

Root<Customer> c = cq.from(Customer.class);

Join<Customer, PurchaseOrder> o =
    c.join("orders", JoinType.LEFT);

o.on(
    cb.equal(o.get("status"), OrderStatus.PAID)
);

Expression<BigDecimal> paidTotal = cb.coalesce(
    cb.sum(o.<BigDecimal>get("totalAmount")),
    BigDecimal.ZERO
);

cq.select(
    cb.construct(
        CustomerRevenue.class,
        c.get("id"),
        c.get("fullName"),
        paidTotal
    )
);

cq.groupBy(c.get("id"), c.get("fullName"));
cq.orderBy(cb.asc(c.get("id")));

List<CustomerRevenue> rows =
    em.createQuery(cq).getResultList();
```

DTO:

```java
package demo.dto;

import java.math.BigDecimal;

public record CustomerRevenue(
    Long customerId,
    String customerName,
    BigDecimal paidTotal
) {}
```

Result on sample data:

| Customer | paidTotal |
|---|---:|
| Nguyễn An | 150.00 |
| Trần Bình | 0.00 |
| Lê Chi | 0.00 |
| Phạm Dung | 0.00 |
| Hoàng Em | 250.00 |

### 18.1. Why not put o.status in WHERE?

Writing:

```java
cq.where(
    cb.equal(o.get("status"), OrderStatus.PAID)
);
```

instead of `o.on(...)` eliminates customers lacking `PAID` orders. In a `LEFT JOIN`, unmatched rows carry `o.status = NULL`, failing the `WHERE` predicate.

**`COALESCE` never resurrects customers dropped by `WHERE`/`JOIN`.** It only substitutes `NULL` inside surviving rows.

### 18.2. Cardinality and inflated sums

A customer with three orders generates three pre-grouping rows after joining. Joining an additional collection multiplies row counts and inflates `SUM`.

Never apply `distinct(true)` as a blanket fix. Restructure query cardinality via subqueries or split queries per grain.

---

## 19. Aggregates: COUNT, SUM, AVG, MIN, MAX

`CriteriaBuilder` aggregate expressions:

```java
Expression<Long> countOrders = cb.count(o);

Expression<Long> countDistinctIds =
    cb.countDistinct(o.get("id"));

Expression<BigDecimal> total =
    cb.sum(o.<BigDecimal>get("totalAmount"));

Expression<Double> average =
    cb.avg(o.<BigDecimal>get("totalAmount"));

Expression<BigDecimal> minAmount =
    cb.min(o.<BigDecimal>get("totalAmount"));

Expression<BigDecimal> maxAmount =
    cb.max(o.<BigDecimal>get("totalAmount"));
```

| Function | Typical return type |
|---|---|
| `COUNT` | `Long` |
| `COUNT DISTINCT` | `Long` |
| `SUM(BigDecimal)` | `BigDecimal` |
| `AVG` | `Double` |
| `MIN`/`MAX` | Matching expression type |

### 19.1. SUM and COUNT on childless groups

`COUNT(o)` evaluates to 0 for a `Customer` with zero matched orders when preserved by `LEFT JOIN`.

`SUM(o.totalAmount)` returns `NULL` when a group lacks non-null values, so wrap with:

```java
cb.coalesce(
    cb.sum(o.<BigDecimal>get("totalAmount")),
    BigDecimal.ZERO
);
```

### 19.2. GROUP BY

```java
cq.groupBy(
    c.get("id"),
    c.get("fullName")
);
```

When selecting both `Customer` columns and aggregates, group by all non-aggregated projected attributes. SQL extensions allowing grouping solely by PK are not guaranteed portable across every JPA provider.

### 19.3. HAVING

Keep only customers with `PAID` revenue >= 100:

```java
cq.having(
    cb.ge(
        paidTotal,
        new BigDecimal("100.00")
    )
);
```

`WHERE` filters rows prior to aggregation; `HAVING` filters groups afterward.

---

## 20. Conditional aggregation using CASE

Suppose one report needs simultaneously:

- Total count of all orders.
- Count of `PAID` orders.
- Total `PAID` amount.

Filtering `PAID` inside `JOIN ON` drops `NEW` and `CANCELLED` orders needed by the overall count. Instead, `LEFT JOIN` all orders and place `CASE` inside aggregates.

### 20.1. Counting PAID orders

```java
Expression<Integer> paidFlag =
    cb.<Integer>selectCase()
        .when(
            cb.equal(o.get("status"), OrderStatus.PAID),
            1
        )
        .otherwise(0);

Expression<Long> paidCount =
    cb.sumAsLong(paidFlag);
```

`cb.sumAsLong` returns `Long` over `Integer` branches. Do not confuse this with `cb.count(o)`, which counts every joined order regardless of status.

### 20.2. Summing PAID amounts

```java
Expression<BigDecimal> paidValue =
    cb.<BigDecimal>selectCase()
        .when(
            cb.equal(o.get("status"), OrderStatus.PAID),
            o.<BigDecimal>get("totalAmount")
        )
        .otherwise(BigDecimal.ZERO);

Expression<BigDecimal> paidTotal =
    cb.sum(paidValue);
```

Operation:

```text
Order PAID       -> returns amount
Order NEW        -> returns 0
Order CANCELLED  -> returns 0

SUM those values per Customer.
```

For childless customers producing a NULL `LEFT JOIN` row, `CASE` falls into `ELSE 0`, though verify exact provider behavior and wrap with outer `COALESCE` if the DTO strictly expects non-null `BigDecimal`.

### 20.3. Do not treat both approaches as universally interchangeable

`LEFT JOIN ... ON status = PAID + SUM` and `LEFT JOIN all orders + SUM(CASE...)` yield identical `PAID` totals, yet they expose **different input row sets** to `COUNT`, `AVG`, and sibling aggregates. Design around the entire report.

---

## 21. EXISTS and subqueries

Criteria API expresses "Customers having at least one `PAID` order" cleanly via `EXISTS`, avoiding outer row multiplication from joins.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> c = cq.from(Customer.class);

jakarta.persistence.criteria.Subquery<Long> sq =
    cq.subquery(Long.class);

Root<PurchaseOrder> o =
    sq.from(PurchaseOrder.class);

sq.select(o.get("id"))
  .where(
      cb.equal(o.get("customer"), c),
      cb.equal(o.get("status"), OrderStatus.PAID)
  );

cq.select(c)
  .where(cb.exists(sq));
```

For customers **with no** `PAID` orders:

```java
cq.where(cb.not(cb.exists(sq)));
```

`EXISTS` directly expresses presence/absence without multiplying parent rows. Actual speed still depends on the optimizer and indexes, so verify plans.

---

## 22. Collection predicates

`CriteriaBuilder` provides predicates for collection-valued associations.

### 22.1. Zero Orders

```java
Predicate noOrders = cb.isEmpty(
    c.<List<PurchaseOrder>>get("orders")
);
```

### 22.2. Has Orders

```java
Predicate hasOrders = cb.isNotEmpty(
    c.<List<PurchaseOrder>>get("orders")
);
```

### 22.3. Membership

`cb.isMember(element, collectionExpression)` tests whether an element belongs to a collection according to the mapping.

When finding which `Customer` owns an `Order` by ID, querying `PurchaseOrder.customer` directly is clearer than building a reference entity to test `isMember`. Mind entity identity, managed/detached state, and input validation.

---

## 23. Returning DTOs with construct()

DTO:

```java
package demo.dto;

public record CustomerCard(
    Long id,
    String displayName,
    String statusLabel,
    Integer displayedPoints,
    String tier
) {}
```

Building expressions:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<CustomerCard> cq =
    cb.createQuery(CustomerCard.class);

Root<Customer> c = cq.from(Customer.class);

Expression<String> displayName = cb.coalesce(
    cb.nullif(
        cb.trim(c.<String>get("nickname")),
        ""
    ),
    c.<String>get("fullName")
);

Expression<String> statusLabel =
    cb.<CustomerStatus, String>selectCase(
        c.<CustomerStatus>get("status")
    )
    .when(CustomerStatus.ACTIVE, "Active")
    .when(CustomerStatus.SUSPENDED, "Suspended")
    .otherwise("Inactive");

Expression<Integer> points = cb.coalesce(
    c.<Integer>get("loyaltyPoints"),
    0
);

Expression<String> tier = cb.<String>selectCase()
    .when(cb.ge(points, 70), "GOLD")
    .when(cb.ge(points, 30), "SILVER")
    .otherwise("BRONZE");

cq.select(
    cb.construct(
        CustomerCard.class,
        c.get("id"),
        displayName,
        statusLabel,
        points,
        tier
    )
).orderBy(cb.asc(c.get("id")));

List<CustomerCard> cards =
    em.createQuery(cq).getResultList();
```

### 23.1. Why are DTOs beneficial?

- Fetch only required columns.
- Include computed expressions without fake persistent fields.
- Independent of managed/detached state after services return.
- Eliminate lazy-loading failures during JSON serialization outside transactions.
- Keep API response schemas cleanly isolated.

### 23.2. Constructors must match types

`cb.construct` requires exact parameter count, order, and compatible types:

```text
Long, String, String, Integer, String
```

Whenever an expression can yield `NULL`, avoid primitive constructor parameters. Public records generate canonical constructors automatically; test constructor projection compatibility against your exact JPA provider and version.

### 23.3. GROUP BY when DTO projections include aggregates

If the DTO also projects `SUM(o.totalAmount)`, `CriteriaQuery` must `groupBy` all non-aggregated customer columns. Never treat `construct` as bypassing SQL grouping rules.

---

## 24. Spring Data JPA Specifications

Spring Data JPA provides `Specification<T>` built atop Criteria API for composable conditions.

```java
import org.springframework.data.jpa.domain.Specification;

public final class CustomerSpecifications {

    private CustomerSpecifications() {}

    public static Specification<Customer> hasStatus(
            CustomerStatus status) {

        return (root, query, cb) ->
            status == null
                ? cb.conjunction()
                : cb.equal(root.get("status"), status);
    }

    public static Specification<Customer> minimumPoints(
            Integer minimum) {

        return (root, query, cb) ->
            minimum == null
                ? cb.conjunction()
                : cb.ge(
                    root.<Integer>get("loyaltyPoints"),
                    minimum
                );
    }
}
```

Repository:

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long>,
                JpaSpecificationExecutor<Customer> {
}
```

Composition:

```java
Specification<Customer> spec =
    CustomerSpecifications
        .hasStatus(CustomerStatus.ACTIVE)
        .and(CustomerSpecifications.minimumPoints(50));

List<Customer> customers =
    repository.findAll(spec);
```

`Specification` is a Spring Data abstraction, **not standard Jakarta Persistence Criteria API**. It excels at composing independent filters. When reports require intricate `JOIN ON`, `GROUP BY`, `HAVING`, DTOs, and conditional aggregates, custom repositories using `CriteriaQuery` directly give cleaner control.

### 24.1. Keep Specifications from mutating queries unexpectedly

If one `Specification` sets `fetch`, `distinct`, or `orderBy` while another alters them, resulting queries — especially paginated count queries — become unpredictable. Maintain clean separation: filter `Specification`s return `Predicate`s, while custom repository queries govern projections, joins, and ordering for complex use cases.

---

## 25. Static metamodel to avoid field-name typos

String lookups:

```java
c.get("loyaltyPoints")
```

are concise yet catch typos only at runtime.

With an annotation-processor-generated JPA static metamodel:

```java
Path<Integer> points =
    c.get(Customer_.loyaltyPoints);

Predicate enough = cb.ge(points, 50);
```

Benefits:

- Compiler validates generated attribute symbols.
- Stronger IDE refactoring support.
- Clearer generic type flow.
- Fewer runtime errors from mistyped field strings.

Configure an annotation processor compatible with your provider and build tool. Never assume `Customer_` exists automatically merely because `@Entity` is present.

---

## 26. Reusing expressions properly

A common mistake is saving a `Predicate` or `Expression` built against query A's `Root` and plugging it directly into query B.

```java
// Predicate bound to one query's root.
Predicate active = cb.equal(
    rootA.get("status"),
    CustomerStatus.ACTIVE
);
```

Never reuse that exact `active` instance with `rootB` in a separate count query.

**Correct way:** reuse the expression factory method:

```java
private static Predicate activeCustomer(
        CriteriaBuilder cb,
        Root<Customer> root) {

    return cb.equal(
        root.get("status"),
        CustomerStatus.ACTIVE
    );
}
```

Usage:

```java
dataQuery.where(activeCustomer(cb, dataRoot));
countQuery.where(activeCustomer(cb, countRoot));
```

Reuse **predicate-building logic**, never predicate instances bound to another root.

---

## 27. Pagination and count queries

```java
TypedQuery<Customer> typed =
    em.createQuery(cq);

typed.setFirstResult(0);
typed.setMaxResults(20);

List<Customer> page =
    typed.getResultList();
```

For paginated lists, include a deterministic tie-breaker like `id` in `ORDER BY`.

### 27.1. Dedicated count query

```java
CriteriaQuery<Long> countCq =
    cb.createQuery(Long.class);

Root<Customer> countRoot =
    countCq.from(Customer.class);

countCq.select(cb.count(countRoot));

Long total =
    em.createQuery(countCq).getSingleResult();
```

Rebuild identical filters against `countRoot`. If joining multiple `PurchaseOrder`s duplicates `Customer` rows, apply `countDistinct(countRoot)` per exact count semantics rather than sprinkling `DISTINCT` blindly without checking cardinality.

### 27.2. Collection fetch joins and pagination

Combining `root.fetch("orders", JoinType.LEFT)` with offset pagination triggers provider warnings or in-memory pagination because one `Customer` spans multiple joined rows. When paginating customers alongside collections, query a page of IDs first and hydrate afterward, or use DTO projections.

---

## 28. Expression performance

### 28.1. Wrapping columns in functions affects indexes

Suppose an index exists:

```sql
CREATE INDEX idx_customers_points
ON customers(loyalty_points);
```

`WHERE COALESCE(points, 0) >= :min` is typically harder to satisfy via direct index range scans than `WHERE points >= :min`, depending on optimizer.

Moreover, both predicates are only equivalent under specific bounds: for `min = 30`, both NULL and 0 fail; for `min = 0`, `COALESCE(NULL, 0) >= 0` is TRUE while `NULL >= 0` is `UNKNOWN`. Never rewrite queries blindly without checking edge cases.

### 28.2. LOWER and LIKE

`LOWER(full_name) LIKE '%an%'` cannot use regular B-tree indexes because of both the function call and leading wildcard. At scale, evaluate case-insensitive collations, expression indexes, or full-text search.

### 28.3. CASE in ORDER BY

Sorting by a `CASE` rank evaluates a computed expression. Do not assume an index on `status` automatically eliminates sorting for `CASE`; verify generated SQL and query plans.

### 28.4. JOINs multiplying rows

If a customer has 5 orders and 3 addresses, joining both collections produces up to 15 intermediate rows per customer before `GROUP BY`, tripling `SUM(amount)`. Fix query cardinality deliberately instead of slapping `DISTINCT` on symptoms.

### 28.5. When to use native SQL?

For heavy analytical reports demanding window functions, vendor-specific aggregates, CTEs, or specialized functions/indexes, native SQL or database views may fit best, trading vendor portability for expressiveness and performance while mapping results carefully.

---

## 29. Portability and provider differences

Watch for:

- Standard functions (`lower`, `trim`, `coalesce`) are far more portable than custom `function(...)` calls.
- DBMSs diverge on empty strings vs `NULL`.
- Return types across `CASE`, `COALESCE`, and `NULLIF` branches must stay compatible.
- `TRIM` behavior and Unicode collations differ across databases.
- Mixing `currentTimestamp()` with `LocalDateTime` requires checking types and timezones.
- Complex expressions in `groupBy` and `having` face varying provider limits.
- `Join.on` follows mapped associations, not arbitrary raw SQL table joins.
- Hibernate HQL/Criteria extensions go beyond standard JPA; do not assume extensions are portable.
- Criteria-generated SQL can still emit costly subqueries, joins, sorts, and aggregates.

Whenever using non-standard functions, document the dependency and run integration tests against the exact target DB, provider, and version.

---

## 30. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| `get("loyalty_points")` instead of `get("loyaltyPoints")` | Mapping lookup fails | Use Java attribute names or static metamodel |
| `equal(path, null)` | Not guaranteed to emit `IS NULL` | Use `isNull` |
| Child filter in `WHERE` after `LEFT JOIN` | Drops childless parents | Move join filter to `on` when preserving parents |
| Lower threshold before higher threshold in `CASE` | Wrong tier classification | Order `WHEN` branches by priority |
| Testing `WHEN NULL` in simple `CASE` | Never TRUE in SQL | Use `isNull` inside searched `CASE` |
| `COALESCE` on whitespace-only `nickname` | Renders blank spaces | Combine `TRIM` + `NULLIF` + `COALESCE` |
| Mixing `String` and `Integer` in `CASE` | Type/runtime failure | Unify branch types |
| `SUM` over empty set returns `NULL` | DTO gets null instead of zero | Wrap `SUM` in typed `COALESCE` |
| Joining two collections before `SUM` | Totals multiplied | Fix query cardinality |
| Passing query A's `Predicate` to query B | Invalid Criteria tree | Rebuild predicates against active root |
| Taking function names from user input | Injection/DB failure risk | Whitelist functions |
| Unescaped `LIKE` wildcards | Matches unintended rows | Escape `%` and `_` |
| Sorting by `CASE` without tie-breaker | Unstable pagination | Append `id` |
| `LocalDateTime` without timezone policy | Wrong date boundaries | Define explicit timezone rules |
| Assuming Criteria is faster than JPQL | SQL plan can still be slow | Measure SQL/`EXPLAIN` |
| Expecting `COALESCE` to clean DB rows | Stored data remains unchanged | Run dedicated migrations/updates |
| Collection fetch join with pagination | Wrong pages or RAM pagination | Two-step ID pagination or DTOs |

---

## 31. Practice A — Dynamic filters

Build `CustomerFilter` with `status`, `city`, `minPoints`, and `nameContains`.

1. Initialize `List<Predicate>`.
2. Add predicates only when filter fields carry values.
3. Combine with `AND`.
4. Verify an empty filter returns all customers.
5. Test `status = ACTIVE` combined with `city` Hà Nội OR Huế.
6. Test `LIKE` containing `%` and `_`.
7. Inspect actual generated SQL.
8. Add a whitelist for sort fields.

## 32. Practice B — CASE and NULL handling

Scores: 80, 60, 35, 0, NULL.

1. Write `CASE` with GOLD >= 70, SILVER >= 30, BRONZE otherwise.
2. Predict which branch receives NULL.
3. Add `when(isNull(points), UNRATED)`.
4. Write an equivalent `CASE` wrapping `coalesce(points, 0)`.
5. Flip `WHEN` order to observe bugs.
6. Project `tier` into a DTO.
7. Sort by tier priority with `id` tie-breaker.

## 33. Practice C — Display names

Nicknames:

```text
"An"
NULL
""
"   "
"  Chi  "
```

Compare:

```java
cb.coalesce(nickname, fullName)
```

```java
cb.coalesce(cb.nullif(nickname, ""), fullName)
```

```java
cb.coalesce(
    cb.nullif(cb.trim(nickname), ""),
    fullName
)
```

Explain differences among NULL, empty strings, and whitespace-only strings, and test against a real database.

## 34. Practice D — String functions

1. Case-insensitive name search using `lower` + `like`.
2. Escape wildcards in user input.
3. Filter long names using `length`.
4. Extract first three characters using `substring`, noting 1-based indexing.
5. Build labels with `concat`.
6. Clean `nickname` with `trim`.
7. Inspect generated SQL and index impact.

## 35. Practice E — LEFT JOIN and SUM

1. Seed sample `Customer` and `Order` records.
2. `LEFT JOIN` `c.orders`.
3. Put `OrderStatus.PAID` in `Join.on`.
4. Group by `Customer` ID and name.
5. Wrap `sum(totalAmount)` in `coalesce(..., BigDecimal.ZERO)`.
6. Confirm customers lacking `PAID` orders still show total 0.
7. Move the status predicate from `ON` to `WHERE` and observe missing customers.
8. Insert a `PAID` order and verify updated totals.

## 36. Practice F — Conditional aggregation

Project simultaneously:

- Total count of all orders.
- Count of `PAID` orders.
- Total `PAID` amount.

Steps:

1. `LEFT JOIN` all orders.
2. Use `COUNT(o)` for overall count.
3. Write `CASE WHEN status = PAID THEN 1 ELSE 0 END`.
4. Pass to `sumAsLong` for paid count.
5. Write `CASE WHEN paid THEN amount ELSE 0 END`, then `SUM`.
6. Compare against `LEFT JOIN ON` `PAID` only.
7. Explain how input row sets differ.

## 37. Practice G — Date ranges

1. Seed orders inside and outside November 2026.
2. Set `start = 2026-11-01T00:00`.
3. Set `endExclusive = 2026-12-01T00:00`.
4. Combine `greaterThanOrEqualTo` and `lessThan`.
5. Test orders falling exactly on `start` and `endExclusive`.
6. Explain the advantages of half-open intervals.
7. Inspect indexes and timezone storage on real data.

## 38. Practice H — DTOs and pagination

1. Define `CustomerCard`.
2. Combine `displayName`, `statusLabel`, `points`, and `tier`.
3. Return DTOs via `cb.construct`.
4. Order by `CASE` rank followed by `id`.
5. Paginate via `setFirstResult`/`setMaxResults`.
6. Create a separate count `CriteriaQuery` rebuilding predicates against `countRoot`.
7. Explain why old `Predicate` instances cannot be reused.
8. Contrast with returning entities and serializing lazy graphs.

## 39. Practice I — Static metamodel and functions

1. Configure an annotation processor generating `Customer_`.
2. Rewrite a query using `Customer_.loyaltyPoints`.
3. Rename the field and observe compile-time checking.
4. On a DB supporting `unaccent`, test `cb.function`.
5. Verify function availability and return type.
6. Run `EXPLAIN`, noting DB vendor coupling.
7. Build a portable fallback if multi-DBMS support is required.

## 40. Capstone exercise: customer dashboard

Design a `CriteriaQuery` projecting a DTO with:

- ID and display name via `trim + nullif + coalesce`.
- Status label via simple `CASE`.
- Displayed points via `COALESCE`.
- Tier via searched `CASE`.
- `PAID` revenue total via `LEFT JOIN ON + SUM + COALESCE`.
- Filter `ACTIVE` only when `activeOnly = true`.
- Filter `city` only when provided.
- Preserve customers with zero `PAID` orders.
- Order `GOLD` before `SILVER` before `BRONZE`, then by `id`.
- Paginate alongside a dedicated count query.
- Avoid multiplying sums if additional associations are added.

### Hint

```text
CriteriaBuilder
    |
    +-- Root<Customer>
    |       |
    |       +-- LEFT JOIN orders
    |                  +-- ON status = PAID
    |
    +-- Expressions
    |       +-- displayName = COALESCE(NULLIF(TRIM(...), ''), fullName)
    |       +-- points = COALESCE(loyaltyPoints, 0)
    |       +-- tier = CASE points thresholds
    |       +-- statusLabel = CASE status
    |       +-- paidTotal = COALESCE(SUM(totalAmount), 0)
    |
    +-- Predicates
    |       +-- status if requested
    |       +-- city if requested
    |
    +-- GROUP BY customer attributes
    +-- construct(CustomerDashboardRow, ...)
    +-- ORDER BY tierPriority, id
    +-- TypedQuery pagination
```

Explain: why does replacing `ON` with `WHERE` drop customers lacking `PAID` orders? If adding another `JOIN` inflates `SUM`, what is the root cause? Does coalescing NULL `points` to 0 carry the same business meaning as `UNRATED`?

---

## 41. Review questions

1. Which kinds of objects does `CriteriaBuilder` create?
2. How does `Expression<T>` differ from `Predicate`?
3. What roles do `Root<T>` and `Path<T>` play?
4. Does `get("fieldName")` take a DB column name or a Java attribute name?
5. Why is `isNull` clearer than `equal(path, null)`?
6. What does comparing `NULL` with standard operators evaluate to?
7. How must `and` and `or` be grouped with multiple conditions?
8. What logical values do `conjunction` and `disjunction` represent?
9. Why should dynamic filters skip predicates when inputs are absent?
10. For an empty `IN` list, what are the two common business semantics?
11. Which overload builds a searched `CASE`?
12. Which overload builds a simple `CASE`?
13. Why does `WHEN` branch order matter?
14. Why does `CASE field WHEN NULL` not behave like `IS NULL`?
15. Which value does `coalesce` select?
16. When does `nullif` return `NULL`?
17. Why does `COALESCE` fail to catch whitespace-only nicknames?
18. In what sequence does `TRIM + NULLIF + COALESCE` execute?
19. Does `coalesce(points, 0)` modify the database column?
20. When must `NULL` points be preserved as a separate state?
21. Does `lower` strip Vietnamese diacritics?
22. Why must wildcards be escaped in `LIKE`?
23. Is `substring` 0-based or 1-based?
24. How does `sum(x, y)` differ from `sum(x)`?
25. Do `SUM` and `COUNT` return the same value when zero rows match?
26. How does `LEFT JOIN` differ from `INNER JOIN` when no child exists?
27. Why do `ON` and `WHERE` affect `LEFT JOIN` output differently?
28. When do you use `GROUP BY` and `HAVING`?
29. How can `CASE` be used inside `ORDER BY`?
30. Why does appending `id` stabilize pagination?
31. What does `CriteriaBuilder.construct` require from a DTO?
32. Why should you not reuse a `Predicate` from `dataRoot` on `countRoot`?
33. Is `Specification` part of standard JPA or Spring Data?
34. Which errors does the static metamodel help catch?
35. Is `function(...)` guaranteed to run on every database?
36. Why must raw function names never come from user input?
37. Why can joining multiple collections inflate `SUM`?
38. Why is `DISTINCT` not a general cure for inflated `SUM`s?
39. How can wrapping columns in `CASE`/`COALESCE` impact index usage?
40. When should you pick static JPQL, dynamic Criteria, or native SQL?

---

## 42. Cheat sheet

| Goal | API |
|---|---|
| Equal / not equal | `equal`, `notEqual` |
| Comparisons | `gt`, `ge`, `lt`, `le`, `greaterThan` |
| Value range | `between` |
| NULL checks | `isNull`, `isNotNull` |
| Value set | `in` |
| Pattern match | `like`, `notLike` |
| Boolean logic | `and`, `or`, `not` |
| Constant TRUE / FALSE | `conjunction`, `disjunction` |
| Conditional CASE | `selectCase()` |
| Value-matched CASE | `selectCase(expression)` |
| NULL fallback | `coalesce` |
| Sentinel to NULL | `nullif` |
| String functions | `lower`, `upper`, `trim`, `concat`, `substring`, `length` |
| Arithmetic functions | `sum`, `diff`, `prod`, `quot`, `mod`, `abs` |
| Aggregates | `count`, `sum`, `avg`, `min`, `max` |
| Temporal functions | `currentDate`, `currentTime`, `currentTimestamp` |
| Custom DB function | `function` |
| Conditional JOIN | `Join.on` |
| Row exists | `exists` |
| Empty collection | `isEmpty`, `isNotEmpty` |
| DTO projection | `construct` |
| Sorting | `asc`, `desc` |
| Grouping / group filter | `groupBy`, `having` |

### End-of-lesson diagram

```text
              CRITERIA BUILDER
                    |
        +-----------+-----------+
        |           |           |
     PREDICATE   EXPRESSION   FUNCTION
        |           |           |
    AND/OR/NOT     CASE       LOWER/TRIM
    EQUAL/LIKE     COALESCE   SUM/AVG
    IS NULL/IN     NULLIF     DATE/FUNCTION
        |           |           |
        +-----------+-----------+
                    |
                CriteriaQuery
               /      |      \
           SELECT    WHERE   ORDER BY
                \    GROUP BY   /
                 \   HAVING    /
                  \           /
                     TypedQuery
                         |
                     DATABASE
```

**Core principle:** Criteria API models queries as **typed expression trees**. Use `Predicate` for conditions, `selectCase` for branched decisions, `coalesce` for `NULL` fallbacks, `nullif` for sentinels, and string/numeric/temporal functions whenever business rules genuinely call for them. Whenever combining expressions with `JOIN`s and aggregates, understand how SQL builds rows, handles `NULL`s, and uses indexes. Constructing queries in Java never replaces verifying SQL semantics and performance on a real database.
