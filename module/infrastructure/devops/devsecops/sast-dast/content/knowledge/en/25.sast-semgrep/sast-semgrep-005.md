# Modeling Data Sources and Dangerous Sinks with Taint Rules

A meaningful security alert does not merely say that source code calls **subprocess.run**, **executeQuery**, or **innerHTML**. The core question is whether **an untrusted value can travel from where it enters, through variables and transformations, to a location that might interpret data as commands, queries, HTML, or network destinations**. That is the problem of **taint analysis** (dataflow analysis tracking trust levels).

In the **SAST with Semgrep** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson teaches how to write and evaluate **taint rules** modeling **sources**, **propagation**, **sanitizers/barriers**, and **sinks**. Per the module's goals, learners also distinguish **SAST from DAST**, read and verify findings, recognize false positives/false negatives, and combine **Semgrep, CodeQL, and ZAP** in CI/CD.

**After completing this lesson, you can:**

- Explain the difference between a pattern finding a dangerous call and a **source-to-sink taint flow**.
- Write **mode: taint** rules with **pattern-sources** and **pattern-sinks**; scope sources/sinks using **exact** and **focus-metavariable**.
- Distinguish **untrusted** values from values that can genuinely alter SQL, shell commands, HTML, URLs, or template directives.
- Use **pattern-sanitizers** responsibly without declaring arbitrary validation functions as sanitizers; understand **by-side-effect** limits.
- Recognize when **custom propagators, taint labels, interprocedural/interfile analysis**, and version/engine-dependent features are needed.
- Build **rule test** suites with positive/negative fixtures, run YAML/rule checks, and read **taint traces**.
- Deploy rules into pipelines with **scanner health, triage, suppression, coverage, and retesting**.
- Know how to pair **CodeQL** for dataflow cross-checking and **ZAP/integration tests** to verify runtime behavior in authorized environments.

> **Safety scope:** Every example uses synthetic apps/values in a lab or authorized source. Never attempt exploitation on production, and never expose secrets/PII in findings or CI artifacts. SAST rules produce **signals requiring verification**; an alert does not automatically prove an exploitable vulnerability. This document compiles instructional knowledge and examples only—**it does not execute Semgrep, Docker, Java, or ZAP**.

## 1. Why Use Taint Analysis Instead of Just Finding Dangerous Functions?

A **search-mode** rule can flag every call to **eval(...)**, **Runtime.exec(...)**, or **Statement.executeQuery(...)**. Yet not every call is exploitable:

~~~python
import subprocess

# Command structure fixed by application; arguments remain data.
subprocess.run(["grep", "--", "literal", "fixture.txt"], check=True)

# Dangerous shell interpretation if name is untrusted.
cmd = "grep -- " + user_input()
subprocess.run(cmd, shell=True)
~~~

In the first case, the application passes an argument list without a shell. In the second case, user-supplied text can become part of the shell command line because of **shell=True**. A rule flagging all `subprocess.run` calls creates heavy noise; a rule matching only a variable named **cmd** misses other variable names. We need to model **data propagation and sink context**.

### 1.1. Source, Propagation, and Sink Diagram

~~~mermaid
flowchart LR
    A["HTTP parameter / file / queue"] --> B["Source: untrusted"]
    B --> C["Assignment / concatenation / helper"]
    C --> D{"Correct context-specific protection?"}
    D -- "No" --> E["Dangerous sink"]
    D -- "Yes" --> F["Safer data use"]
    E --> G["Taint finding needing verification"]
~~~

**Taint** means that under the rule's model, data has an untrusted origin or sensitive class requiring tracking. **Tainted does not automatically mean malicious**, and **no taint finding does not automatically mean safe**.

### 1.2. How Taint Analysis Differs from General Dataflow

| Concept | Role | Example |
|---|---|---|
| **Dataflow** | Relationships of values created/passed through a program | `x = request.args.get("q"); y = x` |
| **Taint analysis** | Dataflow combined with trust/provenance labels and sink policy | untrusted `q` → shell command |
| **Source** | Where tracked data originates or enters | `request.args.get("q")` |
| **Propagation** | Transferring taint from expressions to derived values | `formatted = "prefix" + q` |
| **Sanitizer** | Neutralizing/removing risk **for that specific context** | HTML-text encoder for an HTML-text sink |
| **Sink** | Location requiring a security precondition before using data | `subprocess.run(cmd, shell=True)` |
| **Barrier/guard** | Condition blocking paths or constraining values | Return early if not in allowlist |
| **Finding** | Source→sink path per the analysis model | Rule ID + code location + trace |

One source **can** reach many sinks; one sink **can** receive from many sources. A tool may display only **one representative taint trace**, so triage must inspect remaining paths. Per current Semgrep documentation, taint results include traces and deduplicate multiple flows reaching the same sink.

## 2. Design the Threat Model Before Writing YAML

Do not start with Semgrep syntax before answering:

1. **What flaw are we worried about?** SQLi, command injection, XSS, SSRF, unsafe deserialization, path traversal, or secret leakage?
2. **Where does untrusted data come from?** HTTP query/body/header/cookie, upload filename, message queue, tenant-entered DB field, webhook, CSV?
3. **Which layers does it cross?** Controller, service, helper, serializer, object fields, maps/collections, repository?
4. **Which sink is truly dangerous?** Which argument position; `shell=True` vs. argument lists; raw SQL string vs. prepared bound value?
5. **What protection fits?** Parameter binding, allowlists, context-specific output encoding, URL policies, fixed command argument vectors?
6. **In what scope must the rule run?** Language/framework, module, codebase, engine, runtime build?
7. **What outputs are right vs. wrong?** Positive and negative fixtures with independent review keys.

### 2.1. Sources and Sinks by Application Layer

| Weakness to detect | Common sources | Sinks worth checking | Must NOT automatically treat as sanitizers |
|---|---|---|---|
| SQL injection | HTTP query/body, CSV, persisted user data | Raw SQL execution, dynamic JPQL/HQL | Generic regex validation, replacing single quotes |
| Command injection | Form fields, job payloads, imports | Shell interpreters, command strings with `shell=True` | `trim`, `lower`, simple quoting |
| XSS | User-entered request/DB content | Unencoded HTML/JS/DOM rendering | SQL parameter binding, wrong-context HTML encoders |
| SSRF | User-controlled URLs/paths/headers | HTTP clients/fetch/connect | Hostname regex, initial URL check while following redirects |
| Path traversal | Filenames, path segments | File open/write/delete | Stripping `"../"` naively |
| Unsafe deserialization | Cookies, uploads, queue payloads | Deserializers executing arbitrary objects | Base64 decode, superficial JSON parsing |
| Log injection | HTTP headers, query params | Unstructured log lines | SQL parameterization |
| Sensitive data leak | Secrets/PII from DB/configs | Public logs/responses/third-party sinks | Checking input validity alone |

**A source does not have to be HTTP.** When a DB/queue stores user-provided text, a worker reading it later to construct raw SQL still faces **second-order SQLi**.

### 2.2. Asset Scope and Environment

A source→sink path in a test helper might not ship in production builds. Conversely, production code might sit behind firewall routes whose exploitability depends on config. Rules are only one static analysis layer; **triage must record source commit, deploy version, guards, roles, tenants, and assets**.

## 3. Basic Structure of a Semgrep Taint Rule

A Semgrep rule lives in YAML with these core fields:

~~~yaml
rules:
  - id: demo-python-command-taint
    languages: [python]
    severity: WARNING
    mode: taint
    message: >
      Review untrusted input reaching a shell command.
      Prefer a fixed argument list without shell=True.
    pattern-sources:
      - pattern: user_input(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: subprocess.run($CMD, shell=True)
          - focus-metavariable: $CMD
~~~

**Explanation:**

- **rules:** list of one or more rules.
- **id:** stable identifier linking findings, tests, dashboards, and suppressions; this ID is synthetic.
- **languages:** source language parser, here Python.
- **severity:** initial triage signal set by the rule; **does not** prove exploitability.
- **mode: taint:** instructs Semgrep to track data from sources to sinks.
- **pattern-sources:** expressions treated as origins of tracked data.
- **pattern-sinks:** expressions or arguments where reaching taint triggers an alert.
- **focus-metavariable:** here narrows the **sink to the command string argument**, avoiding flagging other arguments of `subprocess.run`.

This is a **narrowly scoped instructional rule**, not executed during authoring. Before using it on real repos, check parser/version support, add variants (`subprocess.Popen`, `os.system`, wrappers), and run rule tests. Examples using **user_input(...)** represent a synthetic lab API, not a source Semgrep automatically recognizes across arbitrary apps.

### 3.1. Pattern Groups

| YAML key | Purpose | Required in typical rule? |
|---|---|---|
| **pattern-sources** | Defines data marked tainted | Yes |
| **pattern-sinks** | Defines risky operations to flag/review | Needed for source→danger rules |
| **pattern-sanitizers** | Models neutralizing data safely for context | Optional |
| **pattern-propagators** | Models custom taint transfer beyond default propagation | Optional; check engine/edition |
| **options** | Tunes sensitivity, behavior, interfile when supported | Optional |
| **metadata** | CWE, category, references, confidence/rule ownership | Recommended for production rules |

Per Semgrep docs, pattern groups support operators like **pattern, patterns, pattern-either, pattern-regex**, and appropriate matching scopes. Never assume every version/edition supports all **advanced/pro features**.

### 3.2. Taint Rules Are Not Always the Best Choice

| Situation | Appropriate technique |
|---|---|
| Banning weak hash algorithms | Simple search rule |
| Hardcoded `debug=true` | Search mode |
| HTTP input flowing across variables into shell | Taint mode |
| Responses missing HSTS at runtime | ZAP DAST or header integration tests |
| User A reading object B without authorization | A/B authorization integration tests, supplementing SAST |
| Secrets in commit history | Secret scanning / SCM history checks |
| Dependency CVEs | SCA/lockfiles/SBOM and applicability checks |
| SSRF blocked by runtime egress proxy | Combine SAST + runtime network tests |

Never force taint rules to prove properties where source code lacks sufficient evidence—especially **business authorization** and **runtime gateway policies**.

## 4. First Rule Step by Step: Python Source to Shell Sink

Suppose a lab app defines **user_input()** reading untrusted data, and a sink executing shell commands with **shell=True**.

~~~python
import subprocess

def user_input():
    return "fixture-value"

def vulnerable():
    raw = user_input()
    command = "grep -- " + raw
    # Candidate: untrusted command string interpreted by shell.
    subprocess.run(command, shell=True, check=True)
~~~

**Security view:** The shell parses command-string syntax. Depending on inputs, resources, and process privileges, **command injection** is possible. You do not need destructive inputs to test the rule; static fixture testing suffices for SAST.

### 4.1. Analysis Sequence

~~~text
user_input()       -> SOURCE
raw                -> tainted variable
"grep -- " + raw   -> tainted concatenation
command            -> tainted assignment
subprocess.run(...) with shell=True, command argument
                   -> SINK
finding             -> source-to-sink taint path
~~~

If one branch replaces `command` with a fixed literal, the rule checks whether **any tainted path still reaches the sink**. Switching to **subprocess.run(["grep", "--", raw, "fixture.txt"], check=True)** with **shell=False** avoids shell command-string injection via this sink, though option injection and binary/path permissions still warrant separate review.

### 4.2. Positive and Negative Controls

~~~python
import subprocess

def user_input():
    return "fixture"

def positive_case():
    data = user_input()
    command = "grep -- " + data
    # ruleid: demo-python-command-taint
    subprocess.run(command, shell=True)

def negative_case():
    data = user_input()
    # ok: demo-python-command-taint
    subprocess.run(["grep", "--", data, "fixture.txt"], check=True)

def constant_shell_command():
    # ok: demo-python-command-taint
    subprocess.run("echo fixed", shell=True)
~~~

**Note:** A constant shell command still deserves policy and runtime-permission review, yet is not a source→shell flow from **user_input(...)**. Here **ok** only means this rule should stay silent—**not a whole-program safety certificate**.

### 4.3. Rules Do Not Automatically Know Every Input Function

If input enters via **flask.request.args.get("q")** or **request.get_json()**, a rule using synthetic **user_input(...)** misses it. Expand to match actual frameworks and sources needed. For example:

~~~yaml
pattern-sources:
  - pattern-either:
      - pattern: request.args.get(...)
      - pattern: request.form.get(...)
      - pattern: request.headers.get(...)
    exact: true
~~~

This example assumes **request** is imported and used per Flask's API, without modeling aliases or custom wrappers. Every rule must be tested against actual sources in the codebase.

## 5. Metavariables and Pattern Syntax in Taint Rules

Semgrep **metavariables** begin with **$**, such as **$CMD**, **$SOURCE**, **$SQL**, **$URL**. Ellipsis **...** represents variable code/argument spans per language grammar.

~~~yaml
pattern-sinks:
  - patterns:
      - pattern: subprocess.run($CMD, shell=True)
      - focus-metavariable: $CMD
~~~

This means:

- Find calls to **subprocess.run** matching the command argument and `shell=True`.
- Bind the command expression to **$CMD**.
- Restrict the sink to **$CMD** so taint in unrelated arguments does not trigger spurious alerts.
- If functions are aliased, keyword args reordered, or wrapped, add patterns and tests.

### 5.1. Metavariable Scope Differs Between Sources and Sinks

Per Semgrep docs, **metavariables sharing a name across `pattern-sources` and `pattern-sinks` are not automatically unified**. The taint engine connects values via dataflow, **not by matching `$X` names between two patterns**. Option **taint_unify_mvars** exists for rare syntactic constraints, yet should usually be avoided since it drops flows whose variables were renamed.

### 5.2. Pinpointing the Exact Sink Argument

Example:

~~~python
report(value, audit_metadata)
~~~

If only **value** is dangerous:

~~~yaml
pattern-sinks:
  - patterns:
      - pattern: report($VALUE, ...)
      - focus-metavariable: $VALUE
~~~

This is a generic shape. For real APIs, verify overloads/signatures and identify **which argument is actually the sensitive sink** rather than guessing.

### 5.3. `pattern-inside` and Context

You can scope inside controllers, annotations, imports, or classes using **pattern-inside** combined with **pattern**. Overly broad `pattern-inside` can mark every variable in a class as a source; overly narrow `pattern-inside` misses helpers. Test both positive and negative fixtures, especially when combining **focus-metavariable** with formal parameters.

## 6. Exact Matching: Avoiding Over-Tainting or Over-Sanitizing

Defaults per current documentation:

- **pattern-sources** defaults to **exact: false** if omitted.
- **pattern-sanitizers** defaults to **exact: false** if omitted.
- **pattern-sinks** defaults to **exact: true** if omitted.

This difference directly affects false positives and false negatives.

### 6.1. Exact Sources

~~~yaml
pattern-sources:
  - pattern: user_input(...)
    exact: true
~~~

With **exact: true**, only the expression matching the source gets tainted, rather than tainting subexpressions inside the source call. If a source is broad, e.g., **source(sink(x))**, non-exact defaults can treat **x** itself as a source even when `x` carries no untrusted data.

### 6.2. Exact Sanitizers

~~~yaml
pattern-sanitizers:
  - pattern: escape_html_text(...)
    exact: true
~~~

Only the return value of the call counts as sanitized in an **HTML text context** rule. Subexpressions passed inside the escape call must remain untrusted if reused in another sink. Set **exact** explicitly when clarity matters so rules don't rely on shifting defaults.

### 6.3. Sinks and Missing Nested Subexpressions

When a sink matches **sink(...)**, exact sink defaults do not necessarily treat every nested subexpression as a sink. This curbs noise, though rare cases exist where tainted control flow sits inside an expression the sink should inspect. **exact: false** widens sink matching; enable it only when the threat model demands it.

**Practical rule:** Start with **exact: true** for well-understood sources/sanitizers; use **focus-metavariable** to pinpoint sink arguments; write negative fixtures for nested calls to catch overmatching.

## 7. Data Propagation: Assignments, Operators, and Calls

A taint rule does not merely look for source and sink on one line. It tracks **propagation steps per the engine and language capabilities**.

~~~python
def process():
    raw = user_input()
    cleaned_looking = raw.strip()
    prefix = "report: "
    command = prefix + cleaned_looking
    subprocess.run(command, shell=True)
~~~

**strip()** trims leading/trailing whitespace without making shell text safe. Hence, under a command-injection threat model, **cleaned_looking stays tainted**; concatenation and assignment carry taint to the sink.

### 7.1. Taint Across Control Flow

~~~python
def handle(mode):
    value = user_input()
    if mode == "normal":
        text = value
    else:
        text = "fixed"
    subprocess.run(text, shell=True)
~~~

A feasible path carries **value** to the sink when `mode == "normal"`. Static engines may report this without executing runtime paths; verify reachability and actual APIs. With a branch guard:

~~~python
def handle_safe(allowed):
    candidate = user_input()
    if candidate not in allowed:
        return
    # The outcome depends on what "allowed" contains and who controls it.
    subprocess.run(candidate, shell=True)
~~~

**Do not automatically call this safe**: a user-supplied allowlist or a list holding shell fragments does not neutralize risk. Only when every entry is an application-owned literal command with no user input in the structure is there basis for protection. A rule omitting guards causes false positives; modeling guards too loosely causes false negatives.

### 7.2. Opaque Functions

When Semgrep CE cannot inspect inside a function call body, it may treat the call as **opaque**, assuming output depends on inputs. This helps prevent misses:

~~~python
raw = user_input()
derived = custom_helper(raw)
subprocess.run(derived, shell=True)
~~~

Yet if **custom_helper** reliably returns a safe value via verified logic, the rule may emit noise. Option **taint_assume_safe_functions: true** curbs these FPs, at the risk of **severe false negatives** when real helpers still propagate input. Never enable it rule-wide to silence alerts without testing negative and positive fixtures first.

### 7.3. Dataflow Through Collections

~~~python
items = []
value = user_input()
items.append(value)
text = items.pop()
subprocess.run(text, shell=True)
~~~

Semgrep may need specific knowledge of **append/pop** to know taint in `value` flows into `items` and back out on `pop()`. Never assume basic engines model every collection/framework API automatically. Add custom propagators when implicit propagation falls short, provided the engine supports them.

### 7.4. Field Sensitivity and Aliasing

An object can hold fields with different trust levels:

~~~python
obj.publicTitle = user_input()
obj.internalCode = "fixed"
~~~

Per documentation, Semgrep has **basic field sensitivity**: it can track **obj.publicTitle** without automatically tainting every other field. However, the taint engine **tracks variables rather than modeling full in-memory object aliasing**. For cloning, reflection, serialization, or framework callbacks, test behavior on real fixtures and document limitations.

## 8. Sanitizers: Protect the Exact **Sink Context**, Not a Generic "Clean Input" Label

A sanitizer is meaningful only when it **genuinely eliminates syntax/destination manipulation risk at the target sink**. Lowercasing strings, trimming whitespace, JSON-escaping, or base64-encoding does not neutralize SQLi, SSRF, or command injection.

### 8.1. HTML Text Example

Suppose **escape_html_text()** is verified to encode safely for HTML text nodes, not arbitrary HTML strings:

~~~yaml
rules:
  - id: demo-unsafe-html-text
    languages: [python]
    severity: WARNING
    mode: taint
    message: Review untrusted value in HTML text output.
    pattern-sources:
      - pattern: user_input(...)
        exact: true
    pattern-sanitizers:
      - pattern: escape_html_text(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: html_text_output($HTML)
          - focus-metavariable: $HTML
~~~

~~~python
raw = user_input()

# ruleid: demo-unsafe-html-text
html_text_output(raw)

# ok: demo-unsafe-html-text
html_text_output(escape_html_text(raw))

# Not necessarily safe in JavaScript, URL, CSS, or attribute contexts.
javascript_output(escape_html_text(raw))
~~~

**Note:** **escape_html_text** and **html_text_output** are synthetic lab APIs. Real rules must target real framework/output APIs. Never register **escape_html_text** as a sanitizer for JavaScript, CSS, URL, or HTML attribute contexts without proof of compatibility.

### 8.2. SQL Parameter Binding Is Not "Input Escaping"

~~~java
// Vulnerable SQL construction:
String sql = "SELECT id FROM orders WHERE code = '" + code + "'";
statement.executeQuery(sql);

// SQL structure fixed; code is bound as data:
PreparedStatement ps = connection.prepareStatement(
    "SELECT id FROM orders WHERE code = ?");
ps.setString(1, code);
ps.executeQuery();
~~~

SQLi rules should **target SQL text receiving untrusted data** reaching raw query execution—not flag every **setString(1, code)** as a sink. Here, **JDBC parameter binding** separates data from syntax rather than returning a "clean" string safe to concatenate later.

If a rule marks any **validate(code)** call as a sanitizer, a developer adding an unrelated check silences the alert while raw SQL concatenation persists. That is a **rule-model false negative**.

### 8.3. URL Allowlists for SSRF

A **startsWith("https://safe.example")** check is not full URL validation; crafted hosts/paths can bypass naive prefix matches. For SSRF, guards often require checking **schemes, parsed hostnames, exact ports, DNS/IP addresses, redirects, connect-time policy, and egress**. Declare a sanitizer only after verifying the helper's **contract** and bypass vectors.

### 8.4. Authorized Values Differ from Interpreter-Safe Values

An **invoiceId** can be cast to a number and parameterized in SQL while still belonging to tenant B. **Clearing SQLi taint does not fix BOLA/IDOR**. Separate integration tests must verify **resource owners, roles, tenants, and states**.

## 9. How Sanitizers Can Cause False Negatives

Consider this rule:

~~~yaml
pattern-sanitizers:
  - pattern: validate(...)
~~~

It suppresses findings on every value returned by **validate(...)**, even when `validate` checks only length:

~~~python
def validate(text):
    if len(text) > 100:
        raise ValueError("too long")
    return text

raw = user_input()
checked = validate(raw)
subprocess.run("echo " + checked, shell=True)
~~~

Length limits alone **do not stop shell syntax injection**. Treating `validate` as a sanitizer hides the risk at `subprocess.run`.

### 9.1. Define Sanitizers Using a "Protection Contract"

Before adding a `pattern-sanitizer`, document:

~~~text
sanitizerName: exactHtmlTextEncode
inputContext: untrusted string used as HTML text
outputContract: cannot introduce HTML markup in text node
notSafeFor:
  - JavaScript source
  - CSS value
  - URL navigation or HTTP destination
  - shell command string
  - SQL template
evidence:
  - library/version docs
  - positive and negative unit tests
  - code review
owner: security-engineering
~~~

For SQLi, **PreparedStatement binding** is far stronger than building a custom `sanitizeSqlString()`. For command injection, **fixed commands + argument vectors + "--" where supported** beat ad-hoc escaping. Each sink demands its own protection.

### 9.2. Side-Effect Sanitizers Differ from Return-Value Sanitizers

~~~python
raw = user_input()
verify_and_replace_in_place(raw)
subprocess.run(raw, shell=True)
~~~

If a helper genuinely **mutates `raw` in place** to guarantee sink-safe contents, Semgrep must know the variable becomes sanitized after that call. However, Python strings are immutable, making the snippet above unrealistic on plain strings; side-effect sanitizers belong on **mutable objects/l-values** with verified behavior. See concrete details next.

### 9.3. Never Mark an Authorization Check as a Generic Sanitizer

~~~java
authorizationService.checkRole(user, "VIEWER");
String sql = "SELECT ... WHERE id = '" + id + "'";
statement.executeQuery(sql);
~~~

**checkRole** verifies identity/role, yet strips no SQL syntax taint from **id**. The two controls address orthogonal risks.

## 10. Sources and Sanitizers **by-side-effect**

Not every API returns data via return values; some mutate passed-in variables or objects. Semgrep models this using **by-side-effect: true** or **only** on sources/sanitizers when targeting a focused **l-value**.

### 10.1. Side-Effect Source Tainting an Object

Suppose lab API **populate_from_request(box)** writes HTTP data into **box**:

~~~python
box = Box()
populate_from_request(box)
dangerous_sink(box.value)
~~~

Rule pattern:

~~~yaml
pattern-sources:
  - patterns:
      - pattern: populate_from_request($BOX)
      - focus-metavariable: $BOX
    by-side-effect: true
~~~

**focus-metavariable: $BOX** is essential to target the specific **l-value**. Per Semgrep docs, **by-side-effect: true** taints both the occurrence at the call and subsequent uses, whereas **by-side-effect: only** avoids tainting the occurrence right inside the call and tracks only post-call state. Test on actual methods and data structures.

### 10.2. Side-Effect Sanitizer Mutating an Object After Validation

Hypothetical example: **validate_and_overwrite(box)** validates and overwrites **box** with sink-safe representations:

~~~yaml
pattern-sanitizers:
  - patterns:
      - pattern: validate_and_overwrite($BOX)
      - focus-metavariable: $BOX
    by-side-effect: true
    exact: true
~~~

Use this only if the helper **actually** overwrites the passed object and ensures subsequent values cannot break sink context. If the helper merely returns a boolean check, never treat all fields of `box` as sanitized.

### 10.3. Why Avoid `pattern-inside` + Ellipsis Workarounds for Side Effects?

Workarounds like **`pattern-inside: call($X); ...`** marking all trailing occurrences sanitized can:

- Treat values as safe even when overwritten later with untrusted data (**false negative**).
- Misread conditional branches and execution order (**false positive/negative**).
- Label every occurrence syntactically rather than tracking state.

When side-effect semantics apply, prefer engine-supported **by-side-effect** mechanisms paired with re-taint and branching fixtures.

## 11. Custom Propagators: When Collections or Libraries Transfer Taint Specially

By default Semgrep tracks assignments, operators, and standard calls, yet library methods may push values into containers the engine doesn't understand.

~~~python
entries = set()
name = user_input()
entries.add(name)

candidate = entries.pop()
subprocess.run(candidate, shell=True)
~~~

To declare that **entries.add(name)** passes taint from **name** into **entries**, Semgrep offers **pattern-propagators**:

~~~yaml
pattern-propagators:
  - pattern: $SET.add($ELEMENT)
    from: $ELEMENT
    to: $SET
~~~

- **from** and **to** are metavariables in the same pattern.
- When **$ELEMENT** is tainted, the rule propagates taint to **$SET**.
- Under a propagator's default **by-side-effect** behavior, the target l-value retains taint after the call.
- Useful for collections, builders, buffers, callback registries, and framework APIs.

**Version/edition note:** Current Semgrep docs state **custom taint propagators are a Semgrep Pro feature** and operate **intraprocedurally within a function/method**. Never assume CE executes these advanced features; check license, engine, and actual version. Older docs/blogs may not reflect current boundaries.

### 11.1. Propagate Only to Actual Destinations

If **addIfValid($X)** inserts elements only after an allowlist check, tainting the entire collection inflates FPs. Verify real behavior and classify:

- Always inserts input into collection.
- Inserts only safely transformed inputs.
- Inserts only fixed allowlisted tokens.
- Rejects/throws before inserting.

An overly broad propagator like **$OBJ.add($INPUT)** matches unrelated libraries too. Restrict APIs via imports, types, or context whenever possible.

### 11.2. Adjusting `by-side-effect` on Propagators

**by-side-effect: false** can be used when taint should propagate only within the matched expression without mutating the target l-value afterward. This is advanced behavior; verify with rule fixtures rather than guessing.

### 11.3. Custom Propagators Do Not Replace an Interprocedural Engine

If data crosses **controller → service → repository** across functions/files, a propagator on `.add()` does not let a single-function engine cross method calls. Choose engines and models per Section 12.

## 12. Limits of CE, Pro Intrafile, and Pro Interfile

This directly governs rule design and coverage expectations.

| Capability | Meaning | Practical note |
|---|---|---|
| **Semgrep CE taint** | Taint analysis within a single function/method | Does not follow cross-function/cross-file flows by default |
| **Semgrep Pro intrafile** | Interprocedural analysis across functions in the same file | Requires matching invocation/entitlements |
| **Semgrep Pro interfile** | Cross-file tracking where language and rule support it | Typically demands higher memory/configuration |
| **Custom propagators** | Propagation across specialized library APIs | Per current docs, requires Pro |
| **Taint labels and advanced sensitivity** | Multi-label tracking, conditions, precision | Many features marked experimental/Pro in docs |

CLI modes documented by Semgrep include **--pro-intrafile** and **--pro**; interfile rules often also need **options: interfile: true** where features/languages apply. **Never assume enabling a flag alone suffices**: Pro entitlements, language support, runtime resources, and rulesets all determine coverage. Check docs for your version before setting quality gates.

### 12.1. Three-Function Example

~~~python
def controller():
    raw = user_input()
    return normalize(raw)

def normalize(value):
    return value.strip()

def sink_call(text):
    subprocess.run(text, shell=True)
~~~

In real code, if `controller` **passes the return value to `sink_call`**, Semgrep CE may fail to reconstruct the cross-function flow. Options:

- Run an engine supporting interprocedural/interfile tracking for that path.
- Write complementary rules at method boundaries when contracts are explicit.
- Cross-check using CodeQL dataflow queries/libraries.
- Add sandboxed integration tests covering HTTP→sink instead of trusting 0 findings.

### 12.2. Interfile Does Not Mean "Every Path Is Understood"

Remaining limits can include:

- Reflection, dynamic dispatch, or runtime-generated code.
- Unmodeled framework dependency injection and annotations.
- Native calls, SQL stored procedures, remote services.
- Queue/event flows across separate processes.
- Complex aliasing, collections, or field/index sensitivity.
- Languages lacking interfile support in that engine version.
- Build/generated sources absent from scanned inputs.
- Resource/time limits causing partial scans.

**An alert does not disappear automatically by switching CE to Pro**, nor do zero Pro alerts prove safety. Measure **fixture recall/precision** for your actual framework.

## 13. Taint Labels and Complex Conditional Logic

For some rules, a binary "tainted or not" state is too coarse. You may need to separate **raw untrusted data** from **data transformed into a command string**.

Semgrep offers **taint labels** with **label** and **requires**. Docs mark these as advanced experimental/Pro features; verify availability before production use.

### 13.1. Illustrative Multi-Step Example

~~~yaml
rules:
  - id: demo-labeled-shell-flow
    mode: taint
    languages: [python]
    severity: WARNING
    message: Review untrusted input turned into a shell command.
    pattern-sources:
      - pattern: user_input(...)
        label: UNTRUSTED
        exact: true
      - pattern: make_shell_command(...)
        requires: UNTRUSTED
        label: SHELL_COMMAND
    pattern-sinks:
      - patterns:
          - pattern: subprocess.run($CMD, shell=True)
          - focus-metavariable: $CMD
        requires: SHELL_COMMAND
~~~

Concept:

1. **user_input(...)** attaches the **UNTRUSTED** label.
2. **make_shell_command(...)** adds **SHELL_COMMAND** only when its input already carries **UNTRUSTED**.
3. The sink triggers only when the command argument carries **SHELL_COMMAND**.

**This illustrates an advanced rule not executed in STEP 4**, and real-world use must confirm how your Semgrep version/engine infers labels across calls. Never use it as a substitute for general rules catching shell injection when input bypasses **make_shell_command**.

### 13.2. Combining Multiple Labels

Docs support boolean expressions like **requires: LABEL_A and not LABEL_B**, or per-metavariable conditions on multi-argument sinks. Use them only with a threat model and fixtures proving correlation. Overly strict `requires` rules cause **false negatives**; overly loose ones cause **noise**.

### 13.3. Metavariable Unification Differs from Taint Labels

**taint_unify_mvars: true** forces identically named metavariables in sources and sinks to match syntactically—it neither replaces **dataflow** nor acts as a label system. When variables rename through helpers, unification breaks paths. Keep defaults unless tests prove why unification is needed.

## 14. When to Use Source, Guard, Sanitizer, Propagator, or Sink?

| Code phenomenon | Rule concept | Example |
|---|---|---|
| Function returning request input | **source** | `request.args.get("q")` |
| `@RequestParam` formal parameter in controller | **source** by signature/framework | Java Spring parameter |
| Variable receiving tainted value | **implicit propagation** | `y = x` |
| Taint added into a set | **custom propagator** when needed | `s.add(x)` |
| Value properly HTML-text encoded | context-specific **sanitizer** | `escape_html_text(x)` |
| Value normalized via lower/trim | **propagation, not general sanitizer** | `x.strip()` |
| Parsed IP/host checked against connect-time policy | **guard/sanitizer per contract** | verified outbound destination |
| Raw SQL string built from input | **sink** | `Statement.executeQuery(sql)` |
| Data bound via `PreparedStatement` | **safe data path for SQL text** | `ps.setString(1, x)` |
| Checking user access to object ID | **authorization oracle**, not SQL sanitizer | object owner guard |
| Logging real bearer token | **sensitive-data sink** | `log.info(token)` |
| A/B unauthorized read | **DAST/integration scenario**, SAST assists | 403/404 + ownership evidence |

Picking **the exact sink** often matters more than adding dozens of broad sources: a bad sink model flags every argument passed to a method or misses the real raw SQL/URL argument.

## 15. Modeling Java/Spring Sources: Annotations, `HttpServletRequest`, and JSON Bodies

In Java/Spring, untrusted data enters through multiple entry points:

~~~java
@GetMapping("/search")
public List<OrderDto> search(
        @RequestParam String q,
        @RequestHeader("X-Client-Name") String clientName,
        HttpServletRequest request) {

    String fromQuery = request.getParameter("filter");
    // ...
}
~~~

- **@RequestParam:** HTTP query/form values.
- **@PathVariable:** URL path segments.
- **@RequestHeader:** headers controllable by clients unless signed/stripped by a trusted gateway.
- **@CookieValue:** client-sent cookies; `HttpOnly` does not make values trusted.
- **@RequestBody:** deserialized JSON/XML/forms; nested fields can hold untrusted data.
- **HttpServletRequest.getParameter/getHeader/getInputStream:** raw servlet request sources.
- **Messaging `@KafkaListener` / `@RabbitListener`:** upstream payloads potentially influenced by users.
- **DB-persisted text:** previously user-entered data; reading it back from the DB does not make it safe.

### 15.1. Rule for Servlet Parameter Sources and JDBC Raw SQL Sinks

~~~yaml
rules:
  - id: java-servlet-input-raw-sql
    languages: [java]
    mode: taint
    severity: WARNING
    message: >
      Potential untrusted request data in raw JDBC SQL text.
      Confirm source-to-sink path and parameterize query values.
    metadata:
      category: security
      cwe: "CWE-89"
    pattern-sources:
      - pattern: $REQ.getParameter(...)
        exact: true
      - pattern: $REQ.getHeader(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $STMT.executeQuery($SQL)
          - focus-metavariable: $SQL
      - patterns:
          - pattern: $STMT.executeUpdate($SQL)
          - focus-metavariable: $SQL
      - patterns:
          - pattern: $CONN.prepareStatement($SQL)
          - focus-metavariable: $SQL
~~~

**Demo/candidate rule**, not validated in STEP 4:

- **Statement.executeQuery(sql)** and **executeUpdate(sql)** execute raw SQL strings; taint in the SQL argument needs review.
- **Connection.prepareStatement(sql)** is equally dangerous if **sql was concatenated with input before preparing**. When the template is constant and data is bound afterward, the SQL argument stays untainted and the rule stays silent.
- Metavariables **$REQ/$STMT/$CONN** match receiver names **syntactically** without proving types are **HttpServletRequest / java.sql.Statement / Connection**. This can false-positive on unrelated libraries sharing method names; add type constraints/import patterns and tests.
- The rule does not automatically match **@RequestParam formal parameters** or custom request wrappers without adding matching source patterns.
- Cross-function/cross-file taint depends on engine (CE/Pro) per Section 12; never claim it tracks every Controller→Service→Repository path.

### 15.2. Illustrative Java Fixture

~~~java
void handle(HttpServletRequest req, Statement stmt) throws SQLException {
    String code = req.getParameter("code");
    String sql =
        "SELECT id FROM orders WHERE code = '" + code + "'";

    // ruleid: java-servlet-input-raw-sql
    stmt.executeQuery(sql);
}

void handleSafely(HttpServletRequest req, Connection con)
        throws SQLException {
    String code = req.getParameter("code");

    // ok: java-servlet-input-raw-sql
    try (PreparedStatement ps = con.prepareStatement(
            "SELECT id FROM orders WHERE code = ?")) {
        ps.setString(1, code);
        ps.executeQuery();
    }
}
~~~

Real tests need **both methods inside a valid class** with imports and declarations; the snippet above is an illustrative fragment. Place **ruleid/ok** markers per test-framework conventions and ensure syntax parses on the target Java version.

### 15.3. Sources from `@RequestParam` Formal Parameters

A rule matching only **request.getParameter** misses:

~~~java
@GetMapping("/search")
public void search(@RequestParam String code) {
    String sql = "SELECT ... '" + code + "'";
    // ...
}
~~~

For framework entry points, taint the exact **formal parameter** using **pattern-inside** or signature patterns paired with **focus-metavariable** on the parameter binding. The snippet below illustrates the idea, **unverified against the parser**:

~~~yaml
pattern-sources:
  - patterns:
      - pattern-inside: |
          $RET $METHOD(..., @RequestParam $TYPE $INPUT, ...) {
            ...
          }
      - focus-metavariable: $INPUT
~~~

For `@RequestParam("q")`, Lombok, Kotlin annotations, generic signatures, multiline params, or overloaded methods, write variants and tests. **Never replace `focus-metavariable` with `pattern: $INPUT`**, which would re-taint every occurrence inside the method body and break sanitizer semantics.

### 15.4. `@RequestBody` and Nested Fields

With DTOs:

~~~java
record SearchRequest(String code, List<String> statuses) {}

@PostMapping("/search")
public List<OrderDto> search(@RequestBody SearchRequest body) {
    return service.search(body.code(), body.statuses());
}
~~~

Depending on risk, taint either **body** or specific fields/accessors. Tainting the entire `body` can flag safe sibling fields; tainting only **body.code()** can miss **statuses** or DTO variants. Semgrep has basic field sensitivity without full aliasing guarantees; write tests reflecting how your app constructs and reads DTOs.

## 16. Modeling SQL Injection: Risk Lies in SQL **Text**, Not Every Data Value

SQL parameterization keeps query structure fixed and sends values via binding APIs. Thus, **sink rules** must target where SQL **text** is constructed/parsed:

| Code | SQLi dataflow candidate? | Explanation |
|---|---|---|
| `Statement.executeQuery("SELECT ... " + input)` | Yes | Input enters raw SQL syntax |
| `Connection.prepareStatement(rawSqlFromInput)` | Yes | SQL template is input-controlled |
| `Connection.prepareStatement("SELECT ... WHERE id = ?")` | No per this pattern | Fixed template |
| `PreparedStatement.setString(1, userInput)` | No | Data is bound, does not become SQL syntax |
| `JdbcTemplate.queryForList(staticSql, String.class, userInput)` | No if overload binds properly | Data values passed separately |
| `JdbcTemplate.queryForList(dynamicSqlContainingInput)` | Possibly | Query string is not static |
| `EntityManager.createQuery(dynamicJpql)` | Possibly | JPQL/HQL injection |
| `NamedParameterJdbcTemplate` with allowed fragments + params | Potentially safe | Fragments fixed, values bound |
| SQL fragment from untrusted sort column | Dangerous | Identifiers/keywords don't bind as data |

### 16.1. Why Not Mark `replace("'", "''")` as a Sanitizer?

~~~java
String escaped = input.replace("'", "''");
String sql = "SELECT id FROM orders WHERE code = '" + escaped + "'";
statement.executeQuery(sql);
~~~

Manual escaping depends on **dialect, encoding, context, and SQL mode**; never use it as a primary fix or default sanitizer. Use `PreparedStatement` binding instead. A Semgrep rule containing **`pattern-sanitizers: - pattern: $INPUT.replace(...)`** introduces FNs whenever developers call `replace` while leaving another SQLi path open.

### 16.2. SQL Syntax Differs from Business Authorization

A query:

~~~java
PreparedStatement ps = con.prepareStatement(
    "SELECT amount FROM invoices WHERE id = ?");
ps.setLong(1, requestedId);
~~~

can be free of SQLi yet still suffer **IDOR/BOLA** if user A can read B's invoice. That is a separate issue requiring **owner/tenant permissions** and runtime verification. Never build SQLi rules implying parameterization guarantees safe data access.

### 16.3. Dynamic SQL Identifiers

If a controller lets **sortField** choose a column concatenated into `ORDER BY`, bind placeholders cannot substitute for identifiers. Use **enum/allowlist mappings** to fixed literals and review dynamic SQL. A `isValidIdentifier(input)` helper deserves sanitizer status only if its return value or guard genuinely **restricts** to allowed columns; alphanumeric regex alone cannot enforce role/column policy.

## 17. Modeling SSRF: URL Sources Reaching Network Sinks

SSRF is not every outbound HTTP call. Risk arises when untrusted sources can steer **the destination the server connects to**, bypassing destination policy.

~~~java
// Candidate unsafe flow for review.
String url = req.getParameter("url");
String response = restTemplate.getForObject(url, String.class);
~~~

### 17.1. Draft Rule for `RestTemplate`

~~~yaml
rules:
  - id: java-http-request-url-to-resttemplate
    languages: [java]
    severity: WARNING
    mode: taint
    message: >
      Review user-controlled URL reaching an outbound HTTP request.
      Validate destination and enforce egress restrictions.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $CLIENT.getForObject($URL, ...)
          - focus-metavariable: $URL
      - patterns:
          - pattern: $CLIENT.postForEntity($URL, ...)
          - focus-metavariable: $URL
~~~

**Strictly a review-only rule**, because **$CLIENT** is not type-constrained to `RestTemplate` and will match unrelated APIs with the same method names. Add type/import patterns or Semgrep type-aware constraints and targeted tests to curb FPs.

### 17.2. SSRF Sanitizers Are More Than URI Parsers

~~~java
URI target = URI.create(req.getParameter("url"));
httpClient.send(target);
~~~

**URI.create** only parses syntax; it does not verify a safe host. Real protection may require:

- Allowed schemes (**https** if required by product).
- Exact hostname/IP matching policy, not simple string prefixes.
- Port allowlists; avoiding suffix-confusion host tricks.
- DNS resolution and connect-time IP checks to prevent DNS rebinding.
- Redirect policies blocking hops outside the allowlist.
- Internal egress blocks denying cloud metadata and private networks.
- Preventing auth headers from forwarding to unknown hosts.

Hence **URI.create** is not an SSRF sanitizer. A helper like **validateDestination** should count as a sanitizer only after verifying its semantics—including redirect, DNS, and connect-time handling.

### 17.3. Runtime Proof Differs from SAST Alerts

If an egress proxy blocks the request, the source→HTTP client dataflow still exists in code. Record **mitigated by verified network control**, not **FALSE_POSITIVE** or **FIXED**. In a sandbox, ZAP/DAST can test against a **synthetic internal HTTP sink**; never point callbacks at cloud metadata, production localhost, or third-party domains.

## 18. Modeling XSS: Output Sinks Have Distinct Contexts

For browser JavaScript or Node.js:

~~~javascript
const userValue = req.query.note;
const html = "<p>" + userValue + "</p>";
response.send(html);
~~~

An XSS rule must account for **rendering context**. HTML text, HTML attributes, JavaScript strings, CSS, and URL navigation each demand distinct encoding.

### 18.1. Simple DOM XSS Sink

~~~javascript
const userValue = new URLSearchParams(location.search).get("note");

// Candidate unsafe:
element.innerHTML = userValue;

// Safer text rendering:
element.textContent = userValue;
~~~

Draft rule:

~~~yaml
rules:
  - id: js-url-query-to-innerhtml
    languages: [javascript]
    severity: WARNING
    mode: taint
    message: Untrusted URL query value reaches an HTML parsing sink.
    pattern-sources:
      - pattern: new URLSearchParams(location.search).get(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $ELEMENT.innerHTML = $HTML
          - focus-metavariable: $HTML
~~~

**Sample scope:** covers only this exact `URLSearchParams` source and `innerHTML` assignment sink. Code using **document.location, window.location, jQuery.html, `insertAdjacentHTML`, or framework raw HTML bindings** needs added variants. Conversely, **textContent** renders plain text and is not an HTML parser sink of this class.

### 18.2. Avoid Global HTML Sanitizers

**escapeHtmlText(raw)** fits HTML text nodes, yet fails inside `<script>` blocks, `javascript:` `href`s, CSS URLs, or `iframe src`. One sanitizer applied across every XSS sink causes FNs. Build rules per context with **separate source/sink/sanitizer sets** and matching positive/negative fixtures.

### 18.3. SAST Cannot See Every Browser Runtime Control

CSP, Trusted Types, framework autoescaping, and browser parsing can mitigate or shift impact, requiring **runtime context** inspection. ZAP and browser tests in isolated environments confirm whether harmless markers execute as HTML/JS. You do not need impactful exploit payloads to validate rules; static fixtures suffice to test the taint model.

## 19. Command Injection: Shell Strings Differ from Command Argument Vectors

One of the most common sink-modeling mistakes is treating all **subprocess.run(...)** calls identically.

~~~python
# Review: string interpreted by shell.
command = "grep -- " + user_input()
subprocess.run(command, shell=True)

# Prefer fixed executable and argument list.
needle = user_input()
subprocess.run(["grep", "--", needle, "fixture.txt"], check=True)
~~~

### 19.1. Sinks Should Require `shell=True`

An overly broad rule:

~~~yaml
pattern-sinks:
  - pattern: subprocess.run(...)
~~~

flags safe argument-list calls. A better sink:

~~~yaml
pattern-sinks:
  - patterns:
      - pattern: subprocess.run($CMD, shell=True)
      - focus-metavariable: $CMD
~~~

**However**, other command risks exist beyond shell injection:

- User-selected executable paths.
- Command option injection when `--` is missing on supporting tools.
- Environment variables and `PATH` search hijacking.
- Wrapper functions enabling `shell=True` internally.
- `os.system`, `Popen`, and shell-specific methods.

These require separate rules with matching sink/contract models rather than blindly flagging every `subprocess` invocation.

### 19.2. Data Validation Does Not Replace Command Structure

A regex **[A-Za-z0-9_-]+** blocks shell metacharacters for simple fields, yet may break legitimate business inputs and fails across arbitrary sinks/wrappers. With fixed commands and argument vectors, separating data from shell parsing is the primary control. If inputs select executables, map strictly via **command allowlists** and enforce authorization.

### 19.3. Never Test Destructive Payloads in CI

Use **static rule fixtures** with synthetic values and unit tests to verify rules. In DAST, use only lab commands/mock executors; never run shell payloads against CI hosts holding secrets or production systems.

## 20. Unsafe Deserialization: Same Source, Different Sink

In Python, **pickle.loads(...)** on untrusted bytes can trigger arbitrary behavior due to pickle's design; rules can trace values from cookies, uploads, or queues into deserialization sinks.

~~~python
import base64
import pickle

cookie = read_test_cookie()
raw = base64.b64decode(cookie)
result = pickle.loads(raw)  # Candidate unsafe sink.
~~~

**base64.b64decode** does not make data safe; it merely decodes representation.

~~~yaml
rules:
  - id: py-untrusted-to-pickle
    languages: [python]
    severity: WARNING
    mode: taint
    message: Review untrusted serialized bytes passed to pickle.loads.
    pattern-sources:
      - pattern: read_test_cookie(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: pickle.loads($SERIALIZED)
          - focus-metavariable: $SERIALIZED
~~~

This rule uses synthetic **read_test_cookie** and does not automatically cover Flask/Django requests. **Never craft or execute malicious pickle payloads** to test rules; static fixtures with harmless bytes and source→sink review suffice to verify detection logic.

### 20.1. Do Not Rate Every Deserializer Equally Risky

**json.loads** parses JSON data, unlike **pickle.loads** with arbitrary object reconstruction. Java deserialization likewise depends on `ObjectInputStream`, gadget classes, trust models, and guards. Write targeted rules per risky API/sink rather than flagging every JSON parser as RCE.

### 20.2. Correct Remediation

Avoid unsafe binary object deserializers on user data. Switch to schema-validated data formats (such as typed JSON) where possible, verify integrity/authenticity when needed, and constrain size and privileges. Encoding, base64, or changing content types does not fix the root cause.

## 21. Using Taint to Track Sensitive Data into Logs and Responses

Not all taint means "attacker-controlled." Another model tracks **confidential data**:

~~~python
token = load_secret_from_test_vault()
logger.info("session token: %s", token)
~~~

Here the source is a **secret-bearing value**, and the sink is **logs, responses, telemetry, or external analytics**. The taint label indicates **confidentiality sensitivity**, not user control.

~~~yaml
rules:
  - id: py-secret-to-logger
    languages: [python]
    severity: WARNING
    mode: taint
    message: Review secret-bearing value included in an application log.
    pattern-sources:
      - pattern: load_secret_from_test_vault(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $LOGGER.info($FORMAT, $VALUE)
          - focus-metavariable: $VALUE
~~~

**Explicit limit:** this matches only two-argument `logger.info` calls with the value second. String interpolation, `%`-formatting with multiple arguments, `logger.debug`/`exception`, or helper wrappers can be missed. Never blanket-classify internal logs as FPs since secret retention varies; classify sources, retention, and sinks.

### 21.1. Confidentiality Differs from Trustworthiness

Do not share one **UNTRUSTED** label for both system-generated secrets and user-controlled headers under a single sanitizer. Two distinct policies apply:

- Untrusted → SQL/shell/HTML: concerns **integrity / code interpretation**.
- Secrets/PII → logs/public responses: concerns **confidentiality / data exfiltration**.

Taint labels can separate them, though rule design and data classification matter more than YAML syntax.

## 22. Modeling Sources and Sinks by Technology: Decision Table

| Framework/Language | Sources to verify | Dangerous sinks | Safe patterns for negative tests |
|---|---|---|---|
| Java Servlet | `getParameter`, `getHeader`, `getReader` | raw JDBC SQL, `exec`, HTTP client URLs | `PreparedStatement` bind, fixed args |
| Spring MVC | `@RequestParam`/`@PathVariable`/`@RequestBody` | `JdbcTemplate` raw SQL, `RestTemplate`, raw templates | Named params + allowed routes/URIs |
| Spring WebFlux | reactive request bodies/params | `WebClient.uri`, raw SQL | URI builder with verified destination |
| Node/Express | `req.query`/`body`/`params`/`headers` | `child_process.exec`, raw SQL, `res.send` HTML | Parameterized DB libs, context-aware escaping |
| Browser JS | `location`/`search`/`hash`, `postMessage` | `innerHTML`, `document.write`, dynamic scripts | `textContent`/DOM APIs, Trusted Types policy |
| Python Flask | `request.args`/`form`/`json`/`cookies` | `subprocess(shell=True)`, `pickle`, raw SQL | Arg lists, safe serializers, SQL bind |
| Python Django | `request.GET`/`POST`, file uploads | raw queries, unsafe template rendering | ORM parameterization/autoescape |
| Go `net/http` | `r.URL.Query`, `r.Body`, headers | `os/exec` with unsafe shell wrappers, SQL concat | `database/sql` placeholders, args |
| Java/Kotlin workers | queue payloads, DB fields, CSV | HTTP client URLs, dynamic queries | Egress allowlists, safe templates |
| gRPC | protobuf request fields/metadata | network, filesystem, SQL | Role policies, bind, bounded types |

**API names in this table are inventory prompts**, not pre-built rules valid for every version. Check imports, type resolution, aliases, wrappers, and framework data binding.

## 23. Testing Rules with Positive and Negative Fixtures

Writing a taint rule is like writing a security check in code: it requires **tests with expected outcomes**, version history, and clear ownership. You cannot judge rule correctness merely by running it on a live repo and seeing a handful of alerts, because that repo never tells you which bugs **should have been caught** or which lines **should have stayed silent**.

### 23.1. Rule Test Directory Structure

Example layout for Python and Java rules, described for learners to build in a lab afterward:

~~~text
security-rules/
  python/
    demo-shell-taint.yaml
    demo-shell-taint.py
  java/
    demo-jdbc-taint.yaml
    demo-jdbc-taint.java
~~~

File **demo-shell-taint.yaml**:

~~~yaml
rules:
  - id: demo-shell-taint
    languages: [python]
    severity: WARNING
    mode: taint
    message: Untrusted value reaches a shell command string.
    pattern-sources:
      - pattern: get_user_text(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: subprocess.run($CMD, shell=True)
          - focus-metavariable: $CMD
~~~

File **demo-shell-taint.py**, holding **positive controls** and **negative controls**:

~~~python
import subprocess

def get_user_text():
    return "fixture"

def positive_direct():
    raw = get_user_text()
    cmd = "echo " + raw
    # ruleid: demo-shell-taint
    subprocess.run(cmd, shell=True)

def positive_transformation():
    raw = get_user_text()
    cmd = "echo " + raw.strip()
    # ruleid: demo-shell-taint
    subprocess.run(cmd, shell=True)

def negative_argument_vector():
    raw = get_user_text()
    # ok: demo-shell-taint
    subprocess.run(["echo", raw], check=True)

def negative_constant():
    # ok: demo-shell-taint
    subprocess.run("echo fixture", shell=True)
~~~

The **ruleid** and **ok** annotations are Semgrep's rule-testing convention: a position must match or must not match. Place comments directly above expected lines with exact rule IDs. For languages requiring classes/imports, keep fixtures syntactically valid so the parser processes them cleanly.

### 23.2. Validating Configs and Running Tests

~~~bash
# Validate the rule YAML/semantics against the installed CLI version.
semgrep --validate --config security-rules/python/demo-shell-taint.yaml

# Evaluate ruleid/ok comments using Semgrep rule testing.
semgrep --test security-rules/python/

# Inspect findings for a sandbox code target.
semgrep scan \
  --config security-rules/python/demo-shell-taint.yaml \
  ./sample-app
~~~

**These commands are guidance and were not executed during lesson authoring.** A validation error proves **the rule is not ready for use**, not that the application is safe. A passing test suite proves the rule matches declared fixtures—**not** that it detects every real-world variant.

### 23.3. Three Requirements of a Good Fixture

1. **Clear source:** `get_user_text` returns data treated as untrusted under the model.
2. **Context-accurate sink:** Python `subprocess` with `shell=True` parses a command string, unlike an argument list.
3. **Minimal delta:** positives and negatives keep most code identical, changing only the boundary governing safety.

If two fixtures differ across too many variables, failing tests make it hard to isolate whether source, propagation, sanitizer, or sink broke.

### 23.4. Variants to Add Before Productionizing

- Sources via request params, JSON bodies, headers, cookies, or message queues.
- Dual assignments, concatenation, conditional branches, collections/fields.
- Module/function aliases and internal wrappers.
- Sources and sinks in the same function, different functions, and different files.
- Sinks called with positional and keyword arguments.
- One context-appropriate sanitizer and one wrong-context sanitizer.
- Sanitizing followed by **re-tainting** with new untrusted data.
- Intentionally vulnerable test fixtures vs. real production code.
- Parser failures, ignored files, timeouts, skipped rules.
- Framework/library upgrades changing method signatures.

### 23.5. Rule Tests Are Not Application Tests

Semgrep **tests** verify rule matching structure, whereas application unit/integration tests verify functionality and access control. For example, an SQLi fix with `PreparedStatement` needs:

~~~text
SAST rule test:
  old raw-SQL flow -> finding
  prepared/bound SQL -> no SQLi finding under this rule

Application integration test:
  valid code containing apostrophe -> correct exact-match result
  user-A cannot read tenant-B resource
  dynamic filters and pagination preserve behavior
~~~

SAST does not verify tenant isolation when the rule checks only SQLi, and DAST does not trace source-to-sink graphs when observing only HTTP.

## 24. Matrix of 30 Falsifiable Taint Rule Checks

These cases are **fixture ideas**; no single rule must detect all vulnerability classes. Map each case to its appropriate **threat model, source/sink, and test mode**.

| ID | Lab test condition | Expected result |
|---|---|---|
| T01 | HTTP parameter reaches raw SQL concat | SQLi finding if source and sink are modeled |
| T02 | Same parameter passed to `PreparedStatement.setString` | No SQL-text taint alert |
| T03 | Valid value containing apostrophe properly bound | Negative SQLi control |
| T04 | `@RequestParam` passed straight to `Statement.executeQuery` | Finding if formal source is modeled |
| T05 | `getParameter` through local variable to raw JDBC sink | Finding |
| T06 | Data into raw HQL/JPQL string | Finding with ORM-specific rule |
| T07 | Stored procedure safe at outer call, dynamic SQL inside | Record coverage gap if body un-scanned |
| T08 | Optional SQL filter with one concatenated branch | Finding on the dangerous branch |
| T09 | Request sort field concatenated into `ORDER BY` | Finding or structural input review |
| T10 | Sort key mapped to fixed allowlist literals | Negative control after review |
| T11 | Form field reaches shell command with `shell=True` | Command injection candidate |
| T12 | Same field passed as element in arg vector without shell | Negative for shell-string rule |
| T13 | Field passes through `strip`/`lower` then reaches shell | Remains tainted |
| T14 | Field passes through wrapper in another file | Tests CE/Pro boundaries and models |
| T15 | Collection `add`/`pop` carries taint to sink | Tests custom propagator where available |
| T16 | Mutable object tainted via side effect | Tests `by-side-effect` |
| T17 | Sanitized value later reassigned new input | Taint must reappear along merged paths |
| T18 | Context-appropriate sanitizer reaching matching sink | Negative control |
| T19 | HTML text sanitizer reaching JavaScript context | Must not clear JS risk |
| T20 | URL query value reaching `innerHTML` | DOM XSS candidate |
| T21 | URL query value reaching `textContent` | Negative for HTML-parser sink |
| T22 | Request URL reaching `RestTemplate` URL argument | SSRF candidate |
| T23 | URL only parsed by `URI.create` before HTTP client | Destination remains unvalidated |
| T24 | URL chosen strictly from server-owned allowlist | Negative with verified policy |
| T25 | Redirect switches target outside allowlist | Reject naive SSRF sanitizer |
| T26 | DB-persisted user text fed to raw SQL in worker | Second-order taint source |
| T27 | Cookie `base64decode` passed to `pickle.loads` | Deserialization candidate |
| T28 | Secret-bearing source reaching `logger.info` | Confidentiality rule finding |
| T29 | Normal constant reaching `logger.info` | Negative for secret source |
| T30 | File excluded, language parse fail, or rule didn't run | INCOMPLETE; never count as 0 vulnerabilities |

**Usage:** For each rule, label rows as **EXPECTED_POSITIVE, EXPECTED_NEGATIVE, NOT_APPLICABLE, or NOT_TESTED**, and record the active engine. Never flip **NOT_TESTED** into pass, or penalize Semgrep CE for an unenabled Pro-only capability.

### 24.1. A Test Pair Changing Only the Decisive Security Boundary

~~~python
raw = get_user_text()

# Expected finding: value interpreted by a shell.
subprocess.run("echo " + raw, shell=True)

# Expected negative: value stays a data argument.
subprocess.run(["echo", raw], check=True)
~~~

If the rule flags both, inspect the **sink pattern**; if it flags neither, inspect **source patterns, taint propagation, scanned files, and parser**. No real shell execution is needed to validate static rules.

### 24.2. Check Parser and Engine Before Blaming the Rule

Zero findings can stem from: excluded files, unsupported language/syntax versions, unparseable fragments, sources outside analyzed functions, missing Pro engine, or disabled rule configs. Report **SCAN_INCOMPLETE/COVERAGE_GAP** accurately before concluding the rule itself has a false negative.

## 25. Reading Findings and Taint Traces in Sequence

A finding from a Semgrep scan can provide:

~~~text
ruleId: java-servlet-input-raw-sql
source: request.getParameter("code")
path:
  - controller local variable
  - string concatenation
  - sql variable
sink: statement.executeQuery(sql)
file: OrderRepository.java
line: [test-line-number]
severity: WARNING
engine: [record CE/Pro mode]
sourceCommit: [record SHA]
ruleVersion: [record version]
~~~

**This is an evidence summary structure, not Semgrep's literal JSON/SARIF schema.** A taint path comes from static modeling, not a runtime exploit trace. When multiple sources reach one sink, engines/reports may display only one trace; triage must inspect the full method and callsites.

### 25.1. Ten Questions When Reviewing a Finding

1. Did the scanner run on the right **commit, rule, parser, engine, and file**?
2. Is the flagged source truly user-controlled or secret-bearing?
3. Do the intermediate transfers occur in compiled/deployed code?
4. Is the sink actually a **dangerous argument** per API semantics?
5. Was data bound, encoded, or allowlisted by a context-appropriate guard?
6. Do **other sources** also reach that sink?
7. Are there unreachable branches, feature flags, auth guards, or disabled dependencies?
8. If valid, what data/actions and roles/tenants are impacted?
9. What CodeQL or integration/DAST evidence is needed to confirm?
10. What fix and regression test suffice to close the finding?

### 25.2. Severity and Confidence Are Not Identical

**Severity** reflects potential impact in context; **confidence** reflects certainty the finding is genuine. A high-confidence finding inside an undeployed test module carries different real-world impact than an unverified flow on a public API touching sensitive data.

### 25.3. Never Patch Mechanically at the Alert Line Alone

If the sink sits at **OrderRepository.executeQuery**, the fix may live in the query builder via parameter binding rather than blocking apostrophes in the controller. If the sink is DOM `innerHTML`, the fix may be `textContent` or context-specific encoding. **One global sanitizer across all sinks** usually yields weak patches.

### 25.4. Traces and Runtime Evidence Complement Each Other

~~~mermaid
flowchart LR
    A["Semgrep taint trace"] --> B["Code review"]
    B --> C{"Is source-to-sink valid?"}
    C -- "No" --> D["Scoped FP with evidence"]
    C -- "Yes / unclear" --> E["Safe integration/DAST verification"]
    E --> F{"Observed violation under authorized test?"}
    F -- "Yes" --> G["Confirmed finding + fix"]
    F -- "No/insufficient" --> H["Inconclusive or mitigated; document gap"]
~~~

**You do not need destructive exploits** to confirm an obvious SQL injection path in code. When runtime tests are unsafe or unauthorized, note the limitation and act on approved code evidence, patches, and unit/integration tests.

## 26. Identifying and Reducing False Positives Responsibly

| Cause | Symptom | Evaluation direction |
|---|---|---|
| Overly broad source | Any `getParameter` on non-HTTP classes | Type/import/context filtering |
| Overly broad sink | All `subprocess.run` including arg lists | Focus exact command with `shell=True` |
| Missing sanitizer | Proper context encoder still flagged | Model **exact** sanitizer with tests |
| Missing type awareness | Unrelated helper also named `executeQuery` | Constrain receiver/imports |
| Unmodeled branch guard | Only fixed allowlist literals reach sink | Review code paths and guards |
| Opaque helper | Rule assumes output depends on input | Inspect helper; upgrade engine if needed |
| Collection overtaint | One tainted field taints every field | Check field sensitivity / propagators |
| Test-only code | Fixture intentionally holds dangerous sink | Separate test scope; don't disable prod rules |
| Dead/disabled feature | Not built/deployed | Record source/build applicability |
| Static SQL fragments | Concatenates only app-owned literals | Add structural negative fixtures |

### 26.1. Example of a Truly Allowlisted Dynamic `ORDER BY`

~~~java
String column = switch (requestSort) {
    case "date" -> "created_at";
    case "amount" -> "amount";
    default -> throw new IllegalArgumentException("unsupported");
};
String sql = "SELECT id FROM orders ORDER BY " + column;
~~~

Because **column** evaluates exclusively to code-owned literals, caller input cannot inject arbitrary SQL syntax. A rule may still alert if it cannot model the `switch`. Confirm the **exhaustive mapping**, then refine the rule or suppress **that exact finding**—never disable the entire SQLi rule.

### 26.2. Autoescaping Does Not Cover Every XSS Context

A template engine autoescaping HTML text protects that context, not JavaScript blocks, `href` attributes, or CSS. When a rule lacks framework knowledge, write test fixtures and model **the exact encoder/context** rather than marking every `render(...)` call safe.

### 26.3. False Positives Need a Lifecycle

Minimum record: finding fingerprint, rule ID/version, source commit, guard/sanitizer evidence, reviewer, owner, and re-review date. Avoid suppressing whole paths/modules when only one instance is explained.

## 27. False Negatives: Paths Missed by Rules

| Cause | Example | Remediation |
|---|---|---|
| Missing source | Unmodeled `@RequestBody` DTO or Kafka payload | Add source patterns |
| Missing sink | Wrapper calling native JDBC in helper | Model sink/wrapper |
| Overly broad sanitizer | `validate()` checks length yet clears taint | Narrow sanitizer |
| CE stays intraprocedural | Controller→Service→Repository | Pro/CodeQL or targeted tests |
| Reflection/dynamic dispatch | Runtime-selected method | Manual review + focused rules |
| Side effects/collections | `list.add` then `pop` | Custom propagator where supported |
| Aliasing/field sensitivity | Two references to same object | Fixtures testing field/index tracking |
| Unsupported syntax/parser | Generated/dynamic syntax skipped | Fix scan scope/parser |
| Overly broad exclusion | `src/main` accidentally ignored | Review configs and paths |
| Second-order data | DB user text re-read by worker | Persisted-data source model |
| Remote service/queue | Taint crossing network boundary | Service models and integration tests |
| Overly strict `requires`/labels | Rule demands both labels present | Positive tests for label combinations |
| Tool timeout | Rule fails to finish repo | `INCOMPLETE` + resource budget |

### 27.1. Missing Source from CSV Import Example

~~~python
def nightly_import(csv_record):
    value = csv_record["command"]
    subprocess.run(value, shell=True)
~~~

A rule declaring only **Flask `request.args.get`** stays silent even though **csv_record** can carry user-supplied import data. Clarify producer/import trust boundaries and add targeted sources or separate rules, rather than tainting every dictionary lookup and creating noise.

### 27.2. Checklist When the Scanner Returns 0 Findings

~~~text
Source SHA / scanned build correct?
Language parser and dependencies supported?
Files inventoried, ignore rules reviewed?
Rule enabled and config valid?
Source/sink patterns covered framework variants?
Engine mode correct (CE, Pro intrafile, Pro interfile)?
Source-to-sink paths within supported analysis scope?
Expected positive fixture still detected?
Exit code, timeouts and extraction/parse errors recorded?
Report generated and parsed successfully?
~~~

If any critical condition fails, **0 findings must not be recorded as PASS**. A regression in a taint rule can make every finding "vanish" without a single fix in the application.

## 28. Tuning Rules: Scope, Precision, and Performance

An overly broad taint rule slows scans, produces duplicate findings, and erodes reviewer trust. Yet trimming it by dropping real sources/sinks or adding broad sanitizers spawns false negatives. Balance based on **verified detection capability**, not raw output size.

### 28.1. Start with One Concrete Source–Sink Pair

Instead of one mega-rule wiring all HTTP inputs to all logging, SQL, shell, file, and network sinks, create focused rules per CWE/threat model:

~~~text
java-servlet-to-raw-sql
java-http-input-to-outbound-url
javascript-location-to-html-parser
python-user-input-to-shell-true
python-cookie-to-pickle
secret-value-to-public-log
~~~

Each rule gets its own fixtures, owner, and remediation. Share test infrastructure, never a single sanitizer across unrelated contexts.

### 28.2. Constrain Sources by API, Type, and Framework

~~~yaml
# Overly broad pattern; needs review.
pattern-sources:
  - pattern: $X.get(...)
~~~

This matches countless unrelated collection and cache APIs. A specific **request.args.get(...)** source is far cleaner; across multiple frameworks, declare explicit sources or rules to verify.

### 28.3. Pinpoint the Exact Sink Argument

APIs take multiple arguments with distinct semantics; only specific positions introduce risk:

~~~python
subprocess.run(command, shell=True, timeout=3)
~~~

**command** is the shell-string taint sink here; **timeout** is not. Likewise, an HTTP client separates **URL**, **headers**, and **body**: untrusted URLs create SSRF sinks, whereas body/headers may concern data leakage or downstream injection under separate rules.

### 28.4. Never Widen Sanitizers to Cure Noise

Some teams see many findings passing through **sanitize()** and add:

~~~yaml
pattern-sanitizers:
  - pattern: $ANY.sanitize(...)
~~~

**Never do this** without proof the sanitizer protects that exact sink. A method name is weak evidence; it might only trim, normalize, or check business lengths. Every sanitizer change needs a **positive fixture that would fire if the sanitizer were flawed**.

### 28.5. Track Tool State and Resource Limits

- Record Semgrep CLI/engine version, commit, and active rules.
- Inspect scanned file counts, excluded files, parser errors, and timeouts.
- Monitor time/CPU/RAM when enabling Pro/interfile or adding broad sources.
- Run fast profiles on PRs and deeper scheduled profiles where policy permits.
- Never use a "0-issues baseline" when rule tests or scans were skipped.
- Never suppress parser error reporting or coerce all errors to success.
- Re-check impact whenever language upgrades or frameworks alter annotations/wrappers.

### 28.6. Precision/Recall on Fixtures

For a ground-truth fixture set:

~~~text
TruePositive: unsafe code path detected
FalsePositive: safe negative fixture detected as unsafe
FalseNegative: unsafe fixture missed
TrueNegative: safe fixture not reported

Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
~~~

If 10 unsafe fixtures yield 8 hits and 2 misses, recall **within that fixture set** is 80%. Do not extrapolate that the rule catches 80% of all command injection on the Internet. With intraprocedural Semgrep CE, label cross-function fixtures **OUT_OF_ENGINE_SCOPE** or measure them separately under Pro rather than mixing profiles silently.

## 29. Integrating Semgrep Taint Rules into CI/CD

A DevSecOps pipeline splits two workflows:

1. **Rule validation:** security-rules repo/PR checks YAML, syntax, expected positives, and negatives.
2. **Application scanning:** runs the reviewed ruleset on the exact source commit, logging findings, evidence, and policy gate decisions.

~~~mermaid
flowchart TD
    R["Ruleset change PR"] --> V["semgrep --validate"]
    V --> T["semgrep --test on positive/negative fixtures"]
    T --> Q{"Rule tests pass?"}
    Q -- "No" --> F["Fix rule or test expectations"]
    Q -- "Yes" --> P["Security review + version rule pack"]
    P --> A["Application PR scan"]
    A --> H{"Scanner health and source scope OK?"}
    H -- "No" --> I["INCOMPLETE, do not report 0 vulnerabilities"]
    H -- "Yes" --> G["Finding triage + policy gate"]
    G --> X["Remediation and regression tests"]
    X --> A
~~~

### 29.1. Rule-Verification Pipeline Template

Illustrative workflow YAML showing required logic (a GitHub Actions fragment, incomplete until appropriate runners/versions are selected):

~~~yaml
name: Verify custom Semgrep taint rules

on:
  pull_request:
    paths:
      - "security-rules/**"
      - ".github/workflows/semgrep-rules.yml"

permissions:
  contents: read

jobs:
  verify-rules:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false

      # Install a trusted, version-pinned Semgrep CLI by approved method.
      # This template deliberately does not invent a specific installer.
      - name: Validate all custom rules
        run: semgrep --validate --config security-rules/

      - name: Verify expected detections
        run: semgrep --test security-rules/
~~~

**Important:** This assumes a pinned Semgrep CLI is installed on the runner or via an earlier trusted step. In real use, install via pinned version/digest and verify command behavior for that version. Never store production secrets in runners evaluating untrusted PRs, and never run privileged workflows executing scripts from forks.

### 29.2. Application Scan Example

~~~bash
# Run on the authorized repository checkout.
semgrep scan \
  --config ./security-rules \
  --json \
  --output semgrep-taint-report.json \
  ./src
~~~

With **--error**, Semgrep may return non-zero when findings match configuration; without it, findings are emitted while the exit code may remain 0. **Never infer zero findings from exit 0**; parse the report, scan health, and policy matching your profile. Exit and output behavior vary by Semgrep version and scan/ci mode; read your organization's CLI version docs.

### 29.3. Separating Policy Gates from Process Exit Codes

| Status | Basis | Action |
|---|---|---|
| **PASS** | Full scan, rule tests/health passed, no unresolved blocking findings | Allow per policy |
| **FAIL** | Confirmed or blocking finding per rule/branch policy | Block merge/release |
| **REVIEW** | New alert needing human verification; verdict incomplete | Assign owner and triage |
| **INCOMPLETE** | Parser/config/timeout/extraction/report error | Never mark PASS |
| **COVERAGE_GAP** | Worker/module unscanned or cross-file tracking unsupported | Add engine/rules/tests |
| **FALSE_POSITIVE_REVIEWED** | Evidence proves rule misfired on specific instance | Suppress with scope/version |
| **RISK_ACCEPTED** | Real risk accepted by authorized approver | Record expiry and residual risk |

**Do not turn all findings into hard fails** before negative fixtures exist, or teams will disable the scanner altogether. Start **report-only**, promote to gating once precision stabilizes, and enforce exception reviews.

### 29.4. Protecting Rulesets from Malicious Edits

If PR authors can edit rulesets, they can make findings vanish by deleting sources, adding global sanitizers, or altering file excludes. Therefore:

- Separate **trusted rule packs** from untrusted application code when needed.
- Require CODEOWNERS/AppSec review on changes to rules, suppressions, and CI configs.
- Pin deployed rule versions/digests.
- Run rule tests independently of application scans.
- Prevent contributors from editing workflows to skip jobs and still pass.
- Store exceptions and scanner health in artifacts written by trusted CI steps.
- For third-party rules, review provenance and versions; never pull arbitrary untrusted configs.

### 29.5. SARIF/JSON and Artifact Protection

Semgrep emits machine-readable formats depending on CLI/edition. Reports may include source snippets, code paths, filenames, and sensitive metadata; enforce strict ACLs, retention, and redaction. When feeding SARIF into code scanning, normalize **ruleId, location, message, fingerprint, and commit** for deduplication; never merge findings hitting distinct sinks merely because they share a CWE.

### 29.6. Different Scanners Can Flag the Same Root Cause

CodeQL and Semgrep may flag the same raw SQL sink on the same line; unify them into a **canonical finding instance** after review while preserving each tool's provenance and evidence. If one tool goes silent post-fix, confirm its rule still ran on the right commit before declaring remediation verified.

## 30. Combining CodeQL and ZAP to Verify Taint Findings

Semgrep, CodeQL, and ZAP complement one another:

| Question | Semgrep taint | CodeQL | ZAP / integration tests |
|---|---|---|---|
| Does HTTP input reach SQL text? | Tracks via source/sink patterns and engine | Tracks via dataflow queries/libraries | Observes behavior in test env |
| Does taint survive multi-layer helpers? | CE/Pro depending on mode and models | Interprocedural analysis per query | Cannot see internal code paths |
| Is the warning false due to a real sanitizer? | Needs rule tests/review | Needs path/guard review | Can corroborate runtime behavior |
| Does the API throw SQL errors on quotes? | Detects raw SQL concat candidates | Detects SQLi path candidates | Observes responses and safe fixtures |
| Cookie/`SameSite`/CSP and runtime headers? | Source/config patterns per rule | Source/config queries per model | Observes live HTTP responses |
| Can User A read Tenant B's data? | Missing-guard rules may hint | Can assist code review | A/B assertions and ownership fixtures |
| Is SSRF blocked by network deny? | Code path still exists | Sees URL flow | Authorized internal egress test sink |
| Did the scan fail? | Check CLI/parser/files | Check extraction/query run | Check auth/coverage/exit/reports |

### 30.1. SQLi Example: Three Complementary Scopes of Evidence

~~~text
Semgrep:
  request.getParameter -> raw SQL concatenation -> Statement.executeQuery

CodeQL:
  source-to-sink path agrees or highlights different wrapper

Integration test:
  PreparedStatement fix returns exact legitimate input value
  and tenant A cannot read tenant B's row

DAST ZAP (approved staging only):
  HTTP input yields correct behavior, no SQL error disclosure
  with clear scanner auth/scope coverage
~~~

If ZAP Baseline reports no SQLi, it does not refute a Semgrep finding: Baseline primarily runs spidering and passive checks, not active injection attacks by default. Run active scans only with approval, synthetic data, and bounded side effects.

### 30.2. SSRF: Safe Test Sinks and Egress Controls

A Semgrep rule may flag a user-controlled URL reaching `RestTemplate`. To verify policy without sending traffic out of scope:

1. Use isolated staging with a synthetic HTTP sink.
2. Create an allowed route and a policy-blocked route.
3. Enforce DNS/egress denials for production and internal metadata endpoints.
4. Test whether the client follows redirects onto banned hosts via the test sink.
5. Check request logs and confirm no credentials leak.
6. If the scanner misses the path, record **INCONCLUSIVE/COVERAGE_GAP**.

### 30.3. Authorization Is Not an SQL Sanitizer Variant

A parameterized query can still return tenant B's record when caller A submits B's ID. Semgrep SQLi can PASS while BOLA integration tests FAIL. **Never use a taint rule to claim authorization issues are solved.**

## 31. End-to-End Scenario: Iteratively Improving a Java/Spring Raw SQL Rule

### 31.1. Context

A hypothetical **orders-api** service contains:

~~~text
Controller:
  @RequestParam code
  @RequestHeader X-Report-Key
  @RequestBody SearchRequest

Service:
  normalize code
  build dynamic filters

Repository:
  Statement.executeQuery(sql)
  PreparedStatement.setString(index, value)
  JdbcTemplate.queryForList(sql, args)

Worker:
  read saved user text from DB
  generate export query
~~~

### 31.2. Version 1: Overly Narrow Rule

~~~yaml
pattern-sources:
  - pattern: $REQ.getParameter(...)
    exact: true

pattern-sinks:
  - patterns:
      - pattern: $STMT.executeQuery($SQL)
      - focus-metavariable: $SQL
~~~

**What it can miss:**

- `@RequestParam` not routed through `getParameter`.
- `@RequestBody` DTO fields.
- SQL text passed to `prepareStatement` after concatenation.
- `JdbcTemplate` receiving dynamic query strings.
- Values persisted in DB and later read by workers.
- Controller and repository in separate files when the engine lacks interfile support.

### 31.3. Version 2: Controlled Refinement

Do not dump `$ANY` patterns onto every method; expand deliberately based on test coverage:

1. Add **annotated formal parameters** and DTO fields matching the actual framework.
2. Add **SQL text sink arguments** actually used in the codebase.
3. Add negative controls for `PreparedStatement` binding.
4. Add fixtures crossing helpers/services to determine CE/Pro or CodeQL needs.
5. Separate dynamic identifier allowlists from raw `ORDER BY` concatenation.
6. Add second-order persisted-field sources where in threat-model scope.
7. Constrain receiver types to cut false positives.
8. Add rule tests for every newly supported path.
9. Pilot on a small repo, review findings, then roll out wider.
10. Version the rule and document breaking behavior / suppression migrations.

### 31.4. Application Fix Example

~~~java
// Before:
String sql =
    "SELECT id FROM orders WHERE tenant_id = '" +
    tenantId + "' AND code = '" + code + "'";
statement.executeQuery(sql);

// After:
String sql =
    "SELECT id FROM orders WHERE tenant_id = ? AND code = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, verifiedTenantId);
    ps.setString(2, code);
    ps.executeQuery();
}
~~~

**Key reminder:** `tenantId` must come from an authorized context—never trust unverified request `tenantId`; `PreparedStatement` fixes SQL syntax injection without replacing business authorization. Test **valid codes containing apostrophes**, tenant A/B isolation, and negative permission cases.

### 31.5. Seeing the Finding Vanish Is Not Enough

A complete retest verifies:

~~~text
Check exact source SHA/build artifact.
Check Semgrep ruleset still enabled and parsed.
Check known positive rule fixture still triggers.
Check unsafe SQL builder removed on all relevant paths.
Check all values are bound and structural identifiers allowlisted.
Run unit/integration tests on matching DB dialect.
Run authorized HTTP tests on isolated staging if useful.
Check tenant A/B ownership and no unauthorized side effects.
Record decision, reviewer and any remaining coverage gaps.
~~~

**A finding disappearing because a file was ignored, a rule was disabled, or a scan timed out is NOT verified remediation.**

## 32. Case-Based Exercises with Solutions

### Case A — Search-Mode Rule Flags Every `executeQuery`

**Scenario:** A rule flags every **executeQuery(...)** as SQL injection, including `PreparedStatement` with static SQL templates.

**Solution:** Separate **raw SQL text source-to-sink** from bound `PreparedStatement` calls. Switch to **mode: taint**, precise source/sink arguments, and negative fixtures for bind APIs. An **SQL execution API** alone is not SQL injection.

### Case B — Tainting the Entire `request` Object

**Scenario:** A developer marks every **request** object tainted, causing every local field in handlers to alert.

**Solution:** Place sources on the exact methods/parameters representing untrusted input, using **exact** and **focus-metavariable** where appropriate. Verify field sensitivity and aliases rather than tainting everything with an overly broad pattern.

### Case C — Unmodeled Spring Annotation Source

**Scenario:** Controllers use **@RequestParam String code** instead of **request.getParameter("code")**; the rule matches only the latter.

**Solution:** Add source patterns for annotated formal parameters with valid Java fixtures and run on a compatible engine. Never treat 0 findings as safe when input sources are unmodeled.

### Case D — Sanitizer Performing Only `trim`

**Scenario:** A team adds **`pattern-sanitizers: - pattern: $X.trim()`** and shell-injection alerts vanish.

**Solution:** `trim` does not neutralize shell interpreter semantics. Remove that sanitizer; adopt fixed commands/argument vectors or allowlists per the threat model. Add a proper negative fixture and a positive "trim remains unsafe" fixture.

### Case E — SQL Binding Treated as a Variable-Wide Sanitizer

**Scenario:** A rule treats **`setString(1, value)`** as cleaning **`value`** for all subsequent SQL statements.

**Solution:** Parameter binding protects **that single prepared statement call** by separating data from SQL syntax; it does not transform strings into universally safe values. If `value` is concatenated into raw SQL later, that path still needs a finding.

### Case F — HTML-Text Encoding Applied to a JS Sink

**Scenario:** An XSS rule treats **escapeHtmlText** as a sanitizer even for JavaScript sinks.

**Solution:** Wrong context. Build separate sink models and context-specific sanitizers with tests for HTML text, JS, attributes, URLs, and CSS as needed.

### Case G — Setter Mutates Argument Without Returning It

**Scenario:** **populate_from_request(box)** writes into `box`; the rule looks only at return values.

**Solution:** Consider **by-side-effect** sources on the target l-value using `focus-metavariable` and positive/negative fixtures; verify API side effects and engine/version support.

### Case H — Taint Flows Through `set.add`/`pop`

**Scenario:** Semgrep finds raw input yet fails to connect paths through a collection.

**Solution:** Check implicit propagation and version; if needed, add a **custom propagator** from element to collection, noting Pro requirements and intraprocedural scope. Never conclude the source lost taint.

### Case I — Unifying Metavariable Names Across Sources and Sinks

**Scenario:** A team enables **taint_unify_mvars** to "boost precision," causing flows through renamed variables to disappear.

**Solution:** Source–sink dataflow does not require identical metavariable names; disable unification unless you have an explicit syntactic constraint and regression fixtures. Renaming variables must not erase valid taint paths.

### Case J — Helper in Another File

**Scenario:** CE scans Controller→Service→Repository and stays silent despite raw SQL concatenation.

**Solution:** Check CE's intraprocedural scope and the need for Pro interprocedural/interfile or CodeQL; build fixtures separating same-function, same-file, and cross-file flows. Never treat 0 findings as pass.

### Case K — SSRF Marked Sanitized by `URI.create`

**Scenario:** A team marks all **URI.create(...)** calls as sanitizers and alerts disappear.

**Solution:** Parsing a URL does not validate target hosts, redirects, or DNS/connect-time policy. Remove the overly broad sanitizer, implement real URL guards and egress blocks, and test with an authorized internal test sink.

### Case L — Shell Execution Using an Argument List

**Scenario:** A rule flags **`subprocess.run(["grep", "--", text, "file"])`** as shell-string injection.

**Solution:** Check for **`shell=True`** and command-string arguments; argument lists with `shell=False` are negative for a **shell-string rule**. Still review option injection and executable/path safety if required by the threat model.

### Case M — Java Rule Misfires on Unrelated Class's `executeQuery`

**Scenario:** A domain class defines an unrelated `executeQuery` method that gets flagged.

**Solution:** Add type/import/context filters and tests with distinct receiver types. Never suppress the entire file path; refine the match condition.

### Case N — Duplicate Findings Across CodeQL and Semgrep

**Scenario:** Both tools report the exact same SQL statement on one commit.

**Solution:** Deduplicate into one canonical finding after code review, retaining provenance and scan metadata from both scanners. Never count two alerts as two separate vulnerabilities.

### Case O — False Positives on Test Fixtures

**Scenario:** Intentionally unsafe rule-testing fixtures show up in production scan reports.

**Solution:** Use approved scopes, metadata, and exclusions separating rule-test targets from production code, **without blindly excluding all test directories** if tests ship in builds or hold real secrets.

### Case P — Incomplete Scan Due to New TypeScript Syntax

**Scenario:** An older Semgrep CLI fails to understand modern syntax and outputs 0 findings.

**Solution:** `SCAN_INCOMPLETE`. Upgrade/pin a compatible CLI and verify parsed files; re-run rule tests before treating 0 findings as valid within scope.

### Case Q — Overly Restrictive Label Requirement

**Scenario:** A rule demands both **UNTRUSTED** and **SHELL_COMMAND** labels, missing inputs reaching shell directly without a helper.

**Solution:** Taint `requires` fires only when labels match the exact boolean rule, risking misses on direct paths. Pair with a general rule or broaden conditions; add positive fixtures for both direct and transformed paths.

### Case R — Warnings Present Yet CI Passes Green

**Scenario:** A pipeline always runs Semgrep with **continue-on-error** and ignores the JSON report.

**Solution:** Separate **scanner exit health** from **finding policy decisions**, parse reports, and enforce gates properly—fail/mark incomplete when the tool breaks. Silencing alerts via `continue-on-error` defeats DevSecOps.

### Case S — Confirmed Bug "Vanishes" Without a Fix

**Scenario:** A rule is deleted from config; SQL stays vulnerable yet alerts drop to 0.

**Solution:** Do not close the finding. Check ruleset version, source SHA, positive rule fixtures, and sink paths; close only after code remediation, tests, and verified deployment.

### Case T — Authorization Guard Alongside Raw SQL Concatenation

**Scenario:** `checkRole()` runs before raw SQL execution; the developer asks to treat it as a sanitizer.

**Solution:** Role guards enforce access permissions, not SQL data/syntax separation. Keep the SQLi finding while source→SQL text persists, and verify authorization separately.

## 33. Self-Assessment Questions

**Q1.** What must a taint rule model?

**A:** Sources, sinks, data propagation, and context-appropriate sanitizers/barriers, plus custom propagators, labels, and engine options where needed.

**Q2.** Why does a tainted source not mean malicious input?

**A:** Taint indicates provenance/trust level in a model, not proof an attacker sent a malicious payload.

**Q3.** When should you pick search mode instead of taint mode?

**A:** When detecting specific APIs, configs, or structural patterns without needing source-to-sink flow tracking.

**Q4.** What does **focus-metavariable** do in a sink?

**A:** Narrows tracking/alerting onto the exact argument or subexpression, preventing every call argument from being treated as dangerous.

**Q5.** What is exact matching used for on sources/sanitizers?

**A:** Limits precisely which subexpression receives taint or becomes sanitized, preventing overmatching and unsound sanitization.

**Q6.** May `trim`/`lowercase` serve as SQLi/command-injection sanitizers?

**A:** No. They alter string representation without enforcing interpreter boundaries.

**Q7.** How can `PreparedStatement` still suffer SQLi?

**A:** If raw input is concatenated into the SQL template before `prepareStatement`; bind data values and allowlist structural identifiers.

**Q8.** Does parameter binding eliminate BOLA?

**A:** No. Tenant/object authorization is independent of SQL injection.

**Q9.** Why is `URI.create` insufficient against SSRF?

**A:** URL parsing does not validate exact hosts/ports/IPs, DNS rebinding, redirects, or connect-time egress policies.

**Q10.** Why doesn't an HTML-text sanitizer protect a JavaScript sink?

**A:** Each output context has distinct parser/syntax rules; sanitizers must match the sink context.

**Q11.** What feature helps when `collection.add` moves input into a collection object?

**A:** **pattern-propagators** describing `from→to` and side effects, depending on engine/version support.

**Q12.** How do CE and Pro differ in cross-function analysis?

**A:** CE taint typically stays within a single function/method; Pro modes provide intrafile/interfile analysis subject to language support, entitlements, and config.

**Q13.** What do rule test annotations **ruleid** and **ok** mean?

**A:** They mark lines expected to produce a finding and lines expected not to produce a finding in fixtures, respectively.

**Q14.** If there are 0 findings yet parsing failed, what should the gate report?

**A:** `INCOMPLETE`, never `PASS`.

**Q15.** Does a Semgrep source→sink path prove exploitability by itself?

**A:** No. Review guards, builds, reachability, and supporting evidence; destructive payloads are not required.

**Q16.** Why are overly broad sanitizer patterns dangerous?

**A:** They clear taint on unprotected flows, creating false negatives.

**Q17.** Should you suppress an entire SQLi rule over one false positive?

**A:** No. Scope suppressions to the specific finding with evidence, owner, and review schedule.

**Q18.** In CI, what must be verified beyond alert counts?

**A:** Rule validation/tests, parser/scan health, scanned files, versions, source SHA, report integrity, coverage, and gate verdicts.

**Q19.** How do Semgrep and CodeQL complement each other?

**A:** Both analyze source using distinct rule/query models; correlate results during review rather than double-counting alerts as separate bugs.

**Q20.** Does ZAP Baseline silence on SQLi refute a taint finding?

**A:** No. Baseline performs primarily spidering/passive checks without active SQLi probes. Code review and authorized tests are needed.

## 34. Checklist for Building, Testing, and Deploying Semgrep Taint Rules

### A. Threat Model and Data Sources

- [ ] Rule targets a specific weakness class with CWE/security policy alignment.
- [ ] Documented input sources per framework and data provenance.
- [ ] Considered queue/DB-persisted user data alongside HTTP where relevant.
- [ ] Distinguished untrusted data from confidential secret data.
- [ ] Source patterns are not overly broad and test receivers/types.
- [ ] Checked annotated formal parameters and DTO accessors.
- [ ] Accounted for input passing through aliases/wrappers.
- [ ] Rule does not mark static constants as tainted.
- [ ] Verified source `exact`/`focus` behavior via nested-call tests.

### B. Sinks and Propagation

- [ ] Identified the exact dangerous sink **argument**, not merely the method name.
- [ ] SQL sinks match SQL text without flagging `PreparedStatement` data binding.
- [ ] Shell sinks distinguish `shell=True` from argument-vector APIs.
- [ ] SSRF sinks pinpoint the URL/destination argument.
- [ ] XSS sinks separate HTML text, attribute, JS, URL, and CSS contexts.
- [ ] Deserialization sinks separate pickle/object execution from JSON parsers.
- [ ] Secret-leakage sinks reflect policies on logs, responses, and third-party sinks.
- [ ] Added tests for assignments, concatenation, branches, and opaque helpers.
- [ ] Verified collection/field/side-effect flows where used.
- [ ] Used custom propagators, labels, and interfile features only when engine-supported.
- [ ] Documented aliasing, reflection, and dynamic dispatch gaps.
- [ ] Avoided enabling `taint_unify_mvars` arbitrarily and dropping renamed flows.

### C. Sanitizers and Guards

- [ ] Every sanitizer carries a **concrete contract for its sink context**.
- [ ] Never treated `trim`/`lower`/URL parse/base64 as general security sanitizers.
- [ ] Never treated manual SQL escaping as equal to parameter binding.
- [ ] Never treated `checkRole` as an SQLi sanitizer.
- [ ] Tested sanitizer `exact` behavior with positives and negatives.
- [ ] Tested re-taint after sanitization and conditional branches.
- [ ] Side-effect sanitizers actually mutate targets and have matching tests.
- [ ] SSRF guards inspect redirects, DNS/addresses, and connect-time policies.
- [ ] Dynamic identifier allowlists restrict solely to app-controlled literals.
- [ ] Never removed guards from models just to silence noisy alerts.

### D. Rule Testing and Detection Quality

- [ ] Rule YAML has stable ID, severity, message, and metadata.
- [ ] `semgrep --validate` passes on the pinned tool version.
- [ ] `semgrep --test` includes minimal `ruleid`/`ok` fixtures.
- [ ] Positive source→sink controls trigger as expected.
- [ ] Safe negative controls with binding/encoding stay silent.
- [ ] Rules test framework wrappers and source variants.
- [ ] Tested SQLi, XSS, SSRF, and command injection per threat model.
- [ ] Ran with exact CE/Pro engine matching capabilities and license.
- [ ] Verified language parsers and supported syntax.
- [ ] Scanner did not time out or ignore critical modules.
- [ ] Logged FPs/FNs as regression fixtures.
- [ ] Reviewers inspect traces rather than reading severity alone.
- [ ] Reported precision/recall metrics strictly for the evaluated fixture set.

### E. CI/CD and Remediation

- [ ] Rule packs are protected via reviews, owners, and version control.
- [ ] PR edits to rules, suppressions, or CI receive security-owner review.
- [ ] Untrusted PR code never runs on runners holding production secrets.
- [ ] Source SHA, scanner version, and rule version appear in reports.
- [ ] CI separates `PASS`, `FAIL`, `REVIEW`, `INCOMPLETE`, and `COVERAGE_GAP`.
- [ ] Findings are never masked by un-gated `continue-on-error`.
- [ ] JSON/SARIF reports enforce ACLs, retention, and redaction.
- [ ] Deduplicated Semgrep/CodeQL alerts into canonical instances with provenance.
- [ ] Patches address root causes per sink semantics (SQL bind, text rendering, URL guards).
- [ ] Post-fix, positive rule fixtures still catch unsafe code.
- [ ] Patched code paths no longer carry vulnerable source→sink flows.
- [ ] Integration tests verify functional behavior and tenant/object permissions.
- [ ] ZAP/DAST runs strictly on authorized environments, scopes, and synthetic data.
- [ ] Findings never close merely because scanners were disabled or files excluded.
- [ ] Suppressions and risk exceptions track reviewers, rationales, and expiries.
- [ ] Scheduled updates exist for engines, rulesets, framework models, and fixtures.

## References

- [Semgrep — Taint analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — sources, sinks, sanitizers, propagators, labels, `exact`, and side effects.
- [Semgrep — Rule syntax](https://semgrep.dev/docs/writing-rules/rule-syntax/) — YAML rules, matching operators, metavariables, and metadata.
- [Semgrep — Testing rules](https://semgrep.dev/docs/writing-rules/testing-rules/) — `ruleid`/`ok` annotations, `semgrep --test`, and fixture guides.
- [Semgrep — Writing custom rules](https://semgrep.dev/docs/writing-rules/overview/) — rule design and review.
- [Semgrep — CLI reference](https://semgrep.dev/docs/cli-reference/) — `validate`/`scan`/`test` commands and version-specific output options.
- [Semgrep — Understanding Semgrep Pro versus Community Edition](https://semgrep.dev/docs/semgrep-code/semgrep-pro-vs-oss/) — engine/feature boundaries; cross-check with current licensing.
- [CodeQL — Analyzing data flow in Java and Kotlin](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-java/) — dataflow, taint tracking, and path queries.
- [CodeQL — Analyzing data flow in JavaScript and TypeScript](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-javascript-and-typescript/) — comparing JS/TS models.
- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — parameterized queries, allowlists, and escaping.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — context-specific output encoding.
- [OWASP — Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — destination validation and network controls.
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — validation vs. sanitizer boundaries.
- [OWASP ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — spidering, passive analysis, and limitations.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — scope-bound runtime verification.
- [MITRE CWE-89 — SQL Injection](https://cwe.mitre.org/data/definitions/89.html) — weakness definition.
- [MITRE CWE-78 — OS Command Injection](https://cwe.mitre.org/data/definitions/78.html) — command injection definition.
- [MITRE CWE-918 — SSRF](https://cwe.mitre.org/data/definitions/918.html) — SSRF definition.

**Key takeaway:** A strong Semgrep **taint rule** starts from a **clear threat model**, identifies framework **data sources**, tracks **value propagation**, and alerts only when taint reaches the **exact dangerous sink argument** without matching protection. **A sanitizer is not any function named "validate"**; it must be proven safe for that context. **CE/Pro and engine modes govern source-to-sink reach**, so zero findings never proves zero bugs. Combine **positive/negative rule fixtures, scanner-health checks, code review, and authorized runtime tests** to manage false positives/false negatives, verify remediation, and run Semgrep alongside CodeQL and ZAP in CI/CD.
