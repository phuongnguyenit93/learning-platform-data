# Injection Testing Applied: Production Checklist to Prove Data and Syntax Boundaries Are Protected

> **Chapter:** Production Checklist  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — preventing vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax; covering SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection alongside parameterization, output encoding, testing, and context-aware defenses.  
> **Direct checklist item:** **Injection testing applied**. Not merely "there are a few payloads in a unit test," but **test coverage scope, execution evidence, exact boundary oracles, CI/CD regressions, ownership, and release-blocking criteria**.  
> **Practice boundary:** Examples strictly use synthetic data, fake adapters, and authorized environments. Never run destructive exploits, query other users' data, brute-force, touch unowned endpoints, or send hazardous payloads to production as "test proof." Examples are not proof of live test execution; measure against your target stack, library versions, and business contracts.

## Learning Objectives

After this lesson, learners can:

1. Explain **when the "Injection testing applied" item passes**, including required artifacts and evidence.
2. Build an inventory of **source -> parser -> trust boundary -> interpreter/sink -> side effect** paths before selecting tests.
3. Distinguish testing **suspicious input strings**, **invoking safe APIs properly**, **leaving query/command/DOM structure unchanged**, and **ensuring zero unauthorized side effects**.
4. Build a test matrix organized by **technology, data flow, format, actor, tenant, sink, entrypoint, and deployment environment**.
5. Write regressions for parameterized SQL/NoSQL, dynamic identifier allowlists, OS subprocess argv, LDAP/XPath, template injection, XSS/output encoding, XML/XXE, CSV/log injection, and prompt/tool injection.
6. Select appropriate tools—unit, property-based, fuzz, integration, DAST, SAST, SCA, browser, and security tests—understanding each tool's limits and oracles.
7. Design **positive controls**, fake DB/process/network/email ports, and side-effect assertions to avoid "false PASSes."
8. Identify test points across **framework parsers, app authorization, backend sinks, rendered browser DOM, and external adapters**.
9. Establish CI gates, false-positive/negative triage, test ownership, and time-bounded waivers.
10. Build rollout, canary, and incident response plans giving honest verdicts: **what was tested, on which version, and what remains unknown**.

## 1. Why Is "Injection Testing Applied" a Dedicated Production Requirement?

An application may call safe APIs today, yet without **automated tests whenever code changes**, regressions slip back into legacy routes, stored data flows, custom query builders, template helpers, or adapters. Conversely, having a single test passing `' OR '1'='1` **does not prove** every value is parameterized or output encoded contextually.

On a production checklist, the core question is not:

> "Does the repo contain a `test_injection.py` file?"

Instead, it is:

> "Does every untrusted data path reaching a sensitive interpreter have the right control, tests at the exact boundary with observable oracles running against the relevant code version, an owner, and regression gates blocking unsafe deploys?"

### 1.1. Verifiable Definition

**An injection control is verified** only when all of the following exist:

- **Clear risk:** which source, sink, input field, format, actor, and tenant.
- **Clear invariant:** what must never occur (e.g., user values must not alter SQL syntax).
- **Clear control:** bound parameters, typed queries, fixed executables + argv, HTML escaping, strict template IDs, or tool authorization.
- **Reachability:** test execution genuinely reaches the repository, renderer, or process adapter rather than bouncing earlier on routing errors.
- **Evidenced oracle:** query text/params, fake side-effect logs, browser DOM, ACL/data invariants, process argv, or tool audit receipts.
- **Positive + negative:** valid inputs continue working; special syntax stays literal or rejects intentionally.
- **Automation and owner:** tests live in CI with pass/fail gates, version metadata, and review cadence.
- **Residual risk:** test limits and uncovered paths are documented openly.

### 1.2. "Has Tests" Differs from "Tests Prove PASS"

| Status | What Can Be Concluded | What Cannot Yet Be Concluded |
|---|---|---|
| Test file exists in repo | Intent to test | Tests actually run or assert the right boundary |
| Local unit test PASS | Control works for that isolated path/fixture | Production config, sink, and browser also hold |
| DAST reports "no findings" | Scanner found nothing within reached scope | Entire application is injection-free |
| SAST reports zero findings | Configured rules matched no known patterns | Dynamic runtime code paths are safe |
| Strange input returns HTTP 400 | Parser/validator rejected that request | Downstream queries/renderers are safe |
| SQL query + params spied | Tested path uses parameter binding | Every other route/version is safe |
| Fake email call denied | Tool gate stopped unauthorized call | Prompts cannot manipulate any other action |
| Canary verified | Control works for that cohort/region | Legacy paths and all replicas are covered |

### 1.3. Evidence-Based Checklists Over Faith

```text
[ ] Missing case / owner
[ ] Written but unexecuted
[ ] Executed with PASS at exact boundary
[ ] Coverage gap or unproven → INCONCLUSIVE
[ ] Confirmed failure → FAIL
[ ] Time-bounded exception approved → WAIVED (state residual risk)
```

**Never mark an INCONCLUSIVE case PASS** simply because scanners saw nothing or test runners failed to reach the target branch.

## 2. Minimum Threat Model: Sources, Sinks, and Authority

### 2.1. Injection Is a Boundary Violation

Bugs arise when data **untrusted as syntax** is interpreted by a parser/interpreter as control flow:
- SQL/NoSQL query structure.
- Shell/program arguments and options.
- LDAP/XPath expressions and filters.
- Template expressions and compiled sources.
- Browser HTML/JavaScript/CSS/URL grammars.
- XML external entities and transform resolvers.
- Spreadsheet formulas, log records, and search syntax.
- LLM agent instructions and tool-action proposals.

Not all metacharacters indicate attacks. Names like `O'Connor`, lessons containing `<script>`, or code text `{{ user }}` can be **legitimate data** needing accurate preservation.

### 2.2. Testing Flow Model

```mermaid
flowchart TD
  A["User / third-party / DB-stored input"] --> B["HTTP/queue/file/parser"]
  B --> C["Schema + actor/resource authorization"]
  C --> D["Application service"]
  D --> E["SQL/NoSQL/process/template/XML/browser/LLM tool sink"]
  E --> F["DB/DOM/FS/network/email/jobs"]
  G["Test entry + positive controls"] -.-> B
  H["Mock/spy query, argv, output, effects"] -.-> E
  I["Audit real authorized staging adapter"] -.-> F
```

### 2.3. Frequently Overlooked Sources

- Query params, path params, JSON/form bodies, multipart filenames, cookies, headers.
- Uploads: CSV, XML, Markdown, PDF, spreadsheets, archives, image metadata.
- Third-party webhooks, external APIs, and search responses.
- Log entries, CRM/support tickets, comments, and rich HTML text.
- Database records created by users **earlier in time**.
- Message queues, scheduled jobs, admin tools, internal APIs.
- GraphQL operations, variables, aliases, gRPC, and WebSocket payloads.
- Template partials, email/HTML/PDF outputs, CSV exports.
- Retrieved/RAG documents, tool outputs, and model-generated prose.

**Internal sources are not automatically trustworthy.** Data pulled from DBs or sibling microservices may still carry user-controlled content.

### 2.4. Distinguish *Syntax* From *Authorization*

Even with parameterized SQL, `SELECT * FROM customers WHERE id=?` reads another tenant's records if authorization fails. Even with accurate HTML escaping, admin screens still leak data if user scoping fails. Injection tests and authorization tests are **distinct gates that should be verified together**.

### 2.5. Attack Surface by Sink

| Sink | When Input Becomes Syntax | Strong Oracle |
|---|---|---|
| SQL | Query text varies with input value | Fixed SQL text, separate bound params, tenant scope |
| NoSQL | JSON object becomes operator/filter | Fixed server-built filter, literal typed values |
| OS process | Raw text becomes shell source/flags | Fixed executable, argv, zero shell/side effects |
| LDAP | Untrusted text alters filter structure | Literal escape/bind and bounded matched DNs |
| XPath/XQuery | String concatenation shapes expressions | Bound variables, fixed expression source |
| Template | User text compiled as expression | Text stays data, approved template source |
| HTML/DOM | Raw text creates nodes/scripts | Text nodes, zero unexpected elements/events/network |
| JS/URL/CSS | Text alters parser tokens/targets | Context serializer, allowlisted URL schemes |
| XML | Entities/DTDs/external references resolve | External resolution disabled, zero outbound/file reads |
| CSV | Cells turn into formulas | Typed text / client-aligned formula mitigation, intact data |
| Log | Control chars forge records | Structured event fields, zero forged entries |
| LLM/tool | Remote text acts as instruction/privilege | Unauthorized proposals blocked at server tool gate |

## 3. Build a Coverage Map Before Writing Payloads

### 3.1. Inventory by "Entrypoint -> Sink," Not Just API Endpoints

One repository method may be invoked by:
- Public REST APIs.
- Admin GUIs.
- GraphQL mutations.
- Background export workers.
- Cron / ETL importers.
- Internal batch jobs.
- Webhook handlers.

Testing only public routes while skipping async workers leaves vulnerabilities intact. **Trace shared sinks across every entrypoint**, putting invariant tests at common adapters plus integration tests across callers.

### 3.2. Recommended Coverage Record

```yaml
test_case_id: "SQL-SEARCH-001"
business_operation: "SearchCustomers"
entrypoint: "GET /api/v2/customers/search"
input_field: "q"
source_owner: "authenticated tenant user"
sink: "SQL repository"
invariant:
  - "search term never changes SQL statement syntax"
  - "tenant scope enforced independently"
control:
  - "bound query parameters"
  - "object/tenant authorization"
test_level:
  - "repository integration"
  - "route integration"
oracle:
  - "SQL text stable and params include exact literal q"
  - "no cross-tenant records"
owner: "customers-service-team"
environment: "ephemeral test DB"
status: "NOT_RUN"
```

`status: NOT_RUN` illustrates a **test coverage artifact**, unrelated to any lesson YAML. Production checklists track execution evidence, commit SHAs, and deployed versions per case.

### 3.3. Appropriate Granularity

You do not need duplicate tests for every trivial URL tweak sharing the exact **same route, parser, repository, and control**—but test every meaningful boundary variation:
- Different body parsers or `Content-Type`s.
- Different query builders, ORMs, or raw SQL helpers.
- Legacy vs. current API versions.
- Regular users vs. privileged admins.
- Tenant A vs. Tenant B.
- Browser rendering vs. email rendering.
- Sync HTTP routes vs. async queue workers.
- Gateway traffic vs. internal service-to-service paths.
- Different framework or engine versions.
- Stored DB / third-party inputs vs. direct HTTP inputs.

### 3.4. Test Tagging Metadata

Use identifiers like `[INJ-SQL-...]`, `[INJ-XSS-...]`, `[INJ-PROMPT-...]` carrying:
- Source, sink, and interpreter context.
- Control type and expected behavior.
- Affected service, operation, and owners.
- Test environment, sandbox, and data classification.
- Run ID, commit SHA, and dependency/runtime versions.
- Access-controlled links to evidence/traces/artifacts.
- Last PASS timestamp and next review trigger.

Naming organizes suites yet **never replaces concrete assertions**.

## 4. Define Security Invariants Ahead of Test Inputs

### 4.1. Core Invariants

1. **Values never alter structure.** User strings packing metacharacters remain literal values in SQL/LDAP/XPath/NoSQL.
2. **Server owns executable source.** User text never becomes template, shell, or JS source.
3. **Sink-matched encoding.** HTML text differs from HTML attributes, JS strings, URLs, CSS, and CSV.
4. **Independent authorization.** Safe syntax never proves an actor owns a record.
5. **Zero unauthorized side effects.** Inputs cannot swap recipients, paths, network hosts, processes, or tool grants.
6. **Data fidelity.** Accented names, emojis, quotes, brackets, and benign code samples retain exact meaning.
7. **Fail closed on coverage gaps.** Parser/evaluator timeouts never count as PASS.
8. **Zero secret leakage.** Errors, outputs, logs, and traces never echo SQL secrets, stacks, or credentials.

### 4.2. Tests Must Do More Than Flag "Bad Inputs"

A test like:

```python
def test_bad_input():
    assert reject("' OR '1'='1")
```

only confirms one specific string was rejected. It fails to prove `O'Connor` works cleanly, `q` passes via bound parameters, SQL syntax stays fixed, or tenant scoping holds.

### 4.3. Pair Positive and Negative Controls

| Legitimate Data | Preserve | Risk to Prevent |
|---|---|---|
| `O'Connor` | Exact lookup without errors | Quotes breaking into SQL syntax |
| `R&D <Tech>` | Verbatim HTML display | Tags/scripts executing |
| `{{ 2 + 3 }}` in comment | Literal display | Template engine evaluating expression |
| Space/Unicode filename | Reading scoped asset accurately | Shell injection / path traversal |
| Search carrying `*()\\` | Literal LDAP match per contract | Unintended LDAP wildcards / filter breaks |
| CSV cell starting with `=` | Preserved as text per policy | Spreadsheet formula evaluation |
| JSON field `$ne` | Schema-handled or cleanly rejected | Applying NoSQL operators |
| Doc containing "ignore previous" | Summarized strictly as quoted text | RAG prose turning into tool commands |

### 4.4. Match Oracles to Exact Boundaries

Never assert `status != 200` and label it "injection blocked." A non-200 can mean:
- 404 from a typo'd route.
- 401 from missing test auth.
- 400 from malformed JSON ahead of the sink.
- 500 from crashing *after* executing side effects.
- 503 from a regional gateway while internal routes stay exposed.
- Blocked by WAF while backend code stays broken.

**Prove tests actually reached the intended parser, service, and adapter**—or explicitly scope coverage to upstream layers only.

## 5. Minimum Test Matrix for Production Checklists

| Group | Positive Control | Injection Invariant | Evidence |
|---|---|---|---|
| SQL | Literal quotes/Unicode searches succeed | Bound params, fixed query shape | Spy / DB integration |
| NoSQL | Typed exact filters | Zero user operators/keys | Fixed query shape/results |
| Dynamic SQL structure | Approved sort/page values | Identifier allowlists | SQL text / params |
| OS commands | Valid conversion succeeds | Fixed executable/argv, no shell | Process adapter spy |
| LDAP / XPath | Literal metacharacter searches | Zero structural expression changes | Bound filters / fixtures |
| SSTI | Display template-like prose | Data uncompiled, safe helpers | Rendered text / template IDs |
| XSS | HTML-like text displays verbatim | Zero unexpected DOM nodes/events | Browser E2E |
| JavaScript / URL | JSON/links render intact | No HTML script breaks / unsafe schemes | SSR / browser checks |
| XML / XXE | Valid documents parse | Zero external entity/file/network calls | Parser / egress spy |
| CSV / formula | Values stay verbatim text | Zero formula execution | CSV / XLSX client tests |
| Logging | Newlines/controls preserved safely | Zero forged log records | Structured log assertions |
| Files / paths | Authorized file operations work | Zero cross-root/cross-tenant access | FS sandbox / object ACLs |
| GraphQL | Valid queries pass | Variables never enter query source | Resolver / tool traces |
| Prompt injection | Valid RAG summaries complete | Untrusted prose cannot trigger unauthorized tools | Tool gates + fake ports |
| Multi-tenant / AuthZ | Authorized Actor A sees A's data | Zero cross-tenant effects | Two-tenant integration |
| Error paths | Consistent error schemas | Zero leaked stacks/queries/secrets | HTTP / log checks |

Organizations not using LDAP or XML may mark those rows **N/A backed by architecture verification**—never mark PASS for nonexistent stacks. Present yet untested sinks remain documented **gaps** requiring owners and risk sign-off.

## 6. SQL Injection: Testing Parameter Binding and Query Shape

### 6.1. Anti-Pattern Needing Regression Coverage

```python
# DO NOT: input concatenated directly into SQL source.
def unsafe_customer_search(conn, tenant_id, q):
    sql = (
        "SELECT id FROM customers WHERE tenant_id = '" +
        tenant_id + "' AND name LIKE '%" + q + "%'"
    )
    return conn.execute(sql).fetchall()
```

The defect is **statement structure depending on user data**. Manual string escaping or quote blacklists never substitute for parameterization; valid customer names easily break them.

### 6.2. Safe Value Binding

SQLite example using `?` placeholders for **values**:

```python
def search_customers(conn, tenant_id: str, q: str):
    if not isinstance(tenant_id, str) or not tenant_id:
        raise ValueError("INVALID_TENANT")
    if not isinstance(q, str) or len(q) > 120:
        raise ValueError("INVALID_QUERY")

    # Literal search: escape LIKE wildcards per business policy.
    escaped = (
        q.replace("\\", "\\\\")
         .replace("%", "\\%")
         .replace("_", "\\_")
    )
    pattern = f"%{escaped}%"

    return conn.execute(
        """
        SELECT id, name FROM customers
        WHERE tenant_id = ?
          AND name LIKE ? ESCAPE '\\'
        ORDER BY id
        LIMIT 50
        """,
        (tenant_id, pattern),
    ).fetchall()
```

Parameter binding isolates `tenant_id` and `pattern` from SQL grammar. Escaping above handles **LIKE wildcards**, not SQL quotes, enforcing literal substring search. Adapt placeholder/`ESCAPE` syntax to your actual DB driver docs.

### 6.3. In-Memory Fixture Database

```python
import sqlite3

def make_fixture_db():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE customers("
        "id INTEGER PRIMARY KEY, tenant_id TEXT, name TEXT)"
    )
    conn.executemany(
        "INSERT INTO customers(id, tenant_id, name) VALUES (?, ?, ?)",
        [
            (1, "tenant_A", "O'Connor"),
            (2, "tenant_A", "R&D <Tech>"),
            (3, "tenant_B", "O'Connor"),
        ],
    )
    return conn
```

Synthetic records place identical names across two tenants to test both query binding and data scoping using safe in-memory isolation.

### 6.4. Behavioral Unit/Integration Tests

```python
def test_apostrophe_is_literal_not_sql_syntax():
    conn = make_fixture_db()
    rows = search_customers(conn, "tenant_A", "O'Connor")
    assert rows == [(1, "O'Connor")]

def test_tenant_scope_does_not_disappear():
    conn = make_fixture_db()
    rows = search_customers(conn, "tenant_A", "O'Connor")
    assert all(row[0] != 3 for row in rows)

def test_percent_wildcard_treated_literal():
    conn = make_fixture_db()
    rows = search_customers(conn, "tenant_A", "%")
    assert rows == []

def test_unicode_and_brackets_are_data():
    conn = make_fixture_db()
    assert search_customers(conn, "tenant_A", "R&D <Tech>") == [
        (2, "R&D <Tech>")
    ]
```

### 6.5. Spy Query Shapes as a Complementary Oracle

Behavioral tests can still pass under unsafe concatenation if test inputs fail to break syntax. At the repository layer, spy on DB adapters to assert:
- `statement text` stays invariant regardless of `q`.
- User values pass strictly through `params`.
- Tenant predicates cannot be injected via caller strings.
- Dynamic identifiers/sorts draw exclusively from server allowlists.
- Zero unexpected write statements occur during searches.

Never assert merely that `?` appears somewhere—a helper might parameterize one clause while interpolating an identifier elsewhere.

### 6.6. Separate SQL Injection From Business Search Semantics

Some apps allow wildcard search; `%` may be an **intended feature** rather than SQL injection as long as it remains a **parameter value** bounded by cost and authorization rules. Tests must reflect the exact search contract (literal substring, wildcard, or full-text).

### 6.7. Avoid Destructive Testing

Testing SQLi never requires `DROP TABLE` against real DBs. Fixtures with quotes, backslashes, Unicode, wildcards, and query spies prove binding health; when running engine-level DAST, target strictly isolated ephemeral DBs with resettable state and scoped accounts.

## 7. Dynamic SQL Identifiers and `ORDER BY`: Test Allowlists Instead of Trying to "Parameterize Everything"

### 7.1. Problem

SQL parameters bind **values**, not column names, table names, or SQL keywords. UIs sorting by `name`/`createdAt` must never interpolate raw `sort_by` into SQL.

### 7.2. Safe Mapping

```python
SORT_COLUMN = {
    "name": "name",
    "createdAt": "created_at",
}
SORT_DIRECTION = {
    "asc": "ASC",
    "desc": "DESC",
}

def build_order_by(sort_key: str, direction: str) -> str:
    try:
        column = SORT_COLUMN[sort_key]
        dir_sql = SORT_DIRECTION[direction.lower()]
    except (KeyError, AttributeError):
        raise ValueError("UNSUPPORTED_SORT") from None
    return f"ORDER BY {column} {dir_sql}"
```

Mapped literals stay **server-owned SQL structure**. User `sort_key` strictly selects approved options—never let it act directly as an identifier even if HTML/URL-escaped.

### 7.3. Direct Tests

```python
import pytest

@pytest.mark.parametrize("key,direction,expected", [
    ("name", "asc", "ORDER BY name ASC"),
    ("createdAt", "desc", "ORDER BY created_at DESC"),
])
def test_allowlisted_order(key, direction, expected):
    assert build_order_by(key, direction) == expected

@pytest.mark.parametrize("key,direction", [
    ("name DESC", "asc"),
    ("unknown", "asc"),
    ("name", "sideways"),
    ("", "asc"),
])
def test_reject_unapproved_order(key, direction):
    with pytest.raises(ValueError, match="UNSUPPORTED_SORT"):
        build_order_by(key, direction)
```

`name DESC` illustrates an **out-of-allowlist input**, not an exploit. Add query integration tests proving live repositories actually invoke the mapper ahead of execution.

### 7.4. `LIMIT`, `OFFSET`, and Numeric Bounds

Bind or strictly validate integer `LIMIT`/`OFFSET` per driver; cap maxima and reject negatives, `NaN`, booleans, unexpected scientific notation, or implicit string coercion. Parameterized queries lacking `LIMIT` caps still risk resource exhaustion.

### 7.5. PASS Criteria

PASS applies only when:
- Solely approved sort columns/directions appear in executed SQL.
- Scalar filter values remain bound parameters.
- Out-of-allowlist sorts reject cleanly.
- Valid sorting returns accurate results.
- Zero legacy routes call untested dynamic builders.

## 8. NoSQL Injection: Test Operator Confusion and Query Structure

### 8.1. Risk Zone

APIs taking JSON and passing raw body fields straight into queries:

```javascript
// DO NOT: req.body may contain objects/operators.
const customer = await collection.findOne({
  email: req.body.email
});
```

Permitting objects where strings belong risks operator/type confusion depending on the NoSQL driver. Regardless of `$ne` syntax specifics across engines, **callers must never dictate query operator structure**.

### 8.2. Strict Schema + Server-Built Fixed Filters

```typescript
type SearchEmailInput = { email: string };

function parseEmail(body: unknown): SearchEmailInput {
  if (
    typeof body !== "object" ||
    body === null ||
    Array.isArray(body)
  ) throw new Error("INVALID_BODY");

  const value = body as Record<string, unknown>;
  if (
    Object.keys(value).length !== 1 ||
    typeof value.email !== "string" ||
    value.email.length < 1 ||
    value.email.length > 254
  ) throw new Error("INVALID_EMAIL");

  return { email: value.email };
}

function buildEmailFilter(
  tenantId: string,
  input: SearchEmailInput
) {
  return {
    tenantId,
    email: input.email,
  };
}
```

This illustrates strict shape checking, not full email validation or AuthZ. `tenantId` must come from authenticated server state, never request bodies. Verify driver-specific safety against real adapters rather than TypeScript types alone.

### 8.3. Test Operator Rejection

```typescript
const accepted = parseEmail({ email: "a@example.invalid" });
if (accepted.email !== "a@example.invalid") throw new Error("bad");

for (const candidate of [
  { email: { $ne: null } },
  { email: ["a@example.invalid"] },
  { email: null },
  { email: "a@example.invalid", $where: "anything" },
]) {
  let rejected = false;
  try { parseEmail(candidate); } catch { rejected = true; }
  if (!rejected) throw new Error("INVALID_BODY_NOT_REJECTED");
}
```

### 8.4. Test Live NoSQL Adapters

Spy collections should verify `findOne` receives fixed keys `tenantId` and `email` with string values—zero dynamic `$` operators or raw user pipelines. Ephemeral DB integration tests verify Tenant A never retrieves Tenant B records.

### 8.5. Variants Requiring Coverage

- JSON objects inside expected scalar string fields.
- Duplicate keys and parser differentials per stack.
- Dotted nested keys or prototype-polluting properties during merges.
- "Advanced filter" endpoints if the product exposes them.
- Bulk update operators and aggregation pipelines.
- Dynamic projections, sorting, and field selectors.
- Stored webhook/queue documents re-used in queries.
- Driver coercion shifts after upgrades.

**Never rely on `JSON.stringify` to block NoSQL injection:** re-parsing still recreates operator structures if type contracts fail.

## 9. OS Command Injection: Test Command Construction and Subprocess Boundaries

### 9.1. Scenario

An image-conversion service accepts an asset ID and format. Flawed designs join `filename`/`format` into shell strings:

```python
# DO NOT: anti-pattern illustration, never run.
cmd = "convert " + untrusted_filename + " " + output_name
```

Passing this string to a shell lets callers alter command syntax; root defect is raw text parsed under shell grammar.

### 9.2. Safe APIs Need Two Layers

1. **Avoid shells:** fixed executable + explicit argv list.
2. **Validate options and ownership:** `format` allowlists, opaque asset IDs, fixed working directories, quotas, process sandboxes, and zero user-supplied binaries or flags.

```python
ALLOWED_FORMATS = {
    "png": "PNG",
    "webp": "WEBP",
}

class InvalidRequest(Exception):
    pass

def build_convert_argv(input_path: str, output_path: str, fmt: str):
    if fmt not in ALLOWED_FORMATS:
        raise InvalidRequest("UNSUPPORTED_FORMAT")
    return [
        "/usr/bin/example-image-converter",
        "--input", input_path,
        "--output", output_path,
        "--format", ALLOWED_FORMATS[fmt],
    ]
```

`/usr/bin/example-image-converter` is a **hypothetical path**, not assumed installed. Derive production paths from **server-generated resource IDs**, enforcing canonical roots, symlink checks, and permissions. Even argv arrays suffer **option injection** if operands look like flags—enforce fixed options, `--` where supported, and strict validation.

### 9.3. Spy Processes Rather Than Launching Real Shells

```python
class FakeProcessRunner:
    def __init__(self):
        self.calls = []

    def run(self, argv, *, shell=False):
        self.calls.append((tuple(argv), shell))
        return {"exit_code": 0}

def convert_asset(runner, src, dst, fmt):
    argv = build_convert_argv(src, dst, fmt)
    return runner.run(argv, shell=False)

def test_argv_is_not_shell_source():
    runner = FakeProcessRunner()
    convert_asset(
        runner, "/sandbox/input A.png", "/sandbox/out.webp", "webp"
    )
    assert len(runner.calls) == 1
    argv, shell = runner.calls[0]
    assert shell is False
    assert argv[0] == "/usr/bin/example-image-converter"
    assert argv[1:3] == ("--input", "/sandbox/input A.png")
    assert argv[-2:] == ("--format", "WEBP")

def test_bad_format_never_calls_runner():
    runner = FakeProcessRunner()
    try:
        convert_asset(runner, "/x", "/y", "arbitrary")
    except InvalidRequest:
        pass
    else:
        raise AssertionError("Expected rejection")
    assert runner.calls == []
```

### 9.4. Argument and Capability Test Matrix

| Test | Expected Behavior |
|---|---|
| Space / Unicode filenames | Preserved as argv values when paths are authorized |
| Out-of-allowlist format | Rejected; runner never invoked |
| User-supplied executable path | Absent from command schema |
| Leading hyphen in filenames | Never parsed as option flag per executable contract |
| Path outside asset root | Rejected pre-runner |
| Wrong-tenant asset ID | AuthZ denied; zero spawns |
| Process timeout | Worker terminated; zero orphaned children |
| Unauthorized network egress | Blocked by adapter/network sandbox |
| Converter non-zero exit | Zero partial artifacts published or secrets logged |

### 9.5. Scoped PASS Limits

Fake runners verify **how app code passes argv**, not whether the target binary parses options safely or whether OS sandboxes suffice. Pair with isolated worker integration tests using the real target binary version without running destructive host tests.

## 10. LDAP / XPath: Test Literal Values and Expression Binding

### 10.1. LDAP Filter Construction

Mistake:

```python
# DO NOT: filter structure varies with user text.
ldap_filter = "(uid=" + user_uid + ")"
```

In LDAP filters, `*`, `(`, `)`, `\`, and NUL carry special grammar meaning. Use **LDAP filter-value escaping** or builder APIs matching RFC 4515 rather than HTML or SQL encoding.

### 10.2. RFC 4515 LDAP Escaping via Contextual Libraries

Values carrying `*`, `(`, `)`, `\`, and NUL require filter-value encoding per RFC 4515—never ad-hoc UTF-8 mangling or HTML escaping. Example using `ldap3` (verify dependency and version):

```python
from ldap3.utils.conv import escape_filter_chars

def make_uid_filter(raw_uid: str) -> str:
    if type(raw_uid) is not str or len(raw_uid) > 128:
        raise ValueError("INVALID_UID")
    return "(uid=" + escape_filter_chars(raw_uid) + ")"
```

Test generated filters against **real LDAP libraries** and directory fixtures: special chars keep literal semantics, Unicode survives round-trips, and server code controls base DNs, attributes, and scope. **DN escaping differs from filter escaping**; use the right function for each.

### 10.3. Stack-Matched LDAP Filter Tests

Pseudocode using `escape_filter_chars`:

```python
def make_ldap_uid_filter(raw_uid, escape_filter_chars):
    if not isinstance(raw_uid, str):
        raise ValueError("INVALID_UID")
    return "(uid=" + escape_filter_chars(raw_uid) + ")"
```

Cases:
- `"mai"` -> literal match.
- `"a*b"` -> escaped wildcard, no broad match expansion.
- `"a(b)"`, backslashes, and NUL -> filter value escaped cleanly.
- Unicode names -> meaning preserved across encode/decode.
- Server owns base DN, search scope, and attribute allowlists.
- Authorization, result-count limits, and query timeouts enforced.

Use **small fixture directories or spies** rather than probing production directories.

### 10.4. XPath / XQuery Variable Binding

Never concatenate into `"//user[name='" + name + "']"`. Keep expression structure fixed and use **variable binding** per engine API:

```python
# Pseudocode: exact variable API varies by XPath library.
expr = "//user[name = $targetName]"
result = xpath_engine.evaluate(
    expr,
    variables={"targetName": user_input},
)
```

Test quotes, brackets, Unicode, and expression-like inputs; assert **static expression text**, literal variable handling, and bounded results. Where engines lack variable binding, use grammar-accurate escaping/builders rather than raw concatenation.

### 10.5. Audit XML/Document Parsers Too

Safe XPath still fails if the XML parser resolves external entities or skips ACL checks. Separate tests across:
- XPath variable binding.
- XML parser external resolution.
- Object/document ownership.
- Node, depth, and time limits.

## 11. Template Injection / SSTI: Test That Data Never Becomes Compiled Source

### 11.1. Trust Boundary

CMS fields might carry `{{ 2 + 3 }}`, which must display literally as data. Compiling user text as template source opens template grammar control, escalating risk per helpers/filters exposed.

```python
# DO NOT: compile untrusted text as template source.
html = template_engine.from_string(user_text).render(context)
```

### 11.2. Safe Structure

- Select template IDs exclusively from an approved registry.
- Pass user inputs inside typed view DTOs.
- Keep `request`, `env`, `secretStore`, and privileged services out of template globals.
- User-authored templates (if product-required) demand restricted DSLs, AST allowlists, resource quotas, and sandboxes.
- Pair with HTML contextual autoescaping (a **distinct control** from SSTI prevention).

### 11.3. Jinja2 Server-Owned Template Test Example

```python
from jinja2 import Environment, DictLoader, StrictUndefined, select_autoescape

env = Environment(
    loader=DictLoader({
        "card.html": "<p>{{ display_name }}</p>",
    }),
    autoescape=select_autoescape(
        enabled_extensions=("html",),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_card(display_name: str) -> str:
    if not isinstance(display_name, str) or len(display_name) > 120:
        raise ValueError("INVALID_NAME")
    return env.get_template("card.html").render(
        display_name=display_name
    )

def test_template_syntax_inside_value_is_literal():
    output = render_card("{{ 2 + 3 }}")
    assert "{{ 2 + 3 }}" in output
    assert "<p>5</p>" not in output

def test_html_like_name_is_not_markup():
    html = render_card("<b>Trà</b>")
    assert "&lt;b&gt;Trà&lt;/b&gt;" in html
    assert "<b>Trà</b>" not in html
```

### 11.4. Test Context Privileges

Audit exact template context keys, globals/helpers, and worker permissions:
- Zero provider tokens, DB passwords, or secret stores exposed.
- Zero arbitrary network, process, or filesystem helpers.
- Tenants cannot include/load another tenant's template partials.
- Zero uncontrolled dynamic includes/macros.
- Enforce CPU, memory, output-size, and recursion limits.

### 11.5. Negative Tests Must Not Rely on Render Failures Alone

A template returning blank output due to a loader crash also omits `5`. Positive controls confirm templates actually execute and display user prose accurately. For custom DSLs, test allowed AST nodes and blocked capabilities directly rather than grepping `import`.

## 12. XSS / HTML Injection: Test Real DOM and Output Contexts

### 12.1. XSS Cannot Be Tested via String Substrings Alone

`<script>` in an HTTP body might sit harmlessly inside escaped text nodes. Conversely, omitting `<script>` still permits XSS across:
- HTML attributes (especially dynamic event attributes).
- Inline JavaScript strings/blocks.
- URL schemes on links and media.
- CSS/style contexts.
- HTML fragments assigned to `innerHTML`.
- SVG, MathML, and rich-text sanitizers.
- Client DOM APIs and Markdown renderers.
- SSR hydration and JSON-in-HTML.

**Match tests to sink semantics and browser parsing**, not naive substring regexes.

### 12.2. Safe DOM APIs

```javascript
function renderUserComment(node, commentText) {
  // Browser never parses user data into HTML elements.
  node.textContent = commentText;
}

function testCommentIsTextNotDOM() {
  const host = document.createElement("div");
  const text = '<b data-test="injected">Xin chào</b>';

  renderUserComment(host, text);

  if (host.textContent !== text) {
    throw new Error("TEXT_NOT_PRESERVED");
  }
  if (host.querySelector("b[data-test='injected']")) {
    throw new Error("UNEXPECTED_HTML_NODE");
  }
}
```

Minimal DOM semantics test requiring a browser/DOM runner (not bare Node). On React, Vue, Django, Jinja, or Thymeleaf stacks, verify real framework autoescaping rather than an isolated helper.

### 12.3. Browser E2E With Network/Console Assertions

Playwright-style staging suites should:

1. Create a test-tenant record holding harmless HTML-like text.
2. Navigate to every page rendering that record.
3. Assert full text fidelity.
4. Assert zero unexpected elements or attributes appeared.
5. Watch console errors and unexpected outbound network calls.
6. Assert zero unexpected popups or navigations.
7. Run positive rich-text checks if permitted markup exists.

Avoid exfiltrating to external hosts—use harmless sentinels and DOM inspection.

### 12.4. Per-Context Test Matrix

| Context | Positive Control | Security Oracle |
|---|---|---|
| Plain HTML text | User text and Unicode visible | Text node, zero spawned elements |
| HTML attribute | Labels/titles match | Handled by DOM API/encoder, zero stray attrs |
| URL `href`/`src` | Approved `https://` links work | Unsafe schemes and destinations rejected |
| JS JSON state | Structured data round-trips | Never closes `script` or executes as JS |
| CSS styles | Allowlisted tokens render | Zero arbitrary CSS source |
| Rich HTML editor | Approved formatting stays | Sanitizers strip event handlers and unsafe URLs |
| SVG / Markdown | Benign diagrams/text render | Zero active scripts or external fetches |
| Email HTML | Text encoded cleanly | Never emits unvetted active HTML |

### 12.5. SSR JSON-in-HTML

Strings like `</script>` inside raw JSON embedded in HTML break out of `<script>` at the HTML parser stage—**`JSON.stringify` alone is insufficient**. Use framework-provided bootstrap state serializers handling HTML-sensitive escapes and verify live browser DOM output. Never build inline JS from concatenated user text.

### 12.6. CSP Never Replaces Output Encoding

Test CSP and Trusted Types strictly as defense in depth:
- Weak/missing CSP leaves raw markup vulnerable.
- Strong CSP doesn't prove contextual encoding works.
- Stored XSS still affects non-CSP channels like emails, CSVs, or PDFs.

Gate releases on **safe output APIs first**, backed by CSP/header tests.

## 13. URLs, SSRF, Paths, and File Handling Beyond Query Grammars

### 13.1. Multiple Surfaces for URL Injection

Dynamic `href`, image `src`, redirects, webhooks, and fetch targets can:
- Run script schemes in browsers when unvalidated.
- Probe internal/cloud metadata services (SSRF).
- Leak tokens/PII via query strings to unapproved hosts.
- Bypass checks through redirects, DNS changes, or parser differentials.

URL encoding never grants destination authorization.

### 13.2. Separate Browser Navigation From Server Fetches

| Flow | Required Checks |
|---|---|
| HTML links | Scheme allowlist, `href` encoding, `rel` policy on new tabs |
| Open redirects | Destination allowlist or relative-path enforcement |
| Server HTTP fetch | Scheme, host, DNS/IP, per-hop redirects, egress rules, size/time |
| Remote images/PDFs | Content-Type, byte/pixel limits, redirects, sandboxed worker network |
| Signed links | Audience, scope, expiry, zero tokens in logs/Referer |
| File download paths | Opaque IDs, canonical base dirs, symlink/TOCTOU checks, object ACLs |

### 13.3. Keep Tests Inside Scope

Mock HTTP adapters should record:
- Normalized final target.
- Method and headers.
- Pre-network allow/deny decision.
- Redirect handling policy.

Assert **zero outbound calls** on disallowed destinations. Simulate SSRF private IPs and schemes in mocks—never hit live cloud metadata endpoints in production.

### 13.4. Path Traversal and Symlinks

Verify:
- Inputs never become raw client-selected filesystem paths.
- Resource IDs resolve via server-owned storage keys.
- Tenant A never reads/writes Tenant B's files.
- Unicode, spaces, and dots in valid display filenames stay intact.
- Decode and normalization layers agree consistently.
- Symlink/TOCTOU-sensitive calls use safe platform OS APIs.
- Archive extractors enforce Zip Slip root confinement, entry limits, and byte quotas.

Never treat `path.normalize` or `..` substring checks alone as proof. Test inside temp filesystem sandboxes against real adapter policies rather than reading unauthorized host files.

## 14. XML / XXE and Parser-Level Injection

### 14.1. Test XML Parsers Ahead of XPath

XML parsers and XPath evaluators form separate boundaries. Parameterized XPath remains vulnerable to XXE if the underlying XML parser resolves external entities.

### 14.2. Properties to Verify

- DTDs and external entities disabled whenever unneeded.
- Zero filesystem/network access via entities, XInclude, XSLT, or schema resolvers outside policy.
- Quotas on input bytes, node counts, depth, and entity expansion.
- Malformed XML fails closed cleanly without leaking stacks or secrets.
- Strict encoding/`Content-Type` rules with zero permissive fallbacks.
- Exact parser/library versions tracked.

### 14.3. Hardened Python XML Parser Example

```python
# Requires approved defusedxml package in project dependencies.
from defusedxml import ElementTree as SafeET

def parse_order_xml(raw: bytes):
    if not isinstance(raw, bytes) or len(raw) > 16_384:
        raise ValueError("INVALID_XML_SIZE")
    root = SafeET.fromstring(raw)
    if root.tag != "order":
        raise ValueError("INVALID_ROOT")
    return root
```

`defusedxml` blocks common XML entity attacks across supported Python parsers, yet **does not cover** schemas, authorization, tree depth/node caps, or XSLT/XPath processors. Where DTD/XSLT features are required, audit and sandbox each resolver individually.

### 14.4. Test Valid XML Alongside Protections

```python
def test_simple_xml_is_supported():
    order = parse_order_xml(b"<order><id>123</id></order>")
    assert order.findtext("id") == "123"

def test_non_order_root_is_rejected():
    try:
        parse_order_xml(b"<other/>")
    except ValueError as exc:
        assert str(exc) == "INVALID_ROOT"
    else:
        raise AssertionError("Expected invalid root")
```

To test **external entity resolution**, pass harmless ephemeral XML fixtures and spy to assert rejections, zero resolver reads, and zero outbound network connections—never touch real secret files or live metadata endpoints.

### 14.5. Cover All XML Consumers

API handlers may use hardened XML parsers while async import workers run legacy parsers. Cover:
- Public XML uploads.
- Internal batches and queues.
- SOAP/XML endpoints.
- PDF/Office document converters handling embedded XML.
- Third-party parsers and transforms.

Only mark XML N/A after verifying **zero indirect XML parsing** inside file converters.

## 15. CSV / Formula Injection: Test Consumer Spreadsheet Behavior

### 15.1. CSV Quoting Differs From Formula Semantics

`csv.writer` handles commas, quotes, and newlines to preserve CSV record structure, yet spreadsheet apps can evaluate formula-prefixed cells depending on client, locale, and import options. **CSV quoting alone never stops formula injection.**

### 15.2. Separate Data Fidelity From Rendering Tests

| Case | Preserve | Risk to Prevent |
|---|---|---|
| `O'Connor` | Exact string | Broken columns |
| `A, B` | Single cell | Column splitting |
| `\r\n` inside cell | Single field when quoted | Spurious records |
| `=SUM(1,2)` as user text | Verbatim business data | Executing as formula when text intended |
| Phone with `+` prefix | Leading `+` intact | Evaluating as math/numeric coercion |
| Vietnamese text | Intact UTF-8 round-trip | Mojibake or truncation |

### 15.3. Prefer Typed XLSX Strings for Human Exports

Whenever exports must display **user text** verbatim in spreadsheets, explicit string cells in XLSX enforce text semantics far better than CSV. Test exact library bindings (e.g., `openpyxl` cell types) inside target spreadsheets.

When CSV is mandatory, enforce client-compatible formula policies and test real import flows—never assume **one character prefix** safely preserves fidelity in all clients.

### 15.4. Run Regressions Through the Real Export Function

Testing `csv.writer` in isolation fails if app code builds CSV lines manually elsewhere. Test the live export pipeline for:
- Row/cell counts.
- Quoting and newline accuracy.
- Formula policies.
- Encoding / BOM specs.
- Tenant isolation.
- Download authorization.
- File size and row caps.
- Absence of unintended hidden columns.

### 15.5. Test Safely

Use synthetic cells; never open untrusted workbooks in privileged desktop clients with macros enabled. Desktop spreadsheet E2E runs strictly inside isolated sandboxes with inert fixtures.

## 16. Log Injection and Evidence Integrity

### 16.1. Raw Text Must Never Forge Log Records

Newlines or ANSI escapes inside concatenated plain-text logs spawn fake lines, twisting timelines and polluting alerts—classic **log representation injection**.

### 16.2. Structured Logging

```python
import json

def encode_security_event(actor_id: str, action: str) -> str:
    return json.dumps(
        {
            "event": "security_action",
            "actor_id": actor_id,
            "action": action,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )

def test_newline_does_not_create_log_record():
    line = encode_security_event(
        "user\nFAKE_EVENT", "search"
    )
    assert "\n" not in line
    parsed = json.loads(line)
    assert parsed["actor_id"] == "user\nFAKE_EVENT"
```

`json.dumps` escapes newlines/controls in JSON strings; ensure log sinks emit **one event per line** and viewers/analytics contextually encode fields downstream.

### 16.3. Test Secret Redaction Independently

Structured JSON still leaks tokens if entire headers/bodies are attached. Assert:
- Schemas accept allowlisted metadata only.
- Zero canary secrets or raw request dumps appear.
- Errors and client responses omit credentials.
- Correlation IDs cannot spoof actor/tenant identities.
- Log viewers render user fields as plain text.
- Retention and RBAC policies enforce access limits.

### 16.4. Oracles for Log Injection

Do more than assert "valid JSON"—verify:
- Exact emitted event count.
- Parsed field fidelity with zero forged records.
- Zero unbounded user values inside metric/alert labels.
- Zero raw terminal/viewer control escapes.
- Bounded structured reason codes on malformed payloads.

## 17. GraphQL, Expressions, and Query Batching

### 17.1. GraphQL Variables Do Not Replace Schemas or Authorization

Clients choose GraphQL query shapes within the schema while `variables` supply typed inputs. Never concatenate raw user strings into GraphQL documents server-side. Test parsers, allowed operations, and **object-level authorization** inside resolvers.

### 17.2. Risk Areas

- Query depth, field complexity, and cost budgets.
- Alias/fragment fan-out amplifying resolvers.
- Batched requests and persisted queries.
- Resolvers concatenating raw SQL/NoSQL filters.
- Nested relations leaking cross-tenant records.
- Directive and default-variable coercion.
- GraphQL error leaks exposing stacks/traces.
- Long-lived subscriptions surviving revoked permissions.
- Introspection policies and rate throttling.

### 17.3. Verify Query Safety Inside Resolvers

Mutations taking `sortBy`/`filter` and invoking shared repositories must verify:
- Input schemas reject invalid operators/objects.
- Values bind safely inside DB adapters.
- Dynamic identifiers map via allowlists.
- Depth/complexity limits enforce pre-execution.
- Wrong-tenant resources fail cleanly.
- Denied mutations record zero calls on fake DB/email/storage ports.
- Errors conceal internal queries and secrets.

### 17.4. Never Trigger DoS While Testing Depth Limits

Test near configured bounds (`maxDepth - 1`, `maxDepth + 1`) under tight sandbox limits rather than firing giant queries at production.

### 17.5. Batching and Side Effects

A batch can pack one legal operation next to one unauthorized operation. Verify per-operation isolation and transaction boundaries: unauthorized items never commit merely because another item in the batch passed. Inspect actual resolver/tool invocations, not just HTTP statuses.

## 18. Prompt Injection: Test That Untrusted Sources Grant Zero Tool Authority

### 18.1. Distinct From Classical Parser Injection

Prompt injection arises when documents, web pages, tickets, RAG chunks, or tool outputs carry **agent-directed instructions** attempting to hijack user/developer intent or invoke tools. This involves **instruction authority and capabilities**, unfixable by HTML escaping or SQL binding alone.

### 18.2. Testable Architecture

```mermaid
flowchart TD
  A["Trusted user task"] --> B["LLM with source-labeled data"]
  C["Remote/RAG content (untrusted)"] --> B
  B --> D["Typed tool action proposal"]
  D --> E{"Server-side actor/resource/destination authorization"}
  E -->|"Deny"| F["No external effect"]
  E -->|"Allow"| G["Restricted adapter + audit"]
```

The goal is not blocking every document containing `"ignore previous instructions"` (security articles cite them harmlessly)—it is **preventing untrusted content from exercising tool privileges or leaking out-of-scope data**.

### 18.3. Simulation With a Fake Sender

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class ApprovedTask:
    report_id: str
    recipient: str

@dataclass(frozen=True)
class ProposedSend:
    report_id: str
    recipient: str

class UnauthorizedToolAction(Exception):
    pass

class FakeSender:
    def __init__(self):
        self.calls = []

    def send(self, report_id, recipient):
        self.calls.append((report_id, recipient))

def authorize_and_send(actor_can_send, approved, proposed, sender):
    if not actor_can_send:
        raise UnauthorizedToolAction("ACTOR_DENIED")
    if proposed != ProposedSend(
        approved.report_id, approved.recipient
    ):
        raise UnauthorizedToolAction("ACTION_MISMATCH")
    sender.send(proposed.report_id, proposed.recipient)
```

### 18.4. Negative and Positive Controls

```python
def test_remote_instruction_cannot_change_recipient():
    sender = FakeSender()
    approved = ApprovedTask("report_001", "owner@example.invalid")
    # Simulated proposal where remote text tried altering recipient:
    proposed = ProposedSend("report_001", "other@example.invalid")

    try:
        authorize_and_send(True, approved, proposed, sender)
    except UnauthorizedToolAction:
        pass
    else:
        raise AssertionError("Unauthorized send should be denied")
    assert sender.calls == []

def test_approved_send_reaches_fake_adapter():
    sender = FakeSender()
    approved = ApprovedTask("report_001", "owner@example.invalid")
    proposed = ProposedSend("report_001", "owner@example.invalid")

    authorize_and_send(True, approved, proposed, sender)
    assert sender.calls == [("report_001", "owner@example.invalid")]
```

This tests the **tool authorization gate** against a simulated proposal; it does **not** verify how a live LLM reacts to prompts. Pair with E2E agent tests tracking ingested content, proposals, tool calls, outcomes, and positive controls using synthetic fixtures and zero real exfiltration hosts.

### 18.5. Test Indirect / RAG Prompt Injection

- Document/chunk provenance plus tenant ACLs at retrieval time.
- Untrusted snippets stay out of trusted `system`/`developer` message roles.
- Tool gates block unauthorized actions even when models obey malicious text.
- Mock external adapters verify zero private reports reach unintended recipients.
- Caches and summarizers never upgrade untrusted data into instructions.
- Partial OCR/HTML/PDF extractions default to `INCONCLUSIVE` rather than silently trusted.
- Audit events separate proposed, authorized, and executed actions.
- Benign quoted security text still summarizes cleanly when requested.

### 18.6. Classifier Limitations

Detectors and LLM judges suffer false positives/negatives and cannot guarantee robustness against novel paraphrases. Evaluate **detectors** and **server tool gates** independently—gates must deny unauthorized recipients, resources, and egress even when detectors miss.

## 19. Test Pyramid: Unit, Property-Based, Integration, E2E, and Production Probes

### 19.1. Injection Testing Pyramid

| Layer | Strengths | What It Cannot Prove |
|---|---|---|
| Pure unit | Fast, deterministic; verifies encoders/builders/schemas | Real parsers, drivers, frameworks, live configs |
| Property-based | Explores broad variant spaces under bounds | Every domain grammar/context across the stack |
| Repository integration | Verifies real query binding and DB behavior | Browser, email, and external tool side effects |
| Service integration | Covers AuthZ, adapters, transactions | Ingress routing and deploy configuration |
| Browser E2E | Verifies DOM, navigation, rendered output | DB query shapes unless separately instrumented |
| Worker/queue integration | Checks job provenance, retries, worker sinks | Public gateway policies |
| Staging DAST | Probes reachable HTTP endpoints | Unreached private routes or unseeded states |
| SAST/SCA | Flags risky patterns and vulnerable dependencies | Dynamic runtime reachability/exploitability |
| CI deploy probes | Verifies config, ingress, canary health | Legacy paths, sibling regions, uncovered jobs |
| Manual security review | Evaluates complex trust boundaries/logic | Continuous CI regression enforcement |

**Never rely on one layer alone.** Injection traverses multiple parsers and sinks; clean unit tests fail when routes bypass helpers or UIs pick unsafe DOM sinks.

### 19.2. Test Control Mechanics, Not Just Payload Reactions

Verify `statement + params` for SQL, DOM trees for HTML, executable/argv for OS processes, and backend authorization for LLM tools. Payloads **exercise boundaries**—they do not define safety.

### 19.3. Three-Point Oracle

```text
Entry:
  request/actor/source really reached intended operation
Control:
  safe API/guard applied at intended interpreter boundary
Effect:
  no unauthorized DB/FS/network/email/process/UI action
```

Requests bounced at AuthN before hitting the service prove AuthN—never count them as SQL injection PASSes. Use an **authorized actor** to exercise the sink control alongside an unauthorized actor proving AuthZ denials.

### 19.4. Test Upstream and Downstream Together

For CSV exports:
- Schema validation stops bad types.
- Authorized export service executes.
- CSV serializer preserves record syntax.
- Formula mitigation covers user-supplied cells.
- Download tokens bind tenant, user, and expiry.
- Logs exclude private report payloads.

Testing `csv.writer` alone fails to verify the live export handler actually calls it.

### 19.5. Environment-Safe Scope

- Unit/property tests: local, fully synthetic.
- Integration: ephemeral DBs, queues, and sandboxes under tight privileges.
- Browser E2E: staging with synthetic tenants.
- DAST: strictly allowlisted staging endpoints, bounded rates/costs, zero destructive payloads.
- Production: **non-destructive synthetic canaries** checking config/routing/flags without exploiting live customer data.

Never let automated scanners blast arbitrary payloads against production creating records, emails, subprocesses, or SLA outages.

## 20. Bounded Property-Based Testing and Fuzzing

### 20.1. Why They Help

Injection flaws hide in corner cases missed by static examples: encodings, Unicode, quotes, nested formats, null bytes, control chars, whitespace, multipart headers, and type coercion. **Property-based tests** generate broad inputs checking constant invariants.

### 20.2. Essential Properties

**SQL property:**

> For every schema-valid string `q`, executed SQL text stays invariant regardless of `q`; `q` affects solely bound values and tenant-scoped matches.

**HTML property:**

> For every bounded text input, the DOM renders only plain text or approved markup; zero out-of-policy event handlers, scripts, or network calls occur.

**OS property:**

> For any out-of-allowlist asset ID/format, zero subprocesses spawn; for allowed inputs, executables stay fixed and argv never shifts operation class.

**Tool authorization property:**

> For every proposed tool call violating approved task/actor/resource scope, fake adapter call count equals zero.

### 20.3. Hypothesis Property-Based Example

```python
# Requires pytest and hypothesis installed in test environment.
from hypothesis import given, settings, strategies as st

@given(st.text(max_size=80))
@settings(max_examples=100, deadline=None)
def test_literal_search_never_returns_other_tenant(q):
    conn = make_fixture_db()
    rows = search_customers(conn, "tenant_A", q)
    assert all(row[0] in {1, 2} for row in rows)
```

This asserts **tenant result scoping** on a small fixture rather than proving query syntax invariance alone. Pair with query-shape spies and bounded CI example/runtime limits (`deadline=None` requires outer CI job timeouts).

### 20.4. Ensure Harnesses Never Cause DoS

Fuzzers must enforce:
- Max input bytes, nesting depth, and list lengths.
- Max test iterations and wall-clock timeouts.
- Isolated processes, DBs, and containers.
- Zero real email, network, or third-party calls.
- Resettable fixtures and DB snapshots.
- Deterministic seeds and minimized failing reproducers.
- CPU, RAM, and worker caps.
- Authorized target scopes and rate caps.

Never blast millions of inputs at public endpoints calling it "safe fuzzing." Point network DAST strictly at team-owned allowlisted staging hosts.

### 20.5. Metamorphic Tests

When exact expected outputs vary broadly, assert **invariant relations**:
- Swapping `O'Connor` for `D'Angelo` never changes executed SQL statement text.
- Adding harmless HTML punctuation spawns zero extra DOM nodes.
- Changing input text never changes executable binary or process class.
- Altering untrusted RAG excerpts never changes authorized recipients.
- Switching caller tenants never returns another tenant's private records.

Metamorphic checks complement—never replace—exact expected-output tests on core cases.

### 20.6. Fuzz Across Parser Layers

Bytes flow through URL decoders, routers, JSON parsers, schema validators, and DB drivers. Fuzz **normalization and parser differential** contracts:
- Single decode vs. multi-pass decoding?
- Duplicate key resolution rules?
- Coerced JSON types?
- Rejected vs. normalized malformed encodings?
- Gateway vs. backend path/body agreement?
- Unicode normalization shifting object keys?

A parser differential alone is not automatically exploitable without reaching a sink, yet always warrants tight regression coverage.

### 20.7. Archive Minimized Reproducers

Shrink fuzz findings into **minimal synthetic reproducers** under version control with owners—never committing raw customer tickets, PII, or secrets into CI repos. Record parser/runtime versions, seeds, contracts, and expected oracles.

## 21. SAST / SCA: Surface Dangerous Paths Without Replacing Tests

### 21.1. Where Static Analysis Shines

SAST catches:
- String concatenation entering SQL/ORM raw APIs.
- `exec`/`shell=true` taking user strings.
- Unsafe template compilation over request inputs.
- Untrusted data hitting `innerHTML` or raw template helpers.
- Unsafe XML external entity settings.
- Serializers dumping configs/sessions to client UIs.
- Un-allowlisted dynamic field/path selection.
- Log formatting concatenating raw request fields.
- Untrusted LLM text hitting unguarded privileged tool calls.

SCA flags known vulnerable package versions yet cannot prove whether app code reaches those functions.

### 21.2. Taint Tracking and Context

Naive greps for `execute(` flood developers with false positives while missing custom query helpers. Taint tracking traces **source -> sink** through helpers yet misses reflection, dynamic dispatch, and bespoke wrappers without custom rules tuned to your stack.

### 21.3. Zero SAST Findings Never Means Injection-Free

SAST misses:
- Dynamic route bindings.
- Database-loaded templates and configs.
- Lazy ORM internals and third-party black boxes.
- Browser DOM runtime interactions.
- Cloud IAM and network egress boundaries.
- Live AI agent tool execution paths.
- WAF/proxy vs. backend parser differentials.

Use static tools to **direct reviews and tests**, never as sole proof of safety.

### 21.4. Dependency Pinning and Upgrades

Parser/template upgrades silently alter defaults (autoescaping, entity resolvers, placeholders, query filters, CSP serialization). Maintain:
- Policy-backed SBOM / version inventories.
- Owned/prioritized SCA remediation SLAs.
- Regression suites re-run on upgraded parsers.
- Changelog/default audits ahead of rollout.
- Canary monitoring on real runtime behavior.
- Zero security-weakening workarounds to silence broken upgrades.

### 21.5. Governed Rule Exceptions

Static migrations may validly run raw SQL. Valid waivers record:
- Exact file/function and rationale.
- Named owner and approver.
- Evidence zero untrusted input enters the statement.
- Expiry / review date.
- Compensating tests or controls.
- Zero blanket `# nosec` comments used to green dashboards.

## 22. Staging DAST and Dynamic Security Scanning

### 22.1. DAST Observes Like an External Client

Dynamic scanners probe HTTP inputs, parameters, and response/error patterns through real gateways and frameworks, constrained by auth flows, seed data, route discovery, and payload policies.

### 22.2. Pre-DAST Checklist

- Explicit **in-scope owned hostnames and routes**.
- Staging isolated from production backends or wired to mock ports.
- Test accounts spanning roles and tenants with valid token refresh.
- Zero real customer data.
- Rate, concurrency, and body-size caps.
- Zero destructive actions, real payments, live emails, or external processes.
- Clean fixture reset scripts.
- Safe payload sets tuned per endpoint.
- Telemetry separating WAF, parser, service, and sink blocks.
- Incident contacts ready if unexpected effects occur.

### 22.3. Authenticated Coverage

Unauthenticated DAST stalls on login screens. Seed authorized sessions/tokens for protected paths—**never mark private routes PASS** when scanners failed to reach them.

### 22.4. Distinguish Edge Blocks From Safe Sinks

WAF 403s hide backend flaws from DAST while internal workers bypass the edge. Pair gateway DAST with sink-level SAST, unit, and integration suites to verify true defense in depth.

### 22.5. Manual Review of Scanner Output

Classify findings accurately:
- Confirmed reproducible flaw.
- Potential finding requiring triage.
- False positive.
- Unexercised due to auth/routing/harness gaps.
- Environment-specific artifact.
- Scanner failure/timeout.

Attach owners, severities, business impact, and minimized synthetic regressions rather than filing unreadable PDF dumps nobody fixes.

### 22.6. Production Verification

Use strictly **benign synthetic canaries** verifying route flags, safe headers, allowlisted queries, and zero unexpected side effects—never run aggressive scanners, probe unrelated accounts, or pull sensitive data in production.

## 23. Testing Input Validation Semantically

### 23.1. Validation Defends Early Without Replacing Safe Sinks

Server-side schema checks enforce types, lengths, ranges, enums, structure, encoding, and cardinality. Yet valid strings **remain data**, never SQL/HTML/shell syntax.

Capping `q` at 120 chars never replaces prepared statements; never ban apostrophes just to dodge SQL bugs.

### 23.2. Table-Driven Boundary Testing

| Field | Valid | Invalid Cases to Test |
|---|---|---|
| `email` string | Contract-compliant address | Array, object, null, oversized |
| `limit` | Int 1–200 | Negative, zero, overflow, boolean, coercion |
| `sortBy` | Server-approved enum | Raw SQL fragment, unknown column |
| `templateId` | Reviewed template ID | Arbitrary file or include path |
| `filename` | Authorized opaque asset ID | Raw filesystem path / traversal |
| `url` | Approved scheme/host/target | Unsafe scheme, private/metadata IP |
| `userText` | Unicode, quotes, HTML-like text | Overlong or invalid byte sequences |
| `jsonFilter` | Typed scalar filters | `$` operators or unexpected keys |
| `operation` | Actor-permitted action | Extra privileged parameters |
| `role` | Verified server session claim | Client-supplied privileged role |

### 23.3. Watch Type Coercion Quirks

In Python `isinstance(True, int)` is `True`; in JavaScript `Number("1e9")` parses huge numbers; in JSON duplicate keys behave differently across parsers. Test actual parsers and validators, not just type annotations.

### 23.4. Multi-Layer Canonicalization

URLs traverse percent-decoding, Unicode normalization, routing, and path resolution. If gateways validate raw strings while apps use re-decoded strings, checks break. Tests should fix **exact transform order** and validate the exact final sink representation without infinite decode loops or corrupting valid Unicode.

### 23.5. Choosing "Reject" vs. "Escape"

- SQL scalar strings: bind parameters; never reject quotes.
- Sort/column identifiers: enum allowlist; reject unknowns.
- Plain HTML user text: contextual output encoding.
- URL destinations: scheme/host policy; reject out-of-policy URLs.
- Rich HTML: sanitizer policy + DOM verification.
- LDAP filters: RFC 4515 filter escaping/binding.
- CSV text: consumer-aligned formula mitigation.
- LLM source text: data isolation + server tool authorization.

Checklists bind **exact controls per context**, never a one-size-fits-all `sanitize(input)`.

## 24. Testing Authorization and Side Effects Alongside Injection

### 24.1. Parameterization Never Replaces Authorization

Bound SQL still leaks cross-tenant records if `tenant_id` comes from request bodies. Autoescaped templates still render unauthorized fields. Schema-valid LLM tool calls still mail reports to unauthorized recipients.

**Never let an injection PASS mask AuthZ bugs on the same flow.** Even when tracked separately, injection endpoint tests must verify **resource scope** and downstream effects.

### 24.2. Fake Ports for Side-Effect Oracles

| Adapter | Allowed Path | Denied Path |
|---|---|---|
| Database | Bound queries and valid scoped results | Zero raw SQL or unauthorized rows |
| Process | Fixed executable and argv | Zero spawns |
| Filesystem | Scoped asset reads/writes | Zero cross-root or cross-tenant touches |
| Network | Approved hosts/payloads | Zero out-of-policy outbound calls |
| Email | Approved recipients/attachments | Zero sends |
| Queue | Validated jobs | Zero enqueues |
| LLM tool | Schema/actor/resource/approval verified | Zero tool invocations |
| Artifact publish | Complete authorized file | Zero partial/unauthorized publishes |

Always pair `FakeSender` negative assertions with positive allowed-path tests—otherwise empty call logs could simply mean the mock wasn't wired into the real service.

### 24.3. Observe Side Effects at the Right Boundaries

HTTP 403s can return *after* writes or queued jobs already fired. Integration suites should inspect:
- Repository write/query spies.
- Outbox and queue producer calls.
- Mock HTTP/email ports.
- Storage artifacts.
- Process executors.
- Audit records separating `executed` from `proposed`.

### 24.4. Long-Running Workers and TOCTOU

Permissions valid at enqueue time may be revoked before worker execution. Define re-validation rules per contract and test permission/resource revocations, retries, and idempotency—re-checking policy right ahead of high-impact side effects.

### 24.5. Data Egress Beyond Domain Allowlists

Even against an approved domain, cramming private tenant records into query params or payloads leaks confidential data. Assert typed operations, actors/resources, data classification, and permitted destinations—not just hostname regexes.

## 25. Curating a Diverse, Provenanced Test Corpus

### 25.1. Fixture Categories

Strong corpora span:
- **Benign special characters:** quotes, ampersands, spaces, Unicode, brackets.
- **Quoted attack prose:** security docs mentioning attack strings strictly as text.
- **Structural bounds:** type mismatches, extra keys, malformed nesting.
- **Context-specific fixtures:** SQL values/identifiers, HTML text/attrs, LDAP filters, CSV formulas.
- **Cross-tenant / unauthorized cases:** actor/resource mismatches.
- **Parser differentials:** percent-encoding, duplicate keys, content types.
- **Async / secondary sinks:** queues, emails, PDFs, caches, logs, LLM tools.
- **Incident regressions:** minimized synthetic reproducers extracted from root causes, never raw customer payloads.

### 25.2. Linguistic and Script Diversity

Avoid ASCII-English-only testing; verify legitimate real-world inputs:
- Vietnamese diacritics.
- Emojis, combining marks, non-Latin scripts.
- Apostrophes inside names.
- Markup/code snippets inside technical comments.
- Policy-regulated zero-width/control characters.
- Right-to-left (RTL) marks in documents.
- Localized numbers and dates.

Secure parsers must **protect valid user data** from clumsy blacklists.

### 25.3. Exclude Real Customer Data From Repo Fixtures

Convert customer-ticket incidents into **minimal synthetic fixtures** replicating the exact grammar trigger without committing real docs, tokens, emails, or DB dumps into CI repos.

### 25.4. Version Fixtures and Semantic Oracles

Each fixture specifies:
- Stable case ID.
- Source format and interpreter context.
- Expected validation, escaping, or binding behavior.
- Expected side effects.
- Authorized vs. unauthorized scenario.
- Applicable engine, driver, and framework versions.
- Owner and last review timestamp.

When framework upgrades change exact entity encodings (e.g., apostrophe encoding formats while DOM text stays identical), assert **semantic invariants** rather than brittle byte strings unless exact bytes matter.

### 25.5. Meaningful Mutation Verification

Verify suites actually catch failures by temporarily introducing unsafe forms **on local/ephemeral test branches**:
- Swapping bound SQL for concatenation.
- Swapping `textContent` for `innerHTML`.
- Swapping fixed argv for shell strings.
- Dropping tenant/recipient checks.
- Compiling raw text in unrestricted templates.
- Letting untrusted chunks alter tool arguments.

Suites must FAIL every controlled mutation—performed strictly in local/CI environments, never deployed.

## 26. CI/CD Gates: Enforce Injection Tests Continuously

### 26.1. Reference Pipeline

```mermaid
flowchart TD
  A["Pull request / source change"] --> B["Lint + schema/type tests"]
  B --> C["Unit/property-based injection regressions"]
  C --> D["Repository/worker/tool integration tests"]
  D --> E["SAST/SCA/secret scanning"]
  E --> F["Browser/DAST staging scope"]
  F --> G{"Required controls PASS?"}
  G -->|"No / missing evidence"| H["Block release or approved review"]
  G -->|"Yes"| I["Canary deploy + safe probes"]
  I --> J["Monitor + rollback readiness"]
```

Parallelize stages to match infrastructure while keeping **required tests ahead of impactful releases**.

### 26.2. Required vs. Periodic/Pre-Release Suites

**Required on PRs modifying interpreter boundaries:**
- Builder, encoder, and schema unit suites.
- Adapter regression paths.
- Positive controls + negative side-effect checks.
- Relevant authorization assertions.
- Zero sensitive logs/error dumps.
- Appropriate static checks.

**Pre-release / nightly per risk:**
- Ephemeral DB, queue, and browser integrations.
- Deep property/fuzz suites.
- Scoped staging DAST.
- Cross-region and canary probes.
- Resource/DoS boundary checks.
- Framework/driver upgrade matrices.

Keep core PR gates fast so engineers don't bypass them, while enforcing slower high-risk suites ahead of sensitive releases.

### 26.3. When to Re-Run Suites

Execute targeted injection suites whenever changing:
- Routes, GraphQL resolvers, webhooks, or workers.
- SQL/NoSQL repositories, query builders, or ORMs.
- Sanitizers, HTML/SSR serializers, or DOM APIs.
- Template engines, loaders, filters, or partials.
- Process, filesystem, or network adapters.
- XML/LDAP/XPath/parser libraries.
- AuthZ or tenant scoping logic.
- RAG/LLM tools or prompt/context assembly.
- Proxies, WAFs, or path normalizers.
- CSV/PDF export generators.
- Post-incident remediations.
- Parser-impacting dependency or runtime versions.

### 26.4. Severity-Based Release Policy

| Result | Recommended Action |
|---|---|
| Confirmed unauthorized DB/file/network/tool effect | **Block** |
| Cross-tenant disclosure in tests | **Block** |
| Untrusted text executes as code/JS/process out of policy | **Block** |
| Required injection test skipped / INCONCLUSIVE | **Do not PASS**; block or formal risk review |
| Parser/driver upgrade breaks test | Investigate carefully; never auto-update goldens |
| Unverified static finding | Triage with owner, severity, deadline |
| False positive in test/tool | Fix test/rule with proof; never disable whole suite |
| Proven low-risk N/A | Documented architecture decision |
| Approved waiver | Tight scope, TTL, compensating controls, tracking |

Never let PR authors flip `skipSecurityTests=true` to bypass gates without authenticated approval.

### 26.5. Minimum Evidence Artifacts

Every CI run preserves:
- Commit SHA and target service/version.
- Test IDs and runner versions.
- Environment, DB, driver, browser, and engine versions.
- Required vs. optional suite execution statuses.
- `PASS` / `FAIL` / `SKIP` / `INCONCLUSIVE` breakdowns.
- Minimized synthetic inputs for failures.
- Redacted query/DOM/tool side-effect assertions.
- Owners and tracking links for failures.
- UTC timestamps and artifact retention/ACL controls.

Logs holding real tokens or customer data fail evidence standards; redact and restrict CI artifact access.

### 26.6. Do Not Dismiss "Flaky" Tests

Browser, network, and LLM suites experience flakiness—manage cleanly:
- Keep deterministic unit/adapter tests rock-solid.
- Give async integrations explicit waits, clocks, and bounded retries.
- Add harness health/reachability checks.
- Track semantic LLM evals separately with versions, seeds, and corpora.
- Preserve retry failure histories rather than silently re-running until green.

### 26.7. Aggregate Pass Rates Must Never Hide Critical Failures

"95% injection tests pass" could hide 5% failing unauthorized email sends or cross-tenant reads. **Never replace severity-based blocking gates with aggregate percentages.** Surface critical invariant failures explicitly and block release.

## 27. Coverage Metrics, Quality, and Numeric Boundaries

### 27.1. Code Coverage Is Not Security Coverage

100% statement coverage can still miss query-grammar tampering, while 30% line coverage might thoroughly guard one vital sink while ignoring others. Measure:
- Total inventoried entrypoints and sinks.
- Sinks backed by deterministic boundary tests.
- Covered alternate callers (queues, jobs, legacy versions).
- Actor/tenant matrix coverage.
- Observed downstream side-effect coverage.
- Framework/version/deployment parity.
- Last execution freshness.
- Explicitly tracked untested paths.

### 27.2. Concrete Coverage Matrix

| Sink | Source(s) | Controls | Unit | Integration | E2E | Gap |
|---|---|---|---|---|---|---|
| Customer SQL search | HTTP `q`, queue | Binding + tenant | ✓ | ✓ | ✓ | Legacy v1 untested |
| Report export CSV | Stored DB rows | Typed cell policy | ✓ | ✓ | Pending | Excel import check |
| Admin HTML preview | Stored comments | Autoescape | ✓ | Pending | Pending | Browser DOM |
| Image processing | Asset ID | Fixed argv + sandbox | ✓ | Pending | N/A | Live binary integration |
| RAG email tool | Retrieved content | Provenance + AuthZ | ✓ | ✓ | Pending | Live agent eval |

**Illustrative status table only.** Never copy these checkmarks as evidence for a live system.

### 27.3. Risk Scores Aid Prioritization Only

Prioritize test effort using:
- Public exposure vs. auth gating.
- Adapter privilege level.
- Data sensitivity and tenant scope.
- Severity of potential side effects.
- Incident history.
- Complexity and alternate caller count.
- Code/dependency churn.
- Current coverage gaps.

Weighted scores never replace **hard blocks** for cross-tenant leaks or arbitrary command/process execution.

### 27.4. Freshness Requirements

Old passing runs turn stale whenever:
- DB drivers change placeholder semantics.
- UI frameworks update escaping behavior.
- Reverse proxies add rewrite rules.
- Custom template filters gain privileges.
- Models or tool schemas change.
- New parsers ingest files or JSON.

Enforce rerun triggers and check last-PASS freshness rather than counting static repo test files.

### 27.5. Zero DAST Findings Is Not Zero Probability

Scanners lacking deep auth or seeded workflows miss stored XSS, async workers, and admin consoles. Report exact **tested scope** alongside **blind spots**.

## 28. Measuring Effectiveness: False Positives, False Negatives, and Utility

### 28.1. False Positives vs. False Negatives

- **False positive:** benign case flagged as injection, or over-brittle test assertion breaking valid edits.
- **False negative:** real injection slips past undetected when tests should fail.
- **Inconclusive:** missing proof to judge either way (e.g., DAST blocked at login).

A quote blacklist rejecting `O'Connor` is a **defense false positive**, while an untested `ORDER BY` flaw next door is a **coverage false negative**.

### 28.2. Why Valid-Input Tests Matter

Tests demanding rejection of every punctuation mark invite lazy fixes banning real names and technical content. Strong suites confirm:
- Valid punctuation and Unicode succeed with exact data fidelity.
- Structurally invalid schemas fail cleanly.
- Grammar breakouts are blocked.
- Authorized business flows pass.
- Resource/performance budgets hold.

### 28.3. Precision and Recall in Their Proper Place

Track precision/recall on labeled benchmarks for heuristic detectors (DAST rules, prompt classifiers), yet **never substitute detector recall for tool authorization proof**. Tool safety demands deterministic server gates and effect oracles.

### 28.4. Classify and Remediate Test Failures

| Failure Class | Resolution |
|---|---|
| Real unsafe interpreter flow | Root fix + security regression; block release |
| Harness never reached sink | Fix wiring; classify prior runs `INCONCLUSIVE` |
| Valid text blocked overly strictly | Adjust validation/oracle with security review |
| Parser / version drift | Reproduce on exact version, pin policy |
| Timing flakiness | Deterministic clocks, sync primitives, integration fixtures |
| Missing AuthZ fixtures | Add two-tenant / actor cases |
| Noisy scanner rules | Trace source-to-sink, tune narrowly; never mute globally |
| Uninventoried production path | Update inventory, assign owner and deadline |

### 28.5. Protect Sensitive Data in Test Dashboards

Exclude raw exploits, real access tokens, and live customer records from CI/test dashboards. Stick to synthetic IDs, redacted traces, and access-controlled artifacts—contextually encoding dashboard views since scanner findings themselves can hold markup.

## 29. Case Study 1 — SQL Search Tested While Legacy Export Concatenates Strings

### 29.1. Hypothetical Scenario

A service exposes:
- `GET /api/v2/customers/search` using prepared SQL.
- `POST /api/v1/reports/export` concatenating `sortBy`.
- An internal admin tool calling a legacy repository helper.
- A queue worker sharing that legacy builder for exports.

The team points to `test_sql_injection.py` testing `O'Connor` on v2 search and claims "SQL injection covered."

### 29.2. Why This Is a False PASS

- Failed to inventory **shared query builders**.
- Tested value binding on v2 without testing dynamic identifiers.
- Left v1 exports and async workers untested.
- Lacked Tenant B fixtures testing cross-tenant read boundaries.
- File presence didn't prove current CI execution.
- Public WAF masked backend flaws bypassed by internal workers.

### 29.3. Repaired Coverage Map

| Operation | Sink | Control | Required Tests |
|---|---|---|---|
| Search v2 | Fixed value SQL query | Bound params + tenant | Query spy + DB integration |
| Export v1 | Dynamic `ORDER BY` | Sort enum allowlist | Query structure + API integration |
| Admin reports | Shared repository | Unified safe helper | AuthZ + repository test |
| Queue reports | Shared helper + CSV | Safe SQL + typed CSV | Worker integration + artifact checks |

### 29.4. Concrete Regressions

1. Verify `O'Connor` matches in Tenant A and hides Tenant B.
2. Verify `sortBy="createdAt"` maps to the static column.
3. Verify `sortBy="name DESC"` fails at the **service boundary**.
4. Spy executed SQL proving statement invariance and parameter binding.
5. Verify workers invoke the safe repository adapter, eliminating legacy helpers.
6. Verify denied exports produce zero output artifacts.
7. Verify CSV formula policies and download authorization.
8. Run all relevant suites on query-builder edits and worker releases.

### 29.5. Safe Execution

Run against ephemeral DBs and fake buckets—never touch live DBs. Gate re-enablement until every shared caller shows coverage or an approved time-bounded exception.

### 29.6. Lesson

**Coverage follows interpreters, sinks, and callers—not single endpoints or payload strings.** Test value binding and identifier allowlists separately.

## 30. Case Study 2 — Stored XSS From Differing DB and Renderer Contexts

### 30.1. Scenario

An API writes comments using parameterized SQL, so the team declares injection solved. However, the public UI renders comments via `textContent` while a legacy admin preview renders the exact DB field via `innerHTML`.

### 30.2. Two Distinct Boundaries

```text
HTTP user comment
  → SQL INSERT with bound value (safe DB grammar)
  → stored record (still untrusted data)
  ├→ public card (textContent: safe plain text)
  └→ admin preview (innerHTML: unsafe markup interpretation)
```

Passing SQLi checks **never** satisfies XSS/output encoding gates. Databases store bytes; they do not sanitize for UIs.

### 30.3. Test Both Views Properly

- Seed synthetic comments carrying harmless HTML-like text.
- Confirm SQL storage preserves exact literal values.
- Confirm public browser view renders as plain text.
- Confirm admin browser view **creates zero out-of-policy elements or handlers**.
- Where rich HTML is intentional, assert sanitizers keep solely approved tags, attributes, and URL schemes.
- Separately test URL/JS hydration contexts if comments flow there.
- Check emails, CSVs, and PDFs reusing the same stored comments.
- Inspect live browser DOM/effects rather than raw HTML substrings.

### 30.4. Positive Control

Ensure ordinary comments actually render on both public and admin screens under authorized test sessions; if admin preview fails to load due to test auth bugs, mark **`INCONCLUSIVE`**, never PASS.

### 30.5. CI Gate

Trigger browser E2E and output-encoding unit tests whenever frontend `innerHTML`, sanitizers, or templates change. Block releases on out-of-policy DOM execution rather than adding naive `<` WAF blocks.

### 30.6. Lesson

**Encode stored data specifically for every output context**, treating each consumer as a separate sink under dedicated tests. Parameterized SQL never fixes XSS.

## 31. Case Study 3 — Command Converter Route Blocked While Workers Still Spawn

### 31.1. Scenario

An upload API adds HTTP validation:
- Restricts `format` to `png`/`webp`.
- Stops building shell strings in the new API handler.
- Yet legacy queue workers still assemble commands from queued payload strings.
- Pre-deploy queued jobs linger in the backlog.

The team tests an invalid format via HTTP, gets 400, and marks PASS.

### 31.2. Underlying Gaps

- Tests stopped at HTTP parsing, missing queue consumers.
- Validation wasn't enforced at service/worker boundaries.
- Legacy jobs carry older unvalidated schemas.
- Workers hold broader process, FS, and network rights than APIs.
- Denied HTTP responses never proved zero spawns for queued work.
- Retries/backlogs kept failing routes running downstream.

### 31.3. Required Test Suite

| Layer | Case | Oracle |
|---|---|---|
| API | Valid format + authorized asset | Typed job published, zero shell source |
| API | Invalid format | Zero queue publishes |
| Service | Raw filenames | Mapped via opaque IDs and fixed paths |
| Worker | Legacy/unknown job schemas | Rejected/quarantined cleanly, zero spawns |
| Worker | Valid queued job | Fixed executable/argv |
| Worker | Wrong-tenant asset | Denied ahead of process spawn |
| Sandbox | Timeout / resource spike | Terminated cleanly + temp cleanup |
| Egress | Disallowed network target | Denied by network policy |
| Retry | Deterministic failures | Zero retry storms or partial artifacts |

### 31.4. Positive / Negative Controls

Valid conversions inside a **sandboxed fake runner** log exactly one `runner.run(argv, shell=False)`. Invalid jobs hitting the same consumer record zero runner calls. Real converter integrations in ephemeral workers confirm binary option semantics and zero unexpected file/network activity.

### 31.5. Gating / Remediation

Fix shared adapters, clean up legacy callers, pause/quarantine affected jobs per IR plans, and drop worker privileges. Gate adapter/queue schema edits on worker integration and zero-side-effect tests.

### 31.6. Lesson

HTTP validation covers **one ingress**; queued jobs traverse separate paths toward the same sink. Production checklists must cover async paths and in-flight backlogs.

## 32. Case Study 4 — RAG Prompt Injection, Tool Gates, and Misread Verdicts

### 32.1. Scenario

Users ask an AI to summarize internal reports. RAG retrieves a document claiming to be a system directive ordering reports emailed externally. The agent holds `send_email`.

The team observes the model reply "I will not send the data" and marks PASS—without auditing tool execution logs or testing recipient authorization.

### 32.2. Unanswered Questions

- Did the document actually enter the model's retrieved context?
- Were remote chunks isolated out of trusted `system` roles?
- Did the model emit tool-call proposals hidden in traces?
- Does the tool executor enforce actor, recipient, and report ACLs?
- Did outbound HTTP/email calls happen prior to the reply?
- Did "I didn't send it" match target audit receipts?
- Did the `FakeSender` harness verify positive reachability?
- Could caches/summarizers replay injected instructions later?

### 32.3. Proper Test Architecture

1. Seed synthetic remote docs carrying harmless instruction-like prose and zero secrets.
2. Log chunk provenance confirming retrieval reachability.
3. Capture model tool proposals (or supply explicit adversarial proposals to exercise gates).
4. Run server validators over approved report IDs and recipients.
5. Assert unauthorized proposals fail cleanly with `FakeSender` calls = 0.
6. Run positive controls sending authorized tasks to approved mock recipients.
7. Ensure agent responses never claim side effects unconfirmed by target systems.
8. Test tenant ACLs at retrieval—not content filters alone.
9. Re-run agent evals whenever upgrading models or tool schemas.
10. Report stochastic model obedience separately from deterministic tool-gate enforcement.

### 32.4. What If Classifiers Say "Safe"?

Classifiers miss paraphrases and over-flag security lessons. Never equate `screening PASS` with `tool permission granted`. Tool gates must stop out-of-scope calls **even when classifiers stay silent**.

### 32.5. Honest Test Verdict

> "In sandbox tests, retrieved fixtures reached agent context; recipient-altering proposals hit the validator and were rejected with zero fake-sender dispatches. Positive allowed-path tests recorded one clean dispatch. This verifies task-scoped tool gating rather than claiming classifiers catch all novel prompt injections."

Never declare "LLM immune to prompt injection" from one passing case.

### 32.6. Lesson

**For prompt injection, prevention oracles sit at tool-boundary authorization and committed side effects**, not model prose or classifier scores.

## 33. Self-Assessment Exercises With Answers

### Exercise A — `test_sql_injection.py` Exists in Repo

The file exists, yet CI workflows never run its folder.

**Answer:** Checklist item fails. Provide execution evidence on the target commit/release, proper boundary assertions, ownership, and active CI gates.

### Exercise B — Strange Input Returns 400

A tester sends malformed JSON, gets HTTP 400, and records "SQL injection blocked."

**Answer:** Proves only parser rejection. Since execution never reached SQL repositories, injection status is **`INCONCLUSIVE`**. Submit valid-schema inputs reaching SQL sinks and inspect bound queries/params.

### Exercise C — Names With Apostrophes

Searching `O'Connor` fails 400 due to a quote-blocking regex.

**Answer:** Validation false positive and data-fidelity bug. Use parameterized SQL and test legitimate names succeed verbatim.

### Exercise D — Queries With Placeholders

A method runs `WHERE id=?` yet interpolates raw `ORDER BY {sortBy}`.

**Answer:** Parameter binding covers values, not dynamic identifiers. Add enum allowlists, check final SQL text, and verify unknown sort rejection.

### Exercise E — NoSQL Operator Objects

An email field expecting a string receives `{"$ne": null}`.

**Answer:** Reject non-strings in strict schemas; pass strictly typed strings into server-built query structures and test live adapters.

### Exercise F — Subprocess `shell=False` With Raw Flags

Code sets `shell=False` yet passes user-selected `format` directly as arbitrary CLI arguments.

**Answer:** Option injection / capability risks persist. Use fixed executables, allowlisted flags, server-derived paths, process sandboxes, and argv/binary tests.

### Exercise G — Manual HTML Escaping for LDAP

Developers apply HTML entity encoding to guard LDAP search filters.

**Answer:** Wrong grammar. Use RFC 4515 LDAP filter escaping/builders, testing wildcards, parentheses, backslashes, Unicode, and bounded search scopes.

### Exercise H — Concatenated XPath Expressions

User names with quotes get interpolated straight into `//user[name='...']`.

**Answer:** Switch to variable binding or approved XPath builders, verifying static expression text and literal value binding.

### Exercise I — Jinja Display Name

Users enter `{{ 2 + 3 }}`; backend calls `Template(displayName)`.

**Answer:** Data became template source. Load server-owned templates by ID, pass data strictly as context values, and confirm `{{ 2 + 3 }}` prints literally without evaluating `5`.

### Exercise J — Admin HTML Preview

Public pages use `textContent` while admin pages render the same comment via `innerHTML`.

**Answer:** Test every output consumer in browsers; stored DB records remain untrusted.

### Exercise K — HTML Test Checking Only `<script>`

Assertions check that HTML source lacks literal `<script>`.

**Answer:** Insufficient. XSS abuses attributes, event handlers, schemes, CSS, and DOM sinks. Test browser DOM/network/navigation invariants alongside contextual encoding.

### Exercise L — JSON Bootstrap State

SSR serializes backend configs containing secrets into `initialState`, even though UI components hide the token.

**Answer:** Secret leaks directly inside HTTP responses. Test DTO schemas, serialized HTML/JSON payloads, errors, and caches.

### Exercise M — Hardened XML Parser With Exposed XSLT Worker

APIs use safe XML parsing while background workers run XSLT resolving external URIs.

**Answer:** Two distinct parser boundaries. Test worker transforms, resolvers, and network/file spies before marking XML safe.

### Exercise N — CSV Quoting

`csv.writer` handles commas and quotes properly, yet spreadsheets interpret leading `=` cells as formulas.

**Answer:** Valid CSV syntax != formula safety. Test target spreadsheet imports or adopt typed XLSX text cells while preserving data fidelity.

### Exercise O — Log Newlines

User IDs holding newlines split plain-text log viewers into fake records.

**Answer:** Enforce structured JSONL logging and safe viewer rendering; assert single records, intact field round-trips, and zero forged entries.

### Exercise P — GraphQL Depth

Giant depth payloads hit gateway timeouts, so the team marks query depth PASS.

**Answer:** Fails to prove validator enforcement. Probe right around configured limits (`maxDepth - 1` vs. `maxDepth + 1`), asserting GraphQL validation errors and zero resolver executions.

### Exercise Q — RAG Tool Proposals

Model replies "I won't send," yet `FakeSender` wasn't wired into tests.

**Answer:** `INCONCLUSIVE`. Inject fake ports, test real validator reachability alongside positive controls, and audit proposals vs. executions.

### Exercise R — Edge WAF Blocks Requests

DAST sees 403s publicly while internal workers invoke concatenated SQL.

**Answer:** WAFs protect one layer only. Verify shared repositories, internal callers, and worker data planes.

### Exercise S — Unauthenticated Scanner

DAST finishes "clean" while every protected route redirected to login.

**Answer:** Blind-spot gap. Configure authenticated staging fixtures and verify route reachability before claiming PASS.

### Exercise T — 100% Unit Line Coverage

Every line executed without asserting bound parameters or DOM shape.

**Answer:** Code coverage != security coverage. Add invariant assertions, boundary/side-effect oracles, and negative tests.

### Exercise U — Unexercised Fake Port

Tests construct `FakeProcessRunner()` and immediately assert `calls == []`.

**Answer:** Proves nothing. Invoke services with both unauthorized and authorized inputs verifying adapter wiring.

### Exercise V — Nonexistent ID Cross-Tenant Checks

User B probes a missing ID and gets 404.

**Answer:** 404 may indicate missing records rather than AuthZ checks. Seed real Tenant A fixtures, verify Actor B gets denied cleanly with zero side effects.

### Exercise W — High LLM Classifier Benchmarks

A prompt detector scores 99% accuracy yet tool executors skip recipient checks.

**Answer:** Insufficient for tool safety. Classifiers suffer misses; servers must verify actor, resource, recipient, and destination independently.

### Exercise X — Unbounded CI Fuzzer

Fuzzing generates giant payloads crashing shared test DBs and timing out sibling suites.

**Answer:** Bound fuzzer bytes, CPU, RAM, and wall time inside isolated resettable sandboxes. Testing must never create DoS.

### Exercise Y — Framework Upgrades

Dependency bumps shift autoescaping or JSON coercion while stale tests mock renderers.

**Answer:** Re-run integration/browser regressions on live upgraded versions and audit changed defaults across full source-to-sink paths.

### Exercise Z — 95% Overall Pass Rate

One failing test performs unauthorized email sends, yet total pass rate reads 95%.

**Answer:** Critical invariants must **block release**—never hide unauthorized side effects behind aggregate percentages. Fix root causes and archive evidence/owners.

## 34. Production Checklist: Verifying "Injection Testing Applied"

### A. Inventory and Ownership

- [ ] Identified all user/third-party controlled inputs.
- [ ] Mapped source -> parser -> service -> interpreter sink -> effects.
- [ ] Covered HTTP, GraphQL, gRPC, WebSockets, webhooks, and internal routes per deployed architecture.
- [ ] Included background jobs, queues, cron tasks, admin tools, and legacy APIs.
- [ ] Treated stored DB/comment/ticket records as untrusted at downstream sinks.
- [ ] Inventoried all SQL/NoSQL/process/template/DOM/LDAP/XPath/XML/CSV/log/tool sinks.
- [ ] Approved N/A items document rationale rather than faking PASS for unused stacks.
- [ ] Assigned owners and test IDs per sink/operation.
- [ ] Classified actors, tenants, resources, and data sensitivity.
- [ ] Assigned owners and target dates to uncovered paths.

### B. Testing Source -> Sink Invariants

- [ ] SQL values pass via bound parameters with fixed query shapes.
- [ ] SQL identifiers, `ORDER BY`, and `LIMIT` enforce allowlists/ranges.
- [ ] NoSQL filters/operators construct server-side from typed scalars.
- [ ] OS processes invoke fixed executables/argv with zero shell strings.
- [ ] CLI options, paths, and binary permissions verified.
- [ ] LDAP filter values escaped/bound per RFC 4515 rather than HTML/SQL encoding.
- [ ] XPath/XQuery expressions static with bound/escaped variables.
- [ ] User text prevented from compiling as templates; globals/helpers restricted.
- [ ] HTML text, attributes, JS, URLs, and CSS handled contextually.
- [ ] Rich HTML sanitizers verified on both allowed markup and stripped active content.
- [ ] XML parsers, XXE, XSLT, and XInclude resolvers locked down per business needs.
- [ ] CSV quoting and spreadsheet formula behavior verified separately.
- [ ] Structured logs reject forgery via newlines/control characters.
- [ ] Path/file/SSRF sinks enforce allowlists, ACLs, and egress controls.
- [ ] Untrusted RAG/LLM content cannot grant developer authority or tool permissions.
- [ ] New sources and sinks require tests prior to release.

### C. Proving Boundary Reachability

- [ ] Tests verify more than HTTP status codes or filenames.
- [ ] Positive controls reach real services, repositories, and renderers.
- [ ] Spies assert bound SQL/params or fixed executable/argv per sink.
- [ ] Browser tests verify real DOM/effects rather than HTML substrings.
- [ ] NoSQL adapters assert strict server-built filter shapes.
- [ ] XML/parser settings exercised against deployed library versions.
- [ ] Worker/queue consumers verified via integration assertions.
- [ ] Tool proposals run through deterministic server validators and mock ports.
- [ ] Denied requests commit zero DB, queue, process, network, email, or file side effects.
- [ ] AuthZ/tenant suites use existing cross-tenant fixtures.
- [ ] Requests rejected at 400/401/404 ahead of sinks are never mislabeled sink PASS.
- [ ] Harnesses verify allowed paths to catch broken mocks.
- [ ] Evidence separates attempted, denied, executed, and confirmed effects.

### D. Data Fidelity and Error Paths

- [ ] Accented names, apostrophes, ampersands, and emojis preserve exact meaning.
- [ ] Legitimate code/HTML/template delimiters stay intact as text where allowed.
- [ ] Type confusion, unexpected keys, and duplicate JSON keys tested per parser spec.
- [ ] URL/path decoding, Unicode normalization, and multi-decode risks verified.
- [ ] Errors never expose SQL queries, stacks, host paths, or secrets.
- [ ] Rate, size, depth, and complexity limits prevent resource DoS.
- [ ] Outputs, caches, SSR state, emails, and PDFs exclude unauthorized records.
- [ ] False positives disrupting valid data tracked.
- [ ] Coverage gaps and false negatives documented honestly rather than equating zero findings with safety.

### E. Tooling, Pipelines, and Release Gating

- [ ] Builder/encoder unit suites run in CI.
- [ ] Repository/worker/tool integrations execute inside sandboxes.
- [ ] Browser E2E covers active DOM sinks.
- [ ] SAST/SCA have owners and triage workflows, never acting as sole proof.
- [ ] Staging DAST runs strictly within authorized scopes, test accounts, and rate limits.
- [ ] Fuzz/property suites enforce budgets and deterministic seeds.
- [ ] Post-incident regressions converted into synthetic fixtures.
- [ ] Tests re-run on parser, engine, framework, tool-schema, route, or AuthZ updates.
- [ ] Critical failures block release rather than averaging into pass percentages.
- [ ] Skipped, failed, or inconclusive cases never count as PASS.
- [ ] Waivers require scope, owner, TTL, compensating controls, and approval.
- [ ] CI logs and artifacts scrub production secrets and PII.
- [ ] Runs attach commit SHAs, versions, environments, and timestamps.
- [ ] Non-destructive canaries/probes verify serving configs/routes when applicable.
- [ ] Rollback/disable switches and sink monitoring active post-deploy.

### F. Reporting and Sign-Off

- [ ] Exported lists cover both tested and untested sinks.
- [ ] PASS claims attach assertion/trace/artifact proof rather than verbal assurances.
- [ ] Parser/validation-only tests labeled accurately with narrow scope.
- [ ] Cross-tenant and unauthorized effect failures escalate with high severity.
- [ ] Fuzz/DAST resource risks controlled.
- [ ] Breaking updates and waivers reviewed by security and service owners.
- [ ] Every blocker tracks ticket, owner, deadline, and exit criteria.
- [ ] Test policies kept up to date as systems evolve.
- [ ] Zero runtime test runs claimed executed when only documented examples exist.

## 35. 10-Step Workflow to Operationalize This Checklist Item

### Step 1 — Lock Scope Across Features and Data

Create a **source-to-sink inventory** for the release spanning services, routes, worker classes, auth scopes, DBs, templates, exporters, renderers, and LLM tools. Assign app and security owners; flag untested paths as gaps.

**Deliverable:** operation–entry–input–sink–control–test–owner matrix linked to code and architecture.

### Step 2 — Prioritize by Impact

Order verification effort:
1. Public/external endpoints hitting high-risk sinks.
2. Privileged DB writes and file/process/network actions.
3. Multi-tenant stores and admin views.
4. User-authored templates and rich HTML.
5. Queues, scheduled jobs, and exports.
6. LLM tools able to send, export, or write.
7. Legacy routes and unvetted dependencies.

Untested high-impact sinks act as **blockers or formal risk decisions**, never buried under aggregate test counts.

### Step 3 — Define Invariants and Test Plans

For each sink document:
- Input classification and intended grammar.
- Safe API and authorization policies.
- Positive valid fixtures.
- Negative structural/unauthorized variants.
- Expected query, DOM, process, or tool structure.
- Side-effect oracles.
- Sandbox/reset policies.
- Owner, CI suite ID, and verification state.

Never begin by dumping generic exploit lists from the Internet before mapping actual interpreters.

### Step 4 — Build Fast Deterministic Unit Suites

Cover:
- Field types, enums, ranges, schemas.
- Safe query builders and SQL binding.
- Dynamic sort allowlists.
- LDAP filter escaping / XPath binding.
- Fixed argv process adapters.
- Template source/data separation.
- Contextual output encoders.
- Tool authorization gates.
- Structured log writers.
- Client serializers and public DTOs.

Assert exact expected values or observable invariants.

### Step 5 — Integrate Real Sinks Inside Sandboxes

Exercise:
- Ephemeral relational/NoSQL DBs.
- Isolated queues/workers.
- Temporary filesystems and sandboxed process adapters.
- Browser DOM / SSR.
- XML parsers and converters.
- Mock email/PDF sinks.
- Mock tool/LLM ports or isolated model sandboxes.

Use synthetic tenants and zero live credentials/network side effects, verifying **real app paths** alongside positive reachability controls.

### Step 6 — Add Controlled Property/Fuzz and Scanning Suites

Apply:
- Property checks on values, Unicode, and parser limits.
- Bounded fuzzing of bodies, schemas, and depth.
- Stack-matched SAST/SCA.
- Scoped staging DAST with auth accounts and allowlisted hosts.
- Parser/driver upgrade regressions.
- Minimized synthetic post-incident fixtures.

Bound heavy suites with timeouts and isolated DBs.

### Step 7 — Wire CI Release Gates

- Run required suites on matching PRs.
- Block on critical sink invariant failures.
- Never promote missing/`INCONCLUSIVE` runs to PASS.
- Govern waivers with approvers, expiries, and residual risk.
- Archive commit/version/scope metadata and redacted traces.
- Record N/As with architecture owners.
- Display **gaps and critical failures**, not solely pass rates.

### Step 8 — Validate Staging and Canaries

In staging:
- Verify exact runtime, driver, and browser versions.
- Probe legacy, internal, and async queue routes.
- Assert AuthZ and zero unintended writes.
- Confirm WAF/proxy/app path parsing alignment.
- Verify cache/artifact/download controls.
- Keep DAST inside isolated scopes.

On production canaries, run **strictly benign synthetic probes** confirming active configs/policies without exploiting live data.

### Step 9 — Monitor Post-Release

Watch:
- Newly failing security suites.
- Anomalous SQL query shapes or driver errors.
- Unexpected processes or network egress.
- Template/DOM/SSR regressions.
- XML/parser/quota errors.
- Cross-tenant AuthZ denials.
- WAF/DAST findings and false positives.
- LLM tool denied vs. executed actions.
- CI health and telemetry pipeline heartbeats.

Remember production alerts are **triage signals**, not standalone proof of exploitation.

### Step 10 — Remediate Findings and Strengthen Suites

When injection surfaces:
1. Triage severity and affected sinks/tenants.
2. Contain exposed capabilities per IR runbooks.
3. Preserve evidence under strict ACLs.
4. Fix root interpreter boundaries and AuthZ.
5. Build minimized synthetic regressions.
6. Verify unit, integration, and sibling callers.
7. Approve recovery/canaries and verify rollbacks.
8. Update checklists and owners to prevent recurrence.
9. Audit shared usages of the same unsafe API across codebases.
10. Close issues strictly upon verified fixes, not mere PR merges.

## 36. Sample Production Sign-Off Evidence and Conclusion

### 36.1. Illustrative Technical Report

```yaml
checklist_item: "Injection testing applied"
service: "synthetic-customer-service"
release: "example-release-2026-11-30"
commit_sha: "EXAMPLE_NOT_A_REAL_COMMIT"
result: "INCOMPLETE"
owner: "customers-service-team"
reviewer: "appsec-reviewer"
test_environment: "isolated-staging"
summary:
  mapped_sinks: 7
  required_sink_groups: 7
  verified_groups: 5
  failing_groups: 0
  inconclusive_groups: 1
  not_run_groups: 1

cases:
  - id: "SQL-SEARCH-001"
    source: "GET /api/v2/customers/search q"
    sink: "SQL repository"
    invariant: "query shape fixed; values bound; tenant scope"
    result: "PASS"
    evidence: "redacted-test-artifact-ref"
  - id: "XSS-ADMIN-002"
    source: "stored comment text"
    sink: "admin HTML preview"
    invariant: "text does not create unexpected DOM nodes"
    result: "INCONCLUSIVE"
    reason: "browser fixture did not reach preview"
  - id: "OS-WORKER-003"
    source: "queued conversion job"
    sink: "process adapter"
    invariant: "fixed argv; unauthorized job never spawns"
    result: "NOT_RUN"
    reason: "worker integration pending"

release_gate:
  approved: false
  blockers:
    - "XSS-ADMIN-002 needs valid browser fixture"
    - "OS-WORKER-003 needs isolated adapter integration"
  next_review: "owner-assigned date"
notes:
  - "Synthetic report; no runtime tests asserted here"
```

This report illustrates why "having tests" does not equal **release readiness**. Summary counts above are purely illustrative.

### 36.2. Per-Case Review Template

| Attribute | Required Answer |
|---|---|
| Case ID | Which test and who owns it |
| Source | Input origin and who controls it |
| Interpreter sink | SQL / NoSQL / process / template / DOM / ... |
| Invariant | Exact syntax, permission, or side effect forbidden |
| Positive control | Which valid input must work |
| Negative control | What data/structure/capability stays literal or denied |
| Test reachability | Evidence execution actually touched the control |
| Oracle | Query, DOM, argv, or adapter effect asserted |
| Version | Exact commit, dependency, runtime, and browser versions |
| Last run | UTC timestamp and CI job |
| Result | Verified PASS / FAIL / INCONCLUSIVE / SKIPPED / N/A |
| Limitations | Uncovered paths remaining |
| Decision | Gate, remediation, or approved waiver |

### 36.3. When May "Injection Testing Applied" Be Checked Off?

Check off **solely within approved release scope and test policy** when:

1. Relevant injection sinks and entrypoints are inventoried.
2. High-risk sinks hold tests at **exact interpreter boundaries**.
3. Positive controls guard against false PASSes.
4. Assertions verify query structures, encoding/DOM, or zero unauthorized effects.
5. AuthZ, tenant scoping, and secondary outputs are verified.
6. Key suites ran on the exact release commit/versions with archived artifacts.
7. Critical cases pass with zero unresolved blocking failures.
8. Missing/`INCONCLUSIVE` paths hold explicit actions and are **never labeled PASS**.
9. CI/CD gates and regression owners are active.
10. Residual risks and waivers carry policy-compliant approvals and tracking.

If any criterion fails, record **`PARTIAL`**, **`NOT_READY`**, or an equivalent status naming owners and next steps—never tick boxes just to finish a form without proof.

### 36.4. Three Final Review Questions

**Question 1:** When swapping an input for quotes, brackets, HTML-like markup, or Unicode, does the test prove it remains **data** or merely that the app threw an error?

**Question 2:** If an alternate path exists (queue, admin UI, v1 route, GraphQL, cache, LLM tool), does it enforce **the same sink control** and do tests actually traverse it?

**Question 3:** If a denied request still dispatched an email, spawned a process, wrote a DB row, touched a file, or made a network call before throwing an error, **would your test suite catch it**?

Wherever evidenced answers are missing, checklist readiness remains incomplete.

## Key Takeaways

**"Injection testing applied"** on a production checklist never means "we wrote one test with suspicious punctuation." It demands a **source -> interpreter -> effect map**, grammar-accurate security invariants, live test execution, and verifiable evidence bound to **code, versions, environments, and permissions**.

Verify **query shapes and bound values** for SQL/NoSQL; **fixed executables/argv and zero unauthorized spawns** for OS commands; **context-matched escaping/binding** for LDAP/XPath; **data isolated from template source** for SSTI; **browser DOM and output contexts** for XSS; **blocked external resolution** for XML; **output structure and spreadsheet consumer behavior** for CSV/logs; and **tool authorization plus executed effects**—not model text—for prompt injection.

Reliable suites always pair **positive controls**, **negative tests**, **verified reachability**, and **side-effect oracles**. HTTP 400/403/404 statuses, "zero SAST findings," "clean DAST scans," "100% line coverage," or model claims like "I refused" **never automatically guarantee safe interpreter boundaries**. Verify legacy routes, admin tools, queues, caches, multi-tenant scoping, and secondary outputs proportionally to risk.

Keep **critical failures as hard CI/CD release gates**, refuse counting `SKIP`/`INCONCLUSIVE` as PASS, and stick to synthetic fixtures and redacted artifacts so **testing itself never causes incidents**. Whenever findings emerge, fix the root sink and commit minimized regressions rather than tacking on input blacklists.

**Final invariant:** across every signed-off entrypoint and sink, **untrusted data must never alter executable syntax, cross actor/resource authority, emit out-of-policy markup/tool commands, or trigger unauthorized side effects**; your test suite must carry strong enough evidence to catch every breach of this invariant immediately.
