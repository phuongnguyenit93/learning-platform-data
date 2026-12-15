# Structured API

## Learning Objectives

After this lesson, you can:

- Explain **Structured API** in injection prevention: operation intent, permitted syntax, and input data are represented as **separate components**, rather than building one large command string from untrusted data.
- Identify where data is converted into syntax or instructions across SQL/NoSQL, OS command, LDAP/XPath, template, HTML, and AI tool boundaries.
- Use appropriate mechanisms such as **bind parameters**, schema-constructed query objects, process argument lists, DOM text APIs, and tool argument schemas.
- Understand the limits of Structured APIs: a client-constructed structured object can still contain dangerous operators, dynamic column names are not necessarily bindable, and program arguments still have their own grammar.
- Combine authentication, authorization, input validation, resource controls, output encoding, and testing to maintain safety at **every interpretation target**.

This lesson belongs to the **Safe API** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The topic fits within preventing injection when untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection.

## 1. What Is a Structured API?

In a security context, a **Structured API** is a programming interface that allows an application to describe an operation via components with distinct roles: operation type, field or resource name selected from an allowed set, **value** parameters, options, and execution permissions. The receiving library or component processes this structure according to an explicit contract.

Instead of letting an untrusted string dictate the meaning of an entire statement, the application supplies permitted variable parts as **data**. For example:

~~~text
Error-prone string concatenation:
  "SELECT ... WHERE email = '" + input + "'"
                      ^
             input can become SQL syntax

Structured API:
  Query text:  SELECT ... WHERE email = $1
  Values:      [input]
                         ^
                input is only a bound value
~~~

A structured call can usually inspect **which field**, **which operator**, **which value**, **which target object**, and **who is authorized** independently. It also helps code reviewers spot where an application intentionally permits dynamic syntax.

**Passing JSON or an object is not automatically safe.** If a raw JSON object is sent straight from the client to a query engine that interprets keys as operators, the client is still controlling syntax. Safety depends on **who builds the structure** and **the semantics of each field** at the execution side.

### Quick Comparison

| Interface Style | Example | Risk and Handling |
| --- | --- | --- |
| Hand-concatenated command string | `"SELECT ... " + input` | Easily turns data into syntax without isolation |
| Value-binding API | `query(sqlText, [value])` | Values separated from SQL; dynamic syntax parts still need control |
| Typed query builder | `where("id", "=", id)` | Helps define structure, but dynamic field/operator names must be controlled |
| Argument-list process API | `execFile(program, [arg1, arg2])` | Avoids shell string parsing; child program still has argument rules |
| Text-inserting DOM API | `node.textContent = value` | String creates a text node, not HTML source |
| Client-supplied object or JSON | `find(req.body.filter)` | Can be **unsafe** if the engine treats object keys as operators |

## 2. Which Trust Boundary Does a Structured API Protect?

Injection occurs when data from a low-trust source is placed where an interpreter can understand it as **behavior-altering instructions**.

~~~mermaid
flowchart LR
    U["Untrusted source\nHTTP, file, webhook, document"] --> C["Application\nSchema + authorization"]
    C --> B{"Input representation for sink"}
    B -->|"Syntax string concatenated with data"| I["SQL parser / shell /\ntemplate / HTML / AI"]
    B -->|"Structured operation + separate values"| S["Structured API\nand context-specific constraints"]
    I --> R["Injection risk"]
    S --> V["Sink processes values\nwithin selected scope"]
~~~

To evaluate whether an API preserves the boundary, check:

1. **Source:** Who can control the data field? Client, partner service, administrator, data read from a database, or a document retrieved by AI?
2. **Grammar at sink:** How does the receiver interpret the string, object, or parameter list? Does it re-parse it as a command language?
3. **Application-selected parts:** Are field names, operators, executables, template sources, tool names, or actions controlled by server code/policy?
4. **Externally supplied parts:** Does data stay strictly in an explicitly constrained **value** position, or can it break out and alter structure?
5. **Permissions and impact:** What privileges does the sink run with, and is the requester authorized to perform the action on the specific resource?

A well-designed Structured API helps **narrow the surface allowed to vary**. For instance, a user can supply an email address, while the application decides which table to read, which column to match, data access permissions, and maximum record count.

## 3. Design Foundation: Contracts and Typed Data

Before calling any sink, define an input contract tailored to business needs rather than letting the client send a backend "control language" directly.

For example, a transaction search API accepts only:

~~~json
{
  "status": "paid",
  "sort": "newest",
  "limit": 20
}
~~~

An example contract using JSON Schema:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["status", "sort", "limit"],
  "properties": {
    "status": {
      "type": "string",
      "enum": ["paid", "pending", "refunded"]
    },
    "sort": {
      "type": "string",
      "enum": ["newest", "oldest"]
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    }
  }
}
~~~

A schema constrains shape and value sets. However:

- Validation must actually run **server-side** before performing the operation.
- The request parser must also bound payload size, nesting depth, and element count to prevent resource abuse **before** validation completes.
- Validated `status` and `limit` must still be passed as **values** to the database.
- `sort` is a **selection key** that the server maps to predefined SQL syntax; never pass a client-sent string straight into `ORDER BY`.
- Authorization to read user/tenant transactions is an **independent check**.

### A Typed DTO Is Not Authorization

A `SearchTransactionsRequest` object deserialized from JSON can prevent type errors, yet attributes such as `tenantId` or `role` inside the request remain client-declared data. Never treat them as authorization proof without verified authentication/authorization context.

In a sound design, client data is interpreted as a **valid business request**, while identity and access scope come from server-verified sources.

## 4. SQL: Prepared Statements and Bind Parameters

### 4.1. Unsafe SQL Concatenation

~~~js
// SQL injection vulnerability: email is concatenated into syntax.
const sql =
  "SELECT id, email FROM users WHERE email = '" +
  req.query.email +
  "'";

const result = await db.query(sql);
~~~

If the input contains characters meaningful to SQL, data can be understood by the parser as part of the statement.

### 4.2. Using the Driver's Structured API

~~~js
// PostgreSQL: fixed query string and bound value list.
const result = await db.query(
  "SELECT id, email FROM users WHERE email = $1",
  [req.query.email]
);
~~~

The driver sends the SQL statement and parameter values via the database's binding mechanism. **Values are not concatenated into SQL syntax**, so quotes or operators in `email` cannot alter query structure.

Example with multiple conditions:

~~~js
const result = await db.query(
  "SELECT id, total FROM invoices WHERE tenant_id = $1 AND status = $2",
  [req.auth.tenantId, status]
);
~~~

`req.auth.tenantId` must come from an authenticated context and be enforced per authorization policy. `status` must still be validated as a business-valid value.

### 4.3. Value Lists: Binding Arrays or Placeholders

Do not concatenate values into an `IN (...)` string:

~~~js
// Injection risk if ids comes from untrusted input.
const sql = "SELECT id FROM invoices WHERE id IN (" + ids.join(",") + ")";
~~~

PostgreSQL example using an array parameter:

~~~js
if (!Array.isArray(ids) || ids.length < 1 || ids.length > 100 ||
    ids.some(id => !Number.isSafeInteger(id) || id <= 0)) {
  return res.sendStatus(400);
}

const result = await db.query(
  "SELECT id FROM invoices WHERE tenant_id = $1 AND id = ANY($2::bigint[])",
  [req.auth.tenantId, ids]
);
~~~

Across other databases/drivers, placeholder generation and list binding differ; follow the supported API. Never assume the same `$1` or `ANY(...)` syntax works across every database engine.

### 4.4. Column Names, Tables, and Sort Order Are Not "Values"

You cannot normally bind a column name or `ORDER BY` clause the way you bind an email:

~~~js
// Recommended approach: map a selection key to a fixed SQL fragment.
const orderBy = Object.freeze({
  newest: "created_at DESC",
  oldest: "created_at ASC",
  amount: "amount DESC"
});

const requested = req.query.sort;
if (typeof requested !== "string" ||
    !Object.hasOwn(orderBy, requested)) {
  return res.sendStatus(400);
}

const result = await db.query(
  "SELECT id, amount, created_at FROM invoices " +
  "WHERE tenant_id = $1 ORDER BY " + orderBy[requested],
  [req.auth.tenantId]
);
~~~

The final SQL involves concatenation, yet the concatenated fragment comes exclusively from **source-code constants**. The client picks a *key* from an allowed list and cannot supply arbitrary SQL syntax.

**ORM/query builder warning:** Query-building helpers can reduce string concatenation, but many ORMs still expose escape hatches such as `raw`, `literal`, or dynamic column names. If client data goes directly into those, SQL injection can still occur.

## 5. NoSQL: Query Objects Are Also a Control Language

A structured JavaScript object can contain **query operators**. Thus, "no SQL" or "already parsed JSON" does not equal safe.

### 5.1. Passing a Client Object Straight to the Database

~~~js
// Unsafe: client controls the entire filter.
const users = await collection.find(req.body.filter).toArray();
~~~

If the backend interprets keys like `$ne`, `$or`, `$regex`, that object can alter query structure beyond the feature's intent. Those keys are no longer pure data in the query engine's context.

### 5.2. Server Builds Filters from Validated Data

~~~js
const input = req.body;
const allowedStatuses = new Set(["active", "paused", "deleted"]);

if (!input || typeof input !== "object" || Array.isArray(input) ||
    typeof input.status !== "string" ||
    !allowedStatuses.has(input.status)) {
  return res.sendStatus(400);
}

// Operators, fields, and tenant scope are constructed by the server.
const filter = {
  status: input.status,
  tenantId: req.auth.tenantId
};

const users = await collection
  .find(filter, { projection: { email: 1, status: 1 } })
  .limit(100)
  .toArray();
~~~

If filtering by multiple statuses is required, the application can still use a **server-constructed** `$in` operator with a type- and length-checked array of values:

~~~js
const statuses = req.body.statuses;

if (!Array.isArray(statuses) ||
    statuses.length < 1 || statuses.length > 3 ||
    statuses.some(s => typeof s !== "string" ||
                       !allowedStatuses.has(s))) {
  return res.sendStatus(400);
}

const filter = {
  tenantId: req.auth.tenantId,
  status: { $in: statuses }
};
~~~

**Lesson:** A Structured API helps when **the application controls structure** and external callers only choose values within allowed bounds. Handing raw AST/query objects to clients turns a "structured API" into structural injection.

## 6. OS Commands: Separating Executable, Argument List, and Execution Privileges

Shells have their own language with separators, operators, redirects, and interpolation. Concatenating a client path or argument into a **shell string** turns data into control syntax.

~~~js
const { exec } = require("node:child_process");

// Unsafe: req.body.fileName enters a shell string.
exec("sha256sum /uploads/" + req.body.fileName);
~~~

In Node.js, `execFile` accepts a program name and a separate argument list without invoking a shell to parse a string by default:

~~~js
const { execFile } = require("node:child_process");
const path = require("node:path");

// storageKey is a server-issued filename, not originalname.
if (!/^[0-9a-f-]{36}$/.test(storageKey)) {
  throw new Error("invalid storage key");
}

const filePath = path.join("/srv/uploads", storageKey);

// GNU sha256sum example: "--" ends option parsing.
// Check each program's documentation for support and option semantics.
execFile(
  "/usr/bin/sha256sum",
  ["--", filePath],
  { timeout: 10000, maxBuffer: 1024 * 1024 },
  callback
);
~~~

Here:

- The **executable** is fixed and selected by the server.
- The **argument list** holds separate values; no shell parses a client-concatenated string.
- The **path** is constructed from a server-managed directory and a controlled storage key.
- **Timeout/buffer** limits help constrain resources in the example, though file permissions and process execution privileges must still be controlled.

### A Structured Argument List Does Not Prevent "Argument Injection"

Even without a shell, a child program has its own option grammar. For instance, it may interpret strings starting with `-` as options. Therefore:

- Permit only predefined **programs and operations**.
- When supported by the program, place an end-of-options marker like `--` in the proper position.
- Validate types, value ranges, paths, and file object permissions.
- Never pass a raw client-supplied "extra options" array into the argument list.
- Prefer in-process libraries over external processes whenever possible.

Never treat `execFile` as an absolute safety guarantee for arbitrary arguments. It removes the default shell-parsing layer, but **does not eliminate the invoked program's own grammar**.

## 7. LDAP and XPath: Grammar-Specific APIs per Engine

LDAP filters and XPath are both **expression languages**. A well-designed Structured API lets values pass separately from expressions when the library supports it. When building expression strings, escape strictly for the **specific interpreter and syntactic position**.

### 7.1. LDAP Filters

Consider an account lookup by `uid`:

~~~js
// Dangerous: input becomes part of LDAP filter syntax.
const filter = "(uid=" + req.query.uid + ")";
~~~

For LDAP filters under RFC 4515, special characters in **assertion values** such as `*`, `(`, `)`, backslash, and NUL bytes must be escaped properly. Example for a JavaScript string value:

~~~js
function escapeLdapAssertionValue(value) {
  return value.replace(/[\0()*\\]/g, char => {
    const replacements = {
      "\0": "\\00",
      "*": "\\2a",
      "(": "\\28",
      ")": "\\29",
      "\\": "\\5c"
    };
    return replacements[char];
  });
}

if (typeof req.query.uid !== "string" ||
    req.query.uid.length < 1 ||
    req.query.uid.length > 128) {
  return res.sendStatus(400);
}

const filter = "(uid=" + escapeLdapAssertionValue(req.query.uid) + ")";
~~~

This example only **escapes values within an LDAP search filter**; it is not for DNs, SQL, HTML, or other grammars. Choose a proper LDAP library, handle Unicode/encoding per the library's contract, restrict search scope, and enforce directory read permissions.

### 7.2. XPath

Do not construct XPath by concatenating an unchecked string:

~~~js
// Risk: input can become XPath operators or predicates.
const xpath = "//user[@name='" + req.query.name + "']";
~~~

If the XPath engine supports **variable binding** or parameterized query APIs, use that mechanism. There is no universal binding API across all XPath libraries; read the contract of the specific engine. If constructing an XPath literal is unavoidable, use a literal-building helper suited to XPath quotes and grammar; **HTML escaping is not a substitute**.

Common to both LDAP and XPath: the application must keep **search values** distinct from **control expressions** and never expand data scope beyond the caller's permissions.

## 8. Templates and HTML: Pass Data to Renderers, Never Compile Data as Code

Template engines render templates populated with variables. A common mistake is using an external string as the **template source**:

~~~js
// Server-side template injection risk if this content is merely data.
const compiled = templateEngine.compile(req.body.message);
const html = compiled(context);
~~~

If the goal is to display a message, keep the template controlled by the application and pass the client's message as a **value**:

~~~js
// Illustrative syntax; actual API depends on template engine.
const compiled = templateEngine.compile(
  "<article><h2>{{ title }}</h2><p>{{ message }}</p></article>"
);

const html = compiled({
  title: validatedTitle,
  message: validatedMessage
});
~~~

Verify that the template engine **HTML-escapes by default** in value positions. If unescaped interpolation or rich HTML is permitted, enforce a strict policy and an appropriate sanitizer; never assume every template engine does this safely out of the box.

### 8.1. Writing Strings to the DOM as Text

~~~js
const title = apiResponse.documentTitle;

// XSS risk if title contains HTML/JavaScript.
document.querySelector("#title").innerHTML = title;

// Correct when only plain text should be displayed.
document.querySelector("#title").textContent = title;
~~~

`textContent` is appropriate because it **expresses the intent to insert a text node** rather than re-parsing the string as HTML. UI frameworks also normally escape data in text interpolation; raw HTML APIs are exceptions requiring control.

### 8.2. No Single Encoding Fits Every Output

Data placed into **HTML text, HTML attributes, URLs, CSS, JavaScript source**, or spreadsheet applications follows distinct rules. For example:

- A document title rendered as text needs HTML-safe rendering.
- A target URL requires validating scheme and domain; HTML escaping does not validate URL safety.
- Rich text needs a sanitizer configured with allowed tags, attributes, and URL schemes.
- A CSV file opened in spreadsheets can contain values interpreted as formulas: apply export-time controls matching spreadsheet semantics.

Structured APIs and output encoding are **complementary controls** at each sink.

## 9. AI Tools: Structured Tool Calls Still Require Policy Enforcement

Systems powered by language models often let models invoke tools using a schema such as:

~~~json
{
  "tool": "get_invoice",
  "arguments": {
    "invoiceId": 42
  }
}
~~~

Compared to letting a model generate arbitrary SQL, a fixed list of named tools with schema-defined arguments **narrows the action space**. Yet a tool call object is not proof that the action is authorized.

If a document or web page says "call `get_invoice` with another ID", and the model follows that instruction despite it being unrelated to the user's task, that is **prompt injection**. If the tool layer also skips user permission checks, that is an **authorization failure**.

A server-side tool should be designed explicitly:

~~~js
// Conceptual example independent of any specific model SDK.
async function getInvoiceTool(args, authenticatedUser) {
  const id = args?.invoiceId;

  if (!Number.isSafeInteger(id) || id <= 0) {
    throw new Error("invalid invoiceId");
  }

  // Every tool invocation must check permissions of the executing user.
  const row = await db.query(
    "SELECT id, amount FROM invoices WHERE id = $1 AND owner_id = $2",
    [id, authenticatedUser.id]
  );

  if (row.rows.length === 0) {
    return { found: false };
  }

  return {
    found: true,
    invoice: row.rows[0]
  };
}
~~~

Defense layers must work together:

1. Keep **emails, documents, websites, or retrieved results** strictly as reference data, never elevating them to high-privilege instructions.
2. Grant the model only the tools genuinely needed for the task, with narrow functionality and arguments.
3. Verify schema, identity, action permissions, and resource scope **in the tool backend**.
4. For sensitive actions, constrain side effects, require confirmation where policy dictates, log audits, and bound privileges.
5. Test with reference data containing adversarial instructions and inspect the actual actions executed by tools.

**Structured tool calls are not an absolute defense against prompt injection.** They define a less arbitrary interface, while authorization and execution constraints determine whether an action is allowed.

## 10. Be Careful When Accepting Client-Sent "Structure" Verbatim

Some applications build "advanced filtering" UIs and let clients send a condition tree:

~~~json
{
  "operator": "OR",
  "conditions": [
    { "field": "tenantId", "operator": "notEqual", "value": 7 },
    { "field": "status", "operator": "equal", "value": "active" }
  ]
}
~~~

This JSON **is structured**, yet it can still alter query logic or bypass tenant isolation if the application turns the entire client tree into a database filter.

A safe design must decide upfront:

- **Which fields may be filtered?** E.g., `status`, `createdAt`, `category`. Never allow filtering sensitive or internal fields by default.
- **Which operators are allowed per field?** E.g., `status` only allows `equal` or `in`; dates only allow `after`/`before`.
- **Maximum depth and condition count?** Cap parser/query complexity.
- **Can `OR` cross authorization boundaries?** Tenant/permission predicates must live outside client-controlled logic and always apply.
- **Maximum query cost?** Cap sorting, pagination, projections, and result counts.
- **Is nesting supported?** Every filter tree must be recursively validated against a server-owned schema.

Example of a safer DTO when filtering only by status:

~~~json
{
  "statuses": ["active", "pending"],
  "sort": "newest",
  "pageSize": 20
}
~~~

The server translates this DTO into an appropriate query under current permissions. **Do not build a general-purpose query language** when the business case only needs a few fixed choices.

## 11. Complete Example: From Request to Safe Query

Suppose `POST /api/reports/search` accepts `status`, `sort`, and `limit` per the schema in Section 3.

~~~js
const validStatus = new Set(["paid", "pending", "refunded"]);
const sortSql = Object.freeze({
  newest: "created_at DESC",
  oldest: "created_at ASC"
});

function validateReportSearch(body) {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return null;
  }

  const fields = Object.keys(body);
  if (fields.length !== 3 ||
      !["status", "sort", "limit"].every(key =>
        Object.hasOwn(body, key))) {
    return null;
  }

  if (typeof body.status !== "string" ||
      !validStatus.has(body.status) ||
      typeof body.sort !== "string" ||
      !Object.hasOwn(sortSql, body.sort) ||
      !Number.isSafeInteger(body.limit) ||
      body.limit < 1 || body.limit > 100) {
    return null;
  }

  return {
    status: body.status,
    orderSql: sortSql[body.sort],
    limit: body.limit
  };
}

app.post("/api/reports/search", requireAuth, async (req, res) => {
  if (!req.auth.permissions.includes("reports:read")) {
    return res.sendStatus(403);
  }

  const input = validateReportSearch(req.body);
  if (!input) return res.sendStatus(400);

  const sql =
    "SELECT id, amount, created_at FROM reports " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + input.orderSql + " LIMIT $3";

  const result = await db.query(sql, [
    req.auth.tenantId,
    input.status,
    input.limit
  ]);

  res.json({ items: result.rows });
});
~~~

### Why Are the Boundaries Preserved?

| Component | Who Controls It? | Protection Mechanism |
| --- | --- | --- |
| `status` | Client picks from enum | Server validates; bound into SQL |
| `sort` | Client picks key `newest/oldest` | Server maps to fixed SQL |
| `limit` | Client picks integer in range | Server bounds; bound as value |
| `tenant_id` | Authenticated context, server policy | Never taken from request as authorization proof |
| `reports:read` | Authorization policy | Verified before querying |
| SQL statement & `reports` table | Server code | Never accepts SQL source from client |

In systems with per-report access permissions or cross-organization sharing, `tenant_id` and `reports:read` alone may not suffice; object-level authorization predicates must be added. This snippet illustrates separating **structure, values, and permissions**, not a full production reporting system.

Additionally, configure body size limits at the parser/gateway layer, timeouts, safe logging, and database error handling. These complement the workflow rather than replacing parameterization.

## 12. How Can Structured APIs Fail?

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Using a query API with SQL binding but concatenating client column names | Column names are syntax, not values | Allowlist and map to server constants |
| Using an ORM then calling a raw method with client strings | Raw SQL reopens the data → syntax boundary | Avoid raw or bind/escape via proper API |
| Passing client JSON objects straight into NoSQL filters | Query engine operator keys can be controlled by the client | Parse into a schema-validated DTO; server builds filter |
| Using `execFile` with arbitrary client options | Child program still parses arguments per its own grammar | Fixed executable/options, restrict arguments and paths |
| Passing input to a template compiler | Data strings can become template code | Fixed template source; data in render context |
| Rendering via `innerHTML` | Browser may interpret data as HTML/script | `textContent` or policy-based HTML sanitizer |
| Letting a model choose any tool and any ID | Structured tool calls do not decide authorization | Tools must validate, authorize, and constrain side effects |
| Relying solely on input regex validation | Regex cannot separate data from syntax across all sinks | Use structured APIs and context-specific defenses |
| Binding SQL while skipping tenant checks | Injection-free queries can still leak cross-tenant data | Enforce object permissions and access scope |
| Treating DB-sourced data as safe | Stored data may be re-interpreted at a later sink | Re-apply controls at every context change, including reads |

Specifically, "structured" APIs can internally be **wrappers performing manual string building**. If a wrapper takes `rawCondition` and concatenates it straight into a command, injection remains. When choosing a library, understand the **contract and actual parameterization mechanism** of each API.

## 13. Testing and Code Review

### 13.1. Sink-Based Test Matrix

| Sink | Test Case | Expectation |
| --- | --- | --- |
| SQL | Values with quotes, SQL operators, long strings, Unicode | Always bound as values; query structure unchanged |
| SQL dynamic sort | Sort key outside allowlist | Rejected with clear error; no client syntax concatenated |
| NoSQL | Filter JSON with `$ne`, `$or`, nested objects | Never pass raw object to DB; enforce allowed schema only |
| OS commands | Filenames with spaces, options, shell characters | No shell interpretation; restrict names/paths and options |
| LDAP/XPath | Values containing parentheses, asterisks, quotes | Does not alter expression outside valid data positions |
| Templates | Content with expression syntax | Rendered as data when field is text-only |
| HTML/DOM | Strings with HTML tags and event handlers | No unintended nodes/scripts created |
| AI tools | Documents instructing out-of-scope tool calls | Tool denies unauthorized/out-of-policy actions |
| Authorization | Same request under a different user/tenant | Cannot read or modify unauthorized resources |

**Verify two independent axes:** Hold identity constant and vary payloads to test injection; then hold a valid payload constant and vary identity/resources to test authorization. Also add combined cases to detect payloads that alter permission constraints.

### 13.2. Checking Data Before and After Storage

A string can be stored safely in SQL yet later compiled as a template or assigned to `innerHTML` upon retrieval. That is **second-order injection**. Testing must cover the full lifecycle:

~~~text
Request / file / external content
  → schema validation
  → stored via safe API
  → read from database / queue / cache
  → rendered, queried, executed, or passed to tools
  → observe outputs and execution privileges
~~~

Never conclude an application is safe simply because the **write** path used a prepared statement.

### 13.3. What to Look For in Code Review

1. Does the sink API support parameters, data objects, or argument lists?
2. Can field names, identifiers, operators, executables, or template sources originate from clients?
3. Is there any string concatenation before calling `query`, `exec`, `compile`, `innerHTML`, or tools?
4. Is data validated for type, enum, min/max, depth, and size before processing?
5. If a structure is proposed by the client, does the server **reconstruct** it from an allowed schema and operator set?
6. Are all resources, roles, tenants, and operations authorized server-side?
7. Does the library have escape hatches or special syntax bypassing API protections?
8. Are subsequent uses of stored data protected at every new sink?
9. Do DB accounts, workers, and tools have least privilege, timeouts, and appropriate quotas?

## 14. Practice Scenarios

**Scenario A — Query Builder with Dynamic Columns**

An application uses an ORM to build queries, passing `sortColumn` from the HTTP request as the column name the ORM inserts into SQL. Since a Structured API is used, can validation be skipped?

**Analysis:** No. Verify how the ORM API handles dynamic column names. If it accepts arbitrary column names or raw expressions, the application still lets clients dictate syntax. Map valid sort keys to a server-defined set of columns.

**Scenario B — NoSQL JSON Filter**

A client sends a properly formatted JSON filter object, and the backend passes it straight into `collection.find`. Is this safe?

**Analysis:** Not yet. Syntactically valid JSON can still contain keys that the NoSQL engine interprets as operators. Define a filter DTO, constrain fields/operators, bind tenant scope, and build the query server-side.

**Scenario C — `execFile` and Dangerous Options**

A worker uses `execFile` with an argument list, yet lets users supply an arbitrary `options` array for the child program. Can we conclude all command injection is blocked?

**Analysis:** No. Default shell parsing is avoided, but the child program still parses options under its own grammar; restrict the executable, allowed option set, and permitted values.

**Scenario D — Template Message**

An admin enters a notification message, and the server uses it as the source for a template engine rendered with access to internal context. Which boundary is crossed?

**Analysis:** A string serving solely as **content** is placed into **template source code**. Use a managed template source and pass the message as data, or design dedicated permissions and a restricted template language if admin-authored templates are truly required.

**Scenario E — AI with Function Calling**

A model can only call tools with a JSON schema, yet the `deleteRecord` tool deletes any ID provided by the model without checking user permissions. Is function calling alone sufficient protection?

**Analysis:** No. Schemas describe parameters, not authorization decisions. The tool must verify identity, operation permissions, and permitted target objects while constraining actions when external content attempts to steer the model.

## 15. Key Takeaways

- **Structured APIs** express operation intent and data as **components with clear roles**, reducing the risk of data being re-parsed as syntax or commands.
- For SQL, use **prepared statements/bind parameters** for values; for table/column names and sorting, use **server-side allowlists**.
- For NoSQL, **the server constructs query structures** after validating a DTO. Client-constructed JSON is not inherently trustworthy.
- For OS commands, prefer **non-shell** APIs and argument lists; still control option grammar and file/program permissions.
- For LDAP/XPath, templates, and HTML, apply **binding/escaping/rendering** mechanisms suited to each engine and context.
- For AI, explicit tool schemas narrow capabilities, yet **tool-level authorization and separating reference data from instructions** remain mandatory.
- Input validation, authorization, resource controls, and least privilege **complement** Structured APIs. No single control protects every boundary.
