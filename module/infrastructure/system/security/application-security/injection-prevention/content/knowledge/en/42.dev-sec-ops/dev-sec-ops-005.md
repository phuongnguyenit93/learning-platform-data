# Security lint: detecting and preventing injection recurrence in DevSecOps

## 1. What is security lint and what problem does it solve?

**Security lint** is the practice of applying rules that analyze code, configuration, and API usage to catch **security-risky coding patterns** early in the editor, pre-commit, pull request (PR), and CI/CD pipeline. It extends traditional linting—which typically checks style, syntax errors, and bug-prone patterns—toward **trust-boundary risks, dangerous sinks, and missing defensive controls**.

For example, a lint suite can warn when a developer writes:

~~~python
# Unsafe: input is concatenated into query syntax.
sql = "SELECT id FROM invoices WHERE owner = '" + request.args["owner"] + "'"
cursor.execute(sql)
~~~

Or when building a shell command from input:

~~~javascript
// Unsafe: value can become part of shell syntax.
exec("report-tool --format " + req.body.format);
~~~

In both cases, the problem to fix is not whitespace or variable naming conventions. The problem is that **untrusted data enters syntax that the SQL engine or shell will interpret**.

Good security lint helps teams catch such patterns **before merge**, explains why they are concerning, suggests safe APIs, and lets reviewers inspect context while avoiding dumping hundreds of unhelpful alerts onto developers.

The lesson **"Security lint"** belongs to the **"DevSecOps"** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module scope focuses on injection when untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defense. In this lesson, the focus is **turning anti-injection knowledge into repeatable checks across the software development lifecycle**.

### Learning Objectives

After studying this lesson, you can:

1. Explain similarities and differences among security lint, SAST, taint analysis, dependency scans, secret scans, DAST, and runtime testing.
2. Select high-signal rules for SQL/NoSQL, shell, template, XSS, path, header, and dynamic code execution.
3. Understand **source → transform → sink**, including cases where input is stored in a database/queue before later interpretation.
4. Author an application or configuration check rule in a suitable tool.
5. Design rule test cases: positive, negative, tainted, sanitized, safe-by-construction, and false positive.
6. Integrate security lint with pull requests, code reviews, CI/CD, and rule/tool upgrade cadences.
7. Triage alerts by reachability, attacker control, sink capability, and runtime privilege rather than API names alone.
8. Manage baselines, suppressions, waivers, exception expirations, and ownership.
9. Understand static scanning limits when encountering reflection, wrappers, stored data, dynamic framework behavior, or LLM tool execution.
10. Lay out a practical rollout plan, measure effectiveness, and build an acceptance checklist.

### A key principle

> **Security lint is a detection and regression-prevention layer, not a certification that the application is immune to injection.** A rule must pinpoint the data/code boundary accurately; final conclusions still depend on controls, runtime, and evidence.

## 2. Placing security lint in the DevSecOps chain

A development workflow has multiple points where checks can run:

~~~mermaid
flowchart LR
    A["Developer/editor"] --> B["Local lint"]
    B --> C["Commit / PR"]
    C --> D["Security lint + SAST"]
    D --> E["Review / triage"]
    E --> F["Build + tests"]
    F --> G["Staging security checks"]
    G --> H["Release"]
    H --> I["Runtime monitoring"]
    I -. "Rules + regressions" .-> B
~~~

Security lint is valuable when it is **cheap, fast, and fixable right inside the PR**. However, issues requiring real HTTP parsers/proxies, live browsers, DB privileges, or multi-service coordination require testing at other layers.

### 2.1. Shift left does not mean dropping downstream security testing

Early detection lowers remediation cost. Yet static lint cannot directly prove:

- The query driver actually binds parameters properly.
- The shell does not interpret arguments as dangerous flags.
- The browser/renderer has appropriate output encoding and CSP configured.
- The reverse proxy and backend agree on HTTP framing.
- Authorization prevents cross-tenant access.
- An LLM tool executor does not run an unauthorized action.
- Deployment uses the right configs, credentials, and library versions.

These require **unit/integration/security tests and runtime policies**.

### 2.2. Lint should give helpful feedback right where developers fix code

A good alert includes:

- File/function location and the risky code snippet.
- Short name of the security rule.
- Description of **which input enters which sink**.
- How to fix using safe APIs or grammar constraints.
- Link to internal docs/triage guidance.
- Confidence level (confirmed path/candidate) and appropriate severity.

A "Security violation" message without explanation is likely to be disabled or ignored.

## 3. Distinguishing security lint from other techniques

| Technique | What does it check? | Strengths | Limitations |
| --- | --- | --- | --- |
| Traditional lint | Style, common bug-prone patterns | Fast, runs in editor | Not specialized in trust boundaries |
| Security lint | Risky anti-patterns/APIs/configs | Early PR feedback | Can lack full context |
| SAST | Static code security analysis | Broader AST/call graph/taint | False positives/negatives, modeling |
| Taint analysis | Data flow from source to sink | Context-aware injection detection | Hard for dynamic/stored flows |
| Secret scanning | Committed secrets/tokens | Prevents credential leaks | Does not find SQLi/XSS directly |
| SCA/dependency scan | Dependency vulnerabilities and licenses | Helps manage versions/supply-chain risk | Does not check app API misuse |
| IaC/config scan | Cloud/container/infra configs | Catches risky privileges/configs | Does not prove app dataflow |
| DAST | Behavior of running application | Sees bugs on exposed endpoints | Limited coverage, env effects |
| Fuzzing | Unusual input variants/cases | Catches parser/runtime bugs | Cost, hard oracles, needs sandbox |
| Code review | Intent, business policy, context | Evaluates workflows and trust | Does not scale infinitely |
| Runtime monitoring | Exploit attempts/effects | Detects in real deployments | Can be too late after impact |

Security lint is usually **a set of rules running over a static representation**. Some lint tools support AST/taint; some SAST tools can also run lightweight like lint. **Labels do not create rigid boundaries**: examine the actual analysis depth, evidence type, and scope of the tool.

### 3.1. Avoid phrasing like "the linter proves exploitability"

A lexical pattern matching `eval` is only a **candidate**. Concluding exploitability requires assessing user control, reachability, guardrails, and interpreter privileges.

### 3.2. Linters can prove very narrow invariants

For instance, an AST or type-aware rule can prove **within the analyzed files** there are no direct `eval` calls. That does not prove there is no dynamic code execution via aliases, plugins, or external libraries.

### 3.3. Detection layers and protection layers are separate

A "ban SQL concat" rule prevents new bugs; **actual prepared statements** provide runtime protection. A "ban `child_process.exec` on request fields" rule aids detection; **fixed executable + argv** prevents the shell from interpreting data as commands.

## 4. Sources, transformations, sinks, and sanitizers

Security lint needs a minimal data model:

~~~mermaid
flowchart TD
    A["Untrusted source"] --> B["Assignment / transform"]
    B --> C{"Guard or safe construction?"}
    C -->|No| D["Execution / query / render sink"]
    C -->|Yes| E["Typed data + constrained API"]
    D --> F["Potential injection impact"]
    E --> G["Behavior constrained by grammar"]
    H["Security lint"] -. "Model source" .-> A
    H -. "Trace transformations" .-> B
    H -. "Recognize sink" .-> D
    H -. "Validate safety assumptions" .-> C
~~~

- **Source:** HTTP body/query/header, webhook, file upload, user-controlled database record, queued event, third-party API, search content, or model output.
- **Transform:** decode, concat, interpolation, cast, JSON parse, mapping, storage, sanitize, replace, or render.
- **Sink:** function interpreting input as SQL/command/template/HTML/JS/LDAP/XPath/regex or privileged actions.
- **Guard/control:** strict schema, bound parameters, allowlist, safe API, context-appropriate output encoding, actor authorization, isolation.

### 4.1. Transformations do not necessarily lower untrustedness

Example:

~~~javascript
const raw = req.query.username;
const normalized = raw.trim().toLowerCase();
const sql = "SELECT * FROM users WHERE name='" + normalized + "'";
~~~

`trim` and `toLowerCase` **do not separate** data from SQL grammar. A good taint analyzer continues treating `normalized` as tainted for SQL targets.

### 4.2. A sanitizer is only safe for the sink it was designed for

HTML encoding is wrong for SQL parameterization. SQL escaping is wrong for shells. Regex escaping does not fix users choosing arbitrary file paths. Linters need context-aware modeling or should prioritize recognizing **safe APIs with clear semantics**.

### 4.3. Stored/second-order taint

An input can be stored as a string in DB today and passed to a template compiler or query builder tomorrow. Single-function rules may miss flows crossing transactions/services. For these paths, add integration tests and review entrypoints/consumers.

### 4.4. Distinguish "parsed as data" from "executed"

`JSON.parse` normally only parses data without running JS. However, if that object is passed directly into a NoSQL filter or dynamic dispatcher, the risk lies **at the sink after parsing**.

## 5. Choosing rule scope by injection risk

Do not start with an overly broad "ban everything dangerous" rule. Start from sinks with clear impact and direct remediation paths.

| Family | Signals worth finding | Remediation direction |
| --- | --- | --- |
| SQL/ORM raw | SQL string concat/template literal containing input | Placeholder binding/typed query builder |
| Dynamic SQL structure | User picks raw `ORDER BY`/table/column | Allowlist map for identifier/direction |
| NoSQL | Request object as query/operator/filter | Strict schema + code-owned query |
| OS command | Shell string or `shell=True` | Fixed binary + argv |
| Argument injection | User-controlled argv starting with `-` | Enum flags, option terminator if supported |
| Template/SSTI | User text becomes template source | Trusted template + data bindings |
| XSS/DOM | `innerHTML`/raw HTML from input | `textContent`, contextual encoding |
| Header/CRLF | Raw value into header text | Response APIs + field-specific policy |
| Path/file | User path into open/read/write | Resource ID + trusted root/handle |
| Regex/ReDoS | Arbitrary user regex | Literal search or bounded engine |
| Eval/dynamic code | `eval`/`exec`/`Function`/VM | Remove eval, typed DSL |
| LDAP/XPath | User fragment into filter/query syntax | Binding/context escaping |
| Unsafe deserialization | Untrusted object stream/unsafe loader | Data-only format + type allowlist |
| Prompt/tool injection | LLM text becomes tool name/command | Fixed registry + auth/approval |

### 5.1. Prioritize by product

A public API accepting user filters may need SQL/NoSQL rules first; a notification system with templates needs SSTI/XSS; an automation platform needs command/dynamic tool/LLM rules. **Prioritize paths that actually exist** rather than scanning every language regardless of the codebase.

### 5.2. Rules with clear fixes beat vague rules

For example, an alert saying "Do not concatenate data into SQL, use binding" is easier to act on than "Possible injection somewhere near execute()" without dataflow.

### 5.3. Do not match every occurrence solely by function name

A function named `execute` might be a fixed SQL prepared statement, while `processRule` might call `eval` internally. Model symbols, implementations, and call sites rather than relying purely on names.

## 6. Three rule levels and trade-offs

### 6.1. Level A — Lexical rules

Searching text with regexes or keywords.

~~~bash
# Only read code in authorized repositories.
rg -n --hidden -g '!node_modules' -g '!dist' \
  '\beval\s*\(|\bshell\s*=\s*True|new\s+Function\s*\(' .
~~~

**Pros:** fast, easy to write. **Cons:** comments, strings, multiline code, aliases, shadowing, and call semantics can cause false positives/negatives.

### 6.2. Level B — AST/symbol rules

Analyzing syntactic structure, distinguishing `CallExpression`, `MemberExpression`, function calls, imports, arguments. Can recognize `child_process.exec` differs from helper `db.exec`.

**Pros:** better precision than lexical. **Cons:** AST alone still cannot track untrusted flow across modules or DBs.

### 6.3. Level C — Dataflow/taint rules

Defining sources, sinks, propagation, and sanitizers. Tries to trace `req.body.x → helper → template string → sql.execute`.

**Pros:** close to injection root causes. **Cons:** requires modeling frameworks, wrappers, dynamic behavior, sanitizers accurately, and usually costs more.

### 6.4. Combine levels deliberately

A linter rule for **direct `eval`** works well as a fast warning; taint analysis raises confidence for raw user input; unit/integration security tests confirm behavior. Do not substitute one level for another when coverage requires both.

## 7. Rule design: contract before writing patterns

Before writing a rule, define:

~~~text
Rule ID       : INJ-JS-DYNAMIC-EVAL-001
Goal          : Detect dynamically executed JS source
Languages     : JavaScript, TypeScript
Source class  : Request, stored user rules, tool output
Sink class    : eval / Function constructor / VM
Trigger       : Direct sink candidate or tainted source-to-sink
Safe example  : Typed operation registry
Action        : Review/replace code execution
Severity      : Context-dependent
Owner         : Application security + affected team
Tests         : Positive, negative, aliases, wrapper, role cases
Exception     : Documented with owner/expiry
~~~

### 7.1. Trigger and finding are two different things

An AST match detecting `new Function(source)` can open a mandatory review. Yet the report should not claim "attacker has RCE" before verifying source and runtime privileges.

### 7.2. Define clear scope

A rule running only on `src/**/*.ts` misses code in jobs/workers/scripts. It also does not cover native libraries or generated production bundles. Lint scope must be recorded in policy.

### 7.3. Safe-by-construction cases must be in the test suite

If a rule flags every `cursor.execute`, it will falsely warn on prepared statements. Include safe examples:

~~~python
cursor.execute(
    "SELECT id FROM invoices WHERE owner_id = %s",
    (owner_id,),
)
~~~

Each rule improvement must verify it **does not create excessive noise** on safe patterns the team uses.

## 8. Severity, confidence, and remediation priority

An alert should carry at least three independent axes:

1. **Severity/impact:** if the flow is exploited, what is the consequence?
2. **Confidence:** does the tool have enough evidence that this flow is dangerous or is it only a candidate?
3. **Priority:** how urgently should it be fixed based on reachability, exposure, business risk, and policy?

| Example | Evidence | How to triage |
| --- | --- | --- |
| Public request → raw SQL concat | Strong source-to-sink | High priority |
| `new Function` with internal expression literal | Sink candidate | Review; do not auto-label exploitable |
| `innerHTML` with hardcoded markup | Sink candidate, context | Check fixed/trusted source and browser |
| Shell command from normalized file path | Incomplete safety | Check flags, executable, actor |
| Very long user-provided regex | Potential ReDoS | Check engine, input size, and timeouts |
| `yaml.safe_load` with strict schema | Safe pattern candidate | Do not treat as unsafe loader |
| LLM tool name → fixed registry | Constrained dispatch | Check authorization after lookup |

### 8.1. Do not equate every injection with RCE

SQLi can read/modify data, XSS affects browser context, ReDoS overloads CPU, prompt injection can cause wrong actions if executors do not block them. Impact **depends on privileges and the sink**, not automatically identical.

### 8.2. Confidence must be defined

For example, `HIGH_CONFIDENCE` if the analyzer traces `req.query.x` to `db.execute("..." + x)` with no binding. `LOW_CONFIDENCE` if it only sees `execute(variable)` with unknown origin/driver.

### 8.3. Do not substitute a mechanical score for a threat model

An internal-only admin flow can still be risky if the admin user belongs only to tenant A in a shared service. A public feature holding no secrets/side effects has different impact. Review with grounded knowledge of actors/permissions.

## 9. Distinguishing application security lint from configuration lint

Security lint can check both **application code** and **configuration**:

- Rules for SQL, shell, template, DOM, and dynamic code sinks.
- Rules for web framework middleware: missing security headers, raw CORS reflection, `trust proxy` missing boundaries.
- IaC for container privileges/network ingress/egress.
- CI YAML: pull-request workflows exposing secrets or unchecked commands.
- LLM tool registries/configs: arbitrary executors exposed, unknown permission policies.
- Dependency configurations: unsafe parser settings, disabled security checks.

### 9.1. Configuration flaws can worsen injection severity

A command injection in a low-privilege process without network differs from a privileged container with mounted secrets. IaC/config lint can detect conditions that expand blast radius.

### 9.2. Avoid over-relying on "config linters"

An IaC rule detecting `privileged: true` does not mean the app has injection; conversely, security lint finding no privileged workloads does not prove runtime safety.

### 9.3. DevSecOps links both review streams

When detecting unsafe eval/shell, inspect both the **code path** and **runtime privileges**. Fixes typically combine switching to safe APIs with least privilege/quotas—not just silencing the alert.

## 10. Developer experience: early feedback and clear fixes

A lint suite cannot be maintained if every PR emits thousands of untriaged warnings. Optimize signal quality and how developers receive feedback.

### 10.1. In IDE/pre-commit

Run fast, high-signal rules such as direct `eval`, unsafe deserialization, obvious SQL concatenation, or shell commands from raw strings. Never force developers to wait for whole-repository interprocedural analysis on every save.

### 10.2. In PRs

Run rules over changed files/paths plus an affordable full scan. Highlight **new findings** against the baseline and provide remediation hints.

### 10.3. In scheduled scans

Periodic full-repository scans catch issues missed due to change-based scope, rule updates, dependency behavior shifts, or stale waivers.

### 10.4. Rule quality indicators

- How many findings are confirmed by reviewers?
- How many findings are fixed rather than suppressed?
- Does the rule miss known unsafe fixtures?
- Do reviewers spend excessive time analyzing false positives?
- Do regression issues with the same pattern keep recurring?
- Is the rule applied across intended teams/services or skipped?

A small set of trustworthy rules with owners, tests, and clear remediation guidance usually outperforms a broad rule set nobody reads.


## 11. Semgrep: directly detecting eval APIs

Semgrep is an example tool that defines syntax-based and, in some cases, taint-flow rules. The rule below illustrates finding **candidates** for JavaScript/TypeScript:

~~~yaml
rules:
  - id: injection-review-dynamic-js
    languages: [javascript, typescript]
    severity: WARNING
    message: "Review dynamic JavaScript execution; prefer typed operations."
    pattern-either:
      - pattern: eval(...)
      - pattern: new Function(...)
      - pattern: Function(...)
~~~

The goal here is prompting reviewers to check where **source text may be executed**. This is not yet proof that an attacker controls the source.

### 11.1. Input example the rule should flag

~~~javascript
// Clear candidate: source is compiled at runtime.
const compute = new Function("x", rawExpression);
const result = compute(3);
~~~

### 11.2. Example that may be flagged yet is insufficient to conclude

~~~javascript
const internal = eval("2 + 2");
~~~

From a code quality view, it can be replaced with a normal expression. Yet for security triage, `internal` is a literal and does not demonstrate a client-controlled input path.

### 11.3. Example easily missed

~~~javascript
const evaluator = Function;
const fn = evaluator(untrustedBody);
~~~

A rule matching `new Function(...)` may fail to track aliases. Increasing coverage requires symbol/call-graph analysis, wrapper rules, and reviewing dynamic code.

### 11.4. Do not treat illustrative rules as verified production configs

Rule syntax, alias resolution, and engine capabilities can vary across Semgrep versions; pin tool versions, test with real fixtures, and add framework-specific sources/sinks. **Never claim "RCE is prevented" based on this rule alone.**

## 12. Semgrep: taint rule for Express → eval

Taint mode can model a request field as source and a code-execution API as sink.

~~~yaml
rules:
  - id: injection-express-input-to-eval
    languages: [javascript]
    severity: ERROR
    message: "Untrusted Express input may reach a JavaScript evaluator."
    mode: taint
    pattern-sources:
      - pattern: req.body.$FIELD
      - pattern: req.query.$FIELD
    pattern-sinks:
      - pattern: eval(...)
      - pattern: new Function(...)
~~~

### 12.1. Flow that must be detected

~~~javascript
app.post("/rules/preview", (req, res) => {
  const expression = req.body.expression;
  const result = eval(expression);
  res.json({ result });
});
~~~

Input `req.body.expression` passes into `eval`; this is a clear high-risk source-to-sink path. Even with an added length limit, arbitrary JavaScript source execution remains.

### 12.2. Better handling

If business logic only allows add/subtract/multiply, the API should accept an enum and typed arguments. If complex expressions are required, use a parser/AST evaluator permitting only a defined grammar, bounding depth, operations, and resource budgets. Never ban a few words with regex and still call `eval`.

### 12.3. Why might this rule miss flows?

It does not yet know about:

- Express request aliases/destructuring.
- Input paths on `req.body` beyond a direct field.
- Raw queries in custom middleware.
- Stored expressions from a database.
- Queue consumers or webhook payloads.
- Calls through wrappers or dynamic properties.
- Which context sanitizers/validators the application actually implements.

Every taint rule is **a model**; continually validate it against fixtures and system incident patterns.

### 12.4. Do not merely declare a function a "sanitizer"

A function named `sanitizeExpression` might only do `replace(";", "")`, insufficient to protect a general-purpose interpreter. Before modeling a function as a taint sanitizer, prove **its output cannot express dangerous syntax for the exact sink**.

## 13. ESLint: banning eval-like APIs in JavaScript

ESLint has built-in rules to ban direct code-evaluation patterns. Example **flat config for JavaScript files**:

~~~javascript
// eslint.config.mjs
export default [
  {
    files: ["**/*.js", "**/*.mjs", "**/*.cjs"],
    rules: {
      "no-eval": "error",
      "no-implied-eval": "error",
      "no-new-func": "error",
      "no-script-url": "error",
    },
  },
];
~~~

### 13.1. Target of each rule

| Rule | Issue class to catch |
| --- | --- |
| `no-eval` | Direct eval calls |
| `no-implied-eval` | APIs receiving source strings leading to eval-like behavior |
| `no-new-func` | Function constructors from source strings |
| `no-script-url` | Certain JavaScript URL strings |

These rules **shrink attack surface** but do not replace taint analysis. They do not prove the absence of shell/SQL/template injection, dynamic loaders, or unsafe DOM usage.

### 13.2. TypeScript requires matching parser config

The example's `files` only match JavaScript. Checking TypeScript requires the stack's parser/config; do not just add `*.ts` and assume ESLint parses all syntax. Type-aware rules also require project-specific setup per tool version.

### 13.3. When a codebase has a trusted eval use case

Build tooling or specialized rule engines may intentionally use eval. Exceptions must be scoped to the exact function/file with owner, rationale, threat model, and tests; avoid disabling the rule project-wide.

### 13.4. Do not "fix the linter" by renaming the API

Swapping `eval(...)` for `Function(...)`, dynamic imports, or shell commands to bypass lint **does not fix the root cause**. If the product does not need code execution, remove the ability for users to supply arbitrary source.

## 14. Python Bandit and valuable signals

Bandit is an example tool checking security anti-patterns in Python code. Useful check groups when auditing injection:

- `eval` and certain dynamic execution patterns.
- `subprocess` with shell involvement.
- `os.system` and process invocation.
- Unsafe deserialization or YAML loader configurations.
- Building SQL queries via string interpolation.
- Certain uses of assert/hardcoded credentials, relating to other risks.

Specific rule IDs and semantics can vary across versions; **verify the output of the version in use** rather than treating this list as a rule contract.

### 14.1. Example catching an anti-pattern

~~~python
import subprocess

def render_report(raw_format: str):
    # ANTI-PATTERN:
    return subprocess.run(
        "report-cli --format " + raw_format,
        shell=True,
        check=True,
    )
~~~

### 14.2. Replacing with argv and fixed mapping

~~~python
import subprocess

FORMATS = {
    "pdf": "--format=pdf",
    "csv": "--format=csv",
}

def render_report(fmt: str, trusted_asset_path: str):
    if type(fmt) is not str or fmt not in FORMATS:
        raise ValueError("INVALID_FORMAT")

    return subprocess.run(
        [
            "/usr/local/bin/report-cli",
            FORMATS[fmt],
            "--",
            trusted_asset_path,
        ],
        shell=False,
        check=True,
        timeout=30,
    )
~~~

The example assumes the executable supports `--` and the fixed flags above. Reviewers must verify the **semantics of the real command-line tool**, and the path must resolve from an authorized server-owned resource rather than a raw user string.

### 14.3. Bandit is a finding source, not a security proof

It can catch `shell=True` yet cannot understand business authorization of `trusted_asset_path`. Unit tests and process adapter tests are needed to check executable, argv, timeout, file scope, and no-side-effects on invalid input.

## 15. SQL injection rules: prioritize structure over keyword search

A naive rule might search for string concatenation near `execute`. Yet a scanner relying solely on method names can falsely flag safe prepared statements and miss queries built inside helpers.

### 15.1. Python SQL anti-pattern

~~~python
def find_orders(conn, raw_owner):
    query = (
        "SELECT id, total FROM orders "
        "WHERE owner_id = '" + raw_owner + "'"
    )
    return conn.execute(query)
~~~

### 15.2. True parameterization

~~~python
def find_orders(cursor, owner_id, tenant_id):
    cursor.execute(
        """
        SELECT id, total
        FROM orders
        WHERE owner_id = %s AND tenant_id = %s
        """,
        (owner_id, tenant_id),
    )
    return cursor.fetchall()
~~~

The `%s` placeholder is an example for some Python DB-API drivers; syntax varies by driver. What matters is **keeping query syntax and passed values separate all the way to the driver**, never concatenating beforehand.

### 15.3. Rules must separate value and structure

Parts such as `ORDER BY` field/direction, table name, and column name typically **cannot use value placeholders**. When an API lets users choose sorting, map an enum to code-owned trusted identifiers/syntax, or use a properly handling query builder.

### 15.4. ORMs are not automatically immune

An ORM can bind scalar values safely, yet raw SQL helpers, HQL/JPQL string construction, raw fragments, or unsafe query APIs remain sinks. Write rules for **the APIs actually present in the stack**, without assuming all ORM calls are safe or unsafe.

### 15.5. SQL lint tests must also verify safe cases

A good rule should not flag the prepared statement example just for calling `cursor.execute`. Use negative fixtures for bindings, query builders, enum-to-column mappings, and cases where user input stays in values.

## 16. NoSQL: from object input to query operators

With document databases, injection can occur when an API accepts an object instead of a scalar and passes that object into a query.

~~~javascript
// Do not pass a raw request field into a query when the contract expects a username string.
const user = await collection.findOne({
  username: req.body.username,
});
~~~

If `username` is not validated as a **string**, an attacker can send an object structure with different semantics. Security lint can flag raw request objects flowing straight into database filters.

### 16.1. Replace with strict schema

~~~javascript
const username = UsernameSchema.parse(req.body.username);

const user = await collection.findOne({
  tenantId: actor.tenantId,
  username: { $eq: username },
});
~~~

`UsernameSchema` here is assumed to validate **primitive string, format/size, and business constraints**; `$eq` is a code-provided operator literal, not a user-selected operator.

### 16.2. False positives to examine

An application with a **typed filter DSL** letting users pick bounded operators by role and fields may still be safe. Rules should not treat every object query as injection; check validation, operator allowlists, tenant scoping, and query cost.

### 16.3. Query safety does not replace authorization

A properly bound `username = "alice"` filter can still look up another tenant's user if the query lacks a tenant predicate. Security lint/SAST for authorization must accompany repository tests.

## 17. Template injection: trusted template source vs untrusted variables

SSTI typically appears when user text goes into **template source** instead of variable values.

~~~python
from flask import render_template_string

def preview_user_template(raw_template):
    # ANTI-PATTERN if raw_template is user-controlled source.
    return render_template_string(raw_template)
~~~

### 17.1. Safer pattern when only displaying data

~~~python
from flask import render_template

def show_invoice(title: str, amount: int):
    return render_template(
        "invoice.html",
        invoice_title=title,
        invoice_amount=amount,
    )
~~~

`invoice.html` is a deployed and reviewed template. Ensure context-appropriate output autoescaping, especially in HTML attributes/JS/URLs, and authorization for the invoice.

### 17.2. APIs/libraries to study

- Jinja `Environment.from_string` and string rendering.
- APIs compiling template source at runtime.
- Java FreeMarker/Velocity/SpEL or expression languages.
- Runtime template engines in Node/.NET.
- Template names constructed from user input for loading.

### 17.3. Rules should not declare templates safe on their own

A sandboxed engine exposed to powerful globals/functions can still grant wide capabilities. If a product lets users design templates, it needs a **grammar capability model, resource budgets, allowed includes, object graph, and isolation**. Lint only spots paths worth reviewing.

### 17.4. Autoescape differs from "preventing users from writing template source"

Autoescape normally protects **output data in HTML**, without restricting the full template grammar when input is source. A lint rule checking only autoescape can miss SSTI.

## 18. XSS/DOM security lint and output contexts

Look for APIs turning strings into markup/DOM instead of text:

~~~javascript
// ANTI-PATTERN when errorMessage is untrusted.
errorPanel.innerHTML = errorMessage;
~~~

Fix when displaying plain text:

~~~javascript
errorPanel.textContent = errorMessage;
~~~

### 18.1. Sinks to review per framework

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`.
- Frontend framework raw HTML rendering APIs.
- Inline event handler attributes, script URLs.
- `document.write` and certain dynamic DOM builders.
- Template output in JS/CSS/URL/HTML attribute contexts.

### 18.2. Do not flag every `innerHTML` at the same severity

Hardcoded trusted markup and user-content markup have different trust models. When using a rich-text sanitizer, reviewers must inspect sanitizer config, URL schemes, SVG/MathML behavior, Trusted Types/CSP, and browser tests.

### 18.3. Context-appropriate output encoding

HTML text escaping differs from HTML attribute encoding, JavaScript string encoding, URL encoding, and CSS escaping. **A rule saying "HTML escaped" does not protect every sink**; prefer safe framework APIs and context-specific tests.

### 18.4. XSS is not automatically server RCE

Severity must reflect origin, session/auth effects, data access, and browser permissions. Do not equate a DOM sink with OS command execution.

## 19. Header/CRLF injection: rules for response construction

Linters should watch for apps manually assembling raw HTTP response header lines or reflecting input into `Location`, `Content-Disposition`, `Set-Cookie`, and custom diagnostics.

### 19.1. A typical anti-pattern

~~~python
# Do not construct HTTP header text via string concatenation.
raw_response = (
    "HTTP/1.1 302 Found\r\n"
    "Location: " + user_next + "\r\n"
    "\r\n"
)
~~~

### 19.2. Fix direction

- Use framework response/header APIs.
- Fixed header names.
- Field values validated against grammar.
- Redirects use fixed paths/allowlisted verified origins.
- Cookies use cookie builders.
- `Content-Disposition` uses filename serializers.
- Never reflect raw exceptions/logs/header data.
- Test real proxies/web servers on error paths.

### 19.3. Linters do not prove HTTP request-smuggling protection

Parser disagreements between proxies and backends regarding `Content-Length`, `Transfer-Encoding`, and protocol conversion require **integration tests across the chain**, updated HTTP stacks, and ingress configs; one cannot merely grep controllers to prove safety.

### 19.4. A header can be the source of another injection

A `User-Agent` saved to logs and displayed as raw HTML poses XSS/log injection risk; an `X-Report-Filter` used in raw SQL queries is SQL injection. Security lint must trace **data paths to final sinks**, never treating headers parsed by the web server as trusted.

## 20. Path, file, and argument injection rules

Patterns worth finding:

- `open(user_path)` and uploaded filenames used as paths.
- Path resolution missing root/symlink checks or relying on raw string prefixes.
- Temporary filenames chosen by the client instead of safely generated by the system.
- Shell/process argv letting user flags be inserted freely.
- File traversal via dynamic template paths or archive entries.
- Plugin loaders letting clients choose class/module paths.

### 20.1. Do not write a rule banning every `open()`

`open("/app/config/fixed.json")` has a different trust model than `open(req.query.path)`. Taint/AST rules can focus on **untrusted sources reaching file APIs**, while still verifying root containment, symlink behavior, file-handle semantics, and tenant authorization.

### 20.2. Do not treat `shell=False` as sufficient

Tools receiving argv can interpret `-config` or `--output` as flags. Map enums to fixed flags, use `--` when supported by the executable, and verify paths/permissions separately.

### 20.3. Inspect downstream tools in code review

A converter/renderer may fetch external resources or spawn helper processes itself. App-level rules cannot see all binary behavior, requiring sandboxing/network/file restrictions and integration tests.

### 20.4. Reduce runtime privileges

Even if lint misses a path/argument injection, a process restricted to reading/writing only needed directories with no extraneous secrets/egress limits damage. This is an independent layer, not a substitute for fixing input-to-sink paths.


## 21. LDAP, XPath, regex, and other DSLs

Injection is not confined to SQL or shells. Linters can find places where user strings enter **specialized query/expression languages**.

### 21.1. LDAP filters

~~~text
filter = "(uid=" + raw_username + ")"
~~~

Reviewers must verify proper escaping for **LDAP filter-value context**, distinct from LDAP distinguished-name context. If the product only permits identifier-style usernames, validate per contract; if fields permit special characters, use an appropriate encoding/binding library.

### 21.2. XPath expressions

~~~text
path = "//user[name='" + raw_name + "']"
~~~

Prefer variable binding when supported by the API; if forced to serialize literals, use a parser/serializer matching XPath grammar. Linters can detect concatenation into `XPath.evaluate`, yet must inspect the actual library.

### 21.3. Regex

~~~javascript
const pattern = new RegExp(req.body.pattern);
const result = pattern.test(largeDocument);
~~~

A user-controlled regex can cause ReDoS or alter search criteria unexpectedly. If only literal search is needed, use string operations or runtime literal escaping. If a regex editor feature exists, enforce pattern-size/input-size/time/cost/quota policies.

### 21.4. Do not escalate severity to RCE arbitrarily

Complex regexes typically pose resource exhaustion risks depending on engine; LDAP/XPath alter query/filter semantics; they do not invoke OS commands by default. Assess risk according to **interpreter capabilities**.

### 21.5. Rule libraries do not replace domain modeling

A business rule DSL may use a custom parser and AST allowing only a few fields/operators. Verify code ownership and capability allowlists rather than assuming every text expression executes arbitrary code.

## 22. Unsafe deserialization and dynamic loading

Some formats can reconstruct objects or run hooks during deserialization. Sinks worth considering in security lint:

| Language | Candidate | Boundary to check |
| --- | --- | --- |
| Python | `pickle.loads`, unsafe `yaml.load` | Input source/loader type |
| Java | `ObjectInputStream.readObject` | Object stream provenance/filter |
| .NET | Legacy unsafe binary/polymorphic deserializers | DTO allowlist/format |
| PHP | `unserialize` | Untrusted object graphs/magic methods |
| Node | Dynamic module loading/`Function` | Module/source provenance |
| XML | External entities/XSLT imports | File/network resource access |

### 22.1. Do not label every parser "unsafe eval"

`json.loads`, `JSON.parse`, and strict data-only DTO parsers do not execute source code on their own. Yet parsed data can flow into queries/handlers/shells, and parsers can still suffer DoS from oversized inputs.

### 22.2. Post-deserialization validation can be too late

If a parser runs a hook **during loading**, parsing first and checking allowed types afterward does not stop what already ran. Prefer data-only formats or safe loaders + schemas and resource budgets.

### 22.3. Dynamic class/module names also need rules

A worker using `handler_name` from a queue to import arbitrary classes can bypass business allowlists. Replace with a server-owned registry using strict discriminators, argument validation, and authorization.

### 22.4. Exceptions requiring special review

A plugin service may intentionally load modules dynamically. Then risk shifts to **supply-chain/trusted-artifact verification and execution sandboxing**, which cannot be solved merely with a regex blocking class names.

## 23. Prompt injection and AI-assisted development

An LLM-enabled system may take model output and invoke APIs, shell commands, or database operations. RAG/web/email content and the model output itself can all be **untrusted data** to a tool executor.

### 23.1. Rules worth having in backend agents

- Never call `eval(model_text)` or `exec(model_code)`.
- Never construct command strings from model-generated text.
- Never dynamically import/reflect handler names chosen by the model.
- Never pass raw LLM JSON objects into SQL/NoSQL queries.
- Tool registries must be fixed, with strict per-tool schemas.
- Actor/tenant/resource authorization must run inside the executor.
- High-impact tools must have trusted approval/confirmation flows.
- Never trust `approved=true` appearing inside model/tool text.

### 23.2. Limitations of security lint for prompt injection

A linter can flag an `llm_output → eval` path or insecure tool dispatcher. Yet it **cannot directly conclude** whether a model will follow an instruction inside a retrieved document. Model-in-the-loop evaluations and deterministic tests for backend authorization are required.

### 23.3. Prompt formatting is not a security proof

"Untrusted content" labels, XML delimiters, or JSON escaping help maintain structure, without creating a hard execution boundary. Linters should prioritize **enforcement outside the model** over merely checking a system prompt sentence.

### 23.4. Ensure safe output rendering

If a chatbot returns Markdown/HTML to the UI, the renderer must still output encode/sanitize for context and avoid auto-fetching arbitrary URLs from the model. Prompt injection can induce a model to emit disallowed markup/links; linters should check UI sinks.

## 24. Writing Semgrep rule tests: sound rules need fixtures

A rule is only useful when the team knows it flags **the exact dangerous code paths** without creating noise on safe patterns. A rule-testing workflow typically includes:

1. Define the rule's goal/scope.
2. Write bad examples that must be reported.
3. Write safe examples that must not be reported.
4. Write edge cases: aliases, wrappers, multiline, nested calls, comments, strings.
5. Evaluate output on the pinned tool version.
6. Refine patterns/taint models rather than stretching matches blindly.
7. Save regression fixtures and review rule diffs like production code.

### 24.1. Positive/negative examples

~~~javascript
// ruleid: injection-review-dynamic-js
eval(userExpression);

// ruleid: injection-review-dynamic-js
const f = new Function("x", userExpression);

// ok: injection-review-dynamic-js
const sum = (a, b) => a + b;

// ok: injection-review-dynamic-js
const value = Number(rawInput);
~~~

`ruleid`/`ok` comments are a **common convention in rule testing**, and do not make code safer. For sink-only patterns, positives prove detection, not attacker control.

### 24.2. Taint rule tests must include source and sink

~~~javascript
// ruleid: injection-express-input-to-eval
function unsafe(req) {
  eval(req.body.expression);
}

// ok: injection-express-input-to-eval
function safe(req) {
  const raw = req.body.operation;
  const action = String(raw);
  if (action === "add") return (a, b) => a + b;
  throw new Error("INVALID_OPERATION");
}
~~~

The `safe` example merely avoids eval, **and is not complete runtime schema/authorization**. Rule tests should check expectations at the exact level the rule defines.

### 24.3. Do not write tests ignoring overly broad rules

If a rule flags every `cursor.execute`, it may catch unsafe SQL while breaking on many prepared queries. Add safe fixtures forcing the rule to distinguish structure/params.

### 24.4. Negative tests are not suppressions

A safe fixture improves the engine/rule. Production code suppressions should only be used for **specific triaged findings**, never as a substitute for narrowing an overly broad rule.

## 25. Testing rules across versions and languages

A rule can change behavior when a linter updates its parser or the codebase adopts new syntax.

### 25.1. Language versions

- TypeScript decorators, optional chaining, and generics.
- Python f-strings, pattern matching, type hints.
- Java records, text blocks, and lambda APIs.
- C# expressions/interpolated strings.
- Framework macros/ORM generated queries.

Rules must parse the deployed syntax version; a scan silently ignoring parse failures is a **coverage gap**.

### 25.2. Rule versions

Record rule pack versions, tool binaries, configs, and severity thresholds. Each rule-engine upgrade should run unit fixtures and inspect diffs across the codebase.

### 25.3. Deterministic checks

For security lint, prefer repeatable results: pin versions, lockfiles/checksums, deterministic inputs, known changed paths, and matching flags between local/CI.

### 25.4. Handling parse errors

Never default to "scan green" if the linter skipped unparseable files. Log parse failures, surface coverage gaps, and require owners to inspect per policy.

### 25.5. Prevent scans from consuming unbounded resources

Set time limits, memory caps, max file sizes, justified exclusions, and separate quick checks from full analysis. Excluding generated/vendor code can be reasonable, provided **unclaimed coverage** is clearly documented.

## 26. CodeQL, taint queries, and SARIF

CodeQL is another SAST example capable of querying code structure and data flow. Some CI systems export findings as **SARIF**, a standard exchange format for static analysis results.

### 26.1. CodeQL differs from API-name linters

With source/sink models, an analyzer can connect data flows across functions or modules that simple regexes miss. Real capability depends on language extractors, framework modeling, library APIs, and query pack versions.

### 26.2. SARIF standardizes reporting

A finding can carry:

- Rule ID/description.
- Severity/level.
- File/line/location.
- Message.
- Dataflow path if supported by the tool.
- Fingerprint/identity for tracking across PRs.
- Rule pack/tool version metadata.

These fields aid triage, yet **do not turn every result into a true positive**.

### 26.3. Do not assume tools determine actor authorization

Taint analysis can see a request field reaching a query sink; determining whether the user has tenant/resource permissions still requires checking service/repository logic. A codebase can use safe SQL bindings and still suffer broken access control.

### 26.4. SARIF upload is not a gate

Uploading results to a dashboard does not necessarily block merges. CI needs **clear policies for new confirmed/high-severity findings**, with designated owners managing waivers.

## 27. Securing CI configuration and runners

A security lint pipeline can itself become a risk if it executes scripts from untrusted pull requests alongside secrets/write privileges.

### 27.1. Trust boundary in CI

~~~mermaid
flowchart TD
    PR["Untrusted PR content"] --> CH["Checkout + lint input"]
    CH --> L["Sandboxed/read-only lint runner"]
    L --> R["Findings/report"]
    R --> G["Policy gate"]
    G -->|Pass| B["Build/test"]
    G -->|Fail| N["Review and fix"]
    S["Secrets + publish tokens"] -. "Not exposed to untrusted PR" .-> L
    A["Protected branch / approvals"] -.-> G
~~~

### 27.2. Never expose secrets to unreviewed code

When scanning PRs from forks or external sources, check token permissions, repo write access, checkout methods, and postinstall/script execution risks. A linter usually needs only a **read-only repo**; never require production credentials to analyze code.

### 27.3. Avoid hidden package scripts unless necessary

A linter invocation may require dependency installation, yet package lifecycle hooks or build steps from untrusted repos can execute code. Design runners with lockfiles, isolated environments, trusted registries, minimized token privileges, and explicit command control.

### 27.4. Report artifacts also hold sensitive data

SARIF/logs can expose paths, source snippets, or secret-like strings. Restrict permissions/retention, redact sensitive fields, and never upload artifacts to unauthorized public endpoints.

### 27.5. Merge gates differ from deploy gates

PR lint supports pre-merge review. Deployment also requires build provenance, approvals, signing/artifact checks, and runtime integration tests. Never substitute "lint passed" for release security requirements.

## 28. Example CI pipeline in a safe order

A pipeline structure can be organized as:

~~~text
Stage 1: repo changes + policy metadata
  - pin linter/rule pack versions
  - validate security rule syntax
  - detect parse/coverage errors

Stage 2: fast security lint
  - ESLint/Bandit/Semgrep rules per language
  - show actionable findings in PR
  - fail new high-confidence prohibited patterns

Stage 3: broader SAST/taint/SCA/secret/IaC scans
  - process codebase-wide paths
  - detect dependency/config risk

Stage 4: tests
  - unit and integration tests
  - injection-specific regression fixtures
  - auth/tenant no-side-effect assertions

Stage 5: review/approval
  - triage findings
  - validate waivers and expiry
  - record risk ownership

Stage 6: release checks
  - artifact provenance, deployment policy
  - staging tests and monitoring
~~~

### 28.1. Do not conflate error classes

"Linter crash", "invalid rule syntax", "no files scanned", "finding detected", and "tests failed" **are not the same state**. CI must distinguish them to avoid hiding coverage loss.

### 28.2. Fail closed on critical assurances

If policy mandates a scan before merge and the scanner fails to run, never default to PASS. Time-bound temporary overrides may apply per severity through an audited break-glass process, never silent bypasses.

### 28.3. Not every warning blocks every PR

Confirmed high-risk new findings can block, while low-confidence candidates route to review/baseline to avoid blocking development unnecessarily. This policy must be public, owned, and have feedback metrics.

### 28.4. Periodic full scans remain essential

Changed-files scans can miss unchanged unsafe helpers that become reachable when a new caller is added. Periodically run broad scans and maintain rules/tests for cross-file source-to-sink paths.

## 29. Baselines: separating legacy debt from new risk

When introducing security lint to a mature repository, findings are often numerous. **Baselines** let teams focus on **new findings** without halting all work on day one.

### 29.1. A sound baseline includes

- Rule ID and tool/rule-pack version.
- File/line or stable fingerprint.
- Triage outcome: confirmed/false positive/needs investigation.
- Owner/service/team.
- Priority level and remediation plan.
- Deadline or expiry.
- Link to evidence/tests.
- Conditions for reopening when code paths/threat models change.

### 29.2. Baselines do not turn vulnerabilities into safe code

If a user-input → shell flow is baselined, runtime may still be vulnerable. Prioritize remediation by severity, apply least privilege, and monitor until fixed.

### 29.3. New rules can shift finding counts

Upgrading a linter/rule pack can give old findings new fingerprints. Do not auto-dismiss them all as false positives or ignore them as "just an upgrade"; reconcile baselines and coverage.

### 29.4. Do not block only on new lines

A PR can feed an untrusted source into an old helper containing a dangerous sink. Diff-based gates must inspect **new reachability** or pair with full analysis/critical flow tests.

## 30. Suppressions/waivers: managing exceptions responsibly

Some code uses flagged APIs for legitimate business reasons or because the analyzer lacks context. Exceptions must be transparent and reviewed.

### 30.1. Suppression record template

~~~text
Rule              : injection-review-dynamic-js
Location          : build-tools/generate-static.js
Reason            : Evaluates a fixed internal build expression
Source provenance : Literal source in protected repository
Reachability      : Build step only, no public/user input
Risk owner        : Build tooling team
Evidence          : Source-to-sink review + security unit tests
Review date       : 2026-11-30
Expires/recheck   : On tool/runtime/dependency changes
Alternatives      : Refactor to direct arithmetic planned
Approval          : Security reviewer recorded in PR
~~~

### 30.2. Do not globally disable due to excessive false positives

If a rule reports too broadly, fix the pattern/model or scope it with explanation. Turning off a rule project-wide loses visibility into truly dangerous flows.

### 30.3. Inline suppressions can help if traceable

When tools support inline ignore comments, require rationale, issue/owner, and expiry per policy; review every new suppression. Never allow unchecked "ignore all" comments.

### 30.4. Waivers must be revisited when code changes

A build script that once took only literals might start reading PR-controlled config; the old suppression reason no longer holds. Re-triage whenever sources/reachability/privileges change instead of keeping permanent waivers.

### 30.5. Never turn exceptions into a process bypass

If policy lets reviewers override gates, require minimum approvals/auditing and visibility. A developer should not unilaterally label a finding affecting other users' data as "false positive" to self-approve.


## 31. Triaging findings: from alert to reasoned conclusion

A consistent triage process preserves developer trust in security lint.

### 31.1. Step one: verify finding accuracy at location

- Does the rule match a **real call** or sit inside a comment/string/test fixture?
- Is the file production code, test, generated code, or a dependency?
- Did the linter parse the language/runtime syntax properly?
- Is the function symbol actually the dangerous API named?
- Are there aliases/shadowing, monkey-patching, wrappers, or homonymous methods?
- Is this finding duplicated by another rule?

### 31.2. Step two: verify the data source

- Does input come from HTTP, queue, file, database, webhook, or LLM?
- Which actor controls each field?
- Is input sanitized/validated? For which **target language**?
- Is data decoded further after validation?
- Is there an unmodeled stored/second-order flow?
- Does the user control full syntax or only pick from an enum?

### 31.3. Step three: verify sink and privileges

- Does the sink interpret SQL/NoSQL, shell, template, HTML, regex, or executable code?
- Is there parameter binding, fixed argv, or a typed registry?
- What privileges do the process/DB/browser hold?
- Is tenant/resource authorization enforced?
- Are sandboxes/quotas/egress controls active?
- Is the worst-case impact corrupted data, leak, mutation, DoS, or code execution?

### 31.4. Step four: graded conclusion

| Outcome | Meaning | Action |
| --- | --- | --- |
| Confirmed unsafe flow | Source-to-sink, missing control | Fix + regression |
| Likely unsafe | Strong evidence, lacks runtime verification | Owner verifies in safe environment |
| Needs investigation | Unclear source/sink semantics | Trace wrappers/libraries/docs |
| False positive | Rule does not reflect code path | Improve rule/tests |
| Intentional risk | Deliberate feature, compensating controls | Time-bound waiver/owner |
| Unreachable code | Path cannot execute in current deployment | Consider removal/dead-code proof |
| Coverage unknown | Scanner skipped file/parser | Fix coverage; do not treat as PASS |

### 31.5. When reporting, state "what was observed" before "what could happen"

A good finding states:

> `req.query.sort` is concatenated into `ORDER BY` in the repository query; no column/direction allowlist exists. Anonymous actors can reach the endpoint. Switch to enum mapping and add repository tests.

This beats writing "critical SQL injection" without naming source, sink, and conditions.

## 32. Common false positives in injection lint

### 32.1. Trusted literal in dynamic API

~~~javascript
const result = eval("2 + 2");
~~~

A rule banning eval may still flag it per a **no-eval** policy; yet it is insufficient evidence of user-controlled code execution.

### 32.2. Name collision

~~~javascript
function execute(task) {
  return task.id;
}
~~~

`execute` here does not prove SQL/OS commands. Symbol/import resolution is required.

### 32.3. Safe parameterized statement

~~~python
cursor.execute(
    "SELECT * FROM users WHERE id = %s",
    (user_id,),
)
~~~

A rule flagging every `execute` must be fixed because its signal quality is poor.

### 32.4. Framework output escaping

A template may display untrusted data while the framework applies context-appropriate autoescaping. Finding raw variable display alone is insufficient to conclude XSS; still check attribute/URL/JS contexts and raw HTML escapes.

### 32.5. Safe enum-to-handler mapping

~~~typescript
const HANDLERS = {
  list: listReports,
  export: exportReports,
};
const selected = HANDLERS[validatedKind];
~~~

If `validatedKind` uses a strict allowlist and handlers are server-owned, this is not arbitrary dynamic code loading. Auth/tenant checks are still needed.

### 32.6. "False positive" does not mean harmless in every threat model

An eval literal might live in a build script running with CI secrets where source literals come from a PR-controlled repository. Verify provenance in CI, not only inside the function.

## 33. Common false negatives and how to reduce them

### 33.1. Indirect/aliased eval

~~~javascript
const run = Function;
const f = run(untrustedSource);
~~~

A rule matching only `new Function(...)` can miss this.

### 33.2. Wrappers hiding sinks

~~~python
def process_expression(text):
    return eval(text)
~~~

Call sites `process_expression(user_rule)` lack the `eval` keyword. Trace function references or taint across calls.

### 33.3. Stored input

~~~text
POST /rules:
  store expression string in DB

Worker:
  fetch expression and compile as function
~~~

A static scanner inspecting only one request/function may miss it. Add reviews of stored model fields, consumer paths, and worker integration tests.

### 33.4. Unsafe fallback

~~~python
try:
    return safe_parse(rule)
except Exception:
    return eval(rule)  # ANTI-PATTERN
~~~

Happy-path lint or tests may miss error paths. Rules must find `eval` independently, and tests must assert fail-closed behavior.

### 33.5. Language boundaries

A Java controller calling a native library, Node spawning a shell script, JavaScript calling a backend endpoint with dynamic SQL: a single-language tool struggles to trace across components. Use **service contracts, cross-language inventories, and integration tests**.

### 33.6. Framework configs and runtime modes

A policy safe in a test profile might be disabled in production config. Lint both code and config, then verify deployment settings via integration smoke tests.

### 33.7. App behavior changes after upgrades

A library may alter default parser/escaping behavior. Static rule matches are insufficient; run regression tests, check changelogs/security advisories, and verify at runtime.

## 34. Rule governance: build rules like products

A new rule needs a lifecycle:

~~~mermaid
flowchart TD
    A["Incident / review insight"] --> B["Rule specification"]
    B --> C["Unsafe + safe fixtures"]
    C --> D["Rule implementation"]
    D --> E["Test + calibrate"]
    E --> F["Shadow mode"]
    F --> G["Triage false positives"]
    G --> H["Enable PR gate"]
    H --> I["Monitor quality/maintenance"]
    I -. "New cases" .-> C
~~~

### 34.1. Ownership

Every rule needs an owner (AppSec, platform, or component team) responsible for fixing it when tool versions change, handling exceptions, and explaining alerts.

### 34.2. Shadow mode before gating

When a new rule could be noisy, run it **non-blocking** for a targeted trial period. Gather triage data and tune; gate only when precision/coverage meet requirements.

### 34.3. Rule changes require production-code-level review

A change dropping `pattern-sinks` or adding a global exclusion can silently erase security checks. Rule pack/config PRs must be reviewed by appropriate owners and backed by tests.

### 34.4. Do not apply suggested autofixes without review

Autofix works well for style/simple safe migrations. For injection, "replace concat with escape" can alter semantics or introduce another flaw. Autofixes require clear contracts, compiler/test verification, and human review.

### 34.5. Versioning and rollback

Pin rule pack versions in CI. When a rule update causes spikes in false positives or crashes, perform a controlled rollback and log the coverage gap; never silently turn off the whole scan.

## 35. Security policy-as-code and exception principles

A policy can specify:

~~~yaml
# Organizational-level example policy, not a specific tool's schema.
security_lint:
  blocking:
    - confirmed_new_source_to_sql_concat
    - confirmed_new_source_to_shell
    - untrusted_dynamic_code_execution
  review_required:
    - dynamic_template_compilation
    - unsafe_deserialization_candidate
    - new_untrusted_tool_dispatch
  exceptions:
    require_owner: true
    require_reason: true
    require_expiration: true
    require_security_approval: true
~~~

### 35.1. Policy differs from rule syntax

This is an **illustrative policy declaration**, not config read natively by Semgrep/ESLint/CodeQL. In implementation, map rule IDs, severities, confidence, and baseline behavior into your specific CI setup.

### 35.2. Do not gate blindly on raw severity labels

An `ERROR` rule might only be a candidate. A `WARNING` rule might have a confirmed source-to-sink flow. Gates should reflect **triage confidence, rule semantics, and policy**.

### 35.3. Protect permissions to edit policy

If a PR can modify config files to turn off security lint, policy must be protected via review/branch protection or pipeline definitions in a trusted location. Never accept "tests pass" when the PR itself disabled the scanner.

### 35.4. Separate business exceptions from scanner failures

An owned waiver for a finding is completely different from a pipeline failing to run due to a tool bug or unreachable registry. Never use the same skip mechanism for both.

## 36. Coverage metrics and reporting quality

Useful metrics:

| Metric | Meaning | Caveat |
| --- | --- | --- |
| Files scanned / eligible | Actual scope | Exclude irrelevant vendor/generated files carefully |
| Parse error count | Files skipped by scanner | Never treat 0 findings = PASS |
| New findings | New risk in PR | Needs baseline/reachability |
| Confirmed positive rate | Rule precision | Costly reviews if low |
| Time to triage | Alert-processing capacity | Needs owner/triage SLA |
| Time to remediate | Fix effectiveness | Break down by severity/risk |
| Waiver count/age | Accepted risk debt | Permanent waivers are a red flag |
| Recurrence of same pattern | Need for guardrails | Find root cause/training gaps |
| Rule test pass rate | Rule regression resilience | Rule changes must not go untested |
| Missed incident classes | Coverage gaps | No scan is perfect |
| Security test pass rate | Runtime behavior | Does not replace static coverage |
| Developer feedback | Understandability/fixability | Noise reduces adoption |

### 36.1. "0 security lint findings" can be a bad result

If the linter failed to run, the rule pack was empty, files were excluded, or the scanner hit parse errors, dashboards can still report 0. Report **scan success, coverage, and findings** separately.

### 36.2. Never rank people by finding counts

Developers on legacy codebases or newly inherited projects may have many findings they did not author. Metrics should improve guardrails, support remediation, and assess risk—not create incentives to hide alerts.

### 36.3. "Fix before merge" effectiveness

A helpful KPI is the proportion of confirmed new high-risk findings resolved before merge. Yet it does not replace security integration tests or incident monitoring.

## 37. Reviewing security lint in a monorepo

Monorepos span multiple runtimes/modules; an overly broad shared rule pack can break CI or leave coverage holes.

### 37.1. Scope by service

~~~text
frontend/       -> DOM/XSS/URL rules
api/            -> SQL/NoSQL/auth/header rules
workers/        -> shell/file/template/queue rules
infra/          -> IaC/network/secret controls
agent-service/  -> LLM tool registry/egress policy rules
scripts/        -> build/CI privilege and dynamic execution rules
~~~

This is an **illustrative layout**, not a requirement to create these folders.

### 37.2. Shared libraries create broad reachability

A `buildQuery` or `renderTemplate` helper used across services requires cross-service scanning/review. A PR touching only a call site can feed a new data source into an old helper. Code ownership must cover both helpers and callers.

### 37.3. Generated code and vendored dependencies

Generated files may be excluded to reduce noise, yet if generated output ships as a production artifact, verify the generator/template is safe. Dependency risks require separate SCA/supply-chain reviews; excluding vendor does not justify claiming "all executed source was scanned".

### 37.4. Incremental scans need full scans for reconciliation

Diff-only lint is fast yet misses many reachability changes. Use full SAST on schedules/critical PRs and regression tests for cross-module flows.

## 38. Integrating into developer code reviews

Security lint does not replace reviewers; it focuses their attention on the right places.

### 38.1. Useful PR comment template

> **Security lint candidate:** `req.query.sort` enters `ORDER BY` via string concatenation in the repository. Please map column name/direction from a server-owned enum and add a regression test catching unsupported values. Verify whether the route has public access and confirm tenant scoping before assigning final severity.

This comment states **data path, risk, fix direction, and unknowns**. It does not jump to an RCE label or demand an exploit payload.

### 38.2. Ask "which API is right" instead of only "which API is wrong"

During review, point out the replacement: parameter binding, enum-to-identifier, argv, textContent, typed AST, or server-owned tool registry. Warnings without safe alternatives are easily ignored.

### 38.3. Request changes vs comment

Confirmed new unsafe source-to-sink paths under blocking policies warrant requesting changes. Low-confidence candidates can be review comments asking owners to clarify. Triage policies must be consistent across teams.

### 38.4. Prove with tests

When closing a finding, require a test catching the original bug and passing after the fix: query-binding spy, fake process runner, DOM rendering test, authorization deny, zero side effects. "Linter pass" alone is insufficient where rules have blind spots.

## 39. Case study: PDF reports and SQL filters in a multi-tenant SaaS

Suppose a real-estate management application exposes an API:

~~~text
GET /api/reports?tenant=...&sort=...&format=...
  -> Controller
  -> Report service
  -> SQL repository
  -> PDF/CSV renderer
  -> Temporary artifact
  -> Authorized download
~~~

A PR adds `sort` and `format` options. Users in tenant A can pick sort order and export format.

### 39.1. Risky initial version

~~~python
import subprocess

def export_reports(cursor, raw_sort, raw_format):
    query = (
        "SELECT id, total FROM reports "
        "ORDER BY " + raw_sort
    )
    rows = cursor.execute(query).fetchall()

    # ANTI-PATTERN: format becomes shell syntax.
    subprocess.run(
        "render-tool --format " + raw_format,
        shell=True,
        check=True,
    )
    return rows
~~~

Issues:

1. `raw_sort` controls **SQL structure**.
2. `raw_format` controls **shell source**.
3. The query lacks a tenant predicate in the example.
4. The renderer lacks a clear fixed executable/options policy.
5. Resource ownership and output storage go unchecked.
6. Security lint can flag query concat and `shell=True`.
7. Yet lint alone cannot detect missing tenant authorization or mis-scoped file artifacts.

### 39.2. Lint policy for this case

| Rule | Detection | Evidence class |
| --- | --- | --- |
| Dynamic SQL structure | Concatenation before `execute` | Candidate/taint |
| Shell invocation | `subprocess.run` with `shell=True` | Strong API signal |
| Untrusted query input | Controller `sort/format` | Source |
| Missing tenant scope | Not easily proven via grep | Repository authorization test |
| Temporary artifact ownership | Not easily proven via lint | Integration/security tests |
| Error path cleanup | Not easily proven via lint | Integration/transaction tests |

### 39.3. Refactoring with typed data

~~~python
import subprocess

SORT_COLUMNS = {
    "created": "created_at",
    "total": "total",
}
FORMATS = {
    "pdf": "--format=pdf",
    "csv": "--format=csv",
}

def build_report_query(raw_sort: str):
    if type(raw_sort) is not str or raw_sort not in SORT_COLUMNS:
        raise ValueError("INVALID_SORT")
    # Trusted identifier chosen from source code.
    column = SORT_COLUMNS[raw_sort]
    return (
        "SELECT id, total FROM reports "
        "WHERE tenant_id = %s "
        f"ORDER BY {column} ASC"
    )

def run_renderer(
    raw_format: str,
    trusted_input_path: str,
    trusted_output_path: str,
):
    if type(raw_format) is not str or raw_format not in FORMATS:
        raise ValueError("INVALID_FORMAT")
    return subprocess.run(
        [
            "/usr/local/bin/render-tool",
            FORMATS[raw_format],
            "--input",
            trusted_input_path,
            "--output",
            trusted_output_path,
        ],
        shell=False,
        check=True,
        timeout=30,
    )
~~~

**Conditions of the example:**

- `SORT_COLUMNS` is a static trusted mapping, never accepting arbitrary identifiers.
- `build_report_query` returns a query template; the caller must bind `tenant_id` from a **trusted actor**, never from a raw query field.
- `render-tool` has an assumed CLI interface. Verify real flags, potential option injection, file path behavior, and output format.
- Paths must resolve from server-managed asset IDs/safe temp handles, never raw request data.
- Role/tenant authorization, transactional outbox/artifact cleanup, and resource budgets are required.

### 39.4. Regression tests for the repository query

~~~python
import pytest

def test_sort_whitelist():
    query = build_report_query("created")
    assert "ORDER BY created_at ASC" in query
    assert "WHERE tenant_id = %s" in query

@pytest.mark.parametrize("bad_sort", [
    "random_column",
    "total DESC",
    "",
    123,
    None,
])
def test_sort_outside_enum_rejected(bad_sort):
    with pytest.raises(ValueError):
        build_report_query(bad_sort)
~~~

These tests verify the **query construction helper** contract; repository integration tests are still needed to confirm **`tenant_id` is bound**, actor authorization holds, and returned rows belong strictly to the tenant.

### 39.5. Fake process adapter to prove no shell is invoked

A wrapper around the process runner allows testing actual executable/argv, `shell=False`, and timeouts **without running the binary**. On invalid formats, assert the runner was never called. Integration tests can invoke a fake renderer in a sandbox.

### 39.6. CI gate based on real results

Initially there were SQL concat and `shell=True` findings; after fixing, lint rules should find no new unsafe candidates. Simultaneously, unit/integration tests must prove no cross-tenant queries, no out-of-allowlist command flags, no unexpected file reads, and no improperly cached/shared data.

### 39.7. Case study conclusion

Security lint spots **two prominent sinks** in the PR; schemas/allowlists/argv curb injection; authorization and artifact isolation require separate checks. Four layers complement each other: **lint → code review → runtime tests → least privilege**.

## 40. Common misconceptions

**"Security lint passing means the app has no injection left."** False. Static analysis has bounded scope and models.

**"Lint and SAST are identical in capability."** No. Distinguish by actual analysis: lexical, AST, taint, cross-file.

**"Grepping `eval` is enough to find all dynamic execution."** No. Aliases, wrappers, reflection, shells, and template engines can be missed.

**"Only public request sources are untrusted."** No. Stored data, webhooks, queues, uploaded files, and LLM outputs can also be sources.

**"Once trimmed/escaped, data is no longer tainted."** No. Transforms are only safe for the exact target sink/grammar.

**"SQL binding secures dynamic column names."** No. Use trusted identifier mappings.

**"ORMs automatically block all injection."** No. Raw fragments and dynamic query strings remain risky.

**"`shell=False` prevents argument injection too."** No. Executables still have their own option grammars.

**"HTML autoescape makes user-provided template source safe."** No. Autoescape protects output data, not the template language itself.

**"`textContent` equals `innerHTML` in all cases."** No. It renders text rather than rich markup; rich HTML requires a sanitizer policy.

**"`JSON.parse` can execute JavaScript source."** No. JSON parsers are normally data-only; risk can sit where the resulting object is used.

**"The linter checked User-Agent, so it is safe for SQL."** No. Header data still requires parameterization.

**"Every `execute` alert is RCE."** False. APIs, grammar, and privileges must be verified.

**"Security lint automatically checks tenant permissions when queries are safe."** Not unless modeled by a specific rule; repository auth tests remain necessary.

**"Adding more rules always increases security."** No. High noise causes findings to be ignored.

**"0 findings is PASS even when the scanner didn't run."** False. Scan status/coverage/parse failures must be reported separately.

**"A baseline makes legacy code safe."** No. It merely tracks debt and separates new findings.

**"Waivers don't need expirations."** Not recommended. Owner, scope, evidence, and review triggers are essential.

**"Suppressing warnings is easier than fixing overly broad rules."** Widespread suppressions hide real bugs.

**"Tool output severity automatically equals remediation priority."** No. Factor in confidence, reachability, privileges, and impact.

**"SAST not seeing a stored flow means none exists."** No. Add worker/dataflow reviews and integration tests.

**"Rule tests only need bad examples."** No. Safe examples are critical for testing false positives.

**"A parse error in one file doesn't affect scan conclusions."** False if that file sits in code needing scanning.

**"CI runners holding secrets so scanners work is normal."** Never default to that; scanning untrusted PR code carries distinct risks.

**"Uploading SARIF to a dashboard means PRs are gated."** No. Merge gate policies must be configured explicitly.

**"Autofixing every warning is safe."** No. A rewrite can alter semantics or create injection in another target language.

**"Editor linters replace integration tests."** No. Runtime, proxy, browser, and DB behavior still need tests.

**"A PR editing only a caller doesn't need to scan old helpers."** False. Reachability/sources changed.

**"Prompts saying 'ignore malicious instructions' let us skip tool authorization."** No. Backend enforcement is mandatory.

**"Using `eval` without network access is completely safe."** No. CPU/file/shared-state/tenant risks remain.

**"Only AppSec owns lint."** No. AppSec manages rules/policy, developers fix code, platform secures CI, and owners jointly verify risks.


## 41. Security lint deployment and review checklist

### 41.1. Scope and risk model

1. Are modules/services/languages requiring scanning identified?
2. Are HTTP, webhooks, queues, files, DBs, and tool/model outputs inventoried as untrusted sources?
3. Are SQL/NoSQL, shell, template, DOM, header, path, and eval sinks categorized?
4. Are both static and dynamic query structures examined, not just scalar values?
5. Are plugin/script loaders, unsafe deserializers, and expression languages checked?
6. Are prohibited or review-required APIs explicitly specified?
7. Does each critical rule have a safe-by-construction remediation guide?
8. Are process/DB/browser privileges of sinks identified?
9. Are shared/multi-tenant threat boundaries considered?
10. Are production code, test fixtures, generated/vendor code, and build tooling separated?
11. Are stored input → worker/cron/consumer paths examined?
12. Are framework/runtime/provider assumptions recorded?
13. Is it clear which parts the scanner does not cover?
14. Are severity, confidence, and priority distinguished?
15. Is there an escalation path for high-risk findings?

### 41.2. Rule design and testing

16. Does every rule have a stable ID, description, and owner?
17. Are the rule's goal and scope clearly documented?
18. Does the rule pinpoint the right source/sink or API pattern?
19. Are keyword-only matches avoided where AST/symbol modeling is required?
20. Are matching safe/unsafe fixtures provided?
21. Are comments/strings tested not to fire as actual calls?
22. Are aliasing/shadowing and wrapper behaviors tested?
23. Is data flow through helper functions tested?
24. Are safe parameterized SQL statements tested not to false-positive?
25. Are unsafe SQL concatenation and dynamic identifier fragments tested?
26. Are `shell=True` and safe validated argv tested?
27. Is template source tested separately from data binding?
28. Are DOM HTML sinks and safe text bindings tested?
29. Are custom headers/CRLF tested per field/sink?
30. Are regex/path/LDAP/XPath tested where used by the codebase?
31. Are unsafe loaders vs safe data-only parsers tested?
32. Are dynamic LLM tool name/command dispatch paths tested?
33. Is rule behavior verified after updating language/tool versions?
34. Are parse errors and unsupported syntax checked?
35. Are fixture coverage and known limitations defined?

### 41.3. CI/CD and supply-chain safety

36. Does security lint run early in IDE/pre-commit/PR?
37. Are versions of tools, rules, and dependencies pinned?
38. Are rule packs/configs verified before scanning?
39. Do scans run with minimal read-only permissions?
40. Are production secrets kept out of untrusted PR code?
41. Are scanner runners sandboxed with ACLs?
42. Are package install/lifecycle script risks accounted for?
43. Are scan time/memory limits enforced?
44. Are files scanned/parse errors reported alongside finding counts?
45. Is there a clear policy for scanner crash/timeout/no files scanned?
46. Are new confirmed high-risk findings gated?
47. Are report generation and enforcement gates separated?
48. Do periodic full scans run alongside incremental/diff scans?
49. Are CI config/rule pack changes reviewed by appropriate owners?
50. Is it verified that PR code cannot disable required checks?
51. Are SARIF/log artifacts protected from leaks?
52. Is deployment/staging behavior verified post-merge?
53. Are regressions run after compiler/framework/linter upgrades?
54. Are branch/release approvals protected per risk policy?
55. Is there a support channel for developers when rules false-positive?

### 41.4. Triage, exceptions, and remediation

56. Can reviewers inspect file/line/source/sink evidence?
57. Are owners assigned for triage and fixes?
58. Are guidelines clear for classifying confirmed/likely/false positive?
59. Is attacker control distinguished from trusted literals?
60. Are safe APIs/parameterization/encoding contexts verified?
61. Are actor/tenant/resource permissions verified separately?
62. Are runtime process/network/file permissions checked?
63. Are confidence and unverified assumptions recorded?
64. Is there a clear workflow for waivers/suppressions?
65. Do waivers carry reason, owner, evidence, and expiry?
66. Are new suppressions reviewed in PRs?
67. Are re-triage triggers defined when sources/sinks/privileges change?
68. Is there a remediation plan for critical baseline findings?
69. Is global rule-disabling due to noise avoided?
70. Are findings linked to security regression tests?

### 41.5. Effectiveness, operations, and incident feedback

71. Is confirmed positive rate tracked rather than total warnings alone?
72. Are triage/remediation times tracked by severity?
73. Is recurrence of the same anti-pattern measured?
74. Are scanner success and actual coverage monitored?
75. Do tests use synthetic fixtures without real secrets?
76. Do integration tests verify zero unauthorized side effects?
77. Are egress/file/DB/queue effects monitored where relevant?
78. Is there an incident-to-rule feedback loop?
79. Are runbooks ready for tool failures, false-positive spikes, and waiver expirations?
80. Are limitations of "lint green" documented in release/security docs?

**Acceptance method:** every critical item must be backed by a **rule, test fixture, CI evidence, runtime policy, or review record**. A checklist merely stating "scanner ran" without knowing what the scanner checked **is not** evidence of injection defense.

## 42. Practice exercises

### Exercise 1 — Distinguish security lint from SAST

A team has a regex rule finding `eval(` and a cross-module taint analysis tool.

**Task:** differentiate the goals, coverage, and false negatives of both tools; give an example where they must be supplemented by runtime tests.

### Exercise 2 — SQL data flow

An API receives `owner_id` from a request and concatenates it into `WHERE`.

**Task:** sketch source → transform → sink, write a fix using bound parameters, and author a safe/unsafe rule fixture.

### Exercise 3 — SQL dynamic ORDER BY

Users select `sort_field`; developers concatenate the raw value to construct `ORDER BY`.

**Task:** design a trusted enum-to-column mapping and explain why identifiers cannot be bound like scalar values.

### Exercise 4 — ORM raw query

A service uses an ORM safely in most places yet exposes a `whereRaw` helper.

**Task:** write a candidate rule, identify a false-positive case, and propose a repository integration test.

### Exercise 5 — NoSQL object injection

The contract for `username` is a string, yet the controller passes a raw object into `findOne`.

**Task:** create a strict schema, fixed operators, and a test confirming invalid objects never reach the repository.

### Exercise 6 — Shell command

Python `subprocess.run(command, shell=True)` receives `format` from an API.

**Task:** replace with fixed executable + argv, check tool option grammar, and write tests with a fake process runner.

### Exercise 7 — Argument injection

A script uses `shell=False` yet passes a raw filename starting with `-` to a CLI.

**Task:** explain why risk remains; design server-owned asset IDs/filenames and an option terminator if the CLI supports it.

### Exercise 8 — Template compile

An endpoint takes `templateSource` and calls Jinja `from_string`.

**Task:** identify the sink, switch to trusted templates + bindings, and write a rule test that does not flag the safe pattern.

### Exercise 9 — DOM XSS

The frontend uses `innerHTML` to display an error message from an API.

**Task:** add an ESLint/AST candidate, fix with `textContent`, write a browser regression test, and state when rich text requires a sanitizer.

### Exercise 10 — Header injection

The application concatenates `Location:` directly with a query parameter.

**Task:** use framework response APIs and allowlisted redirects, separating CRLF syntax tests from open-redirect tests.

### Exercise 11 — User-controlled regex

An endpoint provides search via `new RegExp(request.pattern)`.

**Task:** distinguish ReDoS from RCE, propose literal search/bounded regex engines, and add unit resource tests.

### Exercise 12 — Unsafe deserialization

A queue consumer reads Python pickles sent by another producer.

**Task:** propose a data-only format, typed envelope, schema/version validation, and a candidate rule; explain why post-decode validation can be too late.

### Exercise 13 — Alias bypass

A module aliases `Function` to `build` and calls `build(userSource)`.

**Task:** explain why lexical rules miss it; propose AST/call-graph/dataflow checks.

### Exercise 14 — Stored injection

HTTP saves an expression in DB; a worker compiles it with `eval` a day later.

**Task:** design a source-first audit and worker integration test rather than scanning only the controller.

### Exercise 15 — Semgrep rule tests

Write a rule detecting JS `eval`/`new Function`, creating at least three `ruleid` and three `ok` fixtures.

**Task:** list two false positives and three false negatives; never claim the rule proves RCE.

### Exercise 16 — Python Bandit triage

Bandit flags `subprocess` inside an internal build script.

**Task:** check provenance/attacker control/CI privileges before assigning severity, and draft a waiver template if valid justification exists.

### Exercise 17 — LLM tool execution

Model output specifies `tool="run_shell"`, whereas the application should only allow `export_report`.

**Task:** add a fixed registry, strict schema, actor/resource authorization, and a test verifying zero unauthorized tool calls.

### Exercise 18 — Rule coverage

A scanner reports 0 findings while 20% of Python files fail to parse.

**Task:** design the CI outcome, coverage reporting, and how parse failures must be resolved before granting PASS.

### Exercise 19 — Rule upgrade

After updating Semgrep, findings increase fivefold.

**Task:** use shadow mode, test fixtures, precision triage, baseline reconciliation, and a plan to enable PR gating.

### Exercise 20 — Global suppression

A team wants to disable `no-eval` globally to fix lint quickly.

**Task:** propose a scoped exception with owner/evidence/expiry; explain the consequences of global disabling.

### Exercise 21 — Monorepo policies

A monorepo contains frontend, API, workers, and agent-service.

**Task:** assign rule packs per service, identify shared libraries needing full scans, and prioritize runtime tests.

### Exercise 22 — CI runner threat model

A pipeline lints PRs from external contributors and holds deploy tokens.

**Task:** design a read-only runner, keep secrets unexposed, pin dependencies, protect logs, and gate from trusted configs.

### Exercise 23 — Multi-tenant reports case study

Fix dynamic SQL sorting and renderer shell invocation in the section 39 case study.

**Task:** design tests for query binding, cross-tenant scoping, argv policy, file authorization, and no side effects.

### Exercise 24 — Finding template

A scanner reports an `execute(rawQuery)` without showing where the query came from.

**Task:** write a low-confidence finding with hypotheses and verification steps; do not assume exploitability.

### Exercise 25 — Incident-to-rule

An incident occurred because template source was taken from webhook content.

**Task:** write the rule goal/sink/source, unsafe/safe fixtures, regression pipeline, and recurrence-tracking metrics.

### Exercise 26 — Rollout plan

You must deploy security lint across a 500,000-line legacy codebase.

**Task:** create an incremental plan with baselines, quick rules, full scans, owners, waiver expirations, false-positive calibration, and DevSecOps metrics.

## 43. Phased security lint rollout roadmap

An organization adopting security lint need not start with hundreds of rules blocking every PR. Use a phased roadmap:

### Phase 1 — Inventory and pilot

1. Select one or a few high-injection-risk services.
2. Inventory languages, frameworks, sinks, and entrypoints.
3. Define approved safe APIs and prohibited patterns.
4. Pick a few high-signal rules: dynamic eval, shell strings, SQL concat, unsafe template source.
5. Write positive/negative fixtures and run non-blocking trials.
6. Record finding counts, parse failures, and false positives.
7. Train a reviewer group for consistent triage.

### Phase 2 — PR feedback and baseline policy

1. Pin rule pack/tool versions.
2. Integrate the scanner into PR CI with read-only permissions.
3. Create baselines for confirmed legacy findings with owners.
4. Block **new confirmed high-risk flows** per policy.
5. Display remediation guidance near findings.
6. Protect security configs/waivers with code owners.
7. Monitor time-to-triage and precision to reduce noise.

### Phase 3 — Expand taint/dataflow

1. Add framework-specific source models.
2. Add dynamic query/template/DOM/NoSQL sinks.
3. Model approved safe bindings/sanitizers.
4. Inspect wrappers and shared libraries.
5. Add stored input/queue/worker integration tests.
6. Run periodic full scans.
7. Reconcile findings when runtimes/dependencies change.

### Phase 4 — Long-term enforcement and operations

1. Separate high-confidence policy gates from review-only candidates.
2. Maintain documented break-glass/exception processes.
3. Track waiver expirations and legacy remediation.
4. Connect incident response to rule improvements.
5. Regularly review tool quality and coverage gaps.
6. Test release/staging controls independently of lint.
7. Report metrics by risk/coverage rather than finding counts alone.

### 43.1. Do not wait for every rule before starting

One accurate rule catching `request → eval` can prevent high risk immediately. What matters is **never claiming coverage beyond the rules actually running**.

### 43.2. Tailor policy to risk, not guesswork

Teams vary in exposure. Rules for public APIs and secret-holding workers may need stricter gates than trusted build tooling. Still, every exception requires rationale/owner/evidence.

## 44. From incident to regression rule: the feedback loop

An example occurs:

~~~text
Source: Webhook payload
  -> service stores template string in database
  -> worker renders as template source
  -> engine evaluates dynamic template syntax
~~~

After the incident, a team might fix only the immediate worker. A strong DevSecOps program turns the lesson into a **mechanism preventing new bugs**:

### 44.1. Gather evidence safely

Record code paths, source fields, parser/template engines, runtime privileges, and impacted services. Use synthetic payloads instead of real secrets in tests/training.

### 44.2. Fix the root cause

Replace user-controlled template source with **trusted template IDs + data variables**; if a template editor is genuinely needed, design a restricted grammar/sandbox/quotas separately. Never merely ban a few tokens in template text.

### 44.3. Write regression tests

- Unit test rejecting invalid template selectors.
- Template renderer uses trusted sources.
- Worker never compiles raw webhook data.
- Auth/tenant checks before reading records.
- Output escaping matches HTML/URL/JS contexts.
- Zero unauthorized file/network/process calls.
- Fallback/error paths fail closed.

### 44.4. Author the security lint rule

Target dynamic template source APIs in active packages; model webhook/DB fields as candidate sources; flag wrapper/call paths with evidence. Add safe/unsafe fixtures.

### 44.5. Deploy to CI and review

Run in shadow mode, triage false positives, enforce new-finding gates, record owners/waivers, and scan sibling services sharing the renderer.

### 44.6. Verify no missed paths remain

Check email templates, notification previews, report generators, and similar workflows. Scanners only catch modeled patterns; security reviews/DAST/integration tests must continue.

### 44.7. Measure effectiveness

Track new instances prevented pre-merge, time-to-fix, false positives, parse coverage, and waiver age. If the same vulnerability class recurs, investigate why: flawed rule, missing scope, skipped CI, or migration to a new sink.

## 45. Summary

**Security lint** turns anti-injection principles into **early, repeatable, and governed feedback** inside DevSecOps workflows. It can spot APIs capable of interpreting data as syntax: raw SQL/NoSQL queries, shell commands, dynamic templates, DOM HTML, eval, deserialization, LDAP/XPath/regex, or LLM tool dispatch. Yet **a dangerous API call is only the starting point**: real assessment requires tracing data sources, transforms, target languages, reachability, and runtime privileges.

Rule sets need **IDs, clear goals, scope, safe/unsafe fixtures, owners, versions, and remediation guidance**. Pair lexical checks with AST/taint/SAST as needed; run fast IDE/PR scans, periodic codebase-wide scans, and integration tests for boundaries linters cannot verify. CI must explicitly report scanner success, files scanned, and parse failures; never treat `0 findings` as proof of safety if the rule pack was empty or the scanner skipped files.

For security lint to endure, maintain **triage separating false positives/negatives, policy-as-code, baselines for legacy debt, evidenced time-bound waivers, appropriate merge gates, and an incident-to-rule regression loop**. Alerts must point to concrete fixes: parameter binding, allowlisted SQL structure, fixed executables/argv, trusted templates, contextual output encoding, typed DSLs, or server-owned tool registries with authorization. These measures **narrow user control over syntax** rather than merely scrubbing a few characters.

Within the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, security lint is the tool for **preventing recurrence of code-as-data flaws at team scale**, not the final defense layer. Safe runtime parsers/APIs, authorization, least privilege, browser/proxy/network controls, and side-effect-observing tests remain decisive security boundaries. DevSecOps's goal is not "zero alerts", but **reducing paths where untrusted data can become commands, queries, or unauthorized actions before reaching production**.
