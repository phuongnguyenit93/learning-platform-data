# Parameterizing Values Instead of Concatenating Condition Strings

When an application queries a database based on user-entered input, search values must often vary per invocation. An easy-to-write yet dangerous approach is concatenating values directly into SQL strings. The right approach is to keep the query structure fixed and pass values via **query parameters** (*bind parameters*).

Parameterization separates two kinds of information: the SQL statement describes the query operation to execute, while parameter values supply concrete data for that execution. The database or driver processes values according to their data types rather than interpreting their contents as part of SQL syntax. This supports safety, correctness, query reuse, and sometimes performance.

## 1. Why Shouldn't Values Be Concatenated into SQL?

Suppose an application needs to look up an account by email. String concatenation might look like this:

```java
String sql = "SELECT account_id, email FROM accounts "
    + "WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
```

This code places input data directly into SQL syntax. If the value contains a single quote, special characters, or an SQL fragment, the resulting query can change meaning or fail with syntax errors. More dangerously, untrusted input can alter query conditions, access out-of-scope records, or perform unintended operations.

This is a common source of **SQL injection**. The issue is not whether an input string is "bad" or "good"; the issue is that the application mixed data with the query control language. Even a legitimate user's name can contain characters that break an SQL statement if concatenated directly.

Beyond security risks, string concatenation makes handling quotes, dates/times, decimals, and `NULL` values error-prone. Two queries differing only in values yet constructed as distinct strings can also reduce opportunities for the DBMS to reuse query plans.

## 2. Parameterization Separates Syntax from Data

With JDBC, use `PreparedStatement` and `?` placeholders:

```java
String sql = """
    SELECT account_id, email
    FROM accounts
    WHERE email = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            long accountId = result.getLong("account_id");
            String accountEmail = result.getString("email");
            // Process found record
        }
    }
}
```

Here:

- The SQL string defines the query structure: which columns to fetch, from which table, and which attribute to compare.
- The `?` marker is a slot receiving a parameter value.
- `setString(1, email)` supplies the value for the first parameter as a string.
- The driver transmits the value separately from the statement so the database treats it as data, not SQL syntax.

JDBC parameter numbering is 1-based. If a query has multiple `?` markers, bind them in the exact order:

```java
String sql = """
    SELECT order_id, total
    FROM orders
    WHERE customer_id = ?
      AND status = ?
      AND total >= ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, customerId);
    statement.setString(2, "PAID");
    statement.setBigDecimal(3, minimumTotal);
}
```

Explicitly binding data types helps the driver pass values matching the columns and expressions. The query keeps the same structure as `customerId`, status, or monetary threshold change.

## 3. How Do Prepared Statements Work?

At a high level, executing a parameterized query typically involves these steps:

```mermaid
flowchart TD
    A[SQL template and placeholders] --> B[Driver sends statement and structure]
    B --> C[Database parses and validates]
    C --> D[Bind parameter values]
    D --> E[Select or reuse execution plan]
    E --> F[Execute with bound data]
    F --> G[Return results]
```

Protocol details and internal ordering depend on the driver, database, and statement preparation mode. Some drivers prepare statements server-side; others may emulate prepared statements client-side or defer preparation. Thus, never assume every `prepareStatement` call creates a long-lived cached server-side plan.

What matters to the developer is the contract separating statement from values. The driver knows where the placeholders are and transmits values via the appropriate protocol. If the application concatenates data into the SQL string before calling `prepareStatement`, using this API no longer protects the concatenated part.

## 4. Parameters Replace Values Only, Not SQL Structure

Standard placeholders represent a **value** inside an expression. They cannot replace table names, column names, keywords, operators, or sort directions.

The following example does not work as intended:

```sql
SELECT *
FROM ?
WHERE customer_id = ?;
```

The first parameter cannot be bound to a table name. SQL needs relational structure during statement parsing; bound values are handled at data positions.

Similarly, you cannot use a placeholder to replace a column name or operator:

```sql
SELECT *
FROM orders
ORDER BY ?;
```

In many DBMSs, that statement sorts by a constant bound value for every row rather than choosing a column by the passed name. Dynamic structural parts must be constructed from a controlled set of choices.

### 4.1. Choosing Sort Columns via Allowlist

If users can sort by creation date or total amount, map the selection to one of a fixed set of column names:

```java
String orderColumn = switch (sortField) {
    case "created" -> "created_at";
    case "total" -> "total_amount";
    default -> "created_at";
};

String direction = descending ? "DESC" : "ASC";

String sql = "SELECT order_id, total_amount, created_at "
    + "FROM orders "
    + "WHERE customer_id = ? "
    + "ORDER BY " + orderColumn + " " + direction;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, customerId);
    // Execute and read results
}
```

`sortField` is never concatenated directly into SQL. The application picks only from predefined column names. Sort direction is likewise chosen from two constants, `ASC` or `DESC`.

This is an **allowlist**: only permitted choices can enter the query structure. Apply the same principle to other dynamic structural elements such as table names, schema names, operators, or function names. Whenever possible, design fixed queries or use a controlled query builder API.

### 4.2. Avoid Using Input Data as SQL Fragments

Do not allow callers to pass arbitrary strings such as `"created_at DESC; ..."` and concatenate them into queries. Simple regex checks rarely cover every syntax variation across DBMSs. An enum set or a mapping from business choices to fixed fragments is far easier to control.

If dynamic queries with many optional conditions are required, construct syntax fragments from predefined conditions in code while binding all corresponding values separately. Never take raw `WHERE`, `ORDER BY`, or `JOIN` clauses supplied by users and concatenate them directly.

## 5. Parameterizing Multiple Optional Conditions

Suppose an order search screen allows filtering by customer, status, and date range. Never build the query by concatenating values into conditions. You can construct the condition structure from valid options while maintaining a list of bound values:

```java
StringBuilder sql = new StringBuilder("""
    SELECT order_id, customer_id, status, created_at
    FROM orders
    WHERE 1 = 1
    """);

List<Object> parameters = new ArrayList<>();

if (customerId != null) {
    sql.append(" AND customer_id = ?");
    parameters.add(customerId);
}

if (status != null) {
    sql.append(" AND status = ?");
    parameters.add(status);
}

if (fromDate != null) {
    sql.append(" AND created_at >= ?");
    parameters.add(fromDate);
}

if (toDate != null) {
    sql.append(" AND created_at < ?");
    parameters.add(toDate);
}

try (PreparedStatement statement = connection.prepareStatement(sql.toString())) {
    for (int i = 0; i < parameters.size(); i++) {
        statement.setObject(i + 1, parameters.get(i));
    }
    // Execute and read results
}
```

In this example, the code appends only fixed SQL fragments owned by the program. Values like customer ID, status, and dates are bound separately. In production code, prefer strongly typed bind methods over generic `setObject`, and ensure each element's type matches its placeholder.

Another option is keeping a fixed query with optional predicates:

```sql
SELECT order_id, customer_id, status, created_at
FROM orders
WHERE (:customer_id IS NULL OR customer_id = :customer_id)
  AND (:status IS NULL OR status = :status);
```

This example uses hypothetical named parameter syntax from some frameworks; plain JDBC SQL does not portably support `:name` syntax directly. Writing optional predicates this way can make it harder for the optimizer to estimate selectivity or utilize indexes in some systems. When condition combinations are few and performance is critical, maintaining a small set of fixed query templates may be better.

## 6. IN and Parameter Lists

One placeholder represents a single value; it does not automatically expand into a multi-value list. Example:

```sql
SELECT order_id, status
FROM orders
WHERE status IN (?);
```

If you bind `"PAID,PENDING"` to `?`, the database treats it as a single string value, not two list elements.

In JDBC, you can generate the exact number of placeholders from the element count while binding each value individually:

```java
List<String> statuses = List.of("PAID", "PENDING");

String placeholders = String.join(
    ", ", Collections.nCopies(statuses.size(), "?")
);

String sql = "SELECT order_id, status FROM orders "
    + "WHERE status IN (" + placeholders + ")";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (int i = 0; i < statuses.size(); i++) {
        statement.setString(i + 1, statuses.get(i));
    }
}
```

Only the count of `?` markers is generated dynamically, not value contents. For an empty list, do not generate `IN ()` because syntax may be invalid or vary across DBMSs. Define business semantics clearly—does an empty list mean no filter, match no rows, or invalid input?—and handle it explicitly before generating SQL.

Some databases support array parameters, table-valued parameters, or temporary table types to pass lists more efficiently. These techniques are DBMS- and driver-dependent.

## 7. LIKE, Wildcards, and Escaping

Parameterization prevents values from being interpreted as SQL syntax, but it does not strip special meaning from `LIKE` wildcards. In SQL:

- `%` matches zero or more characters.
- `_` matches a single character.

Example finding emails starting with a prefix:

```java
String sql = "SELECT account_id, email "
    + "FROM accounts WHERE email LIKE ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, prefix + "%");
}
```

If `prefix` contains `%` or `_`, those characters still behave as wildcards under `LIKE` semantics. If the requirement is matching the literal characters entered by the user, escape wildcard characters and declare the escape character:

```sql
SELECT account_id, email
FROM accounts
WHERE email LIKE ? ESCAPE '!';
```

Before binding, replace `!` with `!!`, `%` with `!%`, and `_` with `!_` in proper order to avoid double escaping. Another escape character can be chosen if specified consistently by the application. Detailed rules must be compatible with the SQL dialect in use.

Distinguish two requirements: "find strings matching a user-supplied pattern" versus "find the exact literal characters entered by the user". Both use parameter binding, but pattern construction differs.

## 8. NULL and Query Parameters

In SQL, `NULL` represents an unknown or inapplicable value. Comparing `column = NULL` does not return `TRUE`; it returns `UNKNOWN`. Consequently, the following query cannot find rows where `email` is `NULL`:

```sql
SELECT account_id
FROM accounts
WHERE email = ?;
```

Binding `NULL` to the placeholder still evaluates an equality comparison with `NULL`, without automatically turning into `IS NULL`. To search for missing values, use dedicated syntax:

```sql
SELECT account_id
FROM accounts
WHERE email IS NULL;
```

If the application has two modes—"filter email by value" and "find missing emails"—model them as two explicit query branches. Do not overload `NULL` as an implicit sentinel meaning both "ignore filter" and "search for NULL values", unless the API contract defines it explicitly and the SQL is structured accordingly.

## 9. Named Parameters in ORMs and Query Builders

JDBC uses positional `?` placeholders. Many frameworks offer named parameters to make code easier to read.

### 9.1. JPA / JPQL

JPQL example using named parameters:

```java
TypedQuery<Account> query = entityManager.createQuery(
    "SELECT a FROM Account a WHERE a.email = :email",
    Account.class
);

query.setParameter("email", email);
List<Account> accounts = query.getResultList();
```

The `:email` name binds to the value passed via `setParameter`. The ORM translates JPQL into SQL tailored to the active DBMS and binds values properly.

If exactly one result is expected, JPA's `getSingleResult()` has its own contract: it can throw `NoResultException` when none exists and `NonUniqueResultException` when more than one exists. If 0..N is acceptable, use `getResultList()`; if 0..1 is desired, handle cardinality explicitly in application or library code.

### 9.2. Criteria API

The Criteria API represents query structure using objects instead of string concatenation:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Account> cq = cb.createQuery(Account.class);
Root<Account> account = cq.from(Account.class);

ParameterExpression<String> emailParameter =
    cb.parameter(String.class, "email");

cq.select(account)
  .where(cb.equal(account.get("email"), emailParameter));

TypedQuery<Account> query = entityManager.createQuery(cq);
query.setParameter("email", email);
List<Account> result = query.getResultList();
```

Criteria APIs help construct structured conditions and bind typed values. Still, when selecting attributes dynamically, the application must restrict choices to permitted attributes; never turn arbitrary input into attribute paths.

### 9.3. Query Builders and Mappers

Query builder or mapper libraries typically support parameterization, though specific APIs differ. Check whether the method you are calling is:

- A value-binding method, such as `eq("email", email)`.
- A raw SQL fragment injection method, such as `raw(...)` or `literal(...)`.
- An identifier, table, or column selector from metadata.

Not every method named "parameter", "value", or "expression" shares the same contract. Whenever raw SQL fragments are used, treat them as syntax requiring explicit control and dedicated review.

## 10. Data Types and Parameter Conversion

Parameter binding is not merely passing strings. Use types matching the column and data semantics:

| Application Data Type | Typical JDBC API |
|---|---|
| String | `setString` |
| Integer | `setInt`, `setLong` |
| Exact decimal | `setBigDecimal` |
| Boolean | `setBoolean` |
| Date | `setDate` or matching date/time API |
| Timestamp | `setTimestamp` or driver-supported temporal type |
| Binary data | `setBytes`, `setBinaryStream` |
| NULL value | `setNull(index, sqlType)` |

For currency, usually use `BigDecimal` instead of `double` to avoid binary floating-point rounding errors. For temporal data, clarify whether columns store dates, UTC instants, or zoned timestamps; drivers and DBMSs can map types differently.

When binding `NULL`, some drivers need to know the target SQL type:

```java
statement.setNull(1, Types.VARCHAR);
```

Using `setObject(index, null)` without specifying a type can behave differently across drivers. Use typed APIs when portability is needed.

## 11. Parameterization and Query Plans

When the SQL structure remains fixed and only bound values change, the DBMS or driver may reuse a prepared statement or execution plan. This can reduce repeated parsing and optimization overhead.

However, do not assume prepared statements are always faster in every scenario. Preparation, caching, driver policies, DBMS internals, and query characteristics all matter. Some systems pick plans based on parameter values or suffer from *parameter sensitivity/parameter sniffing*: the same query matches few rows for value A and huge numbers of rows for value B, making one plan suboptimal for both.

When a query is slow:

1. Verify the query and parameter binding types are right.
2. Inspect execution plans with values representing both common and skewed data.
3. Check statistics, indexes, cardinality estimates, and actual row counts.
4. Check statement caching/preparation mechanisms and driver behavior.
5. Use hints or DBMS-specific strategies only with evidence and a test plan.

Parameterization is first and foremost a correctness and safety contract. Performance optimization requires separate measurement.

## 12. Parameterization in Write Operations

Parameter binding must also be used with `INSERT`, `UPDATE`, and `DELETE`:

```java
String sql = """
    UPDATE accounts
    SET display_name = ?, updated_at = ?
    WHERE account_id = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, displayName);
    statement.setTimestamp(2, Timestamp.from(updatedAt));
    statement.setLong(3, accountId);

    int changedRows = statement.executeUpdate();
}
```

Values are bound separately; the update structure remains fixed. The affected row count can be 0, 1, or many depending on `WHERE`. The application should verify the count against the business contract, e.g., requiring exactly one account to be updated.

For multi-step operations requiring consistency, parameterization does not replace transactions. If updating an account and recording history must happen in a single unit of work, wrap them in a transaction with proper commit/rollback handling. An injection-safe statement can still corrupt data if conditions or transaction boundaries are wrong.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Using `PreparedStatement` is automatically safe even if input strings are concatenated | Directly concatenated parts can still cause injection; bind values and control structural fragments |
| Placeholders can replace table or column names | Standard placeholders represent values only |
| One placeholder accepts an entire list for `IN` | Each value needs its own placeholder or a DBMS-specific array/table parameter |
| Binding `NULL` makes `column = ?` equivalent to `IS NULL` | Comparing against `NULL` yields `UNKNOWN`; `IS NULL` is required |
| Parameter binding automatically escapes `LIKE` wildcards | `%` and `_` remain wildcards under `LIKE` semantics; escape them when literal matching is needed |
| Prepared statements are always faster | They can reuse parsing/plans, yet performance depends on driver, database, and parameter distribution |
| ORMs parameterize every string automatically | Raw fragment or native SQL APIs may require explicit controls |

## 14. Testing and Reviewing Parameterized Queries

When testing, do not test only simple values like `alice@example.com`. Include:

- Strings containing single quotes, backslashes, and Unicode characters.
- Empty strings, whitespace, and long values.
- Values containing `%` or `_` when using `LIKE`.
- `NULL` values and cases with no matching rows.
- Decimals with many digits, negative values, and numeric type boundaries.
- Timestamps across day boundaries, time zones, and daylight-saving transitions if used.
- Empty, single-element, and multi-element `IN` lists.
- Invalid identifier selections when constructing dynamic structural parts.

During code review, verify:

1. Every input value goes through a parameter-binding API.
2. No untrusted value is concatenated directly into SQL.
3. Dynamic table names, columns, operators, and sort directions come strictly from an allowlist.
4. All placeholders are bound completely, in the right order, and with the right types.
5. `NULL`, wildcards, and empty lists have clear semantics.
6. Queries run with least privilege and appropriate data limits.
7. Logs do not leak sensitive parameter values such as passwords, tokens, or personal data.
8. Queries are tested against representative data and execution plans when performance matters.

A good test verifies that strings with special characters are searched as ordinary values without altering query structure. Still, testing does not replace inspecting code paths and verifying that APIs genuinely use parameter binding.

## 15. Design Checklist for Parameterized Queries

1. Can the SQL structure remain fixed?
2. Which parts are data values and must be bound?
3. Are there dynamic structural parts like sort columns, tables, or operators; if so, where is the allowlist?
4. Is each placeholder assigned in the right order and with the right data type?
5. Can `IN` lists be empty or variable-sized?
6. Are `NULL` and `LIKE` conditions expressed accurately for the business rules?
7. Does the JDBC, ORM, or query builder API in use actually bind values or inject raw SQL?
8. Is a transaction required across multiple related write operations?
9. Have query plans been checked with representative parameter values?
10. Do logs and error messages avoid exposing sensitive data?

Parameterization maintains a crisp boundary between query structure and input data. When SQL statements fix the query shape and values are bound separately by type, applications reduce SQL injection risks, prevent formatting bugs, and make query contracts easier to verify. When SQL structure itself must vary, pick from controlled options rather than turning input data into arbitrary query syntax.
