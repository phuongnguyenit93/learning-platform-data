# SQL Injection and the Role of Parameterized Queries

> **Chapter:** Data Security  
> **Module:** DATABASE_FUNDAMENTALS

A login page receives a username and password and queries the accounts table. If the application concatenates user input directly into the SQL string, an entered value can alter the structure of the statement. When that happens, the database may interpret part of the input as SQL syntax instead of treating it solely as data. This vulnerability is called **SQL injection**.

The core defense is a **parameterized query**: writing the SQL statement with parameter placeholders and passing values through the driver/DBMS API. The database system processes the statement part and the data part across separate boundaries, so the content of a parameter cannot turn into SQL operators, clauses, or new statements.

This lesson explains how SQL injection arises, its impacts, how to use parameterized queries in common environments, and cases that require separate handling such as table names, column names, sort order, and dynamic SQL. The content belongs to the **DATABASE_FUNDAMENTALS** module, connecting SQL, database management systems, keys and constraints, transactions, access privileges, and secure data operations.

## Learning Objectives

After this lesson, you will be able to:

1. Explain SQL injection and identify the root cause when an application concatenates input data into SQL statements.
2. Analyze a login query example vulnerable to injection and describe why the statement structure changes.
3. Use parameterized queries to pass values safely through the driver.
4. Distinguish value parameters from table names, column names, operators, and SQL keywords.
5. Build allowlists for dynamic SQL parts that cannot be passed as parameters.
6. Recognize risks in ORMs, stored procedures, search queries, and value lists.
7. Combine parameterization with input validation, least privilege, safe error handling, and secure logging.
8. Perform controlled testing to verify that inputs cannot alter query structure.
9. Recognize placeholder syntax differences across certain DBMSs and drivers.

## 1. What Is SQL Injection?

### 1.1. A SQL Statement Has Two Parts to Keep Separate

A query typically contains:

- **SQL structure:** keywords, operators, object names, conditions, and how data is combined.
- **Data values:** usernames, order IDs, search keywords, dates, or values supplied by the application.

Example:

```sql
SELECT student_id, full_name
FROM students
WHERE student_code = 'HV001';
```

In this example, `SELECT`, `FROM`, `WHERE` are structure. `HV001` is the value to compare.

When an application concatenates input into a SQL string, this boundary can be broken. Input containing quotes, operators, or special syntax can cause the DBMS to parse the statement differently from what the developer intended.

### 1.2. Example of a Vulnerable Login Query

Suppose an application builds a statement via string concatenation:

```text
username = input_from_form
sql = "SELECT user_id FROM app_users WHERE username = '" + username + "'"
```

This is **pseudocode illustrating an unsafe practice**, not a pattern to deploy. If normal input is `an.nguyen`, the expected SQL takes the form:

```sql
SELECT user_id
FROM app_users
WHERE username = 'an.nguyen';
```

However, if a user enters a string containing a quote and a logical expression, the input can break out of the string literal the developer intended. Example for study-environment testing:

```text
' OR '1'='1' --
```

If concatenated directly, the statement can become:

```sql
SELECT user_id
FROM app_users
WHERE username = '' OR '1'='1' --';
```

In DBMSs that support comment syntax like this example, everything after the comment marker is ignored during parsing. The expression `'1'='1'` is always true, so the condition may return multiple accounts instead of only the requested one.

**Key point:** unsafe input changed the structure of the SQL statement. This is not simply a user entering an unusual username.

### 1.3. Why Filtering Quotes Is Not the Core Solution

Some common flawed approaches:

- Stripping all single quotes from input.
- Replacing quotes with another string via custom code.
- Blocking a few keywords like `SELECT`, `UNION`, or `DROP`.
- Checking only whether input contains semicolons.
- Relying on a regular expression to catch every dangerous SQL syntax.

These approaches easily miss syntax variants, encodings, comments, functions, data types, and DBMS differences. They can also corrupt legitimate data such as personal names or search queries containing apostrophes.

**The primary solution is parameterization**, not writing custom SQL syntax filters.

## 2. What Can SQL Injection Cause?

Severity depends on the privileges of the connecting account, query structure, DBMS configuration, and data accessible to the application.

### 2.1. Reading Data Beyond Intended Scope

An attacker can broaden query conditions, retrieve rows not belonging to the current user, or combine data from other tables if the SQL and privileges permit.

For example, an application intends to display only the current user's profile. If the filter condition is altered, data from other accounts can be returned.

### 2.2. Bypassing Authentication or Authorization Checks

If a login query is built with unsafe string concatenation, logical expressions can skew authentication conditions. A similar flaw in an authorization query can cause the application to access records outside the user's scope.

Do not treat hiding UI buttons as an authorization mechanism. The server must check permissions and record scope on every request.

### 2.3. Modifying or Deleting Data

If a query path has write privileges and allows input to influence SQL structure, consequences can include updating wrong rows, altering statuses, or deleting data. Whether multiple statements can run in a single call depends on the DBMS, driver, and configuration; never assume every environment supports or blocks that.

### 2.4. Causing Service Disruption

Manipulated queries can trigger large data scans, resource-intensive queries, or repeated errors. This can spike CPU, I/O, connection counts, and application latency.

### 2.5. Information Leakage Through Errors

Detailed SQL error messages can expose:

- Table, column, or schema names.
- DBMS type and version.
- Query structure.
- File paths, object names, or implementation details.
- Input values and sensitive data if the application logs without controls.

Applications should return generic messages with a correlation ID for troubleshooting. Technical details should be logged where access controls and data protection policies apply.

## 3. Common Types of SQL Injection

The names below describe how the vulnerability is observed or exploited. An application may suffer from several forms at once.

| Type | Characteristics | Observable Signs |
|---|---|---|
| **In-band** | Results are returned via the same channel used to send the query | Query content or unintended data appears in the response |
| **Error-based** | Relies on DBMS errors to infer structure or information | Response changes when input triggers parse/type errors |
| **UNION-based** | Causes the query to combine results from another source if structure allows | Column count/data type mismatches or unintended data appears |
| **Boolean-based blind** | Inferred from response differences when a condition is true/false | Page content, row count, or response status changes |
| **Time-based blind** | Inferred from response time differences | Unusual latency depending on input condition |
| **Second-order** | Input is stored first, then concatenated unsafely into SQL in a later step | Vulnerability surfaces in background jobs, reports, or admin actions |

You do not need to know how to craft complex payloads to defend against it. What matters is understanding that **anywhere untrusted data is concatenated into SQL structure poses a risk**, including data previously stored in the database.

### 3.1. Second-Order Injection

A value can be saved safely using a parameterized query, yet another job later reads that value and concatenates it into dynamic SQL. If the second job fails to parameterize properly, the vulnerability still exists.

Therefore, do not mark a data field as "trusted" simply because it already sits in the database. Data can originate from users, imports, integrations, or legacy systems.

### 3.2. Stored Procedures Are Not Automatically Safe

Stored procedures can be safe when using parameters and proper execution APIs. However, if a procedure concatenates input strings into dynamic SQL and executes it, it can still be vulnerable to SQL injection.

**Calling something a stored procedure is not proof of safety.** You must inspect how SQL is constructed and executed inside it.

## 4. How Do Parameterized Queries Work?

### 4.1. Write the Structure First, Pass Values Separately

Instead of constructing a complete SQL string by concatenating data, the application sends:

1. A SQL statement containing parameter placeholders.
2. A list of values corresponding to each position.

The DBMS or driver handles values according to the parameter's data type. Data is not parsed as part of the statement's SQL syntax.

Conceptual example:

```sql
SELECT student_id, full_name
FROM students
WHERE student_code = $1;
```

The application passes `HV001` for the first parameter. If the value is a string resembling SQL syntax, it is still processed as **a string value**, never becoming a new condition.

### 4.2. Understanding via Diagram

```mermaid
flowchart TD
    A["Application receives input"]
    B["SQL template\nWHERE username = $1"]
    C["Parameter value\nuser-supplied string"]
    D["Driver / DBMS binds parameter"]
    E["Execute statement\nwith value as data"]
    F["Result"]
    A --> B
    A --> C
    B --> D
    C --> D
    D --> E --> F
```

The SQL statement and the values are passed separately. That is the boundary preventing user data from altering statement structure.

### 4.3. Parameterization Is Not Manual String Escaping

When using the proper API, developers do not manually add quotes or replace special characters to build SQL literals. The driver is responsible for transmitting values according to its protocol and rules.

Do not write:

```text
sql = "SELECT ... WHERE username = '" + escape(username) + "'"
```

Write queries with placeholders and pass values via parameters. Custom escaping is error-prone across encodings, data types, quotes, and DBMSs.

### 4.4. Prepared Statements and Parameterized Queries

The terms are related, though not always strictly synonymous:

- **Parameterized query:** a SQL statement using placeholders that receives values via parameters.
- **Prepared statement:** an object/mechanism that prepares a statement and executes it with parameters; may be managed by the driver or server.
- **Server-side prepare:** the DBMS prepares/retains statement state on the server.
- **Client-side emulation:** some drivers may emulate parts of the mechanism on the client side depending on configuration.

Whichever mechanism the driver uses, the application must use the binding API supported by the driver's documentation and avoid concatenating data into SQL. Do not assume every API call named "prepare" is implemented identically across all products.

## 5. Parameterized Query Examples in Common Environments

Placeholders depend on the driver and DBMS. **Do not guess placeholder symbols**; follow the documentation of the API in use.

### 5.1. PostgreSQL with the $1 Placeholder

SQL example:

```sql
SELECT student_id, full_name
FROM students
WHERE student_code = $1;
```

Example with Node.js and the `pg` driver:

```javascript
const result = await client.query(
  "SELECT student_id, full_name FROM students WHERE student_code = $1",
  [studentCode]
);
```

The first parameter in the array is bound to `$1`. If `studentCode` contains quotes or strings resembling SQL syntax, it remains the value of the condition.

### 5.2. Python with Psycopg

With Psycopg, value placeholders are typically written as `%s`:

```python
cur.execute(
    "SELECT student_id, full_name FROM students WHERE student_code = %s",
    (student_code,)
)
row = cur.fetchone()
```

The comma in the single-element tuple creates a proper tuple. Do not use Python string formatting operators or f-strings to embed values into SQL.

Unsafe example:

```python
# DO NOT USE
sql = f"SELECT student_id FROM students WHERE student_code = '{student_code}'"
cur.execute(sql)
```

### 5.3. Python with SQLite

Python's `sqlite3` API uses the `?` placeholder:

```python
cursor.execute(
    "SELECT student_id, full_name FROM students WHERE student_code = ?",
    (student_code,)
)
row = cursor.fetchone()
```

The value is passed in the second argument. Do not use string concatenation to build SQL statements.

### 5.4. Java JDBC

JDBC typically uses the `?` placeholder and `PreparedStatement`:

```java
String sql =
    "SELECT student_id, full_name FROM students WHERE student_code = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, studentCode);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            long studentId = result.getLong("student_id");
            String fullName = result.getString("full_name");
        }
    }
}
```

JDBC parameter indices start at **1**. Use `setString`, `setLong`, `setDate`, or the method matching the data type instead of converting everything to strings.

### 5.5. SQL Server with Named Parameters

With ADO.NET, named parameters can be used:

```csharp
using (var command = new SqlCommand(
    "SELECT StudentId, FullName FROM dbo.Students WHERE StudentCode = @code",
    connection))
{
    command.Parameters.Add("@code", SqlDbType.NVarChar, 24).Value = studentCode;

    using (var reader = command.ExecuteReader())
    {
        while (reader.Read())
        {
            // Read results.
        }
    }
}
```

Explicitly declaring parameter types and lengths prevents unintended type inference and makes queries easier to audit.

### 5.6. Comparing Placeholders

| Environment | Example Placeholder | How Values Are Passed |
|---|---|---|
| PostgreSQL protocol/pg driver | `$1`, `$2` | Separate value array |
| Psycopg | `%s` | Parameter tuple/list |
| Python sqlite3 | `?` | Parameter tuple/list |
| Java JDBC | `?` | `setString`, `setLong`... |
| SQL Server ADO.NET | `@code` | `Parameters.Add(...)` |
| MySQL Connector/J | `?` | `PreparedStatement` |
| MySQL Connector/Python | `%s` or driver-specific placeholder | Parameter tuple/dictionary |

Placeholder notation is not universal SQL syntax. A SQL statement using `%s` for Psycopg cannot run as-is on JDBC.

## 6. Building a Secure Login Flow

A login query should never concatenate usernames or passwords into SQL. Looking up the account and verifying the password must be separated.

### 6.1. Account Lookup Query

```sql
SELECT user_id, username, password_hash, account_status
FROM app_users
WHERE username = $1;
```

The application binds `username` to `$1`, then checks account status and verifies the password using an appropriate hash verification function.

Passwords must not be stored in plaintext. Passwords must be hashed with a dedicated password-hashing algorithm with salt and appropriate cost parameters. Parameterization protects SQL structure; it **does not replace** password storage and verification policy.

### 6.2. Avoid String-Concatenated Auth Conditions

A dangerous pattern is:

```text
SELECT user_id
FROM app_users
WHERE username = '<input username>'
  AND password = '<input password>';
```

If both inputs are concatenated directly, either can affect syntax. Use parameters for all values and verify hashes at the application layer or per appropriate authentication design.

### 6.3. Do Not Rely Only on Whether a Row Was Returned

After looking up the account:

1. Check whether the account exists.
2. Check the account status.
3. Verify the password against the stored hash.
4. Check lockout policy, MFA, or additional requirements if any.
5. Issue a session/token after successful authentication.
6. Return an appropriate message, avoiding revealing too much about whether the username exists.

Parameterization addresses injection risk in the query; the overall authentication workflow still needs other security measures.

## 7. Parameterizing Multiple Values and Data Types

### 7.1. Multi-Condition Queries

Each value must be bound separately:

```sql
SELECT order_id, order_date, total_vnd
FROM orders
WHERE customer_id = $1
  AND status = $2
  AND order_date >= $3
ORDER BY order_date DESC;
```

The application passes customer ID, status, and start date in order. Avoid building a condition string by concatenating inputs.

### 7.2. Value Lists in an IN Clause

A placeholder represents **a single value**, and does not automatically expand into a multi-element list in every driver.

With PostgreSQL, you can use an array and the `ANY` operator:

```sql
SELECT order_id, status
FROM orders
WHERE order_id = ANY($1);
```

The application passes an array of the appropriate type. With other drivers, you may need to generate placeholders matching the element count, while **each value is still bound separately**. Only the number of placeholders is generated from program structure; never treat an input string as a SQL fragment.

If the list is empty, handle it explicitly according to business logic instead of generating invalid SQL.

### 7.3. Data Types Should Be Passed with the Proper Type

Example with integer, date, and currency parameters:

```sql
SELECT order_id, total_vnd
FROM orders
WHERE customer_id = $1
  AND order_date >= $2
  AND total_vnd >= $3;
```

Pass `customer_id` as an integer, `order_date` as a date type, and `total_vnd` as an exact numeric type. Do not convert everything into strings and ask the DBMS to implicitly cast them.

Properly typed binding makes queries clearer and reduces type-conversion, date-format, decimal-separator, or timezone errors.

### 7.4. LIKE and Wildcard Characters

Parameterization prevents values from altering SQL syntax, but `%` and `_` remain `LIKE` wildcards. This is **search semantics**, not SQL injection.

Example searching for strings starting with a keyword:

```sql
SELECT student_id, full_name
FROM students
WHERE full_name LIKE $1;
```

The application can pass a value with `%` appended if prefix matching is desired. If literal matching is required where `%`/`_` are treated as ordinary characters, escape the wildcards according to the DBMS's `LIKE` rules and declare an appropriate `ESCAPE` clause. Do not confuse wildcard escaping with anti-injection controls.

## 8. Table Names, Column Names, and ORDER BY: Parts That Are Not Parameter Values

This is the most important exception when designing dynamic queries.

### 8.1. Placeholders Are for Values, Not Object Names

The following statement does not work the way many beginners expect:

```sql
SELECT *
FROM $1;
```

`$1` cannot represent a table name in standard PostgreSQL syntax. Likewise, value placeholders cannot substitute for column names, `ASC`/`DESC` keywords, or operators.

### 8.2. Use Allowlists for Structural Choices

Suppose the UI allows sorting by name or creation date. Map the external choice to a fixed set of column names:

```python
allowed_sort_columns = {
    "name": "full_name",
    "created": "created_at",
}

sort_key = request.args.get("sort", "created")
sort_column = allowed_sort_columns.get(sort_key)

if sort_column is None:
    raise ValueError("Unsupported sort field")

sql = (
    "SELECT student_id, full_name, created_at "
    "FROM students "
    f"ORDER BY {sort_column} DESC "
    "LIMIT %s"
)
cursor.execute(sql, (page_size,))
```

In the example, `sort_column` can take only one of the two strings defined by the program. `page_size` is still bound as a value. Never concatenate a user-submitted sort string directly into SQL.

### 8.3. Sort Direction Also Needs an Allowlist

Do not accept arbitrary input for `ASC`/`DESC`. You can map it:

```python
allowed_directions = {
    "asc": "ASC",
    "desc": "DESC",
}

direction_key = request.args.get("direction", "desc").lower()
direction = allowed_directions.get(direction_key)

if direction is None:
    raise ValueError("Unsupported sort direction")
```

After allowlist verification, structural fragments can be assembled from program-controlled constants. Filter values must still be bound.

### 8.4. When Dynamic Object Names Are Truly Needed

If business requirements demand dynamic table or schema selection, you must:

1. Permit only names from an application-managed list.
2. Verify access privileges on the object.
3. Use the driver/DBMS's identifier-quoting function when assembling a verified name.
4. Never treat identifier quoting as a substitute for an allowlist.
5. Keep filter values in separate parameters.

Identifier quoting protects object-name syntax per DBMS rules; an allowlist restricts **which objects the user is permitted to select**. The two serve different purposes.

## 9. ORMs, Query Builders, and Raw SQL

ORMs map tables to objects and typically provide parameterized APIs. However, using an ORM does not automatically guarantee every query is safe.

### 9.1. Parameterized Filter APIs

Example of an ORM with an expression API:

```text
Student.query.filter(Student.student_code == student_code)
```

This is an API style that can generate conditions with parameters. Check your specific ORM and version, though structured expression building is generally safer than SQL string concatenation.

### 9.2. Raw SQL Can Still Be Dangerous in an ORM

A snippet such as:

```text
sql = f"SELECT * FROM students WHERE student_code = '{student_code}'"
db.execute(sql)
```

remains unsafe string concatenation even when dispatched through an ORM. Use the ORM's or driver's parameter-binding API.

### 9.3. Query Builders Do Not Replace Structural Validation

Query builders help construct SQL via structured APIs. However, if the application passes untrusted strings into a raw expression API, literal SQL API, or unchecked object name, vulnerabilities can still appear.

Clearly identify which APIs accept **values**, which accept **SQL expressions**, and which accept **identifiers**.

## 10. Stored Procedures and Dynamic SQL

Stored procedures can encapsulate business logic near the DBMS and control privileges. However, dynamic SQL inside a procedure must be parameterized.

### 10.1. SQL Server: Use sp_executesql with Parameters

Illustrative example passing values separately:

```sql
DECLARE @sql nvarchar(max) =
    N'SELECT StudentId, FullName
      FROM dbo.Students
      WHERE StudentCode = @code';

EXEC sys.sp_executesql
    @sql,
    N'@code nvarchar(24)',
    @code = @StudentCode;
```

The `@StudentCode` value is passed as a parameter of the dynamic SQL statement. Avoid concatenating values directly into `@sql`.

### 10.2. PostgreSQL: EXECUTE ... USING

In PL/pgSQL, `EXECUTE` with `USING` can pass values:

```sql
DO $$
DECLARE
    v_code text := 'HV001';
    v_count bigint;
BEGIN
    EXECUTE
        'SELECT count(*) FROM students WHERE student_code = $1'
        INTO v_count
        USING v_code;

    RAISE NOTICE 'Matched rows: %', v_count;
END
$$;
```

`USING` binds values to placeholders in dynamic statements. If dynamic table or column names are needed, handle identifiers separately with appropriate formatting/quoting mechanisms and allowlists.

### 10.3. Principles for Auditing Procedures

- Inspect every place SQL strings are concatenated.
- Check whether input parameters are bound or merely interpolated into strings.
- Check whether dynamic table/column names have allowlists.
- Identify execution rights and owner privileges.
- Check whether errors leak SQL statements or sensitive data.
- Test success paths, error paths, and stored-then-reused data.

## 11. Defense in Depth

Parameterized queries are the primary defense against SQL injection, yet a secure application needs multiple layers.

### 11.1. Business Input Validation

Validate types, lengths, value ranges, and formats:

- Student code has valid length.
- ID is a positive integer within the permitted range.
- Start date does not exceed end date per business rules.
- Status belongs to a defined set of values.
- Sort options belong to an allowlist.

Input validation protects business logic and data quality. It **does not replace parameterization**, because even business-valid strings must still be bound properly.

### 11.2. Least Privilege for Application Accounts

The application's connection account should hold only needed privileges:

- Read APIs need only read access to permitted tables/views.
- Write services may operate only on required schemas and tables.
- Do not use superuser or DBA accounts for ordinary application connections.
- Separate migration/admin accounts from runtime accounts.
- Restrict privileges to create functions, extensions, schemas, or run system tasks unless needed.

If a vulnerability occurs, least privilege limits the blast radius.

### 11.3. Safe Error Handling

The application should:

- Return generic errors without displaying stack traces or internal SQL to users.
- Log error codes, request IDs, and minimal context for investigation.
- Never log passwords, tokens, connection strings, or sensitive data.
- Distinguish authentication errors, data errors, and system errors.
- Never continue a failed transaction as if prior statements succeeded.

### 11.4. Protection at the Data Layer

Primary keys, foreign keys, `UNIQUE`, `CHECK`, and transactions protect data integrity. They do not prevent SQL injection on their own, but help the DBMS reject invalid states and limit mistakes.

### 11.5. WAF and Network Filtering as Supplemental Layers

A Web Application Firewall can detect some suspicious input patterns, but may have false positives/false negatives and lacks full context of application queries.

Do not use a WAF as an excuse to skip parameterization. Vulnerabilities must be fixed where SQL statements are constructed and executed.

## 12. Controlled SQL Injection Testing

Testing should only be performed on systems you own or are authorized to assess, preferably local/staging environments with synthetic data.

### 12.1. Verify Inputs Do Not Alter Structure

For a student lookup field, test values such as:

- Normal string: `HV001`.
- String with quote: `HV'001`.
- String containing `%` or `_` during searches.
- String resembling a logical expression that is not valid data.
- Unicode strings and accented characters.
- Long strings at the permitted boundary.

Expected behavior with parameterized queries:

- The SQL statement keeps its exact structure.
- The value is compared strictly as data.
- No extra rows outside the condition appear.
- No syntax parse errors occur due to parameter content.
- No unintended data changes occur.

### 12.2. Comparing Unsafe vs. Safe Queries in the Lab

In a test database with two dummy students:

```sql
CREATE TABLE lab_students (
    student_id integer PRIMARY KEY,
    student_code text NOT NULL UNIQUE
);

INSERT INTO lab_students (student_id, student_code)
VALUES (1, 'HV001'), (2, 'HV002');
```

Safe query:

```sql
SELECT student_id, student_code
FROM lab_students
WHERE student_code = $1;
```

When binding `'HV001'`, the result matches only that record. When binding a string resembling SQL syntax, the DBMS still treats it as a single value and typically returns no matching rows.

You do not need destructive payloads to prove parameterization works. Inspect query structure, results, and logs in an authorized environment.

### 12.3. Types of Testing

| Type | Purpose |
|---|---|
| **Unit test** | Verify repository/DAO passes parameters instead of concatenating strings |
| **Integration test** | Run against a test DBMS to verify binding and data types |
| **Code review** | Spot string concatenation, raw SQL, dynamic identifiers, and risky procedures |
| **Static analysis** | Detect untrusted data flows reaching SQL execution sinks |
| **Dynamic security test** | Test application behavior in an authorized environment |
| **Regression test** | Ensure fixes do not break search, login, or reporting |

### 12.4. Testing Second-Order Injection

Create test data containing special characters, save it via a parameterized query, and then run jobs that consume that data:

- Scheduled reports.
- Data exports.
- Background jobs.
- Administrative functions.
- Stored procedures or dynamic queries.

The goal is to find places where stored data is read back and concatenated unsafely into SQL.

## 13. Common Implementation Mistakes

| Mistake | Why It Is Risky | Fix |
|---|---|---|
| Concatenating input into SQL | Data can become syntax | Use parameterized queries |
| Using f-strings/format to fill values | Still string concatenation before execution | Use the driver's binding API |
| Manually escaping quotes | Encoding/DBMS differences easily break it | Never hand-craft SQL literals |
| Using placeholders for table/column names | Placeholders are normally for values only | Allowlist identifiers and quote per DBMS |
| Passing input directly into `ORDER BY` | Users can control SQL structure | Map choices through an allowlist |
| Assuming ORMs are always safe | Raw SQL in an ORM can still concatenate strings | Use expression/bind APIs and review raw SQL |
| Assuming stored procedures are always safe | Dynamic SQL inside may concatenate strings | Use dynamic parameters and allowlisted identifiers |
| Filtering only a few keywords | Fails to cover syntax and variants | Parameterize at every execution point |
| Trusting data already stored in the DB | Data may be reused in dynamic SQL | Trace data flows end-to-end |
| Using overly broad DB accounts | Increases impact if a flaw occurs | Least privilege and role separation |
| Returning detailed SQL errors to the UI | Leaks schema and internal info | Generic messages, controlled logs |
| Relying solely on a WAF | Does not fix the root cause in code | Fix the queries and add regression tests |

## 14. Process for Reviewing a Query

When reviewing code containing SQL queries, ask in order:

1. **Where does input come from?** HTTP requests, import files, message queues, DB data, config, or another service?
2. **Are any values concatenated into the SQL string?** Look for concatenation operators, template strings, f-strings, formatting, or raw APIs.
3. **Are values bound through the driver?** Check for the right API and placeholders.
4. **Are there dynamic structural parts?** Table names, column names, sort directions, expressions, or column lists.
5. **Do dynamic structural parts have allowlists?** Allow only application-controlled choices.
6. **Are parameter types appropriate?** Avoid turning everything into strings.
7. **Does the ORM/procedure execute dynamic SQL?** Review inside abstraction layers.
8. **Are DB privileges least-privilege?** Verify what the runtime account can read/write.
9. **Are errors and logs safe?** Do not expose SQL, secrets, or sensitive data.
10. **Are there regression tests?** Cover special characters, Unicode, stored-then-reused data, and error branches.

A query is only considered reviewed when both the data path and the SQL execution point have been inspected.

## 15. Differences by DBMS and Driver

The principle of parameterization is universal, though placeholders, APIs, and statement preparation mechanisms vary.

| DBMS / Environment | Common Approach | Notes |
|---|---|---|
| **PostgreSQL** | `$1`, `$2`; drivers have dedicated binding APIs | Psycopg uses `%s`; Node `pg` uses `$1` |
| **MySQL** | Prepared statements with `?` in many drivers | Check Connector/J, Connector/Python, or specific driver APIs |
| **SQL Server** | Named parameters like `@code` | ADO.NET and `sp_executesql` support binding |
| **Oracle Database** | Bind variables like `:code` | Use bind variables via driver; never concatenate values into dynamic SQL |
| **SQLite** | `?`, `?1`, `:name`, or API-supported placeholders | Use library's binding API; do not concatenate strings |

### 15.1. Binding Differs for Identifiers

Some drivers provide dedicated helpers for quoting table/column names. This is a driver/DBMS feature, not an ordinary value parameter. Use it only after checking an allowlist and the documentation.

### 15.2. Type Checking and Conversion

A parameter can be bound as a string, number, date, or binary. Inappropriate data types can cause errors or force implicit DBMS conversions, affecting performance and comparisons.

Declare types explicitly when the API supports it, especially for exact numeric, temporal, Unicode, and binary data.

### 15.3. Do Not Assume Prepare Is Always Cached

Prepared statements may or may not be reused depending on the driver, connection pool, DBMS, and configuration. The primary security goal is **keeping data separate from SQL structure**; performance gains from prepare/caching are a separate concern to measure.

## 16. Practical Scenario: A Safe Report Filter

Suppose a report supports filtering by status, date, and sort order.

Requirements:

- Users select a status from a valid set of values.
- Start date is a date value.
- Users can sort by date or total amount.
- Page size is capped.

### 16.1. Identify Which Parts Are Values

`status`, `start_date`, and `page_size` are **values** and must be bound. `sort_by` and `direction` affect **structure**, so they need allowlists.

### 16.2. Illustrative Python Code

```python
allowed_sort = {
    "date": "order_date",
    "amount": "total_vnd",
}
allowed_direction = {
    "asc": "ASC",
    "desc": "DESC",
}
allowed_status = {"PAID", "PENDING", "CANCELLED"}

sort_key = request.args.get("sort", "date")
direction_key = request.args.get("direction", "desc")
status = request.args.get("status", "PAID")

sort_column = allowed_sort.get(sort_key)
direction = allowed_direction.get(direction_key)

if sort_column is None or direction is None:
    raise ValueError("Invalid sort option")

if status not in allowed_status:
    raise ValueError("Invalid status")

page_size = min(max(int(request.args.get("limit", 20)), 1), 100)
start_date = parse_date(request.args.get("from"))

sql = (
    "SELECT order_id, order_date, total_vnd "
    "FROM orders "
    "WHERE status = %s AND order_date >= %s "
    f"ORDER BY {sort_column} {direction} "
    "LIMIT %s"
)

cursor.execute(sql, (status, start_date, page_size))
rows = cursor.fetchall()
```

This example uses Psycopg/compatible `%s` placeholders; adjust for your actual driver. `sort_column` and `direction` come strictly from allowlist constants; the remaining three values are bound. In a real application, handle invalid dates and page-number parsing errors separately.

### 16.3. What Should Be Tested?

- `sort=date` selects the date column.
- `sort=amount` selects the amount column.
- `sort` values outside the allowlist are rejected.
- `direction` accepts only `ASC` or `DESC`.
- `status` outside the allowed set is rejected.
- Input strings containing quotes do not alter SQL structure.
- `limit` cannot exceed the cap.
- Malformed dates return a clear business validation error.
- No value is concatenated directly into SQL except the two structural components mapped from allowlists.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Just stripping quotes is enough." | You cannot filter all SQL syntax; bind parameters instead. |
| "Once an input string is validated, it can be concatenated into SQL." | Validation does not replace parameterization; values must still be bound. |
| "Prepared statements automatically protect table and column names." | Parameters normally represent values only; dynamic identifiers need allowlists and proper quoting. |
| "ORMs cannot suffer from SQL injection." | Raw SQL or APIs accepting unsafe expressions can still have vulnerabilities. |
| "Stored procedures are always safe." | Dynamic SQL inside a procedure can still concatenate strings unsafely. |
| "One placeholder can represent an entire `IN` list." | Usually not; use an array/API feature or generate separate placeholders per value. |
| "Parameterization automatically escapes `%` and `_` in `LIKE`." | It protects SQL structure; wildcards still retain search semantics. |
| "Input already saved in the database is trustworthy." | Data can be reused in a dynamic query at a later step. |
| "A WAF can replace code fixes." | A WAF is a supplemental layer; queries must be parameterized at the source. |
| "All DBMSs use the same placeholders." | Placeholder syntax and binding APIs depend on driver/DBMS. |
| "All prepares are cached on the server." | Prepare and caching behavior depend on driver, DBMS, and config. |
| "If the DB account is read-only, SQL injection is nothing to worry about." | Data can still be read out of scope; read accounts still need scoped privileges and queries. |
| "Detailed SQL error messages help users fix issues quickly." | They can expose schemas and internal details; use generic error codes and controlled logs. |

## 18. Checklist for Preventing SQL Injection

Before releasing a feature with SQL queries, verify:

- [ ] All input values are passed via parameter binding.
- [ ] No f-strings, string formatting, or concatenation embed values into SQL.
- [ ] Table/column names, sort directions, and dynamic expressions are controlled by allowlists.
- [ ] Identifiers are quoted via an appropriate mechanism if dynamic assembly is truly needed.
- [ ] Raw SQL in ORMs and stored procedures has been reviewed.
- [ ] Stored-then-reused data is also treated as untrusted.
- [ ] Parameter data types are declared appropriately.
- [ ] Runtime accounts hold only required privileges.
- [ ] Errors returned to clients do not expose SQL/schema/stack traces.
- [ ] Logs do not record passwords, tokens, or sensitive data.
- [ ] Unit/integration/security tests cover special characters and Unicode.
- [ ] Second-order flows and related background jobs have been tested.
- [ ] WAF or network filtering, if present, is only a supplemental layer.
- [ ] Code review and regression tests exist for fixes.

## 19. Self-Check Exercises

**Question 1.** When does SQL injection occur? Why is it related to SQL string concatenation?

**Question 2.** In a query with `WHERE student_code = $1`, which part is structure and which part is value?

**Question 3.** Why can input containing quotes be dangerous if concatenated directly into SQL?

**Question 4.** How do parameterized queries protect an application?

**Question 5.** How are parameterized queries and prepared statements related? Do all drivers implement them identically?

**Question 6.** Why can normal value placeholders not be used to substitute for table or column names?

**Question 7.** If the UI lets users sort by date or total amount, how should column names and sort directions be handled?

**Question 8.** A SQL query uses a parameterized `LIKE $1`. What meaning do `%` and `_` inside the value still have?

**Question 9.** Why can an ORM or stored procedure still be vulnerable to SQL injection?

**Question 10.** What is second-order SQL injection?

**Question 11.** Why should an application account hold least privilege?

**Question 12.** Name two pieces of information that should not appear in SQL error messages shown to users.

**Question 13.** Can a single placeholder represent a list of multiple IDs in `IN (...)`? State how to handle this safely.

**Question 14.** How do Psycopg, JDBC, and Node `pg` use placeholders in this lesson's examples?

**Question 15.** Does parameterization replace business input validation?

**Question 16.** List at least four items to check when reviewing a dynamic SQL query.

### Suggested Answers

1. When untrusted data alters the structure of a SQL statement; string concatenation is a common cause because data gets mixed into syntax.
2. `SELECT`, `FROM`, `WHERE`, and column names are structure; `$1` is the parameter position; the bound value is data.
3. A quote can terminate the intended literal, causing subsequent characters to be parsed by the DBMS as operators or SQL syntax.
4. The SQL statement and values are passed separately; values are handled as data rather than syntax.
5. Parameterized queries use placeholders and binding; prepared statements are a statement-preparation mechanism. Implementation/caching can vary by driver and DBMS.
6. Value placeholders are designed for data literals, not to replace syntax tokens or identifiers in a SQL statement.
7. Map choices to a program-defined allowlist of column names/sort directions; bind filter values separately.
8. `%` and `_` remain `LIKE` wildcards. If literal matching is needed, escape wildcards per DBMS rules.
9. Raw SQL or string-concatenated dynamic SQL inside an ORM/procedure still mixes data with structure.
10. Data stored earlier is later used to construct unsafe dynamic SQL in a subsequent step.
11. To limit read/write scope and reduce impact if a vulnerability occurs.
12. Table/schema names, internal SQL statements, stack traces, file paths, or sensitive data.
13. Generally no. Use the DBMS's array API or generate the exact number of placeholders and bind each element; handle empty lists explicitly.
14. Psycopg uses `%s`; JDBC uses `?`; Node `pg` uses `$1`.
15. No. Parameterization prevents altering SQL structure; validation is still needed to enforce business rules, types, and value domains.
16. Input sources, string concatenation/f-strings, proper binding API, dynamic identifiers/allowlists, raw SQL in ORMs/procedures, runtime privileges, error/log handling, and regression tests.

## Takeaways

- **SQL injection** arises when untrusted data alters the structure of a SQL statement, commonly due to string concatenation.
- **Parameterized queries** separate SQL structure from values; this is the core defense against injection.
- Placeholders and binding APIs differ by driver/DBMS; always follow the documentation of your target environment.
- Value parameters do not replace table/column names or SQL keywords; use **allowlists** for dynamic structure and quote identifiers per DBMS rules when needed.
- ORMs and stored procedures still require review if raw/dynamic SQL is present; stored data can also become untrusted input in a later step.
- Combine parameterization with business validation, least privilege, safe error handling, controlled logging, and regression testing.
