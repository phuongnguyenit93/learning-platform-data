# Calling Database Functions via FUNCTION and Evaluating Portability in JPQL

In **Jakarta Persistence (JPA)**, JPQL (*Jakarta Persistence Query Language*) lets you query in terms of **entities and Java attributes**, rather than writing table names, column names, and DBMS-specific SQL syntax directly. However, when building real-world applications, you sometimes need a function that the standard JPQL function set does not directly express: stripping Vietnamese diacritics for search, bucketing timestamps by day, processing JSON, normalizing strings using database rules, or executing a specialized calculation.

JPQL provides the **`FUNCTION`** expression to invoke functions supported by the database or provider:

~~~jpql
SELECT c
FROM Customer c
WHERE FUNCTION('unaccent', c.fullName) = :normalizedName
~~~

This is an important extension mechanism, but it must be understood properly: **the `FUNCTION` syntax is part of JPQL; the function name, argument types, return type, and actual runtime behavior may not be portable across databases**.

This lesson belongs to the **Advanced JPQL** chapter of the **Data Persistence Relational Access ORM JPA** topic, focusing on four questions:

1. How to write, pass parameters to, and invoke **SQL functions from JPQL** using `FUNCTION('name', ...)`.
2. How to build the equivalent expression in the **Criteria API** with `CriteriaBuilder.function(...)`.
3. How to determine which parts are **portable** and which depend on the **provider, dialect, or database**.
4. How to structure code, design tests, and optimize queries so that using specialized functions does not become a maintenance-heavy dependency.

## 1. Distinguishing Three Types of Functions in Queries

Before using `FUNCTION`, distinguish between:

| Category | Examples | Invocation | Portability |
| --- | --- | --- | --- |
| Standard JPQL functions/expressions | `LOWER`, `UPPER`, `LENGTH`, `CONCAT`, `ABS`, `CURRENT_TIMESTAMP` | `LOWER(c.email)` | Higher when following the spec and standard mappings |
| Database functions via JPQL `FUNCTION` | PostgreSQL `unaccent`, `date_trunc`; MySQL `date_format` | `FUNCTION('date_trunc', 'day', o.createdAt)` | Depends on database, driver, provider, and configuration |
| SQL functions in native queries | CTEs, JSON/array functions, vendor-specific operators | `SELECT date_trunc('day', created_at) ...` | Directly tied to the SQL dialect |

**First rule:** when standard JPQL already provides the right semantics, prefer the standard function rather than calling the same function via `FUNCTION`.

For example, case-insensitive email lookup written simply:

~~~jpql
SELECT c
FROM Customer c
WHERE LOWER(c.email) = LOWER(:email)
~~~

This is standard JPQL. There is no need for:

~~~jpql
SELECT c
FROM Customer c
WHERE FUNCTION('lower', c.email) = FUNCTION('lower', :email)
~~~

The second form makes the query depend more than necessary on `FUNCTION` handling and type inference, even though many databases have a SQL `lower` function.

### 1.1. "Portable" Does Not Mean Strictly Identical Results on Every Database

Standard JPQL syntax provides an abstraction layer, yet results can still be affected by:

- Collation and string comparison rules.
- Numeric precision and decimal/floating-point types.
- Database rounding rules.
- Time zones, precision, and date/time mappings.
- `NULL` handling or query optimization capabilities.

Therefore, portability should be evaluated across **syntax, data types, semantics, and performance**, not merely by asking "does it run on two databases?".

## 2. FUNCTION Syntax in JPQL

General syntax:

~~~text
FUNCTION('sql_function_name', expression_1, expression_2, ...)
~~~

Simplest form without arguments:

~~~jpql
SELECT FUNCTION('some_database_function')
FROM Customer c
~~~

More common form:

~~~jpql
SELECT FUNCTION('unaccent', c.fullName)
FROM Customer c
~~~

Or a function with multiple arguments:

~~~jpql
SELECT FUNCTION('date_trunc', 'day', o.createdAt)
FROM PurchaseOrder o
~~~

Components:

- `FUNCTION` is a JPQL keyword.
- `'unaccent'` or `'date_trunc'` is the **function name**, written as a string literal in JPQL syntax.
- The arguments following the function name are JPQL expressions: entity fields, parameters, literals, or other expressions.
- The provider translates this expression into SQL matching how it supports the invoked function.
- The database must **actually have a compatible function**, or the provider must be configured with appropriate support.

### 2.1. The Function Name String Is Not a Data Parameter

In JPQL:

~~~jpql
FUNCTION('unaccent', c.fullName)
~~~

`'unaccent'` is a function name fixed in the query structure. Do not assume it can be replaced by a parameter:

~~~jpql
-- Not a portable way to choose a function name dynamically:
FUNCTION(:functionName, c.fullName)
~~~

The `:functionName` parameter in JPQL is a **value**, not a syntactic token that can be substituted with an arbitrary SQL function name.

If the application supports multiple search strategies, choose among **predefined queries** or construct the query from an application-level allowlist of permitted functions. Never pass a client-supplied function name directly into JPQL or SQL.

### 2.2. FUNCTION Is Not a Stored Procedure

`FUNCTION('name', ...)` is a way to use a **function expression inside a query**. It is not equivalent to a standalone stored procedure call.

JPA provides `StoredProcedureQuery` when you want to invoke a stored procedure through a dedicated API. A database may also have value-returning stored functions, but invoking one inside a `SELECT` and handling `OUT` parameters are not the same as calling a stored procedure.

Do not abuse `FUNCTION` to invoke routines with **side effects** (updating tables, sending notifications, mutating external state) from ordinary `SELECT` statements. How many times and when the SQL optimizer executes the function is not an appropriate business contract for side effects.

## 3. Self-Contained Example Model

Uses Java 17+ and the **`jakarta.persistence`** namespace. For legacy JPA 2.x projects, switch to the `javax.persistence` namespace matching that dependency version.

### 3.1. Customer Entity

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.LocalDateTime;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 160)
    private String fullName;

    @Column(name = "email", nullable = false, unique = true, length = 180)
    private String email;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    protected Customer() {
    }

    public Customer(String fullName, String email, LocalDateTime createdAt) {
        this.fullName = fullName;
        this.email = email;
        this.createdAt = createdAt;
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }
}
~~~

### 3.2. PurchaseOrder Entity

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "total_amount", precision = 15, scale = 2, nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    protected PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }
}
~~~

### 3.3. Illustrative Schema

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(160) NOT NULL,
    email VARCHAR(180) NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(15, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE INDEX idx_orders_created_at
    ON purchase_orders (created_at);
~~~

These `CREATE TABLE` statements merely illustrate the relational model and assume the database supports the corresponding syntax. Not every JPA provider uses this exact DDL; the `FUNCTION` examples below specify the target database when needed.

## 4. Example: Calling PostgreSQL's unaccent via FUNCTION

An application needs to search customers by name, allowing users to type `Nguyen` and match `Nguyễn`. PostgreSQL offers the **`unaccent`** extension to remove diacritics/accent variations in suitable scenarios.

### 4.1. Prerequisites on PostgreSQL

On PostgreSQL with extension support and an account granted appropriate privileges:

~~~sql
CREATE EXTENSION IF NOT EXISTS unaccent;
~~~

The `unaccent` function should not be treated as a standard SQL/JPA function available out of the box in every database. Extension installation, schemas, permissions, and `search_path` can differ across environments.

Direct PostgreSQL illustration:

~~~sql
SELECT unaccent('Nguyễn Văn A');
-- Expected result with the standard dictionary:
-- Nguyen Van A
~~~

The output depends on the conversion rules of the active extension/dictionary. Do not treat accent removal as an absolute standard Unicode comparison across all languages.

### 4.2. JPQL via FUNCTION

~~~java
String jpql =
    """
    SELECT c
    FROM Customer c
    WHERE LOWER(FUNCTION('unaccent', c.fullName)) LIKE :pattern
    ORDER BY c.id
    """;

List<Customer> customers = em.createQuery(jpql, Customer.class)
    .setParameter("pattern", "%nguyen%")
    .getResultList();
~~~

In this query:

1. `c.fullName` is a JPA attribute of `Customer`.
2. `FUNCTION('unaccent', c.fullName)` requests invoking `unaccent` when SQL executes.
3. `LOWER(...)` is a standard JPQL function converting the result to lowercase.
4. `LIKE :pattern` matches a string pattern.
5. The parameter is bound rather than concatenating input directly into JPQL.

The target SQL may look conceptually like:

~~~sql
SELECT c.*
FROM customers c
WHERE LOWER(unaccent(c.full_name)) LIKE ?
ORDER BY c.id;
~~~

**This is only illustrative SQL.** The provider must support interpreting the return type of `unaccent` inside `LOWER`. Some versions/providers require registering the function with a `String` return type or enforce query type checking restrictions; you cannot look solely at JPQL syntax and guarantee the query runs in every environment.

### 4.3. Why Isn't LOWER Alone Enough?

~~~jpql
LOWER(c.fullName) LIKE :pattern
~~~

reduces case differences according to database capabilities, but **is not Vietnamese diacritic removal**. The string `Nguyễn` does not become `Nguyen` through `LOWER` alone in every collation.

The accent-removal problem can be solved in several ways:

- PostgreSQL's `unaccent` function.
- A database-supported accent-insensitive collation.
- An application-maintained normalized search column.
- Full-text search tools or a dedicated search engine when rich search is needed.

`FUNCTION` lets you call a database-specific option; it **does not automatically solve all search semantics**.

## 5. Passing Parameters Safely When Using FUNCTION

A function can accept data parameters:

~~~jpql
SELECT c
FROM Customer c
WHERE FUNCTION('unaccent', c.fullName)
      = FUNCTION('unaccent', :inputName)
~~~

In principle, `:inputName` is a bound data parameter:

~~~java
query.setParameter("inputName", userInput);
~~~

This is far better than concatenating input into the JPQL string:

~~~java
// Do not do this:
String jpql =
    "SELECT c FROM Customer c " +
    "WHERE FUNCTION('unaccent', c.fullName) = '" +
    userInput + "'";
~~~

Direct string concatenation increases the risk of escaping bugs and JPQL injection.

### 5.1. Parameter Binding Does Not Neutralize LIKE Wildcards

Suppose the code does:

~~~java
String pattern = "%" + userInput + "%";
query.setParameter("pattern", pattern);
~~~

Parameter binding keeps the **query structure** stable, yet `%` and `_` characters inside `userInput` still retain **LIKE wildcard semantics**. If the business rule intends to match **the literal characters typed by the user**, you must escape special characters according to `LIKE` rules.

Example using `!` as the escape character:

~~~java
public static String escapeLike(String value) {
    return value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}
~~~

JPQL:

~~~jpql
SELECT c
FROM Customer c
WHERE LOWER(c.fullName) LIKE :pattern ESCAPE '!'
~~~

Binding:

~~~java
String pattern =
    "%" + escapeLike(userInput.toLowerCase(java.util.Locale.ROOT)) + "%";

query.setParameter("pattern", pattern);
~~~

This example handles **literal LIKE matching**, not diacritic removal by itself; if `unaccent` is also applied, normalize the input under the same chosen rules and verify provider support.

### 5.2. Never Accept Function Names Directly from Requests

An API like:

~~~text
GET /customers?dbFunction=some_name
~~~

must never turn `some_name` directly into a SQL function literal concatenated into a query. Function names affect **SQL structure** and allow invoking unintended routines.

Instead, the application should maintain an explicit allowlist:

~~~java
public enum SearchMode {
    EXACT,
    CASE_INSENSITIVE,
    ACCENT_INSENSITIVE
}
~~~

Based on `SearchMode`, the repository picks either a standard query or a predefined specialized query. Never let clients specify arbitrary function names.

## 6. FUNCTION in SELECT: How Is the Result Type Handled?

`FUNCTION` can appear in a projection:

~~~jpql
SELECT FUNCTION('unaccent', c.fullName)
FROM Customer c
ORDER BY c.id
~~~

Or selecting both ID and normalized string:

~~~jpql
SELECT c.id, FUNCTION('unaccent', c.fullName)
FROM Customer c
ORDER BY c.id
~~~

In JPQL, how a provider infers the return type of a **non-standard function** can depend on function registration, dialect, and expression support. You should not assume every provider knows `unaccent` returns `String` if it has not been declared in provider metadata.

A way to retrieve results with relatively few assumptions about generic result types is fetching `Object[]`:

~~~java
List<Object[]> rows = em.createQuery(
    """
    SELECT c.id, FUNCTION('unaccent', c.fullName)
    FROM Customer c
    ORDER BY c.id
    """,
    Object[].class
).getResultList();

for (Object[] row : rows) {
    Long id = (Long) row[0];

    Object normalizedValue = row[1];
    String normalizedName =
        normalizedValue == null ? null : normalizedValue.toString();

    System.out.println(id + ": " + normalizedName);
}
~~~

This example still assumes the provider/DB permits executing `unaccent`. Calling `toString()` is only appropriate when you **know the function semantically returns textual data**; do not do the same for functions returning timestamps, numbers, or binary JSON without checking types.

### 6.1. Typed Queries Do Not Force the Database to Cast Types

Do not assume:

~~~java
em.createQuery(
    "SELECT FUNCTION('some_date_function', o.createdAt) " +
    "FROM PurchaseOrder o",
    java.time.LocalDateTime.class
);
~~~

forces an arbitrary SQL function to return `LocalDateTime`. The class passed to `createQuery` declares the expected JPA result type, but **does not override the actual return type of the SQL function or the provider's mapping capability**.

For some unregistered functions, the provider may fail to infer a type for use in `SELECT new ...`, `WHERE`, `GROUP BY`, or comparisons. When that happens, you must:

- Use a standard JPQL function if available.
- Register a function descriptor/return type via provider APIs when supported.
- Use native SQL with explicit result mapping.
- Or choose another query design avoiding specialized functions.

### 6.2. FUNCTION in a DTO Constructor Expression

Conceptual example:

~~~jpql
SELECT new com.example.shop.dto.CustomerSearchRow(
    c.id,
    FUNCTION('unaccent', c.fullName)
)
FROM Customer c
~~~

To work, the DTO needs a compatible constructor:

~~~java
package com.example.shop.dto;

public record CustomerSearchRow(
    Long customerId,
    String normalizedName
) {
}
~~~

**Check point:** whether the provider recognizes the `unaccent` result as `String` and supports passing it into the constructor. If not, query compilation/validation may fail at startup or execution time.

Do not use a DTO constructor expression with an arbitrary function and claim every JPA provider will infer the right type solely from the Java record.

## 7. FUNCTION in WHERE: Keeping Comparison Types Consistent

A typical case:

~~~jpql
SELECT c
FROM Customer c
WHERE FUNCTION('unaccent', c.fullName)
      = FUNCTION('unaccent', :name)
~~~

Applying the same function on both sides can yield more consistent results than normalizing only one side, yet it does not automatically guarantee equivalence regarding:

- Collation.
- Unicode normalization.
- Punctuation and whitespace.
- Case-folding rules.
- SQL type mapping.
- `NULL`.

If accent-insensitive **and** case-insensitive search is needed, both sides can be normalized:

~~~jpql
SELECT c
FROM Customer c
WHERE LOWER(FUNCTION('unaccent', c.fullName))
      = LOWER(FUNCTION('unaccent', :name))
~~~

Still watch out for type/JPQL-compiler compatibility. If the provider does not allow nesting an unregistered function inside `LOWER`, you may need to register `unaccent`'s return type.

### 7.1. Watch Out for NULL

In SQL, most functions handle `NULL` inputs according to their own rules. Strict functions typically return null on null inputs. Comparing:

~~~jpql
FUNCTION('unaccent', c.fullName) = :name
~~~

with `:name = null` **is not equivalent** to an `IS NULL` check under three-valued SQL logic.

If business logic requires querying null values, write an explicit predicate:

~~~jpql
SELECT c
FROM Customer c
WHERE c.fullName IS NULL
~~~

In the sample entity, `fullName` is declared `NOT NULL`, so this example only illustrates syntax for models with nullable attributes.

**Do not assume every custom database function is null-propagating.** Some return defaults, some raise errors, and some accept multiple arguments with distinct null rules. Check function semantics on the target database.

## 8. FUNCTION in ORDER BY

Sometimes the sort order cannot be expressed accurately with a plain Java attribute, such as sorting names without diacritics:

~~~jpql
SELECT c
FROM Customer c
ORDER BY FUNCTION('unaccent', c.fullName) ASC, c.id ASC
~~~

On PostgreSQL with the right function, the provider may emit SQL like:

~~~sql
SELECT c.*
FROM customers c
ORDER BY unaccent(c.full_name) ASC, c.id ASC;
~~~

Important notes:

1. **DB-dependent function name**: `unaccent` is not available everywhere.
2. **Collation still affects ordering**: removing accents does not by itself define all string comparison rules.
3. **Ties after normalization**: multiple names may share the same unaccented string; adding `c.id` stabilizes the order.
4. **Sort cost**: the database may have to evaluate the function over many rows before sorting.
5. **Pagination**: stable paging requires a sufficiently deterministic order; offset pagination is also affected by concurrent modifications.

Avoid forcing the database to compute functions over millions of rows just to return a few results without evaluating the query plan and indexes.

## 9. FUNCTION in GROUP BY and Daily Aggregation

A very common advanced example is **grouping orders by day**.

Suppose `PurchaseOrder.createdAt` is `LocalDateTime`, mapped to a `TIMESTAMP` column. PostgreSQL provides `date_trunc`:

~~~sql
SELECT date_trunc('day', created_at) AS day_bucket,
       COUNT(*) AS total
FROM purchase_orders
GROUP BY date_trunc('day', created_at)
ORDER BY day_bucket;
~~~

JPQL can express the idea:

~~~jpql
SELECT FUNCTION('date_trunc', 'day', o.createdAt),
       COUNT(o)
FROM PurchaseOrder o
GROUP BY FUNCTION('date_trunc', 'day', o.createdAt)
ORDER BY FUNCTION('date_trunc', 'day', o.createdAt)
~~~

This query is **database-specific**. It only works when:

- The database provides `date_trunc` with a matching signature.
- The provider supports passing two arguments to the function.
- The provider can infer/handle the return type when used in `SELECT`, `GROUP BY`, and `ORDER BY`.
- The timestamp type of `createdAt` matches the function signature.

Java example:

~~~java
List<Object[]> dailyCounts = em.createQuery(
    """
    SELECT FUNCTION('date_trunc', 'day', o.createdAt),
           COUNT(o)
    FROM PurchaseOrder o
    GROUP BY FUNCTION('date_trunc', 'day', o.createdAt)
    ORDER BY FUNCTION('date_trunc', 'day', o.createdAt)
    """,
    Object[].class
).getResultList();

for (Object[] row : dailyCounts) {
    Object bucket = row[0];
    Long count = (Long) row[1];

    System.out.println(bucket + " -> " + count);
}
~~~

In this example, `bucket` may map to different Java temporal types depending on provider, driver, and function registration; therefore, do not hard-cast to `LocalDateTime` without verifying the result type contract.

### 9.1. MySQL Does Not Share the Same date_trunc API

MySQL offers different date/time functions, such as `DATE_FORMAT`:

~~~sql
SELECT DATE_FORMAT(created_at, '%Y-%m-%d') AS day_bucket,
       COUNT(*) AS total
FROM purchase_orders
GROUP BY DATE_FORMAT(created_at, '%Y-%m-%d')
ORDER BY day_bucket;
~~~

`DATE_FORMAT` usually returns a string. Meanwhile, PostgreSQL's `date_trunc` returns a timestamp type matching the invoked overload.

Two queries may both express grouping by day, yet they **do not share the same function name, signature, or return type**.

You cannot simply swap:

~~~jpql
FUNCTION('date_trunc', ...)
~~~

with:

~~~jpql
FUNCTION('date_format', ...)
~~~

and expect all DTOs, sorting, and grouping to keep identical semantics.

### 9.2. Time Zones and Day Boundaries

With `TIMESTAMP WITHOUT TIME ZONE`, stored values carry no time zone of their own. With `TIMESTAMP WITH TIME ZONE`, the database may handle instants and convert according to session time zones or specific function syntax.

To group "by Vietnam day" from global instants, determine:

- Are timestamps stored as UTC instants or local wall-clock time?
- Whose time zone defines a "day"?
- How is the database session time zone configured?
- Do transactions and reports follow the same time-zone convention?

**`FUNCTION` does not solve time zones by itself.** The same instant can fall on two different dates in two different time zones.

## 10. When Is FUNCTION Unnecessary for Date Handling?

Suppose the requirement is simply retrieving orders created on a known `LocalDate`. A more portable approach is often **computing the time bounds in Java and running a range query**:

~~~java
import java.time.LocalDate;
import java.time.LocalDateTime;

LocalDate day = LocalDate.of(2026, 11, 15);

LocalDateTime start = day.atStartOfDay();
LocalDateTime end = day.plusDays(1).atStartOfDay();

List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.createdAt >= :start
      AND o.createdAt < :end
    ORDER BY o.createdAt, o.id
    """,
    PurchaseOrder.class
)
.setParameter("start", start)
.setParameter("end", end)
.getResultList();
~~~

Advantages:

- Calls no database-specific functions.
- Uses standard JPQL `>=` and `<` comparisons.
- Stands a better chance of using a B-tree index on `created_at` compared to wrapping the column in a function, depending on the query plan.
- Half-open interval `[start, end)` avoids precision pitfalls from trying to supply `23:59:59.999...`.
- Easy to unit-test start/end-of-day boundaries.

**This example assumes timestamps are stored under the same local time convention as the input.** If data is stored as UTC instants and business days follow a specific time zone, convert **the start of that day and the start of the next day** from the business time zone into the corresponding instants; do not assume every day is always 24 hours across all zones because of DST.

### 10.1. Comparing Two Designs

| Requirement | Recommended Approach to Consider |
| --- | --- |
| Retrieve records within a single day | Range query `createdAt >= start AND createdAt < end` |
| Sort by creation time | Standard `ORDER BY o.createdAt` |
| Extract year/month in Java for small datasets | Handle in Java when appropriate |
| Summarize millions of rows by day inside the DB | `date_trunc` or equivalent function, with DB-specific strategy |
| API that must work across multiple DBs | Prefer standard JPQL or dialect-isolated abstractions |
| Vietnamese accent-insensitive search on PostgreSQL | `unaccent` or dedicated search/index, with testing |
| Specialized JSONB/array/spatial processing | Native SQL or `FUNCTION` when well supported by the provider |

Do not reach for `FUNCTION` merely because a problem "sounds like it needs a function". First check whether standard JPQL and better indexing can solve it.

## 11. Calling Functions in the Criteria API

String-based JPQL works well for static queries. When search filters are built dynamically, the **Criteria API** provides:

~~~java
<T> Expression<T> function(
    String name,
    Class<T> type,
    Expression<?>... args
);
~~~

Meaning:

- `name`: SQL function name.
- `type`: Java result type expected by the application/Criteria model.
- `args`: Criteria expressions passed to the function.

### 11.1. CriteriaBuilder.function Example with unaccent

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Expression;
import jakarta.persistence.criteria.Root;
import java.util.List;

public List<Customer> searchByNormalizedName(
        EntityManager em,
        String pattern) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Customer> cq =
        cb.createQuery(Customer.class);

    Root<Customer> customer = cq.from(Customer.class);

    Expression<String> unaccentedName =
        cb.function(
            "unaccent",
            String.class,
            customer.get("fullName")
        );

    Expression<String> lowerName =
        cb.lower(unaccentedName);

    cq.select(customer)
      .where(cb.like(lowerName, cb.parameter(String.class, "pattern")))
      .orderBy(cb.asc(customer.get("id")));

    TypedQuery<Customer> query = em.createQuery(cq);

    return query
        .setParameter("pattern", pattern)
        .getResultList();
}
~~~

This Criteria query expresses the same idea as:

~~~jpql
SELECT c
FROM Customer c
WHERE LOWER(FUNCTION('unaccent', c.fullName)) LIKE :pattern
ORDER BY c.id
~~~

The method assumes the caller passes a valid pattern such as `"%nguyen%"`. If the input comes from users, the calling layer must apply appropriate escaping/normalization rules.

### 11.2. Class<T> Is a Type Declaration, Not a SQL CAST

In:

~~~java
cb.function(
    "unaccent",
    String.class,
    customer.get("fullName")
);
~~~

`String.class` lets the Criteria API construct an `Expression<String>`. It **does not mean the database is forced to return a String**, nor does it guarantee the provider supports an unregistered function in every query clause.

If the function actually returns `timestamp` while code declares `String.class`, you may encounter:

- SQL type mismatch.
- Provider validation errors.
- Incorrect JDBC mapping/conversion.
- `ClassCastException` when reading results.
- Dialect-dependent behavior.

Choose a Java type matching the verified signature on the DB/provider, and write integration tests for that case.

### 11.3. Multiple Arguments and Literals

Example for PostgreSQL `date_trunc`:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Object[]> cq = cb.createQuery(Object[].class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Expression<java.time.LocalDateTime> bucket =
    cb.function(
        "date_trunc",
        java.time.LocalDateTime.class,
        cb.literal("day"),
        order.get("createdAt")
    );

cq.multiselect(bucket, cb.count(order))
  .groupBy(bucket)
  .orderBy(cb.asc(bucket));

List<Object[]> rows = em.createQuery(cq).getResultList();
~~~

This is an **example dependent on PostgreSQL and the provider's temporal result mapping**. Declaring `LocalDateTime.class` expresses the application's expectation, not a guarantee that the database/driver always returns that exact type. Production systems may need function registration and temporal type adjustments.

## 12. Using FUNCTION in NamedQuery

If a query uses a fixed function and is called from multiple places, it can be declared as a named query:

~~~java
@Entity
@Table(name = "customers")
@NamedQuery(
    name = "Customer.searchAccentInsensitive",
    query =
        "SELECT c FROM Customer c " +
        "WHERE LOWER(FUNCTION('unaccent', c.fullName)) " +
        "LIKE :pattern " +
        "ORDER BY c.id"
)
public class Customer {
    // Fields as shown earlier.
}
~~~

Invocation:

~~~java
List<Customer> results = em.createNamedQuery(
        "Customer.searchAccentInsensitive",
        Customer.class
    )
    .setParameter("pattern", "%nguyen%")
    .getResultList();
~~~

Keep in mind:

- Named query names belong to persistence unit metadata.
- A query containing `FUNCTION('unaccent', ...)` remains **non-portable** to databases without `unaccent`.
- A provider may validate named queries at startup; if it does not recognize the function type, **application startup can fail** even before the search feature is invoked.
- Depending on provider support, you may need function registration or environment-specific named queries.

Named queries help organize query structure; **they do not magically turn DB-specific SQL functions into cross-database functions**.

## 13. Portability Involves Multiple Layers

When evaluating:

~~~jpql
FUNCTION('date_trunc', 'day', o.createdAt)
~~~

examine these layers.

### 13.1. Layer 1: JPQL Syntax

`FUNCTION('name', ...)` is standard JPA syntax for calling database functions. At this layer, it is more portable in spirit than embedding raw SQL syntax directly inside JPQL.

However, standard syntax only provides **the function invocation hook**; it does not standardize every arbitrary function name.

### 13.2. Layer 2: Does the Database Have the Function?

PostgreSQL has `date_trunc`; MySQL commonly uses other date/time functions such as `DATE_FORMAT`. Another database might have a similarly named function with a different signature or return type.

Syntactically valid JPQL can still generate SQL that fails with:

~~~text
function date_trunc(...) does not exist
~~~

or the DBMS equivalent error.

### 13.3. Layer 3: Does the Provider Know the Function and Its Return Type?

Hibernate, EclipseLink, and other JPA providers differ in expression interpretation, type inference, and SQL translation.

Sometimes the database has the function, yet the provider still errors during JPQL parsing/validation because it does not know the return type needed for comparisons, nested function calls, or DTO constructor projections.

Provider-specific **function registration/descriptors** may be needed, not just creating the function in the database.

### 13.4. Layer 4: JDBC Types and Java Mapping

The database might return:

- `text/varchar` → `String`.
- `numeric/decimal` → `BigDecimal`.
- `timestamp` → temporal type via JDBC/provider.
- `jsonb` → driver/provider object or custom-mapped value.
- `uuid` → `UUID` or another driver/provider representation.
- Array/spatial → specialized data types.

Knowing the function name alone is not enough; you must know **its return type** and how JPA reads it.

### 13.5. Layer 5: Semantics and Results

Even when two databases both have `lower` or `round`, they can still differ in collation, Unicode, precision, and rounding rules in edge cases. Identically named functions do not guarantee identical behavior.

### 13.6. Layer 6: Performance

One database may speed up queries via expression indexes or computed columns; another lacks those features or chooses a different optimizer plan.

A query running properly on both databases can still exhibit major performance disparities.

| Portability Layer | Question |
| --- | --- |
| JPQL syntax | Is the `FUNCTION`/Criteria expression valid? |
| Database function | Does the target DB have the matching name and arity? |
| Provider | Does the ORM recognize/translate the type and syntax properly? |
| JDBC/Java type | Can the result be mapped to the target Java type? |
| Semantics | Are `NULL`, Unicode, time-zone, and rounding behaviors equivalent? |
| Performance | Do indexes and query plans suit the workload? |
| Operations | Are extensions, permissions, and migrations deployed? |

## 14. Comparison Table of Specialized Functions

The table below gives **illustrative examples**, not an automatic syntax-replacement map. For every DB/version, verify the actual signature and output.

| Goal | PostgreSQL (Example) | MySQL (Example) | Often More Portable Option |
| --- | --- | --- | --- |
| Convert to lowercase | `lower(text)` | `lower(str)` | JPQL `LOWER(...)` |
| Concatenate strings | `concat(...)` | `concat(...)` | JPQL `CONCAT(...)` |
| Accent-insensitive search | `unaccent(text)` via extension | Collation or custom normalization | Normalized search text column, or search engine |
| Bucket timestamp by day | `date_trunc('day', ts)` | `DATE_FORMAT(ts, '%Y-%m-%d')` or equivalent | Range query when filtering a single day |
| Split/normalize via regex | `regexp_replace(...)` | `REGEXP_REPLACE(...)` on supported versions | Normalize in application code if sufficient |
| Process JSON data | `jsonb_extract_path_text(...)` and JSONB operators | `JSON_EXTRACT(...)` | Abstracted JSON mapping or native SQL |
| Specialized text transform | Extension or user-defined function | Matching function/plugin | Isolate behind DB adapter |

PostgreSQL example:

~~~jpql
FUNCTION('date_trunc', 'month', o.createdAt)
~~~

Conceptual MySQL example:

~~~jpql
FUNCTION('date_format', o.createdAt, '%Y-%m')
~~~

These two expressions **do not have equivalent return types**: the first typically returns a truncated timestamp, whereas the second returns a string. Sharing a single DTO expecting `LocalDateTime` across both may fail on MySQL.

## 15. Provider-Specific Registration: When Is It Needed?

Sometimes a provider fails to recognize an undeclared function even when the database knows it:

~~~jpql
SELECT FUNCTION('unaccent', c.fullName)
FROM Customer c
~~~

Depending on the JPA provider or version, it may:

- Pass the function through as soon as the syntax is parsed.
- Require registering the function name and return type for use in complex expressions.
- Require custom rendering registration if SQL syntax is not `name(arg1, arg2, ...)`.
- Support `FUNCTION` only in certain clauses depending on type-resolution capabilities.

### 15.1. Why Function Registration Is Not a Common Portable JPA API

Standard JPA defines function call syntax and the Criteria API, **without prescribing a unified cross-provider API for registering every SQL function with return types, argument validators, and custom rendering templates**.

For example, modern Hibernate versions offer mechanisms to register function descriptors in the query engine/dialect layer, yet class names and callback APIs can change across Hibernate versions. EclipseLink has different extensions.

This means:

- Function registry configuration is tightly coupled to the **provider and version**.
- Switching providers may require rewriting the registration code.
- Registering a function in the ORM does not magically install an uninstalled routine in the database.
- Provider extension annotations/APIs outside `jakarta.persistence` should not be viewed as standard JPA.

### 15.2. Adapter Design Direction

Instead of scattering function names throughout business logic:

~~~text
Application service
        |
        v
CustomerSearchRepository (interface)
        |
        +--- PostgreSqlCustomerSearchRepository
        |           |
        |           +-- FUNCTION('unaccent', ...)
        |
        +--- PortableCustomerSearchRepository
                    |
                    +-- LOWER(...)
                        or normalized search column
~~~

This makes the **database dependency boundary** explicit. When switching databases, there is one class to replace and test instead of grepping `FUNCTION('unaccent'` across all services.

If your product supports only a single database and the team accepts that dependency, using `FUNCTION` directly can still be sensible. The key is **treating the dependency as an explicit design decision**, not assuming accidental portability.

## 16. Standard JPQL Functions to Know Before Choosing FUNCTION

### 16.1. String Processing

JPQL commonly supports standard functions:

~~~jpql
LOWER(c.fullName)
UPPER(c.fullName)
LENGTH(c.fullName)
TRIM(c.fullName)
SUBSTRING(c.fullName, 1, 3)
CONCAT(c.fullName, ' - customer')
LOCATE('a', c.fullName)
~~~

They operate on **entity attributes** and normal JPQL parameters.

Example:

~~~java
List<Customer> rows = em.createQuery(
    """
    SELECT c
    FROM Customer c
    WHERE LENGTH(TRIM(c.fullName)) >= :minLength
    ORDER BY LOWER(c.fullName), c.id
    """,
    Customer.class
)
.setParameter("minLength", 3)
.getResultList();
~~~

Before reaching for a specific SQL function like `ltrim`, `rtrim`, or `char_length`, check whether standard `TRIM`/`LENGTH` expressions already meet the requirement.

### 16.2. Arithmetic

Some standard functions/expressions:

~~~jpql
ABS(o.totalAmount)
SQRT(:someNumber)
MOD(:someInteger, 3)
~~~

The standard JPQL function set expands across Jakarta Persistence versions. Newer versions include additional mathematical and temporal functions absent in older releases. Always check the **exact Jakarta Persistence version** before claiming a function can only be invoked via `FUNCTION`.

### 16.3. Date and Time

JPQL provides expressions such as:

~~~jpql
CURRENT_DATE
CURRENT_TIME
CURRENT_TIMESTAMP
~~~

They carry temporal semantics per the specification and database, though they are not a universal solution for date bucketing, time-zone conversion, or interval arithmetic.

When simply filtering between two timestamps, comparing Java parameters is usually clearer:

~~~jpql
WHERE o.createdAt >= :fromTime AND o.createdAt < :toTime
~~~

**Do not needlessly replace simple comparisons with functions wrapping columns**, as that can prevent effective index usage.

## 17. SARGability and Performance When Wrapping Columns in Functions

A regular query:

~~~sql
SELECT *
FROM customers
WHERE email = 'user@example.com';
~~~

can leverage a B-tree index on `email` if the schema and query plan allow.

However:

~~~sql
SELECT *
FROM customers
WHERE LOWER(email) = 'user@example.com';
~~~

or:

~~~sql
SELECT *
FROM customers
WHERE unaccent(full_name) = 'nguyen van a';
~~~

may force the database to compute the function across many rows, and **a plain index on the raw column is not necessarily helpful** for that expression.

Improvement strategies:

1. **Expression/function-based indexes** if supported by the DB and permitted for the function.
2. **Generated/computed columns** storing the normalized value, with an index.
3. **Application-maintained normalized columns** updated consistently, with an index.
4. **Full-text indexes/search extensions** suitable for multi-word search.
5. **Range queries** instead of wrapping timestamp columns in functions when filtering an interval.
6. **Measuring `EXPLAIN`/`ANALYZE`** on a real database rather than guessing from JPQL syntax.

### 17.1. Watch Out for Expression Indexes with PostgreSQL unaccent

Do not assume you can always run:

~~~sql
CREATE INDEX ... ON customers (unaccent(full_name));
~~~

because PostgreSQL enforces **immutability** requirements for expression indexes, and `unaccent` relies on external dictionaries/extensions that may not satisfy immutability out of the box.

If indexing normalized names, examine designs such as a **stored normalized value**, generated column, or wrapper function tailored to PostgreSQL constraints alongside a dictionary-sync plan. Never blindly mark a function whose semantics can change as `IMMUTABLE` just to force index creation, as that risks index corruption.

### 17.2. The Real Query Plan Matters More Than "Clean JPQL"

A concise JPQL snippet:

~~~jpql
WHERE FUNCTION('unaccent', c.fullName) LIKE :pattern
~~~

can still become slow when:

- The table holds millions of customers.
- The pattern starts with `%`.
- No suitable index exists.
- The function runs row by row.
- The database must sort on yet another expression.
- The query returns many entities with lazy associations.

If search performance matters, pair it with appropriate indexing and load testing. `FUNCTION` merely exposes function calls; **it is not an automatic SQL optimizer**.

## 18. JSON, Arrays, and Specialized Data Types

Databases have distinct JSON function ecosystems. PostgreSQL offers JSONB functions and operators, while MySQL provides its own JSON functions. When calling them from JPQL, inspect how the JSON field is mapped as well.

Conceptual PostgreSQL example:

~~~jpql
SELECT p
FROM Product p
WHERE FUNCTION(
    'jsonb_extract_path_text',
    p.attributesJson,
    'color'
) = :color
~~~

This is an **illustrative example**, assuming `Product.attributesJson` is properly mapped to PostgreSQL's `jsonb` type using provider-supported mapping. If mapped simply as `String` against a `jsonb` column and the driver/provider binds parameters as incompatible `varchar`, the query may raise a type error. Moreover, the provider must recognize `jsonb_extract_path_text`'s return type.

Do not drop this into an application and expect it to run on MySQL just because JPQL includes the `FUNCTION` keyword.

When working heavily with JSON/spatial/arrays:

- Consider native SQL when expressions involve DB-specific operators and complex syntax.
- Use clear provider JSON mappings or type systems.
- Build repository adapters responsible for result translation.
- Write integration tests against the actual schema and mapping.
- Evaluate JSON indexes or functional indexes tailored to the target DB.

## 19. Choosing Between FUNCTION, Criteria API, or Native SQL

| Requirement | Approach |
| --- | --- |
| Standard JPQL function is expressive enough | Use `LOWER`, `TRIM`, `ABS`, etc. directly |
| Simple SQL function needed inside an entity query | `FUNCTION('name', ...)` |
| Dynamic filters plus a needed SQL function | `CriteriaBuilder.function(...)` |
| SQL uses CTEs, window functions, specialized operators, or non-JPQL syntax | Native SQL |
| Calling stored procedures | `StoredProcedureQuery` |
| Complex or high-volume text search | Search abstraction, full-text, or dedicated search engine |
| Multi-database support required | Prefer standard JPQL or split implementations by dialect |
| Unpredictable function return type mapping | Register type/function per provider or use explicit native mapping |

Decision flow:

~~~text
                  Special processing needed in query
                                |
                                v
                    Is standard JPQL sufficient?
                         /            \
                       Yes             No
                        |               |
                        v               v
                   Use standard    Does the DB have a
                   JPQL function   suitable function?
                                       /     \
                                     Yes      No
                                      |        |
                                      v        v
                           Provider supports?  Redesign:
                              /       \        Java/search/
                            Yes        No      schema/function
                             |          |
                             v          v
                    FUNCTION or      Provider registration
                    CriteriaBuilder  or native SQL
                             |
                             v
                     Verify types,
                     semantics, indexes,
                     multi-env tests
~~~

**Do not treat `FUNCTION` as a first resort for anything unfamiliar in JPQL.** A portable construct is often simpler and easier to optimize.

## 20. Structuring Repositories to Contain Database Dependencies

Suppose an application primarily targets PostgreSQL without wanting `unaccent` scattered across services.

Define a business abstraction:

~~~java
package com.example.shop.repository;

import com.example.shop.domain.Customer;
import java.util.List;

public interface CustomerNameSearch {
    List<Customer> findByNameContains(String text);
}
~~~

PostgreSQL implementation:

~~~java
package com.example.shop.repository;

import com.example.shop.domain.Customer;
import jakarta.persistence.EntityManager;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class PostgresCustomerNameSearch
        implements CustomerNameSearch {

    private final EntityManager em;

    public PostgresCustomerNameSearch(EntityManager em) {
        this.em = em;
    }

    @Override
    public List<Customer> findByNameContains(String text) {
        Objects.requireNonNull(text, "text");

        String normalizedPattern =
            "%" + escapeLike(text.toLowerCase(Locale.ROOT)) + "%";

        return em.createQuery(
            """
            SELECT c
            FROM Customer c
            WHERE LOWER(FUNCTION('unaccent', c.fullName))
                  LIKE :pattern ESCAPE '!'
            ORDER BY c.id
            """,
            Customer.class
        )
        .setParameter("pattern", normalizedPattern)
        .getResultList();
    }

    private static String escapeLike(String text) {
        return text
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
    }
}
~~~

**Example limitation:** the column function removes diacritics while the input is only lowercased, **without stripping diacritics from accented user input**. If the client enters `Nguyễn` instead of `Nguyen`, results may miss expectations. Full accent-insensitive search requires normalizing the input under the same policy (e.g., calling `unaccent` on the DB parameter or using a compatible column/normalizer).

A database-side variant normalizing both sides:

~~~jpql
SELECT c
FROM Customer c
WHERE LOWER(FUNCTION('unaccent', c.fullName))
      LIKE LOWER(FUNCTION('unaccent', :pattern)) ESCAPE '!'
ORDER BY c.id
~~~

If the provider handles `unaccent`'s type properly, this variant applies the same accent-removal rule to both field and parameter; wildcards and collation still need attention.

### 20.1. More Portable Implementation via a Normalized Column

Instead of invoking `unaccent` at query time, you can add a column:

~~~sql
-- Conceptual illustration; exact DDL/migration varies by DB:
ALTER TABLE customers
ADD COLUMN normalized_full_name VARCHAR(160);

CREATE INDEX idx_customers_normalized_name
    ON customers (normalized_full_name);
~~~

The application updates `normalized_full_name` whenever the name changes, following a well-defined normalization algorithm. JPQL:

~~~jpql
SELECT c
FROM Customer c
WHERE c.normalizedFullName LIKE :pattern
ORDER BY c.id
~~~

Benefits:

- The query does not depend on `FUNCTION('unaccent', ...)`.
- Regular indexes can be used if the pattern shape and optimizer allow.
- Easier to offer consistent semantics across environments.

Trade-offs:

- Original and normalized names must remain synchronized.
- Unicode normalization and case folding must stay consistent.
- Existing data must be migrated.
- `LIKE '%term%'` still may not use a standard B-tree index effectively; consider trigram/full-text indexes if contains-search is critical.

When deciding between the two, portability is **not just moving queries**—it also means data maintains a **consistent normalization policy**.

## 21. Multi-Database Strategy Design

Suppose a product must support PostgreSQL and MySQL. Avoid writing in services:

~~~java
if (databaseName.equals("PostgreSQL")) {
    // query A
} else {
    // query B
}
~~~

scattered across multiple locations. Prefer a clean contract:

~~~text
OrderStatistics
    |
    +-- PostgreSqlOrderStatistics
    |      date_trunc(...)
    |
    +-- MySqlOrderStatistics
    |      date_format(...) or equivalent expression
    |
    +-- PortableOrderStatistics
           range query / Java aggregation when appropriate
~~~

Each implementation should return **the same DTO contract**, for example:

~~~java
package com.example.shop.dto;

import java.time.LocalDate;

public record DailyOrderCount(
    LocalDate day,
    long count
) {
}
~~~

If PostgreSQL returns a timestamp and MySQL returns a string, **never expose ambiguous types in the DTO and force callers to guess**. The repository adapter is responsible for converting values into `LocalDate` with clear semantics and time-zone rules.

### 21.1. Layering Portable vs. Provider-Specific Code

Code can be partitioned as follows:

| Layer | Should It Depend on SQL Functions? |
| --- | --- |
| Business service | Minimize; call repository interfaces |
| Repository interface | Should not know DB function names |
| PostgreSQL repository implementation | May use `unaccent`, `date_trunc` |
| MySQL repository implementation | May use `DATE_FORMAT`, dialect SQL |
| DTO/API contract | Avoid leaking `PGobject` or vendor JDBC types |
| Schema migrations | May require DB-specific DDL/extensions |
| Integration tests | Must run against target databases when behavior is critical |

If a project **supports only one database**, the design can be simpler. Even then, isolating dependencies prevents future DB or provider upgrades from requiring edits across every service.

## 22. Testing FUNCTION Realistically

For queries containing database-specific functions, mocked repository unit tests are insufficient to verify correctness. You need **integration tests** against a suitable DB and provider.

### 22.1. Testing Layers

1. **Unit tests**: Does the service select the right repository/search mode and pass parameters properly?
2. **Query integration tests**: Does the provider parse JPQL, infer types, and render the function?
3. **Database integration tests**: Does the DB have the right function/extension, signature, and permissions?
4. **Semantic tests**: Do Unicode, `NULL`, time-zone, and rounding inputs produce the right outputs?
5. **Performance tests**: Do query plans and indexes hold up under realistic data volumes?
6. **Cross-database tests** (if required): Does the same DTO contract produce equivalent results across supported DBs?

### 22.2. Sample Test Matrix

| Scenario | Data | What to Verify |
| --- | --- | --- |
| Accent removal | `Nguyễn`, query `nguyen` | Matches normalization policy |
| Case sensitivity | `NgUyỄn`, query `NGUYEN` | Case-insensitive behavior |
| Post-normalization ties | `Nguyễn` and `Nguyen` | Deterministic tie-breaker via ID |
| NULL | A nullable attribute | Function and filter handle `NULL` properly |
| Special characters | `%`, `_`, quotes, Unicode | Parameter binding and LIKE escaping |
| No matches | Non-existent name | Returns empty list without error |
| Day boundary | Near 00:00:00 | No dropped or duplicated rows |
| Cross-timezone timestamps | Instants around local midnight | Grouped under the right business day |
| Result type | `date_trunc`, `DATE_FORMAT` | DTO maps to contracted Java type |
| Missing DB extension | PostgreSQL without `unaccent` | Clear error detected and deployment documented |
| Alternative provider | Hibernate/EclipseLink if supported | Compatible parsing and return type, or documented error |
| Large tables | Many customers/orders | Acceptable query plan, indexes, and latency |

### 22.3. Why H2 Unit/Integration Tests Are Insufficient

H2 is often used for lightweight testing and may support some functions resembling production databases or offer compatibility modes. However, **it is not an exact replica of PostgreSQL or MySQL**, especially regarding extensions, JSONB, collations, time zones, and type resolution.

For instance, a query using `date_trunc` running on H2 does not prove PostgreSQL's `unaccent` is configured, nor that `LocalDateTime` maps identically across both drivers.

For critical dependencies, use real PostgreSQL/MySQL instances in test environments (such as containerized integration tests) matching production versions closely.

### 22.4. JPA Test Example for Accent Removal

Integration pseudocode (assuming data and PostgreSQL extension are configured):

~~~java
@Test
void findsNameWithoutAccents() {
    // Arrange:
    // persist Customer("Nguyễn Văn A", ...)
    // commit so data is visible in the DB.

    List<Customer> matches = em.createQuery(
        """
        SELECT c
        FROM Customer c
        WHERE LOWER(FUNCTION('unaccent', c.fullName))
              = LOWER(FUNCTION('unaccent', :name))
        """,
        Customer.class
    )
    .setParameter("name", "Nguyen Van A")
    .getResultList();

    assertThat(matches)
        .extracting(Customer::getFullName)
        .contains("Nguyễn Văn A");
}
~~~

This snippet illustrates **JUnit 5 + AssertJ** (requiring the corresponding imports and dependencies), not an executed test. On providers that do not infer `unaccent`'s return type, function registration or an alternative mapping/query is needed before running.

## 23. Diagnosing Common Errors

### 23.1. "function does not exist" Error

Example:

~~~text
ERROR: function unaccent(character varying) does not exist
~~~

Possible causes:

- PostgreSQL lacks the `unaccent` extension.
- The function is installed in a schema outside the active `search_path`.
- Different function name or argument signature.
- Column mapping produces an incompatible SQL type.
- The application is connected to a different database than expected.

Resolution: check schema/extensions, function signature, and actual environment. Do not fix it by adding extra `FUNCTION` wrappers or reordering `persist`.

### 23.2. Provider Fails to Infer Function Return Type

Example query parse or semantic validation error when using:

~~~jpql
LOWER(FUNCTION('unaccent', c.fullName))
~~~

A likely cause is that the provider does not recognize `unaccent` as returning a string type. Consider:

- Registering the function with its proper return type using provider/version APIs.
- Using explicitly mapped native SQL.
- Avoiding nested functions in JPQL if the DB abstraction lacks support.
- Switching search to a normalized-value column.

### 23.3. ClassCastException or DTO Constructor Mismatch

For instance, `FUNCTION('date_trunc', ...)` returns a type not matching the DTO constructor. Inspect:

- The actual SQL function return type.
- The JDBC type returned by the driver.
- How the JPA provider converts results.
- Types declared on the DTO/Criteria expression.
- Whether a result-set mapping, explicit cast, or adapter is needed.

Never force arbitrary Java casts if the underlying runtime object differs.

### 23.4. JPQL Runs Yet Returns Wrong Diacritic/Case Results

Possible causes:

- Using only `LOWER` without stripping accents.
- Stripping accents from the column but not the input.
- Different collations between test and production.
- Inconsistent Unicode normalization.
- `LIKE` pattern containing unescaped wildcards.

Define an explicit search policy and test with real Vietnamese text data.

### 23.5. Slow Queries Using FUNCTION on Columns

Common causes:

- Raw column index cannot be used effectively for the expression.
- Leading-wildcard patterns.
- Function evaluated across too many rows.
- Sorting on an unindexed expression.

Run `EXPLAIN` or `EXPLAIN ANALYZE` on the target DB and inspect cardinality and indexes; do not guess from JPQL logs.

### 23.6. "Works on PostgreSQL but Fails on MySQL"

That is likely a **known portability boundary**, not an `EntityManager` bug. `FUNCTION` does not automatically translate `date_trunc` into `DATE_FORMAT` or another database's equivalent expression.

If multi-DB support is required, design adapters or portable queries upfront.

## 24. Misconceptions to Avoid

| Claim | Reality |
| --- | --- |
| "FUNCTION is standard JPQL, so every call is portable." | Only the invocation syntax is standard; the function itself depends on DB/provider. |
| "If the function exists in DB, the provider knows its type." | The provider may need registration/return-type metadata. |
| "CriteriaBuilder.function with String.class forces DB to return String." | `String.class` is Criteria's expected type; it is not a SQL CAST. |
| "LOWER is enough to search Vietnamese names without accents." | `LOWER` folds case; it does not remove diacritics. |
| "Function names can be passed via setParameter." | Parameters bind data values, not SQL function names or syntax. |
| "Using parameters automatically neutralizes LIKE wildcards." | Binding protects query syntax, but `%`/`_` remain wildcards unless escaped. |
| "PostgreSQL date_trunc and MySQL date_format share the same result type." | Usually different: timestamp vs. string in standard usage. |
| "@NamedQuery guarantees SQL functions are checked and portable." | Named queries centralize metadata; they do not make SQL functions portable. |
| "FUNCTION can replace all native SQL." | Vendor SQL syntax and specialized types may be impossible or awkward in JPQL. |
| "FUNCTION is always fast because the DB runs it." | Functions on columns can defeat indexes and increase CPU load. |
| "Wrapping columns in date_trunc to filter one day beats range queries." | Range queries are usually clearer and more index-friendly. |
| "H2 tests prove a PostgreSQL extension works." | H2 cannot replace testing on a production-compatible DB. |
| "Switching providers does not affect FUNCTION." | Type resolution, registration, and rendering may differ. |
| "FUNCTION in SELECT new always casts cleanly into DTOs." | Return types and constructors must actually be compatible. |
| "Side-effecting SQL functions can be called from SELECT like service methods." | SQL execution and optimizers provide no safe side-effect contract. |

## 25. Hands-On Exercises with Solutions

### Exercise 1. Do You Need FUNCTION for LOWER?

Given JPQL:

~~~jpql
SELECT c FROM Customer c WHERE LOWER(c.email) = LOWER(:email)
~~~

**Question:** Should this be changed to `FUNCTION('lower', ...)` for better portability?

**Explanation:** No. `LOWER` is already a standard JPQL function. Using the standard form is clearer and more portable. `FUNCTION` adds no value when no vendor-specific SQL function is required.

### Exercise 2. Searching Accented Names

The database contains `Nguyễn Văn A`. The user enters `Nguyen Van A`.

**Question:** Is `LOWER(c.fullName)` sufficient?

**Explanation:** No, because lowercasing does not strip diacritics. If the app uses PostgreSQL with `unaccent` installed, consider `FUNCTION('unaccent', ...)`, and verify case handling, collation, and input normalization.

### Exercise 3. Parameterizing the Function Name

~~~jpql
SELECT FUNCTION(:name, c.fullName) FROM Customer c
~~~

**Question:** Is this portable?

**Explanation:** It should not be used. The function name in `FUNCTION` syntax is a fixed literal in the query, whereas `setParameter` binds data values. If you must select among several functions, use an allowlist and dedicated queries.

### Exercise 4. FUNCTION in Criteria API

Write an expression calling `unaccent` expecting a `String` result.

**Answer:**

~~~java
Expression<String> normalized =
    cb.function(
        "unaccent",
        String.class,
        root.get("fullName")
    );
~~~

Note: `String.class` does not make every provider recognize the function automatically; DB and registration support may still be required.

### Exercise 5. Porting a date_trunc Query to MySQL

~~~jpql
FUNCTION('date_trunc', 'month', o.createdAt)
~~~

**Question:** Will this run unchanged on MySQL?

**Explanation:** Do not expect it to. MySQL typically uses different formatting/extraction functions; you must adjust the query and verify result type/semantics, or design a more portable query if the goal is merely filtering a range.

### Exercise 6. Filtering a Day Without Calling a DB Function

Requirement: find orders on November 15, 2026, where `createdAt` is a `LocalDateTime` stored in the business time zone.

**Answer:**

~~~java
LocalDate day = LocalDate.of(2026, 11, 15);
LocalDateTime from = day.atStartOfDay();
LocalDateTime to = day.plusDays(1).atStartOfDay();
~~~

~~~jpql
SELECT o FROM PurchaseOrder o
WHERE o.createdAt >= :from
  AND o.createdAt < :to
~~~

This reduces DB-function dependency and can make better use of the `created_at` index.

### Exercise 7. Why Are Native Queries Sometimes Necessary?

A query needs complex CTEs, special JSONB operators, and multiple PostgreSQL-specific result expressions.

**Explanation:** `FUNCTION` fits well when embedding one SQL function inside a JPQL expression; it cannot express an entire vendor SQL dialect arbitrarily. Native SQL can be clearer and more complete, trading off database independence and requiring explicit result mapping.

### Exercise 8. Why Does Collation Affect Results?

A query uses `FUNCTION('unaccent', name)`, yet sorting differs between two databases.

**Explanation:** Stripping accents is only one text transformation. Collation, locale, comparison rules, and Unicode handling can still differ; clarify exact business rules and compare outputs on each DB.

### Exercise 9. DTO Constructor Fails When Using date_trunc

The record expects `LocalDate`, while the function returns a timestamp.

**Explanation:** Result type mismatch. Map as a timestamp and convert to `LocalDate` in the repository adapter, configure appropriate registration/conversion, or use native SQL with explicit mapping. Do not assume the provider converts arbitrary result types automatically.

### Exercise 10. Function in WHERE Makes Query Slow

~~~jpql
WHERE FUNCTION('unaccent', c.fullName) LIKE :pattern
~~~

The table has millions of customers and the query is slow.

**Explanation:** A function applied to a column combined with a `%term%` pattern renders ordinary indexes ineffective. Inspect the query plan and consider an indexed normalized column, trigram/full-text search, or a dedicated search architecture.

### Exercise 11. Provider Fails to Recognize unaccent

PostgreSQL has the extension installed, yet JPQL containing:

~~~jpql
LOWER(FUNCTION('unaccent', c.fullName))
~~~

fails with a type error.

**Explanation:** The database knows the function, but the provider cannot infer its return type for `LOWER`. Use provider-specific registration, adjust the query/mapping, or switch search design.

### Exercise 12. GROUP BY Day and Time Zones

The application stores UTC timestamps; reports require days in `Asia/Ho_Chi_Minh`.

**Explanation:** Convert instants to the target time zone before bucketing by day, or use proper database time-zone expressions. Calling `date_trunc('day', timestamp)` without accounting for time zone can misgroup rows near day boundaries.

### Exercise 13. Does NamedQuery Guarantee Multi-DB Support?

~~~java
@NamedQuery(
    name = "Customer.search",
    query =
        "SELECT c FROM Customer c " +
        "WHERE FUNCTION('unaccent', c.fullName) = :name"
)
~~~

**Explanation:** No. Named queries only centralize declaration and reuse; the PostgreSQL/`unaccent` dependency remains unchanged.

### Exercise 14. Testing on H2

A query using `FUNCTION('date_trunc', ...)` passes on H2.

**Question:** Does that prove compatibility with production PostgreSQL/MySQL?

**Explanation:** Not yet. Run integration tests on databases/drivers close to production, verifying signatures, type mappings, time zones, indexes, and extensions.

### Exercise 15. User-Supplied Function Names

An endpoint lets users type a SQL function name to apply to the `email` column.

**Explanation:** Never interpolate arbitrary function names into queries. Restrict choices to an allowlisted set, enforce use-case constraints in the service layer, bind data via parameters, and enforce authorization. Parameterization does not protect a query if the function name structure itself is concatenated from user input.

## 26. Design Checklist Before Using FUNCTION

Before introducing a custom database function into JPQL, ask:

1. **Is there a standard JPQL equivalent?** Prefer standard solutions when semantically sufficient.
2. **Which databases and versions provide this SQL function?** Are extensions or migrations required?
3. **What is the exact signature?** How many arguments, which types, and are there overloads?
4. **What is the return type?** Can the provider infer and map it to the right Java type?
5. **How are `NULL`, locale, Unicode, time zone, and precision handled?**
6. **Does the current provider/dialect support it?** Is custom function registration needed?
7. **Where is `FUNCTION` placed?** `SELECT`, `WHERE`, `ORDER BY`, `GROUP BY`, `HAVING`?
8. **Is a more portable standard JPQL / range query / normalized column option available?**
9. **Can the query use indexes?** Do we need expression indexes or normalized columns?
10. **If switching databases, what must be rewritten?** Should we introduce a repository adapter?
11. **Are there integration tests on a real DB?** Is H2 sufficient for the function in use?
12. **Is input controlled?** Never allow user-chosen function names; always bind values.
13. **Does the output feed directly into a DTO?** Verify constructor and return-type compatibility.
14. **Does the function have side effects?** Avoid side-effecting functions in normal business `SELECT` queries.

## 27. Conclusion

`FUNCTION` is a **deliberate bridge** from JPQL to database capabilities:

~~~text
Entity / JPQL attribute
          |
          v
FUNCTION('sql_function_name', arguments)
          |
          v
JPA provider + SQL dialect
          |
          v
Database function
          |
          v
JDBC type / Java result
~~~

To use it properly, keep in mind:

- **The `FUNCTION` syntax is standard JPA, but the invoked function is not inherently portable.**
- For dynamic queries, `CriteriaBuilder.function(name, returnType, args...)` is the equivalent API; `returnType` is not a SQL CAST.
- Standard JPQL functions should be preferred whenever they express the requirement cleanly.
- Specialized functions require clear verification of database support, return types, extensions, provider registration, and semantics.
- Wrapping columns in functions can hinder index usage; range queries or normalized columns are sometimes better fits.
- If the application supports multiple databases, **isolate vendor-specific functions in repository adapters** and expose DTOs with consistent data-type contracts.
- Integration tests against target databases are essential to validate syntax, type mapping, semantics, and performance.

**The real value of `FUNCTION` lies not in turning JPQL into arbitrary SQL, but in extending JPQL when a database capability is genuinely needed — while actively managing the portability boundaries that come with it.**
