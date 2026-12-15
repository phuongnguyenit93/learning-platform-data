# Parameter Binding: Separating Values from SQL Syntax

## 1. What Is Parameter Binding?

**Parameter binding** (binding query parameters) is the technique of passing **data values** to a SQL statement through the parameter mechanism of a database driver/API, rather than concatenating input strings into query text. This technique is one of the most important measures for preventing **SQL injection**.

SQL injection occurs when untrusted data—such as an email from a form, an order code in a webhook, a customer name from a CSV, or a string already stored in a database—is placed by an application into a position where the DBMS can interpret it as **SQL syntax**. When that happens, a value intended only for lookup can alter the conditions, structure, or meaning of the statement.

In the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, injection prevention coverage spans SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection. Specifically, **SQL injection — Parameter binding** clarifies how to maintain the boundary between *SQL code* and *SQL data*, how to use parameterized APIs across several common drivers, cases where arbitrary binding is not possible, and how to verify defenses in real applications.

Example query finding a customer by email:

~~~python
# Dangerous: user_email directly affects the SQL text.
sql = "SELECT id FROM customers WHERE email = '" + user_email + "'"
cursor.execute(sql)
~~~

Instead:

~~~python
# Python sqlite3 example: ? marks a slot for a single value.
sql = "SELECT id FROM customers WHERE email = ?"
cursor.execute(sql, (user_email,))
~~~

In the safe version, the SQL statement defines the comparison expression in advance; `user_email` is passed separately through the driver's interface. Even if the data contains quotes, spaces, or words with SQL meaning, it is treated as **an email value** and cannot form a new condition on its own.

**Learning objectives:** distinguish SQL string concatenation from parameter binding; choose placeholders matching the driver; know the limits of binding; handle `IN` lists, `LIKE`, `NULL` values, dynamic identifiers, and queries via ORMs/stored procedures; design tests proving input cannot change query syntax.

## 2. Why Does Parameterization Address the Root Cause?

A SQL statement has two kinds of components to distinguish:

- **Structure/syntax:** `SELECT`, `FROM`, `WHERE`, operators, table names, column names, joins, ordering, and expressions decided by the developer.
- **Values:** emails, customer IDs, monetary amounts, search strings, timestamps, and values to compare or update.

In a safe application, external data is placed strictly into **value positions** planned in the SQL statement. The database driver and DBMS coordinate to perform binding via the corresponding protocol/API.

~~~mermaid
flowchart TD
    A["Untrusted input<br/>form / file / webhook"] --> B["Validate type and business rules"]
    B --> C["Bind values via driver"]
    D["SQL statement with placeholders<br/>server-controlled"] --> E["Driver / DB engine"]
    C --> E
    E --> F["Execute with fixed SQL structure"]
    F --> G["Read/write authorized resources after authorization"]
~~~

**Important:** many database APIs prepare or parse query structure and transmit values in separate steps/protocol messages. Some drivers use server-side prepared statements, while others handle binding through driver-supported client-side mechanisms. You do not need to assert that every driver always "compiles SQL first and sends values afterward" in the exact same manner. The guarantee that matters is that **the parameter mechanism genuinely keeps data in the role of literal values**, per the contract and version of the driver in use.

### 2.1. Comparing Three Ways to Pass Values

| Coding Style | Pattern | Assessment |
| --- | --- | --- |
| String concatenation | `"... WHERE email = '" + email + "'"` | Unsafe with untrusted data |
| Python f-string / interpolation | `f"... WHERE email = '{email}'"` | Still SQL syntax concatenation, not binding |
| Driver parameter | `execute("... WHERE email = ?", (email,))` | Keeps input as a value when used per driver contract |

Merely because a value has been **validated**, **trimmed**, or **HTML-escaped** does not mean it is safe to concatenate straight into SQL. Conversely, parameter binding allows valid strings containing punctuation to be stored intact without "stripping out all special characters".

### 2.2. An Illustrative Example

The customer name `O'Brien` is valid data. With concatenated queries, the apostrophe in the name can prematurely close the SQL string or cause an error; with binding, the driver handles the entire name as a single text value.

~~~python
# Illustrated with sqlite3.
name = "O'Brien"

# Wrong: concatenated into SQL string.
unsafe_sql = "SELECT id FROM customers WHERE name = '" + name + "'"

# Right: use parameters; no need to strip the apostrophe from the name.
rows = connection.execute(
    "SELECT id FROM customers WHERE name = ?",
    (name,),
).fetchall()
~~~

The `execute` call in the first example does not fix the dangerous SQL statement because **the query text was already concatenated before calling the function**. In the second example, `?` is a placeholder for the driver, and the tuple `(name,)` carries the corresponding value.

## 3. Placeholders Depend on the Specific Driver and API

**There is no universal placeholder symbol across all languages/drivers.** Read the documentation for the API actually in use; do not copy syntax from another driver.

| Environment/API | Example Value Placeholder | How Data Is Passed |
| --- | --- | --- |
| Python `sqlite3` | `?` or named parameters like `:email` | `cursor.execute(sql, params)` |
| Python Psycopg for PostgreSQL | `%s` or `%(email)s` | `cursor.execute(sql, params)` |
| Node.js `pg` for PostgreSQL | `$1`, `$2` | `client.query(sql, [v1, v2])` |
| Java JDBC `PreparedStatement` | `?` | `setString`, `setLong`, … by position |
| SQLAlchemy `text()` | `:email` | `connection.execute(stmt, {"email": value})` |
| ORM query builder | Field/object API | Verify which parts are parameterized vs. raw SQL |

These are representative examples, not substitutes for version-specific docs. Some APIs use internal formatting mechanisms for placeholders; there may be restrictions on binding types or where placeholders are allowed.

### 3.1. Python sqlite3

~~~python
import sqlite3

with sqlite3.connect(":memory:") as conn:
    conn.execute("""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            tenant_id INTEGER NOT NULL,
            email TEXT NOT NULL
        )
    """)

    conn.execute(
        "INSERT INTO customers (tenant_id, email) VALUES (?, ?)",
        (7, "O'Brien@example.com"),
    )

    rows = conn.execute(
        "SELECT id FROM customers WHERE tenant_id = ? AND email = ?",
        (7, "O'Brien@example.com"),
    ).fetchall()
    assert len(rows) == 1
~~~

Here, both `tenant_id` and `email` are SQL values. In a real application, `tenant_id` must come from an authenticated user/tenant context and pass authorization checks; **binding does not replace authorization**.

### 3.2. Python Psycopg/PostgreSQL

~~~python
# Illustrative example with Psycopg.
cursor.execute(
    "SELECT id FROM customers WHERE tenant_id = %s AND email = %s",
    (trusted_tenant_id, user_email),
)
~~~

In Psycopg, `%s` at this position is **not** a directive for Python string interpolation. Pass values as a separate argument; never use the `%` operator or f-strings to substitute them yourself before sending the SQL statement.

### 3.3. Node.js pg/PostgreSQL

~~~javascript
const result = await client.query(
  "SELECT id FROM customers WHERE tenant_id = $1 AND email = $2",
  [trustedTenantId, userEmail]
);
~~~

The query has two ordered value positions. `trustedTenantId` is a value determined by the server from the session/tenant; if the client supplies a self-declared tenant ID, binding only prevents SQL injection and **does not prevent reading unauthorized data**.

### 3.4. Java JDBC

~~~java
String sql = """
    SELECT id FROM customers
    WHERE tenant_id = ? AND email = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, trustedTenantId);
    statement.setString(2, userEmail);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");
            // Process returned ID per business logic.
        }
    }
}
~~~

`PreparedStatement` separates the SQL statement from values attached via setters. Check parameter types and DB permissions rather than assuming every query built by an application is safe just because an API contains the word "prepared".

## 4. Binding Is for Values, Not Every Part of SQL

This is a critical limitation: **placeholders are not a tool for substituting arbitrary SQL syntax fragments**.

Common drivers support binding literal values into expressions (in `WHERE`, `INSERT VALUES`, `UPDATE SET`, etc.), yet do not treat placeholders as table names, column names, SQL keywords, or subqueries.

The following example normally **cannot select a column** as intended:

~~~sql
-- Do not treat ? as a column name that will be substituted.
SELECT id, email FROM customers ORDER BY ?;
~~~

If the driver accepts the statement above, `?` typically represents a **value**, not an identifier parsed as a column by the database. The result may be sorting by a constant expression or fail to produce the intended meaning.

### 4.1. Selecting `ORDER BY` Columns via an Allowlist

Suppose the client may only sort by name, email, or creation date. The server defines a mapping **containing no free-form input**:

~~~python
SORT_COLUMNS = {
    "name": "name",
    "email": "email",
    "created": "created_at",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}

sort_col = SORT_COLUMNS.get(requested_sort)
sort_dir = SORT_DIRECTIONS.get(requested_direction)

if sort_col is None or sort_dir is None:
    raise ValueError("Unsupported sort options")

# Only interpolate literals from the server code mapping.
sql = f"""
    SELECT id, email
    FROM customers
    WHERE tenant_id = ?
    ORDER BY {sort_col} {sort_dir}, id ASC
"""
rows = connection.execute(sql, (trusted_tenant_id,)).fetchall()
~~~

The interpolation of `sort_col` and `sort_dir` here uses only fixed values from server-side mapping tables, **never** inserting client-chosen strings directly into syntax. `tenant_id` still uses a placeholder.

### 4.2. Other Positions Requiring Server-Decided Syntax

| Dynamic Component | Bind as Literal Value? | Design Approach |
| --- | --- | --- |
| Table or schema name | Do not treat a value placeholder as an identifier | Allowlist mapping; driver-appropriate identifier quoting/composition API |
| `SELECT`, `ORDER BY` column names | No | Server-decided mapping |
| `ASC`/`DESC` direction | No | Enum allowlist |
| Operators `=`, `<`, `LIKE` | Do not use arbitrary input as an operator | Select branches from a fixed set of operators |
| `JOIN` or `WHERE` expressions | No | Build from trusted query fragments or a query builder with a clear contract |
| Single value `email`, `price`, `created_at` | Yes | Driver parameter binding |
| List of values | Yes, though placeholder structure varies by API | Build exact placeholder count by size or use array parameters if supported |

Some drivers provide dedicated identifier-quoting/composition APIs. For example, Psycopg has `sql.Identifier` to construct table/column names safely for syntax; **allowlists and authorization** remain mandatory to decide whether the user may select that identifier.

## 5. Binding Does Not Mean Validation and Authorization

Suppose an API receives:

~~~json
{
  "tenant_id": 999,
  "order_id": "ord_123",
  "status": "paid"
}
~~~

Even if the developer binds all these fields into SQL, the request can still violate **authorization and business rules**. The sender must not choose `tenant_id` arbitrarily when modifying data within a logged-in session.

A safe flow requires:

1. **Parse input** to obtain concrete data types.
2. **Validate schema and semantics**: `order_id` is a valid identifier; `status` belongs to an allowed enum; amounts or timestamps are within bounds.
3. **Authenticate actor/integration** and resolve the tenant from trusted server data.
4. **Verify state and resource permissions**: order belongs to the tenant; state transition is allowed.
5. **Bind values** when executing the query.
6. **Execute within an atomic transaction/condition** if multiple checks must remain consistent, avoiding check-then-use races on changed state.

Example update enforcing tenant and status constraints:

~~~python
def mark_paid(connection, trusted_tenant_id: int, order_id: str):
    with connection:
        cursor = connection.execute(
            """
            UPDATE orders
            SET status = ?
            WHERE tenant_id = ?
              AND external_order_id = ?
              AND status = ?
            """,
            ("paid", trusted_tenant_id, order_id, "pending"),
        )
        return cursor.rowcount == 1
~~~

All values are bound. Both `tenant_id` and `status = 'pending'` are checked **within the update operation itself**, avoiding a read-then-unconditional-update race. In real payment workflows, also verify amounts, event sources, idempotency, and other invariants.

**Binding stops input from altering SQL syntax. Authorization determines which resources input is allowed to affect.** A system needs both.

## 6. Binding with Data Types and NULL Values

Binding is not only about strings. Drivers have converters between programming language types and database types. Read the documentation on **type adaptation** for integers, decimals, booleans, date/time, binary, and JSON.

### 6.1. Avoid Loose Type Coercion

Example of a `quantity` field requiring a positive integer:

~~~python
def require_quantity(value):
    # In Python, bool is a subclass of int; check exact type when strictness is needed.
    if type(value) is not int or not (1 <= value <= 100):
        raise ValueError("Invalid quantity")
    return value

quantity = require_quantity(parsed_json["quantity"])
cursor.execute(
    "UPDATE order_items SET quantity = ? WHERE id = ?",
    (quantity, item_id),
)
~~~

Passing the string `"999999999999"` and expecting the DB to convert types automatically can cause errors, rounding, or business limit violations. **Validate types before binding**, even though binding protects query syntax.

### 6.2. `NULL` Values Have Distinct SQL Semantics

SQL uses three-valued logic for `NULL`. In standard SQL, `column = NULL` does not mean "column is NULL"; an `IS NULL` expression is needed. Thus, binding `None` into `column = ?` will not automatically turn `=` into `IS NULL`.

~~~python
if requested_status is None:
    sql = """
        SELECT id FROM orders
        WHERE tenant_id = ? AND status IS NULL
    """
    params = (trusted_tenant_id,)
else:
    sql = """
        SELECT id FROM orders
        WHERE tenant_id = ? AND status = ?
    """
    params = (trusted_tenant_id, requested_status)

rows = connection.execute(sql, params).fetchall()
~~~

Both branches are fixed SQL statements selected by server code; no syntax is constructed from raw input. Some databases provide null-safe comparison operators, but read docs before use to ensure portability and exact semantics.

### 6.3. Money, Time, Binary, and JSON

- **Money:** prefer integers in smallest units or decimals with explicit rounding rules; avoid binary floats unsuitable for currency precision.
- **Time:** validate timezone, format, and valid range; use driver date/time types rather than concatenating time strings into SQL.
- **Binary/blob:** pass bytes through the driver's parameter/binary API.
- **JSON:** JSON values can be bound via database type/adapters; however, **never** take a client JSON object as a SQL fragment, arbitrary JSON path, or dynamic column name.
- **Extended types:** such as arrays/ranges/UUIDs require checking driver adapters and corresponding schemas.

Even when binding handles values, enforce **size/range/cardinality** bounds to prevent query overload, excessive storage, or invalid business data.

## 7. IN Lists: Do Not Join Lists into SQL

A common requirement is fetching multiple records by client-selected IDs. Anti-pattern:

~~~python
# Unsafe if IDs come from outside.
sql = "SELECT id FROM orders WHERE id IN (" + ",".join(raw_ids) + ")"
cursor.execute(sql)
~~~

Joining `raw_ids` into SQL yourself is not binding. Proper handling depends on the driver.

### 7.1. Generating Placeholders Matching Element Count

With Python `sqlite3`:

~~~python
def load_orders_by_ids(connection, trusted_tenant_id: int, raw_ids):
    if type(raw_ids) is not list or len(raw_ids) > 100:
        raise ValueError("Invalid ID list")
    if any(type(value) is not int or value <= 0 for value in raw_ids):
        raise ValueError("Invalid ID")

    if not raw_ids:
        return []  # Do not build empty SQL IN ().

    placeholders = ", ".join("?" for _ in raw_ids)
    sql = f"""
        SELECT id, status
        FROM orders
        WHERE tenant_id = ?
          AND id IN ({placeholders})
    """
    params = (trusted_tenant_id, *raw_ids)
    return connection.execute(sql, params).fetchall()
~~~

Here, `placeholders` generates only server-controlled `?` characters, while **each ID is bound individually**. Capping the element count helps prevent heavy queries and avoids hitting driver/database parameter limits.

### 7.2. Array Parameters When Supported by Driver and Database

PostgreSQL supports array types and operators suited to array queries, such as `= ANY($n)` in certain contexts. When the driver supports typed array binding, a single array-bearing parameter can replace generating long placeholder lists. Check **SQL array type, adapter serialization, empty array, and NULL behavior** in the docs. Never pass a comma-separated CSV string `"1,2,3"` into one placeholder expecting the DB to treat it as three values.

**Rule:** never take a user's comma-separated string and interpolate it verbatim into `IN (...)`.

## 8. LIKE: Syntax-Safe Binding Still Requires Wildcard Control

In SQL `LIKE`, `%` and `_` are **search pattern wildcards**, not SQL injection. When binding a string into `LIKE ?`, users can still control the meaning of the allowed **pattern**, such as making searches overly broad or resource-intensive.

If the product allows pattern search, this may be an intended feature. However, if the requirement is "match the literal substring entered", `LIKE` wildcards must be escaped according to the **SQL dialect**.

SQLite example with backslash as escape character:

~~~python
def escape_like_literal(value: str) -> str:
    if type(value) is not str or len(value) > 100:
        raise ValueError("Invalid search term")
    return (
        value.replace("\\", "\\\\")
             .replace("%", "\\%")
             .replace("_", "\\_")
    )

term = escape_like_literal(search_text)
pattern = "%" + term + "%"

# Raw Python string preserves the backslash in the SQL ESCAPE syntax.
sql = r"""
    SELECT id, name FROM customers
    WHERE tenant_id = ?
      AND name LIKE ? ESCAPE '\'
"""
rows = connection.execute(sql, (trusted_tenant_id, pattern)).fetchall()
~~~

**Two separate layers:**

1. **Parameter binding:** prevents `search_text` from changing SQL structure.
2. **LIKE wildcard escaping:** causes `%` and `_` in user input to act as literal characters if the application intends literal substring matching.

Test against the database in use because `LIKE` escaping and comparison rules vary across dialects/collations; do not blindly copy this escaping function to every engine. For large queries or fuzzy search, consider full-text search or dedicated indexes with resource limits.

## 9. INSERT, UPDATE, DELETE, and Batch Operations

Parameter binding is not only for `SELECT`. Every command accepting external values must use the appropriate parameterization mechanism.

### 9.1. Safe INSERT

~~~python
cursor.execute(
    """
    INSERT INTO tickets (tenant_id, title, description)
    VALUES (?, ?, ?)
    """,
    (trusted_tenant_id, validated_title, validated_description),
)
~~~

### 9.2. UPDATE with Authorization Conditions

~~~python
cursor.execute(
    """
    UPDATE tickets
    SET title = ?
    WHERE tenant_id = ? AND id = ?
    """,
    (validated_title, trusted_tenant_id, ticket_id),
)
~~~

Here, `tenant_id` comes from the authenticated session, and `ticket_id` is validated and verified within the allowed scope. Check the affected row count per business requirements.

### 9.3. DELETE by Verified Key

~~~python
cursor.execute(
    "DELETE FROM tickets WHERE tenant_id = ? AND id = ?",
    (trusted_tenant_id, ticket_id),
)
~~~

Do not view concatenating a validated `ticket_id` into SQL as safer than binding. Even when a field contains only numbers, parameterized queries preserve a clear architecture when schemas or parsers change.

### 9.4. Batch Insert

~~~python
rows = [
    (trusted_tenant_id, validate_title(item["title"]))
    for item in imported_items
]

if len(rows) > 500:
    raise ValueError("Batch too large")

cursor.executemany(
    "INSERT INTO tickets (tenant_id, title) VALUES (?, ?)",
    rows,
)
~~~

`executemany` (or a driver's bulk binding API) passes multiple parameter sets for one statement per driver contract. Cap batch sizes, manage transactions, and check per-record permissions when needed. Dedicated bulk-load APIs or `COPY` have their own mechanisms; **do not assume they parameterize identically to `execute`**.

## 10. ORMs, Query Builders, and Raw SQL

ORMs typically reduce manual SQL writing by providing object-oriented query APIs. However, "using an ORM" does not mean every call path prevents SQL injection.

### 10.1. Structured Query Builders

A safe usage pattern expresses fields and values via APIs that the ORM understands as distinct components:

~~~python
# ORM pseudocode: method names depend on the library.
query = (
    query_builder.table("tickets")
    .where("tenant_id", "=", trusted_tenant_id)
    .where("title", "=", search_title)
)
~~~

Never conclude the pseudocode above is safe for every ORM. Check the `where` method docs: which arguments are code-chosen identifiers, which are bound as values, and whether any shortcuts accept raw SQL fragments.

### 10.2. Raw SQL in ORMs

Many ORMs provide `raw`, `text`, `literal`, or `unsafe` APIs. When using them, responsibility for keeping data separate from syntax returns to the query author.

SQLAlchemy example with named bind parameters:

~~~python
from sqlalchemy import text

stmt = text("""
    SELECT id FROM customers
    WHERE tenant_id = :tenant_id AND email = :email
""")

result = connection.execute(
    stmt,
    {"tenant_id": trusted_tenant_id, "email": user_email},
)
~~~

Never construct `text(f"... {user_email} ...")`; SQL was already interpolated before the ORM received it. When table/column names must be dynamic, use library-supported SQL expression/identifier constructs or allowlist mappings.

### 10.3. Stored Procedures Do Not Automatically Prevent Injection

A stored procedure accepting input parameters does not guarantee internal code is safe if the procedure concatenates strings into **dynamic SQL**. Unsafe logic example:

~~~sql
-- Pseudocode illustrating an anti-pattern inside a stored procedure:
dynamic_sql := 'SELECT id FROM users WHERE email = ''' || input_email || '''';
EXECUTE dynamic_sql;
~~~

Conversely, a stored procedure using static queries or dialect-appropriate parameterized dynamic SQL can protect the boundary properly. **Inspect code inside procedures and dynamic execution docs**, not just `CALL`/`EXEC` names.

## 11. Second-Order SQL Injection: Previously Stored Data Must Still Be Bound

Not all dangerous inputs arrive directly from requests. A value can be stored validly in the database, then retrieved by another job and concatenated into a SQL statement.

Example:

1. A webhook sends a customer note; Service A stores the note using parameterization.
2. A reporting job reads that note back from the database.
3. Service B concatenates the note into a SQL query to look up the corresponding customer.

At step 3, data originating from an external source is reused as SQL syntax. This is a form of **second-order SQL injection**: the initial payload did not need to take effect at storage time.

~~~python
# Wrong: stored_email was saved in the DB, yet remains data.
sql = "SELECT id FROM customers WHERE email = '" + stored_email + "'"

# Right: protect at every new SQL sink.
rows = cursor.execute(
    "SELECT id FROM customers WHERE email = ?",
    (stored_email,),
).fetchall()
~~~

**Already residing in the database does not make data trustworthy for constructing SQL.** The same applies to values from CSV imports, logs, JSON payloads, ETL systems, message queues, or text extracted from documents. Parameter binding must be applied **wherever data enters SQL**, not only at HTTP ingress.

## 12. Parameter Binding and Complementary Defenses

Parameter binding is a critical technical boundary, yet applications still need layered defenses.

| Measure | Purpose | Relationship to Parameter Binding |
| --- | --- | --- |
| **Schema validation** | Type, length, enum, bounds, and field relationships | Prevents invalid business data or resource exhaustion |
| **Authorization** | Which account/tenant may read or write which resource | Cannot be replaced by binding |
| **Least-privilege DB role** | Limits tables, operations, and dangerous permissions | Reduces impact if another vulnerability exists |
| **Transactions/constraints** | Preserves invariants and consistency under concurrency | Prevents races/invalid writes |
| **Statement timeout/limit** | Caps resource-heavy queries | Prevents performance abuse even with safe syntax |
| **Output encoding** | Renders data safely in HTML/JS contexts | Cannot be replaced by SQL parameterization |
| **Audit/logging** | Investigates operations and risks | Avoid logging secrets/PII or building SQL from logs |
| **WAF/detection** | Detects attack patterns and helps shed load | Does not replace sink-level safety mechanisms |

An overly privileged DB user increases impact if query logic or authorization fails, even when binding stops SQL injection syntax. Especially in multi-tenant environments, every query must make **resource scope** explicit.

## 13. Common Misconceptions About Binding

**"Single quotes are already escaped, so parameters aren't needed."** Manual escaping depends on encoding, SQL dialect, and string usage. Use the driver's parameterized API; never build custom character replacement functions to protect SQL.

**"Alphanumeric-only validation is enough."** For narrow ID formats, allowlists help control data, yet do not replace parameter binding; many valid cases require punctuation or Unicode. When schemas evolve, concatenated queries remain an anti-pattern.

**"Column names can be passed via `?`."** Value placeholders are not identifiers. Pick column/table names from mappings or driver identifier composition APIs.

**"Passing `1,2,3` into one parameter replaces the whole `IN (...)`."** One placeholder typically represents one value; placeholder counts or array bindings must follow the specific API.

**"Binding `%abc%` automatically neutralizes `LIKE` wildcards."** Binding keeps SQL syntax safe, yet `%` and `_` retain wildcard meaning inside the pattern value. If literal matching is needed, escape per `LIKE` rules.

**"Passing SQL `NULL` through a parameter makes `= NULL` work automatically."** `NULL` has special semantics; use `IS NULL` or a dialect-appropriate null-safe operator.

**"ORMs or stored procedures automatically protect everything."** Raw SQL paths, dynamic SQL, or query fragments still require review and parameterization.

**"Binding also solves access control."** A parameterized query can still read another tenant's data if the tenant condition is missing or taken from self-declared request fields.

**"If logs show SQL with values already filled in, binding isn't working."** Some drivers/logging layers render SQL with values for debugging. Do not infer parameter transmission mechanics solely from debug strings; check actual APIs, docs, and behavioral tests.

## 14. Testing Parameter Binding

Good tests must prove that **special values do not alter query conditions or structure**, while valid data continues to be stored and retrieved intact.

### 14.1. Small Integration Test with SQLite

~~~python
import sqlite3

def find_customer(conn, tenant_id: int, email: str):
    return conn.execute(
        "SELECT id FROM customers WHERE tenant_id = ? AND email = ?",
        (tenant_id, email),
    ).fetchall()

with sqlite3.connect(":memory:") as conn:
    conn.execute("""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            tenant_id INTEGER NOT NULL,
            email TEXT NOT NULL
        )
    """)
    conn.executemany(
        "INSERT INTO customers (tenant_id, email) VALUES (?, ?)",
        [
            (1, "O'Brien@example.com"),
            (2, "other@example.com"),
        ],
    )

    # Name with apostrophe is stored and retrieved accurately.
    assert len(find_customer(conn, 1, "O'Brien@example.com")) == 1

    # String resembling SQL syntax is strictly a literal search value.
    unusual_email = "' OR '1'='1"
    assert find_customer(conn, 1, unusual_email) == []

    # Same value querying a different tenant leaks no data.
    assert find_customer(conn, 2, "O'Brien@example.com") == []
~~~

This example proves a few invariants for **SQLite and the tested call path**. It does not prove every SQL query in the project is safe, nor does it check how the backend obtains the tenant ID or actor permissions. If the application uses PostgreSQL, MySQL, or another ORM, add integration tests with the **real driver/dialect**.

### 14.2. Testing Matrix

| Scenario | Input or Condition | Expectation |
| --- | --- | --- |
| Apostrophe | `O'Brien` | Stored/looked up verbatim, does not modify SQL |
| Condition-like string | `' OR '1'='1` | Treated as one value, does not expand result set |
| Unicode | Vietnamese diacritics or international characters | Driver/DB encodes and compares per contract |
| Wrong type | Object/array instead of email string | Schema rejects before SQL |
| Out-of-range number | Negative or huge `quantity` | Validation rejects or business logic checks |
| `NULL` | Absent optional filter | Selects `IS NULL`/corresponding logic, no semantics confusion |
| Empty `IN` list | No IDs | Does not build invalid SQL or unintended query |
| Oversized `IN` | Thousands of IDs | Blocked/batched per limit and product rules |
| Literal `LIKE` | `%` and `_` in search term | Do not become wildcards if contract demands literal |
| Dynamic `ORDER BY` | Column/direction outside enum | Rejected, no fragment injected |
| ORM/raw SQL | Same source crossing multiple methods | Every raw path is parameterized |
| Stored procedure | Dynamic SQL inside procedure | Does not concatenate input into syntax |
| Second-order | Stored string used in a new query | Still bound at the new sink |
| Multi-tenant | Valid ID belonging to another tenant | Does not read/write unauthorized data |
| Race/concurrency | Concurrent updates to same record | Transaction/atomic conditions maintain invariants |

### 14.3. What to Observe in Tests?

- **Returned records and database mutations**, not only HTTP status.
- **Whether final query conditions** stay intact when input contains punctuation.
- **Updated/deleted row counts**, alongside tenant/resource checks.
- **Dynamically constructed queries** from sorts, filters, or lists: only server-controlled placeholders/fragments change.
- **The actual driver protocol/API** called; avoid formatting queries manually in tests and mistaking them for prepared SQL.
- **Asynchronous pipelines**: whether queues, reports, imports, exports, and stored procedures reuse data.
- **Time, batch, and large-data limits** when the risk is resource exhaustion rather than syntax injection.

Use isolated test environments, mock data, and low-privilege DB accounts. Destructive payloads are not needed to verify the parameter binding boundary; many cases can be proven by confirming **no out-of-condition records appear**.

## 15. Code Review Checklist

When reviewing a change that uses SQL, answer:

1. **Which data sources are untrusted?** Forms, webhooks, files, caches, stored DB data, AI outputs, or message queues?
2. **Are all values bound?** Look for string concatenation, f-strings, `format`, interpolation, and raw SQL fragments.
3. **Do placeholders match the driver?** Symbol, parameter order/types, and execute method per docs?
4. **Are there dynamic identifiers/keywords?** Are table/column names, sort directions, operators, JSON paths, or `WHERE` parts client-determined?
5. **Are there `IN` lists?** Empty case, limit, per-element binding, or properly typed array parameters?
6. **Is `LIKE` used?** Are wildcards intentional features; if not, are literal patterns escaped per dialect?
7. **Are `NULL`/type conversions present?** Types, nulls, decimals, dates, JSON, and Unicode handled properly?
8. **Are ORMs/raw SQL/stored procedures used?** Does any path turn raw input into fragments or dynamic SQL?
9. **Are authorization and tenant filters present?** Resource and tenant IDs obtained from trusted sources and permission-checked?
10. **Are final outcomes tested?** Valid quotes, Unicode, syntax-like data, type errors, second-order, and concurrency?
11. **How are DB privileges and timeouts set?** Not using an account broader than needed?
12. **Where does post-SQL data go?** If going to HTML, shell, templates, or AI tools, is it protected for the new context?

## 16. Practice Exercises

**Exercise 1 — Identify the bug.**

~~~python
email = request_data["email"]
stmt = f"SELECT id FROM users WHERE email = '{email}'"
cursor.execute(stmt)
~~~

*Task:* explain why passing `email` through a regex still does not make this snippet parameter binding. Rewrite using your driver's placeholders.

**Exercise 2 — Dynamic sorting.** The client picks `sort=created` or `sort=name` and `direction=asc/desc`. Can you bind both the column name and keyword using two `?` markers?

*Hint:* distinguish **SQL syntax** from **literal values**. Use an allowlist mapping and bind regular filter values.

**Exercise 3 — Searching for a percent sign.** An admin tool needs to search product names containing a literal `%` character. Does binding into `LIKE ?` satisfy the full requirement?

*Hint:* binding prevents SQL injection; `LIKE` wildcards still need dialect-specific escaping if the product wants literal character matching.

**Exercise 4 — Multi-tenant webhook.** A provider sends an event with `order_id` and `tenant_id`; the backend binds them and updates order status. Are extra checks needed?

*Hint:* source signature, integration→tenant mapping, object ownership, status, amount, idempotency, and transactions are independent of injection.

**Exercise 5 — Data from the DB.** A customer name stored via a prepared statement is retrieved to generate a report. Can that name be concatenated directly into a new SQL query because it is "already in the DB"?

*Hint:* this can be a source of second-order SQL injection. Use binding at **every SQL sink**.

## 17. Summary

**Parameter binding prevents SQL injection by keeping untrusted values separate from SQL query syntax.** Customer names, emails, order codes, or previously stored data can contain special characters without altering the statement, provided the application uses the database driver's parameter API properly.

However, binding does not choose table/column names, operators, sort orders, or externally supplied SQL fragments. Dynamic syntax components must come from **allowlist mappings, appropriate query builder/identifier APIs, and server-controlled code**. `IN`, `LIKE`, `NULL`, and type conversions must be handled according to specific database semantics. ORMs, stored procedures, and data read back from the DB can still introduce vulnerabilities if SQL concatenation paths exist.

A solid design combines **parameterized queries**, contract-accurate validation, tenant/resource authorization, least-privilege DB roles, transactions/business invariants, and realistic testing. When data continues onward to NoSQL, shell, HTML, templates, or LLMs/agents, it needs safety mechanisms tailored to **the context of the new sink**; SQL parameterization does not replace those layers.
