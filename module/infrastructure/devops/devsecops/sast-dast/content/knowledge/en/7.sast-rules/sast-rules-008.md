# Creating Vulnerable and Safe Test Cases to Validate Rules

## Lesson Objectives

A **SAST (Static Application Security Testing)** rule can flag suspicious-looking code without running the application, yet to trust its output, a team must prove the rule **catches vulnerable cases** and **does not falsely alert on structurally similar safe cases**. Writing a rule, running it on a real repository, seeing a few alerts, and declaring "the rule works" is insufficient: the rule might miss flows through intermediate variables, misflag parameterized queries, or fail to run on the intended language.

In the **DEVSECOPS_SAST_DAST** module, learners distinguish SAST from **DAST (Dynamic Application Security Testing)**, practice reading and verifying findings, handle false positives, and integrate checks into CI/CD using tools like **Semgrep**, **CodeQL**, and **ZAP**. This lesson focuses on **SAST rules**: creating **vulnerable (positive)**, **safe (negative)**, and **boundary (edge/near-miss)** samples to validate rules systematically. Examples primarily use JavaScript and Python with dummy data and require no connection to live applications.

After this lesson, you will be able to:

1. Specify exact alerting conditions, language/framework scope, assumptions, and limitations for a rule.
2. Build test suites covering positive, negative, boundary, variable/helper-mediated, and FP/FN regression cases.
3. Write annotated expectation fixtures, run **Semgrep**, and understand **CodeQL query tests** without confusing tool errors with safe code.
4. Distinguish **false positives**, **false negatives**, findings needing verification, and coverage gaps; measure quality on labeled datasets.
5. Integrate rule testing into CI/CD with blocking gates, artifacts, change approvals, and evidence retention.

## 1. Start from the Detection Contract, Not Rule Syntax

Before choosing a `pattern` or writing a CodeQL query, describe what you want to detect in testable statements:

| Component | Question to Answer | Example |
| --- | --- | --- |
| **Risk** | What behavior creates the flaw, and what conditions must hold? | User-controlled data flows into a JavaScript code-execution API |
| **Language/mode** | Which parser, framework, version, and code types are supported? | JavaScript, simulated Express routes |
| **Data source** | What data is considered untrusted? | `req.query` or other request inputs per threat model |
| **Dangerous sink** | Which API has real security impact? | `eval(...)` when argument can hold code strings |
| **Safety control** | What condition suffices for safe handling? | Never execute strings as code; use purpose-built data parsers |
| **Rule expectations** | Where should it alert and not alert? | Positive: `eval(req.query.code)`; negative: `JSON.parse(req.query.code)` |
| **Limitations** | Which cases is the rule not responsible for detecting? | Direct syntax rule does not yet trace intermediate variables or callbacks |

A rule with a **narrow, clearly documented scope** is better than one claiming to detect all injection flaws while catching only a single syntactic form. To expand scope, expand the **test suite** alongside it.

### 1.1. Defining a Proper Test Case

At minimum, a test case needs:

- **ID:** unique and stable across runs.
- **Purpose:** which rule property, flaw, or safe behavior does it test?
- **Source code:** minimal, syntactically valid fixture containing no real secrets or data.
- **Ground truth / expectation:** **must** alert (positive) or **must not** alert (negative), justified semantically.
- **Alert location:** target line/expression/result; different rules may report at different nodes.
- **Preconditions:** tool version, rule version, language, framework, source/sink and sanitizer assumptions.
- **Actual result:** output and pass/fail status, with notes on deviations.

A "vulnerable sample" is code exhibiting **dangerous behavior under the defined threat model**, not merely code flagged by a scanner. A "safe sample" is code **not violating the rule's conditions under verified assumptions**, which does not imply absolute immunity to all attacks.

### 1.2. Separating Pattern Detection from Data Flow Detection

Two common contracts:

1. **Pattern rule:** detects a specific syntactic structure, e.g., direct `eval(req.query.code)`. It is not expected to catch `const x = req.query.code; eval(x)`.
2. **Taint/data-flow rule:** tracks data from source to sink, catching flows across assignments and wrappers within engine limits. Results depend on propagation models, sanitizers, depth, and language.

Testing a type-1 rule against type-2 expectations logs **misattributed false negatives against the spec**. Conversely, claiming a rule covers indirect flows when tests cover only direct calls means the test suite is **insufficient**.

## 2. A Sound Test Suite Needs Three Groups and Variants

### 2.1. Positive — Vulnerable Samples the Rule Must Catch

Positive samples typically cover:

- **Direct flaw:** untrusted source passes straight into sink with no safeguards.
- **Via intermediate variables:** one or more assignments, renames, or split expressions.
- **Via functions/helpers:** source and sink sit in separate functions or modules.
- **Via branches and conditions:** risky data passes through conditionals, loops, or callbacks.
- **Via equivalent APIs:** distinct overloads/wrappers sharing dangerous semantics.
- **Syntactic edge forms:** sources/sinks written using destructuring or template strings when in contract.

A sample that is **genuinely vulnerable** will not automatically be caught by every tool. The suite reveals gaps between current rule capability and team goals.

### 2.2. Negative — Safe Samples the Rule Must Ignore

Negative samples should **resemble positives** so they verify the rule discriminates on the real cause:

- Same sink, but input is a **constant** with no untrusted source, if the contract targets taint.
- Same request data, passed to a **data-parsing API** rather than a code-execution API.
- Same SQL query: one concatenating values into syntax, one **binding parameters** properly for the driver.
- Same function, protected by **genuinely effective controls** matching API semantics—never rely on a function name like `sanitize` alone.
- Variables named `userInput` whose values come from a proven trusted source, or paths unreachable to the sink.
- Neighboring constructs: comments, string literals, or similarly named non-dangerous APIs.

Never build negative cases by **removing the sink completely**. Comparing `eval(...)` positive against `console.log(...)` negative is too easy; include "near-miss" negatives to catch overbroad matching.

### 2.3. Edge / Near Miss — Samples Defining Boundaries

Edge samples can be positive or negative, provided expectations are explicit:

| Variant | Why Test It? | Expectation Derived from Spec |
| --- | --- | --- |
| Renaming `req` to `request` | Hard-coded variable-name rules miss it | Positive if rule claims semantic source detection, not literal naming |
| Assigning `req.query.code` to `payload` | Requires taint tracking across assignment | Positive for taint rules; out of scope for direct pattern rules |
| Passing through a one-hop helper | Exposes interprocedural analysis limits | Positive if rule commits to supporting that helper |
| Sink inside an unreachable branch | Separates syntax matching from runtime feasibility | Follows rule contract; do not force-label as safe |
| Value processed by arbitrary filter | Tests sanitizer model without trusting names | Unlabeled until effectiveness is proven |
| Same API with literal instead of input | Tests taint rule FP rate | Negative under "tainted input to sink" contract |
| Two sources, only one untrusted | Verifies accurate per-source tracking | Depends on exact branches and sinks |
| Code using different framework/DSL syntax | Tests parser and framework models | Mark unsupported if scanner fails to parse |

**Never place unverified cases into the safe bucket just to pad negative counts.** Label them `NEEDS_REVIEW` and resolve separately with evidence.

## 3. Designing a Traceable Test Matrix

Target example: detecting request input reaching `eval`. This is a narrow contract for rule-testing practice, not full JavaScript code-injection coverage.

| ID | Test Scenario | Expectation for Direct Pattern Rule | Expectation for Properly Modeled Taint Rule |
| --- | --- | --- | --- |
| P-01 | `eval(req.query.code)` | Alert | Alert |
| P-02 | `eval(req.query.payload)` | Alert if metavariable captures property | Alert |
| P-03 | `const x = req.query.code; eval(x)` | Not guaranteed; document limit | Alert if assignment tracked |
| P-04 | `const x = request.query.code; eval(x)` | Not guaranteed if `req` hard-coded | Alert if source model covers `request` |
| P-05 | Value through helper to `eval` | Not guaranteed | Depends on engine and interprocedural model |
| N-01 | `JSON.parse(req.query.code)` | No alert | No alert for `eval` sink |
| N-02 | `eval("2 + 2")` | No alert per source pattern | No alert under request-taint contract |
| N-03 | `console.log(req.query.code)` | No alert | No alert for `eval` sink |
| E-01 | File uses JS syntax unsupported by parser | Do not conclude negative | Do not conclude negative |
| E-02 | Syntax or sink wrapped in new helper | Must update spec/model | Must update model or document gap |

**Important:** `eval("2 + 2")` is negative **for the "request data to eval" rule**, not an endorsement of `eval` in apps. An organization may add a **second rule banning all `eval` calls**, under which the exact same snippet has a different expected label.

## 4. Practical Example 1 — Semgrep Pattern Rule

Semgrep supports **pattern rules** using source syntax, making them convenient for short-fixture exercises. We start with an illustrative rule catching only direct query-param calls to `eval`.

### 4.1. Narrowly Scoped Simple Rule

~~~yaml
# rules/js-direct-request-eval.yml
rules:
  - id: js-direct-request-eval
    languages:
      - javascript
    severity: ERROR
    message: "Request query data passed directly to eval; avoid executing untrusted code."
    pattern: eval(req.query.$FIELD)
~~~

Characteristics:

- `languages` specifies only JavaScript; TypeScript or other languages require separate evaluation and parser/rule config.
- `$FIELD` is a metavariable capturing the property name syntactically; it does **not** generalize to all variables meaning "request."
- The rule does not trace data across assignments, functions, or alternate variable names.
- `ERROR` reflects rule policy, **not** proven exploitability.

Verify examples and commands on your real Semgrep version; this rule illustrates pattern design, not a complete injection detector.

### 4.2. Annotated Positive/Negative Fixtures

In Semgrep's standard test layout, the test file sits alongside the rule and uses `ruleid` / `ok` expectation annotations per line. Example:

~~~text
rules/
  js-direct-request-eval.yml
  js-direct-request-eval.js
~~~

~~~javascript
// rules/js-direct-request-eval.js
function directVulnerable(req) {
  // ruleid: js-direct-request-eval
  eval(req.query.code);
}

function secondProperty(req) {
  // ruleid: js-direct-request-eval
  eval(req.query.payload);
}

function parseDataInstead(req) {
  // ok: js-direct-request-eval
  return JSON.parse(req.query.code);
}

function harmlessLogging(req) {
  // ok: js-direct-request-eval
  console.log(req.query.code);
}

function constantExpression() {
  // ok: js-direct-request-eval
  eval("2 + 2"); // Negative test for this rule only; avoid eval in practice.
}
~~~

Run rule tests using CLI syntax supported by your tool version, e.g.:

~~~sh
# In a project directory containing rules/:
semgrep --test --config ./rules

# When inspecting normal scan findings on fixtures alone:
semgrep scan --config ./rules/js-direct-request-eval.yml \
  ./rules/js-direct-request-eval.js
~~~

Depending on Semgrep version, `semgrep test` syntax or test-mode flags can vary. Check `semgrep --help`/`semgrep test --help` for your installation. **Normal scan mode** emits findings, whereas **rule test mode** compares findings against expectation annotations; they are not interchangeable.

All annotated tests passing only confirms the rule satisfies **the examples provided**. Never conclude there are zero false negatives across large codebases or other languages.

### 4.3. Case Missed by the Pattern Rule

~~~javascript
function indirectVulnerable(req) {
  const userCode = req.query.code;
  eval(userCode);
}
~~~

Semantically, request data still reaches the dangerous sink. Because the rule only matches `eval(req.query.$FIELD)`, it is **not expected** to catch flow through `userCode`. This is a **rule coverage gap relative to a broader detection goal**, not a parser or test-data bug.

When adding an expectation to "trace across intermediate variables," switch to taint mode or add an appropriate rule and update the test suite. Never mark genuinely risky code `ok` just to turn a narrow pattern test green.

## 5. Practical Example 2 — Expanding Tests for Semgrep Taint

Taint analysis defines **sources**, **sinks**, and optionally **sanitizers/propagators** matching semantics and engine capabilities. The simple rule below illustrates tracking `req.query` into `eval`, including across intermediate variables.

### 5.1. Illustrative Taint Rule

~~~yaml
# rules/js-tainted-query-eval.yml
rules:
  - id: js-tainted-query-eval
    languages: [javascript]
    severity: ERROR
    message: "Untrusted query data flows into eval."
    mode: taint
    pattern-sources:
      - pattern: req.query.$FIELD
    pattern-sinks:
      - pattern: eval($CODE)
~~~

This rule models **only the variable named `req`** and `req.query` property access; it does not cover every framework, request aliases, `req.body`, or database values, nor does it define specialized sanitizers. Tracing behavior depends on engine version and rule semantics; **run test fixtures to confirm** rather than guessing from YAML syntax.

### 5.2. Fixtures for Direct and Variable-Mediated Source–Sink

~~~javascript
// rules/js-tainted-query-eval.js
function direct(req) {
  // ruleid: js-tainted-query-eval
  eval(req.query.script);
}

function throughAssignment(req) {
  const input = req.query.script;
  // ruleid: js-tainted-query-eval
  eval(input);
}

function parseInstead(req) {
  const data = req.query.script;
  // ok: js-tainted-query-eval
  return JSON.parse(data);
}

function literalValue() {
  // ok: js-tainted-query-eval
  eval("1 + 1"); // Negative under taint model, not an endorsement of eval.
}
~~~

Check two things separately: **the rule parses validly** and **the engine emits findings at the exact annotated lines**. If `throughAssignment` fails, diagnose why: Semgrep version, source/sink match locations, propagation model, and analysis scope. Never flip ground truth from positive to negative.

### 5.3. Advanced Tests When Expanding Scope

When product requirements demand tracking across varied names or paths, add independent test groups:

| Test | Why It Helps | Expected Handling |
| --- | --- | --- |
| `request.query.x` instead of `req.query.x` | Variable name hard-coded in source model | Broaden source model when variable names carry no security meaning |
| `req.body.x` | Alternate request input channel | Add source deliberately per threat model |
| Assigned across 2–3 variables | Verifies propagation | Positive if rule commits to assignment chains |
| Passed through a helper function | Tests interprocedural tracking | Positive only when engine/mode supports or model covers it |
| `JSON.parse` then object passed to data-processing API | Distinguishes data parsing from code execution | No alert unless reaching a risky sink |
| Context-verified effective sanitizer | Reduces FPs | Negative after confirming semantics, never by function name alone |
| Function named `eval` defined by another library | Tests symbol resolution | Based on real API, namespace, and rule contract |
| Context-mismatched escaping/encoding | Prevents careless FP suppression | Remains positive if path to sink stays dangerous |

Never assume operations like `trim`, `replace`, `escapeHTML`, or `encodeURIComponent` make data **safe to execute as code**. Sanitizers must be evaluated per **specific sink**.

## 6. Practical Example 3 — Vulnerable SQL Injection vs. Safe Parameterized Sample

A good test pair must differ in **the flaw mechanism**, not merely function names. The Python example below assumes `user_id` comes from an external request and `conn` is an **SQLite** connection:

~~~python
# positive: input is concatenated into SQL syntax.
def unsafe_lookup(conn, user_id):
    statement = "SELECT id FROM users WHERE id = '" + user_id + "'"
    return conn.execute(statement)


# negative: ? is SQLite's placeholder; data is bound separately.
def safe_lookup(conn, user_id):
    statement = "SELECT id FROM users WHERE id = ?"
    return conn.execute(statement, (user_id,))
~~~

**Why do they differ?** In the first function, data can alter the executed SQL string. In the second, using SQLite's proper binding API, the value is passed as a parameter instead of SQL syntax.

Test samples should cover:

1. Direct positive: input concatenated directly inside the `execute` call.
2. Indirect positive: input concatenated into `statement`, then passed to `execute`.
3. Near-miss negative: same query, same input, bound via placeholder.
4. Constant negative: static SQL with parameters not from untrusted sources.
5. Boundary: queries via ORM/helper wrappers, dynamic query structure restricted to an allowlisted column list; verify semantics.
6. Out of scope: other DB drivers using different placeholders—write dedicated fixtures instead of applying SQLite assumptions to every database.

**Never treat stripping quotes, regex checks, ad-hoc escaping, or character replacement as a safe negative** unless proven protective for that driver's SQL semantics. DAST such as ZAP can verify runtime behavior on authorized endpoints, yet **cannot replace** SAST source/sink rule unit tests.

### 6.1. Defining Labels by Semantics, Not Scanner Output

| Case | What Changed in Code? | Valid Label | What Must Be Verified |
| --- | --- | --- | --- |
| SQL with concatenated input | Parameter enters query syntax | Positive | Input is untrusted and sink executes SQL |
| SQL bound per driver contract | Input placed in parameter tuple | Negative for this SQLi class | Driver genuinely binds instead of interpolating |
| Function named `execute` on non-DB object | Only API name overlaps | Likely negative | Receiver type and function semantics |
| Internal ORM wrapper library | Source/sink inside helpers | Positive or negative | What does the wrapper do with the input? |
| Input from read-only config | Not untrusted per assumptions | Needs review | Trust boundary and mutability of config |
| Source file skipped by scanner | Cannot be evaluated | Coverage gap, **not** negative | Why file/parser/build went unprocessed |

## 7. With CodeQL: Testing Queries Using Sample Programs and Expected Outputs

CodeQL builds queries over code databases, suiting analyses that inspect source–sink flows, data flow, libraries, and cross-function links. During query development, a **query test** pairs a sample program, queries under test, and expected output files for comparison.

### 7.1. Conceptual Test Directory Layout

~~~text
security-query-pack/
  qlpack.yml                # Pack metadata matching CodeQL version
  queries/
    MySecurityQuery.ql      # Query under development
  test/
    my-security-query/
      test.js               # Vulnerable/safe cases with stable lines
      MySecurityQuery.qlref # Reference to query under test (if using this layout)
      MySecurityQuery.expected
~~~

This is an **illustrative layout**, not a standalone runnable pack. Query placement, `.qlref` naming, `.expected` structure, and test database requirements vary by **query kind, language, and CodeQL version**; consult documentation for your exact CLI/pack.

General workflow:

1. Create minimal, valid-syntax fixtures contrasting vulnerable and safe operations.
2. Write or update the query, defining expected **result locations** (e.g., sink lines).
3. Run CodeQL query tests in an authorized environment, creating/extracting test databases if required.
4. Compare actual outputs against `.expected` (or harness oracle).
5. Inspect every diff: missing TPs, added FPs, shifted alert lines, or extraction failures.
6. Update golden expected files only after reviewers **verify semantics**—never auto-accept changes just to pass.

General command example:

~~~sh
# Run inside a properly organized query pack directory:
codeql test run ./test/my-security-query
~~~

Verify path syntax and flags via `codeql test run --help` for your installed version. If the parser/extractor fails on a fixture, **the test harness failed**—never count it as a passing negative case.

### 7.2. Positive/Negative Cases for Data-Flow Queries

Suppose a CodeQL query finds paths from HTTP input to unparameterized SQL sinks:

- **Positive P1:** input enters a SQL string construction call directly.
- **Positive P2:** input passes through a helper before reaching the sink.
- **Positive P3:** input traverses controller/service/repository layers with appropriate models.
- **Negative N1:** same input, bound semantically via parameters.
- **Negative N2:** data flows to a logging function, never reaching a dangerous SQL sink.
- **Negative N3:** input is constrained to types or value sets provably unable to form dangerous SQL syntax, with explicit evidence.
- **Edge E1:** source sits in an unmodeled framework.
- **Edge E2:** new wrapper or sanitizer requires additional modeling.

For a query promising only **intra-procedural** coverage, P2/P3 represent future expansion rather than pass criteria. For a query promising interprocedural tracking, they are crucial regression tests. **Write expectations against the query's contract**, rather than copying Semgrep expectations blindly.

### 7.3. Evaluating Query Changes

When an edit alters `.expected` output, causes may include:

| Difference | Interpretation |
| --- | --- |
| Missing positive location | Potential FN; inspect source/sink models or flow-cutting conditions |
| New result on negative case | Potential FP; inspect APIs, sanitizers, aliases, models |
| Shifted result line after fixture edit | Possibly just line offset; verify before updating golden |
| More flow paths to the same sink | May share one root cause; standardize counting units |
| Query/test fails to run | Pack, dependency, extractor, build, or query error; never score as TP/FP |
| Missing results due to unextracted language/module | Coverage gap, not "no vulnerabilities" |

## 8. Expanding Test Suites with Controlled Transformations

To prevent rules from merely "memorizing" one sample snippet, apply transformations that intentionally preserve or flip **security semantics**.

### 8.1. Positive-Preserving Transformations

When a rule contract does not depend on variable names or formatting, these edits **should keep positive labels**:

- Renaming variables, splitting expressions across lines, or adding comments.
- Moving sources through equivalent assignments.
- Changing literal styles or whitespace without altering semantics.
- Placing the call inside a reachable `if` branch.
- Adding pass-through wrappers, if the rule promises interprocedural support.
- Switching among semantically equivalent APIs officially listed in the rule.

Example:

~~~javascript
function positiveOne(req) {
  eval(req.query.code);
}

function positiveTwo(req) {
  const input = req.query.code;
  eval(input);
}
~~~

Both functions pose risks under "request data to eval," yet **both are not necessarily positive for a narrow syntax-pattern rule**. Tests must state which contract they check.

### 8.2. Negative-Preserving Transformations

For SQL injection, replacing string concatenation with prepared statements and proper API binding is an intentional security-semantics change. A SQL injection rule should stop alerting once properly protected.

A helpful technique keeps **input, query intent, and function names fixed**, changing only the safety mechanism; this forces the rule to discriminate on the truly relevant factor.

### 8.3. Controlling Test Flakiness and Environment Dependencies

Rule unit tests should:

- Avoid dependencies on networks, clocks, non-deterministic env vars, or secrets.
- Use fixed dummy data and pinned rule/query versions.
- Require no live web server, production database, or active DAST tool.
- Separate unsupported-parser errors from rule non-matches.
- Record fixture provenance and labels to prevent unverified edits.
- Include positive controls: if all positives suddenly go silent, inspect the scanner/runner/rule loader first.

Minimal fixtures **must not** strip away the flaw precondition: a test that fails to reproduce the trust boundary or real API skews ground truth.

## 9. Reading Test Results and Handling FP/FN

### 9.1. Label vs. Outcome Comparison Matrix

| Fixture Ground Truth | Scanner Alerts? | Classification |
| --- | --- | --- |
| Positive | Alert at expected location/type | **TP** |
| Positive | No alert | **FN** on the test suite under rule contract |
| Negative | Alert violating spec | **FP** |
| Negative | No alert | **TN** |
| Unlabeled or insufficient info | Alert or none | **Inconclusive** |
| File unparsed / unscanned | No results | **Coverage/test failure**, never count as TN |

Never alter ground truth to "improve" numbers without evidence. Conversely, a buggy case **outside the rule's published scope** is not automatically a rule bug; log it separately as a **coverage gap or enhancement request**.

### 9.2. Meaningful Metrics on a Labeled Test Suite

In a small labeled set with 16 positive and 12 negative cases, suppose the scanner catches 13 positives, misses 3, and falsely flags 2 negatives:

~~~text
TP = 13
FN =  3
FP =  2
TN = 10

Precision = TP / (TP + FP) = 13 / 15 ≈ 86.7%
Recall    = TP / (TP + FN) = 13 / 16 = 81.25%
~~~

These rates reflect **only that fixture set and labeling**. They do not predict production repository rates where bug density, frameworks, branches, and runtime conditions differ. Standardize counting units (**one finding / one line / one flow / one root cause**); merge multiple traces for the same root cause consistently.

### 9.3. Classifying Test Failures

| Symptom | Suspect | Investigation |
| --- | --- | --- |
| Positive does not alert | Pattern too narrow, missing source/sink model, parser skip | Compare AST/dataflow, enable diagnostics, verify rule/fixture loaded |
| Negative alerts | Pattern too broad, unmodeled sanitizer, colliding API name | Verify semantics, add negatives closer to positives |
| Alert lands on unexpected line | Match/trace range shifted or comment misplaced | Inspect finding details and location matching rules |
| Nothing alerts anywhere | Rule failed to load, language mismatch, path excluded | Check file/rule counts and diagnostics; run positive control |
| Flaky output | Version drift, generated code, unpinned dependencies | Pin runner/pack/config and fixtures |
| CodeQL query test fails before output diff | Build/extraction/pack failure | Fix test environment; do not score as FP/FN |

A **false positive** is an alert proven wrong under evidence and rule contract. **Risk acceptance** is choosing to accept a real risk, never a reason to label an alert FP. **Suppression** hides/ignores an output in a defined scope; suppression never proves a vulnerability does not exist.

### 9.4. Rule Fixing and Regression Testing Workflow

~~~mermaid
flowchart TD
    A["Receive FP/FN bug or rule expansion request"] --> B["Reproduce with minimal fixture"]
    B --> C["Verify label via semantics and threat model"]
    C --> D["Add positive/negative case to suite"]
    D --> E["Fix pattern, taint model, or query"]
    E --> F["Run full unit/regression test suite"]
    F --> G{"Any other regressions?"}
    G -->|Yes| H["Assess trade-offs; refine or bound scope"]
    H --> E
    G -->|No| I["Review rule + evidence + performance"]
    I --> J["Pin version, integrate into CI/CD"]
~~~

Best practice is **test-first fixing**: confirm the new failing FP/FN case, fix the rule so it passes, then re-run the entire existing suite. A tweak that makes one new case pass while breaking dozens of negative tests is incomplete.

## 10. Integrating Rule Testing into CI/CD

A pipeline using Semgrep, CodeQL, and ZAP should separate two concerns:

1. **Rule quality:** do rules/queries detect accurately on labeled code?
2. **Application scan:** do rules/queries run on the target repository/commit and produce findings for triage?

These two jobs must not share a "0 findings = pass" rule. In **rule unit tests**, positive fixtures must generate findings; in **application scans**, findings are captured and handled per severity and policy.

~~~mermaid
flowchart LR
    A["PR modifying rule/query"] --> B["Lint/validate rules and test fixtures"]
    B --> C["Run positive + negative + edge cases"]
    C --> D{"Results and coverage pass?"}
    D -->|No| E["Fix rule/fixture, add evidence"]
    E --> A
    D -->|Yes| F["Review and version rule pack"]
    F --> G["Scan real code with Semgrep/CodeQL"]
    G --> H["Triage, deduplicate, record scope and findings"]
    H --> I["Authorized complementary DAST when needed"]
~~~

### 10.1. What Should a Rule-Testing Pipeline Store?

| Artifact / Metadata | Value |
| --- | --- |
| **Rule/query ID and version** | Pinpoints exactly which revision produced outputs |
| **Fixture and rule commit** | Reproduces tests on identical source |
| **Engine/CLI version** | Tracks parser, taint engine, and pack-resolution changes |
| **Language, runtime, runner image** | Explains environment and compatibility failures |
| **Test matrix & labels** | Positive, negative, edge cases, and ground truth |
| **Actual vs. expected** | Match positions, query outputs, and failing cases |
| **Test execution coverage** | Which files parsed and which rules ran |
| **Metrics and runtime** | TP/FP/FN/TN on labeled sets, duration, and resource bounds |
| **Review decisions** | Owner, rule-edit rationale, accepted gaps, or suppressions |

### 10.2. Quality Gate Pseudocode for Rule Packs

~~~text
fixture_set = load_reviewed_positive_negative_edge_cases()
rule_pack = load_rule_pack_at_commit()

validate_rule_syntax_and_supported_languages()
result = run_rule_tests(rule_pack, fixture_set)

if result.parser_or_engine_failed:
    mark("RULE_TEST_FAILED")
elif result.any_required_fixture_not_executed:
    mark("RULE_TEST_COVERAGE_INCOMPLETE")
elif result.has_unexpected_alerts_or_missing_expected_alerts:
    mark("RULE_REGRESSION_FAILED")
else:
    mark("RULE_TEST_PASSED")

publish_actual_expected_diffs_and_review_metadata()
~~~

This is **pseudocode**, not a directly runnable workflow. Depending on team policy, unsupported edge cases may be documented as a **known limitation** with an owner and review date, but never silently skipped to "pass."

### 10.3. Preventing "Fix by Deleting Tests"

To safeguard quality:

- Require code review when editing `ruleid`/`ok` annotations or golden `.expected` files.
- Never auto-overwrite expected outputs from actuals without inspecting semantic diffs.
- Never delete failing positive tests merely to turn CI green.
- If narrowing rule scope, update docs and record **reduced coverage**.
- Whenever adding a sanitizer/source/sink, require a positive/negative pair to prevent recall drops or FP spikes.
- Pin rule pack versions in application scan jobs; engine upgrades must re-run full regression suites.
- Separate test-harness failures, rule bugs, and product-code findings.

### 10.4. Role of DAST in Verifying SAST

SAST rule tests answer "does the rule recognize code patterns per spec?" **DAST**, such as ZAP on an authorized staging environment, answers a different question: "when the app runs with this config and test data, how does it actually respond?"

When verifying API findings:

1. Link the SAST finding to commit, function, source/sink, and vulnerability hypothesis.
2. Confirm staging runs the matching build with test accounts and explicit authorization.
3. Perform approved dynamic checks and gather sanitized evidence.
4. If non-reproducible, check route preconditions, roles, data, feature flags, and DAST coverage; **never automatically dismiss a SAST finding as a false positive**.
5. Turn confirmed root causes into regression tests at rule or application level as appropriate.

ZAP is not a unit-test runner for Semgrep YAML or CodeQL queries. **Do not run active scans** merely to prove whether a rule matches; rule logic can be verified entirely offline against fixtures.

## 11. Common Mistakes When Building Test Suites

| Mistake | Why Is It Dangerous? | Fix |
| --- | --- | --- |
| Only one simple positive case | Rule may hard-code one syntax | Add name variants, indirect flows, and in-scope APIs |
| Negatives totally dissimilar to positives | Fails to test root-cause discrimination | Craft near-miss negatives differing by one safeguard |
| Using scanner output as ground truth | Hides false negatives | Independent review and reproducible cases |
| Marking missed bugs `ok` | Masks rule gaps | Log known limitation/positive for expansion goals |
| Putting real data, tokens, or prod payloads in fixtures | Leaks via source control and CI artifacts | Use dummy, minimal, secret-free data |
| Assuming sanitizers by function name | FP/FN mislabeling | Verify semantics against real sink/framework/driver |
| Not recording parser/engine versions | Tests differ between laptops and CI | Pin versions and record metadata |
| Ignoring parse errors | Scans zero code yet reports "0 findings" | Separate harness failures from true negatives |
| Counting every flow path as a separate bug | Skews precision/recall | Standardize counting units and deduplication policy |
| Auto-updating goldens to pass tests | Legalizes regressions | Review diffs and rationale for expected changes |
| Testing rules by scanning production systems | Unnecessary operational/security risk | Offline unit tests; DAST only when authorized and runtime proof needed |

## 12. Hands-On Exercises

### Exercise A — Designing SQL Injection Test Pairs

A rule must detect concatenating `user_id` into SQL before `conn.execute`. Write **two positives** (direct concatenation and via variable `statement`) plus **two negatives** (proper SQLite parameter binding and static query).

**Evaluation hint:** both positives must clearly show untrusted data entering SQL syntax; negatives must preserve similar query intent while preventing input from altering query structure. Do not write a negative lacking any SQL call.

### Exercise B — A Semgrep Pattern Rule Falling Short

Rule `pattern: eval(req.query.$FIELD)` catches `eval(req.query.code)` but misses:

~~~javascript
function submit(req) {
  const input = req.query.code;
  eval(input);
}
~~~

**Question:** is this a false negative under the current contract or a gap relative to a broader need? How would you write tests and fix it?

**Hint:** if the contract covers only direct syntax, this is **out of rule scope**; if the goal is catching all paths from request to eval, it is an **FN against requirements**. Move to a taint rule, add positive fixtures for indirect flows, and add negative regressions to avoid raising FPs.

### Exercise C — Sanitizer Edit Making Findings Vanish

A teammate adds `pattern-sanitizers` for a function named `cleanInput`. Four alerts vanish, yet nobody verified whether `cleanInput` actually stops input from executing as code.

**Question:** should this change be accepted?

**Hint:** not yet. Inspect the implementation, input forms, and sink semantics; create a proven-safe negative alongside a positive passing through an insufficient helper. Unverified sanitizers risk severe FNs.

### Exercise D — Tests Pass While Parser Skips Files

Semgrep reports zero findings across 50 fixtures, yet logs show only 40 files were parsed; 10 files with newer syntax hit parse errors.

**Question:** can you report 50/50 negative pass?

**Hint:** no. Separate the 40 executed files from the 10 unanalyzed files, verify which labels those 10 carry, and fix or log the parser/coverage gap. An unexecuted fixture is never a TN.

### Exercise E — CodeQL Golden Output Changes

After upgrading CodeQL, a query test produces three extra lines in `.expected` compared to old actuals. A colleague suggests updating the golden file immediately.

**Question:** what should the review process cover?

**Hint:** compare query outputs against real labels; inspect sink locations, source/sink paths, duplicates, parser/extractor/version changes, and library variants; classify TP/FP before updating goldens. If it is a genuine improvement, add/update regression tests and record the review decision.

### Exercise F — Picking a CI Quality Gate

A team writes 20 positives, 20 negatives, and 5 edge cases for internal rules. A PR editing only a rule's error message causes 2 positives to fail. Scanning a real repository still shows no new critical findings.

**Question:** should it pass the quality gate?

**Hint:** no, if those 2 positives are mandatory under the rule contract. A unit regression failure signals missed-bug risk; a real repo showing "no new findings" does not prove the rule still works. Find the root cause, restore detection, and re-run the full suite.

## 13. Checklist for Completing a SAST Rule Test Suite

### Specification

- [ ] Has rule/query ID, target risk, languages, and in-scope APIs/frameworks.
- [ ] Clearly documents sources, sinks, valid sanitizers, and limitations.
- [ ] Defines finding counting units, reporting locations, and deduplication rules.
- [ ] Fixture ground truth reviewed independently of scanner output.

### Sample Design

- [ ] Includes direct positives and committed indirect variants.
- [ ] Includes near-miss negatives removing only the flaw root cause.
- [ ] Includes edge cases for aliases, wrappers, frameworks, syntax forms, and sanitizer models.
- [ ] Never marks unverified or unparsed cases as safe.
- [ ] Uses dummy code/data with no secrets and no live system dependencies.

### Execution and Evaluation

- [ ] Rules/queries and fixtures execute on recorded toolchain/engine versions.
- [ ] Rule test mode compares expected vs. actual, not merely printing findings.
- [ ] Parsed file counts and executed test cases match planned scope.
- [ ] TP/FP/FN/TN and unknown/coverage-gap cases are reported separately.
- [ ] After editing a rule, all prior tests re-run; goldens/annotations change only after review.
- [ ] Runtimes, environment errors, and analysis limits are logged.

### CI/CD and Governance

- [ ] Rule/query unit tests run whenever rules, models, or engines change.
- [ ] App scans stay separate from rule tests; app findings are not conflated with test failures.
- [ ] Rule pack and CLI versions are pinned; artifacts carry proper access controls and retention.
- [ ] FP suppressions, known limitations, and accepted risks have owners, reasons, and review dates.
- [ ] Dynamic verification with ZAP runs strictly against authorized targets.

## Key Takeaways

A solid SAST rule needs **two-sided proof**: it **catches vulnerable code** and **does not falsely flag structurally similar safe code**, judged by security semantics rather than scanner-generated labels. Start from a detection contract, build positive/negative/edge cases, verify via Semgrep or CodeQL, resolve FP/FN, and keep regression tests in CI/CD. Any parser-skipped files, unmodeled flows, or out-of-scope flaws must be recorded as **coverage gaps**, never turned into safe conclusions. DAST with ZAP adds runtime evidence where authorized, without replacing offline testing of SAST rules themselves.
