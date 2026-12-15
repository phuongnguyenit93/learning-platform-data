# Mapping Input to Constants — Controlling Dynamic SQL Structure With Constants

> **Chapter:** Dynamic SQL Structure  
> **Lesson:** Map input to constant  
> **Scope:** Application Security — Injection Prevention

## Learning Objectives

After this lesson, you will be able to:

1. Explain why certain SQL components (**column names, tables, sort directions, operators, expressions**) cannot be replaced with standard value placeholders.
2. Apply the **map input to constant** pattern: clients send only a **selection key**, and the server maps it to **fixed, pre-approved** SQL fragments.
3. Combine **structural allowlists** with **parameterized queries** for data and business-layer access control.
4. Design safe handling for `ORDER BY`, `ASC/DESC`, dynamic filters, returned column sets, table/view sources, pagination, and aggregations.
5. Recognize anti-patterns: direct input concatenation, keyword blocklists, manual column-name escaping, using `?` in identifier positions, or accepting client-supplied SQL expressions.
6. Build tests proving inputs outside the allowlist cannot change query structure or data scope.

## 1. Why Is Dynamic SQL Structure a Special Boundary?

SQL has two categories of components to distinguish:

- **Data values:** emails, customer IDs, quantities, start dates, search terms. These values are typically passed via **prepared statements / parameter binding**.
- **Query syntax and structure:** table names, column names, `ASC`/`DESC` direction, comparison operators, `JOIN` clauses, `GROUP BY`, aggregate functions, and `ORDER BY` expressions. These are the parts interpreted by the SQL parser as **query execution instructions**.

Suppose a listing page allows sorting by one of three columns. If the backend inserts the user's `sort` parameter verbatim into `ORDER BY`, the input is interpreted as **SQL structure**, no longer data.

```python
# Unsafe: external parameter decides the ORDER BY expression.
sort = request.args.get("sort", "created_at")
sql = "SELECT id, display_name FROM customers ORDER BY " + sort
rows = connection.execute(sql).fetchall()
```

This must be controlled even if the program does not concatenate quotes or show familiar attack syntax. A valid SQL expression that is outside permitted scope can still make queries resource-intensive, leak behavior, or alter result semantics.

**Protective pattern:** instead of accepting a *SQL expression*, accept only a *business choice* such as `created`, `name`, or `status`. The server itself decides the corresponding SQL expression.

```mermaid
flowchart LR
    A[Client: sort=name] --> B[Validation: key in allowlist?]
    B -->|Yes| C[Map: name → constant display_name]
    B -->|No| D[Reject 400]
    C --> E[Server-built SQL structure]
    F[Filter values from client] --> G[Parameter binding]
    E --> H[Syntactically safe query]
    G --> H
    H --> I[Authorization / tenant scope / data limits]
```

## 2. Defining the "Map Input to Constant" Pattern

**Mapping input to constants** is the technique of translating a selection value from an untrusted source into a **constant defined in code or trusted configuration**. Only server-side values are permitted to enter SQL syntax positions.

```python
SORT_COLUMNS = {
    "created": "created_at",
    "name": "display_name",
    "status": "status",
}

sort_key = request.args.get("sort", "created")
sort_column = SORT_COLUMNS.get(sort_key)

if sort_column is None:
    raise ValueError("sort is not in the permitted list")

query = f"SELECT id, display_name, status FROM customers ORDER BY {sort_column}"
```

In this example:

1. `sort_key` **is untrusted data**, used solely as a table lookup key.
2. `SORT_COLUMNS` **is owned by the application**, with pre-written and reviewed values.
3. `sort_column` can only be one of the three declared constants.
4. There is no path for the client to inject arbitrary SQL strings into `ORDER BY`.

Technically, the query still has a **dynamically assembled** part. However, that dynamic part **is picked from a closed set** controlled by the server, unlike letting users author syntax.

### How Does It Differ From Blocklists and Escaping?

| Approach | Example | Assessment |
| --- | --- | --- |
| Concatenating raw input | `ORDER BY {user_sort}` | Does not protect structure |
| Keyword blocklist | Blocking `DROP`, `UNION`, or `;` | Fails to stop valid yet unauthorized SQL expressions |
| Manual string escaping | Escaping quotes in column names | Wrong defense layer: identifiers are not string literals |
| Binding parameter in column slot | `ORDER BY ?` with `"name"` | Typically sorts by a **constant value**, not column `name` |
| **Map input to constant** | `"name" → "display_name"` | Restricts syntax to an approved closed set |
| Driver identifier API | Properly quoted identifier | Useful when identifiers must be dynamic, **never replaces authorization/allowlists** |

## 3. Parameter Binding Does Not Replace Structural Mapping

### 3.1. Parameters Are for Values

Example using SQLite placeholder syntax:

```python
email = request.args.get("email", "")

rows = connection.execute(
    "SELECT id, email FROM users WHERE email = ?",
    (email,),
).fetchall()
```

The driver separates `email` from syntax. Strings containing quotes or SQL keywords are still compared as data values.

### 3.2. Why Can't Column Names Be Bound the Same Way?

```python
# This query DOES NOT select a sort column as the developer intended.
rows = connection.execute(
    "SELECT id, display_name FROM users ORDER BY ?",
    ("display_name",),
).fetchall()
```

In SQLite, the placeholder here is interpreted as a **value expression**: rows are ordered by the same constant string `"display_name"`, not by the column's values. Across other DBMSs, syntax or results likewise do not treat placeholders as a way to pass SQL identifier names.

### 3.3. The Proper Combination Formula

```text
User-selectable syntax part:
    client key → allowlist map → SQL constant

Value part:
    user input → schema validation → parameter binding

Data scope:
    authenticated principal → authorization → tenant/owner condition
```

Treat these as **three independent layers**. A query free of SQL injection can still leak data if the application lets clients pick `tenant_id` or retrieve unauthorized confidential columns.

## 4. Mapping `ORDER BY` Columns and Sort Direction

This is the most common use case.

### Pattern Prone to SQL Injection

```python
sort = request.args.get("sort", "created_at")
direction = request.args.get("direction", "DESC")

sql = (
    "SELECT id, display_name, created_at "
    "FROM customers ORDER BY "
    + sort + " " + direction
)
```

Because both `sort` and `direction` are free-form strings, clients can control the `ORDER BY` expression.

### Allowlist-Based Safe Approach

```python
SORT_COLUMNS = {
    "name": "display_name",
    "created": "created_at",
    "id": "id",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}

sort_key = request.args.get("sort", "created")
direction_key = request.args.get("direction", "desc")

sort_column = SORT_COLUMNS.get(sort_key)
direction = SORT_DIRECTIONS.get(direction_key)

if sort_column is None or direction is None:
    raise ValueError("Invalid sorting option")

query = f"""
    SELECT id, display_name, created_at
    FROM customers
    ORDER BY {sort_column} {direction}, id ASC
"""
```

The `, id ASC` clause creates a stable secondary order when rows share identical values in the primary column, which helps deterministic pagination. If only one direction is desired, omit the `direction` parameter and keep constant `DESC` in code.

**Clients never need to know real SQL column names.** The API can expose a stable key `created` even if the underlying database renames the column to `created_timestamp`. This decouples the API contract from internal schema structure.

### Display Field Names Do Not Have to Be Column Names

```python
SORT_EXPRESSIONS = {
    "name": "LOWER(display_name)",
    "created": "created_at",
    "priority": "CASE WHEN priority = 'high' THEN 0 ELSE 1 END",
}
```

This shows a map can hold **fixed SQL expressions**, not strictly bare column names. However, those expressions must be **reviewed as application-controlled SQL code**, tested on the real database, and evaluated for performance, read permissions, and potential information leakage through result ordering. Never let clients send new expressions via the API for "flexibility".

## 5. Complete Example: Filtering and Sorting a Customer List

Suppose an API returns customers in the current tenant, supporting filtering by email or status and sorting by creation date or name.

### 5.1. Request Contract

```text
GET /customers?sort=name&direction=asc&status=active&limit=25
```

The server accepts only:

- `sort`: `name` or `created`.
- `direction`: `asc` or `desc`.
- `status`: `active`, `inactive`, or omitted.
- `limit`: integer from 1 to 100.
- `tenant_id`: **never taken from the request**; sourced from the authenticated principal.

### 5.2. Python Code Using SQLite

```python
SORT_COLUMNS = {
    "name": "display_name",
    "created": "created_at",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}
STATUS_VALUES = {"active", "inactive"}

def build_customer_query(params: dict, tenant_id: int):
    if type(tenant_id) is not int or tenant_id <= 0:
        raise ValueError("Invalid tenant context")

    sort_key = params.get("sort", "created")
    direction_key = params.get("direction", "desc")
    status = params.get("status")
    raw_limit = params.get("limit", "25")

    # Allow only listed values of the expected type.
    if not isinstance(sort_key, str) or sort_key not in SORT_COLUMNS:
        raise ValueError("Invalid sort")
    if not isinstance(direction_key, str) or direction_key not in SORT_DIRECTIONS:
        raise ValueError("Invalid direction")
    if status is not None and (not isinstance(status, str) or status not in STATUS_VALUES):
        raise ValueError("Invalid status")
    if not isinstance(raw_limit, str) or not raw_limit.isdecimal():
        raise ValueError("limit must be a positive integer")

    limit = int(raw_limit)
    if not 1 <= limit <= 100:
        raise ValueError("limit out of range")

    column = SORT_COLUMNS[sort_key]
    direction = SORT_DIRECTIONS[direction_key]

    where_clauses = ["tenant_id = ?"]
    values = [tenant_id]

    if status is not None:
        where_clauses.append("status = ?")  # Server constant.
        values.append(status)              # Bound value.

    sql = f"""
        SELECT id, display_name, status, created_at
        FROM customers
        WHERE {" AND ".join(where_clauses)}
        ORDER BY {column} {direction}, id ASC
        LIMIT ?
    """
    values.append(limit)
    return sql, tuple(values)

# In a real route: tenant_id comes from the authenticated principal.
sql, values = build_customer_query(
    {"sort": "name", "direction": "asc", "status": "active", "limit": "25"},
    tenant_id=42,
)
rows = connection.execute(sql, values).fetchall()
```

This is a query-builder example, not a full representation of authentication, pagination, connection management, or record-level authorization.

**Structural control points:**

- `ORDER BY` receives column names and directions **exclusively from constant dictionaries**.
- Optional `WHERE` appends only a fixed fragment `status = ?`.
- `tenant_id` and `status` are bound as values.
- `LIMIT ?` takes an integer within validated bounds.
- No SQL fragment is copied verbatim from `params`.

**Additional considerations:** beyond tenant scope, systems with team or individual permissions need corresponding checks. The cap of 100 is illustrative; concurrent request bursts still require quotas, index tuning, and resource limits.

## 6. Mapping Filter Fields Instead of Accepting Raw Column Names

A flexible search API often takes parameters like:

```json
{
  "field": "email",
  "operator": "eq",
  "value": "alice@example.test"
}
```

Never allow `field` or `operator` to be concatenated directly into SQL:

```python
# Unsafe: field and operator can become unexpected SQL.
sql = f"SELECT id FROM customers WHERE {payload['field']} {payload['operator']} ?"
```

### Pattern for a Simple Filter

```python
FILTER_COLUMNS = {
    "email": "email",
    "status": "status",
}
OPERATORS = {
    "eq": "=",
    "ne": "<>",
}

def build_filter(payload: dict):
    if not isinstance(payload, dict):
        raise ValueError("Filter must be an object")

    field_key = payload.get("field")
    operator_key = payload.get("operator")
    value = payload.get("value")

    column = FILTER_COLUMNS.get(field_key) if isinstance(field_key, str) else None
    operator = OPERATORS.get(operator_key) if isinstance(operator_key, str) else None

    if column is None or operator is None:
        raise ValueError("Unsupported field or operator")
    if not isinstance(value, str) or len(value) > 254:
        raise ValueError("Invalid search value")

    fragment = f"{column} {operator} ?"
    return fragment, value
```

The function returns an **application-owned fragment** and a **value to bind**. The caller must attach the fragment to a query containing **fixed authorization/tenant conditions** and execute with parameter binding.

### Checking Allowed Combinations of Field and Operator

To avoid confusing behavior, not every operator should be permitted on every field. For example, `status` should only allow `eq`, whereas `created_at` may allow `from` or `to`. A map can encode valid combinations:

```python
FILTER_RULES = {
    ("status", "eq"): "status = ?",
    ("email", "eq"): "email = ?",
    ("created", "from"): "created_at >= ?",
    ("created", "to"): "created_at <= ?",
}

rule = FILTER_RULES.get((field_key, operator_key))
if rule is None:
    raise ValueError("Unsupported filter")
```

This **restricts business semantics**, not merely whether a SQL keyword is valid. Values must be validated against the real data type of each rule (e.g., datetimes, IDs, enums) instead of always treating everything as strings.

## 7. Mapping Table Names, Views, and Data Sources

In reporting applications, a query may need to select among a few data sources:

```text
report=sales     → sales_report_view
report=inventory → inventory_report_view
```

Never use:

```python
# Wrong: table/view source is decided directly by the request.
table = request.args.get("table", "")
query = "SELECT * FROM " + table
```

Use a mapping:

```python
REPORT_SOURCES = {
    "sales": "sales_report_view",
    "inventory": "inventory_report_view",
}

report_key = request.args.get("report", "")
view = REPORT_SOURCES.get(report_key)

if view is None:
    raise ValueError("Invalid report type")

# Only server-defined structure is inserted into the SQL statement.
query = f"SELECT report_id, summary FROM {view} WHERE tenant_id = ?"
rows = connection.execute(query, (principal.tenant_id,)).fetchall()
```

**Important note:** allowlisting table sources does not mean every user is authorized to access every table in the map. If `sales` is for sales staff and `inventory` is for warehouse managers, check **permissions for each report type** before running the query.

The permitted set of tables/views may also vary by **role, tenant, environment, or enabled features**. Permission policies must be enforced in the service/repository layer, not by hiding selection keys in the UI.

### When Identifiers Must Truly Be Dynamic

Some systems have dynamic identifiers sourced from approved metadata. In those cases, use the driver's identifier-building API (such as `psycopg.sql.Identifier` for PostgreSQL) to quote syntax properly, **combined with allowlists and authorization**.

Never wrap table names in quotes yourself or manually replace quote characters assuming every database is safe. Identifier quoting handles **identifier syntax**, not **whether that identifier is authorized for use**.

## 8. Mapping `SELECT` Column Sets and Limiting Returned Data

Clients sometimes need to choose a "view mode" with different columns:

```text
view=compact → id, display_name
view=full    → id, display_name, status, created_at
```

The implementation should be:

```python
COLUMN_SETS = {
    "compact": "id, display_name",
    "full": "id, display_name, status, created_at",
}

view_key = request.args.get("view", "compact")
columns = COLUMN_SETS.get(view_key)
if columns is None:
    raise ValueError("Invalid view")

query = f"SELECT {columns} FROM customers WHERE tenant_id = ?"
```

Column sets are built from reviewed constant strings. If a column holds secrets, never include it in public options merely because it can be queried; enforce **field-level authorization** and minimize returned payloads.

Avoid `SELECT *` by default when an API has a defined response contract, because future schema additions could add sensitive columns and accidentally leak data.

## 9. Mapping Aggregations and Grouping

A dashboard may need counts, sums, or averages:

```text
metric=count   → COUNT(*)
metric=revenue → SUM(total_amount)
metric=avg     → AVG(total_amount)
```

Select only fixed expressions:

```python
METRICS = {
    "count": "COUNT(*)",
    "revenue": "SUM(total_amount)",
    "avg": "AVG(total_amount)",
}

metric_key = request.args.get("metric", "count")
expression = METRICS.get(metric_key)
if expression is None:
    raise ValueError("Invalid metric")

query = f"""
    SELECT {expression} AS metric_value
    FROM orders
    WHERE tenant_id = ? AND created_at >= ?
"""
values = (principal.tenant_id, start_date)
```

Filter values like `start_date` must undergo format/type validation and **parameterization**. Column names, functions, and aggregate expressions are chosen from the map.

**Authorization on aggregations** still matters: statistics on small groups can enable inference of personal data. Aggregate outputs do not automatically become public data; evaluate minimum group thresholds, permissions, query frequency, and data sensitivity.

## 10. Supporting Multiple Sort Criteria: Bounding Overall Structure

If an API permits multi-field sorting, never accept a raw string such as:

```text
sort=name ASC, created_at DESC
```

Use structured JSON instead:

```json
{
  "sort": [
    {"field": "name", "direction": "asc"},
    {"field": "created", "direction": "desc"}
  ]
}
```

Example builder:

```python
SORT_COLUMNS = {
    "name": "display_name",
    "created": "created_at",
}
DIRECTIONS = {"asc": "ASC", "desc": "DESC"}

def build_order_by(raw: object) -> str:
    if not isinstance(raw, list) or not (1 <= len(raw) <= 2):
        raise ValueError("sort must contain 1 to 2 criteria")

    items = []
    seen_fields = set()

    for entry in raw:
        if not isinstance(entry, dict):
            raise ValueError("Each criterion must be an object")
        if set(entry) != {"field", "direction"}:
            raise ValueError("Criterion has missing or extra fields")

        field = entry["field"]
        direction = entry["direction"]

        if not isinstance(field, str) or field not in SORT_COLUMNS:
            raise ValueError("field is not permitted")
        if not isinstance(direction, str) or direction not in DIRECTIONS:
            raise ValueError("direction is not permitted")
        if field in seen_fields:
            raise ValueError("Duplicate sort criteria not allowed")

        seen_fields.add(field)
        items.append(f"{SORT_COLUMNS[field]} {DIRECTIONS[direction]}")

    items.append("id ASC")
    return "ORDER BY " + ", ".join(items)
```

The key point is **validating item count, shape, enums, and duplicates before building SQL**. The emitted expression set still comes exclusively from approved constants; users have no way to insert raw SQL.

Also account for pagination stability when data changes across pages. Appending a secondary tie-breaker key only fixes order for a stable dataset; cursor pagination may require dedicated keyset design.

## 11. Dynamic `LIMIT`/`OFFSET`: Numeric Values Are Not Column Names

`LIMIT` and `OFFSET` support parameter binding in many drivers, though exact syntax and limits must be checked against the target database.

```python
def parse_page_size(raw: str) -> int:
    if not isinstance(raw, str) or not raw.isdecimal():
        raise ValueError("pageSize must be an integer")

    size = int(raw)
    if not (1 <= size <= 100):
        raise ValueError("pageSize out of range")
    return size

page_size = parse_page_size(request.args.get("pageSize", "25"))

rows = connection.execute(
    "SELECT id FROM customers WHERE tenant_id = ? ORDER BY id LIMIT ?",
    (principal.tenant_id, page_size),
).fetchall()
```

**Never concatenate `LIMIT` from a request as a free-form string** even though it is "just a number". Beyond injection, huge or negative numbers can trigger high load or unexpected behavior. Parse to an integer, verify bounds, and bind when the driver supports it.

Very large `OFFSET` values can also make queries expensive; at scale, consider keyset/cursor pagination with parameterized filter conditions. Do not build constant maps for numeric values when parameter binding fits the purpose.

## 12. Selecting Dynamic Operations: Prefer Enums and Bounded Parsers

Some APIs allow users to choose operators:

```json
{"field": "amount", "operation": "gte", "value": 100}
```

The safe approach is **predefining valid combinations**:

```python
AMOUNT_FILTERS = {
    "eq": "amount = ?",
    "gte": "amount >= ?",
    "lte": "amount <= ?",
}

operation = payload.get("operation")
fragment = AMOUNT_FILTERS.get(operation)

if fragment is None:
    raise ValueError("Unsupported operation")
```

Then verify `value` is a properly typed number within business bounds, and pass it as a parameter. Never accept free-form SQL strings like `">= 0 OR 1=1"`.

If search requirements are too complex to enumerate every combination, use a **restricted DSL** with a parser, AST, and supported node/operator set. Still, bound **depth, condition count, `JOIN` count, string length, and query cost**; the AST must still compile through a safe builder and authorization policy.

**A "JSON-only" DSL is not automatically safe.** If it permits arbitrary fields, arbitrary operators, or raw fragments, SQL injection and query abuse remain possible.

## 13. Handling Untrusted Data Before Map Lookups

### 13.1. Reject Values Outside the Permitted Set

```python
SORT_COLUMNS = {"name": "display_name", "created": "created_at"}

raw = request.args.get("sort", "created")
if raw not in SORT_COLUMNS:
    raise ValueError("Invalid sort")
```

Do not try to coerce every string into a valid choice using **multi-layer stripping, character removal, loose regexes, or truncation** without a contract. The habit of "sanitizing and passing through" can make the API interpret something different from what the user sent.

### 13.2. Check Types Before Map Lookups

In JSON, clients can send objects/lists instead of strings. Type checking prevents runtime errors and ambiguous comparisons:

```python
raw_sort = payload.get("sort", "created")
if not isinstance(raw_sort, str) or raw_sort not in SORT_COLUMNS:
    raise ValueError("sort must be a supported selection key")
```

### 13.3. Casing and Unicode Rules

If the API defines keys strictly as lowercase ASCII, publish and enforce that exact rule. If case-insensitive matching is allowed, normalize **once under an explicit policy** before map lookup rather than normalizing differently across layers.

```python
# Illustrative only for an API with ASCII key rules.
raw = request.args.get("sort", "created")
if not isinstance(raw, str) or not raw.isascii() or not raw.islower():
    raise ValueError("Invalid sort")

column = SORT_COLUMNS.get(raw)
if column is None:
    raise ValueError("Unsupported sort")
```

The map itself usually suffices to reject non-matching values. Add normalization rules only when specifically required, especially with Unicode where characters may look alike yet differ in code points.

### 13.4. Avoiding Ambiguous Input: Duplicate Parameters

Some frameworks return the first value of a query parameter while others return the last or an array when a request contains `?sort=name&sort=created`. If system components parse differently, attackers can exploit the inconsistency.

Set an explicit contract for duplicate parameters: **reject** or handle consistently. In Flask:

```python
values = request.args.getlist("sort")
if len(values) > 1:
    raise ValueError("Multiple sort values are not allowed")
```

In JSON APIs, also consider duplicate object keys and parser behavior. Never base a security policy on assuming all layers see the same value without verifying it.

## 14. Avoid Populating Maps From Untrusted Configuration Data

A design mistake is loading maps from requests, user-editable database tables, or low-trust environments:

```python
# Unsafe if clients can supply SQL values inside the map.
sort_columns = request.get_json()["sortMap"]
query = f"SELECT id FROM customers ORDER BY {sort_columns[sort_key]}"
```

The issue here is that the map only *looks like* an allowlist: if callers can write the **SQL values**, the trust boundary has not moved. For a map to provide security, its values must be managed like source code or configuration **with access control, review, and controlled deployment**.

If column lists vary by tenant, store metadata as **normalized selection keys** and map them to **approved identifiers** on the server. Never let arbitrary tenant-provided metadata strings become SQL fragments.

### Who May Add New Constants?

Adding a map entry effectively expands API functionality. Therefore, review:

- Does the new expression access sensitive fields or other tables?
- Does it increase query load, use disallowed functions, or bypass indexes?
- Does it require new permissions or role-separated policies?
- Could it create a side channel via sorting/filtering on undisclosed data?
- Are there tests for the new option and all existing combinations?

## 15. Risks Not Solved Solely by Mapping to Constants

**Mapping to constants protects SQL structure**, yet does not solve every query-related issue:

| Remaining Risk | Why It Persists | Additional Defense |
| --- | --- | --- |
| Cross-tenant reads | Query is syntactically valid yet lacks authorization clause | Server-side authorization, tenant scope, RLS where appropriate |
| Returning sensitive columns | Map includes `SELECT` columns outside permissions | Field-level access control, careful response design |
| SQL `LIKE` wildcards | `%`/`_` values are valid patterns even when bound | Define search contract, escape wildcards per DBMS for literal search |
| High query load | A pre-approved expression can still be expensive | Scope limits, indexes, timeouts, rate limits |
| Error leakage | Database can still error and print table names/SQL | Safe error boundaries, disable public debug details |
| NoSQL/LDAP/XPath injection | Those sinks have different grammars than SQL | Context-accurate binding/escaping APIs |
| OS command injection | Other paths may invoke a shell | Specialized libraries, `argv`/`shell=False`, option policies |
| Templates/XSS | Data from DB may be rendered unsafely | Fixed templates, context-aware output encoding |
| Prompt injection | Text stored in DB can masquerade as AI instructions | Trust separation, least-privilege tools, authorization |
| Weak map governance | Constants modified by low-trust sources | Code review, config permissions, deployment controls |

For instance, `ORDER BY created_at` is syntactically safe yet can still **sort unauthorized data** if the query spans multiple tenants. Hence, SQL injection tests and access-control tests must be separate test cases.

## 16. Testing Mapping Input to Constants

Tests should focus on **behavior at the sink** and **the set of SQL statements allowed to be produced**, not merely whether a function named `sanitize_sort` was called.

### 16.1. Test Matrix

| Input | Expected Outcome |
| --- | --- |
| `sort=name` | Emits `ORDER BY display_name` (constant) |
| `sort=created` | Emits `ORDER BY created_at` (constant) |
| `direction=asc` | Emits `ASC` from map |
| `direction=desc` | Emits `DESC` from map |
| `sort=unknown` | Rejected with validation error |
| `sort=id DESC, secret_column` | Rejected; string never enters SQL |
| `sort=created_at; ...` | Rejected; never generates multiple statements |
| `sort=name%20DESC` | Rejected if not a valid contract key |
| `sort` is array/object | Rejected for wrong type |
| Two `sort` parameters | Rejected or handled consistently per contract |
| `status=active` | `status = ?` with bound value |
| `status` containing SQL syntax | Rejected if out of enum, never alters query |
| `limit=0` or `limit=1000000` | Rejected as out of range |
| Choosing unauthorized report | Rejected even though report exists in map |
| Tenant A querying with B's ID | Returns no tenant B data |
| Map containing new expression | Added only via review with performance/permission tests |

### 16.2. Simple Python Tests

```python
import pytest

SORT_COLUMNS = {"name": "display_name", "created": "created_at"}
DIRECTIONS = {"asc": "ASC", "desc": "DESC"}

def order_by(sort_key: str, direction_key: str) -> str:
    if sort_key not in SORT_COLUMNS or direction_key not in DIRECTIONS:
        raise ValueError("Invalid sorting option")
    return f"ORDER BY {SORT_COLUMNS[sort_key]} {DIRECTIONS[direction_key]}"

def test_allowed_selection_maps_to_constants():
    assert order_by("name", "asc") == "ORDER BY display_name ASC"
    assert order_by("created", "desc") == "ORDER BY created_at DESC"

@pytest.mark.parametrize("invalid", [
    "name DESC", "created_at", "unknown", "id; SELECT 1", "",
])
def test_unapproved_sort_is_rejected(invalid):
    with pytest.raises(ValueError):
        order_by(invalid, "asc")

def test_unapproved_direction_is_rejected():
    with pytest.raises(ValueError):
        order_by("name", "ASC; SELECT 1")
```

These tests verify **the mapping and contract**, not the entire program. Add database integration tests to confirm:

1. The final query retains **tenant scope** and returns no unauthorized results.
2. Input values are bound and cannot change SQL structure.
3. Valid choices produce the expected sort order and data.
4. Validation errors return generic messages without leaking SQL text or schemas.
5. Query load stays within realistic budgets given appropriate row counts and indexes.

### 16.3. Property-Based Testing

When a map has many options, you can generate random strings outside the allowlist and assert the function always **rejects** them. For any accepted input, the resulting SQL fragment must belong to the **closed set of constants** in the map. Still, property-based testing does not replace reviewing constants and permissions.

## 17. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "We use prepared statements, so `ORDER BY ?` will choose the column." | Placeholders represent values, not SQL identifiers; map column names instead. |
| "Column names only have letters and underscores, so they are safe." | Valid formatting does not prove the column is allowed to be read or used in the query. |
| "Blocklisting `DROP` and `;` is enough." | Query logic can be altered with many other valid SQL expressions; use a closed allowlist. |
| "Client `sort` is a SQL column name." | It should be a business key; the server decides the real column/expression. |
| "Maps can be taken straight from the request and used." | If clients choose the SQL values in the map, there is no trust boundary. |
| "Constant maps mean every user can view every view." | Independent authorization is required per report, tenant, and data field. |
| "`LIMIT` must map every number to a constant." | Numeric values can usually be parsed, bounded, and bound without mapping every number. |
| "Escaping SQL literals is enough for table names." | String literals differ from identifiers; prefer mapping and use identifier APIs when needed. |
| "A query without SQLi will never leak data." | Authorization flaws, business logic bugs, and response fields can still cause leaks. |
| "Mapping two columns guarantees performance." | Expressions, dataset size, indexes, and request rate still dictate load. |

## 18. Comprehensive Scenario: Multi-Tenant Reporting

A reporting service lets users select report type, sorting, and time filtering:

1. **Input sources:** query strings/JSON contain only keys `report`, `sort`, `direction`, `metric`, and filter values such as `fromDate`, `toDate`.
2. **Schema validation:** reject unsupported fields, wrong types, non-contract duplicate parameters, invalid dates, and oversized lists.
3. **Structure mapping:** `report` maps to an approved view, `sort` to a fixed sort expression, `metric` to a fixed aggregate function, `direction` to `ASC`/`DESC`.
4. **Data binding:** tenant ID, dates, statuses, and pagination pass via parameter binding; column names and expressions are never taken directly from clients.
5. **Authorization:** check permission to view the report, fields, and tenant scope; restrict allowed views per role.
6. **Resource limits:** page size, time range, filter count, and execution time are bounded; monitor expensive queries.
7. **Error handling:** responses never expose raw SQL, schema names, or bound values; logs include event codes and request IDs per policy.
8. **Output:** HTML renders with context-appropriate output encoding; if AI summarizes the report, report content remains low-trust data relative to operational tools.

An API that looks "flexible" can still be structurally safe if **flexibility is strictly choosing among application-predefined behaviors**, never authoring SQL expressions.

## 19. Key Takeaways

**Mapping input to constants** is the core technique when an application needs dynamic SQL structure: users submit a **selection key**, and the backend maps that key to an approved, **fixed SQL column, sort direction, fragment, or expression**. Never place raw request strings into column names, table names, `ORDER BY` expressions, operators, or `JOIN` clauses.

Combine **structural allowlists** with **value parameterization**, **server-side authorization**, **type and range validation**, **trusted map governance**, and **query behavior testing**. No generic escaping function or blocklist can replace keeping SQL structure construction under the application's control.
