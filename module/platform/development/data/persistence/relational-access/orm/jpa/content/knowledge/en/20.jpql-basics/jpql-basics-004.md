# Binding Named and Positional Parameters in JPQL

In Jakarta Persistence (JPA), JPQL (*Jakarta Persistence Query Language*) lets you query **entities and Java attributes** instead of directly writing SQL table and column names. When a query needs request-varying inputs — customer ID, order status, start time, minimum price — you should not concatenate user-supplied values directly into the query string. The standard approach is to **declare parameters in JPQL and pass values via `setParameter(...)`**.

There are two main forms:

```jpql
-- Named parameters
SELECT o FROM PurchaseOrder o
WHERE o.status = :status
  AND o.totalAmount >= :minimumTotal
```

```jpql
-- Positional parameters
SELECT o FROM PurchaseOrder o
WHERE o.status = ?1
  AND o.totalAmount >= ?2
```

Correspondingly in Java:

```java
// Named
query.setParameter("status", OrderStatus.PAID);
query.setParameter("minimumTotal", new BigDecimal("100000.00"));

// Positional: 1-based numbering, not 0
query.setParameter(1, OrderStatus.PAID);
query.setParameter(2, new BigDecimal("100000.00"));
```

Both approaches solve the same problem: **separating query structure from data values**. The primary differences lie in how parameters are identified and in code readability/maintainability.

> **Easy rule to remember:** In JPQL, `:status` is bound via `setParameter("status", value)`, whereas `?1` is bound via `setParameter(1, value)`. Do not include the `:` inside the name passed to `setParameter`, positional numbering starts at **1**, and do not mix both parameter styles in the same JPQL query.

This lesson belongs to the **JPQL Basics** chapter of the **Data Persistence Relational Access ORM JPA** module. It covers basic syntax, data types, repeated parameters, `IN`, `LIKE`, `NULL`, dynamic queries, Spring Data JPA, Criteria API, SQL injection prevention, and common pitfalls.

## 1. JPQL Queries Entities, Not Tables

Suppose the system has a `PurchaseOrder` entity with attributes:

- `id`: order ID.
- `orderCode`: order code.
- `status`: status enum.
- `totalAmount`: total amount.
- `createdAt`: creation timestamp.
- `customer`: `@ManyToOne` relationship to `Customer`.

An abbreviated declaration:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {}

    // Constructors, domain methods, and getters omitted.
}
```

And:

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

The `Customer` entity has a `Long` ID, mapped with `@Entity` and `@Id`:

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Customer() {}
}
```

When writing JPQL:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.orderCode = :orderCode
```

we use the **entity name `PurchaseOrder`** and **attribute name `orderCode`**, not SQL names like `purchase_orders.order_code`. The JPA provider translates JPQL into SQL based on the mapping.

### Differences Between JPQL and SQL

| In JPQL | In Typical SQL |
|---|---|
| `PurchaseOrder` | `purchase_orders` |
| `o.orderCode` | `o.order_code` |
| `o.customer.id` | Often realized via `customer_id` or a JOIN depending on query/provider |
| `:orderCode` | JDBC placeholder matching dialect/driver |
| `?1` | Positional JPQL parameter translated by the provider into appropriate bind mechanism |

**Parameters only substitute values.** They do not alter mapping-based entity querying, nor do they replace entity names, attribute names, or JPQL operators.

## 2. Why Bind Parameters?

An approach to avoid:

```java
String jpql =
    "select o from PurchaseOrder o " +
    "where o.orderCode = '" + requestedCode + "'";

List<PurchaseOrder> orders =
    entityManager.createQuery(jpql, PurchaseOrder.class)
                 .getResultList();
```

This snippet concatenates input directly into query syntax. It causes several issues:

1. **Injection:** input data can become part of the query syntax if concatenated unsafely.
2. **Special characters:** an order code containing a single quote can break syntax.
3. **Data types:** numbers, enums, and timestamps can be formatted improperly as strings.
4. **Maintainability:** as conditions grow, code must manually handle quotes, escaping, and formatting.
5. **Optimization:** bind parameters can help the database/provider reuse statement structures, depending on the system.

Parameterized approach:

```java
String jpql =
    "select o from PurchaseOrder o " +
    "where o.orderCode = :orderCode";

List<PurchaseOrder> orders = entityManager
    .createQuery(jpql, PurchaseOrder.class)
    .setParameter("orderCode", requestedCode)
    .getResultList();
```

Here `requestedCode` is a parameter **value**, never treated as new JPQL code.

Parameter binding is not the only security mechanism: the application still needs authentication, authorization, tenant data isolation, validation, dynamic query control, and transaction management.

## 3. Named Parameters: `:parameterName`

A **named parameter** begins with a colon `:` in JPQL, followed by a valid identifier.

Example:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :status
```

Java:

```java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status",
    PurchaseOrder.class
);

query.setParameter("status", OrderStatus.PAID);

List<PurchaseOrder> result = query.getResultList();
```

Part by part:

- `:status` in the JPQL string is the **placeholder receiving the value**.
- `setParameter("status", ...)` looks up the parameter **named `status`**, without the `:`.
- `OrderStatus.PAID` is the Java value passed in.
- `getResultList()` executes the query to fetch the result list.

### Two Conditions with Two Names

```java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status " +
    "and o.totalAmount >= :minimumTotal",
    PurchaseOrder.class
);

query.setParameter("status", OrderStatus.PAID);
query.setParameter(
    "minimumTotal",
    new BigDecimal("100000.00")
);

List<PurchaseOrder> orders = query.getResultList();
```

Naming parameters by business meaning makes queries with multiple conditions easier to read than numeric positions.

### Reading the Code Properly

```text
JPQL: WHERE o.status = :status
                      └─────┐
Java: setParameter("status", OrderStatus.PAID)
                    └───────┘
```

Names must match the declared parameters. `"status"` is not `"orderStatus"`.

### Do Not Include the Colon in the Java Call

Incorrect:

```java
query.setParameter(":status", OrderStatus.PAID);
```

Correct:

```java
query.setParameter("status", OrderStatus.PAID);
```

The `:` is a **JPQL syntax marker**; the `setParameter(String name, ...)` API expects the bare name.

## 4. Positional Parameters: `?1`, `?2`, ...

**Positional parameters** use a question mark and a positive integer index in JPQL:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = ?1
  AND o.totalAmount >= ?2
```

Java:

```java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = ?1 " +
    "and o.totalAmount >= ?2",
    PurchaseOrder.class
);

query.setParameter(1, OrderStatus.PAID);
query.setParameter(2, new BigDecimal("100000.00"));

List<PurchaseOrder> orders = query.getResultList();
```

**JPQL positional parameters are numbered starting from 1.**

| JPQL Syntax | Corresponding Call |
|---|---|
| `?1` | `setParameter(1, value)` |
| `?2` | `setParameter(2, value)` |
| `?3` | `setParameter(3, value)` |

Do not write `?0` for the first parameter in JPQL. Java collections use 0-based indexing, but that does not apply to JPQL positional parameters.

### Position Numbers Matter, Not `setParameter` Call Order

```java
query.setParameter(2, new BigDecimal("100000.00"));
query.setParameter(1, OrderStatus.PAID);
```

This still binds properly if the query uses `?1` for `status` and `?2` for `minimumTotal`. The order of *Java calls* does not have to match the order parameters appear in the string, as long as each value is bound to the correct parameter ID.

Number parameters sequentially starting from 1 in order of appearance for readability and fewer mistakes. Do not rely on bare `?` placeholders common in JDBC when writing portable JPQL:

```java
// Do not use bare ? as a JPQL positional parameter.
"select o from PurchaseOrder o where o.status = ?"
```

The proper notation for the first parameter is `?1`.

## 5. Comparing Named and Positional Parameters

| Criterion | Named | Positional |
|---|---|---|
| JPQL syntax | `:status` | `?1` |
| Java binding | `setParameter("status", value)` | `setParameter(1, value)` |
| Readability in long queries | Usually better | Must remember what each number means |
| Adding a condition at the start | Minimal impact on existing names | Easy to require renumbering if keeping sequential order |
| Reusing the same parameter | Repeat `:keyword`, bind once | Repeat `?1`, bind once |
| Common error risk | Typos in name, wrong casing | Index mismatch, 0-based indexing mistake |
| Best suited for | Multi-condition queries, long-lived code | Short queries, simple repository methods |
| Injection protection for values | Yes | Yes |
| Portability in JPQL | Yes | Yes, with valid position numbers |

**Neither style is inherently faster just because of syntax.** The provider handles binding and translates the query to SQL; performance depends on query plans, indexes, data, fetching, database, and caching far more than whether `:status` or `?1` is used.

In most business code with multiple conditions, prefer **named parameters** for clarity.

## 6. Do Not Mix Named and Positional Parameters in the Same JPQL

Do not write:

```jpql
SELECT o FROM PurchaseOrder o
WHERE o.status = :status
  AND o.totalAmount >= ?1
```

Within a single JPQL query, choose **one parameter style**. JPA specifies that named and positional parameters must not be mixed in the same query.

Two valid versions:

```jpql
SELECT o FROM PurchaseOrder o
WHERE o.status = :status
  AND o.totalAmount >= :minimumTotal
```

or:

```jpql
SELECT o FROM PurchaseOrder o
WHERE o.status = ?1
  AND o.totalAmount >= ?2
```

The fact that a specific provider might accept certain extensions is no reason to depend on non-portable behavior.

## 7. Named Parameters Can Appear Multiple Times

Suppose you need to find orders whose code matches a keyword or whose customer display name matches that keyword:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.orderCode = :keyword
   OR c.displayName = :keyword
```

Even though `:keyword` appears twice, code only needs to bind one value:

```java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "join o.customer c " +
    "where o.orderCode = :keyword " +
    "or c.displayName = :keyword",
    PurchaseOrder.class
);

query.setParameter("keyword", keyword);
```

Every occurrence of `:keyword` in the query receives the **same value**. If two conditions require different values, use two distinct names:

```jpql
WHERE o.orderCode = :orderCode
   OR c.displayName = :customerName
```

Similarly, a positional parameter `?1` can appear multiple times to share a value. This is why each parameter should have a clear meaning rather than reusing numbers/names arbitrarily.

## 8. Parameter Types Are Checked Against the Mapping

A JPQL parameter is not merely a text-substitution snippet. The provider uses the Java value together with mapping metadata and expression context to bind the appropriate SQL type.

For example, `o.totalAmount` has type `BigDecimal`:

```java
query.setParameter(
    "minimumTotal",
    new BigDecimal("500000.00")
);
```

Do not default to passing a `String`:

```java
query.setParameter("minimumTotal", "500000.00"); // Prone to type mismatch.
```

Some databases perform implicit casts, but portable code should pass values compatible with the expected property/parameter type.

Examples:

| JPA Property | Typical Java Type to Bind | Example |
|---|---|---|
| `Long id` | `Long` | `42L` |
| `String orderCode` | `String` | `"PO-1001"` |
| `BigDecimal totalAmount` | `BigDecimal` | `new BigDecimal("99000.00")` |
| `OrderStatus status` | `OrderStatus` | `OrderStatus.PAID` |
| `LocalDate date` | `LocalDate` | `LocalDate.of(2026, 1, 1)` |
| `LocalDateTime createdAt` | `LocalDateTime` | `LocalDateTime.of(2026, 1, 1, 0, 0)` |
| `Customer customer` | `Customer` entity reference | `entityManager.getReference(Customer.class, id)` |

A JPA provider may detect a type mismatch when `setParameter` is called, during query execution, or during JDBC/database binding; exceptions and timing vary across implementations.

## 9. Enum Parameters: Pass the Enum, Not an Arbitrary String

Entity:

```java
@Enumerated(EnumType.STRING)
@Column(name = "status", nullable = false)
private OrderStatus status;
```

JPQL:

```jpql
SELECT o FROM PurchaseOrder o WHERE o.status = :status
```

Java:

```java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o where o.status = :status",
    PurchaseOrder.class
);

query.setParameter("status", OrderStatus.PAID);
```

Do not write:

```java
query.setParameter("status", "PAID");
```

simply because the database stores the enum as a string. **The entity property has type `OrderStatus`**; the `EnumType.STRING` mapping tells JPA how to persist enum values to the SQL column.

If receiving a status string from a request, parse/validate it into the enum **before binding**:

```java
OrderStatus status;

try {
    status = OrderStatus.valueOf(requestStatus);
} catch (IllegalArgumentException ex) {
    throw new IllegalArgumentException("Invalid order status", ex);
}

query.setParameter("status", status);
```

Handle `null` inputs and case-sensitivity rules according to your API contract; `valueOf` requires the exact enum constant name by default.

## 10. Date and Time Parameters

Given the attribute:

```java
@Column(name = "created_at", nullable = false)
private LocalDateTime createdAt;
```

you can query a time range:

```java
LocalDateTime from =
    LocalDateTime.of(2026, 1, 1, 0, 0);

LocalDateTime to =
    LocalDateTime.of(2026, 2, 1, 0, 0);

TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.createdAt >= :from " +
    "and o.createdAt < :to",
    PurchaseOrder.class
);

query.setParameter("from", from);
query.setParameter("to", to);
```

Using a **[from, to)** interval (inclusive start, exclusive end) lets you partition adjacent intervals without needing end-of-day timestamps like `23:59:59.999` that depend on precision.

### `java.time` and `@Temporal`

In JPA versions supporting Java Time (since JPA 2.2), `LocalDate`, `LocalDateTime`, `LocalTime`, and other supported types can be bound directly according to the mapping. **Do not put `@Temporal` on `LocalDateTime`.**

With legacy `java.util.Date` or `Calendar`, JPA provides `setParameter` overloads accepting `TemporalType` to specify precision:

```java
java.util.Date legacyFrom = ...;

query.setParameter(
    "legacyFrom",
    legacyFrom,
    TemporalType.TIMESTAMP
);
```

This snippet only illustrates the overload for parameters whose corresponding property is a legacy date/time type. Do not arbitrarily mix `java.util.Date` with `LocalDateTime` while ignoring the mapping type.

### Timezone Concerns

`LocalDateTime` carries no timezone or offset. If the system receives timestamps in the user's timezone and stores them in UTC, the application must establish a clear conversion policy before binding parameters.

Correct type binding alone does not fix "wrong date filter" bugs caused by timezones, column precision, or business rules. Maintain consistency across the API, domain, JDBC mapping, and database.

## 11. Binding Parameters for Entity Associations

JPQL lets you compare an association directly with an identifiable entity:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.customer = :customer
```

Java:

```java
Customer customer = entityManager.getReference(
    Customer.class, customerId
);

List<PurchaseOrder> orders = entityManager
    .createQuery(
        "select o from PurchaseOrder o " +
        "where o.customer = :customer",
        PurchaseOrder.class
    )
    .setParameter("customer", customer)
    .getResultList();
```

The provider can use the ID of the entity reference for foreign-key comparison without needing to load all `Customer` attributes, depending on the mapping and implementation.

If you already have the ID and do not need an entity object, another option is comparing the ID path:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.customer.id = :customerId
```

Java:

```java
query.setParameter("customerId", customerId);
```

Both approaches have clear semantics, but different parameter types:

- `o.customer = :customer` -> binds `Customer`.
- `o.customer.id = :customerId` -> binds an ID, e.g., `Long`.

Do not bind `Long` to `:customer` when the expression expects an entity, or pass `Customer` to `:customerId` when the expression expects a `Long`.

### `getReference()` Is Not an Existence Check

If you use:

```java
Customer reference =
    entityManager.getReference(Customer.class, customerId);
```

the reference does not guarantee that the `Customer` row actually exists. In a query only filtering by FK, if the ID does not exist, the result is simply empty; in write operations creating a relationship, the database FK still enforces integrity.

When business logic needs to verify that a customer exists or is `ACTIVE`, use `find` or an appropriate query.

## 12. Parameters for `IN`: Passing a Set of Values

A common scenario is fetching multiple orders by a list of IDs:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.id IN :ids
```

Java:

```java
List<Long> ids = List.of(101L, 102L, 103L);

TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.id in :ids",
    PurchaseOrder.class
);

query.setParameter("ids", ids);

List<PurchaseOrder> result = query.getResultList();
```

Named parameter `:ids` accepts a **collection** for the `IN` expression. The provider handles the value list according to its supported strategy, typically expanding it into a set of SQL bind markers.

With a positional parameter:

```java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o where o.id in ?1",
    PurchaseOrder.class
);
query.setParameter(1, ids);
```

Syntax with or without parentheses around a collection-valued parameter can vary across JPQL/HQL variants and native SQL; use the JPA syntax supported by your target provider. Avoid confusing JPQL's collection-valued binding mechanism with a single placeholder in native JDBC SQL.

### Do Not Pass an ID List as a Single String

Incorrect:

```java
query.setParameter("ids", "101,102,103");
```

If JPQL expects a collection of `Long` values, that string is **not** a valid `Long` collection. The right way is:

```java
query.setParameter("ids", List.of(101L, 102L, 103L));
```

### An Empty List Is a Special Case

An empty `ids` list:

```java
List<Long> ids = List.of();
```

is not guaranteed to produce valid SQL when bound to `IN` across all JPA providers and databases. Some providers apply special rewrites, while others may generate incompatible syntax or throw an error.

If the business semantics are "no IDs requested," handle it immediately in the service:

```java
public List<PurchaseOrder> findByIds(List<Long> ids) {
    if (ids == null || ids.isEmpty()) {
        return List.of();
    }

    return entityManager.createQuery(
        "select o from PurchaseOrder o where o.id in :ids",
        PurchaseOrder.class
    )
    .setParameter("ids", ids)
    .getResultList();
}
```

For `NOT IN`, an empty list has different semantics ("exclude no IDs"), so the appropriate solution is usually **omitting the filter condition** rather than returning an empty list. Decide based on business meaning.

### Very Large Lists

When `ids` contains tens of thousands of elements, the expanded SQL bind markers may become too long or exceed database parameter/IN-list limits. Consider batching within DBMS limits, storing IDs in a temporary table, joining against a data table, or redesigning the query API. A collection parameter does not automatically solve the performance problem of huge IN-lists.

## 13. `LIKE` Parameters and Wildcards

JPQL supports `LIKE` for strings similarly to SQL:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.orderCode LIKE :pattern
```

Java:

```java
String userInput = "PO-";

TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.orderCode like :pattern",
    PurchaseOrder.class
);

query.setParameter("pattern", userInput + "%");
```

Here, the `%` character is inside the **bound value** and acts as a `LIKE` wildcard. This is safer than concatenating user strings directly into JPQL.

| LIKE Character | Common Meaning |
|---|---|
| `%` | Zero or more characters |
| `_` | Exactly one character |
| `\` or declared escape character | Escaping behavior depends on `ESCAPE` syntax and dialect |

**Parameter binding prevents query syntax injection, but does not automatically escape `LIKE` wildcards.**

### When Searching for Literals Containing `%` or `_`

If a user searches for `%` as an "actual percent sign," it must be escaped. For example, choose `!` as the escape character:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.orderCode LIKE :pattern ESCAPE '!'
```

Helper code:

```java
private static String escapeLike(String raw) {
    return raw.replace("!", "!!")
              .replace("%", "!%")
              .replace("_", "!_");
}
```

Binding:

```java
String pattern = "%" + escapeLike(userInput.trim()) + "%";

TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.orderCode like :pattern escape '!'",
    PurchaseOrder.class
);

query.setParameter("pattern", pattern);
```

This escaping works because the query declares `ESCAPE '!'`. If you change the escape character in JPQL, update the helper accordingly.

### Case-Insensitive Search

A portable approach at the JPQL semantic level:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE LOWER(o.orderCode) LIKE :pattern ESCAPE '!'
```

Java:

```java
String input = escapeLike(
    userInput.toLowerCase(Locale.ROOT)
);
query.setParameter("pattern", "%" + input + "%");
```

This can reduce regular index usability because `LOWER` wraps the column; databases offer case-insensitive collations, functional indexes, or dedicated full-text search. Choose a technique suited to search requirements and actual data.

**Parameters always represent string values.** Do not use `:pattern` in place of SQL syntax fragments such as `LIKE`, `LOWER`, or `ORDER BY`.

## 14. `NULL` Parameters: `= NULL` Is Not `IS NULL`

A common logic mistake:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.orderCode = :code
```

with:

```java
query.setParameter("code", null);
```

In SQL's three-valued logic, ordinary comparisons with `NULL` do not evaluate to `TRUE`. A condition like `column = NULL` does not select rows with `NULL` the way `IS NULL` does.

If you want to filter rows where a nullable attribute is `NULL`, write:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.customer IS NULL
```

In this example, `customer` is required, so the illustrative query will not return valid rows; with a nullable relationship like `salesAgent`, `o.salesAgent IS NULL` is a realistic scenario.

### Optional Conditions from Requests

Suppose the `status` filter may be absent. There are two strategies.

**Strategy A: Choose JPQL Semantically**

```java
public List<PurchaseOrder> findOrders(OrderStatus status) {
    String jpql = "select o from PurchaseOrder o";

    if (status != null) {
        jpql += " where o.status = :status";
    }

    TypedQuery<PurchaseOrder> query =
        entityManager.createQuery(jpql, PurchaseOrder.class);

    if (status != null) {
        query.setParameter("status", status);
    }

    return query.getResultList();
}
```

This keeps the query free of the condition when `status` is null and avoids forcing the database to infer types for a `NULL` placeholder.

**Strategy B: OR Condition with Null Parameter**

```jpql
SELECT o
FROM PurchaseOrder o
WHERE (:status IS NULL OR o.status = :status)
```

and:

```java
query.setParameter("status", status);
```

Approach B is sometimes convenient, but can run into `NULL` type inference issues on certain databases/drivers, affecting query plans and index usage. With multiple optional conditions, controlled JPQL construction or the Criteria API is usually easier to optimize.

### Repeated Parameter in OR

In:

```jpql
WHERE (:status IS NULL OR o.status = :status)
```

`:status` is **a single named parameter** even though it appears twice. Only one call to `setParameter("status", status)` is needed.

## 15. Comparing a Value Range

A total amount range condition:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount BETWEEN :fromAmount AND :toAmount
```

Java:

```java
BigDecimal from = new BigDecimal("100000.00");
BigDecimal to = new BigDecimal("500000.00");

if (from.compareTo(to) > 0) {
    throw new IllegalArgumentException("Invalid amount range");
}

List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.totalAmount between :fromAmount and :toAmount",
    PurchaseOrder.class
)
.setParameter("fromAmount", from)
.setParameter("toAmount", to)
.getResultList();
```

`BETWEEN` is inclusive of both boundaries. For timestamps or boundary-based pagination, `>= :from` and `< :to` is often better to avoid boundary overlap; for monetary amounts, choose according to business rules.

Switching to positional parameters:

```jpql
WHERE o.totalAmount BETWEEN ?1 AND ?2
```

and:

```java
query.setParameter(1, from);
query.setParameter(2, to);
```

If you swap the order of those two `setParameter` calls, the query has no syntax error yet returns wrong results — a classic example of the drawback of positional parameters in long queries.

## 16. `TypedQuery` and `Query`: Same Binding, Different Result Typing

JPA APIs include:

- `TypedQuery<T>`: knows the result type, such as `PurchaseOrder` or `Long`.
- `Query`: general query type, often used for bulk update/delete or dynamic result cases.

Typed query example:

```java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o where o.status = :status",
    PurchaseOrder.class
);

query.setParameter("status", OrderStatus.NEW);
List<PurchaseOrder> result = query.getResultList();
```

`COUNT` example:

```java
TypedQuery<Long> countQuery = entityManager.createQuery(
    "select count(o) from PurchaseOrder o " +
    "where o.status = :status",
    Long.class
);

Long count = countQuery
    .setParameter("status", OrderStatus.PAID)
    .getSingleResult();
```

Bulk update example:

```java
Query updateQuery = entityManager.createQuery(
    "update PurchaseOrder o " +
    "set o.status = :newStatus " +
    "where o.status = :oldStatus"
);

updateQuery.setParameter("newStatus", OrderStatus.CANCELLED);
updateQuery.setParameter("oldStatus", OrderStatus.NEW);

int affected = updateQuery.executeUpdate();
```

For bulk JPQL update/delete, code needs an appropriate transaction. Bulk operations typically **bypass synchronizing individual managed entities via dirty checking and lifecycle callbacks**, and can leave the persistence context holding entities with stale state. Do not treat them as an exact equivalent to modifying managed entities.

Commonality: named/positional parameters are still bound using `setParameter`.

## 17. `getResultList()`, `getSingleResult()`, and Parameters

Example looking up a unique order code:

```java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.orderCode = :code",
    PurchaseOrder.class
);

query.setParameter("code", requestedCode);
```

You can call:

```java
List<PurchaseOrder> matches = query.getResultList();
```

or:

```java
PurchaseOrder order = query.getSingleResult();
```

Differences:

- `getResultList()` returns a list, possibly empty.
- `getSingleResult()` normally throws `NoResultException` if no results exist.
- `getSingleResult()` throws `NonUniqueResultException` if more than one result exists per its contract.
- Having no results is **different** from a parameter binding error or database failure.
- Depending on the JPA version, additional single-result APIs with different semantics may exist; check your framework.

If the goal is "get at most one order to display," you can write:

```java
List<PurchaseOrder> matches = query
    .setMaxResults(1)
    .getResultList();

PurchaseOrder first = matches.isEmpty()
    ? null
    : matches.get(0);
```

However, when business logic mandates uniqueness, you need a **UNIQUE constraint in the database** rather than simply limiting the query to one row to hide duplicate data.

## 18. Pagination Is Not Binding `LIMIT` in JPQL

Example fetching paid orders for a result page:

```java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status " +
    "order by o.createdAt desc, o.id desc",
    PurchaseOrder.class
);

query.setParameter("status", OrderStatus.PAID);
query.setFirstResult(20);
query.setMaxResults(10);

List<PurchaseOrder> orders = query.getResultList();
```

Meaning: skip the first 20 results and take up to the next 10 results.

JPA provides `setFirstResult(...)` and `setMaxResults(...)` for portable pagination rather than assuming JPQL supports native SQL syntax:

```sql
LIMIT :limit OFFSET :offset
```

The exact SQL syntax is determined by the dialect/provider. Stable `ORDER BY` (with `id` added as a tie-breaker in the example) is required if you want predictable paginated results.

### Validating Pagination Inputs

```java
if (page < 0 || pageSize <= 0 || pageSize > 100) {
    throw new IllegalArgumentException("Invalid page");
}

int firstResult = Math.multiplyExact(page, pageSize);
query.setFirstResult(firstResult);
query.setMaxResults(pageSize);
```

This is API validation, independent of named/positional parameters. Do not rely on parameter binding alone to prevent requests for overly large result sets.

## 19. Cannot Bind Column Names, Entity Names, or JPQL Fragments

An important misconception:

```jpql
SELECT o
FROM PurchaseOrder o
ORDER BY :sortColumn
```

with:

```java
query.setParameter("sortColumn", "createdAt");
```

does not turn `:sortColumn` into the attribute name `o.createdAt`. **Parameters represent values, not identifier syntax.** Depending on the provider, this query may be rejected or interpreted as ordering by a constant expression/value, failing to achieve dynamic sorting by field name.

Similarly, you cannot write:

```jpql
SELECT o FROM :entityName o
```

and bind an entity name. Entity names, properties, joins, and operators must be part of the fixed JPQL syntax.

### Dynamic Sorting via Whitelist

If users are allowed to sort by code or creation timestamp:

```java
String orderBy = switch (sortField) {
    case "code" -> "o.orderCode";
    case "createdAt" -> "o.createdAt";
    case "amount" -> "o.totalAmount";
    default -> throw new IllegalArgumentException(
        "Unsupported sort field"
    );
};

String direction = descending ? "desc" : "asc";

String jpql =
    "select o from PurchaseOrder o " +
    "where o.status = :status " +
    "order by " + orderBy + " " + direction + ", o.id asc";

TypedQuery<PurchaseOrder> query =
    entityManager.createQuery(jpql, PurchaseOrder.class);

query.setParameter("status", status);
```

This approach only concatenates **hardcoded, whitelisted syntax fragments**, never unvalidated field-name strings from the request.

For complex dynamic queries, using the Criteria API or Spring Data `Sort` with proper property validation can be easier to maintain.

## 20. Named Queries: Query Name vs. Parameter Name

JPA lets you declare `@NamedQuery`:

```java
@Entity
@NamedQuery(
    name = "PurchaseOrder.byStatus",
    query = "select o from PurchaseOrder o " +
            "where o.status = :status"
)
public class PurchaseOrder {
    // Fields and mapping as in the previous example.
}
```

There are **two kinds of names** here:

- `PurchaseOrder.byStatus`: the name of the **predefined query**.
- `status` in `:status`: the name of the **data parameter**.

Usage:

```java
TypedQuery<PurchaseOrder> query =
    entityManager.createNamedQuery(
        "PurchaseOrder.byStatus",
        PurchaseOrder.class
    );

query.setParameter("status", OrderStatus.NEW);

List<PurchaseOrder> result = query.getResultList();
```

Do not write:

```java
query.setParameter("PurchaseOrder.byStatus", OrderStatus.NEW);
```

because the named query's name is not a parameter name.

Named queries may be parsed/validated by the provider at startup depending on version and configuration; that does not alter runtime parameter binding rules.

## 21. Spring Data JPA: `@Query` with Named Parameters

When using Spring Data JPA:

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.math.BigDecimal;
import java.util.List;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        select o
        from PurchaseOrder o
        where o.status = :status
          and o.totalAmount >= :minimumTotal
        """)
    List<PurchaseOrder> findOrders(
        @Param("status") OrderStatus status,
        @Param("minimumTotal") BigDecimal minimumTotal
    );
}
```

In this example:

- `:status` in JPQL binds to the method argument annotated with `@Param("status")`.
- `:minimumTotal` similarly binds to `@Param("minimumTotal")`.
- `@Param` is a **Spring Data** annotation, not `jakarta.persistence.Parameter`.
- Spring Data performs binding onto the JPA query when the repository method is called.

Invocation:

```java
List<PurchaseOrder> orders = repository.findOrders(
    OrderStatus.PAID,
    new BigDecimal("100000.00")
);
```

### Can `@Param` Be Omitted?

Some Spring Data JPA versions/configurations support resolving method parameter names from Java bytecode metadata when compiled with `-parameters`. However, to avoid depending on compiler flags, **explicitly writing `@Param` is the clearest choice**.

The name inside `@Param` must match the placeholder in JPQL without the `:`.

## 22. Spring Data JPA: `@Query` with Positional Parameters

The same query can use positions:

```java
@Query("""
    select o from PurchaseOrder o
    where o.status = ?1
      and o.totalAmount >= ?2
    """)
List<PurchaseOrder> findOrders(
    OrderStatus status,
    BigDecimal minimumTotal
);
```

`?1` binds to the **first argument of the repository method**, `?2` to the **second argument**.

This is concise for simple queries. However, when a method has multiple arguments of the same type or its argument order changes, it is easy to bind the wrong value.

Example:

```java
@Query("""
    select o from PurchaseOrder o
    where o.totalAmount between ?1 and ?2
    """)
List<PurchaseOrder> betweenAmounts(
    BigDecimal minimum,
    BigDecimal maximum
);
```

If you swap the argument order and forget to update the JPQL, the code will still compile yet produce wrong results. Named parameters make the relationship between parameters and meaning clearer.

### Native Queries Differ from JPQL

In Spring Data:

```java
@Query(
    value = "select * from purchase_orders where order_code = :code",
    nativeQuery = true
)
List<PurchaseOrder> findNativeByCode(@Param("code") String code);
```

This is **native SQL** because `nativeQuery = true`, so it uses SQL table and column names. Parameter syntax may be supported by Spring Data/provider, but collection binding, database-specific types, and native expressions do not behave identically to portable JPQL.

Do not flip `nativeQuery = true` just to "fix" a JPQL query whose entity/property name was mistyped.

## 23. `@Query` Updating Data with `@Modifying`

Spring Data JPA requires marking data-modifying queries:

```java
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

@Modifying
@Query("""
    update PurchaseOrder o
    set o.status = :newStatus
    where o.status = :oldStatus
    """)
int replaceStatus(
    @Param("oldStatus") OrderStatus oldStatus,
    @Param("newStatus") OrderStatus newStatus
);
```

The call must execute inside an appropriate transaction, typically provided by the service:

```java
@Transactional
public int cancelNewOrders() {
    return repository.replaceStatus(
        OrderStatus.NEW,
        OrderStatus.CANCELLED
    );
}
```

Remember:

- Parameter binding in `UPDATE` works the same as in `SELECT` queries.
- `executeUpdate()`/return value indicates the affected row count as reported by the provider.
- Bulk updates may bypass dirty checking for individual managed entities and do not automatically update instances already in the persistence context.
- If the entity has `@Version`, bulk JPQL does not automatically perform the same version management as updating individual entities.
- If currently managed state needs updating, consider modifying the entity and flushing instead of a bulk update.

The main focus of this lesson remains **binding data properly**; choosing a bulk update depends on entity lifecycle and consistency requirements.

## 24. Criteria API: Parameters Declared as `ParameterExpression` Objects

When JPQL needs many dynamic conditions, the Criteria API can express the query using Java types rather than string concatenation.

Example filtering by status:

```java
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.ParameterExpression;
import jakarta.persistence.criteria.Root;

CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

ParameterExpression<OrderStatus> statusParam =
    cb.parameter(OrderStatus.class, "status");

cq.select(order)
  .where(cb.equal(order.get("status"), statusParam));

TypedQuery<PurchaseOrder> query =
    entityManager.createQuery(cq);

query.setParameter("status", OrderStatus.PAID);

List<PurchaseOrder> results = query.getResultList();
```

Or bind via the `ParameterExpression` object directly:

```java
query.setParameter(statusParam, OrderStatus.PAID);
```

This is still **parameter binding**: the query describes the expression, and data is passed separately.

With a properly generated static metamodel, `order.get("status")` can be replaced with a more type-safe attribute reference, reducing field-renaming errors.

### When Is Criteria Advantageous?

- Many optional conditions.
- Adding a predicate only when the corresponding parameter has a value.
- Building queries from filter objects.
- Using `CriteriaBuilder` instead of complex JPQL string concatenation.
- Integrating Specifications in Spring Data JPA.

Criteria does not eliminate the need for validation, authorization, indexes, fetch plans, or controlling overly broad queries.

## 25. Dynamic Queries: Only Create Placeholders for Present Conditions

Suppose a search form allows filtering by:

- `status`: nullable.
- `minimumTotal`: nullable.
- `customerId`: nullable.

You can build the query based on provided conditions:

```java
public List<PurchaseOrder> search(
        OrderStatus status,
        BigDecimal minimumTotal,
        Long customerId) {

    StringBuilder jpql = new StringBuilder(
        "select o from PurchaseOrder o where 1 = 1"
    );

    if (status != null) {
        jpql.append(" and o.status = :status");
    }
    if (minimumTotal != null) {
        jpql.append(" and o.totalAmount >= :minimumTotal");
    }
    if (customerId != null) {
        jpql.append(" and o.customer.id = :customerId");
    }

    jpql.append(" order by o.createdAt desc, o.id desc");

    TypedQuery<PurchaseOrder> query =
        entityManager.createQuery(
            jpql.toString(), PurchaseOrder.class
        );

    if (status != null) {
        query.setParameter("status", status);
    }
    if (minimumTotal != null) {
        query.setParameter("minimumTotal", minimumTotal);
    }
    if (customerId != null) {
        query.setParameter("customerId", customerId);
    }

    query.setMaxResults(100);
    return query.getResultList();
}
```

This code **only concatenates fixed, controlled JPQL fragments**. It never concatenates the values of `status`, `customerId`, or `minimumTotal` into the string.

Advantage: avoids binding null for unused conditions; query plans can be easier to optimize than a chain of OR-NULL predicates.

Disadvantage: with many nested AND/OR groups and JOINs, manual string appending becomes error-prone with parentheses or aliases. As complexity increases, the Criteria API or a constrained query builder is worth considering.

## 26. Parameters with Counting, HAVING, and Subqueries

Parameter binding is not restricted to simple `WHERE` clauses.

### In `HAVING`

Finding Customers with at least a certain number of orders:

```jpql
SELECT c.id, COUNT(o)
FROM PurchaseOrder o
JOIN o.customer c
GROUP BY c.id
HAVING COUNT(o) >= :minimumOrders
```

Java:

```java
List<Object[]> rows = entityManager.createQuery(
    "select c.id, count(o) " +
    "from PurchaseOrder o join o.customer c " +
    "group by c.id having count(o) >= :minimumOrders",
    Object[].class
)
.setParameter("minimumOrders", 5L)
.getResultList();
```

`COUNT` in JPQL returns a `Long` value; passing `5L` clearly expresses the numeric count semantics.

### In Subqueries

For example, finding orders whose total exceeds the average total of orders in a given status:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.totalAmount > (
    SELECT AVG(x.totalAmount)
    FROM PurchaseOrder x
    WHERE x.status = :referenceStatus
)
```

Bind:

```java
query.setParameter("referenceStatus", OrderStatus.PAID);
```

Parameters inside a subquery are bound just like parameters in the outer query; if the same name is referenced in multiple places within the same query, it refers to the same named parameter.

### In `DELETE`

```jpql
DELETE FROM PurchaseOrder o
WHERE o.status = :status
  AND o.createdAt < :beforeTime
```

The code needs a transaction, `executeUpdate()`, and awareness of bulk delete impacts on managed entities and foreign keys. Parameter names/positions work identically to other examples.

## 27. Accessing Parameter Metadata

JPA provides an API to inspect metadata of parameters accepted by a query:

```java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status",
    PurchaseOrder.class
);

Set<Parameter<?>> parameters = query.getParameters();
```

For queries with named parameters, metadata can provide `getName()`. For positional parameters, it can provide `getPosition()`.

Example:

```java
for (Parameter<?> parameter : query.getParameters()) {
    System.out.println("Name: " + parameter.getName());
    System.out.println("Position: " + parameter.getPosition());
}
```

Meaning:

- Named parameters usually have a name and no position.
- Positional parameters usually have a position and no name.
- The provider may infer types from context or report an unknown type in certain cases.

This API is useful for frameworks and debugging, though in business code you normally bind using known names or positions directly.

### Avoid Using Introspection to Mask Design Issues

If a query is constructed by application code, there is no need to extract all parameter names from metadata and assign an ambiguous value map. For fixed queries, explicit `setParameter` calls express business intent much more clearly.

## 28. Do Not Reuse `Query` Across Threads

An `EntityManager` is not thread-safe under the JPA contract. A `Query` created from an `EntityManager` holds mutable state for bound parameters, pagination, hints, etc., and must not be shared across requests or threads.

Anti-pattern:

```java
// Do not keep a global query instance with mutable bound state:
private static TypedQuery<PurchaseOrder> sharedQuery;
```

Then per request:

```java
sharedQuery.setParameter("status", requestStatus);
return sharedQuery.getResultList();
```

Two requests can overwrite each other's parameters, and the underlying `EntityManager` also suffers concurrency issues.

Correct approach: **create a query object per unit of work** from the appropriate `EntityManager`. To reuse query structure, use JPQL constants, `@NamedQuery`, or repository methods — never a shared mutable `TypedQuery` instance across requests.

## 29. Parameter Syntax Easily Confused with String Literals

Example:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.orderCode = ':code'
```

Here `':code'` is **inside JPQL string quotes**, so it is interpreted as a string literal consisting of the characters `:code`, not as a named parameter.

Correct:

```jpql
WHERE o.orderCode = :code
```

Similarly:

```jpql
WHERE o.orderCode LIKE '%:keyword%'
```

does not bind `:keyword` as intended. You must write:

```jpql
WHERE o.orderCode LIKE :pattern
```

and bind a value containing wildcards:

```java
query.setParameter("pattern", "%" + keyword + "%");
```

If you want to search for literal `%` or `_`, use `ESCAPE` as shown in the previous section.

## 30. Parameter Names Are Case-Sensitive

Example JPQL:

```jpql
WHERE o.status = :orderStatus
```

Correct binding:

```java
query.setParameter("orderStatus", OrderStatus.PAID);
```

Likely errors:

```java
query.setParameter("orderstatus", OrderStatus.PAID);
query.setParameter("OrderStatus", OrderStatus.PAID);
```

Named parameters are identifiers and are generally case-sensitive. Use a consistent convention like `camelCase` and avoid names differing only by case.

Keep **JPQL field names** and **parameter names** accurate. They are two distinct kinds of names:

```jpql
WHERE o.orderCode = :code
```

- `o.orderCode`: Java property, must exist on the entity.
- `code`: parameter name chosen by the query author; may differ from the property name.

## 31. Missing Parameters or Wrong Parameter Names

Suppose the query is:

```jpql
WHERE o.status = :status
  AND o.totalAmount >= :minimumTotal
```

But code only binds:

```java
query.setParameter("status", OrderStatus.PAID);
query.getResultList();
```

Parameter `minimumTotal` has not been bound. The provider will not turn it into `NULL` automatically just because the application forgot to bind it; it typically throws an error for the unbound parameter before or during execution.

Another mistake:

```java
query.setParameter("minTotal", new BigDecimal("100000.00"));
```

when JPQL declares `:minimumTotal`. That parameter name **does not exist**.

Exceptions may be `IllegalArgumentException` or provider-specific such as `QueryParameterException`, depending on the situation and version. Do not write logic that catches only one exception class and assumes all binding errors belong to it.

### How to Avoid

- Keep parameter names close to query declarations or use constants/abstractions when appropriate.
- For conditional queries, only bind a parameter when its corresponding condition was added to the query.
- Use named parameters for multi-condition queries to avoid index mistakes.
- Use repository APIs with explicit `@Param` when working with Spring Data JPA.

## 32. Wrong Data Type and Wrong Parameter Semantics

JPQL:

```jpql
WHERE o.totalAmount >= :minAmount
```

but code does:

```java
query.setParameter("minAmount", OrderStatus.PAID);
```

which passes a value incompatible with the monetary property. The provider may report a type binding/parameter mismatch error.

Similar mistakes:

- Binding `String "2026-01-01"` to `LocalDateTime` without parsing.
- Binding `String "PAID"` to an enum property instead of `OrderStatus.PAID`.
- Binding a `Customer` entity to predicate `o.customer.id = :id`.
- Binding `Long` to predicate `o.customer = :customer`.
- Binding a comma-separated string to `IN :ids` instead of a properly typed collection.
- Binding `null` and using `=` instead of designing a `NULL` condition.

JPA does not guarantee that all type errors are caught immediately at `setParameter()`; errors may appear when the query is compiled, executed, or when the database checks values.

## 33. Checking Actual Results When a Query Has Multiple Parameters

Suppose a query has four conditions:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :status
  AND o.totalAmount >= :minimumTotal
  AND o.createdAt >= :fromTime
  AND o.createdAt < :toTime
ORDER BY o.createdAt DESC
```

If the result is empty, do not immediately blame JPQL syntax or JPA. Possible causes include:

1. Enum `status` was bound with an unexpected value.
2. `minimumTotal` is higher than existing data.
3. Date range does not intersect actual data.
4. `fromTime >= toTime`.
5. API timezone differs from stored data timezone.
6. Query is additionally filtered by tenant/security/provider filters.
7. Data was modified inside the transaction and flush mode affects results.
8. Database does not yet contain the expected rows.

When diagnosing, inspect the **value and type of each parameter** (in a safe environment), predicate semantics, and generated SQL. Never disable parameter binding to concatenate strings for "easier debugging," as that introduces injection risks and formatting bugs.

## 34. SQL Logging and Sensitive Data

With Hibernate 6 in Spring Boot, in development environments you can enable:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

- `org.hibernate.SQL` lets you observe the generated SQL.
- Bind parameter logging shows the JDBC values and types used by the provider.
- Bound values may contain customer info, emails, identifiers, tokens, or financial data.
- Do not enable `TRACE` bind logging indiscriminately in production or uncontrolled shared logs.

Query logs do not prove a transaction committed. A query can be logged inside a rolled-back transaction, or the ORM may flush before a SELECT depending on flush mode.

### Parameters in SQL Logs

A JPQL query:

```jpql
WHERE o.status = :status
```

can translate to SQL like:

```sql
WHERE o.status = ?
```

because Hibernate/JDBC uses positional bind markers. Not seeing `:status` in the SQL log **does not mean the query lost its parameter**: the named JPQL parameter was mapped to a JDBC SQL bind position.

## 35. Performance Impact: Named vs. Positional Is Not the Main Factor

Factors that usually have a much greater impact on performance:

- Indexes on filtered or sorted columns.
- Selectivity of `status`, `customer_id`, `created_at`.
- JOINs and fetch plans.
- Use of `LOWER()`, `LIKE '%keyword%'`, `OR :param IS NULL`.
- Size of `IN` lists.
- Pagination and returned row count.
- Query plans and database statistics.
- JPA/provider caching.
- Data partitioning by tenant, permissions, and workload.

A query with named parameters:

```jpql
WHERE o.customer.id = :customerId
  AND o.createdAt >= :from
```

and its positional equivalent:

```jpql
WHERE o.customer.id = ?1
  AND o.createdAt >= ?2
```

typically translate to SQL with identical conditions. Do not switch to positional parameters hoping the database will run faster.

## 36. Security: Binding Values Is Necessary, Not Sufficient

Parameter binding prevents data from being injected directly into **JPQL syntax** at value positions. However, it does not automatically:

- Authenticate users.
- Authorize access to another user's orders.
- Enforce tenant isolation.
- Bound excessively large result sets.
- Prevent abuse of `LIKE` wildcards causing expensive queries.
- Guarantee client-requested sort field names are safe.
- Protect dynamically constructed queries whose syntax parts are built without validation.

Multi-tenant application example:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.customer.id = :customerId
  AND o.tenantId = :tenantId
```

Here `tenantId` is a property **assumed to exist** in a multi-tenant version of the entity; it is not in the minimal `PurchaseOrder` class at the start of the lesson.

In real implementations, `tenantId` must come from a **trusted authentication context**, not blindly from a `tenantId` field sent by the client. Binding prevents syntax tampering, not a user attempting to query another tenant by supplying an arbitrary ID.

For dynamic `ORDER BY`, whitelist properties and sort directions; never concatenate raw request strings into JPQL syntax.

## 37. Complete Repository Service Example Using Named Parameters

A feature filtering orders by status and total amount:

```java
public record OrderSearchRequest(
    OrderStatus status,
    BigDecimal minimumTotal
) {}
```

Repository:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        select o
        from PurchaseOrder o
        where o.status = :status
          and o.totalAmount >= :minimumTotal
        order by o.createdAt desc, o.id desc
        """)
    List<PurchaseOrder> findByStatusAndAmount(
        @Param("status") OrderStatus status,
        @Param("minimumTotal") BigDecimal minimumTotal
    );
}
```

Service:

```java
@Service
public class OrderSearchService {

    private final PurchaseOrderRepository orders;

    public OrderSearchService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public List<PurchaseOrder> search(OrderSearchRequest request) {
        if (request.status() == null) {
            throw new IllegalArgumentException("Status required");
        }

        BigDecimal minimum = request.minimumTotal();
        if (minimum == null || minimum.signum() < 0) {
            throw new IllegalArgumentException(
                "Minimum total must be nonnegative"
            );
        }

        return orders.findByStatusAndAmount(
            request.status(), minimum
        );
    }
}
```

In REST APIs, it is generally better to return a DTO rather than the entity directly to avoid lazy loading outside transactions and exposing unnecessary fields. Because this service example focuses on parameter binding, it retains the repository's entity return type.

### Equivalent Positional Version

```java
@Query("""
    select o from PurchaseOrder o
    where o.status = ?1
      and o.totalAmount >= ?2
    order by o.createdAt desc, o.id desc
    """)
List<PurchaseOrder> findByStatusAndAmount(
    OrderStatus status,
    BigDecimal minimumTotal
);
```

Note: both are called with the same two Java arguments. When a method has multiple parameters, named parameters tend to reduce maintenance mistakes.

## 38. Common Mistakes

| Symptom | Likely Cause | Fix |
|---|---|---|
| `Could not locate named parameter ...` | Name in `setParameter` does not match `:name` in JPQL | Use exact name without `:`. |
| `Named parameter not bound` | Query executed before binding a parameter | Bind all parameters that appear in the query. |
| Positional parameter `?0` fails | JPQL numbering starts at 1 | Use `?1`, `?2`... |
| Calling `setParameter(0, ...)` | Confused with 0-based Java indexing | Use position 1 for `?1`. |
| Mixing `:status` and `?1` | Mixed two parameter styles | Choose one style per query. |
| Wrong results after changing method args | Positional index no longer matches meaning | Check `?1`/first-arg mapping; consider named parameters. |
| `:status` inside quotes is not bound | It is a string literal | Remove quotes: `= :status`. |
| `LIKE '%:term%'` does not work | Parameter placed inside string literal | Use `LIKE :pattern` and bind wildcards. |
| `%` input for LIKE returns too many rows | Wildcard not escaped for literal search | Use `ESCAPE` and escape user text when literal search is intended. |
| `= :value` with null does not find null rows | SQL NULL requires `IS NULL` | Construct predicate with proper semantics. |
| `IN :ids` with empty list fails | SQL/provider handles empty lists differently | Handle empty case upfront. |
| Binding enum as String causes type error | Property is a Java enum | Bind the typed enum constant. |
| Binding ID to association parameter mismatches | `o.customer = :customer` expects entity | Use entity reference or change predicate to `o.customer.id`. |
| `ORDER BY :field` does not sort by field | Parameters do not replace property names | Whitelist fields and build controlled syntax. |
| `@Query` named parameter not found | `@Param` mismatch or missing compiler metadata | Declare `@Param("...")` explicitly. |
| `@Query` JPQL reports invalid table/column | Used SQL names instead of entity/property | Use `PurchaseOrder` and `o.orderCode`, not table/column names. |
| Native query does not bind collection like JPQL | Provider/native SQL mechanism differs | Check collection binding support for dialect/provider. |
| SQL log only shows `?` instead of `:status` | Provider translates named JPQL parameter to JDBC marker | This is normal behavior. |
| Two requests overwrite each other's parameters | Shared mutable Query/EntityManager across threads | Create queries per transaction/request; do not share Query objects. |
| Newly written rows missing in results | Flush mode/transaction or filter logic | Check flush timing, query, and transaction. |

## 39. Self-Check Questions

**Question 1.** In the query `WHERE o.status = :status`, which call is correct?

```java
// Correct:
query.setParameter("status", OrderStatus.PAID);

// Incorrect because : is included in the name:
query.setParameter(":status", OrderStatus.PAID);
```

**Question 2.** Which index in `setParameter` corresponds to `?1`?

```java
query.setParameter(1, value);
```

Not 0.

**Question 3.** If `:keyword` appears twice in the same query, how many times should it be bound?

Once with `setParameter("keyword", value)` is sufficient, because both places reference the same named parameter.

**Question 4.** Can you bind a property name for `ORDER BY :field`?

Not to dynamically change the sort column. Parameters represent values; field names must be chosen via controlled JPQL syntax, such as a whitelist or Criteria.

**Question 5.** Can you use `setParameter("status", null)` with `o.status = :status` to find rows with `NULL` status?

No. Comparing against SQL `NULL` via `=` does not have the same semantics as `IS NULL`. Choose the appropriate predicate.

**Question 6.** If `o.status` is an `OrderStatus` enum while the database column stores `VARCHAR`, what should you pass?

Pass `OrderStatus.PAID`, because the parameter corresponds to the JPA enum property. The provider handles enum mapping to SQL.

**Question 7.** When `ids` is empty, should you always run the `IN :ids` query?

No, do not rely on provider/database behavior with empty collections. Handle empty-list semantics in the application.

**Question 8.** Do named parameters automatically prevent users from accessing another tenant's orders?

No. Binding only separates values from syntax; authorization and tenant isolation must be designed separately.

## 40. Summary: Choosing Clear and Safe Parameter Binding

For the same requirement "fetch PAID orders with a minimum total of 100,000," there are two versions.

**Named parameters:**

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status " +
    "and o.totalAmount >= :minimumTotal",
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.PAID)
.setParameter("minimumTotal", new BigDecimal("100000.00"))
.getResultList();
```

**Positional parameters:**

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = ?1 " +
    "and o.totalAmount >= ?2",
    PurchaseOrder.class
)
.setParameter(1, OrderStatus.PAID)
.setParameter(2, new BigDecimal("100000.00"))
.getResultList();
```

Keep five principles in mind:

1. **Named parameters use `:name` in JPQL and `setParameter("name", value)` in Java.**
2. **Positional parameters use `?1`, `?2`... and `setParameter(1, value)`, `setParameter(2, value)`...; positions start at 1.**
3. **Do not mix named and positional parameters in the same query.** Named is usually easier to maintain with multiple conditions.
4. **Bind the right types and semantics:** enums, monetary amounts, timestamps, associations, `IN`, `LIKE`, and `NULL` each have their own rules.
5. **Binding only substitutes values, not syntax.** For dynamic identifiers/sorting, use a whitelist or the Criteria API; for user data, always enforce authorization and validation.

Once you clearly understand the difference between `:status` and `?1`, you can write readable JPQL, avoid parameter mismatches, reduce injection risks, support flexible queries, and maintain better control over data access in ORM/JPA applications.
