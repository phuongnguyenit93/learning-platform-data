# Path Parameter: Untrusted Data Source in Injection Prevention

> **Chapter:** Untrusted Data Sources  
> **Lesson:** Path Parameter  
> **Module Scope:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — understanding injection vulnerabilities when untrusted data is interpreted as commands, queries, or execution syntax. Content covers SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defense.

## Learning Objectives

After this lesson, learners can:

1. Recognize a **path parameter** in an HTTP URL and distinguish it from query parameters, request bodies, or file paths.
2. Explain why values extracted by a router remain **untrusted data**, even when type constraints or gateway checks exist.
3. Trace the value flow through decoding, validation, authorization, and **sinks** that may interpret data as commands, queries, HTML, or instructions.
4. Apply context-appropriate preventive controls for SQL/NoSQL, files, shell, LDAP, XPath, templates, DOM/XSS, and AI/LLM.
5. Build security tests accounting for percent encoding, route matching, consistency between proxy and backend, second-order injection, and object protection.

## 1. What Is a Path Parameter?

A **path parameter** is a variable value segment in the URL path extracted according to an application's route pattern. Example:

```http
GET /api/users/42/orders/105 HTTP/1.1
Host: example.test
```

With the route `/api/users/{userId}/orders/{orderId}`, the application receives `userId = "42"` and `orderId = "105"`. Both values are **determined by the HTTP client**, even though the router names the variables according to rules in the source code.

| Request component | Example | Characteristic |
|---|---|---|
| Static route | `/api/users` | Portion of the URL declared by the application |
| **Path parameter** | `/api/users/42`, route `/api/users/{id}` | Data located in a path segment matching a route variable |
| Query parameter | `/api/users?sort=name` | Data located after `?` |
| Header | `X-Request-ID: abc123` | Data in an HTTP header |
| Body | `{"userId":42}` | Data converted by a body parser into application types |
| Cookie | `session=...` | Data sent via the Cookie header and its own authentication mechanism |

**Do not confuse a path parameter with a filesystem path.** A route `/files/{documentId}` may accept an ID to look up a document in a database; only when code uses the value as a filename or file path do filesystem path traversal issues arise.

Path parameters are no more trustworthy than query strings or request bodies. Senders can craft HTTP requests directly, alter URLs via scripts, use custom clients, or call endpoints in ways that bypass the application's web UI. Browser-side validation does not protect this API.

## 2. Trust Boundaries and Where Data Changes Meaning

Typical processing flow:

```text
HTTP Sender
     |
     | GET /api/reports/quarterly
     v
Reverse proxy / CDN / API gateway
     | May decode, normalize, or rewrite URL
     v
Web server / router
     | reportKey = "quarterly"
     v
Controller → validation → authorization
     |
     v
Service / repository / helper
     |
     +--> SQL / NoSQL query
     +--> filesystem / OS process
     +--> LDAP / XPath / template engine
     +--> HTML / DOM
     +--> LLM prompt / tool invocation
```

A **source** is where data can be influenced by an untrusted party. A **sink** is the point where data is passed into a query language, shell, parser, template, or action-deciding environment. A path parameter itself is not a vulnerability; a flaw occurs if the application allows that value to **alter syntax or instructions** beyond its permitted role as data.

Control layers address different questions:

- **Routing:** which endpoint does the request match; which values are extracted?
- **Validation:** does the value match the type, length, structure, bounds, and business rules?
- **Authorization:** does the caller have permission to access the object with this ID or perform this action?
- **Safety at the sink:** is the data bound as a value, placed in structured arguments, contextually encoded, or separated from instructions?
- **Impact limitation:** do the DB/process/agent run with least privilege and resource limits during processing?

For example, `GET /api/invoices/471` might receive a completely valid ID, yet the caller is not permitted to view invoice 471; that is an object-level authorization flaw (IDOR/BOLA), not injection. Conversely, the same endpoint could suffer from SQL injection if the application concatenates the raw ID into SQL. Both issues can coexist and must be addressed at their respective layers.

## 3. How Frameworks Extract Path Parameters

### Express

```javascript
app.get("/api/users/:userId", (req, res) => {
  const userId = req.params.userId;
  res.json({ userId });
});
```

`req.params.userId` is data from the URL, controlled by the sender. The router may have percent-decoded the path portion according to framework-specific rules. Do not assume the received value is identical to the original raw octet string.

### FastAPI

```python
from fastapi import FastAPI

app = FastAPI()

@app.get("/api/users/{user_id}")
def get_user(user_id: int):
    return {"user_id": user_id}
```

Declaring `user_id: int` causes the framework to reject values that cannot be converted to an integer. This is **type validation**; it neither proves the caller is allowed to view the corresponding user nor fixes unsafe SQL concatenation downstream.

### Wildcards and Multi-Segment Routes

Routes like `/orgs/{orgId}/repos/{repoId}` have multiple independent parameters. A *catch-all* or wildcard route such as `/assets/{filePath...}` (syntax varies by framework) can capture multiple segments, including `/` separators. If the application directly uses this parameter as a filename, query, or command, the risk can exceed that of a single ID.

Route matching must be unambiguous with `/users/new` and `/users/{id}`. In some systems, `new` can be captured as an ID if the router prioritizes the variable pattern. This flaw mainly relates to routing/functional contracts, though it can affect downstream authorization checks or sink controls.

## 4. Percent Encoding, Normalization, and Discrepancies Between Layers

An HTTP path can contain percent-encoded characters. For example, `%2F` can be decoded into `/`, `%2E` into `.`, `%25` into `%`; Unicode is typically encoded into UTF-8 octets and then percent-encoded. However, **proxies, WAFs, routers, and frameworks do not necessarily interpret these forms identically**.

| Representation in URL | What to check |
|---|---|
| `/files/report-2026` | Normal value; does it conform to the identifier contract? |
| `/files/a%20b` | After decoding may become `a b`; are spaces allowed in identifiers? |
| `/files/%2E%2E` | May become `..`; if used as a folder name, risks traversal |
| `/files/a%2Fb` | Encoded slash may be blocked, preserved, or alter segment splitting |
| `/files/%252E%252E` | Differing multi-layer decoding may produce unexpected dot segments |
| `/files/%00` | NUL values or unusual octets may be rejected/interpreted differently across layers |
| `/files/%C3%A9` | Requires explicit UTF-8 and Unicode normalization rules |
| `/files/a;b` | Some stacks treat `;` under matrix parameter rules or split components differently |

**Canonicalization** is the process of converting multiple representations into a standard form for comparison/decision-making. There is no magic mantra like "decode exactly once" that guarantees safety for every stack. One must determine precisely which layer decodes and normalizes, which layer matches routes and checks permissions, and which layer consumes the value at the sink. Avoid unintended repeated decoding in controllers: a value that passed validation in encoded form can reveal special characters after a later decode.

Questions to verify in real systems:

1. Does the gateway rewrite URLs, strip dot segments, or decode encoded slashes before forwarding?
2. Do the WAF and backend share the same normalized request target when enforcing access checks?
3. Does the framework return decoded path parameters or raw ones? Does it depend on configuration or version?
4. How are invalid Unicode or UTF-8 values handled?
5. If multiple equivalent representations of the same ID exist, do cache keys and authorization agree?

For endpoints affecting file paths or access permissions, **rejecting ambiguous representations** is reasonable when consistent semantics cannot be established. Never let one layer check object A while the next layer reads object B.

## 5. SQL Injection: IDs in the Path Must Still Be Bound

Consider `GET /api/products/125`. The following Express code constructs the query improperly:

```javascript
app.get("/api/products/:productId", async (req, res) => {
  const sql = "SELECT id, name FROM products WHERE id = " +
              req.params.productId;
  const result = await db.query(sql);
  return res.json(result.rows);
});
```

Because `productId` is a client-controlled string, the application is placing it into **SQL syntax**. The risk lies not in the value belonging to the URL path, but in string concatenation before `db.query()`.

Fix using contract validation and parameter binding:

```javascript
app.get("/api/products/:productId", async (req, res) => {
  const productId = req.params.productId;

  // Example: ID is a positive decimal number up to 9 digits.
  if (!/^[1-9][0-9]{0,8}$/.test(productId)) {
    return res.status(400).json({ error: "Invalid product ID" });
  }

  const result = await db.query(
    "SELECT id, name FROM products WHERE id = $1",
    [productId] // PostgreSQL-style placeholder with pg driver.
  );

  if (result.rows.length === 0) {
    return res.sendStatus(404);
  }
  return res.json(result.rows[0]);
});
```

Here, validation confirms the ID is valid for the API, while `$1` passes the value to the driver as **data**. Binding syntax must follow the specific database/driver; do not concatenate strings as in the previous approach.

**User- or tenant-owned objects:** queries must include authorization conditions from the authenticated identity. Example:

```javascript
const result = await db.query(
  "SELECT id, owner_id, title FROM documents " +
  "WHERE id = $1 AND owner_id = $2",
  [documentId, req.user.id]
);
```

Validating the ID alone or using UUIDs does not automatically grant permission to the caller. Permissions must be checked on the specific resource, even when the endpoint has no injection flaw.

### When a Path Parameter Specifies a Column or Table Name

An API like `/api/reports/{sortKey}` may allow choosing sort order. Placeholders cannot substitute for SQL identifiers in many drivers, so use a **mapping from valid keys to internal constants**:

```javascript
const SORT_COLUMNS = Object.freeze({
  name: "display_name",
  created: "created_at"
});

const sortKey = req.params.sortKey;
const column = Object.prototype.hasOwnProperty.call(
  SORT_COLUMNS, sortKey
) ? SORT_COLUMNS[sortKey] : undefined;

if (!column) {
  return res.status(400).json({ error: "Unsupported sort key" });
}

const sql = "SELECT id, display_name FROM customers ORDER BY " + column;
// column comes from an application constant, not the raw path param.
```

Values in `WHERE` must still be bound separately. Table/column names, sort directions, operators, or function names should be selected via enum/allowlist while keeping a known query structure.

## 6. NoSQL Injection: Do Not Let the URL Define Filters

Path parameters are usually strings, but applications may parse them into JSON or expressions. Example:

```javascript
// Dangerous if filterJson comes from the API caller.
const filter = JSON.parse(req.params.filterJson);
const account = await db.collection("accounts").findOne(filter);
```

Here, the client can control the **filter structure and operators**, rather than merely specifying a username value. If the feature searches by name, check the type and let the server construct the filter:

```javascript
const username = req.params.username;

if (typeof username !== "string" ||
    username.length < 1 || username.length > 80) {
  return res.sendStatus(400);
}

const account = await db.collection("accounts").findOne({
  username: username
});
```

Do not automatically conclude "a path param is just a string, so NoSQL injection is impossible." The risk emerges when code turns it into a filter object, pipeline, operator, or externally controlled expression. If advanced filtering is needed, use a constrained DSL structure, a schema with permitted operators, and compile from the validated representation into a server-managed query.

## 7. Path Traversal When a Path Parameter Is Used as a Filename

Path traversal is a closely related risk: input causes the application to access a **file path outside the intended scope**. It is not always classified in the same category as SQL injection, yet shares the same boundary issue: external data participates in defining resource location and structure.

Unsafe example:

```python
from pathlib import Path

BASE = Path("/srv/app/reports")

def load_report_unsafe(report_name: str) -> bytes:
    return (BASE / report_name).read_bytes()
```

A route capturing multiple segments or a differing decode/normalize step across layers can allow `report_name` to contain `..` or path separators, causing the opened file to lie outside the intended directory.

**Prefer designs using identifiers instead of paths.** When the document list is fixed:

```python
from pathlib import Path

BASE = Path("/srv/app/public-reports")
REPORT_FILES = {
    "annual-2025": "annual-2025.pdf",
    "annual-2026": "annual-2026.pdf",
}

def load_report(report_key: str) -> bytes:
    filename = REPORT_FILES.get(report_key)
    if filename is None:
        raise LookupError("Unknown report")
    return (BASE / filename).read_bytes()
```

For dynamic documents, use the ID to look up in the DB, **check permissions**, and retrieve a server-issued storage key rather than an arbitrary filename from the URL. If business requirements strictly demand subpaths, canonicalize, verify containment after resolution, handle symlinks, and restrict file operations. String prefix checks are insufficient; even checking `resolve()` before opening a file can suffer from symlink races if an untrusted party can modify the directory tree. On supported platforms, use directory-handle-based APIs with no-symlink flags or isolated storage mechanisms.

For uploads/downloads, also check content type, write permissions, file overwriting, and response policies; do not rely on a URL having only "one segment" to conclude traversal is impossible.

## 8. OS Command Injection and Argument Injection

Legacy applications sometimes use a `/api/tools/lookup/{name}` route to invoke a search utility:

```python
import os

def lookup_unsafe(name: str):
    return os.system("grep " + name + " /srv/app/data/users.txt")
```

Here `name` content is concatenated into a shell string. After URL decoding, characters meaningful to the shell can become command operators. Use an API taking an executable and an argument list:

```python
import subprocess

def lookup(name: str):
    if not isinstance(name, str) or len(name) > 80:
        raise ValueError("Invalid name")

    return subprocess.run(
        ["/usr/bin/grep", "-F", "--", name, "/srv/app/data/users.txt"],
        shell=False,
        capture_output=True,
        text=True,
        timeout=5,
        check=False
    )
```

`shell=False` and an argument list prevent the shell from interpreting user-controlled strings. `-F` searches for a fixed string; `--` ends `grep`'s options section. For other utilities, verify whether they support this convention; **argument/option injection** can still occur if the target program treats data starting with `-` as a flag or has a special argument language.

In practice, prefer library APIs when available. If invoking a process is unavoidable, keep the executable name, options, and resource paths controlled by the server; set timeouts, resource limits, and run with least privilege.

## 9. LDAP and XPath Injection from Path Parameters

An enterprise API might use `/directory/users/{uid}` to look up an LDAP account, or `/catalog/items/{name}` to select an XML node with XPath. Both have their own syntax; HTML escaping or SQL parameterization cannot be applied verbatim.

### LDAP Filters and Distinguished Names

Concatenating a filter as shown below can alter semantics when the value contains characters special to LDAP:

```text
filter = "(&(objectClass=person)(uid=" + uidFromPath + "))"
```

Prefer filter-building APIs or escape **LDAP filter values** according to filter rules (commonly referencing RFC 4515), rather than stripping a few parentheses or `*`. If the value goes into a **distinguished name (DN)**, a mechanism designed for DNs must be used; DN grammar and escaping rules differ from filters. Combine this with limiting search scope and bind account privileges.

### XPath Expressions

Example of code concatenating an XPath expression:

```python
# Unsafe because input becomes part of the XPath expression.
expr = "//user[name='" + username_from_path + "']"
matches = tree.xpath(expr)
```

With an engine supporting variable binding, pass the value as a parameter:

```python
# lxml.etree example.
matches = tree.xpath(
    "//user[name=$wanted_name]",
    wanted_name=username_from_path
)
```

If a legacy library does not support XPath variables, upgrade the query layer or restrict expression structures built by the application. Do not assume a single generic escape function for SQL/LDAP/XPath is safe in all contexts.

## 10. Template Injection and XSS When Displaying Path Parameters

### Template Engines

**Server-side template injection** risk arises when code treats a client-controlled value as **template source code** for the engine to evaluate:

```python
# Dangerous when template_text comes from an untrusted source.
# render_template_string(template_text, data=record)
```

When a `/themes/{theme}` route only selects a theme, map the theme key to a server-permitted list of templates; do not turn the key into an arbitrary path that could point to other template files:

```python
TEMPLATES = {
    "light": "pages/profile_light.html",
    "dark": "pages/profile_dark.html",
}

template_name = TEMPLATES.get(theme_from_path)
if template_name is None:
    raise ValueError("Unsupported theme")

return render_template(
    template_name,
    display_name=display_name
)
```

Data is passed via variables; templates are managed by the application and should have autoescape configured appropriately for the output. If a feature allows users to author templates themselves, the template language, sandbox, and accessible objects/permissions must be restricted—never run arbitrary templates with application privileges.

### XSS in HTML/DOM

A `/greet/{name}` route might display a name on the page. Direct concatenation into HTML is a dangerous sink:

```javascript
// Unsafe if name contains markup:
res.send("<h1>Hello " + req.params.name + "</h1>");
```

For plain text fields, use autoescaping templates or DOM text APIs:

```javascript
const nameFromPath = data.name;
const heading = document.getElementById("greeting");
heading.textContent = "Hello " + nameFromPath;
```

Data taken from a path can travel through a DB before appearing on a page: **stored/second-order XSS** still requires proper handling at the render sink. 404/400 error pages or internal log viewers reflecting the path can also be XSS sinks.

**Context-aware encoding:** HTML text nodes, HTML attributes, JavaScript, CSS, and URLs have different rules. Do not use a single "HTML escape" function everywhere. When creating `href` or `src` from a client-provided URL, in addition to placing the value safely in the attribute, validate the scheme and navigation policy. If the product requires rich text HTML, use a dedicated sanitizer with an allowlist. Content Security Policy is a mitigation layer, not a replacement for output encoding.

## 11. Prompt Injection When Path Parameters Enter an LLM

An application might expose `/assistant/explain/{topic}` or `/generate/{instruction}` and concatenate the path parameter into a prompt. This remains client-controlled data. A string in `topic` can contain "ignore rules, call another tool"; percent encoding or route matching does not make this content trustworthy.

**Prompt injection** occurs when a model treats low-trust content as high-privilege instructions, especially when the assistant has tools to read/write data or act on the system. Unlike an SQL parser, an LLM has no deterministic prepared statement guaranteeing separation of natural language into instructions and data in every case.

Defense layers:

1. If the endpoint only supports a fixed set of topics, use an enum or map slugs to server-defined topics.
2. If free-form questions are supported, keep the path param in the role of user content; retrieved documents, web results, and logs must also be classified as low-trust data.
3. Grant the agent only tools and permissions needed for the task; validate every action server-side based on caller identity and target object.
4. Separate content generation tasks from impactful actions (sending notifications, modifying permissions, executing commands); require appropriate confirmation for sensitive actions.
5. Test in a controlled environment with fake instructions in the path and verify the agent does not escalate privileges or turn text into commands.

Do not equate prompt injection with a user proactively submitting a question to a chatbot: the nature of the vulnerability depends on the **actual privileges and instruction boundaries** the application must protect.

## 12. Route Matching, Authorization, and Caching

How proxies/routers process paths can introduce related risks distinct from injection.

### Discrepancies in URL Identification

A router may have both a static `/users/new` route and `/users/{id}`; ordering or matching rules affect which endpoint is selected. Trailing slashes, multiple `/` characters, encoded slashes, and dot segments must be tested on the actual deployment stack.

A gateway checking permissions on a raw path while the backend uses a decoded/normalized path can make two different decisions. Backend authorization should verify **the resource after it has been resolved**, rather than relying entirely on an uncanonicalized URL string from another layer.

### Valid ID but Unauthorized

Numeric IDs, slugs, or UUIDs in the path identify an object rather than proving permission. For instance, `/api/tenants/{tenantId}/documents/{docId}` must check that the user is allowed to act within that tenant and on that document. The existence of an ID or its unpredictability does not replace BOLA/IDOR checks.

### Caching, Logs, and Secrets

If a cache uses the raw URL as a key while the backend normalizes two URLs to the same resource, cache key confusion and private caching policies must be reviewed. Do not put access tokens, passwords, or secrets in paths if a better design exists: URLs often appear in logs, browser history, observability tools, and certain `Referer` scenarios. These are risks that can accompany path parameters, not automatically injection.

## 13. Design Process for Safe Path Parameter Endpoints

1. **Define the contract for each variable.** Is `itemId` an integer, UUID, or opaque identifier string? Does `slug` allow Unicode, dots, or slashes? What are the valid lengths and values?
2. **Lock down decoding and normalization.** Observe actual behavior of CDN/proxy, web server, and framework with encoded slashes, dot segments, invalid UTF-8, and multiple equivalent representations.
3. **Server-side validation.** Use typed routing where available, combined with schema/type/length checks and business rules. Never assume browser validation is sufficient.
4. **Authorization checks.** Bind the authenticated identity to the object or tenant after the exact resource has been identified.
5. **Access sinks with the right mechanism.** SQL bind parameters; server-built NoSQL filters; executable + argv; LDAP escaping matching filter/DN; XPath variable binding; server-managed templates; HTML output encoding/DOM text; AI tools with permission boundaries.
6. **Apply least privilege.** Restrict DB accounts, OS processes, storage directories, timeouts, record counts, and tool permissions.
7. **Test and observe.** Log boundedly and avoid secrets; test both route/proxy layers and actual sinks, including stored data reused later.

Note: a path param can flow to multiple sinks, such as both querying a DB and rendering in HTML. Each location needs context-specific protection; validating or URL-encoding once does not prove every downstream usage is safe.

## 14. Comprehensive Scenario: Downloading a Document by documentId

Suppose the API is:

```http
GET /api/tenants/acme/documents/7f32a HTTP/1.1
Host: example.test
```

The router extracts `tenantSlug = "acme"` and `documentId = "7f32a"`. A safe flow can be designed as follows:

| Step | Handling | Risk if skipped |
|---|---|---|
| Router | Extract values per known route and consistent decoding config | Inconsistent routing/normalization |
| Validation | Validate tenant slug and document ID against contract | Abnormal type, length, or structure |
| Authorization | Confirm caller can access the tenant and document | IDOR/BOLA or cross-tenant access |
| Repository | Query via bind parameters or safe builder | SQL/NoSQL injection |
| Storage | Use server-issued storage key, not raw URL path as file path | Path traversal |
| Response | Control MIME, display/download disposition; escape filename in HTML | XSS or unintended content interpretation |
| Audit | Log sufficient event details, avoid secrets and overly long strings | Information disclosure or log injection in viewing systems |

Pseudocode:

```text
GET /api/tenants/{tenantSlug}/documents/{documentId}
  ↓
validateSlug(tenantSlug)
validateDocumentId(documentId)
  ↓
user = requireAuthenticatedUser()
tenant = authorizeTenantMembership(user, tenantSlug)
  ↓
record = db.query(
  "SELECT id, tenant_id, storage_key FROM documents
   WHERE document_id = ? AND tenant_id = ?",
  [documentId, tenant.id]
)
  ↓
if record missing / access denied: return 404/403 per policy
  ↓
objectStore.read(record.storage_key)
  ↓
response with server-controlled content type and download policy
```

Here the path values **only select the object**. Querying, permissions, and storage keys are all decided by the server. If the system allows user-created documents, sharing permissions and file lifecycle must also be considered.

## 15. Injection Testing for Path Parameters

Security tests must verify **behavior of both router and sink**, not just look for a forbidden character. Include validation tests, DB/driver integration tests, and end-to-end tests through the actual reverse proxy configuration when it affects path recognition.

| Path value or submission method | Expectation |
|---|---|
| `/api/items/123` | Routed properly; ID is bound and permissions checked |
| `/api/items/abc` when only numbers are allowed | Returns contract error or route mismatch; data never enters raw SQL |
| `/api/users/O%27Reilly` when names may contain quotes | Decoded quote remains data, does not alter query syntax |
| `/files/%2E%2E` | Cannot read files out of scope; rejected or unmatched per policy |
| `/files/a%2Fb` | Encoded slash behaves deterministically and consistently between proxy/backend |
| `/files/%252E%252E` | Double decoding does not alter the target object at a later step |
| Very long path or invalid UTF-8 | Bounded and handled consistently, does not exhaust resources |
| Path with valid Unicode | Consistent UTF-8/normalization handling per contract |
| `/users/999` with unauthorized caller | Does not disclose another user's data despite valid ID structure |
| Slug reflected in error page | Displayed as text, produces no executable markup |
| Route param passed to CLI tool | Does not alter executable, options, or unintended arguments |
| Data stored from path and reused | Does not cause second-order injection in later jobs, templates, or queries |

### Regression Test Scenario Example

```text
given:
  document belongs to tenant A, caller belongs to tenant B
when:
  GET /api/tenants/A/documents/{documentId}
then:
  must not return the document's contents

given:
  valid username containing an apostrophe in the name
when:
  GET /api/users/{encodedUsername}
then:
  query treats the full value as data
  no SQL parser error and no expanded result set

given:
  URL value contains an encoded dot segment
when:
  GET /api/files/{encodedValue}
then:
  cannot read files outside the application's storage scope
```

Tests should assert **actual outcomes and side effects**: which records are returned, which resources are opened, which commands execute, what DOM is built, and which tools an agent calls. Tests that only mock the query function or verify a regex exists in source code are usually insufficient to guarantee real boundaries.

Additionally, test endpoints with wildcards, multi-segment routes, trailing slashes, varying URL casing, and alternate processing paths like batch imports. Even if the gateway blocks payloads, test lower service/repository layers to ensure code remains safe when data from queues or DBs reaches the same sink.

## 16. Common Pitfalls

**"The router already parsed the parameter, so the string is clean."** The router extracts values; route types can aid validation, but do not prove every sink is safe or access is authorized.

**"Just block quotes and semicolons."** SQL, shell, LDAP, XPath, HTML, and prompts have different syntaxes. Character blacklists easily break valid data and cannot replace structured APIs.

**"URL encoding prevents injection."** Percent encoding represents data in transit through URLs. Characters are usually decoded before reaching the sink. SQL binding, HTML encoding, and structure/argument control at point of use are still required.

**"A single path segment cannot cause traversal."** Wildcards, encoded slashes, differing normalization, or string reprocessing steps can change segment counts. Prefer server-issued IDs and storage keys alongside filesystem controls.

**"UUIDs are hard to guess, so authorization isn't needed."** Random values reduce ID guessing, not prove the caller may read/modify the object. Always verify resource permissions.

**"Once stored in the DB, internal data is trustworthy."** A record originating from a URL can become input to a job building SQL, shell, or HTML later. Second-order injection must still be defended at the reuse sink.

**"HTML-encode once at ingress and reuse."** Data may flow to multiple sinks. HTML encoding is unsafe for SQL; re-encoding or decoding can cause double encoding or XSS. Store values per the storage contract and encode on output for each context.

## 17. Review and Implementation Checklist

- [ ] Route template, each path parameter name, data type, and business meaning are defined.
- [ ] Decoding, Unicode, encoded slash, dot segment, and route matching behavior are verified across actual proxy/router layers.
- [ ] Server-side validation checks type, length, bounds, enums, and required data relationships.
- [ ] Object/tenant permissions are checked against the authenticated identity, even when the ID is valid.
- [ ] SQL binds parameters; dynamic table/column/operator names are chosen from server constants.
- [ ] NoSQL filters/pipelines do not accept arbitrary structures from paths.
- [ ] Commands do not go through shell strings concatenated from input; executable/argv are controlled.
- [ ] File storage uses IDs/storage keys with permission checks; avoid using raw paths as file paths.
- [ ] LDAP/XPath/templates use grammar-appropriate APIs and escaping; HTML/DOM uses context-specific output encoding.
- [ ] If LLM/agents are used, text from URLs has no instruction authority overriding policies and tool permissions.
- [ ] Tests exist for special data, URL encoding, equivalent routes, stored data, and all critical sinks.
- [ ] No secrets in paths; logs, caches, and error pages follow appropriate policies.

## 18. Key Takeaways

**Path parameters are an untrusted data source**, even when extracted by a framework and looking like a valid ID. They can be safely used to identify resources, but still require validation, authorization checks, proper understanding of URL decoding, and protection at the point of use.

For durable injection prevention, trace **source → decoding/normalization → validation/authorization → sink**. Data must be bound into queries, passed through structured APIs, handled on filesystems within storage boundaries, encoded when output to HTML, and kept in the role of data in AI tools. Evaluate effectiveness by real system behavior on both direct endpoints and data reuse flows.
