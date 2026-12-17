# Evaluating Analysis Limits by Language and Active Mode

A project combines **Java/Spring Boot**, **TypeScript/React**, **YAML** configs, templates, and embedded **SQL** fragments. The security team turns on Semgrep in CI, sees the tool read thousands of files and return "0 findings" on a run, and concludes the entire service passed SAST. Yet in reality, Semgrep might have run only a few Java rules, lacked TypeScript rules, skipped templates, failed to trace data across controller–service–repository boundaries, or executed in a mode that does not support the interfile flows the team assumed.

**The issue is not whether Semgrep is good or bad; the issue is the scope of the conclusion.** A "not detected" result is meaningful only when you know **which languages were analyzed, which parsers ran, which rules applied, which engine/dataflow mode executed, which source–sink paths could be tracked, and what code went unscanned**.

This lesson belongs to the **SAST with Semgrep** chapter of the **DEVSECOPS_SAST_DAST** module. Building on distinguishing **static source analysis (SAST)** from **dynamic testing (DAST)**, we evaluate Semgrep's precise limits by language, framework, and mode; read and verify results; separate false positives from coverage-driven false negatives; and integrate checks into CI/CD. **CodeQL** and **OWASP ZAP** serve as complementary techniques when dataflows or execution paths exceed a specific Semgrep configuration's capabilities.

> **Version note:** Semgrep spans multiple versions, engines, command modes, product tiers, and evolving features. Cross-function/cross-file capabilities, support for a given language, rule packs, and platform integrations **must be verified against the documentation and license of your actual version**. The tables in this lesson are an **evaluation framework**, never a guarantee that any arbitrary Semgrep version includes or lacks a given feature. Examples use synthetic lab code only and never execute exploits against live services.

## 1. Learning Objectives

After studying this lesson, you can:

1. Distinguish **language recognition**, **parse coverage**, **rule coverage**, **dataflow coverage**, **framework modeling**, and **runtime coverage**.
2. Explain how Semgrep performs **structural pattern matching** via AST/CST and why it differs from plain text `grep`/regex searches.
3. Compare **search/pattern**, **taint**, `generic`, and `regex` rules, plus flawed assumptions when moving between them.
4. Understand **intrafile, interprocedural, interfile**, source–sink–sanitizer models, and limits around reflection, dynamic dispatch, and async execution.
5. Evaluate differences between **Semgrep OSS/Community Edition, Pro Engine, and platform workflows** without inferring features from marketing labels.
6. Analyze limits across **Java/Spring**, **JavaScript/TypeScript**, **Python**, templates, embedded SQL, generated code, and configs/IaC.
7. Read outputs and logs to verify **which files were scanned, which rules ran, parse errors, exclusions, and suppressions**.
8. Use **positive/negative fixtures** to verify Semgrep catches expected risk paths rather than trusting "0 findings."
9. Design explicit verdicts—**PASS, FAIL_SECURITY, INCONCLUSIVE_COVERAGE, NOT_APPLICABLE**—per rule/language set.
10. Decide when **CodeQL, runtime/API tests, ZAP, or manual review** is needed to cover risk paths Semgrep has not proven.

## 2. Six Coverage Layers Commonly Lumped Together

Saying "Semgrep supports Java" says too little about finding flaws in a **specific Java/Spring application**.

| Layer | Question to ask | Example | What breaks if ignored |
|---|---|---|---|
| **File discovery** | Did the file actually enter the scan set? | `OrderController.java` in the target module | File ignored or wrong root scanned |
| **Parsing/language** | Did the analyzer parse syntax with the right parser? | Java source parsed into AST nodes | Partial parse errors or unhandled extensions |
| **Rule applicability** | Are rules matching `languages` enabled? | SQLi rules targeting Java, not only Python | Java parsed yet **0 relevant rules** ran |
| **Pattern semantics** | Does the rule catch the right shape/syntax? | String concat reaching SQL sink | Rule catches literal `executeQuery(...)` and misses wrappers |
| **Dataflow/model** | Can the tool trace source→propagation→sink? | HTTP param through service to repository | Path crosses unmodeled functions/files/callbacks |
| **Runtime/policy** | Do guards, permissions, and env hold at runtime? | Tenant authorization enforced | Source patterns don't prove runtime behavior |

A scan can **PASS parsing** yet **FAIL rule coverage**. A rule can match **accurate syntax** while remaining a **security false positive** due to upstream guards. Conversely, catching one concrete path does not prove all sibling paths were checked.

### 2.1. Separate Outcome from Observation

```text
"Semgrep returned zero findings"
  != "all application code was parsed"
  != "all relevant rules ran"
  != "all source→sink paths were modeled"
  != "the deployed application is secure"
```

Records should read precisely:

> "On commit `abc1234`, ruleset `rules-v3`, engine/mode `E`, Semgrep successfully analyzed the declared Java source set and found 0 matches for enabled SQLi rules. Cross-file analysis for Controller→Service→Repository flows **remains unverified**; that portion still requires review, CodeQL, or integration tests."

This is a **scoped conclusion**, never turning limited visibility into a claim of zero vulnerabilities.

### 2.2. Quick Interpretation Matrix

| Result | Accurate interpretation |
|---|---|
| Java file was not included | `NOT_SCANNED`; never claim "no bugs" |
| Java parser failed | `PARSE_INCOMPLETE` or `INCONCLUSIVE_COVERAGE` |
| File parsed cleanly, no relevant rules | `RULE_COVERAGE_GAP` |
| Search rule did not match | Syntax described by the rule was not observed |
| Taint rule did not match | No flow observed within **current taint boundaries/capabilities** |
| Rule matched | **Candidate finding** requiring context inspection |
| Rule matched yet guard proven safe | Potentially `FALSE_POSITIVE` for that specific observation |
| DAST found nothing | Meaningful only for that route, user, build, payload, and scan coverage |

## 3. Technical Layers Inside Semgrep Code Analysis

Semgrep combines **patterns/rules** with language-specific parsers and engines to locate code structures rather than raw text strings. Yet exact dataflow depth, cross-function reach, and cross-file tracking depend on engine, rule, and version.

### 3.1. Structural Search: Deeper Than `grep`

Python example:

```python
# Synthetic fixture; never deploy this code.
def run_expression(request):
    user_text = request.args.get("q", "")
    return eval(user_text)
```

A rule matching `eval(...)` detects call syntax regardless of spacing, line breaks, or variable names—unlike searching raw `"eval("` substrings.

In Semgrep patterns, **metavariables** such as `$EXPR` bind matching expressions, and `...` spans syntactic elements per Semgrep grammar rather than acting like regex `.*`.

**Search-mode** rule example:

```yaml
rules:
  - id: lab.python.eval-call
    languages: [python]
    severity: WARNING
    message: "Review use of eval() with untrusted data."
    pattern: eval(...)
```

This catches `eval` calls within pattern scope, yet **cannot tell whether input is trusted**. Constant expressions still match; wrappers or aliases can cause false negatives if the rule matches only one literal call name.

### 3.2. AST/CST Awareness Does Not Equal Full Type-System Proof

Structural matching beats plain text searches at:

- Distinguishing call expressions, assignments, and invocations from comments.
- Matching patterns across formatting whitespace and line breaks.
- Combining `patterns`, `pattern-either`, `pattern-not`, `pattern-inside`, and metavariables to narrow context.
- Leveraging type info or semantic matching where supported by the analyzer/language.

Yet Semgrep **does not prove safety across the entire program**. Aliases, type inference, polymorphism, dynamic dispatch, dependencies, reflection, or generated code may lie outside an engine/rule's reach.

### 3.3. Search Mode: "Right Shape" Does Not Equal "Real Vulnerability"

A pattern states:

```text
If code calls dangerousFunction(...), report candidate.
```

It spots **risky APIs/suspicious shapes** without proving untrusted sources, reachability, or missing guards. Broad patterns increase FPs; piling on constraints increases FNs. Measure against fixtures with ground truth.

### 3.4. Taint Mode: Modeling Sources, Sinks, Sanitizers, and Propagation

Taint analysis asks: **can data marked untrusted reach a dangerous sink?**

```mermaid
flowchart LR
    A["Source\nHTTP query parameter"] --> B["Assignment / transformation"]
    B --> C["Method call / wrapper"]
    C --> D{"Sanitizer or trusted guard?"}
    D -->|"No / unmodeled"| E["Sensitive sink\nSQL, eval, HTML, command"]
    D -->|"Yes, modeled and valid"| F["Safe path for this property"]
```

A taint rule defines:

- **Source:** where untrusted data enters.
- **Sink:** operation causing harm if given unsafe input.
- **Sanitizer:** protection valid for that exact sink/context; any function named `sanitize` is not automatically safe.
- **Propagation:** assignments, transforms, containers, fields, function calls; depth depends on engine, language, and rule.

**A taint finding is a candidate needing verification**, not proof of exploitability. Conversely, finding no flow does not prove no flow exists.

## 4. Comparing Search, Taint, `generic`, and `regex`

| Mode/Approach | Strengths | Analysis boundaries | Easy to misuse when |
|---|---|---|---|
| **AST/structural search** | Finds language syntax/APIs cleanly | Does not track arbitrary source→sink flows | Treating match counts as bug counts |
| **Taint mode** | Models source–flow–sink–sanitizer | Bounded by propagation/framework/engine | Assuming any cross-file wrapper is tracked |
| **`generic` mode** | Matches text structure when no parser fits | Lacks target-language AST/type semantics | Using it to "prove" Java/SQL logic |
| **`regex` mode / patterns** | Matches simple text structures | Struggles with comments, strings, nesting, dataflow | Treating regex as program analysis |
| **Rule bundle/policy** | Combines multiple checks | Covers only enabled/entitled rules | Assuming a pack equals all CWE/OWASP |
| **Advanced Semgrep engine** | Can expand dataflow/cross-file capabilities | Varies by license, mode, version, language | Equating CE and Pro outputs |

Exact names (`generic`, `regex`) and engine mechanics must be checked against **your real Semgrep version**. Sometimes rules targeting config files run as YAML/JSON rather than using application-language semantics.

### 4.1. When to Use Structural Search?

Suited for:

- High-risk API appearances in code.
- Insecure configs clearly visible in syntax.
- Anti-patterns within a file or function.
- Deprecated APIs banned by policy.
- Locating sites needing manual review or extra tests.

**Unsuitable as sole proof** for flaws depending on principals, runtime data, cross-file call graphs, or dynamic dispatch.

### 4.2. When to Use Taint?

When risk depends on data paths:

```text
HTTP parameter → application variable → helper → sink
```

Such as injection, XSS, SSRF, or command execution—provided propagation through helpers, classes, modules, callbacks, scopes, and sanitizers is verified for your mode.

### 4.3. When to Use `generic`/`regex`?

Useful when **no language parser fits** or for spotting simple text signatures in configs/templates—for instance, flagging a suspicious config key **when** app semantics aren't needed.

`generic`/`regex` **never upgrades itself** into Java/Python dataflow. Regex matches inside strings or comments cause FPs; expressions split across fragments cause misses. Never call a generic regex scan "semantic analysis" of an unsupported language.

## 5. Search Rules vs. Taint Rules: Two Different Questions

### 5.1. Illustrative Structural Rule

```yaml
rules:
  - id: lab.python.eval-call
    languages: [python]
    severity: WARNING
    message: "Review eval usage and confirm trusted input."
    pattern: eval(...)
```

With fixture:

```python
def constant_only():
    return eval("1 + 1")

def request_driven(request):
    expression = request.args.get("expr", "")
    return eval(expression)
```

Both snippets match **the same syntax**. That does not give them equal risk: constant input and user input sit across different trust boundaries. A rule matching calls **is not a taint rule**.

### 5.2. Illustrative Taint Rule

```yaml
rules:
  - id: lab.python.request-to-eval
    languages: [python]
    severity: ERROR
    message: "Untrusted request value may reach eval()."
    mode: taint
    pattern-sources:
      - pattern: request.args.get(...)
    pattern-sinks:
      - pattern: eval($EXPR)
```

The goal is marking values from `request.args.get(...)` and finding flows to `eval(...)`. Before relying on it:

- Verify the rule parses and matches on the **pinned Semgrep version**.
- Confirm the app uses that exact framework/API source (Flask `request`, aliases, wrappers, FastAPI).
- Test whether intermediate variables in the same file are tracked.
- Test whether cross-function and cross-file transfers are tracked.
- Check additional sources (`request.json`, headers, files, queue payloads).
- Check context-specific sanitizers/guards at the sink.
- Add negative fixtures to spot false positives.

**Never claim this sample rule covers all Python injection.** It is a narrow test. Across different languages, engines, or versions, propagation and source syntax must be verified explicitly.

### 5.3. Blind Spot from Mismatched Source Models

```python
# Source in an app differing from a rule matching only request.args.get(...).
from fastapi import Request

async def endpoint(req: Request):
    text = req.query_params.get("expr", "")
    return eval(text)
```

If a rule matches only `request.args.get(...)`, it misses `req.query_params.get(...)`. **Parser support for Python** does not mean rules understand every Python HTTP framework's sources.

### 5.4. Blind Spot from Mismatched Sink Models

```python
def unsafe_evaluate(expression):
    return eval(expression)

def handler(request):
    value = request.args.get("expr")
    return unsafe_evaluate(value)
```

If the engine/rule cannot trace across function calls or matches only direct `eval(...)` at the caller, silence at `handler` does not prove safety. A separate structural rule might still flag `eval` inside the helper without knowing the data source. Both observations must be linked along the risk path.

## 6. Language Recognition Does Not Mean Vulnerability Comprehension

Every language has distinct syntax, type systems, module loaders, frameworks, runtimes, and dataflow idioms. When a vendor advertises "JavaScript support," ask: *which checks work across TypeScript decorators, JSX, server components, dynamic imports, runtime templates, and generated JavaScript?*

### 6.1. Evaluation Matrix Across Project Languages

| Language / file type | Questions to test on your exact tool version | Common limitations |
|---|---|---|
| **Java** | Does the parser handle current syntax/annotations, Java version, and Spring callsites? | Reflection, proxies, Lombok/generated code, cross-module calls |
| **JavaScript** | Does it parse active JS/JSX syntax? | Dynamic property access, runtime eval/code, callbacks |
| **TypeScript** | Does it understand TS/TSX decorators, inferred types, and path aliases per mode? | Type-driven semantics, transpilation, aliases |
| **Python** | Does it recognize exact framework sources/sinks? | Monkey patching, dynamic imports, decorators |
| **Go** | Are parser and framework/API models suitable? | Interface dispatch, generated code, multi-package flows |
| **PHP/Ruby** | Are framework-specific sources and sinks modeled? | Dynamic method dispatch, metaprogramming |
| **Kotlin/Scala/C#/Rust** | Which exact language/features does the active engine support? | Never extrapolate from Java/C-like syntax support |
| **SQL files** | Does it match text only or understand dialects/transactions/policies? | Embedded SQL strings, dynamic SQL, dialect specifics |
| **HTML/templates** | Does the parser understand template frameworks/autoescaping contexts? | Server-side rendering, mixed-language syntax |
| **YAML/JSON/TOML** | Do rules check exact key/value hierarchies? | Runtime overrides/env vars outside the file |
| **Dockerfile/Terraform/IaC** | Do parsers and rules match the real artifact/DSL? | Env vars, generated configs, deployment drift |
| **Generated/vendor code** | Included/excluded by policy with clear fix ownership? | Missed runtime logic; excessive noise |
| **Binaries/bytecode** | Was the engine designed for this input? | Source scans never prove binary inspection |

**This table lists evaluation questions**, not guarantees across all Semgrep versions. When selecting a mode, consult `Supported languages`, `Rule syntax`, and `Engine features` docs and verify with fixtures in that exact language.

### 6.2. "Parser Support" Is Only a Necessary Prerequisite

`TypeScript` example:

```typescript
// Fixture solely to test parser/rules.
export function renderMessage(query: URLSearchParams) {
  const message = query.get("message") ?? "";
  document.querySelector("#msg")!.innerHTML = message;
}
```

A rule matching `innerHTML` locates a sink. Yet assessing XSS risk requires checking:

- Is `query.get` modeled as a source?
- Is `innerHTML` treated as a sink in this context?
- Does a sanitizer or Trusted Types guard sit upstream?
- Do compiled TS / JS bundles alter the code path?
- Is there framework autoescaping or a component wrapper?
- Are there other DOM sinks using dynamic property names?

Never infer from one match that **every XSS entry point** in the frontend is covered.

### 6.3. Parse Errors and Skipped Files Need Their Own Dashboard

A process-level "successful" scan can still suffer parse failures or files skipped for size, extensions, or configs. If those files sit on **critical security paths**, surface the coverage gap prominently instead of hiding it as a silent warning.

## 7. Java/Spring: Framework Semantics Go Beyond Syntax Matches

A Spring Boot service spans layers:

```text
HTTP controller
  → DTO binding / validation
  → Service logic
  → Repository / JDBC / HTTP client
  → Database / external API
```

Detecting a flaw may require tracing `@RequestParam` input across multiple methods/files to a sink while checking Spring Security principals. None of that comes automatically just because `OrderController.java` parsed.

### 7.1. Controller → Service → Sink Example

```java
// OrderController.java — lab fixture, never deploy to production.
@RestController
class OrderController {
    private final OrderService service;

    @GetMapping("/orders/search")
    List<Order> search(@RequestParam String name) {
        return service.search(name);
    }
}
```

```java
// OrderService.java — purposely unsafe lab fixture.
class OrderService {
    private final JdbcTemplate jdbc;

    List<Order> search(String name) {
        String sql = "SELECT id FROM orders WHERE customer_name = '"
            + name + "'";
        return jdbc.query(sql, orderMapper);
    }
}
```

**Root cause:** request input enters SQL syntax construction. A rule matching concatenation at the sink can alert independently of the controller. Yet a rule starting at `@RequestParam` and tracing to `jdbc.query` **across classes/files** depends on engine interprocedural/interfile capabilities and modeled frameworks.

### 7.2. Fix and Regression

```java
// Fix principle: input is bound data, not SQL syntax.
List<Order> search(String name) {
    return jdbc.query(
        "SELECT id FROM orders WHERE customer_name = ?",
        orderMapper,
        name
    );
}
```

Use parameter binding for **values**. For client-selected identifiers, columns, or `ORDER BY`, use allowlists; `?` cannot replace arbitrary SQL syntax. Post-fix, verify dataflow, code review, and source/build scanning rather than assuming disappeared alerts prove safety.

### 7.3. Security Annotations Do Not Guarantee Valid Policy

Example:

```java
@PreAuthorize("hasRole('VIEWER')")
@GetMapping("/api/documents/{id}")
public DocumentView read(@PathVariable String id) {
    return service.findById(id);
}
```

The `VIEWER` role may pass while **object ownership/tenant/sharing policy** is missing. Structural rules usually cannot tell that one `VIEWER` must not read another `VIEWER`'s private object. Required checks:

- Code review of policy at the exact entry point.
- SAST taint/security rules where applicable.
- API integration tests across users A/B, same-role cross-owner, and cross-tenant.
- Authenticated ZAP DAST or targeted authorization tests.
- Checking response bodies **and side effects**, not `403` alone.

### 7.4. Common Sources of Coverage Gaps in Spring

- `@RequestParam`, `@PathVariable`, `@RequestBody`, and custom Jackson deserializers.
- Spring Security filters, custom authorization managers, `@PreAuthorize`, method security, proxies.
- Bean injection and interface implementations.
- Lombok/generated methods, annotation processors, MapStruct.
- JPA native queries, `JdbcTemplate` wrappers, query builders, dynamically assembled SQL.
- Spring MVC + WebFlux/reactive chains and async callbacks.
- Custom validators/sanitizers valid for only one sink/context.
- Modules built under alternate profiles, feature flags, or source sets.
- Reflective calls, plugin loaders, or dynamic classpaths.

Treat each item as a **question to test**, never assuming Semgrep automatically handles—or fails—all of them.

## 8. JavaScript/TypeScript: Dynamic, Asynchronous, and Framework Rendering

Rules on JS/TS catch DOM sinks, Node.js APIs, or unsafe configs. Yet runtime semantics often hinge on bundlers, transpilers, callbacks, components, environments, and external data.

### 8.1. DOM XSS: Same Variable, Two Different Sinks

```javascript
const input = new URLSearchParams(location.search).get("m") || "";

// Candidate unsafe rendering:
document.querySelector("#target").innerHTML = input;

// Safer for text-only:
document.querySelector("#target").textContent = input;
```

Matching `innerHTML` finds a candidate. Proving real XSS requires checking **source, context, sanitizers, CSP/Trusted Types, and exploitability**; `textContent` avoids HTML parsing for plain text without guaranteeing the rest of the app is XSS-free.

### 8.2. Framework Abstractions

- React escapes text bindings by default, yet raw HTML sinks still require review.
- Angular/Vue/Svelte and templating engines differ in escaping and trust/unsafe APIs; **never apply one uniform sanitizer model**.
- Next.js/Nuxt or SSR + client hydration span two trust boundaries.
- Dynamic imports, lazy loading, and generated bundles can shift runtime paths.
- Source AST matches cannot inspect CDN/proxy headers or browser policies.

### 8.3. JavaScript Callbacks and Dynamic Properties

```javascript
function write(node, key, value) {
  node[key] = value;
}
const property = config.dynamicProperty;
write(document.querySelector("#target"), property, userInput);
```

If `property` resolves to `"innerHTML"`, risk arises; if `"textContent"`, it lacks HTML parsing. Literal `.innerHTML` patterns miss dynamic properties. Taint/dataflow across callbacks/helpers and property resolution depends on the analyzer and mode.

### 8.4. TypeScript Types Are Not Runtime Validation

```typescript
type Url = string;
function fetchDocument(url: Url) {
  return fetch(url);
}
```

Type `Url` is a compile-time alias, proving nothing about URL allowlisting or SSRF prevention. SAST rules must model **values, sources, and sinks**; DAST and integration tests verify redirects, egress, DNS, and runtime configs.

## 9. Python and Dynamic Languages: Easy to Prototype, Hard to Prove Complete

Mechanisms that commonly evade narrow rules:

- `getattr`, monkey patching, dynamic imports.
- Decorators altering control flow or auth behavior.
- Diverse framework sources: Flask, FastAPI, Django, and custom wrappers.
- SQLAlchemy/Jinja2 templating with safe/unsafe APIs and context-specific escaping.
- Async tasks, message consumers, Celery callbacks.
- Aliases like `import subprocess as sp` or internal wrappers.
- Custom sanitizers safe in only certain contexts.

### 9.1. Distinguish API Syntax from Dataflow

```python
# Parser sees the call clearly, yet rules must recognize the wrapper.
def execute_expression(expression):
    return eval(expression)

async def handle(req):
    raw = req.query_params.get("expr")
    return execute_expression(raw)
```

If the rule's source is `request.args.get(...)` and sink is `eval(...)`, this route uses `req.query_params.get(...)`. Zero matches **does not mean safe**; the source model does not fit the framework.

### 9.2. Safe Fixtures Must Exist Too

```python
def safe_display(value):
    return {"text": str(value)}

def safe_constant():
    return eval("2 + 2")  # Still review whether eval is permitted by policy.
```

Testing negatives reduces noise; not every literal `eval` passes coding standards, yet injection findings must separate **policy violations** from **untrusted-taint flows**.

## 10. Never Treat `generic`/`regex` as Semantic Analysis for Unparsed Files

Suppose a template mixes HTML and server syntax:

```html
<div>{{ displayName }}</div>
<script>
  const value = "{{ message }}";
</script>
```

A generic pattern can match `{{ message }}` without knowing:

- Does the template engine autoescape HTML/JS contexts?
- Is `message` trusted or untrusted?
- Is a variable inside `<script>` escaped specifically for JS-string context?
- Does rendered output enforce Content Security Policy / Trusted Types?
- Does double-escaping happen across backend and frontend?

**A placeholder's presence does not prove XSS**, and silence from a generic pattern does not prove a template is safe.

### 10.1. Embedded SQL in Java, Python, or JS

Standalone `.sql` files can use SQL parsers or rules; **SQL inside Java strings** requires rules understanding Java syntax and query assembly. If SQL is stitched across fragments, regex matching `SELECT ... WHERE` easily misfires or misses.

### 10.2. IaC, YAML, and Secret-Like Text

A YAML rule checking `debug: true` or config keys faces limits:

- Keys may be overridden via env vars, Helm, Kustomize, or ConfigMaps.
- The file may never be deployed.
- Other app schemas may use `debug` as data rather than a security flag.
- Secret-like strings may be synthetic fixtures or live credentials needing triage.
- YAML AST parsers do not grasp full Kubernetes/Terraform runtime semantics.

For infrastructure security, combine suitable Semgrep rules with dedicated IaC validators and **deployed-configuration checks**, avoiding over-interpretation.

## 11. Boundaries of *Intrafile*, *Interprocedural*, and *Interfile* Analysis

When reviewing Semgrep outputs, distinguish **where the data path runs**:

- **Intra-expression:** inside a single expression, e.g., `eval(request.args.get("x"))`.
- **Intraprocedural:** across statements within one function/method.
- **Interprocedural:** across function/method calls, same file or different files.
- **Interfile / cross-module:** across files, packages, classes, modules, dependencies, or service boundaries.
- **Interservice / runtime:** across HTTP, message brokers, databases, and live multi-service execution.

These are analytical levels, not a promise that any particular Semgrep mode supports all of them completely.

### 11.1. Four Fixtures Sharing Identical Security Meaning

**Case A — source and sink in the same expression:**

```python
from flask import request

def route_a():
    return eval(request.args.get("expr", ""))
```

**Case B — via variables in the same function:**

```python
from flask import request

def route_b():
    raw = request.args.get("expr", "")
    normalized = raw.strip()
    return eval(normalized)
```

**Case C — across functions in the same file:**

```python
from flask import request

def unsafe_evaluate(value):
    return eval(value)

def route_c():
    value = request.args.get("expr", "")
    return unsafe_evaluate(value)
```

**Case D — across separate modules:**

```python
# api.py
from flask import request
from helpers import unsafe_evaluate

def route_d():
    value = request.args.get("expr", "")
    return unsafe_evaluate(value)
```

```python
# helpers.py
def unsafe_evaluate(value):
    return eval(value)
```

Keep these strictly inside **lab fixtures**. They reveal which boundaries your engine/rule actually crosses. If A/B match while C/D stay silent, never call C/D safe—record an **engine/model boundary in that test**, and adjust modes, rules, or complementary analysis.

### 11.2. Capability Depends Heavily on Language and Engine

An engine may resolve call graphs in one language while lacking identical semantics in another. Even within one language, virtual dispatch, generic wrappers, dynamic imports, or callbacks often need explicit modeling. Never infer:

> "Semgrep has an interfile flag" ⇒ "every rule in every language performs full interfile dataflow."

Measure directly using fixtures B/C/D on the **exact engine, license, CLI command, and ruleset** deployed.

### 11.3. Do Not Confuse Dataflow with Simple Call Hierarchies

A scanner might locate a sink in `helpers.py` and spot a caller in `api.py` without **proving taint actually travels from source through parameters**. Call-graph edges alone do not prove data values or guard conditions; taint propagation and sanitizer modeling remain separate challenges.

### 11.4. Service Boundaries Differ from File Boundaries

```text
Gateway HTTP header
  → Service A controller
  → message publish
  → Worker B consumer
  → SQL sink
```

A Semgrep scan of Service A cannot automatically verify Worker B—especially across separate repos, languages, and serialization layers. Even when both are scanned, message schemas, routing, deployment configs, and runtime semantics often stay unlinked by static tools. Use **threat-model reviews, CodeQL where appropriate, integration/contract tests, and DAST/API checks**.

## 12. Community/OSS Engine, Pro Engine, and Platform: Separate Modes from Usage

Semgrep evolves product names and feature boundaries across versions. When evaluating, record the **exact executing engine identifier**, version, languages, mode, scan command, and license rather than saying simply "Semgrep is installed."

### 12.1. Verification Matrix (Not a Feature Guarantee Table)

| Product tier / mode | Questions to test | Evidence to retain |
|---|---|---|
| **Local CLI Community/OSS** | Do local rules run? Which exact cases work in search/taint modes? | Version, command, configs, fixture results |
| **Advanced / Pro Engine** | Is it actually active? Which languages/rules get interprocedural/interfile? | Engine ID, license/feature flags, cross-file fixtures |
| **Platform-connected CI** | Where does code scan? Who stores findings? How do rule policies/suppressions/baselines work? | Run ID, CLI+server configs, dataflows, exports |
| **Local full scan** | Did files/rules cover the entire declared scope? | Inventory, skip, and parse diagnostics |
| **PR/diff-oriented scan** | Finds only new/changed alerts, or evaluates full code too? | Baseline/diff scope, companion full-scan job |
| **Secrets/SCA/AI features** | Are they enabled and included in the active plan? | Product docs and separate run evidence |

**Never equate** "Semgrep scan succeeded" with "Pro engine ran"; nor equate platform-connected `semgrep ci` with scanning the whole repo or enabling every rule. Any change in license, ruleset, environment, or command can alter coverage.

### 12.2. Local `semgrep scan` vs. CI `semgrep ci`

Two common CLI workflows serve distinct goals:

- `semgrep scan`: runs specified rules (e.g., local `--config`) to check source and emit outputs for triage.
- `semgrep ci`: CI/platform-integrated workflow that may pull rules, policies, and CI environment semantics depending on config, auth, and edition.

**Never assume** `semgrep ci` always scans differently from `semgrep scan` in one fixed way. Pin commands, inspect effective configurations, result scopes, and how baseline/diff filtering operates. Verify exact flags and capabilities via `semgrep --help` on your version before production rollout.

### 12.3. Checking Only "New Findings" Is Not "Full Assurance"

Suppose PR pipelines block only **new high** findings; an older bug in a service passes if policy permits legacy baselines. That is a sensible triage strategy, yet **does not mean the repository is vulnerability-free**.

```text
PR gate: no new blocking findings
  != existing confirmed findings fixed
  != full code scanned at every PR
  != required cross-file flows verified
```

Understanding overall posture requires full/scheduled scans, legacy finding owners/waivers, and coverage metrics.

### 12.4. Passing a Flag Does Not Prove a Feature Took Effect

A config might hold flags named "interfile," "pro," or "deep" yet quietly ignore them due to version, license, language, or rule incompatibilities. Stronger verification:

1. Tool output explicitly reports the active engine/mode.
2. A cross-file vulnerable fixture **actually produces the expected finding**.
3. A safe negative fixture stays silent.
4. Reports list file/rule/parse coverage and known limits.

Never rely solely on user-supplied flag names in YAML.

## 13. Sample Capability Matrix by Language and Mode

Evaluation records should display explicit **"tested / not tested / unsupported / unclear"** statuses rather than optimistic checkmarks.

| ID | File/language | Detection family | Desired mode | Independent fixture | Outcome |
|---|---|---|---|---|---|
| `CAP-01` | Java | SQL concat/JDBC | Structural search | Unsafe/safe queries | Not run |
| `CAP-02` | Java | HTTP source→JDBC same method | Taint | Positive/negative | Not run |
| `CAP-03` | Java | Controller→Service→Repository | Interfile taint if available | Separate classes | Not run |
| `CAP-04` | TS/TSX | URL input→DOM sink | Search/taint | `innerHTML`/`textContent` | Not run |
| `CAP-05` | JS | Dynamic property assignment | Dataflow/value reasoning | `node[key]` | Not run |
| `CAP-06` | Python | Flask request→eval same function | Taint | Same-file | Not run |
| `CAP-07` | Python | FastAPI source through wrapper | Taint/framework | Different source API | Not run |
| `CAP-08` | YAML | Spring config anti-pattern | YAML structural | Key path variants | Not run |
| `CAP-09` | HTML/template | Unsafe raw HTML rendering | Context-aware if available | Escaped/unescaped | Not run |
| `CAP-10` | Embedded SQL | Dynamic query construction | Java/Python rules | String fragments | Not run |
| `CAP-11` | Generated sources | Relevant output code | Search/taint | Generated paths | Not run |
| `CAP-12` | DAST/API | Same-role object isolation | ZAP + custom tests | A/B ownership | Not run |

**Never cite this matrix as proof a scan ran.** It is a **test plan**. After PoCs, populate `toolVersion`, `engine`, `ruleId`, `scanRun`, `expected`, `actual`, `coverageStatus`, and reviewer.

### 13.1. Statuses to Record Per Case

```text
SUPPORTED_AND_VERIFIED:
  Positive vulnerable fixture detected; safe fixture treated correctly;
  parser, rule and scope confirmed.

PARTIALLY_VERIFIED:
  Direct flow detected but cross-function/cross-file not demonstrated.

NOT_SUPPORTED_IN_THIS_MODE:
  Tool/version/rule does not provide required behavior;
  documented or proven through negative capability test.

NOT_TESTED:
  No run/evidence for this case.

INCONCLUSIVE:
  Parse failed, scanner error, skip, unknown configuration
  or fixtures not valid.

FALSE_POSITIVE:
  Actual observed rule match is demonstrably not risky for its claim.

FALSE_NEGATIVE:
  Known vulnerable fixture within declared rule/scan scope not detected.
```

A `NOT_SUPPORTED_IN_THIS_MODE` case is not necessarily a product bug; it is a **gap requiring compensating controls** or another tool/mode.

## 14. Testing Rules with Labeled Fixtures Before Setting CI Gates

Writing YAML does not prove a rule matches real source. Test **both cases that must alert and cases that must stay silent** in a sandbox repository.

### 14.1. Illustrative Directory Tree (Descriptive Only, Not Created Outside This Lesson)

```text
lab-semgrep/
  rules/
    python-eval.yml
  fixtures/
    eval-unsafe.py
    eval-safe.py
  expected/
    coverage-contract.yml
```

### 14.2. Narrowly Targeted Local Rule

```yaml
rules:
  - id: lab.python.direct-flask-to-eval
    languages: [python]
    severity: ERROR
    message: "Untrusted Flask query value may reach eval."
    mode: taint
    pattern-sources:
      - pattern: request.args.get(...)
    pattern-sinks:
      - pattern: eval($EXPR)
```

This rule tests ***whether the engine tracks data from that exact API to the sink***, not as a policy claiming "all Python injection is checked."

### 14.3. Vulnerable Fixture and Safe Fixture

```python
# fixtures/eval-unsafe.py — synthetic lab only
from flask import request

def unsafe():
    value = request.args.get("expr", "")
    return eval(value)
```

```python
# fixtures/eval-safe.py — safe for this specific untrusted-taint claim
def constant_math():
    return eval("2 + 2")

def display_as_text(value):
    return {"text": str(value)}
```

**Note:** A coding standard may ban all `eval` even on constants. A *structural policy rule* may validly flag `constant_math`, whereas a **request taint rule** should not treat it as the same risk path. Test against **the rule's stated claim** rather than declaring generic safety.

### 14.4. Invoking the CLI in the Lab Directory (Illustrative Command)

```bash
# Run in synthetic sandbox repo with pinned Semgrep CLI and rules.
semgrep scan \
  --config ./rules/python-eval.yml \
  --json \
  --output ./artifacts/semgrep-local.json \
  ./fixtures
```

Flags `scan`, `--config`, `--json`, `--output`, and path syntax are standard, yet **verify on the org-pinned Semgrep version** before using in production scripts. Examples here were not executed live; no fixture/JSON files were created by this document.

### 14.5. Reading Outputs Properly

```json
{
  "exampleOnly": true,
  "ruleId": "lab.python.direct-flask-to-eval",
  "expectedUnsafeFindings": 1,
  "expectedSafeFindings": 0,
  "observedUnsafeFindings": null,
  "observedSafeFindings": null,
  "validationStatus": "NOT_RUN"
}
```

This is an **expected-result specification**, not real Semgrep JSON format. Actual output varies by version, so parse producer-emitted fields like rule/check ID, path, line/location, severity, diagnostics/errors, skipped items, and engine context; never invent `observedUnsafeFindings=1` before running.

### 14.6. Avoiding False PASS from Exit Codes

- Clean CLI exit may mean only that scanning finished—**not** that all security checks passed.
- Rules can be skipped due to parser errors, unsupported languages, or ignores.
- Outputs may lack findings because files were never scanned.
- `--error`/CI policy modes have version- and workflow-dependent semantics.
- If JSON is empty, parsing failed, or artifacts are stale, report `SCAN_FAILED`/`INCONCLUSIVE` instead of `0 findings`.
- Silence on safe negative fixtures is good only alongside **unsafe positive fixtures firing alerts** proving the rule works.

## 15. Analyzing *False Positives* and *False Negatives* Separately

### 15.1. False Positives: Match Is Accurate, Vulnerability Conclusion May Be Wrong

A rule matching all `eval(...)` calls can alert on:

```python
def calculate_constant():
    return eval("1 + 1")
```

The rule pattern **matched syntax accurately**. If the finding claims "untrusted input reaches `eval`," evidence of **no untrusted input** must be reviewed. A reviewer may triage it as a false positive **against the taint hypothesis**, or retain it as a coding-standard violation if policy bans all `eval`.

**Never mark `FALSE_POSITIVE` solely because no exploit is immediately obvious**; unexamined paths may exist.

### 15.2. False Negatives: Rule Misses a Path It Should Cover

A taint rule with source `request.args.get` misses `req.query_params.get` in FastAPI. The root cause is a **source-model/taint-propagation gap**, not "parser lacks Python support."

### 15.3. Categorizing Causes When Rules Miss Findings

| Cause | Symptom | Action |
|---|---|---|
| File excluded | Path absent from scanned set | Fix scan roots / ignores |
| Parser failed | Parse error or unsupported syntax | Upgrade parser/version or use fallback |
| Rule not applicable | `languages` mismatch / rule disabled | Enable right rule / language |
| Pattern too narrow | Wrapper / alias / changed API | Expand patterns with tests |
| Source not modeled | Different framework input API | Add source patterns |
| Sink not modeled | Custom wrapper / ORM method | Add sink models |
| Propagation gap | Same-file passes, cross-file fails | Verify engine/interfile; add complementary checks |
| Sanitizer mis-modeled | Flow cleared by wrong-context sanitizer | Fix sanitizer / negative tests |
| Constant/branch reasoning | Tool cannot solve feasibility or paths | Manual review / targeted tests |
| Baseline filters | Legacy finding hidden in PR view | Inspect full/raw results and policy |
| Suppression | `nosemgrep` or platform dismissal | Audit scope/expiry |
| Report ingestion | Upload/SARIF parse failure | Trace data lineage; don't auto-mark fixed |

### 15.4. An Alert Can "Vanish" Without Code Changes

```text
R1:
  rule SQL_INJECTION enabled
  OrderService.java included
  finding at JDBC sink

R2:
  rule disabled or file ignored
  finding count = 0

Wrong:
  "SQL injection fixed."

Correct:
  "Detection coverage decreased; remediation not demonstrated."
```

Concluding a fix requires **root-cause code edits, regression tests, and comparable coverage**, not merely differing alert counts.

### 15.5. Separating Informational Labels

- **Observation FP:** Rule alerted on a path proven safe in context.
- **Accepted risk:** Real flaw temporarily accepted by authority.
- **Suppression:** Tool/UI hides alert; risk may persist.
- **Not observed:** Absent in latest scan; still depends on coverage.
- **Verified fix:** Code/runtime security behavior changed and matching tests PASS.
- **Coverage gap:** File, rule, parser, or dataflow lacked sufficient evaluation.

Never collapse all of these behind one `ignored` label.

## 16. Path Feasibility: A Match Does Not Equal Reachable

Even when dataflow finds a path from source to sink, real feasibility depends on:

- Mutually exclusive `if/else` state conditions.
- Feature flags, build profiles, environment guards.
- Nullability/exception paths and short-circuit logic.
- Type dispatch, overloads, generics, reflection.
- Server validation in another layer unmodeled by the tool.
- Whether sanitizers truly neutralize risk or only replace naive strings.
- Unregistered routes or retired modules.

### 16.1. Infeasible Branch Example

```java
String userInput = request.getParameter("value");
boolean useUnsafePath = false; // assumed compile-time fixed flag

if (useUnsafePath) {
    runtimeDangerousSink(userInput);
}
```

A source→sink rule may alert depending on analysis precision; reviewers must confirm whether the flag is a compile-time constant or runtime-overridable. Conversely, never mark false positive if `useUnsafePath` can be toggled in production configs.

### 16.2. Sanitizers Must Match Context

- HTML text escaping is unsafe for HTML attributes, JS strings, or URLs.
- URL encoding does not make an arbitrary URL safe across an SSRF boundary.
- Homemade SQL string escaping is not equal to parameter binding.
- Path normalization alone does not block symlinks/TOCTOU.
- A `@Valid` annotation does not enforce object-level authorization.

Semgrep should trust a sanitizer only when **its protective semantics are reviewed**, never because it is named `sanitize`.

## 17. Parser Errors, Skipped Files, and Generated Code

### 17.1. Do Not Assume "Read File" Means Every Input Was Checked

Semgrep may skip files due to:

- Scan root / path filtering.
- `.semgrepignore` or ignore rules.
- File size, encoding, permissions, or generated/vendor exclusions.
- Unmatched extension/language discovery.
- Unparseable syntax/grammar versions.
- Tool errors, timeouts, or resource limits.
- Rule `paths.include`/`paths.exclude` narrowing scope.
- CI baseline / changed-file logic.

**Each skip reason impacts coverage differently.** Skipping vendor dependencies in large repos may make sense; skipping a custom module housing security sinks is risky.

### 17.2. When Generated Code Executes in Production

Applications often rely on Lombok, MapStruct, GraphQL codegen, OpenAPI client/server stubs, gRPC protos, or frontend bundles. Decide:

1. Are source templates/generators scanned?
2. Is generated output scanned in a parser-readable form?
3. If generated code isn't committed at checkout, run scans before or after build?
4. If generated code is excluded for noise, where does security-critical logic reside?
5. When generators update, do tests/rules check updated output?
6. If deployed JS bundles differ from source, does DAST inspect the deployed bundle?

**Do not blindly scan every generated/vendor file** and bury dashboards in noise; build an inventory with ownership, codepaths, and compensating controls.

### 17.3. Skip Reasons Need Accountability

Excluded-file reports should list `reason`, `owner`, `approval`, and review triggers whenever security-critical paths are touched. Broad ignore patterns like `**/security/**` or `src/**` can drop core code; treat ignore-file edits with code-review rigor matching rule edits.

## 18. Coverage by Rule and Vulnerability Class

An "OWASP Top 10" rule pack does not guarantee complete coverage across every CWE in each category. **OWASP Top 10 is a risk taxonomy**, not a contract that pattern matching proves absence of flaws in those categories.

| Risk category | Where Semgrep helps | What must be added |
|---|---|---|
| SQL/command injection | Unsafe APIs, source→sink taint | DB driver/parameter binding, runtime behavior, CodeQL if needed |
| XSS | DOM/templating sinks, raw rendering | Context-specific escaping, browser execution, CSP |
| SSRF | Untrusted URLs→HTTP clients | DNS/redirect/egress/allowlist tests |
| Path traversal | Path assembly/file I/O sinks | Canonicalization, symlink/TOCTOU, storage API tests |
| Authorization/BOLA | Missing/weak guard patterns where modeled | Principal/owner/tenant policies, A/B API tests |
| Authentication/session | Configs/weak API usage | Runtime cookie/CSRF/login flows |
| Secrets | Secret-like constants/patterns where configured | Provenance, rotation, approved secret scanners |
| Vulnerable dependencies | Manifest usage/known packages if SCA enabled | SBOM, advisories, reachability/vendor fixes |
| IaC misconfiguration | DSL config keys/rules | Effective deployment configs, cloud posture reviews |
| Cryptography misuse | Hardcoded IVs/weak algorithm APIs | Threat models, proper protocols/keys |
| Business logic | Certain risky APIs/guards | Domain-specific integration/manual tests |

Semgrep excels at **code-level candidate findings**. Yet state-, tenant-, or workflow-dependent risks cannot be proven solely by pattern/rule packs. Compare flaw classes and evidence sources when bringing in CodeQL, ZAP, or manual tests.

## 19. CI/CD: Measuring "Scan Completion" Separately from "Coverage Completeness"

A Semgrep job can exit cleanly with **zero gate-breaking alerts** while files were skipped, rules disabled, or warnings emitted. Pipelines need **two evaluation dimensions**:

```text
Scanner execution:
  invocation completed, output parsed, tool/version recorded

Coverage completeness:
  required files/languages/rules/modes included,
  expected parser success, no critical skips,
  positive control detection capability verified
```

If either dimension fails, never report a full `SAST_PASS`.

### 19.1. CI Outcome Matrix

| Execution | Required coverage | Security findings | Verdict |
|---|---|---|---|
| PASS | COMPLETE | No blocking findings | `PASS_WITH_DECLARED_SCOPE` |
| PASS | COMPLETE | Verified blocking finding | `FAIL_SECURITY` |
| PASS | INCOMPLETE | 0 alerts | `INCONCLUSIVE_COVERAGE` |
| FAIL | UNKNOWN | No valid JSON | `SCAN_FAILED` |
| PASS | COMPLETE | Valid active exception | `PASS_WITH_APPROVED_EXCEPTIONS` (risk still exists) |
| PASS | NOT_APPLICABLE | No matching target sources | `NOT_APPLICABLE`, not "secure" |
| PASS | COMPLETE | Rule upgrade yields ambiguous shift | `REVIEW_REQUIRED` |

`PASS_WITH_DECLARED_SCOPE` never guarantees zero bugs; it states **the gate passed within the declared scope**.

### 19.2. Never Hide Parser Errors Under Suppressions

Semgrep `nosemgrep` comments or platform dismissals control **alert visibility**. They neither fix unparsed files nor discover unmodeled paths. Filing an owned/expiring exception does not turn a vulnerability into a verified fix.

### 19.3. PR Scans and Full-Scope Scans Complement Each Other

Depending on CI policy:

- PR scans optimize for fast feedback on changes.
- Scheduled full scans catch legacy findings and newly added rules repo-wide.
- Release candidate scans inspect exact artifact/source revisions, not changed files alone.
- Rule/version upgrades run fixture/FP/FN checks and compare deltas.
- When paths are renamed, stable logical finding IDs prevent false closures caused by shifting line numbers.

## 20. A Machine-Readable Coverage Contract

To guarantee critical risk paths are checked, declare **expected coverage** outside the tool engine:

```yaml
coverageContract:
  service: orders-api
  sourceRevision: abc1234
  scanner:
    product: Semgrep
    expectedVersion: pinned-by-ci
    engineMode: explicitly-recorded
    ruleSet: rules-v3

  requiredLanguages:
    - java
    - typescript
    - yaml

  requiredSourceRoots:
    - src/main/java
    - web/src
    - config

  requiredRuleFamilies:
    - java-sql-injection
    - java-unsafe-command-execution
    - typescript-dom-xss
    - spring-security-config

  requiredPaths:
    - "Controller request → Service → JDBC sink"
    - "Browser query data → DOM sink"

  requiredFixtureChecks:
    - cap-java-sqli-direct
    - cap-java-sqli-cross-file
    - cap-ts-dom-xss
    - cap-spring-security-configuration

  thresholds:
    criticalSourceSkips: 0
    criticalParserErrors: 0

  evidence:
    actualScanRunId: to-be-filled-from-ci
    scopeReadback: required
    ruleExecutionReadback: required
    fixtureResultReadback: required
```

This is a **custom-designed schema**, not native Semgrep YAML. `requiredPaths` express threat-model demands; if the active engine cannot satisfy `java-sqli-cross-file`, the gate must record a coverage gap or attach CodeQL/approved manual tests.

### 20.1. Never Trust Self-Declared Contracts from PR Authors

To stop a PR from changing `criticalSourceSkips: 999` or deleting `requiredRuleFamilies` to force green builds, store the baseline coverage contract in a protected policy repository with code-owner review, and verify directly against scan logs/outputs. Tool invocations must be pinned in trusted CI workflows.

### 20.2. Linking Contracts to Actual Evidence

```text
For each required item:
  expectedLanguage
  expectedFileGroup
  expectedRules
  expectedAnalyzerMode
  positiveFixtureExpectedDetection
  actualScanRunEvidence
  verdict: PASS / FAIL / INCONCLUSIVE / NOT_APPLICABLE
```

Instead of comparing raw file totals, verify **which exact files and paths** were covered; skipping 100 test files matters far less than skipping one authorization service.

## 21. How Much Can You Trust File and Rule Counts?

Example:

```text
Total repository files: 12,400
Semgrep output: "scanned 9,000 files"
Rules executed: 120
Alerts: 0
```

You cannot conclude 9,000/12,400 ≈ 73% represents **security coverage**, because:

- The 3,400 skipped files could be assets, `node_modules`, generated code, docs—or critical source.
- All 120 rules might target one language while skipping the main source language.
- Parser errors in a few security-critical files erase findings.
- Narrow pattern rules miss wrappers and alternate paths.
- CE vs. Pro modes trace dataflow differently.
- Full scans vs. diff scans cover different scopes.
- Runtime routes may come from configs outside source code.

Report **risk-path coverage** alongside raw counts:

| Layer | Example metric | Limitation |
|---|---|---|
| Files | Required files scanned / total required files | Discovery only |
| Parser | Required files parsed without critical errors | Does not prove semantics |
| Rules | Required rule IDs enabled and executed | Rules may be too narrow |
| Fixtures | Known unsafe/safe cases behave as expected | Covers only cases in corpus |
| Dataflow | Same-file/cross-file paths detected where required | Requires engine compatibility and models |
| Runtime | DAST/API tests hit expected routes/identities | SAST does not guarantee runtime behavior |

### 21.1. Quality Gates Should Tailor Criteria by Risk

For a payment service with `HTTP → repository.query`, cross-file fixture checks may be mandatory. For a static utility library with no HTTP entry points, that check is `NOT_APPLICABLE`. **Do not force every check onto every repo**, but record and review every applicability decision.

## 22. When to Add CodeQL, ZAP, or Other Techniques?

Semgrep excels at spotting suspicious APIs/structures, authoring custom rules, and running taint analysis within your real engine/mode boundaries. Yet **no single scanner proves an application is completely secure**. Pick complementary tools based on *unanswered questions*, not vendor names.

### 22.1. CodeQL as a Complementary SAST Layer

**CodeQL** provides queries, extracted databases, and dataflow/taint models tailored to configured languages and queries. It improves coverage on semantic paths current Semgrep rules miss. Yet CodeQL also depends on build/extraction, source/sink models, query coverage, and versions. **Never claim CodeQL automatically understands every cross-file path or reflection.**

| Risk path | Semgrep | CodeQL | Non-scanner verification |
|---|---|---|---|
| Java request→SQL in same method | Search/taint if rule fits | Java SQLi/dataflow query | Parameter binding & DB behavior tests |
| Java Controller→Service→Repository | Test interfile fixture on real engine | Suitable cross-method/dataflow query | Source→sink review & integration tests |
| TypeScript URL→DOM sink | Structural/taint if supported | JS/TS dataflow query | Browser DOM regressions |
| Spring role vs. object owner | Misconfig/policy patterns | Custom queries may assist | A/B same-role ownership API tests |
| Generated code | Scanned files only if included | Extracted source via valid build | Build artifact provenance |
| Custom wrappers | Custom rules/models | Custom libraries/queries/models | Positive/negative fixtures |

Two tools flagging the same source→sink rarely mean **two separate vulnerabilities**. Retain both observations, deduplicate by **logical finding/root cause**, and confirm via tests.

### 22.2. OWASP ZAP Complements at Runtime

**ZAP** observes HTTP/API/browser behavior of a **running application**, checking:

- Headers, cookies, redirects, error pages at the final ingress.
- Certain input-validation flaws when requests reach valid endpoints.
- Session/login/CSRF behavior when Context/auth is configured.
- API discovery/active scans within authorized scope.

Yet ZAP cannot deduce on its own that user A must not read B's private object. You need **A/B credentials, same role/tenant, ownership fixtures, and expected policies**. If ZAP hits only `/login` and reports 0 alerts, that is a **coverage gap**, not proof authorization is fixed.

### 22.3. Match Evidence Type to the Question

| Question | Strong evidence source |
|---|---|
| Does source call a dangerous API? | Semgrep structural rule + review |
| Does untrusted data reach a sink via helpers? | Semgrep taint/CodeQL + cross-file fixtures |
| Is an internal wrapper modeled properly? | Fixtures and source-to-sink review |
| Does an SQL fix still concatenate input? | Code diff + DB integration tests |
| Can User A read User B's object? | Authenticated A/B API/DAST tests |
| Does DOM input render as an HTML element? | Browser Playwright regressions |
| Are cookie headers set on final responses? | ZAP/browser through ingress |
| Did scanner emit 0 alerts because rules/files skipped? | Scan diagnostics, coverage manifest |

**Scope SAST/DAST conclusions strictly to each tool's evidence**, never forcing one tool to do everything.

## 23. Case Study: Spring Boot + TypeScript in One CI Pipeline

### 23.1. Hypothetical System Layout

```text
orders-service/
  src/main/java/.../OrderController.java
  src/main/java/.../OrderService.java
  src/main/java/.../OrderRepository.java
web/
  src/pages/Search.tsx
  src/utils/render.ts
config/
  application.yml
  ingress.yml
generated/
  openapi-client.ts
```

Mandatory security questions:

1. Does Java HTTP input reaching JDBC queries use bind parameters?
2. Which analyzer tier covers the Controller→Service→Repository flow?
3. Can TypeScript query inputs reaching DOM sinks create HTML nodes?
4. Do controller security controls enforce proper object/tenant authorization?
5. Are deployed ingress header/cookie policies configured properly?

### 23.2. Planning Table

| Scenario | Semgrep coverage to prove | Complement | Status pre-test |
|---|---|---|---|
| Direct Java SQLi | Java parser + source/sink rules + fixtures | JDBC unit/integration tests | NOT_TESTED |
| Cross-file SQLi | Same source/sink across classes | CodeQL + manual trace | NOT_TESTED |
| TSX DOM XSS | TSX parser + DOM sink rules | Browser render tests | NOT_TESTED |
| Object-policy BOLA | Code/config rules if available | A/B API tests | NOT_TESTED |
| Ingress headers | YAML/config rules | ZAP final responses | NOT_TESTED |
| Generated clients | Include/exclude and code ownership | Build/test coverage | NOT_TESTED |

If CI runs Java rules only, report `Java checks evaluated`—never `TSX XSS verified` or `BOLA safe`.

### 23.3. Comparing Before and After Scanner Upgrades

An engine or rule upgrade can:

- Catch a previously missed path.
- Introduce false positives from wider patterns.
- Shift finding fingerprints or line numbers without code edits.
- Stop matching due to parser changes, disabled rules, or ignores.
- Alter report/import formats causing missing dashboard alerts.

Run the **identical labeled corpus** before and after, and compare effective configurations. "Fewer alerts" does not automatically mean reduced risk.

## 24. Sample Per-Run Capability Report

A sound report states **what was tested, what is missing, why, and who owns it**.

```yaml
assessment:
  service: orders-api
  commit: abc1234
  scanRunId: semgrep-427
  tool: Semgrep
  toolVersion: pinned-version-from-ci
  engine: record-effective-mode-from-run
  rulePack: sast-v3
  scanType: full-declared-source-scope

requiredCoverage:
  languages: [java, typescript, yaml]
  roots:
    - src/main/java
    - web/src
    - config
  criticalParserErrors: 0
  criticalFileSkips: 0
  rulesEnabled: verified-by-ci

fixtures:
  javaDirectSqlTaint:
    expected: DETECT
    observed: DETECT
  javaControllerToRepository:
    expected: DETECT
    observed: NOT_DETECTED
    verdict: COVERAGE_GAP
  tsDomUnsafeSink:
    expected: DETECT
    observed: DETECT
  tsSafeTextContent:
    expected: NO_DETECT
    observed: NO_DETECT

observations:
  rawAlerts: 3
  confirmedLogicalFindings: 1
  reviewedFalsePositives: 1

gate:
  execution: COMPLETED
  coverage: INCOMPLETE
  verdict: INCONCLUSIVE_COVERAGE
  action: "Add cross-file analysis or approved compensating tests"
```

**All figures are illustrative, not real scan outputs.** Fields like `criticalFileSkips`, `engine`, and `rulesEnabled` must come from trusted tool logs, scan configs, and artifacts. Never let PR authors write `COVERAGE_COMPLETE` in YAML to bypass gates.

### 24.1. "Zero Parse Errors" Can Still Lack Semantic Capability

```text
Java source parsing: PASS
Framework source model: UNKNOWN
Cross-file propagation: FAILED on required fixture
SQLi risk-path verification: INCONCLUSIVE
```

Parsing syntax cleanly does not prove the tool understands `@RequestParam` dataflow across controllers and repositories.

### 24.2. Stable Finding Identity

When code moves, line numbers or native fingerprints shift; never auto-mark "finding fixed." Track logical issues by service, function, source/sink, asset, and root cause; flag ambiguous mappings for review. Semgrep and CodeQL alerts pointing to the same risk path remain two raw observations linked to one logical issue.

## 25. Sample Quality Gate: Scanner Execution Alone Is Insufficient

This pseudocode is **illustrative organizational logic**, not a Semgrep API or ready-to-run CI script.

```javascript
function evaluateSastGate(state) {
  if (!state.scanCompleted ||
      !state.reportParsed ||
      state.scannerErrors > 0) {
    return "SCAN_FAILED";
  }

  if (!state.commitMatchesExpected) {
    return "WRONG_SOURCE";
  }

  if (!state.requiredLanguagesCovered ||
      !state.criticalSourceFilesIncluded ||
      !state.requiredRulesEnabled ||
      state.criticalParserErrors > 0 ||
      state.criticalSkippedFiles > 0) {
    return "INCONCLUSIVE_COVERAGE";
  }

  if (!state.requiredCapabilityFixturesPassed) {
    return "INCONCLUSIVE_COVERAGE";
  }

  if (state.confirmedBlockingFindings > 0) {
    return "FAIL_SECURITY";
  }

  if (state.activeRiskExceptions > 0) {
    return state.allExceptionsApprovedAndValid
      ? "PASS_WITH_APPROVED_EXCEPTIONS"
      : "FAIL_POLICY";
  }

  return "PASS_WITH_DECLARED_SCOPE";
}
```

### 25.1. Assumptions That Must Not Be Hidden

- `requiredCapabilityFixturesPassed` must reflect fixtures matching exact languages, modes, rules, and source–sinks.
- A parse error in docs differs from a parse error in an auth controller; classify critical scope via policy.
- `confirmedBlockingFindings` differs from raw alert counts; triage and evidence are required.
- `nosemgrep` suppressions do not automatically equal approved exceptions.
- If CodeQL, ZAP, or manual review is required for a risk path, enforce an **aggregated gate** beyond Semgrep alone.
- `PASS` applies strictly within the **declared scope**, never guaranteeing zero vulnerabilities system-wide.

## 26. CI/CD Integration Workflow

```mermaid
flowchart TD
    A["PR / release candidate"] --> B["Inventory languages, source roots and risk paths"]
    B --> C["Pin Semgrep version, engine, rules"]
    C --> D["Run scan and retain diagnostics"]
    D --> E["Validate file/parser/rule coverage"]
    E --> F["Verify capability fixtures"]
    F --> G["Map raw results to logical findings"]
    G --> H["Triage false positive / accepted risk / open finding"]
    H --> I{"All mandatory coverage complete?"}
    I -->|"No"| J["INCONCLUSIVE_COVERAGE\nadd test/tool or fix scan"]
    I -->|"Yes"| K{"Blocking finding?"}
    K -->|"Yes"| L["FAIL_SECURITY"]
    K -->|"No"| M["PASS within declared scope"]
    J --> N["Evidence and CI decision"]
    L --> N
    M --> N
```

### 26.1. Single-Run Execution Checklist

1. Check out the exact commit/branch and record the source revision.
2. Run approved Semgrep CLI image/version, engine mode, and rule pack.
3. Log exact command and policy: full scan vs. PR/diff scan.
4. Inspect file discovery, `.semgrepignore`, and rule-specific includes/excludes.
5. Inspect errors, warnings, parser failures, and resource timeouts.
6. Confirm rule applicability across languages and source roots.
7. Run positive/negative fixtures for critical risk paths.
8. Triage raw alerts into logical findings; preserve source/sink evidence.
9. Record every FP, accepted risk, and suppression with owner and review date.
10. Add CodeQL, manual review, or API/DAST tests where mandatory capabilities lack coverage.
11. Surface `INCONCLUSIVE` on dashboards/CI whenever checks are incomplete.
12. Protect raw reports, SARIF, and source data per access and retention policies.

### 26.2. Metadata to Collect

```text
Scanner:
  tool version, edition/engine identification
  command and effective config
  rule ids, rule-pack version and languages
  scanned/skipped files and skip reasons
  parser diagnostics by source language
  suppression events and raw findings

CI:
  repository and commit
  branch trust level / runner type
  fixture test results and coverage contract
  raw artifact reference and retention
  logical findings, reviewer and verdict
```

For metadata the tool does not report, record `NOT_REPORTED` rather than guessing or inventing "files analyzed" counts.

## 27. Misleading Conclusions and How to Fix Them

### Scenario A — Java Parses Cleanly, Yet Interfile SQLi Stays Silent

A bug spans Controller→Service→Repository, while the rule checks direct calls only. **Action:** inspect source/sink models, engine/mode, cross-file fixtures, and exclusions; add CodeQL/manual traces. Conclude `COVERAGE_GAP`, not `FIXED`.

### Scenario B — Python Rule Looks for Flask Sources, Project Uses FastAPI

`request.args.get(...)` misses `req.query_params.get(...)`. **Action:** update source rules and fixtures—never claim "Python parser unsupported."

### Scenario C — TypeScript Uses `node[key]`

Rule `node.innerHTML` misses dynamic property writes. **Action:** inspect value/source analysis and browser behavior, especially when `key` can hold `innerHTML`.

### Scenario D — `eval("2+2")` Triggers an Alert

A structural policy banning all `eval` matches properly. A finding claiming "user-tainted input" is wrong. **Action:** verify the rule's stated claim and inspect source evidence before marking FP.

### Scenario E — ZAP 0 Alerts Because Login Failed

DAST touched only `/login`. **Action:** verify ZAP Context, user sessions, routes, and positive controls; never refute SAST with 0 alerts.

### Scenario F — CodeQL Flags SQLi While Semgrep Stays Silent

**Action:** review the CodeQL trace, verify root cause and Semgrep coverage; never dismiss the other tool over disagreement.

### Scenario G — Semgrep Alerts Drop After Adding `.semgrepignore`

**Action:** diff file/scan scopes, restore security-critical paths, and triage exceptions. Dropping alert counts is not remediation.

### Scenario H — Pro Engine Enabled, Yet Reflective Path Still Misses

**Action:** run language/framework fixtures and document dynamic-dispatch/reflection limits; never assume "Pro = all interfile flows."

### Scenario I — CI Shows 2 New Findings Instead of 10 Raw Alerts

**Action:** separate PR new-only gating from full-scope findings; never call the 8 older alerts "fixed."

### Scenario J — Semgrep and CodeQL Flag the Same Sink

**Action:** map to one logical finding, keep both scan observations, and assign one owner/fix for the root cause—never double-count vulnerabilities.

### Scenario K — Code Uses Prepared Statements Yet Pattern Still Alerts

**Action:** review query semantics, integration tests, and sanitizer/parameter binding; likely an FP of the active rule, though never disable all SQLi checks.

### Scenario L — Rule Upgrade Emits 20 New Alerts on Unchanged Code

**Action:** separate newly detected from newly introduced issues, compare versions and fixture TP/FP/FN, and avoid blaming the PR wrongly.

## 28. Practice Exercises

### Exercise 1 — Separating Syntax Support from Detection

Semgrep parses 200 Java files and 50 TypeScript files. The ruleset contains only 5 Java rules. Can full TS SAST coverage be reported?

**Guidance:** No. Rule applicability and capability tests for TS are missing.

### Exercise 2 — Search vs. Taint

Rule `pattern: eval(...)` alerts on both constants and request inputs. Rewrite the structural rule's accurate claim and propose a source–sink rule.

### Exercise 3 — Flask vs. FastAPI

A Flask source rule misses FastAPI. Is this a missing parser or a framework source-model gap? Which evidence should be checked?

### Exercise 4 — Interprocedural / Interfile

A/B same-function fixtures match; C/D cross-function/cross-file miss. Record `PARTIALLY_VERIFIED` and design complementary controls.

### Exercise 5 — Dynamic JavaScript

`node[key] = value` can behave like `node.innerHTML`. Why do literal structural patterns miss it? Choose another verification check.

### Exercise 6 — Spring Security / BOLA

A controller enforces `hasRole('VIEWER')`, yet user A reads B's private object. Why are static role checks insufficient? Design same-role same-tenant A/B tests.

### Exercise 7 — Generic Template Scanning

A generic scan on templates misses XSS inside a JS-string context. Explain why regex cannot prove context-aware escaping.

### Exercise 8 — Parser Failure

`SecurityConfig.java` hits a parse error; the job exits 0 with 0 alerts. What is the right verdict and fix?

### Exercise 9 — Suppression

A developer adds `nosemgrep` and excludes `src/security/**`. Distinguish suppression, coverage change, and remediation.

### Exercise 10 — Different Engines/Modes

Two runs share a ruleset yet use different engines; only one catches the interfile fixture. What metadata is needed for a fair comparison?

### Exercise 11 — PR Baseline

A local full scan shows 10 findings; CI PR shows 2 new findings. Were the 8 older findings fixed?

### Exercise 12 — Coverage Contract

Draft a matrix covering Java direct SQLi, Java cross-file SQLi, and TS DOM XSS with safe/unsafe fixtures, expected verdicts, and owners.

### Exercise 13 — ZAP Hits Only Login

ZAP shows 0 alerts due to lost auth; Semgrep also missed BOLA. What can be concluded? What API tests are required?

### Exercise 14 — Deduplication

CodeQL and Semgrep flag the same JDBC sink. Merge into one logical finding while preserving both raw observations with rule IDs/versions.

### Exercise 15 — Rule-Pack Upgrade

Code is unchanged, yet alerts jump from 5 to 20. Separate newly detected, newly introduced, false positives, and scope changes.

### Exercise 16 — Practical Gate

Write pseudocode returning `INCONCLUSIVE_COVERAGE` when the parser skips critical source even if findings equal 0. Add a positive-fixture check.

### Exercise 17 — Two Ways to Report

Write one wrong statement ("0 Semgrep alerts = secure app") and one accurate conclusion stating scope, version, rules, mode, and limitations.

### Exercise 18 — Multi-Tool Plan

For Spring + React, allocate Semgrep, CodeQL, and ZAP/Playwright across SQLi, DOM XSS, BOLA, and runtime headers. Note each tool's duties and residual gaps.

## 29. Semgrep Limitation Evaluation Checklist

- [ ] Identified actual repository languages, frameworks, and source roots.
- [ ] Recorded scanner CLI/version, edition/engine, and effective mode.
- [ ] Listed ruleset/rule IDs and the exact languages they target.
- [ ] Never equated parsing support with sufficient rule/framework/dataflow coverage.
- [ ] Verified `.semgrepignore`, path includes/excludes, and skipped files.
- [ ] Prevented parser errors on critical files from hiding behind clean exit codes.
- [ ] Distinguished structural search, taint, `generic`, and `regex`.
- [ ] Never reported `generic`/`regex` as semantic AST/dataflow analysis.
- [ ] Matched taint sources/sinks/sanitizers to real frameworks/APIs.
- [ ] Included direct source–sink and same-function propagation fixtures.
- [ ] Included cross-function/interfile fixtures where risks require them.
- [ ] Verified unsafe positive fixtures trigger expected observations.
- [ ] Verified safe negative fixtures do not trigger false rule claims.
- [ ] Never assumed Pro automatically resolves all dynamic dispatch/reflection.
- [ ] Established coverage plans for Java/Spring controller–service–repository paths.
- [ ] Covered TS/JSX/DOM sinks and browser contexts with matching tests.
- [ ] Aligned Python framework sources with Flask/FastAPI/Django use cases.
- [ ] Evaluated templates, embedded SQL, YAML/IaC, generated, and vendor code.
- [ ] Separated source-code parsing from runtime authorization.
- [ ] Clearly distinguished full-scope scans from PR/diff scans.
- [ ] Ran golden corpus regressions before altering gates on rule/engine upgrades.
- [ ] Kept raw alerts, logical findings, accepted risks, and suppressions distinct.
- [ ] Documented rationale, reviewer, and evidence for every false positive.
- [ ] Assigned owners and compensating controls for false negatives / capability gaps.
- [ ] Never treated `nosemgrep`, disabled rules, or file excludes as verified fixes.
- [ ] Prevented finding IDs from drifting across line or rule-ID shifts.
- [ ] Configured CI gates to fail/inconclusive when required parsers/rules/modes are missing.
- [ ] Applied CodeQL per risk path where additional semantic evidence is needed.
- [ ] Applied ZAP/API/browser tests for deployed behavior, roles, and tenants.
- [ ] Kept raw source, secrets, and tokens out of reports beyond policy bounds.
- [ ] Recorded commit/version/scope and known limitations on every scan.
- [ ] Never called "0 alerts" equivalent to "zero remaining vulnerabilities."

**Conclusion:** The critical question when deploying Semgrep is not merely **"does the tool support Java, TypeScript, or Python?"**, but **"given the active language, rules, and mode, which risk paths can the tool prove and which does it miss?"**. Search rules inspect structure; taint rules need accurate source–sink and propagation models; `generic`/`regex` cannot substitute for AST semantics; and interprocedural/interfile reach must be verified **on your exact engine and version**. A "0 findings" run lacking mandatory sources or flows is **INCONCLUSIVE_COVERAGE**, never proof of safety. Pairing Semgrep with CodeQL, ZAP, and regression tests helps CI/CD detect issues accurately, triage false positives rigorously, and avoid mistaking scanner silence for fixed vulnerabilities.

## References

- [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, engines, rules, languages, and integration workflows.
- [Semgrep Rule Syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — structural patterns, metavariables, and rule configuration.
- [Semgrep Taint Mode](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode) — sources, sinks, sanitizers, and dataflow.
- [Semgrep Supported Languages](https://semgrep.dev/docs/supported-languages) — verifying language, parser, and feature support per version.
- [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference) — scan flags and CI workflows.
- [CodeQL Documentation](https://codeql.github.com/docs/) — queries, databases, semantics, and taint analysis.
- [CodeQL Data Flow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — sources, sinks, and propagation in static analysis.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — runtime testing, evidence, and scope.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — DAST, Contexts, authentication, and scan results.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — verifying BOLA/BOPLA/BFLA on APIs.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — parameter binding and SQL injection prevention.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — output encoding and safe DOM sinks.
- [OASIS SARIF v2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — JSON reporting, locations, and traces.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — vulnerability verification and SDLC security practices.
