# Request Body: Untrusted Data Source in Web Applications

> **Chapter:** Untrusted Data Sources  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Lesson Scope:** Data contained in the HTTP request body, how the server ingests and controls this data, and the boundaries where data can be interpreted as queries, commands, or execution syntax.

## Learning Objectives

After this lesson, learners can:

1. Explain why the request body is untrusted, even when sent from the official UI and over HTTPS.
2. Identify common body formats: JSON, form-urlencoded, multipart, XML, plain text, and binary content.
3. Build a body-handling pipeline covering resource limits, parsing, validation, authentication, authorization, and business processing.
4. Distinguish **schema validation** from **context-aware injection defense** across SQL/NoSQL, shell, templates, HTML, and AI prompts.
5. Design tests sending direct requests to detect flaws caused by trusting client-side data.

## 1. What Is a Request Body and Who Controls It?

In HTTP, the request body contains data sent by the client to the server. When registering an account, placing an order, commenting, uploading a document, or calling an API, a browser typically places the payload in the body of a `POST`, `PUT`, or `PATCH` request. HTTP can also carry a body in other methods, so applications should explicitly define which endpoints process a body.

JSON body example:

```http
POST /api/orders HTTP/1.1
Host: example.test
Content-Type: application/json

{
  "productId": "p-1042",
  "quantity": 2,
  "couponCode": "WELCOME"
}
```

**The entire body content is data controllable by the sender.** Users can alter the body via DevTools, API testing tools, custom scripts, or an HTTP client; they are not forced to go through the website's forms and JavaScript.

Three common misconceptions:

- **"Already validated in the browser"**: attributes like `required`, `min`, `maxlength`, or JavaScript functions only improve UX; requests can bypass them.
- **"Sent over HTTPS"**: HTTPS protects data from being read/modified in transit under an appropriate security model, but does not prove the data supplied by the sender is accurate or authorized.
- **"User is already authenticated"**: knowing who sent the request does not prove they have permission to modify every field or every record in the body.

Unlike certain configuration values controlled by the backend, the body is an external data entry point flowing straight into business logic. A string from the body may be written to a database and days later fed into HTML, a shell, or an AI model prompt; trust boundaries must therefore be examined along the entire data path.

## 2. Common Body Formats

The `Content-Type` header helps the server choose how to interpret the body. Because this header can also be declared by the client, it is **not enough to prove the actual content is valid**.

| Content-Type | Typical content | Characteristics and risks to control |
|---|---|---|
| `application/json` | Object/array containing fields, strings, numbers, booleans, null | Wrong data types, deeply nested objects, duplicate keys, extra fields, NoSQL operators, mass assignment. |
| `application/x-www-form-urlencoded` | `name=Lan&quantity=2` | Values usually start as strings; repeated keys and bracket parsing can produce unintended arrays/objects. |
| `multipart/form-data` | Form fields with file uploads | File size, part count, filenames, self-declared MIME, binary content, and storage paths. |
| `text/plain` | Free text, sample content, logs | Must not be assumed safe as HTML, shell commands, query expressions, or template code. |
| `application/xml` or `text/xml` | XML for integrations/legacy APIs | Parser configuration, external entities (XXE), entity expansion, document depth, and size. |
| `application/graphql` or JSON containing `query` | GraphQL operations and variables | Depth/complexity limits, variable types, resolver-level authorization; never concatenate variables into raw downstream queries. |
| `application/octet-stream` | Binary bytes | Byte limits, identifying the true format and how the content is used. |

An endpoint that only expects JSON should reject unsupported `Content-Type` values instead of trying to guess the format. For every type, the server must handle malformed or missing bodies deterministically; never assume a parsed value is automatically a valid object.

### Same Meaning, Multiple Representations

A user submits `quantity=2` in a form, yet parsers usually yield the string `"2"`. In JSON, `"quantity": 2` produces a number while `"quantity": "2"` produces a string. If the application coerces types loosely, `""`, `null`, `true`, overly long strings, or out-of-range numbers can lead to unintended behavior.

At the same time, duplicate key representations may differ across parsers or system layers:

```http
Content-Type: application/x-www-form-urlencoded

role=user&role=admin
```

One parser may pick the first value, while another picks the last or builds an array. JSON can also contain duplicate keys, with handling depending on the library. Establish a **consistent policy for duplicate keys and multi-value fields**, ideally rejecting ambiguous representations so gateways, frameworks, and application logic do not interpret them differently.

## 3. Path of the Body Across Trust Boundaries

```mermaid
flowchart TD
    C[Client sends raw body] --> L[Limit size, timeout, and content type]
    L --> P[Parse with safe configuration]
    P --> V[Validate schema and business constraints]
    V --> I[Authenticate identity]
    I --> A[Check resource permissions]
    A --> B[Process business logic with selected data]
    B --> S{Where does the data go?}
    S -->|SQL/NoSQL| Q[Parameterized query / fixed query]
    S -->|HTML / template| H[Context-appropriate output encoding]
    S -->|Process| O[Non-shell API, controlled arguments]
    S -->|LLM| M[Instruction boundaries and tool permissions]
```

These steps represent distinct responsibilities, not necessarily a rigid execution order for every endpoint. For example, authentication middleware may run before parsing the body in an API requiring early protection. However, **never use data from the body as proof of identity or authorization simply because the body parsed successfully**.

### 3.1. Resource Limits Before and During Parsing

An attacker does not need injection to cause harm. Oversized bodies, deeply nested JSON, excessive element counts, or unbounded file uploads can exhaust CPU, RAM, disk, and processing time.

Set appropriate limits for each endpoint:

- Limit bytes at the gateway/web server and in the body parser; when compression is supported, account for decompressed size as well.
- Limit field counts, array elements, structural depth, and file/part counts.
- Apply timeouts, appropriate rate limits/quotas, and avoid holding large files entirely in memory.
- Reject malformed payloads with clear errors; avoid leaking internal technical details.

For instance, a contact-info endpoint typically does not need to allow bodies tens of megabytes in size. Conversely, video uploads require streaming and a dedicated limit policy.

### 3.2. Parse According to Format and Interpret Consistently

A parser only converts bytes into program structures; it **creates no trust**. A JSON object that parses cleanly can still hold values harmful to business logic or downstream components.

- For JSON: verify the root value is an object if the endpoint requires an object; set policies for unknown fields, nested objects, duplicate keys, and depth.
- For forms: specify whether arrays/nested fields are supported; control how repeated keys are handled.
- For XML: unless specifically required, disable external entities/DTDs and configure the parser safely to reduce XXE and entity expansion risks.
- For multipart: treat each part's `filename` and `Content-Type` as untrusted information; never concatenate filenames directly into server paths.
- When receiving signed webhooks: verify the signature over **raw bytes per the provider's protocol** before treating the request as coming from the claimed source; re-serializing an object after parsing can produce different bytes. A signature only proves integrity/origin under the verified key, not that fields are safe for SQL or HTML.

### 3.3. Structural and Semantic Validation

Validation should include two layers:

**Structural:** which fields the object contains, data types, lengths/formats, required vs. optional, and whether undeclared fields are accepted.

**Business:** whether order quantity is within stock limits, whether a coupon code is still valid, whether a state transition is legal, and whether the user is permitted to perform this action.

Example schema for a note-creation body:

```json
{
  "title": "To do",
  "content": "Send report",
  "ownerId": "user-other",
  "isPinnedForEveryone": true
}
```

If the API only allows users to create a note with `title` and `content`, the `ownerId` and `isPinnedForEveryone` fields must be rejected or handled per defined policy. The backend must derive the owner from **verified** login credentials, not from a client-declared field.

This prevents **mass assignment**: inadvertently writing internal properties via patterns like `Object.assign(record, req.body)` or passing the raw body straight into an ORM.

### 3.4. Authorization Is an Independent Step

A body containing a valid UUID `orderId` does not mean the sender is permitted to edit that order. The endpoint must verify the resource belongs to an authorized account or role. Hiding an edit button in the client UI does not block a directly sent HTTP request.

Be especially careful with fields like `userId`, `tenantId`, `accountId`, `role`, `price`, `approved`, `status`: some endpoints may legitimately accept them under explicit authorization rules, yet they must never be trusted automatically just because they appear in the schema.

## 4. When Does a Request Body Become an Injection Vulnerability?

Injection occurs when data from the body enters a context where it can be **interpreted as control syntax**, rather than remaining in the role of a value.

### 4.1. SQL Injection: Concatenating Body Values into a Query String

```js
// Unsafe: input from body can alter SQL syntax.
const sql = "SELECT id FROM users WHERE email = '" + req.body.email + "'";
const result = await db.query(sql);
```

Here, assuming `email` is a string provides insufficient protection: a string can still contain special characters with SQL meaning. Use a parameterized query:

```js
const sql = "SELECT id FROM users WHERE email = $1";
const result = await db.query(sql, [validatedBody.email]);
```

The `$1` placeholder (PostgreSQL style) keeps the value in a **data** position. For user-selected column names, table names, or `ORDER BY` directions, many drivers cannot bind identifiers; use an **allowlist** mapping the selection from the body to fixed SQL identifiers or expressions defined by the application.

### 4.2. NoSQL Injection: Letting the Body Dictate Query Structure

Dangerous pattern:

```js
// Unsafe: client controls query filter structure.
const user = await users.findOne(req.body);
```

If the database engine and library allow special operators inside objects, a sender can turn what should be a string value into a query object. Illustrative payload:

```json
{
  "email": { "$ne": null }
}
```

There is no need to try "stripping `$` characters" from every input. Define a strict schema, require `email` to be a string, and **build the query server-side from validated fields**:

```js
const parsed = emailSchema.parse(req.body);
const user = await users.findOne({ email: parsed.email });
```

Specific defenses also depend on the database/driver and API in use. The key point is never passing arbitrary filter or update structures from the body into the database.

### 4.3. OS Command Injection: Turning the Body into Shell Syntax

```js
// Unsafe if invoking a shell with a string concatenated from body.
exec("convert " + req.body.inputFile + " output.png");
```

The filename can contain shell characters or be interpreted as a program option flag. Best practice is using an image-processing library instead of a shell command. When an external program must be invoked, use an API that launches the executable with an argument array and shell disabled; also verify the file lies in an allowed storage area, uses a server-managed filename, and check how the program parses arguments.

**Do not treat "passing an argument array" as the sole defense**: some programs treat argument content beginning with `-` as control flags. Control argument semantics according to the target program.

### 4.4. XSS and Template Injection: Body Reused at Render Time

A body containing a display name or comment may be written safely to a database thanks to parameterized SQL, yet later cause XSS if the UI assigns it to `innerHTML`.

```js
// Dangerous if comment.body is untrusted data.
commentElement.innerHTML = comment.body;

// Safe when only plain text display is needed:
commentElement.textContent = comment.body;
```

If the application permits a restricted subset of HTML, sanitize with an appropriate library and combine protections for the exact output context. Template engines must also use application-controlled templates and pass user data as variables; never compile strings from the body into template code.

**Validation when receiving the body does not replace output encoding when displaying.** A description with `<` and `>` can be valid data; when rendered into HTML, attributes, URLs, or JavaScript contexts, different handling is required.

### 4.5. LDAP, XPath, and Prompt Injection

For LDAP/XPath, the body can become dangerous if concatenated directly into filter/query expressions. Prefer APIs supporting parameterization where available; otherwise, escape **according to the exact target syntax** and restrict searchable fields.

For APIs integrating AI models, a body containing documents or user messages is **low-trust content**. If the application grants that content authority to alter system instructions, dictate tool calls, or access sensitive data, prompt injection can occur. Distinguish instruction roles from reference data, restrict tool permissions, enforce sensitive action checks in the backend, and never trust body content merely because it appears inside a prompt.

## 5. Safer JSON Body Endpoint Example

Suppose an application has a note-creation feature. The client is allowed to send `title` and `content`; `owner_id` must be determined by the backend from a valid session. Example using Express, Zod, and PostgreSQL:

```ts
import express from "express";
import { z } from "zod";
import { Pool } from "pg";

const app = express();
const db = new Pool();

// For small JSON APIs, limit size to prevent oversized bodies.
app.use(express.json({ limit: "32kb", strict: true }));

const createNoteBody = z.object({
  title: z.string().trim().min(1).max(120),
  content: z.string().max(5_000),
}).strict(); // Reject fields outside schema.

app.post("/api/notes", async (req, res, next) => {
  // Real auth middleware must verify the session/token first
  // and only set res.locals.auth after successful authentication.
  const auth = res.locals.auth as { userId: string } | undefined;
  if (!auth) return res.status(401).json({ error: "Unauthenticated" });

  if (!req.is("application/json")) {
    return res.status(415).json({ error: "Unsupported content type" });
  }

  const parsed = createNoteBody.safeParse(req.body);
  if (!parsed.success) {
    return res.status(400).json({ error: "Invalid request body" });
  }

  try {
    const { title, content } = parsed.data;
    const result = await db.query(
      "INSERT INTO notes (owner_id, title, content) " +
        "VALUES ($1, $2, $3) RETURNING id",
      [auth.userId, title, content]
    );
    return res.status(201).json({ id: result.rows[0].id });
  } catch (error) {
    return next(error);
  }
});
```

In this example:

- `express.json` parses JSON with a byte limit; malformed JSON is passed to Express's error-handling mechanism. Configure a proper global error handler in production deployments.
- Checking `Content-Type` ensures the endpoint only accepts the intended format.
- `safeParse` validates fields and types; `.strict()` prevents clients from injecting unintended `ownerId`, `role`, or `isPublic`.
- `auth.userId` comes from backend-verified authentication middleware; never from the body. APIs reading/updating/deleting notes must also enforce record-level authorization.
- SQL uses parameters; note content is stored as data. When displayed back in the UI, context-appropriate escaping is still required.

This example illustrates body control flow; running a complete application requires implementing authentication middleware, database schemas, connection setup, error handling, and appropriate access controls. If updating inventory, balances, or multi-step workflows, consistency must also be protected using transactions and concurrency controls as required.

### Counter-Example: Client Setting Price and Role

The following body can be sent to the API regardless of whether the UI displays those fields:

```json
{
  "productId": "p-1042",
  "quantity": 2,
  "unitPrice": 1,
  "accountId": "other-account",
  "role": "admin"
}
```

If this is a regular order-placement endpoint, the backend should only accept the fields genuinely needed: product ID, quantity, and coupon code if applicable. Prices must be looked up from server-managed data; account from a valid session; and every operation on products, orders, and coupons must check permissions and business rules. Having `1` in `unitPrice` is a **business logic manipulation risk**; it only becomes injection when part of the data enters query/command syntax unsafely. Distinguishing the two flaw classes helps choose the right fix.

## 6. Multipart, File Uploads, and Binary Bodies

Uploads are also request bodies. A `multipart/form-data` request can contain multiple parts, each carrying a field name, value, or file content. The server must not blindly trust client-attached attributes:

- `filename` may contain path separators or inappropriate names; generate a storage name server-side and keep files inside an authorized area.
- `Content-Type: image/png` is merely a client claim. If the application requires a real image, verify format/validity with appropriate tools; depending on risk level, re-encode the image.
- Limit file counts, part counts, per-file size, and total request size; check storage quotas and avoid uploading directly into executable directories.
- Text fields in the same multipart request must still pass schema and authorization checks just like JSON/forms.
- When serving files or metadata back to the browser, set appropriate headers and display policies; untrusted filenames or content must never automatically become HTML or JavaScript.

For XML documents sent in the body, beyond schema validation, configure the parser to prevent XXE and uncontrolled entity expansion. For text content meant as scripts/templates, decide explicitly whether execution is allowed; by default, store and handle it as data.

## 7. Testing Request Bodies by Bypassing the UI

Testing solely by typing into forms is insufficient. Send requests directly to test endpoints with an authorized HTTP client and observe both responses and stored data.

| Case | Test example | Expectation |
|---|---|---|
| Missing or wrong body type | Send no body; send array to an endpoint expecting an object | Return controlled error, no unintended business execution. |
| Wrong type | `quantity: "2"`, `quantity: null`, negative or huge numbers | Rejected or converted by defined rules; no ambiguous coercion. |
| Extra fields | Add `role`, `ownerId`, `approved`, `unitPrice` | Rejected or handled per designed schema; protected properties unchanged. |
| Authorization conflict | Send another account's `accountId` | Server uses authenticated identity and checks resource permissions; no cross-account access. |
| Query syntax in string | Send quotes, brackets, SQL keywords as text data | Does not alter query structure; stores/searches value properly. |
| Deeply nested object or NoSQL operator | `{"email":{"$ne":null}}` in a field requiring a string | Rejected by validation; never passes arbitrary objects into filters. |
| Duplicate keys | Form with same field name twice; JSON with repeated keys | Parser behavior is deterministic and consistent; ambiguous payloads rejected if policy requires. |
| Large size | Oversized body, array with too many items, multi-part upload | Request terminates cleanly; no resource exhaustion. |
| Wrong Content-Type | Declare JSON but send a different body format | Does not guess or cross-parse; returns appropriate error. |
| Data destined for UI | Comment containing `<`, `>`, or HTML patterns | UI renders as text or controlled HTML; no unintended executable DOM. |
| Spoofed file upload | MIME claims image but content is not an image | Server rejects or handles by real format policy, not claimed MIME. |
| Webhook integration | Modified body while keeping signature intact | Invalid signature rejected before applying business logic. |

Also verify side effects: was a record created/modified before returning an error, did logs accidentally record tokens or sensitive data, and were another user's resources affected? If the endpoint uses transactions, confirm mid-flight errors leave no inconsistent state.

## 8. Scenario Exercise

An API receives the body:

```http
PATCH /api/profile HTTP/1.1
Content-Type: application/json

{
  "displayName": "Mai",
  "bio": "Security enthusiast",
  "userId": "user-999",
  "isVerified": true
}
```

Per requirements, users may only edit **their own** display name and bio.

**Answer for yourself:**

1. Which fields are allowed in the schema, and which must be rejected?
2. Where does the backend obtain the actual user ID?
3. If `bio` contains HTML angle brackets, should every `<` be rejected when receiving the body?
4. If the profile is stored in SQL, what defense must be used in the `UPDATE` statement?
5. When displaying `bio` on the profile page, which mechanism should be used?

**Suggested answer:** accept only `displayName` and `bio` with reasonable limits; derive user ID from the verified session/token; allow valid text characters if the product needs them while handling them safely on output; use parameterized queries; render text with appropriate escaping or sanitize when limited HTML is permitted. APIs modifying protected fields like `isVerified` must have separate workflows and authorization.

## 9. Checklist When Reviewing Endpoints Accepting Bodies

- [ ] Endpoint accepts only supported `Content-Type` values.
- [ ] Appropriate limits exist for size, structure, item/part counts, and timeouts.
- [ ] Parser handles duplicate keys, unknown fields, arrays, null, and syntax errors consistently.
- [ ] Schema explicitly describes client-editable fields, types, and constraints; never passes the raw body into models/queries.
- [ ] Identity is verified and permissions checked per resource, not via self-declared data in the body.
- [ ] Prices, roles, states, and business invariants are server-determined where appropriate.
- [ ] Every SQL/NoSQL, shell, template, HTML, XPath/LDAP, and AI prompt sink has context-aware protection.
- [ ] Files and XML are parsed, stored, and served using mechanisms safe for the content type.
- [ ] Test cases exist for direct requests, wrong types, extra fields, large bodies, and data containing syntax characters.
- [ ] Error reporting, side effects, and logs have been checked so they neither leak information nor alter data unauthorizedly.

## Key Takeaways

**The request body is an untrusted data source, even after successful parsing.** Accept only the proper format, limit resources, validate schema, authenticate and authorize on the server, and protect every point where data enters SQL/NoSQL, shell, templates, HTML, or prompts. The distinction between "structurally valid value" and "safe value when used in a specific context" is the foundation of injection prevention.
