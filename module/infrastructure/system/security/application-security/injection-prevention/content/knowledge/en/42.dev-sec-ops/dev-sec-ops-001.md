# SAST injection rule: designing and operating source code analysis rules to detect injection

> **Chapter:** DevSecOps  
> **Lesson:** SAST injection rule  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — learn about injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax. The scope covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defense.

## Learning Objectives

After this lesson, learners can:

1. Explain SAST, injection rules, and the limitations of static checks.
2. Distinguish between **syntax/pattern rule**, **taint/data-flow rule**, **semantic query**, **policy rule**, and dependency scanner alerts.
3. Identify sources, sinks, sanitizers, validators, propagators, trust boundaries, and authorization guards in real code.
4. Write rules that prioritize **data → executable/query syntax** behavior rather than merely searching for a list of suspicious characters.
5. Read and examine Semgrep-style YAML examples, CodeQL data-flow thinking, and manual findings for SQL, NoSQL, OS command, LDAP/XPath, template, XSS, headers, and prompt injection.
6. Analyze paths across controllers, helpers, repositories, callbacks, async workers, and stored data.
7. Separate SQL value parameterization from dynamic identifier allowlists and other contextual exceptions.
8. Build positive/negative rule tests, test corpora, precision/recall metrics, and an evidence-based triage workflow.
9. Configure CI gates, rule packs, baselines, suppressions, ownership, versioning, and noise-reducing rollouts.
10. Turn a finding into a code fix and regression test without claiming absolute safety when a scan PASSES.

## 1. What is a SAST injection rule?

**Static Application Security Testing (SAST)** inspects source code, intermediate representations, or compiled artifacts without necessarily running the entire system.

An **injection rule** describes structures or data flows that can allow less-trusted values to become syntax executed by an interpreter.

For example, a rule can report when:

```python
sql = "SELECT id FROM users WHERE name = '" + user_name + "'"
cursor.execute(sql)
```

because `user_name` can affect the **SQL source**. Whereas the following snippet uses driver parameter binding:

```python
cursor.execute(
    "SELECT id FROM users WHERE name = %s",
    (user_name,)
)
```

keeping `user_name` in the role of a **data value**.

SAST does not execute real SQL and does not automatically prove an actor can exploit an endpoint. It produces a **well-founded structural or data-flow hypothesis** that requires reviewing reachability, API semantics, authorization, and tests.

## 2. Why is detecting injection harder than keyword search?

You cannot simply search for:

- `execute(`.
- `innerHTML`.
- `eval(`.
- `subprocess.run`.
- `renderString`.
- `xpath(`.
- `find(`.

These APIs may receive safe or unsafe input depending on how the data is constructed.

For example:

```python
query = "SELECT id FROM users WHERE id = %s"
cursor.execute(query, (user_id,))
```

contains `execute`, but does not concatenate input into the source. Conversely:

```python
query = make_query_from_sort_field(request.args["sort"])
cursor.execute(query)
```

has no quotes or `+` near the sink, yet the path may still be dangerous if the helper builds SQL from input.

**A good rule describes the source–transformation–sink relationship with context**, rather than merely detecting the presence of a function call.

## 3. Terminology in SAST data-flow

| Term | Role | Example |
|---|---|---|
| **Source** | Data source potentially controlled by a less-trusted party | `request.args["sort"]` |
| **Sink** | Point where data can become syntax/privilege/side effect | `cursor.execute(sql)` |
| **Taint** | Analysis label indicating a value is influenced by a source | `sort` passed through a helper |
| **Propagation** | Rule for propagating taint across assignments/functions/objects | `x → normalize(x) → y` |
| **Sanitizer** | Operation proven to prevent a specific sink class | HTML text encoder for an HTML text sink |
| **Validator** | Restricts type/range/allowlist, usually not a global sanitizer | `status in {"open","closed"}` |
| **Barrier** | Condition/operation preventing a dangerous path from continuing per model | Typed constant enum mapping |
| **Trust boundary** | Point where data crosses between authority domains | HTTP→API, queue→worker |
| **Finding** | Location, path, and rationale reported by the analyzer | Request input reaches SQL source |
| **False positive** | Alert that does not violate the invariant in real context | Constant fragment from allowlist marked tainted |
| **False negative** | Rule fails to report a real dangerous case | Unmodeled wrapper |

Tools have their own terminology and semantics. Do not assume a method named `sanitize` clears taint by default.

## 4. Data flow differs from control flow

**Data flow** answers "where does this value come from?". **Control flow** answers "what condition allows this code to run?".

```python
def search(req, db):
    sort = req.args["sort"]
    if sort not in SORTS:
        raise ValueError("invalid sort")

    return db.execute(build_query(sort))
```

To conclude:

1. Is `SORTS` a map of server-owned constants or a set of strings that could be concatenated directly?
2. Does `build_query` use raw `sort` or a constant SQL fragment?
3. Is there a catch/fallback that bypasses the validator?
4. Does `db.execute` receive query source or a prepared statement object?
5. `req.args` is a client-controlled source.
6. The DB action also requires tenant scoping/authorization.

A taint engine that only propagates labels without understanding **branch conditions** may over-report. An engine that understands branch conditions but does not know a helper uses interpolation may miss issues.

## 5. Context of the Injection Prevention module

In a module covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, you cannot create a single generic "escape user input" rule for every sink.

```text
Untrusted HTTP / file / queue / DB / document
                  |
                  v
          Parsing and transformation
                  |
                  +--> SQL/NoSQL query builder
                  +--> OS command / CLI
                  +--> LDAP / XPath expression
                  +--> Template compilation
                  +--> HTML / DOM / header / CSV
                  +--> URL fetch / network
                  +--> LLM tool action
```

Each sink has its **own grammar, authority, and output semantics**.

For example, HTML escaping can protect text in HTML but must not be treated as a sanitizer for SQL. SQL parameterization does not automatically protect a dynamic `ORDER BY` identifier. JSON parsing does not automatically strip NoSQL operator objects.

## 6. Threat modeling before writing a rule

Before each rule, clearly write down:

- **Asset:** database, session, file, cloud data, tenant records, tool capabilities.
- **Threat actor:** anonymous user, authenticated user, partner, document author, compromised service.
- **Source:** the exact API/field/representation an attacker can influence.
- **Transform:** parsers, normalize/decode, serializers, cache, mapping.
- **Sink:** which API compiles/executes grammar or triggers a side effect.
- **Invariant:** data cannot alter query/command structure or bypass authorization.
- **Safe mechanism:** binding, server-owned template, typed DSL, safe DOM.
- **Unsafe mechanism:** interpolation/raw DSL/eval/compile.
- **Reachability:** route, call graph, deployment constraints.
- **Outcome:** read/write/exec, output HTML, network/tool call.
- **Test oracle:** query AST/argv/DOM/selected IDs/side effects.

Example invariant:

> Any request value `status` may only enter `cursor.execute` as a bound argument; it cannot alter the SQL source string.

Such an invariant aligns much better with rules and tests than "block single quotes".

## 7. Types of SAST rules

| Type | Question | Example |
|---|---|---|
| AST pattern | Is a dangerous API or anti-pattern structure used? | `shell=True` |
| Taint/data flow | Does an untrusted value reach a sink through transforms? | User → SQL source |
| Interprocedural | Does the flow cross multiple functions/methods? | Controller → repo |
| Semantic query | Are there type/AST/call relationship constraints? | CodeQL query |
| Configuration rule | Does a runtime policy increase risk? | Debug enabled, unsafe template options |
| Dependency rule | Does a library have known vulnerabilities? | Vulnerable parser release |
| Secret scanner | Are credentials exposed in code? | Hardcoded token |
| Custom model | Framework-specific sources/sinks/sanitizers | Homegrown ORM wrapper |

**A dependency alert or secret finding should not be presented as direct evidence of SQL injection.** They may relate to blast radius, but they belong to different detection classes.

## 8. Pattern-based rules: value and limitations

Pattern rules fit clear syntactic structures:

```python
subprocess.run(command, shell=True)
```

They help flag shell calls for review. However:

- `command` may be a server-owned constant.
- `shell=True` is a factor requiring review, not proof of attacker control.
- Dangerous paths may go through `os.system`, `Popen`, helpers, or other frameworks.
- A `shell=True` rule may miss argument injection when `shell=False` yet the user controls flags.
- String concatenation is not always an issue if it only builds a log message with structured escaping.

Pattern rule results should be classified as **anti-pattern/candidate**; data-flow and context are needed to assess reachability.

## 9. Taint-based rules: from source to interpretation point

Model:

```text
HTTP request field (source)
        |
        v
helper / formatter / f-string
        |
        v
SQL query source argument (sink)
        |
        v
Finding if untrusted influence reaches SQL source
```

A taint rule must distinguish the **SQL source argument** from **tuple bindings** in:

```python
cursor.execute(
    "SELECT id FROM users WHERE name = %s",
    (request.args["name"],)
)
```

If the entire `cursor.execute(...)` call is marked as a sink, the analyzer may falsely report even safely bound values. The model should focus on **query text / query AST / identifier grammar position**.

## 10. What is a context-sensitive sanitizer?

A "safe" operation must match the exact sink:

| Mechanism | Safe in context | Does not protect |
|---|---|---|
| Prepared statement binds | SQL scalar values | SQL identifiers/keyword positions |
| Server-owned enum→constant mapping | Allowed identifiers/sort fragments | Other arbitrary string interpolation |
| HTML text encoding | HTML text | Inline JavaScript/CSS/URL policy |
| `textContent` | DOM text insertion | URL navigation, rich HTML sanitizer |
| LDAP value escaping/builder | LDAP filter value | XPath/SQL/OS arguments |
| XPath variable binding | XPath scalar values | Dynamic function/path/attribute names |
| Shell-free argv array | Shell source parsing | CLI option/argument injection |
| Strict DTO schema | Types/fields/ranges | Authorization/SQL bind/output encoding |
| URL allowlist | Approved parsed destinations (if implemented completely) | DNS rebinding/redirect/egress if unchecked |
| Tool gateway guard | Action/resource authorization | Parser/resource limits on tool inputs |

Do not configure a `sanitizeUserInput` function as a universal sanitizer just because its name sounds right.

## 11. Sources are not just HTTP bodies

Sources to model:

- Query, path, body, headers, cookies.
- GraphQL variables.
- WebSocket message data.
- gRPC metadata and message fields.
- CLI flags in applications serving end users.
- Uploaded files/CSV/XML/JSON.
- Partner webhooks and third-party API results.
- Database fields that previously stored user content.
- Queue messages and background job payloads.
- Cache contents with uncertain provenance.
- Environment/config that another operator may determine.
- Retrieved web pages, emails, documents, and tool outputs for LLMs.
- Browser URL/hash/local state when client-side XSS is the target.

Data read from a database or queue can still cause **second-order injection**. Models need to distinguish trusted code constants from stored user content.

## 12. Sinks are not just execute()

An initial list:

| Injection family | Sinks worth reviewing |
|---|---|
| SQL | `execute(queryText)`, raw ORM/native query |
| NoSQL | `find(rawObject)`, dynamic operators/query DSL |
| OS command | Shell eval/exec, command constructors |
| Argument | Unchecked CLI argv flags/operands |
| LDAP | Filter expression compiler/builder |
| XPath | `xpath(expr)`, expression compiler |
| Template | `from_string`, dynamic template compile |
| XSS | `innerHTML`, `dangerouslySetInnerHTML`, unsafe template raw output |
| Headers | Dynamic HTTP header construction with control chars |
| CSV | Spreadsheet-export cells that may be interpreted as formulas |
| URL/SSRF | HTTP client network fetch/redirect |
| File path | File open/archive extract using untrusted path |
| Deserialization | Unsafe object/polymorphic loader |
| LLM tools | Model-proposed call to privileged executor |

Functions named `render`, `search`, or `query` may only be wrappers. Proper coverage requires identifying **the final API that interprets input**.

## 13. Classifying severity: do not count suspicious strings

An alert may:

- Have real injection construction but only use internal constants.
- Have reachable untrusted interpolation in an internal-only service.
- Have query execution with a read-only DB role.
- Have cross-tenant disclosure due to missing authz, even though the query is parameterized.
- Have template compilation on user data inside a restricted sandbox.
- Have runtime resource limits that mitigate DoS but do not block injection.
- Merely be a syntax pattern match that cannot reach a real sink.

Reports should separate:

1. **Confidence:** is the source→sink mechanism real?
2. **Reachability:** is there an attacker-controllable entrypoint?
3. **Impact:** DB/OS/tool privileges, data, and tenant scope.
4. **Compensating controls:** runtime least privilege, egress, authorization, CSP.
5. **Residual risk:** what has not been verified.

Do not automatically mark `critical` just because a pattern matches `eval`; nor dismiss risk just because an endpoint returns 500.

## 14. AST patterns differ from regex grep

Regex grep is useful for quick exploration:

```text
grep("exec(")
grep("innerHTML")
grep("SELECT")
```

However, it can match comments, string literals, other function names, or miss equivalent AST forms.

AST-aware rules understand structure:

- Function calls and argument positions.
- Member access.
- Literal vs interpolated expression.
- Assignment and scope.
- Certain boolean/type constraints.
- Nested expression forms.

Nevertheless, AST patterns also have limits:

- Reflection/dynamic property lookup.
- Metaprogramming.
- Custom DSLs.
- Generated code.
- Cross-language serialization.
- Runtime-specific overloads.

**AST match accuracy depends on the parser and semantic model**, and does not automatically guarantee "catching every injection".

## 15. Simple Semgrep-style rule: warning on shell=True

Example YAML rule structure for Python:

```yaml
rules:
  - id: python-shell-true-review
    languages: [python]
    severity: WARNING
    message: >
      Review shell=True; keep untrusted values out of shell
      command source and prefer fixed executables with argv.
    patterns:
      - pattern: subprocess.run(..., shell=True, ...)
```

This rule targets code calling `subprocess.run` directly with `shell=True`; it **does not prove the value is attacker-controlled**. When running real rules:

- Test matcher syntax on the pinned Semgrep version.
- Check `subprocess.Popen`, `check_output`, `os.system`, and wrappers.
- Define "allowed with documented constant source" if policy allows exceptions.
- Do not auto-fix `shell=True` to `shell=False` if the command argument is still a single string; it must be converted to argv with proper semantics.

**Example rules only illustrate structure and require rule-test verification on the actual tool version**; they must not be assumed to work out of the box.

## 16. Semgrep taint rule: request input into SQL source argument

An **illustrative** example of Semgrep taint mode in Python:

```yaml
rules:
  - id: python-request-to-sql-source
    languages: [python]
    severity: ERROR
    message: >
      Request-controlled data reaches SQL query text.
      Bind scalar values and allowlist dynamic identifiers.
    mode: taint
    pattern-sources:
      - pattern: request.args[$KEY]
      - pattern: request.form[$KEY]
    pattern-sinks:
      - patterns:
          - pattern: $CUR.execute($SQL, ...)
          - focus-metavariable: $SQL
```

Explanation:

- Sources only illustrate Flask-like access; sources for the real framework must be added.
- The sink tries to focus on the **SQL source parameter**, not the bound-value tuple.
- The rule may miss `executemany`, wrappers, ORM raw queries, or request handlers that do not use a variable named `request`.
- If query text is selected via a server-owned mapping, the rule may over-report if the model does not recognize the barrier.
- Whether the matcher/taint engine supports constructs and interprocedural coverage **depends on version, engine/edition, and code shape**.
- `ruleid`/`ok` tests, positive/negative fixtures, or an equivalent mechanism are required before enabling in production.

Do not copy this example and claim the scanner covers "SQL injection across the entire system".

## 17. Framework source models must have a clear contract

A Python Flask application may use:

```python
request.args.get("q")
request.form.get("q")
request.json
request.get_json()
```

FastAPI can receive typed parameters/Body models via function signatures. Django uses `request.GET`, `request.POST`, `request.body`. Node/Express uses `req.query`, `req.params`, `req.body`; Spring MVC uses `@RequestParam`, `@RequestBody`.

No single pattern named `request` covers everything.

Must review:

- Route/method mapping.
- Framework input objects.
- Custom deserializers/middleware.
- DTO transformations.
- Request aliasing.
- Event/queue sources.
- Direct service calls that do not go through a controller.

**Taint sources are modeled by API semantics**, not merely by incidental variable names.

## 18. Parameterization: safe cases must pass negative tests

```python
user_name = request.args["name"]

cursor.execute(
    "SELECT id FROM users WHERE name = %s",
    (user_name,)
)
```

A rule that only reports when user text becomes the **first query-text argument** should not flag this case just because `user_name` appears in the call.

However, the rule must report if:

```python
user_name = request.args["name"]
query = "SELECT id FROM users WHERE name = '" + user_name + "'"
cursor.execute(query)
```

Test both in the same corpus to prevent the rule from becoming a "flag every database call" alert. To verify SQL injection in a real app, adding a `tenant_id` bind must not be considered sufficient; per-resource authorization must also be verified.

## 19. Dynamic SQL identifiers are a separate rule

SQL placeholders usually bind **values**, not arbitrary identifiers such as table/column names, nor clauses like `ORDER BY created_at DESC`.

Wrong:

```typescript
const sql =
  "SELECT id FROM orders ORDER BY " + req.query.sort;
```

Right direction:

```typescript
const sortMap = {
  created_desc: "created_at DESC",
  amount_desc: "amount DESC"
} as const;

function selectedSort(raw: unknown): string {
  if (typeof raw !== "string" ||
      !Object.prototype.hasOwnProperty.call(sortMap, raw)) {
    throw new Error("invalid sort");
  }

  return sortMap[raw as keyof typeof sortMap];
}
```

A rule can search for string interpolation in SQL identifier positions or paths from a query field into a raw fragment builder; negative cases are needed for trusted mappings. A generic `escapeSQL(raw)` sanitizer does not prove dynamic identifiers are safe.

## 20. Stored procedures and query DSLs also have sinks

A stored procedure call may use binds:

```python
cursor.execute("CALL search_users(%s)", (name,))
```

yet the internal procedure builds dynamic SQL from `name`. SAST inspecting only Python will not see the source inside a PL/pgSQL or T-SQL stored procedure.

Similarly:

- ORM HQL/JPQL native query strings.
- Mongo-like filter object operators.
- Elastic/OpenSearch query DSL.
- Dynamic SQL in migrations/jobs.
- Search APIs accepting raw expression strings.

It is necessary to model **multiple languages, driver boundaries, and custom query wrappers**; if the analyzer is not cross-language, document the coverage gap and supplement with DB-side review/testing.

## 21. NoSQL: object structure can also be executable query syntax

Wrong:

```javascript
const filter = req.body.filter;
return collection.find(filter).toArray();
```

Right direction:

```javascript
const dto = validateSearchBody(req.body);

const filter = {
  tenantId: req.auth.tenantId,
  status: dto.status
};

return collection.find(filter).limit(100).toArray();
```

SAST rules must distinguish:

- Raw request object/`spread` into query object.
- Server-owned query object with scalar bound fields.
- Unexpected operators and nested objects.
- Dynamic field names and query modifiers.
- Schema validators reject unknown fields/types, but do not replace resource authorization.
- Validated DTO ignored when the handler uses the raw body again.

A rule that only searches for `$ne` or `$where` in strings will miss **operator injection via object structure**.

## 22. OS command: shell source and argv semantics

```python
# Injection-prone when user controls command source.
subprocess.run("tool " + input_text, shell=True)

# Better for shell parsing, but CLI operands must still be checked.
subprocess.run(
    ["/usr/bin/tool", "--", approved_path],
    check=True,
    timeout=10
)
```

A rule can:

- Catch user-controlled strings passed into shell command APIs.
- Catch `shell=True` as an anti-pattern worth reviewing.
- Catch dynamic executable paths.
- Catch untrusted flags in argv if the library/model understands the CLI contract.
- Identify un-allowlisted path option parsers.
- Suggest subprocess without shell and constrained privileges.

`--` only works if the tool supports an option terminator; do not configure it as a universal sanitizer for every command. Non-root/no-network runtime reduces blast radius, **but does not solve source-to-shell construction**.

## 23. LDAP/XPath: grammar-appropriate escaping

A dangerous XPath source:

```python
expr = "/directory/user[@name='" + name + "']"
nodes = root.xpath(expr)
```

Can be replaced with a fixed expression + variable binding if the engine supports it:

```python
from lxml import etree

FIND = etree.XPath(
    "/directory/user[@tenant=$tenant and @name=$name]"
)
nodes = FIND(root, tenant=trusted_tenant, name=name)
```

SAST rules should model:

- Untrusted value → XPath expression source.
- XML content → XPath query helper.
- User input becoming dynamic path/attribute/function names.
- Safe variable binding/allowlisted expressions.
- LDAP filter building and escaping suited to LDAP grammar.
- Separate query scope/authorization.

Do not treat HTML escaping or URL encoding as a generic sanitizer for LDAP/XPath. XML parser XXE/DTD is a **different boundary** and requires separate rule/config checks.

## 24. Template injection: template source or template data?

Wrong if user text influences template **source**:

```python
template = env.from_string("Hello " + display_name)
return template.render()
```

Better:

```python
template = env.from_string("Hello {{ name }}")
return template.render(name=display_name)
```

Rules should distinguish:

- Untrusted strings passed into template compilation functions.
- Constant template files/source + values in render context.
- Arbitrary template path/include/loader path.
- Custom filters/functions with dangerous privileges.
- Raw HTML output bypass or autoescape disabled.
- Domains that genuinely allow user-authored templates with sandbox/capabilities/quotas.

**Do not label `render(user_text)` as SSTI by default** if the library is rendering a trusted template and `user_text` is only a value. API semantics must be understood.

## 25. XSS rules: understanding HTML, JavaScript, and DOM contexts

A rule searching for `innerHTML` can detect anti-patterns:

```javascript
const display = apiResponse.displayName;
node.innerHTML = display;
```

However:

- `innerHTML` with a server-controlled constant is not automatically user-controlled XSS.
- `textContent` is used to safely insert plain text into the DOM.
- Rich HTML requires an appropriate sanitizer with a clear policy and output contract.
- Template autoescape only applies in contexts the engine supports.
- CSS, URL, inline JavaScript, and HTML attributes have different escaping/allowlists.
- `dangerouslySetInnerHTML` is usually worth reviewing, but requires a taint source.
- HTML from an API may pass through storage/cache before reaching the sink.
- DOM `location`/URL navigation can create URL injection/open redirect independent of HTML markup.

A minimal rule **directly flags raw HTML sinks**; a more refined taint rule only reports when untrusted content influences HTML source after transforms.

## 26. Browser/client-side source model

Client-side sources can include:

- `window.location.search`, `hash`, `pathname`.
- DOM input values.
- `postMessage` events from untrusted origins.
- Responses from third-party APIs.
- `localStorage`/`sessionStorage` that can be written by JavaScript on the origin.
- Service worker messages and cached content.
- Query params from a framework router.
- Untrusted document/markdown contents.

Sinks:

```javascript
element.innerHTML = value;
element.insertAdjacentHTML("beforeend", value);
new Function(value); // source execution
eval(value);         // source execution
```

Distinguish taint sources from API responses that may contain stored user content vs trusted server-generated constants. SAST does not directly observe browser runtime, CSP, or event origin policy, so some paths must be verified with browser integration/DOM tests.

## 27. Output encoding is a context-specific barrier

Example for the same `value`:

```text
JSON API response:
  use JSON serializer

HTML text:
  use text node or HTML text encoding

HTML attribute:
  use quoted attribute binding + correct encoding

URL href:
  require scheme/origin policy in addition to attribute handling

JavaScript source:
  avoid interpolating untrusted strings into script source

CSS:
  avoid arbitrary user CSS tokens; validate property/value schema
```

Do not declare `html.escape(value)` as a sanitizer for **all** DOM sinks. A transformation may be safe in one context yet carry data into a new context after decoding/templating.

Rules must clearly note the **sink context**; a generic name `escape` is a signal to review, not sufficient to suppress.

## 28. HTTP header, CRLF, and email header injection

Header values have their own grammar; CR/LF characters can alter boundaries if the API permits raw interpolation.

Example:

```python
# Anti-pattern: manually building raw protocol lines from untrusted text.
raw_header = "X-File-Name: " + filename + "\r\n"
```

A rule searches for:

- Concatenation into raw HTTP response header text.
- Untrusted input into APIs that do not reject control characters.
- Dynamic `Location`/redirect targets without a URL policy.
- Email `To`/`Subject`/`Reply-To` concatenating raw header lines.
- Dynamic `Content-Disposition` filename through an unsafe serializer.
- Audit headers derived from user input becoming trusted identity.

Structured framework/email header APIs should be used **and** per-field semantics checked. A rule that only rejects `\n` in `filename` still does not protect against path traversal or URL redirect targets.

## 29. CSV/formula injection must not be equated with CSV quoting

An export has a cell:

```text
user-supplied display name
   → CSV serializer
   → spreadsheet application
```

CSV quoting protects delimiters/line breaks per CSV grammar, **and does not necessarily prevent a spreadsheet from interpreting a cell as a formula**.

Useful rules:

- Trace untrusted strings into CSV/spreadsheet export cells.
- Check export policy for formula-like values.
- Distinguish plain machine-consumed CSV from spreadsheet-targeted CSV.
- Do not put user input into formula/format specifications outside an allowlist.
- Do not silently alter data if the contract requires the original value; use a documented safe export representation.

SAST often cannot determine the target spreadsheet policy. Report findings as **needs review**, accompanied by an integration test opening the file in a suitable test environment when truly needed.

## 30. Path traversal, filenames, and archive extraction

Code paths worth noting:

```python
path = upload_root / request.form["filename"]
with open(path, "wb") as out:
    ...
```

May require:

- Server-generated object keys instead of client filenames.
- OS-path handling and containment.
- Symlink/TOCTOU-aware APIs.
- Windows drive/UNC/reparse-point semantics.
- Archive entry paths, symlinks, and extraction roots.
- Permission checks before/at file handle acquisition.
- Separate download headers/HTML output encoding.

A `request.field → open(path)` rule will report many valid paths. **Approved resource ID mapping** and runtime path policies must be modeled. A filename validated for length/extension does not automatically ensure the file handle stays within the allowed directory.

## 31. URL fetch and SSRF: network sink

```python
url = request.json["url"]
response = http_client.get(url)
```

Rules should ask:

- Can data control scheme, host, port, path, redirects?
- Is there strict URL parsing?
- Are there allowlisted origins?
- Are DNS/IP and redirects revalidated?
- Does the HTTP client have default system proxy/credentials?
- Is there a network egress policy restricting access?
- Are there response-size/time/cancellation limits?
- Is there a direct fetch using the raw URL on an error path?

A `urlparse` call is not automatically a sanitizer, because a parser **only interprets URL structure** without verifying the destination. A hostname allowlist also requires checking the actual resolved connection and redirect behavior.

SAST can identify **untrusted URL reaches outbound fetch**, while proving egress restrictions usually requires config/integration tests.

## 32. Deserialization and unsafe evaluation

Sinks:

- Python `pickle.loads` on untrusted bytes.
- Unsafe YAML/object loaders per library.
- Dynamic Java/.NET polymorphic type metadata.
- Deserialization hooks creating objects with side effects.
- `eval` or code execution from data.
- Template/string evaluation as source compilation.

Rules must examine:

- Do bytes come from network, DB-stored user content, queue, or a trusted local artifact?
- Loader version/config and allowed types.
- What capabilities do hooks/resolvers/constructors have?
- Size/depth/node/CPU limits.
- Error fallback to an unsafe loader?
- Are there file/network/DB side effects before validation?
- Does language/tool output enter `eval`?

**Do not label every JSON parser call as "unsafe deserialization"**. Typed JSON with resource budgets differs from arbitrary object construction.

## 33. XML/XXE is both a parser configuration rule and a dataflow rule

XML parsers have privileges for:

- DTD/DOCTYPE handling.
- External entity resolution.
- External schema/URI resolvers.
- XInclude/XSLT imports.
- Entity expansion.
- File/network resource access.

A rule can search for unsafe XML parser flags, but:

1. Configuration must apply to the actual parser instance.
2. A hardened parser at the API does not protect a worker re-parsing raw XML with another library.
3. Blocking XML DTD does not mean XPath expressions use variable binding.
4. XXE itself is not SQL injection, even though it may lead to data leak/SSRF.
5. Libraries vary in behavior by version/provider, requiring runtime tests.
6. Quotas are needed for decoded bytes, depth, nodes, entities, and time.

Separate rules should exist for `untrusted XML → unsafe parser` and `untrusted text → XPath expression source`.

## 34. Prompt injection: what SAST detects and what it does not

Prompt injection occurs when less-trusted documents/emails/webpages/tool outputs are interpreted as authoritative instructions. This is an **authority/data boundary issue**, not identical to SQL parser injection.

SAST can prioritize:

- LLM output/trusted-looking text passed into a privileged tool API.
- Tool executor lacking a verified user/action/resource guard.
- Raw tool arguments becoming an OS command, SQL query, or URL fetch.
- Retrieved document text concatenated into a higher-privilege instruction role in app code.
- Sensitive API credentials placed into context unnecessarily.
- Dangerous tool capabilities granted to a read-only workflow.

However, SAST **cannot prove** a model will obey a specific instruction injection on every run; dynamic evaluation, model/tool instrumentation, and policy tests are required.

Rules should describe a **missing authorization boundary or dangerous dataflow**, rather than flagging every prompt string as a vulnerability.

## 35. Tool executor: a single sink with many consequences

Tool calls can:

- Send email.
- Export/delete data.
- Create invoices.
- Read files.
- Call external APIs.
- Spawn processes.
- Run queries.
- Deploy or alter cloud config.

SAST should define:

```text
Untrusted content / model-proposed arguments
  → typed tool schema
  → verified principal
  → action/resource/destination policy
  → bounded execution
```

If code takes a shortcut:

```typescript
await tools.execute(modelResponse.toolName, modelResponse.args);
```

without an authorization guard, that is a **review point**. Model `toolName`/`args` must not be assumed to be grants. A rule detecting a missing guard via patterns may have false positives when the guard resides inside `tools.execute`; review of the implementation, interprocedural model, and integration tests are required.

## 36. Sanitizer modeling: evidence, not names

A function:

```python
def sanitize(value):
    return value.replace("'", "")
```

cannot be treated as a general sanitizer for SQL, HTML, shell, XPath, or URL.

Conversely:

```python
cursor.execute("SELECT ... WHERE id=%s", (value,))
```

does not necessarily have a sanitizer function; **safe API structure** is the safeguard.

Strategy:

- Model query-bound values as safe **at the SQL query-source sink**.
- Model allowlisted enum→constant mapping for dynamic identifier fragments.
- Model HTML text-safe DOM APIs and context-safe output encoding separately.
- Model trusted template sources and data binding.
- Model validated URL origins while preserving taint for redirect/network execution if evidence is lacking.
- Model explicit authorization guards separately from taint sanitizers.

Every sanitizer annotation needs an owner, applicability conditions, and regression tests. Do not suppress because a function is named `cleanInput`.

## 37. Taint propagation through data structures

Data can pass through:

```typescript
const dto = parseBody(req.body);
const options = { ...dto, limit: 100 };
const task = { params: options };
queue.publish(task);
```

Questions:

- Does spread carry along unknown/raw properties?
- Does `parseBody` return a new typed object or retain references to the raw body?
- Does the taint engine distinguish field-sensitive propagation?
- Are tuple/array indices tracked separately?
- Do mutations/copy-on-write drop or change aliases?
- Does JSON stringify/parse in the worker preserve provenance?
- When the queue payload is consumed in another service, can the analyzer trace across the boundary?

A field-insensitive rule may over-report `dto.safeField` if another field is tainted. A rule that does not track nested properties may miss a raw operator object inside `filter`.

## 38. Interprocedural data flow across helpers and repositories

```typescript
function route(req) {
  const filter = req.query.q;
  return searchService(filter);
}

function searchService(filter) {
  return repository.query(filter);
}

function query(filter) {
  return db.raw("SELECT ... WHERE title = '" + filter + "'");
}
```

If an analyzer only performs intraprocedural analysis, it may miss sources and sinks that are not in the same function.

Needed:

- Function summaries for internal APIs.
- Call graph and receiver types.
- Overloads/generics/dynamic dispatch.
- Async/await and promise chains.
- Callbacks/closures.
- Object fields and method return values.
- Wrapped sources.
- Query builders and safe adapters.

Do not write "SAST found nothing, therefore it is safe"; **the call-graph depth and data supported by the engine** must be stated in the coverage statement.

## 39. Inter-service and cross-language flows

A flow:

```text
Node API req.body
   → serialize JSON
   → Kafka event
   → Java worker
   → build LDAP filter
```

A TS scanner may see the enqueue but not follow the Java worker; a Java scanner may view the message content as an unknown source without proving who wrote it.

Practical solution:

1. Model message fields at the consumer as sources with lower-trust provenance.
2. Scan each repository/language according to sink semantics.
3. Use schema contracts and event ownership.
4. Review producer/consumer code together when APIs change.
5. Maintain contract/integration tests for JSON→message→query.
6. Do not let consumers trust raw tenant/actor fields from messages.
7. Maintain authenticated producers, versioning/expiry, and per-resource authorization.
8. Explicitly document the **cross-language gap** in scan reports.

Do not assume a SAST engine automatically tracks data across brokers/APIs without explicit modeling.

## 40. Second-order injection from stored data

A user string may be stored safely using a SQL bound parameter:

```text
User input
  → prepared SQL write
  → database storage
  → nightly export/worker
  → template/HTML/CSV/SQL query source
```

The source on the read path is still **stored untrusted content**. Rules should:

- Model DB read fields with user-generated provenance as taint sources where appropriate.
- Model queue/file imports.
- Track to output contexts: CSV formula, HTML, template, URL, query builder.
- Distinguish administratively managed trusted configuration rows from user-owned text, without assuming all DB content is clean.
- Test data stored **before rule deployment**.

Enabling SAST only on request handlers is insufficient for background workers and admin dashboards.

## 41. Encodings and canonicalization in dataflow

A source can go through:

```text
%252F
   → percent decode
%2F
   → percent decode again
/
```

Or HTML entities, Unicode normalization, Base64, and ZIP/compression.

Rules can go wrong if they:

- Treat encode/base64 as a sanitizer.
- Drop taint after JSON serialization.
- Drop taint when passing through a URL parser.
- Fail to model double decoding downstream.
- Do not know identity normalization before auth differs from after use.
- Fail to model stored normalized vs raw aliases.

**Encoding is a representation transform, not proof of a trusted value.** It should only be considered safe when a **bounded trusted mapping** or context-specific safe API keeps data out of grammar positions.

## 42. Error/fallback paths are high-priority targets

```javascript
try {
  return await safeQuery(dto);
} catch {
  return await rawQuery(req.body.filter);
}
```

If a rule only reads the happy path, it will miss critical bugs. Must model:

- Catch/except/finally.
- Retry handlers.
- Legacy compatibility flags.
- Fallback serializer/parser.
- Policy timeout/indeterminate.
- Default query on invalid filter.
- Open redirect fallback.
- Unsafe template rendering when sanitizer errors.
- Shell invocation when a safe library fails.

**SAST findings in error branches still require reachability analysis**, because some catch blocks cannot run with less-trusted input; however, they should not be ignored just because they are labeled "fallback".

## 43. Authorization is not a universal sanitizer

Example:

```python
if user.can_search:
    query = "SELECT * FROM users WHERE name='" + name + "'"
    cursor.execute(query)
```

A user having permission to **search** does not mean they are allowed to alter SQL syntax or read every tenant.

Similarly:

- An authenticated user does not have permission to read arbitrary file paths.
- A signed webhook does not automatically grant permission to query admin DBs.
- A policy permitting resource X does not permit using resource Y.
- A service account having DB connectivity does not mean the end actor is authorized to export data.
- Prompt/model claims are not a verified principal.

SAST needs to model **missing/incorrect authz** separately; do not treat `authenticate()` as a sanitizer for source taint. An injection finding can still be risky after the actor is authenticated.

## 44. Control-flow guards: allowlists vs general regexes

Compare:

```python
# Positive allowlist for dynamic SQL fragment selection.
SORT_SQL = {
    "recent": "created_at DESC",
    "oldest": "created_at ASC",
}
if sort_key not in SORT_SQL:
    raise ValueError("bad sort")
fragment = SORT_SQL[sort_key]
```

with:

```python
if re.match(r"^[a-zA-Z_]+$", sort_key):
    fragment = sort_key
```

In the first case, `fragment` is a **server-owned constant**. The second case lets the caller choose an arbitrary identifier matching a regex; it might not cause SQL syntax breakout yet still allow selecting a column outside business policy, and a rule must distinguish the two.

If the same value is used in another sink (e.g., file path), the sort-key allowlist is irrelevant. **SAST barrier semantics must be tied to the exact post-mapping value and grammar position**.

## 45. Rules for mass assignment and NoSQL injection

A common bug:

```typescript
const dto = SearchSchema.parse(req.body);
return collection.find({ ...req.body.filter }).toArray();
```

Or:

```typescript
Object.assign(userEntity, req.body);
await repository.save(userEntity);
```

Rules can separate:

- User-controlled object → NoSQL query object/operator tree.
- User-controlled object → privileged persistence entity fields.
- Validated DTO ignored / raw body alias used.
- Dynamic field name into query/projection/sort.
- Untrusted object spread into a request to a privileged SDK.

**Mass assignment is not identical to injection**, but shares the same trust-boundary pattern: client data becomes unauthorized **control structure/field authorization**.

## 46. Custom wrappers require keeping rules updated

An application has:

```typescript
function searchDatabase(query: QueryText) {
  return db.raw(query);
}
```

If SAST only recognizes `db.raw` at the sink, it might report at the helper without pointing to the caller source, or miss it through typed aliases.

Actions:

1. Attach a sink summary to `searchDatabase`.
2. Attach a safe wrapper summary if the wrapper accepts data values and builds a trusted query AST.
3. Review wrapper source on every refactor.
4. Check generic types/overloads.
5. Avoid whitelisting an entire wrapper just because of a `SafeQuery` annotation.
6. Have positive tests passing a tainted query from controller through the wrapper.
7. Have negative tests using constant query + bound parameters.
8. Differentiate test results by engine version.

**A new wrapper is an extension of SAST modeling**, not a reason to disable alerts for the whole file.

## 47. Multiple sinks for a single value

A `displayName` can go to:

```text
Request -> DB bound write
        -> JSON response
        -> Admin HTML
        -> CSV export
        -> Email subject
        -> Audit log
```

All consumers have different sink semantics:

- Good DB binding does not protect against stored XSS.
- Good JSON serialization does not protect HTML rendering.
- CSV quoting does not protect against formula execution.
- Email header APIs and CR/LF have separate policies.
- Log formatting/PII has a separate policy.

An analyzer scanning only one package may not know data was stored and reused in another package. **SAST rule packs should be paired with a data-flow inventory and integration tests** for critical sinks.

## 48. CodeQL: modeling data-flow with semantic queries

CodeQL can query ASTs and semantic/data-flow relationships depending on the language and library version. Query design mindset:

```text
Define isSource(node):
  request-controlled input in supported framework

Define isSink(node):
  SQL query-source argument, not bound-value tuple

Define barriers/context:
  server-owned constant query templates
  with values kept as driver bindings

Find:
  source ---taint flow---> sink

Report:
  origin, sink, path and remediation
```

This is **pseudocode**, not a compilable CodeQL query. Real queries must use the exact imports/data-flow APIs of Python, Java, JavaScript/TypeScript, or C# for the pinned version.

Advantages: queries APIs by AST/type, describes cross-function paths, and supports custom models. Limitations: dynamic dispatch, reflection, generated code, missing dependencies, and service boundaries.

**A CodeQL path query shows a flow worth reviewing, not proof that an exploit has occurred.**

## 49. Reading a path trace properly

A trace:

```text
request.query.filter
  → parseFilter
  → service.search
  → repository.buildRawQuery
  → db.execute
```

Reviewer checks:

1. Does the source have attacker control?
2. Does `parseFilter` only validate length or map the value to a trusted constant?
3. Does `buildRawQuery` construct SQL source or pass bind parameters?
4. Is there a reachable branch/fallback path?
5. Do framework routing and deployment expose the call path?
6. Are authz and tenant scoping independent of query safety?
7. What privileges does the DB runtime role hold?
8. Is there a safe local test reproducing the violated invariant?

A trace may be incomplete if the engine cannot see another wrapper or source. **Do not just read the two endpoints of the arrow and skip intermediate transforms**.

## 50. Rule metadata must be clear and stable

| Field | Meaning |
|---|---|
| ID | Stable identifier for the rule |
| Name/title | Injection family and language |
| Message | Source→sink, cause, remediation |
| Severity | Default priority level |
| Confidence | Reliability of the model |
| Languages/frameworks | Supported version scope |
| Sources | APIs and provenance to taint |
| Sinks | API/argument position to check |
| Sanitizers/barriers | Context-exact safe mechanisms |
| CWE/OWASP mapping | Reference metadata |
| Owner | Person updating rule and triaging |
| Tests | Positive/negative fixtures |
| Version | Engine compatibility and rule pack version |
| Known limitations | Cross-language, reflection, wrappers... |

A good message says "HTTP input influences SQL source in repository X; bind values and allowlist identifiers" instead of "dangerous code found".

## 51. Rule IDs and version management

Example naming convention:

```text
sec.injection.python.sql.request-to-query-source
sec.injection.js.nosql.raw-operator-object
sec.injection.python.shell.untrusted-command
sec.injection.web.dom.untrusted-html-source
sec.injection.ai.tool.unchecked-proposal
```

When changing source/sink/sanitizer semantics:

- Maintain a changelog.
- Update fixtures.
- Evaluate new/lost findings.
- Check CI gates and baselines.
- Audit suppressions that may become invalid.
- Document engine/parser compatibility.
- Attach owner and release notes.
- Keep IDs stable when the underlying meaning has not changed.

Do not change an ID merely to wipe old findings or make CI green.

## 52. Test corpus: true positives and true negatives

A SQL taint rule should have:

| Case | Expected | Invariant |
|---|---|---|
| Request string concatenated into SQL source | Report | Data→grammar |
| Request string in f-string query | Report | Data→grammar |
| Request→helper→raw SQL | Report if model supports | Interprocedural |
| Request as bound parameter | No report | Data stays value |
| Constant SQL query | No report | No untrusted source |
| Sort key via enum→trusted constant | No report | Server-owned fragment |
| Raw dynamic identifier | Report | Caller controls identifier |
| SQL concat in constant test fixture | Not necessarily report | Reachability/trust |
| HTML-escaped input then SQL concat | Report | Wrong sanitizer context |
| Stored user content into worker raw query | Report when source modeled | Second-order |

Maintain **genuinely vulnerable fixtures and fixed fixtures** for each critical rule. Do not change expected labels to please the engine without fixing the model.

## 53. Semgrep-style rule test annotations

For the example rule `python-request-to-sql-source`, a test fixture can use:

```python
def unsafe(request, cursor):
    name = request.args["name"]
    # ruleid: python-request-to-sql-source
    cursor.execute("SELECT id FROM users WHERE name='" + name + "'")

def safe(request, cursor):
    name = request.args["name"]
    # ok: python-request-to-sql-source
    cursor.execute(
        "SELECT id FROM users WHERE name=%s",
        (name,)
    )
```

In a rule-test runner, annotation placement and syntax must be verified on the actual tool version. If the rule reports `safe`, it may have attached the sink to all of `execute(...)` rather than the query text.

Additional tests:

- Input from `request.form`.
- Aliased request variables.
- Function wrappers.
- Dynamic sort identifiers.
- Query generators that do not bind.
- Context-specific safe mappings.

This is a **Markdown example**, not evidence that rule tests were executed on a repo.

## 54. Rule testing is a real build stage

Workflow:

```text
Parse rule syntax
   → lint metadata
   → run positive/negative fixtures
   → run known vulnerability regression corpus
   → scan representative code
   → triage false positives/false negatives
   → approve rule version and ownership
   → enable on CI
```

Technical failures:

- Invalid YAML syntax or unparseable matcher pattern.
- Source pattern fails to match real framework inputs.
- Sink model confuses SQL query source and bindings.
- Sanitizer declared too broadly.
- Taint flow lost across alias/callback.
- Tool upgrade changes matcher behavior.
- Scan exclusions drop important packages.
- Result parser misreads an error as "zero findings".

A rule should fail CI in the **rule repository** when its own tests fail.

## 55. Precision/recall and ground truth

On a labeled corpus:

- TP: correctly reported per invariant.
- FP: reported without violating the invariant.
- FN: missed a real case.
- TN: did not report a safe case.

\[
\mathrm{Precision} = \frac{TP}{TP+FP}, \qquad
\mathrm{Recall} = \frac{TP}{TP+FN}
\]

High precision reduces reviewer noise. High recall reduces misses. Both depend on the corpus, frameworks, versions, and data-flow model.

**Do not infer real-world precision/recall from a few easy examples chosen by the rule author.** Measure on a benchmark with positive/negative cases and an independently reviewed sample repository.

## 56. False-positive triage before suppression

Causes:

- Constant mapping treated as tainted.
- Unmodeled typed safe API wrapper.
- No real untrusted source.
- Framework route unreachable, unknown to analyzer.
- Pattern matches test/generated code.
- Source present in data argument, not query source.
- Good context-appropriate sanitizer unknown to rule.

Handling steps:

1. Read the full path.
2. Verify actual source/grammar/sink.
3. Check exact API semantics and runtime contract.
4. Write a negative regression fixture.
5. Update the model if possible.
6. Suppress narrowly with rationale/owner/expiry if still needed.
7. Do not suppress an entire production directory for one false finding.

Do not use "WAF present/authenticated" to suppress **unsafe SQL source construction** if input still affects query grammar.

## 57. False-negative analysis: generating variants to prevent misses

Variants:

- Values via closure, async/await, or promise.
- Calls via helper/repository wrapper.
- Sources in DB/queue instead of HTTP.
- Raw SQL in stored procedures.
- Taint across object spread/nested properties.
- Encoding/decoding, aliasing, or string builders.
- Sink in another file/module.
- New parser/overload APIs.
- Error fallbacks using raw queries.
- Source and sink in different languages.

**Mutation testing** can be used on test fixtures: deliberately replace a bind parameter with interpolation, `textContent` with `innerHTML`, trusted template data with template source, then verify the corresponding rule detects it.

Do not put mutant code into production software.

## 58. Mutation testing for SAST rules

A controlled mutant list:

1. SQL bind → f-string/concat.
2. Sort enum→constant mapping → raw identifier.
3. Nested JSON scalar → raw NoSQL query object.
4. Fixed executable argv → shell string from user.
5. XPath variable binding → expression concatenation.
6. Trusted template source → user-constructed source.
7. DOM text API → HTML parser sink.
8. Strict header API → raw CR/LF header line assembly.
9. CSV cell policy → raw user cell.
10. Approved URL → unvalidated redirects.
11. Tool broker guard → direct model tool execution.
12. Validator reject → catch fallback raw value.

Each mutant has an expected detection/coverage note. **A rule that does not support a given language/shape must document the limitation, not silently PASS.**

## 59. Differential testing across rule/engine versions

When upgrading the engine:

- Compare finding counts and identity/path fingerprints.
- Compare source/sink spans, not just line numbers.
- Compare severity/confidence and messages.
- Check old fixtures and known bugs.
- Check helper aliases and nested object flows.
- Measure runtime/memory/parser errors.
- Check skipped files/exclusions.
- Distinguish new code vulnerabilities from rule coverage changes.
- Check whether suppressions remain valid.

Equal finding counts do not prove equivalent detection. An upgrade can **lose critical alerts while adding many others**.

## 60. Baselines help rollout, not erase findings

A baseline can hold legacy findings at the time a rule is enabled.

Requirements:

- Tag scan commit, rule pack version, and timestamp.
- Assign owner/priority for legacy findings.
- New PRs must not add untriaged high-confidence findings.
- Re-review when code changes make a path more reachable.
- Do not ignore the entire repository just to merge.
- Maintain a burn-down plan with reasonable deadlines.
- When rule coverage expands, review new findings even if code did not change.
- Preserve history of suppressions and risk acceptances.

**A baseline marks known security debt; it does not turn that debt into safe code.**

## 61. Suppressions need narrow scope and evidence

A valid suppression may be due to:

- A trusted server-owned constant misclassified as tainted by the analyzer.
- A library API verified safe but not yet modeled.
- Equivalent generated code already scanned at source.
- Unreachable code proven by architecture and tests.

Must record:

- Rule ID.
- Specific code snippet.
- Safety mechanism.
- Owner/reviewer.
- Re-review date/trigger.
- Link to test.
- Risk acceptance if it cannot be fixed immediately.

**Do not suppress just "to make CI green".** Every bypass/suppression is also a security change requiring audit.

## 62. CI gate: alerts need a handling policy

```mermaid
flowchart TD
  A[Commit/PR] --> B[SAST scan + custom models]
  B --> C[Coverage and parser health]
  C --> D[Normalize finding fingerprints]
  D --> E[Compare accepted baseline]
  E --> F{New findings over threshold?}
  F -- Yes --> G[Block + trace + remediation]
  F -- No --> H[Continue tests/review]
  G --> I[Triage, fix, add regression]
  I --> B
  H --> J[Release with runtime controls]
```

Distinguish:

- Scan completed and no findings.
- Scanner failed/unavailable.
- Files skipped/unsupported language.
- New finding.
- Existing finding conditionally accepted.
- Parser errors.
- Baseline fingerprint changed.

**A failed scan or missing result must never be treated as PASS.**

## 63. Pull request and full scans have different goals

PR scan:

- Focuses on fast/high-signal rules.
- Must have sufficient call graph/context to detect source/sink across different files.
- Triaged delta, not blocking solely due to out-of-scope legacy findings.
- Displays path/remediation right where reviewers work.

Full/nightly scan:

- Scans all packages and workers.
- Runs deeper rules or interprocedural models.
- Reviews cross-file paths and generated source.
- Re-evaluates baselines/suppressions.
- Checks framework/dependency upgrades.
- Correlates SAST findings with runtime/integration test signals.

**A changed-files-only scan can miss source/sink paths when an unchanged file contains half of the flow.**

## 64. Monorepo: coverage must match languages/stacks

A system may contain:

```text
frontend/    TypeScript DOM
api/         Java/Spring ORM and controllers
worker/      Python subprocess and XML parser
db/          stored procedure source
infra/       Kubernetes and cloud configuration
ai-tools/    model proposals and tool gateway
```

Inventory needs:

- Language parser support.
- Framework-specific source models.
- Build/extraction requirements.
- Generated code exclusions.
- Internal wrappers.
- Monorepo package owners.
- Cross-language contracts/queues.
- Rules per path/stack.
- Scanner versions and failed/skipped file metrics.

Java-only SAST rules **cannot conclude frontend XSS, Python shells, or tool executors are safe**.

## 65. Parallel jobs and scan completeness

When CI splits into multiple jobs:

- Each job carries engine/rule version and commit SHA.
- Scanner exit codes are handled properly.
- Required jobs must complete before allowing merge.
- Timeouts/memory kills must not turn into "zero findings".
- Finding artifacts have retention, access control, and do not leak secrets.
- Every skipped file/language produces a coverage warning.
- Infrastructure failures have bounded retries, never retrying findings until they disappear.
- Aggregate gate clearly states "complete", "partial", or "failed".
- Rule-test status is independent of code scan status.
- When a job is missing, never declare the entire pipeline PASS.

Measuring scan completeness is a prerequisite for interpreting what **zero findings** means.

## 66. Triage queue: from finding to reasoned decision

A new finding in CI should go through:

1. **Verify scan health:** engine ran successfully, source/sink code parsed.
2. **Read rule ID/message:** which invariant is suspected of being violated?
3. **Open path trace:** source, transformations, sink argument, and grammar context.
4. **Determine attacker control:** entrypoint, authentication, stored source, partner.
5. **Determine actual sink semantics:** raw query source or bound value?
6. **Check validators/barriers:** trusted constant mapping or just escaping a few characters?
7. **Check reachability:** route, feature flag, worker, exception path.
8. **Check authority:** tenant/object scope, DB role, OS/Cloud IAM/tool capabilities.
9. **Check impact:** read/write/execute, sensitive fields, side effects, cost/DoS.
10. **Classify:** confirmed construction issue, confirmed impact, potential, false positive.
11. **Fix at the right boundary:** parameterization, typed DSL, safe DOM, tool guard.
12. **Add security regression:** positive & negative tests for code and rule.
13. **Re-run scan + tests:** do not just suppress the finding.
14. **Record owner and residual risk:** unverified parts, rollout/monitoring.

A triage ticket needs enough information so the fixer **can reproduce and verify**, without requiring probe tests against out-of-scope systems.

## 67. SAST program KPIs: do not measure only total alert counts

Track:

| Metric | Meaning | Caveat when interpreting |
|---|---|---|
| New high-confidence findings | New findings against baseline | Not automatically exploited vulnerabilities |
| Rule precision on labeled corpus | Rule noise level | Corpus may not represent entire codebase |
| Recall on known bugs/mutants | Ability to catch target bugs | Does not mean absolute recall |
| Time to triage | Capacity to process findings | Do not pressure "false positive" triage for speed |
| Time to fix | Remediation effectiveness | Fixes must include regression tests |
| Scan coverage | Files/languages/packages scanned | No-data is not zero findings |
| Suppression age | Debt and risk of suppressions | Suppressions can go stale when code changes |
| Legacy baseline reduction | Reduction of prior debt | May shift due to rule/engine behavior |
| Rule-test pass rate | Health of rule set | Does not replace application tests |
| New sinks modeled | Coverage of framework wrappers | Model count alone does not equal quality |
| Reintroduced known bugs | Strength of regression guards | Must compare exact code paths |
| Runtime escape/incident data | Cross-check SAST against reality | Incomplete logs do not prove safety |

Do not reward/penalize teams based on alert counts in ways that incentivize turning rules off. The goal is **reducing data→syntax paths with real impact**.

## 68. Case study 1: SQL rule over-reporting bound parameters

### Context

A custom SAST rule initially selected every `cursor.execute(...)` containing a request field in any argument:

```python
name = request.args["name"]
cursor.execute(
    "SELECT id FROM users WHERE name = %s",
    (name,)
)
```

The rule reported `SQL injection`.

### Why is it wrong?

- `name` is only inside the bind tuple.
- The query source is constant.
- The real driver must support and use parameter binding per contract.
- The rule modeled **the whole call** as a sink without separating query source from bindings.

### Fixing the rule

- Focus the sink on the SQL query **source argument**.
- Keep the bound-value tuple as a data position per adapter API.
- Test different helper wrappers.
- Do not globally suppress `execute`.
- Include a positive case where input affects SQL source so the rule still catches real bugs.

### Lesson

A reliable injection rule must recognize **data-vs-code structure**, not punish every use of untrusted input in a query API.

## 69. Case study 2: SQL ORDER BY cannot be bound like a scalar value

### Context

A service binds `tenant_id` and `status` properly, but builds `ORDER BY` using raw HTTP sort:

```typescript
const sql =
  "SELECT id FROM orders WHERE tenant_id = $1 " +
  "ORDER BY " + req.query.sort;
await db.query(sql, [req.auth.tenantId]);
```

A rule that only looks for raw values in `WHERE` may miss dynamic identifiers.

### Finding

- Source: `req.query.sort`.
- Transform: string concatenation.
- Sink: SQL query source in `db.query`.
- Trusted part: tenant ID bind.
- Missing mechanism: server-owned identifier/sort mapping.

### Fix

```typescript
const SORT_FRAGMENTS: Record<string, string> = {
  recent: "created_at DESC",
  oldest: "created_at ASC"
};

function checkedSort(raw: unknown): string {
  if (typeof raw !== "string" ||
      !Object.prototype.hasOwnProperty.call(SORT_FRAGMENTS, raw)) {
    throw new Error("INVALID_SORT");
  }
  return SORT_FRAGMENTS[raw];
}
```

The repository may only use the return value of `checkedSort`, never reusing raw `req.query.sort`. Test unknown sort → reject before DB and valid sort → constant query structure.

**Key point:** bound values **do not** replace server-owned allowlists for SQL identifiers.

## 70. Case study 3: NoSQL injection via bypassed validated DTO

### Context

```javascript
const dto = validateSearch(req.body);
const filter = req.body.filter; // raw
return collection.find(filter).toArray();
```

The SAST rule only modeled `dto` as "validated", and did not trace the raw field `req.body.filter` to `collection.find`.

### Review/fix

- Source model must capture nested request objects.
- Sink model examines the query operator tree, not just query strings.
- Rule tracks object properties/aliases/spreads.
- Once validated, the query must use the **approved DTO**.
- Server constructs the query object from scalar fields/allowlisted operators.
- Tenant ID comes from verified principal and resource authz.
- Unknown fields/malformed values are rejected before the database.
- Negative tests confirm no query call on schema failure.

If a rule suppresses any code containing `validateSearch` in the same function, it will miss **validate A/use B**. It must prove the validation result is actually used at the sink.

## 71. Case study 4: command rule misses argument injection

### Context

A rule only checks `shell=True`, while the CLI invocation:

```python
subprocess.run(
    ["/usr/bin/tool", user_filename],
    shell=False,
    check=True
)
```

does not run through a shell, yet the executable may interpret an argument starting with `-` as an option.

### How to evaluate

- Do not call this confirmed shell injection since `shell=False`.
- Inspect the executable and real option grammar.
- Verify whether `user_filename` comes from a server-owned path mapping or raw input.
- Is there an option terminator `--` and does the tool support it?
- Can a library API be used instead of the CLI?
- Do runtime UID/filesystem/network privileges reduce blast radius?
- Test in a sandbox with filenames starting with `-` if the contract allows, without using system-sensitive targets.

### Lesson for rule authors

Maintain a **shell-source injection rule** separately from a **CLI option/operand misuse rule** with framework/tool context. Do not mark argv-array as a universal sanitizer for every command-line parser.

## 72. Case study 5: stored XSS after database read

### Context

A profile name was stored using prepared SQL. Admin UI reads JSON and does:

```javascript
adminName.innerHTML = profile.displayName;
```

Backend SQL SAST scanner may PASS even though frontend still has stored XSS exposure.

### Finding

- Frontend source can be an API response/store value containing user content.
- Sink is the HTML parser via `innerHTML`.
- Backend JSON serialization is not an HTML sanitizer.
- If UI only needs plain text, use `textContent`.
- Rich HTML must pass through a reviewed policy sanitizer.
- CSP/Trusted Types serve as defense-in-depth.
- Test real DOM with text containing special characters, not just HTTP status.

### Lesson

**Different parser contexts create multiple sequential injection boundaries.** A rule pack focused solely on SQL does not prove the whole pipeline is safe.

## 73. Case study 6: template source in a background worker

A worker receives scheduled report configuration from the database:

```python
template_text = report_config["headerTemplate"]
template = env.from_string(template_text)
output = template.render(data=report_data)
```

Must determine:

- Can `report_config` be modified by end users/partners?
- Does the business actually support template authoring?
- What functions/file/network capabilities does the engine expose?
- What DB/cloud credentials does the worker runtime hold?
- Are template includes/imports/loader paths allowlisted?
- Are there sandbox/resource quotas for user templates when needed?
- Is output HTML/email encoded appropriately for context?

An HTTP-only backend rule may miss the source because it reads from DB. A **second-order source model** or taint convention for stored templates is needed, along with a controlled template source policy.

**Do not treat database content as automatically trusted just because another service wrote it.**

## 74. Case study 7: LLM tool executor missing authorization check at final boundary

### Context

An application summarizes documents. Document text may be untrusted, and the model generates a tool call:

```typescript
await toolService.execute(
  modelReply.toolName,
  modelReply.arguments
);
```

### Design risk

If the executor does not verify principal/action/resource/destination, untrusted document content can influence privileged actions. This is an **authority-flow risk** that cannot be solved solely with forbidden keywords in prompts.

### SAST rule direction

- Identify calls to protected tool executors.
- Trace provenance of model output/tool arguments.
- Check typed schemas and trusted policy guards.
- Do not infer `system prompt` is authorization.
- Distinguish guards inside `execute` from genuinely missing guards.
- Review tool identity/network/DB permissions.
- Add integration tests with forged tool args and Indeterminate policy → no side effect.
- Dynamic LLM/tool evaluation is needed to assess model behavior.

A sensible finding is **"model-proposed action reaches tool gateway without verified authorization"**, not "prompt injection is guaranteed exploitable".

## 75. Case study 8: scanner PASSES while missing worker directory

A monorepo has:

```text
api/
worker/
frontend/
sast-config/
```

CI runs a scan on `api/**` and reports zero SQL findings. Meanwhile, `worker` consumes queue messages and builds dynamic LDAP/XPath.

### Root cause

- Scan scope does not cover `worker/**`.
- No language-specific source models for queue payloads.
- Dashboard shows **zero findings** without showing **files skipped**.
- PR gate only requires one job.
- No repository ownership for worker security rules.

### Fix

- Inventory all packages/languages.
- Start scanning `worker` with appropriate rules.
- Gate on scan health/completeness.
- Define queue messages as untrusted sources.
- Add fixtures/harness for worker query sinks.
- Separate parser errors from zero findings.
- Report "partial scan" if coverage is incomplete.

**Scan coverage is a precondition for conclusions**, not decorative metadata.

## 76. Quality finding and review comment template

Sample finding:

| Field | Content |
|---|---|
| Title | HTTP sort field reaches SQL ORDER BY source |
| Rule ID | `sec.injection.ts.sql.dynamic-order-fragment` |
| Source | `req.query.sort` |
| Transform | String interpolation |
| Sink | First SQL query-text argument |
| Context | Authenticated endpoint, tenant-scoped value binds |
| Missing control | Trusted enum-to-constant mapping |
| Risk | Query syntax caller-controlled; actual impact needs verification |
| Evidence | Code path + local rule fixture |
| Remediation | Map approved sorts, bind scalar values |
| Regression | Invalid sort no DB call; constant query source |
| Confidence | Confirmed unsafe construction |
| Limitations | DB grants/cross-tenant results not yet assessed |

A useful review comment:

> "`sort` from the request is concatenated directly into `ORDER BY` in the query source; driver bindings on `tenant_id` do not protect the identifier part. Please map the sort key to a constant fragment, pass the validated DTO to the repository, and add a test that an invalid sort does not invoke the DB. Column/tenant read permissions must also be verified per policy."

Do not write "attacker compromised the DB" if only unsafe query construction was detected.

## 77. Runbook for rolling out a new rule

1. **Threat model:** describe family, source/sink, and invariant.
2. **Research:** review API semantics and framework versions.
3. **Author:** create pattern/taint/semantic query rule.
4. **Document:** metadata, owner, severity, coverage, and limits.
5. **Unit test:** positive/negative fixtures.
6. **Mutation test:** bug variants and safe patterns.
7. **Representative scan:** run on approved sample code.
8. **Measure:** precision, missed paths, and cost.
9. **Triage:** review false positives with code owners.
10. **Fix model:** wrappers/aliases/context-specific sanitizers.
11. **Shadow mode:** observe findings if needed before gating.
12. **Version:** pin engine/rule pack, publish changelog.
13. **Gate:** block new high-confidence findings per policy.
14. **Exceptions:** narrow-scope suppressions, owner, expiry.
15. **Monitor:** false-positive rate, scan health, skipped files.
16. **Iterate:** update when frameworks/parsers/query builders change.
17. **Retro:** compare against bugs, pentests, runtime incidents.
18. **Retain:** known-bug regression corpus and ownership.

A well-deployed rule should have a clear **finding handling path**, not just drop thousands of red comments on every PR.

## 78. Common misconceptions

### "SAST PASS means there is no injection"

False. Sources/sinks, wrappers, languages, or runtime paths may be missing; scan health and coverage must be checked.

### "Searching for `execute` is enough to find SQL injection"

False. Prepared statements are the standard safe pattern, while raw query helpers may hide sinks.

### "A function named `sanitize` is enough to clear taint"

False. Sanitizers must match grammar/context and actually be applied at the sink.

### "Authentication makes input trustworthy"

False. Authenticated users can still supply injection data or access unauthorized objects.

### "A quote in a request is proof of SQL injection"

No. Normal text contains quotes too; the value must be shown to affect SQL source/query semantics.

### "ORM, JSON parser, or TypeScript types prove data is safe"

No. Raw queries, runtime typed schemas, nested operators, and per-resource authz still require review.

### "Parameter binding protects every dynamic ORDER BY"

No. Identifiers must map to server-owned fragments.

### "Ignoring a few false positives by ignoring the whole file is fine"

No, if the rule can detect real bugs at other callsites. Suppressions need narrow scope.

### "A new rule reporting more bugs means the code just got buggy"

Not necessarily; scanner coverage may have just expanded over existing code.

### "Lost findings after an upgrade means bugs were fixed"

Not necessarily; the engine/model may have changed behavior or skipped scanning files.

### "No findings when a job times out is also a PASS"

False. Failed/partial scans must be explicitly flagged.

### "SAST knows DB, Kubernetes, and tool policies just by reading code"

Usually incomplete. Runtime privileges, config, and actual side effects must be verified from other sources.

### "Prompt injection can be completely eliminated with a static string rule"

No. Model behavior is runtime; tool authorization and evaluation must be tested independently.

### "One rule fits all languages/framework versions"

No. Parsers/APIs/source/sink semantics differ; testing per stack/version is required.

## 79. Checklist for designing and operating SAST injection rules

- [ ] Rule has clear ID, owner, version, language, and goal.
- [ ] Specific threat model and security invariant exist.
- [ ] Untrusted sources are properly identified, including queue/DB stored data.
- [ ] SQL, NoSQL, shell, LDAP, XPath, template, HTML, URL, and tool sinks are categorized.
- [ ] Taint sink focuses on grammar/source argument, not confused with bind tuple.
- [ ] SQL scalar values are bound, dynamic identifiers are allowlisted.
- [ ] Nested NoSQL operator objects are not treated as scalar data.
- [ ] Shell source and CLI argument injection are distinguished.
- [ ] LDAP/XPath use context-specific builders/variables.
- [ ] Template source is separated from render values.
- [ ] HTML/DOM text and raw markup sinks are distinguished.
- [ ] Header/CSV/URL/file paths have grammar-specific rules.
- [ ] XML external entity/deserialization have separate parser/config checks.
- [ ] Tool executor has a trusted policy guard, not relying on model claims.
- [ ] Framework request APIs are modeled for the exact version, aliases, and wrappers.
- [ ] Custom source/sink helpers have regression tests.
- [ ] Generic `sanitize`/`escape` is not treated as a universal sanitizer.
- [ ] Authentication is not treated as an injection sanitizer.
- [ ] Mappings exist for second-order and inter-service sources.
- [ ] Cross-language, reflection, and dynamic dispatch gaps are documented.
- [ ] Rule syntax and matcher engine are tested on the pinned version.
- [ ] Positive fixtures exist for primary injection paths.
- [ ] Negative fixtures exist for safe APIs/constant mappings.
- [ ] Tests exist for error/fallback/async flows.
- [ ] Mutation tests or known-bug corpus exist where appropriate.
- [ ] Precision/recall are computed on a labeled corpus, not guessed from alert counts.
- [ ] False positives are triaged and used to improve the model.
- [ ] False negatives lead to added fixtures/models or documented coverage gaps.
- [ ] Rule messages provide source, sink, remediation, and context.
- [ ] Severity and confidence are not conflated.
- [ ] Baselines have version/owner/debt-reduction plan.
- [ ] Suppressions are narrow and have rationale, owner, expiry.
- [ ] CI gate distinguishes complete scan, partial scan, and tool failure.
- [ ] Required jobs block merge when mandatory scans are missing.
- [ ] PR scans have whole-program context when needed.
- [ ] Nightly/full scans cover workers/frontend/stored procedures in scope.
- [ ] Engine upgrades are differential-tested on fixtures and sample code.
- [ ] Finding artifacts do not contain secrets/PII outside policy.
- [ ] Logs/metrics do not create high-cardinality raw labels.
- [ ] Findings are linked to code owners and bug-tracking.
- [ ] Real findings are fixed at source–sink, with code/test regressions.
- [ ] Application runtime authorization and least privilege are still verified separately.
- [ ] Professional QA or production safety is never claimed solely from a technical PASS.

## 80. Summary

**SAST injection rules** are a DevSecOps mechanism to automatically recognize when untrusted data can be placed into a syntactic position or privileged action before changes are deployed. However, a rule itself **is not absolute proof** of a vulnerability or safety.

Six key principles:

1. **Write rules by source–sink and grammar context.** The goal is detecting data→query/code/HTML/tool instruction, not searching for a few quotes or function names.
2. **Model safe APIs in the right places.** SQL bindings, allowlisted identifiers, trusted templates, safe DOM, and typed DSLs use different mechanisms; generic sanitizers easily create false negatives.
3. **Follow actual paths.** Call graphs, aliases, async workers, stored data, and cross-service boundaries can cause taint to disappear from the model.
4. **Test both real bugs and safe code.** Positive/negative fixtures, mutation tests, representative scans, and precision/recall prevent rules from being too noisy or missing bugs.
5. **Integrate into CI responsibly.** Rule versions, baselines, suppressions, scan coverage, parser health, and failure modes must be governed; no-data is not PASS.
6. **Triage and fix at the right boundary.** Reviewers confirm reachability, authority, and side effects, then fix SQL binding/NoSQL DSL/template/DOM/tool guards instead of merely suppressing alerts.

An applicable SAST injection detection cycle:

```text
Threat model and invariant
   → define sources, sinks and context-sensitive barriers
   → implement versioned pattern/taint/semantic rule
   → positive/negative and mutation rule tests
   → scan with coverage/health reporting
   → triage paths and validate actual risk
   → fix source/sink or authorization design
   → retain regression tests and monitor drift
```

The ultimate goal is not having the most alerts, but **reducing execution paths where less-trusted data can become queries, commands, markup, or tool privileges**, while keeping scan results explainable, testable, and usable in daily development.
