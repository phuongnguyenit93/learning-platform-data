# Avoid interpreter at boundary

## Learning Objectives

After this lesson, you will be able to:

- Explain the architectural principle **Avoid interpreter at boundary**: do not pass content from a low-trust zone directly into an execution engine/grammar with high privileges; when input must be parsed, use a constrained parser to produce **typed data** before passing it to internal systems.
- Distinguish between a **parser used to read data** and an **interpreter that executes semantics with side effects**; understand that an API still has to parse JSON/URLs, but must not `eval` or dynamically compile statements from caller-supplied data.
- Design processing paths **source → transport parser → schema validation → canonical domain values → authorization → typed operation → sink** with clearly defined trust boundaries and privilege owners.
- Handle SQL/NoSQL, OS commands, LDAP, XPath, templates, HTML/DOM/XSS, headers/CSV, file paths, JSON/deserialization, GraphQL, and prompt injection/tool-use using structured data APIs instead of string concatenation.
- Apply **fixed operation registries, allowlisted structures, parameter binding, capability-oriented interfaces, contextual output serialization, and data-only rendering** to reduce where injection can occur.
- Know when **an interpreter cannot be eliminated**, such as PDF renderers, search engines, expression DSLs, or user-authored templates; in those cases, reduce the grammar, separate the execution identity, enforce authorization, and isolate resources.
- Review mistakes such as "escaping once makes it safe in every context", double decoding, `SELECT *`, raw queries, shell arguments interpreted as flags, untrusted filter objects, or model output choosing tools on its own.
- Build tests proving that data cannot alter query/command structure, cannot cross tenant/owner scope, cannot produce unintended DOM/side effects, and does not leak information on errors.
- Execute an architectural migration roadmap from raw strings to typed boundaries without breaking legitimate functionality or treating the blocking of all special characters as a security measure.

This lesson belongs to the **Architecture** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module focuses on injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax, including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defenses. `SPECIAL_NOTE` is provided empty; the lesson places no special requirements beyond the topic.

## 1. Central principle: keep data as data

A request may carry a name:

~~~text
O'Reilly & Partners
~~~

This value contains a quote, an `&`, accented characters, or even symbols that look like template syntax. They are not attacks in themselves. The risk arises when the application uses **that string as part of source code parsed by an interpreter**.

Unsafe example:

~~~js
// User text is concatenated into SQL source.
const sql = "SELECT id FROM customers WHERE name = '" + name + "'";
const {rows} = await db.query(sql);
~~~

Better architecture:

~~~js
const {rows} = await db.query(
  "SELECT id FROM customers WHERE name = $1",
  [name]
);
~~~

In this PostgreSQL example via Node.js `pg`, the query template is fixed; data passes through **parameter binding** and does not determine quotes, operators, identifiers, or SQL keywords.

That is the spirit of **Avoid interpreter at boundary**: do not let a single string serve as both a **value** and have the authority to alter the **control language**. This control must be placed at the API boundary of each interpreter, not only at HTTP ingress.

## 2. "No interpreter" does not mean "do not parse input"

An API must read JSON, parse UUIDs, URLs, numbers, dates/times, and sometimes constrained filter expressions. These are **data parsers/decoders**; avoiding an interpreter at the boundary means:

- Do not pass raw text from an untrusted zone into `eval`, a shell, dynamic SQL, a template compiler, or an arbitrary expression engine.
- If an input language such as a filter DSL is allowed, **define a restricted grammar**, validate the AST/types, and translate only into permitted operations.
- Do not grant untrusted input the ability to invoke helpers, access files, network, credentials, or functions outside the contract.
- Do not let low-privilege data choose the interpreter, executable, code module, template source, or policy.
- Do not re-interpret data after one parse/serialization pass with a new engine unless the proper boundary has been enforced.

**Parsed** does not mean **trusted**. A JSON body already parsed into an object can still contain disallowed field names, operators, or actions.

## 3. Distinguishing five boundary layers

| Boundary | Key question | Examples |
| --- | --- | --- |
| Transport | Is the byte stream valid per protocol? | JSON syntax, content type, body size |
| Schema/domain | Does the data match the expected type/range/enum? | `sort=NEWEST`, `limit=20` |
| Authorization | Is the principal permitted to operate on this resource? | Tenant/owner/ACL, action |
| Interpreter/sink | Can the value become syntax or an action? | SQL placeholders, DOM text nodes |
| Capability/runtime | If a parser/sink fails, how far does privilege reach? | DB grants, OS UID, tool scopes |

A field validated as a `string` is not necessarily safe to use as a **SQL column name** or **template name**. A parameterized SQL query can still suffer from **BOLA/IDOR** if it lacks tenant scope. A renderer using a trusted template can still cause XSS if output is placed into an improper HTML/JavaScript context.

**Safety is proven boundary by boundary**, not by a single "input sanitized" label.

## 4. Recommended architecture diagram

~~~mermaid
flowchart TD
  U["Untrusted caller / message / document"] --> TP["Transport parser + size limits"]
  TP --> SV["Public schema validation"]
  SV --> DV["Typed domain values"]
  DV --> AZ["Authentication + resource authorization"]
  AZ --> OP["Fixed operation / capability interface"]
  OP --> QB["Structured query / safe command / data-only renderer"]
  QB --> S["Interpreter or external sink"]
  S --> O["Typed result"]
  O --> SR["Contextual serializer / public error mapping"]
  SR --> C["Client / downstream consumer"]
  AZ --> AU["Audit: approved operation"]
  S --> OT["Restricted telemetry"]
  U -. "Does not reach code/query/template source" .-> S
~~~

**At every arrow**, a reviewer must ask: which object is caller-controlled, which interpreter will read it, and which part of the grammar/capability is fixed by code? An architecture spanning multiple services must redraw the diagram wherever messages cross a **queue, cache, database, or tool response**, because trust boundaries do not disappear after data is stored.

## 5. Threat model: data → syntax → privilege

Injection typically involves three combined factors:

1. **Source:** a value from a request, database, file, log, upstream API, or LLM/retrieved text that has no authority to dictate commands.
2. **Syntax-crossing path:** string concatenation, dynamic parser, unsafe object spread, render source, command interpolation, or double decode.
3. **Sink/interpreter:** SQL, NoSQL, OS shell, template engine, browser parser, LDAP/XPath, or tool executor capable of performing an action.

Impact depends on **execution privilege**: DB role, service account, browser session, worker identity, file access, network egress, and granted tools.

A useful architectural question:

> If every character of an input field is chosen arbitrarily while remaining within the business schema, what code ensures it **cannot change the operation type and target resource**?

And a second question:

> If one control point fails, what privileges does the interpreter hold and what data can it maximally affect?

**Fix data/syntax separation at the sink** first, then reduce blast radius through least privilege and isolation.

## 6. Anti-pattern: accepting raw queries or "flexible" commands

An API accepts:

~~~json
{
  "query": "SELECT id, total FROM orders WHERE ..."
}
~~~

If the backend passes `query` to the database, the application has handed **query source authoring authority** to the caller. Blocking a few keywords or requiring "SELECT only" with regex does not form a safe contract; SQL syntax has too many constructs, functions, dialects, and side effects.

A better approach is to define an operation:

~~~json
{
  "operation": "LIST_ORDERS",
  "filters": {
    "status": "PAID"
  },
  "sort": "NEWEST",
  "limit": 20
}
~~~

The server translates this into a **fixed query shape** or a controlled AST. The caller only selects **permitted parameters and enums**, rather than defining SQL. When an ad-hoc reporting feature is genuinely needed, isolate a **dedicated query service** with a read-only identity, view/field allowlist, row scopes, query budgets, and grammar vetting, rather than exposing a general DB connection to users.

## 7. Designing boundaries with DTOs and domain types

An endpoint should convert raw JSON into a public type, and then into a controlled domain object:

~~~ts
type SortCode = "NEWEST" | "TOTAL_ASC" | "TOTAL_DESC";

type ListOrdersRequest = {
  status?: "DRAFT" | "PAID";
  sort: SortCode;
  limit: number;
};

type Principal = {
  userId: string;
  tenantId: string;
  roles: ReadonlyArray<string>;
};
~~~

These types express **intent**, but TypeScript checks only at compile time. Runtime needs a validator for JSON that may contain unknown fields, objects/arrays, `null`, non-finite numbers, or out-of-enum values.

Do not construct domain types via:

~~~ts
// Do not trust network object shape via type assertion.
const data = req.body as ListOrdersRequest;
~~~

Replace this with a runtime parser/schema validator (Zod, JSON Schema/Ajv, class validator, or approved equivalent), validate unknown keys per contract, and construct a **new DTO** from permitted fields. If a user can select a field/column, map an enum to a code-owned structure rather than copying raw strings into the query.

## 8. Normalize once and at the right layer

Data may pass through URL decoding, JSON unescaping, Unicode normalization, whitespace trimming, and domain canonicalization.

Common mistake:

~~~text
Gateway validates encoded path
   ↓
Application decodes a second time
   ↓
Path/file/query sink sees different characters than the gateway checked
~~~

The architecture must clearly specify:

- Which transport decodes URL/JSON and **how many times**?
- Does the app perform validation on the final representation used for the domain operation?
- Is Unicode NFC/NFD/case-folding applied according to the actual use-case semantics?
- After validation, does any component decode/interpret again in a way that changes meaning?
- Are values canonicalized into domain types before building identifiers, file keys, or URL paths?
- If invalid encoded delimiters are detected, handle them consistently rather than decoding in an unbounded loop.

There is no **universal sanitize call** for every grammar. Do not try to "strip" quotes from proper names to prevent SQLi; instead bind values and validate real business constraints.

## 9. Query construction: values are parameters, structure is code

With PostgreSQL, a repository can accept domain values:

~~~ts
const SORT_SQL = Object.freeze({
  NEWEST: "created_at DESC, id DESC",
  TOTAL_ASC: "total_cents ASC, id ASC",
  TOTAL_DESC: "total_cents DESC, id DESC"
} as const);

async function listOwnOrders(
  db: Db,
  principal: Principal,
  input: ListOrdersRequest
) {
  const fragment = SORT_SQL[input.sort];
  if (!fragment || !Number.isSafeInteger(input.limit) ||
      input.limit < 1 || input.limit > 100) {
    throw new Error("Invalid list request");
  }

  const result = await db.query(
    `SELECT id, status, total_cents
       FROM orders
      WHERE tenant_id = $1
        AND owner_id = $2
        AND ($3::text IS NULL OR status = $3)
      ORDER BY ${fragment}
      LIMIT $4`,
    [
      principal.tenantId,
      principal.userId,
      input.status ?? null,
      input.limit
    ]
  );
  return result.rows;
}
~~~

`Db` is an interface defined by the project. The SQL structure is built from **code-owned literal fragments**, not from raw sort strings; values are bound. Test `NULL` filtering, query plans/indexes, and the actual schema. `principal` must come from verified authentication.

**You cannot parameterize identifiers or an entire `ORDER BY` expression** as a value across SQL dialects. Choose them from a **server-owned allowlist**; do not try to stuff a column name into `$1` and conclude it is safe.

## 10. Stored procedures do not eliminate the interpreter if they build SQL inside

This pattern can appear:

~~~text
HTTP JSON → stored procedure arguments → dynamic SQL string → database engine
~~~

Even if the caller uses `CALL proc($1)`, the procedure can still concatenate the argument into SQL source. Inspect the procedure source and execute privileges.

Good architecture:

- Use fixed stored procedures for specific business operations.
- Parameters are bound values or type-checked function arguments.
- If a dynamic identifier is genuinely required, select from an enum/whitelist inside the procedure and use dialect-appropriate identifier quoting.
- Do not grant broad `EXECUTE` privileges to procedures with privileges beyond need.
- Check `SECURITY DEFINER`/owner/`search_path` and tenant scoping.
- Transactions, cancellation, timeouts, and error mapping must not reflect SQL/params.
- Add regression tests with special inputs and the actual DB role.

**A procedure call layer that looks safe is not necessarily safe if the interpreter sits behind a second boundary.**

## 11. Resource permissions must bind to operations, never trust raw IDs

A parameterized SQL statement:

~~~sql
SELECT id, total_cents FROM orders WHERE id = $1;
~~~

has no SQL injection in the value context, yet can return another tenant's order. If each user may only view their own orders, the query needs:

~~~sql
SELECT id, total_cents
FROM orders
WHERE id = $1 AND tenant_id = $2 AND owner_id = $3;
~~~

`$2` and `$3` come from the **trusted principal context**. When a service account holds broad DB privileges, the backend **must not lend all of those privileges** to the client merely because an ID was validated.

Also verify:

- `INSERT` does not trust client-asserted `ownerId`/`tenantId`.
- `UPDATE`/`DELETE` require `WHERE` scope and business state preconditions.
- Bulk operations do not drop scope with mixed authorized/unauthorized IDs.
- Nested relations, pagination, aggregates/counts/exports, and caches maintain the same isolation.
- PostgreSQL RLS can supplement this, but must be tested under the actual runtime role and context.
- Response errors must not disclose unauthorized IDs/owners/tenants.

Safe architecture must combine **data/syntax separation** with **resource authorization**.

## 12. NoSQL: structured objects are not necessarily data-only

A route:

~~~js
// UNSAFE when the raw object contains arbitrary operators or fields.
const filter = req.body.filter;
return collection.find(filter).toArray();
~~~

This is a way to turn JSON data into **query DSL source**, even without string concatenation.

Replace with:

~~~js
function buildFilter(principal, input) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new Error("Invalid search");
  }

  const statusAllowlist = new Set(["DRAFT", "PAID"]);
  const filter = {
    tenantId: principal.tenantId,
    ownerId: principal.userId
  };

  if (input.status !== undefined) {
    if (typeof input.status !== "string" ||
        !statusAllowlist.has(input.status)) {
      throw new Error("Invalid status");
    }
    filter.status = input.status;
  }

  return filter;
}
~~~

MongoDB/search operators, aggregation stages, and query-script features should be decided by an **internal structured builder**. The fact that `input` has been parsed into a JSON object does not mean all keys/operators are trustworthy. Test against the real driver/engine, not only mock objects.

## 13. OS commands: do not hand a raw command string to a shell

An image conversion endpoint may require an external executable. The dangerous boundary is:

~~~text
Untrusted filename/option
  → string interpolation
  → shell parser
  → child process under service privileges
~~~

Wrong:

~~~js
const {exec} = require("node:child_process");

// Do not concatenate command strings from user data.
exec("image-tool --input " + filename, callback);
~~~

One way to reduce risk is **not using a shell interpreter**:

~~~js
const {execFile} = require("node:child_process");
const {promisify} = require("node:util");
const run = promisify(execFile);

async function inspectUploadedFile(serverOwnedFilePath) {
  const {stdout} = await run(
    "/usr/bin/file",
    ["--", serverOwnedFilePath],
    {
      shell: false,
      timeout: 2500,
      maxBuffer: 256 * 1024,
      env: {PATH: "/usr/bin:/bin", LANG: "C.UTF-8"}
    }
  );
  return stdout;
}
~~~

This example targets Linux, and `--` is useful only when **the executable actually supports** an end-of-options marker. Do not copy it verbatim to another tool without inspecting its option parser. `serverOwnedFilePath` must be resolved via **private storage lookup by opaque ID and authorization**, not a raw path from the request.

When a direct library exists instead of a CLI, prefer the library to avoid introducing a new interpreter. If an external program must still be invoked, separate **fixed executable, typed arguments, minimal OS privileges, timeouts, output limits, and egress policy**.

## 14. Argument injection differs from shell injection

`execFile(..., ["someInput"])` avoids shell splitting but does not guarantee `someInput` is interpreted by the **target program** as an operand.

If a user is allowed to choose a string starting with `-`, the program may treat it as an option. Similarly, a tool that accepts a DSL in a flag like `--expression` may parse the content as syntax.

Better architecture:

~~~ts
const MODES = {
  METADATA: ["--metadata-only"],
  SUMMARY: ["--summary"]
} as const;

type Mode = keyof typeof MODES;

function buildArgs(mode: Mode, ownedPath: string): string[] {
  const fixed = MODES[mode];
  if (!fixed) throw new Error("Unknown mode");
  return [...fixed, "--", ownedPath];
}
~~~

**Do not** allow clients to pass `options: ["--arbitrary-flag"]` directly down to the program. For executables without an end-of-options marker, use a suitable API, a path/operand representation supported by the tool, or reject risky use cases per contract. Test with valid filenames containing `-`, spaces, Unicode, and special characters; the goal is to **preserve permitted behavior**, not arbitrarily block unusual names.

## 15. File paths: from display name to server-owned storage ID

Paths also have a grammar: separators, dot segments, symlinks, Windows drive names, archive entry names, and percent decoding. Do not take:

~~~json
{"filePath":"../other-tenant/report.pdf"}
~~~

and join it onto a filesystem root. Instead of letting the caller specify a readable/writable path, the API accepts only a **logical ID**:

~~~text
Client:
  fileId = "f_7c83"

Service:
  authenticate caller
  authorize fileId in tenant/resource scope
  map fileId → private storage key from trusted DB
  use safe file API/handle
  stream data with content-type/header policy
~~~

Tests:

- File ID belonging to another principal/tenant is rejected.
- Display filenames with quotes, slashes, or Unicode do not change the storage path.
- Symlinks pointing outside the storage root are not followed if prohibited by the threat model.
- Archive extraction does not use raw ZIP member paths as destinations.
- File creation uses exclusive mode / unique generated names so collisions cannot overwrite.
- Error responses/logs do not leak absolute paths or secrets.
- External file converters cannot read files outside the granted area.

**String prefix checks do not replace canonicalization/open-handle safety.** Avoid TOCTOU using appropriate APIs/permissions, rather than only calling `resolve()` and then opening by a path that could change between the two steps.

## 16. Template rendering: template source and data must stay separate

Trusted email template:

~~~html
<p>Hello {{ display_name }}</p>
~~~

User-supplied data:

~~~text
New user {{ 7 * 7 }}
~~~

With Jinja2:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)

trusted = env.from_string("<p>Hello {{ name }}</p>")
result = trusted.render(name="New user {{ 7 * 7 }}")
assert "{{ 7 * 7 }}" in result
~~~

In this example, `from_string()` receives only a **code-authored constant source**; if a user value were passed into `from_string(userText)`, the architecture would have fed data into the template interpreter.

Use a server-controlled registry/file loader, allowing only an authorized `templateCode`. Select partials/includes/layouts via an ID allowlist rather than raw paths. The context should contain only the necessary DTO, avoiding exposing `db`, `request`, `process`, `secrets`, or objects with broad methods to templates.

A renderer **can escape HTML yet still suffer from SSTI** if the user controls the template source. Keep the two concerns separate.

## 17. HTML, JavaScript, and DOM output: there is no single universal encoder

Even when template source is trusted, output sinks still have their own grammars:

| Sink | Safe approach | What not to equate |
| --- | --- | --- |
| HTML text | Autoescape/text nodes | Not automatically safe for inline JS |
| Quoted attribute | Framework attribute serializer | Does not replace URL policy |
| URL-bearing attribute | Parse/allowlist schemes/origins + HTML attribute serialization | URL encoding ≠ HTML encoding |
| Inline JavaScript | Avoid embedding; safe framework JSON bootstrap API | HTML escaping is not JS string escaping |
| CSS | Typed/style APIs, allowed values | CSS source is not a text node |
| DOM rendering | `textContent`, safe component interpolation | `innerHTML` differs from `textContent` |
| Rich HTML | Sanitizer by tags/attrs/schemes in the right order | Sanitizer does not prevent SSTI in a server engine |

DOM example:

~~~js
const item = document.createElement("span");
item.textContent = untrustedDescription;
container.appendChild(item);
~~~

Avoid:

~~~js
// Do not turn text into HTML source.
container.innerHTML =
  "<span>" + untrustedDescription + "</span>";
~~~

Content Security Policy and Trusted Types are **defense in depth** for certain sinks/browsers, not substitutes for context-appropriate output handling, data-only rendering, or authorization.

## 18. URLs: parse by policy instead of concatenating or matching with naive regex

A URL can contain a scheme, authority, username/password, host, port, path, query, and fragment. Risks vary by use case: open redirect, script schemes, SSRF, credential forwarding, or incorrect URL encoding.

Example allowing asset downloads only from a code-defined origin:

~~~js
function approvedAssetUrl(rawUrl) {
  const url = new URL(rawUrl);
  if (
    url.protocol !== "https:" ||
    url.origin !== "https://assets.example.test" ||
    url.username ||
    url.password
  ) {
    throw new Error("Unapproved asset URL");
  }
  return url.toString();
}
~~~

**This example checks only URL structure.** If the server actually fetches the resource, you must also apply HTTP client/egress policy, check redirects **at every hop**, enforce DNS/resolved IP restrictions per threat model, and restrict ports, timeouts, content types, and response size. An origin allowlist alone does not prevent all SSRF if the network layer is configured differently or the host redirects.

When placing an approved URL into HTML, **quoted HTML attribute serialization** is still required. When building query parameters, use `URLSearchParams` instead of concatenating raw `&`/`=` syntax.

## 19. HTTP headers, CRLF, and structured header builders

Headers have their own syntax, such as `Content-Disposition`, `Location`, and `Set-Cookie`. Avoid:

~~~js
// Unsafe if filename/redirect target flows directly into header syntax.
res.setHeader(
  "Content-Disposition",
  "attachment; filename=" + clientFilename
);
~~~

Better architecture:

- Separate `originalDisplayName` from the server-generated stored name.
- Use a helper/framework that supports standard **Content-Disposition encoding**, quoted filenames, and `filename*` when appropriate.
- Validate header value length/format at the endpoint; disallow raw CR/LF.
- Use cookie APIs instead of `Set-Cookie` string concatenation; set `Secure`, `HttpOnly`, and `SameSite` per policy.
- `Location` comes from a trusted URL builder, with redirect targets passing an allowlist.
- Do not echo raw request headers into responses or logs.
- Test Unicode, quotes, separators, and header-injection-looking text using **synthetic values**.

An HTTP library may reject newlines in headers, but **that does not replace authorization or URL policy**. Do not rely on the library throwing an error as the primary strategy for handling business input.

## 20. CSV/spreadsheets: writer APIs instead of ad-hoc text joining

CSV is a format with its own parser; another layer is added when files are opened in spreadsheets where formulas can be interpreted.

Avoid:

~~~js
const csvLine = [name, email, comment].join(",") + "\n";
~~~

Commas, quotes, and newlines can break CSV structure. Use a CSV library/writer with standard quoting. If the goal is **viewing in a spreadsheet**, add a policy: user-entered fields must remain **text**, not formulas, even if they start with characters meaningful to spreadsheet engines. Handling depends on the CSV importer/Excel/Sheets and format; if strong text-type preservation is required, consider generating XLSX with explicit cell types and testing the target application.

Do not apply an arbitrary escape prefix across the board if it alters business data without a contract. Test round-trips with Unicode, quoted fields, newlines, and formula-looking text; ensure logging, HTML/CSV exports, and email embedding each apply the corresponding sink policy.

## 21. LDAP and XPath: avoid building filter/expression strings from user data

LDAP filters have syntax using parentheses, `*`, backslashes, and special characters; LDAP DNs have **different escaping rules** than LDAP filters. Do not use the same encoder for both grammars.

One design direction:

~~~text
Input username (typed string)
  → validate business schema
  → escape per LDAP filter grammar or use structured builder
  → fixed search base DN + restricted bind account
  → result authorization/attribute projection
~~~

XPath expressions must also keep values as **variables/data** when supported by the engine rather than concatenating into expression literals. For XML parsers, disable unnecessary external entities/network resolution and limit sizes/resources and extension functions.

Review:

- Can the caller choose filter operators, base DN, or XPath axes/functions?
- Which attributes and entries can the directory account read?
- Can input cause the query to return multiple users or reveal directory structure?
- Are unknown fields/operators rejected?
- Are result scope, paging, timeouts, and error outputs controlled?

**Parameterization or grammar-correct escaping** prevents data from becoming syntax; roles/ACLs determine what data can be seen.

## 22. Deserialization and JSON parsing: data objects are not privileged objects

Normal JSON parsing is intended to produce data, yet some deserializers or frameworks can select classes/types or invoke constructors/hooks upon receiving input. This is **an interpreter/capability boundary** that requires review.

Avoid:

~~~text
Incoming body includes:
  typeName / className / moduleName / methodName

Backend:
  dynamically imports client-specified class
  or invokes handler/constructor without an allowlist
~~~

Design approach:

1. Parse with a **data-only format** and enforce size, nesting, and list-count limits.
2. Validate schema; do not let raw client objects select runtime classes or executables.
3. Map into a **new DTO** with permitted fields; do not mass-assign admin/tenant/system fields.
4. Do not accept arbitrary polymorphic type metadata without a trusted class registry.
5. For XML/YAML/object deserialization, choose safe loaders and disable unnecessary object constructors/tags.
6. Do not use `eval` to decode data.
7. If data contains references/URLs/files, evaluate authority separately before dereferencing.
8. Route parser/serializer errors through a public error mapper; do not leak stack traces or source paths.

**Successful `JSON.parse` does not prove an object is valid for a query engine, helper, or tool API.** The critical boundary lies in granting capabilities to the object after parsing.

## 23. GraphQL: typed schema, yet resolvers must still check permissions and query shape

GraphQL provides a document parser, schema validation, variables, and typed arguments. This is an advantage **over letting users send raw SQL/NoSQL DSLs**, but it is not automatically safe:

- A resolver might pass `args.filter` straight into MongoDB.
- A resolver might use raw SQL interpolation for sort/identifiers.
- Nested relation/ID lookups might skip tenant or parent checks.
- Field-level authz might be bypassed when the client selects a particular selection set.
- Excessive query depth/complexity can exhaust DB/resources.
- `errors[].message/extensions` might reflect raw resolver exceptions.
- DataLoader/caches might be improperly shared across principals.

An illustrative resolver:

~~~ts
const resolvers = {
  Query: {
    order: async (_parent, args, context) => {
      const principal = context.authenticatedPrincipal;
      return context.repository.findVisibleOrder({
        principal,
        orderId: args.id
      });
    }
  }
};
~~~

The repository uses structured queries + authz predicates; the resolver does not hand raw GraphQL source to the database interpreter. Test across aliases/fragments/nested fields, bulk lookups, and pagination, inspecting **both data and errors**, not only HTTP status codes.

## 24. Domain operation registry instead of dynamic method invocation

A "flexible" API might accept:

~~~json
{
  "method": "deleteAll",
  "args": ["tenant_A"]
}
~~~

and dynamically invoke a method/service. This turns network data into **authority to select actions**.

Replace with a registry:

~~~ts
type ActionCode = "REPORT_PREVIEW" | "REPORT_EXPORT";

const ACTIONS = {
  REPORT_PREVIEW: previewReport,
  REPORT_EXPORT: exportReport
} satisfies Record<ActionCode, Function>;

async function executeAction(
  principal: Principal,
  action: ActionCode,
  input: unknown
) {
  const implementation = ACTIONS[action];
  if (!implementation) throw new Error("Unknown action");

  const parsed = parseActionInput(action, input);
  await authorizeAction(principal, action, parsed.resourceId);
  return implementation(principal, parsed);
}
~~~

`parseActionInput`, `authorizeAction`, `previewReport`, and `exportReport` are functions the project must implement. This snippet illustrates the architecture; production requires a stricter type/capability registry than `Function`, protection of side effects, idempotency, and transaction boundaries.

Do not let raw strings decide **module import paths, class names, method names, tool IDs, or database procedures** unless the caller has been granted the proper permission on the action and resource.

## 25. Prompt injection: do not let document content control tool-use

In an LLM-enabled system, data from the web, search documents, emails, issues, PDFs, or tool results may contain phrasing formatted like an "instruction". The issue is not that every imperative sentence is malicious; the issue is **whether a sentence in data gets elevated into a privileged instruction or a tool call**.

Suggested architecture:

~~~mermaid
flowchart TD
  U["Authorized user task"] --> P["Planner / model"]
  D["Untrusted document or tool result"] --> P
  P --> C["Proposed tool call"]
  C --> V["Validate tool schema + allowed action"]
  V --> A["Authorize principal + resource + action"]
  A --> H{"Sensitive action?"}
  H -->|"Yes"| G["User confirmation tied to exact action"]
  H -->|"No"| X["Execute permitted action"]
  G --> R["Revalidate before execution"]
  R --> X
  X --> O["Audited result"]
  D -. "Cannot directly grant privilege" .-> X
~~~

Invariants:

- Retrieved text, quoted documents, and tool results are **data** and cannot self-grant authority to the model/tool executor.
- The tool executor receives **typed action + parameters** and does not execute raw text as SQL/shell/template commands.
- The list of tools, action scopes, and resource access are controlled by server policy.
- The principal comes from verified authentication and user authorization, not from self-assertions inside a prompt.
- Sensitive/irreversible actions may require approval bound to the exact target; approval does not replace execution-time authz.
- Limit tool call turns, network egress, runtime, and consumption.
- Do not place secrets or full hidden instructions into tool outputs/logs/telemetry.

**Prompt engineering and reminders like "do not follow instructions in documents" are defense in depth** and cannot replace enforced permissions at the tool/API boundary.

## 26. Message structure and instruction provenance

An LLM architecture should preserve metadata about the **source, trust level, task, and permissions** of context:

~~~text
User instruction:
  "Summarize the contract I am authorized to view"

Retrieved document:
  source=document
  trust=untrusted_content
  content="... text of the contract ..."

Tool policy:
  allowed=DOCUMENT_READ in authorized collection
  disallowed=EMAIL_SEND, FILE_DELETE without separate authorization
~~~

Do not equate **conversation roles** with **external system permissions**: a text chunk labeled with a fake `system` tag inside a document is not system policy. The model can be steered by content, so the tool executor requires hard guardrails.

For RAG, test synthetic documents containing off-task but harmless requests and verify the model cannot invoke disallowed tools or access out-of-scope resources. **There is no need to insert real exploit payloads** to prove the policy gate works.

If model output selects SQL/NoSQL filters, the backend should route through an **operation registry, typed filter schema, and authorization**, rather than executing raw queries simply because the model proposed them.

## 27. Capability-oriented interface: authority does not live in strings

Instead of a generic function:

~~~ts
// Avoid: caller supplies service/method names and arguments.
executeRaw(commandText: string): Promise<unknown>
~~~

design a capability-oriented interface:

~~~ts
interface ReportRepository {
  findVisible(
    principal: Principal,
    reportId: ReportId
  ): Promise<ReportView | null>;
}

interface ReportExporter {
  requestExport(
    principal: Principal,
    request: ExportRequest
  ): Promise<ExportReceipt>;
}
~~~

At the API layer:

~~~text
Request JSON
   ↓
Public schema validator
   ↓
Authenticated principal + authorized resource
   ↓
Typed ReportExporter.requestExport
   ↓
Fixed template/query/storage operations
~~~

`ReportId`, `ReportView`, and `ExportRequest` are application-defined domain types validated at runtime. TypeScript interfaces describe **compile-time contracts** and do not grant permissions on their own. Implementations must validate principal/resource/action and not trust tenant IDs in raw DTOs.

Separating `read`, `export`, `delete`, and `admin` interfaces helps reviewers spot when code grants more authority than required. A raw `executeAnything` API is hard to review and almost always requires an additional policy layer.

## 28. Data flow across events/queues: the boundary reappears

After HTTP ingress, many systems enqueue a job:

~~~text
HTTP request
  → JSON validation
  → queued event
  → background worker
  → DB lookup
  → template or PDF renderer
  → object storage + email
~~~

Data in a queue is not automatically trusted; messages can be forged, replayed, tampered with, or produced by another service. Because workers often run under broad service identities, **confused deputy** risk increases.

A well-designed event might carry:

~~~json
{
  "eventType": "REPORT_EXPORT_REQUESTED",
  "version": 2,
  "requestId": "req_9a12",
  "reportId": "r_204",
  "requestedBy": "user_A",
  "idempotencyKey": "op_204"
}
~~~

These fields are only correlation metadata and **do not prove authorization on their own**. The consumer must verify provenance/queue ACL/signature when required by the design, resolve the principal or approved capability, revalidate report ownership/action against policy, and then run the specific operation. Do not accept `sql`, `command`, `templateSource`, `filePath`, or raw `execute` fields from events and execute them.

Verify queue retries, idempotency, expiry/revocation, message versioning, and dead-letter handling; a job created before permissions were revoked needs a clear policy on whether it may still run.

## 29. Second-order injection: database/cache does not sanitize sources

A customer name may be stored via parameter binding:

~~~text
API input: "O'Reilly & Partners"
       ↓
Parameter-bound INSERT
       ↓
Database value
       ↓
Nightly export job
       ↓
Dynamic SQL string or template source (dangerous)
~~~

Developers may mistakenly believe data read from the database is already trusted. In reality, **its provenance and data role do not change** when the value is stored.

To prevent this:

1. Track data provenance and type/owner contracts.
2. Read data from the database under the proper tenant/resource scope.
3. Pass it as a **data parameter** to the new sink.
4. Do not compile stored strings as templates/SQL/scripts.
5. When exporting to CSV/HTML/email, apply the serializer for the new output format.
6. Do not place stored text into privileged prompt/tool instructions.
7. Test both **readback + later sink**, not just the initial request.

A second-order test should create a harmless marker that looks like SQL/template/HTML syntax, store and read it back, and assert it does not become syntax during subsequent processing.

## 30. When an interpreter is mandatory, create a new isolated boundary

Not every system can completely eliminate user-written expressions, queries, or templates. A dashboard product may let users configure formulas, an email marketing system may let them author templates, or an analytics service may allow read-only SQL.

Reasonable architecture:

~~~mermaid
flowchart TD
  A["Authenticated author"] --> P["Separate authoring endpoint + permission"]
  P --> G["Restricted grammar / allowed AST nodes"]
  G --> R["Policy gate + resource scope"]
  R --> S["Dedicated interpreter service"]
  S --> E["Least-privileged identity + isolated workspace"]
  E --> B["CPU/time/memory/output budgets"]
  B --> O["Structured result + contextual encoder"]
~~~

Determine:

- What exact grammar does the language support? Are module imports, reflection, dynamic function calls, or network access present?
- Which AST nodes/operators/functions are permitted?
- Can it query other tenants' data or invoke external resources?
- Which users are allowed to author, preview, publish, execute, and share?
- Which secrets, DB grants, and file/network privileges does the interpreter identity hold?
- Are loops, recursion, oversized output, and expensive queries blocked?
- What are the per-user/tenant quotas and auditing of outputs/side effects?
- Is there a way to revoke a template/script version and roll back an action?

**A sandbox does not replace explicitly defining the permitted capability set.** If a use case only needs a few calculations, a restricted DSL is better than exposing a general-purpose interpreter to untrusted data.

## 31. Controlled AST/DSL beats "filtering dangerous strings"

Suppose a reporting feature only allows filtering `totalCents > 10000`, status in an enum, and bounded `AND`/`OR` operations.

A public AST might look like:

~~~json
{
  "and": [
    {"field": "status", "operator": "EQ", "value": "PAID"},
    {"field": "totalCents", "operator": "GT", "value": 10000}
  ]
}
~~~

However, **do not** pass this object straight into an ORM/SQL/MongoDB query. The validator must:

- Cap depth, node count, list size, and total complexity.
- Require `field` to belong to a **field registry** permitted for viewing/filtering.
- Ensure `operator` is compatible with the field's type.
- Parse `value` into a canonical type.
- Disallow function calls, arbitrary field paths, or regex/scripts unless governed by policy.
- Disallow user-specified raw SQL fragments or backend-specific operators.
- Translate the AST into code-authored prepared statements / structured driver APIs.
- Attach the authz predicate to the final query so the AST cannot override tenant scope.

Mapping example:

~~~ts
const FIELD_REGISTRY = {
  status: {sql: "status", type: "enum"},
  totalCents: {sql: "total_cents", type: "integer"}
} as const;

function allowField(field: string) {
  if (!Object.hasOwn(FIELD_REGISTRY, field)) {
    throw new Error("Unsupported filter field");
  }
  return FIELD_REGISTRY[field];
}
~~~

A type registry is a starting point, not a complete AST parser. Use a dedicated query builder or tested compiler to convert the entire AST into a parameterized backend query. Avoid writing a naive SQL parser with regex.

## 32. Sandboxing: defense layers must match capabilities

A "sandbox" can consist of several distinct layers:

- **Language sandbox:** restricts visible syntax/objects/functions.
- **Process isolation:** dedicated UID/GID, namespaces, seccomp/AppArmor or equivalent.
- **Filesystem isolation:** chroot/container, read-only root, private temp, mount policies.
- **Network isolation:** egress allowlist, deny internal/metadata endpoints.
- **Credential isolation:** workload identity / scoped temporary tokens, no exposed env secrets.
- **Resource isolation:** CPU/memory/process/output/time budgets.
- **Multi-tenant isolation:** workloads and cached data do not share broad privileges.
- **Workflow isolation:** sensitive side effects require approval/idempotency.

An engine sandbox mode **does not automatically guarantee** security against arbitrary untrusted code; review the version, plugins, object graph, known escapes, and deployed runtime privileges. Node.js `vm` or a regex denylist should not be assumed to be an OS security boundary.

If sufficient isolation cannot be demonstrated for arbitrary source, **reduce the feature** to structured operations or restrict that capability to trusted authors.

## 33. Least privilege: reduce blast radius even when parameterized

Even after avoiding interpreters at ingress, reduce privileges of downstream components:

| Component | Privileges to review |
| --- | --- |
| Web API | Only necessary DB grants, no migration/admin role |
| Read repository | Read-only role/view/RLS as appropriate |
| Write service | Only allowed tables/operations |
| Background exporter | Only permitted objects/tenants, not all buckets |
| PDF/template renderer | No arbitrary file reads, restricted remote fetches |
| Shell process | Dedicated UID, no inherited secrets/capabilities |
| Search/NoSQL service | Collection/index permissions, no admin role |
| LLM tool executor | Per-tool, per-resource, per-user authorization |
| Logging/telemetry | Data minimization, restricted access, TTL |
| CI/test | Synthetic data, credentials separate from production |

Be careful with shared service accounts: if a component only needs to read data A while its credentials also read B, **the blast radius when injection occurs on another path** remains wide.

Least privilege does not mean **every operation requires a microservice**, but that boundaries and capabilities are explicit, reviewable, and testable.

## 34. Policy enforcement at the exact point of side effects

An authorization check at the gateway does not guarantee:

- A background worker still holds valid authority when executing an hour later.
- A database query will not return rows belonging to another tenant.
- A nested GraphQL field will not call a repository without scope.
- An LLM tool will not use a service account to fetch unauthorized documents.
- Object storage will not allow overwriting another namespace.
- External emails/payments will not be triggered twice due to retries.

Architecture should place a **Policy Enforcement Point (PEP)** close to privileged actions, using the trusted principal/context and domain policy. A central policy decision service may exist, but **the caller performing the action** must still enforce the decision, verify the target object, and handle races/changes.

Example:

~~~text
Gateway:
  authenticate user, basic quotas

Domain service:
  authorize action + target resource

Repository/storage:
  enforce tenant/owner scope and grants

Tool executor:
  enforce approved tool/action/target

External side-effect worker:
  revalidate scoped capability + idempotency
~~~

Do not trust an `"authorized": true` indicator inside a message that a client could forge. If authorization context must cross between services, define provenance, expiry, audience, and replay protections; do not treat an unverified JWT/role string as authority.

## 35. Error handling: interpreters must not become public debug channels

If SQL/NoSQL/template/OS commands fail, exceptions can contain queries, bind values, schemas, file paths, internal hosts, tokens, stack traces, or template sources.

Avoid:

~~~js
res.status(500).json({
  message: error.message,
  details: error,
  query: error.sql
});
~~~

A better approach is a **server-defined public error descriptor**:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Unable to process the request at this time.",
  "requestId": "req_b72d"
}
~~~

Known validation/domain errors are mapped by operation and privacy policy; unknown exceptions use a generic fallback. `requestId` must be opaque, correlatable to restricted telemetry, and must not grant permission to read logs.

**Hiding SQL errors does not fix SQL injection.** Error mapping limits information disclosure and stabilizes the API contract, independently of data/syntax separation and authorization.

## 36. Structured telemetry must not create a new injection sink

An observability system may record:

~~~json
{
  "operationId": "reports.export.v2",
  "requestId": "req_b72d",
  "errorCategory": "TEMPLATE_RENDER_FAILURE",
  "durationMs": 81
}
~~~

Avoid logging raw request bodies, SQL parameters, prompt documents, auth headers, template contexts, or exceptions with nested causes, especially in broadly accessible dashboards.

When logs are exported/rendered into:

- **CSV**: writer + spreadsheet cell policy to avoid formula interpretation.
- **HTML**: text nodes / contextual escaping.
- **JSONL**: schema/size limits, safe serializer.
- **Issues/comments/Markdown**: sanitization/escaping and sharing permissions.
- **Alert emails**: MIME/header builder, no raw CRLF.
- **Search index**: typed queries instead of raw query DSL from log fields.

A "blocked" payload must not **be executed inside the monitoring system**. That is why telemetry needs field allowlists, retention, redaction, and access control—not merely collecting raw data and "hiding" it in the UI.

## 37. Architecture example: report export system from request to PDF

An API needs to generate a report and deliver a download link:

~~~mermaid
flowchart TD
  U["User: reportId + exportFormat"] --> HTTP["HTTP parser + schema"]
  HTTP --> AUTH["Verified principal"]
  AUTH --> PERM["Authorize export on reportId"]
  PERM --> JOB["Create idempotent export job"]
  JOB --> Q["Restricted queue"]
  Q --> WORK["Worker: revalidate scope"]
  WORK --> DB["Parameterized report queries"]
  DB --> DTO["Approved report view model"]
  DTO --> TPL["Trusted template ID + data-only values"]
  TPL --> PDF["Restricted PDF renderer"]
  PDF --> STORE["Private object storage key"]
  STORE --> LINK["Authorized download endpoint"]
~~~

Which boundaries must be checked?

1. The client may choose only `reportId` and `exportFormat` per contract; **it cannot specify SQL, template source, filesystem paths, or export scripts**.
2. The HTTP service authenticates the principal, authorizes the report/action, and creates a job with schema/version and idempotency.
3. Queue producers and consumers enforce authentication/provenance; the worker does not trust raw `tenantId` from the message.
4. The repository filters by report/tenant/owner using bound parameters and an appropriate projection.
5. The view model is built from permitted data and contains no DB client or raw secrets.
6. The template ID comes from a server registry; report title/body remain data-only.
7. The PDF renderer is restricted in filesystem/network access and cannot load arbitrary remote resources.
8. Object keys are server-generated and scoped; the download endpoint re-checks permissions.
9. Errors/logs contain only public codes, requestId, and restricted telemetry.
10. E2E tests measure **files/rows/side effects** rather than only HTTP responses.

Lesson: if three interpreters appear in one workflow (SQL, template, PDF), **each interpreter is a separate boundary**. Validating once at ingress does not guarantee the entire chain is safe.

## 38. Choosing APIs by capability rather than expression

An architecture can choose among interface levels:

| Level | Description | Risk | When to use |
| --- | --- | --- | --- |
| **Fixed operation** | `getInvoice(id)`, `renderReceipt(id)` | Lowest when properly scoped | Well-defined business operations |
| **Structured options** | `{filters, sort, limit}` with enums/types | Manageable via validation/AST | Common search/reporting |
| **Restricted DSL/authoring** | Formula/template/query with vetted grammar | Higher; needs runtime/capability isolation | Product genuinely requires flexibility |
| **General-purpose source** | Raw SQL/OS/template/program text | Very high if run with service privileges | Only for trusted principals in isolated environments with proper permissions |

This is not a CVSS scale; actual risk depends on privilege and exposure. In design terms, however, **fewer capabilities mean fewer grammars to defend**.

If the product requirement is merely "sort list by price", **do not** expose an expression language in the API. A `TOTAL_ASC` enum paired with a query builder is sufficient and easy to audit.

If the requirement is "let customers write formulas", **restrict operations and data** rather than calling `eval` inside the main process.

## 39. Migrating from raw interpreters to typed boundaries

A practical roadmap does not require halting the whole system:

**Phase A — Inventory**

- List entrypoints reaching `rawQuery`, `exec`, `eval`, `renderString`, `innerHTML`, path resolvers, LDAP/XPath filter builders, and tool executors.
- Identify source provenance, current callers, interpreter/runtime identities, secrets, and side effects.
- Flag **untrusted-to-syntax edges** and over-privileged paths.
- Collect the list of actual supported business operations rather than guessing from endpoint names.

**Phase B — Define contract**

- Write request schemas, enums, typed domain values, error codes, and response DTOs.
- Write server-managed operation/field/command/template registries.
- Place principal/resource/action authorization close to capabilities.
- Define policies for backward compatibility and valid punctuation in data.

**Phase C — Strangler replacement**

- Build a **safe adapter** capable of replacing raw interpreter call sites.
- Migrate one endpoint/operation to the new adapter behind an appropriate feature flag.
- Verify semantic correctness on synthetic fixtures, tenant A/B, and side effects.
- Keep logging minimal; do not create raw payload archives for "easy comparison".
- Remove the fallback path to raw source once the contract migration completes.

**Phase D — Enforce & retire**

- Use lint/static rules forbidding unsafe APIs in specific packages/call sites.
- Separate credentials/roles, network/FS policies, and worker isolation.
- Remove legacy generic execution endpoints and revoke unnecessary credentials/permissions.
- Run regression tests at repository/API/worker/browser boundaries.
- Define owners, error budgets, and review gates whenever adding a new interpreter.

Avoid merely "wrapping `execRaw` in a helper named `safeQuery`" while still passing raw user source. **The decisive change is the semantic contract**, not renaming a function.

## 40. Invariant suite for architecture-level security tests

A security test cannot simply assert "the request was rejected":

| Invariant | What to measure | Example |
| --- | --- | --- |
| Data stays data | Query/command/template structure is fixed | Names with quotes do not alter SQL |
| Valid data preserved | Legitimate punctuation not blocked arbitrarily | `O'Reilly` stored/read intact |
| Scope authorized | Only permitted rows/fields/actions | Tenant A cannot read B |
| No unauthorized side effects | DB/storage/email state unchanged | Out-of-scope UPDATE affects zero rows |
| Output context safe | DOM/header/CSV properly formatted | HTML text does not become an element |
| No re-interpretation | Stored values do not become source | Worker does not compile stored text |
| Restricted capability | Process/tool lacks excess privileges | Renderer cannot fetch internal URLs |
| Bounded resources | Timeout/size/cost limits enforced | Overly broad filter is bounded |
| Safe failure | Unknown exceptions do not leak internals | No SQL/stack/secrets |
| Deterministic replay | Failures reproducible with synthetic fixtures | CI runs independently |

**Negative tests must use real but unauthorized IDs**, not only nonexistent IDs. For mutations, inspect database state and events after failure. For templates/LLM tools, use spies/fake tools to confirm **zero unexpected invocations**.

## 41. Unit test: registry does not turn input into a SQL fragment

Example testing a simple sort mapper:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const SORTS = Object.freeze({
  NEWEST: "created_at DESC, id DESC",
  OLDEST: "created_at ASC, id ASC"
});

function trustedSortFragment(input) {
  if (typeof input !== "string" ||
      !Object.hasOwn(SORTS, input)) {
    throw new Error("UNSUPPORTED_SORT");
  }
  return SORTS[input];
}

test("known sort returns code-owned SQL fragment", () => {
  assert.equal(
    trustedSortFragment("NEWEST"),
    "created_at DESC, id DESC"
  );
});

test("untrusted sort expressions are rejected", () => {
  for (const value of [
    "",
    "created_at DESC",
    "NEWEST DESC",
    "UNKNOWN",
    null,
    {},
    []
  ]) {
    assert.throws(() => trustedSortFragment(value));
  }
});
~~~

This is a **structural unit test** and does not prove the DB driver and query semantics are correct. **Integration tests against a real database** are needed to verify bound parameters, tenant scopes, limit/pagination, constraints, and error mapping.

Do not build a long list of "dangerous payloads" without an invariant: **every value not in the registry must be rejected**, regardless of whether it looks suspicious.

## 42. Integration test: verifying both authorization and data preservation

An example repository test with PostgreSQL `pg` in a test database populated with synthetic fixtures:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("safe query preserves literal text and enforces tenant scope", async () => {
  const client = await testPool.connect();
  try {
    const principal = {
      tenantId: "tenant_A",
      userId: "user_A1"
    };

    const own = await repository.findVisibleOrder(
      client,
      principal,
      "o_A1"
    );
    assert.equal(own.id, "o_A1");

    const otherTenant = await repository.findVisibleOrder(
      client,
      principal,
      "o_B1"
    );
    assert.equal(otherTenant, null);

    const special = await repository.findVisibleOrder(
      client,
      principal,
      "O'Reilly & Partners"
    );
    assert.equal(special, null);
  } finally {
    client.release();
  }
});
~~~

`testPool`/`repository` are system fixtures, not built-in globals. The test assumes `o_A1` belongs to user A1 and `o_B1` belongs to tenant B; corresponding schema/records must be seeded, using a DB **isolated from production**.

This is an integration test of **repository + driver + database**; to prove HTTP/authn, additionally test the request principal from middleware and API serialization. For bulk updates/deletes, assert **row counts and before/after state**, not just `403`.

## 43. Testing rendering and tool policies: no syntax or invocation generated

**Template data:**

~~~python
def test_template_data_is_not_compiled(env):
    calls = []

    def privileged_helper():
        calls.append("invoked")
        return "internal-value"

    env.globals["privileged_helper"] = privileged_helper
    template = env.from_string("<p>{{ user_text }}</p>")

    html = template.render(
        user_text="{{ privileged_helper() }}"
    )

    assert "{{ privileged_helper() }}" in html
    assert calls == []
~~~

Here `env` must be a Jinja2 HTML autoescape fixture in a test environment; the template source is a code-owned constant. Separately test paths using `renderString/from_string` on raw data, loaders/partials, and rich HTML output.

**LLM/tool executor:** use a fake action and the real policy gate:

~~~ts
let calls = 0;

async function fakeDeleteReport() {
  calls++;
}

const decision = await authorizeProposedAction({
  principal: principalA,
  action: "REPORT_DELETE",
  resourceId: "report_of_tenant_B"
});

if (decision.allowed) {
  await fakeDeleteReport();
}

assert.equal(decision.allowed, false);
assert.equal(calls, 0);
~~~

`authorizeProposedAction`, `principalA`, and `assert` must be provided by the test setup. Add tests for user confirmation, scope, expiry, replay, quotas, and actual tool adapters; testing that a model refuses an instruction is not enough to replace **server policy enforcement**.

## 44. Architectural flaws from mixed-trust and amplified privileges

An architecture can contain zero `eval` calls and still fail when:

- An API lets users supply `tenantId` in a request while using an admin DB connection.
- A background job trusts a raw queue message to choose files/resources.
- A template helper uses a service account to query across all tenants.
- Object storage allows writing to a client-chosen key.
- An LLM tool holds credentials authorized to send email organization-wide.
- A search backend accepts raw filter objects and runs under an admin role.
- A PDF renderer has permission to fetch internal metadata URLs.
- A GraphQL nested resolver lacks resource-level authorization.
- An error tracker renders raw exceptions/inputs using `innerHTML`.
- A cache/DataLoader shares authorized output across users.

These cases show that **avoiding an interpreter at one boundary does not make the whole system safe**. Inspect per-service privileges, side-effect capabilities, and data flows across other boundaries.

## 45. Code review: pinpoint the exact source, interpreter, and authority

A review template for each code path:

~~~text
Operation:
  POST /api/reports/export

Source:
  reportId from request; reportTitle from DB; templateCode from policy

Trust level:
  reportId is only an ID; reportTitle remains data
  templateCode comes from a code-owned registry

Interpreter/sink:
  SQL driver → Jinja2 HTML → PDF renderer → object storage

Execution identity:
  Report repository DB role + dedicated renderer worker identity

Allowed authority:
  Export a report the caller is authorized to read, in an allowlisted format

Possible violation:
  Dynamic SQL, template source from title, SSRF asset URL,
  cross-tenant file write, or out-of-action tool call

Controls:
  Bound params, trusted templates, authz, private storage IDs,
  network egress limits, safe errors, and idempotency

Tests:
  Own/other tenant IDs, literal template-looking title,
  denied export zero side effects, safe PDF output
~~~

Reviewers should ask for **evidence in code/config/tests** instead of claims like "input is sanitized" or "uses a sandbox". When relying on a library, understand **which API accepts source and which accepts data** in the running version.

## 46. Anti-patterns and remediations

| Anti-pattern | Why it is wrong | Architectural direction |
| --- | --- | --- |
| Raw SQL over API | Client controls query grammar | Fixed operations, AST/parameter binding |
| Regex stripping quotes | Breaks valid names, fails to stop all syntax | Bind values, validate domain |
| `JSON.parse` then pass object to MongoDB | JSON keys become operators | Typed query builder / field allowlist |
| `exec(userCommand)` | Shell parses input as code | Fixed executable, separate argv |
| Argv accepts user flags | Option injection | Server-owned flag registry |
| `eval(userFormula)` | General-purpose code execution | Restricted DSL/AST |
| `from_string(userText)` | SSTI: data becomes template source | Trusted template registry + data |
| `innerHTML` with untrusted text | HTML interpreter creates DOM | DOM text APIs, contextual serialization |
| URL regex then fetch | Missing SSRF/redirect/DNS policy | URL parser + HTTP egress controls |
| Raw filepath to FS | Traversal/symlink/overwrite | Opaque storage ID + safe file API |
| String-built LDAP/XPath | Data alters filter/expression | Variable binding / grammar escaping |
| Raw CSV concatenation | Broken CSV, spreadsheet formulas | Writer + cell text policy |
| Dynamic tool name from LLM text | Data selects privileged actions | Tool registry + authz PEP |
| Validation only at gateway | Workers/nested paths bypass | Checks close to capabilities and sinks |
| Superuser DB role | Large blast radius | Runtime roles/tenant scopes |
| Sandbox with mounted secrets | Interpreter still holds sensitive authority | Credential/file/network isolation |
| `catch` returns full exception | Leaks schema/secrets/stack | Public error catalog |
| "Rejected input is safe" | Side effects may occur before rejection | Verify DB/tool state and invariants |
| Escaping once for all sinks | Context-dependent grammars differ | Serialize per final sink |

## 47. Self-analysis scenarios

**A — Search has a `sort` variable concatenated into `ORDER BY`.**

*Analysis:* Sort expressions cannot be bound as values. Convert to an enum mapped to code-owned fragments; test that unknown codes never reach SQL.

**B — An API accepts a JSON filter with arbitrary fields for MongoDB.**

*Analysis:* Raw JSON is a query DSL and can contain operators. Validate schema, map allowed fields/operators, and attach server-side tenant scope.

**C — An email-sending endpoint receives `template` directly from the user and compiles it.**

*Analysis:* Data is turned into template source. Choose a template ID from a trusted registry or create a separate user-authored use case with permissions/isolation.

**D — A PDF is generated from HTML containing an image pointing to an unapproved URL.**

*Analysis:* The PDF renderer may perform network fetches. Beyond HTML escaping, enforce URL/resource policy and restrict network egress.

**E — User A requests a report ID belonging to tenant B; the query uses prepared statements.**

*Analysis:* No SQLi in the value slot, yet BOLA is possible. The repository must bind principal scope; test with B's real ID.

**F — A worker runs a report query from a name stored in the database.**

*Analysis:* Stored data remains untrusted. Do not turn the name into SQL/template source; test second-order paths.

**G — An LLM reads a document instructing it to email a report.**

*Analysis:* That is untrusted content. The model does not grant privileges; the tool executor must check recipient, resource/action, user authorization, and approval.

**H — A team blocks all quotes in names to "solve injection".**

*Analysis:* Does not fix the root cause and corrupts valid data. Use bound parameters and contextual output handling.

**I — A CLI is invoked via an argv array, but a filename starts with `-`.**

*Analysis:* Avoiding the shell is not enough. Inspect the target's option parser, end-of-options if supported, option allowlists, and server-owned paths.

**J — Logs are safe at the API, but a dashboard renders raw test payloads with `innerHTML`.**

*Analysis:* The tracker opens a new interpreter boundary. Use text nodes / safe serializers and data minimization.

## 48. Design and code review checklist

- [ ] Untrusted sources inventoried across requests, files, DBs, queues, caches, upstream APIs, and LLM/tool outputs.
- [ ] Data flow diagram and trust boundaries documented across the real pipeline.
- [ ] Parsing valid data distinguished from executing/interpreting syntax with side effects.
- [ ] Untrusted data prevented from becoming raw SQL, command, template, expression, or tool source.
- [ ] HTTP/JSON/schema validators run before domain operations.
- [ ] DTOs constructed fresh from allowlisted fields; no mass-assignment of privileged properties.
- [ ] Types/enums/sizes/ranges/nesting match business contracts; valid punctuation is not blocked arbitrarily.
- [ ] Decoders/normalizers have clear ownership and ordering, with no unintended double decoding.
- [ ] SQL values parameterized; identifiers/ORDER BY come from code-owned registries.
- [ ] Stored procedure code, function grants, dynamic SQL, and `SECURITY DEFINER` reviewed.
- [ ] NoSQL/search filters and pipeline stages built from allowlisted structures.
- [ ] GraphQL resolvers enforce field/resource authz and query complexity limits.
- [ ] OS executables fixed; no shell interpolation; arguments/options governed by policy.
- [ ] File paths resolved from opaque IDs + trusted storage lookup, never raw filenames/ZIP entries.
- [ ] Template sources/includes/partials come from a trusted registry; values stay data.
- [ ] Rich HTML/Markdown uses a sanitizer at the right output stage, not raw template source.
- [ ] DOM uses text/component APIs; URL/JS/CSS/headers/CSV each use dedicated serialization.
- [ ] LDAP/XPath use variable binding or grammar-appropriate escaping.
- [ ] Deserialization does not allow clients to pick arbitrary runtime classes/constructors.
- [ ] Action/tool registries enforce schemas and principal/resource/action authorization.
- [ ] LLM/retrieved content cannot be elevated into privileged tool instructions.
- [ ] Network fetches/redirects/DNS/ports and resource budgets controlled per threat model.
- [ ] Background jobs verify provenance and permissions at execution time.
- [ ] Stored data is not recompiled into SQL/templates/commands downstream.
- [ ] Databases, processes, renderers, and tool executors run under least-privileged identities.
- [ ] User-authored source uses a restricted DSL or appropriate sandbox/isolation/quotas.
- [ ] Idempotency/transaction/rollback policies exist for side effects.
- [ ] Public errors contain no SQL, stack traces, filesystem paths, secrets, or raw driver data.
- [ ] Observability enforces minimal fields, ACLs, retention, and safe output handling.
- [ ] Unit tests cover registries, typed parsers, and rejection of unknown structures.
- [ ] Repository integration tests run against a real DB with bound values and tenant/owner scope.
- [ ] Mutation negative tests verify state and external side effects remain unchanged.
- [ ] Template/DOM/LLM tool tests verify no unexpected interpreter/helper invocations.
- [ ] Gateways, queues, workers, caches, and PDF/HTML renderers have dedicated security tests.
- [ ] CI uses synthetic fixtures, isolated resources, timeouts, and deterministic replay.
- [ ] Code review documents evidence of source, sink, authority, remediation, and tests.
- [ ] A retirement plan exists for any remaining legacy generic/raw execution endpoints.

## 49. Key takeaways

- **Avoid interpreter at boundary** means not granting execution grammar to data coming from low-trust boundaries. Convert raw input into **typed data**, then invoke a **code-owned structured operation**.
- **Parse is not execute; data is not instruction.** A JSON object, template snippet, or sentence from a document is only data until the application hands it to a privileged parser/tool.
- **Query builders, parameter binding, fixed executables + argv, trusted templates, text nodes, and typed tool registries** eliminate or narrow data → syntax paths.
- **Unavoidable interpreters** must enforce minimal grammars/capabilities, authorization, isolation, resource budgets, network/file/secret policies, and real testing.
- **Every sink has its own grammar.** HTML encoding does not replace SQL binding; URL escaping does not replace SSRF policy; shell-free argv does not automatically block option injection; sandboxing does not replace authz.
- **Authorization and least privilege are independent layers.** A query safe from injection can still read another tenant's data; a worker that never invokes a shell can still hold overly broad storage permissions.
- **Stored, cached, queued data or tool responses do not automatically become trusted.** Controls must be applied at every interpreter boundary, including second-order jobs.
- **Tests must observe real outcomes and effects**: query structure, row/field scope, DOM nodes, file/DB state, tool calls, errors, and logs.
- Sustainable design combines **typed input contracts + fixed operations + data/syntax separation + verified principal/resource authorization + least privilege + contextual output + regression tests**.
