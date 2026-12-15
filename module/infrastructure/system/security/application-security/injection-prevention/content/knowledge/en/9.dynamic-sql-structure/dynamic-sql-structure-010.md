# Never Append Raw Identifiers: Protecting Dynamic SQL Structure

## 1. The Problem: Data Values Differ From SQL Identifiers

In SQL, an **identifier** is a name used to refer to an object or component of a query, such as a **schema**, **table**, **column**, **alias**, or index name. They differ from **data values** like customer names, order IDs, amounts, or search keywords.

**Never append raw identifiers** means **never concatenating a client-supplied table/column/schema name or SQL syntax fragment directly into a query**. When an application must generate dynamic queries, select structural parts from a fixed set defined by the server; accompanying data values must still be passed separately via parameter binding.

This rule is a core principle of the **Dynamic SQL Structure** chapter in the **Injection Prevention** module. SQL injection arises when low-trust data is interpreted as executable syntax. With dynamic SQL structure, risk lies not only in `WHERE` strings, but also in positions developers often dismiss as "just a column name": `SELECT`, `FROM`, `JOIN`, `ORDER BY`, `GROUP BY`, schema names, or computed expressions.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish **value parameters** from **SQL identifiers**, and understand why placeholders cannot replace column/table names.
- Detect flaws when `req.query.column`, `sort`, `table`, or JSON fields are concatenated into SQL structure.
- Use **allowlists/mappings** from public API names to **server-controlled** identifiers or SQL fragments.
- Understand the role and limits of **identifier quoting**, query builders/ORMs, and database permissions.
- Build tests ensuring client data cannot turn into arbitrary object names or SQL syntax.

## 2. What Happens When Raw Identifiers Are Appended?

A product search API might receive the request:

```http
GET /api/products?sort=price&direction=desc HTTP/1.1
Host: shop.example
```

A common mistake is treating `sort` or `direction` directly as part of SQL:

```ts
// UNSAFE — example solely to recognize the flaw.
const sort = req.query.sort ?? "created_at";
const direction = req.query.direction ?? "DESC";

const sql =
  "SELECT id, name, price FROM products ORDER BY " +
  sort + " " + direction;

const rows = await pool.query(sql);
```

Here, `sort` is no longer a standard SQL value: it is placed where the SQL parser expects a **sort expression**. A caller can send an unauthorized column name, a computed expression, or unexpected syntax. You do not need to rely on a specific payload to identify the vulnerability: **the query's structure already depends on a client-controlled raw string**.

Another anti-pattern uses a caller-selected table name:

```ts
// UNSAFE — raw table name comes from the request.
const table = req.query.table;
const sql = `SELECT * FROM ${table} WHERE owner_id = $1`;
const result = await pool.query(sql, [verifiedUserId]);
```

Although `verifiedUserId` is bound with `$1`, the table name remains directly concatenated syntax. A sufficiently privileged DB role may allow querying the wrong table, exceeding business scope; certain strings can also trigger SQL errors or injection opportunities depending on context.

**Not every DBMS or driver allows multiple SQL statements in one call**, yet disallowing multi-statements does not make appending raw identifiers safe. Altering the columns, expressions, table, or logic of *a single* query is already enough to cause security consequences.

## 3. Why Can't Column or Table Names Be Bound With `$1`?

Prepared statements separate **query text** from **data values**. Safe example:

```ts
await pool.query(
  "SELECT id, name FROM public.products WHERE tenant_id = $1 AND id = $2",
  [verifiedTenantId, productId],
);
```

The database treats `$1` and `$2` as **values**, not column names or SQL keywords. Therefore, the following two attempts **do not produce the intended result**:

```ts
// SEMANTICALLY WRONG — not a way to select a dynamic column.
await pool.query(
  "SELECT id, name FROM public.products ORDER BY $1",
  ["price"],
);

// SYNTAX ERROR at the table/identifier position.
await pool.query(
  "SELECT id, name FROM $1 WHERE tenant_id = $2",
  ["public.products", verifiedTenantId],
);
```

In the `ORDER BY $1` example, PostgreSQL treats the placeholder as **a value expression** rather than resolving `"price"` to the `price` column; this is not equivalent to `ORDER BY price`. At the table position, `FROM $1` is invalid SQL grammar because that position requires a *relation/identifier*, not an expression value.

**Conclusion:** bind parameters are for values; to select SQL identifiers under control, you need **mappings or type-appropriate identifier APIs**, combined with policies governing which objects may be used.

## 4. Trust Boundary: Caller Picks Intent, Server Picks Syntax

```mermaid
flowchart LR
    A["GET/JSON/cookie: sort, fields, filter"] --> B["Parser + schema validation"]
    B --> C["Enum and authorization"]
    C --> D["Server-defined mapping"]
    D --> E["SQL text with fixed identifiers"]
    B --> F["Value parameters"]
    E --> G["Database driver"]
    F --> G
    G --> H["Least-privilege database role"]
```

Instead of letting clients specify **SQL fragments**, APIs should publish **business choices**:

| Allowed client choice | How the server translates it | Protection mechanism |
| --- | --- | --- |
| `sort=price` | `p.price` | Enum + mapping in code. |
| `sort=created` | `p.created_at` | Enum + mapping in code. |
| `direction=desc` | `DESC` | Enum + mapping to fixed keyword. |
| `fields=name,price` | List of selectable permitted columns | Split and validate each field name; map each item; cap item count. |
| `filterField=status` | `p.status` | Enum + mapping; operators from a fixed set. |
| `filterValue=active` | A data value | Bind parameter `$n`; never insert raw into SQL. |
| `table=...` | **Do not let clients pick raw tables** | Design explicit endpoints/resources; if genuinely required, use an authorized resource registry. |
| `tenant=...` | Never decide tenant scope from this input | Read identity/tenant from verified session/token, then enforce permissions. |

Key distinction: `sort=price` is an **intent permitted by the API contract**, not a command saying "execute the SQL string `price` I supplied". The server decides the corresponding SQL fragment.

### Do Not Conflate Structural Controls With Value Controls

- **Identifier/structure:** use allowlists, mappings, or builders producing identifiers from trusted sources.
- **Value:** use parameterized queries / bind parameters.
- **Authorization:** decide whether the user/tenant may view that object and those fields.
- **Resource controls:** limit column counts, query complexity, pagination, timeouts, rate limits, and DB privileges.

A `sort` field matching an enum does not prove the caller may view every tenant's data. A properly bound `WHERE` value does not make a raw table name safe.

## 5. TypeScript Example: Safely Selecting Sort Columns With PostgreSQL

Suppose `GET /api/products` lets users search products within an authenticated tenant and sort by `created`, `name`, or `price`. The example schema has table `public.products` with `tenant_id`, `id`, `name`, `price`, `created_at`, and `status` (stored as text).

**GET query contract:**

- `sort`: enum `created`, `name`, `price`; defaults to `created`.
- `direction`: enum `asc` or `desc`; defaults to `desc`.
- `q`: search string up to 80 UTF-16 code units, non-empty after trimming if provided.
- `status`: optional `active` or `archived`.
- `limit`: digit string from `1` to `100`, defaults to `20`.
- `tenant_id`: **never** taken from query parameters; sourced from verified session/token middleware.

```ts
import { z } from "zod";
import { Pool } from "pg";

const pool = new Pool();

const querySchema = z.object({
  sort: z.enum(["created", "name", "price"]).default("created"),
  direction: z.enum(["asc", "desc"]).default("desc"),
  q: z.string().trim().min(1).max(80).optional(),
  status: z.enum(["active", "archived"]).optional(),
  limit: z.string()
    .regex(/^(?:[1-9]|[1-9][0-9]|100)$/)
    .default("20"),
}).strict();

// Contains only developer-defined SQL fragments.
const SORT_COLUMN_SQL = {
  created: "p.created_at",
  name: "p.name",
  price: "p.price",
} as const;

const SORT_DIRECTION_SQL = {
  asc: "ASC",
  desc: "DESC",
} as const;

export async function listProducts(
  rawQuery: unknown,
  tenantIdFromVerifiedSession: string,
) {
  const input = querySchema.parse(rawQuery);

  const queryText = `
    SELECT p.id, p.name, p.price, p.created_at
    FROM public.products AS p
    WHERE p.tenant_id = $1
      AND ($2::text IS NULL OR p.name ILIKE '%' || $2 || '%')
      AND ($3::text IS NULL OR p.status = $3)
    ORDER BY ${SORT_COLUMN_SQL[input.sort]}
             ${SORT_DIRECTION_SQL[input.direction]}, p.id ASC
    LIMIT $4
  `;

  const values = [
    tenantIdFromVerifiedSession,
    input.q ?? null,
    input.status ?? null,
    Number(input.limit),
  ];

  const result = await pool.query(queryText, values);
  return result.rows;
}
```

### Why Does SQL Structure Not Depend on Raw Input?

1. `querySchema` validates HTTP inputs at runtime. Strings like `"price DESC"`, objects, arrays, or extra parameters are rejected for `sort`.
2. `SORT_COLUMN_SQL` and `SORT_DIRECTION_SQL` hold only server-defined SQL constants. Only after passing enum validation are `sort`/`direction` used to pick fragments.
3. `tenantId`, keyword `q`, `status`, and `limit` are passed separately in `values` as `$1` through `$4`.
4. `tenant_id = $1` scopes results to the verified tenant. Production apps must still enforce permissions appropriate to resources, roles, and fields.
5. `p.id ASC` is a fixed secondary key stabilizing order when multiple products share the same price or creation time. For pagination over rapidly changing data, keyset pagination or a clearer ordering contract may be needed.

**Note on `ILIKE`:** PostgreSQL treats `%` and `_` in patterns as wildcards. Binding `q` stops SQL injection, yet **does not** turn wildcards into literal characters. If exact literal substring matching is required, escape wildcards per `LIKE` rules with a consistent escape character. That is a search-semantics issue, not an identifier-injection vulnerability.

In production code, the HTTP handler must catch Zod errors and return `400` or `422` per contract; enforce timeouts, indexes, and request limits; and never expose raw queries or DB connection details in client error responses.

## 6. Dynamically Selecting `SELECT` Columns, `GROUP BY`, and Filters

Reporting apps often need callers to choose a subset of returned columns. That is a legitimate requirement, yet never take `fields` and concatenate it straight into `SELECT`:

```ts
// UNSAFE: raw fields is a client-controlled SQL fragment.
const sql = `SELECT ${req.query.fields} FROM public.products`;
```

Instead, define a list of valid **field keys** and map each key to a fixed column/expression. Cap column counts and verify read permissions for each column:

```ts
const VISIBLE_COLUMNS = {
  id: "p.id",
  name: "p.name",
  price: "p.price",
  createdAt: "p.created_at",
} as const;

const fieldListSchema = z.array(
  z.enum(["id", "name", "price", "createdAt"]),
).min(1).max(4);

function selectColumns(rawKeys: unknown): string {
  const keys = fieldListSchema.parse(rawKeys);
  const uniqueKeys = [...new Set(keys)];
  return uniqueKeys.map((key) => VISIBLE_COLUMNS[key]).join(", ");
}

// Example service call after schema validation and authorization.
const columnsSql = selectColumns(["id", "name"]);
const sql = `SELECT ${columnsSql}
             FROM public.products AS p
             WHERE p.tenant_id = $1`;
const rows = await pool.query(sql, [tenantIdFromVerifiedSession]);
```

This illustrates **safe dynamic structure**: even though `columnsSql` is interpolated into SQL, it is built exclusively from application-defined constants. Never let raw values act as column expressions, aliases, function names, or SQL keywords. In practice, you can replace this fixed list with a query builder offering safe identifier nodes; check how the library distinguishes identifiers from raw SQL.

**Column authorization matters greatly:** if an API table holds sensitive data like `internal_note`, `salary`, or `secret`, never add them to the allowlist merely because those columns exist. Permitted fields may differ across roles/operations; mappings and policies must reflect that.

### Dynamic Filters and Operators

An API may permit filtering by `status`, `category`, or `price`. Never accept raw SQL like `field=price&operator=>=&value=100` and concatenate both `field` and `operator` into the query. Choose **field** and **operator** from fixed mappings, verify which combinations make sense, and bind **value**. For instance, `price` allows only numeric comparisons, `status` allows only equality against an enum, and `created_at` may allow validated time ranges.

`GROUP BY`, `JOIN`, aggregate function names, and reporting expressions follow the same rule: the server predefines allowed report shapes, controls relationships among them, and enforces access permissions. Never accept a `groupBy` or `joinClause` string and treat it as a "simple identifier".

## 7. What Is Identifier Quoting, and Why Is It Not Enough?

In PostgreSQL, identifiers can be enclosed in double quotes: `"column_name"`. When building dynamic SQL in places that **genuinely** need variable identifiers (e.g., internal admin tooling), you can use **dialect-accurate** quoting so an object name is parsed as **a single identifier**, not arbitrary SQL tokens.

For example, in PostgreSQL, `format` uses `%I` for **identifiers** and `%L` for literals. In PL/pgSQL, a common pattern is:

```sql
-- Example for trusted admin tasks, not public APIs.
-- schema_name and table_name still require authorization before use.
EXECUTE format(
  'SELECT count(*) FROM %I.%I WHERE owner_id = $1',
  schema_name,
  table_name
)
USING verified_owner_id;
```

In this example:

- `%I` quotes identifiers using PostgreSQL syntax, adding double quotes when required, rather than performing raw string concatenation.
- `USING` passes `verified_owner_id` as a **bound value**, keeping it out of `format`.
- **Quoting does not decide authorization**. If callers can still choose any table readable by the DB role, the app can leak data in a completely syntactically valid query.
- For multi-part names (schema + table), quote **each component**. Never treat `"schema.table"` as equivalent to `"schema"."table"`.
- Control privileges, object-owning schemas, and `search_path`, especially with stored procedures or `SECURITY DEFINER` functions.

Thus, **identifier quoting is a syntactic safety mechanism**, whereas **allowlists/authorization enforce semantic and access safety**. A library providing `identifier(name)` or driver-level quoting never makes an arbitrary table name an authorized resource.

### Why Shouldn't You Write Your Own Identifier-Quoting Function?

Escaping rules, case sensitivity, Unicode handling, nested quotes, null bytes, and multi-part names vary by SQL dialect. Manually concatenating `"` + `input` + `"` or replacing a few characters is error-prone. When dynamic identifiers are unavoidable, prefer **the quoting API of a maintained driver/query builder** and control the source of names. Avoid writing a generic "SQL escape" function shared across values, identifiers, and expressions.

## 8. Advanced Scenarios Requiring Special Care

### 8.1. Multiple Tenants, Schemas, or Monthly Tables

A multi-tenant design might store data in separate schemas. Never use `req.query.tenantSchema` directly to select tables. Verify the caller, query a **server-side tenant registry**, map to the authorized schema, and quote properly if needed. Consider a shared schema with `tenant_id` and row-level security when architecturally appropriate; there is no single mandatory approach for every system.

If tables are partitioned monthly, clients can simply select a valid date range; the server decides the partition/table from trusted registry and metadata. Physical table names should not become open parameters in public APIs.

### 8.2. ORMs and Query Builders Do Not Automatically Eliminate All SQLi

ORMs generally help avoid SQLi when using typed query-builder APIs and bound values. Yet escape hatches like `raw`, `unsafe`, `literal` strings, or manually interpolated SQL templates can still introduce input into SQL structure. Inspect every API and ask:

- Is this argument a bound **value** or a **SQL fragment**?
- Are identifiers drawn from server-controlled schemas/metadata or raw from requests?
- Does the query builder offer enum/safe-identifier-node APIs for columns/`orderBy`?
- Do raw APIs still enforce table/column access permissions and tenant conditions?

Never judge code safe merely because it "uses an ORM".

### 8.3. Identifier Quoting Is Not HTML Output Encoding

HTML encoding, URL percent-encoding, Unicode normalization, and SQL identifier quoting address **different contexts**. A URL-encoded column name can still be decoded by a parser before reaching SQL. An HTML-escaped column name can break queries without providing safety. Choose the mechanism tailored to where data is interpreted.

### 8.4. Other Indirect SQL Fragments

Raw `direction` (`ASC`/`DESC`), `NULLS FIRST/LAST`, aggregate names, `JOIN`, `COLLATE`, `OFFSET`, `LIMIT`, `HAVING`, and sort expressions can all affect query structure or cost. Even though some positions accept bind parameters (such as `LIMIT` in PostgreSQL), other keywords and structures must still be chosen from fixed value sets or safe query-builder APIs.

Even without SQLi, permitting sorting on expensive computed columns, large table joins, or exposing many fields can lead to resource abuse. Beyond allowlists, enforce limits on combinations, complexity, and permissions.

## 9. Testing: Proving Identifiers Never Come From Raw Input

The testing goal is confirming **query text varies only within the set of server-permitted structures**, while **caller data stays inside bind parameters**. Do not rely solely on HTTP status codes or whether one specific attack string causes an error.

| Test Case | Input | Expected Behavior |
| --- | --- | --- |
| Valid sort | `sort=price&direction=asc` | Query uses `p.price ASC` from mapping; data stays in bind values. |
| Default sort | Missing `sort` | Picks `p.created_at` from mapping; never uses arbitrary raw SQL. |
| SQL-fragment string | `sort=price DESC` | Rejected by enum; never enters `ORDER BY`. |
| Comment-like string | `sort=name--` | Rejected as outside enum. |
| Arbitrary table name | `table=other_table` | Rejected/ignored by strict schema; never changes `FROM public.products`. |
| Unauthorized schema name | `tenantSchema=private` | Never used as schema name; tenant resolved server-side. |
| Invalid sort direction | `direction=ascending` | Rejected as outside `asc`/`desc` enum. |
| Array/object instead of scalar | `sort[]=price` or JSON object | Rejected by schema, never coerced to SQL string. |
| Duplicate GET parameters | `sort=price&sort=name` | Parser/backend handles under a clear policy; no ambiguity. |
| Keyword with quotes | `q=O%27Reilly` | Remains data value `$2`, does not alter query text. |
| SQLi-like keyword | `q=%27%20OR%201%3D1` | Bound as data if schema allows, never removes tenant clause. |
| Out-of-enum status | `status=deleted` | Rejected, never turns into SQL operator/expression. |
| Limit over 100 | `limit=10000` | Rejected before DB. |
| Disallowed field | Requesting `internal_note` in `fields` | Rejected per allowlist or column authorization policy. |
| Attempting tenant switch | Adding `tenant_id=other` in query | Does not alter `tenantIdFromVerifiedSession`. |
| Multi-field structure | Repeating `fields=name,price,...` over limit | Rejected, preventing overly broad or complex queries. |
| Encoding/Unicode tricks | Strange identifiers, percent-encoded, fullwidth strings | Never "repaired" into arbitrary identifiers after validation. |
| Stored data | Value matching a DB column/table name | When reused, still bound as value or selected via mapping. |

### Unit Tests Inspecting Query Text and Values

One strategy is dependency-injecting the database client or mocking `pool.query` to capture the SQL text and parameter array. *Pseudocode* example:

```ts
const captured: Array<{ sql: string; values: unknown[] }> = [];

mockPool.query = async (sql, values) => {
  captured.push({ sql, values });
  return { rows: [] };
};

await listProducts(
  { sort: "price", direction: "asc", q: "' OR 1=1 --", limit: "10" },
  "tenant-from-verified-session",
);

expect(captured).toHaveLength(1);
expect(captured[0].sql).toContain("ORDER BY p.price ASC");
expect(captured[0].sql).toContain("p.tenant_id = $1");
expect(captured[0].sql).not.toContain("' OR 1=1 --");
expect(captured[0].values).toEqual([
  "tenant-from-verified-session",
  "' OR 1=1 --",
  null,
  10,
]);
```

In real applications, you should not directly monkey-patch a shared DB client just for testing; use dependency injection, a fake query executor, or a test framework spy. The critical check is proving `q` never appears as SQL structure, while fragments `p.price` and `ASC` come strictly from fixed mappings.

Integration tests should also cover tenant authorization, sensitive-column access control, query timeouts, error handling, and parser differences for duplicate or URL-encoded inputs.

## 10. Common Mistakes

- **"Using `$1` to pass a column name is enough."** Placeholders represent values; they never become SQL identifiers.
- **"Identifiers have no quotes, so they aren't dangerous."** SQL parsers accept many syntactic constructs without quotes, especially in `ORDER BY` and expressions.
- **"We quoted the identifier, so any table is allowed."** Identifier quoting addresses syntax, not authorization or business scope.
- **"Just blocklist semicolons or dangerous keywords."** SQLi does not require multiple statements; blocklists miss variants and break valid inputs.
- **"`ORDER BY` only changes ordering, so it's not security-relevant."** Raw expressions can influence results, query cost, or trigger unintended behavior.
- **"ORMs prevent SQL injection for every API."** Raw/unsafe APIs can still build dynamic SQL from untrusted input.
- **"Validating identifiers with an alphanumeric regex is enough."** A syntactically valid column name is not necessarily authorized to query; use mappings and policies.
- **"If a column exists in the database, clients can pick it."** Columns with sensitive data still require field-level and use-case authorization.
- **"Unicode normalization or URL-decoding makes it safe."** Canonicalization does not replace identifier mapping or parameter binding.
- **"Values are bound, so the whole query is safe."** Raw table/column names, joins, operators, `ORDER BY`, and `COLLATE` can still be injection points.

## 11. Code Review Checklist

1. Are `req.query`, `req.body`, paths/cookies, or untrusted configs concatenated anywhere into **table/column/schema/alias names**, `ORDER BY`, `GROUP BY`, `JOIN`, or raw SQL?
2. Are dynamic fields represented as **business enums** mapped to fixed server SQL fragments?
3. Are identifiers and structural components drawn strictly from an allowed set, excluding raw client strings and not relying on character blocklists?
4. Do all filter/search/tenant/status/limit values use bind parameters matching the driver and dialect?
5. Are any unavoidably dynamic identifiers quoted via dedicated APIs and **independently authorized**?
6. For multi-tenant/dynamic schemas, do resource names come from a server-side registry and verified session?
7. Are ORM or query-builder raw query APIs ever used to turn user input into SQL fragments?
8. Are sensitive fields, out-of-scope tables, schema grants, `search_path`, and DB roles properly restricted?
9. Are column counts, sort key counts, join/group complexity, limits, timeouts, and rate limits enforced?
10. Do tests confirm query text holds only fixed fragments and untrusted data stays in bind values?

**Core principle:** **never append raw SQL identifiers from low-trust sources**. Let clients choose **contract-permitted intent**, while the server chooses **column/table/schema names and SQL fragments from allowlists or mappings**; pass all data values via **parameter binding**. Identifier quoting, type validation, authorization, and least-privilege DB roles are complementary defense layers—none replaces the others.
