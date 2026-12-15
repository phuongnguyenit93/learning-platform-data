# Separating SQL Syntax from Data: Keeping Statements and Values in Distinct Roles

## Learning Objectives

After completing this lesson, learners can:

1. Distinguish **SQL syntax** from **data values** and explain why this boundary determines whether SQL injection occurs.
2. Describe how untrusted input alters query structure when concatenated into SQL text, including inputs from APIs, HTTP headers, files, and stored data.
3. Use **parameterized query** APIs to pass data without letting data become operators, conditions, keywords, or SQL statements.
4. Handle parts that must be dynamic syntax—such as table names, column names, sort directions, and operators—using server-controlled restricted choices.
5. Distinguish SQL injection from other issues such as format validation, `LIKE` wildcards, object authorization, error leakage, and XSS from returned query data.
6. Design tests for both direct injection and *second-order injection*, including differences between validation checks and execution queries.

## 1. The Core of SQL Injection: Confusing Data with Control Language

SQL is a **declarative programming language** parsed by the DBMS to determine tables, columns, operators, conditions, and operations to execute. When an application receives `email`, `orderId`, or `searchTerm` from a user, those values are **data**, even when their contents look like SQL.

For example, the following SQL snippet has a fixed structure:

```sql
SELECT id, email
FROM users
WHERE email = ?
```

In this query, `SELECT`, `FROM`, `WHERE`, and `=` are **syntax**; `?` marks a slot reserved for a **value**. When the driver supports parameter binding properly, the string bound at `?` cannot close its quotes, append an `OR` operator, or chain a new query.

Conversely, when an application builds a complete SQL text via string concatenation, it can mix the two roles:

```python
# UNSAFE: client-controlled input is concatenated into SQL text.
email = request_data["email"]
query = "SELECT id, email FROM users WHERE email = '" + email + "'"
cursor.execute(query)
```

Example test input:

```text
' OR '1'='1
```

Upon concatenation, the resulting SQL can become:

```sql
SELECT id, email FROM users WHERE email = '' OR '1'='1'
```

The resulting query condition differs from the original intent: `OR '1'='1'` is an always-true condition. This is **SQL injection**, because data became part of the **SQL syntax tree**. Examples in this lesson should only be used in authorized test environments with simulated data.

What matters most is not whether input contains quotes or SQL keywords, but **whether it can alter the structure of the SQL command the program intended to execute**.

## 2. Two Execution Flows: String Interpolation vs. Parameterization

```mermaid
flowchart TB
    U["Untrusted input: email"]
    U --> A["Concatenate into SQL text"]
    A --> B["SQL parser interprets the whole string"]
    B --> C["Risk: input becomes operator / predicate"]
    U --> D["Call bind-value API"]
    S["Fixed SQL template with placeholders"] --> E["Driver / database"]
    D --> E
    E --> F["Value processed at parameter slot"]
    F --> G["SQL structure remains unchanged"]
```

In the unsafe path, the application constructs a SQL string already containing the input before the database parses it. In the safe path, **query structure** is specified by application code, while **parameter values** travel through a separate API.

Depending on the DBMS and driver, query preparation may occur server-side or through a client-side driver mechanism. Not every driver precompiles or caches execution plans identically. Therefore, rely on **the library's parameter-binding contract and actual configuration**, rather than claiming anything named `prepare` is automatically safe.

In both paths, input-processing steps like URL decoding, JSON parsing, or Unicode normalization **do not solve injection by themselves**. They help the application interpret data per contract; SQL parameterization is what stops data from turning into SQL syntax.

## 3. Using Parameterized Queries Properly

Example with Python and Psycopg 3 accessing PostgreSQL:

```python
def find_user_by_email(conn, email: str):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, email FROM users WHERE email = %s",
            (email,),
        )
        return cur.fetchone()
```

In Psycopg, `%s` is a **value placeholder** managed by the driver. The `email` string goes into the parameter tuple; it is not concatenated into SQL text. Writing `(email,)` matters because in Python the comma creates a single-element tuple.

Do not wrap placeholders in quotes:

```python
# WRONG: '%s' here is written as the content of a SQL string literal.
cur.execute("SELECT id FROM users WHERE email = '%s'", (email,))

# RIGHT: value is bound at an independent placeholder position.
cur.execute("SELECT id FROM users WHERE email = %s", (email,))
```

Do not turn data into SQL strings yourself before passing to `execute`:

```python
# WRONG: interpolating the value into SQL before calling the driver.
cur.execute(f"SELECT id FROM users WHERE email = '{email}'")

# RIGHT: a SQL template and a separate set of values.
cur.execute("SELECT id FROM users WHERE email = %s", (email,))
```

Ecosystems use different markers: JDBC commonly uses `?`, PostgreSQL via node-postgres uses `$1`, and some libraries use `:name`. Use the syntax of the **specific driver**, rather than copying another library's marker and substituting strings yourself.

### How Do Typed Parameters Help?

Value-binding APIs can pass `string`, integer, boolean, decimal, timestamp, binary, or `NULL` according to the database contract. Data types still must be verified at the HTTP/API boundary:

- `quantity` must be an integer within permitted bounds, rather than a string `"20"` coerced loosely.
- `orderId` must have the right format and size; never trust that an identifier sent by mobile corresponds to data owned by the caller.
- `amount` must use a numeric representation with appropriate precision (such as minor units or decimal types), without relying on ambiguous rounding.
- `null` values must be distinguished from absent fields and from the string `"null"`.

**Type validation** restricts accepted data; **parameterization** dictates that data will be used as **SQL values**. The two mechanisms solve independent problems.

## 4. Viewing from the SQL Syntax Tree (AST)

Think of a query as an expression tree:

```text
SELECT
  columns: [id, email]
  FROM: users
  WHERE:
    equals(
      column(email),
      parameter(1)
    )
```

In a query with placeholders, the only thing changing per request is **the value of `parameter(1)`**. The `equals(...)` branch and the `email` column name do not change simply because input contains special characters.

If the application concatenates strings, the user can affect the entire expression:

```text
WHERE:
  or(
    equals(column(email), literal("")),
    equals(literal("1"), literal("1"))
  )
```

This is an **illustrative** model, not PostgreSQL's official AST syntax. It helps pinpoint the flaw: the query mutated from a single comparison into an `OR` with an added branch.

For code review, the valuable question is: **can the client alter the number of conditional branches, column names, operators, or operation types, or only supply a value?** A valid value can contain words like `SELECT` or `DROP`; as long as it is always bound as data, those words never become commands.

## 5. The SQL Syntax vs. Data Boundary in Different Parts

| SQL Component | Role | Can a Placeholder Be Used for It? | How to Handle |
| --- | --- | --- | --- |
| Value in `WHERE email = ...` | Data | Yes | Bind value |
| Values in `INSERT ... VALUES (...)` | Data | Yes | Bind each value |
| Values in `UPDATE ... SET x = ...` | Data | Yes | Bind each value |
| Threshold value in `LIMIT`/`OFFSET` | Numeric data in many dialects | Usually yes, DB/driver-dependent | Bind, check bounds; verify dialect |
| Column, table, schema names | Identifier/syntax | Not as a regular value | Choose from allowlist, use identifier API |
| `ASC`/`DESC` and `ORDER BY` expressions | Syntax | No | Select fixed expression |
| `=`, `<`, `>=`, `AND`, `OR` | Operators/structure | No | Server code selects query branches |
| Number of elements in `IN (...)` | List structure | One marker is typically one value | Build controlled placeholder count, bind each element |
| Function or stored procedure name | Syntax/executable object | Not as a value | Pick from server-approved functions |
| Complete SQL text | Execution structure | No | Never accept directly from client |

A common mistake is seeing a variable validated as a `string` and concluding it can be inserted anywhere. `"name"` is a valid data string, yet when concatenated into a column-name position it becomes an **identifier**. Having the right programming-language type **does not determine its role in SQL grammar**.

## 6. Controlled Dynamic SQL: ORDER BY and Identifiers

A listing page might let users choose a sort order. Flawed design:

```python
# UNSAFE: sort comes directly from the query string.
query = "SELECT id FROM orders ORDER BY " + request_args["sort"]
cur.execute(query)
```

Safer design: the client picks only a **business key**, and server code picks a known expression.

```python
from psycopg import sql

SORT_EXPRESSIONS = {
    "newest": sql.SQL("created_at DESC"),
    "oldest": sql.SQL("created_at ASC"),
    "highest_total": sql.SQL("total_cents DESC"),
}

def list_my_orders(conn, authenticated_user_id: int, sort_key: str):
    if sort_key not in SORT_EXPRESSIONS:
        raise ValueError("Invalid sort")

    statement = sql.SQL(
        "SELECT id, total_cents FROM orders "
        "WHERE owner_id = %s ORDER BY {} LIMIT %s"
    ).format(SORT_EXPRESSIONS[sort_key])

    with conn.cursor() as cur:
        cur.execute(statement, (authenticated_user_id, 50))
        return cur.fetchall()
```

`sql.SQL(...).format(...)` here accepts only **constant SQL fragments selected by code**. The user's `sort_key` string is never placed directly into a SQL fragment. `owner_id` and `LIMIT` values continue to go through parameter binding.

If dynamic column/table names are required, some libraries provide identifier-quoting APIs. With Psycopg, `sql.Identifier` can be used:

```python
from psycopg import sql

ALLOWED_REPORT_TABLES = {
    "sales": "sales_report",
    "inventory": "inventory_report",
}

def count_report_rows(conn, report_key: str, authorized_tenant_id: int):
    table = ALLOWED_REPORT_TABLES.get(report_key)
    if table is None:
        raise ValueError("Unsupported report type")

    statement = sql.SQL(
        "SELECT COUNT(*) FROM {} WHERE tenant_id = %s"
    ).format(sql.Identifier(table))

    with conn.cursor() as cur:
        cur.execute(statement, (authorized_tenant_id,))
        return cur.fetchone()[0]
```

`Identifier` ensures the name is quoted per PostgreSQL identifier syntax; **it does not decide whether a table is authorized for access**. Allowlists and business authorization remain mandatory. Do not turn a user-supplied identifier into something "safe" and let them read any table.

If schema/query variations become too complex, split them into predefined queries per feature instead of creating a free-form SQL language for clients.

## 7. IN, LIKE, NULL, and Easy-to-Mishandle Cases

### 7.1. IN Lists

Suppose you need orders by a client-chosen list of IDs. A single ordinary marker does not mean `"1,2,3"` will be treated as three `IN` elements. Rely on the specific capabilities of the database/driver.

With PostgreSQL and Psycopg, you can bind an **array** and use `= ANY(...)`, after validating ID types and count:

```python
def find_owned_orders(conn, owner_id: int, order_ids: list[int]):
    if len(order_ids) > 100:
        raise ValueError("Too many IDs")
    if any(type(order_id) is not int or order_id <= 0 for order_id in order_ids):
        raise ValueError("Invalid ID")

    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, total_cents FROM orders "
            "WHERE owner_id = %s AND id = ANY(%s)",
            (owner_id, order_ids),
        )
        return cur.fetchall()
```

The example assumes `id` is an integer type compatible with the array inferred by the driver. If a specific array type is needed, an explicit cast matching the schema may be required. Empty-list semantics must be tested; with `= ANY('{}')` in PostgreSQL, no rows match. In other DBs, generate the appropriate number of placeholders or use table-valued parameters per driver docs. Limit ID counts to avoid heavy queries.

### 7.2. LIKE and Wildcard Characters

```python
term = validated_search_term
cur.execute(
    "SELECT id FROM products WHERE name ILIKE %s",
    ("%" + term + "%",),
)
```

This query **separates SQL syntax from data**. However, `%` and `_` inside `term` still carry wildcard meaning **for the LIKE match**, rather than SQL injection. If you want to match literal `%` and `_` characters entered by the user, escape wildcards and declare `ESCAPE` per the database dialect.

Example with PostgreSQL and escape character `!`:

```python
def escape_like_literal(value: str) -> str:
    return value.replace("!", "!!").replace("%", "!%").replace("_", "!_")

cur.execute(
    "SELECT id FROM products WHERE name ILIKE %s ESCAPE '!'",
    ("%" + escape_like_literal(term) + "%",),
)
```

`escape_like_literal` handles **wildcard semantics**. It is not a SQL syntax protection replacing bind parameters. For other DBMSs, check `ESCAPE` support and encoding rules.

### 7.3. NULL and Comparison Operators

`None` can be bound by a driver as SQL `NULL`, yet in SQL, `column = NULL` does not behave logically like `column IS NULL`. Thus, if the user wants to find missing values, the server must select the **appropriate SQL statement structure**, for example:

```python
if find_missing_middle_name:
    statement = "SELECT id FROM customers WHERE middle_name IS NULL"
    cur.execute(statement)
else:
    statement = "SELECT id FROM customers WHERE middle_name = %s"
    cur.execute(statement, (validated_middle_name,))
```

Here `find_missing_middle_name` is a validated boolean choosing strictly between two **fixed SQL templates**. Never let the client supply `IS NULL`, `=`, or `OR` fragments.

## 8. Other Boundaries to Combine: Authorization and Business Logic

Parameterized queries do not know which rows a user is allowed to access. An API using:

```python
cur.execute("SELECT * FROM invoices WHERE id = %s", (invoice_id,))
```

may prevent SQL injection yet still suffer from **IDOR/BOLA** if a user guesses an `invoice_id` belonging to another account.

A query embedding an ownership condition:

```python
cur.execute(
    "SELECT id, total_cents FROM invoices "
    "WHERE id = %s AND owner_id = %s",
    (validated_invoice_id, authenticated_user_id),
)
```

Here, `authenticated_user_id` must come from a **server-verified** session/token. If someone can view data across multiple organizations, the service must verify membership and role for the selected `tenant_id`. Accepting `X-Tenant-Id` or `ownerId` from the client does not prove authorization.

Beyond permissions, consider:

- **Mass assignment:** a JSON object whose `isAdmin`, `price`, or `status` is validly typed may still contain fields the user is not permitted to modify.
- **Business constraints:** negative quantities, client-calculated prices, expired coupons, or disallowed order state transitions.
- **Resource control:** huge filter lists, excessive `LIMIT`, unbounded `LIKE` conditions, or costly queries.
- **Least privilege:** the service's database account should hold only privileges needed for its function; avoid admin users for regular requests.
- **Error handling:** never include SQL text, stack traces, or token/secret values in error responses or uncontrolled logs.

Separating syntax/data protects one crucial boundary, yet does not replace these controls.

## 9. Commonly Overlooked Cases: Stored Data, ORMs, and Stored Procedures

### 9.1. Second-Order SQL Injection

Sometimes input is stored safely with a parameterized query, then later another job reads it back and concatenates it into SQL text:

```python
# Step 1: store report name as data (safe at this step).
cur.execute(
    "INSERT INTO saved_reports(name) VALUES (%s)",
    (untrusted_report_name,),
)

# Step 2 in another flow: UNSAFE if the name is concatenated into the query.
query = "SELECT * FROM reports WHERE name = '" + saved_report_name + "'"
cur.execute(query)
```

Originating from a database does not make a string trusted. Every time data moves **from value form to SQL syntax form**, injection risk returns. Background jobs, scheduled reports, import/export pipelines, and operations tools must also use parameter binding.

### 9.2. ORMs/Query Builders and Raw Paths

ORM libraries usually offer parameterized APIs:

```python
# Pseudocode illustrating a structured query builder.
query = db.select("orders").where("owner_id", "=", authenticated_user_id)
```

However, many libraries also allow executing `raw SQL`, `literal`, `text`, or SQL fragments. If part of the query is interpolated from a request before calling a raw API, the syntax/data boundary can break. Check **where the specific API binds values** and audit every place developers can inject SQL text.

Similarly, avoid building your own query builder with `replace`, quote joining, or regex SQL escaping. That approach easily fails across literal types, encodings, escape sequences, and SQL dialects.

### 9.3. Stored Procedures

Calling a stored procedure with bound parameters does not automatically ensure **inside the procedure** is safe. If the procedure builds dynamic SQL by concatenating data into strings, injection can still happen inside the database. When dynamic SQL inside a stored procedure is truly needed, use the DBMS's parameterized dynamic execution mechanism and select identifiers from a trusted set.

### 9.4. Query Templates, Views, and Reports

A system may let users choose a **report template**. It is safer to let them select an approved template ID so the server looks up the template and binds values like date range, status, or owner. Avoid letting clients store full SQL strings and executing them under a high-privilege database account. If a product genuinely supports a custom query language, that is a separate sandboxing/authorization problem rather than something solved by keyword regex filtering.

## 10. How Do Canonicalization and Input Validation Relate?

The value `%27` in a URL can be decoded by a query parser into an apostrophe `'`. `\u0027` in JSON is likewise converted to an apostrophe by the JSON parser. If the API uses parameters properly, the decoded apostrophe remains **data**.

Several common anti-patterns appear:

1. Checking the raw URL while the service decodes it once more before concatenating SQL.
2. Stripping or escaping characters deemed "SQL dangerous", then concatenating into SQL assuming the input is clean.
3. Passing a JSON object to a NoSQL API or dynamic SQL fragment without schema validation and permission restrictions.
4. Believing a field typed as `string` in TypeScript/Python cannot contain SQL syntax.

For SQL, the primary solution is **not placing input in a syntax position in the first place**. Validation remains necessary to enforce types, lengths, value domains, and business errors; canonicalization must be consistent across layers, yet must never be used as a reason to skip parameterization.

Another note: when a valid search field permits apostrophes in names like `O'Brien`, banning all `'` characters breaks legitimate data. Parameterized queries preserve user values while protecting SQL structure.

## 11. Designing a Sample Safe API from Request to Database

Suppose `GET /api/orders?status=paid&sort=newest` retrieves the current user's orders. A complete design includes parsing, enum validation, server-side identity, parameterized SQL templates, and fixed sort selection.

```python
from psycopg import sql

ALLOWED_STATUSES = {"new", "paid", "cancelled"}
SORT_CLAUSES = {
    "newest": sql.SQL("created_at DESC"),
    "oldest": sql.SQL("created_at ASC"),
}

def get_my_orders(conn, *, principal_id: int, status: str, sort_key: str):
    # principal_id is supplied by an authentication layer that verified the session.
    if not isinstance(principal_id, int) or isinstance(principal_id, bool):
        raise ValueError("Invalid principal")
    if status not in ALLOWED_STATUSES:
        raise ValueError("Invalid status")
    if sort_key not in SORT_CLAUSES:
        raise ValueError("Invalid sort")

    statement = sql.SQL(
        "SELECT id, total_cents, created_at FROM orders "
        "WHERE owner_id = %s AND status = %s "
        "ORDER BY {} LIMIT %s"
    ).format(SORT_CLAUSES[sort_key])

    with conn.cursor() as cur:
        cur.execute(statement, (principal_id, status, 50))
        return cur.fetchall()
```

This example keeps the **source of authority** outside the query: the authentication layer must genuinely prove `principal_id` belongs to the current session. The repository function does not verify tokens itself; it receives a trusted ID from a protected service. In production, the HTTP layer must also handle missing/duplicate inputs, parser errors, pagination, timeouts, and consistent error codes.

Responsibilities are cleanly separated:

| Layer | Responsibility | Indicator of Correct Code |
| --- | --- | --- |
| HTTP parser | Read query/path/body per format rules | No repeated decoding, size limits |
| Validation | Check types, enums, lengths, and ranges | `status`/`sort` accept only permitted values |
| Authentication | Verify session/token | Produces `principal_id` from a trusted source |
| Authorization | Restrict resources by permission | `owner_id` condition or equivalent policy |
| SQL construction | Choose code-owned syntax | Sort uses only server-constant SQL fragments |
| Driver binding | Pass values separately | `cur.execute(statement, tuple_values)` |
| Response | Return only permitted fields; encode on display | Does not reflect dangerous SQL errors/HTML |

This breakdown also explains why simply adding a sanitizer library at the start of a request cannot solve the problem: the bug happens when the SQL construction layer lets data alter syntax.

## 12. Testing to Prove Syntax Is Not Altered by Input

Test both at the repository level and through the API in an authorized environment. A good test must confirm **SQL structure stays fixed, values are bound, result sets stay within permission bounds, and data state is not modified unexpectedly**.

| Test Case | Sent Data | Expectation |
| --- | --- | --- |
| Ordinary string | `email=person@example.test` | Queries the matching record |
| Valid apostrophe | `O'Brien@example.test` | No SQL syntax error, no need to strip quote |
| Fake OR condition | `' OR '1'='1` | Does not broaden WHERE condition |
| SQL comment marker | String containing `--` | Does not drop code-written WHERE clauses |
| SQL separator | String containing `;` | Does not turn into a subsequent statement |
| Percent-encoded input | `%27` in query | Bound as a value after parsing |
| Mistyped data | `status` is a list/object or outside enum | Validation rejects |
| Dynamic sort | `sort=created_at DESC` or syntax-containing string | Rejected for not being in allowlist |
| `LIKE` wildcards | `search=%` or `search=_` | Results match literal/wildcard contract; no SQL injection |
| ID list | Multiple IDs, mistyped ID, empty list | Size capped, each value/array bound |
| Validly typed ID, wrong permissions | Order ID belonging to another user | Does not return unauthorized data |
| Previously stored data | Report name with SQL chars, reused in a job | Second query remains parameterized |
| Raw SQL in ORM | Endpoint uses query builder then calls raw | Does not interpolate input into SQL fragment |
| Query/DB error | Input causing constraint failure or timeout | Error handled without exposing SQL text/secrets |

### Inspecting the Data Path to the Driver

In integration tests, use an appropriate driver mock/spy or test logging to verify:

```text
SQL template:
  SELECT id FROM users WHERE email = %s

Parameters:
  ["' OR '1'='1"]
```

The goal is confirming syntax and values travel through **two distinct logical channels**. Avoid logging real values containing passwords, tokens, PII, or sensitive data; the example above uses only synthetic data.

Beyond inspecting SQL templates, run tests with sample data to catch authorization flaws: a syntactically safe query can still return wrong rows when `owner_id` is omitted or a self-declared tenant from the client is used.

### Testing Multi-Layer Consistency

If requests traverse a CDN, reverse proxy, HTTP framework, and service, test data before/after URL decoding and normalization. Different representations of the same string must never alter authorization outcomes or cause one layer to validate a different value than the consuming layer uses. Still, the lasting fix remains ensuring the query layer never concatenates values into syntax.

## 13. Case Study Exercise: Invoice Search Screen

The `GET /invoices` API accepts `customerId`, `q`, `sortBy`, and `limit`. Current backend logic:

```python
# UNSAFE — illustrates pattern that must be fixed.
query = (
    "SELECT id, note, total_cents FROM invoices "
    "WHERE customer_id = " + request_args["customerId"] +
    " AND note ILIKE '%" + request_args["q"] + "%'" +
    " ORDER BY " + request_args["sortBy"] +
    " LIMIT " + request_args["limit"]
)
cur.execute(query)
```

**Question:** Identify where data became SQL syntax, propose an API structure, and describe at least three necessary test cases.

**Suggested Answer:**

1. **`customerId`** is directly inside the SQL condition. The ID must be parsed/validated, then bound; more importantly, it must never be treated as proof of authorization. If users may only view their own invoices, obtain the authorized customer from the session. If users can select customers, verify access permissions for that customer.
2. **`q`** is inserted between SQL quotes, allowing the condition to be altered. Use `note ILIKE %s` and bind `"%" + q + "%"`; validate length and adjust wildcards if the contract demands literal matching.
3. **`sortBy`** is `ORDER BY` syntax, not bound as a value. Allow only `newest`, `oldest`, `amount`, and map them to server-managed fixed expressions.
4. **`limit`** must be parsed as an integer within permitted bounds and bound via a driver-supported marker, rather than concatenating an untrusted numeric string.
5. Test `q` containing quotes/operators, `sortBy` containing SQL syntax, `limit` exceeding bounds, and another user's `customerId`. Assert returned record sets, not just HTTP status.

Example of the fixed SQL portion:

```python
from psycopg import sql

sort_map = {
    "newest": sql.SQL("created_at DESC"),
    "oldest": sql.SQL("created_at ASC"),
    "amount": sql.SQL("total_cents DESC"),
}

if selected_sort not in sort_map:
    raise ValueError("Invalid sortBy")
if not isinstance(limit, int) or isinstance(limit, bool) or not (1 <= limit <= 100):
    raise ValueError("Invalid limit")
if not isinstance(q, str) or len(q) > 100:
    raise ValueError("Invalid q")

statement = sql.SQL(
    "SELECT id, note, total_cents FROM invoices "
    "WHERE customer_id = %s AND note ILIKE %s "
    "ORDER BY {} LIMIT %s"
).format(sort_map[selected_sort])

with conn.cursor() as cur:
    cur.execute(
        statement,
        (authorized_customer_id, "%" + q + "%", limit),
    )
    invoices = cur.fetchall()
```

The example assumes `authorized_customer_id` is supplied by the authorization layer and `limit` and `q` have been parsed into proper types by the API. Adjust length checks, Unicode handling, wildcard escaping, and pagination per product requirements.

## Key Takeaways

**The most important boundary in SQL injection is the boundary between SQL syntax and data.** Query structure, identifiers, operators, and control expressions are decided by application code; data from requests, databases, files, or external tools is passed as values via parameter binding. When dynamic syntax is required, use allowlists and appropriate SQL builders, never raw input concatenation. Parameterization protects SQL grammar; validation, consistent canonicalization, authorization, resource limits, least DB privileges, and output encoding protect the system's remaining boundaries.
