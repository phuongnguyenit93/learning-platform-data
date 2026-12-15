# Dynamic Value Parameterization: Parameterizing Dynamic Values in SQL

> **Chapter:** SQL injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** Dynamic value parameterization – building SQL statements whose values vary per request while keeping query syntax separate from untrusted data.

## Learning Objectives

After completing this lesson, learners can:

1. Explain how **parameterized queries**, **bind parameters**, and **prepared statements** prevent SQL injection at value positions.
2. Point out the difference between **dynamic values** and **dynamic SQL structure** (table/column names, operators, sort direction).
3. Construct optional `WHERE` conditions, `IN` lists, pagination, and `LIKE` searches using parameters without concatenating input directly into SQL.
4. Combine parameterization with type checks, business bounds, and per-resource authorization.
5. Identify common pitfalls with ORMs, stored procedures, `NULL` values, string escaping, empty lists, and positions that do not support placeholders.
6. Write test cases verifying that input is treated strictly as data across every query branch.

## 1. Why Do SQL Queries Need Dynamic Values?

An application frequently has to vary **values inside SQL conditions** based on user actions:

- Logging in or looking up an account by `email`.
- Finding an order by `orderId` and the logged-in account.
- Filtering products by `status`, `category`, or price range.
- Searching partial names using `LIKE`/`ILIKE`.
- Fetching multiple records by a client-selected list of IDs.
- Limiting row count and starting offset for paginated results.

Example query with fixed structure but varying values:

```sql
SELECT id, email
FROM users
WHERE email = $1;
```

Whether the email value is `mai@example.test`, `o'neil@example.test`, or any valid string, **the SQL structure defined by the application must remain constant**.

**Dynamic value parameterization** is the technique of placing a **placeholder** at a SQL position reserved for a value and supplying that value through the driver/database's bind parameter API. This is the primary defense for SQL value contexts, because values are never interpreted as SQL tokens inside the statement.

### Data and Syntax Boundary

```mermaid
flowchart LR
    U["Untrusted input<br/>email, price, ID..."] --> V["Contract validation"]
    C["Application-built SQL structure<br/>WHERE email = $1"] --> Q["Database driver"]
    V -->|Bind values| Q
    Q --> D["Database separates<br/>SQL structure and parameter value"]
    D --> R["Authorized results"]
```

Parameterization **does not make data unconditionally trustworthy**. It separates SQL syntax from values passed via the proper API; other risks such as accessing the wrong tenant, out-of-range values, wrong permitted operators, or data rendered into HTML still require separate controls.

## 2. SQL Injection Appears When Data Is Concatenated into Statements

### 2.1. Unsafe Implementation

Node.js with PostgreSQL example:

```js
// UNSAFE: userEmail comes from req.body.
const userEmail = req.body.email;

const sql =
  "SELECT id, email FROM users WHERE email = '" + userEmail + "'";

const result = await db.query(sql);
```

The application mixed **email data** into the **SQL syntax string**. If the sender provides quotes or strings carrying SQL syntax, they can alter how the database parses the query. An attacker does not need to know variable names in source code: a direct request suffices to send data into the wrong position.

**Length limits, changing encodings, or stripping certain keywords do not fix this root cause.** Even legitimate strings such as the name `O'Neil` contain quotes; the system must treat them as data.

### 2.2. Proper Parameterization

```js
const userEmail = validatedBody.email;

const result = await db.query(
  "SELECT id, email FROM users WHERE email = $1",
  [userEmail]
);
```

In PostgreSQL with the `pg` library, `$1` is the placeholder for the first value; `[userEmail]` is the parameter list. The driver sends the query structure and values via the corresponding bind mechanism. The value cannot turn itself into part of query syntax.

Example with the same SQL statement and varying values:

| Value of Parameter `$1` | Executed SQL Structure |
|---|---|
| `mai@example.test` | `WHERE email = $1` |
| `o'neil@example.test` | `WHERE email = $1` |
| A string containing SQL-syntax-like characters | `WHERE email = $1` |

This is the **security invariant** to preserve: changing parameter values never alters the SQL structure chosen by the application.

### 2.3. Placeholders Are Data, Not Code Snippets

Avoid patterns like:

```js
// Wrong: concatenate input into SQL first, then pass raw SQL into query().
const sql = "SELECT id FROM users WHERE email = '" + email + "'";
await db.query(sql);
```

Calling a function named `query()` does not automatically parameterize; what matters is **passing values separately via the parameter API**. Likewise, passing a manually escaped string to the driver is not equivalent to bind parameters.

Different drivers use different placeholders, such as `?`, `:email`, or `$1`; never copy PostgreSQL syntax to another database without checking that driver's API.

## 3. Distinguishing Dynamic Values from Dynamic SQL Structure

Identify whether input is used in a **value position** or a **SQL syntax/identifier position**.

| Component to Vary | Normally Bound via Value Placeholder? | Appropriate Design |
|---|---|---|
| `WHERE email = ...` | Yes | `WHERE email = $1` and bind email. |
| `WHERE amount >= ...` | Yes | `WHERE amount >= $1` and bind number. |
| `INSERT (..., name) VALUES (...)` | Yes | Bind each value in `VALUES`. |
| `UPDATE ... SET status = ...` | Yes | Bind status if caller is authorized to change it. |
| `LIMIT ...` / `OFFSET ...` | Supported by many drivers, dialect-dependent | Validate integer/bounds then bind per supported API. |
| `ORDER BY column_name` | Not a normal value placeholder | Map client enum to fixed column name in code. |
| `ASC` / `DESC` | No | Allow a fixed set of choices; pick code-defined SQL expression. |
| Table name, schema name | No | Select via server-managed mapping/allowlist; ideally avoid arbitrary client control. |
| Operators such as `=`, `>=`, `LIKE` | No | Choose among fixed expressions/queries after validation. |
| Arbitrary `WHERE` snippet | No | Build from fixed SQL fragments and bind their values. |

Wrong example:

```js
// Semantically invalid: placeholder used in place of a column name.
await db.query("SELECT id FROM users ORDER BY $1", [requestedColumn]);
```

In many databases, `$1` is interpreted as a **value expression**, not an identifier substituting a column name. Depending on the database, the query may run yet sort only by a constant value, or be rejected; never treat it as a safe way to pick a column.

Solution:

```ts
const ORDER = {
  newest: "created_at DESC",
  oldest: "created_at ASC",
  name: "display_name ASC",
} as const;

type SortOption = keyof typeof ORDER;

function chooseSort(value: unknown): SortOption {
  if (value === "newest" || value === "oldest" || value === "name") {
    return value;
  }
  throw new Error("Unsupported sort");
}

const orderClause = ORDER[chooseSort(requestedSort)];
const sql =
  "SELECT id, display_name FROM users " +
  "WHERE tenant_id = $1 ORDER BY " + orderClause;
const result = await db.query(sql, [verifiedTenantId]);
```

`ORDER` contains only **fixed SQL strings owned by the application**. Input picks a key in the allowlist rather than directly becoming SQL syntax.

## 4. Parameterizing When the Number of WHERE Conditions Varies

A product search API can accept multiple optional filters. **Values vary** per request and **the number of conditions** also varies, yet every syntax fragment can still be predefined by the server.

### 4.1. Safe Code Pattern with PostgreSQL and TypeScript

Suppose the endpoint accepts only a JSON body. `tenantId` is taken from verified identity; the client may send `q`, `status`, `minPriceCents`, `maxPriceCents`, `limit`, and `sort`.

```ts
import { z } from "zod";
import type { Pool } from "pg";

const searchSchema = z.object({
  q: z.string().trim().min(1).max(100).optional(),
  status: z.enum(["active", "archived"]).optional(),
  minPriceCents: z.number().int().min(0).max(1_000_000_000).optional(),
  maxPriceCents: z.number().int().min(0).max(1_000_000_000).optional(),
  sort: z.enum(["newest", "price_asc"]).default("newest"),
  limit: z.number().int().min(1).max(100).default(20),
}).strict().refine(
  (input) =>
    input.minPriceCents === undefined ||
    input.maxPriceCents === undefined ||
    input.minPriceCents <= input.maxPriceCents,
  { path: ["maxPriceCents"], message: "Invalid price range" }
);

type VerifiedContext = {
  tenantId: string;
  canViewArchived: boolean;
};

// To match %, _, ! as ordinary characters,
// escape LIKE wildcards using ! as the escape character.
function escapeLikeText(value: string): string {
  return value.replace(/[!%_]/g, (char) => "!" + char);
}

async function searchProducts(
  db: Pool,
  rawBody: unknown,
  auth: VerifiedContext
) {
  const input = searchSchema.parse(rawBody);

  if (input.status === "archived" && !auth.canViewArchived) {
    throw new Error("Forbidden");
  }

  const conditions: string[] = ["tenant_id = $1"];
  const values: unknown[] = [auth.tenantId];

  if (input.status !== undefined) {
    values.push(input.status);
    conditions.push("status = $" + values.length);
  } else if (!auth.canViewArchived) {
    // Fixed server-enforced condition for unauthorized users.
    conditions.push("status = 'active'");
  }

  if (input.minPriceCents !== undefined) {
    values.push(input.minPriceCents);
    conditions.push("price_cents >= $" + values.length);
  }

  if (input.maxPriceCents !== undefined) {
    values.push(input.maxPriceCents);
    conditions.push("price_cents <= $" + values.length);
  }

  if (input.q !== undefined) {
    values.push("%" + escapeLikeText(input.q) + "%");
    conditions.push("name ILIKE $" + values.length + " ESCAPE '!'");
  }

  // Pick only fixed SQL expressions; never concatenate raw client sort.
  const orderBy = input.sort === "price_asc"
    ? "price_cents ASC, id ASC"
    : "created_at DESC, id DESC";

  values.push(input.limit);
  const sql = [
    "SELECT id, name, status, price_cents, created_at",
    "FROM products",
    "WHERE " + conditions.join(" AND "),
    "ORDER BY " + orderBy,
    "LIMIT $" + values.length,
  ].join("\n");

  return db.query(sql, values);
}
```

**Points to evaluate:**

1. `searchSchema` checks fields, types, price range, and bounds at runtime. In APIs accepting query strings or form-urlencoded inputs, define explicit parse/conversion rules before feeding into this schema.
2. `auth.tenantId` comes from **server-verified** authentication. If a user belongs to multiple tenants, verify authorization for the chosen tenant.
3. `conditions` appends only **fixed SQL fragments**; each value is pushed to `values`, and the placeholder is generated from its index. No field lets the client send SQL snippets.
4. `status` and `sort` are enums; permission to view `archived` status is checked independently. Schema-valid values do not prove the user is authorized.
5. `q` goes through `escapeLikeText` so `%`/`_` are treated as ordinary characters. This handles **LIKE pattern semantics**, distinct from the SQL injection protection handled by bind parameters.
6. `limit` is capped and bound; having a maximum result count reduces excessive resource usage risk.
7. Ordering includes a tie-breaker `id` for stability when primary values match; for rapidly changing data or deep pagination, the application may need keyset pagination instead of `OFFSET`.

This is illustrative code, omitting HTTP routes/middleware, database schema, error handlers, or transactions. When deploying, ensure `auth` is only populated after session/token verification and relevant permission checks.

### 4.2. Why Are Concatenated Conditions Safe Here?

String concatenation does not always create injection. What determines safety is **which string can control syntax**.

In the example, `"status = $" + values.length`, `"price_cents >= $" + values.length`, and `"WHERE " + conditions.join(" AND ")` are all assembled from program-controlled parts. User data never enters the SQL string; it only enters `values`.

Conversely, the snippet below breaks safety:

```ts
// UNSAFE: user is allowed to choose an arbitrary WHERE snippet.
const conditions = ["tenant_id = $1", req.body.rawWhere];
const sql = "SELECT * FROM products WHERE " + conditions.join(" AND ");
await db.query(sql, [auth.tenantId]);
```

No placeholder protects the syntax of `rawWhere` because it is already part of the SQL statement.

## 5. Dynamic Value Lists: IN, ANY, and Variable Element Counts

An endpoint might look up multiple orders by a list of IDs. The count of IDs is not fixed, yet every ID must still be treated as a value.

### 5.1. PostgreSQL: Bind an Entire Array via ANY

With a UUID `id` column:

```ts
import { z } from "zod";

const idListSchema = z.array(z.string().uuid()).max(100);

async function getOrdersByIds(
  db: Pool,
  rawIds: unknown,
  auth: { tenantId: string }
) {
  const ids = idListSchema.parse(rawIds);

  if (ids.length === 0) {
    return []; // Business rule: empty list returns empty result.
  }

  const result = await db.query(
    "SELECT id, total_cents FROM orders " +
      "WHERE tenant_id = $1 AND id = ANY($2::uuid[])",
    [auth.tenantId, ids]
  );
  return result.rows;
}
```

Here:

- `$2::uuid[]` casts the second parameter to a PostgreSQL UUID array so the database has an explicit type.
- The ID list and its length do not participate in writing SQL syntax.
- `tenant_id = $1` remains mandatory to restrict data to the verified scope.
- Limiting to 100 elements prevents oversized requests. If thousands of IDs are needed, evaluate batching, temporary tables, or an appropriate query strategy.

### 5.2. Databases Using IN and Question Marks

With SQL drivers using `?` as placeholders, you can generate the exact number of placeholders from the **element count**, after checking bounds:

```js
const ids = validateIdList(rawIds);
if (ids.length === 0) return [];

const marks = ids.map(() => "?").join(", ");
const sql = "SELECT id FROM orders WHERE id IN (" + marks + ")";

const rows = await connection.execute(sql, ids);
```

What makes this safe is that `marks` **contains only `?` characters generated by the application**. Actual IDs reside separately in the `ids` parameter array. Verify driver syntax and ensure empty lists are handled intentionally; `IN ()` does not behave consistently across SQL dialects.

**Do not** use:

```js
// UNSAFE: turns the list into a manually written SQL snippet.
const sql = "SELECT id FROM orders WHERE id IN (" + ids.join(",") + ")";
```

Aside from injection risk, manually joined strings easily get quoting and data types wrong.

## 6. LIKE/ILIKE Searches: Bound Values Still Need Wildcard Control

In SQL `LIKE`, `%` and `_` have special meanings: `%` matches any sequence, `_` matches one character.

Example:

```sql
SELECT id FROM products WHERE name ILIKE $1;
```

If binding the parameter `%phone%`, the application is **intentionally using a pattern**, not the exact string `phone`. Parameterization still stops this value from altering SQL syntax, yet does not resolve **wildcard semantics**.

Choose the intended feature explicitly:

- **Wildcard-enabled pattern search:** allow wildcards per product rules, bind the full pattern, and cap query length/frequency.
- **Literal substring search within names:** escape wildcard characters according to the SQL dialect's convention, then prepend/append server-generated `%` for "contains".
- **Exact match:** use `= $1` or an appropriate equality operator instead of `LIKE`.

PostgreSQL example searching a literal substring:

```ts
function literalLikePattern(text: string): string {
  const escaped = text.replace(/[!%_]/g, (char) => "!" + char);
  return "%" + escaped + "%";
}

const result = await db.query(
  "SELECT id FROM products WHERE name ILIKE $1 ESCAPE '!'",
  [literalLikePattern(validatedQuery)]
);
```

`!` is chosen as the `LIKE` escape character. This is **pattern-semantics escaping**, distinct from escaping quotes to prevent SQL injection. Bind parameters are what keep the value from becoming SQL syntax.

Also, `%...%` searches can be expensive on large tables. Length caps, rate limits, indexes, or full-text search should be considered under real load.

## 7. NULL and Three-Valued Logic in SQL

SQL uses `NULL` to represent unknown/missing values in the data model. Comparing `column = NULL` does not behave like comparing against a regular value.

Logically flawed example:

```sql
-- Does not find records where deleted_at is NULL.
SELECT id FROM users WHERE deleted_at = $1;
```

If `$1` is `null`, the equality condition evaluates to `UNKNOWN`, not `TRUE`. To filter non-deleted records properly, use fixed SQL structure:

```sql
SELECT id
FROM users
WHERE deleted_at IS NULL
  AND tenant_id = $1;
```

When an endpoint has optional filters, do not haphazardly collapse `undefined`, `null`, and empty strings into the same meaning. Define:

- **Absent** field: omit filter condition or apply which default?
- **Null** field: is requesting `IS NULL` permitted?
- **Empty string** field: is it a valid value or a validation error?

If "search only NULL values" is an allowed choice, the application can append a **fixed** `"field IS NULL"` fragment from an enum or business rule; never let the client send `IS NULL` syntax.

## 8. Data Types, Limits, and Authorization Remain Essential

Parameterization prevents injection at value positions, yet does not decide which inputs are valid or permitted.

### 8.1. Data Types and Resources

```sql
SELECT id, price_cents
FROM products
WHERE price_cents >= $1
LIMIT $2;
```

Bound values must be validated as appropriate numbers, bounded, and consistent with column types. An overly large `limit` can make a query resource-heavy even with zero SQL injection.

For currency, use smallest integer units or exact decimal types per business requirements. For large integer IDs or decimals, avoid accidental precision loss from converting to floating point on the client/runtime before binding.

### 8.2. Resource-Level Authorization

The following query is parameterized yet may still be insecure:

```ts
await db.query(
  "SELECT id, total_cents FROM orders WHERE id = $1",
  [req.body.orderId]
);
```

If the API returns the order to anyone who knows the ID, an **unauthorized object access** vulnerability still exists. An appropriate design may require tenant or ownership checks in the condition:

```ts
await db.query(
  "SELECT id, total_cents FROM orders " +
    "WHERE id = $1 AND tenant_id = $2",
  [validatedOrderId, auth.tenantId]
);
```

`auth.tenantId` must be verified from the session/token and caller permissions; never read `tenantId` directly from the body. For complex permissions, add corresponding authorization logic or row-level security.

### 8.3. Impact of Data on Query Execution

Overly broad price filters, unbounded wildcard searches, lists of thousands of IDs, or deep pagination queries can create heavy load. Parameterized queries do not replace indexes, timeouts, rate limits, and resource limit policies.

## 9. Are ORMs, Query Builders, and Stored Procedures Automatically Safe?

Do not conclude that "using an ORM" or "using stored procedures" means every value is bound.

### 9.1. ORMs/Query Builders

Standard ORM APIs, when building conditions via objects or bind methods, generally support parameterization. Yet many ORMs also provide **raw queries**, **raw expressions**, **literal SQL**, or string-concatenating methods.

Example review rules:

| Code Pattern | What to Check |
|---|---|
| `repository.find({ where: { email } })` | Does the ORM bind values and are access permissions checked? |
| `queryBuilder.where("email = :email", { email })` | Is the `email` parameter bound via the library's proper API? |
| `raw("... " + userInput)` | SQL injection risk as raw input becomes syntax. |
| `orderBy(userSort)` | Does the library treat the argument as an identifier, expression, or raw SQL? Is there an allowlist? |

Exact syntax depends on the ORM, version, and database dialect. During code review, inspect **the actual API called** and how it constructs queries, not just class names like `Repository` or `QueryBuilder`.

### 9.2. Stored Procedures

A stored procedure can receive parameters safely yet **remain dangerous if the procedure builds dynamic SQL via string concatenation**.

```sql
-- Unsafe idea inside a procedure:
-- dynamic_sql = 'SELECT ... WHERE name = ''' + input_name + ''''
-- EXECUTE dynamic_sql;
```

When a procedure needs dynamic SQL, it must still use the database's bind/parameterization mechanism inside the procedure and an allowlist for identifiers/syntax fragments. Calling a procedure with parameters does not protect SQL statements the procedure concatenates from the values it receives.

### 9.3. Drivers and Emulated Prepared Statements

Some drivers prepare statements on the client or emulate placeholders depending on configuration. As a control, verify **the documented driver API for binding values safely**, rather than manually escaping strings with regexes or quotes. For sensitive systems, check dialect, version, driver configuration, and any raw SQL APIs in use.

## 10. Avoid "Fake Parameterization" Patterns

### 10.1. Manually Adding Quotes Around Values

```js
// Wrong: userInput is still concatenated into the SQL string.
const sql = "SELECT * FROM users WHERE name = '" + userInput + "'";
```

Manually escaping quotes or calling `replaceAll("'", "''")` does not replace parameterization: escaping rules vary by SQL dialect/context, are error-prone, and do not solve column names or dynamic syntax.

### 10.2. Using String Interpolation Then Calling a Parameterized API

```js
// Wrong: value was already concatenated into SQL text before calling db.query.
const sql = "SELECT id FROM users WHERE email = '" + rawEmail + "'";
await db.query(sql, []);
```

An empty parameter array cannot fix a SQL condition already built via direct concatenation.

### 10.3. Binding "Column Names" or "Operators" as If They Were Values

```js
// Wrong purpose: placeholders are not used in place of column names.
await db.query(
  "SELECT id FROM users ORDER BY $1",
  [req.body.sortColumn]
);
```

Use an allowlist choosing among fixed SQL fragments such as `"created_at DESC"` or `"display_name ASC"`.

### 10.4. Concatenating Lists or Entire JSON Filters into Queries

```js
// Wrong: list is turned into SQL syntax.
const clause = rawIds.join(",");
const sql = "SELECT * FROM orders WHERE id IN (" + clause + ")";
```

Placeholder counts may be generated dynamically, while each ID value must still be bound.

### 10.5. Thinking Validation Has "Sanitized" SQL

A properly formatted string under 100 characters can still contain meaningful SQL characters. Validation is the data-checking layer; parameterization is the layer protecting statement semantics. Both are needed where applicable.

## 11. Testing Dynamic Value Parameterization

Testing should not merely send one sample attack payload hoping the application throws an error. The goal is to prove **query structure changes only according to server-permitted choices** and **all untrusted values are bound**.

| Test Case | Input Data | Expectation |
|---|---|---|
| Name with apostrophe | `O'Neil` | Found or stored properly as text; query syntax unchanged. |
| SQL-token-like value | String containing quotes, semicolons, and SQL keywords | Remains data inside parameter; executes no unintended operation. |
| Multiple optional filters | No filters, one filter, multiple simultaneous filters | Placeholders numbered properly, values do not shift across conditions. |
| Price range | small min, min=max, min>max | Enforced properly; invalid cases rejected. |
| LIKE wildcards | Searching strings with `%`, `_`, `!` | Matches literally when feature requires; does not broaden results outside rules. |
| Empty list | `ids = []` | Empty result or explicit policy; does not generate invalid `IN ()`. |
| Multi-ID list | max `ids`; exceeding limit | Binds each value/array properly; over-limit rejected. |
| NULL and absent field | `null`, missing field, `""` | Each has explicit semantics, never uses buggy `= NULL`. |
| Valid sort | `newest`, `price_asc` | Picks only SQL expression from allowlist. |
| Invalid sort | Arbitrary column name or clause | Rejected, never becomes `ORDER BY`. |
| Overly large limit | Number outside allowed range | Blocked by server before querying. |
| Cross-tenant access | Valid order ID belonging to another tenant | Does not return/modify out-of-scope resources. |
| ORM raw query | Hand-written SQL code paths | No client values interpolated into raw SQL. |
| Dynamic stored procedure | Parameters used to build internal query | Dynamic SQL inside procedure still binds values properly. |

### What to Observe When Running Tests?

1. **Responses and actual data:** a rejected request causes no record mutations, emitted events, or state updates before returning an error.
2. **Code branches:** every filter/sort/list combination has placeholder counts matching value counts; test with validly typed data and boundary values.
3. **Queries and bind parameters:** instrument the driver in test environments to observe **SQL text** and **parameter counts/types**. Never log secrets, passwords, tokens, or sensitive data in production.
4. **Authorization:** parameterized queries must still restrict access by user/tenant or appropriate mechanisms.
5. **Realistic load:** test `LIKE`, `IN`, and pagination limits against representative datasets to evaluate indexes and timeouts.

A useful review goal is verifying the codebase contains no `rawInput` concatenated directly into SQL statements, including inside helpers, query builders, or stored procedures invoked by the application.

## 12. Case Study Exercise: Order Search

The system receives the body:

```json
{
  "customerEmail": "mai@example.test",
  "statuses": ["paid", "shipped"],
  "minTotalCents": 100000,
  "sort": "newest",
  "limit": 30,
  "tenantId": "tenant-other"
}
```

Requirement: staff may search orders within the authenticated tenant; they can filter by email, status list, minimum total, and pick an ordering from a permitted set.

**Design the following:**

1. Which types/bounds should the schema enforce for `customerEmail`, `statuses`, `minTotalCents`, `sort`, and `limit`?
2. Where must `tenantId` come from? Does a valid status list prove permission to view orders?
3. Which placeholders are needed for email and minimum total?
4. How should an empty `statuses` list be handled?
5. If `sort` is `newest`, which SQL expression is allowed; what if the client sends a `sort` outside the enum?
6. Should a customer name containing a quote be rejected solely because of that character?

**Suggested Answer:** client fields require a strict schema, statuses must be an enum with a capped list length; tenant comes from the verified session/token and enforces permissions. Bind email and amount; in PostgreSQL the status list can be bound with `= ANY($n::text[])` or controlled placeholder generation. Empty lists need an explicit business rule: return empty if filtering on an empty set, or omit the filter if the API documents that behavior. Sort selects strictly from hardcoded SQL strings. Quotes in valid data continue to be bound; never strip or block them out of fear of SQL injection.

## 13. Checklist for Reviewing Dynamic Values in SQL

- [ ] Every untrusted input has a runtime contract: type, length, enum, range, and element count.
- [ ] Values from path, query, body, cookies, files, webhooks, or external services enter SQL via parameter-binding APIs.
- [ ] Values are never manually concatenated/escaped/quoted into SQL text.
- [ ] Placeholders and parameter lists stay aligned in every filter branch.
- [ ] Optional `WHERE` conditions join only **fixed SQL fragments**, never raw client expressions.
- [ ] `IN`/`ANY` handles empty lists, long lists, and element types explicitly.
- [ ] `LIKE`/`ILIKE` distinguishes patterns from literals; escapes wildcards when required by the feature.
- [ ] `NULL` follows SQL logic rather than treating `= NULL` as an ordinary comparison.
- [ ] Identifiers, operators, sort directions, and table names use allowlists/mappings from fixed choices.
- [ ] Pagination and resource limits are validated; avoid overly broad queries driven by input.
- [ ] User/tenant and authorization are verified independently, never trusting self-declared fields.
- [ ] ORMs/raw SQL/stored procedures are reviewed at the exact point of statement construction.
- [ ] Tests cover values with SQL characters, multi-branch filters, lists, types, wildcards, permissions, and side effects.
- [ ] When SQL outputs flow to HTML/templates/AI tools, continue protecting **according to the new context**.

## Key Takeaways

**Dynamic value parameterization enables SQL statements to work with varying values without turning untrusted data into query syntax.** Keep SQL structure controlled by the application and bind each value through the driver's standard API. For optional filters, `IN`, `LIKE`, or pagination, values must remain in parameters. For table/column names, operators, and sort directions, use **fixed SQL structure allowlists**. Combine this with validation, authorization, resource limits, and context-aware output encoding to prevent SQL injection while keeping business behavior accurate.
