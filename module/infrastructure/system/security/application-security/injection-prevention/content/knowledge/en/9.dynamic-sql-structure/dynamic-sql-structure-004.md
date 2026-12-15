# Filter Operator Allowlist

## Learning Objectives

After this lesson, you will be able to:

- Explain **filter operator allowlists**: permitting only pre-designed filter operators **per field**, rather than placing client-supplied operators directly into SQL statements.
- Distinguish the three components of a dynamic filter: **field (filtered column)**, **operator (comparison operation)**, and **value (data)**; state the specific defense for each component.
- Write a simple query builder in JavaScript and PostgreSQL where **syntax** comes from server code and **values** pass through bind parameters.
- Properly handle `=`, `>=`, `<=`, `IN`, `LIKE/ILIKE`, `IS NULL`, `BETWEEN`, `AND/OR`, while knowing when **not** to grant an operator.
- Combine structural limits, data types, complexity bounds, tenant authorization conditions, and SQL injection testing.
- Recognize points that remain risky even when an application uses an ORM, JSON filters, or prepared statements.

This lesson belongs to the **Dynamic SQL Structure** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The focus is **SQL injection** in positions that cannot be solved solely by binding values, especially when users are allowed to choose fields and filter operators. These principles also help distinguish SQL injection from authorization bugs, NoSQL operator injection, and other injection classes.

## 1. Why Do Dynamic Filter Queries Need an Operator Allowlist?

A transaction listing page often lets users configure filters:

- Status **equals** `paid`.
- Amount **greater than or equal to** 100,000 VND.
- Creation date **before** a timestamp.
- Customer email **contains** a substring.

The feature cannot use a single static query for every combination. The application must assemble certain different SQL parts depending on the selections. However, **allowing users to choose an operator does not mean granting permission to enter arbitrary SQL syntax**.

Example business request:

~~~json
{
  "filters": [
    { "field": "status", "op": "eq", "value": "paid" },
    { "field": "amountCents", "op": "gte", "value": 100000 }
  ]
}
~~~

The application can translate the request into the query:

~~~sql
SELECT id, status, amount_cents
FROM transactions
WHERE tenant_id = $1
  AND status = $2
  AND amount_cents >= $3
ORDER BY created_at DESC
LIMIT 100;
~~~

The `=` and `>=` symbols in SQL must be **decided by the server** after confirming that `eq` and `gte` are authorized choices for each respective field. Values like `paid` and `100000` live in the separate parameter list.

A **filter operator allowlist** is a policy declaring **which filter operations are permitted** on each business field, along with their corresponding value types and bounds. It is not merely a list of allowed characters in an input string.

## 2. Trust Boundaries: Field, Operator, and Value

A dynamic filter has at least three parts, and they do not share the same security role:

| Component | Example client proposal | Role when translated to SQL | Primary Defense |
| --- | --- | --- | --- |
| **Field** | `amountCents` | Identifies **SQL column/expression** | Map business name to a fixed SQL identifier or expression |
| **Operator** | `gte` | Identifies **comparison syntax**, such as `>=` | **Per-field** allowlist; map to fixed syntax |
| **Value** | `100000` | Data being compared | Type/range validation and **bind parameter** |
| **Combining logic** | `AND`, `OR` | Changes how clauses combine | Bounded logical policy or AST, proper parentheses |
| **Authorization scope** | Not client-decided | Restricts tenant, owner, object | Server-generated conditions and independent authorization |

A *structured* JSON input is not automatically safe. If the application lets clients supply `op: "OR 1=1 --"` or `field: "secret_column"` and concatenates it directly into SQL, the client still controls syntax.

~~~mermaid
flowchart LR
  C["Client: field / op / value"] --> V["Server-side schema and allowlist"]
  V --> F["Field → fixed SQL fragment"]
  V --> O["Operator → fixed SQL fragment"]
  V --> P["Value → bind parameter"]
  F --> Q["Query builder"]
  O --> Q
  P --> Q
  A["Verified identity and permissions"] --> Q
  Q --> DB["SQL with controlled structure"]
~~~

Ask during review: *Does any client-supplied string appear verbatim in the SQL text where the parser interprets it as an operator, column name, or logical clause?* If so, that point requires re-evaluation.

## 3. Anti-Pattern: Concatenating Operators and Field Names From Requests

Suppose the client sends `field`, `op`, and `value`. The code below is flawed:

~~~js
// UNSAFE: field, op, and value can all become SQL syntax.
const { field, op, value } = req.body.filter;

const sql =
  "SELECT id FROM transactions WHERE " +
  field + " " + op + " '" + value + "'";

const result = await db.query(sql);
~~~

Three boundaries are broken here:

1. `field` becomes a SQL identifier or expression.
2. `op` becomes an operator and can turn into multiple syntax components.
3. `value` is wrapped in manual quotes, allowing data to break out of literal boundaries.

Even if you fix only `value` with a placeholder while leaving the other two concatenations intact, the code is still insufficiently safe:

~~~js
// STILL RISKY: field and op come verbatim from the client.
const sql =
  "SELECT id FROM transactions WHERE " +
  req.body.field + " " + req.body.op + " $1";

await db.query(sql, [req.body.value]);
~~~

**Prepared statements only protect bound values.** They do not certify that the entire SQL text is server-controlled. Column names, operators, sort directions, and parenthesization must be handled with separate controls.

## 4. Building a Per-Field Allowlist Matrix

Do not create a single global operator list and allow every column to use all of them equally. Certain operators may be syntactically valid yet semantically wrong, leak data, or create very expensive queries.

Example policy for a transaction search page:

| Public Field | Internal SQL Column | Value Type | Allowed Operators | Limits |
| --- | --- | --- | --- | --- |
| `status` | `status` | Enum | `eq`, `in` | `paid`, `pending`, `refunded`; array of 1–3 values |
| `amountCents` | `amount_cents` | Integer | `gte`, `lte` | 0 to 10¹² |
| `createdAt` | `created_at` | UTC Timestamp | `gte`, `lt` | Canonical timestamp string |
| `customerEmail` | `customer_email` | String | `eq`, `contains` | 1–254 characters |
| `internalNotes` | Not exposed externally | N/A | **No operators** | Cannot be queried via this API |

Validity is a **(field, operator, value)** relationship, not three independent allowlists:

- `status + eq + "paid"`: valid.
- `status + gte + "paid"`: rejected, because ordering comparison is meaningless for status in this API.
- `amountCents + gte + 100000`: valid.
- `amountCents + contains + 100000`: rejected.
- `internalNotes + eq + "..."`: rejected even though `eq` is valid for another field.

Think **deny by default**: when adding a new field or operator, update the contract, SQL translation logic, permission tests, and cost analysis. Never automatically enable all operators across all fields.

### Why Disallow `ne`, `notIn`, or `regex` by Default?

- `ne`/`notIn` can expand the result set and increase scan costs; some fields should not allow negation searches.
- `regex` or arbitrary search expressions can introduce unpredictable costs, behave differently across databases, and impair index usage.
- Operators that are valid in SQL may still be invalid regarding **business logic or authorization**.

If a new operator is genuinely needed, grant it intentionally, define the value type, bound length/complexity, and test against realistic data.

## 5. Defining a Narrow Request Contract

A simple design for `POST /api/transactions/search`:

~~~json
{
  "filters": [
    { "field": "status", "op": "in", "value": ["paid", "pending"] },
    { "field": "createdAt", "op": "gte", "value": "2026-01-01T00:00:00.000Z" }
  ]
}
~~~

Set explicit bounds:

1. The body is an object with exactly one field, `filters`.
2. `filters` is an array of 0–8 items; an empty array means **no additional business filters**, not dropping tenant limits or security conditions.
3. Each item is an object with exact keys `field`, `op`, and `value`.
4. The `field/op` pair must exist in the **allowlist matrix**.
5. `value` must match the type, domain, and limits corresponding to that pair.
6. Conditions in this example combine with **AND**; clients cannot send raw SQL or arbitrary `OR/NOT` ASTs.
7. Results are sorted and capped by the server; every query always includes server-generated tenant conditions.

JSON Schema can describe the overall structure:

~~~json
{
  "type": "object",
  "required": ["filters"],
  "additionalProperties": false,
  "properties": {
    "filters": {
      "type": "array",
      "maxItems": 8,
      "items": {
        "type": "object",
        "required": ["field", "op", "value"],
        "additionalProperties": false,
        "properties": {
          "field": { "type": "string" },
          "op": { "type": "string" },
          "value": {}
        }
      }
    }
  }
}
~~~

The schema above **is not the complete validation**. A production schema can use `oneOf`/`if-then` to constrain each field/op/value combination, or the application can enforce this in code. In particular, `value: {}` in JSON Schema means the type is unconstrained: **never stop at this illustrative schema**.

## 6. Implementation Example With Node.js and PostgreSQL

We construct the query from a declared set of fields/operators, leaving no path for clients to pass verbatim SQL expressions.

### 6.1. Server-Owned Field/Operator Policy

~~~js
const OPERATOR_ALLOWLIST = Object.freeze({
  status: new Set(["eq", "in"]),
  amountCents: new Set(["gte", "lte"]),
  createdAt: new Set(["gte", "lt"]),
  customerEmail: new Set(["eq", "contains"])
});

const STATUSES = new Set(["paid", "pending", "refunded"]);

class InvalidFilter extends Error {
  constructor(message) {
    super(message);
    this.name = "InvalidFilter";
  }
}

function reject(message) {
  throw new InvalidFilter(message);
}

function isUtcTimestamp(value) {
  return (
    typeof value === "string" &&
    /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value) &&
    !Number.isNaN(Date.parse(value)) &&
    new Date(value).toISOString() === value
  );
}

function escapeLikeLiteral(value) {
  // '!' acts as the escape character for % and _, while also escaping '!' itself
  return value.replace(/[!%_]/g, ch => "!" + ch);
}
~~~

**Note on timestamps:** `isUtcTimestamp` illustrates validating a fixed canonical UTC format for this demo API; other products may accept offsets or different precision, provided there are explicit parsing/normalization rules.

### 6.2. Building SQL and the Parameter List

~~~js
function buildTransactionSearch(filters, tenantId) {
  if (!Array.isArray(filters) || filters.length > 8) {
    reject("invalid filter count");
  }

  // Tenant policy is always added by the server.
  const clauses = ["tenant_id = $1"];
  const values = [tenantId];

  function bind(value) {
    values.push(value);
    return "$" + values.length;
  }

  for (const f of filters) {
    if (!f || typeof f !== "object" || Array.isArray(f)) {
      reject("filter must be an object");
    }

    const keys = Object.keys(f);
    if (keys.length !== 3 ||
        !["field", "op", "value"].every(k => Object.hasOwn(f, k))) {
      reject("unexpected filter shape");
    }

    if (typeof f.field !== "string" ||
        typeof f.op !== "string" ||
        !Object.hasOwn(OPERATOR_ALLOWLIST, f.field) ||
        !OPERATOR_ALLOWLIST[f.field].has(f.op)) {
      reject("field/operator not allowed");
    }

    // Only permitted fields and operators reach the branches below.
    if (f.field === "status") {
      if (f.op === "eq") {
        if (typeof f.value !== "string" ||
            !STATUSES.has(f.value)) {
          reject("invalid status");
        }
        clauses.push("status = " + bind(f.value));
      } else {
        if (!Array.isArray(f.value) ||
            f.value.length < 1 || f.value.length > 3 ||
            f.value.some(v => typeof v !== "string" ||
                              !STATUSES.has(v))) {
          reject("invalid status list");
        }
        clauses.push("status = ANY(" + bind(f.value) + "::text[])");
      }
      continue;
    }

    if (f.field === "amountCents") {
      if (!Number.isSafeInteger(f.value) ||
          f.value < 0 || f.value > 1000000000000) {
        reject("invalid amount");
      }
      const opSql = f.op === "gte" ? ">=" : "<=";
      clauses.push("amount_cents " + opSql + " " + bind(f.value));
      continue;
    }

    if (f.field === "createdAt") {
      if (!isUtcTimestamp(f.value)) {
        reject("invalid timestamp");
      }
      const opSql = f.op === "gte" ? ">=" : "<";
      clauses.push(
        "created_at " + opSql + " " + bind(f.value) + "::timestamptz"
      );
      continue;
    }

    if (f.field === "customerEmail") {
      if (typeof f.value !== "string" ||
          f.value.length < 1 || f.value.length > 254) {
        reject("invalid email filter");
      }

      if (f.op === "eq") {
        clauses.push("customer_email = " + bind(f.value));
      } else {
        const pattern = "%" + escapeLikeLiteral(f.value) + "%";
        clauses.push(
          "customer_email ILIKE " + bind(pattern) + " ESCAPE '!'"
        );
      }
      continue;
    }
  }

  return {
    text:
      "SELECT id, status, amount_cents, created_at " +
      "FROM transactions WHERE " + clauses.join(" AND ") +
      " ORDER BY created_at DESC LIMIT 100",
    values
  };
}
~~~

Here the SQL text is assembled strictly from:

- **Constant fragments** in application code.
- Operators `>=`, `<=`, or `<` selected by code branches **after the allowlist check**.
- Parameter markers `$n` generated by `bind` from an internal counter.

Client data appears solely in `values`; there is no `sql += f.op` or `sql += f.field`.

These boundary checks can also be implemented using an appropriate query builder/ORM; what matters is the **security semantics**, not the specific library.

### 6.3. Endpoint Integration

~~~js
app.post("/api/transactions/search", requireAuth, async (req, res) => {
  if (!req.auth.permissions.includes("transactions:read")) {
    return res.sendStatus(403);
  }

  const body = req.body;
  if (!body || typeof body !== "object" || Array.isArray(body) ||
      Object.keys(body).length !== 1 ||
      !Object.hasOwn(body, "filters")) {
    return res.sendStatus(400);
  }

  let statement;
  try {
    // req.auth.tenantId comes from a server-verified session/token.
    statement = buildTransactionSearch(body.filters, req.auth.tenantId);
  } catch (err) {
    if (err instanceof InvalidFilter) {
      return res.status(400).json({ error: "invalid_filter" });
    }
    throw err;
  }

  const result = await db.query(statement.text, statement.values);
  return res.json({ items: result.rows });
});
~~~

`requireAuth`, `app`, and `db` are illustrative placeholders for this example application. In a real system, add body-size limits at the gateway/parser, framework-appropriate async error handling, database timeouts, pagination policy, and per-object permissions if needed.

### 6.4. Example Constructed Query

Given these two filters:

~~~json
[
  { "field": "status", "op": "eq", "value": "paid" },
  { "field": "amountCents", "op": "gte", "value": 100000 }
]
~~~

The logical result is:

~~~sql
SELECT id, status, amount_cents, created_at
FROM transactions
WHERE tenant_id = $1
  AND status = $2
  AND amount_cents >= $3
ORDER BY created_at DESC
LIMIT 100;
~~~

Separate parameter list:

~~~js
[tenantIdFromServer, "paid", 100000]
~~~

If the client sends an `op` not in the allowlist such as `"raw"`, `"ne"`, or a string carrying SQL syntax, the API returns an error before constructing SQL and never builds a query with that operator string.

## 7. Choosing Operators by Semantics, Not Just SQL Syntax

The equals sign `=` works across many types, yet not every comparison makes sense for every field.

### 7.1. Equality: `eq`

- Suitable for statuses, IDs, enums, and exact-match fields.
- Value must be validated against its concrete type.
- SQL uses `field = $n`; the field name must be chosen by the server.
- For nullable columns, `= NULL` does not behave like a standard null check.

### 7.2. Range: `gt/gte/lt/lte`

- Suitable for quantities, monetary amounts, and dates.
- For money, prefer integer minor units or an appropriate decimal type rather than arbitrary floating-point currency comparisons.
- Timestamps require explicit timezone and format rules.
- Bound ranges tightly enough or limit result counts to avoid huge table-scan queries.

### 7.3. Membership: `in`

- Value is an **array of values**, not a SQL fragment.
- Validate item count, per-item type, enum membership, and duplicates if required by policy.
- Use list binding or driver-supported array parameters.
- Never join `value.join(",")` into `IN (...)` syntax.

### 7.4. Pattern Matching: `contains`, `startsWith`, `endsWith`

- These are **business operators**, so do not accept raw SQL `LIKE pattern` strings from clients if the product only needs literal substring matching.
- The server decides whether to add leading/trailing `%`.
- Bind the pattern as a single value.
- Escape wildcard characters if the intent is **literal text** matching.

This separation keeps API semantics stable even when SQL dialects or libraries change.

## 8. `LIKE` and `ILIKE`: Two Distinct Semantic Layers

You can write SQL free of injection while still suffering unintended search behavior if clients enter wildcard characters.

For example:

~~~js
const result = await db.query(
  "SELECT id FROM contacts WHERE name ILIKE $1",
  ["%" + keyword + "%"]
);
~~~

The SQL text does not change. However, if `keyword` contains `%` or `_`, the database still interprets them as pattern wildcards.

If the business operator is `containsLiteral` (contains literal substring), escape according to **LIKE syntax**:

~~~js
function escapeLikeLiteral(value) {
  return value.replace(/[!%_]/g, ch => "!" + ch);
}

const pattern = "%" + escapeLikeLiteral(keyword) + "%";

const result = await db.query(
  "SELECT id FROM contacts WHERE name ILIKE $1 ESCAPE '!'",
  [pattern]
);
~~~

In PostgreSQL, `ESCAPE '!'` defines `!` as the escape character; `%` and `_` inside the input are treated as literal characters when prefixed with `!`. This is a pattern-semantics policy, **distinct from SQL parameterization**.

If a product intentionally permits wildcards or an advanced search language, define explicit syntax and bounds rather than silently treating any user string as a SQL fragment.

## 9. `IN`, `NOT IN`, and Empty Arrays

A `status in [paid, pending]` filter is a common feature. In PostgreSQL, you can use:

~~~sql
WHERE status = ANY($1::text[])
~~~

and pass a **value array** through the driver:

~~~js
const statuses = ["paid", "pending"];

await db.query(
  "SELECT id FROM transactions WHERE status = ANY($1::text[])",
  [statuses]
);
~~~

Do not use:

~~~js
// Unsafe if elements come from the client:
const sql =
  "SELECT id FROM transactions WHERE status IN (" +
  statuses.map(s => "'" + s + "'").join(",") +
  ")";
~~~

Points to specify explicitly in the contract:

- Are empty arrays accepted? For example, the API may **reject** empty arrays instead of silently dropping the filter condition.
- Are duplicate values accepted? You can reject them to avoid wasted work.
- Is array length bounded to manage query cost?
- Are `null` values allowed? Membership and nulls in SQL follow three-valued logic; do not assume application-language semantics.
- Is `NOT IN` actually needed? Negation tends to broaden results, and `NULL` can make results unpredictable unless handled strictly according to SQL semantics.

**Do not grant `notIn` just because it is easy to implement.** Every new operator requires evaluating business, authorization, and cost impact.

## 10. `BETWEEN`, Time Ranges, and Paired-Value Validation

A UI may let users pick a date range rather than two separate conditions. The API should represent ranges as structured data:

~~~json
{
  "field": "createdAt",
  "op": "between",
  "value": {
    "from": "2026-01-01T00:00:00.000Z",
    "to": "2026-02-01T00:00:00.000Z"
  }
}
~~~

Before permitting `between`:

1. Verify `value` is an object with exact fields `from` and `to`.
2. Verify both are valid timestamps in the defined format.
3. Ensure `from < to` and the span stays within business limits.
4. Explicitly decide **whether the end bound is inclusive**.

`BETWEEN $1 AND $2` is typically **inclusive** on both ends. For time-range queries, a half-open interval `[from, to)` is often clearer:

~~~sql
WHERE created_at >= $1::timestamptz
  AND created_at <  $2::timestamptz
~~~

Sample builder:

~~~js
const fromBind = bind(value.from);
const toBind = bind(value.to);
clauses.push(
  "created_at >= " + fromBind + "::timestamptz" +
  " AND created_at < " + toBind + "::timestamptz"
);
~~~

In a real builder, wrap the range clause in parentheses if placed inside a complex combination of conditions. Note that this example is a **contract extension**, not part of the initial operator set in section 6; to enable it, update the allowlist, validation, and corresponding tests first.

## 11. `IS NULL` and the Difference Between "Missing Value", Null, and Empty String

In SQL, `NULL` represents an unknown or absent value under SQL semantics. `column = NULL` is not equivalent to `column IS NULL`.

If business logic allows filtering for records without an email, you can define a dedicated **`isNull`** operator for that field:

~~~json
{
  "field": "customerEmail",
  "op": "isNull",
  "value": null
}
~~~

Server mapping:

~~~sql
customer_email IS NULL
~~~

Never let clients submit the string `"IS NULL"` to concatenate into SQL. For `isNull`, the API must define whether `value` must be `null` or **omitted entirely**, and the validator must enforce that exact rule.

Distinguish clearly:

| Request value | Possible meaning |
| --- | --- |
| Missing `value` field | Missing field; potentially a schema error |
| `"value": null` | Client requests null matching via an allowed operator |
| `"value": ""` | Empty string; not automatically equivalent to null |
| `"value": "null"` | Literal string `"null"`, not JSON null |

If filtering `IS NOT NULL` is needed, evaluate and authorize it separately; do not automatically generate negated variants for every operator.

## 12. `AND`, `OR`, and Parentheses: Combining Operators Must Also Be Controlled

A dangerous mistake is letting clients supply an `OR ...` fragment, or concatenating conditions without parentheses in a way that alters tenant scope.

Example condition:

~~~sql
-- Logic risk: OR can allow rows matching the trailing condition
-- to appear even if tenant_id differs.
WHERE tenant_id = $1 AND status = $2 OR status = $3
~~~

Under SQL operator precedence, `AND` binds tighter than `OR`. The query is equivalent to:

~~~sql
WHERE (tenant_id = $1 AND status = $2) OR status = $3
~~~

If the requirement is "filter two statuses **within the same tenant**", parentheses are required:

~~~sql
WHERE tenant_id = $1 AND (status = $2 OR status = $3)
~~~

or use `ANY` for the list of statuses:

~~~sql
WHERE tenant_id = $1 AND status = ANY($2::text[])
~~~

**Key point:** Tenant authorization must be applied as a constraint outside the client-selectable expression. Never let clients construct an `OR` clause that wraps or overrides this policy.

### What If the Product Genuinely Needs a Filter Tree With AND/OR?

Design a **bounded AST (abstract syntax tree)**:

~~~json
{
  "mode": "any",
  "conditions": [
    { "field": "status", "op": "eq", "value": "paid" },
    { "field": "status", "op": "eq", "value": "pending" }
  ]
}
~~~

The server must:

- Permit only specific modes, such as `all`/`any`.
- Limit depth, node count, array length, and total cost.
- Validate every leaf against the field/operator/value matrix.
- Emit parentheses in the right places when compiling the expression.
- **Always attach tenant/authorization conditions outside the client-controlled group**.
- Bind all values and reject unsupported structures.

Do not expose a general-purpose SQL AST to users when the business only needs a handful of fixed filters.

## 13. `ORDER BY`, `LIMIT`, and Other Dynamic Syntax Parts

`ORDER BY` is not a filter operator in `WHERE`, yet it shares the same principle: **values can be bound; column names and sort directions are syntax that must be selected under strict control**.

~~~js
const SORTS = Object.freeze({
  newest: "created_at DESC",
  oldest: "created_at ASC",
  amountHigh: "amount_cents DESC"
});

const sortKey = req.body.sort;
if (typeof sortKey !== "string" || !Object.hasOwn(SORTS, sortKey)) {
  return res.sendStatus(400);
}

const limit = req.body.pageSize;
if (!Number.isSafeInteger(limit) || limit < 1 || limit > 100) {
  return res.sendStatus(400);
}

const sql =
  "SELECT id, amount_cents FROM transactions " +
  "WHERE tenant_id = $1 ORDER BY " + SORTS[sortKey] +
  " LIMIT $2";

const result = await db.query(sql, [req.auth.tenantId, limit]);
~~~

Do not bind `"created_at DESC"` expecting the database to interpret it as `ORDER BY` syntax; bind parameters only create **values**, not SQL identifiers or keywords.

For pagination, define a deterministic order (optionally adding a secondary tie-breaker key like `id`), consider cursor pagination, and bound `pageSize`. Never allow unbounded `LIMIT` or `OFFSET` leading to resource-exhausting queries.

Other positions also require corresponding allowlists: table/column names, projections, aggregations, `GROUP BY`, search functions, join directions, or dynamic JSON/path operators. Still, avoid building a complete SQL language for clients unless genuinely necessary.

## 14. How to Use ORMs and Query Builders Properly

ORMs and query builders help separate structure from values, yet many libraries still expose raw SQL APIs or dynamic field names.

| Case | What to Check |
| --- | --- |
| `where("status", "=", value)` | Does the library bind `value`, and are field/operator constants? |
| `where(request.field, request.op, request.value)` | Are there field/operator allowlists, per-field type mapping, and binding? |
| `whereRaw(request.rawWhere)` | **Dangerous** if the client controls the SQL fragment |
| `orderBy(request.column, request.direction)` | Does the API quote identifiers, and are allowed business columns restricted? |
| `raw("... " + input)` | Falls back into string-concatenation flaws even inside an ORM |
| Filter objects passed straight from the client | Can turn into special AST/queries or strip authorization clauses |

Example of proper design (pseudocode):

~~~js
// Illustrative pseudocode; exact API depends on the query builder.
const rule = validateAllowedFilter(requestFilter);

query.where(
  serverFieldMap[rule.field],
  serverOperatorMap[rule.field][rule.op],
  rule.value
);
~~~

Safety depends on how the query builder processes parameters, identifiers, and operators. An API named `safeWhere` is insufficient if it accepts raw client strings internally.

If a library does not support binding column names or operators, that is normal: those parts must be **selected from application-controlled syntax**, not placed into bind values.

## 15. Input Validation, Authorization, and Resources Are Independent Layers

An allowlist only decides **whether a filter is permitted to be expressed**. It does not answer which records the caller is authorized to view or modify.

For instance, an invoice search API may accept:

~~~json
{
  "filters": [
    { "field": "status", "op": "eq", "value": "paid" }
  ]
}
~~~

The request is valid, yet a tenant A user must not retrieve tenant B's invoices. Tenant conditions or authorization checks must rely on **server-verified identity**, never taking an arbitrary `tenantId` inside a filter as proof of permission.

Three distinct mechanisms:

1. **Validation:** field/operator/value and AST structure match the contract.
2. **Parameterization:** values never enter SQL syntax.
3. **Authorization:** results and operations apply only to resources the caller is permitted to access.

Add resource controls as well:

- Cap filter count, `in` element count, depth, string length, and time ranges.
- Limit body bytes at the gateway/parser, especially before instantiating objects in memory.
- Cap returned rows, query timeouts, quotas, and rate limits.
- Use a database account with **least privilege**; never use an account with schema-altering privileges for a reporting read API.
- Monitor latency, query plans, and impact whenever introducing a new operator.

A properly parameterized query with a correct allowlist can still become slow when searching unindexed columns, using broad patterns, or combining poorly selective conditions.

## 16. SQL Dialect Differences to Remember

Examples in this lesson use **PostgreSQL with the `pg` library on Node.js**. Specific mechanisms may differ on other databases:

| Topic | PostgreSQL Example | What to Watch When Switching Systems |
| --- | --- | --- |
| Placeholders | `$1`, `$2` | MySQL/SQLite/JDBC/Python may use `?` or other styles |
| Arrays in conditions | `= ANY($n::text[])` | Some systems require generating one placeholder per item |
| Case-insensitive match | `ILIKE` | Not supported by every SQL dialect |
| Pattern escaping | `ESCAPE '!'` | LIKE syntax and rules must match the engine |
| Timezone timestamps | `::timestamptz` | Types and timezone parsing rules differ |
| JSON/array queries | PostgreSQL-specific operators | Dynamic JSON/path operators have distinct grammars |
| NULL handling | Three-valued SQL logic | Inspect specifics for `IN`, `NOT IN`, and `IS NULL` |

Never copy placeholder syntax from one driver to another without checking. The invariant stays the same: **query structure is server-controlled; values are passed through the DBMS's proper binding API**.

## 17. Testing Operator Allowlists

Tests should verify not only that "results come back", but also the paths from request to SQL text. An invalid filter must be rejected **before running a query**, and must never produce a SQL fragment from a client string.

### 17.1. Test Matrix

| Category | Test Input | Expected Outcome |
| --- | --- | --- |
| Out-of-allowlist field | `"field": "internalNotes"` | Rejected |
| Disallowed operator | `amountCents + contains` | Rejected |
| Operator as SQL string | `"op": ">= 0 OR 1=1"` | Rejected, never enters SQL |
| Invalid status enum | `status + eq + "unknown"` | Rejected |
| Wrong value type | `amountCents + gte + "1000"` | Rejected if contract requires a JSON number |
| Invalid timestamp | Nonexistent date or wrong format | Rejected |
| Empty `IN` | `status + in + []` | Rejected per contract |
| `IN` exceeding max | 4-item array when max=3 | Rejected |
| Wildcard | `customerEmail + contains + "%"` | `%` is treated as a literal character |
| Oversized filter array | 9 filters when max=8 | Rejected |
| Extra object properties | Adding `rawSql` or `tenantId` | Rejected per schema |
| Out-of-contract `OR` logic | Sending an arbitrary `groupMode` field | Rejected |
| Missing scope check | Tenant A user requesting tenant B data | No unauthorized data returned |
| Stored data | Saved filter reused in a background job | Re-validated and bound when building new SQL |
| Resources | Many valid requests and wide ranges | Enforced timeouts, rate/quota limits, and query caps |

### 17.2. Unit Tests on the Builder

Node.js example using `node:test`:

~~~js
const { test } = require("node:test");
const assert = require("node:assert/strict");

test("only binds values, never puts payload into SQL text", () => {
  const payload = "' OR 1=1 --";
  const q = buildTransactionSearch([
    { field: "customerEmail", op: "eq", value: payload }
  ], 7);

  assert.equal(q.text.includes(payload), false);
  assert.deepEqual(q.values, [7, payload]);
  assert.match(q.text, /tenant_id = \$1/);
  assert.match(q.text, /customer_email = \$2/);
});

test("rejects operators or fields outside the allowlist", () => {
  assert.throws(
    () => buildTransactionSearch([
      { field: "amountCents", op: "contains", value: "123" }
    ], 7),
    InvalidFilter
  );

  assert.throws(
    () => buildTransactionSearch([
      { field: "internalNotes", op: "eq", value: "secret" }
    ], 7),
    InvalidFilter
  );
});

test("status in is bound as an array", () => {
  const q = buildTransactionSearch([
    { field: "status", op: "in", value: ["paid", "pending"] }
  ], 7);

  assert.match(q.text, /status = ANY\(\$2::text\[\]\)/);
  assert.deepEqual(q.values[1], ["paid", "pending"]);
});
~~~

These tests illustrate builder properties; they **do not replace** integration tests against the driver/database and API-level authorization checks.

### 17.3. Integration and Security Testing

In an authorized environment:

1. Submit multiple valid field/operator/value pairs and verify filtered results match expectations.
2. Submit mistyped payloads, out-of-schema fields, and unknown operators; verify the API returns errors and runs no unintended queries.
3. Verify generated SQL text contains only server syntax fragments while the values list holds the bound input data.
4. Test `LIKE` semantics, `NULL`, date boundaries, and `IN` arrays.
5. Keep valid filters while varying roles/tenants to test authorization.
6. Test the `save filter → reload → execute` loop: previously stored values must never automatically become syntax.
7. Observe query duration and resource consumption with near-threshold filter combinations.

Never conclude safety solely from an HTTP `200` status or the absence of SQL errors. Inspect **how queries are built** and the actual data scope.

## 18. Common Design Mistakes

1. **One shared allowlist for every field:** An operator valid on one column may be meaningless or costly on another.
2. **Allowlisting operators without allowlisting fields:** Clients can still target sensitive columns or arbitrary expressions.
3. **Binding values while concatenating raw operators:** SQL injection can still occur through the structural part.
4. **Assuming ORMs are automatically safe:** Raw APIs and filter objects can still accept untrusted structures.
5. **Automatically adding negations:** `ne/notIn` can expand results beyond intent and hurt performance.
6. **Mixing AND/OR without parentheses:** Can cause the tenant condition to apply to only one branch.
7. **Concatenating individual `IN` values:** Checking array count does not make string-concatenated SQL safe.
8. **Using `LIKE` without defining wildcard behavior:** Query binds values yet returns broader matches than intended.
9. **Conflating `NULL` and empty strings:** Leads to divergent behavior due to SQL three-valued logic.
10. **Not bounding condition count or depth:** Overly complex queries even without injection.
11. **Trusting saved filters:** Filters loaded from cache/DB still need validation whenever generating new SQL.
12. **Confusing validity with authorization:** A schema-valid request does not prove the user is authorized to read all matching rows.

## 19. Practice Scenarios

**Scenario A — Value bound, raw operator accepted.** An API uses `"WHERE amount_cents " + op + " $1"`, where `op` comes from the client. Is this safe?

**Analysis:** No. The value is bound, yet `op` goes directly into SQL syntax. Allowlist field/operator pairs and map to fixed syntax fragments.

**Scenario B — All operators allowed on all fields.** The app permits `contains` on every column, including monetary amounts and IDs. What is wrong?

**Analysis:** Allowlists must be per field and value type. A filter may be valid SQL yet semantically nonsensical, causing implicit casts or expensive scans. Use a field/operator/value matrix.

**Scenario C — `IN` array joined manually.** The app caps status lists at 3 items and joins each status into `IN ('...', '...')`. Has injection been prevented?

**Analysis:** Count is a resource bound; it does not separate data from SQL. Use array binding or one placeholder per element per the driver.

**Scenario D — `OR` leaks tenant data.** SQL is `tenant_id = $1 AND status = $2 OR status = $3`. Tenant A sees tenant B's records. How do you fix it?

**Analysis:** Wrap the `OR` branches in parentheses so the tenant condition wraps the whole filter, or use a bound membership condition. Also verify object/scope permissions and add combined tests.

**Scenario E — Wildcards in `contains`.** A user enters `%` and an `ILIKE $1` query returns many rows. Is this SQL injection?

**Analysis:** No, if the SQL text did not change. That is `LIKE` wildcard semantics. If the business intent is literal substring matching, escape patterns using proper syntax.

**Scenario F — Adding `BETWEEN`.** The team adds a `between` operator for creation dates and only checks that `value` is an object. What is missing?

**Analysis:** Validate that both timestamps are genuinely valid, check start/end ordering, bound the range span, define inclusive/exclusive semantics, update the allowlist, and bind both values.

**Scenario G — AI-proposed filter.** An AI assistant generates a JSON filter targeting `internalNotes`. Since the output is valid JSON, can the API execute it directly?

**Analysis:** No. Model-generated JSON is still untrusted external input. The server must enforce the exact same field/operator/value allowlists and read permissions as any other request; never grant models authority to expand syntax or data scope.

## 20. Dynamic SQL Review Checklist

- [ ] Every public **field** maps explicitly to a server-managed SQL column or expression.
- [ ] Every field has its **own operator allowlist**, rather than sharing all operators automatically.
- [ ] Each field/operator pair defines **value type, domain, bounds**, and SQL translation.
- [ ] All **values** are bound via the driver's API; never concatenate values into SQL text.
- [ ] Column names, operators, sort directions, and logical combinators come from **server-controlled constants or ASTs**.
- [ ] `IN` enforces array bounds and explicit handling for empty/duplicate/null items.
- [ ] `LIKE` defines wildcard rules; literal text is escaped per pattern grammar if needed.
- [ ] `NULL`/`BETWEEN` have dedicated semantics and matching validation when supported.
- [ ] `AND/OR` groups are parenthesized and cannot wrap or weaken tenant/permission clauses.
- [ ] Body size, filter count, nesting depth, and query cost have finite limits.
- [ ] Endpoints and workers enforce **authentication and authorization** per user/tenant/resource.
- [ ] ORMs/query builders are audited at raw/literal, identifier, and dynamic expression paths.
- [ ] Unit/integration tests prove SQL text never directly embeds payloads and never accesses unauthorized data.
- [ ] Stored or queued filters are re-validated at **execution time**.
- [ ] Logs/audits support investigation without leaking sensitive contents or unnecessary SQL details.

## 21. Key Takeaways

- A **filter operator allowlist** is an intentional selection of **permitted filter operations per field**, not a list of banned characters.
- Safe dynamic SQL separates three roles: **server-controlled field and operator**, and **validated, bound value**.
- **Prepared statements do not automatically protect** column names, operators, or `ORDER BY` expressions if they originate from clients.
- Operations like `IN`, `LIKE`, `BETWEEN`, and `IS NULL` carry distinct value contracts and semantics; control them explicitly when enabled.
- **`AND/OR` and parentheses** can alter data scope; tenant and authorization clauses must sit outside client-selectable logic branches.
- Complexity limits, authorization checks, least privilege, timeouts, and testing reinforce the boundary between **data and SQL syntax**.
