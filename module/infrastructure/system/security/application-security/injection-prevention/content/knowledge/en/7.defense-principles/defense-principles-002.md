# Use Safe APIs: Prefer Interfaces That Separate Data from Execution Syntax

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the principle of **using safe APIs** in injection prevention and identify where untrusted data can be interpreted as commands, queries, or code.
2. Choose appropriate APIs for SQL, NoSQL, OS commands, LDAP/XPath, templates, HTML/DOM, URLs, and AI tools.
3. Distinguish **using a safe API** from merely checking strings, ad-hoc escaping, or static type declarations.
4. Handle dynamic components that cannot be parameterized using server-controlled lists of choices.
5. Combine validation, canonicalization, authentication, authorization, least privilege, and testing with safe APIs to reduce risk comprehensively.
6. Evaluate code and spot cases where seemingly safe APIs are misused.

## 1. Principle: Let the API take responsibility for structure

**Injection** vulnerabilities arise when untrusted data crosses a boundary and is accepted by an interpreter as **control syntax**. In real-world applications, data may come from forms, query strings, HTTP headers, mobile apps, webhooks, imported files, databases, logs, or outputs returned by external tools.

Example illustrating the wrong approach:

```js
// UNSAFE: the value from the request becomes part of the SQL statement.
const sql = "SELECT id FROM users WHERE email = '" + req.body.email + "'";
const result = await db.query(sql);
```

The `email` value is concatenated into the same string as SQL operators. If the sender inserts quotes or query syntax, the system may execute a different SQL statement than intended.

When **using a safe API**, the developer supplies the operation's structure using trusted code and passes input as **values**:

```js
// PostgreSQL node-postgres: $1 is a placeholder for a value.
const result = await db.query(
  "SELECT id FROM users WHERE email = $1",
  [req.body.email]
);
```

The driver transmits the value as a parameter according to the database protocol instead of concatenating it into the SQL grammar. Even if `email` contains special characters, it is still processed solely as data at the parameter position.

The principle can be stated as: **let a library or runtime designed for that context manage the syntax; pass untrusted data only into positions defined by the API as data**.

This also applies outside SQL: `textContent` for inserting text into the DOM, an argument list when spawning a process without a shell, a URL builder for query parameters, data variables in templates, or a query builder controlling filter structure.

### A Safe API does not mean a "function named safe"

An API named `query`, `execute`, `render`, `eval`, or `parse` may accept a **program string** rather than a data string. For example, `db.query(sqlText)` executes the entire `sqlText`; if `sqlText` already has input concatenated into it, the driver cannot automatically tell which parts should be treated as parameters. Similarly, passing a user string to a template compiler or `innerHTML` still grants the data the ability to be interpreted.

Evaluate an API by its **execution contract and how data is passed**, rather than its function name or whether it has static type annotations.

## 2. Identify the sink before choosing an API

A **sink** is where data is ultimately interpreted or produces an effect: database, shell, template engine, browser, filesystem, URL router, LLM tool, etc. Each sink has its own grammar and protective APIs.

```mermaid
flowchart LR
  U["Untrusted source"] --> P["Parse / check types, schema"]
  P --> N["Verified domain values"]
  N --> A["Authentication / authorization / business logic"]
  A --> S["Context-appropriate safe API"]
  S --> X["SQL / NoSQL / OS / DOM / template / AI"]
```

| Sink | Pattern prone to injection | Recommended API or design |
| --- | --- | --- |
| SQL | Concatenating data into SQL strings | Prepared statements, placeholders, and bind values; allowlist for identifiers |
| NoSQL | Passing raw `req.body` as a filter/update | Build structured filters/updates from a schema and server-permitted operators |
| OS command | `exec("tool " + input)` | Library APIs; or fixed executable and argument list with shell disabled |
| LDAP/XPath | Concatenating strings into filters/expressions | Builders or variable binding; grammar-accurate escaping if builders are unavailable |
| Template | Compiling input strings as template source | Server-controlled templates; input as data variables; autoescaping |
| HTML/DOM | Concatenating strings into `innerHTML` | `textContent`, `createTextNode`, DOM APIs, or contextual output encoding |
| URL / redirect | Concatenating query/host/path or trusting client target URLs | URL parser/builder, origin allowlists, redirect/SSRF policies |
| Filesystem | Using client filenames/paths to open files | Server-assigned resource IDs and storage keys; scoped file APIs |
| LLM / agent | Mixing untrusted documents into privileged instructions | Source separation, schema-validated tools, authorization checks outside the model |

An "already encoded" input format does not automatically protect a sink. URL decoding can turn `%27` into a quote; JSON parsing can turn an object into a query condition; HTML escaping cannot protect a shell. Therefore, **there is no single `sanitize()` function that works safely for every point of use**.

## 3. Use prepared statements for SQL

### 3.1. Pass parameters for values

Suppose an API filters orders by user and status. Keep the SQL structure fixed and place values in placeholders:

```js
// req.auth.userId is set on the server by authentication middleware.
// status has been verified to be "pending", "paid", or "cancelled".
const result = await db.query(
  "SELECT id, total_cents FROM orders " +
    "WHERE owner_id = $1 AND status = $2 LIMIT $3",
  [req.auth.userId, status, 50]
);
```

`$1`, `$2`, and `$3` are placeholders per PostgreSQL's interface. Other drivers may use `?`, named parameters, or different syntax; consult the specific driver documentation. Do not write your own "escape SQL quotes" function in place of parameterization.

Parameterization **prevents data from altering SQL syntax**, but does not enforce access control on its own. In the example, `owner_id` must come from a verified session and resource authorization checks; the client must never declare `ownerId` and request a query.

### 3.2. Identifiers and ORDER BY are syntax, not values

Standard SQL placeholders **cannot** be used in place of table names, column names, `ASC`/`DESC`, or an `ORDER BY` expression. If the client sends `sort=newest`, map it to a fixed server-controlled choice:

```js
const sortExpressions = Object.freeze({
  newest: "created_at DESC",
  oldest: "created_at ASC",
  amount: "total_cents DESC"
});

const sortKey = req.query.sort;
if (
  typeof sortKey !== "string" ||
  !Object.prototype.hasOwnProperty.call(sortExpressions, sortKey)
) {
  return res.status(400).json({ code: "INVALID_SORT" });
}

const query =
  "SELECT id, total_cents FROM orders WHERE owner_id = $1 " +
  "ORDER BY " + sortExpressions[sortKey] + " LIMIT $2";
const result = await db.query(query, [req.auth.userId, 50]);
```

The string concatenation in `ORDER BY` is safe under this design because **the concatenated value can only be one of three hardcoded server constants**. The client cannot pass an arbitrary SQL fragment across the boundary. For dynamic table/column names, use similar mappings or driver-provided identifier-quoting APIs while still restricting to a list of valid names.

### 3.3. ORMs and query builders have dangerous "escape hatches"

Query builders and ORMs usually support value binding and structured expressions. However, many libraries also expose `raw()`, `literal()`, SQL template strings, text queries, or options that accept column names directly. These APIs are useful for developers but can break safety if input flows from a request.

During review, verify **whether the specific API binds values or inserts raw strings**, especially in dynamic conditions, `ORDER BY`, advanced filters, and handwritten queries. A TypeScript `string` type or a class named `SafeQuery` does not replace verifying how the query is compiled.

## 4. Use structured query-building APIs for NoSQL

MongoDB and many NoSQL systems represent filters as objects. If a field meant to be a string can be sent as an object by the client, that structure can carry query operators:

```js
// UNSAFE: username could be an object.
const account = await users.findOne({
  username: req.body.username
});
```

Test payload:

```json
{
  "username": { "$ne": null }
}
```

If the driver interprets the `$ne` object as an operator, the query no longer searches for an exact username string. Check types and rebuild the filter exclusively from accepted fields:

```js
const username = req.body?.username;
if (
  typeof username !== "string" ||
  username.length < 1 ||
  username.length > 64
) {
  return res.status(400).json({ code: "INVALID_USERNAME" });
}

const account = await users.findOne({ username });
```

For APIs supporting multiple filters, create a **restricted query language** from enums and valid fields—such as `status=active` or `createdAfter=...`; the server selects operators like `$eq` or `$gte` and constructs the query object itself. Do not pass raw client JSON into `find`, `updateOne`, or `aggregate`; nor allow clients to decide update operators or privileged field names.

Object schema validation also helps prevent **mass assignment**, though authorization must still govern which attributes the caller can view or modify.

## 5. Use process APIs instead of shell commands

OS commands have two layers of syntax to distinguish:

1. **The shell** interprets `;`, `|`, `&&`, `$()`, redirects, and other control characters.
2. **The target program** parses its own argument list, options, paths, and configuration files.

Dangerous code:

```js
// Unsafe: input is concatenated into a shell-parsed command.
exec("reporter --type " + req.query.type);
```

A safer approach selects the report type via an allowlist and invokes the process without a shell:

```js
import { spawn } from "node:child_process";

const allowed = new Set(["daily", "weekly", "monthly"]);
const type = req.query.type;
if (typeof type !== "string" || !allowed.has(type)) {
  return res.status(400).json({ code: "INVALID_REPORT_TYPE" });
}

const child = spawn(
  "/opt/app/bin/reporter",
  ["--type", type],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] }
);

// Real applications must manage errors, timeouts, exit codes,
// output size, and resource limits.
```

`shell: false` eliminates shell interpretation in this example; it **does not automatically prove every argument is harmless**. A utility may interpret a string starting with `-` as an option, an argument as a path, or a subcommand with elevated privileges. Restrict the executable, operations, and argument formats per contract; prefer library APIs whenever possible, run processes with least privilege, and enforce appropriate file/network policies.

## 6. LDAP, XPath, and templates require grammar-specific APIs

### 6.1. LDAP and XPath

Two examples prone to injection:

```text
# UNSAFE: the right-hand side comes from the client.
LDAP filter = "(uid=" + username + ")"
XPath       = "//account[name='" + username + "']"
```

In LDAP filters and XPath, special characters have meanings **different from SQL or HTML**. If the library provides a builder, expression object, or variable binding, use that interface to pass values. If building a filter string is unavoidable, use an escaping function matching the exact grammar (such as RFC 4515 LDAP filter escaping rules) provided by a trusted library.

LDAP attribute names, XPath paths, and search operators should be chosen from application constants. Properly escaping literals is not enough if the client can still alter the **entire expression**.

### 6.2. Template engines

Distinguish **template source** from **data variables**:

```text
UNSAFE:
  compileTemplate(untrustedText)  // client can enter template syntax

PREFER:
  renderTemplate("receipt", { note: untrustedText })
  // "receipt" is a system-managed template;
  // note is solely data, and the renderer escapes appropriately.
```

This is pseudocode illustrating design rather than a specific library. Verify whether the engine performs autoescaping, how it handles HTML attributes/URLs/JavaScript, and whether it allows helper calls or object access. If the business allows users to author templates themselves, treat it as an **executable language** requiring feature restrictions and an isolated execution environment.

## 7. Use DOM APIs and output encoding to prevent XSS

A valid `string` can still contain HTML. If an application renders a comment into an admin page using `innerHTML`, the browser parses the string as markup:

```js
// UNSAFE if comment comes from a user.
container.innerHTML = "<p>" + comment + "</p>";

// Safe for displaying plain text.
const p = document.createElement("p");
p.textContent = comment;
container.appendChild(p);
```

`textContent` is an API for **text nodes**; the browser does not interpret the string as HTML. For server-rendered HTML applications, use templates with contextual autoescaping. When limited user-entered HTML must be allowed, use a proper HTML sanitizer configured with an allowlist of safe tags and attributes before inserting into the DOM.

**Output encoding depends on context**. Encoding for HTML text differs from HTML attributes, JavaScript strings, CSS, or URLs. You cannot apply HTML escaping once and insert the result everywhere. Avoid dangerous locations like inline JavaScript, `on*` handlers, and unnecessary dynamic CSS/URLs.

For logs, headers, or search results displayed on dashboards, apply safe text rendering/encoding as well. If a string is fetched from a database, being in the database does not make it trusted data.

## 8. URLs and filesystems: builders and identifiers instead of path strings

### 8.1. URL builders

When adding query parameters to a URL, use `URL` and `URLSearchParams`:

```js
const url = new URL("/search", "https://app.example.test");
url.searchParams.set("q", searchTerm);
url.searchParams.set("page", "1");
const href = url.toString();
```

A `searchTerm` containing `&`, `?`, or `#` is still encoded as **parameter data**. However, a URL builder only handles URL structure: it does not automatically prevent **open redirect** or **SSRF** when the client picks the target URL.

If an API must fetch data from a URL, parse and check the scheme, host, port, resolved network address, redirects, and allowed destination list; apply network egress restrictions and handle DNS rebinding according to your threat model. For intra-site redirects, prefer internal IDs/routes or verified origin lists.

### 8.2. File access APIs

Avoid concatenating client-sent filenames into system paths:

```js
// UNSAFE: vulnerable to directory traversal.
const path = "/srv/downloads/" + req.query.file;
```

A better design takes a `documentId`, checks its format and permissions, and looks up a server-assigned `storage_key`:

```js
const doc = await db.query(
  "SELECT storage_key FROM documents " +
    "WHERE id = $1 AND owner_id = $2",
  [validatedDocumentId, req.auth.userId]
);

if (doc.rowCount === 0) {
  return res.sendStatus(404);
}

const file = await fileStore.openByKey(doc.rows[0].storage_key);
```

`fileStore` is an illustrative component; real applications must handle streams, access errors, content types, and size limits. If user-chosen paths must be processed, use filesystem APIs to verify directory boundaries, symlinks, and concurrent modifications; a string check like `path.startsWith(base)` is usually insufficient.

## 9. LLMs and AI tools: structured inputs still require permission controls

Prompt injection is likewise a situation where untrusted data tries to become **control instructions**. A web page, document, email, log, or tool output can contain content telling the model to ignore instructions and invoke tools to read sensitive data.

Role-separated message APIs, tool/function schemas, and typed parameters help structure interactions, but cannot guarantee the model will never be influenced by commands embedded in data. Defense must add:

- Supply external documents in **clearly attributed data sections**, never mixing them into privileged instructions.
- Limit the tool list and resource scope to the user's task.
- Validate parameter schemas **and authorization in the tool execution service**, even when the call originates from the model.
- Independently verify sensitive actions, preventing document content from driving transactions or leaking secrets.
- Record structured provenance and execution outcomes while limiting sensitive information in logs.

For example, a `getInvoice(invoiceId: string)` tool with a valid schema must still verify that the calling user is authorized to view that invoice. **A properly typed ID does not prove permission.**

## 10. Combining safe APIs with boundary controls

Choosing the right API at the sink is central, yet data must be prepared and checked before arriving there:

1. **Parse with trusted parsers:** choose appropriate JSON, form, URL, XML, or file parsers; limit body size, depth, and element counts.
2. **Canonicalize intentionally:** determine where URL decoding, Unicode normalization, or path canonicalization occurs; avoid decoding multiple times or validating one representation while using another.
3. **Validate schema/type/range:** reject objects where strings are expected, unsafe numbers, extra fields, out-of-list enums, and overly long data.
4. **Authenticate and authorize:** obtain identity/role/tenant from a verified session or infrastructure source, and check permissions per resource and operation.
5. **Call context-appropriate safe APIs:** SQL parameters, query builders without raw objects, shell-free process args, DOM text, URL builders, template data, or file APIs.
6. **Apply privilege limits and observability:** least-privilege service accounts, rate limits, timeouts, structured logging, and secret redaction.
7. **Check outputs:** return errors without exposing SQL/stack traces; when reflecting data into HTML/response headers/URLs, use corresponding APIs and encodings.

One protective layer does not replace another. Validation may reject an unfamiliar `sort`, yet cannot prevent injection if a search string is concatenated into SQL. Parameterization stops SQL injection, yet cannot stop querying another user's data when authorization is missing. DOM `textContent` avoids HTML interpretation, yet does not prove a target URL is safe.

### Combined example in an order search API

```js
// Express + PostgreSQL example; requireAuth is implemented by the system.
app.get("/api/orders", requireAuth, async (req, res, next) => {
  const rawStatus = req.query.status;
  const rawSort = req.query.sort;
  const allowedStatus = new Set(["pending", "paid", "cancelled"]);
  const sortSql = {
    newest: "created_at DESC",
    oldest: "created_at ASC"
  };

  if (
    typeof rawStatus !== "string" ||
    !allowedStatus.has(rawStatus) ||
    typeof rawSort !== "string" ||
    !Object.prototype.hasOwnProperty.call(sortSql, rawSort)
  ) {
    return res.status(400).json({ code: "INVALID_FILTER" });
  }

  try {
    const sql =
      "SELECT id, total_cents FROM orders " +
      "WHERE owner_id = $1 AND status = $2 " +
      "ORDER BY " + sortSql[rawSort] + " LIMIT $3";
    const rows = await db.query(
      sql,
      [req.auth.userId, rawStatus, 50]
    );
    return res.json(rows.rows);
  } catch (error) {
    return next(error);
  }
});
```

In this example, `status` and `sort` are checked as enums; `sort` selects only a fixed expression; `status` and `owner_id` are bind values; and `owner_id` originates from the authenticated identity. `requireAuth` and `db` are assumed components whose implementation code is omitted to focus on the principle. Real systems still require parser error handling, rate limiting, and granular authorization policies.

## 11. Misconceptions to avoid

| Misconception | Why it is wrong | How to handle it |
| --- | --- | --- |
| "Checked with regex, so SQL concatenation is safe" | Domain-valid strings can still pose risks at the sink | Use prepared statements for values |
| "Every SQL query can be fully parameterized" | Placeholders cannot replace identifiers, operators, or sort orders | Allowlist column names/expressions; bind values separately |
| "ORMs automatically eliminate all injection" | Raw/literal APIs can still insert syntax | Audit raw paths and dynamic queries |
| "Calling `spawn` is enough" | The target program still parses options and paths | Allowlist functionality; restrict args and privileges |
| "`escapeHtml` works for shell/LDAP/XPath" | Each sink has a different grammar | Use builders/encoding specific to the context |
| "Code written in TypeScript is safe" | Static types do not check requests at runtime | Perform runtime validation from `unknown` |
| "Strings from the database are trusted" | Data may have come from a user earlier | Escape at render time and protect per sink |
| "AI tools with JSON schemas are immune to prompt injection" | Models can still issue well-typed calls exceeding permissions | Enforce authorization inside the tool service |
| "Safe APIs protect all business permissions" | APIs protect syntax; they do not know whether a user may view an order | Enforce object- and action-level authorization |

A code review signal to watch for is input concatenated into strings used as programs: `"... " + req.body...`, `eval`, `exec`, `innerHTML`, `raw`, `renderFromString`, file paths, or target URLs. Not every string concatenation is wrong; check whether the string **is used as data or interpreted as privileged syntax**.

## 12. Testing strategy for safe APIs

Testing should happen at the API boundary by sending requests directly rather than only through a web/mobile UI. Inspect outcomes at the sink and actual data, not just HTTP status codes.

| Scenario | Test input | What to prove |
| --- | --- | --- |
| SQL quotes | Search string containing `' OR '1'='1` | Does not alter query logic; value is bound |
| Dynamic sort column | `sort` outside enum | Not inserted as an SQL fragment; rejected |
| NoSQL object | `{"username":{"$ne":null}}` | Wrong type rejected before querying |
| Mass update | Adding `isAdmin`, `ownerId` to JSON | Unauthorized attributes are not updated |
| Shell characters | Values containing `;`, `&&`, or unallowed options | Does not become an executed command/option |
| LDAP/XPath expressions | Strings containing filter syntax characters | Treated as literals or rejected by schema |
| Template source | Data containing template syntax | Not compiled as user-defined template |
| HTML | `<img src=x onerror=...>` | Rendered as text or passed through policy-compliant sanitizer |
| Target URL | Unknown host, redirect to internal network | Does not fetch/redirect outside allowed destinations |
| Path traversal | `../`, encoded slashes, or absolute paths | Does not open files outside permitted scope |
| Access permissions | Valid ID belonging to another user | Server denies even though data is well-typed |
| AI tool | Schema-valid tool call requesting unauthorized resource | Service checks permissions and rejects |

Useful questions during code review:

- Where does external input enter, is it parsed/validated at runtime, and are resource limits enforced?
- Does input pass through **any** raw SQL, shell string, template source, HTML sink, or manually concatenated URL builder?
- For dynamic structural parts, is the list of choices declared in server code?
- Does the driver genuinely bind values, or merely interpolate strings into a complete command?
- If data is modified, replayed, or sent outside the official client, does authorization still hold?
- Are outputs returned by libraries escaped/encoded when passed to another sink?

Integration test suites can inspect parameters passed to mocked drivers/processes or examine queries/audits in a test environment to confirm data is not interpreted as commands. With fuzzing or property-based testing, generate values at type, length, and special-character boundaries; prioritize verifying validation steps and places where consumers might interpret data differently.

## 13. Case study exercise: CSV report export

An API receives JSON:

```json
{
  "tenantId": "tenant-other",
  "sort": "created_at DESC",
  "format": "csv",
  "fileName": "../monthly",
  "email": "person@example.test"
}
```

Current code uses `tenantId` as a query filter, concatenates `sort` into SQL, calls `exec("reporter --format " + format)`, writes output to `/srv/reports/` plus `fileName`, and emails a download link constructed from the HTTP `Host` header.

**Task:** Identify at least five risky data-usage boundaries and fix how the APIs are used.

**Suggested solution:**

1. Obtain the authorized tenant from the authenticated session or verify permissions for the user-selected tenant; never treat a self-declared `tenantId` as a source of authority.
2. Query SQL using placeholders for values; make `sort` an enum like `newest|oldest` mapped to fixed server-side expressions.
3. Make `format` an enum, preferring a CSV export library; if an external program is necessary, invoke a fixed executable with separate arguments and `shell: false`, timeouts, and privilege limits.
4. Use a server-generated storage key instead of a direct path from `fileName`; check download permissions and protect against traversal and symlinks.
5. Build the download link from a configured public origin or verified domain using a URL builder; never trust an arbitrary `Host` header.
6. Validate email type, format, and length before sending; if the value is inserted into an HTML email or response header, escape/encode for the exact context.
7. If the CSV contains user-entered data and will be opened in a spreadsheet application, apply **CSV/formula injection** defenses when exporting cells that could be interpreted as formulas; a CSV writer library only formats delimiters and does not guarantee cells are safe when opened in spreadsheet software.

## Remember

**Using safe APIs is the principle of placing a boundary between data and syntax right at the point of execution.** Prepared statements for SQL, schema-enforced query objects for NoSQL, shell-free process APIs, grammar-accurate builders/escaping for LDAP/XPath, fixed templates, DOM text, URL builders, and identifier-based file APIs all reduce the chance that untrusted data is interpreted as commands. Exact usage must match each library's contract. Combine data validation, authorization, intentional canonicalization, least privilege, output encoding, and testing to maintain this boundary from intake through final use.
