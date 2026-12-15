# Dynamic LIMIT: Safely Limiting SQL Row Counts With User-Provided Values

> **Chapter:** Dynamic SQL Structure  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** Dynamic LIMIT – how to let clients choose the number of results without turning input into SQL syntax, opening unbounded queries, or introducing authorization or pagination bugs.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what `LIMIT` is, and distinguish **the row-limit value** from **application-decided SQL structure**.
2. Use **bind parameters / prepared statements** for the `LIMIT` value in dialects that support it rather than concatenating raw input into SQL strings.
3. Define defaults, maximum thresholds, integer and positive/non-negative checks, and properly handle `null`, empty strings, oversized values, and duplicate inputs.
4. Combine `LIMIT` with stable `ORDER BY`, bounded `OFFSET`, or **keyset/cursor pagination** for large datasets.
5. Recognize differences across PostgreSQL, MySQL, SQLite, and SQL Server; never blindly copy one database's syntax to another.
6. Design security and performance tests confirming clients cannot alter query structure, fetch unauthorized data, or cause excessive load.

## 1. What Is `LIMIT` and Why Must It Be Designed Carefully?

In many SQL databases, `LIMIT` caps **the maximum number of rows returned** by a query.

```sql
SELECT id, title, created_at
FROM articles
WHERE status = 'published'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

In this example, the application asks for at most 20 articles, newest first. The number `20` is fixed in the SQL statement. In a paginated API, a user may want 10, 20, or 50 results per page; that number therefore becomes a **dynamic value**.

```http
GET /api/articles?pageSize=20 HTTP/1.1
Host: example.test
```

However, if the server takes `pageSize` from the request and concatenates it verbatim into SQL, the client can affect the query's **syntax**, not just the row count. If the server permits huge numbers or allows dropping the limit altogether, a single request can overload the database, application, and network.

Consequently, Dynamic `LIMIT` has two separate goals:

- **Injection safety:** client data is strictly a **bound value**, never becoming a SQL fragment.
- **Business/resource safety:** row counts stay within server-permitted policies, never expose unauthorized resources, and never create uncontrolled load.

`LIMIT` only caps returned rows; it **does not replace** authorization checks, query timeouts, indexes, filters, or request quotas.

## 2. Never Concatenate Raw `LIMIT` Into SQL Statements

### 2.1. Error-Prone Pattern

```js
// Unsafe: pageSize is a client-supplied string.
const pageSize = req.query.pageSize;

const sql =
  "SELECT id, title FROM articles ORDER BY created_at DESC LIMIT " +
  pageSize;

const result = await db.query(sql);
```

A normal client may send `20`, yet the application has not proven that `pageSize` **contains only a valid integer**. Unexpected values can alter or break SQL syntax. The fact that code "usually works" with a dropdown form does not stop someone from sending HTTP requests directly.

Nor should `encodeURIComponent`, Base64, keyword blocklists, or route obscurity be treated as defenses for `LIMIT`: decoding layers can restore the payload before SQL execution.

### 2.2. Parameterizing the `LIMIT` Value

In **PostgreSQL** with the Node.js `pg` library, you can place a placeholder at the `LIMIT` value position:

```js
const result = await db.query(
  "SELECT id, title FROM articles " +
    "WHERE status = $1 " +
    "ORDER BY created_at DESC, id DESC " +
    "LIMIT $2::integer",
  ["published", validatedPageSize]
);
```

`$2` is bound as a value. `::integer` clarifies the expected type in PostgreSQL; this cast syntax is PostgreSQL-specific. `validatedPageSize` must still be an integer within the API's bounds.

**Security invariant:** when the client changes `pageSize` from 10 to 30, **the SQL structure stays identical**; only the parameter value changes.

Binding the value protects the syntax boundary, yet it **does not automatically cap** 30 to a reasonable threshold. The server must enforce limits before running the query.

## 3. Why Is `LIMIT` Both a Value and Part of SQL Structure?

The SQL statement contains the `LIMIT` **keyword**, while its argument is a **numeric expression**. In dialects that allow binding expressions in this position, you can parameterize the number itself.

This differs from column names or sort directions:

| Component | Can it be bound like a normal value? | Implementation |
|---|---|---|
| `WHERE user_id = ...` | Yes | Placeholder for the ID. |
| `LIMIT ...` in PostgreSQL | Yes | Placeholder for a validated row count. |
| `OFFSET ...` in PostgreSQL | Yes | Placeholder for a validated offset. |
| `ORDER BY column_name` | Cannot replace identifier with bind value | Map choice to fixed column name/expression. |
| `ASC` or `DESC` | Cannot use bind value to replace keyword | Enum and select hardcoded SQL fragment. |
| Table or schema name | No | Server-side allowlist/mapping or separate SQL queries. |
| Arbitrary `WHERE` fragment | No | Build from fixed conditions; bind each value. |

For example:

```js
// Does NOT mean "sort by client-chosen column name" as expected.
await db.query(
  "SELECT id FROM orders ORDER BY $1 LIMIT $2",
  [req.query.sortColumn, validatedPageSize]
);
```

In PostgreSQL, `$1` in `ORDER BY` is **an expression value**, not a dynamic column name. It can produce an unhelpful ordering instead of sorting by the column. To pick a column, use an **allowlist of application-defined expressions**.

Conversely, `LIMIT $2` in supporting dialects is a valid value binding. Thus, you should neither assume "nothing after a SQL keyword can be bound" nor assume "every position in SQL can be bound". **Reading dialect and driver API documentation** is mandatory during implementation.

## 4. Defining the Input Contract for `pageSize`

A typical endpoint might specify:

- `pageSize` **defaults to 20** when omitted by the client.
- Valid values range from **1 to 100**.
- Accepts only **integers**, rejecting negatives, decimals, non-numeric strings, `NaN`, or `Infinity`.
- For JSON bodies, requires an actual JSON number if the contract specifies number.
- For HTTP query strings, explicitly defines parsing from **decimal digits** to a number; no ambiguous type coercion.
- Rejects multiple `pageSize` values in the same request if the API supports only one.

Thresholds like 20/100 are **example application policies**, not universal security standards for every system.

### Boundary Case Table

| Input `pageSize` | Example Policy | Reason |
|---|---|---|
| Missing field | Use 20 | Server-defined default. |
| `"10"` in query string | Accept, convert to 10 | Matches format and range. |
| `"010"` | Reject under strict contract | Avoid unnecessary multiple representations. |
| `"0"` | Reject | This API requires at least 1 row. |
| `"-1"` | Reject | Negative numbers invalid. |
| `"10.5"` | Reject | Not an integer. |
| `"1e2"` | Reject | Query contract accepts only standard decimal digits. |
| `"101"` | Reject | Exceeds cap of 100. |
| `""` or whitespace | Reject | Never silently coerce empty string to 0. |
| `"20"` repeated twice | Reject | Never let parser pick first/last arbitrarily. |
| `null` in JSON | Reject unless specified | Never interpret `null` as "unlimited". |
| `true` in JSON | Reject | Boolean is not an integer. |

Never pass inputs directly to `Number(raw)` or `parseInt(raw, 10)` and trust the result:

```js
Number("");              // 0
Number(" 20 ");          // 20
parseInt("20items", 10); // 20
```

Those conversions accept strings outside the contract. `Number` can also return `Infinity` or lose precision on very large numbers. Validate **the entire string syntax first**, then convert to a number and check bounds.

### Strict Query String Parser Function

```ts
function parsePageSize(raw: unknown): number {
  if (raw === undefined) return 20;

  // req.query can be string, array, or object depending on parser.
  if (typeof raw !== "string") {
    throw new Error("pageSize must occur exactly once");
  }

  // Only 1-3 digits, first digit non-zero.
  if (!/^[1-9][0-9]{0,2}$/.test(raw)) {
    throw new Error("Invalid pageSize format");
  }

  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value > 100) {
    throw new Error("pageSize is outside 1..100");
  }

  return value;
}
```

This function requires a normalized query string matching the API's dedicated contract. For JSON bodies, use a runtime schema like `z.number().int().min(1).max(100)` instead of accepting strings and coercing silently. If the business wants to support `0` strictly for counting metadata, that must be an **explicitly specified feature**, never an accidental byproduct of how a parser interprets empty strings.

## 5. TypeScript + Express + PostgreSQL Endpoint Example

Suppose an API lists orders within an authenticated tenant. Clients may only choose `pageSize`, `offset`, and `status` via query string; the tenant is never client-decided.

### 5.1. Query Parameter Schema

```ts
import express from "express";
import { z } from "zod";
import { Pool } from "pg";

const app = express();
const db = new Pool();

const pageSizeParam = z.string()
  .regex(/^[1-9][0-9]{0,2}$/)
  .transform(Number)
  .refine((n) => Number.isSafeInteger(n) && n <= 100);

const offsetParam = z.string()
  .regex(/^(0|[1-9][0-9]{0,4})$/)
  .transform(Number)
  .refine((n) => Number.isSafeInteger(n) && n <= 10000);

const listOrdersQuery = z.object({
  pageSize: pageSizeParam.optional(),
  offset: offsetParam.optional(),
  status: z.enum(["open", "closed"]).optional(),
}).strict();

type AuthContext = {
  tenantId: string;
  permissions: string[];
};
```

`status` is an enum; `offset` is bounded separately because `OFFSET` pagination can be expensive. With duplicate keys in `req.query`, depending on Express's query parser, the value may become an array; the schema expects a string/enum and therefore rejects that form. If proxies or parsers alter duplicate-key handling, verify policy consistency at the HTTP ingestion layer.

### 5.2. Route Using Bind Parameters

```ts
app.get("/api/orders", async (req, res, next) => {
  // Real authentication middleware must populate this
  // only after verifying session/token and tenant permissions.
  const auth = res.locals.auth as AuthContext | undefined;

  if (!auth) {
    return res.status(401).json({ error: "Unauthenticated" });
  }

  const parsed = listOrdersQuery.safeParse(req.query);
  if (!parsed.success) {
    return res.status(400).json({ error: "Invalid query" });
  }

  const pageSize = parsed.data.pageSize ?? 20;
  const offset = parsed.data.offset ?? 0;
  const status = parsed.data.status ?? "open";

  // Only appropriately authorized callers may view closed orders.
  if (
    status === "closed" &&
    !auth.permissions.includes("orders:closed:read")
  ) {
    return res.status(403).json({ error: "Forbidden" });
  }

  try {
    const result = await db.query(
      "SELECT id, status, created_at " +
        "FROM orders " +
        "WHERE tenant_id = $1 AND status = $2 " +
        "ORDER BY created_at DESC, id DESC " +
        "LIMIT $3::integer OFFSET $4::integer",
      [auth.tenantId, status, pageSize, offset]
    );

    return res.json({
      items: result.rows,
      pageSize,
      offset,
    });
  } catch (error) {
    return next(error);
  }
});
```

**Security analysis:**

1. The SQL statement always uses `LIMIT $3::integer` and `OFFSET $4::integer`; clients cannot supply SQL syntax fragments.
2. `pageSize` and `offset` are converted via strict schemas with bounds before binding.
3. `tenant_id = $1` restricts results to the authenticated user's tenant; `status` cannot bypass business permissions.
4. `ORDER BY created_at DESC, id DESC` establishes deterministic ordering when multiple records share the same timestamp. `id` must be a unique key to act as a tie-breaker.
5. The response returns only queried fields, avoiding accidental leakage of sensitive columns via `SELECT *`.
6. Error handlers, authentication mechanisms, DB connections, and production access control must be implemented separately; illustrative code is not a complete application.

**Note:** reading `tenantId` from middleware is meaningful only once verified. If users are allowed to switch active tenants, verify membership/permissions for the selected tenant; never trust a self-declared `tenantId` from a query as proof of ownership.

## 6. Dynamic `LIMIT` Across SQL Databases

Databases do not share one uniform syntax for row limits.

| Database | Common Parameterized Example | Notes |
|---|---|---|
| **PostgreSQL** | `LIMIT $1 OFFSET $2` | Drivers like `pg` support value binding; can cast `::integer` when needed. |
| **MySQL** | `LIMIT ? OFFSET ?` | Use the driver's real prepared statement API supporting placeholders at `LIMIT`; verify mode and version. |
| **SQLite** | `LIMIT ? OFFSET ?` | Bind integers through the SQLite library's standard API. |
| **SQL Server** | `ORDER BY created_at DESC OFFSET @offset ROWS FETCH NEXT @pageSize ROWS ONLY` | Use driver parameters; `ORDER BY` is required for `OFFSET/FETCH`. `TOP (@pageSize)` can be used where suitable. |

In SQL Server, example SQL:

```sql
SELECT id, created_at
FROM orders
WHERE tenant_id = @tenantId
ORDER BY created_at DESC, id DESC
OFFSET @offset ROWS
FETCH NEXT @pageSize ROWS ONLY;
```

`@tenantId`, `@offset`, and `@pageSize` must be **bound via the SQL Server driver API**; never perform manual string substitution from request values.

In MySQL:

```sql
SELECT id, title
FROM articles
WHERE status = ?
ORDER BY created_at DESC, id DESC
LIMIT ? OFFSET ?;
```

Placeholder counts and parameter ordering must match the driver API and prepared statement mode in use. **Never** copy PostgreSQL's `$1` syntax to MySQL, and never assume every ORM handles binding identically across all dialects.

If an environment genuinely **does not support** direct binding at the limit position, the safe approach is strict validation into a bounded integer and generating from that controlled number in code, or selecting among fixed queries by design. Still, **prefer bind APIs** whenever the dialect/driver supports them, and never put raw input strings into SQL.

## 7. Special Values: `NULL`, `ALL`, Negative Numbers, and `LIMIT 0`

Databases handle special values differently. Specifically in **PostgreSQL**:

- `LIMIT ALL` means no row-count cap is applied by the `LIMIT` clause.
- `LIMIT NULL` has the same unbounded semantics per the PostgreSQL specification.
- `LIMIT 0` returns at most 0 rows.
- A negative `LIMIT` is not a valid row count and is generally rejected.

**This is why input `null` must never be treated as "blank" and passed straight into a bind parameter** if the application requires at most 100 rows. In PostgreSQL, binding `NULL` to `LIMIT` can produce an unbounded query.

Example preventing this pitfall:

```ts
// AVOID: null here does not mean "fetch 20 rows".
const pageSize = req.body.pageSize ?? null;

await db.query(
  "SELECT id FROM articles ORDER BY id DESC LIMIT $1",
  [pageSize]
);
```

Replace with an explicit contract:

```ts
const pageSize = rawPageSize === undefined
  ? 20
  : validatePositivePageSize(rawPageSize);

await db.query(
  "SELECT id FROM articles ORDER BY id DESC LIMIT $1::integer",
  [pageSize]
);
```

Here, `validatePositivePageSize` must return an integer from 1 to the maximum cap, or throw an error if raw input is null or an invalid string. For internal batch jobs that genuinely need to read an entire dataset, build a separate authorized flow with streaming or batching; never let public clients send a sentinel `"all"` to bypass limits.

## 8. Why Does `LIMIT` Need a Stable `ORDER BY`?

Without `ORDER BY`, SQL **does not guarantee row order**. Two calls to `LIMIT 20` can return different subsets whenever query plans, data, or indexes change.

```sql
-- Does NOT guarantee "20 newest articles".
SELECT id, title FROM articles LIMIT 20;
```

To return the newest articles, state it explicitly:

```sql
SELECT id, title, created_at
FROM articles
WHERE status = 'published'
ORDER BY created_at DESC, id DESC
LIMIT $1::integer;
```

`id` serves as a tie-breaker to distinguish records with equal `created_at`. If `created_at` allows `NULL`, define `NULLS FIRST` / `NULLS LAST` according to dialect and business logic. If sorting depends on a mutable column (such as a changing score), rows can shift across pages even when the query is parameterized.

**Key conclusion:** binding `LIMIT` prevents injection at the value position; `ORDER BY` defines what "the first rows" means. These two concerns are independent, yet both must be right for a pagination API to be trustworthy.

## 9. `LIMIT + OFFSET`: Simple Yet Costly

A page-numbered pagination API commonly uses:

```sql
SELECT id, title, created_at
FROM articles
WHERE status = $1
ORDER BY created_at DESC, id DESC
LIMIT $2::integer OFFSET $3::integer;
```

If `pageSize = 20` and `offset = 40`, the user receives rows at positions 41 through 60 in the query ordering at execution time (using 1-based user counting, not SQL syntax).

### 9.1. Common Pitfalls

- **Unbounded `OFFSET`:** a huge `offset` can force the database to scan/skip many rows before returning a small page.
- **Unsafe offset arithmetic:** `(page - 1) * pageSize` can overflow integer bounds or become negative if inputs are unchecked.
- **Missing stable order:** page 1 and page 2 can unexpectedly duplicate or skip records.
- **Data changing between requests:** inserts or deletes shift row positions, causing `OFFSET` pagination to duplicate or omit rows.
- **Allowing huge `pageSize`:** increases DB and network load and makes response latencies hard to control.

### 9.2. Computing Offset From Page Number

```ts
function calculateOffset(page: number, pageSize: number): number {
  if (!Number.isSafeInteger(page) || page < 1 || page > 500) {
    throw new Error("Invalid page number");
  }
  if (!Number.isSafeInteger(pageSize) ||
      pageSize < 1 || pageSize > 100) {
    throw new Error("Invalid page size");
  }

  const offset = (page - 1) * pageSize;

  if (!Number.isSafeInteger(offset) || offset > 10000) {
    throw new Error("Offset exceeds policy limit");
  }

  return offset;
}
```

`500` and `10000` are examples only. Offset caps depend on data size, SLAs, indexes, and actual query costs.

### 9.3. Checking Whether a Next Page Exists

A common technique fetches **one extra row** beyond demand and returns only `pageSize` rows:

```ts
const fetchSize = pageSize + 1; // Server internally requests 1 extra row.
const result = await db.query(
  "SELECT id, created_at FROM articles " +
    "WHERE status = $1 " +
    "ORDER BY created_at DESC, id DESC " +
    "LIMIT $2::integer OFFSET $3::integer",
  ["published", fetchSize, offset]
);

const hasNextPage = result.rows.length > pageSize;
const items = result.rows.slice(0, pageSize);
```

This avoids running `COUNT(*)` on every request, while still inheriting `OFFSET` drawbacks if data changes between calls. It must also be bounded by server policy: clients must not be able to request millions of rows.

## 10. Keyset/Cursor Pagination: An Option for Large Datasets

When users scroll sequentially across many pages, **keyset pagination** is often a better fit than deep `OFFSET`. Rather than "skip 100,000 rows", the query asks for "records **after** the last seen position" based on the sort keys.

Suppose the ordering is:

```sql
ORDER BY created_at DESC, id DESC
```

If the last row of the previous page had `created_at = 2026-11-30T07:00:00Z` and `id = uuid-cursor`, the next page can use a PostgreSQL tuple comparison:

```sql
SELECT id, title, created_at
FROM articles
WHERE tenant_id = $1
  AND (created_at, id) < ($2::timestamptz, $3::uuid)
ORDER BY created_at DESC, id DESC
LIMIT $4::integer;
```

Parameters `$2` and `$3` hold the cursor position values; `$4` remains the bound page size. On the **first** call, the application selects the fixed query without the cursor condition. On subsequent calls, it adds this **fixed** condition and binds the parsed/validated values.

The tuple comparison `(created_at, id) < (...)` matches stepping downward in **DESC/DESC** order, assuming both columns are non-`NULL` and have compatible ordering types. If sorting spans multiple columns with mixed directions, the keyset condition must be designed differently; never copy the expression above blindly for every sort mode.

### Keyset Pagination Is Not a Silver Bullet

- Cursors must enforce valid **schemas/types**; never let clients submit raw SQL fragments.
- Cursors should be bound to the **sort/filter/tenant**, for instance via an HMAC-authenticated token or server-stored state, if clients must not alter positions arbitrarily.
- A signature/HMAC protects token integrity, yet **does not replace authorization** on individual resources.
- Composite indexes like `(tenant_id, created_at DESC, id DESC)` can be critical depending on predicates; verify via query plan measurements.
- Updates or deletions during pagination can still shift results. If consistent snapshots are needed, design snapshot/transaction or versioning mechanisms per business requirements.

Keyset pagination usually reduces cost compared to deep `OFFSET`, yet does not make every query fast automatically; performance still depends on filters, indexes, and write rates.

## 11. Dynamic `LIMIT` and Dynamic `ORDER BY` Often Appear Together

When an API supports sorting, never break SQL syntax boundaries:

```js
// UNSAFE: sort is a client-supplied SQL snippet.
const sql =
  "SELECT id FROM articles ORDER BY " + req.query.sort +
  " LIMIT " + req.query.pageSize;
```

Binding `LIMIT` while still concatenating raw `ORDER BY` input **is insufficient**.

Use a fixed mapping:

```ts
const ORDER_BY = {
  newest: "created_at DESC, id DESC",
  oldest: "created_at ASC, id ASC",
  title: "title ASC, id ASC",
} as const;

type SortMode = keyof typeof ORDER_BY;

function parseSortMode(raw: unknown): SortMode {
  if (raw === "newest" || raw === "oldest" || raw === "title") {
    return raw;
  }
  throw new Error("Unsupported sort mode");
}

const orderBy = ORDER_BY[parseSortMode(req.query.sort ?? "newest")];

const sql =
  "SELECT id, title FROM articles " +
  "WHERE status = $1 ORDER BY " + orderBy +
  " LIMIT $2::integer";

const result = await db.query(sql, [
  "published",
  validatedPageSize
]);
```

Here, `orderBy` **can only come from three developer-defined SQL strings**, while `validatedPageSize` is bound. If table, column, or operator selection is also permitted, build corresponding allowlists or separate queries.

Review rule of thumb: **anything able to alter SQL structure must originate from fixed application choices, never verbatim input**.

## 12. Performance and Data Security: `LIMIT` Is Not an All-Purpose Barrier

A query with `LIMIT 20` does not necessarily read or compute only 20 rows in the database. Depending on conditions, `JOIN`s, filters, sorting, aggregates, and execution plans, the database may have to process many records before emitting the final 20 rows.

```sql
SELECT customer_id, SUM(amount_cents) AS total_cents
FROM transactions
WHERE tenant_id = $1
GROUP BY customer_id
ORDER BY total_cents DESC
LIMIT $2::integer;
```

To find customers with the highest transaction totals, the engine may have to read and aggregate numerous transactions before applying the row limit. Therefore:

- Inspect **query plans** and indexes for common filter/order fields.
- Set appropriate **query timeouts / statement timeouts** in the driver or DB.
- Bound filter complexity, list item counts, request rates, and response sizes.
- Avoid letting clients pick arbitrary `JOIN`s, tables, expressions, or predicates.
- Consider **keyset pagination**, caching, or system-managed background jobs for heavy queries.
- Restrict returned columns and always enforce user/tenant permissions.

### Do Not Confuse Row Limits With Access Limits

```sql
-- Row count is limited, yet authorization is still missing.
SELECT id, customer_email
FROM orders
ORDER BY created_at DESC
LIMIT $1;
```

This query can return other users' orders. **`LIMIT` does not enforce authorization**. Add appropriate authorization conditions or data-isolation controls, for example:

```sql
SELECT id, customer_email
FROM orders
WHERE tenant_id = $1
ORDER BY created_at DESC, id DESC
LIMIT $2::integer;
```

`tenant_id = $1` is only effective when the tenant value comes from a verified context and the caller's permissions have been checked.

## 13. Common Mistakes When Implementing Dynamic `LIMIT`

### 13.1. Trusting Values Chosen in the Frontend

A dropdown offering only 10, 20, and 50 does not prevent clients from sending `1000000` or non-numeric strings. Validation and caps must live on the server.

### 13.2. Treating `parseInt` as Sufficient

`parseInt("10extra", 10)` returns 10. If the contract permits only decimal digits, that accepts an invalid string. Validate the whole string before converting to a number.

### 13.3. Using `NULL` as a Default Value

In PostgreSQL, `LIMIT NULL` means unlimited; if the API requires at most 100 rows, guarantee the bound value **is never null**.

### 13.4. Allowing a `"all"` Sentinel on Public APIs

Variants like `pageSize=all` can allow a single request to dump an entire table. If exports are needed, design a separate export workflow with dedicated authorization, batching, quotas, timeouts, and appropriate streaming/delivery.

### 13.5. Binding `LIMIT` While Concatenating `ORDER BY`

`LIMIT $1` does not stop SQL injection in `ORDER BY` if sorting is concatenated directly from client input. Review **the entire query**.

### 13.6. Skipping Runtime Type Checking

In TypeScript, `req.query.pageSize as number` neither converts a query string to a number nor validates at runtime. Type assertions only alter the compiler's view of a value.

### 13.7. Applying One SQL Style Across Every Database

`LIMIT $1` fits PostgreSQL, not SQL Server. Verify the dialect, driver library, ORM, and how placeholders are bound.

### 13.8. Relying on `LIMIT` Alone to Solve DoS

A small `LIMIT` does not guarantee a cheap query when `JOIN`s, aggregates, or filters are expensive. Monitoring, timeouts, indexes, and business complexity bounds remain necessary.

## 14. Testing Dynamic `LIMIT`

Tests should confirm **query structure**, **result semantics**, **resource bounds**, and **authorization**.

| Case | Input or Condition | Expectation |
|---|---|---|
| Default | `pageSize` omitted | Uses default limit (e.g., 20). |
| Min/max values | `1` and `100` | Accepted; returned rows do not exceed the cap. |
| Above max | `101`, `1000000` | Controlled rejection. |
| Zero or negative | `-1`, `0` | Rejected per API contract. |
| Mixed characters | `20extra`, `20.5`, `1e2` | No loose coercion; rejected. |
| Empty/whitespace | `""`, `" 20 "` | Rejected under strict contract. |
| Duplicate query keys | `pageSize=10&pageSize=50` | No parser ambiguity; non-unique value rejected. |
| Null value | JSON `null` or null state in code | Never becomes `LIMIT NULL` producing an unbounded query. |
| SQL-like input | String containing SQL keywords or clauses | Does not alter query structure; rejected by validation. |
| Proper binding | Changing 10 to 30 | Query text keeps identical structure; only limit parameter changes. |
| Valid sort | `newest`, `oldest`, `title` | Selects expressions strictly from allowlist. |
| Out-of-list sort | Arbitrary column name or SQL snippet | Rejected, never concatenated into query. |
| Missing `ORDER BY` | Review row-limited queries | Flags endpoints lacking guaranteed ordering. |
| Tied sort keys | Multiple rows sharing timestamp | `id` tie-breaker establishes deterministic order within snapshot. |
| Deep `OFFSET` | Offset exceeding limit | Rejected or switched to another pagination policy. |
| Cross-tenant access | User knows another user's ID/tenant | Receives no unauthorized data despite small `LIMIT`. |
| Expensive query | `JOIN`, aggregate, or wildcard search | Appropriate timeouts, query plans, and quotas apply. |
| Tampered keyset cursor | Invalid token or filter/tenant mismatch | Rejected per cursor policy, never bypasses authorization. |

### Unit Tests for `parsePageSize`

```ts
// Illustrative sketch for any test runner.
const valid = [
  [undefined, 20],
  ["1", 1],
  ["20", 20],
  ["100", 100],
] as const;

for (const [input, expected] of valid) {
  if (parsePageSize(input) !== expected) {
    throw new Error("Unexpected pageSize");
  }
}

const invalid: unknown[] = [
  "", "0", "-1", "1.5", "1e2", "020",
  "101", "99999", "20items", null, true,
  ["10", "50"], { value: "20" },
];

for (const input of invalid) {
  let rejected = false;
  try {
    parsePageSize(input);
  } catch {
    rejected = true;
  }
  if (!rejected) throw new Error("Expected input to be rejected");
}
```

### Database Integration Tests

Alongside validator unit tests, test the real endpoint:

1. Send `pageSize` values over HTTP to verify framework and parser handling of duplicate keys, nulls, and strings.
2. Instrument queries in the test environment to confirm **SQL text** contains no input and the driver receives a bound parameter for `LIMIT`.
3. Use a dataset with multiple records sharing the same `created_at` to test secondary `id` ordering.
4. Ensure the endpoint never returns another tenant's data at maximum page size.
5. Check responses/side effects and monitor resource usage with deep offsets and complex filters.
6. When supporting multiple dialects, run tests separately against each deployed driver/database rather than mocks alone.

Never log sensitive payloads or bind parameters in production for testing convenience. Client error messages should be clear enough to correct malformed queries without leaking internal SQL statements, stack traces, or other users' data.

## 15. Practical Scenario: Transaction History API

An application exposes the endpoint:

```http
GET /api/transactions?pageSize=5000&sort=latest&offset=200000 HTTP/1.1
Host: example.test
```

Current backend:

```js
const sql =
  "SELECT * FROM transactions " +
  "WHERE account_id = '" + req.query.accountId + "' " +
  "ORDER BY " + req.query.sort +
  " LIMIT " + req.query.pageSize +
  " OFFSET " + req.query.offset;

const results = await db.query(sql);
```

**Analyze and redesign:**

1. Which values are being concatenated directly into SQL?
2. How should `LIMIT` and `OFFSET` be passed if using PostgreSQL?
3. Why cannot `sort` be bound as a column name?
4. If policy allows at most 100 rows/page and offset 10,000, how must the current request be handled?
5. Where should `accountId` come from and how should permissions be checked?
6. If users want to browse years of history at very deep offsets, which mechanism should you propose?
7. Even with `LIMIT 100`, what risks remain if the query uses `SELECT *` and lacks indexes?

**Solution direction:** authenticate identity and verify account authorization; construct fixed SQL with `WHERE account_id = $1`, `LIMIT $2`, `OFFSET $3` and bind parameters after validation. `sort` must be an enum mapped to server-defined `ORDER BY` expressions, adding a unique secondary tie-breaker for stability. Reject row counts/offsets exceeding policy thresholds. For browsing large histories, consider keyset pagination or a dedicated bounded export workflow. Select explicit return columns, and design appropriate indexes, timeouts, and quotas.

## 16. Code Review Checklist

- [ ] `pageSize` input accepts only a single value of the exact expected type and format from the HTTP source.
- [ ] Server-side default and max cap exist; `null` or `"all"` sentinels cannot accidentally produce unbounded queries.
- [ ] In supporting dialects, `LIMIT` is bound as a value rather than concatenating raw input into SQL.
- [ ] `OFFSET` is also bound, capped, and arithmetic is checked when derived from a page number.
- [ ] `ORDER BY` comes from an allowlist; client column names or sort directions never enter SQL directly.
- [ ] Ordering includes a unique tie-breaker and an explicit `NULL` policy when needed.
- [ ] Pagination accounts for data changing between pages; keyset pagination is considered for deep offsets.
- [ ] Cursors validate type, filter/tenant scope, and integrity when needed; never contain arbitrary SQL.
- [ ] Queries always restrict by user, tenant, and resource permissions; `LIMIT` never replaces authorization.
- [ ] Appropriate indexes, timeouts, rate limits/quotas, and query complexity bounds exist.
- [ ] ORMs, query builders, and stored procedures do not quietly concatenate raw `LIMIT` or sort values.
- [ ] Tests cover wrong types, boundary values, nulls, duplicate keys, large offsets, arbitrary sorts, and cross-tenant access.
- [ ] Results passed into HTML, templates, or AI tools continue to be protected for each new context.

## Key Takeaways

**Dynamic `LIMIT` does not give clients permission to write SQL structure.** In PostgreSQL and dialects with appropriate binding APIs, row counts are **parameterized values**, whereas `ORDER BY`, column names, and structural choices must be selected by the application from allowlists. The server must control defaults, maximum caps, `NULL`, `OFFSET`, and resource permissions. Combining bound `LIMIT` with deterministic ordering, proper pagination, timeouts, and indexes prevents SQL injection while keeping the API functionally accurate and resilient under load.
