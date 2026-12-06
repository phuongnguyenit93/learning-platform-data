# Distinguishing Parameter Values from SQL Structure in JDBC

In a Java application accessing a relational database with **JDBC (Java Database Connectivity)**, an SQL statement typically has a fixed part and parts that vary per request: the product ID to search for, price range, sort column, list of IDs to filter by, or target table name. However, not every "variable" component can be turned into a **query parameter**.

The most important distinction is:

- **Data values (value):** Use **`?`** placeholders in the SQL statement and pass values using **`setXxx(...)`** methods on **`PreparedStatement`**.
- **SQL structure (structure):** Table names, column names, operators, keywords, sort directions, and SQL expression fragments must be specified using **valid SQL syntax**; they cannot be replaced with a **`?`** to "turn them into SQL code".

Confusing these two categories can produce invalid SQL, yield wrong results, or open the door to **SQL injection** if the application concatenates raw input directly into the statement structure. This lesson from the **Parameterized Queries** chapter explains how to draw that boundary and safely handle SQL parts that need to vary.

## 1. An SQL statement consists of structure and values

Consider a query finding products in a category whose price does not exceed a requested limit:

~~~sql
SELECT id, name, price
FROM products
WHERE category_id = ? AND price <= ?
ORDER BY price ASC
~~~

Here:

| Component | Category | Can use **`?`** parameter? |
| --- | --- | --- |
| **products** | Table name | No |
| **id**, **name**, **price**, **category_id** | Column names | No |
| **SELECT**, **FROM**, **WHERE**, **AND**, **ORDER BY**, **ASC** | SQL keywords and structure | No |
| **=**, **<=** | Comparison operators | Cannot use **`?`** to replace an operator |
| Category ID (e.g., **12**) | Data value | Yes |
| Maximum price (e.g., **499000.00**) | Data value | Yes |

On the Java side, you only bind data to the two **`?`** positions, in left-to-right order:

~~~java
String sql = """
        SELECT id, name, price
        FROM products
        WHERE category_id = ? AND price <= ?
        ORDER BY price ASC
        """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, categoryId);
    statement.setBigDecimal(2, maxPrice);

    try (ResultSet results = statement.executeQuery()) {
        while (results.next()) {
            System.out.println(results.getString("name"));
        }
    }
}
~~~

This example uses a **text block** from Java 15 or later; on older Java versions, regular string literals can be used. The variables **connection**, **categoryId**, and **maxPrice** are supplied by the application context. JDBC parameter indices **start at 1**, not 0.

The JDBC driver receives the SQL statement and the bound values, then sends them to the database using an appropriate mechanism. Whether preparation happens client-side or server-side depends on the driver and DBMS; what matters to the developer is that values are passed as **data** rather than concatenated into SQL syntax.

## 2. **`?`** is a value, not an SQL fragment

Some usages commonly cause confusion:

~~~sql
-- CORRECT: ? stands in a comparison value position.
SELECT id, name FROM products WHERE id = ?;

-- INCORRECT: ? cannot replace a table name.
SELECT id, name FROM ? WHERE id = ?;

-- INCORRECT INTENT: ? cannot select a column name.
SELECT id, name FROM products WHERE ? = ?;

-- INCORRECT: ? cannot replace an operator with the string ">=".
SELECT id, name FROM products WHERE price ? ?;

-- INCORRECT INTENT: ? cannot replace ASC/DESC keywords.
SELECT id, name FROM products ORDER BY price ?;
~~~

In **`WHERE ? = ?`**, even if the DBMS accepts the SQL statement, both **`?`** remain **two values**. Passing the string **`"price"`** to the first parameter produces a comparison with a string value, **not a reference to the `price` column**.

Similarly, in some databases **`ORDER BY ?`** may be accepted, yet the parameter is interpreted as a **constant**; thus it does not sort by the column name entered by the user. In other databases, this statement may be rejected outright. Never rely on this behavior to build a sorting feature.

Another mistake is placing a question mark inside quotes:

~~~sql
-- WRONG: '?' is just the literal character ? inside an SQL string.
SELECT id FROM products WHERE name = '?';

-- CORRECT: ? is a placeholder outside quotes.
SELECT id FROM products WHERE name = ?;
~~~

When using PreparedStatement, **do not add quotes manually** around string values: **`setString(...)`** places the data into the parameter position properly.

## 3. Why does this distinction directly relate to SQL injection?

Suppose an application lets users search for products by name. The following code builds SQL by concatenating data directly:

~~~java
// Unsafe if name comes from untrusted input.
String sql = "SELECT id FROM products WHERE name = '" + name + "'";
Statement statement = connection.createStatement();
ResultSet results = statement.executeQuery(sql);
~~~

The **`name`** value may contain single quotes, SQL keywords, or condition fragments. When concatenated, data can be interpreted as **statement structure**.

Instead:

~~~java
String sql = "SELECT id FROM products WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, name);
    try (ResultSet results = statement.executeQuery()) {
        // Process results.
    }
}
~~~

If a user enters a string with quotes or words like **`OR`** or **`UNION`**, the driver still treats the entire string as the **value of `name`**. This is a core security benefit of parameterized queries.

However, a PreparedStatement **does not protect SQL fragments that the application concatenated beforehand**:

~~~java
// DANGEROUS: sortColumn is concatenated directly into SQL structure.
String sql = "SELECT id, name FROM products ORDER BY " + sortColumn;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    try (ResultSet results = statement.executeQuery()) {
        // ...
    }
}
~~~

Even though PreparedStatement is used, **`sortColumn`** is still parsed as SQL code. Creating a PreparedStatement does not automatically turn an already-concatenated string into safe data. Structural components must be handled using an **allowlist** or fixed SQL templates.

## 4. Common case: choosing **`ORDER BY`** column and direction

Applications often allow sorting a list by **name**, **price**, or **creation date**, in **ascending or descending** order. Both column names and **`ASC/DESC`** keywords belong to **SQL structure** and cannot be bound via **`setString()`**.

The solution is to map input values to **fixed SQL fragments defined by the program**:

~~~java
private static String allowedOrderColumn(String sortBy) {
    switch (sortBy) {
        case "name":
            return "name";
        case "price":
            return "price";
        case "created":
            return "created_at";
        default:
            throw new IllegalArgumentException("Invalid sort column");
    }
}

private static String allowedDirection(String direction) {
    if ("asc".equalsIgnoreCase(direction)) {
        return "ASC";
    }
    if ("desc".equalsIgnoreCase(direction)) {
        return "DESC";
    }
    throw new IllegalArgumentException("Invalid sort direction");
}
~~~

Usage:

~~~java
String column = allowedOrderColumn(sortBy);
String direction = allowedDirection(sortDirection);

String sql = "SELECT id, name, price FROM products " +
             "WHERE category_id = ? ORDER BY " + column + " " + direction;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, categoryId);
    try (ResultSet results = statement.executeQuery()) {
        while (results.next()) {
            System.out.println(results.getString("name"));
        }
    }
}
~~~

In this snippet, **`column`** and **`direction`** can only hold **predefined** SQL strings returned by the validation helpers. The **`categoryId`** value is still bound using **`?`**. This organization separates two responsibilities cleanly:

1. **Decide valid structure:** Pick the column name and sort keyword from a fixed set.
2. **Bind data:** Use `setLong` or the appropriate `setXxx` method for the parameter.

Do not merely validate column names with a regex and assume any syntactically valid identifier is safe to use. A regex may reject dangerous characters, but it **does not decide which columns the user is allowed to access**. An allowlist also captures business requirements and data access boundaries.

## 5. Switching table, schema, or column names safely

Sometimes an application selects a table based on storage version, report type, or data partition. A placeholder cannot replace a table name:

~~~sql
-- Invalid: ? does not represent a table identifier.
SELECT id, created_at FROM ? WHERE created_at >= ?;
~~~

If a table genuinely needs to be chosen at runtime, map from a business value to a **fixed identifier**:

~~~java
private static String allowedTable(String reportType) {
    switch (reportType) {
        case "orders":
            return "order_reports";
        case "returns":
            return "return_reports";
        default:
            throw new IllegalArgumentException("Invalid report type");
    }
}

String table = allowedTable(reportType);
String sql = "SELECT id, created_at FROM " + table +
             " WHERE created_at >= ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setTimestamp(1, since);
    try (ResultSet results = statement.executeQuery()) {
        // Read report.
    }
}
~~~

The same applies to **schema** names, **column** names, **`JOIN`** clauses, and **SQL functions**: only include components selected and permitted by the application. Do not treat quoting an identifier or escaping an arbitrary string as a complete substitute for an allowlist and permission checks.

In multi-tenant systems, selecting a schema or table is also tied to **authorization and data isolation**. Data should only come from a table/schema that the authenticated tenant is allowed to access, even if the identifier looks valid.

## 6. Optional filter conditions: structure changes, values remain bound

A search feature may accept an optional **status** and **maximum price**. When a filter is absent, the SQL does not need the corresponding condition. You can combine **fixed SQL structural fragments** and bind the chosen values:

~~~java
public static void searchProducts(
        Connection connection,
        String status,                 // null means skip filter
        java.math.BigDecimal maxPrice  // null means skip filter
) throws SQLException {
    StringBuilder sql = new StringBuilder(
            "SELECT id, name, price FROM products WHERE 1 = 1");

    if (status != null) {
        sql.append(" AND status = ?");
    }
    if (maxPrice != null) {
        sql.append(" AND price <= ?");
    }
    sql.append(" ORDER BY id");

    try (PreparedStatement statement = connection.prepareStatement(sql.toString())) {
        int index = 1;
        if (status != null) {
            statement.setString(index++, status);
        }
        if (maxPrice != null) {
            statement.setBigDecimal(index++, maxPrice);
        }

        try (ResultSet results = statement.executeQuery()) {
            while (results.next()) {
                System.out.println(results.getLong("id"));
            }
        }
    }
}
~~~

Here **`WHERE 1 = 1`**, **`AND status = ?`**, and **`AND price <= ?`** are **fixed strings in source code**. Input variables only determine **whether to append a permitted filter**, never becoming arbitrary SQL condition text. Binding order must match the order of **`?`** markers in the final SQL statement.

Filters can be organized using dedicated methods, builders, or query helper libraries to keep code readable when many conditions exist. The essential principle remains: **controlled structure, bound values**.

## 7. **`IN`** clauses with a variable number of elements

Suppose a user needs to retrieve multiple products by a list of IDs. The SQL for three IDs is:

~~~sql
SELECT id, name FROM products WHERE id IN (?, ?, ?)
~~~

A single **`?`** corresponds to **one value expression**, not an entire list of values. Therefore:

~~~sql
-- Does not interpret the string "1,2,3" as three independent numbers.
SELECT id, name FROM products WHERE id IN (?);
~~~

If you bind the string **`"1,2,3"`** to **`?`**, the DB receives **one string**, not three parameters. Never concatenate user-supplied IDs directly into SQL to "solve" this.

The standard approach is to generate the **exact number of placeholders**, then bind each ID:

~~~java
public static java.util.List<Long> findExistingIds(
        Connection connection, java.util.List<Long> ids) throws SQLException {
    if (ids == null) {
        throw new IllegalArgumentException("ids must not be null");
    }
    if (ids.isEmpty()) {
        return java.util.Collections.emptyList();
    }
    if (ids.size() > 500) {
        throw new IllegalArgumentException("ID list is too large");
    }

    String placeholders = String.join(
            ", ", java.util.Collections.nCopies(ids.size(), "?"));
    String sql = "SELECT id FROM products WHERE id IN (" + placeholders + ")";
    java.util.List<Long> found = new java.util.ArrayList<>();

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        for (int i = 0; i < ids.size(); i++) {
            statement.setLong(i + 1, ids.get(i));
        }

        try (ResultSet results = statement.executeQuery()) {
            while (results.next()) {
                found.add(results.getLong("id"));
            }
        }
    }
    return found;
}
~~~

The string appended into SQL consists solely of **`?`** symbols and commas generated by the program; **it contains no input ID content**. Each ID is still bound individually. The snippet also handles an empty list (avoiding generating **`IN ()`**, which some databases reject) and blocks lists exceeding a threshold such as 500 elements.

Parameter count limits vary by driver and DBMS. For very large lists, you may need to split the query into chunks, use a temporary table, or use a DB-supported array/table parameter type. There is no single universal limit or syntax across all JDBC drivers.

## 8. **`LIKE`**, **`NULL`**, dates/times, and pagination: still values, but with SQL semantics

The following cases do not require building custom SQL structure from user input, yet the bound values still require understanding SQL semantics:

### 8.1. Searching with **`LIKE`**

~~~java
String sql = "SELECT id, name FROM products WHERE name LIKE ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, prefix + "%");
    // executeQuery() and read ResultSet.
}
~~~

The parameter is a **search pattern value**; the **`%`** appended by the application means matching zero or more characters in a **`LIKE`** expression. If the user-supplied **`prefix`** contains **`%`** or **`_`**, those characters still carry wildcard meaning under SQL rules, even though the value is safely bound against SQL injection.

If the requirement is to search for the exact literal string the user entered, you must **escape wildcards** according to DB syntax—for example, using escape character **`!`** if the DBMS supports the standard **`ESCAPE`** clause:

~~~java
String literal = userText.replace("!", "!!")
                         .replace("%", "!%")
                         .replace("_", "!_");

String sql = "SELECT id, name FROM products " +
             "WHERE name LIKE ? ESCAPE '!'";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "%" + literal + "%");
    // executeQuery() and read ResultSet.
}
~~~

Matching behavior, case sensitivity, and escape syntax can vary across DBMSs; check the dialect in use.

### 8.2. SQL **`NULL`** values

**`NULL`** is still a special SQL value, and SQL comparisons have specific rules:

~~~sql
-- Do not use to check whether a column is NULL.
SELECT id FROM products WHERE deleted_at = ?;

-- If you want rows where deleted_at is NULL:
SELECT id FROM products WHERE deleted_at IS NULL;
~~~

Even when binding NULL to **`deleted_at = ?`**, the comparison expression does not become an **`IS NULL`** condition. If you need to switch between matching a value and matching NULL, choose the appropriate **condition template** and bind values when present.

To bind NULL with an explicit SQL type, use **`setNull(index, java.sql.Types.TIMESTAMP)`** or a typed **`setObject`** overload, depending on the API/driver.

### 8.3. Date/time, numbers, and binary data

The SQL structure stays fixed:

~~~sql
SELECT id FROM orders WHERE created_at >= ? AND total_amount <= ?
~~~

Variable values are bound with matching types, such as **`setTimestamp(1, ...)`** and **`setBigDecimal(2, ...)`**. Do not concatenate date or currency strings into SQL and rely on OS or database formatting settings. You can use **`java.time`** temporal types with **`setObject`** under JDBC 4.2 if the driver supports the corresponding Java/SQL types.

### 8.4. **`LIMIT`** and **`OFFSET`**

Row counts and pagination offsets are **numeric values**, though which positions can be bound depends on each DB's SQL syntax:

~~~sql
-- Example on a DB/driver supporting binding in LIMIT and OFFSET:
SELECT id, name FROM products ORDER BY id LIMIT ? OFFSET ?
~~~

If the dialect supports it, the application can call **`setInt(1, pageSize)`** and **`setLong(2, offset)`**, after verifying `pageSize > 0`, capping `pageSize`, and ensuring `offset` is non-negative and does not overflow during calculation. Do not assume this syntax works on every DB: some DBMSs use **`FETCH FIRST`**, **`OFFSET ... ROWS`**, or other constructs.

## 9. Distinguishing three operations: binding data, choosing structure, and checking permissions

A secure application must address three distinct concerns:

| Task | Appropriate Tool | Examples |
| --- | --- | --- |
| **Pass data values** | **`?`** placeholder and **`PreparedStatement.setXxx(...)`** | `categoryId`, `maxPrice`, `email`, creation date |
| **Select valid SQL structure** | Allowlist, enum, fixed SQL, query builder | Sort column, `ASC/DESC` direction, report type |
| **Check permissions/business rules** | Service/repository checks, DB authorization | Which tenant's orders may this user view? |

**Parameterized queries do not automatically enforce access control.** For example, **`WHERE tenant_id = ?`** safely separates data from syntax, but the application must still obtain `tenantId` from the authenticated context and verify permissions properly. Binding an arbitrary `tenantId` supplied by the user does not create tenant isolation security.

Nor should an allowlist permit SQL structures that are inappropriate for the business domain. Allowed column names, tables, and statements must be determined by data access design and user permissions.

## 10. Mistakes to avoid

| Common Mistake | Consequence | Fix |
| --- | --- | --- |
| Using **`FROM ?`** to select a table name | Placeholders do not represent table identifiers. | Map business values to allowed tables. |
| Using **`ORDER BY ?`** with a column name | May sort by a constant or be rejected by the DB. | Choose column names from a fixed allowlist. |
| Using **`WHERE price ? ?`** to pick an operator | Parameters do not replace SQL operators. | Choose fixed expressions/operators from an allowed set. |
| Concatenating **`sortColumn`** into SQL unchecked | Can enable SQL injection in the structural part. | Allowlist columns, sort directions, and expressions. |
| Using **`IN (?)`** and binding string **`"1,2,3"`** | DB receives one value instead of three. | Generate multiple placeholders or use specialized array/table mechanisms. |
| Using **`'? '`** or **`'?'`** as a placeholder | A question mark inside a literal is not a marker. | Place **`?`** outside quotes. |
| Binding **`NULL`** and using **`= ?`** to match NULL | Does not behave like **`IS NULL`**. | Choose an `IS NULL` condition when appropriate. |
| Using **`LIKE ?`** and assuming **`%`**, **`_`** are always literal | Wildcards still have meaning in `LIKE`. | Escape patterns when literal search is required. |
| Assuming all JDBC drivers support **`LIMIT ? OFFSET ?`** | SQL may be invalid in some dialects. | Verify syntax and binding support for the DB/driver. |
| Assuming PreparedStatement makes all SQL parts safe | Structural strings concatenated before prepare are still parsed as SQL. | Control structure before creating PreparedStatement. |

## 11. Decision flow for writing dynamic queries

~~~mermaid
flowchart TD
    A[Which query part needs to vary?] --> B{Is it a data value?}
    B -- Yes --> C[Use ? placeholder and setXxx]
    B -- No --> D{Is it an allowed variable SQL structure?}
    D -- Yes --> E[Map choice to a fixed SQL fragment]
    D -- No --> F[Reject request]
    C --> G[Validate types, bounds, and permissions]
    E --> G
    G --> H[Create PreparedStatement and execute]
~~~

Decision examples:

1. **Filter by email:** Email is a value → **`WHERE email = ?`** and **`setString`**.
2. **Sort by price:** Column name is structure → allowlist **`price`**, then append fixed string **`ORDER BY price`**.
3. **Toggle ascending/descending:** **`ASC/DESC`** are keywords → validate choice and use fixed strings.
4. **Filter by ID list:** Placeholder count is generated from element count; each ID still uses **`setLong`**.
5. **Add optional condition:** Only append predefined SQL clauses, then bind corresponding values.

## 12. Self-check questions

1. Why does **`setString(1, "price")`** not make **`ORDER BY ?`** sort by the `price` column?
2. In a query that must choose among three fixed tables, what is the safe way to select the table name?
3. Why is concatenating an untrusted column name string into SQL still dangerous even if the application calls **`prepareStatement()`**?
4. For a list of four IDs, how many placeholders are needed for **`IN`** and how should they be bound?
5. Can **`WHERE deleted_at = ?`** with a NULL parameter replace **`IS NULL`**?
6. What is the difference between **safe data binding** and **data access authorization**?

**Takeaway:** In JDBC, **`PreparedStatement`** accepts **values** via parameters bound with the right type and position; it does not use **`?`** to replace table names, column names, keywords, operators, or entire SQL clauses. When structure must vary, select from **fixed, permitted, and permission-checked** SQL parts, then bind data values separately. This boundary keeps queries semantically accurate, maintainable, and resistant to SQL injection.
