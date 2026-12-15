# Column Name Allowlist: Controlling Column Names in Dynamic SQL Structure

> **Chapter:** Dynamic SQL Structure  
> **Lesson:** Column name allowlist  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — preventing injection when untrusted data is interpreted as commands, queries, or executable syntax. The module covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defenses. This lesson dives into the case where **SQL column names must be selected dynamically**.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why **column names are part of SQL syntax** and generally cannot be replaced with bind parameters like a value in `WHERE`.
2. Identify places where users can influence column names: `ORDER BY`, `SELECT`, `GROUP BY`, `UPDATE SET`, field-based search, and dynamic reports.
3. Design a **column name allowlist** mapping public business keys to fixed, server-controlled SQL identifiers or expressions.
4. Combine structural allowlists with **prepared statements** for values, validation, authorization checks, and resource limits.
5. Write tests proving inputs cannot alter SQL structure beyond declared choices while valid functionality continues to work.
6. Distinguish column name allowlists from identifier escaping/quoting, character regexes, and other security controls.

## 1. The Problem: SQL Has Structure Parts and Value Parts

Consider a feature that lists a tenant's orders, allowing sorting by creation date or total amount:

```sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC;
```

This query has two distinct categories:

- **Data:** `tenant_id` is a filter condition value. The value can be passed via a `?` placeholder or the driver's equivalent syntax.
- **SQL syntax:** `orders`, `tenant_id`, `created_at`, `DESC`, `ORDER BY` are the components that determine which query the DB executes and in what order.

An API may need users to choose `sort=created` or `sort=total`. If you take the raw `sort` string from the request and concatenate it into `ORDER BY`, the application grants the user control over **the structure of the SQL statement**, going beyond "choosing one of two sort modes".

A **column name allowlist** solves this exact situation: from an **allowed key** chosen by the client, the server itself decides the **actual SQL column name**.

## 2. Why Not Bind Column Names With Placeholders?

Prepared statements can bind **values**:

```sql
SELECT id, display_name
FROM customers
WHERE email = ?;
```

However, across many DBMSs/drivers, the following statement **does not mean** "sort by the column name sent in the parameter":

```sql
SELECT id, display_name
FROM customers
ORDER BY ?;
```

Here, the placeholder represents **a value expression**, not a column name substituted into SQL syntax by the parser. Depending on the DBMS, the query may be rejected or evaluated against a constant value for every row, leaving results unsorted by the intended field.

Similarly, do not use `?` or `$1` to replace table names, column identifiers, `ASC`/`DESC` keywords, or arbitrary syntax fragments. A driver is not a "text-replacement macro"; it enforces a boundary of **query structure vs. bound values**.

| Component | Nature | Appropriate Defense |
|---|---|---|
| `WHERE email = ?` | Comparison value | Bind parameter |
| `WHERE tenant_id = ?` | Tenant identifier value | Bind parameter + authorization check |
| `LIMIT ?` or `OFFSET ?` (when DBMS/driver supports it) | Numeric value | Type check, bounds, bind |
| `ORDER BY created_at` | Column identifier | Select column from server allowlist |
| `SELECT display_name, created_at` | Column list | Map each allowed field; limit data exposure |
| `UPDATE customers SET display_name = ?` | Column name and value | Allowlist column name, bind value |
| `ORDER BY ... ASC` | Sort direction keyword | Enum `asc/desc` mapped to constant `ASC/DESC` |
| `GROUP BY ...` | Grouping structure | Allowlist grouping field/expression names |
| Table, schema, or alias name | Identifier / data relation | Fixed list or trusted query builder; context-aware authorization |

**The inability to bind identifiers** is the reason an allowlist is needed—not a reason to fall back to arbitrary string concatenation.

## 3. Vulnerability Example: Concatenating Column Names From a URL

A Node.js API provides result sorting:

```http
GET /api/customers?sort=created&direction=desc HTTP/1.1
Host: example.test
```

Error-prone implementation:

```javascript
app.get("/api/customers", async (req, res) => {
  const sql =
    "SELECT id, display_name, created_at FROM customers " +
    "WHERE tenant_id = $1 ORDER BY " + req.query.sort +
    " " + req.query.direction;

  const result = await db.query(sql, [req.user.tenantId]);
  res.json(result.rows);
});
```

Even though `tenant_id` is bound with `$1`, both `sort` and `direction` are concatenated into SQL as text. A requester can supply a string that is not a single column name—for instance, an expression or a fragment of SQL syntax. When the DB parser receives the complete query, those two values can be interpreted as **structure**, not data.

This is SQL injection at a **dynamic identifier/keyword position**. Protecting part of `WHERE` does not automatically protect other positions.

A "patch" that only checks that `sort` consists of letters, numbers, and underscores still fails to express **which columns are actually allowed to be queried**. For example, `password_hash` can be a syntactically valid identifier, yet it must never be a client-selectable column in a customer listing endpoint.

## 4. Standard Solution: Map Public Keys to Fixed Columns

First define the API contract:

| Client Key | Allowed DB Column | Business Meaning |
|---|---|---|
| `name` | `display_name` | Sort by display name |
| `created` | `created_at` | Sort by creation time |
| `total` | `total_amount` | Sort by total amount |
| `direction=asc` | `ASC` | Ascending |
| `direction=desc` | `DESC` | Descending |

The name in the request **does not need to match** the column name in the DB. Separating these two layers both improves security and lets you change the schema without breaking the API contract.

### 4.1. Node.js + PostgreSQL Example

```javascript
const SORT_COLUMNS = Object.freeze({
  name: "display_name",
  created: "created_at",
  total: "total_amount"
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

function getAllowed(map, key) {
  return typeof key === "string" &&
         Object.prototype.hasOwnProperty.call(map, key)
    ? map[key]
    : undefined;
}

async function listOrders(db, tenantId, query) {
  const column = getAllowed(SORT_COLUMNS, query.sort);
  const direction = getAllowed(SORT_DIRECTIONS, query.direction);

  if (!column || !direction) {
    throw new Error("Unsupported sort parameters");
  }

  const sql =
    "SELECT id, display_name, created_at, total_amount " +
    "FROM orders WHERE tenant_id = $1 " +
    "ORDER BY " + column + " " + direction + ", id ASC " +
    "LIMIT $2";

  return db.query(sql, [tenantId, 100]);
}
```

In this example:

1. `query.sort` and `query.direction` are used solely as **lookup keys**.
2. The SQL receives only `column` and `direction` taken from **server-defined constants**.
3. `tenantId` and the row limit are bound as **values**.
4. `id ASC` acts as a secondary tie-breaker for stable pagination/ordering when two rows share the primary key value.

A real system must authenticate/authorize `tenantId` from a trusted login session rather than letting the caller specify a tenant. For this example, `display_name` is a column on `orders` under a **hypothetical schema**; real implementations must only use columns that exist in the target table or controlled expressions.

### 4.2. Why Check Own Keys of the Object?

JavaScript objects can carry inherited properties on their prototype. Checks like `if (key in SORT_COLUMNS)` can match names not directly declared in the mapping. Using `Object.prototype.hasOwnProperty.call` or a `Map` checks **strictly the configured choices**, avoiding reading properties outside the contract.

Do not treat `Object.freeze` by itself as an anti-injection mechanism; it only helps prevent mutating top-level values of that object in certain situations. The critical boundary is that **input must never become arbitrary SQL text**.

## 5. Python: Safe Approach With sqlite3

Example product listing supporting sorting by `name` or `newest`, ascending or descending:

```python
SORT_COLUMNS = {
    "name": "name",
    "newest": "created_at",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}

def list_products(conn, tenant_id, sort_key, direction, limit=50):
    column = SORT_COLUMNS.get(sort_key)
    order = SORT_DIRECTIONS.get(direction)

    if column is None or order is None:
        raise ValueError("Invalid sorting option")

    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid page size")

    sql = (
        "SELECT id, name, created_at FROM products "
        "WHERE tenant_id = ? "
        f"ORDER BY {column} {order}, id ASC LIMIT ?"
    )
    return conn.execute(sql, (tenant_id, limit)).fetchall()
```

The string `f"ORDER BY {column} {order}"` in this example does not insert raw input values into SQL: `column` and `order` are **constants selected from internal mappings**. This is fundamentally different from `f"ORDER BY {sort_key} {direction}"`.

Also note: `sqlite3` allows binding values with `?`, but **not** using `?` to represent a column name. With other drivers, placeholder syntax and `LIMIT` binding support may vary; consult the documentation of the driver in use.

### When Should You Use Fixed Queries?

If there are only two sort options and the query is simple, you can write **two separate SQL statements** and select the right one with a conditional branch. This avoids generating dynamic SQL and is easier to review. Allowlists are for cases that genuinely require dynamic structure—not a mandate to assemble SQL strings in every feature.

## 6. Identifier Quoting and Allowlists Are Not the Same Thing

Some libraries provide APIs to quote identifiers according to DBMS syntax, such as Psycopg's `sql.Identifier` (PostgreSQL), or equivalent methods in query builders. Identifier quoting ensures characters inside are **represented as an identifier** instead of breaking syntax.

However, the question **"is the column syntactically a valid identifier?"** is different from **"is the client allowed to select that column?"**

For example, suppose a schema has columns `email`, `internal_note`, and `password_hash`:

- A library can quote all three columns.
- Yet a customer listing API should only allow clients to select `email` or other **published** columns.
- If an application automatically quotes **any** column name requested by the sender, it may prevent syntax breakage while still letting clients run queries outside the contract, probe sensitive columns, or trigger expensive queries.

Rule: **allowlists decide structural authorization; identifier quoting represents that structure with valid syntax**. The two steps complement each other.

### Psycopg 3: Identifier Selected From an Allowlist

```python
from psycopg import sql

SORT_COLUMNS = {
    "name": "display_name",
    "created": "created_at",
}
SORT_DIRECTIONS = {
    "asc": sql.SQL("ASC"),
    "desc": sql.SQL("DESC"),
}

def list_customers(cur, tenant_id, sort_key, direction):
    column = SORT_COLUMNS.get(sort_key)
    order = SORT_DIRECTIONS.get(direction)

    if column is None or order is None:
        raise ValueError("Unsupported sorting option")

    statement = sql.SQL(
        "SELECT id, display_name FROM customers "
        "WHERE tenant_id = %s ORDER BY {} {} LIMIT %s"
    ).format(
        sql.Identifier(column),  # Identifier: allowed column.
        order                   # SQL keyword from constant mapping.
    )

    cur.execute(statement, (tenant_id, 100))
    return cur.fetchall()
```

In this example, `sql.Identifier` quotes identifiers per PostgreSQL rules; `sql.SQL("ASC")`/`sql.SQL("DESC")` are **pre-built in code**, not client text. `tenant_id` and `LIMIT` are bound with `%s` via the driver's mechanism.

Distinguish `sql.SQL(...)` from `sql.Identifier(...)` and `sql.Literal(...)`. Never pass user input directly to `sql.SQL(input)`: it represents **a SQL fragment**, not a safe structural filter.

## 7. Column Allowlists in `ORDER BY`: More Than One Column

### 7.1. Allowing Multiple Sort Criteria

An API may allow the client to send:

```json
{
  "sort": [
    {"field": "status", "direction": "asc"},
    {"field": "created", "direction": "desc"}
  ]
}
```

Do not concatenate raw field/direction strings into SQL. Instead:

1. Verify `sort` is an array with a bounded number of elements, e.g., 1–3.
2. Each element must be an object with exactly the expected fields.
3. Each `field` belongs to **that endpoint's** allowlist.
4. Each `direction` belongs to the `asc/desc` enum.
5. Convert each pair into a fragment **from server constants**.
6. Append a deterministic secondary criterion to break ties during pagination, e.g., `id ASC`.
7. Cap the number of criteria and complexity to avoid expensive queries.

If the same field is repeated multiple times, policy can either reject or deduplicate according to an explicit rule. Never call `sort.join(",")` directly on external data.

### 7.2. `NULLS FIRST`/`LAST`, Collation, and Sort Expressions

In PostgreSQL, `NULLS FIRST`/`NULLS LAST` and `COLLATE` are also query structure; if the API allows choosing them, map from an enum to predefined SQL constants.

A UI display column might require a fixed expression, for example:

```sql
ORDER BY LOWER(display_name) ASC
```

Here the mapping does not have to be **a single identifier**; it can be **a fixed, audited sort expression choice**:

```python
SORT_EXPRESSIONS = {
    "name": "LOWER(display_name)",
    "created": "created_at",
}
```

However, never take an expression from the client and treat it as a "column name". A code-defined SQL expression must be reviewed, bounded in performance cost, and ideally constructed via AST/query builder rather than free-form strings.

### 7.3. Stable Pagination

If multiple records share the same `created_at`, `ORDER BY created_at DESC` alone can leave the order among tied records unstable. When using `LIMIT`/`OFFSET` or keyset pagination, include a deterministic tie-breaker such as `id`, and ensure indexes, sort directions, and cursor logic align. This concerns **correctness and stability of results**, not SQLi prevention itself, though it affects API quality after fixing the vulnerability.

## 8. Dynamic `SELECT`: Column Names Are Also a Data Boundary

An export endpoint allows selecting fields:

```http
GET /api/customers/export?fields=id,name,created HTTP/1.1
Host: example.test
```

If the raw `fields` string is concatenated into `SELECT`, the client can influence query structure. Even if identifiers are properly escaped/quoted, the client can still select columns **not permitted for export** without an allowlist.

Node.js + PostgreSQL example:

```javascript
const EXPORT_COLUMNS = Object.freeze({
  id: "id",
  name: "display_name",
  created: "created_at"
});

function buildExportSql(fields) {
  if (!Array.isArray(fields) ||
      fields.length < 1 || fields.length > 3) {
    throw new Error("Invalid field selection");
  }

  const selected = [];
  const seen = new Set();

  for (const field of fields) {
    if (typeof field !== "string" || seen.has(field) ||
        !Object.prototype.hasOwnProperty.call(EXPORT_COLUMNS, field)) {
      throw new Error("Invalid or duplicated export field");
    }
    seen.add(field);
    selected.push(EXPORT_COLUMNS[field]);
  }

  const sql = "SELECT " + selected.join(", ") +
              " FROM customers WHERE tenant_id = $1";

  return sql;  // Call db.query(sql, [authorizedTenantId]).
}
```

`selected` only contains column names from an internal list. Yet data security further requires:

- The allowlist must be **narrowed by role/permission** if different roles have different export rights.
- Never expose internal columns or PII merely because the DB schema contains those columns.
- Only use `authorizedTenantId` from a trusted source, binding the tenant condition.
- Consider row limits, pagination, export rules, and **CSV/formula injection** risks when exporting data into spreadsheets. That is a different output sink **distinct from SQLi** and requires format-specific mitigations.

**Do not use `SELECT *` to avoid designing an allowlist** when a feature must restrict exposed data. It can leak newly added fields after schema changes and create privacy risks.

## 9. Dynamic `UPDATE`: Only Allow Modifying Editable Columns

A `PATCH` API may receive an object of fields to update:

```json
{
  "displayName": "Nguyễn An",
  "timezone": "Asia/Ho_Chi_Minh"
}
```

Common mistake: iterating over all keys from the body and generating SQL column names dynamically, allowing clients to request updates to `is_admin`, `tenant_id`, or unauthorized fields. This can cause **mass assignment**, and if keys are concatenated raw, also **SQL injection** at the column name position.

Allowlist-based handling pattern:

```javascript
const EDITABLE_COLUMNS = Object.freeze({
  displayName: "display_name",
  timezone: "timezone"
});

function buildProfileUpdate(changes, profileId, tenantId) {
  if (changes === null || typeof changes !== "object" ||
      Array.isArray(changes)) {
    throw new Error("Expected object");
  }

  const entries = Object.entries(changes);
  if (entries.length < 1 || entries.length > 2) {
    throw new Error("Invalid number of fields");
  }

  const assignments = [];
  const values = [];

  for (const [key, value] of entries) {
    if (!Object.prototype.hasOwnProperty.call(EDITABLE_COLUMNS, key)) {
      throw new Error("Unsupported field");
    }

    if (typeof value !== "string" || value.length > 100) {
      throw new Error("Invalid field value");
    }
    // In practice, dedicated validators are needed for displayName and timezone.
    values.push(value);
    assignments.push(
      EDITABLE_COLUMNS[key] + " = $" + values.length
    );
  }

  values.push(profileId, tenantId);
  const idParam = values.length - 1;
  const tenantParam = values.length;

  const sql =
    "UPDATE profiles SET " + assignments.join(", ") +
    " WHERE id = $" + idParam +
    " AND tenant_id = $" + tenantParam +
    " RETURNING id, display_name, timezone";

  return { sql, values };
}
```

The structural safety of this example relies on:

- Client keys are only looked up in `EDITABLE_COLUMNS`.
- The `SET` clause is built from constants and `$1`, `$2`, ... placeholders.
- All **update values** are bound.
- The `WHERE` clause receives validated/authorized ID/tenant from the caller, never raw SQL.
- Sensitive columns are absent from the allowed list and cannot be updated via this API.

In a real implementation, you must add **per-field schema validation**, record ownership checks, concurrency/versioning handling, and per-role edit policies. A syntactically valid column name does not imply the caller is authorized to modify it.

## 10. Dynamic `WHERE`/`GROUP BY`/`HAVING`: Both Column Names and Operators Must Be Controlled

`ORDER BY` is not the only place with dynamic identifiers. A report filter may receive:

```json
{
  "field": "total",
  "operator": "gte",
  "value": 1000
}
```

Instead of assembling a query from raw text, the application should map:

- `field="total"` → column `total_amount` from the **field allowlist**.
- `operator="gte"` → operator `>=` from the **operator allowlist**.
- `value=1000` → **bind parameter**, with type and range checks.
- `groupBy`, if present, → allowed grouping expression list, bounded in item count.

Python `sqlite3` example:

```python
FILTER_COLUMNS = {
    "total": "total_amount",
    "quantity": "quantity",
}
OPERATORS = {
    "eq": "=",
    "gte": ">=",
    "lte": "<=",
}

def filter_orders(conn, tenant_id, field, operator, value):
    column = FILTER_COLUMNS.get(field)
    op = OPERATORS.get(operator)

    if column is None or op is None:
        raise ValueError("Unsupported filter")
    if type(value) not in (int, float) or not 0 <= value <= 1_000_000:
        raise ValueError("Invalid filter value")

    sql = (
        "SELECT id, total_amount FROM orders "
        f"WHERE tenant_id = ? AND {column} {op} ?"
    )
    return conn.execute(sql, (tenant_id, value)).fetchall()
```

In real systems, each field may require different value types (integers, fixed-point currency, timestamps), different operator enums, and separate bounds. Do not rely on **a single generic numeric validator** for all field types.

With `GROUP BY`/`HAVING`, you must also verify aggregation correctness, permissions to view metrics, and query cost. A structural allowlist does not automatically prevent expensive queries, so bound complexity, execution time, and returned row counts.

## 11. Allowlists Must Be Context-Bound: There Is No "All Columns in the Database"

A design flaw is querying DB metadata to fetch **all valid column names** and treating every real column as allowed for any API. That only verifies the name exists—it **does not prove permission to choose the column**.

Each endpoint/use case needs its own allowlist:

| Use Case | Example Allowed Columns | Should Not Be Automatically Allowed |
|---|---|---|
| Customer list | `display_name`, `created_at` | `password_hash`, `internal_note` |
| Sales report | `total_amount`, `created_at` | Unrelated system columns |
| Profile update | `display_name`, `timezone` | `role`, `tenant_id`, `is_admin` |
| Public export | Fields published per export type | PII and internal columns |
| Field-based search | Indexed, searchable fields | Arbitrary expressions, security-sensitive or very costly columns |

There may be **multiple policy layers**: allowlists by endpoint, tenant service tier, role, and feature flag configuration. The effective policy must be the intersection of what is genuinely permitted.

Never let a client-controlled table name, schema, or tenant ID directly determine the data scope. If a multi-tenant system uses separate schemas or tables, map the authenticated tenant to a server-managed identifier and enforce appropriate structure/quoting. A `tenant_id` condition is bound when using shared tables; dynamic schema names require a dedicated policy.

## 12. Insufficient "Defenses"

### 12.1. Only Blocking Spaces, Quotes, or Semicolons

A column name like `internal_note` contains no special characters yet may still be outside the API's authorization scope. Character blocklists can miss unwanted SQL expressions or break legitimate functionality.

### 12.2. Using Only a Regex for Identifiers

The regex `^[A-Za-z_][A-Za-z0-9_]*$` checks a syntactic shape; it does not decide **whether that column is allowed**. A regex may be an additional check when an API must support internal admin-managed names, but **it never replaces a business allowlist**.

### 12.3. Quoting Arbitrary Identifiers From the Client

Proper quoting stops an identifier from breaking out of syntax, yet can still construct a query targeting an unauthorized column. **Identifier quoting ≠ authorization or allowlist**.

### 12.4. Trying to Use Placeholders Instead of Identifiers

`ORDER BY ?` may fail to sort by the intended column. Do not do that and conclude the query is safe and functionally correct. Choose structure on the server.

### 12.5. Parameterizing Only `WHERE`

`WHERE tenant_id = $1` is good, but `ORDER BY`, `GROUP BY`, `SELECT`, or `UPDATE SET` remains dangerous if raw input is concatenated.

### 12.6. Using an ORM While Still Passing Raw Order Strings

An ORM may offer safe query-builder APIs alongside raw/literal/unsafe APIs. Verify how columns and ordering are passed in your ORM rather than assuming "having an ORM prevents all SQLi".

### 12.7. Sharing an Overly Broad Allowlist

An "all columns in the table" allowlist can expose sensitive fields via `SELECT`/export or allow unauthorized `UPDATE`s. Design per feature, role, and specific schema.

## 13. ORMs and Query Builders: Prefer Structural Objects

Some ORMs let you reference columns via model/metadata objects instead of building SQL strings. For example, with SQLAlchemy 2.x, the server can map API keys to **code-defined column expressions**:

```python
from sqlalchemy import select, asc, desc

# Assumes Customer is a predefined ORM model.
SORT_FIELDS = {
    "name": Customer.display_name,
    "created": Customer.created_at,
}

def build_customer_query(tenant_id, sort_key, direction):
    column = SORT_FIELDS.get(sort_key)
    if column is None:
        raise ValueError("Unsupported sort field")

    if direction == "asc":
        ordering = asc(column)
    elif direction == "desc":
        ordering = desc(column)
    else:
        raise ValueError("Unsupported direction")

    return (
        select(Customer.id, Customer.display_name)
        .where(Customer.tenant_id == tenant_id)
        .order_by(ordering, Customer.id.asc())
        .limit(100)
    )
```

This is a conceptual example; the `Customer` model must be defined in the project. The query builder constructs an AST/SQL expression from **server-selected column objects**, while condition values are passed by the driver/ORM through the appropriate mechanism.

Avoid `text(sort_key)`, raw SQL, or `getattr(Model, user_input)` without an allowlist: those can unintentionally expose arbitrary attributes or expressions to queries.

**Risks remain beyond SQLi:** choosing columns with sensitive data, poor indexing, high query cost, or wrong tenant scope. ORMs help represent structure safely; permission policies are still enforced by the application.

## 14. Stored Procedures and Dynamic SQL Inside the Database

Dynamic SQL structure is not built solely in application code. A stored procedure might accept `sortColumn` or `fieldName` and assemble dynamic SQL internally:

```text
Application (bind input) -> Stored procedure
                                 |
                                 v
                        Builds dynamic SQL
                                 |
                                 v
                          Database executes
```

If the procedure concatenates a user-supplied column name directly into dynamic SQL, the risk still exists **inside the DB**, even though the application bound the parameters to the procedure call.

When modifying stored procedures:

1. Specify the exact supported fields; map public keys to fixed column names **inside the procedure or in a trusted layer**.
2. Use the DBMS's bind parameter mechanism for **values** inside dynamic SQL (e.g., parameterized execution APIs).
3. Quote identifiers using the DBMS mechanism when generating identifier names is truly necessary, without skipping the allowlist.
4. Restrict privileges of the procedure and calling account, ensuring out-of-scope schemas/tables are inaccessible.
5. Test with the exact DBMS/version and privileges used in production; dynamic SQL APIs differ across PostgreSQL, SQL Server, Oracle, MySQL, etc.

**Do not equate "calling a stored procedure with a prepared statement" with "every query inside the procedure is safe".** Review all the way to the final SQL sink.

## 15. Testing Column Name Allowlists

Tests must prove **only server-declared structures** can enter SQL. Both mapping unit tests, DB/ORM integration tests, and authorization/data-exposure tests are needed.

### 15.1. Baseline Test Matrix

| Input | Expected Result |
|---|---|
| `sort=name` | Selects `display_name` and returns properly sorted data |
| `sort=created` | Selects `created_at` properly |
| `sort=total` when not part of the current endpoint | Rejected per endpoint policy |
| `sort=password_hash` | Rejected even though the column exists |
| `sort=name DESC` | Rejected because it is not a declared key |
| `sort=name;...` | Rejected because it is not a declared key |
| `sort=__proto__` or `constructor` | Does not accidentally match inherited prototype properties from mapping object |
| `direction=asc` and `direction=desc` | Produces only fixed `ASC` or `DESC` keywords |
| Out-of-enum `direction` | Rejected, raw value never concatenated |
| `fields=[id,name]` | Exports only allowed columns |
| `fields=[id,internal_note]` | Rejects disallowed export column |
| `PATCH` with uneditable `role` or `tenantId` | Rejected, does not generate a `SET` clause for unauthorized fields |
| `WHERE` with a name containing quotes | Value is bound, does not alter syntax |
| Valid tenant ID that the caller lacks access to | Does not access another tenant's data |
| Valid sort field causing an expensive query | Bounded results, timeout, and appropriate index evaluation |

The notation `sort=name;...` illustrates testing a string **not in the allowlist**; there is no need to run destructive actions against real databases. Use authorized environments and test data.

### 15.2. Unit Tests for the Mapping (Node.js)

```javascript
const assert = require("node:assert/strict");

const SORT_COLUMNS = Object.freeze({
  name: "display_name",
  created: "created_at"
});

function columnFor(key) {
  if (typeof key !== "string" ||
      !Object.prototype.hasOwnProperty.call(SORT_COLUMNS, key)) {
    throw new Error("Unsupported sort");
  }
  return SORT_COLUMNS[key];
}

assert.equal(columnFor("name"), "display_name");
assert.equal(columnFor("created"), "created_at");

for (const bad of [
  "password_hash",
  "name DESC",
  "name; unexpected",
  "__proto__",
  "constructor",
  "",
  null
]) {
  assert.throws(() => columnFor(bad), /Unsupported sort/);
}
```

This test only proves **the mapping selects the right value**. Add integration tests against real queries to ensure every caller uses the mapping, `WHERE` values are bound, and only permitted columns are exported/sorted.

### 15.3. Testing Query Structure and Results

When testing at the repository layer, verify:

- Generated SQL **contains no raw input strings** in identifier positions; only fixed column names appear.
- Sensitive/multi-character values are passed through the bind array, never concatenated into query text.
- Sorting yields accurate and deterministic results on tied values using an appropriate tie-breaker.
- Queries do not leak columns outside policy, including in exports and JSON responses.
- Alternate call paths such as batch jobs, admin APIs, or webhooks do not bypass the allowlist.
- Column schema changes do not cause silent failures or make mappings point to wrong data.
- Performance impact of sorting/filtering on allowed columns is checked; indexes and page limits are appropriate.

Do not rely on testing a single "alphanumeric column" regex and declaring SQL injection prevented.

## 16. Case Study: User-Selectable Reporting API

### Context

An admin page displays orders, supports filtering by total amount, sorting by date, and choosing columns to export as CSV. The client sends:

```json
{
  "filter": {"field": "total", "op": "gte", "value": 500},
  "sort": {"field": "created", "direction": "desc"},
  "columns": ["id", "created", "total"]
}
```

### Flawed Initial Design

The backend concatenates `filter.field`, `sort.field`, and each item in `columns` directly into SQL. The `filter.value` parameter is bound, yet **dynamic identifiers remain client-controlled**. Callers can request fields outside the contract or supply unintended expression fragments where the DB parser treats them as syntax.

### Safer Design

- Separate three **role-scoped** allowlists: `FILTER_FIELDS`, `SORT_FIELDS`, and `EXPORT_FIELDS`. A column may be valid to filter on yet disallowed for export.
- `filter.op` maps from an `eq/gte/lte` enum to constant operators; validate type/bounds of `filter.value`, then bind the value.
- `sort.field` converts only into an existing column/expression; `direction` into `ASC` or `DESC`.
- `columns` is validated for allowed field names, count limits, and uniqueness; the `SELECT` structure takes only the selected permitted columns.
- Always enforce `tenant_id` or object permissions from the authenticated identity, binding the value.
- Define page sizes/result limits and tie-breaking order on equal values.
- When exporting CSV, handle cell content according to output policy (including formula injection risks if data may be interpreted by spreadsheets), which is a **separate sink** from SQL.

**Case Summary:** a single endpoint can contain several **distinct dynamic SQL structure positions**. You cannot secure only the sort field while forgetting projection, filter operators, or `UPDATE`. Every position requires an explicit contract and mapping.

## 17. Relation to Other Injection Types and Trust Boundaries

Column name allowlists are a clear example of a general principle: **untrusted data must not become syntax controlling an interpreter**.

- **SQL injection:** client-influenced column names/table names/operators/keywords need structural allowlists; values in `WHERE`/`UPDATE` must be bound.
- **NoSQL injection:** do not let clients define arbitrary operators or pipelines; use schemas/DSLs and build filter structures on the server.
- **OS command injection:** pick executables/operations from an allowlist and pass values via `argv` rather than concatenating shell commands.
- **LDAP/XPath injection:** keep filters/expressions controlled by the application; escape or bind values according to the respective grammar.
- **Template injection and XSS:** template source and HTML markup are structure evaluated by a parser; output data must be contextually encoded/sanitized.
- **Prompt injection:** untrusted text must not be granted authority to choose tools or policies; actions/schemas are enforced in server code.

A column name allowlist **does not** replace parameterization, output encoding, or authorization at other sinks. It is a **dynamic SQL structure** defense with a well-defined scope.

## 18. Review and Implementation Checklist

- [ ] All positions with dynamic columns have been identified: `ORDER BY`, `SELECT`, `UPDATE SET`, `WHERE`, `GROUP BY`, `HAVING`, and reporting queries.
- [ ] Requests may only choose **business keys**, never supply raw SQL fragments.
- [ ] Each key maps to a **fixed identifier/expression** defined and reviewed on the server.
- [ ] Mappings are restricted **by endpoint, operation, and authorization**, never automatically allowing every column in the schema.
- [ ] Not relying solely on identifier name regexes, character blocklists, or identifier quoting.
- [ ] Data values remain **bound via parameters**; dynamic identifiers are not replaced by semantically invalid placeholders.
- [ ] Dynamic `ASC/DESC` keywords, operators, collations, and `NULLS FIRST/LAST` are chosen from enums/constants.
- [ ] Multiple sort/projection fields have item-count limits, duplicate checks, and tie-breaker rules.
- [ ] Type/length/bounds validation and query resource controls are in place.
- [ ] Tenant/record permissions, exportable columns, and updatable fields are enforced; allowlists are not confused with authorization.
- [ ] ORMs/query builders do not receive raw client text; stored procedures and background jobs are reviewed at the actual SQL sink.
- [ ] Tests cover valid values, unknown keys, sensitive columns, prototype keys, invalid directions, and special-character data.
- [ ] Integration tests verify the actual SQL statement, bound values, results, and privilege boundaries.
- [ ] When schemas change, mappings/tests are intentionally updated and index/performance impact is measured.

## 19. Key Takeaways

A **column name allowlist** restricts which **column names or query expressions** external callers can select in dynamic SQL structure. Because column names belong to SQL syntax, many prepared statements **cannot bind column names with placeholders** like values. The solution is to **map client-supplied business keys to fixed server SQL structures**, while all data values use **parameter binding**.

A column name that is syntactically valid or exists in the database **is not necessarily permitted for use**. Columns must be controlled per endpoint, feature, and user role; meanwhile, test `SELECT`, `ORDER BY`, `WHERE`, `UPDATE`, and real stored procedures. The security boundary is formed by three things working together: **allowing selection only from predefined structures, passing values separately from syntax, and enforcing resource authorization**.
