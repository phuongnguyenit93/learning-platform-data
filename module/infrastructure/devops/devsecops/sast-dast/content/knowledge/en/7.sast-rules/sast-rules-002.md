# Designing Syntax-Matching Rules and Search Pattern Limitations

## Learning Objectives

After this lesson, you will be able to:

- Translate a hypothesis about insecure source code into a **SAST rule with clear scope and matching conditions**.
- Distinguish string search, regular expressions, and syntactic structure (AST) matching; understand the role of patterns, metavariables, and ellipses in Semgrep.
- Combine patterns using **AND/OR** logic, contextual conditions, and exclusions, while explaining why such filters can still miss vulnerabilities or produce false positives.
- Design positive/negative example suites, verify outputs, measure basic accuracy, and version rules in CI/CD.
- Recognize when **data flow (taint/data flow)** analysis, manual review, or DAST with OWASP ZAP is needed instead of continuing to expand syntax search patterns.

## 1. Context: Why Do We Need Syntax-Matching Rules?

In the **DEVSECOPS_SAST_DAST** module, SAST analyzes source code or code representations to find indicators that could lead to vulnerabilities. Tools such as **Semgrep** use rules describing code structures to detect; **CodeQL** queries a code database for syntactic, semantic, and data flow relationships depending on the language. **DAST** tools such as OWASP ZAP observe running application behavior over HTTP(S) interfaces. These three approaches complement each other, but results must be interpreted within their exact limits.

A **SAST rule** is not merely a keyword. It describes one or more conditions that source code must satisfy for the tool to emit a finding, for example:

> Find places where a Python application calls functions in the subprocess module with the shell=True option, so a reviewer can verify whether the command is built from trusted data.

This is a **risk signal**, not confirmation of a command injection vulnerability. A hardcoded command string can still be invoked with shell=True; conversely, a vulnerability may exist through a wrapper function or another API that the pattern does not match.

A useful rule must answer: **what structure does it detect, in what context, what does it exclude, where does it report, and how strong is the security meaning of the result?**

## 2. From Grep to Syntax Matching

### 2.1. Character String Search

Suppose a team wants to find eval calls in JavaScript and runs a text search for the string eval(.

~~~javascript
// TODO: review usage of eval(...) in legacy documentation
const example = "eval(userInput)";

function calculate(expression) {
  return eval(expression);
}
~~~

A simple string search can match comments, string literals, and real calls alike. It can also miss cases with extra spaces, line breaks, or different syntax not covered by the text matcher. **Regex** helps describe character variations, but does not inherently understand function calls, local variables, scopes, or data paths through a program.

### 2.2. Syntactic Structure Matching

An **AST (Abstract Syntax Tree)** is a structural representation of code after parsing. AST-based pattern matchers can recognize a function call expression regardless of differences in indentation or line wrapping.

Example Semgrep pattern:

~~~yaml
pattern: eval($EXPR)
~~~

Meaning:

- **eval** is the function name specified in the pattern.
- **$EXPR** is a metavariable representing a corresponding expression in the argument position; uppercase metavariable names are an easy-to-read convention.
- The rule looks for a **call structure** rather than character strings inside comments.
- The pattern does **not** know whether the argument originates from user input. Both eval("1 + 2") and eval(userInput) can match.

Conceptual workflow diagram:

~~~mermaid
flowchart LR
    A[Source code] --> B[Language-specific parser]
    B --> C[Syntactic structure]
    C --> D[Pattern conditions and context]
    D --> E[Candidate finding]
    E --> F[Verify semantics and impact]
    F --> G[Remediation decision]
~~~

**Note:** AST is the foundational concept; Semgrep uses its own parser and intermediate representation to match per language. Do not assume a pattern that works in Python transfers verbatim to JavaScript, or that the parser understands every macro, generated code, or dynamic invocation.

### 2.3. Three Distinct Assertion Levels

| Level | Question | Typical Evidence | Limitation |
|---|---|---|---|
| Lexical | Does the string shell=True appear? | Text/regex match | May be inside a comment, example, or string literal |
| Syntactic | Is there a subprocess.run call with shell=True? | Syntax tree, file/line location | Does not prove untrusted input |
| Data flow / semantic | Does user-controlled input reach the command execution site, and through what transformations? | Source, sink, data path, conditions | Model may miss sanitizers, aliases, execution paths, or runtime constraints |

Choose an analysis level proportional to the question. If you only want to audit usage of a dangerous API, a syntactic pattern is usually a sensible starting point. If you want to assert that untrusted input reaches that API, looking at the function name alone is insufficient.

## 3. Designing Rules from Security Hypotheses

A repeatable process consists of:

1. **State the exact threat:** e.g., "the application may pass a user-influenced command string to a shell."
2. **Select an observable signal:** calls to subprocess.run or subprocess.Popen containing shell=True.
3. **Choose language, API, and repo scope:** Python; modules containing the team's application code; avoid scanning build artifacts by mistake.
4. **Choose reporting location:** the API call site, where data enters the sink, or where configuration is declared? A finding needs a location actionable for developers.
5. **Prepare positive and negative examples:** cases that must alert, cases that must not alert, plus confusing-context cases.
6. **Define what the finding means:** "Review usage of shell=True" differs from "Exploited command injection."
7. **Test and tune:** evaluate false positives and missed cases before introducing the rule into CI.

Write criteria before writing YAML. Example:

| Criterion | Decision for Illustrative Rule |
|---|---|
| Issue name | Calling subprocess APIs with shell=True |
| Language | Python |
| Starting target | subprocess.run and subprocess.Popen |
| Desired outcome | Alert at the call site; require review of input source |
| Non-assertion | Do not conclude automatically that input variables are attacker-controlled |
| Known limitations | May miss aliases, wrappers, and multi-function command construction |
| Test data | Pairs of shell=True, shell=False, and a wrapper example |

## 4. Writing a Basic Semgrep Rule

Semgrep rules are typically stored as YAML. The first example intentionally covers **a single call**:

~~~yaml
rules:
  - id: py-subprocess-run-shell-true
    languages: [python]
    severity: WARNING
    message: "Detected subprocess.run with shell=True; verify the command source and why a shell is required."
    pattern: subprocess.run(..., shell=True, ...)
~~~

Fields:

- **rules:** list of rules in the configuration file.
- **id:** stable identifier linking findings to the rule and enabling cross-scan comparison.
- **languages:** language the parser must understand; here Python.
- **severity:** alert level set by the rule author, **not automatically the real severity** of every match location.
- **message:** what the handler should inspect; avoid claiming beyond the evidence.
- **pattern:** code expression to match; **...** represents intermediate syntactic elements that can be skipped depending on position and language.

The pattern above targets calls containing the keyword argument **shell=True**, even when the function takes additional arguments. In Semgrep, the ellipsis has its own syntactic meaning, not the regular expression .*. Argument names and values must parse as valid syntax in the target language.

Expected examples:

~~~python
import subprocess

filename = request.args["file"]  # assumed inside a web handler

# Expected detection: review filename source and shell risk.
subprocess.run("convert " + filename, shell=True, check=True)

# Still expected detection: constant command, because the rule looks for shell=True config.
subprocess.run("echo READY", shell=True)

# Does not match this pattern: no shell=True.
subprocess.run(["echo", "READY"], check=True)
~~~

**Why alert on the second line?** The rule looks for **API call style**, not a malicious data flow. This might be a false positive if the reader expects the rule to report only confirmed vulnerabilities; yet it is a true positive if organizational policy requires reviewing all shell=True usages. **Ground truth definitions must align with the rule's stated goal.**

### 4.1. Expanding the API Set with OR

To cover both run and Popen, use **pattern-either**:

~~~yaml
rules:
  - id: py-subprocess-shell-true
    languages: [python]
    severity: WARNING
    message: "Subprocess call uses shell=True; verify command source and input controls."
    pattern-either:
      - pattern: subprocess.run(..., shell=True, ...)
      - pattern: subprocess.Popen(..., shell=True, ...)
~~~

One matching branch is enough for the rule to fire. Related APIs can be added once real test cases exist. Avoid putting every "dangerous-looking" function into one rule if each has different semantics and remediation.

**Limitation:** A rule like this focuses on direct API call syntax. Wrappers like run_legacy_command(command), calls through function variables, transformed module names, or other languages may not match; recognizing import aliases depends on the parser, name normalization, and syntax. Test against your own project's code instead of assuming aliases are always found or always missed.

### 4.2. Using Metavariables to Bind Positions

In a pattern like:

~~~javascript
$EL.innerHTML = $VALUE
~~~

**$EL** represents the object expression receiving the property, while **$VALUE** is the assigned expression. When a metavariable appears multiple times in the same condition, the matcher can require positions using the same metavariable to match consistently. This differs from using ellipses to skip arbitrary elements.

Metavariables **do not imply type checking, taint provenance, or access control**. Naming a metavariable $USER_INPUT does not make the rule understand it as user data. Only additional conditions or appropriate analysis support that assertion.

## 5. Combining AND, OR, Context, and Exclusions

### 5.1. OR: Multiple Syntactic Forms with the Same Review Meaning

**pattern-either** combines alternatives. The previous example used two subprocess APIs; both branches emit the same "verify shell=True" message.

### 5.2. AND: Multiple Conditions Must All Hold

**patterns** combines conditions with AND logic. An example requires an eval call to appear inside a Flask function decorated with a route:

~~~yaml
rules:
  - id: py-flask-route-eval
    languages: [python]
    severity: WARNING
    message: "Detected eval inside a Flask route; verify input and replace dynamic evaluation if possible."
    patterns:
      - pattern-inside: |
          @app.route(...)
          def $HANDLER(...):
              ...
      - pattern: eval($EXPR)
~~~

**pattern-inside** restricts the code region inspected; **pattern** selects the detection site within that region. This is a rule about **syntax and context**, not proof that $EXPR comes from the request. It can miss differently named decorators, Blueprint routes, async functions, or routes registered via other APIs; thus the matcher's scope must be documented specifically.

### 5.3. Controlled Exclusions with pattern-not

The next example finds assignments to **innerHTML** in JavaScript/TypeScript, while excluding exact assignments of an empty string:

~~~yaml
rules:
  - id: js-innerhtml-assignment
    languages: [javascript, typescript]
    severity: WARNING
    message: "Assigning content to innerHTML; verify data source and HTML handling."
    patterns:
      - pattern: $NODE.innerHTML = $HTML
      - pattern-not: $NODE.innerHTML = ""
~~~

Why exclude? Assigning an empty string typically clears content and is rarely useful as an XSS alert. However, **pattern-not** only subtracts the exact negative structure you wrote. It does not prove every remaining branch is dangerous, nor does it know whether a dynamic string has been properly sanitized.

With **pattern-not-inside**, the exclusion applies to an enclosing context region. An overly broad exclusion can hide genuine findings inside that block. When using exclusions, maintain **test cases ensuring no accidental omissions**; do not suppress alerts en masse just to reduce finding counts.

### 5.4. Filtering Metavariables by Character Content

Semgrep also provides conditions like **metavariable-regex**, allowing you to constrain the text captured by a metavariable using a regex. This technique helps when API names, configuration labels, or constants follow clear conventions, yet it remains a condition **on the textual representation of a syntactic element**. It cannot determine the trustworthiness of runtime values.

Conceptual example: finding calls to logging functions named debug/trace and alerting only when they appear in a scope under review. A regex on function names can be narrower than matching all log calls, but it does not determine whether the logged data is sensitive. Test how the parser binds metavariables and how regex matches real values in the tool version in use.

### 5.5. Purpose and Consequences of Each Operator

| Construct | Intuitive Meaning | Use When | Common Design Mistake |
|---|---|---|---|
| pattern | One structure must match | Simple, clear signal | Equating an API call with a vulnerability |
| pattern-either | One of multiple structures | Equivalent APIs, code variants | Bundling too many different semantics together |
| patterns | All conditions hold | Combining context and expression conditions | Forgetting that intersecting conditions can eliminate findings |
| pattern-inside | Search only inside enclosing structure | A specific handler, class, or block | Missing paths outside the described syntax |
| pattern-not | Subtract a specific structure | A justified, tested exclusion | Exclusion too broad or mismatched match range |
| pattern-not-inside | Exclude an enclosing context | Intentionally permitted blocks/fixtures | Hiding real flaws inside the excluded region |
| metavariable-regex | Filter text of a metavariable | Names or constants following a convention | Treating regex as data flow validation |

The operators are presented at the conceptual level and common Semgrep syntax. For production rules, validate configuration syntax and run on the exact language/framework versions your project uses.

## 6. Limitations of Syntax-Matching Patterns

### 6.1. No Knowledge of Data Provenance

Place two calls side by side:

~~~python
import subprocess

subprocess.run("echo BUILD_OK", shell=True)

user_value = request.args["file"]
subprocess.run("process " + user_value, shell=True)
~~~

Both share the **shell=True** syntax, yet actual risk depends on data provenance, transformations, command constraints, execution environment, and process privileges. A pattern scan looking only at the call flags both. To evaluate the data path from a **source** like request.args to a **sink** like shell execution, you need data flow/taint analysis and manual inspection of **sanitizers** or validation rules.

### 6.2. Cannot Cover Every Behaviorally Equivalent Form

~~~python
def execute_legacy_command(command):
    return subprocess.run(command, shell=True, check=True)

execute_legacy_command(request.args["command"])
~~~

A direct pattern can alert on the wrapper definition without concluding which wrapper call sites receive bad data. A pattern looking only for execute_legacy_command can miss dynamic calls, name variants, code in another package, or multi-layer data propagation. Syntax search rules do not inherently resolve **call graphs**, **type inference**, cross-file flows, or runtime dispatch.

### 6.3. Incomplete Understanding of Security Logic

Suppose an application checks permissions in middleware before calling a controller. A rule inspecting only the controller might report "missing authentication" because it sees no check inside the function; conversely, a rule seeing checkPermission near a sink cannot verify the check runs on every branch or on the right object.

Be cautious with:

- **Conditional branches:** checks placed after sensitive operations or present only on some branches.
- **Aliases and wrappers:** APIs renamed via imports, helper functions, or dependency injection.
- **Generated code and framework magic:** routes declared via annotations, code generators, decorators, plugins, or reflection.
- **Multi-file / multi-repo flows:** inputs and usages separated across multiple modules.
- **Runtime values:** environment variables, feature flags, proxy configurations, and values returned from databases.
- **Context-specific sanitization:** HTML encoding does not replace SQL encoding or shell escaping; a check valid in one context may fail in another.

Syntactic patterns provide evidence of **code shape**, not proof of an actually exploitable path.

### 6.4. False Positives and False Negatives

A **false positive (FP)** is an alert that does not meet the defined security criteria upon verification. A **false negative (FN)** is a case that should be detected but is missed by the rule. Both concepts depend on the objective: a rule "flagging all shell=True" can be syntactically accurate, whereas a rule "flagging exploitable command injection" using the same pattern will have high FPs.

| Situation | What a Simple Pattern Might Do | Next Step |
|---|---|---|
| Constant command with shell=True | Alerts even with no external data | Triage per policy; consider separating config rules from taint rules |
| Command string receives request input via wrapper | Alerts only on wrapper, not risky call site | Try taint/data flow analysis and trace wrappers |
| InnerHTML assigned a properly context-sanitized string | Still alerts | Verify sanitizer, execution paths, and DOM context |
| DOM XSS via insertAdjacentHTML, v-html, other APIs | Missed if searching only innerHTML | Add justified sinks and an independent test suite |
| Vulnerable code in an excluded file | Not scanned | Verify the file is actually included in the analyzed set |
| Security header added by reverse proxy | Backend SAST may think header is missing | DAST or configuration testing in deployed environment |

## 7. When Should You Switch to Data Flow Analysis?

For problems such as SQL injection, command injection, XSS, or sending sensitive tokens to logs, the crucial question is **which data travels from an untrusted source to a sensitive operation** and whether it is properly handled.

Example:

~~~python
def search_users(request, cursor):
    name = request.args["name"]
    sql = "SELECT id, name FROM users WHERE name = '" + name + "'"
    return cursor.execute(sql)
~~~

A rule looking only for cursor.execute(...) flags both safe parameterized queries and concatenated queries. A rule looking only for the + operator misses f-strings, format, cross-function concatenation, or data passed through objects.

A taint model typically includes:

| Component | In the Example | Role |
|---|---|---|
| Source | request.args["name"] | Entry point receiving data controllable by the caller |
| Propagator | String concatenation and assignment to sql | How data is forwarded |
| Sink | cursor.execute(sql) when SQL is dynamically built | Sensitive operation needing verification |
| Sanitizer/barrier | Query parameterization using proper API and semantics | Separates data from SQL syntax |

Semgrep provides taint mode with **pattern-sources**, **pattern-sinks**, and related settings; CodeQL provides data flow query libraries across many languages. Cross-function tracing, framework support, sanitizers, and context sensitivity depend on the tool, version, analysis mode, and specific models. **No tool automatically understands the authorization and business policies of every application.**

Comparing verification perspectives:

- **Syntax-pattern SAST:** "There is a cursor.execute call at this location."
- **Taint SAST:** "There may be a data path from an untrusted source to the sink under this rule's model."
- **Application review/test:** "Can input data in this context genuinely alter SQL syntax or bypass authorization?"
- **DAST:** "How does the running application respond to authorized test requests?" DAST provides behavioral evidence for a specific flow, but does not replace analyzing unexecuted code paths.

## 8. Designing Rule Tests Instead of Just Writing YAML

### 8.1. Building an Intentional Test Suite

Every rule needs **positive tests** (expected to alert) and **negative tests** (expected not to alert), including exclusions and syntactic variants. Example for the py-subprocess-shell-true rule from section 4.1:

~~~python
import subprocess

# ruleid: py-subprocess-shell-true
subprocess.run("echo ready", shell=True)

# ruleid: py-subprocess-shell-true
subprocess.Popen("echo ready", shell=True)

# ok: py-subprocess-shell-true
subprocess.run(["echo", "ready"], shell=False)

# ok: py-subprocess-shell-true
subprocess.run(["echo", "ready"], check=True)

# Case to observe further: does the matcher recognize aliases?
import subprocess as sp
sp.run("echo ready", shell=True)
~~~

The **ruleid:** and **ok:** comments are standard expectation annotations used in Semgrep rule tests. The alias case is left **without an expectation annotation** here to emphasize checking behavior on your actual tool/version before deciding whether to expand the goal; when adding to an official test suite, define an explicit expectation.

### 8.2. Running Scans on Fixtures

Suppose the rule is saved at rules/py-subprocess-shell.yaml and tests at tests/subprocess_cases.py:

~~~bash
semgrep scan --config rules/py-subprocess-shell.yaml tests/subprocess_cases.py
~~~

Inspect the finding list: rule ID, path, line, code snippet, message, and count. Check every result against expectations; if using Semgrep's rule test mode, organize fixtures according to your CLI version's convention. Do not rely solely on YAML parser acceptance to conclude a rule works properly.

To save machine-readable output in CI:

~~~bash
semgrep scan --config rules/py-subprocess-shell.yaml --json tests/subprocess_cases.py
~~~

In a real pipeline, store output artifacts and tool/rule version metadata, and apply appropriate exit code policies; do not treat the example command as a complete pipeline. After editing a rule, re-run positive/negative tests before rolling out to main repositories.

### 8.3. Setting Quality Criteria

Suppose reviewers labeled an independent set of 14 cases: the rule correctly detected 8 cases (**TP**), falsely alerted on 2 (**FP**), and missed 4 (**FN**). Then:

~~~text
Precision = TP / (TP + FP) = 8 / (8 + 2) = 80%
Recall    = TP / (TP + FN) = 8 / (8 + 4) ~ 66.7%
~~~

**Precision** reflects the proportion of correct alerts among those emitted by the tool. **Recall** reflects the proportion of target cases found by the tool. These numbers apply **to the labeled test set**, not as a guarantee across every project. Without knowing all missed cases, real recall cannot be reliably measured from scan reports alone.

Also maintain operational metrics: new findings per pull request, triage time, rate of findings marked FP with evidence, language/directory coverage, and rule churn frequency.

## 9. Introducing Rules into CI/CD Under Control

In the DEVSECOPS_SAST_DAST module, the goal is not just finding a signal on a laptop, but turning rules into repeatable checks.

A workflow can be described as follows:

~~~mermaid
flowchart TD
    PR[Pull request] --> V[Validate config and test rule]
    V --> S[Scan source within scope]
    S --> N[Compare new findings with baseline]
    N --> T[Triage and assign]
    T --> R[Fix, re-verify, or record time-bound exception]
    R --> M[Merge per team policy]
    M --> D[Scoped DAST on staging if appropriate]
~~~

### 9.1. Information to Store with Each Rule

| Attribute | Reason |
|---|---|
| Stable ID | Track findings across commits |
| Short description and goal | Avoid confusing search signals with confirmed vulnerabilities |
| Supported languages/frameworks | Clarify coverage boundaries |
| Severity, risk source, and remediation | Support prioritization and triage |
| Owner and reviewer | Accountability when a rule is noisy or misses cases |
| Positive/negative fixture suite | Prevent rule edits from breaking existing behavior |
| Rule and tool version | Results may shift when parser/engine updates |
| Excluded cases | Enable auditing the reason and review schedule |

Some systems support metadata such as CWE or OWASP categories. Attach classification codes only when they accurately fit **the behavior detected by the rule**; do not tag every execute(...) call as SQL injection or every innerHTML assignment as XSS if the rule merely finds APIs needing review.

### 9.2. Scan Scope and Failure Policy

- On **pull requests**, prioritize meaningful new findings, while making clear whether all changed code and related dependencies are scanned.
- On **main/release branches**, run the stable rule set on the exact revision; periodically audit excluded directories.
- Use a justified **baseline** to separate legacy technical debt from new issues. Baselining does not mean legacy issues are fixed.
- For new or high-FP rules, start in warning mode before blocking merges; define criteria to promote to a gate along with a triage process.
- Keep secrets/tokens and sensitive data out of logs/JSON artifacts; reports only need code snippets sufficient for verification.
- When a rule changes, re-run fixtures and diff results against a known source scope. Do not modify CI rule logic without versioning or review.

**Essential checkpoint:** A passing scan job does not prove all product code was scanned. You must know **repo, commit, directories, languages, rule version, files actually analyzed, and why any files were skipped**.

## 10. From Candidate Finding to Remediation Decision

Suppose Semgrep alerts at the call:

~~~python
subprocess.run(build_command(filename), shell=True, check=True)
~~~

The triage reviewer should clarify:

1. **Pattern authenticity:** Is this truly an API call in a reachable runtime path, or a fixture, generated code, or dead code?
2. **Input provenance:** Can filename be controlled by users or less-trusted components? Is it transformed through wrappers?
3. **Command construction:** Does build_command build a string passed to a shell, or does it enforce allowlists and context-appropriate escaping?
4. **Execution conditions:** Is the call on an accessible request path, an internal job, or a privilege-restricted admin script?
5. **Impact:** Under what privileges does the process run, and could it execute unintended commands or cause data loss?
6. **Remediation:** Can it be replaced with a non-shell API, split into an argument list, have inputs constrained, and be regression-tested?

If dynamic testing is appropriate, test only against authorized applications and environments using harmless data; OWASP ZAP can help observe related HTTP requests/responses. Do not assume ZAP will automatically confirm every command injection flaw: some paths lack an HTTP endpoint or require controlled business-logic testing.

A triage decision may be **confirmed risk**, **false positive with evidence**, **accepted risk with owner/expiration**, or **needs more information**. Each status must document the reason, commit, rule, reproduction conditions, and blast radius. Never dismiss a finding just because a developer says "this snippet is safe."

## 11. Practice Exercise: Developing and Bounding a Rule

**Scenario:** A development team has a Python application using subprocess. The team wants to alert on shell=True usages and then review alerts to prioritize fixes.

**Task 1 — Write the rule:** Using Semgrep YAML, create ID py-subprocess-shell-true supporting Python and detecting both subprocess.run and subprocess.Popen with shell=True. Write a message expressing a **review request**, without claiming every match is command injection.

**Task 2 — Design fixtures:** Prepare at least six cases: two direct matching calls, one shell=False, one call without shell, one import alias, and one wrapper. Mark expectations and verify on the project's Semgrep version.

**Task 3 — Analyze limitations:** Read these two snippets:

~~~python
# Case A: flagged structure, constant input
subprocess.run("echo READY", shell=True)

# Case B: request input passed via helper function
def run_tool(command):
    subprocess.run(command, shell=True)

run_tool(request.args["cmd"])
~~~

Explain why a rule looking for shell=True **does not automatically know** that A may be acceptable under policy while B has a data path worth investigating. Propose how to review or apply taint/data flow analysis for B. Do not execute these commands against a live application.

**Task 4 — Controlled improvement:** Try adding a third case, such as a call via another subprocess API if the team actually uses it. Re-run fixtures to detect both FP increases and FN reductions; add APIs only with justification.

**Task 5 — CI/CD:** Explain how to store rules and fixtures in the repository, run checks on pull requests, record commit and Semgrep version, and triage new findings. State when DAST verification is appropriate and what cannot be concluded from a syntactic scan alone.

### Evaluation Rubric

| Level | Indicators |
|---|---|
| Needs improvement | Only searches for string shell=True; fails to explain FP/FN risks |
| Basic pass | YAML rule matches goal, at least one positive and one negative test |
| Good pass | Distinguishes syntax from data flow, includes alias/wrapper tests, verifies findings |
| Solid | Defines quality criteria, scope limits, rule versioning, and CI/triage plan |

## 12. Self-Check Questions

1. Why does searching for the string eval( with grep differ from a syntactic eval($EXPR) pattern?
2. Why does the pattern subprocess.run(..., shell=True, ...) not prove command injection exists?
3. When do you use pattern-either, patterns, pattern-inside, and pattern-not?
4. Is a change that removes 20 false positives while missing 3 genuinely risky cases always an improvement? What must be measured and weighed?
5. When should you move from syntax patterns to taint/data flow or dynamic testing?
6. Why can a rule passing green in CI still miss code in the deployed release?

**Brief answer hints:** (1) grep reads characters, whereas patterns read structures understood by the parser; (2) input source, path, and data control are unverified; (3) respectively OR, AND, enclosing context, and exclusion; (4) no, evaluate FNs, rule goal, impact, and coverage; (5) when risk depends on data provenance, sanitizers, runtime logic, or live behavior; (6) because scope, commit, language, exclusions, and rule set may not match the running build.

## Summary

**Syntax-matching rules** turn security hypotheses into automatable signals, especially useful for spotting APIs or configurations needing review. Good rule design starts with a clear goal, uses appropriate patterns and context, maintains positive/negative test suites, documents limitations, and measures quality on labeled data. When risk depends on data flow, business semantics, or runtime environment, complement them with taint/CodeQL analysis, manual review, and scoped DAST. In CI/CD, results are only trustworthy when paired with source revision, analyzed files, rule version, and finding triage evidence.
