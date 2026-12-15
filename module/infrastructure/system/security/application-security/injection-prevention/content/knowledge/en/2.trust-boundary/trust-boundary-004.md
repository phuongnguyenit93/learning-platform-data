# Input from API Client: Identifying and Protecting Trust Boundaries

## 1. Why Is an API Client Untrusted?

In application security, a **trust boundary** is where data moves from a zone with low control to a zone privileged to perform more sensitive operations. For APIs, the boundary appears the moment the server receives a request from a web app, mobile app, CLI, partner system, or any HTTP client.

A browser can lock an input box and a mobile app can show only certain menu choices, yet callers can still craft requests with HTTP tools, modify JavaScript, replay old requests, or spoof a client version. Therefore, **the backend must independently check every value taken from a request before using it to construct queries, commands, paths, expressions, or output content**.

This is part of *injection* prevention: vulnerabilities that occur when untrusted data is interpreted as syntax of SQL/NoSQL, the OS, LDAP, XPath, templates, HTML/JavaScript, or instructions for a language model.

After this lesson, the reader will be able to:

- Point out locations where API client data crosses a trust boundary.
- Distinguish authentication, authorization, data validation, and safe handling at the point of use (safe sink).
- Design API inputs with explicit schemas and apply context-appropriate injection defenses.
- Write test suites confirming malicious data is rejected or treated purely as data.

## 2. How Does Data Cross the Boundary?

```mermaid
flowchart LR
    A["API client<br/>web, mobile, script, partner"] -->|"HTTP request: every field needs review"| B["Gateway / HTTP parser"]
    B --> C["API handler: schema, authn, authz"]
    C --> D["Business service: business rules"]
    D --> E["SQL / NoSQL / OS / template / LLM"]
    C -.->|"Do not pass raw request"| E
```

**Gateways, HTTPS, and login do not automatically turn every value in a request into trusted data.** HTTPS protects transport; token authentication establishes identity after verifying signature, expiration, issuer, and audience per configuration; however, logged-in users can still submit bad data or intentionally exploit the system. Authorization must also determine which resources that user is allowed to act on.

Input locations to account for:

| Location in Request | Example | Risk if Used Directly |
| --- | --- | --- |
| Path parameter | `GET /orders/:orderId` | Placed into SQL, commands, or file paths; accessing unowned orders. |
| Query string | `?sort=price&limit=20` | `sort` concatenated into `ORDER BY` syntax; large record counts causing overload. |
| JSON/form body | `{"email":"a@example.com"}` | Strings or objects containing NoSQL operators, unexpected privilege fields added. |
| Headers and cookies | `X-User-Id`, `X-Forwarded-For`, session cookie | Spoofing identity or network context when trusting client headers directly. |
| Filenames, metadata, multipart | `report.csv`, `Content-Type` | Path traversal, file-processing commands, storing content that causes XSS when displayed. |
| WebSocket/GraphQL payload | Query variables, event messages | Passing unchecked input into resolvers, databases, or execution systems. |

A value can traverse multiple layers, such as `req.body.keyword` → controller → service → SQL. **The actual point of danger is where data can become executable syntax**, even after passing through several internal methods. TypeScript types, DTOs, or frontend-declared data types do not guarantee that runtime requests match those types.

## 3. Which Types of Injection Can Client Input Trigger?

| Destination (*sink*) | How Bugs Typically Arise | Primary Defense |
| --- | --- | --- |
| SQL | Concatenating request strings into `WHERE`, `ORDER BY`, or table/column names. | Prepared statements with parameters for **values**; allowlists for identifiers and sort orders. |
| NoSQL | Passing raw JSON body into `find`/filter conditions, allowing objects like `{"$ne":null}` instead of strings. | Validate scalar types and schema; build filters server-side with fixed fields, never accept arbitrary operators. |
| OS command | Concatenating input into shell commands or program arguments. | Avoid the shell; use specialized APIs/`execFile` with an argument array; restrict operations and parameters. |
| LDAP/XPath | Concatenating values into search/filter expressions. | Use parameterized APIs if available, or escape for the **exact target syntax** and restrict query structure. |
| HTML/DOM/template | Reflecting or storing input then inserting it into HTML, attributes, URLs, or executed templates. | Context-aware output encoding, auto-escaping, `textContent` instead of `innerHTML` when only text is needed. |
| LLM/prompt | Placing client-controlled text into prompts and treating instructions inside it as authoritative commands. | Separate data from trusted instructions, restrict tools/permissions, validate sensitive actions and outputs. |

Several other issues also stem from trusting the client but are **not synonymous with injection**: mass assignment (letting clients set `role`, `isAdmin`), IDOR/BOLA (letting clients access another user's resource ID), and SSRF (letting clients choose the URL the server requests). They require dedicated defenses alongside injection prevention.

### Scenario: Client Sends Extra Fields Not Present in the UI

Suppose a product search API is designed to accept:

```json
{
  "keyword": "bàn làm việc",
  "sort": "newest",
  "limit": 20
}
```

A custom caller might send:

```json
{
  "keyword": "' OR '1'='1",
  "sort": "name DESC; DROP TABLE products; --",
  "limit": "1000000",
  "tenantId": "another-tenant"
}
```

Signals to detect: `keyword` contains characters with special meaning in SQL; `sort` contains SQL syntax instead of an option code; `limit` is an out-of-range string; `tenantId` is a client-added field attempting to alter data scope. You do not need to assume every such string is a successful attack. **A secure system must guarantee they cannot alter query structure or access rights**, regardless of the caller's intent.

## 4. Input Processing Pipeline at the API Boundary

### Step 1 — Limit and Parse the Request

Accept only the content types the endpoint supports; cap body size, multipart part count, file size, JSON depth, and processing resources. Parse using standard parsers and handle malformed JSON errors. For query strings, explicitly define how duplicate parameters (`?role=user&role=admin`) and array/object notations are handled; avoid silently picking different values at the gateway versus the application.

### Step 2 — Validate Schema **on the Server**

For each endpoint, specify allowed field names, true runtime types, lengths, ranges, formats, and enum values. For example:

- `keyword`: trimmed string, 1–80 characters long.
- `sort`: accepts only `name` or `newest`.
- `limit`: integer from 1 to 50; do not implicitly coerce the string `"50"` to a number unless the API contract permits it.
- Any undeclared fields, such as `role`, `tenantId`, `filter`, or `operator`, are rejected under a strict schema policy.

Validate according to **each field's semantics**. No single regex or generic `sanitize()` function is simultaneously safe for SQL, shell, HTML, and prompts. If normalization is needed (trim, Unicode normalization, URL decoding), follow a consistent order and validate the final value actually used; avoid unintended multiple decodes or letting different components interpret a string differently.

### Step 3 — Authenticate and Authorize from Authoritative Sources

Read identity from a **backend-verified** session or token. Derive `tenantId`, roles, and accessible resources from the server-side security context; never take those permissions from caller-supplied bodies or headers. When an API acts on `orderId` or `documentId`, it must also verify the caller has permission on that **specific resource**. A type-valid schema does not replace authorization.

### Step 4 — Handle Safely at the Sink

- Values in SQL go through bound parameters, not SQL string concatenation.
- SQL parts that cannot be bound as parameters (e.g., column names, sort direction) must be chosen from a fixed server-defined mapping.
- For NoSQL, construct filter objects from type-validated fields; never pass `req.body` straight into queries.
- For OS commands, avoid shell interpolation; restrict the program, arguments, execution privileges, and paths.
- For HTML output, encode per display context; input validation does not replace output encoding. For content sent to LLMs, maintain restrictions on system action privileges.

### Step 5 — Error Handling, Observability, and Impact Reduction

Return `400` for invalid input and `401/403` for authentication/authorization errors per the API contract; avoid returning raw SQL, stack traces, internal details, or secrets. Log structured entries for error type, endpoint, request ID, and anomaly signals while redacting tokens, passwords, and sensitive data. Apply least privilege to database/service accounts, timeouts, and rate limits to reduce impact if one defense layer is missed.

## 5. TypeScript Example: From Dangerous SQL Concatenation to Safe Querying

Consider a product search API by keyword, order, and result limit. The following puts unchecked input into SQL syntax:

```ts
// Unsafe: illustrative bug example, do not use in production.
async function unsafeSearch(body: any) {
  const sql = `SELECT id, name FROM products
    WHERE name ILIKE '%${body.keyword}%'
    ORDER BY ${body.sort}`;
  return pool.query(sql);
}
```

Here `keyword` can break out of the SQL string; `sort` can alter the `ORDER BY` expression structure. String concatenation—even after checking length—does not address the root risk.

A safer design uses **Zod to validate requests at runtime**, **PostgreSQL binding for values**, and a **fixed mapping for the ORDER BY clause**:

```ts
import { z } from "zod";
import { Pool } from "pg";

const pool = new Pool();

const searchSchema = z.object({
  keyword: z.string().trim().min(1).max(80),
  sort: z.enum(["name", "newest"]).default("newest"),
  limit: z.number().int().min(1).max(50).default(20),
}).strict();

const orderBySql = {
  name: "name ASC",
  newest: "created_at DESC",
} as const;

export async function searchProducts(
  rawBody: unknown,
  tenantIdFromVerifiedSession: string,
) {
  // From arbitrary input to a type- and value-validated object.
  const { keyword, sort, limit } = searchSchema.parse(rawBody);

  const result = await pool.query(
    `SELECT id, name, created_at
     FROM products
     WHERE tenant_id = $1 AND name ILIKE $2
     ORDER BY ${orderBySql[sort]}
     LIMIT $3`,
    [tenantIdFromVerifiedSession, `%${keyword}%`, limit],
  );

  return result.rows;
}
```

In the HTTP handler, catch schema errors and return `400` before calling `searchProducts`; meanwhile, authentication middleware must set `tenantIdFromVerifiedSession` from the verified session/token. Every tenant-related query applies data partitioning conditions and appropriate authorization checks.

Key points explained:

1. `rawBody: unknown` reminds us external data has no trusted type yet. `.strict()` rejects unexpected fields like `tenantId`.
2. `keyword` is bound only to parameter `$2`. Strings like `' OR '1'='1` are passed by the driver as **data values**, not turned into SQL operators.
3. `sort` has only two valid values; the server picks a pre-written SQL fragment from `orderBySql`. `$n` cannot be used to substitute column names or `ASC/DESC` keywords.
4. `limit` is a bounded integer bound to `$3`, preventing callers from manipulating returned row counts.
5. `tenantIdFromVerifiedSession` comes from server-side authentication, not `rawBody`.

**Note:** With `ILIKE`, `%` and `_` characters in the keyword still act as search wildcards. They do not cause SQL injection when bound, but if the business requirement is *exact substring matching*, wildcards must be escaped per the database's `LIKE` conventions. Syntactic safety and business semantics are two distinct requirements.

NoSQL examples also require type checks before building filters:

```ts
// Do not accept an arbitrary filter object from the caller.
const lookupSchema = z.object({ email: z.string().email() }).strict();
const { email } = lookupSchema.parse(rawBody);
const user = await usersCollection.findOne({ email });
```

If a client's `{ email: { $ne: null } }` were passed directly into `findOne`, the query meaning could change. The schema above ensures only a valid email string enters the filter.

## 6. Test Matrix for the API Boundary

For the product search endpoint above, test valid requests, intentionally modified requests, and database-layer behavior:

| Test Case | Sample Input | Expected Outcome |
| --- | --- | --- |
| Valid | `{"keyword":"bàn","sort":"name","limit":10}` | Processed; query returns only data within the authorized tenant. |
| SQL-injection-like string | `keyword` is `' OR '1'='1` | May be a valid search keyword, yet **does not** alter SQL structure or bypass tenant condition. |
| SQL syntax injected in sort | `"sort":"name DESC; DROP TABLE products"` | Rejected by schema (`400` per API contract). |
| NoSQL operator object | `"keyword":{"$ne":null}` | Rejected because `keyword` is not a string. |
| Wrong numeric type | `"limit":"50"` or `"limit":1000000` | Rejected for wrong type or out-of-range value. |
| Extra field | Adding `"tenantId":"another-tenant"` or `"role":"admin"` | Strict schema rejects; never used to determine permissions. |
| Accessing another tenant's resource | User A requests valid ID belonging to tenant B | Rejected or returns no data based on server-side authorization checks. |
| Oversized body / malformed JSON | Payload exceeds limit or broken JSON | Blocked at parser/gateway per policy; no query executed. |

During automated testing, do not check only HTTP status. Verify that other tenants' data is not exposed, queries use bound parameters, no side commands execute, and special data is stored/displayed in the proper context. Use a test database and low-privilege account; test variants such as JSON arrays instead of scalars, nested objects, duplicate parameters, empty values, Unicode, and data read back from storage.

## 7. Common Mistakes

- **Validating only on the frontend:** callers can bypass the UI and send requests directly.
- **Trusting logged-in clients:** authentication says who is calling, not that their content is safe or that they are authorized for every resource.
- **Using keyword denylists:** filtering `'`, `--`, `SELECT` does not cover every context and easily breaks valid data; parameterization and allowlists are the primary defenses.
- **Assuming ORMs are always safe:** `raw query` APIs, manually concatenated SQL templates, and NoSQL filter objects taken straight from JSON can still be dangerous.
- **Using one escape function for everything:** data entering SQL, shell, HTML, LDAP, and prompts follows different rules.
- **Accepting the entire body to update models:** can lead to mass assignment and feed unintended fields into sensitive operations.
- **Checking only upon request receipt:** data stored in databases or received from other services can still cause *stored injection* when reused in a new context.

## 8. Checklist When Designing a New API

Before deploying an endpoint that receives client data, developers should be able to answer:

1. Which fields come from the request, and which must come from backend-verified identity/permissions?
2. Is there a runtime schema explicitly defining fields, types, lengths, bounds, enums, and extra-field policies?
3. At which sinks is each field used: SQL, NoSQL, OS, files, HTML/templates, LDAP/XPath, or LLM?
4. At each sink, what mechanism prevents data from being interpreted as syntax: binding, allowlist, safe API, or context-aware encoding?
5. Are there authorization checks on the **specific resource**, size/rate limits, and errors that do not leak internal information?
6. Do tests cover mistyped data, inputs carrying control characters/special syntax, and cross-tenant/cross-privilege operations?

Principle to keep throughout: **the client provides data and intent to perform an action; the backend decides whether the data is valid, whether the action is permitted, and how to pass values safely into each destination system.**
