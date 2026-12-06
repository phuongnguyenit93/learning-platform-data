# Impact of Expressions, Data Types, and Implicit Conversions on Indexes

Having an index does not mean every query filtering on that column can use the index effectively. **Expressions applied to columns, column and parameter data types, and implicit type conversions** can change how a database management system (DBMS) compares values, estimates row counts, and chooses a query plan.

This lesson belongs to the **Indexes** section of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The goal is to understand durable storage and querying principles to design the persistence layer for Java applications: choosing the right data types, writing predicates that can leverage indexes, passing parameters with matching types, and verifying performance via execution plans. SQL examples primarily use **PostgreSQL** and B-tree indexes; when applying to MySQL, SQL Server, or other systems, check the syntax and optimizer rules of that specific system.

## 1. From Filter Predicate to Index Lookup

Suppose a transactions table has the structure:

```sql
CREATE TABLE orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL,
    status       TEXT NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL
);

CREATE INDEX idx_orders_customer_created
    ON orders (customer_id, created_at);

CREATE INDEX idx_orders_created_at
    ON orders (created_at);

CREATE INDEX idx_orders_total_amount
    ON orders (total_amount);
```

With a B-tree index on `created_at`, values are organized in key order. If the optimizer can determine **the target key range**, it has the opportunity to navigate directly to the relevant region in the index instead of inspecting every row. For example:

```sql
SELECT id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
ORDER BY created_at;
```

The condition `customer_id = 42` combined with the time range matches the key order of `idx_orders_customer_created`: look up by `customer_id`, then scan the `created_at` range within that customer's group. This is an example of a condition **usable for index searching** (commonly called *sargable*: search-argument-able).

Sargability means only that the optimizer *is capable of* turning the predicate into an index lookup operation. It **does not guarantee** the DBMS will choose the index. Queries returning most of the table, tables that are too small, skewed statistics, or high index-fetch costs can all make a table scan more sensible.

## 2. Expressions on Columns Can Lose Raw-Key Lookup Capability

### 2.1. Functions Applied to Columns in `WHERE`

Consider a query fetching orders on a given date:

```sql
-- Readable, yet difficult to probe via a standard B-tree on created_at.
SELECT id, created_at
FROM orders
WHERE created_at::date = DATE '2026-11-01';
```

The existing index sorts by the **full timestamp** of `created_at`, whereas the condition asks to compare values **after casting to a date**. The DBMS usually cannot turn this expression directly into a key range on the base index. Certain DBMSs or versions have special rewrite rules, yet you should never assume they always apply.

If the business requirement is **2026-11-01 in the Vietnam time zone**, express it directly as a half-open interval:

```sql
SELECT id, created_at
FROM orders
WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07';
```

The interval `[day_start, next_day_start)` is both index-friendly and independent of sub-second end-of-day precision. With `TIMESTAMPTZ`, `created_at::date` also depends on the PostgreSQL session time zone; using it without specifying the business time zone can return a different day than intended. In regions with daylight saving time, both day-start boundaries must be computed from *local calendar dates*, rather than blindly adding exactly 24 hours.

Similar issues arise with `LOWER(email)`, `TRIM(code)`, `ROUND(total_amount)`, `SUBSTRING(...)`, or arithmetic expressions. An index on the raw column stores keys for the **raw values**, not automatically for every function that could be applied to them.

### 2.2. Arithmetic Operations on Columns

```sql
-- Hard to use idx_orders_total_amount directly to find the threshold.
SELECT id
FROM orders
WHERE total_amount * 2 >= 1000000;

-- Equivalent expression for NUMERIC in this case.
SELECT id
FROM orders
WHERE total_amount >= 500000;
```

In the second statement, the threshold is on the right-hand side of the comparison and the indexed column appears untransformed. However, **do not rewrite arbitrary expressions casually**: division, rounding, overflow, binary floating-point numbers, `NULL` values, and business rules can cause two seemingly equivalent formulas to yield different results. Only rewrite when equivalence is proved over the real data domain.

### 2.3. Cases to Recognize

| Condition | Potential issue | Resolution direction |
|---|---|---|
| `created_at::date = ...` | Converts timestamp column to date | Compare using a time-zone-accurate range |
| `LOWER(email) = ...` | Standard index on `email` does not store `LOWER` results | Normalize data or use an expression index `LOWER(email)` |
| `CAST(customer_id AS TEXT) = ...` | Compares key as string instead of `BIGINT` | Convert the parameter to `BIGINT`, keep the column untouched |
| `total_amount * 2 >= ...` | Key in the B-tree is `total_amount`, not the product | Move the threshold to the parameter side if equivalent |
| `COALESCE(status, 'UNKNOWN') = ...` | Search key is the expression result | Write condition on the raw column or consider an expression index |
| `email LIKE '%example.com'` | Pattern starting with `%` does not fix a B-tree prefix | Choose a string-search mechanism matching requirements |

An expression in the `SELECT` list generally affects only result computation cost; key-lookup issues arise primarily when expressions appear in `WHERE`, `JOIN` conditions, or `ORDER BY`. For instance, `SELECT LOWER(email) ... WHERE id = ?` can still look up fast by primary key `id`.

## 3. Data Types Determine Comparison Semantics and Index Characteristics

An index does not store raw bytes blindly. It relies on **data type comparison rules, operators, and collations** to order or match keys. Choosing the wrong type can cause business bugs even when queries run fast.

### 3.1. Identifier Keys, Strings, and Ordering

Saying `10` is less than `2` is false numerically, yet the string `'10'` sorts before `'2'` lexicographically. Consequently:

- Identifiers that are **numeric** in nature and require numeric comparisons should use an appropriate numeric type, such as `BIGINT`.
- Business codes like `'00042'`, phone numbers, postal codes, or third-party codes that must preserve leading zeros and special characters should usually be **strings**; never coerce to numeric merely because values look like digits.
- `UUID` is a structured identifier of its own; do not pick `TEXT` merely to avoid mapping `UUID` in Java if the DBMS supports a native `UUID` type.

Key size also affects how many keys fit on an index page, I/O volume, and write costs. Long text fields with complex collations behave differently from fixed-size numeric keys; yet there is no simplistic rule that "smaller types are always faster" in every workload.

### 3.2. Exact Numbers vs. Approximate Numbers

`NUMERIC(14,2)` fits monetary amounts requiring exact decimal precision. `REAL`/`DOUBLE PRECISION` hold binary approximations; exact equality comparisons on floating-point numbers may fail to reflect business meaning. An index can perform comparisons faithfully per the **stored type**, yet cannot fix bugs caused by rounding or wrong value constraints.

In Java, money is typically represented with `BigDecimal` and passed via `PreparedStatement#setBigDecimal`; avoid converting through `double` and expecting decimal comparisons to retain exactness.

### 3.3. Dates, Times, and Time Zones

Distinguish `DATE` (calendar date), `TIMESTAMP WITHOUT TIME ZONE` (date and time without a time zone), and `TIMESTAMPTZ` (an instant normalized for comparison along the timeline). When querying events for a calendar day in the user's time zone, convert the calendar date into **two boundary instants** before comparing against a timestamp column.

Do not format `created_at` into a string using `TO_CHAR` just to filter by date. Formatting belongs to presentation; lookup conditions should use properly typed temporal values. If the data inherently has only day granularity, a properly modeled `DATE` column may be simpler.

### 3.4. Collation and String Matching

For `TEXT`/`VARCHAR`, collations and operator classes govern how characters sort and match. Depending on the DBMS/collation:

- `'A'` and `'a'` may be treated as distinct or equivalent in comparisons.
- A B-tree index supporting equality may not serve every `LIKE` or `ILIKE` pattern.
- `LIKE 'abc%'` can exploit a prefix range with appropriate index configuration; `LIKE '%abc'` or `LIKE '%abc%'` generally cannot do prefix lookups via a standard B-tree.

In PostgreSQL, certain collations require an operator class such as `text_pattern_ops` to enable B-tree prefix usage for `LIKE 'prefix%'`. Substring searches may need a trigram index (`pg_trgm`) or a specialized search solution. Agree upfront on case sensitivity, Vietnamese diacritics, Unicode normalization rules, and uniqueness constraints: changing collations or normalization can alter both query results and index usability.

## 4. Implicit Type Conversions: Not All Casts Behave the Same

When two operands have different types, the DBMS may **infer the type of a literal or parameter**, cast one operand, or reject the expression. What matters is whether the conversion happens on the **search value side** or on the **indexed column side**, and whether original comparison semantics are preserved afterward.

### 4.1. Converting the Parameter to the Column's Type

With `customer_id BIGINT`, the deliberate way to write this is:

```sql
-- Query illustrating explicit parameter typing in SQL.
SELECT id
FROM orders
WHERE customer_id = CAST('42' AS BIGINT);
```

The `customer_id` column stays untouched and the lookup value is `BIGINT`; the optimizer can probe an index leading with `customer_id`. In PostgreSQL, an untyped string literal like `'42'` is usually typed from context, so `customer_id = '42'` **does not necessarily defeat the index**. Do not conclude that any quotes around a literal cause a table scan.

In SQL sent from Java, pass numeric parameters directly (`setLong`) rather than relying on DBMS coercion. If `CAST` is needed, put it on the **parameter** side with the exact target type after validating input.

### 4.2. Converting the Column to the Parameter's Type

```sql
-- CAST on the column can prevent standard BIGINT key lookups.
SELECT id
FROM orders
WHERE CAST(customer_id AS TEXT) = '42';
```

Here, the condition compares `CAST` outputs rather than the numeric keys stored in the B-tree. Note also that `'42'`, `'042'`, and whitespace follow string comparison rules rather than numeric rules, so changing types affects correctness as well as performance.

Another example in **MySQL**: if `external_code` is `VARCHAR`, querying `external_code = 123` can cause string-to-number conversion. That risks both degrading index lookup capability and treating distinct strings as equal under numeric conversion rules. The right approach is comparing against a string parameter, such as `external_code = '123'`, if the business code is defined as a string. PostgreSQL may reject certain type pairs lacking compatible operators instead of silently coercing like MySQL.

### 4.3. Casting Does Not Always Prevent Index Usage

There is no universal rule that "having `CAST` means no index." A DBMS may simplify a no-op conversion, select a compatible operator, or use an expression index. Conversely, an innocent-looking comparison can still trigger an implicit cast on the column side. Always inspect the **actual column type**, bind parameter type, selected operator, and execution plan on your target DBMS.

Differences often remain hidden between development and production until data grows rapidly, a JDBC driver changes, or the DBMS is upgraded. Functional tests confirm only that the returned rows are right—not how much data the optimizer had to scan to find them.

## 5. Expression Indexes: When Column Transformation Is a True Requirement

Sometimes an application **must** query by an expression, such as case-insensitive email lookup. In that case, the expression result can be stored in a dedicated index.

```sql
CREATE TABLE customers (
    id            BIGINT PRIMARY KEY,
    email         TEXT NOT NULL,
    external_code TEXT NOT NULL
);

CREATE INDEX idx_customers_email ON customers (email);
CREATE INDEX idx_customers_external_code ON customers (external_code);

-- Expression index supporting lookups by LOWER(email).
CREATE INDEX idx_customers_email_lower ON customers (LOWER(email));

SELECT id, email
FROM customers
WHERE LOWER(email) = LOWER('Lan.Nguyen@example.com');
```

`idx_customers_email` stores raw email keys; `idx_customers_email_lower` stores keys transformed by `LOWER`. For the final query, the optimizer can use the expression index when the predicate, operator, and matching context align with the index definition. Exact case handling also depends on collation and specific email normalization rules.

Three common strategies:

| Strategy | When appropriate | Trade-offs |
|---|---|---|
| Compare raw column with properly typed parameter | Condition can be expressed as `=`, `<`, `>=`, or range bounds | Simple, reuses base index; must guarantee semantic equivalence |
| Expression index such as `LOWER(email)` | Repeated queries on a stable transformation supported by the DBMS | Consumes storage and write cost; queries must use matching expressions |
| Normalized column or generated column, then index it | Multiple queries or systems need the shared normalized value | Must define and maintain normalization rules, constraints, and migrations |

In PostgreSQL, a unique index can be created on `LOWER(email)` if business rules require case-insensitive uniqueness, provided existing duplicate data is checked beforehand. Not every expression is valid for indexing: PostgreSQL requires functions used in index expressions to be **IMMUTABLE** under its rules. Operations depending on session time zones, configuration settings, or external state must be evaluated carefully.

An expression index is not the default cure for every non-sargable condition. It adds write overhead on `INSERT`/`UPDATE`, occupies buffer cache and disk, and does not replace choosing proper data types. If a direct range condition on `created_at` can be written as in section 2, that is usually a simpler starting point than adding a date-expression index.

## 6. Connecting to Java: JDBC Parameter Types Are Part of Query Design

In the persistence layer, SQL queries and bind parameter types must be designed together. A practical mapping table:

| PostgreSQL column type | Common Java type | Appropriate JDBC binding |
|---|---|---|
| `BIGINT` | `long`/`Long` | `setLong` or `setObject` with matching type |
| `NUMERIC(p,s)` | `BigDecimal` | `setBigDecimal` |
| `TEXT`, `VARCHAR` | `String` | `setString` |
| `DATE` | `LocalDate` | `setObject` (JDBC 4.2-capable driver) |
| `TIMESTAMPTZ` | `OffsetDateTime` | `setObject` (supported by PostgreSQL JDBC) |
| `UUID` | `UUID` | `setObject` with UUID-capable driver |

Java example filtering orders by **calendar date in Vietnam** and numeric customer ID:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;

public void listOrdersForDay(Connection connection, long customerId, LocalDate day)
        throws SQLException {
    ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
    OffsetDateTime from = day.atStartOfDay(businessZone).toOffsetDateTime();
    OffsetDateTime until = day.plusDays(1)
            .atStartOfDay(businessZone).toOffsetDateTime();

    String sql = """
            SELECT id, created_at, total_amount
            FROM orders
            WHERE customer_id = ?
              AND created_at >= ?
              AND created_at < ?
            ORDER BY created_at
            """;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, customerId); // Matches BIGINT.
        statement.setObject(2, from);     // Matches TIMESTAMPTZ.
        statement.setObject(3, until);

        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                // Map results to domain object or DTO as appropriate.
            }
        }
    }
}
```

`OffsetDateTime` is computed from **the starts of two consecutive days in the business time zone**, so even days with daylight saving transitions have the exact length. Other drivers and DBMSs may require different temporal types or binding methods; the example above targets modern PostgreSQL JDBC. Using `PreparedStatement` also keeps data separate from SQL syntax, avoiding direct string concatenation of inputs.

A common design flaw is accepting `customerId` as a `String` and writing `CAST(customer_id AS TEXT) = ?` just so the query runs with `setString`. The proper fix is **validating and parsing at the application boundary** and binding `BIGINT`; if input is invalid, reject the input rather than patching query typing by casting the entire column.

This principle applies equally to ORMs such as JPA/Hibernate: inspect generated SQL and actual bind types when encountering slow queries. Entity field types, `AttributeConverter` mappings, JPQL/Criteria functions, or ORM-generated SQL expressions can all impact index lookup capability. Never infer performance solely from repository method names.

## 7. Measuring Execution Plans Instead of Guessing From Syntax

In PostgreSQL, use `EXPLAIN` to inspect the estimated plan; when executing the query is permitted, use `EXPLAIN (ANALYZE, BUFFERS)` to observe actual row counts and buffer reads:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07';
```

When reading the plan, inspect:

1. **Access node:** `Index Scan`, `Index Only Scan`, `Bitmap Index Scan`, or `Seq Scan`? A `Seq Scan` is not automatically a defect if most of the table matches.
2. **`Index Cond` and `Filter`:** which predicates locate keys in the index, and which are checked only after reading rows? In some plans, expression evaluation is pushed elsewhere, so read the full tree rather than a single line.
3. **Estimated vs. actual:** wide gaps between estimated `rows` and `actual rows` may signal stale statistics, skewed distributions, or hard-to-estimate predicates.
4. **Actual cost:** rows read and discarded, `shared hit/read` pages, duration, and heap fetch volume. `Index Only Scan` may still need heap checks depending on PostgreSQL's visibility map.

`EXPLAIN ANALYZE` **actually runs the statement**; exercise special care with writes. When comparing two query forms, use the same data, up-to-date statistics, identical parameter types, and a representative workload. Plans for specific literals can differ from prepared statements because of parameter estimation and generic plan selection.

Do not optimize merely to make an index name appear in output. The ultimate goal is lowering total query cost under real load without hurting writes, migrations, or other important queries.

## 8. Synthesis Scenario: Slow Order Lookup After Adding Filters

A Java API looks up orders by customer and creation date. The table already has `idx_orders_customer_created`, yet a developer writes:

```sql
SELECT id, created_at, total_amount
FROM orders
WHERE CAST(customer_id AS TEXT) = :customerId
  AND created_at::date = :day;
```

Both key columns are transformed before comparison. `customerId` is passed as a string, and `day` lacks a time zone definition; the application risks both scanning far more rows and returning wrong orders around midnight.

Fix at the persistence layer:

1. Validate `customerId` as a valid numeric key and bind it as `BIGINT`.
2. Determine the request's time zone (e.g., `Asia/Ho_Chi_Minh`), and compute two consecutive day-start instants using `ZonedDateTime`/`OffsetDateTime`.
3. Write `customer_id = ? AND created_at >= ? AND created_at < ?` to align with the existing `(customer_id, created_at)` index order.
4. Verify functional accuracy near day boundaries, then compare plans and timings on representative data.

If the API also needs case-insensitive email search, that is **a separate filtering requirement**: consider an index on `LOWER(email)` or a normalized column on the customers table. Do not add indexes merely because a query contains a function; measure query frequency, selectivity, write cost, and normalization correctness.

## 9. Principles for Persistence Design

- **Keep key columns untransformed in lookup conditions** whenever possible, especially in `WHERE` and `JOIN`; convert literals or bind parameters to match the column's type.
- **Model data types properly from the schema onward:** numeric IDs, string codes, money, dates, and timestamps have different comparison semantics. Indexing cannot rescue a flawed data model.
- **Define semantics clearly before optimizing:** time zones, collations, case normalization, numeric precision, and `NULL` behavior all determine correctness.
- **Use expression indexes deliberately** when queries genuinely require expressions and the DBMS supports them; weigh storage and write costs.
- **Verify with query plans on realistic data**; never jump to conclusions from `CAST` syntax, index names, or a single run on a tiny table.

Index usability is the product of alignment among **schema, comparison operators, parameter types, SQL expressions, and the optimizer**. In Java systems, the persistence boundary is responsible for keeping that alignment intact as APIs, data, and schemas evolve.
