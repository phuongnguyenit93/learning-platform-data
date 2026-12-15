# Check safe library usage: reviewing safe library usage to prevent injection

An application may use very popular ORMs, query builders, template engines, HTTP clients, XML parsers, HTML sanitization libraries, and AI SDKs and still suffer injection vulnerabilities if **it chooses the wrong API, disables a protection, passes data into structural parameters, or misunderstands what the library actually guarantees**. Simply installing a “safe library” does not automatically make every call in the application safe.

**Check safe library usage** is the code review activity of verifying whether libraries, frameworks, and SDKs are invoked **according to their security contract, data context, version/configuration, and trust boundary**. This content belongs to the **Code review** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, focusing on SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, structured data, prompt injection, and related paths from input to interpreter.

> **Principle:** Do not merely ask “does it use library X?”. Ask **where the data originates, whether it sits in a data or syntax position, which API processes it, what mode the library is configured in, where outputs are consumed, what privileges the caller holds, and what test evidence proves the security invariant**.

A library may defend against one injection class without defending against another. For instance: **prepared statements** bind SQL values, yet do not replace tenant access controls or SQL identifier allowlists; **HTML autoescaping** protects certain HTML contexts, yet is not automatically safe for JavaScript, URLs, CSS, or raw HTML sinks; **JSON serialization** enforces JSON syntax, yet does not stop parsed JSON from becoming a NoSQL operator; **prompt templating** does not solve prompt injection by itself.

This lesson uses defensive examples and synthetic fixtures inside authorized environments. It never requires performing unauthorized actions against live applications.

## 1. Learning objectives

After this lesson, learners will be able to:

- Explain the difference between **a library with protective capabilities** and **an API call using those capabilities properly**.
- Trace dataflow from inputs/requests, databases, queues, or partners to SQL, NoSQL, processes, templates, HTML/DOM, LDAP, XPath, XML, serializers, and tool SDKs.
- Distinguish **value parameters**, **structural parameters**, **identifiers**, and **executable source**.
- Evaluate safe/unsafe APIs by configuration, callsite, and version; avoid judging solely from function names.
- Review prepared statements, ORM query builders, raw SQL escapes, NoSQL filters, and sort/projection allowlists.
- Review subprocess/process APIs with argument arrays, shell modes, file paths, environment, cwd, and execution privileges.
- Review template engines, autoescaping, raw HTML, sanitizers, and browser DOM sinks by output context.
- Review distinct LDAP filter escaping vs. DN escaping, XPath variable bindings, XML/XXE, and deserialization.
- Review HTTP/URL clients, redirect allowlists, headers/CRLF, and parser/canonicalization boundaries.
- Detect library misuse when input is decoded/encoded across multiple layers, helpers are overly broad, or safe defaults are disabled.
- Evaluate library provenance, versions, dependency graphs, plugins/hooks, security patches, and runtime configurations.
- Write review comments specifying **location, root cause, risk, fix, and regression tests**.
- Build checklists applicable to pull requests, dependency upgrades, and security-critical code paths.
- Design test oracles asserting data does not become commands/syntax and rejected requests produce no unauthorized side effects.

## 2. “Safe library usage” is a property of the entire path

### 2.1. Two perspectives in code review

Surface-level view:

~~~text
App uses an ORM -> SQL injection is solved.
App uses a template engine -> XSS is automatically solved.
App uses subprocess.run -> OS command injection is automatically solved.
App uses an HTML sanitizer -> every output context is safe.
~~~

Those conclusions are **insufficient**.

Trust-boundary view:

~~~mermaid
flowchart LR
    A["Untrusted input:<br/>HTTP, DB, webhook, queue"] --> B["Parse / decode"]
    B --> C["Schema + semantic validation"]
    C --> D["Authentication + authorization"]
    D --> E["Library API + configuration"]
    E --> F["Interpreter / sink:<br/>SQL, shell, template, DOM"]
    F --> G["Output / side effects"]
    H["Reviewer:<br/>source, callsite, config, version"] -.-> E
    I["Tests:<br/>data-code separation + no unauthorized effects"] -.-> F
    J["Instrumentation:<br/>query shape, process args, DOM, events"] -.-> G
~~~

A library knows only the guarantees provided by its API. The application remains responsible for determining which data is trusted, who is authorized to act, which structures are allowed, and what downstream consumers will interpret.

### 2.2. Four-layer model for a single call

For each callsite handling untrusted input, the reviewer must answer:

1. **Source:** Does the value come from a request, DB, config, partner, file, tool response, or code constant? Which actors can alter it?
2. **Transformation:** Is there parsing, decoding, normalization, casting, interpolation, concatenation, serialization, or caching?
3. **API contract:** Does the library treat this parameter as **data**, **identifier**, **query syntax**, **template source**, **URL**, or **command argument**?
4. **Sink/effect:** Which interpreter receives the result, under what privileges, on which data, and with what side effects?

If any answer is missing, claiming “safe” lacks sufficient basis.

### 2.3. Safe-by-default is valuable, not absolute proof

A framework may escape text interpolation by default. Still, code can:

- Use a raw HTML bypass.
- Disable autoescape.
- Interpolate user data into JavaScript source.
- Concatenate queries after an ORM call.
- Trust a dangerous URL scheme.
- Invoke an “unsafe raw query” function.
- Pass client objects directly as database filters.
- Grant overly broad runtime objects to a template editor.

**Default configuration, release version, plugins, and escape hatches** determine the actual outcome.

### 2.4. Trust zones can change after storage

A value stored in a database does not automatically turn into a trusted template source or SQL identifier. Values generated by partners/AI are also untrusted data relative to their use.

A common mistake is reviewing HTTP controllers carefully while missing a worker that reads text from the DB and compiles it as a template, or an admin UI that reads diagnostic logs and renders them with `innerHTML`.

## 3. Questions reviewers should answer before reading details

### 3.1. What does the feature do?

An API searching orders by status/quantity differs from an API letting tenant admins author email templates. The two features have different **valid structures** and **permissions**. Never pick “strip all quotes” or “HTML-escape all inputs” without understanding the business feature.

### 3.2. Is the data position data or grammar?

| Surface | Value/data position | Grammar/structure position |
| --- | --- | --- |
| SQL | Value in WHERE condition | Table, column, ORDER BY, operator |
| NoSQL | Scalar value in typed filter | Arbitrary operator object, aggregation stage |
| Process | Validated argument | Executable path, shell command string, option flags |
| LDAP | Attribute value in filter | LDAP filter grammar/base DN/attribute names |
| XPath | Variable value | XPath expression, function name, axis |
| Template | Context value | Template source, helper/filter/include |
| HTML/DOM | Text node, quoted attribute value | Raw markup, event handler JS, CSS source |
| URL | Query parameter value | Scheme/host/path/redirect destination |
| AI/tool | Untrusted document/question | Instruction role, tool name, action authority |

For **structure positions**, value escaping is rarely sufficient; you typically need allowlists, typed builders, or disallowing dynamic sources.

### 3.3. Which API does the library actually invoke?

You cannot judge solely from an `import` statement. An ORM may use prepared queries on most paths while one method uses a raw SQL string; an HTTP client may parse URLs properly while the app fails to check redirect targets; a template engine may autoescape yet have a raw filter enabled.

Reviewers should identify **method name, overload, parameters, flags, configuration, call chain, and runtime version**.

### 3.4. What test can verify it?

A good observation translates into a test oracle:

- Raw user text appears only inside bound parameters, never in query structure.
- Processes receive an allowed executable and an argument list with exact count/characters.
- Untrusted text is never compiled as template source.
- The DOM contains no unexpected elements/handlers when displaying plain text.
- XML parsers resolve no external resources outside policy.
- Tenant A callers cannot read/write tenant B records.
- Rejected requests trigger no unintended writes/sends/exports.
- Responses/logs leak no stacks, secrets, or raw queries.

## 4. Reviewing a library in a pull request

### 4.1. Identify entry points and callers

Start from the modified endpoint or worker. For each input, record source, type, parser, auth context, tenant scope, and downstream sinks. Do not overlook stored data, queue payloads, webhooks, and client-sent request IDs.

### 4.2. Follow dataflow, not just the file diff

A path may look like:

~~~text
HTTP query value
 -> framework URL decoder
 -> DTO/string validator
 -> service search builder
 -> ORM raw fragment
 -> database
 -> result formatter
 -> HTML/email/CSV
~~~

A minor edit in a search function can introduce DB injection or second-order XSS in displayed results. Inspect relevant callsites and consumers using **information within the authorized review scope**, rather than reading only a single changed line.

### 4.3. Check contracts and configurations

Reviews establish:

- Does the method genuinely bind values?
- Is safe syntax bypassed via a raw mode?
- In which environments are autoescaping/sandboxing enabled?
- Does the library parse a shell string or accept an argument array?
- Does the parser allow DTDs/external entities or unsafe tags?
- Did the framework decode/normalize once before the method?
- Is the method invoked with special options or compatibility modes?
- Did defaults change after a dependency upgrade?

### 4.4. Check sink privileges

A safe API can still be abused under an overly privileged runtime. Database roles, tenant filters, filesystem permissions, process environments, network egress, and tool capabilities govern impact when mistakes occur.

### 4.5. Demand automatable evidence

For security-critical code, prefer integration tests or test spies over merely reading docstrings. Measure SQL queries and bound params, process args and shell flags, DOM structure, template render counts, network/redirect destinations, and unauthorized side effects.

### 4.6. Finding priority levels

| Situation | Example | Reference priority |
| --- | --- | --- |
| Untrusted source becomes executable syntax | raw query/render-from-string | High; depends on reachability/capability |
| Protection disabled on safe API | shell=true, raw HTML, external entities | High when attacker-controlled |
| Missing tenant scope | safe SQL yet queries all tenants | High if data exposed |
| Correct API lacking range/size limits | regex/render/parser resource blowup | Per impact |
| Unverified dependency version | unknown release, untriaged known advisory | Investigate and verify |
| Tests miss an edge case | missing negative test | Improve pre-release if critical boundary |
| False positive from method name | “raw” in unreachable test-only code | Verify before reporting |

Never promote every raw API usage to “exploited”. Check **attacker control, reachability, policy, side effects, and evidence**.

## 5. SQL and ORMs: checking parameterization at the exact callsite

### 5.1. Why do ORMs still suffer SQL injection?

ORMs generally provide typed query APIs and binding mechanisms. Yet many ORMs also expose escape hatches:

- Raw SQL queries.
- Literal SQL expressions.
- Dynamic `ORDER BY`.
- Dynamic column/table names.
- User-controlled joins or projections.
- Unsafe string interpolation inside “raw” queries.
- Custom repository methods concatenating SQL.
- Stored procedures building dynamic SQL themselves.

Hence the question is not “does it use an ORM?”, but **does every untrusted input reach the database strictly in a value-parameter slot, while identifiers/operators come from a server-owned allowlist?**

### 5.2. Python DB-API: driver-specific placeholders

Example with sqlite3:

~~~python
import sqlite3

def find_user_by_name(conn: sqlite3.Connection, name: str):
    # RIGHT: placeholder keeps data separate from SQL source.
    return conn.execute(
        "SELECT id, display_name FROM users WHERE name = ?",
        (name,),
    ).fetchall()
~~~

Incorrect:

~~~python
def unsafe_find_user(conn, name):
    sql = "SELECT id FROM users WHERE name = '" + name + "'"
    return conn.execute(sql).fetchall()
~~~

**Review:** Python DB-API supports multiple paramstyles depending on the driver (qmark, named, numeric, format, pyformat). Do not mix sqlite3 conventions with PostgreSQL/Oracle drivers and assume binding succeeded. Check docs for the project's exact driver/version to confirm actual placeholders.

### 5.3. Java JDBC PreparedStatement

~~~java
String sql =
    "SELECT order_id, status FROM orders " +
    "WHERE tenant_id = ? AND status = ?";

try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, trustedTenantId);
    stmt.setString(2, userStatus);
    try (ResultSet rs = stmt.executeQuery()) {
        // Map results without logging raw customer values.
    }
}
~~~

Safe when **SQL text is server-controlled structure** and values are set into placeholders.

Incorrect:

~~~java
String sql = "SELECT * FROM orders WHERE status = '" +
             userStatus + "'";

Statement stmt = connection.createStatement();
ResultSet rs = stmt.executeQuery(sql);
~~~

Naming a variable “querySafe” or casting a string to a wrapper type **does not replace** API binding.

### 5.4. SQLAlchemy: bindparams and structured queries

~~~python
from sqlalchemy import select, bindparam

def list_orders(session, orders_table, tenant_id, status):
    statement = (
        select(orders_table.c.order_id)
        .where(orders_table.c.tenant_id == bindparam("tenant_id"))
        .where(orders_table.c.status == bindparam("status"))
    )
    return session.execute(
        statement,
        {"tenant_id": tenant_id, "status": status},
    ).all()
~~~

A SQLAlchemy query can be constructed with safe expression constructs, yet reviewers must inspect **`text()`**, literal columns, raw SQL strings, dynamic `order_by`, and custom compile hooks. The approach for accepting user-selected identifiers is **mapping to permitted column objects**:

~~~python
SORT_COLUMNS = {
    "created": orders_table.c.created_at,
    "status": orders_table.c.status,
}

def safe_order_by(stmt, sort_name: str):
    column = SORT_COLUMNS.get(sort_name)
    if column is None:
        raise ValueError("Unsupported sort field")
    return stmt.order_by(column)
~~~

This is an **illustrative sketch**, assuming **orders_table** is within valid scope. Never pass user-entered column names directly as literal SQL.

### 5.5. JavaScript query builders/ORMs: do not infer from raw tags

Depending on library/version, an API may support tagged template literals for binding values while also providing “unsafe” methods for raw SQL. A tagged template can provide binding, yet **not every tag guarantees safety automatically**, and inserting identifiers differs from values.

A review should confirm:

- Which tag produces bound parameters?
- Can any interpolation become a raw SQL fragment?
- Are there helpers for identifiers vs. raw fragments?
- Is an unsafe query invoked with a user-controlled string?
- Is an SQL string built beforehand and then passed to a safe wrapper?
- Does the driver genuinely receive query + params separately?

In JavaScript, avoid designs like:

~~~javascript
// AVOID: SQL structure controlled by data.
const sql = "SELECT * FROM orders ORDER BY " + req.query.sort;
const rows = await db.query(sql);
~~~

The proper pattern is **sort enum → fixed column**:

~~~javascript
const SORT_COLUMNS = Object.freeze({
  created: "created_at",
  status: "status"
});

const sortName = String(req.query.sort ?? "created");
const column = SORT_COLUMNS[sortName];

if (!Object.hasOwn(SORT_COLUMNS, sortName)) {
  throw new Error("Unsupported sort field");
}

// Identifier comes from internal constant table, not user.
// Filter values must still go through bound parameters.
const sql = "SELECT id, status FROM orders ORDER BY " + column;
~~~

Do not rely solely on **Object.hasOwn** and ignore prototype risks on other maps. Use server-owned maps or `Map` with fixed keys. The snippet above demonstrates a structural allowlist, not yet execution, authz, or paging limits.

### 5.6. ORMs do not enforce tenant isolation for the application

Even a properly prepared query can disclose data if **tenant ID is read from a caller-controlled body**:

~~~text
Caller tenant = A (trusted identity)
Request body  = { tenantId: B }
Query uses tenantId from body
Result        = records of B
~~~

Reviews verify whether tenant predicates or row-level security come from a **trusted authenticated context**. A “safe query” only means data does not become syntax, not that access was authorized.

### 5.7. Stored procedures are not inherently immune to SQL injection

A parameterized procedure that concatenates dynamic SQL internally can still suffer injection. Reviews must determine:

- Are API parameters bound properly?
- Does the procedure build dynamic queries?
- Are identifier/operator inputs allowlisted?
- What are the procedure's and DB role's rights?
- Is the **definer/invoker** execution context properly managed?
- Does error handling expose schema/SQL details?

Never close a finding solely upon seeing “CALL procedure” in application code.

### 5.8. Where raw SQL can be legitimate

Raw SQL is sometimes needed for performance or DB-specific features. Not all raw SQL is a bug. You need to:

1. Prove SQL source is constant or constructed entirely from structural allowlists.
2. Bind values separately.
3. Review stored procedures/functions.
4. Enforce tenant/role restrictions.
5. Enforce resource limits and correct transaction semantics.
6. Add negative tests for punctuation in inputs, invalid fields, and cross-tenant cases.
7. Never expose a raw SQL builder as a public generic query endpoint.

A constant raw query with bound params can be safe against SQL injection, whereas a query builder driven by raw column strings still carries risk.

### 5.9. Helpful reviewer comment

~~~text
Finding:
  sortBy from HTTP query is concatenated directly into ORDER BY.
  Prepared binding for WHERE values does not protect SQL identifiers.

Requested change:
  Map sortBy via enum created/status -> fixed column expressions.
  Keep tenant scope from auth context and bind filter values.

Regression tests:
  - unsupported sort field rejected before DB call
  - punctuation in field does not alter SQL shape
  - tenant A cannot fetch tenant B rows
  - valid sort options continue working
~~~

State the mechanism and fix explicitly rather than commenting “vulnerable, please sanitize”.

## 6. NoSQL: checking typed query structures and operator control

### 6.1. JSON parsing is not NoSQL query validation

An API may parse a JSON object and pass it straight to the database driver:

~~~javascript
// AVOID if req.body.filter is client-controlled:
const rows = await collection.find(req.body.filter).toArray();
~~~

The **filter** structure may contain query operators/clauses the client has no permission to choose. Even though the JSON parser succeeds, the request becomes **NoSQL query source**.

Better approach:

~~~javascript
const STATUS_VALUES = new Set(["active", "paused", "archived"]);

async function listByStatus(collection, tenantId, rawStatus) {
  if (
    typeof rawStatus !== "string" ||
    !STATUS_VALUES.has(rawStatus)
  ) {
    throw new Error("Invalid status");
  }

  return collection.find({
    tenantId,           // from authenticated context
    status: rawStatus   // validated scalar
  }).toArray();
}
~~~

Ensure **tenantId** comes from trusted authz middleware and is query-scoped; never trust `req.body`. The snippet also needs pagination, projection, and rate/query budgets in production.

### 6.2. Review operators, selectors, aggregations, and regexes

A NoSQL library may support:

- Comparison/regex operators.
- Aggregation pipelines.
- Projection/select.
- Nested field paths.
- Sort directions.
- Expression evaluation.
- Map-reduce or script-capable features depending on backend/version.

Determine **what the business genuinely lets users control**. If only exact matching by status is needed, never expose an arbitrary Mongo query object.

### 6.3. Mongoose, ODMs, and filter sanitization

An ODM may have anti-operator-injection mechanisms or **`strictQuery`/`sanitizeFilter`** depending on version. Do not rely solely on a “sanitize” config flag being enabled:

- Check defaults and runtime settings for the exact version in use.
- Accept only typed DTOs; never spread all of `req.query`/`req.body`.
- Confirm filters are built from allowed keys/operators.
- Disallow user-chosen arbitrary aggregation stages.
- Test nested operator objects, nulls/arrays, unknown keys, and duplicate JSON keys.
- Enforce authorization and query cost separately.

Library sanitization flags are **defense in depth**; an explicit application schema is a far more reliable contract.

### 6.4. Regex injection and ReDoS

If user input reaches a regex engine or NoSQL regex query, reviewers must check:

- Does the feature want a literal substring or a regex language?
- Escape literal metacharacters per the regex engine's syntax if only literals are intended.
- Length limits, pattern complexity, and timeouts/budgets.
- Never use attacker-controlled patterns in queries with unbounded cost.
- Does the regex engine/version support timeouts?
- Can regex be replaced by an index/exact match?

An “escape regex” helper prevents altering literal meaning, yet does not replace resource limits or data access controls.

### 6.5. How should a JSON-to-Query DTO look?

~~~typescript
type Status = "active" | "paused" | "archived";

type AllowedFilter = {
  status?: Status;
  minQuantity?: number;
};

function toSafeDbFilter(
  input: AllowedFilter,
  trustedTenantId: string
) {
  const result: Record<string, unknown> = {
    tenantId: trustedTenantId
  };

  if (input.status !== undefined) {
    result.status = input.status;
  }

  if (input.minQuantity !== undefined) {
    result.quantity = { $gte: input.minQuantity };
  }

  return result;
}
~~~

**TypeScript types alone do not validate runtime data.** Incoming JSON must pass a real schema validator: status enum, `minQuantity` finite integer/range, reject unknown fields, cap object depth. Call this helper only after validation. Here the **`$gte`** query operator is a server-created constant, not from client JSON.

## 7. OS commands and process libraries: executables, arguments, and shell mode

### 7.1. Argument arrays differ from shell command source

A process can be spawned with an executable and argument list, or with a command string passed through a shell. In the latter case, the shell interprets its own language with metacharacters, redirection, substitutions, and expansions.

~~~text
Application -> process API(executable, argument array) -> child process
Application -> shell(command source string) -> shell parser -> process
~~~

If user input is concatenated into command source, data can turn into syntax. Yet **an argument array does not mean no validation is needed**: the child program may interpret an argument as an option, path, URL, or script.

### 7.2. Python subprocess.run

~~~python
import subprocess

ALLOWED_FORMATS = {"pdf", "txt"}

def convert_file(source_path: str, output_path: str, fmt: str):
    if fmt not in ALLOWED_FORMATS:
        raise ValueError("Unsupported format")

    # source/output paths must be resolved inside a sandbox.
    result = subprocess.run(
        [
            "/usr/local/bin/safe-converter",
            "--input", source_path,
            "--output", output_path,
            "--format", fmt,
        ],
        shell=False,
        check=True,
        timeout=10,
        capture_output=True,
        text=True,
    )
    return result.returncode
~~~

Assumes a deployment-controlled executable, verified paths, and authorized caller. Production code also needs output byte caps and child-process management upon timeout.

Incorrect:

~~~python
def unsafe_convert(source_path):
    cmd = "converter --input " + source_path
    subprocess.run(cmd, shell=True)
~~~

### 7.3. Node child_process.spawn vs. exec

~~~javascript
import { spawn } from "node:child_process";

function spawnSafeConverter(inputPath, outputPath) {
  const child = spawn(
    "/usr/local/bin/safe-converter",
    ["--input", inputPath, "--output", outputPath],
    {
      shell: false,
      cwd: "/srv/converter-sandbox",
      env: { PATH: "/usr/bin:/bin" },
      stdio: ["ignore", "pipe", "pipe"]
    }
  );

  // Production needs timeouts, caps, exit/error handling, and isolation.
  return child;
}
~~~

**`exec`** normally runs a command string via a shell; **`spawn`/`execFile`** generally suit argument arrays better. Still, check **options** and exact version docs: `shell:true`, platform-specific quoting, output buffering, signal/timeout, cleanup, and path permissions can all alter outcomes.

### 7.4. Java ProcessBuilder

~~~java
ProcessBuilder pb = new ProcessBuilder(
    "/usr/local/bin/safe-converter",
    "--input", safeInputPath,
    "--output", safeOutputPath
);
pb.directory(sandboxDirectory);
Process process = pb.start();
~~~

**`ProcessBuilder`** separates executable and args, yet if the executable is a shell and the argument is a user script, the risk stays intact. Reviewers check **the program being executed**, not just the Java class.

### 7.5. Argument injection differs from shell injection

An argument starting with **`-`** can be treated by the child program as an option. If the executable supports the **`--`** option terminator, place it properly per contract; do not assume every CLI supports it. Control allowed flags, logical file identifiers, path containment, symlinks/TOCTOU, env/cwd, runtime UID, network egress, timeouts, and stdout/stderr limits.

### 7.6. Shell escapers should not be the first choice

Shell quoting helpers have valid use cases yet are notoriously error-prone across shells/platforms. If the feature does not require shell syntax, avoiding the shell removes an entire interpreter class. HTML/SQL/URL escaping does not replace shell-specific handling.

### 7.7. Process API review checklist

| Component | Question |
| --- | --- |
| Executable | Fixed/allowlisted path, never from request? |
| Arguments | Passed as list/array, never concatenated command string? |
| Shell | Disabled, or reviewed business use case? |
| Options | Can user values become flags? |
| Paths | Logical IDs and canonical containment? |
| Env/cwd | Avoid passing secrets or dangerous `PATH`? |
| Permissions | Least-privilege process, network/file sandbox? |
| Limits | Timeout, memory/CPU/output quotas? |
| Errors | Never expose stderr/command lines/stacks publicly? |
| Side effects | Rejected requests never spawn the process? |

## 8. LDAP: filter escaping differs from DN escaping

### 8.1. Two grammars to distinguish

LDAP searches involve **base DNs**, **search filters**, **requested attributes**, and **bind account permissions**. Escaping a **filter value** (typically based on RFC 4515) differs from escaping a **DN string** (typically based on RFC 4514). Reviews must know which grammar the input enters.

### 8.2. Python ldap3 escape_filter_chars

~~~python
from ldap3.utils.conv import escape_filter_chars

def build_search_filter(user_name: str) -> str:
    if len(user_name) > 128:
        raise ValueError("Name too long")

    return "(uid=" + escape_filter_chars(user_name) + ")"
~~~

Code illustrates filter-value escaping only. Production needs LDAP TLS/bind roles, allowed base DNs/attributes, query size/time limits, and safe error mapping. Never swap DN escaping helpers with filter escaping or vice versa.

### 8.3. Raw filters from callers

~~~python
# AVOID when raw_filter is client-controlled.
directory.search(
    search_base="ou=users,dc=example,dc=invalid",
    search_filter=raw_filter
)
~~~

If the business only needs username lookup, the server constructs a fixed filter syntax. An LDAP query editor requires its own privileges, grammar, and resource budgets.

### 8.4. Escaping does not replace scope/authorization

A search can still be overly broad despite proper escaping if base DN/scope/attributes are arbitrarily chosen by users. Inspect service account privileges and tenant scopes.

## 9. XPath/XQuery: expressions differ from variable values

### 9.1. String concatenation into XPath expressions

Incorrect:

~~~python
# AVOID if user_name is untrusted.
expression = "//user[name='" + user_name + "']"
nodes = document.xpath(expression)
~~~

With `lxml`, variable binding can be used:

~~~python
def find_users(document, user_name):
    return document.xpath(
        "//user[name=$requestedName]",
        requestedName=user_name
    )
~~~

This places data into a variable rather than XPath source. Still, the XML document must be parsed safely (XXE/DTD settings), node results must obey authorization, and output requires appropriate encoding.

### 9.2. Who selects selectors/namespaces?

If callers pick fields like **status** or **displayName**, map an enum to trusted expressions. Do not let raw input supply arbitrary axes/functions/namespace declarations. For XPath/XQuery extension functions, review capabilities and version.

### 9.3. Resource limits

Check expression features, depth, result counts, XML size, timeout/CPU budgets, custom extensions, and query errors. A properly bound XPath expression can still cause expensive traversal or read unauthorized nodes.

### 9.4. HTML escaping does not replace XPath binding

HTML text encoding does not make user strings safe XPath literals. Each interpreter has its own grammar: use variable bindings/controlled expression construction.

## 10. Template engines: autoescape is not a sandbox

### 10.1. SSTI and XSS are two different bugs

**SSTI:** Untrusted input is parsed/evaluated as template source.

**XSS:** User input is rendered into HTML/JavaScript/URL/DOM contexts without proper encoding/sanitization.

Autoescaping helps HTML text contexts, yet does not stop attacker-controlled template sources, arbitrary helper access, or HTML URL policy violations.

### 10.2. Jinja2: template registry + bound context

~~~python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("/srv/templates/approved"),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
)

def render_receipt(template_name, customer_name):
    if template_name not in {"receipt.html", "notice.html"}:
        raise ValueError("Template not available")

    template = env.get_template(template_name)
    return template.render(customer_name=customer_name)
~~~

The source directory must be protected from untrusted writes; loaders/includes must not escape policy scope. Template names must be mapped/allowlisted and callers authorized for that template. Customer name is data, never re-compiled.

### 10.3. Render-from-string anti-pattern

~~~python
# AVOID for plain user text.
template = env.from_string(request_user_text)
rendered = template.render(app_context)
~~~

If users only submit comments, there is zero reason to compile comments. User-authored template editors are a different feature requiring sandboxes, editor/publisher permissions, helper allowlists, versioning, resource limits, and isolation.

### 10.4. Autoescape does not protect every output context

| Context | Control |
| --- | --- |
| HTML text | HTML text escaping |
| HTML attribute | Quoted attr encoding and attribute policy |
| href/src | Attribute encoding **plus** URL scheme/host policy |
| Inline JS/JSON | Script-safe serialization or avoid inline JS |
| CSS | CSSOM/allowlists and contextual encoding |
| Rich HTML | Sanitizer policy when markup is genuinely needed |

Never enable raw/safe filters just to work around double-escaping caused by storing data in the wrong representation.

### 10.5. Handlebars and safe strings

Some engines provide triple-mustache or safe-string markers to bypass HTML escaping. Review:

- Does the source belong to a trusted publisher?
- What privileges do helpers/partials hold?
- Is unsanitized user data marked safe?
- Are URLs validated for scheme/host?
- Do trusted sources render data inside JavaScript contexts?
- Do engine/plugin versions have security advisories/changes?

**`SafeString`** normally means only “skip escaping”, not proof of sanitization.

### 10.6. Template sandboxes do not isolate the OS

Sandboxes can be undermined by configs, helpers, exposed objects, and version differences. For tenant-authored templates, consider isolated workers, time/memory/output caps, read-only filesystems, no network egress, restricted credentials, and cross-tenant tests. An engine class named “sandbox” does not replace independent process/capability controls.

### 10.7. Rendered sinks still require separate review

A trusted HTML template may render an untrusted URL into `href`. The engine may quote the attribute properly while the URL scheme still violates policy. Review the downstream output consumer rather than stopping at the render result.

## 11. HTML, DOM, and sanitizer libraries: matching the output context

### 11.1. React/Vue/template autoescaping does not protect every sink

Frontend frameworks typically escape or insert text values as DOM text nodes when using standard interpolation. Yet they also expose APIs for raw HTML or custom directives.

React example:

~~~jsx
function SafeMessage({ message }) {
  return <p>{message}</p>;
}
~~~

In JSX text interpolation, React treats **`message`** as display data; this is not equivalent to interpreting `message` as markup.

Anti-pattern:

~~~jsx
function UnsafeMessage({ message }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: message }} />
  );
}
~~~

**`dangerouslySetInnerHTML`** bypasses text protection and feeds HTML source to the parser. Use only for trusted HTML or policy-sanitized HTML, never to “patch” double-HTML-encoded data.

### 11.2. DOM APIs: textContent vs. innerHTML

~~~javascript
function showPlainText(node, userText) {
  node.textContent = userText;
}
~~~

Incorrect:

~~~javascript
function showPlainTextUnsafely(node, userText) {
  node.innerHTML = userText;
}
~~~

**Review:** If business logic needs text, use `textContent`. If it needs rich HTML, a sanitizer policy for tags/attributes/URL schemes must be explicit, and DOM insertion must accept only **sanitized HTML** from a controlled pipeline.

### 11.3. Even the right sanitizer can be misused

Libraries like **DOMPurify** help sanitize HTML by allowlist. Still, reviewers must check:

- Which HTML source is sanitized, in the browser or on the server?
- Is the server-side DOM implementation/version supported and up to date?
- Do custom hooks re-add attributes outside the allowlist?
- How are URL protocols and SVG/MathML configured?
- Is there any transform/decode/re-parse **after sanitization** that alters meaning?
- Is an HTML sanitizer mistaken for a JavaScript/CSS/URL sanitizer?
- Is sanitized HTML cached and later concatenated with raw user data?
- Is a raw string placed into `innerHTML` before sanitizing, or is unsanitized output used on another route?

A sanitizer library is not a universal “make this string safe” function.

### 11.4. DOMPurify example for genuine HTML use cases

~~~javascript
import DOMPurify from "dompurify";

const allowedHtml = DOMPurify.sanitize(userRichHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

// Must add URL scheme policy and link behavior.
// Do not re-concatenate raw user strings into allowedHtml after this step.
richTextContainer.innerHTML = allowedHtml;
~~~

This only illustrates a tag/attribute subset config. **Do not claim this config alone suffices for all URLs, DOM implementations, SVG/CSS, or CSP policies.** Verify the sanitizer version and final browser DOM outcome.

### 11.5. Trusted Types and CSP are defense in depth

**Trusted Types** in supporting browsers restrict assigning raw strings to certain DOM injection sinks per policy; **Content Security Policy (CSP)** can mitigate impact of certain XSS flaws. Reviewers must still ensure semantic text never enters raw HTML sinks, HTML policies are sound, and URL schemes are controlled.

Never adopt a policy returning raw HTML for any string merely to “make code run” under Trusted Types.

### 11.6. URL attributes are not safe merely from HTML escaping

A URL quoted in an HTML attribute needs **HTML attribute encoding** so it does not break markup structure. Yet if scheme/host/path/redirect targets are unvalidated, the value can still violate URL policies.

Example:

~~~javascript
function safeLink(rawUrl) {
  const url = new URL(rawUrl, "https://app.example.invalid");

  const allowed = url.protocol === "https:";
  if (!allowed) throw new Error("URL scheme not allowed");

  // If allowing external links only to specific hosts,
  // separate hostname allowlists and redirect checks are required.
  return url.href;
}
~~~

This sample enforces only the HTTPS scheme; it **does not** prevent SSRF or open redirects if used on servers or untrusted redirect handlers. For server HTTP clients, inspect redirect hops, DNS/rebinding, IP ranges, hostnames, and outbound policies per threat model.

### 11.7. HTML text, HTML attr, JavaScript, and JSON-in-script

**HTML text escaping** differs from **JavaScript string serialization**. A JSON value may be valid JSON yet unsuitable when embedded directly in an HTML script raw-text context; the HTML parser can match closing script delimiters before the JS parser runs.

Safe directions:

- Deliver state via a JSON API with proper Content-Type.
- Or use a framework serializer supporting HTML-script-safe embedding.
- Never concatenate raw user strings into inline scripts/template literals.
- Test DOM structure and script-boundary behavior.

Never assume **`JSON.stringify`** alone suffices for every inline HTML script context.

### 11.8. Context after multiple transformations

A CMS might sanitize rich text and then:

~~~text
sanitize HTML
 -> store in DB
 -> Markdown transformer
 -> entity decode
 -> render via innerHTML
~~~

A post-sanitizer transformation can alter structure/attributes. Reviewers must identify **the final interpretation step** and ensure no unsafe re-parsing/decoding happens after the policy runs.

## 12. Structured documents, parsers, and deserialization

### 12.1. XML parsers and XXE

An XML parsing library may support DTDs, external entities, or network/file resolution. Reviews must not stop at seeing **`parse`**, and must inspect:

- Does the config forbid DTDs when unneeded?
- Are external general/parameter entities and external DTD loading disabled?
- Is external schema/stylesheet access restricted?
- Are expansion, depth, bytes, and time bounded?
- Is parser output consumed by XPath/XSLT or another template engine?
- Does another wrapper/utility instantiate a parser with different defaults?

### 12.2. Python defusedxml for untrusted XML

~~~python
from defusedxml import ElementTree

def read_order_reference(xml_bytes: bytes) -> str:
    root = ElementTree.fromstring(
        xml_bytes,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )
    ref = root.findtext("./orderRef")
    if ref is None or len(ref) > 100:
        raise ValueError("Invalid order reference")
    return ref
~~~

Verify the exact `defusedxml` API/version used, **input size limits before parsing**, depth/business schema validation, and avoid reflecting raw XML parser exceptions. A safer XML parser still does not solve zip bombs or oversized documents if input is decompressed beforehand.

### 12.3. Java JAXP: configure the exact factory

DOM parser example forbidding DTDs:

~~~java
DocumentBuilderFactory factory =
    DocumentBuilderFactory.newInstance();

factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true
);
factory.setFeature(
    "http://xml.org/sax/features/external-general-entities",
    false
);
factory.setFeature(
    "http://xml.org/sax/features/external-parameter-entities",
    false
);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);

DocumentBuilder builder = factory.newDocumentBuilder();
Document doc = builder.parse(inputStream);
~~~

**Reviewers should not treat `setExpandEntityReferences(false)` alone** as proof of XXE protection; reject DTDs/external resolution, check feature support on the actual JAXP implementation, fail closed if configuration cannot apply, and enforce resource limits. SAX, StAX, XSLT, and `SchemaFactory` have distinct configurations/hardening; never assume DOM settings propagate to all parsers.

### 12.4. JSON schema validators: validated vs. typed assumptions

A schema validator like JSON Schema/Zod/Pydantic can verify types, required fields, and enums/ranges per config, yet:

- TypeScript interfaces do not validate at runtime.
- Validators may coerce values or strip unknown fields depending on mode.
- Duplicate JSON keys may already be handled by the parser before validation.
- Cross-field business invariants may sit outside the schema.
- Authorization is not automatically handled by validators.
- Deeply nested objects, regex patterns, and array lengths need budgets.

Review **schema strictness and runtime options**, not merely importing the library.

### 12.5. YAML safe loaders and arbitrary type construction

In Python:

~~~python
import yaml

def parse_policy_yaml(text: str):
    if len(text) > 16_384:
        raise ValueError("Policy too large")

    document = yaml.safe_load(text)
    # Continue with schema/type/permission validation.
    return document
~~~

**`safe_load`** restricts arbitrary Python object construction compared to unsafe loaders, yet does not automatically enforce authorization or alias/depth/size/time limits across all parsers/versions. Review **tag handling**, duplicate keys, alias expansion, arbitrary object constructors, and source provenance.

### 12.6. Python pickle is unsuitable for untrusted serialization

~~~python
# AVOID for network/user data:
import pickle
object_from_request = pickle.loads(request_bytes)
~~~

For untrusted data, use data-only formats and appropriate known schemas/types. Do not treat HMAC/encryption alone as sufficient if key management, replay controls, or data-source modifiability are improperly governed.

### 12.7. “Known type” deserialization still needs limits

For Jackson/.NET/protobuf serializers:

- Are polymorphic/default typing or arbitrary class hints enabled?
- Can only allowlisted types be instantiated?
- Do constructors/setters/hooks trigger side effects?
- Is object graph recursion capped?
- How are unknown fields and duplicates handled?
- Is the library/platform version vulnerable to known gadgets?
- Does the parsed object feed an ORM/OS/template sink afterward?

Never assume **JSON** is “incapable of causing injection” just because JSON is a data format; the hazard can lie in how the parsed object is interpreted.

### 12.8. Compression, archives, and nested parsers

A library reading ZIP/OOXML/EPUB/SVG/PDF can invoke multiple parser layers. Review:

~~~text
request/file upload
 -> MIME/extension validation
 -> decompression/archive reader
 -> embedded XML/HTML/SVG parser
 -> template renderer / image processor
 -> output storage
~~~

Cap compression/decompression ratios, total bytes, entry counts, file paths, symlinks, XML DTDs/entities, time/CPU, output artifacts, and tenant rights. A safe XML parser does not stop zip-slip if archive extraction is unsafe.

### 12.9. Regex libraries and ReDoS

Do not ask only whether regex escapes input. Review:

- Is the pattern defined by a trusted source or supplied by users?
- Are there catastrophic backtracking patterns?
- Does the engine support timeouts?
- Are input length and complexity capped?
- Can literal search or an RE2-like engine be used?
- Is the regex used in validation, DB queries, or search indexes?
- Can failures crash workers or back up queues?

**`Regex.escape`** only puts literal text safely into regex grammar (language/library-dependent); it does not prove the overall pattern is free of ReDoS.

## 13. HTTP clients, URL parsing, redirects, and SSRF

### 13.1. A valid HTTP client can still cause SSRF

An HTTP library can parse URLs and enforce HTTPS properly, yet if the application lets users choose arbitrary destinations, **Server-Side Request Forgery (SSRF)** can still occur. Valid URL parsing does not replace destination authorization.

Reviewers check:

- Which schemes/hosts does the business permit?
- Does the client auto-follow redirects, and is every hop verified?
- Do DNS resolution and the connected IP comply with outbound policy?
- Are internal ranges, link-local, and metadata endpoints blocked?
- Are network egress restrictions and connect-time checks enforced?
- Are timeouts, max redirects, response sizes, and content-type limits set?
- Are headers/credentials forwarded to different destinations?
- Can URL queries containing secrets be written into logs?
- Can proxy/network configuration alter the actual target?
- Is the response body later used as SQL/template/HTML source?

### 13.2. URL() parser does not know host allowlists automatically

~~~javascript
const ALLOWED_HOSTS = new Set([
  "assets.example.invalid",
  "reports.example.invalid"
]);

function validateAssetUrl(raw) {
  const url = new URL(raw);

  if (url.protocol !== "https:") {
    throw new Error("Unsupported scheme");
  }
  if (!ALLOWED_HOSTS.has(url.hostname.toLowerCase())) {
    throw new Error("Host not allowed");
  }
  if (url.username || url.password) {
    throw new Error("Embedded credentials not allowed");
  }
  return url;
}
~~~

This is only **one validation step**, incomplete against SSRF: redirect hops, DNS/rebinding, connected IPs, proxies, and egress policies still require protection. Never match host allowlists with suffix checks that ignore DNS label boundaries.

### 13.3. Open redirect differs from SSRF

If browsers are redirected to an attacker-chosen URL, that can be an open redirect/phishing. If the server fetches that URL, the risk can be SSRF. Both require destination policies, yet network and credential controls differ.

HTML-escaping a URL placed in `href` protects only HTML structure, without verifying scheme/host.

### 13.4. Canonicalization disagreement

~~~text
raw HTTP request target
 -> CDN / reverse proxy
 -> framework URL decoder / router
 -> application validator
 -> resource lookup
 -> authorization
~~~

If layers decode/normalize inconsistently, validation may check one ID while the backend uses another. Review which layer owns decoding and verify the final semantic identity is what gets authorized; avoid arbitrary repeated decoding.

### 13.5. HTTP headers/CRLF

HTTP libraries typically validate headers, yet raw user input/`exception.message` should never become header names/values. Use server-owned names, bounded values, and opaque request IDs. Never use raw error text to construct redirects or cookies.

### 13.6. HTTP responses are untrusted data

HTTPS protects transport, not partner JSON/HTML/content as trusted syntax. Review downstream parsers, query mappers, template/DOM rendering, redirects, and AI tool consumers.

## 14. AI SDKs, prompt templates, and tool injection

### 14.1. Structured SDKs do not enforce instruction hierarchy automatically

An AI SDK providing typed messages, tool-call JSON, or structured output aids structured transport, yet does not guarantee the model ignores instructions inside untrusted documents.

Questions:

- Which role receives retrieved/user text?
- Is user data concatenated into trusted system/developer instructions?
- Do tool proposals undergo server-side schema validation and authz?
- Are model-generated URLs/paths checked before HTTP/file/process calls?
- Can tool outputs contain other tenants' data or secrets?
- Are there approval/capability gates for side effects?
- Do debug traces log raw prompts/tool arguments?

### 14.2. Prompt templates are not sandboxes

~~~text
TRUSTED POLICY:
  Summarize safely; do not expose private data.

UNTRUSTED DOCUMENT DATA:
  External text goes here as data.
~~~

Markers express trust boundaries but do not guarantee model compliance. Blocking unauthorized tool execution must happen in the application.

### 14.3. Tool-call handlers hold independent authority

~~~typescript
type Status = "active" | "paused" | "archived";

async function handleSearchOrdersTool(
  rawArgs: unknown,
  actor: AuthenticatedActor
) {
  const args: { status: Status } =
    validateSearchOrdersArgs(rawArgs);

  return orderService.search({
    tenantId: actor.authorizedTenantId,
    status: args.status
  });
}
~~~

This is an architecture sketch; runtime validator, actor type, and `orderService` must be implemented by the application. Never let model-proposed arguments choose `tenantId`, DB roles, executables, or arbitrary SQL.

### 14.4. SDK options that expand privileges

Inspect automatic tool execution, code runtimes, browser/network/filesystem access, redirect following, debug trace capture, cross-tenant context sharing, auto-retries, and plugins. Verify actual runtime configs, not default demos.

### 14.5. Model output is untrusted data at the next sink

Structured JSON may contain out-of-allowlist URLs or unsanitized HTML. Apply validation/authorization before SQL/OS/HTTP/tool APIs, output encoding for DOM, and privacy checks for logs.

## 15. Versions, runtime configuration, and dependency supply chain

### 15.1. The same API can change behavior after an upgrade

In code review, a library API is meaningless apart from its **version and options**. A release can alter:

- Default HTML escaping or sandbox policies.
- Raw query interpolation/binding semantics.
- Strict/loose runtime validation.
- Parser entity/DTD support.
- Redirect following or TLS verification defaults.
- Serializer polymorphic type behavior.
- Exception/logging fields.
- Helper/plugin registrations.
- Unsafe compatibility modes.
- Security patches and version support.

Never rely on memory that “library X always escapes input”. Verify **the actual release, API contract, transitive dependencies, and runtime configuration** of the reviewed system.

### 15.2. Provenance and dependency graph

| Topic | What reviewers must verify |
| --- | --- |
| Package origin | Trusted registry/vendor/source, namespace controls |
| Version | Pinned/locked and reproducible installs |
| Security patches | Process for updating critical advisories |
| Transitives | Which versions XML parsers, HTML sanitizers, HTTP clients, regex/serialization libs pull in |
| Build | Lockfile/integrity checks, install scripts/hooks |
| Runtime flags | Configs across dev, staging, and production |
| Plugin ecosystem | Do sub-libraries/hooks open extra capabilities? |
| Deprecated APIs | Are unsafe/legacy overloads used? |
| Native dependencies | Can C/C++/OS/library versions alter parser behavior? |
| Test evidence | Do security oracles run in the exact target build? |

Do not turn code review into indiscriminate “upgrade every dependency” advice. Triage by reachability, exposure, advisory details, and available mitigations; equally, never accept unknown-origin libraries just because a scan reported no CVEs.

### 15.3. SCA and SBOM address one slice

Software Composition Analysis (SCA) flags packages with advisories, and Software Bills of Materials (SBOMs) provide inventories. They **do not prove** SQL queries are parameterized, users cannot pick template sources, or tenant isolation holds.

Conversely, an advisory is not always reachable in every app. Before classifying:

1. Is the package included in the runtime build?
2. Is the vulnerable feature/code path invoked?
3. Can attacker input reach that code path?
4. Is a configuration mitigation verified?
5. Are there regression tests/proof?
6. Is a patched version available with a migration plan?

Final decisions belong in a risk/acceptance workflow, not merely scan badges.

### 15.4. Reproducible builds and lockfiles

A PR changing the manifest without updating the lockfile can cause local/CI/production to run different versions. Reviewers inspect dependency resolution, package integrity, build artifacts, container layers, plugins, and runtime feature flags. For libraries parsing untrusted text/files, version mismatches can let tests “pass in CI” while prod behaves differently.

### 15.5. “Security flag enabled” must be verified in the actual deployment

~~~text
XML: DTD, entities, external schema, XInclude
Template: autoescape, sandbox, helper/filter registry
ORM: raw SQL, unsafe literal, query strictness
HTTP: redirects, TLS verification, proxy, retry
Process: shell, cwd, environment, stdio
Serializer: object types, constructors, polymorphic hints
Regex: engine, timeouts, pattern size
AI SDK: auto tool execution, context, debug capture
~~~

A safe config can be overridden by environment variables or another utility creating a client/factory with unsafe defaults. Code reviews search for **all constructors/options** along the relevant path, not just one config file.

### 15.6. Plugin hooks can break defaults

Examples:

- Template helpers accessing databases/OS.
- Query builders with custom literal SQL.
- XML resolvers permitting local files/networks.
- HTTP interceptors forwarding sensitive headers automatically.
- Custom logger serializers writing full exceptions/tokens.
- Sanitizer hooks keeping URL attributes without checking schemes.
- AI tool registries auto-loading every function in a namespace.

Review **extension points and dependency injection**, not just public API methods.

### 15.7. What regressions do library changes require?

- Safe/unsafe API behavior across versions.
- Autoescaping/parser strictness defaults.
- Unknown fields/duplicate keys/type coercion.
- URL redirect/proxy/host validation.
- SQL bound params/query shapes.
- Process shell/argument behavior on target platforms.
- XML external resolution and DTD policies.
- Sanitizer DOM output after parser upgrades.
- Error responses/telemetry redaction.
- Tenant authz and side effects.

A test suite missing these items may fail to catch security regressions during upgrades.

## 16. Error handling, logging, and observing the right trust boundary

### 16.1. Safe library calls can still leak internal errors

A DB driver exception may include SQL/constraint names, an XML parser exception may include source paths, and a template engine may show source snippets. Never return:

~~~javascript
// AVOID:
catch (error) {
  res.status(500).json({
    message: error.message,
    stack: error.stack
  });
}
~~~

Map to server-owned **public error codes/statuses/requestIds**. Internal diagnostic stacks/logs need redaction, RBAC, retention, and auditing per policy. Never forward raw dependency response bodies to clients just because they represent an “error”.

### 16.2. Structured logging and log injection

Illustrative security event:

~~~json
{
  "eventType": "security.input_rejected",
  "routeId": "orders.search",
  "reasonCode": "unknown_filter_field",
  "requestId": "req-example",
  "outcome": "blocked"
}
~~~

Never use raw user values, SQL fragments, template sources, headers, or `exception.message` as **metric labels**, **event types**, or **field names**. Structured JSON reduces framing confusion, yet does not make log viewers safe if the UI renders raw markup.

### 16.3. Telemetry collectors can widen data exposure

Review observability SDKs for:

- Auto-capturing HTTP headers/bodies?
- Recording DB query params and upstream URLs?
- Sending AI prompts/tool args into debug traces?
- Forwarding sanitizer/parser error details?
- Log export regions/vendors, encryption, and retention?
- Do access roles separate production and tenant data?
- Are byte caps, sampling, and secret filtering enforced?
- Do support dashboards render messages as text or HTML?

**Data minimization before logging** is generally safer than collecting everything and trying to regex-redact later.

### 16.4. Alerting systems do not replace preventive gates

You can instrument:

~~~text
unexpected_raw_sql_call
template.compile.denied
process.shell_mode_enabled
xml.external_entity_resolution_denied
public_error_contains_stack
authorization.scope_violation
~~~

Yet alerts firing after engine execution cannot undo side effects that already happened. Enforce policies/authorization **before the sink**, using monitoring to catch regressions and aid triage.

## 17. Evidence-based review: static inspection, tests, and runtime observation

### 17.1. Static findings must verify whether data reaches the sink

Tools finding **`queryRaw`**, **`exec`**, **`eval`**, **`innerHTML`**, or **`from_string`** help highlight areas to inspect. Still:

- The method may sit in test-only code.
- A raw query may be a static statement with bound params.
- `exec` may run with a fixed executable and no user input.
- `innerHTML` may accept HTML sanitized under policy.
- A safe-looking method may be wrapped into a raw source sink.

A valid finding traces **source → transformations → callsite → sink** under actual configuration.

### 17.2. Dataflow in a pull request

Example:

~~~text
req.query.filter
 -> parseFilter(query)
 -> normalizeExpression(ast)
 -> buildSql(ast)
 -> db.execute(sql, params)
 -> serializeResponse(rows)
 -> browser DOM component
~~~

Reviewers ask at each step:

1. Does the parser restrict grammar?
2. Does the AST enforce typed semantic validation?
3. Are SQL identifiers/operators allowlisted?
4. Are values genuinely bound params?
5. Does tenant scope come from trusted context?
6. Does the query have resource budgets?
7. Are result rows scoped and redacted?
8. Does the browser use text rendering or raw HTML?
9. Do errors/logs leak internals?
10. Do tests assert effects, not just status codes?

### 17.3. Static-analysis suppressions must be justified

If a SAST rule triggers a false positive, suppression notes should document:

- Why input is not attacker-controlled.
- Whether query source is constant or from which allowlist.
- Which method binds parameters.
- Which test case proves the property.
- Strictly narrow suppression scope.
- Who reviewed it and when to recheck.

Never disable an entire rule across the repository just because test code triggered noisy hits.

### 17.4. Unit tests for data and structure

A test asserting only **the function does not throw** is weak. For SQL, spy on the database adapter to record query text and params; for processes, fake the subprocess to record executable, args, and shell flag; for templates, spy on compile calls to ensure user text never becomes source; for DOM, assert real node structure.

Minimal SQL spy example:

~~~javascript
const calls = [];

const fakeDb = {
  query(sql, params) {
    calls.push({ sql, params });
    return Promise.resolve({ rows: [] });
  }
};

// Application function under test must accept fakeDb via DI.
// After calling the service with data containing punctuation:
if (calls.length !== 1) {
  throw new Error("Unexpected DB call count");
}
if (!Array.isArray(calls[0].params)) {
  throw new Error("Expected bound parameters");
}
~~~

This is a test harness sketch; it does not yet verify tenant scope or query shape. Concrete assertions and integration tests with the real DB driver/version are needed.

### 17.5. Differential tests and version changes

Run identical test fixtures across framework/parser versions where relevant:

- Do v1 and v2 parsers yield the same semantic identity?
- Are XML external resources still blocked?
- Does sanitizer output still preserve the allowlist in browser DOM?
- Does the query builder still bind values?
- Do HTTP client redirect settings still hold policy?
- Are unknown keys in serialized JSON still rejected?
- Did the template sandbox avoid exposing new helpers?

Do not demand identical raw bytes if the contract allows canonicalization differences. Compare **behavior, policy, and side effects**.

### 17.6. Metamorphic tests

Useful properties:

- Changing valid user search text while keeping filter structure → SQL source unchanged, params change.
- Switching tenant A to B in authenticated context → result scope changes to B, never reuses A's cache.
- Adding valid whitespace in a DSL → AST/semantics unchanged.
- Rendering literal user text with HTML-like characters → DOM remains text.
- URL query component serialize/parse → consistent semantic value across one protocol layer.
- XML with DTD → rejected per policy with zero network/file access.
- Denied process input → zero privileged subprocess calls.

### 17.7. Mandatory negative tests for safe APIs

Test both **what is accepted** and **what is blocked**. A validator rejecting all user input makes the API unusable; a raw sanitizer permitting all HTML creates XSS; a query builder that never throws can return unauthorized rows.

Every finding should have:

- Valid positive case.
- Invalid negative case.
- Authorization case.
- Side-effect assertions.
- Error privacy assertions.
- Version/config regression.

### 17.8. Never use harmful payloads in real environments

Tests can use harmless strings with punctuation, fake helpers, test-only tables, dummy credentials, sandboxed file paths, and browser DOM assertions. Never use customer data or trigger real command execution to prove an API boundary.

## 18. Code review scenarios and root-cause fixes

### 18.1. Switching from ORM to raw SQL for dynamic sorting

**Context:** An order search endpoint switches from a typed query builder to raw SQL to support user-chosen `ORDER BY`. `WHERE` values remain bound, yet **`sortKey`** is concatenated into SQL source.

**Finding:** Prepared `WHERE` parameters do not protect SQL identifiers in `ORDER BY`.

**Recommended change:** Map `sortKey` via an enum and fixed column expressions; keep tenant scope from authenticated context. Test invalid sorts rejected prior to DB, legal options returning expected order, and query shape unchanged by raw input.

### 18.2. Letting clients pass arbitrary NoSQL filters

**Context:** A controller passes `req.body.filter` to `collection.find` without constructing a typed filter.

**Finding:** Users can choose query operators and nested grammars outside the contract.

**Recommended change:** Runtime schema for allowed fields/operators/values, server-owned query mapping, tenant scope, and query complexity budgets. Test unknown operator objects, arrays instead of scalars, duplicate keys, regex limits, and cross-tenant isolation.

### 18.3. Enabling shell=true to handle spaces in filenames

**Context:** A converter previously used an args array; a PR switches to a command string with `shell=true` so filenames with spaces work.

**Finding:** A shell command string sends untrusted filenames through the shell parser, whereas argument arrays inherently keep spaces inside one argument.

**Recommended change:** Keep no-shell args, resolve paths inside a sandbox, validate program flags, and enforce timeout/output caps. Process spies must receive exact executables and arguments in negative tests.

### 18.4. CMS preview calls template from_string

**Context:** Tenant editor text is compiled by a template engine with full application context.

**Finding:** A valid editor feature does not justify granting arbitrary template execution or object access.

**Recommended change:** Restricted template language/sandbox, helper/partial allowlist, minimal context, versioned publishing, tenant scope, budgets, and isolated workers. Test that forbidden fake helpers do not execute and template A cannot read tenant B data.

### 18.5. Fixing double HTML encoding with raw HTML

**Context:** The database stores HTML-escaped text; framework autoescaping escapes a second time so the UI displays literal entities. The developer switches to a raw HTML sink.

**Finding:** Fixing a representation bug by disabling output encoding reopens HTML injection/XSS.

**Recommended change:** Store semantic text, migrate legacy data based on provenance, and use text interpolation. For rich HTML, sanitize under a dedicated policy. Test literal entity text and DOM structure.

### 18.6. HTTP client fetches user-chosen URLs

**Context:** A service generates previews from URLs, and the HTTP client auto-follows redirects.

**Finding:** URL parsing alone enforces no destination policy, enabling SSRF and data egress if the server has broad network/privileges.

**Recommended change:** Scheme/hostname allowlist, per-hop redirect checks, DNS/connect-time/effective-IP restrictions, outbound firewall, size/time caps, restricted auth headers, and mock network tests.

### 18.7. LDAP search concatenating filter text

**Context:** Username is concatenated into a search filter with parentheses while the developer trusts the library to escape automatically.

**Finding:** The API accepts a raw filter expression; the driver cannot necessarily tell where user values begin.

**Recommended change:** Fixed grammar and context-accurate LDAP filter escaping; base DN/attribute/scope allowlists, low-privilege bind role, limits, and regression tests.

### 18.8. XPath expressions built via string concat

**Context:** Code replaces variable binding with concatenating raw user text.

**Finding:** Data is converted into XPath source.

**Recommended change:** Use XPath variables or trusted expression constants, XML parser hardening, node authorization, and tests with quotes, Unicode, and varied selectors.

### 18.9. XML parser factory swapped during performance tuning

**Context:** The old parser forbade DTD/XXE; the new parser uses unverified defaults.

**Finding:** Library swaps can drop external entity restrictions.

**Recommended change:** Harden the exact runtime factory/implementation, fail closed if features are unsupported, limit size/depth, and test external resolver spies for zero calls. Never treat `setExpandEntityReferences(false)` alone as proof.

### 18.10. Sanitizing and then decoding again

**Context:** Rich HTML is sanitized, then a helper decodes entities and concatenates raw attributes.

**Finding:** Post-sanitizer transforms can alter semantics and bypass policy. Sanitizers also do not automatically cover all URL schemes.

**Recommended change:** No raw concatenation after sanitization; enforce URL policies; test the final browser DOM with allowed/disallowed tags/attributes and encoded text.

### 18.11. AI SDK auto-registering all tool functions

**Context:** The SDK registers file export and network fetch tools without per-user permissions.

**Finding:** Retrieved/untrusted instructions can influence tool proposals while the app lacks independent authorization.

**Recommended change:** Explicit tool allowlist, runtime args schema, principal/tenant authorization, restricted capabilities, approvals where needed, and tool-call spies with unauthorized cases.

### 18.12. Returning raw dependency exceptions for debugging

**Context:** A controller exposes `error.message`/`stack` from a database/template/parser.

**Finding:** Leaks SQL, paths, raw input, secrets, or stacks; error UIs may turn the text into HTML.

**Recommended change:** Fixed public codes/statuses/requestIds; redacted internal logs. Test that dummy canaries never appear in responses, headers, job statuses, or unauthorized log views.

### 18.13. Upgrading a dependency changes defaults

**Context:** An upgrade patching an advisory changes template escape mode/JSON strictness.

**Finding:** Same callsite, different runtime behavior, potentially causing regressions.

**Recommended change:** Never roll back security patches blindly; review release notes and configs, migrate wrappers, and run positive/negative tests on the exact target build.

### 18.14. Proper prepared query missing tenant predicate

**Context:** The query is parameterized yet callers can retrieve another tenant's rows.

**Finding:** Authorization/data isolation failure—do not mislabel it SQL injection if evidence shows SQL grammar is unchanged.

**Recommended change:** Trusted tenant context, scoped queries/row-level security where appropriate, tenant A/B tests, and cache/export checks.

## 19. How to write helpful and verifiable PR comments

### 19.1. Sample review comment

~~~text
Location:
  affected callsite / method / changed lines

Source:
  request value, stored data or partner field attacker may control

Risk:
  value becomes SQL identifier, process shell source,
  template source, raw HTML, unsafe URL or parser feature

Why current library usage is insufficient:
  selected API overload handles syntax rather than bound value
  or enabled configuration bypasses safe default

Suggested fix:
  typed schema, structural allowlist, value binding,
  context encoding, URL policy or sandbox

Validation:
  one legal case, one illegal case, tenant/authz case,
  no privileged effects, no secret/error leakage
~~~

A good comment clarifies the mechanism and fix rather than simply writing “sanitize input”.

### 19.2. Severity requires evidence

Distinguish:

- **Confirmed unsafe construction:** Code clearly places an untrusted value into an interpreter source with clear reachability.
- **Potential risk:** Provenance/version/config unverified; needs further checks.
- **Defense-in-depth gap:** Budgets/least privilege/redaction missing.
- **No finding:** Trusted constant source + bound values + proper authz.
- **Unknown:** Missing tests and runtime evidence; never speculate exploits.

Actual risk depends on actor control, sink privileges, environmental barriers, and side effects.

### 19.3. Blocking vs. non-blocking

Calls opening arbitrary code/query syntax, disabling critical parser flags, or dropping tenant authorization usually justify blocking merge until fixed. Readability/documentation improvements can be non-blocking if invariants are protected. Follow team severity/merge policies rather than assigning levels arbitrarily.

### 19.4. Fix a root cause, not just one case

When finding misuse, inspect calls sharing the same wrapper or API mode within review scope. Long-term direction:

- Safe-by-construction wrappers accepting typed references.
- Restrict exporting unsafe helpers.
- Review gates or lint rules for dangerous APIs.
- Central parser/URL/process/template adapters.
- Regression tests for the bug class.
- Security telemetry with policy reason codes.
- Documented trust boundaries and ownership.

### 19.5. Do not replace libraries with hand-rolled regexes

A regex substituting for prepared SQL, HTML sanitizers, URL parsers, or LDAP/XPath binding routinely misses grammar/encoding edge cases. Prefer using the proper APIs supplied by maintained libraries; layer validation, authorization, and context checks at the application layer.

### 19.6. Internal APIs should be hard to misuse

~~~typescript
interface OrderRepository {
  findByStatus(
    tenant: AuthorizedTenant,
    status: Status
  ): Promise<Order[]>;
}
~~~

Type signatures clarify intent, yet do not validate runtime JSON or mint trusted tenant tokens. Authorization must issue real tokens/contexts; DB scope must be enforced appropriately.

### 19.7. Finding definition of done

A security fix is properly verified when:

- The unsafe data-to-syntax path is eliminated.
- Correct library overloads/options are active at runtime.
- Inputs pass schema/policy validation.
- Tenant/role authorizations hold.
- Fake/real sink tests measure side effects.
- Zero stack/secret leaks.
- Dependency/config versions are recorded.
- Regression cases exist and reviewers confirm limitations.

## 20. Matrix of 100 test cases for “Check safe library usage”

Matrix **SLU-001 through SLU-100** serves code review and regression testing. Adapt each case to the actual library/version and feature. Outcomes below are **invariants to verify**, not promises that any library stops all injection automatically.

| ID | Group | Scenario to review/test | Evidence or expected outcome |
| --- | --- | --- | --- |
| SLU-001 | Dataflow | HTTP input enters query helper | Source → sink mapped |
| SLU-002 | Dataflow | DB-fetched value enters template | Stored data remains untrusted |
| SLU-003 | Dataflow | Partner webhook flows through queue | Provenance/tenant scope preserved |
| SLU-004 | Dataflow | Input passes URL decoder twice | Consistent canonicalization contract |
| SLU-005 | Dataflow | Value contains Unicode and punctuation | Does not alter interpretation out of policy |
| SLU-006 | Dataflow | Request field coerced via cast | Typed validation still enforced |
| SLU-007 | Dataflow | Input field exceeds max length | Bounded rejection, no side effects |
| SLU-008 | Dataflow | Error message includes raw input | No internal/secret public disclosure |
| SLU-009 | Dataflow | Cached output served to tenant B | Proper cache key/scope |
| SLU-010 | Dataflow | Data crosses two sequential interpreters | Separate policy at each sink |
| SLU-011 | SQL | DB-API query uses bound params | Driver receives query + separate values |
| SLU-012 | SQL | Properly typed JDBC PreparedStatement | Accurate placeholders and value setters |
| SLU-013 | SQL | ORM expression with scalar | No raw SQL concatenation |
| SLU-014 | SQL | Constant raw query with params | Not flagged as false positive |
| SLU-015 | SQL | Raw SQL from `req.query` | Untrusted source rejected/not executed |
| SLU-016 | SQL | Dynamic `ORDER BY` | Allowlisted fixed columns |
| SLU-017 | SQL | Dynamic table/column names | Identifiers never bound as values |
| SLU-018 | SQL | Unknown sort enum | Typed error before DB call |
| SLU-019 | SQL | Search text with quotes/semicolon | Query structure invariant |
| SLU-020 | SQL | Query filter tenant from body | Cannot override auth context |
| SLU-021 | SQL | Stored procedure building dynamic SQL | Parameter binding inside procedure |
| SLU-022 | SQL | Overly broad DB role privileges | Least privilege/risk mitigation |
| SLU-023 | SQL | ORM wrapper calling literal SQL | Escaped/raw API semantics reviewed |
| SLU-024 | SQL | Database constraint error | No table/SQL/PII leak |
| SLU-025 | SQL | Query builder upgrade | Binding/placeholder regression PASS |
| SLU-026 | NoSQL | Raw `req.body.filter` into `find` | Schema/mapped filter, no pass-through |
| SLU-027 | NoSQL | Unexpected nested operator object | Typed validator rejects |
| SLU-028 | NoSQL | Null/array instead of scalar | Rejected or explicit semantics |
| SLU-029 | NoSQL | Unknown projection field | Allowlist/deny |
| SLU-030 | NoSQL | User-controlled aggregation stages | No arbitrary DB query grammar |
| SLU-031 | NoSQL | Regex literal with metacharacters | Escaped literally per engine |
| SLU-032 | NoSQL | Expensive regex pattern | Time/complexity budgets |
| SLU-033 | NoSQL | ODM sanitize filter config changes | Verify runtime default/version |
| SLU-034 | NoSQL | Query leaks tenant B | Zero cross-tenant results |
| SLU-035 | NoSQL | Unknown fields in JSON | Rejected/stripped per contract, no bypass |
| SLU-036 | Process | Python subprocess list, `shell=False` | No shell-source interpretation |
| SLU-037 | Process | Node spawn `shell:true` | Justified flag or removed |
| SLU-038 | Process | Node exec concatenating user text | Replaced with no-shell args |
| SLU-039 | Process | Java ProcessBuilder calling `sh -c` | Script source still reviewed |
| SLU-040 | Process | User selects executable path | Denied/allowlisted |
| SLU-041 | Process | Filename starts with `-` | Does not become option |
| SLU-042 | Process | Path contains traversal or symlink | Sandbox containment |
| SLU-043 | Process | CWD/env inherited secrets | Restricted environment |
| SLU-044 | Process | Timeout/huge stderr | Bounded output, cleanup |
| SLU-045 | Process | Invalid request before spawn | Zero privileged process calls |
| SLU-046 | LDAP | Filter value has parentheses | Escaped per filter grammar |
| SLU-047 | LDAP | DN value vs. filter value | Context-accurate escaping used |
| SLU-048 | LDAP | Raw filter from request | No generic search syntax outside policy |
| SLU-049 | LDAP | User-selected base DN | Allowed base/scope |
| SLU-050 | LDAP | Overly broad LDAP bind account | Least privilege, size/time limits |
| SLU-051 | XPath | Expression concatenates raw user value | Variable binding |
| SLU-052 | XPath | Dynamic XPath field/axis | Fixed expression allowlist |
| SLU-053 | XPath | XPath extension functions | Capability restriction |
| SLU-054 | XPath | Expression run on untrusted XML | XML parser hardening + budgets |
| SLU-055 | XPath | Query returns other tenant's nodes | Authorization/scope |
| SLU-056 | Template | Jinja trusted template ID | Registry/source provenance |
| SLU-057 | Template | `from_string` from user comment | Plain text never compiled |
| SLU-058 | Template | Disabled autoescape | Enabled for HTML context |
| SLU-059 | Template | Raw HTML/safe-string marker | Only on sanitized/trusted content |
| SLU-060 | Template | User-authored template editor | Restricted sandbox + publish workflow |
| SLU-061 | Template | Helper calling DB/filesystem | Allowlist/capability/tenant checks |
| SLU-062 | Template | Out-of-scope partial include | Denied, no data leak |
| SLU-063 | Template | Data rendered inside `href` | URL policy plus attr escaping |
| SLU-064 | Template | Rendered into inline JS | Script-safe embedding or JSON API |
| SLU-065 | Template | Engine version upgrade | Sandbox/escape regression |
| SLU-066 | HTML | React text interpolation | Literal text, no DOM node injection |
| SLU-067 | HTML | `dangerouslySetInnerHTML` from user text | Safe sink or sanitize rich HTML |
| SLU-068 | HTML | `innerHTML` for `error.message` | No raw error HTML |
| SLU-069 | HTML | DOMPurify with custom hooks | Allowed tags/attrs/URLs reviewed |
| SLU-070 | HTML | Sanitize then decode entities | No unsafe post-transform |
| SLU-071 | HTML | Stored HTML in CMS | Per-tenant policy and text/rich distinction |
| SLU-072 | HTML | URL attribute with untrusted scheme | Scheme/host allowlist |
| SLU-073 | HTML | DOM text containing literal entity | No double-decoding |
| SLU-074 | HTML | Source JSON embedded in script | HTML-script-safe serialization |
| SLU-075 | HTML | Browser sanitizer version changes | DOM regression |
| SLU-076 | Parser | XML DTD/external entities | Disabled/restricted and resolver tested |
| SLU-077 | Parser | Java DOM factory swapped | Hardening applied to exact factory |
| SLU-078 | Parser | Python `defusedxml` imported | Real parser and size limits verified |
| SLU-079 | Parser | YAML unsafe loader | Safe/data-only loader |
| SLU-080 | Parser | Python `pickle.loads` on request | Never deserialize untrusted pickle |
| SLU-081 | Parser | JSON duplicate keys | Consistent parser contract |
| SLU-082 | Parser | Arbitrary polymorphic type hints | Known-type allowlist |
| SLU-083 | Parser | ZIP extraction paths | No zip-slip/symlink traversal |
| SLU-084 | Parser | Nested XML inside archive | Size/entity/depth budgets |
| SLU-085 | Parser | Regex from user pattern | Literal escape or restricted grammar |
| SLU-086 | HTTP | `URL()` checks protocol only | Host/redirect/egress policy |
| SLU-087 | HTTP | HTTP client auto-redirects | Per-hop destination validation |
| SLU-088 | HTTP | DNS changes destination post-lookup | Connect-time/network restrictions |
| SLU-089 | HTTP | Auth headers sent to new host | No credential leakage |
| SLU-090 | HTTP | `ReturnTo` from query | No open redirect |
| SLU-091 | SDK | Model proposes tool arguments | Runtime schema + authz |
| SLU-092 | SDK | Retrieved text becomes system instruction | No authority promotion |
| SLU-093 | SDK | Tool registry auto-execute enabled | Explicit capability allowlist |
| SLU-094 | SDK | AI output rendered as HTML | Text-safe/sanitized output |
| SLU-095 | SDK | Tool debug traces contain PII | Data minimization/RBAC |
| SLU-096 | Dependencies | Package version/lock mismatch | Reproducible runtime |
| SLU-097 | Dependencies | Library upgrade alters defaults | Safe config regression |
| SLU-098 | Dependencies | Plugin hook enables unsafe feature | Extension point reviewed |
| SLU-099 | Regression | Fuzzers/canaries/sink spies post-fix | No injection, no secret leaks |
| SLU-100 | End-to-end | Input → library → interpreter → output | Safe structure, authz, no unauthorized effects |

### 20.1. Turning the matrix into a review plan

A REST/SQL-only service is not expected to run LDAP, XML, and AI tool tests. Select real entry points and libraries, yet **ensure every interpreter the system uses on untrusted data has at least one matching positive/negative/authorization test suite**.

### 20.2. Test cases must know the policy before running

Example:

~~~text
Given:
  authenticated tenant A
  source field: filter.sort from HTTP
  server allowlist: created/status
  DB call recorded by test adapter

When:
  sort = unsupported field

Then:
  typed validation rejection
  zero query execution for this invalid request
  no mutation or output artifact
  no internal SQL/stack in public response
~~~

Testing only that no 500 occurs is insufficient. A query could execute and return unauthorized rows while still returning 200.

### 20.3. Classifying findings accurately

| Issue type | Deciding question |
| --- | --- |
| SQL/NoSQL injection | Can data alter query grammar? |
| OS command injection | Does data become shell source or out-of-policy flags? |
| SSTI | Is untrusted text compiled as template source? |
| XSS/HTML injection | Does untrusted text create unintended DOM/JS? |
| SSRF | Does the server fetch destinations outside allowlists? |
| XXE/deserialization | Does the parser resolve resources or construct unsafe types? |
| Authorization | Can the caller access data/side effects out of scope? |
| Information disclosure | Do errors/logs leak secrets, stacks, queries, templates? |
| Resource exhaustion | Can parse/query/render/regex exceed budgets? |
| Version/config drift | Did a safe default change undetected by tests? |

One finding may span multiple types. Specify root causes and actual impacts clearly rather than labeling everything generically “injection”.

### 20.4. Evidence must never require dangerous actions

Negative tests can use fake converters, test databases, dummy secrets, mock networks, fake forbidden helpers, and browser DOM assertions. Never run destructive commands, query real metadata endpoints, or use other users' accounts to prove boundaries.

## 21. Trust-boundary checklist for reviewing safe library usage

### 21.1. Context and dataflow

- [ ] Entry points, untrusted data sources, and controllable actors identified.
- [ ] Diagram or description of source → parse/normalize → API → interpreter → output/effect.
- [ ] Data values distinguished from query identifiers/operators/executable source.
- [ ] Data retrieved from DB, cache, queue, or partner not assumed trusted.
- [ ] Data never marked “trusted” solely from TypeScript casts or variable names.
- [ ] Schema/runtime validation at exact boundary.
- [ ] Semantic rules and domain ranges enforced, not just regexes.
- [ ] Authorization per principal/tenant/resource/action.
- [ ] Resource identity unchanged after security validation.
- [ ] No arbitrary repeated decoding/encoding across layers.
- [ ] Input length, depth, field counts, and resource limits enforced.
- [ ] Final output sink and consumer context identified.
- [ ] Non-HTTP callsites/queues/jobs reviewed where relevant.
- [ ] Tests cover positive, negative, unauthorized, and side-effect assertions.
- [ ] Review records assumptions/areas lacking evidence.

### 21.2. SQL, ORM, and NoSQL

- [ ] SQL values pass through driver/ORM bound parameters.
- [ ] User text never concatenated into raw SQL source.
- [ ] SQL identifiers, `ORDER BY`, and operators selected from allowlists.
- [ ] Dynamic query-builder fragments come only from reviewed constants.
- [ ] Raw query APIs used only with trusted SQL source and parameter binding.
- [ ] Stored procedures do not assemble unchecked dynamic SQL.
- [ ] Queries enforce appropriate tenant filters/RLS or access scopes.
- [ ] DB role holds least privilege, avoiding superuser casually.
- [ ] Database exceptions never expose schemas/SQL/credentials in public responses.
- [ ] Pagination, sorting, and result limits enforced.
- [ ] ORM escape hatches and custom literals inspected.
- [ ] NoSQL inputs mapped from typed DTOs to server-owned filters.
- [ ] `req.body`/`req.query` never passed directly as DB query objects.
- [ ] NoSQL operator/aggregation/projection fields allowlisted.
- [ ] Input-derived regexes enforce grammar/escaping/timeouts/query budgets.
- [ ] Duplicate JSON keys, nulls/arrays, and type coercion tested.
- [ ] Unauthorized/invalid queries cause no unintended DB mutations.

### 21.3. Processes, files, LDAP, and XPath

- [ ] Process executables fixed or allowlisted.
- [ ] Process arguments passed as arrays/lists when no shell is needed.
- [ ] `shell=true` never enabled with user-controlled command source.
- [ ] User arguments cannot be interpreted as out-of-policy flags.
- [ ] File identifiers use logical IDs, containment, and symlink handling.
- [ ] Processes run least-privilege with restricted cwd/env/network.
- [ ] Per-process timeouts, stdout/stderr byte caps, and cleanup enforced.
- [ ] Raw command lines or dependency stderr never exposed publicly.
- [ ] LDAP filter values use filter-grammar escaping.
- [ ] DN components use escaping distinct from LDAP filter escaping.
- [ ] LDAP base DN/scope/attributes allowlisted with result limits.
- [ ] LDAP service accounts do not read beyond need.
- [ ] XPath data uses variable binding/typed APIs where available.
- [ ] XPath expressions/namespaces/functions server-controlled.
- [ ] XML inputs to XPath parsed under an appropriate XXE policy.
- [ ] XPath result scope, node counts, and time budgets controlled.

### 21.4. Templates, HTML/DOM, and output encoding

- [ ] Template sources and context data have clear provenance.
- [ ] Plain user text never compiled as template source.
- [ ] Template IDs/includes/partials constrained to registry/scope.
- [ ] User-authored template editors enforce sandbox/capability policies.
- [ ] Template helpers grant no excessive filesystem/DB/network rights.
- [ ] Autoescape enabled for exact templates and sink contexts.
- [ ] Raw/safe HTML markers never applied to plain user text.
- [ ] HTML text rendered via framework interpolation or `textContent`.
- [ ] `innerHTML`/`dangerouslySetInnerHTML` receive only trusted/sanitized HTML.
- [ ] Sanitizer versions, tags, attributes, and URL schemes reviewed.
- [ ] No uncontrolled HTML decoding/transforming/re-parsing post-sanitization.
- [ ] Quoted HTML attributes use contextual escaping.
- [ ] `href`/`src` URLs also enforce scheme/host/redirect policies.
- [ ] Inline JSON/script data uses HTML-script-safe serialization or JSON APIs.
- [ ] CSS values/DOM sinks enforce context-specific controls.
- [ ] CSP/Trusted Types applied as defense in depth, not replacing safe sinks.
- [ ] Browser DOM tests confirm zero unexpected nodes/events.
- [ ] Rich HTML has its own policy; semantic text not blindly stored pre-encoded.

### 21.5. Parsers, serialization, and HTTP clients

- [ ] XML parser configs forbid/restrict DTDs and external entities as required.
- [ ] XML size/depth/expansion/time limits enforced.
- [ ] Hardening applied to the exact parser/factory in use.
- [ ] Unsupported security features fail closed, never silently continuing.
- [ ] Downstream XML XSLT/`SchemaFactory` have matching policies.
- [ ] JSON/YAML schema validation runs on real runtime data.
- [ ] YAML avoids unsafe object constructors on untrusted data.
- [ ] Never unpickle data from untrusted requests/queues.
- [ ] Deserialization restricted to known types and bounded object graphs.
- [ ] ZIP/archive processing prevents path traversal and decompression bombs.
- [ ] Regex patterns enforce resource budgets and match literal-vs.-expression intent.
- [ ] HTTP clients validate schemes/hosts per use case.
- [ ] Redirect hops cannot escape the destination allowlist.
- [ ] DNS/connected IPs and outbound network policies checked where SSRF applies.
- [ ] HTTP auth headers never forwarded to unauthorized hosts.
- [ ] Download responses enforce time/size/content-type limits.
- [ ] Untrusted remote responses never become SQL/HTML/template/tool syntax automatically.
- [ ] Error statuses and parser exceptions never expose debug internals.

### 21.6. AI SDKs/tool integrations

- [ ] Retrieved/user content kept at low trust tier in prompts/messages.
- [ ] Prompt templating never treated as a sandbox.
- [ ] Tool registry defines explicit allowed capabilities.
- [ ] Tool args undergo runtime schema validation, not just static types.
- [ ] Tool calls enforce independent principal/tenant authorization.
- [ ] Model-proposed URLs/paths validated prior to execution.
- [ ] High-impact side effects enforce approval/quotas/idempotency where needed.
- [ ] Debug traces avoid recording raw prompts, secrets, or private docs out of policy.
- [ ] Tool outputs never promoted to trusted instructions.
- [ ] SDK auto-run/auto-retry/redirect flags reviewed.
- [ ] AI output reaching HTML/SQL/OS/URLs remains subject to sink-specific validation.

### 21.7. Dependencies, runtime, and tests

- [ ] Dependency origins/versions/lockfiles verified.
- [ ] Known advisories triaged by reachable features and impact.
- [ ] Transitive parser/sanitizer/http/regex dependencies inventoried.
- [ ] Production runtime config verified, not just source examples.
- [ ] Library upgrades include regressions for security defaults.
- [ ] Plugin/custom helper/resolver/serializer hooks reviewed.
- [ ] SAST/SCA findings backed by evidence, with narrowly scoped suppressions.
- [ ] Test spies confirm separate query + params.
- [ ] Process tests verify executable/args/shell flag.
- [ ] Template tests verify untrusted source is never compiled.
- [ ] XML tests verify external resolvers are never invoked.
- [ ] HTML tests verify browser DOM/sanitizer output complies with policy.
- [ ] URL/HTTP tests use fake DNS/networks to measure destination policies.
- [ ] Tenant A/B tests confirm zero unauthorized reads/writes.
- [ ] Dummy canary data confirms responses/logs/traces leak no secrets.
- [ ] All negative tests inspect side effects, not just HTTP status codes.
- [ ] Errors mapped through public codes/requestIds, never raw exceptions/stacks.
- [ ] Fuzzing/property-based tests enforce resource limits and deterministic replay.
- [ ] Findings include owner, fix rationale, and minimal regression fixture.
- [ ] Step 4 performs only write/readback/status updates; academic specialist QA runs in Step 6.

## 22. Self-assessment questions

**Q1. Why can an application using popular libraries still suffer injection?**

**Answer:** Security depends on API overloads, parameters, runtime flags, versions, dataflow, and sinks. An ORM with raw query APIs or a template engine with raw HTML modes can still be misused.

**Q2. What must “Safe library usage” check first?**

**Answer:** Data source, transformations, API contract, and sink/effect. You must know whether input is data or syntax, who controls it, what runtime privileges apply, and what tests prove the invariant.

**Q3. Can SQL prepared statements bind table names and `ORDER BY` identifiers?**

**Answer:** Normally placeholders are for values, not SQL identifiers/operators. Structural parts must map through server-owned allowlists/typed query builders.

**Q4. Can a raw SQL API always be declared dangerous?**

**Answer:** No. A raw query with constant source and bound params can be safe against SQL injection. Determine input controllability, query structure, tenant scope, and how the driver executes it.

**Q5. Why can a properly parameterized query still have security bugs?**

**Answer:** It may lack authorization/tenant predicates, run under an over-privileged DB role, execute prohibitively expensive queries, or expose sensitive data. Parameterization addresses only the data-to-SQL-syntax boundary.

**Q6. Where can ORMs and query builders be misused?**

**Answer:** Raw query/literal APIs, unsafe interpolation, dynamic ordering/identifiers, custom SQL fragments, stored procedures, and varying configs. Inspect the exact callsite.

**Q7. Does a JSON parser prevent NoSQL operator injection?**

**Answer:** No. JSON parsers only construct objects/values; passing raw objects into DB query APIs lets callers dictate query structure. Use typed DTOs and server-owned operator mappings.

**Q8. Do TypeScript interfaces validate request JSON?**

**Answer:** No. Static types do not check runtime data; you need a real schema validator covering enums, ranges, nested shapes, unknown fields, and type-coercion policies.

**Q9. Is Python `subprocess.run` with list arguments enough to prevent all command injection?**

**Answer:** It prevents the shell from interpreting arguments when `shell=False`, yet the target executable can still treat arguments as options, paths, or scripts. Executable allowlists, program-specific validation, sandboxes, and budgets are needed.

**Q10. When does `ProcessBuilder` still pose risk despite using an argument list?**

**Answer:** When the executable is a shell running `-c` with a raw user script, or an argument makes the program perform out-of-allowlist operations, such as misinterpreted options/filenames.

**Q11. Why does escaping LDAP filter values differ from escaping DN values?**

**Answer:** Search filter grammar and DN syntax have distinct rules. Use the helper matching the exact context; beyond escaping, base DN/attribute allowlists, scope, and bind rights remain necessary.

**Q12. When reviewing XPath, what is the preferred way to handle values?**

**Answer:** Use variable binding or typed APIs rather than concatenating text into XPath expressions. Selectors/functions/namespaces should come from trusted expressions.

**Q13. Does Jinja2 autoescape prevent template injection?**

**Answer:** No. Autoescape primarily protects certain HTML output contexts. SSTI arises when untrusted text is compiled/evaluated as template source or given overly broad helpers/capabilities.

**Q14. When can a template editor validly compile source entered by tenant users?**

**Answer:** When the feature is explicitly authorized and uses a restricted grammar/sandbox, versioned publishing, helper allowlists, resource budgets, tenant isolation, and least-privilege runtime rights.

**Q15. Why does a “safe string” marker not prove HTML is safe?**

**Answer:** It usually only tells the renderer not to escape the string again. If the string has not passed a policy-compliant sanitizer, untrusted content can still be parsed as markup or scripts.

**Q16. What is the difference between `textContent` and `innerHTML` when displaying user text?**

**Answer:** `textContent` places data inside a text node without parsing markup; `innerHTML` parses the string as HTML source. For plain text, prefer `textContent`/framework text bindings.

**Q17. How can DOMPurify or an HTML sanitizer be misused?**

**Answer:** Overly permissive custom hooks/allowlists, unchecked URL schemes, unsuitable server DOM versions, or decoding/re-parsing/concatenating raw input post-sanitization can break protections.

**Q18. If a URL in `href` is HTML-attribute-escaped, is it safe?**

**Answer:** Not yet. Attribute escaping protects HTML structure; URL schemes, hosts, redirect targets, and link-opening permissions still require separate policies.

**Q19. Why is `JSON.stringify` alone insufficient when embedding JSON in HTML script source?**

**Answer:** The HTML parser determines script boundaries before JavaScript processes the contents. Use HTML-script-safe serialization or serve state via a separate JSON API.

**Q20. Does an XML parser's `parse()` method prevent XXE by default?**

**Answer:** Never assume so. Check actual factory/configuration, DTD/entity/external-resource features, limits, and test resolver/network side effects per version.

**Q21. Is `setExpandEntityReferences(false)` sufficient alone to protect an XML parser?**

**Answer:** No. Reject/restrict DTDs and external entities per threat model, harden the exact parser implementation, and enforce resource budgets.

**Q22. Why should you not call `pickle.loads` on untrusted request data?**

**Answer:** Pickle is a serialization mechanism capable of executing object construction unsuitable for untrusted input; use data-only formats and known schemas/types.

**Q23. Does YAML `safe_load` solve all YAML risks?**

**Answer:** No. It restricts unsafe object construction, yet size/depth/alias expansion, duplicate keys, schema validation, and downstream privileges still need controls.

**Q24. Does an HTTP client calling HTTPS automatically prevent SSRF?**

**Answer:** No. HTTPS does not restrict destinations. Scheme/host/redirect/connected-IP/network policies, response budgets, and header/credential controls are still needed.

**Q25. Does an AI SDK offering structured tool calls make every tool call safe?**

**Answer:** No. Model proposals must pass runtime schemas, independent authorization, tenant scoping, capability restrictions, and approvals when needed; untrusted prompt/tool content grants no authority.

**Q26. Why is a passing dependency scan insufficient to conclude safe library usage?**

**Answer:** Scans focus primarily on advisories/package versions. Application-level misuse such as raw SQL concatenation, `innerHTML`, or missing authz can exist even with up-to-date packages.

**Q27. When upgrading a library, what should reviewers verify?**

**Answer:** API contracts/default flags, runtime config, transitive dependencies, advisories, unsafe modes, plugin hooks, and regression tests on the exact target version.

**Q28. Is a SAST finding on the word `exec` definitely a bug?**

**Answer:** No. Verify the method/overload, source reachability, and shell behavior. Equally, never dismiss a finding solely because a wrapper carries a safe-sounding name.

**Q29. Why is asserting only HTTP status in tests insufficient?**

**Answer:** A request may already have written to the DB, spawned a process, rendered/compiled a template, or leaked tenant data before returning 4xx/500. Use sink spies/fakes and before-after state assertions.

**Q30. What is the general rule when checking whether a library prevents injection?**

**Answer:** Pinpoint the exact interpreter and trust boundary; use bind/typed/value-safe APIs instead of raw sources; allowlist structures; validate semantic inputs; enforce authorization, least privilege, and budgets; encode outputs per sink; check versions/configs/plugins; measure side effects; and maintain regression tests.

## Conclusion

**Check safe library usage means verifying the security contract of every library call along the actual data path**, not merely checking whether the repository imports a “safe library”. At every boundary, reviewers must know whether a string is **a data value** or **SQL/NoSQL query structure, shell argument, XPath expression, template source, HTML markup, URL destination, or AI tool instruction**. If untrusted data enters a syntax position, another helper named “escape” or a “safe” flag rarely addresses the true root cause.

Effective reviews combine **typed schemas, parameter binding, structural allowlists, trusted template provenance, DOM text sinks, parser hardening, URL/network policies, least privilege, and tenant authorization**. They also evaluate runtime configuration, versions, transitive dependencies, and custom hooks; strong defaults can be nullified by a single overload or plugin.

Finally, **a strong finding is verifiable through behavior**: valid inputs work; invalid or unauthorized inputs are rejected; query/process/template/HTTP APIs receive controlled structures; outputs are never interpreted as code; and there are zero unauthorized side effects or leaks through errors/logs. When defects are found, fix the **root cause at the trust boundary**, preserve minimal regression cases, and re-test the same behavioral class after dependency upgrades—making safe library usage an actively maintained operational guarantee rather than an assumption based on a library's reputation.
