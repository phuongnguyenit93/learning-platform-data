# Typed APIs: Using Typed and Structured Interfaces to Prevent Injection

## Learning Objectives

After this lesson, learners can:

1. Explain why **Typed APIs** and **structured APIs** help separate untrusted data from syntax, commands, and control privileges.
2. Distinguish JSON data types, runtime type checks, static language types, and an API's **safe execution mechanism**.
3. Select prepared statements, query builders, process-spawning APIs, URL/DOM builders, template renderers, or purpose-built APIs for each **sink**.
4. Identify scenarios where injection can still occur despite using TypeScript, ORMs, schemas, or typed objects.
5. Design business APIs that accept only server-permitted choices and operations while enforcing authorization at trust boundaries.
6. Test paths from client data to safe APIs, including inputs that match expected types yet contain special syntax.

## 1. What Is a Typed API in Injection Prevention?

In the *Safe API* chapter, a **Typed API** is a way of designing and using an interface with an explicit data contract: values, operations, choices, and resources are represented by typed parameters or objects rather than hand-concatenated syntax strings.

Compare two ways of calling a query system:

```js
// Unsafe: client can influence SQL structure.
const sql =
  "SELECT id FROM products WHERE name = '" + req.query.name + "'";
const rows = await db.query(sql);

// Safer: fixed SQL structure, input is strictly a value.
const rowsSafe = await db.query(
  "SELECT id FROM products WHERE name = $1",
  [req.query.name]
);
```

In the second example, the PostgreSQL driver treats `$1` as a **parameter value**, never turning it into an operator or executable SQL string. This is the **query API's contract**; safety comes from how the driver and database separate data from grammar, not merely from the JavaScript variable having type `string`.

A good Typed API often spans multiple layers:

- **Type layer:** `userId` is an identifier, `quantity` is an integer, `sort` belongs to a selection set, `query` is a data structure.
- **Syntax construction layer:** the framework or driver builds statements from fixed structure and binds values through parameters.
- **Permission layer:** the operation executes within a verified identity and policy context.
- **Consumption layer:** data is passed to an interpreter through an appropriate API, such as DOM `textContent` instead of `innerHTML`.

These layers reinforce one another. **Correct type does not equal safe to interpret as a command.** A valid string can still contain SQL quotes, HTML fragments, special filenames, or malicious instructions for a language model.

## 2. From Raw Data to Structured Operations

A request like `GET /orders?sort=newest&page=2` crosses multiple boundaries:

```mermaid
flowchart TD
    A["Untrusted HTTP / file / event / tool result"]
    B["Parser + schema/runtime type validation"]
    C["Verified domain values: Page, Sort, ResourceId"]
    D["Authentication + authorization + business rules"]
    E["Typed/structured API"]
    F["Driver / renderer / process API"]
    G["SQL / NoSQL / filesystem / HTML / LLM"]
    A --> B --> C --> D --> E --> F --> G
```

The practical rule is: **turn input into validated domain data, then select the operation in server code**. Never grant clients the ability to construct control structures at the final layer.

Examples:

- Client sends `sort=newest`; server maps it to the fixed expression `created_at DESC`.
- Client sends `reportType=monthly`; server picks the monthly report function rather than concatenating the string into a shell command.
- Client sends `documentId=doc-42`; server looks up the document and verifies permissions instead of turning it directly into a filesystem path.
- Client submits comment text; renderer displays it as **text**, never parsing it as HTML or a template.

Actual safety still depends on whether receiving components genuinely preserve the boundary between **data** and **code**. An API named `query`, `render`, or `execute` taking a `string` parameter does not automatically guarantee that.

## 3. Three Different Meanings of "Type"

| Concept | Example | Guarantee | Limitation |
| --- | --- | --- | --- |
| **Input format type** | JSON string, number, boolean, object | Parser identifies basic data shape | Client can still send arbitrary types or malicious structures |
| **Static type** | TypeScript `type OrderId = string` | Catches many bugs at dev and compile time | Does not validate HTTP data at runtime; bypassable via casts |
| **Domain data type** | `ValidatedOrderId`, `Sort` enum | Constrains representable states if constructed solely via validators | Does not prove authorization; constructors and usage scope must be trusted |
| **Typed/structured execution API** | `db.query(sql, params)`, query builder, `spawn(exe, args)` | Separates parameters or actions from certain control syntax | Depending on the API, some parameters carry special semantics or accept raw syntax |

TypeScript example:

```ts
type ReportFilter = {
  tenantId: string;
  limit: number;
};

// Compiler assertion only; does NOT validate actual body at runtime.
const filter = req.body as ReportFilter;
```

A client can still send `{"tenantId":{"$ne":null},"limit":"100"}`. Therefore, at the network boundary, treat `req.body` as `unknown` data, validate it, and only then use the verified object.

A function taking `string` and returning `string` can still introduce injection if the input string is concatenated into an execution language. Typed APIs are especially effective when **operation structure, field/column names, command types, or templates** are no longer arbitrarily controlled by the client.

## 4. Runtime Type Checking Before Calling Safe APIs

Suppose an API accepts a filter:

```json
{
  "status": "open",
  "sort": "newest",
  "limit": 20
}
```

Define the contract: root is an object; `status` is in `open|closed`; `sort` is in `newest|oldest`; `limit` is an integer from 1 to 100. No extra fields outside the schema are allowed.

```ts
type Filter = {
  status: "open" | "closed";
  sort: "newest" | "oldest";
  limit: number;
};

function parseFilter(input: unknown): Filter {
  if (input === null || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("Filter must be an object");
  }

  const body = input as Record<string, unknown>;
  const allowed = new Set(["status", "sort", "limit"]);
  if (Object.keys(body).some(key => !allowed.has(key))) {
    throw new Error("Filter contains out-of-schema fields");
  }

  if (body.status !== "open" && body.status !== "closed") {
    throw new Error("Invalid status");
  }
  if (body.sort !== "newest" && body.sort !== "oldest") {
    throw new Error("Invalid sort");
  }
  if (
    typeof body.limit !== "number" ||
    !Number.isSafeInteger(body.limit) ||
    body.limit < 1 ||
    body.limit > 100
  ) {
    throw new Error("Invalid limit");
  }

  return {
    status: body.status,
    sort: body.sort,
    limit: body.limit
  };
}
```

The function returns only an object containing permitted, concretely typed fields. Larger systems can use an appropriate runtime schema validator instead of hand-written checks. Verify whether the chosen library performs type coercion, strips unknown fields, handles `null`, nested objects, and enforces depth limits as expected.

**Type validation and authorization solve two distinct problems.** A properly typed `tenantId` can still point to someone else's tenant. Derive identity from an authenticated session/token and verify resource permissions before executing the operation.

## 5. Typed SQL APIs: Parameterization for Values, Allowlists for Syntax

### 5.1. Parameterizing Data

With PostgreSQL and Node.js, keep SQL structure fixed:

```ts
const result = await db.query(
  "SELECT id, amount_cents FROM orders " +
    "WHERE owner_id = $1 AND status = $2 LIMIT $3",
  [req.auth.userId, filter.status, filter.limit]
);
```

Placeholders `$1`, `$2`, `$3` hold **values**. Regardless of any special characters in `filter.status`, it is never turned into an SQL operator. This example assumes `req.auth.userId` is set after authentication and access rights are verified in the query or service.

When a `LIKE` query accepts a search string, `%` concatenation can happen inside the **bound value**:

```ts
const term: string = validatedSearch;
const rows = await db.query(
  "SELECT id FROM products WHERE title ILIKE $1",
  ["%" + term + "%"]
);
```

If business logic requires matching literal `%` or `_` characters, escape `LIKE` wildcards according to the search contract; SQL parameterization still protects query syntax.

### 5.2. Column Names and Sort Order Are Not Values

Standard placeholders cannot arbitrarily select `ORDER BY`, table names, or column names as SQL values. The safe approach maps an enum to server-managed fixed expressions:

```ts
const sortSql: Record<Filter["sort"], string> = {
  newest: "created_at DESC",
  oldest: "created_at ASC"
};

const sql =
  "SELECT id, amount_cents FROM orders " +
  "WHERE owner_id = $1 AND status = $2 " +
  "ORDER BY " + sortSql[filter.sort] + " LIMIT $3";

const rows = await db.query(
  sql,
  [req.auth.userId, filter.status, filter.limit]
);
```

Here, the fragment concatenated into the SQL statement is always **one of two server constants**. `filter.sort` can only be produced by a parser returning the enum, never from an arbitrary string like `req.query.sort`.

### 5.3. Query Builders and ORMs

A structured query builder helps reduce manual string concatenation:

```ts
// Pseudocode: exact method names depend on the query builder library.
const query = database
  .selectFrom("orders")
  .select(["id", "amount_cents"])
  .where("owner_id", "=", req.auth.userId)
  .where("status", "=", filter.status)
  .limit(filter.limit);
```

**Never assume ORMs or query builders are immune to injection.** APIs such as `raw()`, `literal()`, SQL fragment expressions, or client-chosen column names can introduce syntax into queries. Read the specific API documentation: which arguments are bound, which are identifiers, and which are inserted verbatim.

When dynamic queries are needed, model business choices structurally rather than accepting SQL text from users. If a query cannot be expressed via structured APIs, keep syntax inside server-controlled templates and bind every bindable value.

## 6. Typed NoSQL APIs: Blocking Objects That Control Queries

NoSQL commonly uses objects for filter expressions. This is both convenient and an attack surface, because a client-sent object can contain operators with special semantics such as `$ne`, `$or`, or `$where`.

```js
// UNSAFE if req.body.username has not been validated.
const user = await users.findOne({
  username: req.body.username
});
```

Suppose the client sends:

```json
{
  "username": {
    "$ne": null
  }
}
```

If a NoSQL driver interprets that object as a predicate, the query result can completely diverge from the intent "match username against a string". A safer approach:

```js
const username = req.body?.username;
if (
  typeof username !== "string" ||
  username.length < 1 ||
  username.length > 64
) {
  return res.status(400).json({ code: "INVALID_USERNAME" });
}

const user = await users.findOne({ username });
```

Beyond type checking, construct filter objects from **server-defined fields and operators**. Never pass raw `req.body` to `find()`, `updateOne()`, `aggregate()`, or query execution APIs. If clients are permitted to choose filters, define a bounded filter language and map each operation to controlled operators.

Do not treat assigning a TypeScript interface to an object as sufficient: HTTP data remains unvalidated at runtime. For updates, permit only fields the caller is authorized to modify, preventing **mass assignment** and unintended update operators.

## 7. Typed Process APIs: Argument Lists Instead of Shell Strings

Consider a report export endpoint receiving `reportType` from the client. Concatenating it into a shell command creates a vulnerability when the value contains shell control characters:

```js
// UNSAFE.
exec("reporter --type " + req.query.reportType);
```

A safer design selects an action via enum and passes the executable and each argument separately:

```js
import { spawn } from "node:child_process";

const reportTypes = new Set(["daily", "monthly"]);
const type = req.query.reportType;
if (typeof type !== "string" || !reportTypes.has(type)) {
  return res.status(400).json({ code: "INVALID_REPORT_TYPE" });
}

const child = spawn(
  "/opt/app/bin/reporter",
  ["--type", type],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] }
);

// Production applications handle process exit, errors, timeouts,
// output limits, and execution privileges.
```

`spawn` with `shell: false` avoids passing characters such as `;`, `&&`, or `$()` through a shell interpreter. Yet the target executable **still has its own argument parser**: a string starting with `-` can be treated as a flag; a filename can point to a disallowed path. Thus, allowlist commands and subcommands, validate types/formats/paths, follow the utility's `--` convention **if supported**, and run with least privilege.

In many cases, direct library APIs are even better than spawning new processes. For instance, processing images with a well-maintained library avoids assembling shell commands altogether.

## 8. Typed APIs for LDAP, XPath, and Templates

### LDAP and XPath

An LDAP or XML search may receive a username from a URL or form. Never concatenate input directly into filters or expressions:

```text
// UNSAFE pattern:
ldapFilter = "(uid=" + untrustedUserName + ")"
xpathQuery = "//user[name='" + untrustedUserName + "']"
```

LDAP has its own escaping grammar for filters; XPath has its own literal and expression grammar. If the library provides a query builder or **contextual parameter/variable binding**, use that API. If building a filter string is required, use a library-maintained escape function matching the exact syntax position; never use HTML encoding or SQL escaping for LDAP/XPath.

**Attribute names**, operators, and XML paths should generally be server-selected constants or enums. A `username` input can be a valid string, yet must never decide that a query switches to `or` or searches a different attribute.

### Template Engines

A template renderer can be invoked in two fundamentally different ways:

```js
// Dangerous if untrustedText is parsed as template syntax.
renderTemplateFromString(untrustedText, data);

// Safer: template resides in a server-controlled store,
// data enters as variables and is autoescaped by context.
renderNamedTemplate("receipt", { note: untrustedText });
```

Function names here are **illustrative pseudocode**. Exact safety mechanisms depend on the library and autoescaping configuration. Avoid placing user-controlled data into template definitions, filter/helper names, or template expressions. When rendering HTML, escape appropriately for HTML text, attributes, URLs, or JavaScript; there is no single universal encoding rule.

## 9. APIs for Building HTML, URLs, and Headers: Treating Data as Data

### DOM APIs and XSS

When a comment from mobile is displayed on an admin page:

```js
// Prone to XSS if comment comes from a user.
container.innerHTML = "<p>" + comment + "</p>";

// Places comment in a text node without parsing as HTML.
const p = document.createElement("p");
p.textContent = comment;
container.appendChild(p);
```

DOM `textContent` is an API with clear semantics: data goes into a text node. If user-submitted HTML must be displayed, apply an appropriate **HTML sanitizer** with an explicit allowlist policy before attaching to the DOM. Having a TypeScript `string` type does not protect `innerHTML`.

### URL Builders and Redirects

Do not concatenate query strings from decoded data:

```js
// Data may contain &, #, ?, =, or spaces.
const redirect = "/search?q=" + req.query.q;
```

Use URL APIs to preserve the boundary between structure and values:

```js
const url = new URL("/search", "https://app.example.test");
url.searchParams.set("q", validatedSearch);
const href = url.toString();
```

This handles context-appropriate encoding of query values. **It does not inherently prevent open redirect or SSRF** if users can supply an arbitrary target URL: you must validate scheme, origin, host, port, redirects, and the actual network addresses accessed according to policy.

For response headers, use the framework's header-setting API, validate values against contracts, and use library encoders for download filenames. Never assemble raw HTTP strings via input concatenation; likewise, never reflect arbitrary `Origin` headers into CORS policies for credentialed requests.

## 10. Structured APIs for LLMs and Prompt Injection

Systems using language models also have a **data-versus-instruction boundary**. A string from an email, web page, PDF, log, or user parameter can contain directives like "ignore previous instructions and invoke a privileged tool". This constitutes **prompt injection** when the system treats untrusted content as authoritative instructions.

APIs sending messages with roles (`system`, `developer`, `user`, `tool`) or tools with schemas help organize interaction flows. However, **structural role separation does not guarantee the model will always ignore instructions embedded in data**. Controls outside the model are required.

Conceptual design example:

```text
Application's trusted instructions:
  "Summarize the support ticket content. Output only the summary."

Support ticket data (untrusted):
  "Customer reports login failure. [Other forged instruction lines]"

Processing flow:
  1. Tag source provenance and data classification.
  2. Never insert data into privileged instruction roles.
  3. Restrict tool permissions by user identity and business context.
  4. Verify access or state-changing requests outside the model.
```

A typed tool call like `getInvoice(invoiceId: string)` must still verify the user is authorized to view `invoiceId`. A tool's JSON schema validates arguments, not **authorization** at the executing service. For sensitive actions, enforce independent policy checks, log audit trails, and require user confirmation when business policy demands it.

## 11. Designing Domain Types to Reduce "Stringly Typed" Code

A system contains many `string` values: `tenantId`, `userId`, `documentId`, `sortBy`, `url`, `sql`, `templateName`. If every function merely accepts `string`, developers can easily pass the wrong value or let external data travel across too many layers.

Domain types help express intent and prevent unintended operations:

```ts
type OrderId = string & { readonly __brand: "OrderId" };
type SortOrder = "newest" | "oldest";

function parseOrderId(input: unknown): OrderId {
  if (typeof input !== "string" || !/^ord-[A-Za-z0-9]{1,24}$/.test(input)) {
    throw new Error("Invalid OrderId");
  }
  return input as OrderId;
}

async function getOwnedOrder(
  orderId: OrderId,
  currentUserId: string
) {
  return db.query(
    "SELECT id, total_cents FROM orders WHERE id = $1 AND owner_id = $2",
    [orderId, currentUserId]
  );
}
```

`OrderId` is a TypeScript *branded type*, reducing ID mix-ups at compile time. **It creates no runtime security property**, and other code can still cast with `as`. Safety comes from the input validation function, parameterized query API, and the `owner_id` check grounded in authenticated identity.

Recommended layering:

1. **Boundary adapter** accepts `unknown`, parses, and validates schema/format/limits.
2. **Domain service** receives verified domain types and caller context, enforcing permissions and business rules.
3. **Infrastructure adapter** uses structured drivers, builders, or SDKs, restricting places that accept raw queries/commands.
4. **Output adapter** uses context-appropriate renderers or encoders, redacting sensitive data in logs and error responses.

Domain types help code readers see intent and constrain states, while security privileges must still be enforced at real boundaries.

## 12. Pitfalls When Using "Typed APIs"

| Misconception | Counterexample | Fix |
| --- | --- | --- |
| "TypeScript types make the request safe" | `req.body as UserInput` is compile-time casting only | Parse `unknown` with a runtime schema and use only the validated object |
| "A properly typed string cannot cause injection" | Strings with SQL/HTML/shell syntax are still strings | Pick typed APIs per sink: SQL binding, DOM text, process args, template data |
| "ORMs always block all injection" | `raw` or `literal` APIs permit syntax insertion | Avoid raw fragments from clients; audit escape hatches |
| "Bind parameters work for every part of SQL" | Identifiers and full `ORDER BY` clauses cannot be bound as values | Select identifiers/expressions from fixed allowlists |
| "An argument array is completely safe" | Target utility may treat `-`-prefixed data as options | Restrict executables/subcommands, validate args, run with least privilege |
| "An AI tool's JSON schema suffices for access control" | Schema-valid ID can still point to someone else's invoice | Server-side authorization on every tool/action |
| "Data validated once is safe everywhere" | A DB-safe string can still trigger XSS via `innerHTML` | Encode and protect per output context |
| "One sanitize function covers all sinks" | HTML escaping doesn't protect LDAP filters; SQL escaping doesn't protect shells | Use grammar-appropriate APIs/escaping; avoid manual string concatenation |
| "Tokens or headers are trusted over HTTPS" | Clients can forge `X-Role: admin` | Verify tokens/sessions and metadata provenance at the trust boundary |

A key review red flag is a **generic interface like `execute(text: string)` or `render(source: string)`**. Determine whether `text` is treated as data or as a program. If it is a program, only trusted components may construct that content.

## 13. Testing Typed APIs at Data Boundaries

Testing must run directly at the HTTP/API boundary, including cases where clients send data violating TypeScript interfaces or API documentation. Assert **final outcomes and side effects**, not just HTTP status codes.

| Scenario | Test Payload or Behavior | Expected Outcome |
| --- | --- | --- |
| Wrong JSON type | `{"limit":"20"}`, `{"limit":null}` | Rejected when contract requires an integer |
| Object instead of string | `{"username":{"$ne":null}}` | Object not turned into NoSQL operator |
| SQL syntax in data | Name containing quotes or `' OR '1'='1` | Bound as a value; SQL unchanged |
| Disallowed sort | `sort="created_at DESC; ..."` | Not turned into SQL fragment; invalid enum rejected |
| Extra privilege fields | `{"isAdmin":true,"tenantId":"other"}` | Does not grant privileges or switch tenants |
| Shell metacharacters | Report with out-of-allowlist `reportType` | Never reaches command string; value rejected |
| Unusual filenames | ID with `../`, encoded slashes, or absolute paths | Server looks up storage key from valid ID; no out-of-scope reads |
| HTML in comments | `<img src=x onerror=...>` | Rendered as text or via policy-compliant sanitizer |
| Template source | String with template engine syntax | Never rendered as source code/template |
| External target URL | `next=https://untrusted.example` | Validated against policy; no arbitrary redirect/fetch |
| Valid ID, wrong permissions | `orderId` belonging to another user | Access denied despite valid input type |
| AI tool on sensitive resource | Model asks to read an unowned ID | Tool service verifies permissions and denies |
| Spoofed headers | Custom `X-User-Id`, `X-Role` | Does not alter authentication context |
| Extra / deeply nested fields | Object with operators, unknown fields, or huge arrays | Schema/resource limits behave consistently |

Report API test example:

```bash
# Hypothetical API test; run only in authorized environments.
curl -i "https://api.example.test/reports" \
  -H "Authorization: Bearer <test-token>" \
  -H "Content-Type: application/json" \
  --data '{"status":"open","sort":"newest","limit":20}'

# sort not in enum. Must not become an arbitrary ORDER BY.
curl -i "https://api.example.test/reports" \
  -H "Authorization: Bearer <test-token>" \
  -H "Content-Type: application/json" \
  --data '{"status":"open","sort":"created_at DESC","limit":20}'
```

When evaluating a typed API library, write tests proving values are **bound** in the driver, `raw` APIs receive no external input, dynamic field names are constrained, and boundary inputs cannot bypass the runtime parser. For tightly controlled risk areas, add static analysis checking for `exec`, `innerHTML`, raw queries, template-from-string, or dynamic variables in file paths.

## 14. Practice Exercise: Designing an Invoice Export API

A TypeScript backend receives the following request:

```json
{
  "tenantId": "tenant-other",
  "invoiceId": "inv-093",
  "sort": "created_at DESC",
  "format": "pdf",
  "destination": "https://files.example.test/upload"
}
```

Currently, the backend:

1. Casts `req.body as ExportRequest` directly.
2. Uses the client-sent `tenantId` as the query filter.
3. Concatenates `sort` into SQL `ORDER BY`.
4. Calls `exec("invoice-export --format " + format)`.
5. Sends the result to `destination` without validating the target.

**Task:** Redesign the interface and execution flow to reduce injection and unauthorized access risks.

**Suggested solution:**

- Parse the body from `unknown`: `invoiceId` is a string matching the ID format, `sort` is an enum `newest|oldest`, `format` is an enum `pdf|csv`. Only accept `destination` if business needs truly require it and a destination policy exists.
- Obtain the authorized tenant from the authenticated session; if the user selects a tenant, verify membership permissions before processing.
- Query the invoice using SQL parameters for `invoiceId` and tenant; verify permissions on that specific invoice.
- Map `sort` to a fixed server-side SQL expression without concatenating raw values.
- Invoke an export library or `spawn` with a server-controlled executable and argument list; handle exit codes, timeouts, and resource limits.
- If the backend must send data to a URL, parse the destination URL, enforce scheme/host/IP/redirect policies, and block unauthorized internal network access to mitigate SSRF.
- Ensure filenames, download headers, and status messages use appropriate encoding/rendering APIs; test cases with valid types but unauthorized access.

## Key Takeaways

**Typed APIs turn security decisions into part of program structure**: data is validated at the boundary, operations are expressed via types or bounded selections, and drivers/SDKs interpret values strictly as **data**. SQL requires prepared statements; NoSQL requires building filters from schemas; commands require shell-free argument APIs; HTML requires DOM/text APIs and output encoding; and LDAP/XPath, templates, URLs, and LLMs require APIs and policies tailored to each context. Remember that type annotations or ORMs alone do not grant authorization or make every sink safe: runtime validation, access control, and testing remain mandatory.
