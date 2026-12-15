# Trusting Framework Defaults: The Anti-Pattern When Safe Defaults Are Mistaken for Complete Injection Guarantees

> **Chapter:** Anti-patterns  
> **Lesson:** Trusting Framework Defaults  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — identifying injection when untrusted data is interpreted as queries, commands, or execution syntax. Scope covers SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, prompt injection, parameterization, output encoding, testing, and context-aware defenses.

## Learning Objectives

After this lesson, readers will be able to:

1. Explain why "the framework protects us by default" is **insufficient** to conclude an application is free of injection.
2. Distinguish **safe-by-default APIs**, **default configurations**, **framework security contracts**, **escape hatches**, and **application-level controls**.
3. Verify whether untrusted values tracing from source to sink are genuinely parameterized, encoded, validated, or authorized for the exact context.
4. Spot where frameworks/ORMs/template engines are safe under idiomatic usage yet turn dangerous via raw SQL, query DSLs, unescaped HTML, or dynamic templates.
5. Separate request parsing, schema validation, authentication, authorization, and safe output encoding.
6. Assess how library versions, middleware ordering, deployment flags, adapters, and custom wrappers alter behavior.
7. Build positive/negative tests proving guards hold along production paths—including background workers and error/fallback routes.
8. Remediate the anti-pattern with safe APIs, explicit configurations, allowlists, resource-level authorization, and fail-closed behavior.
9. Author review checklists that never confuse **a feature existing** with **the feature being enabled and covering all paths**.
10. Curb false confidence during framework migrations, upgrades, or AI/tool executor integrations.

## 1. What Is the "Trusting Framework Defaults" Anti-Pattern?

It means **treating framework defaults or built-in traits as a blanket safety guarantee** without verifying how the framework handles data at the exact sink where an interpreter consumes it.

Common misleading claims:

- "We use an ORM, so SQL injection is impossible."
- "We use React, so XSS cannot happen."
- "Data passed a JSON parser, so NoSQL queries are safe."
- "FastAPI validated types, so we don't need object/authorization checks."
- "Express has middleware registered, so all routes are protected."
- "We're on a recent XML parser version, so external entities must be off."
- "Tool calls produced by the assistant count as valid user instructions."

Every claim ignores **scope**, **effective runtime config**, or **actual paths to sinks**.

Better mental model: *frameworks provide safe primitives; engineers must invoke the right primitive, check the exact data/arguments/context, and verify the guard holds in deployed configuration.*

## 2. "Default" Carries at Least Four Distinct Meanings

| Meaning of "Default" | What It Actually Means | Verification Question |
|---|---|---|
| **Library default** | Option value when unconfigured | Does it shift across versions/providers? |
| **Framework convention** | Recommended usage pattern | Does code follow convention or take escape hatches? |
| **Starter template default** | Settings generated in project scaffolds | Did repo/CI/deployment preserve them? |
| **Runtime effective default** | Behavior actually active post-overrides | Do middleware/flags/proxies/containers change behavior? |

Docs stating "autoescape enabled by default" may apply solely to specific file extensions or template loaders. Source settings can also be overridden by environment config at deploy time.

**Never guess from a framework's name**; verify exact *version + adapter + configuration + call site + deployment*.

## 3. A Safe Feature Is Not an App-Wide Invariant

An **invariant** must hold across every relevant execution path, for example:

> "No request-controlled scalar value enters SQL source; all values travel through parameter binding, and all dynamic identifiers map from server-owned constants."

If an ORM supports binding yet one repository calls `rawQuery(userText)`, the invariant breaks.

Similarly, HTML autoescaping inside server templates never stops client-side scripts from handing untrusted data to `innerHTML`.

Security requires evidence over **concrete execution paths**, not bullet points from framework marketing pages.

## 4. Boundary Diagram Requiring Review

```mermaid
flowchart TD
  A[HTTP, file, DB, queue, retrieved text] --> B[Gateway and middleware]
  B --> C[Parser, DTO, validators]
  C --> D[Authentication and resource authorization]
  D --> E[Service, helpers, ORM or templates]
  E --> F{Interpreter sink}
  F --> G[SQL or NoSQL execution]
  F --> H[Shell, LDAP, XPath, template engine]
  F --> I[HTML, DOM, URL or tool action]
  G --> J[Data and side effects]
  H --> J
  I --> J
  K[Framework defaults and configuration] -. covers only known paths .-> B
  K -. scoped behavior .-> E
```

Along every arrow, ask **who controls the value** and **whether it turns into data, control syntax, or action authority**.

Guards at the HTTP gateway do not protect data read later from databases or queues inside workers.

## 5. Five Layers Frequently Conflated

1. **Parsing:** converting bytes into strings, JSON, XML, or objects.
2. **Validation:** checking schemas, types, ranges, allowlists, and resource shapes.
3. **Authentication:** establishing who the caller is.
4. **Authorization:** determining which actions the caller may perform on which resources.
5. **Context-specific interpretation safety:** keeping data out of SQL/shell/HTML/template grammars.

An integer `user_id` grants zero right to read arbitrary user IDs; proper SQL placeholders never inject tenant scoping automatically; length-checked HTML strings still cannot go raw into `innerHTML`.

**Separate every layer and test each independently.**

## 6. Warning Signs of This Anti-Pattern

Review statements requiring immediate verification:

- "The framework handles that automatically."
- "We didn't see an exploit, so it's probably fine."
- "Controllers already validated it; workers don't need checks."
- "The method is named `sanitize`, so any data is safe."
- "We registered middleware, though I'm unsure of its order."
- "We only use the ORM—except a couple legacy raw queries."
- "Data read from our database is trusted."
- "All templates autoescape, even custom renders."
- "No shell runs because `shell=False`, so user `argv` is harmless."
- "The LLM has a system prompt, so tools need no separate policy."

None proves a bug by itself; each flags **an unverified assumption to formulate as a hypothesis and test**.

## 7. Which Mechanism Protects Which Sink?

| Sink | Right Core Mechanism | What Framework Defaults Cannot Replace |
|---|---|---|
| SQL scalar values | Prepared/bound query parameters | Dynamic identifiers, per-object AuthZ |
| Dynamic SQL structure | Server-owned allowlist mappings | String-concatenated queries |
| NoSQL query objects | Typed DTOs + server-built operator trees | Rejecting rogue operators, tenant scope |
| Shell source | Fixed executables, no untrusted shell text | CLI argument/option semantics |
| LDAP filter / XPath | Grammar-specific builders / variable binding | Directory/resource scoping |
| Template source | Trusted templates + bound render data | User-authored template sandboxing |
| HTML text / DOM | Autoescape / safe text sinks | Raw HTML/JS/CSS/URL contexts |
| HTTP headers / CSV | Structured serializers + field policies | Formula/header interpretation |
| URL fetch / SSRF | Parsed destination allowlists + redirect checks | Egress credentials and network ACLs |
| Prompt / tool executors | Verified principal/action/resource policies | Blind reliance on model prompt obedience |

**No single sanitizer fits every grammar.** A universal `sanitizeAll` helper usually signals serious architectural risk.

## 8. Version Matters: Verify Exact-Version Behavior

Effective behavior can change across:

- Framework or library major upgrades.
- Template engine swaps.
- ORM dialect or driver changes.
- XML parser provider swaps.
- New validation middleware or parser plugins.
- Progressive feature flags.
- Build-time vs runtime environment variables.
- Dev/test vs production config differences.
- Legacy backward-compatibility modes.
- Proxy, ingress, and service-mesh rewrite rules.

Process:

1. Record exact runtime packages and versions from lockfiles/build manifests.
2. Consult docs for **that exact version**, not just latest releases.
3. Inspect effective runtime configs after all overrides.
4. Trace code paths invoking the API.
5. Write positive and negative regression tests.
6. Verify pre- and post-upgrade behavior in authorized environments.
7. Compare across deployed replicas and regions.

Never treat a default as immutable across versions without testing.

## 9. "Safe by Construction" vs "Safe Because Enabled"

Two design paradigms:

**Safe by construction:** APIs restrict untrusted inputs strictly to value slots; altering query structure requires explicitly picking approved constructs.

**Safe because enabled:** safety hinges on a switch, middleware, policy, or option remaining enabled properly everywhere.

For instance:

```python
# Constant query text; variables sit strictly in SQL scalar positions.
cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
```

relies far less on fragile manual work than:

```python
# Avoid: relies on homemade escaping keeping every parser happy.
cursor.execute("SELECT id FROM users WHERE email='" + escape(email) + "'")
```

Even parameterization has boundaries: SQL identifiers and access-control policies still require dedicated design.

## 10. ORM CRUD: Common Safe Paths Are Not Universal Guarantees

ORM/builder usage:

```python
# Idiomatic ORM filter targeting scalar values.
users = User.objects.filter(email=user_email)
```

ORMs normally parameterize scalar values, **yet** this holds only when calling the right API/driver cleanly without custom raw expressions.

Verify during triage:

- Are there raw SQL/HQL/JPQL paths elsewhere in the same feature?
- Do filters build from typed DTOs or raw client objects?
- Can callers select dynamic columns, sorts, or projections?
- Are results scoped by tenant and actor?
- Do lazy relation loads or stored procedures create hidden paths?
- Do error fallbacks drop down to raw SQL?

Never stretch one clean ORM snippet into "the whole app is immune to SQLi."

## 11. ORM Raw SQL: Escape Hatches Reopen Dangerous Boundaries

Unsafe:

```python
def search(cursor, raw_name):
    sql = "SELECT id FROM users WHERE name='" + raw_name + "'"
    cursor.execute(sql)
```

Fix direction:

```python
def search(cursor, raw_name):
    cursor.execute(
        "SELECT id FROM users WHERE name=%s",
        (raw_name,),
    )
```

The difference is not Python or cursor syntax, but **binding data** rather than weaving it into query text.

For ORM raw query helpers, verify exact semantics of placeholders, prepared statements, list expansion, and adapters—never assume one driver's placeholder syntax works identically across backends.

## 12. Parameter Binding Does Not Replace Allowlists for SQL Identifiers

Unsafe:

```javascript
const sql =
  "SELECT id FROM orders ORDER BY " + req.query.sort;
```

Appropriate design:

```javascript
const SORT = Object.freeze({
  newest: "created_at DESC",
  oldest: "created_at ASC"
});

function checkedSort(raw) {
  if (typeof raw !== "string" ||
      !Object.prototype.hasOwnProperty.call(SORT, raw)) {
    throw new Error("invalid sort");
  }
  return SORT[raw];
}
```

Use only the constant fragment from `checkedSort`, never raw fields. Scalar values inside `WHERE` continue flowing through parameter binding.

**Frameworks bind values; user-selected columns and sort directions need server-owned mappings.**

## 13. Query Builders Can Construct Dangerous Structure from Objects

Query builders offer safe value APIs while often accepting:

- Raw fragment strings.
- Arbitrary field/column names.
- Dynamic tables/joins.
- User-selected comparison operators.
- Projection/aggregation stages.
- Raw JSON criteria objects.
- Custom function calls.

Audit the source of every argument: `fieldName` is fundamentally different from `fieldValue`.

`where({...})` can be safe when server code builds it from typed scalars—and dangerous when client JSON supplies unallowlisted operator trees.

**A method named `builder` never proves callers lost control over grammar.**

## 14. Stored Procedures Can Execute Dynamic SQL Internally

An app may invoke a procedure safely using bound arguments:

```python
cursor.execute("CALL search_users(%s)", (user_name,))
```

yet the procedure body itself concatenates strings into dynamic SQL inside the database.

Verify:

- Procedure source code and dynamic SQL sinks.
- DB owner/invoker/definer execution semantics.
- Runtime privileges and admin/DDL grants.
- `search_path`/schema resolution.
- Input lengths and types.
- Per-tenant filters and returned columns.
- Database-side audits, tests, and deploy compatibility.

Calling a DB routine via bound parameters never secures **dynamic logic hidden inside the routine**.

## 15. Safe ORMs Do Not Replace Tenant Authorization

```python
def get_order(cursor, principal, order_id):
    cursor.execute(
        "SELECT id, tenant_id, amount "
        "FROM orders WHERE id=%s AND tenant_id=%s",
        (order_id, principal.tenant_id),
    )
    return cursor.fetchone()
```

This handles only part of the path: `principal.tenant_id` must derive from verified identity, `orders.read` must be authorized, and field/ownership rules may tighten further beyond tenant equality.

Running `WHERE id=%s` alone remains parameterized yet leaks cross-tenant records without resource authorization.

**"The ORM handles it" often hides BOLA/IDOR**—an access-control flaw distinct from injection that yields comparable data leaks.

## 16. NoSQL: JSON Parsing Never Bounds Operator Trees

Unsafe:

```javascript
// request body controls the whole query object
const filter = req.body.filter;
return collection.find(filter).toArray();
```

Fix direction:

```javascript
const dto = validateSearchInput(req.body);
const filter = {
  tenantId: req.auth.tenantId,
  status: dto.status
};
return collection.find(filter).limit(100).toArray();
```

`validateSearchInput` must reject unknown fields, nested objects in scalar slots, and unsupported operators—and handlers must actually consume `dto` instead of passing `req.body.filter`.

Mongo-style operator injection is **object-structure injection**, needing zero SQL quotes.

## 17. NoSQL ODM / Mongoose: Casting Is Not Authorization

ODMs support schema casting, field validation, strict modes, or filter-sanitization flags depending on version and config. Still:

- Persistence entity schemas rarely match public API filter schemas.
- Operator objects can parse before or after casting inside query layers.
- Unknown-field rules often differ between writes and queries.
- Raw aggregation pipelines carry broad expressiveness.
- Sort, projection, and `populate` choices need bounds too.
- Server-owned tenant/role fields must stay isolated from request bodies.
- Plugins and model overrides alter runtime defaults.

Rule: construct query DSLs server-side from **approved DTOs**. Verify effective strict/casting/operator rules in your exact package version via tests—never treat any option flag as a global "NoSQL injection off" switch.

## 18. Express Request Parsers Do Not Create Trusted Data

`req.body`, `req.query`, and `req.params` convert wire formats into values/objects without establishing **business authority**.

Clean flow:

```javascript
app.post("/orders/search", authenticate, async (req, res) => {
  const dto = validateAndNormalizeSearch(req.body);
  const tenantId = req.auth.tenantId;
  const rows = await repository.findOrders({
    tenantId, status: dto.status, limit: dto.limit
  });
  res.json(rows);
});
```

Verify as well:

- Input parser and content-type enforcement.
- Validation genuinely runs **before** querying.
- Identity comes from trusted authentication.
- Schema bounds and unknown fields reject strictly.
- Response fields and downstream output encoding match contexts.
- Errors and fallbacks omit raw bodies.
- Background consumers revalidate independently.

**Parsing middleware never promotes client objects into trusted DSLs or authorized queries.**

## 19. FastAPI / Pydantic: Type Hints Are Not Complete Security Policies

Typed request models help, yet keep distinct:

- Parsing/type coercion.
- Field constraints.
- Unknown-field rejection.
- Resource-level authorization.
- SQL/NoSQL parameterization.
- Response serialization.
- External tool permissions.

Illustrative sketch:

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class SearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["open", "closed"]
    limit: int = Field(ge=1, le=100)
```

This reflects **Pydantic v2 conventions**; verify your exact version. Clean input models fail if endpoints pass raw `request.json()` downstream or trust a client-supplied `principal` instead of verified tokens.

## 20. Django / DRF: QuerySets Aid Scalar Safety Without Doing Everything

QuerySet filters generally parameterize scalar values, yet audit:

- `raw()` and raw cursor calls.
- `extra()` or vendor-specific raw expressions in legacy code.
- Caller-controlled field names and `order_by` values.
- Serializer input and output contracts.
- ViewSet permissions and object-level checks.
- Third-party filter/search plugins.
- Template autoescape bypasses and `mark_safe`.
- URL, file, and redirect helpers inside views.

Testing **query parameterization** and testing **User A cannot read Object B** verify two separate properties. Frameworks cannot guess business policies unstated by code.

## 21. Spring Data / JPA: Repository Methods Do Not Guard Every `@Query`

Framework-derived repository queries may bind cleanly, yet check extension points:

- Dynamically concatenated JPQL/HQL strings.
- Native SQL queries.
- `EntityManager.createNativeQuery`.
- Criteria APIs with dynamic field/operator picks.
- Context-evaluated SpEL expressions and parameters.
- Unallowlisted `Pageable`/`Sort` request parameters.
- Stored routines executing dynamic SQL.
- DB grants and tenant scoping.

Safer pattern:

```java
// Fixed JPQL query text; name is a bound value.
@Query("select u from User u where u.email = :email")
List<User> findByEmail(@Param("email") String email);
```

Using `@Query` alone proves nothing if call sites interpolate strings or inject raw fragments—and per-resource authorization plus result caps remain separate requirements.

## 22. EF Core / .NET: Distinguish Raw from Interpolated SQL APIs

ORMs frequently expose interpolated APIs that bind parameters alongside raw SQL APIs accepting trusted literals/dynamic fragments.

Conceptual example:

```csharp
// Trusted query structure with a bound scalar in an API
// whose interpolated-string contract must be verified.
var rows = db.Users.FromSqlInterpolated(
    $"SELECT * FROM Users WHERE Email = {email}"
).ToList();
```

Check **for your exact EF Core provider and version**:

- Call the overload accepting `FormattableString` directly rather than building a plain string first.
- Never equate `FromSqlRaw` with user interpolation.
- Column/table identifiers still do not bind as scalars.
- Verify DB roles and tenant predicates.
- Audit dynamic LINQ/expression builders for unauthorized field selection.
- Hunt down raw ADO.NET commands elsewhere.

Converting an `interpolated string -> normal string` before the call erases parameterization guarantees; inspect **actual runtime argument types** during review.

## 23. Ruby on Rails: Strong Parameters Do Not Stop All Injection

Strong parameters restrict mass-assigned fields yet do **not**:

- Protect raw SQL like `where("name = '" + raw + "'")`.
- Constrain dynamic `order`/column fragments.
- Authorize access to individual records.
- Protect `html_safe` or raw HTML rendering.
- Stop command execution from filenames.
- Guard APIs of third-party non-Rails libraries.
- Restrict data exports or network destinations.

Example:

```ruby
# Bound value in a query-building API.
User.where(email: params[:email])

# Needs scrutiny: raw SQL constructed from request data.
User.where("email = '" + params[:email].to_s + "'")
```

Never conclude a "convention over configuration" app is safe when developers invoke escape hatches.

## 24. GraphQL Schemas/Types Do Not Bound Field or Resolver Authority

GraphQL schemas enforce data shapes, yet:

- An `ID!` field can still reference another tenant's object.
- Arguments can trigger heavy searches or aggregations.
- Filter strings can flow into raw SQL/NoSQL DSLs.
- Resolvers can invoke shells, URLs, or tools.
- Nested aliases and batching can blow resource budgets.
- Field/object authorization can be missing.
- Error `extensions` can leak internals.

Right flow:

```text
GraphQL parsed typed request
   → validate permitted arguments and complexity
   → verified principal/action/resource guard
   → safe query builder or API
   → bounded output schema and field authorization
```

**Parsing GraphQL into an AST does not authorize every operator or resource lookup.**

## 25. REST/JSON: Parsers Do Not Whitelist Keys

Suppose an endpoint expects:

```json
{"status":"open","limit":20}
```

and documents only those two fields, yet the framework parser accepts arbitrary nested objects:

```json
{"status":{"unexpected":"operator"},"limit":20}
```

Handing the parsed object straight to repositories turns data into query control. Require:

- Strict per-route/action schemas.
- Object, array, string, and numeric caps.
- Explicit unknown-field policies.
- Rejecting invalid inputs before side effects.
- Separate contracts for public requests vs internal DTOs.
- Zero raw-body passthrough to SDKs, DBs, or tools.
- Identity and tenant resolved strictly from verified auth context.

"Valid JSON" addresses **JSON syntax only**, never authorization to supply query DSL structures.

## 26. Duplicate Keys: Parsers and Validators Can Disagree

Example:

```json
{"role":"viewer","role":"admin"}
```

Parsers pick first values, last values, or error depending on libraries. When gateways and backends resolve duplicate keys differently, authorization or caching checks a value different from the sink.

The same ambiguity applies to:

- Duplicate query parameters.
- Duplicate HTTP headers.
- Mixed-case header names.
- Nested JSON key normalization.
- HTTP request framing.
- Path percent-decoding.

Never assume "the framework parsed an object, so every tier sees identical values." Set clear policies for ambiguous inputs—rejecting ambiguity on security-critical fields per contract.

## 27. Reverse Proxies and Middleware: Effective Behavior Differs from Source Config

Clean app-level settings get bypassed when:

- Proxies rewrite URLs/paths before routers match routes.
- Edges decompress or normalize inputs.
- Ingress terminates TLS and forwards HTTP internally.
- Trusted-proxy configs honor spoofed client headers.
- CDN cache keys diverge from backend authorization keys.
- API gateways apply authentication only to subsets of routes.
- Internal services hit backends bypassing edge gateways.
- Middleware skips WebSockets, GraphQL, or batch routes.
- Callers forge trusted tenant/actor headers.
- Route precedence dispatches to unintended handlers.

Inspect the **deployed ingress graph**, not a single router file. WAFs lower exposure without replacing safe sinks and internal authorization.

## 28. Canonicalization: Framework Decoding Does Not Guarantee Agreement Downstream

Example chain:

```text
Client percent-encoded path
  → CDN URL normalization
  → proxy rewrite
  → framework router
  → filesystem/resource mapper
```

Questions to ask:

- Does double percent-decoding occur?
- Does Unicode normalization happen before or after allowlists?
- Does URL query decoding differ from path decoding?
- Are encoded slashes, backslashes, or dot segments present?
- Does case folding affect hosts, paths, or tenant IDs?
- Do layers confuse normalized vs raw identifiers?
- Does access control evaluate the exact canonical resource identifier used at execution?

**Canonicalize deliberately once per boundary**, checking raw size pre-expansion; never assume framework decoding guarantees identical views downstream.

## 29. Template Autoescaping Covers Specific Contexts, Not All Outputs

Template engines enabling HTML autoescaping do not automatically protect:

- Inline JavaScript source.
- CSS expressions.
- URL scheme/host policies.
- Unquoted or malformed HTML attributes.
- User-supplied template source files.
- Output explicitly marked safe/trusted.
- Non-HTML template modes.
- Client-side DOM mutations post-render.

For example:

```jinja2
<p>{{ display_name }}</p>
```

under active autoescaping normally renders `display_name` safely as text. Placing `display_name` into dynamic URLs, scripts, CSS, or passing `|safe` demands independent checks.

**Verify autoescaping at the actual template context and render path**, not solely once in global app startup.

## 30. Raw HTML Escape Hatches: "Safe Framework" Bypassed by Code

Audit escape hatches by framework/engine:

- Jinja2 `|safe` or `Markup`
- Django `mark_safe`/`safe`
- Handlebars triple mustache `{{{...}}}`
- React `dangerouslySetInnerHTML`
- Vue `v-html`
- Angular DOM-bypass / security-trust APIs
- Server-template `raw` blocks
- Custom string-building HTML helpers
- Markdown-to-HTML pipelines lacking proper sanitizers.

Not every occurrence is wrong—server-generated trusted HTML can be valid. Yet whenever provenance includes users, partners, or DB storage, audit **HTML sanitizers, trusted sources, and contexts**.

Grep for escape hatches as a starting point, then trace dataflows to weed out false positives.

## 31. React: JSX Text Escaping Leaves Other DOM Paths Exposed

Safe plain text:

```jsx
function Name({name}) {
  return <span>{name}</span>;
}
```

React escapes strings inside JSX text expressions automatically. Conversely:

```jsx
function RichHtml({html}) {
  return <div dangerouslySetInnerHTML={{__html: html}} />;
}
```

requires confirming `html` is trusted or policy-sanitized before reaching HTML parsing.

Additionally:

- `href`/`src`/navigation URLs need scheme/destination checks.
- Custom components can open imperative DOM HTML sinks.
- Third-party widgets may bypass React rendering.
- SSR markup and client hydration traverse distinct flows.
- DB/API strings remain stored untrusted content.

**"React escapes by default" holds only for narrow JSX text slots**, never making HTML injection impossible.

## 32. Vue / Angular: Template Bindings and Bypass Paths Vary

Frontend frameworks default to text escaping per engine/version, yet flaws open when:

- Rendering user content as raw HTML.
- Calling low-level DOM APIs directly.
- Misusing trust-bypass helpers across contexts.
- Compiling dynamic templates/components from user source.
- Leaving URLs/iframes/resource URLs unvalidated.
- Feeding raw HTML into third-party plugins.
- Disabling or misconfiguring sanitizer services.
- Re-rendering stored API/Markdown text into HTML.

Never build one homemade `escapeHtml` for all contexts. Use actively maintained, tested sanitizers when rich HTML is required, and framework text bindings for plain text.

## 33. DOM APIs Are a Separate Boundary from Server Frameworks

An API returns safe JSON:

```json
{"displayName":"<b>Visitor</b>"}
```

yet the client executes:

```javascript
title.innerHTML = data.displayName; // Parses HTML.
```

When only plain text is intended:

```javascript
title.textContent = data.displayName; // Plain text.
```

JSON serialization protects JSON syntax—**it offers zero protection after turning that string into HTML**.

DOM XSS triage traces sources (URLs, JSON, stored data, `postMessage`) to sinks (`innerHTML`, HTML parsers, eval-like APIs). CSP lowers blast radius without replacing safe handling.

## 34. URL / HTML Attribute Contexts Need Destination Policies, Not Just Escaping

Example:

```html
<a href="...">Open link</a>
```

When `href` is user-supplied, attribute escaping preserves HTML tag structure without checking whether the URL's scheme or origin is permitted.

Safe link builders:

1. Parse URLs strictly.
2. Validate schemes and destinations per use case.
3. Handle relative URLs and redirects explicitly.
4. Bind URLs via framework attribute APIs.
5. Keep dynamic strings out of JavaScript source.
6. Set link-navigation and `rel`/`opener` policies appropriately.
7. Test normalization and parser edge cases.

**HTML escaping and URL destination authorization are separate controls.**

## 35. Server-Side Template Compilation: Default Escaping Never Stops SSTI

Never promote user text into template source:

```python
# Anti-pattern when display_name is user-controlled.
template = env.from_string("Welcome " + display_name)
html = template.render()
```

Safer pattern:

```python
template = env.from_string("Welcome {{ name }}")
html = template.render(name=display_name)
```

This illustrates **data/source separation**; also check Jinja2 environment loaders and active HTML autoescaping.

If users genuinely author templates, enforce a **restricted language, sandboxed renderer, bounded iterations/output, and low-privilege credentials/egress**. Autoescaping handles output context only—never turning untrusted template source into inert text.

## 36. SSTI and XSS Differ Despite Sharing Templates

**SSTI:** user content enters server-side template source and evaluates—enabling variable reads, function calls, or server side effects depending on engine/capabilities.

**XSS:** user content gets interpreted client-side by browsers as unintended HTML/JavaScript.

A template can be:

- Immune to SSTI (server-owned source) yet vulnerable to XSS (raw output).
- Vulnerable to SSTI even when HTML output autoescapes.
- Vulnerable to DoS via unbounded loops.
- Leaking secrets preloaded in context objects.

Therefore "autoescape is on" never proves immunity to **all template-related injection**. Test SSTI source control and HTML output separately.

## 37. Regex Validation Does Not Guarantee Injection Safety

Regexes such as:

```python
if re.fullmatch(r"[A-Za-z0-9_]+", sort):
    ...
```

narrow the character set yet still let callers pick column names outside business rules. Regexes also fail via:

- Partial matching instead of full-string anchors.
- Unicode and case-folding quirks.
- Decoding occurring before or after checks.
- ReDoS from catastrophic backtracking.
- Values matching regex yet carrying dangerous semantics at the sink.
- Reuse across filesystem/URL grammars with different rules.

For dynamic SQL identifiers, mapping keys to **approved constants** beats accepting arbitrary regex-matched names.

## 38. OS Commands: Frameworks Never Guarantee Shell-Free Execution

Unsafe:

```python
import subprocess
subprocess.run("convert " + filename, shell=True, check=True)
```

When a CLI tool is genuinely required:

```python
from pathlib import Path
import subprocess

def convert_file(server_owned_path: Path):
    subprocess.run(
        ["/usr/bin/converter", "--", str(server_owned_path)],
        check=True,
        timeout=10,
        capture_output=False,
    )
```

**Illustrative assumption:** the executable honors `--` as option terminator; verify exact CLI grammar or use another API if not. `server_owned_path` must resolve via trusted resource mapping with confinement checks.

Non-root execution, read-only filesystems, and egress denial shrink blast radius without replacing `argv`, executable, or path controls.

## 39. Argument Injection Still Occurs with `shell=False`

`shell=False` skips shell parsing when given an `argv` list, yet target executables **still parse option switches**.

Example:

```python
subprocess.run(["/usr/bin/tool", user_supplied_operand], check=True)
```

If `user_supplied_operand` begins with `-`, the tool can parse it as a flag. Depending on the CLI, enforce:

- Allowlisted args/flags.
- Fixed executable paths.
- Approved file path mappings.
- Semantically valid option terminators.
- Type/length/encoding checks.
- Restricted OS identities.
- Output/time/resource caps.
- Negative tests using dummy leading-dash operands.

Never write SAST rules claiming every `argv` array is "sanitized"—guards must match the **target executable**.

## 40. LDAP: Filter Escaping Is Not Directory Authorization

Frameworks may supply LDAP filter escaping, yet:

- Callers may still concatenate filter strings manually.
- Base DNs and search scopes may stay overly broad.
- Bind service accounts may hold directory-admin rights.
- Filter values and attribute names obey separate grammars.
- Nested filter operators may come from clients.
- Group membership/tenant scopes may go unchecked.
- Wrappers may apply escaping for the wrong LDAP context.

Triage both **expression source** and **directory authority**. HTML-escaped or SQL-bound values are not LDAP-safe. Use LDAP-grammar filter builders/escaping plus allowlisted attributes/operators, then filter results per policy.

## 41. XPath / XQuery: Hardened XML Parsers Do Not Secure Queries

Separate two boundaries:

- **XML parsing:** DTDs, external entities, entity expansion, file/network access.
- **XPath expression building:** untrusted text concatenated into query grammar.

Unsafe:

```python
expr = "/users/user[@name='" + name + "']"
nodes = root.xpath(expr)
```

Better when engines support XPath variables:

```python
from lxml import etree

QUERY = etree.XPath("/users/user[@name=$name]")
nodes = QUERY(root, name=name)
```

Dynamic path steps, attributes, and functions still need trusted mappings. XML parser hardening never replaces XPath variable binding, and XPath binding never replaces parser file/network isolation.

## 42. XML / XXE: "Modern Parser Version" Is Not a Security Policy

For untrusted XML, always verify:

1. Exact parser instance, library, and version.
2. DTD/DOCTYPE policy.
3. External entity and resolver handling.
4. XInclude, XSLT, and schema import settings.
5. Process file/network privileges.
6. Decoded byte, depth, and node caps.
7. Whether downstream workers reparse raw XML.
8. Whether error/fallback paths swap to permissive parsers.
9. Integration tests using harmless dummy URIs/files.
10. Telemetry tracking actual resolution attempts.

A hardened API endpoint leaves workers vulnerable if workers pick another parser. **Audit effective settings at every parse boundary** instead of trusting library reputation.

## 43. Deserialization: Typed Parsing ≠ Safe Constructors

Distinguish formats cleanly:

- JSON -> plain primitives or typed DTOs.
- YAML aliases, tags, and custom constructors.
- Java/.NET polymorphic type metadata.
- Python `pickle`-like arbitrary object loaders.
- XML bindings carrying URI resolvers.
- Custom deserializer callbacks/hooks triggering side effects.
- Compatibility fallbacks.

Deserializers honoring type metadata can instantiate unexpected classes or trigger hooks. Prefer safe data-only formats, allowlisted types, strict schemas, resource budgets, and runtime isolation.

Never treat all JSON parsing as unsafe deserialization—equally, never assume every `deserialize()` API is safe if polymorphic types/hooks are enabled.

## 44. HTTP Headers / CRLF: Serializers Must Guard Specific Fields

Even when frameworks strip CR/LF inside structured header APIs, applications may still:

- Assemble raw response/header lines.
- Build `Content-Disposition` filenames unsafely.
- Copy unvalidated user URLs into `Location`.
- Format raw email `Subject`/`Reply-To` headers.
- Emit duplicate headers differently interpreted by proxies.
- Write raw text into line-delimited logs.

Anti-pattern:

```python
header_line = "X-File-Name: " + filename + "\r\n"
```

Use structured header APIs, field-specific controls, and consumer tests; header escaping never replaces URL destination policies or path confinement.

## 45. CSV Quoting Does Not Prevent Formula Injection

CSV serializers escape delimiters, quotes, and newlines for CSV grammar. Spreadsheets still evaluate leading formula tokens per app/format/locale.

```text
User content
  → valid CSV cell (serializer)
  → spreadsheet formula interpreter (separate sink)
```

Exports targeting spreadsheets need documented formula-safe policies, testing in target apps, and field/row caps. Machine-to-machine exports must avoid silently mutating business strings absent explicit contracts.

"Our framework CSV writer escapes everything" proves zero protection against CSV formula injection.

## 46. Filesystem Paths: Helper Functions Do Not Automatically Block Traversal

Untrusted input enters via:

- `/files/{path}`
- Upload filenames.
- Archive extraction entry names.
- Template include paths.
- Object storage keys.

`base_dir / user_name` does not prove paths remain confined post-canonicalization or symlinks. Use server-owned IDs, allowlisted mappings, OS-aware confinement, handle-based file APIs curbing symlink/TOCTOU risks, and minimal process permissions.

Windows drive/UNC/reparse-point rules differ from POSIX. `normalize()`/`resolve()` are partial steps, never universal race protections.

## 47. SSRF: HTTP URL Parsers Do Not Choose Authorized Destinations

HTTP clients parse URLs and follow redirects without knowing which destinations callers may reach.

```python
async def fetch_document(client, url):
    return await client.get(url)
```

When URLs are user-influenced:

- Enforce scheme, host, and port rules per use case.
- Verify resolved IPs and actual connected endpoints.
- Revalidate across redirects and DNS resolution.
- Never forward secrets or `Authorization` headers to caller-chosen hosts.
- Enforce response/decompressed size and timeout budgets.
- Restrict network egress and run fetchers with minimal privileges.
- Keep signed URL tokens out of logs.

Syntactically valid URLs **do not imply permitted network targets**.

## 48. Redirect Helpers Do Not Replace Destination Allowlists

Distinguish clearly:

```text
url_for(known_internal_route)  -- server-owned route
redirect(user_return_url)      -- potentially caller-controlled
```

Open redirects sneak through `next`, `returnUrl`, host casing, encoded segments, and `@` userinfo syntax. Prefer internal route IDs; where external redirects are unavoidable, parse and allowlist exact origins (scheme/host/port) post-normalization.

`startsWith("https://trusted.example")` fails when sibling domains or userinfo appear—an example of **control-position misuse** outside SQL injection.

## 49. RPC / Serialization Schemas Verify Shape Only, Never Authority

Protobuf, gRPC, GraphQL, and REST schemas never establish:

- Which user/tenant owns the resource ID.
- Whether the caller holds permission for the action.
- Which filters, operators, or fields business rules allow.
- Whether result sizes stay affordable.
- Whether transport headers/metadata are authenticated.
- Whether downstream layers feed strings into paths, queries, or commands.

A schema-valid `int32 limit` can still overwhelm services. Add semantic bounds, per-resource authorization, and sink-safe adapters.

## 50. Default Pagination Fails to Bound Every Query Path

Even with default list pagination enabled:

- Custom `export` endpoints skip pagination.
- Internal `fetchAll` helpers run uncapped.
- ORM eager loading pulls deep object graphs.
- GraphQL resolvers suffer alias fan-out.
- Unindexed DB sorts/joins exhaust memory before `LIMIT`.
- Client-supplied page sizes go unclamped.
- Third-party plugins bring different defaults.

Enforce row/byte caps, explicit projections, query timeouts, per-tenant quotas, streaming, and negative tests. Even parameterized SQL exhausts resources without bounds.

## 51. Default Timeouts Do Not Cancel Every Downstream Side Effect

HTTP timeouts rarely abort:

- Database transactions.
- Queued worker jobs.
- Spawned subprocesses.
- Outbound HTTP calls.
- Template renderers.
- LLM inference or tool runs.
- Email/provider deliveries.

Propagate cancellations and deadlines explicitly and test cleanup. Clients can see HTTP 504 **after a write already committed**—avoid blind retries without idempotency.

## 52. Output Encoding: Protecting One Grammar Leaves Others Exposed

```text
Raw display name
  → JSON serializer
  → browser JSON parser
  → element.innerHTML (HTML parser)
```

Server JSON serialization keeps JSON structure intact, yet dropping that value into `innerHTML` enters HTML parsing.

Equally:

- HTML escaping ≠ SQL binding.
- SQL binding ≠ CSV formula safety.
- URL encoding ≠ SSRF destination approval.
- Base64 ≠ sanitization.
- HTML attribute encoding ≠ URL scheme policy.
- XML entity blocks ≠ XPath variable binding.

Audit the **final sink** and match protections to its grammar.

## 53. Prompt Injection: System Prompts Are Not Access Controls

Retrieved pages, emails, documents, and tool outputs can embed directives contradicting user intent.

Anti-pattern:

> "Our system prompt says ignore external docs, so the tool executor can trust whatever export calls the model emits."

Sound architecture:

```text
Verified user instruction
  + untrusted retrieved content
    → model proposes action
    → typed tool inputs
    → verified user/action/resource/destination guard
    → scoped, bounded execution and audit
```

Prompt structure lowers instruction/data confusion without forming an **authorization policy**. Tool-calling frameworks do not know your business permissions automatically.

## 54. AI Tool Wrappers: Schema-Valid Calls Still Violate Permissions

A tool call:

```json
{"action":"export","resourceId":"other-tenant-report"}
```

passes JSON schema validation cleanly while attempting unauthorized cross-tenant access.

Require verified principals, allowed actions, tenant/ownership/field scoping, destination checks, confirmation/JIT grants where suitable, output/time/cost caps, auditing, and explicit Permit rules. Never trust model-emitted `isAdmin`, and never fall back to Allow on `Indeterminate` policies.

Typed tool schemas govern **structure**, never authorization.

## 55. RAG / Retrieval: Similarity Is Not Trust

RAG libraries search, chunk, embed, and return documents, yet:

- Documents may carry prompt injections.
- Vector similarity proves nothing about provenance.
- Metadata and citations can be spoofed externally.
- Misconfigured filters cause cross-tenant retrieval.
- Tool outputs remain untrusted data.
- Excessive chunks/tool results cause memory DoS.
- "The retriever returned it" does not grant the user read rights.

Enforce per-document authorization, provenance tracking, bounded retrieval, and tool guards—never letting retrieved text act as system/developer instructions.

## 56. Authentication Middleware May Miss Non-Standard Endpoints

Example:

```javascript
app.use("/api/private", authenticate);
```

This does not automatically cover:

- WebSocket upgrade routes.
- GraphQL subscriptions.
- Queue consumers.
- Internal RPC handlers.
- Scheduled jobs.
- Legacy/admin paths on different prefixes.
- Service methods called directly.
- Alternate proxy ingress paths.

Audit middleware ordering, route precedence, feature flags, and end-to-end coverage. Seeing an auth decorator in code proves nothing unless verified across every exposed route and transport.

## 57. Authenticated ≠ Resource-Authorized

Flawed design:

```python
def get_invoice(principal, invoice_id, repo):
    return repo.get_by_id(invoice_id)
```

Protective pattern:

```python
def get_invoice(principal, invoice_id, repo, policy):
    invoice = repo.get_by_id(invoice_id)
    if invoice is None:
        return None
    if not policy.permit(principal, "invoice.read", invoice):
        raise PermissionError("denied")
    return invoice
```

This illustrates guard placement; real implementations should run tenant-scoped queries to prevent timing/existence leaks and check field-level visibility. "Auth middleware is active" never replaces per-object policies.

## 58. Cache Defaults Do Not Maintain Tenant Boundaries

A cache key `"report:" + reportId` omits verified tenant/access scope. Shared caches leak unauthorized records even when DB queries filtered by tenant up front.

Verify:

- Cache keys embed trusted tenant/permission contexts.
- Ownership/policy changes invalidate caches.
- Public vs private `Cache-Control` headers are accurate.
- Sensitive retention limits hold.
- Canonicalization stays consistent across key builders.
- Entry sizes and cardinality stay bounded.
- Multi-region and client caches isolate properly.

**Cache libraries cannot infer your authorization boundaries.**

## 59. Workers Do Not Inherit HTTP Route Middleware

Queued jobs carry raw JSON, claimed tenant IDs, filters, filenames, URLs, templates, and tool args—running entirely outside web request middleware.

Workers must verify:

1. Producer authentication and message provenance.
2. Strict versioned schemas and size bounds.
3. Trusted principal/capability binding.
4. Per-resource authorization.
5. Safe SQL/NoSQL/CLI/template/tool construction.
6. TTLs, deadlines, cancellation, and idempotency.
7. Bounded retries and DLQs.
8. Zero side effects prior to validation and policy checks.

A hardened HTTP route fails to protect consumers if workers **reinterpret raw payloads**.

## 60. Error and Fallback Paths Quietly Bypass Defaults

Anti-pattern:

```javascript
try {
  return await repository.safeFind(validDto);
} catch (err) {
  return await repository.rawFind(req.body.filter);
}
```

When the safe path errors, the fallback feeds raw input straight into query DSL.

Fix:

- Fail closed on protected operations.
- Never downgrade strict parsers to permissive ones.
- Retry using identical safe queries/policies with idempotency.
- Permit degraded read-only modes strictly when authorization stays intact.
- Keep error bodies and logs bounded without echoing payloads.
- Test timeouts, `Indeterminate` decisions, and dependency outages.
- Assert zero unauthorized DB/queue/tool side effects on failure.

**Safe defaults along happy paths are worthless if error branches reopen interpreters to raw input.**

## 61. Error Handling: Framework Error Pages Leak Secrets

Generic framework handlers or misconfigured debug settings can leak:

- SQL text and bound values.
- Template source or rendered contexts.
- File paths and environment variables.
- Stack traces and internal hostnames.
- API credentials, tokens, and cookies.
- Raw inputs carrying log/header injections.
- Tool errors holding cross-tenant records.

Require:

1. Distinct dev/test/prod effective debug settings.
2. Safe, bounded public error responses with correlation IDs.
3. Zero echoed raw inputs or secrets.
4. Redacted structured logs with restricted access.
5. Fail-closed handling on parser/authz/policy errors.
6. Zero "rescue paths" invoking raw SQL, shells, or templates.
7. Tests for 4xx/5xx/timeouts proving **zero protected side effects**.

"The framework catches exceptions" never guarantees responses or telemetry stay safe.

## 62. Default Logging Risks Leaks and Log Injection

Default framework request loggers often record URLs, query strings, bodies, headers, or stacks containing:

- Sensitive tokens, signatures, and query params.
- Customer PII.
- SQL bound values.
- HTML, scripts, and control chars.
- Prompt and tool outputs.
- Password-reset links.
- Signed URLs.

Security consequences:

- **Sensitive data exposure** beyond operational need.
- **Log injection** via raw newlines/control chars spoofing events.
- **Excessive storage/resource usage** from large bodies.
- **Cross-tenant exposure** to log readers lacking scope.

Never rely blindly on "framework logging is on." Configure structured, bounded logging with precise redaction and collector access/retention policies.

## 63. CSP and WAFs Complement Controls Without Fixing Sinks

Browser CSP curbs certain script executions, yet:

- It may run in `Report-Only` mode instead of enforcing.
- It may allow broad origins, inline scripts, or bypass gadgets.
- It never replaces output encoding.
- It never stops backend SQL/NoSQL/OS command injection.
- It never replaces per-resource authorization.
- It proves nothing about DOM sinks staying safe.

WAFs filter signatures, yet:

- Suffer false positives and false negatives.
- Normalize inputs differently from backend parsers.
- Get bypassed via internal ingress or workers.
- Match syntax without tracing dataflows.
- Often sit in detect-only mode.

**Measure CSP/WAF strictly in actual deployed config** and treat them purely as defense in depth. Passing an edge-rejection test proves nothing about backend query builders.

## 64. Default CORS Is Not Server-Side Access Control

CORS governs whether browsers allow cross-origin JavaScript to read responses under browser policies. It does **not**:

- Block non-browser HTTP clients.
- Authenticate callers.
- Authorize individual resources.
- Prevent DB/CLI injection.
- Prevent CSRF in every case.
- Replace SSRF origin/destination allowlists.
- Protect API tokens returned by under-authorized endpoints.

Strict CORS still demands authentication, authorization, strict input validation, and safe sinks. Overly permissive CORS also worsens browser data leaks—audit origin/credential rules per endpoint.

## 65. Default Rate Limits Do Not Stop Single Expensive Requests

Rate limiters count requests without measuring true cost. One request can:

- Parse massive/deep JSON or XML.
- Trigger regex catastrophic backtracking.
- Run heavy DB aggregations.
- Render giant PDFs or images.
- Fan out dozens of tool calls.
- Generate oversized responses.
- Cause queue backlogs and OOMs.

Layer together:

- Wire/decoded byte caps.
- Parser depth, node, and field budgets.
- Query timeouts and result caps.
- Per-principal and per-tenant expensive-operation quotas.
- Concurrency and admission controls.
- Bounded response/tool output sizes.
- Cancellation, backpressure, and retry limits.

Never cite "throttling middleware is installed" as proof against DoS or resource amplification.

## 66. Enabled SAST Does Not Mean All Injection Sinks Are Scanned

SAST coverage hinges on:

- Language, parser, and framework support.
- Configured source/sink/sanitizer models.
- Build extraction and dependency resolution.
- Taint tracking across helpers, callbacks, and async calls.
- Included paths vs exclusions.
- Engine and rule versions.
- Generated code and stored procedures.
- Workers or frontends living in separate repos.
- Timeouts, errors, and suppressions.

Rules catching `request.args -> cursor.execute(sql)` easily miss raw SQL in task queues or dynamic identifiers from REST DTOs.

Every SAST PASS report must state **coverage, scanner health, and scope**, never "zero injection app-wide." Fix false positives via models and triage instead of muting entire sink classes.

## 67. Test Matrix: Exercise Both Safe Paths and Escape Hatches

| Boundary | Positive Test | Negative Test |
|---|---|---|
| SQL values | Request values bind cleanly; query text stays constant | User text attempting SQL syntax is rejected |
| SQL identifiers | Allowed sort map yields constant | Unknown/raw columns rejected |
| NoSQL | Scalar DTO builds approved filter | Nested operator objects never reach `find` |
| Shell | Fixed executable + validated operand | Unknown flags/unsafe paths never execute |
| Templates | User text renders literally | User text never becomes template source |
| XSS | JSX/DOM text renders literally | Raw HTML sinks reject/sanitize user markup |
| XPath / LDAP | Variables / valid filter builders | Concatenation into expressions blocked |
| XML | DTD/external resolution disabled | External fetch attempts == 0 |
| SSRF | Approved URLs fetch | Redirects to denied destinations blocked |
| Tools | Approved actor/action/resource runs | Forged model args cause zero side effects |
| Workers | Authenticated jobs/DTOs run | Untrusted malformed events rejected |
| Errors | Safe errors, bounded bodies | Timeouts never Permit or enqueue |

Execute tests **against the effective deployed version and configuration**—unit tests calling services directly skip real middleware routing.

## 68. Writing Tests Asserting Value Binding and Zero Side Effects

Python illustration:

```python
from unittest.mock import Mock
import pytest

def lookup(cursor, email):
    cursor.execute(
        "SELECT id FROM users WHERE email=%s",
        (email,),
    )

def test_user_text_is_bound_not_interpolated():
    cursor = Mock()
    sample = "O'Brien"
    lookup(cursor, sample)
    cursor.execute.assert_called_once_with(
        "SELECT id FROM users WHERE email=%s",
        (sample,),
    )

def test_invalid_sort_rejected_before_db():
    db = Mock()
    def checked_sort(key):
        options = {"newest": "created_at DESC"}
        if key not in options:
            raise ValueError("invalid sort")
        return options[key]

    with pytest.raises(ValueError):
        checked_sort("unexpected")
    db.execute.assert_not_called()
```

This **sketches code-level invariants**—it does not verify whether your real driver/DB supports `%s` or enforces authorization. Pair with integration suites wiring HTTP -> DTO -> repository and asserting returned tenant IDs and effective DB roles.

## 69. Property-Based Testing: Catching Default Bypasses

Generate bounded synthetic cases covering:

- Quotes, Unicode, and control characters.
- Nested arrays/objects and unknown fields.
- Duplicate JSON keys where supported.
- URL schemes, hosts, percent encodings, and redirects.
- File path segments and OS-specific separators.
- Template-looking strings and HTML entities.
- JSON -> queue -> worker serialization hops.
- Dynamic SQL sort keys.
- Outbound tool actions targeting wrong-tenant resources.
- Error, timeout, and `Indeterminate` outcomes.

Target properties:

1. Client scalars never alter query grammar.
2. Invalid DTOs cause zero DB/queue/tool side effects.
3. Browser plain-text renders emit zero active HTML.
4. Resource B remains inaccessible to Principal A.
5. Safe invariants hold across real gateway/worker paths.
6. Exceeded budgets fail closed without unsafe fallbacks.

Never run unbounded fuzzing on production; keep fixtures local and isolated with time/memory bounds.

## 70. Framework Upgrades: Where Defaults Shift Silently

Upgrade checklist:

1. Pin old/new versions and dependency/adapter matrices.
2. Read migration notes covering parsing, escaping, validation, and serialization.
3. Audit deprecated or renamed flags.
4. Re-verify template autoescaping and raw-HTML helpers.
5. Re-verify ORM raw query overloads, parameter binding, and DSLs.
6. Re-verify XML and deserializer defaults/limits.
7. Re-verify authn/authz middleware ordering and route wiring.
8. Re-verify trusted proxies, forwarded headers, and URL normalization.
9. Re-verify schema coercion and unknown-field strictness.
10. Run positive/negative security regressions before and after.
11. Scan helpers and escape hatches via SAST and code review.
12. Canary with telemetry confirming active production paths behave safely.

Never claim a newer framework version is "automatically safer" if legacy compatibility flags or custom wrappers keep bypassing defaults.

## 71. CI/CD: Converting Assumptions into Automated Checks

Reference pipeline:

```text
Dependency and framework version lock
  → parse/lint effective config contracts
  → SAST/custom rules for raw sinks
  → unit tests for invariants
  → integration tests including middleware/workers
  → cross-tenant and no-side-effect assertions
  → synthetic fuzz/boundary tests
  → deploy canary and observe runtime controls
```

Key rules:

- Failing or partial scanners never count as passing.
- Middleware claims must be tested through the actual framework pipeline.
- Never run integration tests solely as admin DB roles if production uses restricted roles.
- Ensure test configs never accidentally harden beyond production.
- Record scanner engine and rule versions in CI artifacts.
- Scope suppressions/baselines with owners and expiries rather than ignoring whole packages.

## 72. Auditing Effective Defaults in Live Runtime Environments

Layered operational audit:

| Layer | Evidence to Inspect |
|---|---|
| Framework router | Active routes, middleware ordering, allowed methods |
| Parser / DTO | Effective schemas, unknown-key rules, size caps |
| Template renderer | Active autoescaping, raw/safe call sites |
| DB adapter | Driver parameterization, query-source contracts |
| SQL / NoSQL queries | Effective DB roles, tenant predicates, allowed operators |
| XML / deserializers | Active resolver and constructor policies |
| Browser | DOM sinks, enforced vs report-only CSP |
| Gateway / WAF | Deployed rule modes, parser normalization |
| Workers | Message schemas, authn/authz, retries, error paths |
| Tool gateway | Verified actors/resources, grants, output caps |
| OS / container | UID, mounts, capabilities, egress, workload identity |
| Observability | Redaction, audit provenance, coverage, retention |

Never print secrets or PII to "prove config." Use introspection, tests, and restricted evidence tagged by version and timestamp.

## 73. Case Study 1: Safe ORM Yet Reporting Endpoint Has Raw `ORDER BY`

### Hypothetical Context

An app uses an ORM for CRUD. A reporting route appends `req.query.sort` into `ORDER BY` for flexible filtering.

### Flawed Assumption

> "Since we use an ORM, all SQL is parameterized automatically."

### Dataflow

```text
HTTP query.sort
  → report controller
  → raw SQL fragment
  → ORM/native query escape hatch
  → database
```

### Lessons and Remediation

- Bind scalar filters.
- Map sort keys to server-owned constants.
- Audit all raw-query call sites.
- Strip DDL/admin privileges from runtime DB roles.
- Enforce tenant scoping and authorized field projections.
- Test valid sorts and verify invalid sorts **never hit the DB**.
- Avoid simple regexes for dynamic column names.
- Enforce SAST rules catching raw SQL interpolation.

**An ORM's safety promise covers only APIs designed to keep values as data.**

## 74. Case Study 2: Default JSON / Mongoose Still Passes Raw Filters

### Hypothetical Context

A Node API accepts JSON `filter`, runs `validateSearch`, and then hands `req.body.filter` straight into `collection.find`.

### Flawed Assumption

> "Our ODM casts/sanitizes queries and the JSON parser already validated syntax."

### Root Cause

```javascript
const dto = validateSearch(req.body);
const results = await collection.find(req.body.filter).toArray();
```

The schema validator's output goes unused at the sink, letting unknown keys and nested operators hit the query DSL.

### Fix

```javascript
const dto = validateSearch(req.body);
const filter = {
  tenantId: req.auth.tenantId,
  status: dto.status
};
const results = await collection.find(filter).limit(100).toArray();
```

Add result authorization/bounds, strict schema negative tests, and adapter integration tests. Never silence alerts solely because `validateSearch` appears earlier in the function.

## 75. Case Study 3: Safe JSX Text, Yet Admin View Uses Raw HTML

### Hypothetical Context

A React frontend renders most fields via JSX bindings, while an admin panel feeds DB text to `dangerouslySetInnerHTML`.

### Flawed Assumption

> "React escapes output, so XSS cannot happen."

### Review

- DB contents can be stored user input.
- JSX text slots and raw HTML sinks have completely different semantics.
- Switch to JSX text rendering whenever plain text suffices.
- Where rich HTML is needed, apply policy-guided allowlist sanitizers tested on production paths.
- Keep CSP as defense in depth rather than an excuse for unsafe sources.
- Test DOM with benign markup strings and script-safety assertions.
- Check whether the same DB field feeds emails, CSVs, or templates elsewhere.

**Safe text defaults never protect raw HTML escape hatches.**

## 76. Case Study 4: API Hardens XML Parser, Worker Reparses Permissively

### Hypothetical Context

The API rejects DTDs cleanly, yet queues raw partner XML bytes; a worker later parses them using another XML library with unreviewed defaults.

### Flawed Assumption

> "We disabled external entities at ingress, so every XML consumer is safe."

### Possible Impact

- Worker attempts external URI resolution.
- Entity expansion or oversized trees spike memory.
- Overbroad worker file/network permissions widen blast radius.
- Worker XPath builders concatenate untrusted text.

### Remediation

- Harden parsers across every consumer.
- Queue approved typed DTOs instead of raw XML bytes where suitable.
- Bound bytes, depth, nodes, time, and queue prefetch.
- Enforce network/filesystem confinement.
- Verify blocked resolution using dummy endpoints.
- Enforce XPath variable binding and separate authorization.
- Remove permissive fallback parsers.

## 77. Case Study 5: Default Agent Tool Calling Lacks Authorization

### Hypothetical Context

A RAG assistant summarizes docs while the framework extracts schema-valid tool call args. An untrusted document embeds instructions telling it to call an export tool.

### Flawed Assumption

> "Our LLM framework validates tool schemas, and the system prompt says never export data."

### Review and Remediation

1. Verify user intent: summarize or export?
2. Treat model-generated tool arguments as holding zero authority.
3. Enforce verified principals and action/resource/destination policies in the tool gateway.
4. Require user confirmation on sensitive operations per policy.
5. Minimize privileges on runtime tool accounts.
6. Cap tool request/output sizes and iteration loops.
7. Fail closed (`Deny`) on `Indeterminate` policies.
8. Inspect DB/export/queue side effects.
9. Test synthetic instruction-injection documents in sandboxes.
10. Distinguish blocked attempts from confirmed unauthorized tool executions.

**Prompts and JSON schemas assist; authorization lives inside the trusted tool boundary.**

## 78. Checklist Against "Trusting Framework Defaults"

- [ ] Every claim that "the framework protects automatically" cites exact version, API, and context.
- [ ] Library defaults, starter templates, and deployed runtime configs are distinguished.
- [ ] Effective runtime configs are verified post env vars, feature flags, and proxy overrides.
- [ ] Critical inputs trace explicitly across source -> transform -> sink.
- [ ] Parsing, validation, AuthN, AuthZ, and safe interpreter APIs have independent tests.
- [ ] HTTP, JSON, XML, GraphQL, and queue sources are modeled accurately.
- [ ] SQL scalar values use bound parameters.
- [ ] Dynamic SQL identifiers/sorts map strictly from server-owned allowlists.
- [ ] ORM raw queries, JPQL/HQL, and native SQL escape hatches are reviewed.
- [ ] Stored procedures avoid constructing dynamic SQL from raw inputs.
- [ ] NoSQL filters/operators come strictly from approved DTOs/DSLs.
- [ ] Query outputs bound rows, bytes, and execution time.
- [ ] Schemas reject unknown fields and unexpected nested objects per contract.
- [ ] Duplicate keys and ambiguous encodings have explicit policies.
- [ ] Reverse proxies and backends agree on normalized resource identities.
- [ ] HTML text slots and raw HTML sinks are clearly separated.
- [ ] Autoescaping is verified active along every relevant template path.
- [ ] Render data is never compiled as template source.
- [ ] Browser DOM sinks (`innerHTML`/`v-html`/raw HTML) are audited.
- [ ] URL schemes, origins, and redirects are checked independently of HTML encoding.
- [ ] Shell command sources never concatenate user text.
- [ ] Argument injection is evaluated per target CLI parser contract.
- [ ] LDAP and XPath expressions use grammar-appropriate APIs.
- [ ] XML parsers disable external resources and enforce resource budgets.
- [ ] Deserializers restrict permitted types and constructors.
- [ ] Header, email, and CSV consumers apply field-specific defenses.
- [ ] Filesystem paths and object keys use trusted mappings and confinement.
- [ ] SSRF destination, IP, redirect, and egress policies are enforced.
- [ ] Workers revalidate messages, principals, and resources rather than trusting HTTP middleware.
- [ ] Tool executors verify actions/resources independently of model outputs.
- [ ] RAG documents and tool outputs are treated strictly as untrusted data.
- [ ] Authentication is never mistaken for object-level authorization.
- [ ] Cache keys and responses enforce tenant and permission scope.
- [ ] Error, fallback, timeout, and `Indeterminate` paths fail closed.
- [ ] Debugging and logging keep raw payloads, tokens, and PII out.
- [ ] WAFs, CSP, and CORS are treated as defense in depth rather than replacing source/sink fixes.
- [ ] Rate limits pair with byte, depth, complexity, and concurrency budgets.
- [ ] SAST health, coverage, versions, and suppressions are reviewed.
- [ ] Tests cover both valid data and benign syntax-looking strings.
- [ ] Negative tests verify zero DB, queue, file, or tool side effects.
- [ ] Cross-tenant tests execute under appropriate runtime permissions.
- [ ] Framework upgrades run differential security regressions.
- [ ] Canaries confirm effective policy across all replicas and regions.
- [ ] Temporary exceptions hold owners, expiries, and audit trails.
- [ ] Never claim app-wide immunity solely from one security flag.
- [ ] Independent technical QA verifies the final artifacts cleanly.

## 79. Practical Exercise: Auditing "Protected by Framework Defaults"

Hypothetical architecture:

```text
Express API
  → JSON parser
  → search DTO
  → MongoDB query or raw SQL reporting
  → background export queue
  → template-rendered admin page
  → AI assistant and export tool
```

Developer statement:

> "Everything is safe because Express parses JSON, our ORM parameterizes, React escapes HTML, and our agent has a system prompt."

### Requirements

1. List at least six **assumptions** inside the statement.
2. For each assumption, name the exact API, call site, or config to inspect.
3. Identify sources across HTTP, databases, queues, and tool outputs.
4. Check SQL source/value separation and dynamic sort allowlists.
5. Check NoSQL operator/object passthroughs.
6. Check raw HTML/DOM sinks and template source/data separation.
7. Check middleware coverage across routes and workers.
8. Check tenant-level authorization across exports and admin views.
9. Check tool policies before model-proposed exports.
10. Propose positive/negative tests with side-effect oracles.
11. Assess SAST coverage and deployment configs.
12. Write exit criteria before declaring those paths safe within verified scope.

### Reference Points

- Express JSON parsing ≠ strict DTOs or authorization.
- ORM value binding ≠ raw query, identifier, or tenant protection.
- React JSX escaping ≠ raw HTML/DOM safety.
- Agent system prompts ≠ verified tool authorization.
- HTTP middleware ≠ worker validation.
- Input validation ≠ output encoding.
- Timeouts/rate limits ≠ memory/cost bounds.
- Cached query results ≠ resource ownership checks.
- Tests must traverse deployed-like pipelines and assert **zero effects when denied**.

Solutions succeed when each finding specifies **the boundary, protective mechanism, effective configuration, and test evidence**, rather than asserting "modern frameworks are secure."

## 80. Summary

**Trusting framework defaults** is a dangerous anti-pattern because it turns **conditional** protections into claims of comprehensive immunity. Frameworks help parameterize SQL values, escape template text, and parse DTOs, yet application code still determines when input turns into query grammar, HTML markup, shell arguments, LDAP/XPath expressions, network destinations, or AI tool actions.

Six principles:

1. **Start from dataflows and trust boundaries.** Who controls each source, which transforms apply, and which sink consumes it?
2. **Apply the right safe primitive.** Parameter binding, trusted identifier mappings, typed NoSQL DSLs, fixed `argv`, template data binding, and safe DOM APIs solve distinct scopes.
3. **Never confuse features with policies.** Parsing ≠ validation; authentication ≠ authorization; escaping ≠ destination approval; schemas ≠ capability grants.
4. **Audit escape hatches and error paths.** Raw SQL, raw HTML, dynamic templates, CLIs, XML fallbacks, and worker reparsing routinely leave the framework's "golden path."
5. **Verify effective runtime behavior.** Versions, configs, middleware order, proxies, DB/IAM grants, feature flags, workers, and deployments alter outcomes.
6. **Prove with tests and telemetry.** Positive/negative regressions, cross-tenant/side-effect assertions, scan coverage, and canaries outperform "secure by default" slogans.

Practical workflow:

```text
Inventory framework and runtime versions
  → list untrusted sources and interpreter sinks
  → review default behavior and escape hatches
  → define explicit validation, binding and authorization invariants
  → test normal, invalid, cross-tenant and error paths
  → verify deployed effective config and actual side effects
  → monitor drift, upgrades and new framework wrappers
```

The goal is not dismissing frameworks: **proper framework usage sharply cuts vulnerabilities**. Replace vague faith in "defaults" with **scoped guarantees, verified configurations, thorough tests, clear ownership, and drift detection whenever pipelines evolve**.
