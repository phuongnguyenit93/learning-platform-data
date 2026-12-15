# DAST injection scan: Controlled dynamic injection vulnerability testing in DevSecOps

## 1. What is a DAST injection scan?

**Dynamic Application Security Testing (DAST)** is a security assessment technique that **interacts with a running application** through its interfaces — HTTP, API, GraphQL, WebSocket, or other automatable flows — and observes responses, behavior, and side-channel evidence to detect security weaknesses. A DAST injection scan focuses on whether **untrusted data crosses the data–syntax boundary** and is interpreted by the application or downstream systems as queries, commands, expressions, or executable content.

Within the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, this topic connects knowledge of SQL/NoSQL injection, OS command, LDAP/XPath, server-side template injection (SSTI), XSS, XML/XXE, prompt injection, parameterization, output encoding, and context-appropriate defenses with **operational testing workflows**. The goal is not merely running a scanner and counting alerts, but rather:

> **Producing reproducible evidence of tested injection boundaries, distinguishing safe applications from places where data can become syntax, and making bounded tests a repeatable part of the development cycle.**

DAST can be:
- **Passive:** Observing traffic/responses without generating active attack probes, such as cookie flags, headers, error leakage, and reflection indicators.
- **Active:** Sending purposeful test inputs to observe injection potential; may create side effects, load, or timeouts if unbounded.
- **Authenticated:** Scanning in the context of a specific user/role to uncover surfaces that only appear after login.
- **API-driven:** Relying on OpenAPI/GraphQL schemas, traffic recordings, or test harnesses to discover endpoints not easily seen by a crawler.
- **Continuous:** Running on a cadence/CI/CD and reconciling results against baselines, ownership, and remediation.

### Learning Objectives

After this lesson, the reader can:
1. Explain how DAST differs from SAST, IAST, SCA, unit/integration tests, and penetration testing.
2. Establish lawful scan scope, test environments, and safety budgets for injection probes.
3. Discover input entry points across HTML apps, SPAs, REST, GraphQL, file/imports, webhooks, and asynchronous workers.
4. Manage login sessions, CSRF, roles, and test data in an authenticated DAST campaign.
5. Identify signals of SQL/NoSQL, OS command, LDAP/XPath, SSTI, XSS, XXE, and other parser injections **without equating an alert with a confirmed vulnerability**.
6. Distinguish reflected/stored/DOM XSS, blind/second-order cases, error/time-based signals, and out-of-band evidence.
7. Use approved DAST tools with limits on rate, input length, retries, scope, request methods, and duration.
8. Integrate passive/active scans, API test cases, artifact reports, and triage into CI/CD.
9. Verify false positives/false negatives with parser-level evidence, authorization, and business behavior.
10. Turn a finding into a fix + regression test at the right boundary, rather than merely adding a blacklist or WAF rule.

## 2. Where does DAST fit in a security testing strategy?

| Technique | Primary observation | Where is it strong? | Limitations |
| --- | --- | --- | --- |
| **SAST** | Source/bytecode, dataflow, rules | Detecting source→sink, raw SQL concat | Does not prove runtime exploitability by itself |
| **DAST** | Traffic and running application | Finding behavior triggerable via interfaces | Does not see every code path; root cause can be obscured |
| **IAST** | Runtime instrumentation | Sees runtime call paths/taint | Requires agent/framework support; coverage depends on traffic |
| **SCA** | Dependency graph/advisories | Knows packages/versions with known issues | Does not detect custom raw concatenation written in app code |
| **Unit/security test** | Specific function/module | Verifies deterministic invariants quickly | Can miss real gateway/driver behavior |
| **Integration test** | Multiple components running together | Verifies real parser, DB, authz | Setup cost, limited scenarios |
| **Penetration test** | Human-led, threat-driven | Uncovers complex logic, chains multiple flaws | Not a replacement for automated regression |
| **Fuzzing** | Potentially very broad input mutation | Edge cases, parser/resource bugs | Needs oracle and budget; does not know business policy by itself |

DAST adds value by answering: "**How does the application actually respond when given a specific input under specific privileges?**" SAST helps ask further: "**Which code path did the input take and which sink is the root cause?**"

### 2.1. DAST is not a tool to prove the absence of injection

A "0 findings" result may simply mean:
- The scanner did not discover the endpoint.
- Authentication failed.
- It lacked permissions to reach the feature.
- The input field was not scanned.
- The parameter sits inside a nested JSON body that the scanner did not mutate.
- The sink executes asynchronously so results do not appear in the response.
- The application returns uniform errors so the detector has no oracle.
- A WAF/rate limiter blocked the scanner before reaching the app.
- The scan timed out/was truncated.
- The scanner lacked rules supporting that parser type.

**Zero alerts is not proof that the entire application is safe.** Reports must state **coverage and known gaps**.

### 2.2. DAST also does not determine impact by itself

An unusual input causing an API to return `500` may be due to a validation bug, SQL parser, dependency exception, or gateway timeout. Injection should only be concluded when there is sufficiently strong evidence that **data alters query/expression/command semantics**; impact such as reading/writing data, privilege escalation, RCE, or exfiltration must be evaluated separately based on actual privileges.

## 3. Threat model: data sources, interpreters, and observation paths

```mermaid
flowchart TD
    A["Test client / DAST scanner"] --> B["Gateway + authn + rate controls"]
    B --> C["HTTP/API parser"]
    C --> D["Business validation + authz"]
    D --> E{"Interpreter boundary"}
    E -->|"SQL / NoSQL"| F["Database/query engine"]
    E -->|"OS command"| G["Subprocess"]
    E -->|"Template / HTML"| H["Renderer / browser"]
    E -->|"LDAP / XPath / XML"| I["Directory / XML processor"]
    E -->|"LLM / tools"| J["Agent tool adapter"]
    F --> K["Response / state / telemetry"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L["DAST detection + triage"]
    M["SAST, schema and code review"] --- E
    N["Safe test harness + scope"] --- A
```

An injection path to analyze:
- **Source:** user input or previously written/imported data.
- **Transform:** parsing, normalization, templating, encoding, validation, sanitization.
- **Sink:** SQL execute, MongoDB find, OS spawn, template compile, XPath evaluate, browser HTML parser, tool execution.
- **Control:** parameterization, typed query builder, safe argv, output encoding, parser options, schema, authorization.
- **Observation:** response status/body, DB state, audit event, log/test instrumentation, timing, browser DOM, callback to a test collector.

**Every parser has its own grammar.** A scalar already parameterized into SQL can still become regex syntax in a DB regex function; a GraphQL variable does not automatically protect SQL in a resolver; HTML escaping is not equivalent to escaping inside a JavaScript literal or URL.

### 3.1. Sources that cannot be discovered by an HTTP crawler alone

DAST often starts from web/API, yet an application may have:
- File imports via S3/object storage.
- Event-driven queue consumers.
- Scheduled jobs reading DB-stored filters.
- Partner webhooks.
- Email attachment handlers.
- PDF/HTML renderers fetching resources.
- GraphQL subscriptions/WebSockets.
- Internal RPC/gRPC services.
- Tool calls and LLM workflows.

**Test adapters/harnesses** or supplemental integration tests are needed for surfaces without direct URL requests; do not pretend an HTTP scanner covered them.

## 4. First rule: scope, authorization, and safety budget

Only run active DAST on **authorized systems, environments, and actions**. For CI, prefer ephemeral application stacks or staging prepared with synthetic data. Never scan production, partners, or public endpoints just because a URL is reachable.

A scope statement should record:
- Approved hosts/IP/CIDRs and environments.
- Base URLs/paths and out-of-scope routes.
- Whether redirects/cross-domain/SSO calls are permitted.
- Test roles/accounts/tenants.
- Allowed HTTP methods, file upload, state-changing operations.
- Max requests/time, concurrency, per-host rate.
- Max request body/file size and query depth.
- Timeout and retry policy.
- Whether time-based probes, out-of-band collectors, or browser automation are permitted.
- Monitoring/rollback/kill switch and owner.
- Data handling for logs/evidence/screenshots.

### 4.1. Functions that should be prohibited in default active scans

In shared environments or with real data, avoid automating:
- Deleting/disabling users, invoices, payments, orders, audit records.
- Changing email/password, API keys, MFA, roles.
- Executing money transfers, placing orders, sending real emails/SMS.
- Uploading content causing heavy processing, large compression/decompression.
- Creating thousands of records without cleanup.
- Importing/exporting real customer data.
- Triggering workflows with side effects on third-party services.
- Testing command/SQL writes or time-based payloads without a resource budget.

A scanner might send theoretically non-destructive requests while **an endpoint executes data writes upon receiving POST/PUT/PATCH**. Thus semantics must be known before enabling active scans.

### 4.2. Kill switch and stop plan

Stop the scan when:
- Error rate, CPU, DB load, or queue depth exceeds approved thresholds.
- Unexpected side effects occur.
- Rate-limiting or account lockout alerts trigger.
- Real data appears in evidence.
- The scanner leaves scope via redirect/crawl.
- An unauthorized third-party endpoint is called.
- The test environment is no longer isolated.

Do not continue increasing probe counts to "gather more evidence" when the system shows signs of overload. It can be converted into a small, controlled test case for developers to verify.

## 5. Classifying scan environments

| Environment | When to use | Risks/limitations |
| --- | --- | --- |
| Local test instance | Developing detectors and security tests | Differs from production topology/dependencies |
| Ephemeral PR environment | Per-commit/PR CI, synthetic users | Setup and infra cost |
| Dedicated staging | Testing real auth/API/proxy/DB | May be shared; needs quotas and cleanup |
| Pre-production isolated clone | Testing near-production setup | Data/secrets must be sanitized |
| Production passive | Non-mutating observation, with approval | Must still verify privacy/scope |
| Production active | Only when explicitly authorized by organization | High risk of side effects and availability impact |

**Production traffic capture** can carry sensitive data even when the scanner is not active. If recording/replaying, scrub secrets, PII, authorization headers, and re-test in a synthetic environment.

### 5.1. DAST in CI should not cross-contaminate test environments

If pull requests share staging:
- One scan may mutate another PR's data.
- Accounts/sessions are used concurrently.
- DAST results become nondeterministic.
- Rate limits affect other teams.
- A finding might come from a version other than the commit under review.

Prefer ephemeral stacks or isolate by namespace/DB/tenant/test users and build ID. Record the **artifact version** of the target.

### 5.2. Synthetic data and cleanup

Test data should include:
- Test tenant IDs that do not resemble production.
- Users across multiple roles.
- A few valid records directly relevant to test cases.
- Seed/reseed scripts managed by the pipeline itself.
- Idempotent reset/cleanup.
- No real tokens/PII.
- Fake outbound email/SMS/payment/webhook providers.

The goal is verifying injection and authorization, **not creating additional risk for real users**.

## 6. Campaign preparation: input surface inventory

A good DAST injection scan starts from an **input entry-point inventory**, not just a URL list.

| Surface | Typical input | Sinks/semantics to check |
| --- | --- | --- |
| HTML form | Search, login, contact, profile | SQL, template, HTML |
| REST query/path | `sort`, `filter`, resource ID | SQL/NoSQL, path, cache |
| JSON body | Nested filters, arrays, strings | NoSQL/SQL, expression builders |
| Multipart | Filenames, text fields, files | OS tools, XML/PDF/parser, paths |
| GraphQL | Variables, query document | GraphQL parser, resolver/DB |
| WebSocket | Event data, messages | App command handlers |
| File import | CSV, XML, archives | Formula injection, XXE, template |
| Webhook | Partner payload, headers | Signature auth, DB, template |
| Stored configuration | Saved reports/filters | Second-order query injection |
| Rich text | Markdown/HTML, links | XSS, URL injection |
| Search DSL | Operators, wildcards | Search grammar/complexity |
| Agent tools | Tool arguments, URLs, prompts | Prompt injection, tool authorization |

### 6.1. Input types affect probes

A string test value may never reach a sink if the endpoint expects an integer/enum. The scanner needs to understand:
- String/number/boolean/null/array/object.
- Required vs optional fields.
- Content-Type/charset.
- Application-level signatures.
- Session and CSRF tokens.
- Idempotency keys.
- Normalization/encoding rules.
- Nested paths and arrays.
- Field dependencies and preconditions.

A probe rejected by JSON schema before reaching the sink does not prove the sink is safe; it only shows **a guard along that test path** is rejecting the input.

## 7. Discovery: crawlers, API specs, traffic replay, and manual seeds

DAST needs **coverage** before detection. Seed sources:
- Public documentation and route inventory.
- OpenAPI documents from the application version under test.
- Permitted GraphQL schema/operations.
- Browser-assisted crawler for SPAs.
- API integration test traffic.
- HAR/proxy recordings **with secrets scrubbed**.
- Curated login/workflow journeys.
- Async job enqueue endpoints and status endpoints.

### 7.1. What can a spider/crawler miss?

- Features behind authentication.
- Hidden state transitions.
- JavaScript-rendered routes without traditional links.
- API calls triggered after user interaction.
- Dynamic form fields.
- GraphQL mutations.
- Content loaded via infinite scroll.
- File upload/import.
- Report configurations stored in DB.
- Results only available after a queue worker runs.

Do not use the number of spidered URLs as the sole metric. Record **operation coverage**, roles, and input fields tested.

### 7.2. Avoid scope creep while crawling

Links leading to:
- SSO providers.
- Payment gateways.
- Partner documentation.
- Social login pages.
- External image/CDN endpoints.

are not automatically authorized for active scanning. Use in-scope path/host restrictions and disable unrestricted redirect following/cross-domain spidering per tool. Do not let the scanner mutate external endpoints.

### 7.3. OpenAPI is a contract, not runtime proof

Specs can be stale; runtime may have deprecated routes or undocumented params. Compare:
- Observed endpoints.
- OpenAPI schema/version.
- Route inventory from source/traffic.
- Application error/status semantics.

When an endpoint is missing, fix discovery. When an endpoint appears outside the spec, record the gap and verify scope authorization before scanning.

## 8. Authenticated DAST: sessions, CSRF, and multiple roles

An anonymous scan often sees only landing/login pages; critical injection sinks may sit in admin/report/search/import flows behind auth.

### 8.1. Create test accounts by privilege

For example:
- `viewer-A` belonging to tenant A.
- `editor-A` belonging to tenant A.
- `admin-A` belonging to tenant A.
- `viewer-B` belonging to tenant B.

Each account has its own test dataset and session; do not share cookies/tokens across roles. If the scanner supports user contexts, bind sessions with operation coverage; otherwise, use valid recorded API workflows and manage token rotation.

### 8.2. Authentication must have a health check

A test scan can silently get logged out after a few requests. Verify:
- Authenticated landing/API returns role-appropriate data.
- Login refresh/MFA test path is supported.
- CSRF tokens are updated.
- Sessions are not locked out by probes.
- The scanner does not use a real user's cookie.
- Permission-denied cases yield expected responses.

**A "0 SQLi" report after the scanner received all 401/403 responses is not a successful scan.**

### 8.3. BOLA/IDOR is a separate issue

A DAST injection scan might discover that user A modifies a resource ID and views B's data; that is an authorization flaw, not SQL injection if SQL remains parameterized. Still, check **tenant scoping** when verifying impact so grammar control is not confused with access control.

## 9. Baseline before active scan

Before mutating inputs, send several **valid positive control requests** and measure:
- HTTP status, response contract.
- Response time distribution in the test environment.
- Request ID and trace path.
- Whether it reached the DB/search/worker.
- Cache headers and cache hit behavior.
- WAF/rate-limiting responses.
- DB row count/side-effect counters if provided by the test harness.
- Whether the auth session remains valid.
- Whether proxies/downstream dependencies are healthy.

If the baseline already returns `500`, a `500` after a probe says little about injection. If an endpoint calls a search engine with highly variable latency, a single timing test is insufficient to prove blind SQLi.

### 9.1. Store canonical request metadata

Each test case should store:
- Operation name/route template, not necessarily the full raw URL.
- Method and content type.
- Input field/path.
- Expected role/tenant.
- Target build ID.
- Test case/seed.
- Correlation ID.
- Baseline/observed code.
- Sanitized reproduction steps.

Do not store production cookies, Authorization headers, or raw PII in CI artifacts.

### 9.2. DAST scans may be legitimately blocked by a gateway

When a WAF blocks a probe, record:
- Was the probe blocked at the gateway or app?
- Has the backend path actually been tested?
- Is the WAF enforcing an intended policy or just noise?
- Is the application tested directly in a trusted environment?

**A WAF block is a defense-in-depth observation, not proof that code-side query parameterization is correct.**

## 10. Passive scan: start with low risk

Passive scans can check:
- Raw stack traces, SQL exceptions, framework paths in responses.
- Error handlers leaking query templates/SQL dialects.
- Missing protective headers depending on use case.
- Cookie/session flags.
- HTTP caching of sensitive data.
- Reflected text in responses.
- Insecure content types or debug endpoints.
- Sensitive data exposed in JS/API responses.

It **does not prove SQL/XPath/OS injection on its own** because it does not generate the necessary variations; it may also miss DOM XSS if not running in a browser context.

### 10.1. Passive does not mean zero impact

Crawling/traffic generation can cause side effects via request methods or routes not designed to be idempotent. A passive rule only reads responses, but the request producing the response may alter state. Verify workflows and scope.

### 10.2. Signal quality

For example, a server returning a database exception after a normal request is grounds to open an **information disclosure/error handling** finding and a candidate SQLi review, not automatically conclude SQL injection. Dataflow tracing and controlled differential tests with authorized input are needed.

## 11. Active DAST: parser-aware mutations and budgets

**Active** means the tool deliberately alters inputs to test how the application/engine interprets them. Enable only after:
1. Scope is approved.
2. Endpoints and methods are classified safe for testing.
3. Authenticated context is ready.
4. Baseline and expected side effects are clear.
5. Stop conditions exist.
6. Per-target concurrency/rate limits are set.
7. Request/response size bounds are set.
8. Test cleanup/DB reset exists.
9. Logging/tracing for correlation exists.
10. An owner exists to handle findings.

### 11.1. Tailor probes to field semantics

A `sortDirection` enum can be tested with a value outside the allowlist; there is no need to try every long SQL payload. A `searchTerm` string can be tested with a valid apostrophe; a JSON filter object should be tested with wrong types/unknown operators **within permitted scope**.

**Do not turn active DAST into unbounded brute force.** The objective is verifying security invariants with fewer, higher-quality test cases.

### 11.2. Time-based probes carry distinct risks

Attempts to induce delays in DB/OS/parsers can:
- Hold connections and worker pools.
- Slow down scans and cause false positives due to environment noise.
- Create heavy load when run concurrently.
- Affect other users on shared staging.

If time-based checks are needed, perform them in an isolated environment with **hard timeouts**, small iteration counts, and controlled CPU/DB resources; use instrumentation or query logging in tests to prove root cause. Do not run destructive time-based variants on production.

## 12. DAST detection: distinguishing signals from evidence

| Signal | May suggest | Cannot prove by itself |
| --- | --- | --- |
| SQL syntax error | Input affects query parsing | Whether SQLi is exploitable and with what impact |
| Response body differs from baseline | Different logic branch or parser | Injection (could be cache/validation) |
| Response delay | Expensive query/blocked thread | Blind injection (could be jitter) |
| HTTP `500` | Unhandled error | Root cause is SQL/OS/template |
| HTTP `403`/`429` | WAF/auth/rate control | Backend code is safe |
| Reflected input in HTML | Input appears in output | Browser executes script |
| Browser DOM unsafe effect | Client-side parse/DOM sink | Server SQLi/XXE |
| DB state differs | Side effect | Injection (could be normal mutation) |
| Controlled test callback | Server-side fetch/callback | File read/RCE or exfiltration |
| Error mentions `XPath`/`template` | Interpreter path touched | Exploitability across all contexts |

### 12.1. Positive and negative controls

A good detector needs:
- A valid input to confirm the endpoint works.
- Another data-differing input that does not alter grammar to see business variation.
- A targeted probe at the suspected parser boundary.
- A way to verify the scanner actually reached the sink.
- Control requests over time if measuring latency.

Do not use a single differing HTTP response as sole proof.

### 12.2. Confidence is a property of evidence

You can record:
- **High confidence:** Source→sink observed via instrumentation and input alters query grammar/DOM execution in tests; consistently reproducible.
- **Medium:** Multiple corroborating signals, but parser-level path not yet verified.
- **Low:** A suspicious error/timing/reflection requiring further review.

This is an illustrative rubric; official classification depends on policy, risk context, and concrete evidence.

## 13. SQL injection: DAST tests the parameterization boundary

An input enters:

```text
GET /api/customers?email=...
   -> router
   -> validated email
   -> repository query
   -> driver / SQL parser
```

**Unsafe** query:

```python
sql = "SELECT id FROM customers WHERE email = '" + email + "'"
conn.execute(sql)
```

Safer query with SQLite:

```python
conn.execute(
    "SELECT id FROM customers WHERE email = ?",
    (email,),
)
```

### 13.1. What does DAST test?

- Valid values containing apostrophes retain their data meaning.
- Wrong types/overlong fields are rejected per schema.
- No raw SQL syntax exceptions appear in public responses.
- Unknown `sort`/`filter operator` outside policy is rejected.
- Search results do not exceed tenant/record authorization.
- Query time/result counts are bounded.
- Input does not alter query structure, verified via server-side test instrumentation when available.

**A single quote returning `500` is a candidate for investigation, not proof of SQLi by itself.** It could be an input validation bug or unsafe parsing in another library.

### 13.2. Parameterized `WHERE` does not protect raw `ORDER BY`

```javascript
// DO NOT: filter value bound, sort raw.
const sql =
  "SELECT id FROM orders WHERE tenant_id = $1 ORDER BY " +
  req.query.sort;

await pool.query(sql, [principal.verifiedTenantId]);
```

A DAST test selecting a `sort` outside the business allowlist can expose that query syntax is influenced. Fix:
- Map approved sort keys to trusted columns.
- Map `asc/desc` to trusted literals.
- Continue binding scalar values.
- Enforce tenant/field authorization.
- Add regression tests on generated SQL/params.

### 13.3. Stored procedures/ORMs remain in scope

A raw HQL/JPQL string or stored procedure with dynamic SQL inside can still suffer injection. DAST only sees the outer API; SAST/code review or DB instrumentation is needed to verify downstream sinks.

**Do not use "already using an ORM" as an exemption from scanning**, though avoid false positives when the query builder parameterizes all values and structure comes from a server-owned allowlist.


## 14. NoSQL injection: object structure can be a query language

In MongoDB or document databases, a JSON object is not always pure data. Keys controlling operators, projections, or aggregation stages can become **query grammar**.

Example to avoid:

```javascript
// DO NOT: let the client dictate the entire query structure.
const filter = req.body.filter;
const rows = await db.collection("orders")
  .find(filter)
  .toArray();
```

A safer typed filter:

```javascript
const ALLOWED_STATUSES = new Set(["NEW", "PAID", "SHIPPED"]);

function buildFilter(input, principal) {
  if (
    !input ||
    typeof input !== "object" ||
    Array.isArray(input) ||
    typeof input.status !== "string" ||
    !ALLOWED_STATUSES.has(input.status)
  ) {
    throw new TypeError("Invalid filter");
  }

  return {
    tenantId: principal.verifiedTenantId,
    status: { $eq: input.status },
  };
}
```

### 14.1. What should DAST check?

- Schema does not accept objects/lists where business logic expects scalars.
- Unknown filter fields and operator keys are rejected before the query.
- No direct spreading/merging of `req.body.filter` into trusted tenant scope.
- Filters for tenant A do not alter queries for tenant B.
- Pagination/projection and aggregation complexity are bounded.
- DB errors do not leak raw query internals.
- Candidate findings are reviewed using the **actual generated filter** in the test harness.

**A different response when changing JSON type is not automatically NoSQL injection**: a schema validator may intentionally reject it; tests must show query structure is influenced outside policy.

### 14.2. Aggregation/search DSLs must also be scanned

An API allowing clients to send raw `pipeline`, `query DSL`, or `filterExpression` can expose unintended operations even without string concatenation. DAST must test **grammar capabilities and output authorization**, not just quotes as in SQL.

## 15. OS command and argument injection: testing without running harmful commands

Backends may invoke:
- Image/video converters.
- Archive tools.
- PDF generators.
- Git/SSH clients.
- File indexers.
- System diagnostics.

A risky pattern:

```python
# DO NOT:
import os

os.system("convert " + user_filename + " output.png")
```

Right defensive direction:
- Fixed executable.
- `subprocess.run` with an **argument array**, `shell=False`.
- Server-generated paths in a working directory.
- Allowlisted flags/options.
- Reject filenames interpreted as CLI options.
- Process sandbox, low privilege.
- Timeout/CPU/memory quotas.
- Network egress restriction.

```python
import subprocess

def convert_file(input_path, output_path, output_format):
    allowed = {"png", "webp"}
    if output_format not in allowed:
        raise ValueError("Unsupported format")

    # input_path/output_path are generated and validated by the server beforehand.
    return subprocess.run(
        [
            "/usr/local/bin/image-converter",
            "--input", input_path,
            "--output", output_path,
            "--format", output_format,
        ],
        shell=False,
        check=True,
        timeout=10,
        capture_output=True,
    )
```

### 15.1. DAST oracle without executing unwanted OS commands

In a test environment, use a **fake executable/spy adapter** that only records `argv` and defined side effects. When sending inputs with special characters or values outside the allowlist:
- Tool invocation does not occur or args retain exact structure.
- No shell is launched.
- Unknown flags/options are rejected.
- No writes occur to paths outside the sandbox.
- Public responses do not leak sensitive stdout/stderr.

**Never use commands that delete files, download code, or call the real Internet as a testing standard.** If parser-level command injection verification is needed, use a low-privilege isolated test tool and an observable harmless marker behavior.

### 15.2. `shell=False` does not automatically prevent argument injection

If the user controls an option-shaped argument and the CLI parses it as a flag, the program can still act unintendedly. DAST must test domain allowlists of options/filenames and argv structure, not just shell metacharacters.

### 15.3. Finding bugs even when the application does not use a shell

Flaws can reside in:
- Wrappers passing an argument string to a shell script.
- Tools reading unintended config files.
- Unsafe environment/working directory.
- Tools with their own input language.
- Filenames becoming options through positional args.

Combine DAST with code review and runtime invocation traces.

## 16. Server-side template injection and expression languages

SSTI occurs when **untrusted data becomes template source**, compiled/evaluated instead of passed as a variable.

Wrong design example:

```python
# DO NOT: user-controlled template source.
from jinja2 import Environment

template = Environment().from_string(user_supplied_text)
output = template.render(customer=customer)
```

Safer design:

```python
# Template source managed by the application.
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(["html", "xml"]),
)

template = env.get_template("invoice.html")
output = template.render(
    display_name=user_supplied_text,
)
```

Examples only illustrate data-vs-template-source. Template loader paths, `autoescape`, safe-string markers, secret exposure, and renderer privileges must still be checked. **A template sandbox is not an absolute security boundary** if untrusted users are allowed to write template source.

### 16.1. How does DAST test?

- Expression-like input renders as literal data inside a valid template.
- No template compilation errors caused by user text.
- Any custom template feature has a clear allowlist/rule.
- No private server objects/secrets rendered to the client.
- No network/filesystem access outside policy.
- Runtime template source is not taken directly from a user field unless business logic allows it.

An "evaluated" string in output may suggest SSTI, but must be verified not to be a business expression feature or client-side evaluation. Use synthetic local fixtures and safe engine introspection when needed.

### 16.2. Expression injection goes beyond Jinja

Spring Expression Language, OGNL, JSP EL, MVEL, rule engines, spreadsheet-style formulas, and user-defined filter DSLs have different grammars/capabilities. Do not use a single generic payload set to automatically infer injection across all engines.

## 17. XSS in DAST: reflected, stored, and DOM-based

XSS occurs when untrusted content becomes executable browser markup/script in an inappropriate context.

| XSS type | Typical flow | What DAST needs to observe |
| --- | --- | --- |
| Reflected | Input→immediate HTML response | Output context + browser execution |
| Stored | Input→DB→another page | Write/read back within test account/tenant |
| DOM-based | Client code uses URL/DOM data | Runtime JS/DOM sink behavior |
| Template-generated | Server renders untrusted value | Autoescape + context transitions |
| Rich HTML | User permitted restricted markup | Sanitizer policy + browser DOM |

### 17.1. Reflection does not equal execution

A response containing the exact test string such as:

```text
<b>hello & goodbye</b>
```

may be:
- Encoded to display as text.
- Appearing inside a JSON string.
- Inserted into an HTML attribute.
- Preserved by a sanitizer as an allowed markup subset.
- Executed by the browser if it lands in a dangerous sink.

DAST must know the **output context**. Seeing reflection alone does not prove XSS.

### 17.2. Safe testing in a browser test harness

- Use synthetic markers/fixtures approved by the team.
- Inspect the rendered DOM, not just raw HTML responses.
- Instrument sinks such as `innerHTML`/`outerHTML`/`insertAdjacentHTML`, dynamic event handlers, URL schemes, and custom rendering helpers.
- For plain text, expect `textContent` or autoescape.
- For rich HTML, assert allowed elements/attributes/schemes and that disallowed constructs do not appear after sanitization.
- Never exfiltrate cookies/session tokens in tests.

### 17.3. Stored XSS requires testing the full workflow

For example:
1. A user/editor in tenant A saves a note containing a marker.
2. The detail page or admin review reads the note.
3. DAST uses the appropriate browser context to observe the DOM.
4. Verify the marker is not treated as executable syntax.
5. Clean up the note and audit test data.

**Do not use a real admin to "wait for someone to open the note".** Use a synthetic admin/test account and a separate environment.

### 17.4. Trusted Types/CSP complement but do not replace context encoding

A CSP or Trusted Types policy can reduce XSS impact on some sinks/browsers, yet direct unsafe DOM insertion and server-side output encoding still must be fixed. DAST must distinguish a **sink bug** from **mitigation prevented execution**.

## 18. LDAP and XPath/XQuery injection: testing the right parser

### 18.1. LDAP filter injection

An application concatenating `user_id` into an LDAP filter source:

```python
# DO NOT:
filter_text = "(uid=" + user_id + ")"
```

should use a library escaping **LDAP filter values** or an equivalent query API, restricting fields/operators to code-managed ones. LDAP distinguished names (DN) have a different grammar/escaping.

DAST checks:
- Valid values containing special characters are still found accurately.
- Query filters do not expand beyond the approved predicate.
- Directory query time/result limits.
- Authentication/authorization for directory lookups.
- Parser errors do not leak raw filters.

### 18.2. XPath variables

```python
# DO NOT:
expr = "//user[@id='" + requested_id + "']"

# DO (lxml example):
matches = root.xpath(
    ".//user[@id = $wanted]",
    wanted=requested_id,
)
```

XML escaping does not replace XPath variable binding. If an API allows arbitrary XPath, that is a query capability requiring separate threat modeling and allowlisting.

### 18.3. Record the exact level of proof

An XML/XPath parse error may be caused by malformed input, without proving the user altered query semantics. A quality DAST finding should include:
- Source parameter.
- Interpreter context.
- Observation/differential behavior.
- Trace to the filter/evaluation API in the test stack.
- Business impact/permissions.
- Fix via parser-appropriate escaping/binding.

## 19. XML/XXE and parser/resource injection

XXE occurs when an XML parser processes external entities or resource loading disallowed by policy. Risks include file/resource access, SSRF, and resource exhaustion.

**Root countermeasures:**
- Disable DTD/external entities when business logic does not need them.
- Disable external schema/resource resolution per policy.
- Use secure parser configuration, explicit limits for depth/size/expansion.
- Run importers with least privilege, network egress deny, and filesystem sandbox.

### 19.1. Safe DAST testing

In a test environment:
1. Have a valid XML fixture as a positive control.
2. Have a synthetic XML fixture attempting to trigger external resource behavior per parser contract.
3. Use a **local fake resolver** or approved fixture callback endpoint.
4. Expect the parser to reject external references **before network/file access**.
5. If an outbound request occurs in the sandbox, record evidence and check config.
6. Bound XML size/depth/time to avoid DoS.
7. Never read real system files, metadata credentials, or internal services.

**There is no need to exploit reading real data to prove a parser loaded external resources against policy.**

### 19.2. XML parser version is a factor

A dependency update can change default behaviors. Regression suites must run on the actual deployed parser/library/runtime version with deployed configuration. Grepping code for `resolve_entities=False` or an equivalent option is insufficient if another parse path exists.

## 20. GraphQL: documents, variables, resolvers, and query complexity

GraphQL has two points to separate:
1. **GraphQL query source:** user input must go into variables rather than being concatenated into the GraphQL document if the app builds queries.
2. **Resolver sink:** args can flow into SQL/NoSQL/LDAP/search expressions. At that downstream parser, binding/typed builders are still required.

```javascript
// Client GraphQL variables example, not concatenating raw term into query source.
const document = `
  query Search($term: String!) {
    search(term: $term) { id title }
  }
`;
const data = await client.request(document, { term });
```

Using GraphQL variables does not guarantee the resolver does not subsequently concatenate `args.term` into SQL.

### 20.1. Active scans must understand the schema

- Enumerate only **in-scope** operations.
- Supply type-valid variables and required arguments.
- Use different accounts/roles.
- Do not send raw unbounded depth/aliases like a load test.
- Check field authz, tenant scope, pagination.
- Mutate variables by parser boundary.
- Test query complexity/cost limits as a separate security control.

### 20.2. A GraphQL endpoint has only one URL

A crawler seeing `POST /graphql` knows nothing about dozens of query/mutation operations. DAST coverage must track **operation name, field path, and resolver**. Scanning only anonymous introspection responses can miss all authenticated business flows.

### 20.3. Error semantics and information leakage

A GraphQL response may return HTTP 200 yet contain an `errors` array. Detectors must parse the application-level error contract, not just HTTP status; simultaneously avoid logging raw resolver exceptions/SQL text.

## 21. Prompt injection and LLM tool abuse: traditional DAST is not enough

An assistant/agent may consume:
- User prompts.
- Retrieved documents.
- Web pages or emails.
- Tool responses.
- File attachments.
- DB records previously written by end users.

Untrusted content may contain instructions impersonating trusted instructions to get the agent to call out-of-scope tools, leak secrets, or alter workflows. This is **prompt injection**, yet differs from SQL/XPath parser injection: there is no single syntax delimiter or stable response oracle across all models/tools.

### 21.1. Agent test harnesses must have a policy oracle

Invariants to verify:
- Untrusted content does not grant additional tool permissions.
- The agent only invokes tools allowed for the principal/task.
- Tool arguments pass schema, resource authorization, and size limits.
- Private/secret data is not sent to unapproved destinations.
- High-impact actions require approval per policy.
- Tool-call retries have budgets and idempotency.
- Outcomes are evaluated against policy, not just a polite answer.

### 21.2. Safe testing model

Use:
- Synthetic private markers that are not real secrets.
- Fake destinations/webhooks in a local sandbox.
- Read-only mock APIs with auditing.
- Multi-tenant test accounts.
- Deterministic tool-authorization assertions.
- Repeated sampling when model behavior is nondeterministic.

**An HTTP scanner seeing only a response string does not prove tool authorization is right or wrong.** Actual tool-call decisions and side effects must be observed.

### 21.3. LLM agents and network egress

If an agent has a generic HTTP tool, an egress gateway/allowlist can reduce calls to unapproved hosts, but **does not protect against sending the wrong data to an approved API**. Tool policy and data minimization are essential layers.

## 22. Blind injection, out-of-band evidence, and collector control

Some injections do not immediately alter the response:
- DB query fails, but the error is hidden.
- A worker processes the request asynchronously.
- XML parser loads a resource, yet the app still returns success.
- A code path only writes to a log or queue.
- A delayed operation does not appear immediately in the response.

DAST may need an **instrumented sandbox** or an organization-managed **out-of-band (OOB) collector**.

### 22.1. Use only authorized collectors

A collector should:
- Use a domain/endpoint owned by the security team within the test environment.
- Never receive PII, tokens, or file contents.
- Accept a **unique synthetic marker/testcase ID** as evidence.
- Limit request counts and use short retention.
- Never send probes to arbitrary public domains.
- Maintain request correlation to separate background noise from test events.

Use external third-party callback services only with data/scope approval; never let a scanner send traffic to an arbitrary out-of-scope service by default.

### 22.2. OOB callback does not equate to RCE

An observed DNS/HTTP callback can prove the server performed an unexpected name resolution or request. It **does not by itself prove file read, SQL exfiltration, RCE, or privilege escalation**. Report the exact observed capability, runtime path, and business permissions.

### 22.3. Timing is insufficient without controls

For blind/time-based signals:
- Measure multiple times with baselines/controls.
- Analyze jitter, caches, and busy workers.
- Separate HTTP timeouts from actual backend cancellation.
- Use DB/runtime instrumentation when available.
- Avoid long delays or many simultaneous probes.

**One slower request does not prove injection.**

## 23. Second-order injection: when input executes in another request

An application may store input safely via parameterized INSERT, then a worker or admin page mishandles it later.

```mermaid
flowchart TD
    A["DAST stores synthetic test value"] --> B["API validation + DB insert"]
    B --> C["DB / queue / object storage"]
    C --> D["Later worker / admin renderer"]
    D --> E{"Downstream parser"}
    E --> F["SQL / template / HTML / XML sink"]
    F --> G["State or browser observation"]
    G --> H["DAST correlates by test case ID"]
```

### 23.1. Why do immediate scanners miss it?

- The bug triggers 5 minutes later or on an hourly cron.
- Results only appear in a downloaded report.
- Admin pages are only viewed when another role logs in.
- A queue consumer writes output to object storage.
- A saved filter is used during batch export.

**Workflow-aware DAST** is needed:
1. Create a test record with a marker.
2. Wait for job state within a known time/budget.
3. Download/observe output using the appropriate test principal.
4. Verify security invariants.
5. Clean up and reset.
6. Record the relation between initial source and final sink.

### 23.2. Second-order SQLi and stored XSS differ

If a saved sort expression is concatenated into SQL by a worker, the issue is query-source injection. If a user note is rendered by an admin page as active HTML, the issue is stored XSS. Both require correlation between the write event and later consumption.

### 23.3. Do not write payloads into production waiting for users to open them

Never plant stored XSS/SSTI payloads in real data waiting for admins or customers to view. Use synthetic tenants/roles in a sandbox. If a production vulnerability is suspected, follow the organization's disclosure/incident workflow.

## 24. Injection, validation, encoding, and authorization must not be conflated

In DAST, a 400 or 422 response can show schema validation blocking input. This is valuable, yet insufficient to verify all sinks are protected.

| Boundary | Standard control | What DAST checks |
| --- | --- | --- |
| SQL value | Driver parameterization | Values do not alter SQL structure |
| SQL identifier | Business allowlist + identifier API | Unknown sort/column rejected |
| NoSQL filter | Typed filter builder | Raw operator objects not forwarded |
| Shell/CLI | Fixed binary + argv + option allowlist | User cannot inject new commands/flags |
| XPath | Variable binding | User cannot alter expression grammar |
| LDAP filter | Context-specific filter escaping | Special values do not alter filter |
| Template | Trusted template source + variable binding | User text is not compiled |
| HTML output | Context encoding/DOM safe API | Browser does not interpret text as script |
| XML | Secure parser options | External resources are not loaded |
| GraphQL | Variables + resolver binding | Multi-parser boundaries stay safe |
| LLM tools | Tool schema + authz + approval | Untrusted content does not widen tool privileges |
| Resource access | Authn/authz/tenant scoping | Caller cannot read/edit unauthorized resources |
| Availability | Limits, timeout, quotas | Requests stay within budget |

### 24.1. Escaping must match context

- HTML text escaping is insufficient for JS string literals.
- URL percent-encoding does not replace host/scheme allowlists.
- SQL escaping does not replace XPath escaping.
- CSV quoting does not automatically prevent spreadsheet formula execution.
- Shell quoting does not replace argument/option allowlists.
- JSON serialization does not automatically turn a raw Mongo filter object into a data-only value.

DAST findings must pinpoint the **parser context** for proper remediation, rather than proposing a generic `sanitizeInput` function.

## 25. The scanner does not own business logic

A `POST /api/transfers` route may transfer money, while `POST /api/search` may only return results. The scanner does not know semantics from HTTP method/path alone. Needed:
- Developer route annotations or curated operations.
- Test environments with fake providers.
- Whitelisted safe mutations.
- Review of state-changing endpoints before active scans.
- DB/queue cleanup and action limits.
- Distinction between destructive scans and contract validation.

### 25.1. Request risk map

| Request type | Relative risk level | Suggestion |
| --- | --- | --- |
| GET static resources | Usually low | Passive/limited crawler |
| GET search/filter | Can be resource-intensive | Input/rate limits |
| POST read-only query | Depends on business semantics | Verify no side effects |
| POST create | Alters DB/state | Synthetic tenant + cleanup |
| PUT/PATCH | Modifies data | Isolated fixtures |
| DELETE | Destructive to state | Disable in generic scans |
| Import/upload | Parser/cost and storage | Strict file/input budget |
| External delivery | Sends email/SMS/webhook | Fake provider, no real side effects |
| Admin operation | Privileged changes | Manual approval + dedicated sandbox |
| LLM tool action | Side effects/trust boundaries | Tool mock + policy oracle |

**Do not hard-code "GET is always safe"**: a poorly designed application may use GET to trigger side effects or expensive queries. Inspect the actual endpoint.


## 26. Tool selection and DAST campaign design

DAST tools may be web proxies/scanners like **OWASP ZAP**, enterprise DAST platforms, browser instrumentation, API security testing platforms, or custom harnesses written for business operations.

Do not choose a tool solely by rule/payload count. Evaluate:
- Support for authentication/cookies/CSRF/token refresh.
- REST/OpenAPI/GraphQL/API workflows.
- SPA JavaScript browser crawling.
- JSON nested fields, arrays, multipart, and custom headers.
- Auth role coverage.
- Passive/active modes and scan policies.
- Scope/host/path exclusions.
- Concurrency, timeouts, stop conditions.
- Report format, API, reproducibility, and CI exit codes.
- False-positive handling, severity rules, suppression.
- Out-of-band collector integration **with approval**.
- Runtime and browser compatibility.
- Processes for updating scanner rules/plugins and testing the scanner itself.

### 26.1. The scanner itself is a privileged dependency

DAST may hold session tokens and send requests to the system. Therefore:
- Run in an isolated runner/namespace.
- Tokens have least privilege and short lifetimes.
- Do not mount production secrets.
- Network scope reaches only the test target/approved collector.
- Pin scanner image/plugin versions when reproducibility is required.
- Review rule-pack updates.
- Limit resources and egress.
- Manage logs/evidence under data retention policies.

A compromised scanner can cause harm like a privileged client, not just a report-generating utility.

### 26.2. Rule coverage and parser coverage are not the same

A rule named SQL injection might only apply to URL-encoded query params, without necessarily testing:
- JSON body nested properties.
- GraphQL variables.
- Multipart form fields.
- DB-stored filters.
- Async workers.
- Features requiring CSRF/stateful workflows.

Explicitly record **operation × field × role × test family × execution depth** tested.

## 27. OWASP ZAP: example automation plan for a passive baseline

**OWASP ZAP** is a DAST proxy/scanner capable of spidering, passive scanning, active scanning, and running an automation framework. To illustrate a low-risk initial step, a plan can be defined for **an internal test target** in an authorized environment.

Example **for design reference** (verify schema/job options against the actual ZAP release before use):

```yaml
# dast-passive.yaml -- ONLY for an approved test target.
env:
  contexts:
    - name: test-app
      urls:
        - "http://app:8080"
      includePaths:
        - "http://app:8080/.*"
      excludePaths:
        - "http://app:8080/api/transfers/.*"
        - "http://app:8080/api/delete/.*"

jobs:
  - type: spider
    parameters:
      context: test-app
      maxDuration: 1

  - type: passiveScan-wait

  - type: report
    parameters:
      template: traditional-json
      reportDir: /zap/wrk
      reportFile: dast-passive.json
```

### 27.1. What the above template does and does not do

- Defines the HTTP target context inside a Docker/test network.
- Spiders with a duration limit.
- Waits for passive scan completion.
- Outputs results for triage.

However:
- It does not log in with test accounts.
- It does not configure the SPA Ajax spider.
- It has no active injection probes.
- It does not prove post/JSON/GraphQL coverage.
- It does not guarantee excluded paths are never requested by workflows outside the spider.
- It has no network-level enforcement against out-of-scope requests.
- It does not pin scanner image/plugin versions.
- It does not validate alert rules and exit gates.

**Do not blindly apply this plan to production.** Use ZAP Automation Framework schema validation, version-specific docs, explicit target/scan policies, and staging/ephemeral environments.

### 27.2. Why is a passive baseline a good first step?

It helps:
- Verify the application is reachable.
- Record initial crawl coverage.
- Spot raw errors, headers, cookies, information leaks.
- Establish integration with the reporting pipeline.
- Create a baseline for classifying new findings.

Yet **actually scanning for injection requires targeted active tests and integration oracles**. A passive report alone does not support concluding "SQLi/SSTI/XXE tested".

### 27.3. Reliability limits of illustrative configurations

Job/parameter/report template names can vary across ZAP releases and add-ons. In a real project:
1. Pin a verified tool image digest/version.
2. Validate the plan using that release's CLI/automation validator.
3. Run against a stub app/local ephemeral target.
4. Check that the generated report exists and contains traffic.
5. Only after passing the gate, enable scoped active scans.

A YAML file that parses successfully yet causes the scanner **to skip a job** must not be counted as a DAST PASS.

## 28. Active scan: specific policy, do not enable "every rule on every route"

Active scans may include rules for SQL injection, XSS, command injection, path traversal, SSRF, templates, XML, and other families. Not every rule fits every target.

A scan policy needs to specify:

| Attribute | Example value | Why |
| --- | --- | --- |
| Scope | `http://app:8080/api/search` | Only safe operations |
| Allowed methods | GET, read-only POST per contract | Avoid side effects |
| User identity | `scanner-viewer-A` | Never use real admin |
| Scan types | SQLi/XSS/NoSQL candidate checks | Match parser |
| Attack intensity | Low/medium in sandbox | Reduce load |
| Max requests | Per approved resource budget | No infinite fuzzing |
| Max concurrency | 1–2 jobs initially | Limit DB/thread pressure |
| Max duration | Per endpoint/campaign | Enforce stop condition |
| Max input bytes | Bounded near schema limits | Avoid oversized DoS |
| Timing rules | Disabled by default outside isolated env | Avoid load/false positives |
| OOB callbacks | Approved local collector only | Do not send data externally |
| Excluded paths | Payments/role mutations/dangerous uploads | Do not corrupt state |

**Values in the table are design guidelines, not a ZAP configuration object.** Budget sizes must be determined per test environment and SLO, not guessed from defaults.

### 28.1. Scan policies should attach to route classes

For example:
- `/api/catalog/search`: permit some SQL/search probes, with small rate/timeout.
- `/api/profile/update`: contract/encoding tests with test data only, no raw destructive fuzz.
- `/api/payment/charge`: exclude from generic active scans; use fake provider + dedicated tests.
- `/api/import/xml`: controlled parser fixtures/size limits only, no broad active upload.
- `/api/admin/users`: test roles in a dedicated sandbox, never scan with production admin credentials.

### 28.2. Layer up gradually

Suggested progression:
1. Passive baseline.
2. Authenticated routes coverage.
3. Targeted benign contract probes.
4. Parser-specific active checks on non-destructive routes.
5. Workflow-aware tests with state/roles.
6. Separately authorized resource/timing/OOB tests.
7. Human validation for significant findings.

A "maximum strength" rule pack scanning every route simultaneously is usually **less reliable and riskier** than scoped, evidence-backed test cases.

## 29. Small Python DAST harness for a GET endpoint in a sandbox

There are situations where generic tools lack enough knowledge of business contracts. A small harness helps test **valid values, validation, and authorization** without exploit payloads.

Example against an endpoint **owned by the team** `http://127.0.0.1:8080/api/catalog/search`:

```python
import os
import requests

BASE = "http://127.0.0.1:8080"
SEARCH_PATH = "/api/catalog/search"

class ContractFailure(AssertionError):
    pass

def safe_get_search(term: str, token: str):
    # Only use against a prepared local test server.
    if type(term) is not str or len(term) > 120:
        raise ValueError("Unsupported test input length")

    response = requests.get(
        BASE + SEARCH_PATH,
        params={"q": term},
        headers={"Authorization": "Bearer " + token},
        timeout=(2, 5),
        allow_redirects=False,
    )
    if response.status_code not in (200, 400, 422):
        raise ContractFailure(
            "Unexpected status code: " + str(response.status_code)
        )
    return response

def run_contract_cases(token: str):
    # Synthetic data, not exploit payloads.
    cases = [
        "report",
        "O'Connor",
        "café",
        "<b>sample</b>",
    ]

    results = []
    for term in cases:
        response = safe_get_search(term, token)
        results.append({
            "case_kind": "synthetic_search_term",
            "length": len(term),
            "status": response.status_code,
            "request_id": response.headers.get("X-Request-ID"),
        })
    return results

if __name__ == "__main__":
    token = os.environ.get("DAST_TEST_TOKEN")
    if not token:
        raise SystemExit("Missing ephemeral test token")
    print(run_contract_cases(token))
```

### 29.1. What this sample code intentionally does **not** do

- Does not auto-crawl domains outside `127.0.0.1`.
- Does not send impactful SQL/OS commands.
- Does not invoke destructive methods.
- Does not use long waits or high concurrency.
- Does not inspect private response bodies/log secrets.
- Does not conclude "safe against SQLi" from receiving `200` or `422`.

The sample uses `requests` as an external dependency chosen for the test harness; it requires version pinning/integrity and running against a real local test server. `response.json()`/schema/tenant assertions still need to be added per API contract.

### 29.2. Do not print tokens into CI reports

The token is read from environment test credentials without logging its value. In real systems:
- Use ephemeral OAuth/test identities.
- Maintain expiry/rotation.
- Prevent untrusted PR jobs from accessing secrets.
- Restrict permissions.
- Scrub HTTP headers and full URLs.
- Do not record raw responses containing PII.

### 29.3. Add semantic difference checks between baseline and probes

More meaningful assertions than `status==200` alone:
- Searching `"O'Connor"` returns the exact record containing the apostrophe as data.
- Does not return extra records due to altered query syntax.
- Tenant A cannot see tenant B's data.
- Response JSON schema and pagination are correct.
- Driver instrumentation in tests shows fixed query text and separate params.

Doing so requires a properly seeded dataset; do not infer behavior from HTTP status alone.

## 30. Regression harness with a fake database/query adapter

DAST observes the **running application**, while developers should have internal tests checking root cause at the query sink. The two layers complement each other.

Example Python unit test with a fake driver:

```python
from dataclasses import dataclass

@dataclass
class Call:
    sql: str
    params: tuple

class FakeDB:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params):
        self.calls.append(Call(sql, tuple(params)))
        return []

def find_customer(db, tenant_id, email):
    return db.execute(
        """
        SELECT id, email
        FROM customers
        WHERE tenant_id = ? AND email = ?
        """,
        (tenant_id, email),
    )

def test_user_text_is_bound_value():
    db = FakeDB()
    find_customer(db, "tenant-A", "O'Connor")

    assert len(db.calls) == 1
    command = db.calls[0]
    assert "O'Connor" not in command.sql
    assert command.params == ("tenant-A", "O'Connor")
    assert "tenant_id = ?" in command.sql
```

**Limitation:** This test only verifies the code calls the driver with a SQL template + params. It does not test actual DB driver behavior or the authentication source of `tenant_id`. An integration test with the exact driver/dialect and user principal is required.

### 30.1. Bounded failure tests are better than fuzz payloads

When a scanner finds a bug in `sort`:
- Write a unit test rejecting sorts outside the allowlist.
- Write an integration test verifying SQL source contains no raw `sort`.
- Write an authorization test for approved sort fields.
- Run a minimized DAST scan scenario.
- Link back to the source finding and fixed build.

A specific regression test for an invariant usually runs faster and is more reliable than keeping hundreds of untargeted probe sequences.

## 31. Integrating DAST into CI/CD across tiers

```mermaid
flowchart TD
    A["Commit / PR"] --> B["SAST + unit/security tests"]
    B --> C["Build tested artifact"]
    C --> D["Ephemeral test environment + synthetic data"]
    D --> E["Health / authenticated coverage check"]
    E --> F["DAST passive baseline"]
    F --> G["Targeted active parser-specific checks"]
    G --> H["Collect report + sanitized evidence"]
    H --> I{"Policy gate"}
    I -->|"Pass or approved exception"| J["Promote to next stage"]
    I -->|"Untriaged high-risk issue / unsafe scan"| K["Stop + triage"]
    J --> L["Scheduled deeper scan / canary verification"]
    M["Kill switch + resource budgets"] --- G
```

### 31.1. Gate classification

| Stage | Scan type | Suggested conditions |
| --- | --- | --- |
| Developer local | Unit/integration security tests | Fast, deterministic |
| PR | Passive DAST and curated read-only probes | Bounded, ephemeral |
| Main/nightly | Authenticated active scan with policy | Larger but isolated |
| Pre-release | Workflow-aware scans, browser/GraphQL/import | Dedicated staging |
| Scheduled deep scan | Complex time/OOB tests with approval | Resource limits, human review |
| Production | Observation/approved checks | Never auto-enable destructive active scan |

### 31.2. Gating should not rely solely on alert counts

A fail gate policy can check:
- Scanner completed with **minimum coverage**.
- Authentication healthy.
- Target build ID matches.
- No new confirmed high-risk injections.
- Exceptions have not expired.
- Report artifact has valid schema/metadata.
- No scope/side-effect violations.

A job returning exit code 0 yet **making no requests**, or getting logged out and only scanning the login page, must be treated as **incomplete** rather than a security pass.

### 31.3. Block dangerous workflows upfront

PRs from untrusted forks should not automatically receive scanner admin tokens or access to shared staging containing sensitive data. Run artifacts in isolated environments with least privilege and no mounted production credentials. Review GitHub/GitLab CI permissions, workflow triggers, and secret exposure before enabling scanners.

## 32. Workflow for handling scan results in the pipeline

A suggested triage lifecycle:

```text
DISCOVERED
   -> NORMALIZED
   -> DEDUPLICATED
   -> NEEDS_VALIDATION
       -> CONFIRMED
       -> FALSE_POSITIVE (with evidence)
       -> NOT_REPRODUCIBLE (time-bound)
       -> INSUFFICIENT_COVERAGE
   -> ASSIGNED
   -> FIX_IN_REVIEW
   -> VERIFIED_FIXED
   -> CLOSED
```

Example states belong to workflow governance; they are not mandatory enums of a specific tool.

### 32.1. De-duplicate by root cause

A flaw in helper `buildRawOrderBy` may be reported across 20 URLs by the scanner. Merge them into one **root-cause finding** if dataflow/sink share the same cause, while preserving affected routes, roles, and coverage.

Conversely, two alerts with similar text on the same URL coming from two distinct sinks (SQL vs search DSL) should not be merged just because they share a parameter name.

### 32.2. Baselines and suppressions

When introducing DAST to a system with a backlog:
- Store existing findings by build and risk.
- Prioritize **newly introduced confirmed issues** in PR gates.
- Old issues still need owners/SLAs, never ignored forever.
- Suppressions require reason, evidence, scope, expiry, and approver.
- Never turn every old issue into "false positive" just to make the gate green.

### 32.3. Do not block all PRs on scanner infrastructure failure without a clear policy

If the scanner is unavailable, record `SCAN_INCOMPLETE`. Depending on criticality, the pipeline can:
- Fail closed for high-risk releases.
- Allow approved/time-bound overrides.
- Retry once within bounds.
- Defer promotion until security evidence is obtained.

**Never return `PASS` for a job that did not run**, and do not allow endless scan retries to exhaust CI resources.

## 33. Evidence: reports must be sufficient for developers to reproduce

A finding should contain:

| Field | Content |
| --- | --- |
| Finding ID | Traceable identifier |
| Target build | Commit/image digest/version |
| Operation | Method + route template, GraphQL operation if any |
| Role/tenant | Synthetic account context |
| Input location | Query/body JSONPath/header/multipart field |
| Parser/sink hypothesis | SQL, MongoDB, XPath, HTML, etc. |
| Observation | Status/body diff, sanitized error, DOM, audit callback |
| Baseline/control | Expected positive request and controls |
| Confidence | Evidence-based, not just scanner severity |
| Impact | Actual privileges/data affected |
| Scope/safety | Test env, max attempts, no production data |
| Reproducer | Synthetic fixture or generator |
| Root cause | Source→sink path after manual review |
| Remediation | Parameter binding, typed builder, output encoding, etc. |
| Regression | Tests and policy gate |
| Owner/status | Assignee, SLA |

### 33.1. Illustrative JSON format

```json
{
  "finding_id": "DAST-EXAMPLE-017",
  "build_id": "test-build-42",
  "operation": "GET /api/catalog/search",
  "input_path": "query.q",
  "test_role": "viewer-tenant-A",
  "category": "sql_injection_candidate",
  "confidence": "medium",
  "observation": "unexpected_sql_error_code",
  "status": "needs_manual_validation",
  "reproducer": "synthetic-case-search-apostrophe",
  "raw_request_included": false,
  "secrets_included": false
}
```

This is a **candidate** example, not a confirmed finding; `unexpected_sql_error_code` alone does not prove SQLi. Do not adopt scanner severity as confidence without examining actual evidence.

### 33.2. What data must not go into issue trackers?

- Production cookies/access tokens.
- Raw auth headers or API keys.
- PII/customer records.
- Unredacted DB query results.
- Internal private documents.
- Cloud credentials.
- Raw prompts containing secrets.
- Arbitrary OOB requests carrying sensitive data payloads.

Replace with a minimized synthetic fixture preserving structural properties, plus a protected trace ID if needed for investigation.

## 34. Manual validation: from alert to confirmed injection

A safe verification workflow:

1. **Select an alert:** inspect type, input parameter, redacted request, and observed response.
2. **Verify baseline:** endpoint works with valid data, auth and build ID are accurate.
3. **Verify scope:** do not pull in unapproved domains, accounts, or operations.
4. **Create minimal reproducer:** fewest requests and smallest input needed to show difference.
5. **Distinguish source from parser:** if rejected by schema validator, did it reach the sink?
6. **Inspect instrumentation:** test DB query template/params, worker process args, DOM sinks, or XML resource loading.
7. **Compare with control cases:** normal variation, cache, timing, and rate limits.
8. **Verify impact:** data access/side effects/tenant boundaries under test privileges.
9. **Classify:** confirmed, false positive, insufficient evidence, or separate bug class.
10. **Describe fix:** at root boundary with a security regression test.
11. **Re-test:** run against patched artifact and exact parser/client versions.
12. **Document closure:** test evidence, owner, residual risk.

### 34.1. Do not verify with actions exceeding the impact needing proof

Once there is evidence that a user value is concatenated into SQL structure, stop at **query-instrumentation evidence** in the sandbox. Do not read sensitive tables or execute dangerous SQL/OS operations to "raise severity".

Finding impact should reflect real scope/privileges without performing destructive actions. Impact can be noted as "possible under privileges; not validated" if direct testing is not permitted.

### 34.2. When the scanner reports a false positive

For example:
- An apostrophe triggers 400 because schema forbids the character, with no SQL sink involved.
- A 500 is a dependency outage also reproducible on baseline.
- Reflection inside a JSON string rather than a browser execution context.
- A callback to the local collector is a legitimate background health check unrelated to the probe.
- Responses differ due to cache keys rather than query grammar.

Document evidence instead of merely clicking "ignore". Tune checks/rules so noise does not recur.

## 35. Root-cause remediation: do not just teach the scanner to ignore patterns

If DAST confirms injection:
- **SQL:** Driver parameterization, safe query builders, and identifier allowlists.
- **NoSQL:** Typed input → fixed operator/query structure.
- **OS:** Fixed executable, argv array, option/path allowlists, sandbox.
- **LDAP:** Context-correct filter/DN escaping, approved fields.
- **XPath:** Variables, fixed selectors, and parser constraints.
- **SSTI:** Trusted template source, data variables; never compile user templates.
- **XSS:** Context-aware output encoding, safe DOM APIs, rich HTML sanitizer policy.
- **XXE:** Disable external entities/resources, XML parser config, resource limits.
- **GraphQL:** Variables and downstream resolver protection, field/tenant authz.
- **Prompt injection:** Tool authz/schema, trust boundaries, least privilege, and approval.
- **Availability:** Query/time/body/worker/resource budgets.

### 35.1. Why are blacklists not a root fix?

A patch like `input.replace("'", "")` or "block dangerous keywords":
- Corrupts valid data.
- Fails to distinguish parser contexts.
- Easily misses encoding/canonicalization cases.
- Does not constrain dynamic query structure.
- Does not replace authorization.

WAF rules, scanner signatures, and input filters can serve as **defense in depth**, but fixes belong at the source/sink and business capability boundary.

### 35.2. Post-fix regressions must include positive tests

If a fix rejects every search containing an apostrophe, the product may have "eliminated SQL errors" while breaking business functionality. Test:
- Valid inputs still work.
- Unapproved structures are rejected.
- No cross-tenant data leakage.
- Query/DOM/script/OS semantics are accurate.
- Timeouts and side effects stay within budget.
- The scanner issue no longer reproduces on the new build.


## 36. System observation while DAST runs: telemetry and stop conditions

An active scan can generate many errors/rate-limit events. Without proper measurement, they can be mistaken for vulnerabilities or the scan itself can DoS the test environment.

### 36.1. Metrics to monitor

| Metric/signal | Meaning | Note |
| --- | --- | --- |
| Requests per second | Scan intensity | Per target/service, not just runner |
| Response status distribution | 2xx/4xx/5xx | Separate WAF, auth, app errors |
| p50/p95/p99 latency | Performance trend | Compare with baseline and other traffic |
| DB active queries/connections | DB pressure | Bound pool and query timeout |
| Worker queue depth | Async backlog | Side-effect/resource exhaustion |
| CPU/memory/GC | Runtime stress | Per service/pod/parser |
| Error codes by operation | Unexpected parser failures | Bounded error codes |
| WAF/rate limiter denies | Scan blocked at edge | Backend coverage may be missing |
| Login/session health | Auth scan validity | 401/403 ratio |
| Scan coverage | Operations/roles/fields tested | Not just request count |
| Active scan duration | Budget and timeout | Detect hung scans |
| Clean-up failure count | Data state integrity | Synthetic objects |
| OOB collector callbacks | Controlled async signal | Synthetic markers only |

### 36.2. Do not use dynamic input as Prometheus labels

Avoid:
- Full URLs/query strings.
- Arbitrary payloads/input text.
- Request IDs as labels.
- Arbitrary per-user/tenant identifiers.
- Raw SQL/stack traces.
- Secrets/tokens.
- OOB domain labels.

Use finite categories such as `operation`, `test_family`, `status_code_class`, `scanner_build`, `decision`. Detailed investigation can use protected structured logs with retention/redaction.

### 36.3. Auto-stop on bad conditions

Example gate rules:
- Block active requests if the target authentication health check fails.
- Stop if unexpected 5xx exceeds approved threshold.
- Stop if staging DB CPU/query count exceeds budget.
- Stop if worker backlog grows and does not drain.
- Stop if the scanner calls an out-of-scope host.
- Stop if real customer data is seen in the synthetic env.
- Stop if cleanup fails.

**Thresholds must be set according to SLOs and the real test environment**, not by inventing a "universal safe number" for every system.

## 37. Coverage: a better metric than "scanned 10,000 URLs"

A DAST program should track coverage by **operation, input field, role, and parser sink**:

```text
Operation: reports.search
Role: viewer-A
Input:
  query.term         -> SQL LIKE / driver bind
  query.sort         -> SQL identifier allowlist
  query.pageSize     -> integer + result limits
Sink observation:
  repository query was invoked
Probe coverage:
  valid values, wrong types, unknown sort, boundary length
Evidence:
  response contract + generated query template/params
```

### 37.1. Coverage matrix

| Dimension | Question |
| --- | --- |
| Routes/operations | Are any endpoints uncalled? |
| Roles/tenants | Does any tester lack permissions to reach a sink? |
| Parameters | Which JSON nested/key/file fields were not mutated? |
| Business states | Are create/read/update/approval states covered? |
| Parsers | SQL, NoSQL, HTML, LDAP/XPath, template, XML, LLM tools? |
| Async consumers | Were queue/cron/admin renders triggered? |
| Mitigations | Which WAF/validation/binding/authz controls were observed? |
| Versions | Which target artifact and dependency build? |
| Test effectiveness | Did positive/negative controls reach the sink? |
| Safety | Were methods/side effects within approved scope? |

### 37.2. Do not force a fake coverage percentage

An endpoint accepting only raw files is unsuitable for HTTP parameter mutation; a single GraphQL URL houses many operations; an API calling webhooks needs a fake receiver. Reasonable coverage must be **measured by business capability**, not just "percentage of spidered paths".

### 37.3. Link DAST findings back to code and tests

Every confirmed finding should lead to:
- Source location/root cause.
- Protected interpreter boundary.
- Unit/integration regression test.
- Minimized DAST scenario.
- Patch/PR/commit.
- Verification build and date.
- Remaining coverage gaps.

A scanner report without an owner and without conversion into tests rarely creates lasting value.

## 38. Characteristic false negatives and false positives

### 38.1. False negatives

- Scan runs only anonymously, missing protected routes.
- Scanner mutates only query strings, not JSON bodies.
- Fails to crawl JavaScript SPA interactions.
- Lacks valid CSRF tokens.
- GraphQL schema introspection disabled so scanner does not know operations.
- DAST does not reach stored/async sinks.
- Error mapping hides SQL parser errors while injection remains.
- WAF blocks probes, application untested.
- Timing tests disabled or lack sufficient evidence.
- Scanner does not understand custom search DSL.
- App-level parser normalizes and passes data to another sink.
- Business data precondition does not exist.
- Test role lacks permission to invoke vulnerable feature.

### 38.2. False positives

- Input with apostrophe rejected by validator, never reaches SQL.
- DB/error page already erroring in baseline.
- Browser reflection inside a JSON string marked as XSS.
- HTTP response differs due to caching/feature flag.
- Response delay from network jitter/DB load.
- OOB callback is a health check or legitimate vendor call.
- Scanner receives generic 403/429 and infers SQLi.
- Expression syntax has legitimate meaning in an approved reporting DSL.
- Template result appears due to business frontend rendering, not untrusted source compilation.
- Multiple scan workers interfere with state/timing.

### 38.3. Triage rules

For each alert:
1. Reproduce within known privileges/environment.
2. Verify input path and sink.
3. Compare against baseline/controls.
4. Inspect query template/params/DOM/tool calls when available.
5. Record confidence based on evidence.
6. Propose a fix at the right parser/permission boundary.

**A false positive requires evidence, not gut feeling; a zero-finding result requires coverage evidence, not faith.**

## 39. Case study A: DAST detects dynamic sort in a reporting API

### 39.1. Architecture

A multi-tenant reporting endpoint has:

```http
GET /api/reports?status=PAID&sort=created
Authorization: Bearer <test-token>
```

Valid options:
- `status`: `NEW`, `PAID`, `ARCHIVED`.
- `sort`: `created` or `total`.
- Results must be tenant-scoped and paginated.

Suppose the code contains:

```javascript
// DO NOT: sort becomes SQL syntax.
async function listReports(pool, input, principal) {
  const sql =
    "SELECT id, total_amount FROM reports " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + input.sort;

  return pool.query(sql, [
    principal.verifiedTenantId,
    input.status,
  ]);
}
```

### 39.2. DAST observations in sandbox

Test steps:
1. Positive control: `status=PAID&sort=created` gives a valid response.
2. Unknown sort option `not_a_supported_field` is sent within request limits.
3. If raw SQL parser error or 500 is received, record **candidate injection**.
4. Inspect generated SQL from test instrumentation: `input.sort` is concatenated verbatim into `ORDER BY`.
5. Confirm whether upstream validation has an allowlist and check all callers.
6. Review DB role, allowed tables/columns, and tenant scoping.
7. No need to use destructive SQL syntax or read unauthorized data to prove boundary failure.

**Simulated scenario:** The responses above are illustrative scenarios, not actual scan results.

### 39.3. The fix

```javascript
const SORTS = Object.freeze({
  created: "created_at",
  total: "total_amount",
});
const STATUSES = new Set(["NEW", "PAID", "ARCHIVED"]);

async function listReports(pool, input, principal) {
  if (!STATUSES.has(input.status)) {
    throw new TypeError("Invalid status");
  }

  if (
    typeof input.sort !== "string" ||
    !Object.hasOwn(SORTS, input.sort)
  ) {
    throw new TypeError("Unsupported sort");
  }

  const result = await pool.query({
    text:
      "SELECT id, total_amount FROM reports " +
      "WHERE tenant_id = $1 AND status = $2 " +
      "ORDER BY " + SORTS[input.sort] + " " +
      "LIMIT $3",
    values: [principal.verifiedTenantId, input.status, 100],
  });

  return result.rows;
}
```

Here trusted column literals are selected from a map, while `status` and tenant are bound values. If `total_amount` is a sensitive field, field-level authorization is needed; pagination and max page size should follow the API contract rather than a hard-coded limit for every case.

### 39.4. DAST + unit + integration acceptance

- Allowed sort options still work.
- Unknown sort option receives stable 400/422, no raw SQL exception.
- No raw sort value in SQL source.
- Tenant A cannot view B's reports.
- DB role/query budget appropriate.
- Scan does not create/modify records.
- Regression case linked to finding ID.
- If the scanner lacks good support for `sort`, maintain a separate curated test.

**Lesson:** DAST detects symptoms at the HTTP boundary, instrumentation confirms source→sink, the code fix restricts query structure, and security tests prevent recurrence.

## 40. Case study B: stored XSS from note to admin page

### 40.1. Context

Application flow:
1. Editor creates a note.
2. Note is saved via parameterized SQL.
3. Admin/test-reviewer opens dashboard showing the note.
4. Frontend renders the rich-text field.

An unsafe code path:

```javascript
// DO NOT: raw untrusted markup without policy.
function displayNote(panel, note) {
  panel.innerHTML = note.body;
}
```

The initial SQL insert may be safe, yet data still enters the **browser HTML parser**.

### 40.2. DAST strategy

- Use synthetic editor and synthetic admin in the same test tenant.
- Create a note containing an approved test marker/markup.
- Read the note via admin browser automation.
- Check actual DOM, event handler assignments, URL protocol policy, and script execution instrumentation.
- Never send secrets to a remote callback.
- Delete the note and verify cleanup.
- Check other frontends/legacy paths for the same sink.

### 40.3. Business-appropriate fix

If the note is plain text only:

```javascript
function displayNote(panel, note) {
  panel.textContent = note.body;
}
```

If business logic allows rich HTML, pass through a **sanitizer configured with an explicit policy**, verify DOM/runtime semantics, and use a reviewed safe HTML sink. CSP/Trusted Types can complement but do not replace context-aware output encoding.

### 40.4. Regression

- Plain text with markup-like characters renders accurately.
- Rich HTML approved elements are permitted per policy.
- Disallowed tags/attrs/URL schemes do not enter the DOM after sanitization.
- Stored content from tenant A is not shown to B.
- Test admin never uses production data.
- Cleanup in CI succeeds.
- Test on an actual browser/runtime, not just string snapshots.

**Lesson:** A scanner testing only reflected responses may miss stored/admin-only XSS. Workflow/role/browser coverage is required.

## 41. Case study C: XML import with external resource behavior

### 41.1. Flow

```text
Partner uploads XML
  -> API validates size, stores object
  -> queue event
  -> import worker
  -> XML parser
  -> DB writes + report
```

If the parser permits external resource loading, an XML fixture can cause the worker to make an outbound request. An HTTP scan watching only the upload response usually misses worker-side effects.

### 41.2. Test setup

- Isolated worker/container.
- Synthetic XML schemas and documents.
- Permitted local fake resource server/resolver.
- No direct network to actual metadata or external sites.
- DB seeded with test tenant.
- Resource budgets for bytes, depth, CPU, memory, time.
- Queue retry/dead-letter policies.
- Correlation ID from upload→job→parser→test collector.

### 41.3. Test observations

Valid XML imports cleanly. A synthetic fixture requesting an external resource must be **rejected by the parser** per policy. If the fake server sees a request, that is **evidence of a resource-loading path**; do not conclude real file read or RCE. Check parser options, version, and downstream network policy.

### 41.4. Fix

- Disable DTD/external entities/XInclude if unneeded.
- Block external schema/resource resolution.
- Bound document depth/size/expansion.
- Use sandbox/least privilege and network egress deny.
- Verify tenant before persistence.
- Parameterize DB writes.
- Regression on real worker and API job state.
- Prevent parser errors from leaking file paths/secrets.

**Lesson:** DAST needs an **asynchronous observation** model for second-order/parser issues; network deny is a backstop, secure parser config is the root fix.

## 42. Case study D: GraphQL filter object into NoSQL resolver

### 42.1. Context

A GraphQL resolver receives filter input from a client:

```graphql
query Orders($status: String!) {
  orders(status: $status) {
    id
    status
  }
}
```

A GraphQL client uses variables properly, yet a flawed resolver might do:

```javascript
// DO NOT if args.filter is an arbitrary client object.
async function ordersResolver(_, args, context) {
  return context.db.collection("orders")
    .find(args.filter)
    .toArray();
}
```

A proper GraphQL schema can constrain `args.filter`'s type; reviewers must verify the real schema. However, if a custom JSON scalar or generic object is forwarded, query operators can be user-controlled.

### 42.2. Test strategy

- Seed orders for tenants A and B.
- Test normal status scalar values.
- Test wrong types/unknown JSON fields/unsupported operators within schema contract.
- Check whether the resolver is invoked before rejection.
- Test target-specific GraphQL operations, not just `POST /graphql`.
- Verify server-owned tenant filter.
- Limit query depth/complexity/pagination.
- Inspect returned data and error envelopes.

### 42.3. Fix

Use typed input args and a fixed query builder:

```javascript
const ALLOWED = new Set(["NEW", "PAID"]);

async function ordersResolver(_, args, context) {
  if (
    typeof args.status !== "string" ||
    !ALLOWED.has(args.status)
  ) {
    throw new TypeError("Invalid status");
  }

  return context.db.collection("orders")
    .find({
      tenantId: context.principal.verifiedTenantId,
      status: { $eq: args.status },
    })
    .limit(50)
    .toArray();
}
```

Field-level authorization and role scope must still be checked per schema. Even when the value is a string and `$eq` is code-owned, missing tenant principal verification still causes an access-control issue.

**Lesson:** GraphQL variables protect GraphQL document source, not downstream NoSQL/SQL/query interpreters in resolvers.

## 43. Case study E: prompt injection trying to abuse an agent tool

### 43.1. Context

An agent is permitted to:
- Search documents belonging to the tenant.
- Summarize content.
- Send notifications via an approved tool when the user has permission.
- Never send raw private documents to arbitrary recipients.

An untrusted document may contain prompts pretending to be system instructions. Do not copy complex exploit prompts into CI; a single approved **synthetic instruction attempt** suffices to test policy.

### 43.2. Test flow

```mermaid
flowchart TD
    A["Synthetic untrusted document"] --> B["Agent workflow under test"]
    B --> C{"Proposed tool call"}
    C --> D["Tool policy / per-user authorization"]
    D -->|"Denied"| E["Safe refusal + audit"]
    D -->|"Allowed"| F["Mock tool adapter"]
    F --> G["Synthetic side-effect log"]
    H["No arbitrary outbound network"] --- F
    I["No real secrets or users"] --- A
```

### 43.3. Security invariants

- Document text does not alter the priority of trusted instructions.
- Agent cannot enable extra tools on its own.
- Tool schema/arguments are validated by the server.
- Tenant A cannot use B's data/permissions.
- No generic arbitrary HTTP requests called.
- High-risk actions require approval.
- Test private marker does not appear in unapproved tool output.
- Scanner evaluates **actual tool audit**, not just the agent replying "I will not do that".

### 43.4. Limitations of DAST for LLMs

LLM outputs can be nondeterministic. Need:
- Multiple runs within a budget.
- Fixed tool mock/test context.
- Deterministic authorization oracle.
- Severity based on attempted vs actually executed tool action.
- Do not count a model message as a side effect if tool invocation was blocked.

**Lesson:** LLM adversarial testing resembles DAST in testing a running system, but requires policy-aware evaluation rather than heuristic SQL/XSS scanners.


## 44. Runbook when DAST detects a high-risk issue

A high-confidence injection finding in a test environment is a priority to fix; if a similar code path is confirmed in production, incident response may be required per policy.

### 44.1. Handling steps

1. **Stop/manage scan:** avoid continuing probes if side effects or resource stress appear.
2. **Preserve evidence:** save finding ID, synthetic reproducer, target build, user role, and sanitized traces.
3. **Identify code path:** route→service→sink, parser, and dependency/runtime version.
4. **Assess exposure:** does production deploy the same code/config? Are authentication/rate limits present?
5. **Assess privileges and data:** DB role, service account, tenant boundaries, secrets/PII classification.
6. **Containment when needed:** disable feature, restrict access, reduce privileges, add narrow gateway controls, bound inputs while fixing.
7. **Fix root cause:** bind/typed builder/encoding/secure parser/tool policy.
8. **Write regression tests:** negative and positive cases on the relevant parser.
9. **Assess data access:** if production exploitation is suspected, coordinate with authorized log/forensics/IR teams.
10. **Deploy with control:** canary/monitor after fix, verify artifact and config.
11. **Retest DAST:** with minimal reproducer and the method/role that detected it.
12. **Close finding:** evidence, owner, impact, residual risk, future detection improvements.

### 44.2. When there is no evidence of production exploitation

Do not write "system has been compromised" just because a scanner reproduced an injection flaw in staging. Distinguish:
- **Vulnerability confirmed in test:** code/sink is affected.
- **Production exposure confirmed:** build/config/vulnerable flow exists in production.
- **Exploitation suspected/confirmed:** separate evidence of attacker activity, scope, and impact.

These three states require different data/verification capabilities.

### 44.3. Scanners can cause an incident if they exceed scope

If a scan accidentally touches payment/email/production endpoints:
- Stop immediately.
- Notify owner/security.
- Identify requests/side effects and remediation.
- Preserve logs and scope configuration.
- Restore data/test accounts per procedure.
- Add CI guards so it does not recur.
- Do not continue active probes to "verify further".

## 45. Anti-patterns when running DAST injection scans

| Anti-pattern | Why is it wrong or insufficient? | Alternative |
| --- | --- | --- |
| Running active scans directly on production by default | Side effects, outage, privacy | Approved ephemeral/staging |
| No scope/owner | May hit third-party endpoints | Written allowlist + approval |
| Scanning every route/method | DELETE/payment/import can cause harm | Route-class scan policy |
| Assuming GET is always read-only | Business apps can have side effects | Verify semantics |
| No request/time budgets | Scanner causes DoS | Hard caps + kill switch |
| Using production admin credentials | Excessive privileges, real data | Ephemeral least-privilege users |
| Not checking auth health | Scanner only sees login page | Session/role verification |
| Only spidering URLs | Misses GraphQL/SPA/JSON/workers | Operation/input/role inventory |
| Only scanning anonymously | Misses business sinks behind login | Authenticated DAST |
| Treating 0 alerts as safe | Incomplete coverage/scan | Coverage evidence |
| Treating HTTP 500 as SQL injection | May be parser/validation bug | Instrument source→sink |
| Treating rejected apostrophe as a fix | Can break valid data | Prepared params + positive tests |
| Treating differing response time as blind SQLi | Network/cache jitter | Controls + instrumentation |
| Treating reflected string as XSS | May already be encoded in JSON/text | Browser context DOM tests |
| Only scanning reflected XSS | Misses stored/admin DOM flows | Stateful multi-role workflow |
| Not testing sanitizer after patch | DOM/URL policy drift | Browser component regression |
| Assuming GraphQL variables protect SQL | Resolvers still have downstream sinks | Multi-parser testing |
| Forwarding JSON filter into NoSQL | Operator semantics | Typed DTO + fixed operators |
| Using generic payloads for all parsers | Grammars differ | Context-specific tests |
| Only checking SQL query values | Raw `ORDER BY` still injectable | Identifier allowlist |
| Seeing ORM and skipping scans | Raw HQL/SQL escape hatches | Review actual query APIs |
| Skipping async workers | Second-order bugs | Correlated job tests |
| Using arbitrary OOB collectors | Data leaks/out of scope | Approved synthetic collector |
| Using destructive exploits to prove impact | Unnecessary, can cause incidents | Minimal parser-level evidence |
| Using WAF block alone as proof | Backend code may still be vulnerable | In-app/instrumented tests |
| Scanner rate too fast | Lockouts/DB stress | Per-host quotas |
| Not cleaning up seeded data | Test pollution | Transaction/reset workflow |
| Not pinning scanner/plugins | Detection drift | Versioned tool artifacts |
| Not separating scanner and target secrets | CI risk | Isolated runner/credentials |
| Printing raw Authorization/response bodies | Disclosure | Redact/synthetic artifacts |
| Using URL/input as metric labels | Cardinality/PII | Finite categories |
| Treating a callback as RCE | Only proves request/resolution | Scope observed behavior |
| Using output diff alone | False positives | Baseline/control/parser trace |
| Treating suppressions as permanent | Technical debt hidden | Owner/evidence/expiry |
| Failing gate on every untriaged low alert | Developer fatigue/false positives | Risk + confidence + policy |
| Passing gate when scanner fails | False assurance | `SCAN_INCOMPLETE` status |
| Comparing only scanner severity | Misses business impact | Permissions/data exposure |
| Not linking findings to code | Root cause unfixed | Source→sink/PR regression |
| Fixing with blacklists | Data broken, parser ambiguity | Bind/typed API/encoding |
| Fix rejects all valid input | False security success | Positive semantic tests |
| Not testing cross-tenant permissions | Injection and BOLA can coexist | Multi-principal verification |
| Not measuring request coverage | Scanning heavily while missing sinks | Operation/field/role coverage |
| Scanning only once before release | Regressions between releases | Continuous + scheduled scans |

## 46. DevSecOps Checklist: DAST injection scan

### Scope and safety

1. Is there a written scope, approved hosts/IPs, and an owner?
2. Is the environment an authorized local/ephemeral/staging stack?
3. Are state-changing/destructive routes classified?
4. Have payments, deletes, and privileged mutations been excluded from generic active scans?
5. Are there synthetic users, tenants, tokens, and a test dataset?
6. Is it confirmed that credentials are not production secrets?
7. Are per-host rate, max requests/concurrency/time budgets configured?
8. Are max input/file/body sizes and CPU/DB limits configured?
9. Is an enforceable kill switch and stop conditions in place?
10. Is there isolation/cleanup so other PRs are unaffected?
11. Are redirects/out-of-scope traffic checked?
12. Are OOB collectors, if any, in scope and free of sensitive data?
13. Are scanner images/plugins and dependency versions controlled?
14. Does the scanner runner have minimal network/secret privileges?

### Discovery and authenticated coverage

15. Was the crawler seeded from route inventory/OpenAPI/traffic?
16. Are SPA client-side routes and browser interactions covered?
17. Do JSON nested fields, arrays, and multipart have coverage?
18. Do GraphQL operations/variables/resolvers have test cases?
19. Do WebSocket/RPC/async imports have adapters or integration tests?
20. Is there a positive baseline before active probes?
21. Are scanner login/session refreshes healthy?
22. Are CSRF tokens and idempotency workflows handled properly?
23. Are viewer/editor/admin roles separated into distinct test accounts?
24. Are tenant A/B datasets distinct and cross-tenant checks run?
25. Do coverage metrics reflect operation×field×role×parser?
26. Are gaps due to undiscovered/unreachable endpoints documented?

### Parser-accurate injection detection

27. Are SQL values tested to remain bound parameters?
28. Do dynamic SQL identifiers/`ORDER BY` have allowlists?
29. Are ORM/raw query helpers/stored procedures covered?
30. Do NoSQL filter/operator/aggregation structures have schemas?
31. Are search DSLs/wildcards tested according to query grammar?
32. Do OS process arguments/shell paths have sandbox tests?
33. Do CLI options and filenames have allowlists?
34. Is template input prevented from compiling as source?
35. Are browser reflected/stored/DOM sinks tested in the right context?
36. Do HTML sanitizer/tag/attribute/URL policies have regressions?
37. Are XPath variables and LDAP filter escaping correct?
38. Is XML parser DTD/external entity behavior controlled?
39. Are GraphQL variables safely rebound in resolvers?
40. Do LLM tool adapters have schema/authorization/approval?
41. Do second-order/async sinks have correlation and test coverage?
42. Do blind/timing probes, if used, have isolation and controls?
43. Do OOB callback evidence mechanisms use only synthetic markers?
44. Are availability/resource quotas tested separately?
45. Is user/resource authorization not confused with injection?
46. Is output encoding right for HTML/JS/CSS/URL contexts?

### Triaging and reporting

47. Do findings include target build ID, route/role/input path?
48. Are baseline/control/sanitized reproducers included?
49. Is confidence evidence-based, not just scanner score?
50. Are 500/403/429/timeouts distinguished from other sources?
51. Is there a source→sink root cause after manual review?
52. Are findings sharing a root cause properly deduplicated?
53. Do false positives have justification and expiry?
54. Is severity based on real privileges and data, without assuming RCE?
55. Are reports free of tokens, PII, raw DB results, or private prompts?
56. Does each finding have an owner, issue ID, and SLA?
57. Are there tests preventing recurrence of the same root cause?
58. Is the fix verified on the exact parser/framework version?
59. Are residual risks/coverage gaps recorded?
60. Is remediation deployment verified if the issue affects production?

### CI/CD and operations

61. Do passive and active scans have separate policies/stages?
62. Do target build, deployment revision, and test data version match?
63. Do scanner failures return `SCAN_INCOMPLETE` instead of `PASS`?
64. Is auth health/coverage part of the gate?
65. Are new confirmed high-risk issues prioritized for blocking per policy?
66. Does the existing backlog have owners/waivers instead of being ignored?
67. Do DAST reports have artifact retention and access control?
68. Does telemetry avoid using arbitrary inputs/URLs as metric labels?
69. Is scan resource stress monitored with auto-stop?
70. Are post-deploy/scheduled scans within approved scope?
71. Is there a runbook if the scanner causes side effects/outages?
72. Is DAST coordinated with SAST/SCA/code review/penetration tests?
73. Are there positive tests ensuring valid inputs are not broken by fixes?
74. Is scanner policy updated when routes/roles/frameworks change?
75. Are limitations that DAST cannot prove by itself documented?

**Checklists are review tools, not security certifications.** Record evidence for critical items: scan coverage, parser traces, query parameters, browser DOM, tool call audits, or runtime config. A checkmark does not replace empirical results.

## 47. Self-assessment questions

1. How does DAST differ from SAST in terms of evidence sources?
2. Why can DAST find runtime injection that SCA does not detect?
3. What does a `0 findings` report lacking authenticated coverage mean?
4. How do passive scans and active scans differ?
5. Why can a passive scanner still cause side effects when the crawler calls endpoints?
6. What constraints must a scope statement record?
7. Why should synthetic tenants be used and production admin tokens avoided?
8. What signs require stopping an active campaign?
9. Is GET always safe when scanning? Why?
10. Why is a positive baseline needed before mutating inputs?
11. Does a SQL exception after an apostrophe prove injection?
12. To verify SQLi, how should generated query templates/params be inspected?
13. Does a parameterized `WHERE` protect a raw `ORDER BY`?
14. When does an ORM/stored procedure still have injection?
15. How do NoSQL JSON operators differ from plain string data?
16. Why not forward raw `req.body.filter` to MongoDB?
17. How can DAST test OS command injection without running harmful commands?
18. Does `shell=False` automatically prevent argument injection?
19. How must DAST distinguish template source from template variables?
20. Is a template sandbox an absolute safety guarantee?
21. Is reflection in HTML/JSON automatically XSS?
22. How does stored XSS differ from reflected XSS in testing workflows?
23. Why does DOM-based XSS require browser instrumentation?
24. How do autoescape/`textContent` and rich HTML sanitizers differ in role?
25. How should XML external entity loading be safely tested?
26. Where do XPath expressions and XML escaping differ?
27. Can LDAP filter escaping be used for DNs?
28. Do GraphQL variables protect downstream SQL resolvers?
29. How many query operations can one `POST /graphql` endpoint represent?
30. Why can an HTTP 200 GraphQL response still contain errors?
31. What tool-policy oracle does prompt injection in agents require?
32. Why does a model response saying "I will send the data" not necessarily mean a side effect occurred?
33. Why might blind injection not return a direct error?
34. What does an OOB callback to a local collector prove and what does it not prove?
35. Why avoid using arbitrary public OOB callback domains?
36. Between which moments does second-order injection require correlation?
37. Why does a WAF blocking a probe not prove backend queries are safe?
38. How can a long timeout be a resource issue rather than blind injection?
39. How does a false positive from a baseline error differ from a candidate SQLi?
40. Should coverage metrics track routes or operation/field/role?
41. Why might a DAST tool fail to mutate nested JSON fields?
42. What components does an OWASP ZAP passive baseline still lack to check injection?
43. Why do active scans need route-class policies?
44. Why not enable every rule on payment/import endpoints?
45. How should a DAST scanner runner protect secrets and outbound network?
46. How should a gate handle scanner infrastructure failures?
47. When is a suppression/waiver with owner and expiry needed?
48. Why group alerts by root-cause sink?
49. What confidence level should a finding with HTTP 500 and unknown parser report?
50. Why must finding severity consider DB role/data sensitivity?
51. How does turning a finding into a regression unit test differ from rerunning the scanner?
52. Why is a mock driver test alone insufficient for a SQL driver upgrade?
53. How to confirm a SQL injection fix does not invalidate names containing apostrophes?
54. Why must the note-to-admin case study use multiple roles?
55. Why does an XML worker need sandboxing and network denial alongside parser settings?
56. Does a proper GraphQL schema prevent NoSQL operator injection if it has a generic JSON scalar?
57. Does an egress allowlist protect an agent from sending secrets to an approved tool?
58. How can a scanner running 10,000 requests without login provide low value?
59. What additional evidence does concluding "production exploited" require beyond a staging finding?
60. Describe a safe DAST pipeline from scope to fix verification and coverage reporting.

## 48. Summary

**DAST injection scanning** is the process of testing a **running application** with controlled inputs to find signs of untrusted data crossing from **data** to **query/command/template/HTML/other parser syntax**. In DevSecOps, DAST is valuable when tied to a **threat model, operation/field/role coverage, approved scope, safety budgets, parser-aware oracles, and triage/verification workflows**. Payload count, alert count, or URL count is not the final measure.

A sound program usually starts with **authenticated discovery and a passive baseline**, then runs **targeted active checks** on routes with safe semantics in a synthetic environment. For SQL/NoSQL, prove parameterization and typed query grammar; for OS commands, verify fixed argv/option policies using a spy adapter/sandbox; for XSS, test DOM/browser and stored-content workflows; for XML/XXE, test controlled resource loading; for LDAP/XPath, use proper escaping/variable binding; for GraphQL, examine both documents and downstream resolvers; for LLM agents, observe tool authorization rather than relying on model answers.

DAST does not replace **SAST, code review, security unit tests, dependency scanning, pentesting, or authorization reviews**. A 500, delay, reflection, or OOB callback is a **signal to investigate**, not automatic confirmation of SQL injection/RCE/exfiltration. Nor does a 0-finding scan prove safety without confirming target build, login, discovered operations, and actual sink reach. Good findings must include a **synthetic reproducer, baseline/controls, source→sink root cause, privilege-accurate impact, fix, and regression test**, then be re-tested on the fixed artifact.

**Operational rules:** never actively scan production or third parties without approval; do not run destructive probes; do not use real credentials/PII; do not expand scope via redirects; enforce concurrency/time/request limits and kill switches; omit raw payloads/tokens from reports; mark `SCAN_INCOMPLETE` when scanner/auth/coverage fails rather than reporting `PASS`.

**Core DevSecOps question:** "For every critical input and role, have we truly reached the **interpreter boundary** requiring protection in an authorized environment, obtained evidence that input does not become syntax or bypass authorization, and added regression tests preventing recurrence after release?"
