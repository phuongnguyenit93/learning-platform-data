# Dynamic ORDER BY: Building Dynamic Sorting Without Opening Paths to SQL Injection

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why `ORDER BY` is part of **SQL structure** and why bind parameters cannot arbitrarily replace column names, expressions, or `ASC`/`DESC` keywords.
2. Design a sorting API contract built on **allowlisted** business keys, mapping to fixed SQL columns or expressions and validating sort direction separately.
3. Write safe queries supporting one or more sort keys, `NULLS FIRST/LAST`, filters, and pagination limits; ensure deterministic ordering when pagination requires it.
4. Recognize risks when using ORM raw SQL, receiving column names from the database or saved configs, or concatenating client data directly into `ORDER BY`.
5. Design tests verifying **correct ordering, correct authorization, and SQL invariance**, rather than merely checking HTTP status codes or special characters.

This lesson belongs to the **Dynamic SQL Structure** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module covers injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax, together with parameterization, output encoding, testing, and context-aware defenses. The direct topic here is **Dynamic ORDER BY** in SQL injection: letting users choose sort behavior while keeping authority over SQL syntax on the application side.

## 1. Why Do Applications Need Dynamic `ORDER BY`?

A product listing page might let users choose:

- **Newest:** sort by creation timestamp.
- **Name A–Z / Z–A:** sort by name.
- **Price low-to-high / high-to-low:** sort by price.
- **Best-selling:** sort by a system-computed ranking score.

From the user's perspective, these choices are just form values like `sortBy=name` and `direction=asc`. From SQL's perspective, they determine **which expression** appears after `ORDER BY` and **which sorting operator** is applied.

~~~sql
-- Sort by newest:
SELECT id, name, price
FROM products
WHERE tenant_id = $1
ORDER BY created_at DESC, id ASC;

-- Sort by name:
SELECT id, name, price
FROM products
WHERE tenant_id = $1
ORDER BY name ASC, id ASC;
~~~

The two SQL statements have **different structures** in `ORDER BY`. Varying query structure can be a legitimate product requirement. The security goal is permitting only developer-defined variants while keeping all **data values** routed through bind parameters.

## 2. Anatomy of `ORDER BY`

In SQL, a sort item can include an expression, a sort direction, and null-handling rules:

~~~sql
SELECT id, name, price
FROM products
ORDER BY price ASC NULLS LAST, id ASC;
~~~

In PostgreSQL, the example above has these parts:

| Component | Role | Permitted Source in the Application |
|---|---|---|
| `price` | Column or expression used as sort key | Selected from a server-defined allowlist |
| `ASC` / `DESC` | Ascending/descending direction | Selected from a fixed enum/constant |
| `NULLS FIRST` / `NULLS LAST` | Placement of `NULL` values | Selected by fixed policy or controlled enum |
| `, id ASC` | Secondary tie-breaker key | Hardcoded in source for stable ordering |

SQL may also support aliases, select-list ordinal numbers, collations, or functions in `ORDER BY`. Those features **must not be turned into free-form SQL inputs** when callers are only allowed to pick among a few sort modes.

### Trust Boundary

~~~mermaid
flowchart LR
    A["Client: sortBy, direction"] --> B["HTTP parser"]
    B --> C["Schema: type and enum"]
    C --> D["Allowlist: key -> fixed SQL expression"]
    D --> E["Query builder constructs ORDER BY"]
    F["Filter, tenant, limit values"] --> G["Bind parameters"]
    E --> H["SQL text"]
    G --> I["DB driver"]
    H --> I
    I --> J[("Database")]
~~~

The sort request originates from client-controlled input; **the mapping rules** are controlled on the server. The database receives code-generated SQL alongside separately bound values.

## 3. SQL Injection Vulnerability Example

The Node.js and PostgreSQL snippet below illustrates an unsafe pattern:

~~~javascript
// WRONG: sortBy and direction are sent by the client.
const sortBy = req.query.sortBy;
const direction = req.query.direction;

const sql =
  "SELECT id, name, price FROM products WHERE tenant_id = $1 " +
  "ORDER BY " + sortBy + " " + direction;

const result = await pool.query(sql, [req.auth.tenantId]);
~~~

The query binds `tenant_id`, yet **the entire `ORDER BY` clause** still accepts arbitrary strings. If `sortBy` contains an unintended SQL expression, the database can interpret it as query structure. Even when the database connection forbids multiple statements per call, injecting expressions or altering sort logic can still impact security and resources. Multi-statement restrictions must not be treated as a sufficient defense.

Beyond SQL injection, permitting sorting by arbitrary columns risks leaking information about internal fields, authorization flaws, or prohibitively expensive queries.

A common flawed fix:

~~~javascript
// Does not solve identifier selection.
const result = await pool.query(
  "SELECT id, name FROM products ORDER BY $1",
  [req.query.sortBy]
);
~~~

In PostgreSQL, `$1` represents an **expression value**; it does not turn the string `"name"` into the column identifier `name`. Such a query will not sort by the column the author expected, or may be rejected by the database depending on the case. Bind parameters replace **value** positions, not arbitrary SQL syntax.

## 4. Core Principle: Map Sort Keys to Trusted Constants

Instead of accepting a SQL column name, the API should accept a **business key** from a bounded set. For example:

~~~json
{
  "sortBy": "newest",
  "direction": "desc"
}
~~~

The application maps `newest` to `p.created_at`, `name` to `p.name`, and `price` to `p.price`. Users cannot submit a new SQL expression and force the server to use it.

### Node.js and PostgreSQL Example

~~~javascript
const SORT_COLUMNS = Object.freeze({
  newest: "p.created_at",
  name: "p.name",
  price: "p.price"
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

function buildProductQuery({
  tenantId,
  sortBy = "newest",
  direction = "desc",
  limit = 20,
  offset = 0
}) {
  if (
    typeof sortBy !== "string" ||
    !Object.prototype.hasOwnProperty.call(SORT_COLUMNS, sortBy)
  ) {
    throw new Error("Invalid sortBy");
  }
  if (
    typeof direction !== "string" ||
    !Object.prototype.hasOwnProperty.call(SORT_DIRECTIONS, direction)
  ) {
    throw new Error("Invalid direction");
  }
  if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
    throw new Error("Invalid limit");
  }
  if (!Number.isSafeInteger(offset) || offset < 0 || offset > 10000) {
    throw new Error("Invalid offset");
  }

  // Only interpolate constants chosen from static mappings.
  const column = SORT_COLUMNS[sortBy];
  const order = SORT_DIRECTIONS[direction];

  return {
    text:
      "SELECT p.id, p.name, p.price, p.created_at " +
      "FROM products AS p WHERE p.tenant_id = $1 " +
      "ORDER BY " + column + " " + order +
      " NULLS LAST, p.id ASC " +
      "LIMIT $2 OFFSET $3",
    values: [tenantId, limit, offset]
  };
}

const query = buildProductQuery({
  tenantId: req.auth.tenantId,
  sortBy: req.query.sortBy ?? "newest",
  direction: req.query.direction ?? "desc",
  limit: 20,
  offset: 0
});

const result = await pool.query(query);
~~~

Here, `column` and `order` are strictly **constants decided by source code**. The data values `tenantId`, `limit`, and `offset` are bound separately. Expressions inside `ORDER BY` never receive arbitrary SQL content from the request.

Details to note:

1. `Object.prototype.hasOwnProperty.call` ensures only **own keys** of the mapping are accepted, rejecting prototype-inherited names like `constructor`.
2. `sortBy` and `direction` must be strings; arrays, objects, and empty strings are rejected if outside the schema.
3. `NULLS LAST` is PostgreSQL syntax fixed by the application in this example. To support other databases, explicitly define their null syntax and behavior.
4. `p.id ASC` adds a **tie-breaker** when multiple products share the same name, price, or creation time. `id` must be unique within the result set.
5. `tenantId` must originate from an authenticated session/account, never from a hidden form field. Binding prevents injection; authorization is an independent step.
6. `limit` and `offset` bounds serve as resource controls. For many queries, large offsets are costly; do not rely solely on the example's bounds.

### Supporting Default Directions Per Key

A clean design defines each sort option as a fixed `column` and `defaultDirection` pair. For instance, `newest` defaults to `DESC`, while `name` defaults to `ASC`. Avoid applying one implicit rule that causes a UI labeled "Newest" to execute `created_at ASC`.

~~~javascript
const SORT_OPTIONS = Object.freeze({
  newest: { column: "p.created_at", defaultDirection: "DESC" },
  name: { column: "p.name", defaultDirection: "ASC" },
  price: { column: "p.price", defaultDirection: "ASC" }
});

function resolveSortOption(sortKey) {
  if (!Object.prototype.hasOwnProperty.call(SORT_OPTIONS, sortKey)) {
    throw new Error("Unknown sort option");
  }
  return SORT_OPTIONS[sortKey];
}
~~~

The default is decided by code; if the API allows reversing direction, `ASC` or `DESC` must still be checked against a separate allowlist.

## 5. Why Is Identifier Quoting Not Enough?

Some libraries provide identifier-quoting functions, such as double-quoting column names in PostgreSQL. Proper quoting keeps a string in the role of an identifier, yet does not determine **whether the user is authorized to choose that identifier**.

For example, a feature that quotes and accepts any column name from the client can leak sensitive columns via sort order or enable queries outside the intended feature scope. Quoting also cannot turn an arbitrary SQL expression into a controlled business option.

When only three options (`newest`, `name`, `price`) are supported, the simplest and most reviewable approach is **a business-key allowlist**. If business logic requires dynamic column names from trusted metadata, use the library's identifier API and verify column access permissions; the dynamic SQL still constitutes a structural change.

## 6. Sorting by Multiple Fields

An admin table may allow multi-level sorting: priority by status, then creation date. The request might look like:

~~~json
{
  "sort": [
    { "field": "status", "direction": "asc" },
    { "field": "newest", "direction": "desc" }
  ]
}
~~~

Do not concatenate this array using verbatim `field` and `direction` strings. Bound **list length**, **allowed fields**, **sort direction**, **duplicate keys**, and **fields restricted to specific permissions**.

~~~javascript
const MULTI_SORT_COLUMNS = Object.freeze({
  status: "p.status",
  newest: "p.created_at",
  name: "p.name",
  price: "p.price"
});

const MULTI_SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

function buildOrderBy(sortList) {
  if (
    !Array.isArray(sortList) ||
    sortList.length < 1 ||
    sortList.length > 3
  ) {
    throw new Error("Invalid sort list");
  }

  const fieldsSeen = new Set();
  const parts = [];

  for (const item of sortList) {
    if (
      item === null ||
      typeof item !== "object" ||
      Array.isArray(item)
    ) {
      throw new Error("Invalid sort item");
    }
    const keys = Object.keys(item);
    if (
      keys.length !== 2 ||
      !keys.includes("field") ||
      !keys.includes("direction")
    ) {
      throw new Error("Unknown sort property");
    }

    const { field, direction } = item;
    if (
      typeof field !== "string" ||
      !Object.prototype.hasOwnProperty.call(MULTI_SORT_COLUMNS, field) ||
      typeof direction !== "string" ||
      !Object.prototype.hasOwnProperty.call(MULTI_SORT_DIRECTIONS, direction) ||
      fieldsSeen.has(field)
    ) {
      throw new Error("Unsupported or duplicate sort");
    }

    fieldsSeen.add(field);
    parts.push(
      MULTI_SORT_COLUMNS[field] + " " +
      MULTI_SORT_DIRECTIONS[direction] + " NULLS LAST"
    );
  }

  // id is never client-chosen; always the unique secondary key.
  parts.push("p.id ASC");
  return "ORDER BY " + parts.join(", ");
}
~~~

Once the function returns an `ORDER BY` built solely from static syntax, it can be passed into the server's query builder. Values in `WHERE`, `LIMIT`, and `OFFSET` must still be bound. For public APIs, it is best to also apply dedicated schema validation before calling the function to reject unexpected nested objects or arrays.

If individual sort keys carry distinct policies—for instance, a field only permitted in financial reports—enforce **sort-key authorization** rather than checking only against a global allowlist.

## 7. Tie-Breakers: Why Does Stable Ordering Matter?

SQL **does not guarantee ordering among rows that share identical values across all `ORDER BY` expressions**. Suppose 200 products cost 100,000; `ORDER BY price ASC` does not dictate which product comes first within that equal-price group.

With pagination:

~~~sql
SELECT id, name, price
FROM products
WHERE tenant_id = $1
ORDER BY price ASC
LIMIT 20 OFFSET 20;
~~~

When many products share the same price, query-plan changes or data churn can shift rows across page boundaries. This can result in duplicate or skipped items when users paginate.

Adding a unique key:

~~~sql
SELECT id, name, price
FROM products
WHERE tenant_id = $1
ORDER BY price ASC NULLS LAST, id ASC
LIMIT $2 OFFSET $3;
~~~

Here, `id` serves as a **tie-breaker** to establish deterministic ordering within a given data snapshot. However, if rows change between requests, `OFFSET` can still drift. For write-heavy tables, consider **keyset/cursor pagination**, appropriate snapshot/transaction semantics, and handling inserted, deleted, or updated rows.

### Notes on Using Keyset Pagination

If the order is `created_at DESC, id DESC` and both columns are `NOT NULL`, the next-page query can use the last row's pair of values from the current page:

~~~sql
SELECT id, name, created_at
FROM products
WHERE tenant_id = $1
  AND (created_at, id) < ($2, $3)
ORDER BY created_at DESC, id DESC
LIMIT $4;
~~~

The tuple comparison here fits **two descending, non-NULL keys** in PostgreSQL. With mixed directions, `NULLS FIRST/LAST`, special collations, or mutable sort keys, the cursor predicate must be reconstructed with matching semantics rather than copied mechanically. Cursors should carry validated sort values, stay bound to the active filters/user, and be tamper-resistant when security requires it.

## 8. `NULLS FIRST/LAST`: Null Placement Policy Is Also Syntax

Suppose some products do not have a published price (`price IS NULL`). In PostgreSQL, default ordering puts `NULL`s **last for `ASC`** and **first for `DESC`**, unless `NULLS FIRST/LAST` is declared.

If the UI always wants unpriced items at the bottom, the query must state this explicitly:

~~~sql
ORDER BY price ASC NULLS LAST, id ASC
ORDER BY price DESC NULLS LAST, id ASC
~~~

Syntax and default `NULL` ordering vary across DBMSs. If an API lets users choose null placement, restrict it via an enum or constant mapping, such as `last → NULLS LAST`, `first → NULLS FIRST`. Never concatenate raw `req.query.nulls` into SQL.

Another option is a server-defined `CASE WHEN price IS NULL THEN ...` expression. However, evaluate its cost, index usability, and behavior across data types.

## 9. Sort Expressions, Collations, and Aliases

Not every sort option maps to a simple column name. You might need:

~~~sql
-- Case-insensitive name sorting via a fixed expression:
ORDER BY lower(name) ASC, id ASC;

-- Sorting by a computed score in the query:
SELECT id, name, (views * 2 + sales * 3) AS popularity_score
FROM products
ORDER BY popularity_score DESC, id ASC;
~~~

When supporting such options, map API keys to **pre-written code expressions**, such as `nameInsensitive → lower(p.name)` or `popular → popularity_score`. Never accept an `expression` field to inject arbitrary SQL.

Design considerations to clarify:

- **Collation:** alphabetical order can depend on locale and database settings. If the application supports locales, permit only a preconfigured, controlled set of collations; never bind a collation name as a value expecting it to act as syntax.
- **Alias:** alias names may only be selected inside code-generated queries; ensure the alias exists in the right scope.
- **Expensive expressions:** sorting by complex functions can prevent the database from using regular indexes; consider expression indexes or precomputed columns.
- **Sensitive values:** never let users sort by a column they lack permission to read merely because the column exists.
- **Portability:** `NULLS LAST`, collations, alias handling, and function behavior vary across SQL dialects.

If a system supports multiple dialects, use a query builder/ORM capable of emitting dialect-appropriate structures rather than concatenating one engine's string syntax across all backends.

## 10. SQLAlchemy Example: Using Column Expressions Instead of Raw SQL Concatenation

SQLAlchemy can construct `ORDER BY` expressions from application-controlled column objects. Python example (SQLAlchemy Core):

~~~python
from sqlalchemy import (
    create_engine, MetaData, Table, Column,
    Integer, String, Numeric, DateTime, select
)

metadata = MetaData()
products = Table(
    "products",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("tenant_id", Integer),
    Column("name", String),
    Column("price", Numeric),
    Column("created_at", DateTime),
)

SORT_COLUMNS = {
    "newest": products.c.created_at,
    "name": products.c.name,
    "price": products.c.price,
}

def make_statement(tenant_id, sort_key, direction):
    if sort_key not in SORT_COLUMNS:
        raise ValueError("Invalid sort key")
    if direction not in ("asc", "desc"):
        raise ValueError("Invalid direction")

    column = SORT_COLUMNS[sort_key]
    ordered = column.asc() if direction == "asc" else column.desc()

    # NULLS LAST requires dialect support.
    return (
        select(products.c.id, products.c.name, products.c.price)
        .where(products.c.tenant_id == tenant_id)
        .order_by(ordered.nulls_last(), products.c.id.asc())
        .limit(20)
    )
~~~

The safety point is that `SORT_COLUMNS` holds **predefined column objects**, and `.asc()` / `.desc()` are called after enum validation. SQLAlchemy handles compiling expressions and binding filter values. Never replace this with `text(request.query["orderBy"])`, `literal_column(untrusted_input)`, or APIs accepting raw SQL fragments.

Verify date types, indexes, library version, and the project's actual dialect. When sort keys require authorization, determine the allowlist per endpoint/role before building the statement.

## 11. Java Example With JDBC `PreparedStatement`

JDBC `PreparedStatement` uses `?` to bind values, not column names or `ASC`/`DESC` keywords. Therefore, for `ORDER BY`, developers can select the column and direction from enums:

~~~java
enum SortField {
    NEWEST("created_at"),
    NAME("name"),
    PRICE("price");

    final String sqlColumn;
    SortField(String sqlColumn) {
        this.sqlColumn = sqlColumn;
    }
}

enum SortDirection {
    ASC, DESC
}

// field and direction have been parsed/validated into enums.
String sql = "SELECT id, name, price FROM products " +
    "WHERE tenant_id = ? ORDER BY " +
    field.sqlColumn + " " + direction.name() +
    " NULLS LAST, id ASC";

try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setLong(1, authenticatedTenantId);
    try (ResultSet rs = stmt.executeQuery()) {
        while (rs.next()) {
            // Read result data.
        }
    }
}
~~~

This example uses `NULLS LAST` syntax compatible with PostgreSQL; other databases may require an equivalent approach. `field` and `direction` must be enums parsed on the server from valid options; never assign arbitrary client SQL strings to them.

## 12. Can You Keep SQL Completely Fixed Using `CASE` and Bind the Sort Key?

In some situations, `CASE` can select an **expression value** from multiple pre-written columns:

~~~sql
-- PostgreSQL: two optional keys with separate return types kept distinct.
SELECT id, name, created_at
FROM products
WHERE tenant_id = $1
ORDER BY
  CASE WHEN $2 = 'name' THEN name END ASC NULLS LAST,
  CASE WHEN $2 = 'newest' THEN created_at END DESC NULLS LAST,
  id ASC;
~~~

In this example, `$2` is a bound enum value; both `name` and `created_at` are baked into fixed SQL. This can be useful when there are few options and fixed directions. However:

- `CASE` chooses **the value to sort by**; it cannot substitute an arbitrary column name via a bind parameter.
- Every branch within a single `CASE` expression must have compatible types per database rules; do not mix strings and timestamps carelessly.
- Supporting dynamic `ASC`/`DESC` as well requires separate fixed expressions or extra `CASE` branches, making queries verbose and hard to maintain.
- This pattern can hinder index utilization for `ORDER BY` compared to dedicated queries; inspect execution plans on large datasets.
- `$2` still needs allowlist validation and a tie-breaker.

In most APIs with several sort choices, **an allowlist of SQL expressions** or **ORM column expressions** produces clearer code and better performance control. `CASE` is a conditional technique, not a reason to skip validation.

## 13. `WHERE`, `LIMIT`, and `OFFSET`: Binding the Right Positions

Sorting commonly accompanies filtering and pagination. In PostgreSQL, values in `WHERE`, `LIMIT`, and `OFFSET` can be bound; validate types and ranges before use:

~~~javascript
const status = req.query.status;
if (typeof status !== "string" || !["active", "archived"].includes(status)) {
  return res.status(400).json({ error: "Invalid status" });
}

const limit = 20;  // Limit decided or validated by backend.
const offset = 0;

const query = {
  text:
    "SELECT p.id, p.name FROM products AS p " +
    "WHERE p.tenant_id = $1 AND p.status = $2 " +
    "ORDER BY p.created_at DESC, p.id ASC " +
    "LIMIT $3 OFFSET $4",
  values: [req.auth.tenantId, status, limit, offset]
};

const rows = await pool.query(query);
~~~

Never insert `req.query.limit` as raw SQL. When parsing from a query string, convert strings to numbers strictly, rejecting `NaN`, negative numbers, decimals, oversized values, or out-of-contract inputs. Having `LIMIT` bound does not prevent overly expensive queries if unbounded values are accepted.

Across different DBMSs, pagination syntax and bindability vary; never port a PostgreSQL pattern to another dialect without verifying.

## 14. Data From the Database and Saved Report Configurations

A form may store sort preferences in the database:

~~~json
{
  "sortBy": "price",
  "direction": "desc"
}
~~~

When a job reads the record back, **the values are still data**. Never take `savedReport.sortBy` and `savedReport.direction` and concatenate them directly into SQL on the assumption that data comes from an internal database.

**Second-order injection** arises when external data stored at time A becomes syntax inside a SQL statement at time B. The job should re-apply the allowlist mapping against the current schema, verify resource permissions, and bind all other values.

~~~javascript
// Example: data read from DB must still be validated.
const query = buildProductQuery({
  tenantId: jobTenantId,              // Authenticated job context.
  sortBy: savedReport.sortBy,
  direction: savedReport.direction,
  limit: 50,
  offset: 0
});

await pool.query(query);
~~~

If multiple report-configuration versions exist, migrate old data under an explicit schema. Never pull a column name from an old configuration and assume it remains permitted in current queries.

## 15. Alternate Encoding and Input Validation

Clients may submit sort names via URL queries, JSON, forms, or partner APIs. For example, `sortBy=%6Eame` in a URL-encoded query can be decoded by the parser into `name`. Applying the allowlist **after valid parsing** checks the exact value the application actually uses.

Key precautions:

- Never URL-decode a second time after the framework has parsed parameters; double decoding can change meaning across layers.
- Accept only scalar strings for `sortBy` and `direction`; arrays, objects, or duplicate fields need clear parser/schema policies.
- Avoid ambiguous trimming/lowercasing unless specified in the contract; if casing is allowed, normalize once before checking the allowlist.
- Never accept identifiers from raw JSON objects, arbitrary configs, or filter DSLs without mapping back to static syntax.
- Parameterize `WHERE` values even after validation; validation never replaces SQL binding.

Strings like `"constructor"`, `"__proto__"`, or an object in place of a string can trigger bugs in loose mapping lookups. Checking exact types and own properties, or using a `Map` with defined keys, ensures consistent handling.

## 16. Authorization and Performance in Dynamic `ORDER BY`

### Authorization

When an API permits `sortBy`, it lets users choose **which attribute is used in comparisons**. Even if a column is not returned in the output, observing row order can reveal correlated information about internal fields. Therefore:

1. Permit only fields genuinely required by the feature and the caller's role.
2. Always constrain the tenant or authorized resource scope in `WHERE`.
3. Never expose internal SQL expressions or field names as public APIs.
4. In multi-tenant queries or joined tables, use qualified column names like `p.created_at` to avoid ambiguity; enforce permissions on every necessary join.

### Performance

`ORDER BY` may force the database to sort a large set of rows. Depending on filters, indexes, collations, and expressions, the database may or may not be able to use an index to avoid an expensive sort.

Common query pattern:

~~~sql
SELECT id, name, created_at
FROM products
WHERE tenant_id = $1
ORDER BY created_at DESC, id ASC
LIMIT $2;
~~~

An index worth considering for this pattern (PostgreSQL):

~~~sql
CREATE INDEX idx_products_tenant_created_id
ON products (tenant_id, created_at DESC, id ASC);
~~~

This is **a suggestion to test against real data**, not a guarantee that the index will always be used or improve performance. Queries sorting by `lower(name)` or `price` may need different indexes, and creating too many indexes increases write overhead.

When evaluating performance, use `EXPLAIN` or `EXPLAIN ANALYZE` in a test environment with representative datasets; inspect Sort, Index Scan, row counts, timing, and memory. In PostgreSQL, `EXPLAIN ANALYZE` **executes** the query, so use it only on appropriate operations in authorized environments.

## 17. Testing Dynamic `ORDER BY`

Do not merely check that the server returns HTTP 200. An API can return 200 while sorting incorrectly due to `ORDER BY $1` using a literal, or appear right on a handful of records until ties occur.

| Test Case | Input | Expected Result |
|---|---|---|
| Default key | `sortBy` omitted | Uses `created_at DESC` per contract |
| Sort by name | `sortBy=name&direction=asc` | Column `p.name`, direction `ASC`, tie-breaker `p.id` |
| Sort by price | `price` + `desc` | Correct descending price and NULL policy |
| Nonexistent key | `sortBy=private_note` | Rejected; string never enters SQL |
| String with SQL syntax | `sortBy` containing parentheses/operators | Rejected as outside allowlist |
| Invalid direction | `direction=descending` | Rejected, raw input not concatenated |
| Wrong type | `sortBy` as array/object/null | Rejected by schema |
| Duplicate key | Sending two `sortBy` values | Parser/schema handles under deterministic policy |
| Prototype key | `sortBy=constructor` | Rejects keys outside the mapping |
| Multiple sort keys | Valid list of 1–3 keys | Preserves priority order, appends `id` tie-breaker |
| Repeated sort key | Two `name` items | Rejected or normalized per contract |
| NULL | Sort values containing `NULL` | Ordered per defined `NULLS LAST` |
| Tied prices | Multiple products with identical price | Distinguished by `id`, no order drift within the same snapshot |
| Pagination | Consecutive pages | No duplicates/skips on a fixed dataset with unique ordering |
| Cross-tenant | Identical names/prices in two tenants | Returns only authorized rows |
| Stored preference | Reading sort config from DB | Still passes through allowlist before building SQL |
| Encoded input | `sortBy=%6Eame` in URL query | Parsed to `name`, validated consistently against allowlist |
| Expensive query | Oversized limit/offset values | Rejected or capped per contract |

### Unit Tests for the Query Builder

Example using `node:test`, assuming `buildProductQuery` is exported by the module under test:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("maps allowed sort key to fixed SQL fragment", () => {
  const query = buildProductQuery({
    tenantId: 42,
    sortBy: "name",
    direction: "asc",
    limit: 10,
    offset: 0
  });

  assert.match(query.text, /ORDER BY p\.name ASC NULLS LAST, p\.id ASC/);
  assert.match(query.text, /p\.tenant_id = \$1/);
  assert.deepEqual(query.values, [42, 10, 0]);
});

test("rejects arbitrary SQL expression in sortBy", () => {
  assert.throws(
    () => buildProductQuery({
      tenantId: 42,
      sortBy: "lower(p.name)",
      direction: "asc"
    }),
    /Invalid sortBy/
  );
});

test("rejects inherited object property names", () => {
  assert.throws(
    () => buildProductQuery({
      tenantId: 42,
      sortBy: "constructor",
      direction: "asc"
    }),
    /Invalid sortBy/
  );
});

test("rejects unsupported direction", () => {
  assert.throws(
    () => buildProductQuery({
      tenantId: 42,
      sortBy: "price",
      direction: "sideways"
    }),
    /Invalid direction/
  );
});

test("rejects excessive pagination", () => {
  assert.throws(
    () => buildProductQuery({
      tenantId: 42,
      sortBy: "newest",
      direction: "desc",
      limit: 100000
    }),
    /Invalid limit/
  );
});
~~~

Unit tests only check the **query builder** contract. Integration tests need a test database and intentionally crafted data: two records with the same name, multiple `NULL` prices, equal prices, two distinct tenants, and at least several pages of results. When sorting by name, DB collation may differ from UI alphabetical rules; expected results must match the database configuration or defined policy.

### Verifying End-to-End Behavior

Verify that:

1. Code-generated SQL text contains only allowlisted columns, directions, and expressions.
2. The bind array holds the exact tenant, filter values, and pagination parameters.
3. Results follow the expected direction and `NULL` policy; the tie-breaker works.
4. Sort selections cannot be used to read cross-tenant data or execute out-of-scope queries.
5. Jobs re-running saved report configs never create SQL fragments from external data.

## 18. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| `ORDER BY " + req.query.sortBy` | Client string interpreted as SQL | Map business key to fixed column |
| `ORDER BY $1` with column name value | Does not select intended identifier | Allowlist or ORM column expression |
| Only escaping quotes in `sortBy` | Does not address `ORDER BY` expression syntax | Never insert raw input into SQL |
| Allowlisting column only, concatenating `direction` | Direction remains an arbitrary syntax vector | Validate `ASC`/`DESC` separately |
| Allowlisting at root while accepting arbitrary nested sort arrays | Misses objects, duplicates, excessive keys | Recursive schema and length limits |
| Permitting all columns because identifiers are quoted | Expands feature beyond permissions and may leak data signals | Per-endpoint/role allowlist |
| Using `ORDER BY price` when paginating many equal prices | Order is not fully deterministic | Add unique tie-breaker key |
| Concatenating sort preferences loaded from database | Second-order injection | Re-validate/allowlist at use time |
| Omitting `NULL` ordering policy | Unexpected or DBMS-dependent results | Explicit dialect-appropriate `NULL` policy |
| Sorting on overly expensive expressions | Slow queries, abuse vector | Allow only necessary expressions; indexes, quotas, limits |
| Letting clients pass arbitrary `collation` | Data turns into syntax or unintended comparison rules | Static, tested set of collations |

## 19. Case Exercise

A transaction management application provides the API:

~~~http
GET /transactions?sortBy=amount&direction=desc&pageSize=25
~~~

The database has columns `id`, `tenant_id`, `created_at`, `amount`, `status`, and `internal_risk_score`. Standard users may only sort by `created_at`, `amount`, and `status`; staff with appropriate permissions may additionally sort by `internal_risk_score`.

Design:

1. Input schema: `sort` key and `direction` as enums, `pageSize` integer in 1–100, request structure rejecting unexpected arrays/objects.
2. Role-scoped allowlists: regular users cannot select `internal_risk_score`; appropriately authorized admins can select it via a dedicated business key.
3. Query builder: map keys to fixed SQL columns; bind `tenantId` and `pageSize`; never accept raw identifiers.
4. `NULL` and tie-breaker rules: `ORDER BY amount DESC NULLS LAST, id ASC` when sorting by amount.
5. Testing: equal amounts, multiple `NULL` rows, cross-tenant requests, sort keys resembling SQL expressions, and admin-only sort fields.
6. Performance: inspect query plans for the three common sorts, large datasets, and pagination strategy as offset grows deep.

Then extend the API to two sort keys. Explicitly define priority order, key count limits, duplicate handling, and how a unique tie-breaker is emitted. Never let users submit a full `ORDER BY` fragment themselves.

## 20. Self-Check Questions

1. Why does parameter binding for `WHERE` not protect `ORDER BY` if `ORDER BY` still concatenates request strings?
2. Why is `ORDER BY $1` with parameter `"name"` not equivalent to `ORDER BY name`?
3. Distinguish an API key `"newest"` from the SQL column name `p.created_at`. Which component decides the mapping?
4. Why must `direction` be validated separately even when `sortBy` is already allowlisted?
5. When `price` has many `NULL`s, what choice is needed for consistent UI behavior?
6. When many rows share the same price, how does adding `id` as a tie-breaker improve pagination, and what problem does it not solve?
7. Why do sort keys read from saved configurations in the database still need re-validation?
8. Why does proper identifier quoting still fail to replace restricting which columns a user is authorized to pick?
9. In SQLAlchemy, how does using column expressions differ from passing client-controlled text SQL fragments?
10. How can `CASE` in `ORDER BY` use bound values, and what are its data-type and performance limitations?
11. When might sorting by `lower(name)` require a different index than sorting by `name`?
12. What integration test proves a query avoids SQL injection, sorts tied rows accurately, and enforces tenant scope?

## Conclusion

**Dynamic `ORDER BY`** is a valid requirement that touches **executable SQL structure**. Bind parameters cannot turn an arbitrary string into a column name or sort direction. Accept business keys, validate schemas and permissions, map through an allowlist to code-defined SQL columns/expressions, and use bind parameters for **values** in filters and pagination. With multiple keys or nullable data, define explicit ordering, tie-breakers, and semantics. Testing should inspect constructed SQL, bound data, sort results, access control, performance, and reused stored data flows.
