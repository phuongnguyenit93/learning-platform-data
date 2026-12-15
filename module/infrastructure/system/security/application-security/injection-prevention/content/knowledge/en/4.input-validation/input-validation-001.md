# Server-side validation: validating input data at the server

> **Chapter:** Input validation  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** Server-side validation – validating untrusted data at the application entry boundary, before using it in business logic and systems with executable syntax.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain why **server-side validation** is mandatory even when the browser already validates data.
2. Distinguish **parsing**, **validation**, **normalization**, **authentication**, **authorization**, and **injection defenses at the data consumption sink**.
3. Design schemas for body, query, path, header, and data from external systems using explicit allowlist rules.
4. Perform type, length, range, format, nested structure, and business rule validation; return safe and consistent errors.
5. Write an illustrative endpoint with Express, Zod, and parameterized SQL; identify bugs that cannot be fixed by validation alone.
6. Design test suites for invalid types, boundary values, extra fields, ambiguous representations, and privilege escalation behaviors.

## 1. What is server-side validation?

**Server-side validation** is the process by which the server verifies whether received data meets the input contract and required constraints before allowing that data to affect business logic. Data sources may include HTTP requests, WebSockets, uploaded files, webhooks, message queues, or responses from other APIs.

For example, a UI allows entering a quantity from 1 to 10:

```html
<input type="number" name="quantity" min="1" max="10" required>
```

Rules in HTML help users fill out forms correctly. However, a client can still send a request directly:

```http
POST /api/cart/items HTTP/1.1
Content-Type: application/json

{"productId":"p-123","quantity":-100,"unitPrice":1}
```

If the server only trusts browser-side rules, it may accept negative quantities or arbitrary prices. The backend needs to validate `quantity` and retrieve prices from trusted data controlled by the backend. Using HTTPS does not turn client-sent content into trusted data.

Within the scope of **injection prevention**, validation helps narrow down input and prevents incorrectly typed or non-contractual data from entering downstream steps. However, **validation cannot replace** parameterized SQL, context-aware HTML output handling, non-shell process execution APIs, or restricting AI tool permissions. Injection occurs at the point where the application allows data to be interpreted as control syntax.

## 2. Where does validation sit in the processing flow?

```mermaid
flowchart TD
    A[Client or external source] --> B[Size limits / Content-Type / timeout]
    B --> C[Appropriate parser]
    C --> D[Schema validation: type, shape, allowed values]
    D --> E[Business validation: field relationships, state, limits]
    E --> F[Server-verified identity and authorization]
    F --> G[Business logic execution]
    G --> H{Data consumption sink}
    H -->|SQL or NoSQL| I[Parameterized query / fixed structure]
    H -->|HTML / template| J[Context-aware encoding / text rendering]
    H -->|Shell / LDAP / XPath| K[Safe API / syntax-appropriate escaping]
    H -->|Prompt and tool| L[Authorization, tool constraints, confirmation]
```

The diagram shows **required responsibilities**, rather than enforcing the exact same middleware order for every application. Some endpoints need authentication before reading the full body; some business checks require database queries. Regardless of implementation order, sensitive decisions must take place on the server using verified data and permissions.

| Activity | Question to answer | Does it prevent injection on its own? |
|---|---|---|
| Parsing | Do input bytes represent JSON, form, XML, or a file? | No. Successful parsing does not mean the data is safe. |
| Schema validation | Are the fields, types, and allowed ranges correct? | Reduces attack surface; not sufficient on its own. |
| Normalization | Should a valid representation be normalized per domain rules? | No. Can cause bugs if normalized incorrectly or inconsistently. |
| Authentication | Who is making the request? | No. Needed to bind data to a verified principal. |
| Authorization | Does that principal have permission for this action/resource? | No. Prevents unauthorized access, but does not replace syntax defenses. |
| Sink defense | Could the data be interpreted as SQL, shell, HTML, or AI instructions? | This is the control layer that directly addresses contextual injection risk. |

An overarching principle: **"Validated" does not mean "safe to concatenate into any statement."** A `description` value shorter than 2,000 characters can still contain SQL quotes or HTML characters that are completely valid. They must continue to be handled properly where they are consumed.

## 3. Defining the data contract: what is accepted?

Instead of asking "which malicious strings should be blocked?", start with "what types of data does this endpoint actually need to accept?". The **allowlist** approach (defining valid input) gives every component a clear and testable contract.

### 3.1. Allowed structure and fields

For example, a note creation API only needs `title` and `content`:

```json
{
  "title": "Inspection schedule",
  "content": "Complete review"
}
```

A request attempting to add `ownerId`, `isAdmin`, `approved`, or `createdAt` must be handled according to a defined policy. If these fields are server-managed, it is usually best to **reject** them at the note creation endpoint to catch out-of-contract clients. Some APIs choose to ignore unknown fields for compatibility, but this must be an explicit decision—never automatically write all fields into a model.

Dangerous pattern:

```js
// Unsafe: copies raw input directly into a model containing sensitive fields.
Object.assign(noteRecord, req.body);
```

This creates a **mass assignment/over-posting** risk. A schema explicitly specifying allowed fields and an object constructed from validated data help mitigate this vulnerability.

### 3.2. Data types must be explicit

| Data type | What to check | Example rule |
|---|---|---|
| String | Required/optional, length, domain-specific characters/format | `title` is a non-empty string after trimming; maximum 120 characters. |
| Integer | Numeric type, finite, within safe and business bounds | `quantity` is an integer from 1 to 20. |
| Decimal | Value range, precision, rounding rules | Monetary amounts typically use minor integer units, exact decimal, or a dedicated currency type. |
| Boolean | Distinguish true `true`/`false` from the string `"true"` | `isGift` only accepts boolean if the JSON API specifies so. |
| Enum | Only one of the published choices | `deliveryMethod` is either `pickup` or `shipping`. |
| ID | Format, length, resource ownership constraint | `ticketId` may require a valid UUID **and** belong to an authorized account. |
| Date/time | Format, time zone, ordering, and bounds | `startAt` and `endAt` use a consistent time format; `endAt` is after `startAt`. |
| Array | Element types, count, duplicates, element relationships | `items` has 1 to 30 elements, each matching the schema. |
| Nested object | Key list, depth, total size | `address` contains only published fields. |
| File | Size, actual content type, count, access permissions | Image file under configured limit, stored with a server-generated name. |

**Beware of implicit type coercion.** In JavaScript, `Number("")` equals `0` and `Boolean("false")` equals `true`. Coercing input by default can produce unexpected values. For JSON APIs, prefer requiring the exact specified type; only convert strings to numbers if the contract (e.g., form-urlencoded) truly requires it, using logic with explicit error checking.

### 3.3. Cross-field constraints

Fields may be valid individually yet nonsensical together. For example:

- `endAt` must be after `startAt`.
- If `deliveryMethod = shipping`, a valid shipping address must be provided.
- The total quantity across line items must not exceed the allowed threshold.
- `newPassword` is only accepted when the password change flow satisfies current verification requirements.

These conditions belong to **business validation**; some must be re-checked inside a database transaction to prevent race conditions. For instance, inventory stock may change after the client sends the request.

## 4. Validate in the right order: parse, normalize, validate, use

### 4.1. Enforce limits before reading and parsing

Data can exhaust resources even without containing any injection strings. The backend needs appropriate limits for:

- Total request bytes; decompressed size if compressed bodies are supported.
- Number of fields, JSON/XML nesting depth, array element count, and individual element size.
- Number of files, parts, individual file size, and total upload size.
- Timeouts, quotas, and business-level rate limits.

Size limits reduce DoS impact but do not replace validation. When a body exceeds the threshold, return a controlled response (typically `413 Payload Too Large`). Unsupported media types typically return `415 Unsupported Media Type`; syntactically malformed data can return `400 Bad Request`.

### 4.2. Parse consistently, handle ambiguous input

Some request formats have multiple ways to represent the same field name:

```http
POST /api/profile HTTP/1.1
Content-Type: application/x-www-form-urlencoded

role=user&role=admin
```

A parser might take the first value, the last value, or create an array. Some JSON parsers also accept duplicate keys by keeping only one value. Risk arises if the gateway, middleware, and business logic interpret the same request differently.

Explicitly specify whether each field accepts **a single value or multiple values**; reject if it differs from the expected structure. For XML, use a parser configured to disable unnecessary external entity access and limit size/depth to prevent XXE and entity expansion. For multipart, validate every field and file, and do not trust client-declared filenames or MIME types.

Decode or normalize only at a defined point in the pipeline. Avoid having one layer validate an undecoded string while another layer decodes it a second time before use.

### 4.3. Normalization does not mean "stripping dangerous characters"

Normalization converts valid input into a representation suitable for the **data domain**. For example:

- Trim whitespace around display names if product rules allow.
- Normalize product codes or email formatting per clear rules without altering data meaning.
- Handle Unicode using a consistent policy when comparing identifiers requiring uniqueness.
- Perform controlled time zone conversion for timestamps.

Do not apply a generic "sanitize" filter that strips all quotes, `<`, `>`, slashes, or the string `"SELECT"`. Those characters can be valid content; removing them both corrupts data and fails to guarantee safety across all sink types.

**String length** also needs a clear definition: UTF-8 bytes, code points, and user-perceived characters can differ. Application validators, database column limits, and UIs should have a unified policy. Long regexes or patterns with poor backtracking behavior can be exploited to consume CPU (ReDoS); for complex structures, prefer appropriate format parsers/libraries and enforce length limits before running regexes.

### 4.4. Re-validate at new boundaries when needed

Previously validated data can become unsuitable when:

- Schemas change across service versions.
- Data is transformed or combined with another source.
- The application retrieves data from a queue, cache, database, or external API with different assumptions.
- Data is passed into a new usage context such as HTML or shell.

This does not mean running every schema at every step. Each boundary needs an **appropriate contract and defense**; relying solely on "already validated on the frontend" or "already stored in the database" is unfounded.

## 5. Server-side validation and injection types

The following table outlines the role of validation and mandatory controls at the point where data is used:

| Context | Where validation helps | Direct defense against injection |
|---|---|---|
| SQL | Correct ID type, search length limit, sort/filter field allowlist | **Parameterized queries / prepared statements** for values; allowlist for unbindable identifiers. |
| NoSQL | Accept only string/number in specific fields, reject objects and disallowed operators | Construct filters/updates from server-controlled structures, do not pass raw body into queries. |
| OS command | Valid ID/file format, restricted operation choices | Prefer library APIs; when executing binaries, pass separate arguments, do not pass input to shell, block option injection. |
| LDAP / XPath | Valid field format and length, constrained search conditions | Parameterized APIs when supported; otherwise, escape per LDAP/XPath syntax respectively. |
| Template injection | Prevent body from specifying templates or expressions to execute | Fixed templates controlled by the application; user data passed only as variables, never compiled as template code. |
| XSS | Check content structure and length limits | Encoding/escaping **by output context**; use `textContent` when displaying plain text; sanitize with an appropriate library if HTML is allowed. |
| Prompt injection | Define field structure and size for document/chat content | Keep data separated from trusted instructions; restrict tool permissions, validate actions and outputs. |

For example, with SQL, a schema may allow single quotes in a customer name. If the API passes the name as a parameter, the quote is just data:

```ts
const sql = "SELECT id FROM customers WHERE display_name = $1";
const result = await db.query(sql, [validated.displayName]);
```

Conversely, concatenating input directly into a SQL string remains dangerous **even if the input was trimmed or limited to 100 characters**:

```ts
// Unsafe.
const sql = "SELECT id FROM customers WHERE display_name = '" +
  validated.displayName + "'";
```

Validation determines **which data is allowed to proceed**; syntactic safety depends on how **that data is used**.

## 6. Hands-on example: Express + Zod + PostgreSQL

Suppose an API allows a signed-in user to create a support ticket. The client may provide exactly three fields: `subject`, `message`, and `category`. The server determines `createdBy`, `status`, and `tenantId` from server-managed identity and business rules.

### 6.1. Input contract

| Field | Type and constraints | Who decides? |
|---|---|---|
| `subject` | String, trimmed, 1–120 characters | Client proposes, server validates. |
| `message` | String, 1–4,000 characters | Client proposes, server validates. |
| `category` | One of `billing`, `technical`, `general` | Client selects from allowlist. |
| `created_by` | Authenticated user ID | Server. |
| `tenant_id` | Tenant tied to authentication context | Server. |
| `status` | `open` on creation | Server. |

### 6.2. Illustrative code

```ts
import express from "express";
import { z } from "zod";
import { Pool } from "pg";

const app = express();
const pool = new Pool();

// Additional limits may be needed at the reverse proxy/API gateway.
app.use(express.json({ limit: "24kb", strict: true }));

const createTicketSchema = z.object({
  subject: z.string().trim().min(1).max(120),
  message: z.string().min(1).max(4_000),
  category: z.enum(["billing", "technical", "general"]),
}).strict();

type VerifiedIdentity = {
  userId: string;
  tenantId: string;
  permissions: string[];
};

// Actual authentication middleware must run before this route.
// Only populate res.locals.auth after verifying the session/token
// and the user's membership in the tenant.
app.post("/api/tickets", async (req, res, next) => {
  const auth = res.locals.auth as VerifiedIdentity | undefined;
  if (!auth) {
    return res.status(401).json({ error: "Authentication required" });
  }

  if (!auth.permissions.includes("ticket:create")) {
    return res.status(403).json({ error: "Forbidden" });
  }

  if (!req.is("application/json")) {
    return res.status(415).json({ error: "Unsupported content type" });
  }

  const parsed = createTicketSchema.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({
      error: "Invalid request body",
      fields: parsed.error.issues.map(issue => ({
        path: issue.path.join("."),
        code: issue.code,
      })),
    });
  }

  const { subject, message, category } = parsed.data;

  try {
    const result = await pool.query(
      "INSERT INTO tickets " +
        "(tenant_id, created_by, subject, message, category, status) " +
        "VALUES ($1, $2, $3, $4, $5, 'open') " +
        "RETURNING id",
      [auth.tenantId, auth.userId, subject, message, category]
    );

    return res.status(201).json({ id: result.rows[0].id });
  } catch (error) {
    return next(error);
  }
});
```

**Security decisions in the example:**

1. `express.json` parses the JSON body with a size limit. A real application needs middleware to handle malformed JSON errors and size errors to return appropriate HTTP status codes; the parser may run before the route checks `Content-Type`.
2. `req.is("application/json")` rejects content types that do not match the contract after passing through general parsing middleware.
3. `createTicketSchema` allows only the exact three fields. `.strict()` rejects bodies attempting to add `status`, `createdBy`, `tenantId`, or other fields.
4. `safeParse` produces an object of validated values. Only `subject`, `message`, and `category` are taken from that object for subsequent processing.
5. `res.locals.auth` is assumed to be **server-populated authentication context after verifying token/session**. The `ticket:create` permission is also determined by the server, not taken from the body.
6. `created_by`, `tenant_id`, and `status` are determined by the server. The query uses placeholders `$1`–`$5` so user content cannot alter the SQL structure.
7. Returned errors contain only paths and error codes, without echoing raw payloads or stack traces to the client.

This sample focuses on validation and is not a complete application. Production deployment requires proper authentication mechanisms, error handlers, connection pooling, transactions, logging, and tenant policies. For routes that read/update/delete tickets, the server must also verify **per-record** permissions; having permission to create tickets does not imply permission to modify every ticket.

### 6.3. What if the client sends extra fields?

```json
{
  "subject": "Question about service plan",
  "message": "Please assist",
  "category": "billing",
  "status": "resolved",
  "tenantId": "tenant-other",
  "createdBy": "user-other"
}
```

The schema will reject the request because it contains disallowed fields. This defense helps avoid accidentally letting clients decide internal values. However, **if code passes validated input directly into SQL via string concatenation, injection vulnerabilities still exist**; this is why the example requires both schema validation and parameterized queries.

## 7. Common design mistakes

### 7.1. Validating only on the client side

HTML attributes, React/Vue logic, or JavaScript running in the browser can always be bypassed. Client-side validation provides UX value, while the backend must enforce its own critical rules.

### 7.2. Using blocklists as the primary defense

Blocking a list of keywords like `SELECT`, `DROP`, `<script>`, or `../` easily misses contextual variants, encodings, and alternative syntax. Moreover, those strings may be valid text data. Choosing an allowlist schema and safe APIs at the sink is the reliable foundation.

### 7.3. Sanitization that corrupts data

Stripping special characters from titles, addresses, personal names, or comments can cause data loss while still failing to prevent injection. If the goal is HTML display, escape at HTML output time. If the goal is SQL, use parameter binding. If the system allows user-authored HTML, apply a sanitization policy tailored for **HTML**, rather than applying a generic "XSS filter" to all data.

### 7.4. Allowing extra fields and auto-binding to models

An object with valid `email` and `name` but also containing `isAdmin` can pass overly permissive validation. Before updating the database, select only the fields that the endpoint actually permits to be changed. This is crucial with ORMs, auto-mapping APIs, and full-object updates.

### 7.5. Relying on type hints instead of runtime validation

In TypeScript, declaring:

```ts
type CreateUser = { email: string; age: number };
const data = req.body as CreateUser;
```

does not validate data at runtime. `as CreateUser` only tells the compiler to trust an assumption; the HTTP body can still contain `age: "twelve"` or an object. Runtime schemas, parsers, and explicit error handling are required.

### 7.6. Accepting unexpected coercion or multi-layer decoding

An empty string can be coerced to 0, duplicate query keys can be parsed into an array, or percent-encoded data can be decoded across multiple layers. Define a clear canonical contract and validate the values that business logic **actually uses**.

### 7.7. Rejecting unexpected strings while forgetting access control

A `ticketId` with a valid UUID format can still belong to someone else. ID format validation does not replace authorization. In update operations, enforce per-record permissions or use conditional queries based on verified tenant/user identity; avoid merely checking whether the record exists.

### 7.8. Exposing overly detailed validation errors in responses/logs

Returning stack traces, SQL queries, database schema details, or secret fields in errors can leak sensitive information. Error messages should give just enough detail for the client to fix input: field, error type, and published limits. Be mindful of sensitive data like passwords, access tokens, financial details, and personal content in logs.

## 8. Designing tests for server-side validation

Testing must send HTTP requests **directly**, without relying on UI forms. A good test suite covers both valid data and edge cases.

| Test category | Illustrative request | Expected behavior |
|---|---|---|
| Valid | Body matches schema, values within bounds | Succeeds and creates/modifies only allowed fields. |
| Missing field | Omit required `subject` | Returns controlled error, writes no data. |
| Wrong type | `subject: 123`, `category: null` | Rejects the specific field without implicit coercion. |
| Empty string | `subject: "   "` after trim | Rejected if title is required to be non-empty. |
| Boundary values | Length exactly 120 and 121; numbers at min/max | Accepted at threshold; rejected when exceeding threshold. |
| Invalid enum | `category: "superadmin"` | Rejected. |
| Extra fields | Add `tenantId`, `status`, `role` | Does not alter server-managed data. |
| Unexpected structure | Array instead of object; deeply nested object; oversized array | Consistent error, resource limits take effect. |
| Duplicate keys | Two values with same name in form or JSON | Behavior matches parser policy, no discrepancy between layers. |
| Wrong media type | `text/plain` sent to JSON-only API | Rejects media type contract. |
| SQL-syntax-like data | Quotes, semicolons, keywords in title | Treated as data when valid; does not alter SQL statement. |
| HTML-like data | `<b>Hello</b>` in description | Stored per policy; rendering causes no unintended script execution. |
| Permissions | Attempt to set another user's `createdBy`; call unauthorized endpoint | No unauthorized resource modification, appropriate 401/403 response. |
| Load limits | Oversized body or upload | Controlled error, no resource exhaustion. |
| Business invariants | End time before start time; quantity exceeds inventory | Does not create invalid business state. |

**Do not check only the HTTP status code.** If an API returns `400` but already updated a record before validating, the bug still exists. After every invalid-input test case, check the database, emitted events, necessary logs, and other side effects. When transactions are involved, test rollbacks and concurrency for constraints requiring strong consistency.

### Input contract test examples

Assuming the ticket creation endpoint from Section 6, the following cases must be rejected:

```json
{"subject": 123, "message": "Support request", "category": "general"}
```

```json
{"subject": "Support", "message": "Please contact", "category": "general", "status": "resolved"}
```

```json
{"subject": "   ", "message": "Please contact", "category": "general"}
```

Cases containing quotes in the content, if they meet schema conditions, **do not necessarily have to be rejected**. The value is stored via a SQL parameterized query and properly escaped when displayed later.

## 9. Practice exercise: analyzing an API

An e-commerce system receives a request:

```http
POST /api/checkout HTTP/1.1
Content-Type: application/json

{
  "cartItems": [
    { "productId": "p-100", "quantity": 2 }
  ],
  "addressId": "addr-200",
  "discountCode": "SAVE10",
  "totalAmount": 1,
  "paymentStatus": "paid",
  "customerId": "user-other"
}
```

Assume business rules allow the buyer to select cart items, shipping address, and a discount code; all remaining fields must be determined by the server.

**Questions:**

1. Which fields belong in the valid input schema and which fields should be excluded from the contract?
2. What type/constraint validations apply to `cartItems`, `quantity`, and `addressId`?
3. How must the server verify permission to use `addressId`?
4. Where must `totalAmount` and `paymentStatus` be determined?
5. When querying products by `productId`, what injection control must be applied?
6. If `discountCode` contains a single quote, is the right reaction to reject it or use an appropriate SQL API?

**Suggested approach:** accept only `cartItems`, `addressId`, and `discountCode` per schema; verify product existence, quantity, and address ownership; calculate amounts based on server-held prices, promotions, and item status; determine payment status from transaction status verified with the payment service; use parameterized queries. A quote in a discount code should only be rejected when **domain rules** genuinely disallow it, not because it "looks like SQL."

## 10. Checklist before releasing an endpoint

- [ ] Every external input has a clear server-side contract: body, query, path, header, cookie, file, webhook, or message.
- [ ] Resource limits are enforced before/during parsing: bytes, depth, element count, time, and file count.
- [ ] Only necessary formats/media types are accepted; parsers are configured consistently for duplicate keys and nested structures.
- [ ] Schema validates at runtime: allowed fields, types, requiredness, lengths, boundary values, and enums.
- [ ] Normalization follows clear business rules; no repeated decoding or character stripping to "prevent injection."
- [ ] Cross-field relationships and business constraints are checked at the appropriate time.
- [ ] Identity and access permissions are verified from server-side mechanisms, not client-declared fields.
- [ ] Do not copy the entire body into models or queries; use only the necessary validated data.
- [ ] Each SQL/NoSQL, shell, LDAP/XPath, template, HTML, and prompt sink has context-appropriate defenses.
- [ ] Errors are clear, avoiding leaking internal details or logging sensitive data.
- [ ] Tests include direct requests, boundary cases, extra fields, duplicate keys, executable-syntax-like data, and side-effect checks.

## Conclusion

Server-side validation is a **mandatory server-side contract** for data crossing a trust boundary. It defines data types, structure, value ranges, and operation validity while helping prevent business logic flaws and mass assignment. To prevent injection, combine validation with **parameterization, safe APIs, and context-aware output encoding** at every point where data could become a query, command, template, HTML, or instruction to another system.
