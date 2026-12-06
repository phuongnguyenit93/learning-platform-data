# Input Validation and Mitigating Injection Risks Across Processing Layers

A request may contain syntactically valid JSON, valid data types, and a valid authentication token, yet still introduce a vulnerability if the backend passes a caller-supplied string into SQL, a shell, a browser, or another interpreter as **control syntax**. This is the essence of many **injection** vulnerabilities: untrusted data is interpreted as commands or structure that the caller has no right to decide.

This lesson belongs to the chapter **Protecting APIs Against Untrusted Input and Traffic** of the **INTEGRATION_API_FUNDAMENTALS** module. Viewing an API as a communication contract between systems, the lesson combines validation, HTTP, access control, data handling, and sink protection while weighing security, reliability, performance, and integration compatibility.

After completing this lesson, you will be able to: identify trust boundaries and data consumption points (*sinks*); distinguish schema validation from injection prevention; apply context-specific safeguards for SQL, NoSQL, shell, files, HTML, URLs, headers, and logs; design error responses; and test end-to-end.

## 1. Injection Is Not Simply About "Dangerous Characters"

Consider an API that searches orders by customer name:

```http
GET /v1/orders?customerName=An HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

If the backend concatenates `customerName` into a SQL string and executes the whole string, characters meaningful to SQL can alter the query. However, if the backend **binds the value as a parameter**, that exact same name remains pure data. It is not quotation marks, spaces, or parentheses themselves that cause vulnerabilities; vulnerabilities occur when an application **places data into a command-syntax position**.

Defensive thinking rests on three concepts:

| Concept | Meaning | Examples |
|---|---|---|
| **Source** | Where untrusted data enters | Body, query, path, header, webhook, file upload |
| **Transformation** | How data is parsed, normalized, transformed, stored, or forwarded | JSON parsing, URL decoding, model mapping, reading back from DB |
| **Sink** | Where data can be interpreted as commands or structure | SQL engine, shell, template, browser DOM, URL fetch, file API |

```mermaid
flowchart TD
  A["Untrusted input source"] --> B["Byte limits, parser"]
  B --> C["Validate schema and business rules"]
  C --> D["Authentication / authorization"]
  D --> E["Business service"]
  E --> F{"Sink"}
  F --> G["SQL / NoSQL: parameters, safe APIs"]
  F --> H["Shell / filesystem: avoid shell, path policy"]
  F --> I["HTML / CSV / logs: output encoding"]
  F --> J["HTTP client: URL, DNS/IP, egress policy"]
```

Data read back from a database is **not inherently trustworthy**. A string stored by a user yesterday can become risky data today when rendered onto a web page, exported to CSV, or fed into another query. Therefore, protection is required **at every sink**, even sinks reached long after the initial request.

## 2. Validation and Injection Prevention Solve Two Different Problems

There are three independent questions:

1. **Data contract:** Does the JSON match the published types, fields, bounds, and rules?
2. **Permissions and business logic:** Is the caller authorized to perform this operation on the current resource?
3. **Data usage:** Can the data be interpreted by a sink as control syntax?

For instance, `displayName` might be a string of up to 200 characters containing Vietnamese diacritics, apostrophes, and spaces. A proper schema should not ban all apostrophes just because the current SQL code concatenates strings unsafely. The right fix is to **parameterize SQL** without breaking legitimate user names.

| Defense | Checks | Cannot Guarantee on Its Own |
|---|---|---|
| JSON/HTTP parser | Whether the body is syntactically valid | Does not protect downstream SQL queries |
| JSON Schema | Types, `required`, `enum`, `minLength`, `maxItems` | Does not decide access permissions |
| Authorization | Object, tenant, field, and operation rights | Does not automatically stop shell injection |
| SQL parameter binding | Values are not parsed as SQL syntax | Does not check resource ownership |
| Output encoding | Text does not become HTML markup in its target context | Does not enforce business logic |
| WAF | Detects/blocks certain traffic patterns | Does not replace sink-level code and policies |

**There is no single "escape everything for every purpose" function.** Representing data safely in an HTML text node differs from HTML attributes, JavaScript, URLs, SQL, command-line arguments, or CSV.

## 3. Input Checking at the HTTP Boundary

An applicable workflow:

1. Enforce limits on request size, header count, timeouts, JSON depth, and element counts.
2. Check `Content-Type` and select the right parser, avoiding inconsistent handling of the same body across layers.
3. Validate types and constraints against the schema for **each operation**.
4. Authenticate the caller and check tenant/resource permissions.
5. Map only writable fields into internal data structures.
6. Use safe APIs tailored to the **specific sink**.
7. Filter responses against the published field set without leaking secrets.
8. Record controlled audit/metrics without storing raw credentials or sensitive data.

The order of authentication and validation may differ between gateways and applications. To avoid wasting resources and leaking information, authentication should typically happen early; body/parser limits must take effect right at the ingress boundary.

### 3.1. JSON Schema Example

For creating a product:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["sku", "displayName", "quantity", "category"],
  "properties": {
    "sku": {
      "type": "string",
      "minLength": 3,
      "maxLength": 40,
      "pattern": "^[A-Za-z0-9_-]+$"
    },
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 200
    },
    "quantity": {
      "type": "integer",
      "minimum": 0,
      "maximum": 100000
    },
    "category": {
      "type": "string",
      "enum": ["apparel", "electronics", "home"]
    }
  },
  "additionalProperties": false
}
```

This is an **example schema**: `sku` is a technical code so it uses an ASCII pattern; `displayName` is free text allowing Vietnamese and business-valid characters; `quantity` must be an integer, not a string. `additionalProperties: false` catches unpublished fields, reducing the risk of unintended field binding.

A valid request:

```json
{
  "sku": "SKU-001",
  "displayName": "Áo khoác mùa đông",
  "quantity": 12,
  "category": "apparel"
}
```

A type-mismatch request:

```json
{
  "sku": "SKU-001",
  "displayName": "Áo khoác mùa đông",
  "quantity": "12",
  "category": "apparel"
}
```

Under this schema, `"12"` is a string, not an integer. If a library automatically coerces types before validation, you must know and control that behavior rather than letting backend layers misinterpret data types.

**Note:** The schema above cannot stop the backend from unsafely concatenating `displayName` into SQL, does not decide permission to create products, and does not make the data safe for HTML rendering. Those are three separate responsibilities at different boundaries.

### 3.2. Size, Depth, and Cost Also Matter

A small payload can still trigger thousands of queries if each item initiates multiple operations. Limits should therefore cover:

- Wire bytes and post-decompression bytes.
- `maxItems`, `maxProperties`, `maxLength`, nesting depth, and parser token counts.
- Filter condition counts, expression depth, pagination limits, and query timeouts.
- Fan-out, write operation counts, job counts, concurrency, and rate limits.

Injection prevention does not replace controls against **unrestricted resource consumption**. A properly typed input with no malicious syntax can still exceed the processing budget.

## 4. Normalizing Data and Avoiding Layer Discrepancies

A single value can appear in multiple forms: URL encoding, JSON escapes, Unicode composed/decomposed forms, or framework-specific representations. If the gateway inspects one representation while a downstream layer decodes it differently, earlier checks may no longer reflect the data actually used.

Design principles:

- Use standard parsers for each protocol; never arbitrarily split or decode raw requests manually.
- Define when decoding, normalization, trimming, and validation occur; avoid redundant repeated decoding chains.
- If IDs require canonical form, use a single consistent rule across the entire system.
- Distinguish UTF-8 byte length from Unicode character length; one character can span multiple bytes.
- Account for missing values, `null`, `""`, negative numbers, huge numbers, arrays instead of strings, and objects instead of strings.
- Do not silently alter meaningful data (names, addresses, identifiers) into a different form unless published in the contract.

**Do not escape input once and store it in the database hoping it will be safe everywhere.** Data may be consumed in multiple contexts; escaping/sanitization must be designed at the point of consumption for the actual target context.

## 5. SQL Injection: Use Parameter Binding

### 5.1. Unsafe Approach

```javascript
// UNSAFE: client data becomes part of the SQL string.
const sql =
  "SELECT id, status FROM orders WHERE customer_name = '" +
  request.query.customerName +
  "'";
const rows = await db.query(sql);
```

A name with an apostrophe can trigger a syntax error; a string resembling a SQL expression can alter the query's meaning. Blocking specific characters or adding `maxLength` does not fix the root cause.

### 5.2. Better Approach: Bind Values

```javascript
// Illustrative PostgreSQL driver example with parameter binding.
const sql = [
  "SELECT id, status FROM orders",
  "WHERE tenant_id = $1 AND customer_name = $2",
  "ORDER BY created_at DESC, id DESC",
  "LIMIT $3"
].join(" ");

const rows = await db.query(sql, [
  principal.tenantId,
  validated.customerName,
  validated.limit
]);
```

Parameters are passed separately from SQL syntax. The contents of `customerName` are never interpreted as a new SQL statement. `tenantId` comes from the trusted identity and must be paired with resource-level authorization, not validation alone.

**Prepared statements / parameterized queries are the primary defense for SQL values.** Never manually concatenate quotes, strip characters, or use an "anti-SQL-injection" regex as a substitute for binding.

### 5.3. Column Names, Table Names, and Sort Directions Are Not Value Parameters

Drivers generally do not support placeholders for identifiers or `ASC`/`DESC` keywords. When clients choose a sort field, the backend needs an **allowlist**:

```javascript
const ORDER = {
  newest: "created_at DESC, id DESC",
  oldest: "created_at ASC, id ASC",
  name: "display_name ASC, id ASC"
};

const orderBy = ORDER[validated.sort];
if (!Object.prototype.hasOwnProperty.call(ORDER, validated.sort)) {
  throw badRequest("UNSUPPORTED_SORT");
}

const sql = "SELECT id, display_name FROM products " +
  "WHERE tenant_id = $1 ORDER BY " + orderBy +
  " LIMIT $2";

const rows = await db.query(sql, [
  principal.tenantId,
  validated.limit
]);
```

The `orderBy` string is drawn strictly from server-controlled constants, **never by concatenating raw column names from the client**. In production implementations, use a map structure guaranteed free of prototype keys, or a dedicated `Map`; the own-property check above illustrates that principle.

Also distinguish:

- **SQL injection:** use parameter binding.
- **LIKE wildcards:** `%` and `_` can broaden search results even when bound; escape wildcards if literal search is required.
- **Expensive queries:** limit predicates, offsets, timeouts, indexes, and quotas.
- **Unauthorized access:** enforce tenant, object, and field permissions.

Solving one does not automatically solve the other three.

## 6. ORMs, NoSQL, and Dynamic Filters

Using an ORM typically helps generate parameterized queries, yet risk remains if raw-query APIs are invoked with client-concatenated strings or clients control arbitrary query structures.

### 6.1. NoSQL Operator Injection and Type Confusion

A login API expects `username` to be a string:

```json
{
  "username": "partner_01",
  "password": "<example-secret>"
}
```

Passing type-unchecked input directly into a filter structure is unsafe:

```javascript
// UNSAFE: username could be an object instead of a string.
const user = await users.findOne({
  username: request.body.username
});
```

A library may interpret an object as a query expression or operator rather than a scalar value. Strictly validate types and build filters from server-controlled structures:

```javascript
const username = validateUsernameString(request.body.username);
const user = await users.findOne({
  username: { $eq: username }
});
```

The validation function must reject objects, arrays, and unexpected nulls, and bound string length. For advanced queries/filters, define an **allowed filter language** (fields, operators, depth, clause count), then translate it into DB structures via safe APIs; never pass the caller's raw JSON filter straight to the driver.

### 6.2. Injection in Other Processing Languages

Other interpreters include LDAP, XPath/XQuery, Lucene query strings, Elasticsearch DSL, custom GraphQL filters, regular expressions, JSONPath, or rule engines. Each has its own syntax and requires:

- Builder/AST APIs that keep data separate from operators, or context-specific escaping when no better API exists.
- Field/operator allowlists.
- Limits on depth, condition counts, CPU resources, and timeouts.
- Record- and field-level authorization before returning results.
- Never letting clients send "free-form queries" when an endpoint only needs a simple value.

For client-supplied regular expressions, beyond syntax validation, assess complexity and CPU exhaustion risks; choose an engine and bounds that prevent *catastrophic backtracking*.

## 7. Command Injection: Avoid the Shell

When an API processes documents or images, the backend may invoke an external program. A dangerous flaw is concatenating client-provided filenames or arguments into a command string parsed by a shell:

```javascript
// UNSAFE: fileName is concatenated into a shell command string.
await exec("convert-tool /uploads/" + fileName + " /processed/out.png");
```

The preferred approach is **not to invoke a shell**; use dedicated libraries when available. When an external process is required:

- Invoke the program with an **argument vector**, not a single shell command string.
- Use a fixed executable; never let callers choose arbitrary binaries or flags.
- Resolve input files by server-managed ID/storage key after verifying authorization.
- Enforce timeouts, output bounds, process counts, and filesystem/process permissions.
- Prevent **option injection** if a filename could be interpreted as a flag by the target program; use the `--` separator where supported or fixed paths.

```javascript
// Pseudocode: spawnProcess takes a separate argv and disables the shell.
const inputPath = await resolveApprovedUpload(uploadId);
const outputPath = await allocateServerOutputPath();

await spawnProcess(
  "/usr/bin/convert-tool",
  ["--input", inputPath, "--output", outputPath],
  { shell: false, timeoutMs: 10000 }
);
```

This is pseudocode, not a built-in Node.js API named `spawnProcess`. Passing a separate `argv` reduces shell injection risk but **does not guarantee the invoked program is bug-free**; restrict privileges and validate file data.

## 8. Path Traversal and File Uploads

A file-download endpoint might accept `fileName`. If the server appends this name directly to a local path, client data can control which part of the filesystem is accessed.

Unsafe:

```javascript
const filePath = "/srv/documents/" + request.query.fileName;
const bytes = await readFile(filePath);
```

A better approach: the client sends an **opaque ID** such as `doc_81B`; the backend looks up metadata, verifies tenant/resource permissions, and retrieves the server-assigned storage key. If accepting paths is unavoidable:

1. Fix the allowed root and canonicalize according to the real filesystem.
2. Ensure the resolved target path resides **inside** the root rather than using naive string-prefix checks.
3. Account for symlinks and changes between check and open (TOCTOU); use directory-handle-relative open APIs and protective flags when the platform supports them.
4. Restrict extensions/MIME types, sizes, file counts, and read/write permissions appropriately.
5. Never trust multipart filenames; generate separate storage names.

**Blocking a specific substring in filenames is insufficient against traversal.** Systems also involve path normalization, platform-specific characters, symlinks, and differing decoders. A valid path likewise does not prove uploaded file content is safe.

## 9. HTML, Templates, and XSS in API Consumers

An API may return syntactically valid JSON, yet a frontend using it improperly can still suffer **cross-site scripting (XSS)**. A user-entered `displayName` stored in the DB and later assigned to `innerHTML` on the frontend will be parsed by the browser as markup.

Unsafe:

```javascript
userCard.innerHTML = apiResponse.displayName;
```

Safer when plain text is intended:

```javascript
userCard.textContent = apiResponse.displayName;
```

When rendering user-generated HTML is genuinely required, use a maintained sanitizer with an appropriate **allowed tag/attribute/protocol policy**. Output encoding is context-dependent: HTML text, HTML attributes, URLs, CSS, and JavaScript strings do not share one escaping method.

Key points to remember:

- A proper `Content-Type: application/json` does not prevent XSS if the client renders it unsafely.
- Data from a DB or partner API can still be externally authored.
- Never use raw HTML APIs when only displaying text.
- Content Security Policy (CSP) adds a defense layer but does not replace safe DOM handling.
- **Server-side template injection** happens when client data is injected into **template source** and the template engine evaluates expressions. Keep templates server-managed, pass data only into placeholders, and restrict dynamic capabilities.

## 10. SSRF: URLs Are Data, Yet Connection Targets Hold Broad Privilege

Suppose an API imports images from a URL:

```json
{
  "imageUrl": "https://assets.example.test/images/product-01.png"
}
```

If the server fetches any URL sent by the client, the caller can make the server connect to internal services or destinations the caller cannot reach directly: **Server-Side Request Forgery (SSRF)**. This is a data-usage risk at the HTTP client sink, even when the URL string is completely syntactically valid.

Key safeguards:

- Prefer an **asset ID** from a controlled repository or an explicit host/domain allowlist over arbitrary URLs.
- Permit only business-required schemes and ports, typically HTTPS to specific sources.
- Resolve DNS and inspect actual IP addresses; block private, loopback, link-local, multicast, metadata-service, and internal network destinations per policy.
- Re-check after redirects and when DNS/connection targets change to prevent DNS rebinding/TOCTOU.
- Enforce egress firewalls/network policies; do not rely solely on URL regexes.
- Bound timeouts, redirect counts, downloaded bytes, and content types.
- Never automatically forward `Authorization` headers or service secrets to caller-chosen hosts.

`format: "uri"` in JSON Schema describes URI syntax when supported by a validator, **not whether the destination is safe**. Similarly, checking hostnames solely by string suffix can fail if full domain syntax and connection context are not handled properly.

## 11. HTTP Header Injection, Logs, and CSV Exports

### 11.1. Header Injection / Response Splitting

Suppose a client sends a download filename and the backend builds:

```http
Content-Disposition: attachment; filename="report.csv"
```

Concatenating raw input into a header string allows CR/LF control characters or quotes to cause misinterpretation of headers. Instead:

- Use the framework's header APIs rather than writing HTTP bytes manually.
- Reject invalid control characters and limit length.
- Use a standards-compliant library to format `Content-Disposition`, including Unicode filenames.
- Never trust `X-Forwarded-For`, `X-Forwarded-Proto`, or client-identity headers unless passing through a trusted proxy.

A value valid inside JSON must still be **serialized cleanly per header syntax** when placed into headers.

### 11.2. Log Injection and Sensitive Data Exposure

Concatenating unchecked input into raw log lines is unsafe:

```javascript
logger.info("Login failed for user: " + request.body.username);
```

Newline/control characters can make log events ambiguous; sensitive values may also be persisted long-term. A better approach:

```javascript
logger.info("login_failed", {
  requestId: trustedRequestId,
  outcome: "invalid_credentials",
  principalId: verifiedPrincipalId ?? null
});
```

Structured logging needs a tested serializer and encoding, length limits, masking of secrets **before writing**, access controls, and retention limits. Never log passwords, tokens, Authorization headers, or entire request bodies merely for debugging.

### 11.3. CSV / Spreadsheet Formula Injection

A CSV export API often pulls user data from a DB. Spreadsheet applications may interpret cell values beginning with certain characters as **formulas**, even though they are stored as plain text in the DB.

You must handle both CSV syntax (commas, quotes, newlines) and **how spreadsheet software interprets cell contents**, especially for externally supplied columns. Quoting CSV fields alone does not necessarily disable formula evaluation. Choose export libraries/methods appropriate for user applications and test in target software; where possible, use formats with explicit text cell types.

The same value may be harmless when stored in SQL yet pose a risk when exported to HTML, CSV, or logs. Sink protection is decisive.

## 12. XML and Resource-Accessing Parsers

If an API or integration service supports XML, consider **XML External Entity (XXE)** attacks and resource consumption when parsers process DTDs or entity expansion.

For data-reading flows:

- Disable DTD/external entity resolution and unnecessary file/network retrieval features.
- Use updated parser libraries and configure byte, depth, and entity limits.
- If XSLT/XPath is supported, restrict expressions, resource access, and complexity.
- Never assume XML valid against an XSD implies the parser is safely configured.

For YAML or deserialization formats capable of instantiating arbitrary objects, choose a **safe loader** and prevent external data from triggering unintended internal classes or functions.

## 13. Designing Non-Leaking HTTP Error Responses

When input is rejected, the client needs to know how to fix it without learning SQL statements, stack traces, internal addresses, or secret values.

| Situation | Usually Appropriate HTTP Code | Notes |
|---|---|---|
| Malformed JSON syntax | `400 Bad Request` | Body could not be parsed |
| Valid JSON syntax failing schema | `400` or `422 Unprocessable Content` | Defined per API contract |
| Unsupported Content-Type | `415 Unsupported Media Type` | Select parser by media type |
| Body too large | `413 Content Too Large` | Reject before consuming excessive resources |
| Missing/invalid authentication | `401 Unauthorized` with appropriate challenge | Do not reveal which accounts exist |
| Lack of authorization | `403 Forbidden` or `404` per visibility policy | Do not expose concealed resources |
| Too many requests | `429 Too Many Requests` | May include `Retry-After` |
| Unexpected internal error | `500 Internal Server Error` | Do not return raw exceptions/stack traces |

Example product creation request with an out-of-range `quantity`:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid data",
  "status": 422,
  "detail": "One or more fields failed validation constraints.",
  "errors": [
    {
      "pointer": "/quantity",
      "code": "OUT_OF_RANGE",
      "message": "Quantity must be between 0 and 100000."
    }
  ],
  "requestId": "req_82A"
}
```

The base structure follows **Problem Details (RFC 9457)**; `errors` and `requestId` are API-defined extensions. Never echo secrets or entire raw inputs in errors. If the caller lacks permission to know a field exists, messages should remain neutral.

**Do not shift an unsafe SQL-handling bug onto users by asking them to avoid valid characters.** Fix the code at the sink; validation should reject only values that genuinely violate the business contract.

## 14. Layered Defense Architecture Pattern

An API can divide responsibilities across layers:

| Layer | Specific Measures |
|---|---|
| Gateway | HTTPS, byte/header quotas, rate limits, timeouts, source controls |
| Parser | Explicit Content-Type, safe JSON/XML decoders, depth and resource limits |
| Schema | Types, enums, bounds, field structure, rejecting unknown properties where appropriate |
| Identity & policy | Tenant, object, field, and action permissions; deny by default |
| Business service | Business validation, state rules, transactions, idempotency |
| DB adapter | Parameter binding, sort/identifier allowlists, least-privilege DB role |
| File/process adapter | Opaque IDs, path policies, shell-less argv, sandboxes/quotas |
| HTTP client adapter | URL allowlists, DNS/IP checks, redirect policies, egress restrictions |
| Presentation/export | Text binding, output encoding, sanitizers/CSV policies |
| Monitoring | Structured logging, masking, audits, metrics, and alerts |

A WAF helps catch common patterns but can miss encoding variants or falsely block legitimate content. **Never treat a WAF as justification for concatenating client data into SQL or shell commands.**

Reducing privileges of services, DB accounts, and processes limits blast radius if one barrier fails. Record/tenant checks prevent leaks even when queries are parameterized. Timeouts, quotas, and egress policies curb amplification from a small request into massive work.

## 15. Example Search API with Safe Filtering and Sorting

Pseudocode for `GET /v1/products`:

```javascript
const ORDER_BY = {
  newest: "created_at DESC, id DESC",
  name: "display_name ASC, id ASC"
};

async function listProducts(request, principal) {
  // Validate query string/int/enum types and bound limit/offset.
  const query = validateProductListQuery(request.query);

  if (!Object.prototype.hasOwnProperty.call(ORDER_BY, query.sort)) {
    throw badRequest("UNSUPPORTED_SORT");
  }

  const sql =
    "SELECT id, sku, display_name, category FROM products " +
    "WHERE tenant_id = $1 AND category = $2 " +
    "ORDER BY " + ORDER_BY[query.sort] + " LIMIT $3";

  const rows = await db.query(sql, [
    principal.tenantId,
    query.category,
    query.limit
  ]);

  return {
    items: rows.map((row) => ({
      id: row.id,
      sku: row.sku,
      displayName: row.display_name,
      category: row.category
    }))
  };
}
```

Required assumptions:

- `principal.tenantId` comes from the trusted authentication layer, not arbitrary query params.
- `query.category` and `query.limit` are bound as values.
- `ORDER_BY` holds only server-authored SQL fragments, and `query.sort` has already been validated.
- The query must also enforce record-level authorization if the permission model requires it.
- The response uses an allowlisted DTO rather than serializing full entities.
- The frontend must still render `displayName` safely as text.

**SQL injection is prevented by parameter binding and identifier allowlists**, not merely by blocking "strange strings" in a validator.

## 16. Edge-Case Test Suite

| Test Group | Scenario | Expectation |
|---|---|---|
| JSON | Malformed syntax, empty body, unknown fields | Contract error returned, no side effects created |
| Type confusion | Object instead of string, string instead of integer | No unsafe type coercion |
| Unicode | Accented strings, combining characters, control characters | Handled per contract and encoding rules |
| Byte/depth | Large body, long arrays, deeply nested objects | Quotas enforced before expensive work |
| SQL value | Name with quotes or SQL-like characters | Treated as data, query structure unchanged |
| SQL identifier | Unpublished sort field | Rejected, no raw SQL concatenation |
| LIKE | Search pattern containing wildcards | Results adhere to literal/wildcard policy |
| NoSQL | `username` field sent as an object | Does not become a query operator |
| Filter DSL | Unknown operator, excessive depth | Blocked by allowlist and resource budget |
| Shell | Filename with shell/option characters | No shell invoked; separate argv |
| File | Path attempting to escape storage root, unusual symlinks | No out-of-scope access |
| HTML | Content containing markup | Rendered as text, no code execution |
| Template | Text resembling template expressions | Not evaluated as template source |
| URL/SSRF | Off-allowlist host, redirect into internal network | No unauthorized connections made |
| Header | CR/LF in download filename | Unable to inject extra headers |
| XML | External DTD/entities | Parser does not read unintended files/network targets |
| Log | Input with newlines and tokens | Stable structured logs, no secrets leaked |
| CSV | Cell value interpretable as formula | Export follows anti-formula-injection policy |
| Tenant | Syntactically valid query targeting another tenant | No unauthorized data access |
| Stored input | Old stored data reused in HTML/CSV/query | Remains safe at the new sink |

### Testing an End-to-End Flow

Given a product with a valid name containing quotes and special characters:

1. Client sends schema-valid JSON.
2. Service checks tenant and permission to create products.
3. Backend stores the literal string via parameterized query.
4. GET returns authorized data matching the schema.
5. Dashboard displays the name via text binding instead of raw HTML.
6. CSV export handles the data safely for spreadsheet contexts.
7. Logs contain only event codes, request IDs, and necessary metadata.

This test verifies a single value **across multiple sinks** rather than only testing whether the validator accepts the string.

## 17. Mistakes to Avoid

**Banning all quotation marks or special characters.** This causes false positives on valid data and does not replace parameter binding or encoding.

**Assuming JSON Schema prevents SQL injection.** Schemas do not govern how the backend constructs SQL.

**Using an ORM while still concatenating raw queries.** Verify whether each specific API actually parameterizes values.

**Escaping input once upon receipt.** Every sink has different rules; data may become double-escaped or corrupted.

**Treating data from the DB or internal webhooks as trusted.** Its original source can still be an external user.

**Checking paths with a single substring check.** Misses symlinks, normalization, and filesystem changes.

**Validating URLs solely with `format: uri`.** Syntactically valid URLs can still reach forbidden targets.

**Relying on a WAF as the sole barrier.** A WAF is defense in depth only.

**Protecting only direct requests while forgetting outbound/exported data.** Stored XSS, CSV formula injection, and log injection often surface after data has been saved.

## 18. Exercise: Partner Product Import API

A partner sends:

```json
{
  "products": [
    {
      "sku": "SKU-18",
      "displayName": "Áo khoác 'Winter'",
      "imageUrl": "https://assets.example.test/items/18.png",
      "category": "apparel"
    }
  ]
}
```

The system will save to PostgreSQL, download the image, display it on a dashboard, export to CSV, and write logs. Check each point:

1. **Request:** Bound bytes/item counts, validate types and fields, authenticate the partner.
2. **Permissions:** Which tenant does the product belong to? Is the partner authorized to create in that tenant?
3. **SQL:** Use parameter binding; the quotes in the product name are valid data, not a reason to reject.
4. **URL:** Fetch images only from approved sources, bounding DNS/IPs, redirects, timeouts, and sizes.
5. **Dashboard:** Render `displayName` using safe text APIs.
6. **CSV:** Handle delimiters and formula-injection risk according to target spreadsheet applications.
7. **Logs:** Do not log tokens or entire requests; use metadata and request IDs.
8. **Reliability:** Design batching, idempotency on import retries, timeouts, and fan-out limits.

A team that merely adds a regex banning quotes in `displayName` both breaks legitimate data and leaves SSRF, XSS, shell, path, and log risks unaddressed. Defensive design must tie each risk to **where the data is used**.

## 19. Pre-Release Endpoint Checklist

- [ ] Identified untrusted data sources, including previously stored data and webhooks.
- [ ] Enforced limits on body/headers, parser, depth, item count, timeouts, and rate.
- [ ] Parsed, normalized, and validated with one consistent rule without unexpected implicit coercion.
- [ ] Schema defines types, required fields, enums, bounds, and permitted structure.
- [ ] Tenant, resource, field, and action permissions enforced independently of schema.
- [ ] Database uses parameter binding; identifiers and sorts come solely from allowlists.
- [ ] NoSQL/search rejects arbitrary operators/filters outside the contract.
- [ ] No raw input concatenated into shells; external processes have appropriate privileges and quotas.
- [ ] Files use opaque IDs or path policies with appropriate symlink/TOCTOU protection.
- [ ] URL fetches have allowlist/DNS/IP/redirect/egress controls against SSRF.
- [ ] HTML/templates use text binding or context-appropriate encoding/sanitization.
- [ ] Headers are constructed via framework APIs without placing CR/LF from input into raw headers.
- [ ] XML/YAML parsers and content libraries are safely configured.
- [ ] Logs, tracing, CSVs, and exports have data-protection and formatting policies.
- [ ] Error responses contain no stack traces, SQL, personal data, or credentials.
- [ ] Negative tests exist at every sink plus end-to-end tests for stored data.
- [ ] Monitoring, alerting, and incident response exist for detected risks.
- [ ] Validation changes are evaluated for client compatibility.

**Conclusion:** Validation ensures the API accepts only contract-compliant data; **preventing injection requires treating data strictly as data at every sink**. Parameter binding, identifier allowlists, safe file/process APIs, URL controls, and context-aware output encoding must work alongside authorization, resource limits, and testing. That way, the system can accept legitimate data without letting callers control processing syntax.

### References

- **OWASP Input Validation Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html
- **OWASP SQL Injection Prevention Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
- **OWASP OS Command Injection Defense Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html
- **OWASP Cross Site Scripting Prevention Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html
- **OWASP Server Side Request Forgery Prevention Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **OWASP API Security Top 10 (2023)**: https://owasp.org/API-Security/editions/2023/en/0x00-header/
- **JSON Schema Draft 2020-12**: https://json-schema.org/draft/2020-12
- **RFC 9110 — HTTP Semantics**: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs**: https://www.rfc-editor.org/rfc/rfc9457