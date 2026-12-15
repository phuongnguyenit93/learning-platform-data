# IAST data flow — tracking untrusted data at runtime to detect injection

> **Chapter:** DevSecOps  
> **Lesson:** IAST data flow  
> **Module:** SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION  
> **Scope:** Interactive Application Security Testing (IAST), instrumented runtime data flow, taint tracking, source–propagation–sanitizer–sink, testing and operations in CI/CD. Content focuses on detecting and remediating injection vulnerabilities: SQL/NoSQL, OS command, LDAP, XPath/XQuery, template, XSS, path/URL, logging, and data usage boundaries in applications with LLMs/tools.

## Learning Objectives

After this lesson, you can:

1. Explain **IAST (Interactive Application Security Testing)** and what **data flow** means in a running application.
2. Distinguish IAST from **SAST**, **DAST**, unit testing, fuzzing, code review, and **RASP**.
3. Identify **sources**, **propagators**, **validators**, **sanitizers/encoders**, **sinks**, and **trust boundaries**.
4. Interpret a taint trace from HTTP input to SQL/NoSQL, shell, HTML/DOM, LDAP/XPath, or template engines; evaluate why a data flow does or does not lead to injection.
5. Understand conceptually how IAST instruments bytecode/runtime/frameworks, without confusing it with log-only or HTTP-traffic-capture-only solutions.
6. Design **test traffic with coverage** to trigger the branches and sinks needing measurement; never assume an agent can see unexecuted code paths.
7. Distinguish evidence-backed findings from false positives/false negatives caused by sanitizer models, data-flow propagation, framework/version differences, reflection, or unsupported sinks.
8. Protect data and performance when running IAST: privacy, secrets, sampling, test tenants, agent access, overhead, build parity, and operations.
9. Integrate IAST into **DevSecOps** workflows: CI integration, triage, ownership, regression, severity, rollout, and metrics.
10. Use examples, diagrams, test harnesses, finding templates, and checklists to review a real IAST deployment.

## 1. What is IAST?

**IAST — Interactive Application Security Testing** is a method for testing application security **while the application is running and being interacted with/tested**, usually by instrumenting the runtime, framework, or libraries to observe execution flow and data reaching sensitive APIs.

In the context of injection, IAST seeks to answer:

> "Which transformations does caller-uncontrolled data pass through, and is it eventually passed to an API that may interpret it as commands, queries, or executable syntax?"

An IAST agent can capture:

- HTTP entry points or untrusted data sources.
- Function/call stacks and data propagation steps.
- String concatenation, parsing, decoding, or formatting operations affecting the value.
- Libraries/APIs generating queries, processes, HTML, templates, or URLs.
- Evidence of whether the framework uses **prepared/bound arguments**, encoders, or appropriate sanitizers.
- Relevant file/line, test transaction, and execution conditions, depending on instrumenter support.

**IAST does not necessarily generate attack data automatically.** Many IAST systems rely on test suites, browser automation, API checks, or testers generating traffic to exercise code paths; IAST observes the triggered paths.

## 2. What is "Data flow" in IAST?

**Data flow** is the journey of a value through a program:

```text
source (untrusted data)
  → variable / property / parser / helper
  → transformation or sanitizer
  → function/service/middleware
  → sink (API with sensitive semantics)
```

Example:

```text
HTTP GET /search?q=...
  → request.query["q"]
  → String(q)
  → build "SELECT ..." via string concatenation
  → db.query(fullQuery)
```

If `q` goes directly into **SQL source text**, the SQL interpreter may treat that data as part of the query syntax. If the query uses parameterized values via supported APIs, the data flow still exists, yet **there is not necessarily SQL injection at that sink**.

IAST's goal is obtaining **runtime evidence** for the path from source to sink and recognizing **whether effective context-specific protection is in place**.

## 3. Source, propagation, sanitizer, and sink

| Concept | Role | Example |
| --- | --- | --- |
| **Source** | Low-trust data ingestion point | Query params, body, headers, cookies, webhooks |
| **Taint label** | Label meaning "potentially caller-controlled" | Input from `req.query.name` |
| **Propagation** | Passing/copying/combining tainted data through code | Assignment, concat, format, collections |
| **Transformation** | Changing value or representation | URL decode, lowercase, trim, JSON parse |
| **Validation** | Enforcing type/grammar/semantic constraints | Enum allowlist, UUID parser |
| **Sanitizer/encoder** | Context-specific transform preventing data from becoming syntax | HTML text escaping, LDAP filter escaping |
| **Safe API** | Separating command structure from data | Prepared SQL, typed query builder |
| **Sink** | API interpreting values in a risky grammar/context | SQL engine, shell, DOM HTML, template compiler |
| **Trust boundary** | Boundary between data and privilege/interpretation | HTTP→SQL, document→template, model→tool |
| **IAST finding** | Risk path with evidence and conditions | Query value concatenated into SQL source |

**Not every transformation is a sanitizer.** `trim()`, `lowercase()`, `String()`, or JSON serialization does not automatically prevent SQL injection, XSS, or command injection.

## 4. General runtime IAST model

```mermaid
flowchart TD
  A[HTTP/API/Test request] --> B[App framework runtime]
  B --> C[Business code / dependencies]
  C --> D{Sensitive sink}
  D --> E[SQL / NoSQL / LDAP / XPath]
  D --> F[Process / filesystem / URL]
  D --> G[HTML / template / response]
  H[IAST instrumentation hooks] -. observes .-> B
  H -. observes .-> C
  H -. observes .-> D
  I[Taint source identification] --> H
  H --> J[Trace + policy engine]
  J --> K[Finding with evidence]
  L[CI / API tests / browser flows] --> A
  M[Privacy + sampling + access controls] --> H
```

Steps:

1. The app runs with compatible hooks/instrumentation.
2. Tests send requests and trigger routes/branches.
3. The agent identifies or tags data from untrusted sources.
4. The agent tracks propagation within the instrumented framework/runtime scope.
5. When data reaches a sink, the agent checks sink rules/context and known guards.
6. The engine generates a finding or evidence record, including route and code path if data suffices.
7. Developers triage, fix root causes, and rerun regressions.

**Seeing no findings does not prove code is safe**: the route may not have run, the agent may not observe that taint/sink type, or configuration may be wrong.

## 5. How does IAST differ from SAST, DAST, and RASP?

| Method | Primary data | Strengths | Limitations |
| --- | --- | --- | --- |
| **SAST** | Source/bytecode, static control/data-flow | Can inspect many branches without execution | May lack runtime context; false positives |
| **DAST** | External HTTP/browser interaction | Sees behavior of deployed system | Can struggle to pinpoint code lines or data propagation |
| **IAST** | Runtime-instrumented execution during tests | Tracks real source→sink; stack and framework context | Only sees triggered paths and supported hooks |
| **RASP** | Runtime security instrumentation serving live traffic | Can detect/block certain behaviors at runtime | Blocking/overhead depends on product; different goal than testing |
| **Fuzzing** | Generating input variants into parsers/APIs | Uncovers edge cases | Cannot prove exploitability without an oracle |
| **Code review** | Human architectural/semantic understanding | Catches business logic, authorization, unsupported paths | Time-consuming; depends on scope and expertise |

**IAST may share instrumentation techniques with RASP**, yet IAST primarily serves **testing/detection**, whereas RASP focuses on protection/monitoring while the app serves traffic. A product may combine both capabilities; inspect actual configuration.

## 6. IAST is not a scanner that "automatically understands all code"

There is sometimes a misconception: "Install the agent and it catches every injection." That is inaccurate because:

- Unexecuted routes are difficult for the agent to observe.
- Async callbacks/workers may sit outside agent scope.
- Hooks may be missing for custom libraries/drivers or native code.
- Data taint can be lost across serialization, reflection, native methods, subprocesses, or external service boundaries.
- An uninstrumented sink will not produce an appropriate trace.
- Rule/sanitizer models may be wrong for a framework version or context.
- A data flow looks dangerous yet is actually safe due to allowlists/types/permissions the agent does not understand.
- A data flow was never attacker-controlled yet the agent tagged too broadly.
- Simply seeing tainted input reach a sink does not mean a payload actually executed.

**IAST is a strong source of evidence, not proof of complete coverage.** Combine source review, SAST, DAST, tests, and threat modeling.

## 7. Four questions for a quality IAST finding

For any finding, ask:

1. **Source:** Which value can an external attacker/user control, and under what privilege conditions?
2. **Path:** Through which transformations and functions does the value pass to the sink?
3. **Sink:** Which interpreter receives it, and in **what exact context** (SQL value, SQL identifier, shell argv, HTML text, JS source...)?
4. **Control:** Which validation, safe API, encoding, or authorization was applied, and does it match the sink?

Only then assess:

- **Reachability:** Does the route/branch actually run in deployment?
- **Impact:** Can it alter queries, execute code, cause XSS, SSRF, or just a parser error?
- **Privilege:** Requires a special role or public?
- **Exploitability:** Is there a reproducible test with harmless synthetic data?
- **Mitigation:** Does the framework/version escape/bind properly?
- **Scope:** Single-tenant or cross-tenant, read-only or write?

**Never conclude "Critical SQLi" solely from a tainted parameter appearing in a query log.**

## 8. Common request sources in web applications

Tagged sources can include:

| Source | Example | Note |
| --- | --- | --- |
| Query | `req.query.q` | Array/object coercion varies by parser |
| Route/path params | `req.params.id` | May already be URL-decoded |
| Body JSON/form | `req.body.filter` | Nested object/operator risk |
| Cookies | `Cookie: theme=...` | Self-editable if not cryptographically protected |
| Headers | `User-Agent`, `Referer` | Fully customizable by client |
| Upload metadata | Original filename, content type | Never use filename as storage key |
| Upload content | Text/XML/CSV/ZIP/PDF | Parser, path, and stored injection |
| Webhooks | External JSON/XML | Signature verifies origin, does not turn content into policy |
| GraphQL variables | `variables.search` | Query/resolver context |
| WebSocket/SSE | Event fields | Stateful flow, multiple requests/messages |
| Environment/config | Deployment data | Separate control source, not user-tainted by default |
| Database value | Text previously saved by user | Second-order/stored injection |
| Tool/API response | HTTP body, stderr | Downstream taint/trust semantics |

Some IAST agents focus taint on **HTTP ingress**, without automatically tracking every database/external input. Review exact coverage/configuration before interpreting metrics.

## 9. Taint propagation in string operations

Example:

```javascript
const input = String(req.query.q ?? "");
const trimmed = input.trim();
const label = "Search for: " + trimmed;
```

Despite `String`, `trim`, and concatenation with constant text, untrusted data remains inside `label`.

Propagation operations to watch:

- Copy/assignment, return values.
- String concat, interpolation, formatting.
- `substring`, `split`, `join`, regex replace.
- Collections/maps/objects and destructuring.
- JSON parse/stringify, XML parsing.
- URL encoding/decoding and Unicode normalization.
- Promise/callback/async contexts.
- Templating helpers, serializers, ORM query builders.
- Conversions across bytes and character encodings.
- Queue, file, cache, or database round-trips.

**Taint tracking depends on the agent's implementation**; do not infer all of the above variants are instrumented. When support is missing, traces may break while input remains unsafe.

## 10. Sanitizers do not "erase all taint"

Depending on the goal, an encoder can make a value safe for **one specific sink**:

- An HTML text encoder protects text nodes.
- An HTML quoted-attribute encoder protects attribute values, yet URL attributes still need policy.
- A SQL bound value protects SQL **value** context, not table/column names.
- LDAP filter escaping differs from LDAP DN escaping.
- A URL encoder satisfies URI component grammar, without granting permission to fetch arbitrary URLs.
- Regex validation constrains input grammar, without automatically protecting shell/SQL.
- JSON string escaping does not guarantee safety when embedded inside HTML `<script>`.

Do not let IAST rules mark `sanitizeAll()` as "safe" for every sink.

### Contrasting sink pairs

```text
input = "<b>hello</b>"

HTML text:
  escapeHTMLText(input) -> displays text safely

JavaScript source:
  escapeHTMLText(input) -> not a JS source encoder

SQL value:
  preparedQuery("... WHERE name = ?", [input])
  -> data does not become SQL grammar
```

**Safety is proven by context and the actual API**, not by a helper's name.

## 11. Trust boundaries must be defined by business logic

A variable is not automatically untrusted just because it came from a request, nor automatically trusted just because it was fetched from a DB.

Example:

```text
request.sort = "newest"
  → validate enum
  → server map "newest" to constant SQL column "created_at"
  → build ORDER BY created_at
```

Here the identifier string is chosen from a developer-owned constant allowlist.

Conversely:

```text
DB.comment = "<untrusted text originally supplied by user>"
  → admin report
  → raw HTML concatenation
```

Even though the data comes from the DB, it is still untrusted to serve as HTML source.

IAST may not know the long-term origin of a database value if taint labels do not cross persistence boundaries. **Never treat absence of taint as proof of trust.**

## 12. Runtime evidence and source traces are not the same thing

A trace can have multiple levels of detail:

| Level | Evidence | Interpretation |
| --- | --- | --- |
| Source observed | HTTP value received from `q` | Input may have entered app |
| Tainted call observed | `db.query` receives string related to `q` | Suspicious data flow |
| Query structure observed | Raw SQL text contains user-derived fragment | Risk of SQL source injection |
| Safe binding observed | `db.execute(sql, [value])` | Value may have been safely bound |
| Policy observed | URL host allowlist/AuthZ check | Control exists; must verify semantics |
| Runtime effect observed | New DOM node, altered query, spawned process | Stronger evidence of impact |
| Protected outcome | Operation denied/safe exception | Control may have worked |

Not every IAST vendor records all levels. What matters is **triaging based on real evidence**, not filling gaps with hypotheses.

## 13. When is a finding actionable?

A finding should lead to a code fix if it has:

- Specific endpoint/source.
- Call stack or sink file/function.
- Mechanism by which data enters the interpreter.
- Missing/ineffective guard.
- Reproducer in a test environment.
- Proposed root-cause fix.
- Severity grounded in impact and privileges.
- Route/component owner.
- Regression test protecting after the fix.

An alert saying only "Untrusted input used" is insufficient to classify injection; it may be a **candidate needing investigation**, not a confirmed vulnerability.

## 14. Metrics to record when running IAST

Useful metrics:

- Number of tested routes/endpoints **with instrumentation**.
- Ratio of test cases successfully exercising target entry points.
- Number of unique sensitive sink callsites observed.
- Counts of new, reopened, fixed, and accepted-risk findings.
- Number of findings with source→sink traces and code ownership.
- Time to triage/fix, change failure rate.
- False-positive rate by rule/runtime version.
- Agent overhead (CPU, memory, latency), crash/compatibility issues.
- Number of unsupported sinks/libraries noted.
- Distribution of test contexts across AuthN/roles/tenants.
- Pass rate of regression tests before and after patches.

Do not treat **request count**, **MB of traces**, or **zero findings** as complete security coverage. Use multiple metrics and state the denominator clearly.

## 15. IAST data flow is one slice of DevSecOps

Sample pipeline:

```mermaid
flowchart LR
  A[Developer commit] --> B[Build + unit tests]
  B --> C[SAST / dependency checks]
  C --> D[Deploy instrumented staging]
  D --> E[API + integration + browser tests]
  E --> F[IAST trace / policy analysis]
  F --> G[Normalize / deduplicate / triage]
  G --> H{Release gate policy}
  H -->|Pass| I[Deploy / rollout]
  H -->|Block| J[Fix + regression]
  J --> A
  I --> K[Runtime monitoring / feedback]
  K --> A
```

IAST fits where the application **is running under controlled test traffic**. Installing an agent into a build artifact without executing tests yields very limited coverage.

## 16. SQL injection: clearly distinguishing concatenated query values vs bound parameters

For a search endpoint:

```javascript
// UNSAFE: q is used to build SQL source text.
app.get("/search", async (req, res) => {
  const q = String(req.query.q ?? "");
  const rows = await db.unsafeQuery(
    "SELECT id, name FROM items WHERE name = '" + q + "'"
  );
  res.json({ rows });
});
```

Data flow:

```text
HTTP query.q
  → String coercion
  → concatenation with SQL literal
  → db.unsafeQuery(fullStatement)
```

What IAST must recognize: **part of the SQL statement text is built from an untrusted source**.

Fix:

```javascript
app.get("/search", async (req, res) => {
  const q = String(req.query.q ?? "");
  const rows = await db.execute(
    "SELECT id, name FROM items WHERE name = ?",
    [q]
  );
  res.json({ rows });
});
```

**Placeholder syntax varies by driver** (for example PostgreSQL typically uses `$1`, MySQL/SQLite libraries differ). This example only illustrates prepared/bound values; use the real adapter's API.

### Observation in IAST

A trace "q reaches the database" **is not enough to flag a bug**. Values still reach the database in safe parameter binding. The agent must distinguish **query structure** from **bound parameters**, or the reviewer must inspect code/query telemetry.

## 17. Dynamic SQL structure: when values cannot bind identifiers

A sorting endpoint:

```javascript
const sort = String(req.query.sort ?? "recent");
const sql = "SELECT id FROM items ORDER BY " + sort;
await db.query(sql);
```

Raw user input dictates the SQL identifier/expression. A prepared statement **cannot normally bind table/column/keyword names like values**.

Using a constant mapping:

```javascript
const SORT_COLUMNS = new Map([
  ["recent", "created_at"],
  ["name", "name"]
]);

const rawSort = req.query.sort;
const key = typeof rawSort === "string" ? rawSort : "";
const column = SORT_COLUMNS.get(key) ?? "created_at";

const rows = await db.query(
  "SELECT id FROM items ORDER BY " + column
);
```

Here statement source still uses string concatenation, yet `column` comes strictly from a constant allowlist. IAST may raise an alert if the propagation model does not understand trusted constant selection, so reviewers must **read the code before concluding**.

**Judge safety by the set of values that can reach the sink**, not merely whether `+` is present.

## 18. SQL/ORM: query builders still have raw escape hatches

ORMs and query builders help with parameterization, yet many libraries expose raw APIs:

```text
repository.findByName(name)             → typically binds value
query.where("name = ?", [name])         → uses placeholder if right driver
query.orderByRaw(userSort)              → needs review
query.raw("... " + requestValue)        → needs review
```

IAST/code review questions:

- Are values placed into a bind parameter array/typed API?
- Do raw fragments accept untrusted request/body/filter config?
- Is a query template cached or generated from user-modifiable files/documents?
- Do bulk updates/deletes carry tenant/AuthZ scoping?
- Do error messages leak raw queries/bind values to HTTP/log viewers?
- Are driver wrappers/custom functions instrumented by the agent?
- Does transpiled or generated code affect source maps/stacks in findings?

**Do not treat all ORM data flows as safe**; equally, do not flag all query builder calls as SQL injection.

## 19. NoSQL injection: data objects can switch roles into operators

An API receiving a JSON body:

```javascript
// DO NOT: pass an unvalidated schema object straight into the query.
const account = await users.findOne(req.body.filter);
```

Here the tainted value is not necessarily a **string**; it can be an object with keys/operators interpreted by the query engine.

An explicit design:

```javascript
const input = req.body;
if (!input || typeof input.username !== "string") {
  return res.status(422).json({ code: "INVALID_USERNAME" });
}
if (!/^[a-z0-9_-]{1,40}$/i.test(input.username)) {
  return res.status(422).json({ code: "INVALID_USERNAME" });
}
const account = await users.findOne({
  username: input.username
});
```

### IAST data-flow nuance

The agent needs a **structural taint model** for objects and Mongo/NoSQL driver APIs; tracking only strings can miss operator/key injection. Reviewers must verify:

- Can the user control query **shape**?
- Is there a strict schema rejecting unknown fields?
- Is there a permitted set of operators/filters if dynamic search is required by business logic?
- Is object-level access scoping enforced?

Input schema and AuthZ are two distinct controls. A regex-valid username can still belong to an unauthorized account.

## 20. OS command injection: shell source vs argv arguments

A dangerous path:

```python
import subprocess

def list_files(user_pattern: str):
    # UNSAFE: concatenating data into shell command source.
    return subprocess.check_output(
        "some-tool --find " + user_pattern,
        shell=True,
        text=True,
    )
```

IAST must distinguish `shell=True`/shell command strings from typed process runners.

Good design direction:

```python
import subprocess

ALLOWED_PRESETS = {
    "recent": "--recent",
    "all": "--all",
}

def run_report(preset: str) -> str:
    flag = ALLOWED_PRESETS.get(preset)
    if flag is None:
        raise ValueError("Unsupported preset")

    result = subprocess.run(
        ["/usr/local/bin/report-tool", flag],
        shell=False,
        cwd="/srv/report-work",
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )
    return result.stdout[:2048]
```

**Note:** Executable/path in the example is an assumed environment, which must exist and be executable during integration tests. `shell=False` reduces shell injection, yet **does not automatically prevent argument injection** if argv lets users choose flags, does not prevent path traversal/TOCTOU, and does not grant permission to run the command. Hence use constant allowlists, working directories, and sandboxes.

An IAST agent must understand the process API and argument types; "taint reaches `subprocess.run`" is not automatically a bug if taint is in a filename data argument handled safely per contract.

## 21. LDAP injection: filter context and DN context differ

A flawed filter builder:

```text
(&(objectClass=person)(uid=<raw-user-input>))
```

If raw values inject into LDAP filter grammar, there is risk of altering query semantics.

IAST needs to observe:

- Does user input reach the filter source or a bound/escaped value?
- Does the API distinguish **LDAP filters** (RFC 4515) from **DNs** (RFC 4514)?
- Can users change base DN, attributes, search scope, or filter structure?
- Does escaping happen in the **right context and right order**?
- Does backend authorization/least privilege restrict searchable data?

**Never equate LDAP escaping with HTML escaping**, and do not hand-roll escaping by replacing a few characters.

An IAST product may lack hooks for specialized LDAP clients; document the limitation and add unit/integration tests for the LDAP query builder.

## 22. XPath/XQuery injection: expression source must stay separate from data

Like SQL, XPath/XQuery supports structured expressions:

```text
//user[name = <unsafe-expression-construction>]
```

If the application concatenates untrusted strings into expressions, the parser can interpret unintended syntax. Stronger approach:

- Parameter/variable binding if supported by the XPath engine.
- Fixed developer-owned expression source.
- Allowlisted path/query structures when dynamic selection is needed.
- XML parser configured against XXE.
- Reject inputs exceeding depth/size caps.
- Verify document/resource authorization after the query.

**IAST can catch data flow to expression compile/evaluate APIs**, provided it knows the specific XPath framework and whether values are bound or concatenated into source.

## 23. Template injection: data becoming template source

A risky path:

```python
# UNSAFE when raw_content is user-controlled:
template = template_engine.from_string(
    "<h2>" + raw_content + "</h2>"
)
return template.render(context)
```

If the engine compiles this source, user data can be interpreted as template syntax.

Separate source and data:

```python
# Trusted template source:
template = template_engine.get_template("preview.html")
return template.render({"content": raw_content})
```

Even then, HTML autoescape must be enabled for the right context; `|safe`/raw HTML escape hatches can still cause XSS.

IAST needs to trace:

- Does `raw_content` reach a template compile API or only context binding?
- Does the template engine have sandbox/allowlists if the app allows user-authored templates?
- Are helper functions, object capabilities, filesystem/network exposed?
- Are there equivalent bypasses like `render_template_string`/`evaluate`?
- Where is output parsed by the browser as HTML/JS/CSS?

**A safe template source does not guarantee output is properly encoded across every context.**

## 24. Reflected XSS: HTML sinks must be evaluated at the output context

Server code:

```javascript
// UNSAFE:
res.type("html").send(
  "<p>Search: " + String(req.query.q ?? "") + "</p>"
);
```

Data flow:

```text
req.query.q
  → String()
  → HTML source concatenation
  → HTTP response text/html
  → browser HTML parser
```

Fix via template engine autoescape or client `textContent`; for HTML output, encode for **HTML text/quoted attribute contexts**. Do not apply a generic encoding across JS source/URL/CSS.

### IAST limitation

A server-side agent can observe `res.send` yet **does not necessarily see browser DOM execution**. A server-side trace helps locate reflected output risk; browser automation/DAST can verify DOM and CSP/browser behavior.

**An HTTP response containing input is insufficient to conclude XSS** if output is JSON/plain text or properly escaped for context.

## 25. DOM XSS: client-side paths may sit outside server IAST agents

A frontend:

```javascript
const q = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#results").innerHTML = q;
```

Both source and sink live in the browser. If IAST only instruments Java/JVM or Node backends, **this flow can be completely invisible to the agent**.

Defense:

```javascript
document.querySelector("#results").textContent = q;
```

For URL attributes, check scheme/destination; for rich HTML, use an allowlisted sanitizer and DOM tests. To measure DOM XSS, browser-focused scanning/DOM taint instrumentation or tests are needed; an IAST vendor may have partial frontend support, so never assume it.

## 26. Stored XSS and second-order injection: taint can break at the DB

```mermaid
flowchart LR
  A[POST comment] --> B[Validate text length]
  B --> C[(Database stores raw text)]
  C --> D[GET admin comments]
  D --> E[Template / DOM renderer]
  E --> F{Output context safe?}
  F -->|Text binding| G[Literal text]
  F -->|Raw HTML| H[Potential stored XSS]
```

If IAST tags taint on `POST` and ends with the request, the taint label may **not exist** when `GET` in a separate request reads the DB record. This is a common limitation when an agent does not support propagation across storage/databases.

How to supplement:

1. Use test fixtures storing synthetic markup-like data.
2. Call the reader/admin view route in an isolated test tenant.
3. Observe whether data enters an HTML/raw DOM sink or text binding.
4. Use browser DOM assertions, not just server response strings.
5. Review provenance of DB fields originating from user input.
6. Consider enabling persistence taint if supported by the product, mindful of privacy/overhead implications.

**Stored input does not become trusted merely because it sits in a database.**

## 27. Path traversal and filenames: sink is the filesystem API

Common sources:

- Uploaded `originalFilename`.
- URL/path parameters.
- Archive entry names.
- User-selected export paths.
- Client-supplied object keys.

A risk:

```python
from pathlib import Path

BASE = Path("/srv/private-uploads")

def unsafe_open(name: str):
    # UNSAFE: raw name can control path.
    return (BASE / name).read_bytes()
```

Stronger measures:

- Generate opaque storage keys server-side; keep original filename as metadata.
- Authorize file ID/resource per principal/tenant.
- Use filesystem APIs supporting directory handles/symlink/race protection.
- Never rely solely on string `startswith` checks.
- Validate canonical/normalized paths per platform and real API.
- Never percent-decode multiple times after path validation.
- Bound file sizes, zip extraction depth, and output root.

IAST agents must instrument filesystem APIs without inferring every tainted filename is a path traversal exploit; verify root containment and AuthZ.

## 28. SSRF and URL-based sinks: parsing, DNS, and redirects

An application accepts a URL and calls an HTTP client:

```javascript
// NEEDS REVIEW: raw user URL used in outbound fetch.
const response = await fetch(req.body.url);
```

Risk is not just URL syntax. Must verify:

- Allowed schemes, hostnames, ports.
- IPv4/IPv6 and DNS resolution to private/link-local/internal networks.
- Redirect target checks.
- DNS rebinding/time-of-check–time-of-use mitigation.
- Egress network policies.
- Credentials, headers, and sensitive tokens not forwarded automatically.
- Response size/time/redirect depth limits.
- Resource/request ownership and business intent.

IAST can see a user-derived URL reaching the HTTP client, yet **cannot automatically see all network egress guardrails of the deployment**. Combine integration testing with network policy.

## 29. HTTP header and CRLF injection: sink is the response protocol

An app may set `Location`, `Content-Disposition`, or custom headers from input. If the API accepts CR/LF or parsing differs across layers, values can alter response structure.

IAST should check:

- Does a source flow raw into a header value?
- Does the framework/header builder reject invalid characters?
- Does URL redirect have an allowlist policy?
- Is the filename in `Content-Disposition` properly formatted/encoded?
- Does a proxy/gateway decode values or generate a new error page?
- Do tests include query values `%0D`/`%0A`, literal CR/LF, and quotes in a test environment?

**HTML escaping does not protect HTTP headers.** Validate against header grammar/URL policy and use framework safe header APIs.

## 30. Logging/CSV injection: from input to analysis systems

A program logs:

```javascript
// DO NOT: raw input concatenated into text logs.
logger.info("Bad filter: " + req.query.filter);
```

With CR/LF/control chars, raw text logs can split lines or mislead readers. A JSON structured logger helps preserve field framing, yet if a log viewer passes raw fields into `innerHTML` or exports to CSV, stored injection risks remain.

IAST can treat logging APIs as sinks if the rule pack supports them; many agents focus more on SQL/XSS/command, so **code review by downstream sink** is needed.

Testing:

- Event type/severity/tenant/actor are server-generated.
- Never log raw credentials/PII/SQL parameter values.
- Field size caps and redaction.
- Log viewer escapes text.
- CSV export enforces spreadsheet formula policy.
- AI incident summarizers treat raw log contents as untrusted evidence.

## 31. Prompt injection in LLM/tool chains is unlike typical IAST taint sinks

A model may read external documents:

```text
document body (untrusted)
  → RAG context
  → LLM recommendation
  → proposed tool call
  → backend tool policy
  → executor
```

**Traditional IAST** typically instruments framework/runtime APIs and does not inherently understand "the LLM obeyed an instruction inside a document." Therefore:

- IAST remains useful at executors: SQL queries, network fetches, OS processes, file writes.
- Separate prompt-injection evaluations, provenance tracking, and policy tests are required for the model/tool boundary.
- Tool names, arguments, principals, and tenant scopes must be validated backend-side.
- Never treat a model-proposed request as authorization.
- External data must not alter system/developer policy or decide side effects.
- Model-level detection does not replace deterministic guardrails.

If an IAST tool claims LLM/tool-call support, check **which exact points it instruments** (model requests, tool router, downstream APIs) and its evidence/policy scope; do not infer from product branding.

## 32. A sink can be safe for one context yet dangerous for another

Orientation table:

| Data flow | Sink/grammar | Control to look for |
| --- | --- | --- |
| `name` → SQL value | SQL prepared execution | Bound parameter |
| `sort` → SQL column | SQL identifier grammar | Mapping to constants |
| `filter` → Mongo query | NoSQL operator/object | Strict schema + typed query |
| `filename` → filesystem path | OS filesystem/path | Server key, containment, AuthZ |
| `term` → HTML text | Browser HTML text | Autoescape/`textContent` |
| `html` → DOM raw sink | Browser HTML parser | Trusted source or sanitizer |
| `url` → outbound request | HTTP client/network | Scheme/host/IP/redirect/egress policy |
| `arg` → shell command | Shell source | No shell string; safe argv |
| `arg` → argv option | Executable argument parser | Enum/allowlist/option separator if applicable |
| `value` → LDAP filter | LDAP filter grammar | Context-specific escaping |
| `value` → LDAP DN | DN grammar | DN escaping differs from filter |
| `value` → XPath | XPath expression | Variable binding/fixed source |
| `content` → template compiler | Template expression | Trusted source/data binding |
| `text` → log viewer | JSON/HTML | Structured log + DOM text |
| `text` → CSV export | CSV + spreadsheet | CSV quoting + formula policy |
| `modelOutput` → tool | Typed operation | AuthN/AuthZ/approval/action policy |

**Never use one global sanitizer to "clear taint".** Look for **the right protection at the right sink**.

## 33. Common IAST instrumentation models

IAST can be implemented via several techniques:

- **Language runtime/bytecode instrumentation:** Hook methods in JVM/CLR or supported runtimes to monitor sources/sinks and propagators.
- **Framework/library hooks:** Observe HTTP routers, DB drivers, template engines, process runners, XML parsers, logging.
- **Application agent/SDK:** Attach an agent to the app process and send trace/rule events to an analysis service.
- **Test-framework integration:** Correlate requests/test cases with data-flow observations, sometimes enabling detection per test session.
- **Hybrid:** Combine runtime hooks, proxy traffic, browser instrumentation, or static metadata.

Each approach carries trade-offs in coverage, overhead, privacy, and compatibility.

**Instrumentation is not always APM.** APM measures latency/transactions/error rates; IAST must understand **data provenance and sink semantics** to detect injection. Distributed traces with spans do not imply taint tracking.

## 34. Granularity levels for tracking runtime taint labels

Some IAST engines track "tainted/untrusted" at the object/string level; others track **character ranges** within strings, such as values concatenated with constants.

Illustration:

```text
SQL = "SELECT * FROM users WHERE name='" + input + "'"

Position:
  [trusted constant][tainted segment][trusted constant]
```

**Range-aware taint** helps distinguish which part of a statement is untrusted data. However:

- String builders may lose provenance depending on hook support.
- Charset encode/decode creates byte arrays distinct from string objects.
- Native libs/FFI do not necessarily propagate taint properly.
- Cached/persisted data may not retain labels.
- Hashing, numeric conversion, and enums have different semantics from string propagation.
- A sanitization step may eliminate risk for one sink but not another.

Do not infer taint granularity from a nice trace graphic. Verify vendor/runtime, supported libraries, and positive/negative fixtures.

## 35. Coverage: "code executed" differs from "data reached sink"

There are at least three coverage levels:

1. **Route executed:** a request hits the endpoint.
2. **Branch/function executed:** relevant logic runs, including error paths.
3. **Security-sensitive data-flow executed:** an untrusted value passes through the source and reaches the sink in that branch.

For example, a test calling `GET /reports` without filters covers the route yet **never triggers the raw dynamic filter builder** in an error/optional branch.

IAST needs adequate test traffic covering:

- Success and failure paths.
- Logged-in and anonymous roles.
- Admin/reporting routes if in scope.
- Query/body combinations.
- Nested filters and dynamic structure options.
- File upload/download, batch, webhooks, async jobs.
- Locale/encoding variants.
- Feature flags and fallback paths.
- Redis/cache hits/misses, DB errors, and retry behavior.

**Coverage should tie to risk-bearing flows, not just endpoint counts.**

## 36. Who generates test traffic?

An IAST engine usually **is not a test generator**. Traffic sources can be:

| Traffic producer | Best suited for | What to check |
| --- | --- | --- |
| Unit/integration tests | Adapter/service behavior | Runs in the same instrumented process? |
| API contract tests | REST/GraphQL paths | Auth, payloads, content types, errors |
| Browser E2E tests | UI + DOM + server routes | Login, hydration, rich content |
| DAST crawler/scanner | Discovering input surfaces | Test environment and rate limits |
| Fuzzer | Boundaries, encodings, parser states | Resource budgets and deterministic oracles |
| Synthetic traffic scripts | Rare workflows, scheduled jobs | No real external side effects |
| Manual QA | Complex business journeys | Reproducibility and session tagging |
| Replay of sanitized traffic | Representative branch behavior | Privacy, replay permissions, idempotency |

Without test traffic, the IAST agent observes very few paths. Never generate destructive traffic or test against production outside authorized scope.

## 37. Correlating test cases with IAST findings

A finding is more actionable if it records:

- Test ID.
- Build/revision ID.
- Endpoint/operation ID.
- Authenticated test role (no real username needed).
- Request correlation ID.
- Agent/runtime version.
- Source field name (without logging raw value).
- Sink class/method.
- Stack/source location.
- Guard evidence.
- Policy/rule ID.
- Timestamp/environment.
- Finding fingerprint.

An **illustrative** schema (not a specific vendor format):

```json
{
  "finding_id": "IAST-0042",
  "rule_id": "sql.dynamic.statement",
  "severity": "high",
  "app_build": "build-204",
  "environment": "staging-security",
  "test_case": "api-search-dynamic-sort",
  "route_id": "GET /api/search",
  "source": {
    "type": "http.query",
    "field": "sort"
  },
  "sink": {
    "type": "sql.statement_builder",
    "location": "SearchRepository.buildSort"
  },
  "status": "needs_triage",
  "raw_sensitive_values_included": false
}
```

**Do not infer from `severity=high` that an exploit is confirmed.** Severity requires reviewing impact and exploitability.

## 38. Correlation IDs and distributed tracing

A request can travel:

```text
Ingress → API → job queue → worker → database/template
```

An IAST agent in the API service **does not automatically observe** functions executing in the worker process. Correlation links events within the same workflow, but:

- A trace ID does not prove taint crossed services.
- Serialized/deserialized values may lose taint labels.
- The worker may run under a different service account and privileges.
- Queue message fields need separate schemas/ACLs.
- The API trace may finish before a job error occurs.
- Never use raw client-provided trace IDs as trusted identity.

A multi-service IAST deployment must explicitly document **instrumented services** and **blind spots**, never treating "end-to-end distributed trace" as end-to-end data-flow provenance.

## 39. Framework, runtime, and library compatibility

Before enabling IAST, check:

- JVM/CLR/Node/Python/Go runtime and supported versions.
- Web frameworks: routing, body parsers, template layers.
- SQL/NoSQL drivers and ORM versions.
- Process execution, LDAP/XPath/XML, and HTTP client APIs.
- Native extensions/FFI.
- Async execution patterns, promises, coroutines, thread pools.
- Streaming/parsers, reactive pipelines.
- Containers/serverless/short-lived processes.
- Encryption/compression/serialization boundaries.
- Agent compatibility with other profilers/APM/coverage instrumentation.
- Agent release notes/known limitations for the exact version.

**Do not rely on generic framework names.** A major version changing handlers/drivers can break hooks from recognizing sources or sinks properly.

## 40. Instrumentation startup and deployment parity

A safe pattern in a test environment:

```text
Build application artifact
  → deploy same app version to isolated staging
  → attach/enable compatible IAST agent
  → verify agent health and runtime hooks
  → run seeded integration/API/browser tests
  → collect findings + test correlation
  → disable/remove agent when pipeline ends
```

Do not invent fake environment variables named after an IAST product and treat them as standard configuration. Agent attachment differs by runtime/vendor:

- JVM agent arg or profiler API.
- Container init/instrumentation injection.
- Runtime startup module/SDK.
- Framework plugin/agent instrumentation.
- Kubernetes admission/controller injection if organizationally approved.

Verify build hashes, startup flags, config sources, network egress, and data ownership. An "installed" agent that fails to hook the DB driver is an invalid test setup.

## 41. Containers/Kubernetes: operational aspects to measure

When deploying IAST to staging Kubernetes:

- App image digest matches the artifact slated for release.
- Agent version is pinned and compatible.
- CPU/memory limits prevent instrumentation-induced OOMKilled.
- Replica/canary counts support repeatable tests.
- Readiness/liveness/startup probes do not turn agent failures into crash loops.
- Egress to collector follows allowlists and TLS.
- Agent credentials come from a secret manager, not hardcoded in manifests.
- Least-privilege RBAC without unnecessary cluster-wide permissions.
- Pod logs and collector retention/redaction follow data policy.
- Rollout/rollback plan exists if latency spikes or the agent is incompatible.
- Trace/finding metadata carries clear build/service identity.
- Prevent one tenant's IAST instrumentation from seeing another tenant's raw payloads without authorization.

**Do not turn an IAST test into a cluster-wide production deployment just to collect finding counts.** Choose staging/scope, measure overhead, and assess risks.

## 42. Performance overhead: what must be measured

Instrumentation has costs:

- Higher CPU from intercepting many methods.
- Memory for taint labels, stack buffers, trace queues.
- Increased request latency.
- Increased garbage collection or object allocation.
- Startup time.
- Throughput drop under high cardinality.
- Extra network traffic to the collector.
- Disk usage for local buffering.
- Overhead scaling with payload length/depth or enabled rules.
- Interactions with JIT/runtime compilation and APM agents.

Measure across:

| Metric | Baseline without IAST | With IAST |
| --- | --- | --- |
| P50/P95/P99 latency | Measured via controlled load test | Measured on identical traffic |
| CPU usage | Same build and resources | Compare delta |
| Memory/GC | Same container limits | Compare delta |
| Throughput | Same concurrency | Compare delta |
| Error/crash rate | Baseline | Observe regressions |
| Startup time | Baseline | Observe impact |
| Collector egress | No agent | Bounded telemetry |
| Findings completeness | Baseline without IAST | Known positive/negative fixtures |

**There is no single universal overhead number** across agents/frameworks/workloads. Set SLOs and rollback conditions based on the real system.

## 43. Privacy: data-flow evidence can contain sensitive data

A detailed trace can record:

- Raw HTTP query/body.
- Cookies or Authorization headers.
- SQL bind parameters and user emails.
- File paths/usernames.
- Internal source code snippets.
- Database URLs/hostnames.
- Stack traces with service and module names.
- Tool outputs/LLM prompts containing PII.

Practices:

1. Prefer **metadata-first**; limit raw payload capture.
2. Redact at the field level before transmission and storage.
3. Encrypt telemetry in transit and at rest.
4. Collector tenant/team isolation and RBAC.
5. Short retention suited to investigation and legal requirements.
6. Log access audits and export permissions.
7. Data residency and third-party vendor reviews when needed.
8. Never put real secrets into fuzz/IAST test fixtures.
9. Check whether APM/proxies/logs also capture raw data outside IAST.
10. Delete/rotate canary artifacts after tests.

**A security tool must not become an unauthorized secret-collection channel.**

## 44. Redaction and privacy can obscure evidence

If every input is replaced with `[REDACTED]` before the agent tags taint, the trace may no longer prove **which value reached the sink**. Conversely, collecting full raw strings to prove paths may violate privacy.

Typical solutions:

- Taint labels/provenance IDs instead of full values.
- Field names, types, lengths, encoding/context labels.
- Hashed or sampled values **not used as personal identifying fingerprints** without policy.
- Synthetic test corpora with deterministic IDs and zero PII.
- Selective short-lived evidence capture in an isolated lab.
- Cross-checking source/sink IDs against request IDs.
- Restricted access for detailed forensic traces.

**Security verification and data privacy must be balanced by design from the start**, not after an incident.

## 45. Rule tuning: false positives and false negatives

### False positives can occur when

- Input reaches a SQL driver as a **bound value**.
- Sorting identifiers come from a trusted constant map.
- A raw HTML sink only receives trusted static markup.
- A URL already passed a strict destination allowlist elsewhere.
- Runtime taint propagation is overly broad, failing to distinguish source fields from server-generated fields.
- The agent fails to recognize a sanitizer or framework escaping.
- A test fixture uses a synthetic marker payload without attacker reachability.

### False negatives can occur when

- A route has not been tested.
- Data is sent to an uninstrumented worker/service.
- IAST hooks do not support a driver/custom wrapper.
- Taint labels are lost after serialization/byte conversion/storage.
- DOM XSS exists only on the frontend while server-side agents cannot observe it.
- XSS only emerges after HTML/JS reparsing.
- A sanitizer is modeled as trusted while actually targeting the wrong output context.
- Native/FFI/process or reflection paths are unobserved.

**Rule tuning must keep both negative and positive regression fixtures.** Never whitelist an entire module just to make the dashboard "clean".

## 46. Finding fingerprints and deduplication

A test case may run 1,000 requests and produce 1,000 trace events for **one root cause**.

Fingerprints should bind to:

- Rule ID/category.
- Source type and normalized field identity.
- Sink callsite or stable source location.
- Application/module/service ID.
- Relevant code path/call stack abstraction.
- Build/version and remediation state.

Never use raw user input in fingerprints due to privacy/high cardinality. Yet **do not over-merge** findings from different contexts: one method might be called with bound params in one branch and raw dynamic source in another.

### What must "Fixed" be based on?

- Code change fixing the root cause.
- Regression test exercising the exact path and sink.
- IAST rescan with the same test coverage and agent rules.
- Flow without protection no longer reappears.
- Tests confirm functionality still works.

**A finding disappearing because the test stopped running or the agent was disabled is not proof of remediation.**

## 47. Severity: from data flow to risk

IAST usually attaches rule severity, yet organizations should calibrate by:

| Criterion | Question |
| --- | --- |
| Exposure | Is the endpoint public, authenticated, or internal? |
| Reachability | Can an attacker control the source to the sink? |
| Sink | SQL, shell, HTML, template, or logging? |
| Guard | Are parameterization, encoding, allowlists effective? |
| Privilege | What privileges does the process/DB/tool run under? |
| Data scope | Is PII/secrets/cross-tenant data involved? |
| Exploit path | Can input become executable grammar? |
| Evidence | Taint trace, code line, test reproducer, or guess? |
| Mitigation | Sandbox, CSP, WAF, egress controls — real protection level? |
| Business impact | Confidentiality, integrity, availability? |

**Risk scoring must not blindly copy vendor severity.** For example, HTML-escaped reflected text should not be prioritized alongside an unauthenticated command source.

## 48. Limitations of IAST for business logic and authorization

IAST can observe many sinks yet still miss:

- IDOR/tenant-scoped authorization logic.
- Insecure approval flows.
- Business workflow manipulation.
- Weak password reset/account recovery.
- Logic-based role escalation.
- Data leaks from choosing the wrong SQL query **that is not injection**.
- Incorrect rate limiting or replay behavior.
- LLM tool consent/purpose confusion.
- Authorization in stored/async requests.

That is why IAST must combine with **unit/integration security tests, object-level AuthZ checks, and manual threat modeling**. Without diminishing IAST's value: it supplies notable runtime evidence for interpreter-boundary risks, yet does not replace all other testing layers.

## 49. A tiny taint model to grasp the concept (not an IAST agent)

Before using real products, understand how a value can carry **source labels** across functions.

Self-contained Python example **for lesson illustration only**:

```python
from dataclasses import dataclass
from typing import FrozenSet

@dataclass(frozen=True)
class Tracked:
    value: str
    sources: FrozenSet[str]

def from_request(value: str, field: str) -> Tracked:
    return Tracked(value=value, sources=frozenset({field}))

def concat(prefix: str, value: Tracked, suffix: str = "") -> Tracked:
    return Tracked(
        value=prefix + value.value + suffix,
        sources=value.sources,
    )

def inspect_sql_statement(statement: Tracked) -> dict:
    return {
        "sink": "SQL_STATEMENT_TEXT",
        "tainted": bool(statement.sources),
        "source_fields": sorted(statement.sources),
    }

request_name = from_request("alice", "query.name")
statement = concat("SELECT * FROM users WHERE name='", request_name, "'")
assert inspect_sql_statement(statement) == {
    "sink": "SQL_STATEMENT_TEXT",
    "tainted": True,
    "source_fields": ["query.name"],
}
```

**Important:** This is only an illustrative simulation. It does not instrument the Python/SQL runtime, does not auto-detect sanitizers, does not track taint through all built-ins, and does not separate SQL source from bound parameters unless modeled. Never use it as a security scanner.

The simulation shows data-flow reasoning has two parts: **value** and **authoritative provenance**. Real IAST agents must solve label propagation across huge numbers of APIs, threads, libraries, and sinks.

## 50. Why can't we "just check for taint at the sink"?

A safe database API still receives user values:

```python
def search_user(conn, name: str):
    return conn.execute(
        "SELECT id FROM users WHERE username = ?",
        (name,),
    )
```

The `name` data still reaches the DB driver. The real invariant is:

```text
SQL grammar is server-owned,
user-provided name is a bound value,
so user text cannot modify SQL parse structure.
```

A naive taint oracle:

```text
if tainted_input_reaches_database: flag SQLi
```

will false-positive. We must distinguish:

- Tainted value inside **query statement source**.
- Tainted value in a **bound parameter**.
- Dynamic identifier drawn from a **server allowlist**.
- Drivers doing unsafe internal interpolation despite placeholder-like APIs.
- Stored procedures or internal raw functions still concatenating SQL.

**Quality IAST findings must combine data flow with a semantic model of the sink API.**

## 51. Pytest: catching SQL binding regressions with a test double

This is a deterministic test requiring no IAST vendor or real database, used to **complement** IAST findings.

```python
class RecordingDatabase:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params):
        self.calls.append((sql, params))
        return []

def safe_search(db, raw_name):
    sql = "SELECT id FROM users WHERE username = ?"
    return db.execute(sql, (raw_name,))

def test_raw_name_cannot_change_query_shape():
    db = RecordingDatabase()
    value = "a'b & <tag>"

    safe_search(db, value)

    assert len(db.calls) == 1
    query, parameters = db.calls[0]
    assert query == (
        "SELECT id FROM users WHERE username = ?"
    )
    assert parameters == (value,)
```

This test proves the code **passes a fixed query template and bound arguments** per the `execute(sql, params)` interface. To verify the driver executes prepared queries properly, an integration test using the deployed driver/DB version is required. For PostgreSQL, placeholders and methods differ; do not blindly copy `?`.

An IAST finding on `db.execute` must inspect **parameter propagation** before reporting SQL injection.

## 52. Node/Express + Supertest: real HTTP path for search data

Express example creating a route and passing input to a repository:

```javascript
import express from "express";

export function buildApp(repository) {
  const app = express();

  app.get("/api/search", async (req, res, next) => {
    try {
      const raw = req.query.q;
      if (typeof raw !== "string" || raw.length > 80) {
        return res.status(422).json({
          code: "INVALID_QUERY"
        });
      }

      const rows = await repository.findByName(raw);
      return res.json({ rows });
    } catch (error) {
      return next(error);
    }
  });

  app.use((error, _req, res, _next) => {
    // Public errors must not contain stack/error messages.
    res.status(500).json({ code: "INTERNAL_ERROR" });
  });

  return app;
}
```

The real repository uses parameterized queries and appropriate tenant/permission filters. The test harness can mock it:

```javascript
import request from "supertest";
import { describe, expect, it } from "vitest";
import { buildApp } from "./app.js";

describe("search data flow", () => {
  it("forwards exact input data to repository", async () => {
    const received = [];
    const app = buildApp({
      findByName: async value => {
        received.push(value);
        return [];
      }
    });

    const input = "a'b & <tag>";
    const response = await request(app)
      .get("/api/search")
      .query({ q: input });

    expect(response.status).toBe(200);
    expect(received).toEqual([input]);
    expect(response.body).toEqual({ rows: [] });
  });

  it("rejects input exceeding size cap", async () => {
    const app = buildApp({
      findByName: async () => {
        throw new Error("Unexpected DB call");
      }
    });

    const response = await request(app)
      .get("/api/search")
      .query({ q: "x".repeat(81) });

    expect(response.status).toBe(422);
  });
});
```

**Real IAST setup:** The test runner must send requests to the **process running with instrumentation**, not just instantiate a mock app inside the test process if the agent is attached to a separate staging service. This test illustrates **API contract/data propagation**; it does not prove an IAST agent was attached or an SQL sink executed.

## 53. Java/Spring Boot: data flow from request to parameterized repository

Illustrative controller:

```java
@RestController
@RequestMapping("/api/items")
class ItemController {
    private final ItemRepository repository;

    ItemController(ItemRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/search")
    List<ItemSummary> search(@RequestParam String q) {
        if (q.length() > 80) {
            throw new ResponseStatusException(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "INVALID_QUERY"
            );
        }
        return repository.searchByName(q);
    }
}
```

Repository using JDBC `PreparedStatement` with a **fixed query**:

```java
List<ItemSummary> searchByName(String q) {
    return jdbcTemplate.query(
        "SELECT id, name FROM items WHERE name = ?",
        (rs, rowNum) -> new ItemSummary(
            rs.getLong("id"),
            rs.getString("name")
        ),
        q
    );
}
```

**Example limitations:** Snippets assume imports, `ItemRepository`, `ItemSummary`, dependency injection, and error response mapping in the application. Tenant-specific AuthZ must be added if item lists are not public. Do not render raw `ResponseStatusException` messages or driver errors onto HTML error pages.

When running IAST on the JVM, observe repository/JDBC calls and verify hooks distinguish bound arguments.

## 54. Django: ORM parameterization and raw escape hatches

A Django view:

```python
from django.http import JsonResponse

def search_items(request):
    q = request.GET.get("q", "")
    if len(q) > 80:
        return JsonResponse(
            {"code": "INVALID_QUERY"},
            status=422,
        )

    rows = list(
        Item.objects.filter(name=q)
        .values("id", "name")[:20]
    )
    return JsonResponse({"rows": rows})
```

Here the `Item` model and imports must be defined. Django ORM builds queries with bind variables in standard APIs; however IAST/QA must still check:

- Are `raw()`/`RawSQL`/custom expressions used?
- Is there dynamic query composition from JSON objects?
- Are AuthZ/tenant scoping correct?
- Do error pages/templates have autoescape?
- Is driver/framework/agent support sufficient to capture the SQL sink?
- Are querysets executed in a worker/background path distinct from tests?

**Never add `html.escape(q)` before a query** to "prevent SQLi"; it corrupts data and is not SQL parameterization. Encode output when rendering HTML for the exact context.

## 55. Go: data flow through `database/sql` and `QueryContext`

A function:

```go
package data

import (
    "context"
    "database/sql"
)

func FindItem(
    ctx context.Context, db *sql.DB, name string,
) (*sql.Rows, error) {
    return db.QueryContext(
        ctx,
        "SELECT id, name FROM items WHERE name = ?",
        name,
    )
}
```

Points to check:

- Placeholder syntax compatible with the driver.
- Database account least privilege.
- Separate row-level/tenant authorization if needed.
- Timeouts/context cancellation.
- Dynamic column/table names drawn strictly from constants.
- Test runner executes this path inside an instrumented process.
- Does IAST tooling instrument `database/sql`/this driver? Never assume every agent supports Go.

**Never turn the query into `fmt.Sprintf("... %s ...", name)`** if `name` is a raw user value.

## 56. JavaScript DOM: test the real sink in the browser, do not rely on server IAST

For the frontend:

```javascript
export function renderSearchTerm(root, raw) {
  root.textContent = raw;
}
```

Vitest/jsdom test:

```javascript
// @vitest-environment jsdom
import { describe, it, expect } from "vitest";
import { renderSearchTerm } from "./render.js";

describe("DOM sink safety", () => {
  it("markup-like input remains text", () => {
    const root = document.createElement("div");
    const input = '<em id="unexpected">example</em>';
    renderSearchTerm(root, input);

    expect(root.textContent).toBe(input);
    expect(root.querySelector("#unexpected")).toBeNull();
  });
});
```

**This tests client DOM semantics**, not server IAST results. If the IAST vendor only instruments the backend, include DOM/browser tests in a complementary suite and never mark frontend XSS "covered by IAST" without corresponding instrumentation.

## 57. Browser E2E test: reflected input from route to final DOM

Playwright E2E concept:

```javascript
import { test, expect } from "@playwright/test";

test("search query is rendered as literal text", async ({ page }) => {
  const input = '<span id="unexpected">example</span>';

  await page.goto(
    "/search?q=" + encodeURIComponent(input)
  );

  const heading = page.locator(
    "[data-testid='search-heading']"
  );

  await expect(heading).toContainText(input);
  await expect(page.locator("#unexpected")).toHaveCount(0);
});
```

The test project must have the matching route/UI fixture. Run against an **instrumented backend** if you want IAST to collect HTTP traces; Playwright alone only checks browser outcomes.

Test:

- Server render and client hydration.
- Error response paths.
- Query/hash/URL changes.
- Admin views displaying stored text.
- URL attribute policies (not just text).
- CSP/Trusted Types behavior if present.

**Do not use a single "no popup" payload to prove all XSS contexts are safe.**

## 58. Malformed/encoded inputs to exercise sanitizer and parser branches

The corpus should include:

- Plain ASCII baseline.
- Quotes, angle brackets, ampersands.
- Unicode NFC/NFD/emoji/combining sequences.
- Percent encoding, double-encoded separators.
- Malformed percent syntax.
- Valid/invalid UTF-8 bytes.
- JSON nested types, unknown fields.
- HTTP CR/LF in safe test fixtures.
- SQL-like marker text inside string values.
- NoSQL operator-like objects rejected by schema.
- Filenames/path segments and ZIP entry names.
- Template delimiters as literal text.
- LDAP filter/DN grammar characters.
- Tool arguments starting with a hyphen.
- Boundary lengths (max−1/max/max+1).
- Invalid content types and parser errors.

The purpose is not running destructive payloads, but **triggering validation paths and verifying sink semantics**.

An IAST agent can watch these values pass through decoders/validators; if a rule relies purely on a naive signature like "quote in SQL", it easily produces both false positives and false negatives.

## 59. Negative tests matter as much as positive tests

An IAST rule for SQLi needs:

### Positive fixture

```text
untrusted input → raw SQL source concat → SQL execution API
Expected: finding candidate
```

### Negative fixture

```text
untrusted input → prepared bound parameter → SQL execution API
Expected: no SQLi finding at that sink
```

Other negative cases:

- Enum sort → trusted constant column name.
- HTML text interpolation properly escaped by the framework.
- Source value validated to bounded integer before arithmetic use.
- Process argv constant flags, validated user data field.
- URL destination selected by the server from an allowlist.
- Constant template source file, user text solely as data binding.

If the rule/agent still flags negative fixtures, triage the model or configuration; **never suppress an entire sink category** because doing so hides real findings.

## 60. "Agent attached" and "sink observed" assertions

A solid IAST pipeline has **explicit health assertions**, such as:

```text
Instrumentation status:
  app build matches expected artifact
  agent version is supported
  runtime hooks loaded
  collector reachable
  test IDs correlated

Coverage status:
  target route executed
  target sink observed
  known-positive fixture surfaced
  known-negative fixture handled correctly

Security status:
  no unresolved high-confidence policy-gating findings
  required authorization tests pass
```

If the agent fails to attach or the collector is down, never emit `0 vulnerabilities` and auto-pass.

### Distinguishing infrastructure failures from vulnerabilities

- **Agent unhealthy:** coverage invalid/scan incomplete.
- **Test failed before exercising endpoint:** flow not covered.
- **Finding produced:** needs severity/evidence triage.
- **Finding absent with healthy coverage:** negative observation only within tested scope.
- **Rule unsupported:** never conclude that vulnerability class was checked.

**A sound release gate must have an `INCOMPLETE` state**, never forcing every failure into `PASS` or `VULNERABLE`.

## 61. A vendor-neutral CI/CD structure

Conceptual pipeline example:

```yaml
stages:
  - build
  - test
  - security_observation
  - triage_gate
  - deploy

tasks:
  build:
    command: "Build application artifact and record digest"
  instrumented_staging:
    command: "Deploy same digest with approved IAST instrumentation"
  traffic:
    command: "Run API integration and browser test suite"
  observe:
    command: "Collect IAST health, coverage and findings"
  validate:
    command: "Check known positive/negative fixtures and coverage"
  gate:
    command: "Block unresolved policy-gating findings OR incomplete scan"
  cleanup:
    command: "Remove test data and stop instrumentation resources"
```

**This YAML describes a workflow concept, not syntax for GitHub Actions/GitLab CI/Jenkins or an IAST vendor.** In real deployment, map to your runner/CD platform; do not execute those `command` strings as shell commands.

More important than format:

- Know **which app build** is tested.
- The test environment has a real IAST agent.
- Health and coverage can be verified.
- Findings are triaged/fingerprinted/assigned owners.
- Release decisions separate scanner failures from vulnerabilities.
- Cleanup and data protection occur even if tests fail.

## 62. A state-based test gate matrix

| IAST health | Required coverage | Finding risk | Gate |
| --- | --- | --- | --- |
| Healthy | Sufficient | No new blocking findings | PASS |
| Healthy | Sufficient | Confirmed policy-blocking finding | BLOCK |
| Healthy | Insufficient | No findings | INCOMPLETE |
| Unhealthy | Any | Any | INCOMPLETE |
| Healthy | Sufficient | Untriaged finding | REVIEW per policy |
| Healthy | Sufficient | False positive with valid rationale | PASS_WITH_EXCEPTION if policy permits |
| Healthy | Sufficient | Known finding with time-bound accepted risk | PASS_WITH_EXCEPTION if policy permits |

Statuses are illustrative, not a specific tool's API response. For **policy-gating severities**, organizations should require review/owner and expiration for accepted risks; never auto-dismiss because a scanner was busy or lacked coverage.

## 63. Progressive rollout: PR → nightly → pre-release

Balancing speed and coverage:

| Schedule | Test suite | Goal |
| --- | --- | --- |
| Every PR | Unit/integration + small set of critical flows | Fast regression |
| Nightly | Broader API/browser suite, encoded inputs | Cover more branches |
| Pre-release | Instrumented staging with near-real app/proxy config | Validate exact build and flows |
| After driver/framework upgrade | Known positive/negative and compatibility fixtures | Detect lost hooks |
| Post-incident | Minimized reproducer + targeted suite | Prevent root-cause recurrence |

Do not wait solely for end-of-cycle pentests. Findings can be caught early as they enter the codebase; mapping routes/sinks→owners speeds up remediation.

**IAST works best as part of an active testing system, not run ad hoc with nobody triaging.**

## 64. Finding lifecycle and ownership

A finding moves through:

```mermaid
stateDiagram-v2
  [*] --> Observed
  Observed --> NeedsTriage
  NeedsTriage --> Confirmed
  NeedsTriage --> FalsePositive
  NeedsTriage --> NeedsMoreCoverage
  Confirmed --> Assigned
  Assigned --> Fixed
  Fixed --> ReTest
  ReTest --> Closed: Evidence pass
  ReTest --> Reopened: Flow still unsafe
  FalsePositive --> [*]
  NeedsMoreCoverage --> Observed: Test improved
  Closed --> [*]
```

Every state requires evidence:

- **Observed:** tool emitted a trace.
- **Confirmed:** reviewer verified reachable source→unsafe sink.
- **Fixed:** code change implemented.
- **ReTest:** same path exercised with a healthy agent.
- **Closed:** regression and controls pass.
- **FalsePositive:** specific rationale, code/version context.
- **NeedsMoreCoverage:** insufficient data to conclude.
- **Accepted risk:** owner, scope, expiry, and business approval if policy permits.

**Never close a finding merely because it disappeared in the next scan** if the test path did not execute.

## 65. Case study 1: IAST spots SQLi in an untested sort branch

### Context

A search API uses a safe query builder by default, but `sort=custom` enters a raw SQL builder.

```text
GET /api/search?sort=recent
  → enum maps to constant column
  → safe

GET /api/search?sort=custom&expr=<value>
  → raw expr concatenated to ORDER BY source
  → SQL driver
```

If integration tests only send `sort=recent`, IAST never observes the second branch.

### Investigation workflow

1. Find the route and test case triggering `sort=custom`.
2. Verify whether a principal can reach that branch.
3. Record source `expr`, propagation, and query builder sink.
4. Check whether raw input enters SQL **source text**.
5. Do not use destructive payloads or production DBs; use synthetic markers/fixtures.
6. Fix by mapping supported sort keys to trusted columns/expressions.
7. Use a fixed template query and bind **values** separately.
8. Rerun IAST across **both branches**.
9. Add negative fixtures for the allowed enum and positive fixtures for raw source.
10. Verify query authorization/tenant scope still holds.

**Conclusion:** An IAST trace can be very helpful, but only when test traffic hits the exact code path and reviewers distinguish SQL statement source from bound values.

## 66. Case study 2: ORM with raw APIs and false confidence

### Context

A team adopts an ORM and assumes all queries are parameterized. Yet a report supporting dynamic filters uses a raw fragment API:

```text
request.filters
  → filterBuilder(...)
  → rawWhere(userPart)
  → ORM execution
```

### What to verify

- Does the raw function take query structure or data?
- Can the user pick operator/column/table names?
- Is there a strict allowlist for fields/operators?
- Are values bound?
- Does the agent instrument both the ORM layer **and** DB driver?
- Is row-level tenant authorization applied independently?
- Are there test fixtures for nested filter objects?

### Fix

Allow only a known filter schema, map operators to trusted constants, bind values, cap arrays/depth, and never pass raw query strings. For reporting engines letting users write queries, use a **separate runtime environment/privileges**, rather than treating it like a normal search API.

**Conclusion:** Framework/ORM abstractions reduce risk, yet raw escape hatches remain top priorities for IAST and code review.

## 67. Case study 3: User-controlled NoSQL query object

### Context

A search endpoint accepts JSON `filter`, then passes the entire object into a Mongo/NoSQL query API.

### Data flow

```text
HTTP POST /api/accounts/search
  → JSON parser returns object
  → request.body.filter
  → collection.find(filter)
```

If tracking only string taint, an agent may miss **operator keys and object structure**.

### Testing and fix

- Use fixtures with nested objects/unknown fields, never real data.
- Schema allows only exact required fields, types, and operators.
- Build a code-owned query object from parsed fields.
- Never accept the request body as a raw query.
- Enforce tenant/ownership scope in the query.
- Cap depth, array count, query cost/timeout.
- Compare IAST reports with static review to verify whether structured taint is supported.
- Add tests ensuring unexpected raw keys never reach the query engine.

**Conclusion:** Dangerous data flows can be **object structures**, not just strings containing command-like characters.

## 68. Case study 4: Reflected XSS seen on server, browser behavior unverified

### Context

Server-side IAST flags a query value concatenated into `res.send` with `text/html`. It reports source→HTML sink.

### Triage must distinguish

- Is the response HTML properly quoted/escaped?
- Does input enter HTML **text**, attribute, script, style, or URL context?
- Does the template engine have autoescape/hardening?
- Is `Content-Type` actually HTML or JSON?
- Does the browser create unintended DOM nodes when given the test value?
- Are CSP/Trusted Types enforced and reducing the exploit path?
- Can input be viewed by another user/victim?
- Does client hydration pass the string through `innerHTML` again?

### Supplement with tests

```javascript
import { test, expect } from "@playwright/test";

test("search input stays plain text", async ({ page }) => {
  const input = '<b id="unexpected">demo</b>';
  await page.goto("/search?q=" + encodeURIComponent(input));

  await expect(
    page.locator("[data-testid='search-term']")
  ).toContainText(input);
  await expect(page.locator("#unexpected")).toHaveCount(0);
});
```

**Conclusion:** A runtime source→sink trace is good evidence, yet output context and browser DOM must be verified to conclude reflected XSS is actually present.

## 69. Case study 5: Stored XSS absent from IAST trace

### Context

A user submits a comment containing HTML-like text; the comment is saved to the database. A day later an admin opens a dashboard with a raw HTML renderer. The agent only tracked the HTTP request during comment write and did not preserve taint through the DB.

### Analysis

- `POST /comments`: tainted source, DB insert sink **has safe parameterization**.
- `GET /admin/comments`: DB query returns string; agent does not recognize untrusted origin.
- Client `innerHTML`: may sit outside server instrumentation.

### Additional verification

1. Seed test comment data with markup-like text.
2. Open admin UI with an authorized test account.
3. Verify DOM text creates no unintended elements.
4. Check `data-*`, template `safe`/`raw`, or component raw HTML escapes.
5. Check different tenant-level access.
6. Triage DB values by **field provenance**, not current taint label.
7. Add stored-XSS/second-order regressions in the E2E suite.

**Conclusion:** IAST having no finding can result from **taint loss across a storage boundary**. This is not proof the field is safe.

## 70. Case study 6: Command injection candidate in a process runner

### Context

A file-processing service invokes a document conversion tool. A user-supplied filename is passed to a wrapper.

```text
HTTP upload metadata
  → original filename
  → converter wrapper
  → external process
```

An IAST rule reports "tainted value passed to command execution."

### Triage

- Is a shell string or argv array used?
- Is the executable path code-controlled?
- Can the user select options starting with a hyphen?
- Is the output path server-generated and sandboxed?
- What are working directory, temp filesystem, and symlink behaviors?
- Timeout, CPU/memory/file size limits?
- What privileges/network access does the tool hold?
- Is there an error path exposing stderr with filename to HTML/log viewers?

### Fix strategy

Change the interface to `convert_document(file_id, preset_enum)`, use server-generated storage keys, fixed executable/argv, option allowlists, and process sandboxes. Do not treat `shell=False` as the sole fix if the downstream executable allows argument injection or unsafe path handling.

**Conclusion:** Argument semantics matter, not just whether a tainted string appears in the API call.

## 71. Case study 7: SSRF candidate reaching HTTP client

### Context

An app generates previews from a user-supplied URL. The agent sees `request.body.url` passed to the HTTP client.

### Investigation

- Where does URL parsing/canonicalization occur?
- Are scheme/host/port allowlists enforced?
- Do DNS resolution and destination IP checks happen at connect time?
- Are redirects revalidated?
- Does network egress policy block private/internal destinations?
- Does the HTTP client attach credentials or privileged headers automatically?
- Are response size, redirects, timeouts, and proxy behavior restricted?
- Are auth/authorization checks applied before allowing preview usage?

### Conclusion

IAST **data flow to an HTTP client** is an appropriate review signal, yet SSRF exploitability requires evidence of network/destination policy. A sound domain allowlist paired with egress controls can make a route safe; a simple URL regex is insufficient.

## 72. Case study 8: False positive from constant mapping

### Context

IAST sees raw request `sort` used to choose a column in a query string and flags dynamic SQL.

Code:

```javascript
const column = new Map([
  ["date", "created_at"],
  ["score", "relevance"]
]).get(String(req.query.sort ?? "")) ?? "created_at";

const sql = "SELECT id FROM reports ORDER BY " + column;
```

### Review

- Output set of `column` consists solely of trusted constants.
- Users cannot choose an arbitrary SQL expression.
- No other path mutates the Map afterward.
- Query values in filters still need binding.
- Testing unknown/special `sort` values safely selects the fallback.
- The taint engine may label the mapping output due to control-flow dependency.

**Conclusion:** Data dependency does not equate to attacker-controlled string source. Record the specific false-positive rationale and preserve regression/allowlist logic rather than deleting the entire SQLi rule.

## 73. Case study 9: IAST collector disconnected yet dashboard shows "no findings"

### Context

The nightly suite passes green and the IAST dashboard has zero alerts. Later it is discovered the agent stopped sending traces after a collector network policy change.

### Root cause

- The pipeline only checked test exit codes.
- No agent health assertions existed.
- Known-positive fixtures/rule coverage were never verified.
- Zero findings was interpreted as zero vulnerabilities.
- Collector failure alerts never reached the security owner.

### Fix

1. CI must verify the agent initialized and the collector is reachable.
2. Verify trace count/coverage using known-safe synthetic test cases.
3. When expected instrumentation evidence is absent, return `INCOMPLETE`.
4. Never auto-unblock releases in an unobservable state.
5. Alert the security scanning infrastructure owner.
6. Version/pin agent, config, and trusted network endpoints.
7. Rerun tests after agent recovery.
8. Never report `0 findings` as a complete security evaluation.

**Conclusion:** Health and coverage are prerequisites for interpreting IAST results.

## 74. Case study 10: Data-flow evidence exposes sensitive data

### Context

To investigate SQLi, a team enabled full capture of SQL bind parameters. Traces went to a broad-access dashboard containing emails and synthetic tokens from fixtures—posing a comparable risk to real users if applied in production.

### Root cause

- Raw evidence capture lacked data classification.
- Collector access/retention did not match sensitivity.
- Trace metadata and payloads were mixed.
- APM/IAST agents duplicated sensitive data.

### Fix

- Minimize raw values and retain only source field names, types, lengths, callsite IDs.
- Use synthetic canary fixtures.
- Separate restricted forensic sampling with TTL and approval.
- Redact/filter before export.
- RBAC/tenant isolation, encryption, and access auditing.
- Never send real tokens/PII into CI artifacts.
- Test that raw data does not leak into alerts/tickets/CSVs/LLM summarizers.

**Conclusion:** IAST is built to improve safety, yet **its own telemetry is an asset that must be protected**.

## 75. Actionable IAST finding report template

```text
Finding ID: IAST-SQL-014
Module: product-search
Build: build-204
Test case: search_sort_custom
Route: GET /api/search

Source:
  HTTP query field "expr" (untrusted, bounded test fixture)

Propagation:
  request parser -> controller -> repository helper

Sink:
  SQL statement builder at ProductSearchRepository
  user-derived text contributed to query source

Observed guard:
  No trusted-column allowlist on the custom sort branch
  Query values elsewhere are bound normally

Impact hypothesis:
  SQL statement structure may be controlled by caller
  (requires controlled reproduction and privilege analysis)

Reproducer:
  Isolated staging request + IAST trace + SQL source observation

Recommended fix:
  Remove raw custom sort expression
  Map allowlisted options to developer-owned constants
  Bind all query values

Regression:
  Test default sort, custom sort deny, unknown enum fallback
  Run with healthy agent and assert sink observed

Owner:
  Search backend team
State:
  Confirmed / needs implementation
```

This template is a **hypothetical case**, not test results from a real system.

**Distinguish observed facts from predictions:** "Query text contains a user-derived fragment" can be evidence, whereas "an attacker read the entire database" may only be stated with real evidence.

## 76. End-to-end IAST data-flow operational workflow

An auditable workflow:

### Step 1 — Define security objectives

- Which application, version/build?
- Which routes/APIs have major injection risks?
- Which sinks: SQL/NoSQL, shell, template, HTML, LDAP/XPath, URL?
- Are there workers/queues, browser DOM, or RAG/tool flows outside instrumentation?
- Which data and privileges must be protected?

### Step 2 — Design a safe lab

- Select approved staging/isolated test environment.
- Synthetic accounts/tenant separation.
- Test database, fake external endpoints, and mocked process side effects.
- Never put real secrets in fixtures.
- Resource/time/network limits, cleanup, and access control.
- Pin app build, runtime, agent, and driver versions.

### Step 3 — Instrument and verify health

- Install/attach the agent via a supported mechanism.
- Verify startup hooks, collector connectivity, and permissions.
- Verify expected source/sink rule coverage.
- Run **known-positive** and **known-negative** synthetic fixtures.
- Record process IDs/build/agent version.
- If health fails: **never interpret zero findings as PASS**.

### Step 4 — Execute targeted test traffic

- Positive and rejection API paths.
- Query/route/body/header/upload inputs.
- Different roles/tenants.
- Dynamic SQL/NoSQL filters, template rendering, file/URL processing.
- Browser/DOM flows and async jobs if in scope.
- Bounded input data causing no DoS.

### Step 5 — Collect traces and correlate

- Link test ID/request ID to findings.
- Identify source, transforms, sink, and controls.
- Check whether taint crosses DB/queue/HTTP boundaries.
- Inspect real sink grammar, not just method names.
- Document unexecuted or uninstrumented paths.

### Step 6 — Triage and fix

- Check reachability/attacker control.
- Distinguish value binding from raw statement source.
- Check encoders/sanitizers by context.
- Verify AuthZ and resource/data scope.
- Fix via safe APIs, allowlists, output encoding, scoped tools.
- Use test fixtures and proofs outside production.

### Step 7 — Regression and release decision

- Rerun the exact path with the same test role.
- IAST agent healthy, sink observed, and flow remediated.
- Unit/integration/browser tests pass.
- Scanner failures marked incomplete, never auto-pass.
- Remaining findings have owners, severity, SLAs, and valid risk exceptions.
- Clean up test accounts/data and stop instrumentation resources.

**Success is not "the IAST scanner turned green"**, but **identified risks, actionable fixes, reproducible tests, and accurately stated coverage**.

## 77. Evaluation criteria for IAST data-flow quality

| Criterion | Verification question |
| --- | --- |
| Runtime coverage | Are the exact process, build, and endpoints instrumented? |
| Source modeling | Are query/body/headers/cookies/file/DB objects tracked? |
| Propagation | Do assignment/concat/encoding/async/storage retain taint? |
| Sink precision | Distinguishes SQL text/bound value, shell/argv, HTML/DOM? |
| Sanitizer modeling | Understands context-specific encoders and allowlists? |
| Triage fidelity | Includes stack/source location and test correlation? |
| False-positive handling | Includes rationale and narrow suppression scope? |
| False-negative visibility | Are unsupported APIs and untested paths surfaced? |
| Framework support | Are supported versions/ORMs/drivers/plugins verified? |
| Performance | Is overhead within SLO measured on comparable traffic? |
| Privacy | Is telemetry free of secrets/PII outside policy? |
| CI integration | Are there distinct gates for HEALTH/INCOMPLETE/FINDINGS? |
| Ownership | Do findings reach the right code team with SLA/triage? |
| Remediation | Do regressions re-exercise the exact source→sink path? |
| Operational safety | Are rollout/rollback, quotas, and cleanup clear? |

### Do not conflate numbers

- **0 findings** does not prove all sinks are safe.
- **100% tested routes** does not prove all branches/sensitive data flows executed.
- **Agent attached** does not prove all drivers/hooks work.
- **Low false positives** does not prove low false negatives.
- **A pretty data-flow graph** does not prove exploitability.
- **Unauthenticated tests passing** does not secure authenticated/admin paths.
- **IAST spotting SQLi** does not prove users accessed unauthorized data.

Place metrics alongside **scope, timestamp, agent version, and test evidence**.

## 78. Common misconceptions about IAST

| Misconception | Accurate understanding |
| --- | --- |
| "IAST scans all code without tests." | Requires executing paths to observe runtime |
| "IAST is a DAST scanner with code line numbers." | IAST relies on runtime instrumentation/data flow inside the app |
| "Distributed tracing means taint tracking." | Trace spans do not automatically carry source/sink semantics |
| "Agent sees taint at SQL means SQLi." | Must separate raw SQL source from bound values |
| "Prepared queries make taint vanish." | Untrusted values still reach DB, but inside parameter context |
| "ORMs are always safe." | Raw SQL/fragments and query structures still require review |
| "A regex input validation is always a sanitizer." | Depends on grammar, normalization, and sink |
| "HTML escaping protects shell, SQL, URL." | Each interpreter/context requires its own safe API |
| "`shell=False` protects all process calls." | Argument injection/options/paths/privileges remain |
| "DB data is automatically trusted." | Stored/second-order taint still exists |
| "Server IAST sees all DOM XSS." | Browser-only sources/sinks can sit outside scope |
| "IAST catches all SSRF." | Network/DNS/redirect policies are not always observable |
| "IAST catches prompt injection out of the box." | Model authority confusion requires dedicated evaluation and tool policy |
| "One runtime agent observes another worker." | Service/process boundaries can drop taint |
| "No findings means no vulnerabilities." | Coverage/hooks/rules may be missing |
| "False positive = no test needed." | Needs documented guard/reproducer to classify |
| "Fixing a regex is enough." | Fix using context-appropriate safe APIs/validation |
| "Disabling instrumentation while report stays green is OK." | Unhealthy scanner must be INCOMPLETE |
| "IAST can run in production anytime." | Requires privacy/performance/approval and vendor scope |
| "Logging raw requests helps tracing so always enable it." | Can expose secrets, PII, and create new sinks |
| "Scanner severity is final severity." | Must assess reachability, AuthZ, impact |
| "More findings is always better." | Precision, coverage, and remediation matter |
| "Scanning a different build from release is fine." | Needs build/config parity and traceability |
| "Testing the happy path is enough." | Error, async, admin, nested/encoded flows are needed too |
| "Finding disappeared means fixed." | Must confirm the same path/sink actually executed |
| "Green CI means security is complete." | IAST is one layer in DevSecOps |

## 79. Deployment checklist for IAST data-flow

### Scope and architecture

- [ ] Application, environment, build digest, and runtime versions identified?
- [ ] Endpoints/workflows with injection risk listed?
- [ ] Source inventory built: HTTP, browser, file, DB, queue, external API, AI tool?
- [ ] Sink inventory built: SQL/NoSQL, shell/argv, LDAP/XPath, template, HTML/DOM, URL, log?
- [ ] Trust/authorization boundaries separated from data-flow?
- [ ] Services, workers, and browser paths outside instrumentation documented?
- [ ] Sensitive data and tool privileges classified by tenant/user?
- [ ] Owners assigned for each API/module/sink for triage?

### Instrumentation and coverage

- [ ] IAST agent/SDK compatible with real framework/runtime/driver versions?
- [ ] Agent hooks loaded and collector receiving telemetry?
- [ ] Security tests actually run on the **instrumented process**?
- [ ] Known-positive fixtures exist for critical sinks?
- [ ] Known-negative fixtures exist (prepared bind, constant allowlist, text render)?
- [ ] Route/branch/error paths and async jobs have needed coverage?
- [ ] Browser-only DOM XSS has supplemental tests if invisible to server agent?
- [ ] Storage/cache/queue/service boundaries documented as limitations?
- [ ] Traces/test IDs, source fields, sink callsites, agent/build versions recorded?
- [ ] Unsupported libraries/sinks not marked as "covered"?
- [ ] Zero findings when agent is unhealthy never treated as PASS?
- [ ] Build and proxy/security configs match target deployment appropriately?

### Injection semantics

- [ ] SQL findings distinguish bound parameters from raw statement source?
- [ ] Dynamic SQL columns/tables/sort fields map to trusted constants?
- [ ] NoSQL objects/operators have strict schemas, unknown fields blocked?
- [ ] Shell/OS processes use fixed executable/argv and option/path allowlists?
- [ ] LDAP filter vs DN escaping distinguished per exact grammar?
- [ ] XPath/XQuery expressions do not concatenate raw user input into source?
- [ ] Template source and template data have a clear boundary?
- [ ] HTML text/attribute/script/style/URL contexts have suitable encoders and safe APIs?
- [ ] Stored/second-order paths via DB have dedicated tests?
- [ ] Filesystem path containment/AuthZ/symlink risks assessed?
- [ ] SSRF has real scheme/host/redirect/DNS/IP/egress policies?
- [ ] Headers/CRLF/log viewer/CSV exports have downstream sink tests?
- [ ] LLM/tool outputs never treated as authorized instructions?
- [ ] AuthN/AuthZ/object-level checks remain independent of IAST findings?

### Privacy, performance, and operations

- [ ] Consent/approval and scope exist for instrumented staging/production?
- [ ] No real credentials/customer data in test fixtures?
- [ ] Raw requests/bind parameters/stacks/source snippets redacted per policy?
- [ ] Collector uses TLS/encryption, RBAC, tenant isolation, retention?
- [ ] Access audits and data deletion/cleanup exist for telemetry?
- [ ] Agent/collector network egress restricted to approved destinations?
- [ ] App/agent versions pinned; startup/memory/CPU/SLO baseline/delta measured?
- [ ] Agent failures do not trigger restart loops/availability incidents?
- [ ] Timeouts/resource budgets exist for requests/fuzzing/tests?
- [ ] Metric/log labels do not ingest raw inputs causing high cardinality?
- [ ] Rollback and process exist to safely disable instrumentation when needed?
- [ ] APM/proxy/log/error-reporting do not duplicate sensitive data?

### Findings, CI, and release

- [ ] Findings show source→transforms→sink and code/test correlation?
- [ ] Severity reviewed by reachability, guards, privileges, and impact?
- [ ] False positives have evidence and narrow suppression scope?
- [ ] Entire rules/modules not whitelisted just for a "green" dashboard?
- [ ] Finding fingerprints based on callsite/rule rather than raw payloads?
- [ ] Observed, confirmed, fixed, retested, and accepted risk states distinguished?
- [ ] Gate supports appropriate PASS/BLOCK/INCOMPLETE/REVIEW outcomes?
- [ ] Unhealthy scanner or missing coverage **never auto-passes**?
- [ ] Fixes use safe APIs/allowlists/output encoding, not just hiding messages?
- [ ] Regressions re-test the exact source→sink path with a healthy agent?
- [ ] User/tenant/auth scenarios and error paths have negative tests?
- [ ] Unfixed findings have owner/SLA/risk decision?
- [ ] CI cleanup always runs to remove test fixtures and temporary artifacts?
- [ ] Compatibility regression suite runs when upgrading runtime/driver/agent?
- [ ] Never run destructive test payloads on production outside authorized scope?

## 80. Glossary

| Term | Meaning |
| --- | --- |
| **IAST** | Interactive Application Security Testing, security testing with runtime instrumentation |
| **Instrumentation** | Attaching hooks/sensors to runtime/framework/API calls |
| **Runtime** | The application and libraries while executing |
| **Data flow** | Journey of data through functions/transforms to a sink |
| **Source** | Data origin potentially influenced by an attacker/caller |
| **Taint** | Label/metadata indicating untrusted data |
| **Propagation** | Carrying taint across data-processing operations |
| **Sanitizer** | Transforming data to reduce risk in a specific context |
| **Encoder** | Representing data safely for a sink's grammar |
| **Validator** | Enforcing type/format/range/schema/semantic constraints |
| **Sink** | API/point where data is interpreted in a sensitive context |
| **Trust boundary** | Boundary between data/source and privilege/interpretation |
| **SAST** | Static Application Security Testing, inspecting code/bytecode without running it |
| **DAST** | Dynamic Application Security Testing, testing a running app via its interfaces |
| **RASP** | Runtime Application Self-Protection, runtime defense |
| **SQL parameter binding** | Separating SQL values from statement grammar |
| **Prepared statement** | Pre-compiled query template for binding parameters |
| **Raw query** | API accepting query source strings, requiring source review |
| **Stored injection** | Data saved earlier then reused by an interpreter |
| **Second-order injection** | Injection occurring after one or more processing/storage steps |
| **False positive** | Finding warning of a risk that does not exist in real context |
| **False negative** | Real flaw that the tool fails to detect |
| **Coverage** | Scope of routes/branches/sensitive flows actually tested |
| **Evidence** | Trace/test/code/callsite substantiating a conclusion |
| **Finding fingerprint** | Key grouping alerts with the same root cause |
| **Triage** | Assessing evidence, reachability, severity, and ownership |
| **Regression test** | Test ensuring a fixed bug does not return |
| **CI/CD** | Continuous Integration/Delivery/Deployment |
| **Least privilege** | Granting only the minimum required permissions |
| **AuthN** | Authentication: verifying the principal |
| **AuthZ** | Authorization: permission to perform an action on a resource |
| **INCOMPLETE** | Test result lacking sufficient data/coverage to conclude |
| **SLO** | Service Level Objective for performance/reliability |

## 81. Takeaways

**IAST data flow** uses observation inside an **instrumented runtime** to determine **where untrusted data originates, how it is transformed, which APIs it traverses, and whether it enters sinks in a safe context**.

Ten key principles:

1. **IAST is interactive:** requires a running app and tests exercising the exact code paths.
2. **Trace source→sink:** do not look solely at HTTP status codes or isolated stack traces.
3. **Taint does not equal vulnerability:** bound SQL values and escaped HTML text still carry untrusted data safely at the sink.
4. **Sanitizers are context-specific:** SQL parameterization differs from HTML encoding, LDAP escaping, URL policy, and shell argument validation.
5. **Recognize blind spots:** async services, DB persistence, browser DOM, native code, and unsupported libraries can drop taint.
6. **Do not read dashboards as absolute truth:** findings must be triaged; zero findings only matters when health/coverage are sufficient.
7. **Fix at the root:** eliminate raw interpreter sources, use typed APIs, allowlists, and per-resource AuthZ.
8. **Run IAST safely:** authorized staging, synthetic data, privacy controls, performance budgets, and cleanup.
9. **Integrate DevSecOps responsibly:** correlate test→trace, fingerprint, assign owners, calibrate severity, enforce CI gates, and re-test the same path.
10. **Layer complementary defenses:** SAST, DAST/browser tests, fuzzing, manual review, monitoring, and model/tool policy tests.

**Most important invariant:** **Whenever an untrusted value enters SQL/NoSQL, OS processes, LDAP/XPath, templates, HTML/DOM, filesystems, URLs, or tool executors, the system must prove the value stays strictly data per the exact API/context and verified privileges. IAST helps gather runtime evidence for this boundary, yet safety must be guaranteed by code, policy, and thorough testing—not merely by installing an agent.**
