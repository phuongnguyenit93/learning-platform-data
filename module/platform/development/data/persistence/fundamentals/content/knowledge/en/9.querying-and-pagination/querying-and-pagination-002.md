# Filtering, Sorting, and Projection (Selecting Columns to Read)

## 1. Why Do These Three Operations Usually Go Together?

A customer support representative opens the "Paid Orders" screen. They only want to see orders belonging to their unit, within a selected time range, sorted from newest to oldest. On each row, the screen displays only the order ID, status, total amount, and creation timestamp.

This seemingly simple requirement involves three distinct decisions:

- **Filtering:** which rows are allowed to appear? For example, only orders of the current tenant, with status **PAID**, and created within the month.
- **Sorting:** in what order do qualifying rows appear? For example, **created_at descending**, followed by **order_id descending** to break timestamp ties.
- **Projection:** which columns does each returned row contain? For example, only **order_id**, **status**, **total_amount**, and **created_at**, rather than the entire order record.

If you only filter—or worse, load the entire table into Java to sort and discard fields—the application can transfer massive amounts of unnecessary data over the network, waste memory, and accidentally load sensitive information. Conversely, pushing conditions and result shapes down into SQL gives the database the opportunity to use indexes, filter before returning rows, and cap row counts.

This lesson belongs to the **Querying and Pagination** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The concepts here connect persistent storage schemas, SQL, indexes, and Java persistence boundary design. Learners need to know how to write business-accurate queries, prevent SQL injection, maintain stable ordering for pagination, and measure performance as data grows.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of **WHERE**, **ORDER BY**, **SELECT**, and **LIMIT**.
2. Write filter conditions using comparisons, value sets, time ranges, string searches, and **NULL**.
3. Explain why ordering is not guaranteed without **ORDER BY**, and choose a secondary key for deterministic sorting.
4. Select only the columns needed for a use case, map results to Java DTOs, and avoid unnecessary **SELECT \***.
5. Build optional filters safely with **PreparedStatement**, controlling sort columns via an allowlist.
6. Understand the impact of **JOIN**, **DISTINCT**, pagination, and indexes on row counts and performance.
7. Identify common bugs involving wrong tenant filtering, NULL comparisons, bad time boundaries, and pagination duplicates or omissions.

## 2. Sample Data and Query Contract

The running examples use PostgreSQL with two tables: **customer** and **purchase_order**. Each customer and order belongs to a **tenant** (an organizational unit using the system). A composite foreign key prevents an order of one tenant from referencing a customer of another tenant.

~~~sql
CREATE TABLE customer (
    tenant_id   BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    full_name   VARCHAR(160) NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE purchase_order (
    order_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    customer_id  BIGINT NOT NULL,
    status       VARCHAR(20) NOT NULL
                 CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    internal_note TEXT,
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer(tenant_id, customer_id)
);
~~~

**order_id** uniquely identifies an order; **tenant_id** scopes the data boundary; **status**, **total_amount**, and **created_at** are common search/sort criteria; **internal_note** may contain internal remarks and does not need to appear on the list screen.

Sample data (timestamps shown in UTC):

| order_id | tenant_id | customer_id | status | total_amount | created_at |
| ---: | ---: | ---: | --- | ---: | --- |
| 1001 | 10 | 201 | PAID | 520000.00 | 2026-11-20 10:30 |
| 1002 | 10 | 201 | NEW | 150000.00 | 2026-11-20 10:30 |
| 1003 | 10 | 202 | PAID | 90000.00 | 2026-11-19 15:30 |
| 1004 | 11 | 301 | PAID | 810000.00 | 2026-11-20 12:00 |
| 1005 | 10 | 201 | CANCELLED | 70000.00 | 2026-11-18 09:00 |

Notice that **1004 belongs to tenant 11**. Even if a user from tenant 10 guesses this ID, an endpoint scoped to tenant 10 must prevent reading tenant 11's data.

Suppose the requirement is: *"Within tenant 10, get PAID orders, newest first, up to 20 rows; return only order ID, status, total amount, and creation timestamp."*

~~~sql
SELECT order_id, status, total_amount, created_at
FROM purchase_order
WHERE tenant_id = 10
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

With the sample data, the result is orders **1001** and **1003** in that exact order. The query expresses all three decisions at once: **WHERE chooses rows**, **ORDER BY chooses order**, and **SELECT chooses columns**. **LIMIT** caps the number of rows in the final result.

## 3. Understanding WHERE, SELECT, and ORDER BY Properly

In a typical SQL query:

| Clause | Business question | Example |
| --- | --- | --- |
| **FROM / JOIN** | Which tables or sources does the data come from? | purchase_order |
| **WHERE** | Which rows qualify? | tenant_id = 10 AND status = 'PAID' |
| **GROUP BY / HAVING** | Do we need to group rows and filter groups? | Total amount by status |
| **SELECT** | Which columns/expressions does the result need? | order_id, total_amount |
| **DISTINCT** | Do duplicate result rows need to be removed? | DISTINCT customer_id |
| **ORDER BY** | In what order should the result appear? | created_at DESC, order_id DESC |
| **LIMIT / OFFSET** | How many rows to return and how many leading rows to skip? | LIMIT 20 OFFSET 40 |

You can picture the **logical** evaluation order of a SELECT query with these clauses as: assemble data sources and JOIN → WHERE → GROUP BY → HAVING → evaluate SELECT expressions → DISTINCT → ORDER BY → LIMIT/OFFSET. This is a mental model to *understand semantics*, not the mandatory physical execution order the engine follows; the optimizer may push filters down early, use an index for ordering, or choose another plan while preserving SQL semantics.

### 3.1. SELECT Does Not Alter Stored Data

~~~sql
SELECT order_id, total_amount
FROM purchase_order
WHERE tenant_id = 10;
~~~

This statement returns only two columns. The underlying table still retains all columns such as **customer_id**, **internal_note**, and **created_at**. **Omitting a column** is a decision about the result shape, not an operation that deletes columns.

### 3.2. WHERE Does Not Sort, and ORDER BY Does Not Filter

~~~sql
-- Filters the right tenant, but guarantees no result order.
SELECT order_id FROM purchase_order WHERE tenant_id = 10;

-- Sorts across all tenants, potentially violating authorization requirements.
SELECT order_id FROM purchase_order ORDER BY created_at DESC;
~~~

These two SQL statements answer two different questions. Both miss an essential part of the use case. In a multi-tenant API, access control predicates must be applied in the query before returning data, rather than loading everything into Java and filtering afterward.

## 4. Filtering Accurately with Comparison Operators

### 4.1. Comparisons and Combining Conditions

SQL commonly uses **=**, **<>**, **>**, **>=**, **<**, and **<=**. Conditions can be combined with **AND**, **OR**, and negated with **NOT**.

~~~sql
SELECT order_id, status, total_amount
FROM purchase_order
WHERE tenant_id = 10
  AND status = 'PAID'
  AND total_amount >= 100000;
~~~

The query finds paid orders with a total amount of 100000 or more within tenant 10. The **total_amount** column uses **NUMERIC**, enabling exact decimal comparisons for monetary amounts.

Pay attention to operator precedence: **AND is typically evaluated before OR**. Use parentheses when business logic has multiple branches.

~~~sql
-- Accepts only tenant 10 orders satisfying either branch inside the parentheses.
SELECT order_id, status, total_amount
FROM purchase_order
WHERE tenant_id = 10
  AND (
       status = 'PAID'
       OR (status = 'NEW' AND total_amount >= 500000)
  );
~~~

If you accidentally write **tenant_id = 10 AND status = 'PAID' OR status = 'NEW'**, the **status = 'NEW'** branch can match rows from other tenants. This is both a logic bug and a data leak risk.

### 4.2. IN for a Set of Choices

~~~sql
SELECT order_id, status
FROM purchase_order
WHERE tenant_id = 10
  AND status IN ('NEW', 'PAID');
~~~

**IN** is equivalent to comparing against an enumerated set of values. When the list comes from a UI, use parameterization supported by the driver/framework rather than concatenating user strings directly into SQL.

An empty list has semantics the application must define: "no status filter" differs from "no statuses selected, therefore empty result." Do not turn an empty list into **IN ()**, because many database engines reject that syntax.

### 4.3. Value Ranges and BETWEEN

~~~sql
SELECT order_id, total_amount
FROM purchase_order
WHERE tenant_id = 10
  AND total_amount BETWEEN 100000 AND 600000;
~~~

**BETWEEN** includes both endpoints (equivalent to **>= 100000 AND <= 600000**). This works well for some numeric ranges, but can easily cause mistakes with timestamps.

### 4.4. Time Ranges Should Use Closed Start, Open End

To find orders on November 20, 2026 in **UTC**, use:

~~~sql
SELECT order_id, created_at
FROM purchase_order
WHERE tenant_id = 10
  AND created_at >= TIMESTAMPTZ '2026-11-20 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-21 00:00:00+00'
ORDER BY created_at, order_id;
~~~

This expresses the interval **[start of day, start of next day)**, avoiding having to guess sub-second precision at the end of the day like **23:59:59.999999**. Adjacent daily intervals neither overlap nor miss boundary timestamps.

If the user picks "November 20 in Vietnam," the application must determine the **business time zone** (such as **Asia/Ho_Chi_Minh**), compute the two start-of-day instants in that zone, and convert them to absolute instants before sending SQL. Do not treat a user's local date as UTC unless the business contract specifies it. In time zones with daylight saving time, a local day may not be exactly 24 hours long.

**Avoid wrapping columns in functions unnecessarily**:

~~~sql
-- May prevent direct use of a regular B-tree index on created_at.
WHERE DATE(created_at) = DATE '2026-11-20'
~~~

Beyond potentially hurting index usage, the expression **DATE(created_at)** in PostgreSQL also depends on session time zone interpretation when `created_at` is `TIMESTAMPTZ`. Using two well-defined boundary instants is usually much easier to control.

## 5. String Filtering and Handling NULL

### 5.1. LIKE, ILIKE, and Wildcards

~~~sql
SELECT tenant_id, customer_id, full_name
FROM customer
WHERE tenant_id = 10
  AND full_name ILIKE '%an%';
~~~

In PostgreSQL, **ILIKE** performs case-insensitive pattern matching according to the relevant collation/rules. **LIKE** also supports **%** for any character sequence and **\_** for a single character. ILIKE syntax and behavior are not universal across all databases; other systems may require functions or specific collations.

If users search for literal **%** or **\_** characters, the application needs a **wildcard escaping** rule so those characters do not unexpectedly broaden results. Parameterization prevents SQL injection, but it **does not automatically turn wildcards into literal characters**.

Performance-wise, leading-wildcard patterns like **'%an%'** typically cannot use regular B-tree indexes efficiently. You may need an appropriate search mechanism such as PostgreSQL **pg_trgm**, full-text search, or a dedicated search service when data grows; measure on real workloads.

### 5.2. NULL Does Not Equal 0 or an Empty String

In the schema, **internal_note** allows NULL. Find orders without a note using:

~~~sql
SELECT order_id
FROM purchase_order
WHERE tenant_id = 10
  AND internal_note IS NULL;
~~~

Do not write **internal_note = NULL**: standard comparison with NULL does not return **TRUE**, it returns **UNKNOWN** under SQL three-valued logic. Only rows where the WHERE condition evaluates to TRUE pass through.

Compare:

~~~sql
-- Excludes rows where internal_note is NULL.
WHERE internal_note <> 'Check again'

-- Includes rows with no note or with a note different from the string above.
WHERE internal_note IS NULL
   OR internal_note <> 'Check again'
~~~

If you need to compare two values treating NULL as a matchable case, PostgreSQL supports **IS DISTINCT FROM** / **IS NOT DISTINCT FROM**. For example:

~~~sql
SELECT order_id
FROM purchase_order
WHERE tenant_id = 10
  AND internal_note IS DISTINCT FROM 'Check again';
~~~

This includes rows with **internal_note IS NULL**. When porting to another DB, verify support for equivalent syntax.

### 5.3. "No Filter Condition" vs. "Filter for NULL Column"

If an API receives **noteFilter = null**, clarify whether it means:

- The user did not request filtering on notes; or
- The user wants to find orders where **internal_note IS NULL**.

Both cannot be represented unambiguously by a single nullable parameter unless the API contract defines how to distinguish **omitted**, **explicit NULL**, and **specific value**. You can use a filter type with options like **ANY / IS_NULL / HAS_VALUE / EQUALS(value)** or a DTO that tracks field presence.

## 6. Sorting: Always Specify Order Proactively

### 6.1. Without ORDER BY, No Order Is Guaranteed

The database has no obligation to return rows in insertion order, primary key order, physical disk order, or the order seen in a previous run. Changes to indexes, data, execution plans, or parallelism can change the returned order.

~~~sql
-- Deterministic if created_at and order_id distinguish every row.
SELECT order_id, status, created_at
FROM purchase_order
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC;
~~~

**DESC** is descending, **ASC** is ascending. You can combine multiple columns with different directions, such as prioritizing HIGH before LOW via a CASE expression, then newest date. When sorting by functions or expressions, consider execution cost and indexability.

### 6.2. Secondary Key to Break Ties

In the sample data, orders **1001** and **1002** share **created_at = 2026-11-20 10:30**. Using only:

~~~sql
ORDER BY created_at DESC
~~~

means the two orders with equal timestamps can appear in either order. Adding **order_id DESC** as a secondary criterion:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

places **1002 before 1001** when timestamps tie. Because **order_id** is the PRIMARY KEY, the final criteria establish a deterministic total order for the rows at query time.

This is especially important for **LIMIT/OFFSET** and **keyset pagination**. Deterministic order within a single query does not mean page contents remain unchanged if data is inserted, deleted, or modified between two requests.

### 6.3. NULLS FIRST / NULLS LAST Rules

For a nullable column, specify where NULL rows belong:

~~~sql
SELECT order_id, internal_note
FROM purchase_order
WHERE tenant_id = 10
ORDER BY internal_note ASC NULLS LAST, order_id ASC;
~~~

In PostgreSQL, when omitted, **ASC defaults to NULLS LAST** and **DESC defaults to NULLS FIRST**. Other database systems may have different defaults. To align with business expectations and reduce implicit database dependencies, explicitly specify **NULLS FIRST/LAST** when needed.

Note: sorting by **internal_note** might not be suitable for a UI if values are long or collation is hard to predict; the example only illustrates NULL semantics.

### 6.4. String Sorting Is Affected by Collation

**ORDER BY full_name** depends on the column/expression's collation rules and database configuration: uppercase/lowercase, Vietnamese diacritics, and special characters can produce unexpected orderings.

If consistent Vietnamese name sorting across environments is required, deliberately choose the collation and data normalization policy; test with accented names. Do not assume **ORDER BY LOWER(full_name)** is a universal solution across all languages, nor assume it will immediately use a B-tree index on the raw column.

### 6.5. Sorting by Columns Not in SELECT

In an ordinary SELECT query, PostgreSQL can sort by columns that are not returned:

~~~sql
SELECT order_id, status
FROM purchase_order
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC;
~~~

This lets the UI receive only display fields. However, there are restrictions when combined with **DISTINCT**, grouped queries, or special SQL rules: with **SELECT DISTINCT**, PostgreSQL requires ORDER BY expressions to appear appropriately in the SELECT list. When building complex queries, check database semantics and support.

## 7. Selecting Columns to Read (Projection)

### 7.1. SELECT \* Is Convenient, But Has Consequences

~~~sql
SELECT *
FROM purchase_order
WHERE tenant_id = 10;
~~~

This statement reads every column represented by **\***, including **internal_note** even though the list screen does not need it. When the schema adds large columns like JSON payloads or sensitive fields, the query may unintentionally retrieve much more data than before.

In list-reading APIs, explicit column selection is generally beneficial:

~~~sql
SELECT order_id, status, total_amount, created_at
FROM purchase_order
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

Benefits:

- Transfers only truly needed data over the driver/connection.
- Reduces Java mapping overhead and memory pressure.
- Keeps the DTO contract more stable when columns are added to the table.
- Reduces the risk of accidentally reading or logging sensitive data.
- May allow the query plan to use a covering index in some cases, depending on the DBMS and access conditions.

**Projection is not an access control mechanism.** You still need tenant and column-level authorization checks; a developer could accidentally add a sensitive column to SELECT. Limiting columns in SQL is a data-minimization layer, not a substitute for security policies.

### 7.2. Using Aliases When Output Needs Different Names

~~~sql
SELECT
    order_id AS id,
    status AS order_status,
    total_amount AS amount
FROM purchase_order
WHERE tenant_id = 10;
~~~

Aliases help map results to DTOs or reports. With JOINs, aliases also resolve identically named columns from two tables:

~~~sql
SELECT
    o.order_id AS order_id,
    o.status AS status,
    c.full_name AS customer_name
FROM purchase_order AS o
JOIN customer AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id
WHERE o.tenant_id = 10
ORDER BY o.created_at DESC, o.order_id DESC;
~~~

The JOIN condition includes both `tenant_id` and `customer_id` to match the composite key properly. The result includes the customer name without pulling every column from both tables into Java.

### 7.3. Projection and Derived Data

You can select expressions instead of stored columns:

~~~sql
SELECT
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_amount
FROM purchase_order
WHERE tenant_id = 10
GROUP BY status
ORDER BY status;
~~~

Each row here represents **a status group**, not an individual order. An appropriate Java type might be **StatusSummary(status, count, totalAmount)**, rather than forcing the result into a **PurchaseOrder** entity.

If you need to filter on **grouped results**, use **HAVING**, for example:

~~~sql
SELECT customer_id, COUNT(*) AS paid_order_count
FROM purchase_order
WHERE tenant_id = 10
  AND status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY paid_order_count DESC, customer_id ASC;
~~~

**WHERE** filters rows before grouping; **HAVING** filters groups based on aggregated results.

### 7.4. What Does DISTINCT Solve?

~~~sql
SELECT DISTINCT customer_id
FROM purchase_order
WHERE tenant_id = 10;
~~~

**DISTINCT** removes result rows that are identical across the entire SELECT expression list. It does not automatically "fix" a broken JOIN or guarantee picking the latest record per customer. If you also select `order_id`, rows are no longer duplicates across `(customer_id, order_id)` even if `customer_id` repeats.

When the requirement is "get the latest order per customer," write a query expressing the rule **pick one ordered row per group**, such as **ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)** or PostgreSQL-specific **DISTINCT ON**, rather than relying on generic DISTINCT.

## 8. JOIN Can Change Row Counts and Filter Meaning

### 8.1. One-to-Many Can Multiply Rows

Suppose **order_item** contains multiple line items per order. This JOIN:

~~~sql
SELECT o.order_id, oi.product_id
FROM purchase_order AS o
JOIN order_item AS oi ON oi.order_id = o.order_id
WHERE o.tenant_id = 10;
~~~

can return three rows for the same **order_id** if that order has three items. This is the expected behavior of a one-to-many JOIN. If the application only wants a list of orders and does not need line items, that JOIN may be wasted work.

If you need to filter "orders containing at least one item with product ID 42," use **EXISTS** to avoid multiplying parent rows:

~~~sql
SELECT o.order_id, o.status
FROM purchase_order AS o
WHERE o.tenant_id = 10
  AND EXISTS (
      SELECT 1
      FROM order_item AS oi
      WHERE oi.order_id = o.order_id
        AND oi.product_id = 42
  )
ORDER BY o.order_id DESC;
~~~

This snippet assumes **order_item(order_id, product_id, ...)** is designed with appropriate foreign keys. **EXISTS** expresses the "yes or no" question directly without requiring multiple child rows to be returned.

### 8.2. Conditions in ON vs. Conditions in WHERE with LEFT JOIN

To show all customers, including those without **PAID** orders:

~~~sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id
FROM customer AS c
LEFT JOIN purchase_order AS o
  ON o.tenant_id = c.tenant_id
 AND o.customer_id = c.customer_id
 AND o.status = 'PAID'
WHERE c.tenant_id = 10
ORDER BY c.customer_id, o.order_id;
~~~

The **o.status = 'PAID'** condition sits in **ON**, so customers without PAID orders still appear with **o.order_id = NULL**. Moving that condition to **WHERE o.status = 'PAID'** without handling NULL removes unmatched rows and defeats the purpose of LEFT JOIN.

If using LEFT JOIN to **count PAID orders** per customer, use **COUNT(o.order_id)** instead of **COUNT(*)**, because LEFT JOIN still produces one left-side row when there is no matching right-side row.

## 9. Building Optional Filters While Keeping SQL Safe

A screen often allows multiple optional criteria: status, minimum amount, start date, end date. Mandatory conditions (like tenant) must remain in every branch, and **values** must be passed as parameters.

### 9.1. Optional Conditions Must Not Lose Mandatory Conditions

For example, a query starts with **tenant_id = ?** and appends clauses depending on provided parameters. Never concatenate user-entered expressions into SQL. Fixed SQL fragments controlled by the programmer can be appended safely; data such as amounts, timestamps, and statuses must be bound.

Another SQL pattern is **(? IS NULL OR status = ?)** to toggle a filter on or off. This pattern simplifies statement structure, but requires correctly typed parameter binding and can make execution plans harder to optimize on some workloads. There is no single best pattern for every database and data distribution.

### 9.2. JDBC: Optional Filters, Lean Projection, Stable Order

The following code illustrates a Java 17+ repository using PostgreSQL/pgJDBC. It accepts filter conditions already normalized by the service layer, caps the result count, selects only needed columns, and uses a deterministic sort order.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public final class OrderSearchRepository {

    public enum Status { NEW, PAID, CANCELLED }

    public record OrderListItem(
            long orderId,
            String status,
            BigDecimal totalAmount,
            Instant createdAt
    ) {}

    public List<OrderListItem> search(
            Connection connection,
            long authorizedTenantId,
            Status status,
            BigDecimal minAmount,
            Instant fromInclusive,
            Instant toExclusive,
            int limit
    ) throws SQLException {

        if (limit < 1 || limit > 200) {
            throw new IllegalArgumentException("limit must be 1..200");
        }
        if (minAmount != null && minAmount.signum() < 0) {
            throw new IllegalArgumentException("minAmount must be non-negative");
        }
        if (fromInclusive != null && toExclusive != null
                && !fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("invalid time range");
        }

        StringBuilder sql = new StringBuilder("""
                SELECT order_id, status, total_amount, created_at
                FROM purchase_order
                WHERE tenant_id = ?
                """);

        if (status != null)        sql.append(" AND status = ?");
        if (minAmount != null)     sql.append(" AND total_amount >= ?");
        if (fromInclusive != null) sql.append(" AND created_at >= ?");
        if (toExclusive != null)   sql.append(" AND created_at < ?");

        sql.append("""
                 ORDER BY created_at DESC, order_id DESC
                 LIMIT ?
                """);

        List<OrderListItem> result = new ArrayList<>();

        try (PreparedStatement ps =
                     connection.prepareStatement(sql.toString())) {
            int index = 1;
            ps.setLong(index++, authorizedTenantId);

            if (status != null) {
                ps.setString(index++, status.name());
            }
            if (minAmount != null) {
                ps.setBigDecimal(index++, minAmount);
            }
            if (fromInclusive != null) {
                ps.setObject(index++,
                        OffsetDateTime.ofInstant(fromInclusive, ZoneOffset.UTC));
            }
            if (toExclusive != null) {
                ps.setObject(index++,
                        OffsetDateTime.ofInstant(toExclusive, ZoneOffset.UTC));
            }
            ps.setInt(index, limit);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    OffsetDateTime timestamp =
                            rs.getObject("created_at", OffsetDateTime.class);

                    result.add(new OrderListItem(
                            rs.getLong("order_id"),
                            rs.getString("status"),
                            rs.getBigDecimal("total_amount"),
                            timestamp.toInstant()
                    ));
                }
            }
        }

        return result;
    }
}
~~~

**Points to verify in real usage:**

- **authorizedTenantId** must come from verified identity/permissions; never trust an arbitrary `tenant_id` entered by the user.
- **Status** is an enum, so status names sent to SQL belong to a fixed set; even so, still bind as a parameter.
- A **null** parameter in the repository signature means **skip the corresponding filter**, not find rows where the column is NULL. If searching for NULL is needed, provide a separate API option.
- The two **Instant** boundaries define a closed-start/open-end range; the example converts them to UTC **OffsetDateTime** for pgJDBC.
- **StringBuilder** only appends fixed SQL syntax fragments hardcoded in source. Never append user-entered content as SQL.
- The SELECT statement returns only the columns the DTO needs; **internal_note** is not read.
- **LIMIT** is bound as an integer parameter and capped at 200.
- **try-with-resources** closes the statement and result set; the caller manages the connection. This sample does not yet include timeouts, logging, transaction management, or service-level error handling.

For example, a request for **status = PAID**, **minAmount = 100000**, from November 20 to before November 21 UTC generates SQL containing the corresponding clauses. If **minAmount** is omitted, the **total_amount >= ?** clause is not added at all, leaving no "empty" parameter placeholder to bind.

### 9.3. Dynamic Sorting: Column Names Cannot Be Bound as Values

Common mistake:

~~~sql
-- Does not work as intended to substitute a column name.
ORDER BY ?
~~~

The **?** placeholder is for **data values**, not SQL syntax such as table names, column names, or ASC/DESC directions. If the UI lets users pick "newest," "highest price," or "ascending ID," map those choices to **predefined ORDER BY expressions**:

~~~java
enum OrderSort { NEWEST, AMOUNT_HIGH_TO_LOW, ID_ASC }

static String orderBy(OrderSort sort) {
    return switch (sort) {
        case NEWEST ->
            "created_at DESC, order_id DESC";
        case AMOUNT_HIGH_TO_LOW ->
            "total_amount DESC, order_id DESC";
        case ID_ASC ->
            "order_id ASC";
    };
}
~~~

The appended SQL comes from **the switch return value** (controlled by code), never concatenating user-entered strings directly into ORDER BY. For each sort option, append a final unique key when deterministic ordering is required.

## 10. From SQL Queries to Java Objects and JPA

### 10.1. A DTO Is a Read Contract, Not the Entire Entity

The list screen only needs:

~~~java
public record OrderListItem(
        long orderId,
        String status,
        java.math.BigDecimal totalAmount,
        java.time.Instant createdAt
) {}
~~~

There is no need to create an object holding every table column and then strip unused fields. Purpose-built DTOs clarify what the endpoint returns and reduce carrying sensitive fields into layers that do not need to know about them.

When mapping types:

| SQL | Typically suitable Java type | Note |
| --- | --- | --- |
| BIGINT NOT NULL | long / Long | If SQL is NULL, a primitive cannot represent it |
| VARCHAR | String | Can be null if the column/expression permits |
| NUMERIC(14,2) | BigDecimal | Avoid `double` for monetary values |
| TIMESTAMPTZ (PostgreSQL) | Instant / OffsetDateTime | Clarify instant vs. display time zone |
| BOOLEAN | boolean / Boolean | Use boxed if nullable |

### 10.2. JPQL: Filtering, Sorting, and Projection

Suppose the application has a **PurchaseOrderEntity** with attributes **tenantId**, **status**, **totalAmount**, **createdAt**, **id**, and a DTO **com.example.OrderListItemDto** with a matching constructor. JPQL can be written as:

~~~java
List<OrderListItemDto> orders =
        entityManager.createQuery(
            "SELECT new com.example.OrderListItemDto(" +
            "o.id, o.status, o.totalAmount, o.createdAt) " +
            "FROM PurchaseOrderEntity o " +
            "WHERE o.tenantId = :tenantId " +
            "AND o.status = :status " +
            "ORDER BY o.createdAt DESC, o.id DESC",
            OrderListItemDto.class
        )
        .setParameter("tenantId", authorizedTenantId)
        .setParameter("status", "PAID")
        .setMaxResults(20)
        .getResultList();
~~~

This illustrates syntax: DTO class name, property types, and package name must match actual source code. In JPQL, **entity attribute names** are used instead of SQL column names.

**getResultList()** returns a possibly empty list. **setMaxResults(20)** caps the number of returned results per JPA query semantics. If paginating, **setFirstResult(offset)** can be used, keeping in mind the drawbacks of OFFSET and collection joins.

If the application uses the JPA Criteria API or a query builder, the goal remains generating parameterized filter predicates, use-case-appropriate projections, deterministic ordering, and authorization filters across every query branch.

### 10.3. Be Careful with JOIN FETCH and N+1

When querying entities and then accessing lazy-loaded associations, an ORM can emit an extra SELECT per row, creating the **N+1 queries** problem. This can be addressed with DTO projections containing necessary JOINs, batch loading, or an appropriate fetch plan.

However, **JOIN FETCH on a multi-row collection** alongside pagination can generate many intermediate rows or force the provider to limit results in memory. Do not assume "fetch every relationship in one shot" is always optimal. Select only the data the screen actually needs and inspect the SQL emitted by the ORM.

## 11. Filtering, Sorting, and Pagination Must Be Designed Together

### 11.1. OFFSET Depends on Deterministic Ordering

~~~sql
SELECT order_id, status, total_amount, created_at
FROM purchase_order
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 40;
~~~

This query fetches up to 20 rows after the first 40 rows in the defined order. Without ORDER BY, "page 3" can be unstable and lacks clear meaning.

Deep OFFSET can increase cost because the system has to skip past many rows. When INSERTs/DELETEs or sort-key updates occur between two reads, row positions shift, causing duplicates or omissions across pages.

### 11.2. Keyset Pagination Is Tightly Coupled to Filters and Order

If sorting by:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

then the next page must use a cursor containing **created_at** and **order_id** from the previous page's last row:

~~~sql
SELECT order_id, status, total_amount, created_at
FROM purchase_order
WHERE tenant_id = 10
  AND status = 'PAID'
  AND (created_at, order_id)
      < (TIMESTAMPTZ '2026-11-20 10:30:00+00', 1001)
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

This uses **PostgreSQL row value (tuple) comparison**; both sort fields are declared NOT NULL, so no NULL edge cases arise in cursor comparison. In real Java code, **bind** both the timestamp and ID.

The cursor remains meaningful only if **the tenant, status filter, and sort order do not change** between two requests. If the user switches from "paid orders" to "all orders" or changes sorting to total amount, pagination must restart or build a new matching cursor.

Even keyset does not guarantee a fixed snapshot when data changes between requests. If you need to export an exact set of records at a point in time or avoid omissions due to sort-key updates, you must design snapshots, isolation, or markers according to business requirements.

### 11.3. Counting Results with the Same Filters

An API returning **totalCount** typically needs a COUNT query using the same scope and WHERE conditions:

~~~sql
SELECT COUNT(*) AS total_count
FROM purchase_order
WHERE tenant_id = 10
  AND status = 'PAID';
~~~

If the list query also filters by time range while COUNT omits the time filter, the total count will be inconsistent at the API level. Deliberately reuse a single filter definition in the repository or query builder to avoid drift.

When COUNT and SELECT execute separately, they may observe two different data states under common isolation levels like READ COMMITTED. If the UI requires an exact match within a single snapshot, choose an appropriate transaction strategy; if only an indicative count is needed, document the possibility of variation.

## 12. Indexes and the Query Optimizer

A correct query can become slow as data grows. Consider a common read path:

~~~sql
SELECT order_id, status, total_amount, created_at
FROM purchase_order
WHERE tenant_id = 10
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

You might consider a PostgreSQL index:

~~~sql
CREATE INDEX idx_po_tenant_status_created_id
ON purchase_order (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
);
~~~

Explanation:

- **tenant_id** and **status** are equality predicates, useful at the leading edge of the index for this query.
- **created_at DESC**, **order_id DESC** align with the list read order.
- With a suitable index and data distribution, the database can locate the qualifying slice and fetch rows in order without sorting the entire set.

However, an index optimized for queries with **status = 'PAID'** is not necessarily optimal for queries filtering only **tenant_id** without `status`. Because column order in an index matters, choose an index set based on **your primary query workload**, not just a single statement.

### 12.1. Covering Indexes and Index-Only Scans

PostgreSQL can use **INCLUDE** to add columns that do not participate in index filtering/sorting:

~~~sql
CREATE INDEX idx_po_listing_cover
ON purchase_order (
    tenant_id, status, created_at DESC, order_id DESC
)
INCLUDE (total_amount);
~~~

If all columns needed by the query are present in the index, the database **may** perform an **index-only scan** under certain conditions, though it still depends on the visibility map and MVCC tuple state; avoiding all main table accesses is not guaranteed.

In return, wider indexes consume more disk space and increase INSERT/UPDATE overhead. Do not create both example indexes mechanically; pick the useful configuration after measuring real workloads.

### 12.2. EXPLAIN and Performance Measurement

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, total_amount, created_at
FROM purchase_order
WHERE tenant_id = 10
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

In PostgreSQL, **EXPLAIN ANALYZE actually executes the statement**, so run it in an appropriate environment and at an appropriate time. Observe:

- Does the optimizer use **Index Scan**, **Index Only Scan**, or a sequential scan?
- Is there a **Sort** step or many intermediate rows?
- How much do estimated and actual rows differ?
- How many blocks are read from memory vs. disk, and what is the execution time?
- Are conditions used as index range bounds, or merely checked as a post-read filter?

For small datasets, a sequential scan may be faster than using an index. The same SQL statement does not always produce the same optimal plan when status, tenant, or dataset size changes.

### 12.3. Filter Expressions Can Affect Index Usage

For example:

~~~sql
WHERE LOWER(status) = 'paid'
~~~

may prevent a regular B-tree index on **status** from being used directly the way **status = 'PAID'** does, unless there is an expression index or matching optimization. If statuses are normalized to enums/fixed values, direct comparison is usually clearer.

For time columns, prefer filtering with start/end bounds as shown in section 4 rather than applying **DATE(created_at)** to every row without a specific reason.

## 13. Data Authorization and Persistence Boundaries

Filtering and column selection are not solely performance concerns. In multi-tenant APIs, **tenant_id = ?** is part of the data access policy. Forgetting this condition in any query branch can expose another tenant's order numbers, customer names, totals, or notes.

Rules to apply:

1. Obtain the tenant scope and permissions from the authenticated context; never trust a self-declared `tenant_id`.
2. Apply authorization predicates in the **database query**; never read unauthorized data into Java and filter afterward.
3. In JOINs, pay attention to tenant-scoped join keys, avoiding `customer_id` alone if it is not globally unique.
4. Avoid logging full query results or sensitive parameters.
5. Select only columns appropriate to the caller's role and processing purpose; a customer-facing DTO differs from an internal admin DTO.
6. If the system uses database row-level security (RLS), configure connection identities and test boundaries properly; RLS complements rather than replaces application-level authorization design.

**PreparedStatement** passes parameters safely and prevents most SQL injection in value positions when used properly, but it does not automatically verify **authorization**. Dynamic syntax like column names and sort directions must also be controlled; bound parameters are no substitute for allowlists there.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Missing parentheses around OR | One branch may bypass `tenant_id` or mandatory predicates | Group conditions to match business logic |
| Using BETWEEN for end-of-day | Easy to get end boundary wrong or overlap two days | Use **>= start AND < end** intervals |
| Comparing **= NULL** | Fails to match NULL rows as intended | Use **IS NULL / IS NOT NULL** |
| Assuming ILIKE '%abc%' is always fast | May scan large amounts of data | Measure workload; consider `pg_trgm`/full-text if suitable |
| Omitting ORDER BY | Result order is not guaranteed | Sort explicitly |
| ORDER BY created_at without a secondary key | Rows with equal timestamps have indeterminate order | Append unique **order_id** at the end |
| Concatenating user values into SQL | SQL injection and escaping bugs | Use PreparedStatement/typed parameters |
| Binding ORDER BY column name as **?** | Placeholder cannot represent an identifier | Map sort choices to an allowlist |
| SELECT \* for list APIs | Over-fetching data, risking sensitive field leaks | Project to a DTO |
| 1:N JOIN to filter for existence | Multiplies parent rows and skews counts/paging | Use EXISTS when only checking relationship presence |
| Using DISTINCT to "pick the latest row" | DISTINCT does not express per-group selection rules | Use a window function or explicit selection query |
| Large OFFSET | May have to skip many rows, making pages slow | Consider keyset on the sort keys |
| Changing filters while reusing an old cursor | Returns duplicates, omissions, or wrong scope | Tie cursor to filter/sort and tenant |
| COUNT not sharing the same WHERE as SELECT | `totalCount` mismatches the list | Reuse a shared filter definition |
| Believing indexes always improve queries | Adds write/storage cost without benefit | Verify with EXPLAIN/benchmarks |
| Filtering tenant after fetching into Java | Can leak unauthorized data into memory/logs | Filter directly in SQL and check permissions |

## 15. Scenario-Based Practice

### Exercise 1: Filtering and Sorting per Requirements

Requirement: list **PAID** orders of tenant **10** with a total amount of **100000** or more, newest first, up to **10** orders. Return only **order_id**, **total_amount**, and **created_at**.

**Suggested solution:**

~~~sql
SELECT order_id, total_amount, created_at
FROM purchase_order
WHERE tenant_id = 10
  AND status = 'PAID'
  AND total_amount >= 100000
ORDER BY created_at DESC, order_id DESC
LIMIT 10;
~~~

The sample data returns order **1001**; order **1003** is below the amount threshold, and order **1004** belongs to another tenant.

### Exercise 2: Finding an AND/OR Precedence Bug

Consider this query:

~~~sql
SELECT order_id
FROM purchase_order
WHERE tenant_id = 10
  AND status = 'PAID'
   OR status = 'NEW';
~~~

**Question:** Why is this unsafe in a multi-tenant system?

**Hint:** Because AND binds tighter than OR, the **OR status = 'NEW'** branch can select NEW orders from every tenant. If the requirement is PAID or NEW orders only within tenant 10, write:

~~~sql
WHERE tenant_id = 10
  AND status IN ('PAID', 'NEW')
~~~

or use equivalent parentheses.

### Exercise 3: Handling Local Dates

A user in Vietnam selects all orders created on **2026-11-20** in Vietnam time. Should you use **created_at >= '2026-11-20T00:00:00Z'**?

**Hint:** No, if the requirement is the calendar day in Vietnam's time zone. Compute the **start of Nov 20** and **start of Nov 21** in **Asia/Ho_Chi_Minh**, convert to two **Instant**s, and filter with **>= start AND < end**. The corresponding UTC instants may fall on a different calendar date.

### Exercise 4: One Latest Order vs. Distinct IDs?

Requirement: fetch **one latest order** per customer; if two orders share `created_at`, pick the one with the larger ID. Is this query sufficient?

~~~sql
SELECT DISTINCT customer_id, order_id, created_at
FROM purchase_order;
~~~

**Answer:** No. Because `order_id` values differ, rows are not duplicates across those three columns. You need **ROW_NUMBER() OVER (PARTITION BY tenant_id, customer_id ORDER BY created_at DESC, order_id DESC)** and then select row number 1, or an equivalent solution.

### Exercise 5: Filtering and Projection in Java

A list endpoint needs **orderId**, **status**, and **totalAmount**, yet the query returns **internal_note** and **customer_id** as well. Where can this be improved?

**Hint:** Change SELECT to fetch only the needed columns; define an appropriate list DTO; keep tenant/status conditions in SQL. If the controller does not need `created_at` for display while the repository uses it for sorting, a normal SELECT query can `ORDER BY created_at` without including it in the projection.

### Exercise 6: Indexing for Two Screen Types

Screen A always filters **tenant_id + status** and sorts by `created_at`. Screen B filters only **tenant_id** and sorts by `created_at`. Is an index **(tenant_id, status, created_at DESC)** guaranteed to suit both equally?

**Hint:** No. When B does not filter by `status`, order by `created_at` is not contiguous across the whole tenant inside that index. Measure the primary read paths and consider adding/choosing indexes accordingly rather than creating indexes by guesswork.

### Exercise 7: Checking Data Boundaries

An API only allows staff of tenant 10 to read orders. A developer writes the SQL:

~~~sql
SELECT order_id, status, total_amount
FROM purchase_order
WHERE status = ?
ORDER BY created_at DESC;
~~~

**Question:** What is missing despite using parameterization?

**Answer:** The query lacks the **authenticated/authorized `tenant_id`**. Parameterization prevents SQL injection in value positions; it does not replace data access control.

## 16. Conclusion

**WHERE** decides which rows appear in the result, **ORDER BY** decides their order, and **SELECT** decides which fields are read. Combining them with **LIMIT** enables the persistence layer to fetch only the records actually needed for a Java screen or task.

A reliable query must filter within the proper permission scope, handle **NULL** and time boundaries accurately, sort with deterministic ordering, and use intentional projection. When an API permits dynamic criteria or sort options, append only code-controlled SQL fragments and bind all data values; for column names and ORDER BY directions, use an allowlist. **JOIN**, **DISTINCT**, and pagination can alter row counts or retrieval behavior, so they must be designed around the exact business question.

Performance comes from targeted queries, suitable indexes, and measuring execution plans—not merely from adding LIMIT or selecting fewer columns. When applying these practices in Java, have repositories return clear DTOs, manage connection lifecycles properly, and keep rules consistent across read paths.
