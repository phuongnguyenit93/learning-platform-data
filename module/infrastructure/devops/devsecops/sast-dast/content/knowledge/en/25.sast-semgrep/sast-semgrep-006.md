# Writing Vulnerable Samples, Safe Samples, and Testing Rules

## Lesson Objectives

A Semgrep rule can look completely reasonable on paper yet **fail to detect the code snippet it is supposed to catch**, or over-report too many snippets that are actually safe. Simply writing YAML and seeing the command succeed is not enough: a rule author must prove that the rule **catches vulnerable patterns**, **does not falsely flag safe patterns**, and continues working after framework changes, refactoring, or Semgrep upgrades.

This lesson belongs to the **SAST with Semgrep** chapter of the **DEVSECOPS_SAST_DAST** module. Per the module's goals, learners distinguish SAST (static source analysis) from DAST (testing running applications); practice reading, verifying, and handling false alerts; and integrate checks from **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. The focus here is the methodology for **designing positive/negative samples, writing fixtures, and running regression tests for Semgrep rules**; do not treat static match results as proof that an attack occurred at runtime.

After this lesson, you can:

- Define a **rule contract**: what must be reported, what must not be reported, and why.
- Write a Semgrep **structural matching** rule for a banned API, together with **vulnerable/safe** samples.
- Create an illustrative **taint** rule for source → sink and recognize dataflow modeling boundaries.
- Use **ruleid** and **ok** fixture annotations to test both positive and negative scenarios; know when to record unsupported cases.
- Distinguish **rule testing** from **scanning a real application**, **false positive** from **false negative**, and syntax errors from zero findings.
- Organize a fixture suite covering direct cases, intermediate variables, wrappers, sanitizers, multiple languages, and edge cases.
- Measure precision/recall on an independently labeled set, triage match errors, tune rules, version rules, and configure CI gates.
- Write acceptance criteria so custom rules are never silently disabled when pipelines change.

## 1. Semgrep Rules Are Also Code That Must Be Tested

When building a normal feature, developers have:

- Function **inputs**.
- **Expected output**.
- **Unit tests** to prevent regressions.

SAST rules have three corresponding components:

| Programming component | Semgrep rule component |
| --- | --- |
| Function specification | Rule ID, detection conditions, languages, severity, message |
| Test input | Vulnerable and safe code snippets |
| Expected output | Line locations to alert on or ignore |
| Test runner | Semgrep rule test command, test pass/fail report |
| Regression | Retaining fixtures when editing rules or upgrading the engine |
| Release policy | Promoting only tested rules into appropriate CI profiles |

For a rule banning an API call, testing may take just two lines of code. For a rule detecting untrusted data flowing into a dangerous sink, you need samples with **source, propagation, sink**, and paths that do not reach the sink, along with safe alternatives.

~~~mermaid
flowchart TD
    A["Security requirement"] --> B["Rule contract: must report / must not report"]
    B --> C["Write rule YAML"]
    B --> D["Vulnerable samples (positive)"]
    B --> E["Safe samples (negative)"]
    C --> F["Semgrep rule tests"]
    D --> F
    E --> F
    F --> G{"Expected matches accurate?"}
    G -->|No| H["Fix rule or fixture labels, record cause"]
    H --> F
    G -->|Yes| I["Pilot on representative code"]
    I --> J["Triage FP/FN, CI profile, regression"]
~~~

**Two different questions:** "Does Semgrep run?" is a **technical check**; "does the rule detect accurately and produce actionable output?" is a **security/quality check**. A valid YAML file can still detect the wrong intent.

## 2. Start with a Rule Contract, Not a Regex

A concise rule contract should define:

1. **Target:** which language, framework, or API is being controlled?
2. **Must-report conditions:** which code structure or data path is a violation?
3. **Must-not-report conditions:** safe patterns, test regions, API variants, or valid controls?
4. **Expected location:** the API call line, source, sink, or another AST node?
5. **Finding meaning:** a warning needing review or a high-certainty detection?
6. **Limitations:** dynamic dispatch, wrappers, external libraries, cross-file flow, undeployed code?
7. **Evidence to retain:** rule ID, file/line, commit, and trace if supported by the engine.
8. **Owner/tests:** who maintains the rule, who reviews false positives, and when it gets upgraded?

Illustrative contract example:

~~~yaml
rule_contract:
  id: org.javascript.no-eval
  intent: "Do not call eval directly in production JavaScript source"
  target_languages: ["javascript", "typescript"]
  must_report:
    - "eval(userInput)"
    - "eval('1 + 1')"
  must_not_report:
    - "JSON.parse(input)"
    - "String(input)"
    - "Strings or comments containing the word eval without calling it"
  limitations:
    - "Does not cover every form of dynamic execution"
    - "Does not verify runtime exploitability"
  owner: "application-security"
~~~

This is an **internal contract model**, not native Semgrep configuration. In this example, the team **bans calling `eval` even with constants**, so `eval('1 + 1')` **remains a positive**; you must not arbitrarily mark it negative just because the input is not user-supplied. If the requirement is only to find **user-controlled data flowing into `eval`**, you must write a **separate dataflow rule**.

### Positive and Negative Samples Should Be Symmetric

| Scenario | Expected label | Reason |
| --- | --- | --- |
| Direct call `eval(variable)` | Positive | Violates policy banning `eval` |
| Direct call `eval('constant')` | Positive | Bans API regardless of input source |
| `JSON.parse(text)` | Negative | Parses JSON, does not call `eval` |
| A string `"eval(input)"` | Negative | String literal only, not a call |
| Comment mentioning `eval` | Negative | Does not execute a call |
| Wrapper executing dynamic code without calling `eval` directly | Out of current coverage | Requires an additional rule if in scope |

Label according to **the contract itself**, not a gut feeling that "this snippet looks dangerous."

## 3. Structure of a Rule + Fixture Suite in a Repository

An **illustrative** layout:

~~~text
security/
  semgrep/
    rules/
      no-eval.yml
      flask-command-flow.yml
    tests/
      no-eval.js
      flask-command-flow.py
    README-for-team (if permitted by project structure)
ci/
  security/
    test-semgrep-rules.sh
    run-semgrep.sh
~~~

These directory and script names are an **example design**, not files guaranteed to exist in a given project. To avoid confusion between layout and how a runner discovers fixtures, you can **place test targets next to rules** or pass **explicit target paths** per your CLI's syntax. Semgrep versions can change fixture discovery; check the help/documentation of the pinned version.

### Three Distinct Types of Data

- **Rule YAML:** defines the conditions the scanner should match.
- **Fixture code:** sample code labeled with expected matches; not production code.
- **Scan output:** actual findings detected by Semgrep on fixtures or a source repository.

Never overwrite **fixtures** with output, and never treat a **scan result from `main`** as the expected answer without review. Keep intentionally unsafe samples inside **dedicated test directories** so the team never accidentally copies them into implementations.

## 4. Example A — Writing a Structural Rule Banning `eval`

### 4.1. Rule YAML

~~~yaml
rules:
  - id: org.javascript.no-eval
    languages: [javascript, typescript]
    severity: ERROR
    message: >-
      Do not call eval directly. Switch to a dedicated parser or API
      appropriate for the data being processed.
    pattern: eval(...)
    metadata:
      category: security
      cwe:
        - "CWE-95: Improper Neutralization of Directives in Dynamically Evaluated Code"
      confidence: HIGH
~~~

**Explanation**:

- **id:** rule identifier; keep it stable to diff findings and rule tests.
- **languages:** parser applied for JavaScript/TypeScript.
- **severity:** importance label assigned by the author; **does not prove exploitability**.
- **pattern: eval(...)**: matches the syntax of an `eval` call, not a plain-text regex string search.
- **...** is Semgrep's ellipsis in patterns, representing an appropriate syntactic span; check matcher behavior on each code form.
- **metadata:** used for classification/triage; CWE is not runtime proof.

### 4.2. Vulnerable Sample Code — Intentionally Unsafe

~~~javascript
function evaluateExpression(userInput) {
  // Policy violation example: DO NOT use in production.
  return eval(userInput);
}

function evaluateConstant() {
  // Still violates the "ban all eval calls" contract.
  return eval("1 + 1");
}
~~~

You **do not need** an attack payload to test this rule: the presence of an **eval(...)** call is what the contract wants to detect. In real security terms, actual impact depends on input and context, so during triage do not assume "remote code execution occurred."

### 4.3. Safe Sample Code with JSON Data

~~~javascript
function parseProfileJson(jsonText) {
  const parsed = JSON.parse(jsonText);
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new TypeError("Profile must be an object");
  }
  return parsed;
}
~~~

`JSON.parse` is an API for **JSON data**, not executing JavaScript expressions like `eval`. However, **parsing JSON safely does not prove the object is allowed to hold arbitrary fields**; if the data flows into business logic, you still must validate schema, size, permissions, and types.

### 4.4. Fixture Using `ruleid`/`ok` Annotations

~~~javascript
function testExamples(input) {
  // ruleid: org.javascript.no-eval
  eval(input);

  // ruleid: org.javascript.no-eval
  eval("1 + 1");

  // ok: org.javascript.no-eval
  JSON.parse(input);

  // ok: org.javascript.no-eval
  const sample = "eval(input) is only text";

  // ok: org.javascript.no-eval
  const value = String(input);
  return [sample, value];
}
~~~

In the fixture:

- **ruleid: ID** before a line means **the rule is expected to report** on that line.
- **ok: ID** means **the rule is expected not to report** on that line.
- **Rule ID** must match the YAML under test exactly.
- Annotations use the fixture language's comment syntax: **//** in JavaScript, **#** in Python.

For clarity, place the annotation **immediately before the target line** and avoid placing multiple match positions on a single line where the test harness might count differently than expected. Semgrep compares actual matches against annotations; seeing the test runner exit 0 is insufficient if target files were never discovered.

## 5. How Does Running Rule Tests Differ from Running a Regular Scan?

**Rule testing** compares match results against expected labels in fixtures. **Scanning** applies rules to real code, which usually lacks those expected annotations.

Version-check example commands:

~~~bash
semgrep --version
semgrep test --help
~~~

The **semgrep test** command is Semgrep's rule-testing mechanism; syntax for choosing rule files, test targets, supported flags, and fixture auto-discovery must be **verified against the pinned Semgrep version**. Depending on layout, an illustrative invocation:

~~~bash
# Example: rules/tests arranged per the current CLI's layout.
semgrep test --config ./security/semgrep/rules
~~~

If your project layout puts targets in a separate directory, specify **test targets** as supported by your CLI version; do not assume that command automatically finds every file in `tests/`. In actual runs, verify **how many rules and test files were discovered**. A run that "passes" because zero fixtures were found has no acceptance value.

Scanning project code (not checking annotations):

~~~bash
semgrep scan --config ./security/semgrep/rules \
  --json --output ./security-reports/semgrep-findings.json
~~~

Directory and file paths are **assumptions to be created by the project**; CLI flags can vary across versions/editions, so check `--help` and commands in the pinned environment before integrating. Never ship intentionally unsafe sample code to production just to "test a rule."

### Comparison Table

| Task | Input | Output to inspect | Allowed conclusion |
| --- | --- | --- | --- |
| Validate YAML | Rule config | Parse/schema errors | The rule is syntactically readable |
| **Rule test** | Rule + annotated fixtures | Expected vs. actual matches, pass/fail | The rule fits **the labeled examples** |
| **Repository scan** | Rules + real code | Findings, parse errors, scan scope | Signals needing triage within the scanned scope |
| **Integration/DAST** | Running app + fixtures/roles | HTTP/DOM/side effects | Runtime behavior in the test context |

A passing rule test **does not certify the application is secure**. A repository scan with zero findings **does not certify the rule covers all variants**. And Semgrep flagging a line of code does not prove a runtime exploit occurred.

## 6. Fixtures Must Not Contain Only One Positive

A rule banning an API may need at least four layers:

1. **Basic positive:** common syntactic form that must match.
2. **Variant positives:** different formatting, parameters, intermediate variables, or wrappers within the contract.
3. **Basic negative:** safe API, or strings/comments resembling dangerous code.
4. **Boundary negatives:** similar-sounding names, controlled data, test-only exceptions, or verified framework wrappers.

Example questions for a test matrix:

| Group | Scenario | Expectation for `no-eval` rule |
| --- | --- | --- |
| Positive | `eval(userInput)` | Match |
| Positive | `eval('2 + 2')` | Match because policy bans all `eval` |
| Negative | `JSON.parse(data)` | No match |
| Negative | String containing the word `eval` | No match |
| Negative | Comment merely mentioning `eval` | No match |
| Boundary | `globalThis.eval(expr)` | Verify matcher behavior and decide scope |
| Boundary | Indirect wrapper calling dynamic execution | Do not assume the current rule covers it |
| Boundary | `.tsx` or `.jsx` files | Check `languages`/parser and actual syntax |

Do not write tests to **force a rule to PASS by deleting hard cases**. If requirements call for catching additional variants, add patterns or separate rules with matching tests; if out of scope, document the limitation clearly.

## 7. Example B — Taint Rule for HTTP Data Reaching an OS Command

When the goal shifts from **banning an API regardless of input** to **flagging untrusted data paths**, structural patterns can be too noisy or insufficient. A **taint** rule attempts to distinguish:

**Source (untrusted source) → Propagation (flow) → Sink (dangerous operation)**.

Learning scenario example: a Flask route reads a query parameter and passes it directly into **os.system**. This is intentionally unsafe code for testing **SAST**, not a service to deploy and actively attack.

### 7.1. Illustrative Taint Rule

~~~yaml
rules:
  - id: org.python.flask-command-flow
    languages: [python]
    severity: ERROR
    message: >-
      Data from a Flask request may reach os.system.
      Verify the source, dataflow, and use an API that
      does not invoke a shell when unnecessary.
    mode: taint
    pattern-sources:
      - pattern: request.args.get(...)
    pattern-sinks:
      - pattern: os.system(...)
    metadata:
      category: security
      cwe:
        - "CWE-78: Improper Neutralization of Special Elements used in an OS Command"
      confidence: MEDIUM
~~~

Meaning:

- **mode: taint:** instructs the engine to track data from source to sink per its model.
- **pattern-sources:** call reading a request query value.
- **pattern-sinks:** `os.system` call to monitor.
- No generic sanitizer is declared in the example because no proven method makes arbitrary input safe for a **shell command**.

**This is an illustrative rule with very narrow source/sink definitions**; it does not cover every Flask API, subprocess API, aliases/imports, interprocedural code, or other command-execution forms. Taint behavior, interprocedural capability, and trace output depend on **the actual engine, version, and configuration**. Run rule tests before treating it as a production rule.

### 7.2. Vulnerable Sample — Direct Flow

~~~python
from flask import Flask, request
import os

app = Flask(__name__)

@app.get("/demo")
def demo():
    user_command = request.args.get("cmd", "")
    os.system(user_command)  # SINK: Do not use in production.
    return "demo"
~~~

Data path:

~~~text
request.args.get("cmd", "")
    → user_command
    → os.system(user_command)
~~~

We have a clear source and a clear sink. If the rule matches the requirement, it must report the **os.system(user_command)** line. A SAST result showing source/sink is not proof of a successful exploit request; remediation is removing the ability to run arbitrary shell commands.

### 7.3. Safe Sample — Not Executing Input as a Shell Command

~~~python
from flask import Flask, request
import subprocess

app = Flask(__name__)

@app.get("/preview")
def preview():
    text = request.args.get("text", "")
    if not isinstance(text, str) or len(text) > 120:
        return "Invalid text", 400

    # Example using a fixed program, passing input as an argument.
    result = subprocess.run(
        ["/usr/bin/printf", "%s", text],
        check=True,
        capture_output=True,
        text=True,
        timeout=3,
    )
    return result.stdout, 200
~~~

In this example, the user **does not choose the program name or shell syntax**; the program is fixed and input is passed as an argument list, without `shell=True`. This is a **mitigation for command injection**, not advice that web apps should invoke `subprocess` to display text. In real products, if you only need to echo/render text, **handle it directly in Python/the framework** and apply context-appropriate output/response controls.

### 7.4. Positive and Negative Fixture for the Taint Rule

~~~python
from flask import request
import os
import subprocess

def direct():
    value = request.args.get("cmd", "")
    # ruleid: org.python.flask-command-flow
    os.system(value)

def local_propagation():
    raw = request.args.get("cmd", "")
    formatted = raw.strip()
    # ruleid: org.python.flask-command-flow
    os.system(formatted)

def constant_case():
    # ok: org.python.flask-command-flow
    os.system("echo fixed")

def argument_list():
    value = request.args.get("text", "")
    # ok: org.python.flask-command-flow
    subprocess.run(["/usr/bin/printf", "%s", value], check=True)
~~~

Because the rule contract is **"Flask query value reaching `os.system`,"** `constant_case` is **negative for this taint rule**, even if the team has a **separate** rule banning all `os.system` calls. Do not mix two requirements into one label set and then blame the scanner.

**The `formatted = raw.strip()` case:** `strip()` does not turn input into shell-safe data. In the rule's model, this is a propagation step, not a sanitizer; verify whether the engine recognizes the flow properly.

### 7.5. A Case the Rule May Not Track

~~~python
def read_command():
    return request.args.get("cmd", "")

def run_command(command):
    os.system(command)

def call_chain():
    command = read_command()
    run_command(command)
~~~

Interprocedural paths depend on analysis scope and engine capabilities; do not assign an expected **ruleid** without verifying that your version can track that path and that the rule contract requires it. This is a **coverage evaluation case** to include in boundary tests or flag as follow-up work, not omit from security requirements.

## 8. Two Rule Types Solve Two Different Requirements

| Criterion | Structural rule: ban `eval` | Taint rule: HTTP → `os.system` |
| --- | --- | --- |
| What to detect | API call regardless of input | Data from a specific source reaching a sink |
| Needs to understand source? | No | Yes |
| Can flag constants? | Yes, if calling banned API | No, per the stated taint contract |
| Positive sample | `eval(userInput)`, `eval('constant')` | `request.args.get(...)` → `os.system(...)` |
| Negative sample | `JSON.parse(input)` | `os.system('constant')` or argument-list API |
| Primary limitations | Wrappers/aliases/indirect calls | Dataflow model, aliases, helpers, sanitizers, interfile |
| Triage | "Is this API banned?" | "Does this input reach the sink, and what guards protect it?" |

**Do not turn a structural rule into a taint rule merely by changing its message.** If a rule only matches `os.system(...)`, it can flag calls with literals. If the rule contract asks only for flows from Flask, matching every `os.system` creates false positives relative to the contract.

~~~python
def fixed_diagnostic():
    os.system("echo fixed")  # Positive for "ban all os.system".

def dynamic_diagnostic():
    value = request.args.get("cmd", "")
    os.system(value)         # Positive for the Flask taint rule.
~~~

Both rule types are valid **when their goals are stated honestly**; do not use results from one type to claim compliance with the other's contract.

## 9. Safe Samples Are Not Just "Renaming the API"

The snippet below may evade a rule looking specifically for **eval(...)** syntax, yet is not inherently safe:

~~~javascript
// Do not use in production: illustrates an indirect call only.
window["eval"](userInput);
~~~

If it still executes user-controlled content, **the risk is not mitigated**. Labeling it negative merely because the matcher misses it hides a false negative.

Three levels of "safe" must be distinguished:

1. **Does not match the current rule:** technical outcome.
2. **Does not violate the rule contract:** conclusion within the agreed scope.
3. **No related vulnerability remains:** broader conclusion requiring review and possibly runtime tests.

### SQL Parameterization Example

Java/Spring code building an SQL query via string concatenation—**unsafe**:

~~~java
List<User> searchUsers(String name) {
    String sql = "SELECT id, name FROM users WHERE name = '" + name + "'";
    return jdbcTemplate.query(sql, userMapper);
}
~~~

Fixed using parameter binding:

~~~java
List<User> searchUsers(String name) {
    String sql = "SELECT id, name FROM users WHERE name = ?";
    return jdbcTemplate.query(sql, userMapper, name);
}
~~~

The difference is not just "having a `?`," but that the SQL template and values passed to the API **actually bind parameters**. A custom Semgrep rule targeting **query text concatenated with input** needs tests for both patterns and corresponding wrappers. If a rule matches only the name `query(...)`, it flags safe code and fails the requirement. Dataflow rules may still need appropriate framework models.

## 10. Fixture Annotations and Their Meanings

Rule tests typically use **ruleid** for positives and **ok** for negatives. The rule ID in the comment must match the YAML rule.

| Annotation | Expectation | When to use |
| --- | --- | --- |
| **ruleid: org.example.rule** | Finding present on the marked line | Code snippet must match |
| **ok: org.example.rule** | No finding on that line | Safe or out-of-scope sample |
| **todoruleid: ...** | Desired detection currently missing, depending on test harness | Track open false negatives |
| **todook: ...** | Unwanted alert currently firing, depending on test harness | Track open false positives |

Handling of **todo** markers can depend on the Semgrep/test-runner version. They **must not be used to turn important security gaps into a green gate with no tracking ticket**. For mandatory checks, prefer **ruleid/ok** for committed requirements.

~~~python
from flask import request
import os

def sample():
    # ruleid: org.python.flask-command-flow
    os.system(request.args.get("cmd", ""))

    # ok: org.python.flask-command-flow
    os.system("echo fixed")
~~~

Place the annotation **immediately before the target line** so the rule test can compare against it. For multi-line statements or lines with multiple matches, check your runner's primary-location/count conventions and write unambiguous fixtures.

### When Expected Locations Shift

- Check whether Semgrep emits the **primary match** at the source or sink for that specific rule.
- Check whether a formatter wrapped an expression across multiple lines.
- Compare engine/version and rule diffs.
- Move an annotation only when the semantics/expectation genuinely did not change, and document why.
- If the tool reports **0 tests discovered**, do not treat the rule test as PASS.

## 11. Positive/Negative/Boundary Matrix for a Taint Rule

| Case | Data path | Expectation per contract |
| --- | --- | --- |
| T-01 | `request.args.get(...)` → `os.system(...)` | Positive |
| T-02 | Request value → intermediate variable → `os.system` | Positive |
| T-03 | Request → `strip()` → `os.system` | Positive: `strip` is not a shell sanitizer |
| T-04 | Literal → `os.system` | Negative per taint contract |
| T-05 | Request → `subprocess.run([...], shell=False)` | Negative for this sink |
| T-06 | Request → helper in another file → `os.system` | Advanced, depends on engine/interfile |
| T-07 | `request.form` instead of `request.args` | Uncovered if source not declared |
| T-08 | Alias/import renaming source/sink | Verify matcher behavior |
| T-09 | Unreachable branch per code condition | Depends on control-flow analysis |
| T-10 | User-sourced data stored in DB | Requires additional source model |

When you want T-07/T-08/T-10 reported, you must **expand the specification and patterns/models**, then add regression tests. Do not blame the engine when the rule only declares `request.args.get` as a source.

### Sanitizers Are Very Easy to Mis-Model

~~~python
def some_handler():
    cmd = request.args.get("cmd", "")
    cmd = cmd.strip().replace("\n", "")
    os.system(cmd)
~~~

Do not treat `strip()` or `replace()` as a sanitizer sufficient to make data safe for a shell command. The preferred fix is **not running an arbitrary shell**, choosing a fixed operation, and passing input as data/arguments. Adding overly broad `pattern-sanitizers` can cause Semgrep to miss real flaws across the board—**false negatives caused by rule design**.

## 12. Debugging a Failing Rule Test Step by Step

When a Semgrep test fails, do not rush to delete annotations or lower severity. Identify the mismatch category first.

~~~mermaid
flowchart TD
    A["Rule test FAIL"] --> B{"YAML parse/schema/language error?"}
    B -->|Yes| C["Fix config, rule ID, pattern syntax"]
    B -->|No| D{"Expected positive missing a match?"}
    D -->|Yes| E["False negative: check pattern/source/sink/flow"]
    D -->|No| F{"Expected negative matched?"}
    F -->|Yes| G["False positive: inspect contract/guard/context"]
    F -->|No| H["Compare location, count, fixture discovery, version"]
    C --> I["Rerun all positives + negatives"]
    E --> I
    G --> I
    H --> I
    I --> J["Pilot on representative code"]
~~~

### 12.1. YAML or Configuration Errors

Common causes:

- Bad YAML indentation, missing **rules**, wrong field name, or bad quoting.
- Two rules with **duplicate IDs** confusing fixture attribution.
- Declared language does not match test file, or parser does not support the syntax.
- Using a feature/flag unavailable in the pinned version.
- Fixture file placed where the test runner cannot discover it.

Fix the config/test setup before changing expected verdicts. **"Scanner failed to run"** is not "no issues found."

### 12.2. False Negative: Positive Not Detected

~~~javascript
// Under a policy banning all forms of eval, this case still needs review.
const result = window.eval(input);
~~~

If **eval(...)** does not match the variant above, it may be a **coverage gap in invocation forms**. Inspect AST matching in your Semgrep version, then decide whether to add a pattern or separate rule with a new fixture. Do not claim the rule covers every form of dynamic execution.

For taint rules, causes may include:

- Missing source/sink wrapper or import alias.
- Dataflow passing through a helper/interfile path the engine does not track.
- `pattern-sanitizers` modeled too broadly.
- File excluded or parser error.
- Code using reflection, dynamic dispatch, or unmodeled frameworks.

### 12.3. False Positive: Negative Flagged

A structural rule matching **$ELEMENT.innerHTML = $VALUE** will also flag:

~~~javascript
const helpHtml = "<strong>Help</strong>";
document.querySelector("#help").innerHTML = helpHtml;
~~~

If the contract is only to find **untrusted data flowing into an HTML parsing sink**, this is a false positive per the specification. Switch to a taint rule defining sources, sinks, and context-appropriate guards. **Do not exclude variables simply named `safe`/`trusted`**: a variable name does not prove data is safe.

### 12.4. Wrong Location/Count or Missing Fixtures

If a match is expected on line 15 but reported on line 16:

- Check that the annotation sits directly above the relevant call/sink.
- Check whether the pattern matches a multi-line expression.
- Check version differences and how the rule engine picks primary locations.
- Adjust the fixture only when the expected conclusion genuinely makes sense.
- Verify the test runner discovered **the exact number of rules and fixtures**.

### 12.5. Logging Rule Defects

| Field | Example |
| --- | --- |
| Rule ID | `org.python.flask-command-flow` |
| Tool version | CI pinned version |
| Fixture | T-03: request → strip → `os.system` |
| Expected | One finding at the sink |
| Actual | No finding |
| Error class | False negative or parse/coverage gap |
| Suspected cause | Propagation model or engine version |
| Action | Inspect rule/engine, add regression case |
| Owner | AppSec rule maintainer |

## 13. Do Not Confuse Rule Errors with Runtime Vulnerabilities

| Scenario | Result category | Next step |
| --- | --- | --- |
| Invalid YAML, scanner fails to start | Configuration failure | Fix YAML; do not report 0 findings |
| Positive fixture does not match | False negative in rule/test setup | Triage and improve rule |
| Negative fixture matches | False positive or wrong label | Review contract and code |
| Fixture fails to parse | Test data/parser failure | Fix fixture/syntax or scope |
| Rule test PASSES, repository scan empty | None found within scope | Does not prove security |
| Repository scan alerts, reviewer disproves | Finding false positive | Tuning or narrow suppression |
| Staging DAST shows different behavior | Runtime observation | Cross-check commit, deploy, and permissions |

Rule quality is part of DevSecOps, but **does not replace secure design, code review, functional testing, and DAST**.

## 14. Measuring Rule Quality on an Independently Labeled Set

Small fixtures check regressions, not a full large codebase. To measure effectiveness within the defined scope, use an independently reviewed **golden set**:

| | Truly violates contract | Does not violate contract |
| --- | ---: | ---: |
| **Rule alerts** | **TP** (True Positive) | **FP** (False Positive) |
| **Rule does not alert** | **FN** (False Negative) | **TN** (True Negative) |

### Formulas

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

\[
\text{False Positive Rate} = \frac{FP}{FP+TN}
\]

\[
F_1 = \frac{2 \times \text{Precision} \times \text{Recall}}
{\text{Precision}+\text{Recall}}
\]

Suppose **60 cases** are reviewed: 20 positives and 40 negatives. The rule accurately flags 16 positives, misses 4 positives, falsely flags 6 negatives, and stays silent on 34 negatives.

| Category | Count |
| --- | ---: |
| TP | 16 |
| FN | 4 |
| FP | 6 |
| TN | 34 |

Then:

- **Precision** = 16 / (16 + 6) ≈ **72.7%**.
- **Recall** = 16 / (16 + 4) = **80%**.
- **FPR** = 6 / (6 + 34) = **15%**.
- **F1** ≈ **76.2%**.

These are **illustrative numbers**, not real Semgrep performance data. When a denominator is zero, record the metric as **undefined/not applicable** per reporting convention rather than filling in 100%.

### Define the Counting Unit Before Scoring

One taint rule can produce multiple paths to a sink; a structural rule can match multiple callsites for one root cause. Decide:

- Is one **callsite** one case?
- Is one **source–sink pair** one case?
- Is one **root cause** one issue?
- Is one **fixture function** one case?

If annotations are per line while benchmarking is per root cause, establish a **clear mapping/dedup**. Do not treat every raw alert as an independent TP and miscalculate precision.

### Avoiding Bias

- Do not pull all positives from the output of the very rule being evaluated.
- Do not rely only on demo code with predictable variable names.
- Include samples across modules/frameworks and sanitized/anonymized code sources.
- Have labels confirmed by a reviewer independent of the rule author.
- Record parse errors/incomplete coverage **separately**; do not count them as true negatives.
- Keep a **holdout set** untouched during tuning to measure post-edit effectiveness.

## 15. What Do Rule Tests, Repository Scans, and DAST Answer?

~~~mermaid
flowchart LR
    A["Custom Semgrep rule"] --> B["Rule tests: matches fixtures properly?"]
    B --> C["Scan source revision"]
    C --> D["Triage code source/sink, guards, false positives"]
    D --> E["Fix + static regression"]
    E --> F["Deploy appropriate staging"]
    F --> G["API/browser/DAST checks behavior"]
    G --> H["Verify fixed and store evidence"]
~~~

**Semgrep:** provides static evidence of locations/structure/flow per the rule model. **CodeQL:** can complement with path queries/interprocedural models where appropriate. **ZAP:** inspects requests/responses against a deployed build, without automatically revealing all code paths or business policies.

For example, Semgrep flags SQL string concatenation. If ZAP reports no injection, do not call Semgrep a false positive: DAST may lack authentication, miss the endpoint, or fail to reproduce runtime conditions. Conversely, an HTTP 500 triggered by DAST does not prove SQL injection. Read the evidence and triage independently before linking the two.

## 16. TDD Workflow for Custom Semgrep Rules

A sustainable way to build rules is **test-driven development**: write desired cases first, see them fail as expected, write/fix the rule, and confirm older cases still pass.

### Step 1 — Document Security Condition and Labels

Example: "Do not allow direct `eval` calls in production source." Write a fixture with two positives and three negatives as in Section 4. Do not write the rule first and label fixtures to match its current output.

### Step 2 — Create the Minimal Rule

Write YAML with a stable rule ID, languages, severity, message, and **pattern matching the contract**. Do not optimize rare cases before tests or requirements exist.

### Step 3 — Run Rule Tests

Verify:

- The parser reads the rule and fixture.
- The rule test runner **discovers the exact number of files/cases**.
- Every positive labeled **ruleid** matches at the expected location.
- Every **ok** negative is not reported.
- No cases are skipped due to wrong language/scope.

### Step 4 — Expand Positives Based on Real Code

Add formatting variants, imports, aliases, helpers, input propagation, and **required** framework patterns. For taint rules, include cases passing sources across variables or functions where supported by the tool.

### Step 5 — Expand Negatives and Reduce False Positives

Add constants, safe parsers, guarded sinks, test-only code, or verified safe wrappers. **Never add a sanitizer just because one test failed**: prove the guard has the right semantics first.

### Step 6 — Pilot on a Representative Repository

Run the rule in **observe mode** on authorized code, comparing review verdicts, runtime, coverage, and alert triage load. Record cases the tool failed to parse rather than counting them as TNs.

### Step 7 — Prevent Regressions and Release

Add rule tests to the CI of the rules repository, pin the engine version, and roll out **warn → required** once quality is sufficient. Whenever a new false positive or false negative is verified, add a reproducing fixture **before editing the rule** so it does not recur.

~~~mermaid
flowchart LR
    A["Write rule spec"] --> B["Positive/negative fixtures"]
    B --> C["Rule test"]
    C --> D{"Any test fail?"}
    D -->|Yes| E["Fix rule/test after review"]
    E --> C
    D -->|No| F["Pilot on representative code"]
    F --> G["Measure FP/FN/coverage/runtime"]
    G --> H["Peer review + version"]
    H --> I["CI shadow → warn → required"]
    I --> J["Regression/upgrade tests"]
    J --> B
~~~

## 17. Integrating Rule Tests into CI/CD Without Swallowing Errors

A solid SAST pipeline separates two steps:

1. **Test custom rules:** verify YAML/rule logic against fixtures.
2. **Scan project source:** find alerts on the built revision, checking tool status and coverage.

If rule tests fail, do not continue treating scanner output as clean. If the repository scan hits parser errors, do not emit `findings=0` and pass.

### Illustrative GitHub Actions Workflow

~~~yaml
name: semgrep-rules-and-scan

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  semgrep:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - name: Check pinned Semgrep version
        run: semgrep --version
      - name: Test custom rules against labeled fixtures
        run: ./ci/security/test-semgrep-rules.sh
      - name: Scan application and collect report
        run: ./ci/security/scan-semgrep.sh
      - name: Evaluate scanner status and rule policy
        if: always()
        run: ./ci/security/evaluate-semgrep-gate.sh
~~~

This is a **structural skeleton**, not a ready-to-run pipeline: the assumed scripts must be built, Semgrep must be installed/pinned in CI, and rule paths/fixture discovery must be tested. For production, consider **pinning actions and tool images by reviewed commit SHA/digest**, granting least privilege, and denying untrusted PRs access to secrets.

### Contract for `test-semgrep-rules.sh`

~~~text
INPUT:
  - Semgrep version and rule pack revision
  - List of required rule IDs
  - Paths to labeled fixtures and expected case count

WORK:
  - Validate rule config and parser
  - Run rule tests per pinned CLI
  - Compare discovered vs. expected test counts
  - Report positive/negative mismatches and fixture parse errors

OUTPUT:
  - status: COMPLETED / FAILED_RULE_CONFIG / TEST_FAILURE / INCOMPLETE
  - count: rules tested, positive cases, negative cases, errors
  - artifact refs, run ID, source commit, and reviewer owner
~~~

**A test runner exiting 0 while discovering 0 fixtures is NOT a PASS.** If fixtures are missing due to wrong paths or runner failure, the status is **INCOMPLETE**. CI must check this condition before evaluating application findings.

### Contract for `scan-semgrep.sh`

~~~text
INPUT:
  - Repository commit and scan root
  - Tested rule profile/version
  - Required languages/modules, approved excludes

OUTPUT:
  - Findings JSON with rule IDs and source locations
  - Scan status, warnings/errors, parse failures
  - Files/modules analyzed, files excluded, missing required coverage
  - Time budget, runner status, and policy evaluation input
~~~

The scan command may exit non-zero because of **findings under options/policy** or **tool errors**. The gate must classify based on **CLI mode, actual reports, and logs**, not hardcode "non-zero = scanner error" or "zero = application safe."

## 18. Versioning, Regressions, and Rule Governance

A custom rule should be managed like **owned source code**:

| Item | Recommended policy |
| --- | --- |
| Rule ID | Stable; change when semantics shift significantly per policy |
| Source control | Rule YAML, fixtures, review comments, and changelog versioned |
| Tool version | Pin appropriate Semgrep version/edition, record in reports |
| Test cases | Positives/negatives/edges reviewed by both developer and AppSec |
| PR rule change | Includes test diff and rationale, not just message edits |
| FP suppression | Narrow by finding/path, with rationale and owner, reviewed on code changes |
| CI rollout | Shadow or warn before enforcing if new rule is noisy |
| Rule upgrade | Compare on identical code revision, profile, scope, baseline |
| Maintenance | Owner notified when framework/sink/source APIs change |
| Rollback | Stable rule version and test suite ready to restore |

### When Upgrading Semgrep Versions

1. Run **all rule tests** on old and new versions with identical fixtures.
2. Compare matches/non-matches, line positions, parse errors, and execution time.
3. Check whether engine or language parser semantics changed.
4. Compare findings on **the same commit/scope** of a representative repository.
5. Triage differences and update fixtures only with sound security justification.
6. Verify JSON/artifact schemas, report ingestion, and required checks.
7. Upgrade only after review; never change engine/rules without a baseline.

If alerts drop after an upgrade, the cause may be **better rules** or **lost coverage**. If alerts rise, the rule may detect more or generate false positives; do not automatically attribute all of them to new developer mistakes.

## 19. False Positives, False Negatives, and Suppression

A pattern rule banning an API can be intentionally designed to **alert broadly**: whenever the banned API appears, alert, even if the input is constant. That is **not a false positive** if the contract bans the API unconditionally.

Conversely, if the contract looks only for **untrusted input reaching a sink**, matching a constant can be a false positive. Judge according to **rule intent**, not severity/CWE.

### When Triaging a False Positive

- Inspect full code and context; never rely on function names.
- Check the data source and sink actually matched by the tool.
- Read guards/sanitizers/authorization **before the sink**, in the exact context.
- Confirm the rule model fits the framework.
- Write a **negative fixture** capturing the safety rationale.
- Refine the rule or create a **specific, justified, reviewed** suppression.

### When Triaging a False Negative

- Confirm the positive sample actually violates the contract.
- Locate whether the gap is in pattern syntax, source/sink, wrapper, or dataflow scope.
- Check that the file was scanned and parsed successfully.
- Add a reproducing **positive fixture** before fixing.
- If unsupported by the engine, record the coverage gap and add compensating controls: CodeQL queries, code review, API tests, or appropriate DAST.

### Do Not Use Suppression to Make Metrics Look Good

~~~text
Issue: A custom Semgrep rule misfires on a specific helper.
Wrong:
  - Disable the entire rule across all repos.
  - Delete difficult negative fixtures.
  - Mark a "risk accepted" finding as false positive.

Right:
  - Verify the helper genuinely protects source/sink.
  - Write a corresponding negative fixture.
  - Tune the rule or suppress narrowly with owner and review schedule.
  - Keep the full test suite to prevent introducing new false negatives.
~~~

**False positive:** the condition described by the rule poses no risk in the verified context. **Risk accepted:** a real risk remains but is accepted under authority/conditions; never merge the two categories.

## 20. Hands-On Exercise 1 — Designing Fixtures for a Rule Banning `eval`

Suppose the team has a policy: **"Do not call `eval` directly in JavaScript/TypeScript source."** Starting rule:

~~~yaml
rules:
  - id: org.javascript.no-eval
    languages: [javascript, typescript]
    severity: ERROR
    message: "Avoid direct eval"
    pattern: eval(...)
~~~

### Requirements

Write a fixture file with at least:

- **Three positive samples:** `eval(variable)`, `eval(constant)`, `eval(expression)`.
- **Three negative samples:** `JSON.parse(value)`, `String(value)`, a comment/string mentioning `eval`.
- One **boundary case**: `globalThis.eval(value)`, noting whether you verified if the rule matches and whether it belongs in policy.
- After running rule tests, record **rule version, positive/negative counts, and mismatches**.

### Reference Solution

~~~javascript
function ruleFixture(userInput) {
  // ruleid: org.javascript.no-eval
  eval(userInput);

  // ruleid: org.javascript.no-eval
  eval("1 + 1");

  // ruleid: org.javascript.no-eval
  eval(userInput + " ");

  // ok: org.javascript.no-eval
  const obj = JSON.parse(userInput);

  // ok: org.javascript.no-eval
  const text = String(userInput);

  // ok: org.javascript.no-eval
  const message = "eval(userInput) is text, not a call";

  return [obj, text, message];
}
~~~

**Note:** this is a learning fixture containing intentional policy violations; do not call this function in production. The **globalThis.eval** case must be tested separately on the pinned Semgrep version; do not blindly assign `ruleid` just because the name contains `eval`. If the organization bans all forms of dynamic execution, build additional rules/controls for forms outside this direct contract.

**Self-check question:** Why is `eval('1+1')` still positive? Because **the contract bans the API**, not only request-derived data.

## 21. Hands-On Exercise 2 — Reading and Fixing a Taint Test

Given a rule with source **request.args.get(...)** and sink **os.system(...)**. Examine the code:

~~~python
from flask import request
import os

def case_a():
    command = request.args.get("cmd", "")
    os.system(command)

def case_b():
    command = request.args.get("cmd", "").strip()
    os.system(command)

def case_c():
    os.system("echo ready")
~~~

### Questions

1. Which cases are positive under the source-to-sink contract?
2. Which case is negative under that contract?
3. Why is **strip()** not a valid shell-command sanitizer?
4. If `case_b` is not flagged, what must you check before adding patterns?
5. If organizational policy bans **all `os.system`**, how must the labels change?
6. If the engine cannot track a helper in another file, may that case be considered safe?

### Answers

**1.** **A and B** are positive per rule intent: external data reaches the sink. Verify actual matcher/taint-engine capability on the pinned version.

**2.** **C** is negative for a **taint rule reporting only Flask sources**, even though another policy might ban `os.system` altogether.

**3.** `strip()` only removes leading/trailing whitespace; it does not turn data into an **argument separated from shell syntax**.

**4.** First verify rule YAML, source pattern, sink pattern, parser, and dataflow propagation. Confirm the file was analyzed and the engine supports the call chain. Add the case to regression fixtures rather than dropping labels to force a PASS.

**5.** C becomes positive if the contract changes to **ban all `os.system`**. A structural rule may fit better then; that is a different requirement, not a bug in the old taint rule.

**6.** No. That is a **coverage gap** or false negative to address with models, complementary queries/tools, or review. **No finding is not proof of safety.**

## 22. Hands-On Exercise 3 — Computing Rule Quality and Fixing Rules

A team has 60 labeled cases: 20 violating the contract and 40 safe. After deduplicating by the proper unit, the rule raises 22 alerts, of which 16 are true and 6 are false.

### Questions

1. What are TP, FP, FN, and TN?
2. What are precision, recall, FPR, and F1?
3. If 6 FPs cost 12 minutes of review each, how much review time is spent?
4. If all 4 FNs occur in a **custom framework wrapper** not yet modeled, what will you change?
5. If the parser fails on 10 other cases outside those 60, may they be counted in TN?

### Answers

**1.** TP=16, FP=6, FN=4, TN=34.

**2.** Precision≈**72.7%**; recall=**80%**; FPR=**15%**; F1≈**76.2%**.

**3.** 6 × 12 = **72 minutes** of review for this sample, before discussion and fixes.

**4.** Check the framework model, source/sink wrappers, or interprocedural capability of the engine; add positive fixtures and rerun all negatives to avoid raising FP.

**5.** No. Parse failures are **unevaluated**, not true negatives. Fix the parser/scope or choose alternative checks and report a coverage gap.

## 23. Operational Scenario — Rule Tests PASSED, Yet CI Must Still Block

Situation:

~~~text
Rule tests:
  org.javascript.no-eval        PASS (3 positive, 3 negative)
  org.python.flask-command-flow PASS (2 positive, 2 negative)

Repository scan:
  Tool started: true
  JS files analyzed: 120/120
  Python files analyzed: 85/100
  Python parse errors: 15 files
  Findings: 0 from analyzed files

Proposed dashboard: "0 vulnerabilities, security PASS"
~~~

### Why Is This Dashboard Wrong?

- Rule tests PASSING only says **the labeled samples** were recognized correctly.
- The repo scan failed to analyze **15/100 Python files**.
- "0 findings" applies only to the **205 successfully analyzed files**, not the full required scope.
- If the 15 Python files are mandatory source/modules per policy, the gate must report **INCOMPLETE_SAST_COVERAGE** and resolve it before passing mandatory checks.

### Illustrative Internal Result Sample

~~~yaml
semgrep_check:
  run_id: "ci-demo-042"
  source_revision: "example-commit-42"
  tool_version: "pinned-version"
  rule_pack_revision: "rules-example-v4"

  rule_tests:
    status: "completed"
    rules_expected: 2
    rules_tested: 2
    positive_expected: 5
    negative_expected: 5
    mismatch_count: 0

  repository_scan:
    status: "partial"
    javascript_files_expected: 120
    javascript_files_analyzed: 120
    python_files_expected: 100
    python_files_analyzed: 85
    parse_error_files: 15
    findings_observed: 0

  gate:
    decision: "BLOCK"
    reason: "Required Python scope not fully analyzed"
    owner: "appsec-ci"
    next_action: "Fix parser/scan scope, rerun same revision"
~~~

This schema is **team-defined**, not native Semgrep output. It separates **rules passing tests**, **incomplete source scan**, and **gate decision**. Post-fix results must tie to the exact commit/ruleset and state actual coverage.

## 24. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing only a single vulnerable sample | False positives go undetected | Always include positive + negative + edge cases |
| Writing labels after seeing output, without a spec | Rule "passes" because expectations were bent to the scanner | Define the rule contract first |
| Calling every match an exploitable vulnerability | Wrong severity, noise inflation | Triage source/sink, guards, and runtime when needed |
| Calling non-matches safe | Missed false negatives | Review contract and expected positive variants |
| Confusing structural pattern with taint | Flags constants or fails to track sources | Pick rule mode matching the requirement |
| Treating `strip()`/`replace()` as shell sanitizers | Creates severe false negatives | Model real controls, avoid shell invocation |
| Putting annotation on a line different from match | Rule test reports spurious mismatch | Check primary finding location |
| Checking only test command exit 0 | 0 discovered fixtures still looks green | Verify expected rule/case counts |
| Counting syntactically invalid fixtures as TN | Artificially lowers FN rate | Record parse/coverage gaps |
| Running changed-file scans for interprocedural dataflow | Misses source/sink in other files | Match analysis scope to rule type |
| Skipping wrapper/import alias tests | False negatives outside simple fixtures | Add edge/real-world cases |
| Global suppression for one FP | Hides real flaws repo-wide | Suppress narrowly with review and expiry |
| Calling rule test PASS "app is secure" | Overstates evidence scope | Scan source and run runtime tests as needed |
| Using CodeQL/ZAP to grade Semgrep syntax | Compares mismatched targets | Each tool has its own unit of evidence |
| Disabling rules on slow CI without a fallback | Loses protection | Optimize profiles, schedules, measure coverage |
| Upgrading engine without retesting | Rules silently shift semantics | Pin version, rerun golden tests and pilot |
| Leaving rule scripts unprotected on untrusted PRs | Secret leaks / runner compromise | Least privilege, review, and isolation |
| Storing raw reports with secret tokens/source | Creates a new security incident | Redact, RBAC, retention |
| Watching only falling alert counts | Thinks rule improved when parser actually broke | Track TP/FP/FN, scan completion, scope |

## 25. Semgrep Rule Acceptance Checklist

**Specification**

- [ ] Unique rule ID, clear languages, and clear intent.
- [ ] Defined **must-report** and **must-not-report** conditions.
- [ ] Distinguishes **structural API ban** from **source-to-sink taint**.
- [ ] Documents engine, framework, wrapper, and interprocedural limits.
- [ ] Has an owner and a review process for false positives/negatives.

**Fixtures and Testing**

- [ ] Fixtures have **ruleid** for positives and **ok** for negatives.
- [ ] Rule IDs in annotations match the YAML.
- [ ] Includes direct, intermediate, safe alternative, and edge cases.
- [ ] Never marks safe merely because the scanner stayed silent or code renamed an API.
- [ ] Fixture files have valid syntax for the target parser/language.
- [ ] Test runner reads the expected **exact counts of rules and fixtures**.
- [ ] Every mismatch is classified as config, FP, FN, location, or coverage.
- [ ] Has an independently reviewed golden/holdout set.
- [ ] When editing a rule, all prior regression fixtures still pass.

**Results and Evidence**

- [ ] Reports include tool/version/ruleset, commit, and scan root.
- [ ] Findings include rule ID, file/line/message, and trace when supported by the engine.
- [ ] Does not infer runtime exploitability or certainty from CWE/severity.
- [ ] Evaluates precision/recall with a clear counting unit during pilot.
- [ ] Parser/build/scan errors are never treated as 0 findings.
- [ ] False positive and risk accepted produce distinct conclusions.

**CI/CD**

- [ ] Rule tests are a required check before publishing critical rules.
- [ ] Repository scans also check status and language/module scope.
- [ ] Scanner failures/timeouts/missing artifacts never auto-PASS.
- [ ] New rules follow an appropriate shadow/warn/required rollout.
- [ ] Has approvers, version pinning, changelog, and rollback.
- [ ] Reports are redacted with access control and retention.
- [ ] Untrusted PRs never execute rule scripts with production/staging secrets.

## Key Takeaways

**A Semgrep rule is only trustworthy when tested for both what it must detect and what it must not detect.** Write the contract first: which patterns **must alert** and which **must be safe**; build fixtures with **ruleid/ok**, run rule tests, classify mismatches, then pilot on representative code. Structural rules suit **API bans or syntax detection**, whereas taint rules suit **untrusted data sources reaching sinks**, provided sources/sinks/sanitizers and engine capabilities are modeled accurately. Do not equate passing tests with a secure application; keep reading code, triaging, using CodeQL/DAST when needed, tracking precision/recall, and deploying reviewed rules into CI/CD with **version management, coverage checks, and fail-safe handling when scanners fail**.
