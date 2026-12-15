# Dynamic WHERE: Building Dynamic SQL Conditions Without Creating SQL Injection

## 1. What Is Dynamic `WHERE`?

**Dynamic `WHERE`** is the technique of constructing the `WHERE` filtering clause of a SQL statement based on criteria a user or business flow actually requests. For example, an order search API might allow filtering by status, price range, creation date, customer email, and a list of order IDs. If the user omits an optional criterion, the application may omit the corresponding condition.

An illustrative search request:

~~~json
{
  "status": "paid",
  "min_total_minor": 100000,
  "created_from": "2026-11-01",
  "q": "Nguyễn"
}
~~~

The application may need an equivalent query:

~~~sql
SELECT id, status, total_minor, created_on
FROM orders
WHERE tenant_id = ?
  AND is_deleted = 0
  AND status = ?
  AND total_minor >= ?
  AND created_on >= ?
  AND (
      customer_name LIKE ? ESCAPE '\'
      OR customer_email LIKE ? ESCAPE '\'
  )
ORDER BY created_on DESC, id DESC
LIMIT ?;
~~~

In this example, **SQL structure is decided by the server**, while user-supplied values pass through **parameter binding**. Every optional filter condition is chosen from programmed branches, never accepting an arbitrary SQL string from the client.

Conversely, if the backend allows clients to send a `where_clause` or builds `WHERE` fields using f-strings, untrusted values gain a chance to become SQL syntax. This is a common source of **SQL injection**, particularly in search screens, custom reports, data-table filters, and export services.

The **Dynamic WHERE** lesson belongs to the **Dynamic SQL Structure** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module investigates injection when untrusted data is interpreted as commands/queries/syntax; the principles here also relate to NoSQL, OS command, LDAP/XPath, template, XSS, and prompt injection, with the primary focus on **safe dynamic SQL conditions**.

After this lesson, you will be able to:

1. Distinguish **dynamic condition structure** from **dynamic parameter values**.
2. Build optional filters with schemas, allowlists, and parameter binding.
3. Properly handle `AND`/`OR`, `IN`, `LIKE`, `NULL`, numeric/date ranges, and condition grouping.
4. Ensure **tenant/authorization** constraints cannot be weakened by optional filters.
5. Choose appropriate query builders/ORMs and test security invariants of queries.

## 2. Core Issue: Two Different Kinds of "Dynamic"

In a dynamic SQL statement, at least two aspects can vary:

- **Condition structure:** whether to add `status = ?`, choosing `>=` vs `<=`, joining with `AND` vs `OR`, the number of placeholders in `IN`, and which column names are used.
- **Condition values:** `"paid"`, `100000`, `"2026-11-01"`, an email, or a user ID.

Driver placeholders are generally intended for **literal values**, not for arbitrarily representing keywords, column names, operators, or entire `WHERE` fragments. Therefore:

> **Allow clients to select only within a set of server-defined SQL structures; all data used inside those structures must be bound as values.**

~~~mermaid
flowchart TD
    A["HTTP / webhook / report filters"] --> B["Parse + strict schema validation"]
    B --> C["Choose predicate branches<br/>server-controlled"]
    B --> D["Validated values<br/>bound parameters"]
    E["Mandatory scope:<br/>tenant, ACL, deleted flag"] --> F["Query builder"]
    C --> F
    D --> F
    F --> G["SQL text with placeholders<br/>+ ordered params"]
    G --> H["Driver / database"]
    H --> I["Records within allowed scope"]
~~~

Comparison table:

| Component | Can it come directly from input? | Safe Handling |
| --- | --- | --- |
| `status` = `"paid"` | Value `"paid"` can come from client | Validate enum, bind value |
| Condition `status = ?` | Do not accept verbatim from client | Emit server-defined literal/AST |
| Column `created_on` | Never use raw string from client | Choose from allowlist mapping |
| Operators `>=`, `<=` | Never accept arbitrary input from client | Select one of the supported branches |
| Date or amount values | Can come from client | Validate type, domain, and bind |
| Authenticated session's `tenant_id` | Never derive permission from client-declared value | Read from authenticated server context |
| `AND`/`OR` and parentheses | Never concatenate freely from query parameters | Assemble fixed AST/predicates, wrap groups |
| `ORDER BY` and `LIMIT` | Server-managed structure | Allowlist column/direction, valid limit and bind if driver supports it |

A safe SQL filter does not rely on users **not knowing** SQL syntax. It holds even when users enter characters that look like SQL, because those values cannot steer query structure.

## 3. Anti-Pattern: Concatenating Conditions Straight From Requests

### 3.1. String Concatenation via f-strings

~~~python
# Unsafe: example solely to recognize the flaw.
def search_orders_bad(conn, raw_filters):
    sql = "SELECT id FROM orders WHERE 1 = 1"
    if "status" in raw_filters:
        sql += f" AND status = '{raw_filters['status']}'"
    if "min_total" in raw_filters:
        sql += f" AND total_minor >= {raw_filters['min_total']}"
    return conn.execute(sql).fetchall()
~~~

`raw_filters` comes from a JSON request. Concatenating strings turns submitted content into part of the SQL statement; it can trigger syntax errors or alter conditions. Even if `status` looks like a benign string, the root flaw remains. `WHERE 1 = 1` is **not a security control** either; it is just a convenience trick for appending conditions.

Adding denylists that block `'`, `--`, or `OR` does not solve the issue. They can reject legitimate data while failing to enforce data/syntax boundaries across every SQL dialect.

### 3.2. Accepting a Raw `WHERE` Clause From the Client

~~~json
{
  "where": "status = 'paid' AND total_minor >= 100000"
}
~~~

If the backend executes:

~~~python
# Unsafe: sender decides the SQL expression.
query = "SELECT * FROM orders WHERE " + request_data["where"]
~~~

then the application has handed the client control to author part of the SQL. Parameter binding elsewhere does not help if this raw expression is concatenated directly into the command. A product-designed query DSL can be safe **if parsed into a restricted structure and compiled under strict control**, but must never be treated as raw SQL.

### 3.3. Mixing Mandatory Scope With Optional Conditions

Another flaw leaks data without needing injection syntax:

~~~sql
-- Wrong scope semantics when OR is not grouped properly.
SELECT id FROM orders
WHERE tenant_id = ? AND status = ?
   OR customer_email = ?;
~~~

In SQL, `AND` usually has higher precedence than `OR`. The query above equals:

~~~sql
WHERE (tenant_id = ? AND status = ?)
   OR customer_email = ?;
~~~

The `customer_email = ?` branch is not constrained by `tenant_id`. If the query returns rows from another tenant, that is a **logic/authorization condition flaw**, even though every value is parameterized.

Correct grouping when business logic requires filtering within the same tenant:

~~~sql
WHERE tenant_id = ?
  AND (status = ? OR customer_email = ?);
~~~

This is why query builders should manage an **expression tree (AST)** or explicit parentheses rather than concatenating an arbitrary list of strings.

## 4. Workflow for Building Safe Dynamic `WHERE`

A design can be broken into six steps:

1. **Lock down the API filter contract.** List allowed fields: `status`, `min_total_minor`, `created_from`, `q`, `ids`, etc. Specify types, domains, counts, and missing/null/empty behavior.
2. **Parse and validate strictly.** Unexpected fields are rejected or intentionally ignored. Never use raw objects as SQL fragments; never silently coerce objects into strings.
3. **Establish mandatory protective predicates first.** Tenant, visibility, soft-delete, and authorization rules must be enforced independently of optional filters.
4. **Add predicates from fixed branches.** Pick server-defined SQL literals or AST nodes; never accept raw SQL operators, identifiers, or expressions.
5. **Bind all literal values.** Every placeholder gets exactly one parameter of the proper type; bound long `IN` lists, `LIKE` wildcards, date/price ranges, and cardinality.
6. **Test and monitor.** Inspect query shapes, parameter counts, tenant scope, DB results, and resource usage, not just HTTP status codes.

The separation can be illustrated as:

~~~text
Request: {"status":"paid", "min_total_minor":100000}

Server chooses predicates:
    tenant_id = ?
    is_deleted = 0
    status = ?
    total_minor >= ?

Server builds params:
    [trusted_tenant_id, "paid", 100000]

Driver receives SQL and params separately.
~~~

The `is_deleted = 0` condition is a server-decided literal; not every constant must be bound if it is completely server-controlled. For input-derived values, parameter binding is the default choice.

## 5. Python/`sqlite3` Example: Controlled Optional Filters

Assume an `orders` table in the application has these columns:

| Column | Role |
| --- | --- |
| `id` | Internal integer key |
| `tenant_id` | Owning organization scope |
| `is_deleted` | Soft-delete flag (0/1) |
| `status` | Enum `pending` / `paid` / `cancelled` |
| `total_minor` | Monetary value in minor units |
| `created_on` | Standard `YYYY-MM-DD` date string in this example |
| `customer_name`, `customer_email` | Searchable text |

The business requirement allows optional filtering on the fields above while **never letting clients disable tenant/soft-delete conditions**. This snippet illustrates SQLite SQL with `created_on` normalized as an ISO date; in production storing timestamps/timezones, explicit UTC boundaries must be defined.

### 5.1. Defining Small Validators and Wildcard Escaping

~~~python
from datetime import date

ALLOWED_STATUSES = {"pending", "paid", "cancelled"}
ALLOWED_FILTER_FIELDS = {
    "status",
    "min_total_minor",
    "max_total_minor",
    "created_from",
    "created_before",
    "q",
    "ids",
    "limit",
}

def require_date(value, field):
    if type(value) is not str or len(value) != 10:
        raise ValueError(f"Invalid {field}")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"Invalid {field}") from exc
    if parsed.isoformat() != value:
        raise ValueError(f"Expected YYYY-MM-DD in {field}")
    return value

def require_minor_amount(value, field):
    if type(value) is not int or not 0 <= value <= 1_000_000_000_000:
        raise ValueError(f"Invalid {field}")
    return value

def escape_sqlite_like_literal(value: str) -> str:
    # Escaping for LIKE pattern semantics, NOT a replacement for SQL parameterization.
    return (
        value.replace("\\", "\\\\")
             .replace("%", "\\%")
             .replace("_", "\\_")
    )
~~~

Distinction to keep clear: `escape_sqlite_like_literal` serves only **literal string** matching inside `LIKE`, not a general "anti-SQL-injection escape function". If user-supplied wildcards are desired, a different contract and appropriate resource limits are needed.

### 5.2. Building SQL Structure and Separate Params

~~~python
def build_orders_query(filters, trusted_tenant_id):
    if type(filters) is not dict:
        raise ValueError("Expected filter object")
    if set(filters) - ALLOWED_FILTER_FIELDS:
        raise ValueError("Unsupported filter field")
    if type(trusted_tenant_id) is not int or trusted_tenant_id <= 0:
        raise ValueError("Invalid tenant context")

    clauses = [
        "tenant_id = ?",  # Mandatory; not part of filters.
        "is_deleted = 0",
    ]
    params = [trusted_tenant_id]

    if "status" in filters:
        status = filters["status"]
        if type(status) is not str or status not in ALLOWED_STATUSES:
            raise ValueError("Invalid status")
        clauses.append("status = ?")
        params.append(status)

    minimum = None
    maximum = None

    if "min_total_minor" in filters:
        minimum = require_minor_amount(
            filters["min_total_minor"], "min_total_minor"
        )
        clauses.append("total_minor >= ?")
        params.append(minimum)

    if "max_total_minor" in filters:
        maximum = require_minor_amount(
            filters["max_total_minor"], "max_total_minor"
        )
        clauses.append("total_minor <= ?")
        params.append(maximum)

    if minimum is not None and maximum is not None and minimum > maximum:
        raise ValueError("Invalid total range")

    start = None
    end = None

    if "created_from" in filters:
        start = require_date(filters["created_from"], "created_from")
        clauses.append("created_on >= ?")
        params.append(start)

    if "created_before" in filters:
        end = require_date(filters["created_before"], "created_before")
        clauses.append("created_on < ?")  # Exclusive upper bound.
        params.append(end)

    if start is not None and end is not None and start >= end:
        raise ValueError("Invalid date range")

    if "q" in filters:
        query_text = filters["q"]
        if type(query_text) is not str or not 1 <= len(query_text) <= 100:
            raise ValueError("Invalid search text")
        pattern = "%" + escape_sqlite_like_literal(query_text) + "%"

        # OR pair is grouped, cannot weaken tenant scope.
        clauses.append(
            r"(customer_name LIKE ? ESCAPE '\' "
            r"OR customer_email LIKE ? ESCAPE '\')"
        )
        params.extend((pattern, pattern))

    if "ids" in filters:
        ids = filters["ids"]
        if type(ids) is not list or len(ids) > 100:
            raise ValueError("Invalid ID list")
        if any(type(i) is not int or i <= 0 for i in ids):
            raise ValueError("Invalid ID")
        if not ids:
            clauses.append("1 = 0")  # [] must return empty, not drop the filter.
        else:
            marks = ", ".join("?" for _ in ids)
            clauses.append(f"id IN ({marks})")
            params.extend(ids)

    limit = filters.get("limit", 50)
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid limit")

    sql = (
        "SELECT id, status, total_minor, created_on "
        "FROM orders WHERE "
        + " AND ".join(clauses)
        + " ORDER BY created_on DESC, id DESC LIMIT ?"
    )
    params.append(limit)
    return sql, tuple(params)
~~~

### 5.3. Calling the Database via Parameter Binding

~~~python
def search_orders(connection, user_filters, authenticated_tenant_id):
    sql, params = build_orders_query(
        user_filters, authenticated_tenant_id
    )
    return connection.execute(sql, params).fetchall()

results = search_orders(
    connection,
    {
        "status": "paid",
        "min_total_minor": 100000,
        "q": "Nguyễn",
        "ids": [12, 23, 34],
        "limit": 20,
    },
    authenticated_tenant_id,
)
~~~

**Why is this approach safer?**

- Allowed fields are explicit; clients cannot supply `where` or `tenant_id` to replace protective conditions.
- `clauses` holds only server-defined fixed syntax fragments, except for **the count of placeholders** generated from a bounded list length; the IDs themselves remain bound.
- Every added `?` appends one value to `params` in exact order.
- `q` is bound; the two `OR` branches are parenthesized so they never bypass `tenant_id = ?`.
- Distinguishes omitted fields from invalid values: `status: null` is rejected rather than silently dropping the condition.
- An empty list `ids: []` means "match no IDs", rather than accidentally turning into "do not filter by ID".
- Amounts, dates, and limits have bounded types/ranges; a syntactically valid query cannot become an unbounded scan.

**Limitations of the example:** it does not implement authentication, database schemas, indexes, transactions, or complex authorization. `tenant_id` is used only from a verified context; where different users have different permissions within the same tenant, appropriate ACL conditions must also be added. With timestamps instead of `created_on`, date filters must be converted into normalized UTC time bounds and bound according to driver types, never forcing `YYYY-MM-DD` text comparisons onto arbitrary timestamps. The length of `q` here counts Python code points, not bytes; if resource protection is needed, enforce byte/resource limits at ingress too.

## 6. Rule: "Mandatory Scope First, Optional Filters Second"

In multi-tenant or multi-privilege systems, client-selected filters must never relax security predicates.

For example, a resource may require:

~~~sql
WHERE tenant_id = ?
  AND is_deleted = 0
  AND (
      owner_user_id = ?
      OR visibility = 'team'
  )
  AND status = ?;
~~~

Here:

- `tenant_id` comes from the authenticated context.
- `is_deleted = 0` is a system condition.
- The group `owner_user_id = ? OR visibility = 'team'` represents an application-defined authorization policy.
- `status = ?` is the user's optional filter, **not replacing** access conditions.

Dynamic filters must be **intersected** (*AND*) with mandatory scope predicates, unless business requirements explicitly define another policy. Never let clients choose `OR` at the outer level of the entire query tree.

### 6.1. Operator Precedence

In standard SQL:

~~~sql
A AND B OR C
~~~

is evaluated as:

~~~sql
(A AND B) OR C
~~~

rather than:

~~~sql
A AND (B OR C)
~~~

Therefore, string concatenation like `"... WHERE tenant_id = ? AND " + user_filter` is especially error-prone when `user_filter` contains `OR`. **It is best to build explicit grouping** via a query builder/AST; if still emitting SQL text, own all parentheses and operators in server code.

### 6.2. Row-Level Security Policies

Some databases support **Row-Level Security (RLS)**. When properly configured, RLS provides an additional defense layer for tenant scope. However, do not conclude that RLS automatically stops all SQL injection:

- RLS depends on roles, policies, and how the application connects to the database.
- Privileged roles or specific configurations may behave differently.
- SQL injection can still modify authorized data, exfiltrate information via other queries, or exhaust resources.

Thus, **parameter binding and server-controlled query structure** remain mandatory even with RLS. Tests must run under the exact role/connection mode used by the application in production.

## 7. `IN`, Empty Lists, and List Length

List filters typically suffer two classes of bugs:

1. Joining IDs directly into an `IN (...)` string.
2. Dropping the predicate when the list is empty, inadvertently widening scope.

### 7.1. Never Concatenate Raw Values

~~~python
# Unsafe if raw_ids contains client-controlled text.
sql = "SELECT * FROM orders WHERE id IN (" + ",".join(raw_ids) + ")"
~~~

The safe approach is generating a bounded number of placeholders and binding each item, or using array parameters/TVPs if the database and driver support those types cleanly. The example in section 5 generates `?, ?, ...` from the ID count and binds each value separately.

### 7.2. Defining Empty-List Semantics

| Input | Reasonable Policy | Notes |
| --- | --- | --- |
| Missing `ids` key | Do not add ID filter | Mandatory scope predicates still apply |
| `ids: []` | Return 0 rows or add `1 = 0` | Never silently drop the condition |
| `ids: [12, 23]` | `id IN (?, ?)` with two bound numbers | Validate types and cap length |
| `ids: null` | Reject if schema expects an array | Never guess null means "all" |
| `ids` with tens of thousands of items | Reject, batch, or use a dedicated API | Check DB limits and query cost |

PostgreSQL supports forms of array binding with `ANY`; SQL Server offers table-valued parameters in supported contexts. Those mechanisms have distinct semantics, especially regarding empty arrays, `NULL`, element types, and query plans. **Read actual driver/dialect documentation** before switching strategies.

## 8. `LIKE`, `ILIKE`, and Wildcards: Do Not Confuse With SQL Injection

A search field `q` commonly implements "contains string":

~~~sql
WHERE customer_name LIKE ?;
~~~

Parameter binding stops data from altering SQL structure; however, `%` and `_` remain **wildcards inside the LIKE pattern**. If the API intentionally supports pattern matching, that is a valid feature. If the API expects **literal text** matching, user-entered wildcards must be escaped according to the dialect.

In the SQLite example:

~~~python
def escape_sqlite_like_literal(value):
    return (
        value.replace("\\", "\\\\")
             .replace("%", "\\%")
             .replace("_", "\\_")
    )

pattern = "%" + escape_sqlite_like_literal(user_text) + "%"
sql = r"SELECT id FROM orders WHERE customer_name LIKE ? ESCAPE '\'"
rows = connection.execute(sql, (pattern,)).fetchall()
~~~

**Two separate concerns:**

- **SQL injection:** when input affects SQL grammar; parameter binding handles this layer.
- **Pattern semantics / performance:** input alters the matched result set or makes queries overly broad via wildcards; escaping, validation, indexes, and resource limits handle this layer.

In PostgreSQL, `ILIKE` provides case-insensitive matching per system rules; SQLite has different collations and Unicode behavior. Do not copy one escape helper assuming all DB dialects match. For complex search, consider full-text search or a dedicated search service with its own query contract.

## 9. `NULL`, Missing Fields, Empty Strings, and Defaults

A Dynamic `WHERE` design must distinguish clearly:

- **Omitted field:** omit the optional filter.
- **Field with `null`:** intent to filter `IS NULL`, or invalid input? Must have an explicit contract.
- **Field with empty string `""`:** a literal value to search for, or an empty filter to reject?
- **Field with `false` or `0`:** must not be confused with "missing input" via truthiness checks.
- **Field with empty list:** not necessarily equivalent to missing, as in section 7.

For instance, if an API needs an "unassigned" filter option:

~~~json
{"assignee": {"mode": "unassigned"}}
~~~

the server can choose the fixed SQL clause:

~~~sql
WHERE tenant_id = ? AND assignee_user_id IS NULL
~~~

If the user picks a specific assignee, the server chooses the other branch:

~~~sql
WHERE tenant_id = ? AND assignee_user_id = ?
~~~

**Binding `NULL` into `= ?` does not turn the operator into `IS NULL`.** In SQL three-valued logic, ordinary comparisons with `NULL` evaluate to unknown. APIs should express intent explicitly via enums/union schemas rather than accepting raw SQL operators from clients.

For example, `if filters.get("is_active"):` can skip a client-sent `false` value. Use `if "is_active" in filters` and verify exact boolean type to avoid unintentionally widening filters.

## 10. Numeric/Date Ranges and Inconsistent Conditions

A filter might include `min_price`, `max_price`, `created_from`, and `created_before`. Preventing SQL injection does not guarantee the data makes sense:

- Both monetary amounts must match type/units, respect bounds, and satisfy `min <= max`.
- Decimal/currency types must be exact; avoid binary floats when monetary values need exact comparisons.
- Dates must define **inclusive/exclusive** bounds. `created_before` is an exclusive upper bound in the example.
- When using timestamps, convert user-supplied dates into **time boundaries** in the defined timezone, then convert to a consistent representation. Never concatenate dates into raw SQL expressions.
- For optional ranges, decide whether one bound is permitted or both are required.
- A query with no optional filters still needs row limits, authorization, and performance controls.

Example of safely assembling operators:

~~~python
if "min_total_minor" in filters:
    amount = require_minor_amount(filters["min_total_minor"], "min_total_minor")
    clauses.append("total_minor >= ?")  # Operator chosen by the server.
    params.append(amount)

if "max_total_minor" in filters:
    amount = require_minor_amount(filters["max_total_minor"], "max_total_minor")
    clauses.append("total_minor <= ?")
    params.append(amount)
~~~

Do not accept `{"operator": ">", "sql": "..." }` and concatenate fields into the query. If a feature needs multiple operators, define an **enum** such as `gte`, `lte`, `eq` and map each option to fixed SQL structure.

## 11. Complex `OR` Filters: Bounded Expressions and Preferring ASTs

Some search screens want to support:

~~~text
(status = paid OR status = pending)
AND (total_minor >= 100000)
AND tenant_id = authenticatedTenantId
~~~

Two safe design patterns are common.

### 11.1. Purpose-Built API, No SQL Syntax Accepted

For example, the client sends only:

~~~json
{
  "statuses": ["paid", "pending"],
  "min_total_minor": 100000
}
~~~

The backend validates the status enum and list length, then picks:

~~~sql
WHERE tenant_id = ?
  AND status IN (?, ?)
  AND total_minor >= ?
~~~

This is simpler for users, the backend, and the test suite than letting clients send an arbitrary boolean expression tree.

### 11.2. Filter DSL With a Bounded AST

For analytics products needing "advanced search", you can provide a small **JSON DSL** such as:

~~~json
{
  "all": [
    {"field": "status", "op": "eq", "value": "paid"},
    {"field": "total_minor", "op": "gte", "value": 100000}
  ]
}
~~~

However, you **must not** translate `field`, `op`, `value` into SQL via direct concatenation. You must:

1. Define a **grammar** for nodes, e.g., `all`, `any`, and predicate leaves, with a maximum depth.
2. **Allowlist fields** to concrete column objects the role is allowed to query.
3. **Allowlist operators per field type**: amounts get `eq/gte/lte`; statuses get `eq/in`; text gets `contains`.
4. Validate `value` type and length against the selected field's schema.
5. **Bound node count and depth** to avoid oversized filter trees, heavy regex queries, or excessive `OR`s.
6. Compile into **fixed query AST/SQL fragments** with values passed separately via driver parameterization.
7. Apply tenant/authorization conditions **at the outer level**, independent of the DSL.
8. Forbid DSL nodes from carrying `rawSql`, arbitrary identifiers, stored procedure names, or disallowed SQL functions.

If the requirement only needs a few filters, **do not design a general-purpose DSL**. Purpose-built APIs are smaller, easier to review, and expose less attack surface.

## 12. Query Builders and ORMs: Use Structure Instead of Manual String Concatenation

Query builders/ORMs can represent SQL statements as operation trees, keeping column objects separate from bound values. For example, SQLAlchemy Core offers APIs that build predicates instead of concatenating raw text:

~~~python
from sqlalchemy import and_, or_, select

def build_orders_statement(orders, tenant_id, status=None, q=None):
    conditions = [
        orders.c.tenant_id == tenant_id,
        orders.c.is_deleted == 0,
    ]

    if status is not None:
        if status not in {"pending", "paid", "cancelled"}:
            raise ValueError("Invalid status")
        conditions.append(orders.c.status == status)

    if q is not None:
        if type(q) is not str or not 1 <= len(q) <= 100:
            raise ValueError("Invalid q")
        # Example using dialect/driver-specific escaping.
        conditions.append(
            or_(
                orders.c.customer_name.contains(q, autoescape=True),
                orders.c.customer_email.contains(q, autoescape=True),
            )
        )

    return (
        select(
            orders.c.id, orders.c.status, orders.c.total_minor
        )
        .where(and_(*conditions))
        .order_by(orders.c.id.desc())
        .limit(50)
    )
~~~

This example depends on the **specific SQLAlchemy API and version**: read the docs on parameter binding, `contains(autoescape=True)`, and SQL generation for the target dialect. The column objects `orders.c...` originate from the server schema, never directly from clients. If adding dynamic sorting, map valid field names to column objects; never pass raw input into `text()`.

**ORMs do not automatically guarantee all code is safe.** Many ORMs expose `raw`, `text`, `literal`, or custom filter-string APIs; when input enters those paths, SQL injection can still occur. Review the exact methods, drivers, and generated SQL.

### 12.1. Query Builder Operators Also Have Semantics

An object using `or_(A, B)` properly expresses grouping through the library API. Yet if a developer mistakenly joins the tenant condition with `or_` instead of `and_`, the query can still leak data. The tool helps generate consistent syntax; it cannot infer the application's **authorization policy**.

### 12.2. Dynamic Identifiers Must Be Allowlisted

Example for selecting a sort field:

~~~python
SORT_FIELDS = {
    "created": orders.c.created_on,
    "total": orders.c.total_minor,
    "id": orders.c.id,
}

column = SORT_FIELDS.get(request_sort)
if column is None:
    raise ValueError("Unsupported sort field")

statement = statement.order_by(column.desc())
~~~

Never use `text(request_sort)` or interpolate column names from JSON. **A value placeholder does not represent a column name**, even when that field sits near `WHERE` or `ORDER BY`.

## 13. Pagination, Limits, and Performance of Dynamic `WHERE`

A query that is not SQL-injectable can still cause **denial of service** if filters permit scanning the entire table, many `OR`s, `LIKE '%...%'`, or overly long lists.

Appropriate controls:

- **Row limits:** reasonable default limit, maximum cap, and stable sorting.
- **Complexity bounds:** filter count, `IN` item count, `q` length, `OR` branch count, and DSL depth.
- **Index design:** indexes led by `tenant_id` combined with common filter fields when suited to the workload.
- **Query plan inspection:** in test environments, inspect query plans for important filter combinations.
- **Timeouts and rate limits:** apply at query/worker/ingress layers as needed.
- **Safe pagination:** `LIMIT/OFFSET` are bindable values in many drivers, yet large offsets can be costly; keyset pagination may be more suitable.

Example keyset predicate for `created_on DESC, id DESC`:

~~~sql
WHERE tenant_id = ?
  AND is_deleted = 0
  AND (
      created_on < ?
      OR (created_on = ? AND id < ?)
  )
ORDER BY created_on DESC, id DESC
LIMIT ?;
~~~

All cursor values are still validated and bound. Parentheses in the predicate must stay grouped **inside the tenant scope**. If the application uses client-modifiable cursors, define allowed fields, bind them to the active filter/tenant, and sign cursors when pagination-state tampering must be prevented. Keyset solutions must also account for concurrent updates to sort keys.

## 14. Dynamic `WHERE` and Other Systems

While the focus is SQL, the idea **"data must never become syntax"** appears across many sinks:

| Sink | Similar Mistake | Appropriate Defense |
| --- | --- | --- |
| **NoSQL** | Accepting filter/operator objects directly from JSON | Server-built filters, strict schema, operator allowlist |
| **LDAP** | Concatenating usernames into LDAP filter strings | Escape for LDAP filter context or use binding APIs |
| **XPath** | Concatenating XML text into XPath expressions | Variable binding/AST per engine |
| **OS command** | Concatenating options/filters into a shell string | Argument arrays, option allowlists, no shell |
| **Template** | Passing input as template source or expression | Fixed templates, input as data variables, proper autoescaping |
| **HTML/XSS** | Inserting query data into `innerHTML` | `textContent` or context-appropriate output encoding/sanitization |
| **LLM/agent** | Letting RAG data choose tools or raw queries | Tool authorization, argument schemas, server-built SQL and permission checks |

Especially with *"AI-generated SQL"* features, model output is **untrusted data**. Never run model-generated SQL under broad privileges. If a product needs natural-language querying, use a restricted DSL/AST of fields and operators, validate against a schema, enforce tenant/ACL rules, bind values, cap query cost, and allow only server-defined actions. Prompt instructions do not replace those technical controls.

## 15. Testing Dynamic `WHERE` by Security Invariants

Testing a builder function must verify not only that SQL "runs", but also that **structure and authorization** remain intact as filters vary.

### 15.1. Query Builder Unit Tests

~~~python
def test_order_filter_shape():
    sql, params = build_orders_query(
        {"status": "paid", "ids": [7, 8], "limit": 25},
        trusted_tenant_id=3,
    )
    assert "tenant_id = ?" in sql
    assert "is_deleted = 0" in sql
    assert "status = ?" in sql
    assert "id IN (?, ?)" in sql
    assert "LIMIT ?" in sql
    assert params == (3, "paid", 7, 8, 25)

def test_empty_id_list_matches_nothing():
    sql, params = build_orders_query({"ids": []}, 3)
    assert "1 = 0" in sql
    assert params == (3, 50)

def test_unexpected_sql_fragment_field_rejected():
    try:
        build_orders_query({"where": "1 = 1"}, 3)
    except ValueError:
        pass
    else:
        raise AssertionError("Raw WHERE must be rejected")
~~~

These tests check whether **the builder function** preserves fixed structure and parameter ordering. They do not yet prove every query in production is safe; add integration tests with the real schema, driver, and role.

### 15.2. Testing Edge Cases Prone to Logic Bugs

| Case | Input | Expected Invariant |
| --- | --- | --- |
| No optional filters | `{}` | Tenant and soft-delete always present; bounded results |
| Filter with `false`/`0` | `{"min_total_minor": 0}` | Not skipped due to truthiness checks |
| Out-of-contract null filter | `{"status": null}` | Rejected; predicate not silently dropped |
| Empty list | `{"ids": []}` | Does not return all orders |
| ID list | `{"ids": [7, 8]}` | Two placeholders and two bound values |
| Oversized list | Over 100 IDs | Rejected before DB |
| Search text | Contains quotes, `%`, `_`, Unicode | Does not change SQL structure; wildcards match contract |
| Inverted range | `min_total_minor > max_total_minor` | Rejected |
| Invalid date | Non-canonical date string | Rejected |
| `OR` predicate | Search across two fields | `OR` parentheses stay within tenant scope |
| Other tenant | Same status/order ID in another tenant | Returns no unauthorized records |
| Dynamic column | Column name outside allowlist | Never inserts raw identifier into SQL |
| Sort/pagination | Oversized limit, unstable sort | Rejected or enforces bounds/ordering |
| Second-order input | Text read from database and filtered in another query | Still bound at the new SQL sink |
| Concurrent update | Record changes status during search/update | Does not bypass status checks; proper transactions |

**Positive tests** matter too: names like `O'Brien`, accented Vietnamese text, punctuation, and valid text must be searched and stored accurately without being broken by denylists. For `LIKE`, explicitly test the difference between literal `%` and wildcard `%`.

### 15.3. Integration Tests for Tenant Isolation

Use a test database containing two tenants with identical data. Construct a case where optional filters use `OR`, then verify tenant A's query **never returns** tenant B's records. Also verify permissions of a user who cannot see all orders within tenant A if owner/visibility rules apply.

From HTTP response down to the query builder and DB role, inspect **the actual data read/written**, not just HTTP 200 codes. Any raw SQL queries, export reports, and background jobs sharing the same filters must also be tested.

## 16. Common Misconceptions

**"Having `WHERE 1 = 1` is a safe way to build filters."** No. It merely makes appending `AND` easier; if data is still concatenated into the SQL string, injection remains.

**"Prepared statements are enough for all dynamic SQL."** Binding protects literal values. Client-controlled identifiers, operators, `JOIN`s, `ORDER BY`, grouping, and expressions still require server-controlled structure.

**"Just blocking `'` and `--` when assembling `WHERE` is enough."** Denylists cannot guarantee safe SQL syntax; use binding and allowlists while preserving valid data.

**"Having a tenant filter in SQL guarantees safety."** If placed inside the wrong `AND/OR` group, overridden by clients, or fed from a self-declared tenant ID, scope can be bypassed. Verify with integration tests and auth context.

**"`IN []` can simply skip the condition for convenience."** That can turn a request matching zero IDs into a request returning all IDs. The API contract must distinguish "no filter" from "empty list".

**"Binding a pattern string into `LIKE` prevents everything."** Binding protects SQL grammar, yet wildcards change semantics and can increase search load; handle according to the pattern/literal contract.

**"ORMs/query builders automatically understand authorization policies."** They help represent query ASTs, yet do not know which tenant/resource an actor may view. Authorization and mandatory predicates must be enforced by the application.

**"AI output is already JSON, so it can be compiled straight into SQL."** Model-generated JSON is still untrusted input; validate fields/operators and compile only through a bounded grammar with bound values.

## 17. Code Review Checklist

1. **Source:** do filters arrive from HTTP, webhooks, files, queues, or AI output? Do any paths still pass raw SQL fragments?
2. **Schema:** which fields are allowed; are types/ranges/cardinality/unknown keys/null/empty semantics explicitly defined?
3. **Structure:** are all predicates, operators, identifiers, `AND/OR`, and parentheses controlled by the server/AST?
4. **Binding:** do all literal values use driver-appropriate placeholders in the exact order and type?
5. **Tenant/ACL:** do mandatory predicates sit outside optional filters and rely on authenticated context?
6. **`OR` groups:** are `OR` branches properly wrapped in parentheses or AST nodes?
7. **`IN`:** are empty lists, max item counts, types, and array bindings handled correctly?
8. **`LIKE`:** are wildcards an intended feature; if not, are they escaped per dialect?
9. **`NULL`/ranges/time:** are omitted/null/empty, upper/lower bounds, timezones, and unit consistency distinguished?
10. **Sort/limit:** do identifiers have allowlist mappings, hard-capped limits, and stable pagination ordering?
11. **Performance:** are condition counts, timeouts, indexes, query-cost logging, and rate limits in place?
12. **Testing:** are there both unit shape tests and integration tests covering multi-tenant data, special operators, concurrency, and background paths?

## 18. Hands-On Exercises

### Exercise 1 — Identify Injection in Filters

Code:

~~~python
sql = "SELECT id FROM orders WHERE tenant_id = ?"
params = [tenant_id]
if "status" in filters:
    sql += " AND status = '" + filters["status"] + "'"
cursor.execute(sql, params)
~~~

*Task:* explain why binding `tenant_id` does not make the whole query safe. Rewrite the status branch using `AND status = ?` and append status to `params` after enum validation.

### Exercise 2 — Fix `AND/OR` Precedence Bug

~~~sql
SELECT id FROM orders
WHERE tenant_id = ? AND status = ?
   OR customer_name LIKE ?;
~~~

*Task:* write the correct condition so all results belong to the tenant. Explain why parentheses are necessary even when every value is bound.

### Exercise 3 — Distinguish Null and Empty

An API receives `ids` in three forms: missing key, `[]`, and `null`. Describe a policy for each form that never accidentally widens the result set. Write a unit test for each case.

### Exercise 4 — Advanced Search DSL

Clients are permitted to filter `status` with `eq/in` and `total_minor` with `gte/lte`. Design a small JSON schema with a maximum node count and a mapping from field/operator to column objects. Disallow passing any SQL fragment or identifier from the client.

### Exercise 5 — AI-Assisted Search

An AI agent proposes a list of JSON filters to search orders. Identify which part is **untrusted** (AI output), which part is validated by the server (schema/ACL/operator/limit), and which part must be bound when executing SQL. Explain why AI should not execute raw SQL directly.

## 19. Summary

**Safe dynamic `WHERE` is not about concatenating SQL more cleverly; it is about strictly separating server-controlled structure from values originating from untrusted sources.** Applications may add or omit predicates from a permitted set, while every value must be validated against its contract and passed via parameter binding.

Cases like `AND/OR`, `IN`, `LIKE`, `NULL`, numeric/date ranges, and sort/pagination require explicit semantics. In particular, **tenant scope, access permissions, and mandatory states must never depend on optional filters**. Query builders or ORMs can assist with AST structure, yet they do not replace authorization and remain unsafe if input flows into raw SQL fragments.

This principle continues the injection-prevention goal of the entire module: in SQL use bound values and server-controlled query structure; in NoSQL use controlled filter ASTs; in OS commands use `argv` instead of shell strings; in HTML use output encoding; in LLM/agent systems use data provenance and tool authorization. Each sink maintains its own data/syntax boundary that must be defended and tested at the exact point of use.
