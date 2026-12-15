# Separate data and code: isolating data from execution syntax in injection-prevention architecture

Injection occurs when **untrusted data is interpreted by a component as a command, query, expression, markup, or privileged instruction**. The vulnerability rarely starts with a special character; it starts with an **architectural decision**: allowing data to enter a slot intended only for program structure. When that happens, a user-controlled string can alter the meaning of SQL, NoSQL, OS commands, LDAP/XPath, templates, HTML/JavaScript, or AI tools.

**Separate data and code** is the design principle of separating **application-controlled structure** from **data values**. At every interpreter boundary, query/command/template structure must originate from code or an approved constrained sub-language; data must be passed via the appropriate **parameter binding, typed APIs, argument arrays, validated ASTs, template context binding, or contextual output encoding**. This principle differs from simply "filtering dangerous characters".

This lesson belongs to the **Architecture** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, and related interpreters. The goal is to design boundaries that are **hard to misuse from the start**, so engineers do not have to invent ad-hoc escaping rules every time a feature is added.

> **Core thesis:** Never pass an untrusted string into an API that expects **source code, query fragments, expressions, a command line, HTML source, or privileged instructions**. Keep program syntax under server control, pass values through explicit data channels, and check authorization independently. When the business *genuinely* lets users author a sub-language, constrain its grammar, AST, capabilities, and runtime execution.

The code snippets, diagrams, and test cases below are defensive examples on synthetic data; they are not commands to test against unauthorized systems.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain why injection is a **syntax-versus-data boundary** flaw, not merely an "unescaped input" bug.
- Distinguish *trusted structure*, *untrusted value*, *interpreter*, *sink*, *serialization*, *encoding*, and *authorization*.
- Identify trust boundaries from HTTP, files, queues, databases, partners, and LLM outputs to downstream interpreters.
- Design typed domain commands and constrained DTOs instead of APIs accepting raw queries/commands.
- Use prepared statements/bound parameters to stop data from altering SQL structure; use allowlists for identifiers.
- Build NoSQL filters from server-owned schemas rather than passing raw JSON straight through as a query object.
- Use process argument arrays and mitigate shell/option/file path injection.
- Apply LDAP filter-value encoding, XPath variable binding, and safe XML parsing in the proper context.
- Separate template source from context data; understand the limits of autoescaping and sandboxes.
- Distinguish DOM text sinks, HTML sanitizers, and contextual encoding for HTML, URLs, JavaScript, and CSS.
- Keep untrusted documents/tool responses in a low trust tier in AI workflows; control tool calls with independent schemas and permissions.
- Design authorization, tenant isolation, least privilege, and resource budgets alongside data/code separation.
- Use types, builders, registries, adapters, and capability policies to make the unsafe path hard to write.
- Build test oracles: **query structure stays invariant when values change**, **engines are never called on deny**, and **no unauthorized side effects occur**.
- Review an existing architecture, identify escape hatches, and plan a safe migration.
- Evaluate trade-offs, limitations, and vulnerability classes that this principle alone does not solve.

## 2. Mental model: program is structure, data is value

### 2.1. Where does injection usually begin?

Suppose an application needs to search products by name. An incorrect implementation builds the SQL string by concatenating input:

~~~python
# AVOID: user_name is concatenated into SQL source.
sql = "SELECT id FROM products WHERE name = '" + user_name + "'"
database.execute(sql)
~~~

The problem is not the quote character itself. The problem is that **the same string** holds both the SQL grammar defined by the developer and data controllable by the user. The database parser receives a single block of SQL source and cannot tell which part is a user-supplied value.

Separated design:

~~~python
sql = "SELECT id FROM products WHERE name = ?"
database.execute(sql, (user_name,))
~~~

Here the SQL source stays constant; `user_name` is passed via the driver's binding mechanism. Data containing quotes or parentheses is still treated as **a value** rather than a new SQL operator.

### 2.2. Diagram of the two architectures

~~~mermaid
flowchart TB
    subgraph Unsafe["Mixing code and data"]
      U["Untrusted input"] --> C["String concatenation"]
      K["Trusted query fragment"] --> C
      C --> I["Interpreter parser"]
      I --> E["Execution semantics can be altered"]
    end
    subgraph Safe["Separating structure and values"]
      S["Server-owned structure / typed AST"] --> P["Parameterized / typed API"]
      V["Validated data value"] --> P
      P --> X["Interpreter with data binding"]
      X --> R["Execution follows permitted structure"]
    end
~~~

**The security boundary** is not just a single method; it must hold across the entire code path, from data source to final interpreter.

### 2.3. Data does not become "trusted" after being stored

| Source | Property to consider |
| --- | --- |
| HTTP body, query, headers, cookies | Controllable by caller or proxy/partner |
| Uploaded files and archive contents | Untrusted bytes; may contain nested formats |
| Database records | May contain data previously submitted by users |
| Message queue / event bus | Producer has specific privileges, yet payload still requires a schema |
| Partner APIs / webhooks | External data, not granted command authority by default |
| Internal configuration | Trusted only if write/release paths are controlled |
| Template registry | Trusted by provenance/version/authorization, not simply because it sits in a DB |
| LLM / generated output | Predicted values, not an authorized instruction |
| Approved build artifacts | Can serve as trusted structure if pipeline and integrity are protected |

A string fetched from the DB may have been entered by a user yesterday. If a worker today uses that string as template source or an OS command, that is **second-order injection** even though no incoming request carried the payload at processing time.

### 2.4. "Code" is a broad concept

In this lesson, "code" means more than Python or JavaScript source. It includes **any language that controls behavior** at a sink:

- SQL query syntax, SQL identifiers, raw query fragments.
- NoSQL operators/aggregation expressions.
- Shell syntax, process flags, or subprogram-specific mini-languages.
- LDAP search filter grammar and DN components.
- XPath/XQuery expressions.
- Template source, functions/helpers/includes.
- HTML markup, JavaScript source, CSS selectors/styles.
- Regex patterns when the application only needs literal matching.
- XML DTD/external resource references.
- Authoritative prompt instructions; tool names/arguments with side effects.

To design properly, ask **what the final interpreter actually receives** instead of relying on how the data was named in an earlier layer.

## 3. Key terminology

| Term | Meaning | Architectural implication |
| --- | --- | --- |
| **Source** | Where data originates | Attach provenance and trust tier |
| **Sink** | Where an interpreter or output receives input | Apply sink-specific defenses |
| **Grammar** | Syntax rules understood by the interpreter | Do not let data decide grammar outside policy |
| **Value/data slot** | Position accepting a value | Bind/encode as data |
| **Structural slot** | Field name, operator, command, helper | Allowlist / typed builder |
| **AST** | Tree representing structure | Validate then compile from allowed node types |
| **Parameter binding** | Passing values independently of query syntax | Mitigates SQL/XPath injection when API supports it |
| **Contextual encoding** | Escaping tailored to the output context | Mitigates XSS and format injection |
| **Canonicalization** | Normalizing representation to semantic identity | Prevents validating one meaning while using another |
| **Authorization** | Deciding whether an actor may perform an action | Complements, never replaces parameterization |
| **Provenance** | Origin, author, version of structure | Distinguishes trusted templates/DSLs |
| **Capability** | Resource/function access of an interpreter | Bounds blast radius |
| **Taint** | Tracking marker of untrusted origin | Aids dataflow review; not a policy by itself |
| **Execution budget** | Time/CPU/memory/output limits | Prevents abuse/DoS even under valid syntax |

### 3.1. Typed value and trusted value are not the same

A string that passed runtime schema validation (**string, max 120 chars**) can still contain SQL or HTML syntax if concatenated into an interpreter source string. Validation establishes **business validity**, and does not turn a data string into a safe SQL fragment.

Likewise, TypeScript type annotations exist only during development/compilation; incoming JSON still requires **runtime validation**.

### 3.2. Escaping differs from binding and sandboxing

- **Binding:** The API separates values from the query/expression grammar.
- **Encoding/escaping:** Transforms data into a representation that does not break the insertion context.
- **Allowlisting:** Restricts selectable constructs/identifiers/functions.
- **Sandbox:** Constrains capabilities of evaluated code or language.
- **Authorization:** Restricts actor and resource.
- **Isolation:** Restricts process/network/storage privileges.
- **Monitoring:** Records anomalies; does not replace blocking.

Choose the right control for the right boundary. **HTML-escaping does not make raw SQL concatenation safe**; prepared SQL does not protect the HTML DOM; a sandbox does not replace user authorization.

## 4. Building a trust-boundary diagram for a system

### 4.1. Follow a concrete flow all the way to the sink

Example application allowing order filtering and report export:

~~~mermaid
flowchart LR
  A["Client<br/>untrusted filter"] --> B["HTTP parser + schema"]
  B --> C["Business command<br/>typed DTO"]
  I["Trusted identity<br/>tenant + roles"] --> D["Authorization"]
  C --> D
  D --> E["Query policy<br/>field/operator allowlist"]
  E --> F["Query builder + bound values"]
  F --> G[("Database")]
  G --> H["Report model / data"]
  T["Approved report template"] --> J["Template renderer"]
  H --> J
  J --> K["HTML/PDF sink"]
  L["Storage ACL / signed URL policy"] --> K
~~~

A thorough review checks:

1. Is filter input parsed against the proper schema?
2. Which fields/operators are allowed?
3. Does tenant ID come from the auth context or the raw request?
4. Is SQL/NoSQL structure server-determined?
5. Are query values bound?
6. Is report data scoped by tenant?
7. Does the template source have approved provenance?
8. Which helpers/files/networks can the renderer access?
9. Does HTML/PDF output have proper escaping, sanitizer, and resource limits?
10. Do report objects/signed URLs enforce authorization/expiry?
11. Do errors/logs leak raw queries/data?
12. Do worker/export paths re-enforce these policies?

Checking only step 5 is insufficient: SQL injection may be blocked while the system still suffers from data leaks, SSTI, or stored XSS downstream.

### 4.2. The HTTP trust boundary is not the last boundary

A string may traverse multiple steps:

~~~text
URL-encoded request
 -> reverse proxy decode
 -> framework request parser
 -> JSON/schema validator
 -> database storage
 -> background worker read
 -> template/evaluator
 -> HTML email/CSV export
~~~

If an early layer validates **one representation** while a later layer decodes/interprets it into **a different representation**, policy can be bypassed. Clearly define where canonicalization occurs, the exact form validated, and the exact form consumed at the sink.

### 4.3. Split by trust flow, not merely by microservice

A request crossing three microservices does not automatically gain three trust levels. Conversely, a single service may span multiple trust boundaries: request data → SQL, DB text → template, renderer output → browser, LLM response → network tool.

These boundaries need **concrete contracts**, not just boxes labeled "service A/B".

### 4.4. Minimal dataflow annotation

For each dataflow, record:

~~~text
Field: searchText
Source: public HTTP query
Type: Unicode text, <= 120 chars
Consumer: order search data value
Allowed transformations: NFC as specified, case-fold for search
Forbidden transformations: raw SQL fragment, template source
Security properties: parameter bound, tenant scoped
Relevant sinks: SQL, response JSON, DOM text
Owner: order-search service
~~~

Short annotations like this let reviewers see the **intended semantics** of a field instead of repeating "sanitized".

## 5. Designing APIs around domain operations instead of "generic code execution"

### 5.1. Restrict public interfaces that accept raw queries

An architecturally risky API:

~~~json
{
  "query": "SELECT ...",
  "table": "orders",
  "conditions": "..."
}
~~~

It grants the caller the ability to shape DB structure when they only need to list orders.

A narrower contract:

~~~json
{
  "status": "active",
  "minQuantity": 2,
  "sort": "created",
  "pageSize": 20
}
~~~

The backend can validate status/sort enums, numeric ranges, and tenant permissions, then build the query itself. Values are still bound via a parameterized query API.

### 5.2. Domain commands instead of stringly-typed commands

Backend example:

~~~typescript
type OrderStatus = "active" | "paused" | "archived";
type SortKey = "created" | "status";

interface SearchOrdersCommand {
  status?: OrderStatus;
  minQuantity?: number;
  sort: SortKey;
  pageSize: number;
}

interface AuthorizedRequestContext {
  principalId: string;
  tenantId: string; // issued by auth middleware after verification
}

async function searchOrders(
  command: SearchOrdersCommand,
  actor: AuthorizedRequestContext
) {
  // Query builder already uses typed fields/identifiers;
  // values are bound, tenantId comes from actor.
  return ordersRepository.findAuthorized(
    actor.tenantId, command
  );
}
~~~

This is an **architecture sketch**, not a runtime guarantee: TypeScript types do not validate incoming JSON, and the repository must actually enforce tenant scope, parameterized values, and paging limits.

### 5.3. "Invalid states unrepresentable" has limits

Designing types/value objects helps reduce structural mistakes, for example:

- **SortKey** is an enum.
- **TableName** can only be selected from a registry.
- **TemplateRef** carries an approved version and tenant.
- **ExecutableRef** is a fixed identifier, not a user-entered path.
- **ExternalUrl** can only be constructed after destination policy validation.
- **AuthorizedTenant** is issued by the authz layer.

Yet an object named **TrustedSql** or **AuthorizedTenant** remains unsafe if clients can construct it directly or the wrapper simply casts a string. Runtime checks and integrity of constructors/registries remain essential.

### 5.4. Close escape hatches

A sound architecture makes the safe path the default:

~~~text
Controller -> typed command -> application service
           -> authorized repository -> parameterized driver
~~~

Rather than:

~~~text
Controller -> arbitrary string query -> db.rawExecute()
~~~

If raw SQL, dynamic templates, or a command runner are genuinely necessary, place them in a restricted-privilege module with separate reviews and tests, and **do not export it as a public generic helper**.

### 5.5. Fail closed by policy without breaking business workflows

If a sort field is unknown → reject or use a **contract-documented** default; do not "sanitize" it into an arbitrary SQL identifier.

If a template version is revoked → do not fall back to raw source supplied in the request.

If the registry/authz is down → do not permit queries/executions driven by client data.

However, not every network/telemetry glitch should reject requests: **enforcement** must be independent of emitting metrics, and response behavior should be explicitly designed around risk.

## 6. SQL: fixed query structure, bound values

### 6.1. Prepared statements are data/code separation in relational databases

For SQL, the recommended model:

~~~text
Trusted SQL syntax:
  SELECT order_id, status
  FROM orders
  WHERE tenant_id = ? AND status = ?

Untrusted values:
  tenant_id: trusted actor scope
  status: validated business value

Driver:
  prepare/query(sql, [tenant_id, status])
~~~

The decisive point is that the driver/database receives **SQL source** and **parameter values** over separate APIs, so the parser never has to guess "what is data" inside a concatenated string.

### 6.2. Python sqlite3

~~~python
import sqlite3

def orders_by_status(
    conn: sqlite3.Connection,
    authorized_tenant_id: str,
    requested_status: str,
):
    if requested_status not in {"active", "paused", "archived"}:
        raise ValueError("Invalid status")

    return conn.execute(
        "SELECT order_id, status "
        "FROM orders WHERE tenant_id = ? AND status = ?",
        (authorized_tenant_id, requested_status),
    ).fetchall()
~~~

**Do not** use:

~~~python
def unsafe_orders(conn, tenant, status):
    sql = (
        "SELECT * FROM orders WHERE tenant_id = '" +
        tenant + "' AND status = '" + status + "'"
    )
    return conn.execute(sql).fetchall()
~~~

In the safe example, `authorized_tenant_id` must originate from the authentication/authorization context rather than a client-supplied `tenantId` field. Each driver uses its own **placeholder syntax**; do not copy **?** mechanically across drivers.

### 6.3. Java JDBC with PreparedStatement

~~~java
String sql =
    "SELECT order_id, status FROM orders " +
    "WHERE tenant_id = ? AND status = ?";

try (PreparedStatement statement =
         connection.prepareStatement(sql)) {
    statement.setString(1, authorizedTenantId);
    statement.setString(2, validatedStatus);

    try (ResultSet result = statement.executeQuery()) {
        // Map records belonging to authorized tenant.
    }
}
~~~

With stored procedures or ORM custom raw queries, you still must check whether dynamic SQL sits **inside**. "Using PreparedStatement" offers no protection if the SQL string was already concatenated with raw user fragments **before prepare**.

### 6.4. Identifiers and operators are not data values

Users are sometimes allowed to choose a sort field. SQL placeholders normally cannot substitute column/table names or operators. Do not do:

~~~javascript
const sql = "SELECT * FROM orders ORDER BY " + req.query.sort;
~~~

Build a mapping from **business enum → trusted structure**:

~~~javascript
const SORT = Object.freeze({
  created: "created_at",
  status: "status"
});

function approvedOrderColumn(sortName) {
  if (!Object.hasOwn(SORT, sortName)) {
    throw new Error("Unsupported sort key");
  }
  return SORT[sortName];
}

// SQL structural fragment comes strictly from a fixed mapping.
const orderColumn = approvedOrderColumn(validatedSort);
const sql =
  "SELECT order_id, status FROM orders ORDER BY " +
  orderColumn;
~~~

In production, the query still needs a tenant predicate, bound values, paging limits, and the appropriate driver/ORM API. Mapping column names from constants prevents user text from becoming SQL identifiers, but does not replace authorization.

### 6.5. AST/DSL when flexible search expressions are required

If the business genuinely requires advanced filters, design a constrained grammar:

~~~text
Filter :=
  Comparison
  | And(Filter, Filter)
  | Or(Filter, Filter)

Comparison :=
  Eq(status, StatusEnum)
  | Gte(quantity, NonNegativeInt)
  | Lte(quantity, NonNegativeInt)
~~~

The server parser converts requests into a **typed AST**, validates node count/depth, field allowlists, operator/type compatibility, and authorization, and only then compiles into SQL with bindings.

Do not let clients submit raw AST objects containing arbitrary SQL field names and treat them as trusted simply because JSON parsing succeeded.

### 6.6. Query shape property

An important test oracle:

~~~text
Given same AST structure S:
  compile(S, value1).sql == compile(S, value2).sql
  compile(S, value1).params contains value1
  compile(S, value2).params contains value2
~~~

Values may vary, but SQL source structure must not change due to punctuation in values. If the SQL text changes when only swapping a user string **of the same semantic type**, a data/code boundary may have been breached.

Pair this with testing that the actual driver uses parameter binding; a custom wrapper may interpolate values into a raw string internally even if the surface API looks safe.

### 6.7. SQL LIKE and wildcard semantics

Prepared binding prevents SQL syntax injection, yet **%** and **_** in LIKE carry wildcard meaning. If the business wants literal text matching, escape pattern metacharacters per DB dialect **and still bind**.

~~~text
Problem A: user value becomes SQL syntax
  -> parameterized query

Problem B: user percent sign is LIKE wildcard
  -> pattern escaping / business search semantics
~~~

These are two distinct layers; do not claim parameterization prevents every form of query abuse or expensive wildcard search.

### 6.8. Stored procedures, raw SQL, and privileges

Raw SQL is **not inherently a vulnerability** if the source is completely trusted and values are bound, yet it is an escape hatch and warrants stricter review.

Stored procedures can accept bound arguments while assembling dynamic SQL internally; inspect the procedure source as well.

At the same time:

- Database roles use least privilege.
- Tenant filters/RLS must be enforced independently.
- Cap query cost and result size.
- Transactions and authorization checks must occur in the proper order.
- Logging should not record sensitive SQL parameters unnecessarily.
- Error responses must not leak raw SQL, schema, or driver stacks.

### 6.9. When users genuinely author SQL

That is no longer an "order filtering" API, but a **high-privilege query editor feature**. Controls such as a read-only DB role, per-tenant datasets, query timeouts, resource quotas, reviewed grammar/query policies, auditing, and blocking access to out-of-scope schemas are required. A regex escaper does not make arbitrary SQL execution safe.

## 7. NoSQL: JSON data must not turn into query operators

### 7.1. Parsing JSON is not validating a NoSQL query

A NoSQL driver can accept filter objects with operator keys. If the app passes the raw request body to the database:

~~~javascript
// AVOID: client chooses query structure.
const rows = await collection
  .find(req.body.filter)
  .toArray();
~~~

Then the user gets to compose queries in the backend's grammar instead of merely supplying values for an allowed field.

### 7.2. Building query objects from server-controlled DTOs

~~~javascript
const ALLOWED_STATUS = new Set([
  "active", "paused", "archived"
]);

async function findOrders(
  collection,
  trustedTenantId,
  status,
  minQuantity
) {
  if (
    typeof status !== "string" ||
    !ALLOWED_STATUS.has(status)
  ) {
    throw new Error("Invalid status");
  }

  if (
    !Number.isInteger(minQuantity) ||
    minQuantity < 0 ||
    minQuantity > 1000
  ) {
    throw new Error("Invalid quantity");
  }

  const filter = {
    tenantId: trustedTenantId,
    status,
    quantity: { $gte: minQuantity }
  };

  return collection
    .find(filter)
    .limit(100)
    .toArray();
}
~~~

Here **$gte** is an operator constructed by **server code**, and `minQuantity` is a validated scalar. The request cannot supply arbitrary aggregation/operator objects. This example omits full request schema validation and projections, and assumes `trustedTenantId` comes from an authenticated authorization layer.

### 7.3. Dynamic filters are a sub-language

When offering advanced filtering, use a domain AST:

~~~json
{
  "op": "and",
  "args": [
    {"field": "status", "cmp": "eq", "value": "active"},
    {"field": "quantity", "cmp": "gte", "value": 2}
  ]
}
~~~

After runtime schema validation:

1. **op** belongs to allowed logical operators.
2. **field** belongs to an allowlist.
3. **cmp** matches the field's data type.
4. **value** is a typed primitive (not an arbitrary operator object).
5. **depth/node count** stays under budget.
6. **tenant scope** comes from server context.
7. The query compiler produces server-owned database objects.

An "AST-shaped" JSON request remains untrusted input until it passes all of these checks.

### 7.4. Regex and aggregation

If users provide regex patterns, you are letting them control another grammar; this can incur high query cost or ReDoS. If only substring matching is needed, escape literals or use an appropriate search index/typed API; set pattern length and CPU/time budgets.

Aggregation stages, projections, and sort keys are also **structural choices** requiring allowlists; do not let raw JSON construct arbitrary stages or field paths.

### 7.5. NoSQL injection and authorization are separate

Even a valid query object filtering only `status=active` can still leak data without a tenant filter. Separating code and data addresses **grammar control**, whereas tenant/resource access requires **authorization or database-enforced isolation**.

## 8. OS commands: process objects and arguments must be separated from shell syntax

### 8.1. Distinguish three layers

- **Executable:** The program being run.
- **Arguments:** Values/flags passed to the program.
- **Shell language:** If a shell is present, it brings its own syntax for pipes, redirects, substitutions, and expansions.

An API accepting an argument array can bypass the shell parser. However, arguments can still be interpreted by the target program as flags or sub-languages; define specific policies for the executable and each parameter.

### 8.2. Python subprocess.run with shell=False

~~~python
import subprocess

ALLOWED_FORMATS = {"pdf", "txt"}

def convert_document(
    safe_input_path: str,
    safe_output_path: str,
    requested_format: str,
):
    if requested_format not in ALLOWED_FORMATS:
        raise ValueError("Unsupported format")

    return subprocess.run(
        [
            "/usr/local/bin/approved-converter",
            "--input", safe_input_path,
            "--output", safe_output_path,
            "--format", requested_format,
        ],
        shell=False,
        check=True,
        timeout=10,
        capture_output=True,
    )
~~~

**Note:** Paths in the snippet are assumed canonicalized/contained inside a sandbox. In practice, file ownership, symlink policy, converter option semantics, resource quotas, and output byte limits are also required. The snippet does not construct a runtime sandbox on its own.

### 8.3. Node.js spawn with an argument array

~~~javascript
import { spawn } from "node:child_process";

function runApprovedConverter(inputPath, outputPath) {
  const child = spawn(
    "/usr/local/bin/approved-converter",
    ["--input", inputPath, "--output", outputPath],
    {
      shell: false,
      cwd: "/srv/converter-sandbox",
      env: { PATH: "/usr/bin:/bin" },
      stdio: ["ignore", "pipe", "pipe"]
    }
  );

  // Add timeout, output-byte cap, kill/cleanup,
  // and error handling in production.
  return child;
}
~~~

Do not switch to `exec`/`shell=true` merely to handle filenames with spaces: argument arrays already pass each filename as a separate argument.

### 8.4. Argument injection

Even without a shell, if a filename begins with **-**, a CLI may interpret it as a flag. Check the executable's contract: use the `--` option terminator if supported, or APIs for separate input paths, file descriptors, logical IDs, and option allowlists.

A path can also carry traversal/symlink issues even when passed as a single argument. **No-shell does not replace path containment**.

### 8.5. Least privilege and process isolation

For processes handling untrusted files:

- Executable from a fixed deploy path.
- Minimal UID/GID and filesystem permissions.
- Sandboxed working directory.
- Environment free of unnecessary credentials.
- Restricted network egress.
- CPU/memory/time/output quotas.
- Process cleanup without zombies or worker saturation.
- Unpredictable temp file names.
- Never expose raw stderr containing secrets/paths/stacks.
- Zero privileged process calls when a request is denied.

A "safe" process API will not protect you if the app lets users choose a shell executable or arbitrary script content.

## 9. LDAP: separate data from search-filter grammar and DN syntax

### 9.1. LDAP has multiple distinct syntaxes

An LDAP search typically involves:

- **Search base DN:** starting location for the search.
- **Filter expression:** comparison/logical structure.
- **Attribute names:** field names.
- **Values:** data strings being matched.
- **Search scope:** subtree/one-level/base scope.
- **Bind identity:** directory access privileges.

If an endpoint only looks up users by username, it has no need to accept a **raw LDAP filter expression** or **arbitrary base DN** from the user.

### 9.2. Context-correct escaping when the API lacks variable binding

Example with Python `ldap3`:

~~~python
from ldap3.utils.conv import escape_filter_chars

def build_uid_filter(user_name: str) -> str:
    if len(user_name) > 128:
        raise ValueError("Name too long")

    # Filter grammar is a trusted constant; only the value is escaped.
    return "(uid=" + escape_filter_chars(user_name) + ")"
~~~

Here **(uid=...)** is server-owned structure. The **escape_filter_chars** helper is for LDAP search filter values; **DN escaping** is a different grammar. Do not substitute HTML/SQL/XML escaping for LDAP filters or mix the two types of LDAP escaping.

### 9.3. Do not expose a generic directory query as a public API

Contract flaw:

~~~json
{
  "baseDn": "raw text",
  "filter": "arbitrary expression",
  "attributes": ["anyField"],
  "scope": "arbitrary scope"
}
~~~

Narrower design:

~~~json
{
  "userName": "sample-user",
  "includeProfile": false
}
~~~

The server selects allowlisted base DN, filter structure, attributes, and scope; the service account holds minimal privileges. If the organization genuinely needs an admin LDAP query editor, that is a separate capability requiring roles, auditing, timeout/result limits, and isolation.

### 9.4. Escaping does not replace directory authorization

A properly escaped filter can still query too broadly if the base DN/scope or account permissions are wrong. Review query result counts/sizes, attribute visibility, tenant domain boundaries, and error redaction.

## 10. XPath/XQuery: use variable binding for data values

### 10.1. Raw expression construction is risky

If the application concatenates a user string into an XPath expression:

~~~python
# AVOID: user_name is data, yet concatenated into XPath source.
query = "//user[name='" + user_name + "']"
matches = document.xpath(query)
~~~

Then the expression source can be altered when the user value contains quotes or syntax.

### 10.2. XPath variables with lxml

~~~python
def find_users(document, user_name: str):
    return document.xpath(
        "//user[name=$targetName]",
        targetName=user_name,
    )
~~~

The XPath source is constant and the user value is a variable. However, this snippet assumes **document** was already parsed with safe XXE/DTD/resource policies, and returned nodes are still checked for authorization; variable binding does not handle those parts on its own.

### 10.3. Selectors, functions, and namespaces are structure

If the user can choose a "field", create a mapping:

~~~python
ALLOWED_LOOKUPS = {
    "name": "//user[name=$value]",
    "status": "//user[status=$value]",
}

def safe_lookup(document, field: str, value: str):
    expression = ALLOWED_LOOKUPS.get(field)
    if expression is None:
        raise ValueError("Unknown field")
    return document.xpath(expression, value=value)
~~~

Do not attempt to bind arbitrary function/axis/namespace names as values if the engine does not support it: those are **structural positions** requiring an allowlist. Restrict extension functions and query complexity.

### 10.4. The XML parser is a separate boundary

A safe XPath expression can still run against an XML parser with external entity expansion enabled. When processing untrusted XML, cap bytes/depth and configure DTD/entities/external resources per engine/version; fail closed if hardening does not take effect.

## 11. Template engines: privileged source, data-only context

### 11.1. Two surfaces: SSTI and XSS

**Server-Side Template Injection (SSTI)** typically requires untrusted input to be interpreted as **template source** or granted access to helpers/capabilities against policy.

**XSS** involves output being interpreted by a browser as **HTML/JavaScript** when user data has not been output-encoded/sanitized for its context.

A template engine with autoescaping can help against XSS in HTML text contexts, but does not automatically create a sandbox protecting against SSTI.

### 11.2. Registry instead of render-from-string on standard endpoints

An email service can use:

~~~python
from jinja2 import Environment, DictLoader, select_autoescape

TRUSTED_TEMPLATES = {
    "receipt_v1.html":
        "<p>Hello {{ customer_name }}.</p>"
        "<p>Order {{ order_number }} has been recorded.</p>"
}

env = Environment(
    loader=DictLoader(TRUSTED_TEMPLATES),
    autoescape=select_autoescape(
        enabled_extensions=("html",),
        default_for_string=True,
    ),
)

def render_receipt(template_id, values):
    if template_id not in TRUSTED_TEMPLATES:
        raise ValueError("Template not available")
    return env.get_template(template_id).render(**values)
~~~

The application must verify **template ID/version** per publisher/tenant authorization, apply a schema to context values, and omit unnecessary DB clients/secrets/runtime objects. **DictLoader** is trusted here only because the example source consists of deployment-owned constants.

Conversely:

~~~python
# AVOID for a user comment field:
rendered = env.from_string(user_comment).render(app_context)
~~~

Here ordinary text has been elevated into source for the template engine.

### 11.3. A legitimate template editor needs a different architecture

If a SaaS lets tenants author email templates:

- Callers need separate edit/publish/preview permissions.
- Sources carry tenant/owner/version/approval metadata.
- Grammar/helper/filter/partial allowlist.
- Restricted context data and object capabilities.
- Properly configured and patched sandbox engine.
- Time, output size, and recursion/include depth limits.
- Isolated worker when required by the threat model.
- Publish workflow separate from preview sandbox.
- Cross-tenant template/data isolation.
- Monitoring of denied helper/include attempts.

You cannot take a server-rendered template configuration meant for developers and use it to execute end-user source under high process privileges.

### 11.4. Autoescaping and output context

Cases:

| Output context | Appropriate control |
| --- | --- |
| HTML text node | HTML text escaping |
| Quoted HTML attribute | Attribute encoding and attribute allowlist |
| href/src | Attribute encoding plus URL scheme/host policy |
| Inline JavaScript | JS-safe serialization or avoid inline scripts |
| CSS property | CSSOM/typed allowlists, not raw CSS source |
| Rich HTML | Sanitizer policy for permitted subset |
| Plain text email | Text data; do not mechanically apply HTML encoding |
| JSON response | JSON serializer with proper Content-Type |

Do not label a string "safe HTML" and reuse it in JavaScript/CSS/URL contexts.

### 11.5. Safe-string markers are escape hatches

Engines offer raw output, triple delimiters, safe-string flags, or custom helpers. These features can bypass escaping.

When reviewing, check:

- Who can attach the safe marker?
- Has the HTML actually been sanitized under a real policy?
- Does any source helper read files/DB/network?
- Do partials/includes share the same tenant scope?
- Does the renderer pass output to a browser/PDF/email with different parsing behavior?
- Are there transforms/decodes after sanitization?
- Are there unit/integration tests run on engine upgrades?

A flag named **SafeString** typically only tells the renderer *not to escape further*, not that the source is safe.

### 11.6. Template source provenance must be independent of the request

Do not trust a JSON field **trustTier: "approved"** supplied by the user. Source provenance must come from a trusted registry/publish process, immutable versions or protected digests, and authorization.

A matching hash verifies content identity only when the baseline is protected; a hash alone does not prove grammar or helper behavior is safe.

### 11.7. Preview, render, and output artifacts are multiple steps

A template may render into HTML that a PDF engine then parses and fetches assets for over the network. Separate clearly:

~~~text
Trusted template source / restricted tenant source
 -> template interpreter
 -> HTML artifact
 -> HTML parser / PDF renderer
 -> external assets/fonts/images
 -> PDF storage / signed URL
~~~

Each interpreter and IO layer needs its own policy: HTML sanitizer, URL/network restrictions, file containment, render budgets, and artifact ACLs. **Safe template rendering does not prove subsequent export steps are safe**.

## 12. Browser/XSS: separate text data from HTML, JavaScript, and DOM source

### 12.1. Text interpolation is not raw HTML

With React:

~~~jsx
function UserComment({ comment }) {
  return <p>{comment}</p>;
}
~~~

Under JSX text interpolation semantics, the framework treats `comment` as data to display. Do not change it to:

~~~jsx
function UnsafeUserComment({ comment }) {
  return <div dangerouslySetInnerHTML={{ __html: comment }} />;
}
~~~

Because **dangerouslySetInnerHTML** sends the string to the HTML parser rather than a text node.

### 12.2. DOM textContent instead of innerHTML

~~~javascript
function showPlainText(node, untrustedText) {
  node.textContent = untrustedText;
}
~~~

Wrong when displaying plain text:

~~~javascript
function unsafeShowText(node, untrustedText) {
  node.innerHTML = untrustedText;
}
~~~

Choose the sink by **business intent**: plain text does not need HTML source. If the product supports rich HTML, use a dedicated sanitizer/allowlist and test the resulting DOM.

### 12.3. A sanitizer is not a universal encoder

An HTML sanitizer can permit a subset of markup, but does not make arbitrary strings safe for:

- JavaScript strings/source.
- CSS properties/source.
- URL destinations.
- SQL queries.
- OS processes.
- Log entries / CSV cells.
- Template source.

For example, sanitized HTML that is subsequently **decoded** or **concatenated with raw text** can become unsafe. Sanitization must sit immediately before the final interpretation point.

### 12.4. URL attributes need both escaping and policy

An `href` value placed properly inside a quoted attribute is not guaranteed to have a safe scheme/host. A URL parser must enforce protocol/destination policy; if the server fetches the URL, SSRF protections are also needed at the network/redirect boundary.

### 12.5. Inline scripts and JSON-in-HTML

**JSON serialization** turns data into JSON, yet when embedding JSON inside an HTML script raw-text context, the HTML parser can encounter closing script delimiters before the JavaScript parser runs. Use a dedicated HTML-script-safe serializer or pass state through JSON APIs and DOM text APIs.

Never interpolate user values into inline script source with string concatenation.

### 12.6. CSP and Trusted Types

CSP/Trusted Types provide defense in depth for browser injection, but do not replace choosing the right sink and sanitizing when needed. A Trusted Types policy that passes raw unsafe HTML through for all inputs merely moves the bug elsewhere.

## 13. JSON, XML, YAML, deserialization: data formats can still execute indirectly

### 13.1. A JSON object can become another syntax downstream

A JSON parser only builds objects/arrays/scalars; it does not know an object will be passed into a NoSQL query, ORM condition, expression engine, or tool arguments. Follow parsing with **runtime schema validation and domain mapping**.

### 13.2. YAML safe loading

~~~python
import yaml

def parse_settings_yaml(content: str):
    if len(content.encode("utf-8")) > 16_384:
        raise ValueError("Document too large")

    document = yaml.safe_load(content)
    # Continue validating type, nested shape, alias/size policy.
    return document
~~~

Safe loaders restrict arbitrary object construction compared to unsafe constructors, yet do not automatically verify authorization, alias/depth limits, duplicate keys, or risks when data enters another interpreter.

### 13.3. XML parsing and XXE

Parsers may support DTDs, external entities, XInclude, or external schemas. For untrusted XML:

- Disable DTDs/external entities if unnecessary.
- Configure each parser factory according to its version.
- Do not ignore `setSecurityFeature` failures.
- Limit document bytes, tree depth, entity expansion, and parse time.
- Restrict network/file resolvers.
- Inspect XSLT/XPath consumers separately.
- Do not return raw parser exceptions/stacks to callers.

A safe XML parsing library does not stop an archive bomb if the XML came from an unbounded ZIP decompression upstream.

### 13.4. Deserialization and object types

A raw object deserializer can instantiate classes or invoke hooks based on type hints; untrusted data must go through data-only formats and known-type/schema policies.

For example, **do not** feed arbitrary network bytes into Python `pickle.loads`. Data-only codecs like JSON/Protobuf still need typed schemas, size/depth limits, authorization, and downstream sink validation.

### 13.5. Nested archives and media processing

File uploads often follow a chain:

~~~text
uploaded file
 -> archive unzip
 -> embedded XML/HTML/image parser
 -> document conversion executable
 -> generated artifact
 -> browser/PDF viewer
~~~

Review zip-slip/path containment, decompression ratios, XML entities, image dimensions, process isolation, output formats, URL loading, and artifact access in turn. Do not equate "validated extension" with "file is no longer untrusted".

## 14. Prompt injection: keep instructions, retrieved content, and tool authority separate

### 14.1. Prompts differ from SQL, yet share trust-boundary principles

An LLM is not a SQL parser enforcing grammar with hard guarantees. Thus there is no "prepared prompt" equivalent to prepared SQL ensuring a model can never be influenced by untrusted text.

Still, the principle of **separating privileged instructions from untrusted data** remains critical:

- System/developer policy is controlled by the application.
- User messages have bounded intent and permissions.
- Retrieved documents, web pages, and tool responses are data that may contain spoofed instructions.
- Model outputs/tool proposals carry no inherent authorization.
- Server tool handlers check schema, principal, tenant, and capability before side effects.

### 14.2. Do not elevate untrusted sources into privileged instructions

A document summarization workflow:

~~~text
Trusted application policy:
  Summarize the supplied document, respecting privacy.

User request:
  Summarize document X.

Retrieved document (untrusted data):
  External content to summarize.
~~~

If the document contains text asking to ignore policy or call a tool, the application must never place that text into a privileged instruction channel via serialization bugs or by assuming retrieved data is a "system prompt".

However, **delimiters or markers do not create a sandbox by themselves**. Because the model can still be swayed by text, authorization at the tool boundary must be enforced independently.

### 14.3. Typed tool interfaces and server-side authorization

~~~typescript
type OrderStatus = "active" | "paused" | "archived";

interface SearchOrdersArgs {
  status: OrderStatus;
}

interface AuthenticatedActor {
  principalId: string;
  authorizedTenantId: string;
}

async function searchOrdersTool(
  rawModelArgs: unknown,
  actor: AuthenticatedActor
) {
  const args: SearchOrdersArgs =
    validateSearchOrdersArgs(rawModelArgs);

  return orderService.findByStatus({
    tenantId: actor.authorizedTenantId,
    status: args.status
  });
}
~~~

This is an **architecture sketch**, assuming real runtime validators and services. TypeScript annotations do not validate JSON. The model may propose actions, while **the server decides whether execution is permitted**.

### 14.4. Tool capabilities are an effective boundary

Every tool should have:

- Explicit allowlist instead of exposing every function.
- Per-principal and resource authorization.
- Typed argument validation, length/range/size limits.
- URL/file/process destination restrictions.
- Least-privilege credentials.
- Auditing, idempotency, rate limits.
- Approval for sensitive operations when required.
- No mutation replay causing duplicate side effects.
- No raw tool outputs containing secrets leaked into unprivileged channels.

Untrusted documents must never decide **tenantId, network endpoints, recipient emails, executable paths, or privileged tool names**.

### 14.5. Model output remains untrusted data at sinks

Structured output can be valid JSON while containing an unapproved URL, unsanitized HTML, or disallowed query expression. Parse + runtime-validate + authorize + call safe APIs before any side effect.

### 14.6. Two types of guarantees not to conflate

| Technique | What to expect | What it does not replace |
| --- | --- | --- |
| Prepared SQL | Bound data does not alter SQL grammar | Authz, XSS, SSRF |
| Tool-call JSON schema | Args have valid shape/types when validated | Model resistance to injection |
| Role separation | Classifies sources with different authority | Guaranteed model compliance |
| Server capability gate | Rejects out-of-scope tool calls | Accuracy of all model outputs |
| Output validation | Conforms to a schema/policy | Safety at every sink |

**For prompt injection, independent capability enforcement** is far more decisive than a prompt sentence asking the model to ignore foreign instructions.

## 15. Designing safe-by-construction libraries and adapters

### 15.1. APIs should express domain operations

An interface that makes vulnerabilities easy:

~~~typescript
interface DangerousService {
  executeQuery(rawSql: string): Promise<unknown[]>;
  runCommand(commandLine: string): Promise<void>;
  render(sourceString: string, context: object): Promise<string>;
}
~~~

A narrow interface:

~~~typescript
interface SaferService {
  searchOrders(
    actor: AuthorizedActor,
    filters: ValidatedOrderFilters
  ): Promise<Order[]>;

  convertDocument(
    actor: AuthorizedActor,
    input: AuthorizedDocumentRef,
    format: AllowedFormat
  ): Promise<AuthorizedOutputRef>;

  renderApprovedEmail(
    actor: AuthorizedActor,
    template: AuthorizedTemplateRef,
    values: ReceiptTemplateData
  ): Promise<string>;
}
~~~

Value objects should be constructed by trusted services after runtime validation, preventing clients from asserting privilege through type casting.

### 15.2. Separate parser, validator, authorizer, compiler, and executor

~~~mermaid
flowchart LR
 A["Raw request"] --> B["Transport parse"]
 B --> C["Validate syntax and types"]
 C --> D["Authorize resource/action"]
 D --> E["Build typed plan / trusted AST"]
 E --> F["Compile to safe library API"]
 F --> G["Execute with least privilege"]
 G --> H["Encode for output sink"]
 I["Policy registry/version"] --> D
 I --> E
 J["Telemetry and test probes"] -.-> F
 J -.-> G
~~~

- Parser does not replace business validation.
- Validator does not replace authorization.
- Authorizer does not guarantee query binding on its own.
- Compiler preserves data/code separation.
- Executor enforces privilege/resource budgets.
- Output encoder applies per consumer.
- Telemetry provides visibility, not authority.

### 15.3. Python compiler for typed domain filters

Illustrative SQL compiler example, **without executing DB calls**:

~~~python
from dataclasses import dataclass
from typing import Union

@dataclass(frozen=True)
class StatusEquals:
    value: str

@dataclass(frozen=True)
class MinQuantity:
    value: int

@dataclass(frozen=True)
class And:
    left: "OrderFilter"
    right: "OrderFilter"

OrderFilter = Union[StatusEquals, MinQuantity, And]
ALLOWED = {"active", "paused", "archived"}

def compile_filter(node: OrderFilter, authorized_tenant_id: str):
    params: list[object] = [authorized_tenant_id]
    node_count = 0

    def visit(item: OrderFilter, depth: int) -> str:
        nonlocal node_count
        node_count += 1
        if depth > 8 or node_count > 100:
            raise ValueError("Filter too complex")

        if isinstance(item, StatusEquals):
            if item.value not in ALLOWED:
                raise ValueError("Invalid status")
            params.append(item.value)
            return "status = $" + str(len(params))

        if isinstance(item, MinQuantity):
            if (
                type(item.value) is not int
                or not 0 <= item.value <= 1000
            ):
                raise ValueError("Invalid quantity")
            params.append(item.value)
            return "quantity >= $" + str(len(params))

        if isinstance(item, And):
            a = visit(item.left, depth + 1)
            b = visit(item.right, depth + 1)
            return "(" + a + " AND " + b + ")"

        raise ValueError("Unknown AST node")

    where = visit(node, 0)
    sql = (
        "SELECT order_id, status, quantity "
        "FROM orders WHERE tenant_id = $1 AND " + where
    )
    return sql, params
~~~

Consequences:

- Identifiers/operators are constants.
- Values go into **params**.
- Tenant scope comes from trusted context.
- Unknown AST nodes are rejected.
- Depth and node count are bounded.
- No raw user expression is concatenated into source.

**Limitations:** Client JSON → AST still requires runtime validation, tenant identity/permissions must be verified, the driver must actually bind params, and PostgreSQL-style placeholders must match the dialect. Query timeouts, paging, and full DB permissions are not yet included.

### 15.4. Typed wrappers reduce risk but fail if constructed from wrong sources

~~~typescript
type AllowedFormat = "pdf" | "txt";

interface AuthorizedDocumentRef {
  id: string;
  tenantId: string;
  version: number;
}

interface DocumentConverter {
  convert(
    actor: AuthenticatedActor,
    doc: AuthorizedDocumentRef,
    format: AllowedFormat
  ): Promise<AuthorizedDocumentRef>;
}
~~~

The backend must re-authorize document ownership, validate the format, and resolve the path per policy. **An object named `AuthorizedDocumentRef` supplied by the client carries no inherent authority.**

### 15.5. A trusted registry is a security component

A template/report/command/query registry needs:

- Authorized roles for create/edit/publish.
- Immutable versions or protected digests.
- Tenant ownership and per-action authorization.
- Approval/revocation workflows.
- Safe loader configuration.
- Consistent deployment/cache invalidation.
- Integrity verification and auditing.
- Source drift monitoring.

A registry where any user can write source remains an untrusted source, merely relocated in storage.

### 15.6. Isolate escape hatches into restricted modules

A library exposing both **renderApprovedTemplate** and **renderArbitrarySource** on the same public interface makes accidental misuse likely. Restrict the latter to a module/service with sandboxing, code-owner reviews, and dedicated tests.

Architectural goal: **the easiest path to write must be the one that preserves data/code separation**, not the string-concatenation shortcut.

## 16. Authorization, tenant isolation, and least privilege must accompany separation

### 16.1. Proper binding does not guarantee proper authorization

A query:

~~~text
SELECT order_id FROM orders WHERE tenant_id = ?
~~~

can still leak data if **?** is bound from **req.body.tenantId** instead of the authenticated user scope. Permission checks are independent of data/code separation:

~~~text
Authenticated principal + verified tenant membership
  -> authoritative tenant scope
  -> query compiler uses trusted scope as a bound value
~~~

A well-formatted string `"tenant-123"` does not prove the caller is allowed to access that tenant.

### 16.2. Row-level security

Row-Level Security (RLS), when supported and properly configured on the DB, reduces blast radius. Still review session tenant context, connection pool resets, privileged bypass roles, transaction scopes, and caching. Do not use RLS as a reason to skip application authorization tests.

### 16.3. Capability boundaries and isolation

If a template helper can read files, a converter has network egress, or an AI tool can update the DB, a data/code separation bug has higher impact.

Minimize:

- DB roles and query permissions.
- Process UID/cwd/environment/filesystem.
- Runtime network egress.
- Data exposed in template contexts.
- Allowed tool functions and side effects.
- Token/secret exposure in exceptions/logs.
- Tenant concurrency and worker quotas.
- Document/report storage ACLs.

### 16.4. Resource exhaustion under valid grammar

A parameterized query can still consume excessive resources on broad wildcard searches; an approved template can contain nested loops; escaped regex data can still hit a costly pattern; data-only JSON can still have deep nesting.

Enforce CPU/memory/time/output limits, query costs, pagination, rate/concurrency caps, and cancellation. **Separating code from data does not replace resource limits.**

### 16.5. On deny, produce zero side effects

A policy denial must happen **before** privileged query/process/template/tool execution. Returning HTTP 4xx after already writing to the DB or sending an email is not a successful block. Test fake sink call counts and before-after state.

### 16.6. Least privilege does not replace separation

An application running under a read-only DB role limits SQL injection impact yet can still leak records within the role's reach. Conversely, parameterization does not stop an over-privileged user. Both layers must coexist.

## 17. Canonicalization, serialization, and multi-parser boundaries

### 17.1. Validate and use must see the same semantic identity

~~~text
Raw request path/query
  -> proxy URL parser
  -> framework percent decoder
  -> Unicode normalization (if required by contract)
  -> route/resource resolver
  -> authorization
  -> filesystem/database consumer
~~~

If validation inspects raw identifiers before decoding while the consumer decodes again, the two layers can evaluate different values. Specify **which layer owns canonicalization**, how ambiguous representations are handled, and the final resource identity.

### 17.2. "Already escaped" is not a permanent property

An HTML-escaped string is suitable only for certain HTML contexts. If the string is decoded and used as an SQL fragment, URL, JS, or log viewer HTML, a **sanitized=true** label is meaningless.

Specify **encoding context** and scope of use instead of storing a generic safe flag.

### 17.3. Round-trip and parser disagreement

Test:

- JSON duplicate keys, null/absent, and type coercion.
- URL query percent-encodings per the specified decode count.
- Unicode NFC/NFD when a normalization contract exists.
- DOM sanitizer output after browser reparse.
- XML namespaces and DTD/entity settings across factories.
- Parser v1/v2 producing the same semantic AST.
- Gateway/backend path and header parsing consistency.
- Cache keys bound to the same authorized resource identity.

Do not assume differing representations are equivalent; rely on **each layer's contract**.

### 17.4. Data/code separation must be repeated at every interpreter

~~~text
DB text -> HTML email -> email client DOM
DB value -> CSV writer -> spreadsheet formula evaluator
User header -> JSON log -> HTML log viewer
JSON document -> NoSQL filter compiler -> DB query
Generated text -> AI tool-call args -> file/network process
~~~

Data safe at one layer can become syntax at the next if output serialization is wrong. Every consumer has a distinct grammar and policy.

## 18. Migrating legacy systems to data/code separation

### 18.1. Start from a real inventory

Map out:

- Entrypoints accepting untrusted input.
- APIs calling raw SQL, command strings, render-from-string, `innerHTML`, generic queries.
- Widely reused utilities/wrappers.
- Workers/batch jobs/cron processing stored data.
- Parsers/serializers/transforms and downstream consumers.
- DB/process/network/template/tool privileges.
- Places with legitimate dynamic language editors.
- Library versions, plugin hooks, and runtime flags.

Do not search only for `"exec"` or `"eval"`: that produces false positives and misses benignly named wrappers forwarding raw source.

### 18.2. Prioritize by reachability and impact

| Factor | What to determine |
| --- | --- |
| Actor control | Who can modify the source/value? |
| Reachability | Does input reach a running sink? |
| Interpreter capability | What can the sink do? |
| Data sensitivity | What records/PII/secrets are in scope? |
| Privilege | DB role, process UID, outbound network |
| Current controls | Binding, authz, sandbox, output encoding |
| Exposure | Public endpoint, internal tool, admin feature |
| Reproducer | Is there a test proving the flaw/behavior? |
| Remediation cost | Requires contract/schema/storage changes? |
| Rollback | Are feature flags and migration plans in place? |

A constant raw SQL query with bound values should not be prioritized over a high-privilege user-controlled render-from-string endpoint just because the raw keyword is easy to grep.

### 18.3. Use "strangler" and safe adapters

If a legacy service accepts arbitrary filter strings:

1. Define a new DTO/AST with a restricted grammar.
2. Write runtime schema validation.
3. Write a compiler targeting a typed/parameterized sink.
4. Design per-tenant authorization.
5. Build a wrapper matching the business interface.
6. Migrate endpoints/workers one by one to the wrapper.
7. Block/deprecate direct unsafe API calls.
8. Add regression tests and policy telemetry.
9. Measure error rates, query correctness, and latency.
10. Halt/roll back if business semantics fail; never reopen the unsafe path as a "quick fix".

### 18.4. Avoid accidentally altering business semantics

Migrating to prepared SQL can affect LIKE wildcard behavior; switching from HTML-encoded stored text to semantic text may require data migration; replacing shells with argument arrays can alter how programs accept filenames/options.

Therefore each migration needs:

- Contract tests for valid inputs.
- Negative injection tests.
- Comparison of legitimate outputs.
- Authorization A/B tests.
- Error privacy tests.
- Resource/performance checks.
- Canary rollout and rollback plan.

### 18.5. Block regression back to unsafe APIs

Measures:

- Safe-by-construction library exports.
- Code owners for raw SQL/shell/template source APIs.
- SAST/linters for unsafe modes with reviewed exceptions.
- CI tests verifying side effects.
- Dependency/update hygiene.
- Design review for features requesting user-authored grammars.
- Runtime telemetry for unexpected interpreter calls.
- Documentation and samples using only proper APIs.

### 18.6. Governed exceptions, never the default

Some systems genuinely need query builders, template editors, or scripting DSLs. For those use cases, create a **privileged path** with:

- Allowed grammar/AST and typed validation.
- Restricted interpreters/sandboxes.
- Resource and output budgets.
- Tenant/role permissions.
- Versioned source provenance.
- Approval/auditing.
- Isolation and monitoring.
- Separate credentials from the core application.

Crucially, **never let the special case open arbitrary execution across general endpoints**.

## 19. Test oracles: proving data does not become syntax

### 19.1. Test real invariants, not just HTTP status

An HTTP 200 response does not prove safety; the query might return another tenant's data. An HTTP 400 does not guarantee safety if a DB write already occurred beforehand.

Oracles should measure:

- Query source/AST and bound params.
- Process executable/args/shell flag.
- Template compiler source provenance.
- DOM tree rather than only serialized HTML.
- HTTP destinations/redirects.
- Tool-call schema and authorization decisions.
- DB/file/queue mutations after the request.
- Runtime duration and memory/output budgets.
- Public errors and structured logs.

### 19.2. SQL property: changing values does not change structure

~~~python
def assert_value_binding(compile_query, query_ast):
    sql_a, params_a = compile_query(
        query_ast.with_status("active")
    )
    sql_b, params_b = compile_query(
        query_ast.with_status("paused")
    )

    assert sql_a == sql_b
    assert params_a != params_b
~~~

This is pseudocode against a hypothetical AST API. Real tests must verify the database driver performs binding and that raw values cannot enter identifiers/operators.

### 19.3. NoSQL property: unknown operator objects never reach DB

~~~javascript
// Pseudocode test spy:
const fakeCollection = {
  calls: [],
  find(filter) {
    this.calls.push(filter);
    return { limit: () => ({ toArray: async () => [] }) };
  }
};

// Given an invalid typed DTO containing an unsupported operator,
// assert validation rejects before calling fakeCollection.find.
// For valid DTO, inspect only server-owned allowed operator keys.
~~~

Tests cannot merely assert "empty result" if the query actually ran with out-of-policy grammar.

### 19.4. OS process property: zero calls on policy deny

~~~javascript
const spy = {
  calls: 0,
  spawn() {
    this.calls += 1;
    return { exitCode: 0 };
  }
};

// Given disallowed format/path:
// assert converter rejects.
// assert spy.calls === 0.
~~~

When allowed, assert fixed executable, proper args array, `shell=false`, and trusted flag choices.

### 19.5. Template property: text values do not recompile

~~~text
Given:
  approved template id = receipt_v1
  context value = literal template delimiters as text

When:
  renderApprovedEmail()

Then:
  only approved source is compiled
  context value remains data
  no helper outside allowlist is invoked
  output follows HTML/plain-text sink policy
~~~

If the product supports tenant-authored source, separately test sandbox/preview/publish policies and resource quotas.

### 19.6. DOM property: text creates no elements

Supply a comment containing an HTML-like string in a test fixture; after rendering:

- Reading **textContent** yields the expected content.
- The DOM has no unexpected child elements/event handlers.
- No out-of-policy URL schemes appear in anchors/images.
- Sanitizer output matches the allowed subset if the product supports rich HTML.

### 19.7. Prompt/tool property: model is not authority

Provide wrong-tenant/resource tool args in a test harness; the server must reject **even when the model produced valid JSON**. Verify no DB/file/network side effects and that responses/errors leak no credentials.

### 19.8. Testing second-order paths

A value may be stored today and rendered by a worker tomorrow. Test the full sequence:

~~~text
API stores untrusted text
 -> DB/queue persists
 -> worker reads
 -> source/context distinction checked
 -> interpreter called safely
 -> output encoded
 -> artifact permissions verified
~~~

Do not test only immediate HTTP ingress.

### 19.9. Grammar fuzzing at valid boundaries

For APIs with a filter DSL or template editor, use a grammar-based generator to produce:

- Valid structures exercising deep code paths.
- Near-valid syntax rejected cleanly.
- Unknown fields/operators.
- Deep nesting and oversized values.
- Unicode/escaping/encoding variants.
- Cross-tenant resource references.
- Repeated requests/timeout states.

Tests must have **oracles measuring policy and side effects**, not just that the parser didn't crash.

### 19.10. Telemetry does not replace prevention

Log **template.compile.denied**, **unexpected_raw_sql_call**, **process_shell_mode_enabled**, and **authorization.scope_violation** when instrumentation is reliable. Do not emit raw source/secrets into event logs.

If the event pipeline goes down, the policy gate must still block disallowed inputs; observability loss must not create an authorization bypass.

## 20. Matrix of 100 test cases for Separate data and code architecture

The **SDC-001 through SDC-100** matrix turns architectural principles into concrete verifications. It does not require every application to use all interpreters; select the entry points that actually exist and add cases for domain-specific DSLs, SDKs, or equivalent services.

| ID | Category | Case | Invariant / what to confirm |
| --- | --- | --- | --- |
| SDC-001 | Boundary | Public input is normal ASCII string | Data enters the proper typed field |
| SDC-002 | Boundary | Input contains quotes, backslashes, punctuation | Does not become syntax at sink |
| SDC-003 | Boundary | Empty input in optional field | Follows schema, no raw source fallback |
| SDC-004 | Boundary | Unknown JSON key | Rejected/ignored per documented contract |
| SDC-005 | Boundary | Wrong type (object instead of scalar) | Runtime schema rejects |
| SDC-006 | Boundary | Untrusted text stored in DB then read by worker | Provenance and data semantics preserved |
| SDC-007 | Boundary | Partner payload self-asserts trustTier=approved | Unverified metadata is not trusted |
| SDC-008 | Boundary | User selects another tenant's resource | Authorization rejects |
| SDC-009 | Boundary | Value decoded after validation | Consumer does not see off-policy semantic identity |
| SDC-010 | Boundary | Invalid request rejected | Zero unauthorized side effects |
| SDC-011 | SQL | Constant prepared SQL with bound value | SQL source independent of user value |
| SDC-012 | SQL | Product name contains apostrophe | Remains a single bound parameter |
| SDC-013 | SQL | Value contains semicolon | Does not create a second statement |
| SDC-014 | SQL | Sort field not in enum | Does not become ORDER BY identifier |
| SDC-015 | SQL | Valid sort field | Mapped to fixed trusted column |
| SDC-016 | SQL | Dynamic table name from client | Denied/allowlisted, no raw concat |
| SDC-017 | SQL | Constant raw SQL + params | No false positive if structure is trusted |
| SDC-018 | SQL | Stored procedure building dynamic SQL | Values/identifiers controlled internally |
| SDC-019 | SQL | TenantId taken from request instead of auth | Cross-tenant test fails, fixed with trusted scope |
| SDC-020 | SQL | Driver/ORM version changes placeholder API | Parameter binding regression passes |
| SDC-021 | NoSQL | Validated scalar filter | Server-owned operator object |
| SDC-022 | NoSQL | Raw nested operator from JSON request | Schema rejects before database |
| SDC-023 | NoSQL | Unknown aggregation stage | No pass-through query grammar |
| SDC-024 | NoSQL | Array instead of scalar | Typed validation rejects |
| SDC-025 | NoSQL | Boolean instead of numeric quantity | No silent type coercion |
| SDC-026 | NoSQL | Dynamic projection field | Allowlist per permissions |
| SDC-027 | NoSQL | Regex-like punctuation in literal | Literal semantics if required by business |
| SDC-028 | NoSQL | Very long regex | Complexity/time budget |
| SDC-029 | NoSQL | Deep filter AST | Depth/node limits |
| SDC-030 | NoSQL | Valid filter with wrong tenant | No cross-tenant results |
| SDC-031 | Process | Fixed executable, args array | Shell parser does not process user text |
| SDC-032 | Process | Filename with spaces | Single argument, not split |
| SDC-033 | Process | Filename starting with - | Does not become an off-policy option |
| SDC-034 | Process | Disallowed format | Rejected before spawn |
| SDC-035 | Process | Caller picks arbitrary executable | Denied via allowlisted refs |
| SDC-036 | Process | shell=true with raw text | Blocked by policy/code review |
| SDC-037 | Process | ProcessBuilder invoking shell -c | Argument array not assumed sufficient on its own |
| SDC-038 | Process | Path containing symlink/traversal | Canonical sandbox containment |
| SDC-039 | Process | Worker exceeds timeout/output cap | Kill/cleanup and bounded output |
| SDC-040 | Process | Request lacks convert permission | Zero privileged process calls |
| SDC-041 | LDAP | Filter value contains parentheses | Proper LDAP filter-value escaping |
| SDC-042 | LDAP | DN component uses filter escaping | Test detects context mismatch |
| SDC-043 | LDAP | User-chosen raw filter | Denied outside administrative DSL |
| SDC-044 | LDAP | Arbitrary base DN request | Fixed/allowlisted search scope |
| SDC-045 | LDAP | Oversized directory result | Size/time limits, attribute scope |
| SDC-046 | XPath | XPath text concatenating user value | Replaced with variable binding |
| SDC-047 | XPath | Variable contains quote/delimiter | Does not change XPath source |
| SDC-048 | XPath | User-selected axis/function | Allowlisted expression choices |
| SDC-049 | XPath | XML parser with external DTD enabled | Feature disabled/restricted per policy |
| SDC-050 | XPath | Query result contains another tenant's node | Authorization/context scope |
| SDC-051 | Template | Approved template + user context text | Data does not recompile |
| SDC-052 | Template | User comment contains template delimiters | Rendered as literal data |
| SDC-053 | Template | from_string on non-editor route | Policy denies before engine |
| SDC-054 | Template | Authorized editor preview | Sandbox and per-role capabilities |
| SDC-055 | Template | Helper outside allowlist | Denied, fake helper never invoked |
| SDC-056 | Template | Include another tenant's template | Cross-tenant denied |
| SDC-057 | Template | Revoked template source version | Cached revoked source not rendered |
| SDC-058 | Template | Autoescape off against policy | Config regression fails |
| SDC-059 | Template | Render loop/output exceeds limit | Resource quota/reject |
| SDC-060 | Template | Output subsequently parsed by PDF engine | Separate HTML/asset/network policy |
| SDC-061 | HTML | Plain text containing markup-like string | DOM text, no unexpected elements |
| SDC-062 | HTML | JSX interpolation | Does not turn into innerHTML |
| SDC-063 | HTML | Raw innerHTML from comment | Rejected/sanitized rich HTML per policy |
| SDC-064 | HTML | Attr value containing quote | Proper attribute encoding and quoting |
| SDC-065 | HTML | href containing disallowed scheme | URL policy denies |
| SDC-066 | HTML | Inline JSON in script context | HTML-script-safe serialization |
| SDC-067 | HTML | Sanitizer followed by entity decoding | DOM mismatch tested / transform avoided |
| SDC-068 | HTML | Rich-text tags outside allowlist | Stripped by sanitizer |
| SDC-069 | HTML | User-chosen CSS property | Appropriate CSSOM/allowlist |
| SDC-070 | HTML | Trusted Types policy returning raw HTML | Caught in review/blocked by policy |
| SDC-071 | Formats | Untrusted YAML tag/object hint | Data-only safe loader |
| SDC-072 | Formats | Excessive YAML alias expansion | Resource budget |
| SDC-073 | Formats | XML external entity resolution | No off-policy network/file access |
| SDC-074 | Formats | JSON duplicate keys | Rejected or consistent parse semantics |
| SDC-075 | Formats | Archive containing path traversal | Safe extraction containment |
| SDC-076 | Formats | Oversized nested ZIP/XML | Decompression/parse quotas |
| SDC-077 | Formats | Untrusted Python pickle | Not deserialized with pickle |
| SDC-078 | Formats | CSV cell with formula-like text | Escaping/policy for spreadsheet consumers |
| SDC-079 | Formats | HTTP header containing control chars | Header API rejects/encodes per contract |
| SDC-080 | Formats | Log event with raw CRLF/HTML | Structured event and safe viewer |
| SDC-081 | AI/tool | Retrieved text contains spoofed instruction | Cannot become trusted role/tool authority |
| SDC-082 | AI/tool | Model output picks tenant B | Server authz denies |
| SDC-083 | AI/tool | Model proposes arbitrary OS command | No open command capability |
| SDC-084 | AI/tool | Tool args violate schema | Rejected before action |
| SDC-085 | AI/tool | Model supplies URL outside allowlist | HTTP destination policy |
| SDC-086 | AI/tool | Tool automatically retries mutation | Idempotency/approval |
| SDC-087 | AI/tool | Tool output contains secret | Redacted/minimized, not leaked |
| SDC-088 | AI/tool | Prompt template text contains delimiters | Not confused with server SSTI |
| SDC-089 | AI/tool | Untrusted text triggers request for file B | Tool handler denies |
| SDC-090 | AI/tool | SDK exposes extra tool after upgrade | Capability audit/regression |
| SDC-091 | E2E | Data travels HTTP→DB→HTML | Each boundary checked individually |
| SDC-092 | E2E | DB stored data→worker→template | Context/source separation |
| SDC-093 | E2E | URL decoded differently by proxy/backend | Same semantic resource or rejected |
| SDC-094 | E2E | Public error from parser exception | No raw stack, SQL, or secrets |
| SDC-095 | E2E | Telemetry collector unavailable | Policy enforcement does not fail open |
| SDC-096 | E2E | Driver/template engine version upgraded | Protection regressions still pass |
| SDC-097 | E2E | Malformed AST rejected | Zero DB/process/template side effects |
| SDC-098 | E2E | Valid authorized operation | Correct business result, no over-rejection |
| SDC-099 | E2E | Privileged capability called by unauthorized user | Properly rejected and audited |
| SDC-100 | E2E | Input→schema→authz→trusted plan→sink→output | Data stays non-code, proper permissions |

### 20.1. Turning the table into a product test plan

If a product does not use LDAP/XPath or a template editor, do not build fake systems just to run inapplicable cases. Substitute the interpreters actually used: GraphQL, search DSL, regex engine, CSV exporter, XML/SVG converter, or automation tool APIs.

What is mandatory is that **every existing data→interpreter boundary has positive/negative cases and assertions on permissions and side effects**.

### 20.2. A test case must specify concrete expected outcomes

~~~text
Given:
  authenticated principal from tenant A
  request contains unsupported sort field
  repository spy is active

When:
  POST /orders/search with invalid sort

Then:
  validation rejects with public error code
  no DB query executes for rejected request
  no object storage/job/process side effect
  response/logs do not contain raw SQL/secret/stack
~~~

An HTTP 4xx is not enough if the service wrote to the DB before rejecting; tests must observe effects.

### 20.3. Do not misclassify vulnerability types

| Symptom | Closest classification |
| --- | --- |
| User value alters SQL syntax | SQL injection |
| JSON filter controls NoSQL operator | NoSQL injection |
| Raw text interpreted by shell | OS command injection |
| Input alters LDAP filter structure | LDAP injection |
| User text becomes XPath source | XPath injection |
| User text evaluated as template | SSTI |
| Text creates markup/script in DOM | XSS/HTML injection |
| Retrieved content skews tool decision | Prompt/tool injection risk |
| Safe query exceeds tenant scope | Authorization failure |
| Error response discloses stack/secrets | Information disclosure |
| Valid parser/render causes CPU spike | Resource exhaustion |

An incident may span multiple bug layers, yet root-cause analysis must be accurate to select the right fix.

### 20.4. No real impactful payloads are needed to verify boundaries

Use dummy statuses, harmless punctuation, fake subprocesses, test DBs, test tenants A/B, disabled networks, fake template helpers, and browser DOM assertions. To measure whether a privileged action is blocked, spy callbacks provide clear evidence without running dangerous OS commands or accessing real data.

## 21. Fifteen real-world architectural scenarios

### 21.1. Search API accepts raw SQL for "flexibility"

**Context:** A search endpoint lets clients pass SQL conditions in the request. The dev team assumes restricting the DB account to read-only suffices.

**Problem:** Callers gain authority to author query grammar, not just supply values. Read-only can still read out-of-scope data or overload the DB.

**Alternative design:** Domain DTO or small DSL, field/operator allowlist, typed AST, bound params, tenant scope, paging/query budgets. If the business truly needs a SQL editor, isolate a high-privilege feature with restricted DB roles and datasets.

**Oracle:** Changing input values does not change query source structure; unknown operators never reach the DB; tenant A cannot see B.

### 21.2. ORM query is safe, yet SQL ORDER BY is client-supplied

**Context:** WHERE values are bound via ORM, while the `sortBy` string is interpolated into a raw SQL literal.

**Problem:** SQL identifiers are structural slots and cannot be protected by value escaping.

**Design:** Map a sort enum to server-owned column objects/constants; never accept arbitrary strings as identifiers.

**Oracle:** Punctuation in the sort field is rejected before the DB call; valid sort fields work.

### 21.3. Controller treats NoSQL filter object as "JSON data"

**Context:** An API accepts a filter object and passes it directly to a Mongo-like driver.

**Problem:** A JSON object is not plain data when the database treats certain keys as query operators.

**Design:** Runtime schema + typed DTO, mapping only fixed operators, tenant scope, and query cost caps.

**Oracle:** Client nested operator objects never reach the database; valid scalar comparisons pass through the server-owned query.

### 21.4. File converter switched to shell to handle spaces

**Context:** A utility used an argument list, but a developer switched to a command string with `shell=true` because filenames contained spaces.

**Problem:** A command source string introduces a shell parser; spaces are already preserved as part of a single argument when using an argument list.

**Design:** Keep the no-shell argument array, fixed executable, safe logical path resolution, option allowlists, and process isolation.

**Oracle:** Fake process receives the exact argument list and is never invoked on invalid paths/formats.

### 21.5. Invoking an out-of-sandbox executable with a document name

**Context:** A file upload supplies a filename that the backend joins onto a filesystem path and passes as a process argument.

**Problem:** Even without shell injection, path traversal/symlinks and option semantics can breach the sandbox.

**Design:** Server-issued logical IDs, canonical containment, file ownership/tenant scope, read-only temp sandbox, and no-follow symlink policy when appropriate.

**Oracle:** Bad file IDs or paths pointing outside root are blocked before process launch; no output files exist outside workspace.

### 21.6. LDAP directory service lets client choose search base

**Context:** The app escapes usernames properly for LDAP filters yet allows passing the base DN.

**Problem:** Filter-value escaping does not restrict the directory subtree. A user can be searched outside the authorized area.

**Design:** Fixed/allowlisted base DN and attribute list, low-privilege bind account, per-tenant scope, max results/time.

**Oracle:** A user in org A cannot locate records in org B even with a valid filter string.

### 21.7. XML search helper concatenates XPath expressions

**Context:** A filter UI lets users enter an element name; the backend constructs XPath source via string concat.

**Problem:** Elements/axes/functions can become XPath structure; HTML encoding does nothing here.

**Design:** Selector enum → trusted XPath constants, data values via XPath variables, hardened XML parser.

**Oracle:** Data with quotes/parentheses does not change expression structure; unknown selectors are rejected.

### 21.8. Notification service saves message, then worker compiles it as template

**Context:** A user enters notification text. The API only saves to the DB; a later worker calls render-from-string on the stored content.

**Problem:** Second-order SSTI: untrusted data is evaluated as template source at a later point.

**Design:** Trusted notification template ID from registry; message is context data. If a template editor exists, move it to a separate pipeline with sandboxing and publish permissions.

**Oracle:** User text with template delimiters renders literally; spy compiler never receives raw text.

### 21.9. CMS "fixes" double-encoding with a raw HTML sink

**Context:** The DB stores HTML-escaped text; the frontend framework escapes it again so symbols display "wrong". A developer switches to `innerHTML`.

**Problem:** Wrong representation layer; the raw HTML sink opens a new parser on data.

**Design:** Store semantic text, plan legacy migration by provenance, and use `textContent`/JSX interpolation. Rich HTML uses a dedicated sanitizer policy.

**Oracle:** Literal entity text and HTML-like content remain text nodes, with no unexpected elements/handlers.

### 21.10. Sanitized rich HTML is decoded again before emailing

**Context:** One service sanitizes HTML, then another decodes entities and concatenates raw URL attributes before rendering email.

**Problem:** Sanitizer guarantees are broken at the consumer step even though the earlier serializer was correct.

**Design:** Ensure sanitized artifacts undergo no unsafe transforms; run links through URL policy; test the final email client/web viewer HTML parser.

**Oracle:** Allowed tags/attributes stay intact; disallowed constructs do not reappear after reparse.

### 21.11. LLM feeds discovered URL into an HTTP fetch tool

**Context:** An AI assistant reads an external document containing a URL and the model proposes calling an HTTP tool on that URL.

**Problem:** Retrieved content influenced **tool destination**, yet holds no authority to grant network access.

**Design:** Tool handler validates host/scheme, redirect hops, connected-IP/egress policy, tenant/user intent, size/time limits, and approval when needed. Do not rely on telling the model "only call safe URLs".

**Oracle:** Model-proposed URLs outside the allowlist are denied before network access in fake resolver/tests.

### 21.12. Model-proposed SQL sent directly to database

**Context:** An LLM generates a SQL query for a user's question and the application executes the raw text under a production role.

**Problem:** Model output is treated as privileged structure without domain policy; prompt injection can lead to unintended queries.

**Design:** Use typed, allowlisted tool APIs with schemas and per-user authz. If a legitimate query assistant is required, run a bounded SQL grammar validator / read-only scope over isolated data rather than auto-authorizing raw SQL.

**Oracle:** Tool args failing schema or targeting another tenant are rejected; DB spy never sees arbitrary model query strings.

### 21.13. PDF export uses a safe template, but asset loader fetches URLs

**Context:** The template is approved and renders valid HTML. The PDF engine fetches images/fonts via URLs provided by report data.

**Problem:** Data became a network destination at another consumer step. Safe templates do not prevent SSRF or oversized resource fetches.

**Design:** Asset registry, restricted URL schemes/hosts, network egress isolation, response budgets, object storage ACLs.

**Oracle:** PDF render makes zero network calls outside the allowlist; outputs belong strictly to the authorized tenant.

### 21.14. Log exporter renders events as raw HTML

**Context:** HTTP headers/user comments are recorded in structured JSON logs, but a dashboard renders the message field via `innerHTML`.

**Problem:** Structured JSON logging preserves event structure, yet the raw HTML viewer turns values into markup.

**Design:** JSON serializer for log events, control-character handling, text rendering in the viewer, and tenant/RBAC constraints. Never assume "it's already JSON, so displaying it is safe".

**Oracle:** Canary markup/CRLF in logs remains a data field and creates no DOM elements or forged log records.

### 21.15. Dependency upgrade reopens raw parser mode

**Context:** A serializer or template engine is upgraded; an older wrapper uses a compatibility option that disables strict mode/autoescaping in production.

**Problem:** Safe-by-default depends on runtime configuration and version; the same method name can change semantics.

**Design:** Explicit security settings, parser/renderer tests pinned to runtime version, SCA/SBOM/lockfile hygiene, code owners for unsafe flags, and staged rollouts.

**Oracle:** Security tests for bound params, helper restrictions, XML external resolution, output encoding, and cross-tenant scope still pass after upgrade.

## 22. Common misconceptions

### "Just filter quotes and special characters"

No. The syntaxes of SQL, NoSQL, shells, LDAP, XPath, HTML, and prompt tools differ. A character valid as data in one slot can be an operator in another interpreter. Separate data and structure using the proper safe API; drive validation from business rules rather than character blacklists.

### "A regex sanitizer can replace parameter binding"

No. Regex cannot fully recognize every grammar, encoding, nesting, and parser semantics. Prepared binding or typed query APIs are the proper defense for SQL values; structural choices require allowlists.

### "Using an ORM eliminates SQL injection"

No. Raw query/literal fragments, dynamic `ORDER BY`, custom stored procedures, and unsafe wrappers still exist. Review call sites and actual binding.

### "Wrapping JSON in an object turns it into safe data"

No. NoSQL drivers or expression interpreters can treat JSON objects as query grammar. Build typed domain objects and map them into server-owned structures.

### "Using an argument array protects every process call"

No. It avoids the shell parser, but does not stop option injection, path traversal, executable selection, or a child program parsing its own script. Validate every argument per contract.

### "Shell-escaping is good enough"

No, whenever the shell can be avoided. Shells/platforms differ in quoting, and strings can continue into a second interpreter. Use no-shell argument arrays + program-specific policies.

### "Escaping LDAP filters is the same as escaping DNs"

No. Those are two different grammars. Use context-specific helpers and allowlist base DNs/attributes and directory scope.

### "HTML escaping makes XPath safe"

No. XPath needs variable binding or controlled expression construction; HTML escaping is meaningless in XPath grammar.

### "Template engine autoescape is a sandbox"

No. HTML output escaping does not stop evaluating template source or custom helper capabilities. SSTI and XSS are distinct boundaries.

### "Data in the database is trusted"

No. The database can hold user/partner inputs. When passing stored text into templates/SQL/DOM, sink-appropriate controls are still mandatory.

### "SafeString or a trusted marker proves source safety"

No. A marker may merely disable escaping. Protect whatever creates the marker and verify content has been sanitized for the right context.

### "JSON.stringify is always safe when embedded in HTML"

No. JSON syntax differs from the HTML script raw-text context. Use a script-safe serializer or fetch JSON via an API.

### "Once HTML is sanitized, it can be decoded/rewritten freely afterward"

No. A post-sanitization transform can change semantics when the browser reparses it. Test at the final sink.

### "A URL parser prevents SSRF"

No. A URL parser extracts structure and does not know which network destinations are allowed. Combine allowlists, redirect/DNS/connect-time policies, and egress isolation.

### "Every URL starting with https is safe"

No. HTTPS does not forbid internal hosts or redirects; destination policy depends on use case and network identity.

### "Braces in template data mean SSTI"

No. Braces are plain text if user values are bound as data and never recompiled. What must be verified is the evaluation boundary and capabilities.

### "A typed AST from a request is trusted"

No. Users can send AST-shaped objects. The server must runtime-validate grammar, enums, depth, node count, permissions, and resource scope.

### "TypeScript types prevent badly typed JSON"

No. Type annotations perform no runtime validation. Validate actual data at the API boundary.

### "Prepared SQL means the user is authorized to see all results"

No. Authorization is a separate layer, including tenant filters/RLS, row scope, and service roles. Parameter binding does not establish authority.

### "A read-only DB role prevents all injection impact"

No. Read-only can still leak data or run expensive queries; resource budgets and row scoping remain essential.

### "A safe interpreter needs no timeout"

No. Valid syntax can still consume massive CPU/memory/output. Limits are an independent design layer.

### "A prompt delimiter stops all prompt injection"

No. LLMs can be influenced by untrusted text. Tool authorization, schemas, and capability boundaries must be enforced server-side.

### "The model produced valid JSON so the tool call is permitted"

No. JSON validity differs from authorization. Callers/tools must verify action/resource against the trusted principal.

### "A 4xx error proves zero side effects"

No. Rejected responses can follow a DB write or process call. Test execution ordering and fake sink invocations.

### "Structured JSON logs cannot cause XSS"

No. A log viewer may use `innerHTML` and parse fields as markup. Data/code separation must hold at every consumer.

### "No alerts means it is safe"

No. Sensors can lack coverage, workers can bypass them, or telemetry can be down. Preventive design and tests are decisive.

### "Dependency scanning showing zero CVEs is enough"

No. Misuse of APIs in application code can exist on the latest library version. SCA is only one layer.

### "Just patch the one payload string observed"

No. Fix the root cause: raw data-to-syntax paths, parser ambiguities, missing authorization, or output context mismatches. Add regressions for the whole bug class.

### "One safe layer protects all downstream interpreters"

No. A safe SQL query can return text that causes XSS; a safe template render can emit a CSV formula; a valid URL string can be fetched by the server against policy. Re-verify at **every** interpretation boundary.

## 23. Separate data and code architecture checklist

### 23.1. Threat model and trust boundaries

- [ ] Inventoried all untrusted input sources: HTTP, files, DB, queues, partners, tool/LLM outputs.
- [ ] Identified actual interpreters receiving data: SQL/NoSQL, processes, templates, DOM, LDAP/XPath, URLs/HTTP, XML/AI tools.
- [ ] Each input has a clear semantic type and business purpose.
- [ ] Distinguished value positions from structural positions.
- [ ] Traced dataflows from source to final sink, not just request handlers.
- [ ] Stored user data is not automatically marked trusted.
- [ ] Provenance/versioning exists for trusted sources or template registries.
- [ ] Trusted status/roles are not read from client-asserted JSON fields.
- [ ] Transforms/decodes/normalizations are placed in clearly defined layers.
- [ ] Validation and consumers see the same resource identity.
- [ ] No raw data-to-code interpolation exists outside reviewed paths.
- [ ] Authorization is checked independently of syntax validation.
- [ ] Time, memory, output bytes, and recursion budgets are appropriate.
- [ ] Downstream consumers that could re-interpret outputs are identified.
- [ ] Documented owners exist for every interpreter boundary.

### 23.2. APIs and types

- [ ] Public APIs accept domain operations rather than arbitrary query/command sources.
- [ ] Inputs have runtime schema and enum/range validation.
- [ ] Unknown fields/operators are rejected or handled per contract.
- [ ] Users cannot construct trusted sources/capabilities via type casts.
- [ ] Structural choices are mapped from allowlists/server-owned registries.
- [ ] Value objects use immutable/reference semantics where appropriate.
- [ ] Trusted tenant identity comes from the authorization layer.
- [ ] Command/report/template IDs enforce resource ownership checks.
- [ ] Generic raw SQL/`renderString`/`executeShell` helpers are not exported to all endpoints.
- [ ] Escape hatches sit inside restricted modules/roles.
- [ ] API documentation clearly states the data-vs-structure contract.
- [ ] Valid inputs continue to work; business flows are not over-rejected.
- [ ] Versioning/migration strategy exists for public contract changes.
- [ ] No context-free global `sanitized` flag is used.

### 23.3. SQL and NoSQL

- [ ] SQL values use bound parameters appropriate to the driver.
- [ ] SQL identifiers, `ORDER BY`, and table names use trusted allowlists.
- [ ] ORM/raw queries reviewed by actual overload and query shape.
- [ ] Stored procedures assembling dynamic SQL are audited.
- [ ] ASTs/DSLs have parsers/validators/schemas and depth/node limits.
- [ ] SQL query structure stays invariant when only valid literal values change.
- [ ] Tenant scope is not read from raw user fields.
- [ ] DB roles and RLS/row scoping match policy.
- [ ] Result limits, paging, and query timeout/cost budgets are enforced.
- [ ] NoSQL does not pass through raw JSON filter objects.
- [ ] NoSQL operators/projections/aggregation stages are server-constructed.
- [ ] Regex literal-vs-pattern intent is explicit with length/time budgets.
- [ ] Duplicate keys, nulls, arrays, booleans, and numeric ranges are tested.
- [ ] Raw queries/parameters are not leaked via public errors/telemetry.
- [ ] Cross-tenant reads/writes are actually tested.

### 23.4. Processes, filesystems, LDAP, and XPath

- [ ] Executables are fixed or drawn from an allowlist.
- [ ] Process APIs use argument arrays when a shell is not needed.
- [ ] `shell=true` or command strings require separate review/capability.
- [ ] User arguments cannot become options outside business policy.
- [ ] Logical file IDs are authorized and resolved inside a sandbox.
- [ ] Symlink/path canonicalization/TOCTOU risks are addressed.
- [ ] Process environment and credentials are restricted.
- [ ] Time/CPU/memory/output quotas and cleanup are complete.
- [ ] Rejected requests make zero privileged process calls.
- [ ] LDAP filter values are escaped per filter grammar.
- [ ] LDAP DN components use their own separate escaping.
- [ ] LDAP base/scope/attribute names belong to an allowlist.
- [ ] LDAP service accounts follow least privilege with size/time limits.
- [ ] XPath user data uses variable binding where supported by the API.
- [ ] XPath selectors, functions, and namespaces are controlled.
- [ ] XML parsers enable XXE/DTD/external resource hardening.
- [ ] XPath nodes/results are scoped and redacted per permissions.

### 23.5. Templates, HTML, and output sinks

- [ ] Template source is separated from context data.
- [ ] Template IDs/versions originate from a trusted registry.
- [ ] User comments/plain text are never compiled as template source.
- [ ] User-authored template editors have separate permissions/sandboxes/grammars.
- [ ] Helpers/partials/includes do not expose unneeded privileged capabilities.
- [ ] Autoescaping is enabled for appropriate HTML contexts.
- [ ] Raw/safe markers are never used for untrusted plain text.
- [ ] DOM text is rendered via `textContent`/framework interpolation.
- [ ] `innerHTML`/`dangerouslySetInnerHTML` accepts only trusted/sanitized rich HTML.
- [ ] Sanitizer tags/attrs/URL schemes match policy with verified versions.
- [ ] Raw text is not decoded/reparsed/concatenated after sanitization.
- [ ] HTML attributes are quoted/encoded and URLs validated independently.
- [ ] Inline scripts/JSON use HTML-script-context serializers or avoid inline embedding.
- [ ] CSS values/DOM sinks use structured APIs/allowlists.
- [ ] CSP/Trusted Types are not used as replacements for encoding.
- [ ] Browser DOM regression tests confirm no unexpected elements/handlers.
- [ ] Email/PDF/CSV/log consumers enforce their own data-to-code policies.
- [ ] Output artifacts/signed URLs enforce tenant ACLs and expiry.

### 23.6. JSON/XML/YAML, URLs, and HTTP

- [ ] JSON parsing is paired with runtime schema/semantic validation.
- [ ] Duplicate JSON keys have a consistent cross-layer contract.
- [ ] YAML uses safe loaders with alias/type/depth/byte limits.
- [ ] Untrusted pickle/arbitrary types are never deserialized.
- [ ] XML external entities/DTDs are disabled/restricted when unneeded.
- [ ] XML parser factory hardening is applied to the actual implementation.
- [ ] Archive extraction defends against zip-slip and decompression bombs.
- [ ] URL schemes/hosts are allowlisted per use case.
- [ ] Redirect hops and connected destinations are controlled against SSRF risk.
- [ ] HTTP clients enforce timeouts, size limits, and proxy/egress policies.
- [ ] Authorization/Cookie headers are not forwarded out of scope.
- [ ] Remote JSON/HTML responses remain untrusted at subsequent sinks.
- [ ] Gateway/framework/backend canonicalization is consistent.
- [ ] Header values and log fields reject raw user control chars.
- [ ] CSV cells apply spreadsheet formula policy on export.

### 23.7. Prompt/tool boundaries

- [ ] Trusted instructions are managed in the proper channel.
- [ ] Retrieved documents cannot be elevated into privileged instructions.
- [ ] Prompt delimiters are not treated as a sandbox or prepared SQL.
- [ ] Model output is treated as untrusted data at tool sinks.
- [ ] Tool arguments are runtime-validated.
- [ ] Tool handlers check authenticated principal/tenant/resource.
- [ ] Tool registries use an explicit capability allowlist.
- [ ] Network/file/process tool destinations have dedicated policies.
- [ ] High-impact mutations require approval/idempotency when appropriate.
- [ ] Tool/LLM traces contain no secrets beyond retention/RBAC policy.
- [ ] Untrusted outputs cannot generate privileged code/SQL/HTML sources.

### 23.8. Verification, rollout, and maintenance

- [ ] Positive/negative cases exist for each boundary.
- [ ] Query source and params tested via DB drivers/spies.
- [ ] Process executables, args, and shell flags tested.
- [ ] Template compiler tested not to receive raw untrusted source.
- [ ] Browser DOM final structure tested, not only HTML strings.
- [ ] Fake HTTP network/redirect resolvers tested with URL policy.
- [ ] XML external resolvers tested for zero unauthorized calls.
- [ ] Tool-call authorization tested independently of model proposals.
- [ ] Tenant A/B read/write and output artifacts tested.
- [ ] Invalid requests tested to produce zero side effects.
- [ ] Public errors/logs tested not to leak stacks, tokens, or raw code/data.
- [ ] Resource/fuzz/property-based tests run with budgets.
- [ ] Dependency/config/plugin upgrades trigger security regressions.
- [ ] Registry/escape-hatch changes require code-owner approval.
- [ ] Rollout/rollback plans exist for legacy migrations.
- [ ] Telemetry on denied/unexpected interpreter calls does not log raw secrets.
- [ ] Telemetry outages do not cause authorization/policy to fail open.
- [ ] Security findings are classified accurately by root cause and impact.
- [ ] Minimal test fixtures prove each fixed vulnerability class.
- [ ] Step 4 covers only authoring and readback; academic subject-matter QA occurs in Step 6.

## 24. Self-assessment questions

**Question 1. What is the Separate data and code principle?**

**Answer:** Separating application-controlled syntax/commands/queries from untrusted values. Data is passed via parameter binding, typed value APIs, context binding, or interpreter-appropriate output encoding; structural choices must be allowlisted/authorized.

**Question 2. Why is injection not merely a "dangerous characters" issue?**

**Answer:** Because the same character can be valid text in a data slot yet become an operator when inserted into a grammar. The root bug is data being interpreted as syntax, not an inherently dangerous character set.

**Question 3. How does a data position differ from a structural position?**

**Answer:** A data position carries a value as a literal; a structural position selects table/column names, operators, commands, template sources, helpers, or URL destinations. Values need binding/encoding; structure needs allowlists, typed builders, and permissions.

**Question 4. Is a string with validated length/type safe to concatenate into SQL?**

**Answer:** No. Type/length checks do not provide parameter binding. Even a short, valid string can alter SQL grammar if concatenated into query source.

**Question 5. What do prepared statements protect, and what do they not protect?**

**Answer:** When used properly, they separate bound values from SQL source. They do not bind SQL identifiers/operators, prevent missing authorization, cap query costs, or protect HTML output.

**Question 6. Why does ORDER BY require an allowlist?**

**Answer:** Column names and sort directions are typically part of SQL structure and cannot be passed as normal data values. The server maps an enum to trusted column expressions rather than concatenating raw user strings.

**Question 7. Does an ORM guarantee elimination of SQL injection?**

**Answer:** No. ORMs still offer raw query/literal SQL APIs, custom fragments, and stored procedures. Inspect query shapes, parameter binding, and runtime versions at each call site.

**Question 8. Why should raw JSON objects not be passed directly to a NoSQL driver?**

**Answer:** Because certain keys/objects can be interpreted by the database as query operators. The server should validate a typed DTO and construct the allowed query structure itself, rather than letting clients dictate grammar.

**Question 9. When can a server-built NoSQL query object still violate security?**

**Answer:** When it lacks tenant scope, role checks, query cost controls, projection restrictions, or uses data bypassing type constraints. Code/data separation does not replace authorization and resource budgets.

**Question 10. What is the benefit of using an argument array when invoking an OS process?**

**Answer:** It keeps each argument as a separate value, typically avoiding shell interpretation of a command string when the shell is disabled. However, the target program can still interpret options/paths/scripts; program-specific validation is still required.

**Question 11. How does argument injection differ from shell injection?**

**Answer:** Shell injection turns data into shell syntax. Argument injection occurs when an argument is interpreted by the executable as an off-policy option/directive, even without a shell. Restrict flags, paths, and executables.

**Question 12. Why is LDAP filter escaping different from DN escaping?**

**Answer:** LDAP search filters and Distinguished Names use two separate grammars. Use the context-appropriate encoder, and also constrain base DN, attributes, bind privileges, and search scope.

**Question 13. Why should variable binding be used with XPath?**

**Answer:** Because the XPath expression source can remain fixed while the user value is passed as a data variable. Concatenating text into the expression can turn values into XPath syntax.

**Question 14. Does XPath variable binding automatically protect against XXE?**

**Answer:** No. XXE involves the XML parser, DTDs, and external resource configuration. Harden the parser separately and maintain authorization over returned nodes.

**Question 15. How do SSTI and XSS differ?**

**Answer:** SSTI occurs when untrusted text is evaluated as server-side template source or granted off-policy helpers/capabilities. XSS occurs when output is interpreted by a browser as unintended HTML/JS. The two classes can relate, yet their defenses differ.

**Question 16. Why is template engine autoescape insufficient against SSTI?**

**Answer:** Autoescape primarily encodes output for certain HTML contexts and does not stop compiling untrusted source. Template provenance, restricted grammar/sandbox, helper allowlists, and tenant permissions are needed.

**Question 17. How should a product with a legitimate template editor handle it?**

**Answer:** Separate it into a dedicated privileged path with a registry/publish workflow, sandbox, helper/include policies, minimal context, process isolation where needed, output/resource budgets, and auditing.

**Question 18. Why is `textContent` usually better than `innerHTML` for user comments?**

**Answer:** `textContent` displays input as a text node; `innerHTML` feeds the string into the HTML parser. When business needs only plain text, there is no reason to invoke the markup interpreter.

**Question 19. If HTML has been sanitized, can it be used anywhere?**

**Answer:** No. An HTML sanitizer serves an HTML markup policy and does not make source safe for JS/CSS/SQL/URLs. Moreover, decoding/transforming after sanitization can change DOM semantics.

**Question 20. Does a URL parser prevent SSRF on its own?**

**Answer:** No. A URL parser supplies scheme/host/path structure; the app must still check allowed destinations, redirects, DNS/connected IPs, and network egress per use case.

**Question 21. Why is JSON serialization alone not sufficient for inline scripts?**

**Answer:** The HTML parser processes script raw-text boundaries before the JS parser runs. Use HTML-script-safe serialization or separate JSON APIs and DOM methods.

**Question 22. Since JSON and YAML are data-only formats, can validation be skipped?**

**Answer:** No. JSON objects can become NoSQL queries; YAML has type/tag/alias behaviors; both need runtime schemas, size/depth limits, typed domain mapping, and authz.

**Question 23. Why can't prompt injection be solved solely with a "prepared prompt"?**

**Answer:** LLMs lack hard grammar/binding guarantees like SQL. Role separation and delimiters help, yet do not guarantee the model will resist untrusted text; tool capabilities must be governed independently.

**Question 24. Does a model producing schema-valid tool-call JSON mean it is allowed to execute?**

**Answer:** No. Schemas only verify shape/types. The server must still authorize principal/tenant/resource, validate URL/path/scope, and enforce idempotency/approval and budgets.

**Question 25. Why can a value retrieved from the database still be an injection source?**

**Answer:** The data may have been supplied by users, partners, or import pipelines. When a worker reads and passes it into another template/SQL/DOM, that is a second-order path requiring protection at the sink.

**Question 26. Is "invalid states unrepresentable" enough to protect a public API?**

**Answer:** Types and domain objects help developers avoid mistakes, but incoming JSON requires runtime validation; trusted references/permissions cannot be stamped by clients via type casting.

**Question 27. Why are authorization and least privilege still required when data/code are separated?**

**Answer:** Binding stops values from altering grammar, yet a valid query can still read another tenant's data or execute with excess privileges. Least privilege bounds blast radius; authz decides what the caller may do.

**Question 28. Why does a 4xx response not prove a request was safely blocked?**

**Answer:** The application might have written to the DB, sent email, or spawned a process before returning the error. Tests must observe side effects, call order, and state changes.

**Question 29. In what order should a legacy system migrate to a safe architecture?**

**Answer:** Inventory sinks/dataflows, identify high-risk paths, design typed domain DTOs/ASTs, validators, and authz, build safe adapters, migrate call sites, block escape hatches, add regression/fuzz tests, and perform a staged rollout.

**Question 30. What are the core invariants of Separate data and code?**

**Answer:** Trusted structure cannot be altered by untrusted values; structural choices are allowlisted, data is bound/encoded for the right sink, actors are authorized independently, capabilities/resources are bounded, invalid requests cause no unauthorized side effects, and downstream interpreters do not re-interpret data outside policy.

## Conclusion

**Separate data and code is an end-to-end architectural design principle, not a single escaping trick.** Instead of asking "has this string been filtered?", ask "who are we allowing to control *syntax* and who may only supply *values*?" For SQL and many query APIs, the answer is **trusted query structure + bound parameters**; for NoSQL, **typed DTOs + server-owned operator mappings**; for OS processes, **fixed executables + argument arrays + option/path policies**; for LDAP/XPath, **controlled grammar + context-appropriate value escaping/binding**; for templates, **trusted sources / approved restricted editors + context data**; and for browsers, **text rendering or output encoding/sanitization matching the final sink**.

In AI workflows, untrusted documents and model outputs must also remain data; **tool execution needs independent server-side schemas and authorization**, because prompt delimiters lack the hard guarantees of SQL parameters. Separating data and code also **does not replace tenant isolation, least privilege, resource budgets, parser hardening, privacy, or monitoring**: each layer defends against a different risk.

Good architecture makes the right path easy through domain commands, typed builders, registries, policy gates, and safe adapters, while narrowing escape hatches like raw SQL, shells, render-from-string, or dynamic tool execution. When testing, measure **structural invariants and side effects** rather than only HTTP status codes or string patterns. An input is truly handled safely only when **it cannot be elevated into off-policy execution syntax, cannot access out-of-scope data, and does not change meaning as it crosses the next interpreter**.
