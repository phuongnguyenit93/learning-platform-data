# Table Names Cannot Be Bound Like Values: Dynamic SQL Structure and Injection Prevention

## 1. The Core Problem

**Dynamic SQL structure** refers to cases where an application needs to vary part of a query's **syntax** per request, such as table names, column names, `ORDER BY`, sort direction, or the list of allowed return columns. This differs from passing **data values** such as `tenantId`, `status`, amounts, or date ranges.

In SQL injection prevention, **prepared statements** and **bind parameters** are essential mechanisms because they keep user values separate from SQL structure. However, parameters **do not represent table names**. The query below does not mean "select the table whose name equals the value `$1`":

```sql
-- Wrong: $1 is a VALUE position, not a TABLE IDENTIFIER.
SELECT id, created_at
FROM $1
WHERE tenant_id = $2;
```

In PostgreSQL, this example causes a syntax error at `FROM $1`. Equivalent placeholder syntaxes in other drivers such as `?` or `@p1` do not turn a placeholder into a table name either. Prepared statements let you pass **values** safely, whereas a table name is an **identifier** component that must be determined when the SQL is parsed.

This creates a common trap: developers know they must bind input, but when they realize a table name cannot be bound, they fall back to concatenating the table name directly from the request:

```ts
// UNSAFE: tableName comes from request/query/body.
const sql =
  "SELECT * FROM " + untrustedTableName + " WHERE tenant_id = $1";
const rows = await db.query(sql, [principal.tenantId]);
```

`tenant_id` is safely bound, yet **the `FROM` clause can still be controlled**. An attacker can change the table, inject `JOIN` syntax, or introduce other SQL clauses depending on the dialect, driver, and DB account privileges.

In this lesson, we address the exact question **"Table names cannot be bound like values: how do you build dynamic SQL safely?"** while situating it within the broader scope of the Injection Prevention module: whenever untrusted data risks being interpreted as a query or command, you must strictly separate data from structure and restrict execution privileges.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish between a **SQL value**, an **identifier**, and a **SQL fragment**.
2. Explain why `FROM $1` is invalid while `WHERE tenant_id = $1` is valid.
3. Choose a design that avoids dynamic tables when possible; when required, map from a valid key to a **trusted identifier**.
4. Combine **allowlists, identifier quoting, query parameterization, authorization, and least privilege**.
5. Test that malicious input cannot alter query structure or expand the dataset.

## 2. How Parameter Binding Works: SQL Is Syntax, Parameters Are Data

The DB driver sends the SQL statement and the placeholder values according to the corresponding query protocol. The database parses the SQL to determine which relation `FROM` points to, which conditions are compared, and which columns are sorted; placeholders in expression positions receive the appropriate values at execution time.

| SQL Position | Can a bind parameter replace that position? | Appropriate Approach |
| --- | --- | --- |
| Condition value `WHERE tenant_id = $1` | Yes | Bind a validated `tenantId` |
| String value `status = $2` | Yes | Bind the `status` value |
| Limit range `LIMIT $3` in PostgreSQL | Yes | Validate an integer within bounds, then bind |
| Table name after `FROM` | No | Choose from a fixed set of table names or quote a controlled identifier |
| Column name in `SELECT` or `ORDER BY` | No | Map columns from an allowlist |
| Keywords `ASC`, `DESC` | No | Select a fixed SQL literal from an enum |
| Operator or a `JOIN` fragment | No | Use query templates / controlled SQL branches |
| Value list `IN (...)` | Cannot replace the entire list with a manually concatenated string | Use DB-appropriate array binding, or generate the exact number of placeholders |

A similar mistake occurs when implementing dynamic sorting:

```sql
-- Semantically wrong: $1 is a value, not a dynamic column name.
SELECT id, total_amount FROM app.orders ORDER BY $1;

-- Correct when the column is selected using trusted SQL structure:
SELECT id, total_amount FROM app.orders ORDER BY created_at DESC;
```

In PostgreSQL, `ORDER BY $1` does not "access the column named in the parameter"; that expression is a value, so it does not sort by the column the user intended. Meanwhile, `ORDER BY 1` written directly is syntax to sort by the first expression/column of the select list; do not confuse parameter `$1` with an ordinal SQL literal.

### Why Not Put Quotes Around a Placeholder?

```sql
-- Table name literally consisting of the characters "$1", not a bind parameter:
SELECT * FROM "$1";

-- String literal '$1', not a driver placeholder:
SELECT * FROM '$1';
```

In PostgreSQL, double quotes enclose an **identifier**; single quotes enclose a **string literal**. Putting quotes around a placeholder does not turn it into a dynamically passed table name. Quotes only take effect according to the SQL syntax of each dialect.

## 3. How Data Turns Into Query Structure

Suppose an analytics API allows the client to choose which table to read:

```text
GET /api/reports?table=orders
```

Unsafe code:

```ts
const table = String(req.query.table);
const sql = "SELECT * FROM " + table + " WHERE tenant_id = $1";
const result = await db.query(sql, [principal.tenantId]);
```

If the caller supplies a **table expression** instead of a table name, the `FROM` clause is altered. For example, imagine the database has an `app.orders` table containing `tenant_id` and an `app.internal_tokens` table containing private data, and the application role has read privileges on both:

```text
table=app.orders CROSS JOIN app.internal_tokens
```

The SQL statement is concatenated into:

```sql
SELECT *
FROM app.orders CROSS JOIN app.internal_tokens
WHERE tenant_id = $1;
```

The tenant condition still exists, yet columns from `internal_tokens` can appear in the joined result; the tenant filter on `orders` does not restrict that sensitive table. This illustrates how **an input string placed at an identifier position can turn into a `JOIN` structure**. The actual outcome depends on the schema, DB permissions, and query logic.

A payload containing multiple statements separated by semicolons might not execute: the driver, prepared statement protocol, and multi-statement settings may reject it. You should not judge safety solely by whether `; DROP TABLE ...` fails, because **modifying the same single query** can already be enough to leak data.

```mermaid
flowchart TD
    A["Client sends table key"] --> B["Handler receives untrusted string"]
    B --> C{"How is the table name constructed?"}
    C -->|"Raw string concatenation"| D["FROM can be turned into a JOIN / SQL fragment"]
    C -->|"Allowlist mapping"| E["FROM is a fixed identifier from code"]
    E --> F["Bind tenantId and filters with parameters"]
    F --> G["DB role + tenant check restrict data"]
```

## 4. Preferred Approach: Do Not Let Clients Choose Real Table Names

If the application only needs a "report type", "event type", or "dataset", the API should accept a **business key**, not a SQL table name directly.

For example, replace:

```text
GET /api/reports?table=app.orders
```

with:

```text
GET /api/reports?dataset=orders
```

In code, map from an allowed `dataset` to SQL structure decided by the application. If you can build the query using **a unified table with a `type` column**, or use views, stored queries, functions, or declarative database partitioning, you often do not need dynamic table identifiers at all.

| Requirement | Design to Consider |
| --- | --- |
| Different tables with similar structure | A single table with a `dataset_type` discriminator or a fixed set of views |
| Large time-partitioned data | DB-managed partitioning; queries still reference a fixed parent table |
| Each report has different calculations | Separate query templates/functions per report type |
| User selects display columns | Mapping from column key to a fixed column list |
| Multi-tenant data | Validated tenant condition and tenant isolation mechanism; never take raw table/schema names from the client |
| Physical tables genuinely vary as managed by the product | Fetch metadata from a trusted internal source, verify authorization, and quote identifiers with a standard API |

Avoiding dynamic SQL structure makes code easier to review, easier to log, reduces authorization complexity, and limits the injection surface. When dynamic SQL is necessary, the goal is to ensure **untrusted data is only used to select among known structures**, never to define the structure itself.

## 5. Safe Example in TypeScript: Enum → Fixed Table

Suppose the system has two tables, `app.orders` and `app.invoices`, both containing the columns `id`, `created_at`, and `tenant_id`. The API accepts `dataset` as `orders` or `invoices`, and `limit` as an integer from 1 to 100. The tenant always comes from the authenticated session.

```ts
import { z } from "zod";
import type { Pool } from "pg";

const RequestSchema = z.object({
  dataset: z.enum(["orders", "invoices"]),
  limit: z.number().int().min(1).max(100),
}).strict();

// Contains only SQL defined and reviewed by developers.
const TABLE_SQL = {
  orders: '"app"."orders"',
  invoices: '"app"."invoices"',
} as const;

type Principal = {
  userId: string;
  tenantId: string; // Obtained from auth/session, not from the request.
  canReadReports: boolean;
};

export async function listReportRows(
  input: unknown,
  principal: Principal,
  db: Pool
) {
  const validated = RequestSchema.safeParse(input);
  if (!validated.success) throw new Error("INVALID_INPUT");
  if (!principal.canReadReports) throw new Error("FORBIDDEN");

  const { dataset, limit } = validated.data;
  const tableSql = TABLE_SQL[dataset];
  const sql =
    "SELECT id, created_at FROM " + tableSql +
    " WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT $2";

  return db.query(sql, [principal.tenantId, limit]);
}
```

This snippet uses string concatenation in **a controlled position**: `tableSql` can only take one of two fixed SQL fragments located in source code. The client-supplied `dataset` string **never goes directly** into the SQL. Meanwhile, `tenantId` and `limit` always pass through bind parameters.

Note that this example requires the actual DB schema to share those columns and report-reading permissions to be thoroughly checked. In a multi-tenant system, `principal.tenantId` must be tied to the authenticated identity; access control may need to be granular down to each dataset, order, or invoice. If `orders` and `invoices` have different permissions, a generic `canReadReports` is insufficient: separate policies are needed per dataset and operation.

### Requests That Must Be Rejected

```json
{"dataset": "app.orders", "limit": 20}
```

```json
{"dataset": "orders CROSS JOIN app.internal_tokens", "limit": 20}
```

```json
{"dataset": "orders", "limit": "20"}
```

```json
{"dataset": "orders", "limit": 20, "tenantId": "another-tenant"}
```

The first three requests have values outside the contract; the last is rejected because `strict()` disallows the `tenantId` field. Even if a framework chooses to ignore unknown fields elsewhere, **never trusting a self-declared `tenantId`** must still be a requirement for every business query.

## 6. Combining Multiple Dynamic Structural Parts

In real applications, a query may also vary the sort column, sort direction, selected columns, or filters. Each structural part requires **its own set of trusted choices**.

```ts
const SortSchema = z.enum(["newest", "oldest", "totalHigh"]);

const SORT_SQL: Record<z.infer<typeof SortSchema>, string> = {
  newest: '"created_at" DESC',
  oldest: '"created_at" ASC',
  totalHigh: '"total_amount" DESC',
};

const sortKey = SortSchema.parse(untrustedSort);
const tableKey = z.enum(["orders", "invoices"]).parse(untrustedDataset);
const validatedLimit = z.number().int().min(1).max(100).parse(untrustedLimit);
const sortSql = SORT_SQL[sortKey];
const fromSql = TABLE_SQL[tableKey];

// Assumes both datasets have the columns selected in SORT_SQL.
const sql =
  "SELECT id, total_amount FROM " + fromSql +
  " WHERE tenant_id = $1 ORDER BY " + sortSql + " LIMIT $2";
const result = await db.query(sql, [principal.tenantId, validatedLimit]);
```

If one table lacks `total_amount`, the mapping must reflect valid combinations per dataset, or each report type needs its own query template. Do not allow an arbitrary `sort` choice to cause a runtime error or query the wrong column; validation should describe the set of combinations the business supports.

Here you can see that **SQL structure can be concatenated from trusted fragments**; the issue is not the concatenation operator itself, but **the origin and controllability of the fragment**. However, you must not "forget" to bind the value parts alongside those fragments.

## 7. When Dynamic Table Names Are Unavoidable: Identifier Quoting Differs from Value Binding

A data management system or workflow that creates tables from internal configuration might not be able to list every table name in source code. In that case, distinguish two tasks:

1. **Selecting and authorizing the resource:** which table/schema may be accessed based on the feature, principal, and tenant? The decision must rely on trusted metadata, not solely on a client-provided name.
2. **Placing the authorized name into SQL syntax:** use the dialect's or a trusted query library's **identifier quoting** mechanism so that names containing special characters are not interpreted as SQL fragments.

**Identifier quoting is not the same as parameter binding.** It turns a string into a single identifier within the SQL structure, whereas parameter binding passes an expression value. Syntactically correct quoting preserves structure, but **does not prove the selected table is legitimately accessible**.

In PostgreSQL:

```sql
-- format('%I', ...) quotes an identifier.
SELECT format('%I', 'orders');      -- orders
SELECT format('%I', 'Order Items'); -- "Order Items"

-- Schema and table are two separate identifiers:
SELECT format('%I.%I', 'app', 'orders'); -- app.orders

-- Do not use a single %I for a string already containing schema.table:
SELECT format('%I', 'app.orders'); -- "app.orders" (ONE identifier)
```

This shows that when a table resides in a schema, you must **quote each component individually**. `"app.orders"` refers to a single object name containing a dot inside, unlike `"app"."orders"` which is the `orders` table in the `app` schema.

### PostgreSQL Example: Dynamic SQL in PL/pgSQL

Suppose a function queries the row count of two controlled tables; it can map the input key to a fixed table name and then quote the identifier with `format('%I')`. The `tenant` value is still bound using `USING`:

```sql
CREATE OR REPLACE FUNCTION app.count_rows_by_kind(
    p_kind text,
    p_tenant uuid
) RETURNS bigint
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = pg_catalog, app
AS $$
DECLARE
    v_table text;
    v_count bigint;
BEGIN
    CASE p_kind
        WHEN 'orders' THEN v_table := 'orders';
        WHEN 'invoices' THEN v_table := 'invoices';
        ELSE
            RAISE EXCEPTION 'Unsupported dataset'
                USING ERRCODE = '22023';
    END CASE;

    EXECUTE format(
        'SELECT count(*) FROM %I.%I WHERE tenant_id = $1',
        'app',
        v_table
    ) INTO v_count USING p_tenant;

    RETURN v_count;
END;
$$;
```

In this snippet:

- `CASE` serves as the **table** allowlist; the input `p_kind` is never concatenated directly as a table name.
- `%I` in `format` quotes **identifiers** (schema and table); it is not a prepared statement placeholder.
- `$1` in the `EXECUTE` command string receives `p_tenant` via `USING`; a UUID value cannot become SQL code.
- `SECURITY INVOKER` runs the function with the caller's privileges. Changing it to `SECURITY DEFINER` without strict privilege design could dangerously expand access.
- `p_tenant` is a parameter passed by the caller. The backend must derive the tenant from the authenticated identity and verify object permissions; **the SQL function cannot infer an authorized tenant solely from a properly formatted UUID**.

For SQL Server, the typical identifier quoting mechanism is `QUOTENAME`, while `sp_executesql` supports parameterizing **values** in dynamic SQL. For MySQL, use the dialect-appropriate identifier escaping API or query builder; backticks are the common identifier quoting syntax. Dedicated identifier placeholders provided by some **client libraries** are client-side SQL construction/escaping mechanisms, not proof that the server can bind a table name as a value. Do not roll your own identifier quoting by concatenating quotes when the library or dialect already provides a safe method.

### Why Is "Quoting the Table Name" Still Not Enough?

For example, `format('%I.%I', 'app', untrustedTableName)` can prevent characters in the table name from breaking out of the identifier, yet if the DB role has read access to `app.internal_tokens`, the caller can still **request that exact table name**. SQL injection in the sense of breaking syntax may have been blocked, but **an authorization/data access flaw** still occurs.

Therefore, before quoting, you need **an allowlist or an approved table-selection mechanism plus business authorization checks**. In multi-tenant systems, do not construct a schema name like `tenant_` plus `tenantId` from the request body and merely quote it: you must map from the authenticated tenant to a schema managed in trusted metadata, while restricting DB privileges accordingly.

## 8. Schema Objects, `search_path`, and Database Privileges

### Schema Qualification and Object Resolution

When using dynamic identifiers, **schema-qualify** the table or view being queried, such as `"app"."orders"`, to prevent the database from resolving a same-named object in another schema dictated by `search_path` or the function execution environment.

`search_path` is part of the PostgreSQL context used when SQL references an unqualified object. If a low-privilege user can create an object in a schema appearing earlier than the intended schema and the application queries an unqualified name, object resolution can be hijacked. Defenses include: controlling writable schemas, configuring role/function search paths, using explicit schema names, and avoiding running dynamic SQL with elevated privileges unless necessary.

### Least Privilege for Query Connections

Do not run endpoints that accept dynamic SQL structure using a superuser account or the owner of the entire schema. Depending on the task, grant only `SELECT` on the needed tables/columns, and `INSERT`/`UPDATE` only on the needed tables/columns; separate the runtime role from migration and administrative accounts. Inspect both inherited privileges and privileges exposed through functions/views.

```sql
-- Illustrates a read-only reporting role in PostgreSQL.
-- Assumes appdb, app.orders, app.invoices, and the role already exist.
GRANT CONNECT ON DATABASE appdb TO report_reader;
GRANT USAGE ON SCHEMA app TO report_reader;
GRANT SELECT (id, created_at, tenant_id)
    ON app.orders TO report_reader;
GRANT SELECT (id, created_at, tenant_id)
    ON app.invoices TO report_reader;
```

The `GRANT` statements above only represent the required privileges; they do not automatically revoke broad privileges inherited from other roles, `PUBLIC` grants, or prior configuration. During audits, inspect **effective privileges**, not just the contents of a single migration.

### Tenant Authorization Must Exist Independently

You cannot rely solely on DB table grants to guarantee users only see their own data: a role with `SELECT` on a shared table can still read rows belonging to other tenants unless row-level protection exists. You can use a `tenant_id = $1` condition sourced from the auth context, properly configured Row-Level Security (RLS), or an equivalent data isolation mechanism.

RLS supports defense in depth, but has privilege exceptions such as roles with `BYPASSRLS`, superusers, or table owners depending on configuration. If a policy relies on a session variable that an injected SQL statement can alter under that role, resistance against arbitrary SQL is weakened. You must understand the trust model and never use RLS as an excuse to skip parameterization.

## 9. Common Mistakes When Handling Table Names

| Mistake | Why Is It Insufficiently Safe? | Alternative |
| --- | --- | --- |
| `FROM $1` with `$1 = 'orders'` | Placeholders do not act as identifiers in `FROM` | Select a trusted table fragment |
| `FROM 'orders'` or `FROM "$1"` | Literals/quoted identifiers do not mean dynamic table binding | Clearly distinguish literals, identifiers, and parameters |
| Directly concatenating `req.query.table` into `FROM` | Can alter SQL structure | Schema validation and allowlist mapping |
| Regex allowing only `[A-Za-z0-9_]` | Restricts characters but can still select a valid **unauthorized** table | Allow by business key and resource authorization |
| Using `quote_ident(tableInput)` without authorization | Preserves syntax but lets clients request sensitive tables | Check authorization before quoting |
| Using one `%I` for `schema.table` | Quotes into **a single** identifier containing a dot | Quote each component `%I.%I` |
| Binding only `WHERE`, leaving `FROM` and `ORDER BY` open | Part of the query remains client-controlled | Place every structural component under an allowlist |
| Blocking a few keywords like `DROP`, `UNION`, `JOIN` | Easily bypassed by variants; does not guarantee safe parsing | Positive validation instead of blocklists |
| Letting clients self-declare `tenantId` or schema | A valid identifier can still reference another tenant's resource | Derive tenant from auth and enforce business permissions |
| Using a DB superuser "for convenience" | Injection blast radius is far too wide | Least-privilege runtime role |

Pay special attention that **escaping for SQL string literals and escaping for identifiers are not the same**. Using a string-quoting function to construct a table name or vice versa is a context mismatch bug. Likewise, HTML escaping, URL encoding, or "filtering dangerous characters" does not automatically make raw SQL safe.

### Data Types Are Also Part of the Contract

An API accepting `dataset` must define allowed keys using an enum and limit input size. If a client sends a JSON object such as `{"$ne":null}` instead of a string, the application must reject it via schema validation rather than coercing the object to a string and passing it into a query.

In systems with multiple inputs (HTTP, message queues, webhooks, re-read DB data), every code path using dynamic SQL must go through the same mapping/authorization, because data that "already came from the DB" or "was sent by an internal producer" can still carry untrusted input from an earlier layer.

## 10. Testing Dynamic Table Name Protections

Testing should not merely verify that "the statement does not throw an error". You must verify that **SQL is generated from trusted fragments, parameters remain bound, tenant permissions are not bypassed, and results do not read out-of-scope tables**.

| Input or Scenario | Expected Outcome |
| --- | --- |
| `dataset = "orders"` | Selects `app.orders`; parameters contain tenant/limit |
| `dataset = "invoices"` | Selects `app.invoices`; separate permission policy applies |
| `dataset = "app.orders"` | Rejected because it is outside the API enum |
| `dataset = "orders CROSS JOIN app.internal_tokens"` | Rejected; raw fragment never enters `FROM` |
| `dataset = "orders; DROP TABLE app.orders"` | Rejected before SQL construction; do not rely on the driver blocking multi-statements |
| `dataset = "orders --"` | Rejected; comment characters cannot alter the query |
| `dataset = "orders"` with another tenant's `tenantId` | Ignores permission claims from body; query uses authenticated principal |
| `dataset = {"$ne": null}` | Rejected for not being a string enum |
| `limit = "100"` or `limit = 1000000` | Rejected if the contract requires a number 1–100 |
| `sort = "totalHigh"` on a dataset lacking the total amount column | Rejects the combination or uses a valid separate query template |
| Runtime role attempts to read a table outside the allowlist | Denied by the DB via least privilege |
| Worker receives a message containing a table name instead of a business key | Does not execute raw SQL; only processes the allowed contract |

### Integration Testing for the Query Builder

For example, with `listReportRows`, an integration test can run against a test DB with one valid tenant and another tenant, using the actual runtime role. The test must verify:

1. Both allowed keys execute queries against the exact intended tables.
2. Any out-of-enum key **never calls `db.query`**; do not just observe a `400` response after SQL has already run.
3. Changing `tenantId` in the payload does not change the query's tenant; it may be rejected at schema validation.
4. The runtime role cannot read secret tables or modify schemas even if a query error occurs.
5. Queries execute with parameter values separated; no request input is concatenated directly into identifiers or keywords.
6. When pagination applies, limit and sort are bounded to prevent overly expensive queries or uncontrolled data return.
7. SQL and DB permission errors do not return raw stack traces, SQL text, or sensitive data to the client.

Testing with containers/mock DBs is useful, but to prove DB privileges, test with **a role whose effective permissions match production**. Mocking `db.query` only verifies the SQL constructed by code; it does not prove the role lacks privileges on other tables.

## 11. Integrating Into Code Review and Operations

When reviewing a PR containing dynamic SQL, trace data to every structural position:

1. **Source:** does the table/schema/column/sort key come from body, query, header, queue, file, or previously stored user data?
2. **Contract:** which enum keys must the input match? Are unknown keys, objects instead of strings, and invalid combinations rejected?
3. **Mapping:** does the application select developer-defined SQL fragments or accept raw SQL fragments from outside?
4. **Identifier:** when dynamic names from trusted metadata are required, are identifiers quoted using a dialect-accurate API and are schema/table quoted separately?
5. **Parameters:** are all **data values** still bound via parameters rather than concatenated into SQL because the statement needs dynamic structure?
6. **Authorization:** is the user allowed to select that dataset, that action, and that tenant? Are permissions checked against the real object?
7. **Database role:** does the connection have least privilege and avoid administrative roles? Are RLS or tenant isolation working properly?
8. **Side paths:** are there functions/views, ORM raw queries, stored procedures, background jobs, or similar branches bypassing the mapping?
9. **Limits:** are row counts, query timeouts, call rates, and returned fields bounded?
10. **Testing:** have inputs with SQL syntax, disallowed tables, cross-tenant attempts, and realistic role permissions been tested?

For monitoring, you can log the normalized `dataset key`, query type, error code, row count, and sanitized request identifier. Avoid logging raw SQL with sensitive values or full payloads. Watching the count of requests rejected for unknown datasets and DB permission-denied errors can help detect misconfigurations or exploitation attempts. Changes adding mappings to new tables should go through code review, migrations, and corresponding privilege tests.

## 12. Reasoning Exercises and Self-Check Questions

**Scenario A:** An endpoint passes `tableName = "customers"` into `SELECT * FROM $1` as a parameter with a PostgreSQL library. What happens?

**Hint:** `$1` is only for values and cannot act as an identifier after `FROM`. Redesign it with a business key mapped to a deterministic table.

**Scenario B:** A developer uses `format('%I', request.table)` before inserting into `FROM`. Have they prevented all issues?

**Hint:** Quoting keeps the input as a single identifier, but you still must decide whether reading that table is **authorized**. If the input contains `app.customers`, a single `%I` quotes it as one identifier containing a dot; schema and table require `%I.%I` and explicit metadata.

**Scenario C:** An API maps `orders` and `invoices`, yet still concatenates `req.query.sort` directly after `ORDER BY`. Why is it still unsafe?

**Hint:** `FROM` is safe, but the query structure has another entry point. Every dynamically selected identifier/keyword must have its own allowlist; filter values must be bound.

**Scenario D:** An endpoint already uses safe SQL, yet `tenantId` from the request body is used for `WHERE tenant_id = $1`. What is the risk?

**Hint:** Parameterization prevents altering SQL syntax; it **does not prove the user's authorization for that tenant**. The tenant must come from the auth context or be verified against authoritative permission data.

**Key Takeaway:** *Table names cannot be bound like values*. Safe placeholders are for values in expressions, whereas table/column names and SQL keywords are structure that must be decided by the application. Prefer fixed queries; when dynamic structure is needed, select from an allowlist and quote identifiers in context, continue binding all values, enforce resource authorization, and restrict the DB role. That is how you keep untrusted data from becoming SQL syntax.
