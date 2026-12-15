# SQL Injection via GET: Identifying Entry Points and Protecting Queries

## 1. What Is SQL Injection via GET?

**SQL injection (SQLi)** is a vulnerability that occurs when low-trust data is concatenated or interpreted as **SQL syntax** rather than being treated as a data value. If an application builds a query by concatenating data straight from an HTTP request into a SQL string, callers can unexpectedly alter the query's meaning.

**SQL injection via GET** describes cases where values carried in an HTTP `GET` request—especially **query parameters** and **path parameters**—enter a SQL statement unsafely. For example:

```http
GET /api/products?keyword=ban&sort=newest&limit=20 HTTP/1.1
Host: shop.example
```

In the request above, `keyword`, `sort`, and `limit` are all inputs controllable by the caller. The frontend may only display menu selections, yet a custom HTTP client can still send arbitrary strings, out-of-bounds numbers, or duplicate parameter names.

The core principle of the **Injection Prevention** module is keeping **data** separate from **execution syntax**. For SQL, the primary controls are **prepared statements/parameterized queries** for values and **allowlists/mappings** for syntax parts that cannot be bound as values, such as column names, table names, and sort directions.

After this lesson, learners can:

- List input sources in a GET request and describe paths to the database.
- Recognize SQLi when an application interpolates query/path parameters into `WHERE`, `ORDER BY`, `LIMIT`, or raw SQL.
- Distinguish data-type validation from parameterization and authorization.
- Handle GET requests safely with Node.js, Express, Zod, and PostgreSQL examples.
- Design tests verifying queries do not change structure and data does not exceed permission scope.

**GET does not cause SQL injection by itself**; SQLi depends on how the backend uses data. Changing an endpoint to POST or PUT while still concatenating SQL strings does not fix the vulnerability.

## 2. Trust Boundaries in a GET Request

An application typically receives data from several parts of a GET request:

| Source | Example | Control Point |
| --- | --- | --- |
| Query parameter | `/products?keyword=book` | Search string must remain a data value in SQL. |
| Query parameter controlling structure | `?sort=price_desc` | Allow only enum values; never place raw strings into `ORDER BY`. |
| Numeric query parameter | `?page=2&limit=20` | Validate type, range, and offset math; never concatenate SQL strings. |
| Path parameter | `/orders/8b81...` | Validate ID format, bind parameter, and enforce resource authorization. |
| Repeated query parameter | `?sort=name&sort=price` | Specify explicitly whether parser accepts arrays, which element wins, or reject ambiguity. |
| Percent-encoded value | `?keyword=%27` | `%27` can be decoded by the parser into a single quote; encoding is not SQL defense. |
| Header/cookie in GET | Session cookie, custom headers | Use verified sources to identify callers; other cookies/headers remain client data. |

Note: `%27` is the percent-encoded representation of `'` in URLs. Proxies/frameworks may decode some components before application code runs. **Validate the exact value used after permitted parse/decode steps**, and avoid repeatedly decoding across multiple layers.

```mermaid
flowchart LR
    A["Client / URL / path"] --> B["Gateway & GET parser"]
    B --> C["Server schema validation"]
    C --> D["Authn / authz and service"]
    D --> E["SQL query builder"]
    E --> F["Database"]
    C -.->|"Do not treat input as trusted"| E
    E -.->|"Bind values; allowlist structure"| F
```

Problems surface most clearly at **the point where data enters SQL**. A query parameter passing through a router, controller, service, and ORM can still cause SQLi if concatenated into a raw query at the end. Even data read from a database or cache must be handled safely when reused in a new query: storage does not turn it into a trusted value.

## 3. Mechanism of SQL Injection via GET

Consider a product search API with two parameters `keyword` and `sort`. The illustrative code below is **unsafe**:

```ts
// Illustrates a buggy pattern only; do not use in production.
async function unsafeSearch(req: { query: Record<string, string> }) {
  const sql =
    "SELECT id, name FROM products WHERE name ILIKE '%" +
    req.query.keyword +
    "%' ORDER BY " +
    req.query.sort;

  return pool.query(sql);
}
```

The program embedded two untrusted values into SQL:

1. `keyword` sits inside a **SQL string literal** in the `ILIKE` condition. If input contains characters carrying string-termination or SQL-operator meaning, the query may no longer express the original search.
2. `sort` goes straight into **`ORDER BY` structure**. This position cannot be replaced by binding a column name as a value; syntax must be selected from a server-defined fixed set.

To understand the boundary, examine a very short test string:

```text
' OR '1'='1
```

When passed in a query string, quotes may be percent-encoded in the URL; after framework decoding, the backend still receives that exact string. In unsafe code, it can change how the SQL parser interprets the query string. **Never judge safety by checking whether input contains a specific "attack pattern"**: the flaw lies in using data to construct syntax.

In safe code, that string can simply act as **an ordinary search keyword**. The driver passes it in a separate parameter and the database handles it as data, never turning it into an `OR` clause.

### Common Bug Patterns in GET

| Location | Anti-Pattern | Possible Consequence |
| --- | --- | --- |
| `WHERE` | `"WHERE id = '" + req.params.id + "'"` | URL strings can alter conditional expressions when concatenated into SQL. |
| `ORDER BY` | `"ORDER BY " + req.query.sort` | Clients can control sort structure or evaluated expressions. |
| Search | `"LIKE '%" + req.query.keyword + "%'"` | Data with quotes/SQL syntax is interpreted inside the literal. |
| Pagination | `"LIMIT " + req.query.limit` | Input can break syntax; huge values also risk resource exhaustion. |
| Dynamic filters | Joining `req.query.field` and `req.query.operator` into SQL | Clients control column names/operators, not just values. |
| ORM raw queries | Concatenating query strings into `$queryRawUnsafe`/`raw` | The ORM cannot protect an unsafely constructed SQL string. |

Not every driver/database allows executing multiple statements in one query, and not every unusual string succeeds in exploitation. The right way to assess safety is checking **whether query structure depends on caller-controlled data**, rather than relying on one payload or multi-statement execution support.

## 4. Foundational Defenses: Binding, Allowlists, and Validation

### 4.1. Bind Values Using Parameterized Queries

With PostgreSQL and the `pg` library, `$1` and `$2` parameters are sent separately from query text:

```ts
const result = await pool.query(
  "SELECT id, name FROM products WHERE tenant_id = $1 AND name = $2",
  [verifiedTenantId, rawName],
);
```

Even if `rawName` contains quotes, SQL keywords, or semicolons, it remains the value of `$2`. The driver/protocol never concatenates `rawName` into SQL syntax within the query text.

Other DBMSs and drivers use different placeholders: PostgreSQL typically uses `$1`, `$2`; many MySQL and SQLite drivers support `?`. Use the proper parameter-binding API of your library, rather than building queries by interpolating values and calling `query(sql)`.

### 4.2. Allowlists When Selecting SQL Structure

Bind parameters **cannot** represent column names, tables, `ASC`/`DESC` directions, or entire SQL clauses. For GET sort options, use a fixed mapping:

```ts
const orderBySql = {
  newest: "created_at DESC",
  name: "name ASC",
  price_asc: "price ASC",
} as const;

// sort must have already been verified against keyof orderBySql enum.
const chosenOrder = orderBySql[sort];
```

Only three SQL fragments **pre-written by the developer** can enter `ORDER BY`. If an API needs flexible multi-field sorting, build each component from validated enums rather than accepting arbitrary SQL expressions.

### 4.3. Validation for Contract and Resources

Check actual data types on the backend: `keyword` must be a string, `limit` must be an integer within bounds, `sort` must belong to an enum, and IDs must match expected formats. Reject arrays/objects or duplicate parameters if the contract expects a single scalar.

Validation reduces bugs and caps resource usage. However, **regex quote filtering or keyword blacklists do not replace parameterization**. Valid search strings can legitimately contain `'`, `&`, Unicode, or semicolons. The proper defense is keeping data in the role of data.

### 4.4. Server-Side Authorization

`GET /api/orders/:id` may receive a properly formatted ID and use a safe prepared statement, yet still leak orders if callers can view someone else's ID. That is **BOLA/IDOR (object-level authorization)**, distinct from SQLi.

The backend must obtain user/tenant identity from a **verified** session or token, then verify permissions for the specific record. Never accept client-supplied `tenantId` or `isAdmin` values to decide query scope.

## 5. TypeScript Example: Safe GET Product Search

Suppose the system provides the endpoint:

```http
GET /api/products?keyword=ban&sort=price_asc&limit=10 HTTP/1.1
Host: shop.example
```

Contract:

- `keyword`: trimmed string, 1–80 UTF-16 code units per the illustrative validator.
- `sort`: strictly `newest`, `name`, or `price_asc`; defaults to `newest`.
- `limit`: digit string representing an integer 1–50, defaults to 20.
- Reject unlisted fields; `tenantId` comes from a verified session.
- Sorting uses a fixed mapping; keyword and limit use bind parameters.

```ts
import { Pool } from "pg";
import { z } from "zod";

const pool = new Pool();

const querySchema = z.object({
  keyword: z.string().trim().min(1).max(80),
  sort: z.enum(["newest", "name", "price_asc"]).optional(),
  limit: z.string().regex(/^(?:[1-9]|[1-4][0-9]|50)$/).optional(),
}).strict();

const ORDER_BY = {
  newest: "created_at DESC",
  name: "name ASC",
  price_asc: "price ASC",
} as const;

export async function searchProducts(
  rawQuery: unknown,
  tenantIdFromVerifiedSession: string,
) {
  const parsed = querySchema.parse(rawQuery);
  const sort = parsed.sort ?? "newest";
  const limit = Number(parsed.limit ?? "20");

  const result = await pool.query(
    `SELECT id, name, price, created_at
     FROM products
     WHERE tenant_id = $1 AND name ILIKE $2
     ORDER BY ${ORDER_BY[sort]}
     LIMIT $3`,
    [tenantIdFromVerifiedSession, "%" + parsed.keyword + "%", limit],
  );

  return result.rows;
}
```

In Express, the HTTP handler can take `req.query` after the router/framework parses the request, run authentication middleware, and call `searchProducts(req.query, verifiedTenantId)`. If `querySchema.parse` fails, the handler should translate the error into `400 Bad Request` (or `422` per contract). Never return raw SQL or stack traces to clients.

**Mechanism analysis:**

1. `rawQuery: unknown` enforces runtime validation; never trust frontend-declared types. `.strict()` rejects out-of-contract fields.
2. `sort` is enum-validated before indexing `ORDER_BY`; what enters SQL is a fixed syntax fragment.
3. `keyword` is passed as the `$2` value. It can contain SQL-syntax-like characters without breaking query structure.
4. `limit` is explicitly parsed and bounded to 1–50, then bound into `$3`.
5. `tenantIdFromVerifiedSession` must be set by authentication from a trusted source; it is bound into `$1` to scope results by tenant.

**Distinguishing SQL injection from wildcards:** In PostgreSQL, `ILIKE` treats `%` and `_` as wildcards. Even when the string is safely bound, if a client supplies these characters, the search scope can broaden. If the feature requires **literal substring matching**, escape wildcards per PostgreSQL `LIKE` rules or use a verified literal search API. This is a **search semantics** issue, separate from SQL injection.

This illustrative code applies to PostgreSQL with the described table/columns. Real systems also need rate limiting, resource authorization checks, proper search indexes, database exception handling, and a stable pagination contract.

## 6. Path Parameters Are Entry Points Too: GET by ID

Parameters in the URL path are often overlooked because they look like identifiers:

```http
GET /api/orders/8c81b9c6-91eb-4c45-9256-f15c66c418b5 HTTP/1.1
Host: shop.example
```

If a handler grabs `req.params.orderId` and concatenates it into SQL, SQLi risk remains. One PostgreSQL approach:

```ts
import { z } from "zod";

const orderIdSchema = z.string().uuid();

export async function getOrderForTenant(
  rawOrderId: unknown,
  verifiedTenantId: string,
) {
  const orderId = orderIdSchema.parse(rawOrderId);

  const result = await pool.query(
    `SELECT id, total, status
     FROM orders
     WHERE id = $1::uuid AND tenant_id = $2`,
    [orderId, verifiedTenantId],
  );

  return result.rows[0] ?? null;
}
```

Here, UUID validation ensures input format; bind parameters ensure the ID cannot become SQL syntax; the `tenant_id` condition scopes access. With complex permission models, the backend must also verify the caller is allowed to view that specific order. When a resource does not exist or is unauthorized, respond according to policies that avoid revealing resource existence (often `404` in certain designs).

## 7. Situations That Easily Cause Confusion

### 7.1. URL Encoding Is Not SQL Escaping

`%27` in a URL can be decoded into `'`. Adding frontend encoding layers does not eliminate the need for backend bind parameters. Let protocol parsers handle URLs under consistent rules; avoid decoding repeatedly and never use `encodeURIComponent` as a SQL injection defense.

### 7.2. Relying Only on Client-Side Validation

A frontend dropdown might only send `sort=newest`, yet any HTTP caller can send a different `sort=...`. The backend must validate the enum and reject everything else. TypeScript types are checked only at build time and do not prove HTTP data matches types at runtime.

### 7.3. Assuming ORMs Are Safe in All Cases

ORMs generally bind parameters in standard APIs, yet raw query APIs or hand-written SQL concatenation can still introduce injection. Verify how the library handles parameters, identifiers, and dynamic expressions. Even a safe tagged-template `sql` helper stays safe only when used via its proper API without breaking binding via raw/unsafe functions.

### 7.4. Thinking SQL Binding Eliminates Authorization Checks

Bind parameters protect **query syntax**, not access permissions. `GET /api/orders/:id` can still be BOLA/IDOR if the backend looks up by ID without scoping owner/tenant or checking roles. Never use `tenantId`, `userId`, or `role` from a GET query to decide caller permissions.

### 7.5. One Value Flowing Through Multiple Sinks

Search results fetched from SQL may be rendered into HTML, JSON, email templates, or LLM prompts. Data from a database does not automatically become safe to render as HTML. When displaying on the web, use context-aware HTML output encoding or `textContent`; with LLMs, keep search content as low-trust data without letting it control tools or application permissions.

## 8. Testing SQL Injection via GET

Run tests in dev/QA environments using synthetic data and least-privilege accounts. The goal is proving query structure stays fixed, values are bound, and other tenants' data cannot leak.

| Test Case | GET Input | Expected Behavior |
| --- | --- | --- |
| Valid search | `?keyword=book&sort=name&limit=10` | Query executes with bind parameters; returns only authorized tenant data. |
| String with apostrophe | `?keyword=O%27Reilly` | Parser yields `O'Reilly`; no SQL syntax error and searches as data. |
| SQLi-like string | `?keyword=%27%20OR%20%271%27%3D%271` | Value remains a bound pattern; does not drop tenant condition. |
| Attempting ORDER BY structure | `?keyword=book&sort=price%20DESC` | `sort` is outside enum and rejected. |
| Invalid limit value | `?keyword=book&limit=100000` | Rejected; does not run out-of-range query. |
| Non-integer limit | `?keyword=book&limit=2.5` | Rejected. |
| Repeated query parameter | `?keyword=book&sort=name&sort=newest` | Schema/parser follows policy; no silent discrepancy across layers. |
| Array/object in query | `?keyword[term]=book` if parser supports nesting | `keyword` is not a string and is rejected. |
| Extra tenant field | `?keyword=book&tenantId=other` | Schema rejects unknown field; not used to change permission scope. |
| Non-UUID ID | `GET /api/orders/not-an-id` | Schema rejects before querying. |
| Cross-tenant ID | `GET /api/orders/{foreign-uuid}` | Returns no unauthorized record, even with a valid ID. |
| Wildcard characters | `?keyword=%25` or `?keyword=_` | Causes no SQLi; verifies wildcard/literal search policy. |
| Unicode and decoding | Percent-encoded Unicode keyword | Parsed once cleanly without altering SQL syntax. |
| Stored then reused data | Keyword saved in search history | Subsequent queries still bind and encode properly when rendered in HTML. |
| Sensitive data in GET | Session token or password in query string | Reject design or move to proper channel; never put secrets in URLs. |

**Do not assert HTTP status alone.** Unit tests can use a mock database driver to verify `queryText` never changes as inputs vary and `values` holds the exact client-supplied values. Integration tests should use multiple tenants and test fixtures to verify real access control alongside parser behavior for repeated parameters, Unicode, and percent-encoding.

A sample test for the search function, using a fake database provided by the test suite, illustrates the idea:

```ts
// Test pseudocode: mock pool.query to record arguments.
const calls: Array<{ sql: string; values: unknown[] }> = [];
pool.query = async (sql: string, values: unknown[]) => {
  calls.push({ sql, values });
  return { rows: [] };
};

await searchProducts(
  { keyword: "' OR '1'='1", sort: "name", limit: "10" },
  "tenant-from-verified-session",
);

expect(calls).toHaveLength(1);
expect(calls[0].sql).toContain("tenant_id = $1");
expect(calls[0].sql).toContain("name ILIKE $2");
expect(calls[0].sql).toContain("ORDER BY name ASC");
expect(calls[0].sql).not.toContain("' OR '1'='1");
expect(calls[0].values[0]).toBe("tenant-from-verified-session");
expect(calls[0].values[1]).toBe("%' OR '1'='1%");
expect(calls[0].values[2]).toBe(10);
```

This is *pseudocode* illustrating the concept; in a real project, dependency-inject the database client or use type/runtime-safe mocks/spies instead of reassigning `pool.query` on a live connection.

## 9. Essential Additional Defenses

### Logging, Caching, and Sensitive Data in URLs

GET URLs frequently appear in browser history, access logs, monitoring systems, analytics, and potentially `Referer` headers depending on referrer policy. **Never put passwords, API keys, session tokens, or sensitive information in query strings.** When logging anomalous requests, record request IDs, error categories, and sanitized/minimized fields; never log full secrets or stack traces.

GET responses can also be cached by browsers, reverse proxies, or CDNs. When returning personal data, configure cache scopes properly (such as `Cache-Control: private, no-store` where appropriate) and verify cache keys/`Vary` headers per architecture. Cache misconfigurations are not SQL injection, yet can still leak data even when queries are safe.

### Database Privileges, Error Handling, and Resource Limits

Use least-privilege database accounts and split read/write permissions by function when feasible. Capping `limit`, query timeouts, rate limits, keyword lengths, and search resources limits abuse impact. Never send raw SQL exceptions to clients; keep error codes stable and internal logs sufficient for diagnosis while scrubbed of sensitive data.

**GET must be designed as a read operation per HTTP semantics**, never using query parameters to execute state-mutating actions. However, keeping GET "read-only" is a protocol/business rule; it does not substitute for SQLi defense if the backend still concatenates data into SQL.

## 10. Checklist for Reviewing a GET Endpoint

1. Are all path/query parameters and relevant cookies/headers listed, with client-controlled fields identified?
2. Is runtime validation enforced for types, lengths, enums, numeric ranges, duplicate parameters, and unknown fields?
3. Is any field concatenated into `SELECT`, `WHERE`, `ORDER BY`, `LIMIT`, table/column names, or raw SQL? If so, is it bound as a **value** or selected from a server-managed syntax mapping?
4. Do all condition values use prepared statements of the driver/ORM? Does query text stay constant as inputs vary?
5. Do non-bindable choices (column names, sort directions, dynamic expressions) have explicit allowlists?
6. Does the parser decode URLs consistently and handle array/object/duplicate parameters per contract?
7. Are resource IDs and tenant/user verified and scoped using server-side sources?
8. Are size limits, pagination, timeouts, rate limits, database privileges, and safe error responses enforced?
9. Are URLs and logs free of secrets? Is caching of personal responses properly configured?
10. Does the test suite cover quotes, percent-encoded characters, SQL-like text, wildcards, invalid sorts, invalid limits, and cross-tenant access?

**Core principle:** GET is merely a transport carrying data to the server. To prevent SQL injection, the backend must keep **client values separate from SQL syntax**, using **binding** for values and **allowlists/mappings** for structure. Validation, authorization, and resource controls strengthen protection, yet cannot replace that core mechanism.
