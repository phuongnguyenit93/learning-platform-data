# Sort Direction Allowlist: Restricting Sort Direction in Dynamic SQL

## 1. Why Do `ASC` and `DESC` Need an Allowlist?

A search or listing feature often lets users choose how results are sorted: **ascending** or **descending**. In SQL, these choices are typically represented by the two keywords `ASC` and `DESC` inside the `ORDER BY` clause:

```sql
SELECT id, title, created_at
FROM tickets
ORDER BY created_at DESC;
```

The `created_at` value is data from each row. However, `DESC` is **a keyword that changes how the SQL engine executes sorting**; likewise, `ASC` is part of the query grammar. If the application takes the raw `direction` string from a query parameter and concatenates it into the SQL statement, client-controlled data has been placed in an **executable syntax** position.

A **sort direction allowlist** lets the client choose a **finite business key** such as `asc` or `desc`, after which the server maps the verified key to **the exact fixed SQL keyword**. The client is never allowed to send an arbitrary SQL snippet after `ORDER BY`.

This lesson belongs to the **Dynamic SQL Structure** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module examines injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—combining parameterization, output encoding, testing, and context-aware defenses. Here we dive into **one SQL position that cannot be handled like a normal value parameter**: the keyword specifying sort direction.

### Learning Objectives

After this lesson, readers will be able to:

1. Explain why `ASC`/`DESC` are **SQL syntax**, not data that can be bound like an email or ID.
2. Detect string-concatenation flaws such as `ORDER BY ... + direction` from input.
3. Implement separate allowlists for sort direction and sort column, producing server-controlled constants.
4. Properly handle casing, duplicate parameters, data types, unsupported values, pagination, and stable ordering.
5. Test injection resistance, data authorization, and query cost, even when an allowlist is already in place.

## 2. Distinguishing SQL Values From SQL Structure

In the query:

```sql
SELECT id, title, created_at
FROM tickets
WHERE tenant_id = ?
ORDER BY created_at DESC
LIMIT ?;
```

- `tenant_id` and the row limit are **values**; the driver can pass them using bind parameters.
- `created_at` in `ORDER BY` is a **column name / identifier**.
- `DESC` is a **keyword specifying sort direction**.

Prepared statements keep **values** from turning into syntax. However, placeholders in standard SQL **cannot arbitrarily replace a keyword or identifier**. The two variants below are common sources of confusion:

```sql
-- Not valid standard syntax for binding ORDER BY direction:
ORDER BY created_at ?

-- The value placeholder is a constant expression; it does not choose a column name:
ORDER BY ?
```

In many SQL engines, the first example is a syntax error. The second may be interpreted as sorting by a **constant value identical across all rows**, thus failing to sort by the column the client expects; exact behavior also depends on the driver/dialect. **Never substitute `?` with `ASC` or `DESC` yourself before calling the driver**; that is still building dynamic SQL from uncontrolled data.

The proper path:

```mermaid
flowchart TD
    A["Query parameter: direction=desc"] --> B["Parse and type-check"]
    B --> C{"Is direction in the allowlist?"}
    C -->|"No"| D["Reject unsupported value"]
    C -->|"Yes"| E["Map desc to SQL constant DESC"]
    E --> F["Build ORDER BY using fixed column and direction"]
    F --> G["Separately bind tenant_id, LIMIT, filters"]
    G --> H["Execute query with caller's permissions"]
```

When done properly, **the client only chooses among predefined execution branches**, while the server owns every SQL keyword placed into the query.

## 3. Common Vulnerability: Directly Concatenating `direction` From the Request

A ticket-listing endpoint might be written as follows:

```python
# UNSAFE: direction is controlled by the client.
def list_tickets_unsafe(conn, tenant_id, direction):
    sql = (
        "SELECT id, title, created_at FROM tickets "
        "WHERE tenant_id = ? "
        "ORDER BY created_at " + direction
    )
    return conn.execute(sql, (tenant_id,)).fetchall()
```

When `direction="ASC"` or `direction="DESC"`, the code appears to work correctly. Yet **no constraint guarantees** the client sends only those two keywords. Input can append another sort expression or other tokens of the SQL dialect; the query structure received by the parser then differs from what was intended. Risks can include **flawed query logic, information leakage through sort order, resource-intensive computation, or other behaviors**, depending on the database and API.

Example illustrating a structural change without a destructive query:

```text
valid direction:      DESC
unexpected direction: DESC, title ASC
```

With string concatenation, the second string can add a new sort criterion even though the UI only offers a single direction choice. This proves **data is controlling SQL syntax**. The fact that a driver forbids multiple statements or certain specific tokens **does not make a string-concatenation design safe**.

### Why Are `strip()`, `upper()`, or Escaping Insufficient?

```python
direction = raw_direction.strip().upper()
sql = "SELECT id FROM tickets ORDER BY created_at " + direction
```

Uppercasing and stripping whitespace **do not restrict the input to `ASC` or `DESC`**. The result can still contain punctuation, operators, and unintended SQL expressions. You must verify **membership in a fixed set of values** and then map to a constant. Input normalization only supports the API contract; it is not the primary injection prevention control.

## 4. Implementing a Sort Direction Allowlist

### 4.1. Minimal Version: SQL Keywords Come Only From the Server

```python
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}


def resolve_sort_direction(raw_direction: str) -> str:
    if not isinstance(raw_direction, str):
        raise ValueError("direction must be a string")
    if raw_direction not in SORT_DIRECTIONS:
        raise ValueError("Unsupported sort direction")
    return SORT_DIRECTIONS[raw_direction]


def list_tickets(conn, tenant_id: int, raw_direction: str):
    sql_direction = resolve_sort_direction(raw_direction)
    sql = (
        "SELECT id, title, created_at FROM tickets "
        f"WHERE tenant_id = ? ORDER BY created_at {sql_direction}"
    )
    return conn.execute(sql, (tenant_id,)).fetchall()
```

Here, the `f-string` **does not interpolate arbitrary strings from the request**. `sql_direction` can only be `"ASC"` or `"DESC"` defined by the application; the allowlist is the decision boundary. `tenant_id` is passed via `sqlite3`'s binding API.

Another option is **not generating dynamic SQL at all** when there are only two cases:

```python
def list_tickets_fixed(conn, tenant_id: int, direction: str):
    if direction == "asc":
        sql = (
            "SELECT id, title, created_at FROM tickets "
            "WHERE tenant_id = ? ORDER BY created_at ASC"
        )
    elif direction == "desc":
        sql = (
            "SELECT id, title, created_at FROM tickets "
            "WHERE tenant_id = ? ORDER BY created_at DESC"
        )
    else:
        raise ValueError("Unsupported sort direction")
    return conn.execute(sql, (tenant_id,)).fetchall()
```

Both approaches can be safe when **every branch is verified**, though the second is convenient when variants are few and you want each query clearly visible during code review.

### 4.2. Accepting Uppercase/Lowercase Under an Explicit Policy

An API can choose one of two contracts:

- **Exact match:** only `asc` and `desc` are accepted; `ASC`, `Desc` return an error.
- **ASCII case-insensitive:** `ASC`, `Asc`, `asc` are all normalized to the key `asc`.

If you want the second contract:

```python
import re

SORT_DIRECTIONS = {"asc": "ASC", "desc": "DESC"}


def resolve_sort_direction(raw_direction: str) -> str:
    if not isinstance(raw_direction, str):
        raise ValueError("direction must be text")

    # Input set intentionally consists only of ASCII letters.
    if re.fullmatch(r"[A-Za-z]{3,4}", raw_direction) is None:
        raise ValueError("Invalid direction syntax")

    key = raw_direction.lower()
    if key not in SORT_DIRECTIONS:
        raise ValueError("Unsupported sort direction")
    return SORT_DIRECTIONS[key]
```

**Important:** use only **the value mapped from the allowlist** when building SQL. Do not validate `key` and then go back to concatenating `raw_direction`. Values such as extra whitespace, newlines, visually similar Unicode characters, or strings containing two keywords will be rejected under this illustrative contract; that is a decision about **the allowed value domain**, not a claim that those characters themselves are always dangerous.

### 4.3. When the Input Is a Boolean or Internal Enum

An API design might use `descending=true/false` instead of `"ASC"`/`"DESC"` strings. In that case, the server maps the boolean to syntax:

```python
def sql_direction_from_descending(descending: bool) -> str:
    if type(descending) is not bool:
        raise ValueError("descending must be boolean")
    return "DESC" if descending else "ASC"
```

In a JSON API, verify **the exact boolean type**. The string `"false"` is truthy in Python if `bool("false")` is used, so loose type coercion can invert sort direction contrary to intent. In Python, `bool` is also a subclass of `int`; checking `type(value) is bool` makes the contract explicit.

## 5. Sort Direction and Sort Column Are Two Independent Parameters

Clients are often allowed to select both **which field to sort by** and **in which direction**:

```text
GET /api/tickets?sort=created&direction=desc
```

**Column names are also SQL structure.** If you restrict `direction` but still concatenate `sort` directly into `ORDER BY`, SQL injection remains. Both options need their own allowlists:

```python
SORT_COLUMNS = {
    "created": "created_at",
    "title": "title",
    "priority": "priority",
}

SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}


def build_order_by(sort_key: str, direction_key: str) -> str:
    if sort_key not in SORT_COLUMNS:
        raise ValueError("Unsupported sort field")
    if direction_key not in SORT_DIRECTIONS:
        raise ValueError("Unsupported sort direction")

    column_sql = SORT_COLUMNS[sort_key]
    direction_sql = SORT_DIRECTIONS[direction_key]
    # id acts as a secondary criterion to stabilize order when column values tie.
    return f"{column_sql} {direction_sql}, id {direction_sql}"
```

This snippet is only valid when `sort_key` and `direction_key` are single strings parsed according to the contract; the application must check **type and cardinality** at the API boundary. Do not let clients pass arbitrary SQL column names, such as `created_at`, and treat them as equivalent to the business key `created`.

| Parameter | What the client may send | What the server actually puts in SQL |
| --- | --- | --- |
| `sort` | `created` | `created_at` |
| `sort` | `title` | `title` |
| `sort` | `priority` | `priority` |
| `direction` | `asc` | `ASC` |
| `direction` | `desc` | `DESC` |
| `sort` or `direction` outside the list | Arbitrary value | **Rejected**, no syntax constructed from input |

**Allowlists should describe business options, not expose the SQL dialect**: clients know "creation date" or "priority" and do not need to know table names, identifier quotes, or internal query expressions.

## 6. Complete Endpoint Example: Controlling Input, Authorization, and SQL

Suppose the application has a table:

```sql
CREATE TABLE tickets (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    priority INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
```

`created_at` is stored in a consistent ISO timestamp format in this example. Production systems must explicitly define timezones, column types, collations, and comparison policies.

The API `GET /api/tickets` accepts `sort`, `direction`, and `page`. The core function below uses Python/SQLite and makes each step explicit; `query_params` is a mapping from parameter names to **lists of values** already parsed by the web framework.

```python
import re
import sqlite3
from typing import Mapping, Sequence

SORT_COLUMNS = {
    "created": "created_at",
    "title": "title",
    "priority": "priority",
}
SORT_DIRECTIONS = {"asc": "ASC", "desc": "DESC"}
ALLOWED_PARAMS = frozenset({"sort", "direction", "page"})
PAGE_SIZE = 20
MAX_PAGE = 100


def get_one(
    query_params: Mapping[str, Sequence[str]],
    name: str,
    default: str,
) -> str:
    values = query_params.get(name, ())
    if len(values) > 1:
        raise ValueError(f"Duplicate query parameter: {name}")
    if len(values) == 0:
        return default
    value = values[0]
    if not isinstance(value, str):
        raise ValueError(f"Invalid type for {name}")
    return value


def parse_page(raw: str) -> int:
    if re.fullmatch(r"[0-9]{1,3}", raw) is None:
        raise ValueError("Invalid page format")
    page = int(raw)
    if not (1 <= page <= MAX_PAGE):
        raise ValueError("Page out of range")
    return page


def list_tickets(
    conn: sqlite3.Connection,
    current_tenant_id: int,
    query_params: Mapping[str, Sequence[str]],
):
    if set(query_params) - ALLOWED_PARAMS:
        raise ValueError("Unknown query parameter")

    sort_key = get_one(query_params, "sort", "created")
    direction_key = get_one(query_params, "direction", "desc")
    page = parse_page(get_one(query_params, "page", "1"))

    if sort_key not in SORT_COLUMNS:
        raise ValueError("Unsupported sort field")
    if direction_key not in SORT_DIRECTIONS:
        raise ValueError("Unsupported sort direction")

    column_sql = SORT_COLUMNS[sort_key]
    direction_sql = SORT_DIRECTIONS[direction_key]
    offset = (page - 1) * PAGE_SIZE

    sql = (
        "SELECT id, title, priority, created_at "
        "FROM tickets WHERE tenant_id = ? "
        f"ORDER BY {column_sql} {direction_sql}, id {direction_sql} "
        "LIMIT ? OFFSET ?"
    )
    return conn.execute(
        sql,
        (current_tenant_id, PAGE_SIZE, offset),
    ).fetchall()
```

**Key protections:**

1. `sort` and `direction` are used solely as **lookup keys** into two mappings containing SQL constants.
2. `page` is a bounded integer; `LIMIT` and `OFFSET` are passed via binding as **values**.
3. Inputs with invalid types, values outside the allowlist, or duplicate parameters are **rejected before SQL construction**.
4. `current_tenant_id` must be obtained by the server from **an authenticated and authorized context**, never read from a client's `?tenant_id=...`.
5. `id` serves as a unique secondary tie-breaker, producing a stable order when multiple tickets share the same `created_at`, `title`, or `priority`.

This is a **core function**, excluding framework-specific routing, connection lifecycle, HTTP errors, and serialization. Filtering by `tenant_id` alone does not prove a user is allowed to view **every ticket in the tenant**; if the product has ticket-level ACLs, server-side owner/role/ACL checks must also be enforced.

### 6.1. Parsing Duplicate Parameters Correctly

A URL such as:

```text
/api/tickets?direction=desc&direction=asc
```

may be handled differently across frameworks or middleware: taking the first value, the last value, or a list. If the validator checks one value while the handler uses another, security checks can be bypassed. The `get_one` function above **rejects duplicate parameters**, ensuring a single unambiguous meaning.

In Flask, `request.args.getlist("direction")` retrieves all values; in JavaScript Web APIs, `URLSearchParams.getAll("direction")` serves the same purpose. Standardize the parser and percent-decoding rules, and avoid decoding multiple times across layers.

### 6.2. Policy for Missing or Invalid Parameters

```text
No direction       -> default "desc" (per API contract)
direction=asc      -> accepted
direction=desc     -> accepted
direction=         -> return error, do not treat as default
direction=sideways -> return error
direction=DESC     -> return error under exact lowercase policy
```

You may choose a case-insensitive policy as in section 4.2, but **never silently treat arbitrary unknown values as the default** if doing so hides integration bugs or causes the client to misinterpret results. Especially with sensitive data, unintended sort or filter changes can lead to behavior that violates business requirements.

## 7. ORMs and Query Builders: Building Structure With Objects Instead of Strings

ORMs typically provide methods to select sort direction without manually concatenating SQL text. For example, with SQLAlchemy:

```python
from sqlalchemy import asc, desc, select

# Ticket is an already-defined ORM model.
SORT_FIELDS = {
    "created": Ticket.created_at,
    "title": Ticket.title,
}
SORT_DIRECTION_FUNCTIONS = {
    "asc": asc,
    "desc": desc,
}


def query_tickets(session, current_tenant_id, sort_key, direction_key):
    if sort_key not in SORT_FIELDS:
        raise ValueError("Unsupported sort field")
    if direction_key not in SORT_DIRECTION_FUNCTIONS:
        raise ValueError("Unsupported direction")

    field = SORT_FIELDS[sort_key]
    order_fn = SORT_DIRECTION_FUNCTIONS[direction_key]

    stmt = (
        select(Ticket)
        .where(Ticket.tenant_id == current_tenant_id)
        .order_by(order_fn(field), order_fn(Ticket.id))
        .limit(50)
    )
    return session.scalars(stmt).all()
```

Here, `Ticket.created_at` and `Ticket.title` are **code-controlled column objects**; `asc`/`desc` are likewise fixed functions chosen from a mapping. The ORM generates a structured SQL expression, while `current_tenant_id` is passed as a value.

**Do not assume ORMs automatically block all injections.** Many ORMs allow raw SQL text/expressions or accessing columns by dynamic name. If the application passes raw `sort` or `direction` strings from the request into those APIs without an allowlist, the risk remains. Explicitly check **which APIs take structured expression objects** and **which APIs take free-form SQL strings**.

## 8. Multi-Column Sort Rules and Stable Ordering

### 8.1. Why Is a Tie-Breaker Needed?

Suppose multiple tickets share the same creation timestamp:

```text
id    created_at
41    2026-11-01T09:00:00Z
42    2026-11-01T09:00:00Z
43    2026-11-01T09:00:00Z
```

With `ORDER BY created_at DESC` alone, rows with equal timestamps **have no guaranteed deterministic order**. During pagination, results can repeat or be skipped across queries, especially when data changes. Adding `id DESC` as a secondary criterion establishes a **deterministic total order** for a given data state:

```sql
ORDER BY created_at DESC, id DESC
```

This improves sort consistency, though **it does not eliminate all effects caused by rows being inserted, updated, or deleted between requests**. For pagination requiring high stability, consider cursor/keyset pagination and snapshot policies.

### 8.2. When Users Can Select Multiple Sort Criteria

Do not let clients send `sort=priority DESC, created_at ASC` and concatenate the raw string into SQL. You can design structured JSON/query data:

```json
{
  "sort": [
    {"field": "priority", "direction": "desc"},
    {"field": "created", "direction": "asc"}
  ]
}
```

The server caps the number of criteria, allowed fields, allowed directions, and duplicate-field policy before generating expressions:

```python
SORT_COLUMNS = {
    "priority": "priority",
    "created": "created_at",
}
SORT_DIRECTIONS = {"asc": "ASC", "desc": "DESC"}


def compile_sort_specs(specs):
    if not isinstance(specs, list) or not (1 <= len(specs) <= 2):
        raise ValueError("Invalid sort specification count")

    clauses = []
    used_fields = set()
    for item in specs:
        if not isinstance(item, dict) or set(item) != {"field", "direction"}:
            raise ValueError("Invalid sort specification")
        field_key = item["field"]
        direction_key = item["direction"]
        if type(field_key) is not str or type(direction_key) is not str:
            raise ValueError("Sort field and direction must be text")
        if field_key not in SORT_COLUMNS or direction_key not in SORT_DIRECTIONS:
            raise ValueError("Unsupported sort option")
        if field_key in used_fields:
            raise ValueError("Duplicate sort field")

        used_fields.add(field_key)
        clauses.append(
            f"{SORT_COLUMNS[field_key]} {SORT_DIRECTIONS[direction_key]}"
        )

    # Unique id column appended by the server to stabilize order.
    clauses.append("id ASC")
    return ", ".join(clauses)
```

Every string in the output comes from **server-side mappings and constants**. If multi-column sorting needs additional options like `NULLS FIRST/LAST`, collation, or scoring expressions, define **explicitly controlled additional choices** rather than accepting a free-form "SQL fragment".

## 9. `NULLS FIRST`/`NULLS LAST` and Collation Are Not Part of Direction

`NULL` values may sort before or after other values depending on the database, sort direction, and supported syntax. Some SQL dialects support:

```sql
ORDER BY priority DESC NULLS LAST
```

However, **`NULLS LAST` is not an alias for `DESC`**, and support or default null ordering varies across DBMSs. Never widen a direction allowlist to "any string starting with `ASC` or `DESC`". If the product requires a null-placement option:

1. Define `nullPosition` as a separate option in the API contract.
2. Validate it against `first`/`last`, or enforce a fixed server policy.
3. Map to server-owned syntax **only if the SQL dialect supports it**; otherwise, use a tested equivalent construct.
4. Inspect the query plan because null-handling expressions can affect performance/index usage.

Similarly, collations such as case sensitivity, Vietnamese diacritics, or language rules must not come from client-supplied SQL strings. If genuinely supported, define a `locale` or `collationMode` enum and map it to **application-approved configurations/expressions**.

## 10. Sort Direction Does Not Automatically Solve Authorization and Performance

### 10.1. Authorization Must Constrain the Sorted Data

A SQL query with a completely valid `ORDER BY ... ASC` can still return unauthorized data if `WHERE` does not restrict the caller's resources:

```python
# Prevents SQL injection in direction, yet may violate authorization if scope is missing:
sql = f"SELECT id, title FROM tickets ORDER BY id {safe_direction}"
```

**An allowlist is not authorization.** Identity, tenant, role, and ACLs must be obtained from the authenticated context, and the returned rows and fields must be restricted by permissions **before producing results**. Hiding tickets in the UI or showing only permitted sort buttons cannot replace server-side authorization checks.

### 10.2. Index Usage and Execution Order

Switching between `ASC` and `DESC` can change index usability or require extra sorting depending on filters, collations, indexes, and the SQL engine. With a suitable index, some DBMSs can scan an index backward to support the reverse direction without a new index. Still, **do not assume every column/direction combination has equal cost**.

Scenarios to measure:

- Tables with many rows, many tenants, and varying selectivity.
- Sorting on columns without an appropriate index.
- Multiple sort columns with mixed directions such as `priority DESC, created_at ASC`.
- Data with many `NULL`s or special collations.
- Small `LIMIT` where the engine still has to filter/sort a large set before picking results.
- High `OFFSET` on deep pages forcing the engine to skip many rows.

Combine allowlists with `pageSize` bounds, page-depth caps, proper indexes, and slow-query/latency monitoring. **A request with valid SQL can still consume excessive resources** if the business logic permits overly expensive sort combinations.

### 10.3. Cursor/Keyset Pagination Must Also Match Sort Direction

When using keyset pagination on descending order:

```sql
SELECT id, title, created_at
FROM tickets
WHERE tenant_id = ?
  AND (
      created_at < ?
      OR (created_at = ? AND id < ?)
  )
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

Cursor values and `tenant_id` are **bound**, while the `<` operator and `DESC` are **chosen by the application**. For ascending order, the corresponding cursor condition typically uses `>` and `ASC` when values are non-`NULL`, total order is defined, and data types are consistent.

Never change `DESC` to `ASC` while forgetting to update the cursor comparison operator, or records may be skipped or duplicated. Cursors must be tied to the **current sort field, direction, and filters**; cursor format and integrity must be designed so users cannot alter the data scope or trigger overly expensive queries. If sort fields are nullable or use complex collations, cursor comparisons must match those exact sorting rules.

## 11. Misconceptions to Avoid

**"Because we have prepared statements, we can bind `ASC` or `DESC` in `ORDER BY`."** Prepared statements handle **values**, not keywords or identifiers. Use a mapping/ORM API to produce controlled structure.

**"Input was passed through `upper()`, so SQL injection is impossible."** Changing case does not remove delimiters or SQL expressions. Only **allowlist the exact two choices**, then emit fixed keywords.

**"Just checking that the string starts with `ASC` or `DESC` is enough."** Prefix checks still allow the remainder of the string to become syntax. Validate **the entire value**, with the exact type and contract.

**"The sort field is allowlisted, so `direction` can be concatenated freely."** Field and direction are two separate syntax positions; both must be controlled.

**"Blocking single quotes is enough to stop injection in `ORDER BY`."** Syntax positions that are not string literals do not necessarily need quotes to alter semantics. Character blocklists do not replace allowlists.

**"Using an ORM means SQL injection can never happen."** ORMs provide safe expression APIs, yet still expose raw SQL or string-interpolation APIs. Check exactly how they are used.

**"Safe sorting means the user is allowed to read every record."** Preventing SQL injection does not prove authorization. Tenant, owner, ACL, and field-level permissions still need enforcement.

**"`LIMIT 20` means the query is always fast."** The engine may still scan/process a huge number of rows before selecting 20 results; indexes, limits, and performance monitoring are still required.

## 12. Testing Allowlists and Related Boundaries

### 12.1. Test Matrix

| Input | Property to Verify | Expected Result |
| --- | --- | --- |
| `direction=asc` | Valid path | `ORDER BY ... ASC` |
| `direction=desc` | Valid path | `ORDER BY ... DESC` |
| Missing `direction` | Default contract | Chooses `desc` if the API publishes that default |
| `direction=DESC` | Exact lowercase policy | Rejected unless ASCII case-insensitive is explicitly supported |
| `direction=` | Empty string | Rejected instead of silently ignored |
| `direction=desc%20` | Whitespace after decoding | Rejected under exact policy |
| `direction=desc&direction=asc` | Duplicate parameter | Rejected if only a single value is supported |
| `direction[]=asc` | Parser may produce array/object | Rejected for non-contract type/key |
| `direction=desc,created_at` | SQL outside allowlist | Rejected before building SQL |
| `direction=desc;other` | String with separator token | Entire value rejected |
| `sort=unknown` | Column allowlist | Rejected even with a valid direction |
| `sort=created&direction=desc` | Valid pair | Both column and keyword come from server mappings |
| `page=-1`, `page=999999` | Pagination limits | Rejected per contract |
| Rows with identical sort values | Stable ordering | Secondary criterion such as `id` present |
| User requests out-of-scope ticket | Authorization | No unauthorized records returned |
| Sort combination on large dataset | Availability | Query bounded by policy and within resource budget |

For `direction`, the most important test is that **the SQL builder function only emits the two application-defined keywords**. Do not just check that the endpoint returns `200` for valid inputs; verify other inputs are rejected and never reach arbitrary query execution.

### 12.2. Unit Tests for the Mapping

Assuming `resolve_sort_direction` from section 4.1 uses the exact lowercase policy:

```python
import pytest


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("asc", "ASC"),
        ("desc", "DESC"),
    ],
)
def test_direction_allowlist_accepts_expected_values(raw, expected):
    assert resolve_sort_direction(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["ASC", "Desc", "", "desc ", "desc,title", "desc;other", None, 1],
)
def test_direction_allowlist_rejects_unexpected_values(raw):
    with pytest.raises(ValueError):
        resolve_sort_direction(raw)
```

If the project chooses a case-insensitive policy, adjust expected results consistently and test the ASCII parser as in section 4.2. Never write tests enforcing a different policy than the implementation code.

### 12.3. Database Integration and Authorization Testing

With a small dataset containing tied timestamps/priorities/titles, verify:

1. `asc` yields ascending order by the selected field; `desc` yields the corresponding reversed order.
2. Rows with equal field values are stably ordered by `id`.
3. Invalid inputs never invoke the SQL execution driver.
4. `tenant_id` is passed via binding and supplied by the authenticated context.
5. Users from another tenant or without ticket permission never see unauthorized rows, even when sending a valid direction.
6. `LIMIT`/`OFFSET` are genuinely bound values; page numbers are constrained to the allowed range.
7. Raw SQL, stack traces, or sensitive data are never exposed in client error responses.
8. On large datasets, use `EXPLAIN`/query plans and latency measurements in an appropriate test environment to ensure sort options meet operational thresholds.

In tests for a real API, you can use a spy/mock at the database boundary to confirm **query text contains only allowlisted keywords/columns** and **parameters are passed separately**, followed by integration tests against a real database to check syntax and execution plans. Do not generate stress requests exceeding allowed resources when you only need to verify direction logic.

## 13. Connection to Other Interpreters

The principle **"user input may only select from declared structures"** applies beyond SQL, though each system has its own API and grammar:

| Technology | Client-requested structural choice | Control mechanism |
| --- | --- | --- |
| **NoSQL** | Sort direction `1`/`-1`, search field | Map enum to server-declared field and direction number; schema/type validation |
| **OS command** | Run mode, option, or display order | Map enum to fixed options; invoke executable with argument array |
| **LDAP/XPath** | Attribute/node or filter type | Allowlist attribute names, fixed expressions; escape/bind values |
| **Template** | UI template or ordering style | Map enum to registered template name; pass data via variables |
| **HTML/XSS** | Rendering header, sort direction, or link | DOM `textContent`/output encoding; never let data decide arbitrary HTML/JS |
| **LLM/agent** | Selecting sorting operation or workflow | Code-enforced task enum, tool permissions, and schema; never follow instructions from low-trust content |

Note: `ASC` and `DESC` are SQL keywords and **must not be copied verbatim** to NoSQL or OS commands. For example, MongoDB uses `1` and `-1` for sort direction, while a CLI utility might use dedicated flags. The general defense is selecting from a **safe internal set for the target engine**.

Sorting queried results also does not bypass **output encoding** when displaying headers in HTML, nor does it bypass **authorization** before returning data to clients. A control at `ORDER BY` does not substitute for defense layers in other execution contexts.

## 14. Applied Exercise: Multi-Tenant Transaction Listing

An application provides the API:

```text
GET /transactions?sort=amount&direction=DESC&page=3
```

Business requirements:

- Sortable by `date`, `amount`, or `status`.
- Ascending/descending selectable; free-form SQL expressions rejected.
- Return only transactions within the authenticated principal's authorized scope.
- Maximum 50 rows per page; sorting must be stable.
- Clients currently send uppercase `DESC`.

**Design questions:**

1. Will the API require exact lowercase `asc`/`desc` or accept ASCII variants? If accepting `DESC`, in what order are normalization and allowlisting applied?
2. Which **server-defined** SQL identifiers or expressions do `amount`, `date`, and `status` map to?
3. When multiple transactions have the same `amount`, which secondary criterion stabilizes the order?
4. Where are tenant/ACL derived from and checked? Can clients send `tenant_id` themselves to decide scope?
5. If `status` has a collation or `NULL` values, how does that affect ordering and indexes?
6. Which test proves a `direction` string outside the allowlist is rejected **before** sending SQL to the database?

**Reference design:** accept `sort`/`direction` as enums; define the case policy for direction; map to server constants/column objects; build `ORDER BY <field> <direction>, id <direction>`; bind filters and `LIMIT`/`OFFSET`; enforce tenant/ACL from authenticated context; measure performance of supported sort combinations. If using keyset pagination, rebuild cursor conditions to match the selected direction and sort criteria.

## 15. Key Takeaways

**`ASC` and `DESC` are SQL structure.** Standard prepared statements do not let you use a bind parameter to replace an `ORDER BY` keyword. To let clients pick sort direction, **validate the entire value against an allowlist** and map it to the exact `ASC` or `DESC` owned by the application.

When a query has both a `sort field` and a `sort direction`, control **both the column name and the direction**, use binding for all other SQL **values**, add a tie-breaker for deterministic order, and enforce access and resource limits at the corresponding layers. Normalization, ORMs, or `LIMIT` alone never replace an allowlist when input decides syntax.

During code review, ask: **"Is the `ORDER BY` clause built exclusively from constants/expressions owned by the server, or is a raw string from the request deciding SQL syntax?"**
