# Named Parameters in SQL Injection: Naming Safely Bound Values

## Learning Objectives

After this lesson, learners can:

1. Explain what a **named parameter** is and distinguish it from a **positional parameter** in SQL queries.
2. Write queries with named placeholders and pass values using the binding API of a driver, query library, or ORM.
3. Identify the limitations of named parameters: parameters represent **values**, and do not automatically replace table names, column names, operators, or dynamic SQL fragments.
4. Handle cases with multiple parameters, the same name appearing multiple times, data types, `NULL` values, `LIKE`, `IN`, and dynamic conditions.
5. Test to prove external data does not alter query structure, including data already stored in the database or decoded from requests.

This lesson belongs to the **SQL injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax—covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection along with parameterization, output encoding, testing, and context-specific defenses. The focus here is the **named parameter** mechanism in SQL queries.

## 1. The Problem: User Data Entering SQL Syntax

Consider an application searching accounts by display name. If the application concatenates input into SQL itself:

~~~python
# Wrong example: name comes from a form, API, or database.
name = request_data["name"]
sql = "SELECT id, display_name FROM users WHERE display_name = '" + name + "'"
cursor.execute(sql)
~~~

A value containing a single quote like `O'Neil` can already break the SQL statement. Strings structured like SQL syntax can also affect query meaning depending on the concatenation site and how the database/driver executes it. The cause is that the application asks the SQL parser to **interpret data as part of the command text**.

Named parameters separate the two parts:

~~~sql
SELECT id, display_name
FROM users
WHERE display_name = :name
~~~

Here, `:name` is a **slot reserved for a value** in syntax supported by the specific library. At execution time, the application passes a mapping such as `{"name": "O'Neil"}` to the driver, rather than replacing `:name` itself with a quoted string. The executor sees `O'Neil` as a comparison value, not treating the quote inside as a character modifying the SQL statement.

**Core requirement:** `:name` only carries binding semantics when **the driver or library recognizes that syntax and the called API actually binds the value**. Simply writing a `:` character inside a SQL string provides no protection against injection.

## 2. Named Parameters vs. Positional Parameters

Both forms of parameterization aim at the same goal: separating **query structure** from **values**.

| Aspect | Named Parameter | Positional Parameter |
|---|---|---|
| Example placeholder | `:username`, `:tenant_id` (library-dependent) | `?`, `$1`, `$2` (driver-dependent) |
| Typical value passing | Mapping/map by name | Array/sequence by position |
| Readability | Parameter names convey business meaning | Concise, suited to simple queries |
| Reordering conditions | Usually lower risk of swapping values | Must re-align placeholder order |
| Reusing one value in multiple places | Some libraries allow repeating the same name | May require repeating the value by position |
| Support availability | Depends on driver/ORM/query builder | Also depends on driver/ORM/query builder |
| Prevents SQL injection | Yes when bound properly | Yes when bound properly |

Conceptual example:

~~~text
Named:
  SQL:    WHERE tenant_id = :tenant_id AND status = :status
  Bind:   { tenant_id: 42, status: "active" }

Positional:
  SQL:    WHERE tenant_id = $1 AND status = $2
  Bind:   [42, "active"]
~~~

**There is no single standard named placeholder syntax across all DBMSs and drivers.** For instance, Python `sqlite3` supports `:name`; SQLAlchemy supports named binds in SQLAlchemy expressions; Spring `NamedParameterJdbcTemplate` supports `:name` and translates it into appropriate JDBC parameters; the `pg` library for PostgreSQL in Node.js uses `$1`, `$2` in its common API. In practice, always check the documentation and current API of the library your project uses.

## 3. How It Works: Binding Instead of Manual String Replacement

~~~mermaid
sequenceDiagram
    actor Client as User
    participant App as Application
    participant Library as Driver / Query Library
    participant DB as SQL engine
    Client->>App: Send name = "O'Neil"
    App->>Library: SQL with :name and parameter mapping
    Library->>DB: Query structure and bound values via protocol
    DB-->>Library: Result rows
    Library-->>App: Result data
    App-->>Client: Controlled response
~~~

The diagram shows the principle; it does not claim every driver sends the same number of packets or keeps long-lived prepared statements on the server. A library may convert named placeholders to positional placeholders, create a prepared statement, or use an equivalent binding mechanism. What must be verified is that the library **does not take user values to reconstruct SQL syntax via dangerous string concatenation**.

Never write a function replacing `:name` via `sql.replace(":name", userValue)`. Doing so destroys the boundary between data and syntax and easily breaks when placeholders appear inside literals, comments, or when parameter names share prefixes.

## 4. Basic Example with Python sqlite3

Python's standard `sqlite3` module supports the `:name` named placeholder syntax. Example querying a user by tenant and username:

~~~python
import sqlite3

conn = sqlite3.connect("example.db")

tenant_id = 42                       # Obtained from authenticated context.
username = "O'Neil"                  # User-entered value.

rows = conn.execute(
    """
    SELECT id, username
    FROM users
    WHERE tenant_id = :tenant_id AND username = :username
    """,
    {"tenant_id": tenant_id, "username": username},
).fetchall()
~~~

`username` may contain quotes, spaces, or strings resembling SQL statements. They are passed to SQLite as data. Putting values in a dictionary **is not enough** if another piece of code still interpolates the dictionary into SQL before calling `execute`.

### Safe vs. Unsafe Code Comparison

~~~python
search = "O'Neil"

# Wrong: direct interpolation to build SQL syntax.
unsafe_query = f"SELECT id FROM users WHERE username = '{search}'"

# Right: keep query text fixed and pass parameter mapping.
safe_query = "SELECT id FROM users WHERE username = :username"
rows = conn.execute(safe_query, {"username": search}).fetchall()
~~~

Do not confuse Python f-strings, `str.format`, `%` formatting, or `+` concatenation with database driver binding mechanisms. They only manipulate **strings in the programming language**, not SQL boundaries.

### One Parameter Name Can Appear Multiple Times

In SQLite, the same named parameter can be used in multiple value positions within one statement:

~~~python
rows = conn.execute(
    """
    SELECT id, username
    FROM users
    WHERE tenant_id = :tenant_id
      AND (username = :term OR display_name = :term)
    """,
    {"tenant_id": tenant_id, "term": search},
).fetchall()
~~~

This avoids repeating the same value in a positional parameter list. However, other libraries may have different rules regarding duplicate parameter names, placeholder repetition, or collection expansion; rely on the contract of the specific library.

### Missing, Extra, or Mismatched Parameter Names

In Python `sqlite3`, when using named placeholders with a dictionary, **missing a required key** raises a binding error; a dictionary with extra keys may be ignored depending on the API. Allowing extra keys in the library does not mean an endpoint should accept arbitrary fields from clients. Schema validation and the parameter list built by the application should remain explicit.

~~~python
params = {
    "tenant_id": tenant_id,
    "username": search,
}
rows = conn.execute(
    "SELECT id FROM users WHERE tenant_id = :tenant_id AND username = :username",
    params,
).fetchall()
~~~

It is best to construct the mapping from **validated fields**, rather than passing raw `request.json` or form objects straight into every database call.

## 5. Example with SQLAlchemy: text() and Named Binds

In SQLAlchemy, the `text()` function builds a textual SQL expression that can use named bind parameters. Python example:

~~~python
from sqlalchemy import create_engine, text

engine = create_engine("sqlite+pysqlite:///example.db")

stmt = text("""
    SELECT id, username
    FROM users
    WHERE tenant_id = :tenant_id
      AND username = :username
""")

with engine.connect() as conn:
    rows = conn.execute(
        stmt,
        {
            "tenant_id": 42,
            "username": "O'Neil",
        },
    ).mappings().all()
~~~

SQLAlchemy manages binding according to the underlying **dialect** and driver. The same `text()` expression can be translated into backend-appropriate placeholders, provided the API is used properly. Never handle quotes manually or concatenate strings into the expression before passing it to SQLAlchemy.

### Named Parameters Do Not Make Input SQL-Safe If String Concatenation Remains

~~~python
from sqlalchemy import text

sort_by = request_data["sortBy"]

# Wrong: sort_by is concatenated at a SQL identifier/syntax position.
stmt = text(
    "SELECT id, username FROM users ORDER BY " + sort_by
)

# Still wrong despite a named bind in another condition, because ORDER BY is concatenated:
stmt = text(
    "SELECT id, username FROM users "
    "WHERE tenant_id = :tenant_id ORDER BY " + sort_by
)
~~~

To support dynamic sorting, select identifiers from a server-side allowlist (Section 8). Having a parameterized query in part of a SQL statement does not protect the remaining parts concatenated from arbitrary data.

## 6. Example with Spring NamedParameterJdbcTemplate

In plain JDBC, `PreparedStatement` usually binds by position (`?`). Spring provides `NamedParameterJdbcTemplate` to write parameters by name and handle translating them to the corresponding bindings. Example:

~~~java
import java.util.List;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

public class UserRepository {
    private final NamedParameterJdbcTemplate jdbc;

    public UserRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<Long> findIds(long tenantId, String username) {
        String sql = """
            SELECT id
            FROM users
            WHERE tenant_id = :tenantId
              AND username = :username
            """;

        MapSqlParameterSource params = new MapSqlParameterSource()
            .addValue("tenantId", tenantId)
            .addValue("username", username);

        return jdbc.query(
            sql,
            params,
            (rs, rowNum) -> rs.getLong("id")
        );
    }
}
~~~

This Java example uses text blocks (Java 15 and above). The names `:tenantId` and `:username` in SQL must match the names in `MapSqlParameterSource`. Method-received values are bound separately; table names, column names, and SQL expressions remain decided by source code.

**Important distinction:** `NamedParameterJdbcTemplate` is a Spring-specific API. Do not take SQL containing named placeholders and pass it directly to `java.sql.PreparedStatement` or another driver expecting every system to understand the same `:name` syntax.

### Repeated Parameter Names in Spring

~~~java
String sql = """
    SELECT id
    FROM users
    WHERE tenant_id = :tenantId
      AND (username = :term OR display_name = :term)
    """;

MapSqlParameterSource params = new MapSqlParameterSource()
    .addValue("tenantId", tenantId)
    .addValue("term", keyword);
~~~

In this example, `:term` appears twice while only one logical value is supplied. The library handles binding the corresponding positions.

## 7. Are Named Parameters a Feature of SQL Itself?

Not necessarily. Some SQL environments support named parameter syntax at the SQL or proprietary API layer; drivers and ORMs can add a **naming layer** and translate it into parameter forms supported by the backend.

Example in Node.js with the `pg` package:

~~~javascript
const tenantId = req.auth.tenantId;
const username = req.body.username;

// pg uses positional $1, $2 in its common query API.
const result = await pool.query(
  "SELECT id, username FROM users " +
    "WHERE tenant_id = $1 AND username = $2",
  [tenantId, username]
);
~~~

This query is still **safely parameterized** even without named parameters. Never write custom code converting `:username` into a user string and call that named binding. If a project needs named parameters, pick a library that officially supports them and understand how it actually binds them.

### Why Placeholder Names Are Only Part of a Library's Syntax

Variations seen across ecosystems:

| Ecosystem | Example | Notes |
|---|---|---|
| Python `sqlite3` | `:name` | Pass a dictionary containing `{"name": value}` |
| SQLAlchemy `text()` | `:name` | Translated via dialect-appropriate binding mechanism |
| Spring `NamedParameterJdbcTemplate` | `:name` | Spring maps names to JDBC bindings |
| Node.js `pg` | `$1`, `$2` | Common API uses positional binding |
| JDBC `PreparedStatement` | `?` | Binds by parameter index |

Do not treat this table as an exhaustive list for every library version; always verify the exact API being deployed.

## 8. Key Limitation: Named Parameters Only Represent Values

Named parameters **do not arbitrarily replace the following parts** of a SQL statement:

- Table names or schema names.
- Column names, column lists, or aliases.
- Comparison operators, `ASC`/`DESC` keywords, function names.
- Entire `WHERE`, `JOIN`, `ORDER BY` clauses, or an arbitrary SQL snippet.

The following intended usage is incorrect:

~~~sql
-- This is not a way to dynamically choose a column name in most binding APIs:
SELECT id, username FROM users ORDER BY :sortColumn
~~~

If `:sortColumn` is bound with the string `"created_at"`, it is usually treated as an **expression value**, not the query identifier `created_at`. In some drivers or DBMSs, this may fail to sort as expected or raise an error. Do not rely on the fact that a statement executes without error to conclude it sorts correctly.

### Safe Approach: Server-Controlled Syntax Allowlist

~~~python
from sqlalchemy import text

SORT_COLUMNS = {
    "newest": "created_at",
    "name": "username",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}

sort_by = request_data["sortBy"]
direction = request_data["direction"]

if sort_by not in SORT_COLUMNS or direction not in SORT_DIRECTIONS:
    raise ValueError("Unsupported sort option")

# Concatenated fragments are all server-defined constants.
order_column = SORT_COLUMNS[sort_by]
order_direction = SORT_DIRECTIONS[direction]

stmt = text(
    "SELECT id, username FROM users "
    "WHERE tenant_id = :tenant_id "
    f"ORDER BY {order_column} {order_direction}"
)

with engine.connect() as conn:
    rows = conn.execute(
        stmt, {"tenant_id": authenticated_tenant_id}
    ).mappings().all()
~~~

The f-string here interpolates only **two constants chosen from static mappings**; `sort_by` and `direction` never appear verbatim in SQL. If a new column name is added, update the allowlist and verify authorization rules for that column.

If you must work with dynamic table names or identifiers from a controlled source, use the ecosystem's identifier-quoting API or query builder. However, **identifier quoting does not mean letting users pick any identifier**; allowlists and authorization remain mandatory.

## 9. Data Types, NULL, and Named Parameters

Bind parameters do not prove a value has the right business type. A `user_id` field must be a positive integer or valid UUID; a `status` field must belong to a server-defined enum. Schema validation should run before executing the query.

~~~python
status = request_data["status"]
if not isinstance(status, str) or status not in {"active", "disabled"}:
    raise ValueError("Invalid status")

rows = conn.execute(
    """
    SELECT id FROM users
    WHERE tenant_id = :tenant_id AND status = :status
    """,
    {"tenant_id": authenticated_tenant_id, "status": status},
).fetchall()
~~~

### NULL Is Not the Same as the String `"NULL"`

When binding a null value (such as `None` in Python), remember SQL's three-valued logic: `column = NULL` or `column = :param` where `:param` is SQL NULL does not evaluate as a true equality comparison like two ordinary values. The query must use `IS NULL` or a null-safe comparison syntax supported by the database.

Example:

~~~python
if requested_category is None:
    sql = """
        SELECT id FROM products
        WHERE tenant_id = :tenant_id AND category IS NULL
    """
    params = {"tenant_id": authenticated_tenant_id}
else:
    sql = """
        SELECT id FROM products
        WHERE tenant_id = :tenant_id AND category = :category
    """
    params = {
        "tenant_id": authenticated_tenant_id,
        "category": requested_category,
    }

rows = conn.execute(sql, params).fetchall()
~~~

Both branches choose a **static** SQL statement and pass values via a mapping. There is no need to concatenate input values into SQL operators. If the library supports null-safe expressions or a query builder, use the API corresponding to your dialect.

### Date and Number Formatting

Never convert dates or numbers into formatted quoted strings and concatenate them into SQL. Parse and validate types against the API contract, then bind using the driver-supported type. For monetary amounts, consider decimal or integer minor-unit types rather than floating-point numbers when business logic requires precision. For dates and times, define timezones and appropriate timestamp types.

## 10. LIKE: Safe Parameters Still Carry Wildcard Meaning

Suppose an API searches users by substring. The search pattern can be bound as follows:

~~~python
keyword = request_data["keyword"]
if not isinstance(keyword, str) or len(keyword) > 100:
    raise ValueError("Invalid keyword")

rows = conn.execute(
    """
    SELECT id, username FROM users
    WHERE tenant_id = :tenant_id
      AND username LIKE :pattern
    """,
    {
        "tenant_id": authenticated_tenant_id,
        "pattern": "%" + keyword + "%",
    },
).fetchall()
~~~

This prevents `keyword` from altering SQL structure. However, `%` and `_` act as wildcards in `LIKE`. If a user enters `%`, the pattern may match more results than intended. This is an **operator semantics** issue rather than SQL injection.

When the product requires matching `%` or `_` literally, escape them inside the **pattern value** according to the SQL dialect's rules, and still bind the pattern:

~~~python
def escape_like_literal(value: str) -> str:
    # Example using ! as the escape character in SQLite.
    return (
        value.replace("!", "!!")
             .replace("%", "!%")
             .replace("_", "!_")
    )

pattern = "%" + escape_like_literal(keyword) + "%"

rows = conn.execute(
    """
    SELECT id, username FROM users
    WHERE tenant_id = :tenant_id
      AND username LIKE :pattern ESCAPE '!'
    """,
    {"tenant_id": authenticated_tenant_id, "pattern": pattern},
).fetchall()
~~~

Retest your application's exact dialect, collation, and case-sensitivity requirements. Two parallel controls work together: **binding to protect SQL syntax** and **escaping wildcards to protect literal search meaning**.

## 11. IN Lists and Named Parameters

A list of IDs easily tempts developers to join values directly into `IN ('a','b',...)`. Do not quote and join user strings manually.

### SQLAlchemy: Expanding Binds

SQLAlchemy supports expanding parameters for `IN` expressions:

~~~python
from sqlalchemy import (
    MetaData, Table, Column, Integer, String, bindparam, select
)

metadata = MetaData()
products = Table(
    "products",
    metadata,
    Column("id", Integer),
    Column("tenant_id", Integer),
    Column("sku", String),
)

stmt = select(products.c.id, products.c.sku).where(
    products.c.tenant_id == bindparam("tenant_id"),
    products.c.sku.in_(bindparam("skus", expanding=True)),
)

skus = request_data["skus"]
if (
    not isinstance(skus, list)
    or not 1 <= len(skus) <= 50
    or any(not isinstance(s, str) or len(s) > 40 for s in skus)
):
    raise ValueError("Invalid skus")

with engine.connect() as conn:
    rows = conn.execute(
        stmt,
        {
            "tenant_id": authenticated_tenant_id,
            "skus": skus,
        },
    ).all()
~~~

The system generates the appropriate placeholders and binds each element through SQLAlchemy's mechanism. The example uses SQLAlchemy Core to illustrate the proper API; supported syntax may differ if the project uses another ORM or query builder.

### Spring: Passing a Collection for IN

`NamedParameterJdbcTemplate` can expand a list of values when used with `IN (:statuses)` in appropriate queries:

~~~java
String sql = """
    SELECT id
    FROM users
    WHERE tenant_id = :tenantId
      AND status IN (:statuses)
    """;

MapSqlParameterSource params = new MapSqlParameterSource()
    .addValue("tenantId", tenantId)
    .addValue("statuses", List.of("active", "disabled"));

List<Long> ids = jdbc.query(
    sql, params, (rs, rowNum) -> rs.getLong("id")
);
~~~

Never pass a string like `"active','disabled"` expecting the driver to handle it as a list. Validate **collection type, element count, and each value**, and check the empty array case. Depending on driver/database, `IN ()` may be invalid or the library may have specific rules; decide explicitly whether to return an empty result, omit the condition, or reject.

## 12. Dynamic Queries: Changing Structure via Code-Controlled Branches

Many reports allow optional filters. A safe query can still be built dynamically from **static SQL segments**, while values reside in the mapping.

~~~python
from sqlalchemy import text

def build_user_search(tenant_id: int, filters: dict):
    where = ["tenant_id = :tenant_id"]
    params = {"tenant_id": tenant_id}

    if "status" in filters:
        status = filters["status"]
        if status not in {"active", "disabled"}:
            raise ValueError("Invalid status")
        where.append("status = :status")
        params["status"] = status

    if "name" in filters:
        name = filters["name"]
        if not isinstance(name, str) or len(name) > 100:
            raise ValueError("Invalid name")
        where.append("username = :name")
        params["name"] = name

    statement = text(
        "SELECT id, username, status FROM users WHERE " +
        " AND ".join(where)
    )
    return statement, params

stmt, bound = build_user_search(
    authenticated_tenant_id,
    {"status": "active", "name": "O'Neil"},
)
with engine.connect() as conn:
    rows = conn.execute(stmt, bound).mappings().all()
~~~

`WHERE` conditions are picked from a list of SQL clauses pre-written in code; names and statuses from the request never appear directly in SQL text. If the schema rejects unknown fields, reject or ignore them according to explicit rules at the validation layer before calling the builder.

For complex conditions, strongly typed query builders or restricted DSLs are easier to maintain than string joining. An API accepting an arbitrary `whereSql` snippet from users carries a different privilege model and **is not automatically safe just because some remaining values are bound**.

## 13. Named Parameters in INSERT, UPDATE, DELETE Operations

Parameterization must cover write statements as well. Example with Python sqlite3:

~~~python
conn.execute(
    """
    INSERT INTO user_notes (tenant_id, author_id, body)
    VALUES (:tenant_id, :author_id, :body)
    """,
    {
        "tenant_id": authenticated_tenant_id,
        "author_id": authenticated_user_id,
        "body": form_data["body"],
    },
)
conn.commit()
~~~

With an UPDATE statement:

~~~python
conn.execute(
    """
    UPDATE user_notes
    SET body = :body
    WHERE id = :note_id
      AND tenant_id = :tenant_id
      AND author_id = :author_id
    """,
    {
        "body": validated_body,
        "note_id": validated_note_id,
        "tenant_id": authenticated_tenant_id,
        "author_id": authenticated_user_id,
    },
)
conn.commit()
~~~

Bind parameters stop data from becoming SQL syntax, yet **do not check permissions for you**. Tenant and author conditions in the example are part of resource-scope enforcement; real applications also require business authorization checks, database constraints, and transactions depending on the operation. A parameterized DELETE can still wipe out many records if the developer forgets `WHERE` or uses the wrong permission checks.

Never take `author_id`, `tenant_id`, or approval states from hidden form fields assuming they are trustworthy just because they are bound.

## 14. Named Parameters and Previously Stored Data: Second-Order SQL Injection

Suppose an application saves label names using named parameters:

~~~python
conn.execute(
    """
    INSERT INTO labels (tenant_id, label)
    VALUES (:tenant_id, :label)
    """,
    {"tenant_id": tenant_id, "label": submitted_label},
)
conn.commit()
~~~

Records can store valid strings containing quotes or semicolons. The next day, another job reads `label` and uses it in a new query. If the job concatenates `label` into SQL, it opens up **second-order injection**, even though the initial save operation was completely parameterized.

~~~python
saved_label = row["label"]

# Wrong: data from the DB can still be user-controlled.
unsafe = (
    "SELECT id FROM products WHERE label = '" +
    saved_label + "'"
)

# Right: parameterize at the new usage point.
rows = conn.execute(
    """
    SELECT id FROM products
    WHERE tenant_id = :tenant_id AND label = :label
    """,
    {"tenant_id": job_tenant_id, "label": saved_label},
).fetchall()
~~~

**The database does not automatically turn every stored value into trusted data for building SQL commands.** Whenever a field enters a new query, it must continue to be passed as a value or have syntax chosen from an allowlist.

## 15. Canonicalization: Do Not Decode and Manually Concatenate into SQL

A URL query string such as `name=O%27Neil` becomes `O'Neil` after parser processing. If the application binds this value, the quote will not alter SQL syntax. Do not inspect the raw string for `'` and then decode and concatenate the result into SQL.

Similarly, JSON Unicode escapes or CSV-extracted data can produce special characters after parsing. Good rules:

1. Parse/decode according to **the exact protocol** with byte, size, and depth limits.
2. Validate type, format, and business range on the value that will actually be used.
3. Choose static SQL statements or fragments from source code; bind data via the library's API.
4. Avoid an unplanned decode or evaluation step downstream of validation.

Parameterization and canonicalization solve two different layers: canonicalization ensures layers agree on the same representation; binding ensures values do not become syntax for the SQL parser.

## 16. Named Parameters Do Not Replace Other Security Layers

| Issue | Why Named Parameters Alone Are Not Enough | Complementary Control |
|---|---|---|
| Another tenant's ID | Properly typed ID can still point to unauthorized data | Authorization, backend tenant filtering |
| Dynamic column or table name | Placeholders represent values, not identifiers | Allowlist, query builder API |
| `LIKE` wildcards | Wildcards alter pattern semantics | Escape `%`, `_` when literal matching is needed |
| Wrong data type | Driver may coerce types without understanding business rules | Schema validation, typed binding |
| Overly expensive statements | Valid queries can still be slow | Limit arrays, results, timeouts, pagination |
| Data rendered in HTML | SQL binding does not control HTML parsers | Output encoding, `textContent`, sanitizers where appropriate |
| NoSQL queries | MongoDB uses a different query structure than SQL | Schema validation, construct only server-allowed operators |
| Shell commands | SQL binding does not govern the shell | Fixed executable and argument array, `shell: false` |
| LDAP/XPath | Each grammar has distinct syntax and binding APIs | LDAP filter escaping/builder, XPath variable binding |
| Template injection | Values compiled into template source | Fixed templates, content passed as data variables |
| Prompt injection | RAG/form content may carry unauthorized instructions | Separate data from instructions, enforce tool permissions on backend |

The overarching module principle is that **untrusted data must never be promoted to syntax or authority**. Named parameters are a very effective implementation in SQL; other sinks require context-appropriate protections.

## 17. Common Mistakes with Named Parameters

### Mistake 1: Manually Interpolating Placeholders via `replace`

~~~python
# Wrong: this is not driver parameter binding.
sql = "SELECT id FROM users WHERE username = :username"
sql = sql.replace(":username", request_data["username"])
cursor.execute(sql)
~~~

Beyond injection risk, naive string replacement can mishandle literals, comments, parameter names sharing prefixes, or escape characters. Let the driver/ORM handle binding.

### Mistake 2: Letting the Request Decide Both Parameter Names and SQL Fragments

A mapping from a request with arbitrary keys must never automatically become a `WHERE` structure or column list. For example, accepting `{"column": "role", "operator": "=", "value": "admin"}` is not safe merely because `value` can be bound. Column names and operators must map to a server-authorized set of choices.

### Mistake 3: Thinking One `:name` Makes the Whole Query Safe

~~~python
# Wrong: only :tenant_id is bound, while order_by is still injected.
query = (
    "SELECT id FROM users WHERE tenant_id = :tenant_id "
    "ORDER BY " + request_data["orderBy"]
)
~~~

Trace **every interpolation and every point where a query is constructed**, rather than stopping when you spot a placeholder.

### Mistake 4: Ignoring Library Differences

You cannot mechanically copy SQL with `:name` from SQLAlchemy to Node.js `pg` or plain JDBC expecting another API to understand it automatically. Verify placeholder syntax, parameter object types, `NULL` handling, collections, conversions, and bind names against the documentation of the actual library.

### Mistake 5: Logging Raw Bound Data

Logging SQL text alongside parameters containing emails, addresses, tokens, or personal data can leak sensitive information. Prefer structured logging, parameter type metadata, parameter counts, and controlled correlation IDs. If an observability tool renders interpolated SQL for debugging, that log string alone cannot be used to conclude the application performed unsafe string concatenation.

### Mistake 6: Reusing Unvalidated Objects

`params = request.json` does not guarantee the mapping contains only valid or authorized fields. Validate schemas, construct a fresh mapping, obtain tenant/user IDs from authenticated context, and restrict allowed fields. Avoid mass assignment into entities and queries depending on unexpected keys.

## 18. Testing Named Parameters Properly

You must verify **SQL statement structure**, **bound values**, **query results**, **access scope**, and **behavior when data is stored and later reused**.

| Scenario | Test Value or Method | Expected Result |
|---|---|---|
| Name with apostrophe | `O'Neil` | Query succeeds and matches the exact value |
| String resembling SQL syntax | `x' OR '1'='1` as search value | Treated literally as data, does not change `WHERE` condition |
| Different parameter names | `tenant_id`, `username` | Binds to the right keys; values are not swapped |
| Missing parameter | Omit `username` | Driver/library raises binding error, does not build a query with arbitrary values |
| Same placeholder multiple times | `:term` in two conditions | Both conditions receive the same bound value |
| Invalid sort field | `sortBy` outside allowlist | Rejected instead of placing string into `ORDER BY` |
| `LIKE` wildcards | `%` or `_` | Results match literal/pattern policy |
| ID list | Empty array, oversized, mistyped | Rejected or handled per contract; elements are not manually joined |
| `NULL` | `None`/null value | SQL condition uses `IS NULL` or appropriate mechanism |
| Cross-tenant data | ID exists but belongs to another tenant | Does not return out-of-scope data |
| Second-order | Stored data containing quotes/SQL chars | Subsequent job still binds when querying |
| URL-parsed data | `O%27Neil` | Uses parsed value and binds it, no repeated decoding |
| ORM raw query | Query via ORM raw API | Verify API still binds values and rejects arbitrary SQL fragments |

### Safe Integration Test Example Using sqlite3

The example below uses an **in-memory** database to illustrate the behavior of named binding; it does not connect to live systems:

~~~python
import sqlite3
import unittest


class NamedParameterTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute(
            "CREATE TABLE users (id INTEGER, tenant_id INTEGER, username TEXT)"
        )
        self.conn.executemany(
            "INSERT INTO users (id, tenant_id, username) VALUES (?, ?, ?)",
            [
                (1, 42, "O'Neil"),
                (2, 42, "alice"),
                (3, 99, "alice"),
            ],
        )

    def tearDown(self):
        self.conn.close()

    def search(self, tenant_id, username):
        return self.conn.execute(
            """
            SELECT id FROM users
            WHERE tenant_id = :tenant_id AND username = :username
            """,
            {"tenant_id": tenant_id, "username": username},
        ).fetchall()

    def test_apostrophe_is_data(self):
        self.assertEqual(self.search(42, "O'Neil"), [(1,)])

    def test_sql_looking_input_is_data(self):
        self.assertEqual(self.search(42, "x' OR '1'='1"), [])

    def test_tenant_isolation(self):
        self.assertEqual(self.search(42, "alice"), [(2,)])
        self.assertEqual(self.search(99, "alice"), [(3,)])

    def test_missing_bind_is_error(self):
        with self.assertRaises(sqlite3.ProgrammingError):
            self.conn.execute(
                "SELECT id FROM users WHERE username = :username",
                {},
            )


if __name__ == "__main__":
    unittest.main()
~~~

These tests show that values are handled as data and the tenant condition is preserved in the query. They **do not by themselves prove the entire application has proper authorization**: in a real API, `tenant_id` must come from an authenticated session; client input must never determine the tenant. Run additional integration tests covering the request path, ORM/driver, access permissions, and job flows.

### Meaningful Testing with Dynamic Queries

With multi-filter lists, compare the SQL text produced by the builder against the expected template and inspect the bind mapping. When adding or removing filters, the SQL statement should change only in defined branches, while `O'Neil` or unusual strings must appear **in the mapping**, never interpolated directly in SQL text.

## 19. Code Review Checklist

1. Are all values originating from forms/APIs, files, databases, queues, or partner services passed through the driver's binding API?
2. Does the named parameter syntax in use match the project's **library and version**?
3. Are there any custom functions using `replace`, `format`, or string interpolation of parameters into SQL text?
4. Are any column names, table names, operators, `ORDER BY`, `JOIN`, or SQL fragments accepted directly from the client?
5. Do all dynamic identifiers pass through an allowlist and permission checks?
6. Is the parameter mapping constructed from validated data and authenticated context?
7. Are duplicate field names, missing parameters, `NULL`, `IN` lists, and `LIKE` wildcards explicitly handled?
8. Do ORM raw query paths properly use binding-capable APIs?
9. Do `INSERT`, `UPDATE`, `DELETE` statements and background jobs use parameterization just like `SELECT` statements?
10. Are tenant scope, action permissions, input size, timeouts, and result limits enforced?
11. Do logs and error responses avoid leaking secrets, raw SQL, and full bound values?
12. Do tests cover inputs with quotes, alternate encodings, and data stored first then reused?

## 20. Case Study Exercise

A reservation system lets staff search bookings using three fields:

~~~json
{
  "search": {
    "guestName": "O'Neil",
    "status": "confirmed"
  },
  "sort": {
    "field": "newest",
    "direction": "desc"
  }
}
~~~

The API requires returning only bookings belonging to the authenticated session's `tenantId`. Implement following these steps:

1. **Schema:** `search.guestName` is a string up to 100 characters, `search.status` belongs to an enum, `sort.field` and `sort.direction` belong to published choices.
2. **Query structure:** use named parameters `:tenant_id`, `:guest_name`, and `:status` in value conditions.
3. **ORDER BY:** use static mapping `newest → created_at`, `guest → guest_name`; `asc/desc` direction maps to `ASC/DESC`.
4. **Authorization:** obtain tenant ID from session/backend, not from JSON or hidden inputs.
5. **Execution:** use a driver/ORM supporting named binding; do not substitute values into SQL text manually.
6. **Testing:** names with apostrophes, out-of-list `sort.field`, mistyped `status` field, resources belonging to another tenant, and records stored then queried back by a reporting job.

A fixed-structure query might look like:

~~~sql
SELECT id, guest_name, status
FROM reservations
WHERE tenant_id = :tenant_id
  AND guest_name = :guest_name
  AND status = :status
-- The ORDER BY clause is appended from constants in a server-side allowlist.
~~~

Describe clearly which API the chosen library uses to accept the **parameter mapping**, and what condition determines when a field is no longer bindable data and must go through a syntax allowlist.

## 21. Self-Check Questions

1. How do named parameters differ from positional parameters? Does their ability to prevent SQL injection differ fundamentally?
2. Why is writing `:username` in a SQL string insufficient to prove the application is binding?
3. In Python `sqlite3`, how must data be passed so `:username` actually takes effect?
4. When a named parameter is used twice in the same SQL statement, what must you check about the library and mapping?
5. Why is `ORDER BY :column` not a safe way to select a column name?
6. When can an f-string be used during SQL construction while still keeping the syntax boundary under control?
7. Does binding a pattern for `LIKE` automatically turn `%` and `_` into literals?
8. Can a Python list be passed into `:ids` in every library to represent `IN`? Why or why not?
9. For `NULL`, why might `column = :value` not produce the expected results?
10. Why must a bound `tenant_id` still originate from an authenticated context?
11. Does saving a username using named parameters prevent SQL injection in a job that reads it back later?
12. Which types of injection lie outside the protection scope of SQL named parameters?

## Conclusion

**Named parameters** are a readable and maintainable way to write **parameterized SQL**, where named placeholders are bound to values via a driver/ORM/query library. Using the proper binding API ensures data from forms, APIs, databases, or jobs is not interpreted as syntax by the SQL parser. However, table names, column names, operators, and dynamic SQL segments must be selected by trusted source code; `LIKE`, `IN`, `NULL`, data types, and access permissions also require dedicated rules. Verify your actual library, use schema validation, bind every value from untrusted sources, and test both storage and subsequent retrieval/reuse.
